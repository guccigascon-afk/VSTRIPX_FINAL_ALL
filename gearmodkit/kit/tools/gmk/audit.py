"""gmk.audit — audit-diff, audit-4b, curve-check. Tách từ gmk.py (0.13.8, Bước 2 / 1B); logic giữ nguyên."""
import math, os, re, shlex, shutil, subprocess, sys, time
from gmk.core import install_hint, ngspice_bin, json_schema_v1, usage_exit, EXIT_TOOL_ERROR, GMK, HERE, dsp_stamp_line, opamp_layout, read_text, run_cmd, setpos, sha
from gmk.ear import cmd_ear, harmonics, loudest, read_fr, wav
from gmk.spice import fixtures
from gmk.inputs import fail, levels as parse_levels, num, parse_sets, take_opts
from gmk.ac import elaborate
from gmk.dk import dk_setup
from gmk.dk.common import temperature
import audit_netlist

def bo_qua_note(lev, loud=None):
    """`ear --thd` BỎ QUA = no harmonic differs audibly. loud (ear.loudest) = one above the ear floor, equal in both: evidence of a match. None = all under the floor: says nothing (people read it as 'done')."""
    if loud: return f'THD {lev} dBu: PASS (H{loud[0]} {loud[1]:.1f} / {loud[2]:.1f} dBc trên ngưỡng nghe và khớp; mọi hài nghe được lệch < 1 dB)'
    return f'THD {lev} dBu: BỎ QUA (KHÔNG phải PASS: mức quá nhỏ để kết luận; mọi hài dưới ngưỡng nghe, cần ít nhất một mức có hài trên ngưỡng)'

def openloop_balanced(net, board, sets, fx, gnd, node, v_dk, v_sp, tol=1e-4):
    """L29. -> text if `node` is the output of an op-amp half whose output has NO DC resistive path (R/L) back to either input and whose
    |v(+) - v(-)| < tol in BOTH engines: the output of a precision rectifier at zero signal. Its DC value is set by input offset and
    rounding (here dk 0.0 V, ngspice -12.4 V from a 9.5 uV difference), not by the circuit, so a dk-vs-ngspice delta says nothing about the model.
    A closed resistive loop (any amplifier with feedback) never qualifies: its delta stays a FAIL."""
    rows, _ = audit_netlist.read(net)
    rows = {r: v for (b_, r), v in rows.items() if not board or b_ in (board, None)}
    el = elaborate(net, board, sets, [], gnd, fx)[0]
    adj = {}
    for e in el:
        if e[0] in ('R', 'L') and e[2] not in gnd and e[3] not in gnd: adj.setdefault(e[2], set()).add(e[3]); adj.setdefault(e[3], set()).add(e[2])
    val_ = lambda d, n: 0.0 if n in gnd else d.get(n.lower())
    for ref, (typ, val, pins) in rows.items():
        lay = opamp_layout(typ, val)
        if lay is None: continue
        for o, a, b in lay[0]:
            if pins.get(o) != node or a not in pins or b not in pins: continue
            ins = (pins[a], pins[b]); seen, todo = {node}, [node]
            while todo:
                for m_ in adj.get(todo.pop(), ()):
                    if m_ not in seen: seen.add(m_); todo.append(m_)
            if seen & set(ins): return None                  # resistive feedback: determinate
            diffs = [abs(val_(d, ins[0]) - val_(d, ins[1])) if None not in (val_(d, ins[0]), val_(d, ins[1])) else None for d in (v_dk, v_sp)]
            if None in diffs or not all(d_ < tol for d_ in diffs): return None      # NaN is not `balanced`
            return f'{ref} open loop (output reaches {ins[0]}/{ins[1]} only through diodes), |v+-v-| {diffs[0] * 1e6:.1f} uV dk / {diffs[1] * 1e6:.1f} uV ngspice'
    return None


def small_signal_db(net, opt, freqs, as_given=False):
    """[|H| in dB, ...] of the circuit the DK model holds, every part linearised at its DC operating point: d (G + Ni J Nv + s Cd)^-1 b. The same thing as ngspice .ac on the `dk match` cards.
    One list; two with an opto cell, which follows the LED current with TAU_A or TAU_R: at rest neither is the right one, and ngspice takes one of them. as_given: with the --rs, --close and --core of opt; the ngspice deck of audit-diff has none of them."""
    import numpy as np
    S = dk_setup(net, {**opt, '--ppc': '256', **({} if as_given else {'--rs': '0', '--core': 'on', '--close': ''})}); M = S['model']; M.dc()
    if S['unsup'] or not M.dc_ok: raise SystemExit('dk: ' + (f'not modelled: {", ".join(S["unsup"])}' if S['unsup'] else 'no DC operating point'))
    m = M.m; i0, J = M.dev.eval(M.v_dc); lag = []
    for dv in M.dev.d:
        if dv['kind'] == 'OPTO':
            k, p = dv['k'], dv['p']; u0 = p['U_CELL']; du = max(1e-6 * u0, 1e-12)
            w2, ta2, tr2 = p.get('W2', 0.0), p.get('TAU_A2', 0.0), p.get('TAU_R2', 0.0)
            p['U_CELL'] = u0 + du
            lag.append((k, (p['TAU_A'], p['TAU_R']), (M.dev.eval(M.v_dc)[0][k + 1] - i0[k + 1]) / du * J[k, k]))
            p['U_CELL'] = u0
            if w2 > 0.0 and ta2 > 0.0 and tr2 > 0.0:
                u20 = p.get('U_CELL2', 0.0); du2 = max(1e-6 * u20, 1e-12)
                p['U_CELL2'] = u20 + du2
                lag.append((k, (ta2, tr2), (M.dev.eval(M.v_dc)[0][k + 1] - i0[k + 1]) / du2 * J[k, k]))
                p['U_CELL2'] = u20
    def h(f, side):
        s, Js = 2j * math.pi * f, J.astype(complex)
        for k, tau, g in lag: Js[k + 1, k] += g / (1 + s * tau[side])
        return m['d'] @ np.linalg.solve(m['G'] + M.Ni @ Js @ M.Nv + 2j * math.pi * f * m['Cd'], m['bu'])
    return [[20 * math.log10(max(abs(h(f, side)), 1e-30)) for f in freqs] for side in ((0, 1) if lag else (0,))]


def step_noise(dk1, dk2, sp1, sp2, tol):
    """Harmonics (dBc) of both engines at a time step and at half of it -> (ok, what is not decided in dBc or None). A difference above `tol` dB is the time step, not the circuit, only when it is
    no larger than what the two results still move when the step is halved, and that movement is under -60 dBc (the ear floor of H2, gmk.ear). A true harmonic does not move with the step: it stays a FAIL."""
    lin = lambda x: 10 ** (x / 20); left = []
    if len({len(dk1), len(dk2), len(sp1), len(sp2)}) != 1 or not all(map(math.isfinite, (*dk1, *dk2, *sp1, *sp2))): return False, None      # not measured
    for d1, d2, s1, s2 in zip(dk1, dk2, sp1, sp2):
        if max(d2, s2) <= -90.0 or abs(d2 - s2) <= tol: continue
        move = abs(lin(d1) - lin(d2)) + abs(lin(s1) - lin(s2))
        if abs(lin(d2) - lin(s2)) > move or move > 1e-3: return False, None
        left.append(20 * math.log10(move))
    return True, max(left, default=None)


def _comparable(p, q, n=0):
    """True when two measured rows can be compared at all: same length, more than n values, every one finite. (max() and `>` drop a NaN without a word.)"""
    return len(p) == len(q) > n and all(map(math.isfinite, (*p, *q)))


def _same_grid(fa, fb): return len(fa) == len(fb) > 0 and all(abs(x - y) <= 1e-3 * abs(y) for x, y in zip(fa, fb))      # both files round their frequencies


def _err_tail(r, label, n=6):
    """Print last non-empty stderr (or stdout) lines of a failed subprocess so ngspice/dk diagnostics are never swallowed."""
    txt = (r.stderr or '').strip() or (r.stdout or '').strip()
    if not txt:
        return
    for l in [x for x in txt.splitlines() if x.strip()][-n:]:
        print(f'  [{label}] {l}')


def cmd_audit_diff(a):
    """gmk.py audit-diff <net> [--board B] [--models L] [--map M] [--set S] [--close C] [--gnd 0V,GND]
         --in A[,B] --out C[,D] [--levels -10,0,10] [--f 1000] [--ppc 512] [--per 15] [--ana 4] [--fr-f 20:20000:24] [--load L]
    Layer 1 Differential Testing (dk vs ngspice): raw comparison tables for OP, FR (.ac), and THD (.tran)."""
    import tempfile, numpy as np
    if not ngspice_bin():
        print('NOT RUN: ngspice not installed (' + install_hint('ngspice') + ')', file=sys.stderr)
        sys.exit(EXIT_TOOL_ERROR)
    a = list(a); argv0 = list(a); settle_given = '--per' in a or '--ana' in a
    opt = {'--board': None, '--models': None, '--map': '', '--set': '', '--close': '', '--gnd': '0V,GND',
           '--in': None, '--out': None, '--levels': '0', '--f': '1000', '--ppc': '512', '--per': '15',
           '--ana': '4', '--fr-f': '20:20000:24', '--load': ''}
    take_opts(a, opt)
    if len(a) != 1 or not opt['--in'] or not opt['--out']: usage_exit(cmd_audit_diff.__doc__)
    net = a[0]; bad = 0; gap = []; lib_m = None
    td = tempfile.mkdtemp(prefix='gmk_diff_')
    try:
        common = [*(['--board', opt['--board']] if opt['--board'] else []),
                  *(['--models', opt['--models']] if opt['--models'] else []),
                  *(['--map', opt['--map']] if opt['--map'] else []),
                  *(['--set', opt['--set']] if opt['--set'] else []),
                  '--gnd', opt['--gnd']]
        # 1. DC OP differential
        rows_n, _ = audit_netlist.read(net)
        gnd = set(opt['--gnd'].split(','))
        nodes = sorted({nd for (b_, _), (_, _, p_) in rows_n.items()
                        if (not opt['--board'] or b_ in (opt['--board'], None))
                        for nd in p_.values() if nd != '-' and not nd.startswith('?') and nd not in gnd})
        if nodes:
            pr = ','.join(nodes)
            r_dk = run_cmd([sys.executable, GMK, 'dk', 'op', net, *common, '--print', pr], default_timeout=180.0)
            r_sp = run_cmd([sys.executable, GMK, 'spice', 'op', net, *common, '--print', pr], default_timeout=180.0)
            p_v = lambda o: {m.group(1).lower(): float(m.group(2)) for l in o.splitlines()
                             for m in [re.match(r'^\s*v\(([^)]+)\)\s*=\s*([-+]?(?:nan|inf|[0-9.]+(?:e[-+]?[0-9]+)?))', l.strip(), re.I)] if m}
            v_dk, v_sp = p_v(r_dk.stdout), p_v(r_sp.stdout)
            print('=== LAYER 1A: DC OP (dk vs ngspice, tol 1.0 mV) ===')
            print(f'{"Node":16s} {"DK (V)":>12s} {"ngspice (V)":>12s} {"Delta (mV)":>12s}')
            if r_dk.returncode or r_sp.returncode or not any(x.lower() in v_dk and x.lower() in v_sp for x in nodes):
                bad += 1; print(f'FAIL DC OP did not run or compared no node (dk_rc={r_dk.returncode}, sp_rc={r_sp.returncode})')
                if r_dk.returncode: _err_tail(r_dk, 'dk op')
                if r_sp.returncode: _err_tail(r_sp, 'spice op')
            mf_ = re.search(r'^# floating at DC \(common mode held by GMIN only\): (.*)$', r_dk.stdout, re.M)
            flo = set((mf_.group(1) if mf_ else '').replace('|', ' ').lower().split()) - {'-'}
            mi_ = re.search(r'^# not in the circuit at this --set \(.*?\): (.*)$', r_sp.stdout, re.M); idle = set(mi_.group(1).lower().split() if mi_ else ())
            for nd in nodes:
                k = nd.lower()
                if k in idle and k not in v_sp: print(f'{nd:16s} {"-":>12s} {"-":>12s} {"-":>12s}  not in the circuit at this --set (only open contacts and connectors)'); continue
                if k in flo:      # 0.16.26: capacitors only: its DC value is the leak each solver adds for its own convergence, not the circuit
                    print(f'{nd:16s} {"-":>12s} {"-":>12s} {"-":>12s}  floating at DC (capacitors only): no operating point to compare'); continue
                if (k in v_dk) != (k in v_sp):
                    bad += 1; print(f'{nd:16s}  FAIL value present on one side only')
                if k not in v_dk and k not in v_sp: bad += 1; print(f'{nd:16s}  FAIL no value on either side')
                if k in v_dk and k in v_sp:
                    dmv = (v_dk[k] - v_sp[k]) * 1e3
                    ind = None
                    if not abs(dmv) <= 1.0:                    # NaN or inf - inf: not compared, so not a pass
                        ind = openloop_balanced(net, opt['--board'], dict(kv.split('=', 1) for kv in opt['--set'].split(',') if kv),
                                                fixtures([q for q in opt['--map'].split(',') if q])[0] if opt['--map'] else None, gnd, nd, v_dk, v_sp)
                        if ind is None: bad += 1
                    print(f'{nd:16s} {v_dk[k]:12.6f} {v_sp[k]:12.6f} {dmv:+12.4f}' + (('  INDETERMINATE: ' + ind) if ind else '  FAIL' if not abs(dmv) <= 1.0 else ''))
        # 2. Small-signal FR differential (ac --map vs spice ac)
        c_ac = os.path.join(td, 'ac.csv'); c_sp = os.path.join(td, 'sp_ac.csv')
        if opt['--models']:                                   # cards reduced to what dk implements: the solver rows of LAYER 1B and 1C run on it
            lib_m = os.path.join(td, 'matched.lib'); r_m = run_cmd([sys.executable, GMK, 'dk', 'match', opt['--models'], lib_m], default_timeout=60.0)
            if r_m.returncode: bad += 1; print(f'FAIL dk match on {opt["--models"]} (rc={r_m.returncode})'); _err_tail(r_m, 'dk match')
        cm = [q if q != opt['--models'] else lib_m for q in common]
        io = [*(['--load', opt['--load']] if opt['--load'] else []), '--in', opt['--in'], '--out', opt['--out']]
        r2 = run_cmd([sys.executable, GMK, 'spice', 'ac', net, *cm, *io, '--f', opt['--fr-f'], '--csv', c_sp], default_timeout=180.0)
        fb, db, pb = read_fr(c_sp) if r2.returncode == 0 and os.path.exists(c_sp) else ([], [], [])
        rails = [r for r in (fixtures([q for q in opt['--map'].split(',') if q])[0] if opt['--map'] else {}) if r in nodes and r not in (opt['--in'] + ',' + opt['--out']).split(',')]
        r1 = run_cmd([sys.executable, GMK, 'ac', net, *common[:-1], ','.join([opt['--gnd'], *rails]), *io,                    # a rail is AC ground; the frequencies are the ones ngspice used
                      '--f', f'{float(fb[0])!r}:{float(fb[-1])!r}:{len(fb)}' if len(fb) else opt['--fr-f'], '--csv', c_ac], default_timeout=180.0)
        if opt['--close']: print(f'WARN --close {opt["--close"]} is not used here: the ngspice deck has no such link, so every layer compares the circuit without it')
        c_ac_txt = ''
        if r1.returncode == 0 and os.path.exists(c_ac):
            with open(c_ac, encoding='utf-8') as _f:
                c_ac_txt = _f.read()
        nl_path = r1.returncode == 0 and os.path.exists(c_ac) and re.search(r'^# OPEN \(.*?\): .* \*(,|$)', c_ac_txt, re.M) \
            or r1.returncode and ('OPEN parts on nodes reached from --in' in r1.stdout + r1.stderr or 'active/nonlinear OPEN part(s) on signal path' in r1.stdout + r1.stderr)      # the legend holds a `*` too
        if r2.returncode == 0 and os.path.exists(c_sp) and nl_path:      # H4: gmk ac leaves transistors, tubes and diodes OPEN: the DK model itself, linearised at its DC point, is what is compared
            try: da = min(small_signal_db(net, opt, fb), key=lambda d_: max(abs(x - y) for x, y in zip(d_, db)) if _comparable(d_, db) else math.inf)
            except SystemExit as e: da = None; bad += 1; print(f'\n=== LAYER 1B: FR FAILED TO RUN ===\nFAIL {e}')
            r2b = run_cmd([sys.executable, GMK, 'spice', 'ac', net, *common, *io, '--f', opt['--fr-f'], '--csv', c_sp + '.full'], default_timeout=180.0)
            if r2b.returncode: bad += 1; print(f'FAIL spice ac on the full cards (rc={r2b.returncode})'); _err_tail(r2b, 'spice ac')
            elif da:
                dev = lambda q: (math.inf, float(fb[0])) if not _comparable(da, q) else max(((abs(x - y), f_) for f_, x, y in zip(fb, da, q) if max(x, y) > -120.0), default=(0.0, 0.0));      # under -120 dB on both sides: a path that is shut at its operating point (class B without bias), only gmin is left
                (d1, f1), (d2, f2) = dev(db), dev(q_[1] if _same_grid((q_ := read_fr(c_sp + '.full'))[0], fb) else []); s_, m_ = d1 > 0.05, d2 > 0.1; bad += s_ + m_
                if m_ and math.isfinite(d2): gap.append(f'FR {f2:.0f} Hz: gain {d2:.3f} dB')
                print(f'\n=== LAYER 1B: FR (dk linearised at its DC point vs ngspice .ac, {len(da)} pts, tol 0.05 dB solver / 0.1 dB model) ===')
                print((f'max |dB_diff| = {d1:.5f} dB at {f1:.0f} Hz' if f1 else 'NOT JUDGED: under -120 dB on both sides, the path is shut at its operating point; LAYER 1C decides') + '  solver' + ('  FAIL' if s_ else '') + f'\nmax |dB_diff| = {d2:.5f} dB at {f2:.0f} Hz  model' + ('  FAIL' if m_ else ''))
        elif r1.returncode == 0 and r2.returncode == 0 and os.path.exists(c_ac) and os.path.exists(c_sp):
                fa, da, pa = read_fr(c_ac)
                same = _same_grid(fa, fb) and _comparable(da, db) and _comparable(pa, pb)
                max_db = max(abs(a_ - b_) for a_, b_ in zip(da, db)) if same else math.inf
                max_ph = max(abs((a_ - b_ + 180) % 360 - 180) for a_, b_ in zip(pa, pb)) if same else math.inf
                if not same: print(f'\nFAIL LAYER 1B: the two sweeps do not hold the same frequencies ({len(fa)} and {len(fb)} points), nothing was compared')
                if max_db > 0.05 or max_ph > 0.5: bad += 1
                print(f'\n=== LAYER 1B: FR (gmk ac vs ngspice .ac, {len(fa)} pts, tol 0.05 dB / 0.5 deg) ===')
                print(f'max |dB_diff| = {max_db:.5f} dB | max |deg_diff| = {max_ph:.4f} deg' + ('  solver' if lib_m else '') + ('  FAIL' if (max_db > 0.05 or max_ph > 0.5) else ''))
                if lib_m:                                     # the full cards (op-amp .SUBCKT, diode capacitance): same rule as LAYER 1C
                    r2b = run_cmd([sys.executable, GMK, 'spice', 'ac', net, *common, *io, '--f', opt['--fr-f'], '--csv', c_sp + '.full'], default_timeout=180.0)
                    if r2b.returncode: bad += 1; print(f'FAIL spice ac on the full cards (rc={r2b.returncode})'); _err_tail(r2b, 'spice ac')
                    else:
                        ff, df, _ = read_fr(c_sp + '.full')
                        dev = max((abs(x - y), -f_) for f_, x, y in zip(fa, da, df)) if _same_grid(ff, fa) and _comparable(da, df) else (math.inf, 0.0); f2 = dev[0] > 0.05; bad += f2
                        if f2 and math.isfinite(dev[0]): gap.append(f'FR {-dev[1]:.0f} Hz: gain {dev[0]:.3f} dB')
                        print(f'max |dB_diff| = {dev[0]:.5f} dB at {-dev[1]:.0f} Hz  model' + ('  FAIL' if f2 else ''))
        else:
            bad += 1
            print(f'\n=== LAYER 1B: FR FAILED TO RUN (ac_rc={r1.returncode}, sp_rc={r2.returncode}) ===')
            if r1.returncode: _err_tail(r1, 'ac')
            if r2.returncode: _err_tail(r2, 'spice ac')
        thd_bad = False
        # 3. Nonlinear THD differential
        c_dk = os.path.join(td, 'dk_thd.csv'); c_st = os.path.join(td, 'sp_thd.csv')
        r3 = run_cmd([sys.executable, GMK, 'dk', 'thd', net, *common,
                      *(['--load', opt['--load']] if opt['--load'] else []),
                      '--in', opt['--in'], '--out', opt['--out'], '--levels', opt['--levels'],
                      '--f', opt['--f'], '--ppc', opt['--ppc'], '--per', opt['--per'], '--ana', opt['--ana'], '--csv', c_dk],
                     default_timeout=300.0)
        r4 = run_cmd([sys.executable, GMK, 'spice', 'thd', net, *common,
                      *(['--load', opt['--load']] if opt['--load'] else []),
                      '--in', opt['--in'], '--out', opt['--out'], '--levels', opt['--levels'],
                      '--f', opt['--f'], '--ppc', opt['--ppc'], '--per', opt['--per'], '--ana', opt['--ana'], '--csv', c_st],
                     default_timeout=600.0)
        if r3.returncode == 0 and r4.returncode == 0 and os.path.exists(c_dk) and os.path.exists(c_st):
            def rd(p_):
                with open(p_, encoding='utf-8') as _f:
                    return [[float(x) for x in l.split(',')] for l in _f if l[:1].isdigit() or l[:1] == '-']
            dr, sr = rd(c_dk), rd(c_st)
            # solver row: ngspice on the cards reduced to what dk implements (`dk match`: diode CJO/TT, op-amp .SUBCKT macromodels dropped -> same generic op-amp as dk);
            # that pair differs only by the solver. The raw row (full cards, op-amp subckt) shows the model difference dk does not implement.
            sm = None
            if opt['--models']:
                c_sm = os.path.join(td, 'sp_matched.csv')
                r5 = run_cmd([sys.executable, GMK, 'spice', 'thd', net, *cm, *(['--load', opt['--load']] if opt['--load'] else []),
                              '--in', opt['--in'], '--out', opt['--out'], '--levels', opt['--levels'], '--f', opt['--f'], '--ppc', opt['--ppc'],
                              '--per', opt['--per'], '--ana', opt['--ana'], '--csv', c_sm], default_timeout=600.0)
                if r5.returncode != 0:
                    print(f'WARN matched spice thd failed (sp_matched_rc={r5.returncode})')
                    _err_tail(r5, 'spice thd matched')
                sm = rd(c_sm) if r5.returncode == 0 and os.path.exists(c_sm) else None
            print('\n=== LAYER 1C: THD (dk thd vs ngspice .tran, tol 0.05 dB gain / 0.2 dBc harm > -90 dBc) ===')
            if sm is not None:
                print('solver row = ngspice on `dk match` cards (decides); model row = ngspice on the full cards (diode caps, op-amp macromodel): reported, FAIL only above 1.0 dB')
            print(f'{"Level":>7s} {"Gain DK":>9s} {"Gain SP":>9s} {"dGain":>8s} {"Max dH":>8s}')
            if not dr or len(dr) != len(sr) or (sm is not None and len(sm) != len(dr)):
                bad += 1; print(f'FAIL THD rows: dk {len(dr)}, ngspice {len(sr)}' + (f', matched {len(sm)}' if sm is not None else ''))
            def cmpr(ra, rb):
                if not _comparable(ra, rb, 3) or ra[0] != rb[0]: return math.inf, math.inf      # a NaN, a row without harmonics or another level is not a match
                dh = max((abs(x - y) for x, y in zip(ra[3:], rb[3:]) if max(x, y) > -90.0), default=0.0)
                return abs(ra[2] - rb[2]), dh
            def step_only(lev, lib, tol):                     # H7: is a harmonics-only difference at this level just the time step? both engines again at 1/2 and 1/4 of it
                from concurrent.futures import ThreadPoolExecutor
                pp = [2 * int(opt['--ppc']), 4 * int(opt['--ppc'])]; print(f'audit-diff: {lev:+g} dBu: harmonics differ, both engines again at 1/{pp[0]} and 1/{pp[1]} of a period (about a minute)', file=sys.stderr, flush=True)
                def one(job):
                    side, p_ = job; c_ = os.path.join(td, f'step_{side}_{p_}.csv')
                    r_ = run_cmd([sys.executable, GMK, side, 'thd', net, *[lib if side == 'spice' and q_ == opt['--models'] and lib else q_ for q_ in common], *io, '--levels', f'{lev:g}', '--f', opt['--f'],
                                  '--ppc', str(p_), '--per', opt['--per'], '--ana', opt['--ana'], '--csv', c_], default_timeout=900.0)
                    got = rd(c_) if r_.returncode == 0 and os.path.exists(c_) else []; return got[0] if got else None
                with ThreadPoolExecutor(4) as ex: d1_, d2_, s1_, s2_ = ex.map(one, [('dk', pp[0]), ('dk', pp[1]), ('spice', pp[0]), ('spice', pp[1])])
                if None in (d1_, d2_, s1_, s2_) or not _comparable(d2_, s2_, 3) or abs(d2_[2] - s2_[2]) > 0.05: return ''
                ok_, left = step_noise(d1_[3:], d2_[3:], s1_[3:], s2_[3:], tol)
                return '' if not ok_ else (f'{"":7s} time step, not the circuit: with the step halved (1/{pp[0]} -> 1/{pp[1]}) H2..H7 go to dk {" ".join(f"{x:.1f}" for x in d2_[3:])} | ngspice {" ".join(f"{x:.1f}" for x in s2_[3:])} dBc'
                              + (f'; what still differs is no more than they move; nothing under {left:.0f} dBc is decided here' if left is not None else f', within {tol:g} dB'))
            for q, (ra, rb) in enumerate(zip(dr, sr)):
                if sm is not None and q < len(sm):
                    dg, dh = cmpr(ra, sm[q]); f_ = dg > 0.05 or dh > 0.2
                    why = step_only(ra[0], lib_m, 0.2) if f_ and dg <= 0.05 and settle_given else ''; f_ = f_ and not why
                    bad += f_; thd_bad = thd_bad or f_
                    print(f'{ra[0]:+7.1f} {ra[2]:+9.3f} {sm[q][2]:+9.3f} {dg:8.4f} {dh:8.3f}  solver' + ('  FAIL' if f_ else '') + ('\n' + why if why else ''))
                    dg2, dh2 = cmpr(ra, rb); f2 = dg2 > 0.05 or dh2 > 1.0
                    why = step_only(ra[0], None, 1.0) if f2 and dg2 <= 0.05 and settle_given else ''; f2 = f2 and not why
                    bad += f2; thd_bad = thd_bad or f2
                    if f2 and math.isfinite(dh2): gap.append(f'{ra[0]:+g} dBu: gain {dg2:.3f} dB, harmonics {dh2:.2f} dB')
                    print(f'{"":7s} {ra[2]:+9.3f} {rb[2]:+9.3f} {dg2:8.4f} {dh2:8.3f}  model' + ('  FAIL' if f2 else '  (differs: op-amp macromodel / diode caps)' if (dg2 > 0.05 or dh2 > 0.2) else '') + ('\n' + why if why else ''))
                else:
                    dg, dh = cmpr(ra, rb); f_ = dg > 0.05 or dh > 0.2
                    why = step_only(ra[0], None, 0.2) if f_ and dg <= 0.05 and settle_given else ''; f_ = f_ and not why
                    bad += f_; thd_bad = thd_bad or f_
                    print(f'{ra[0]:+7.1f} {ra[2]:+9.3f} {rb[2]:+9.3f} {dg:8.4f} {dh:8.3f}' + ('  FAIL' if f_ else '') + ('\n' + why if why else ''))
        else:
            bad += 1
            print(f'\n=== LAYER 1C: THD FAILED TO RUN (dk_rc={r3.returncode}, sp_rc={r4.returncode}) ===')
            if r3.returncode: _err_tail(r3, 'dk thd')
            if r4.returncode: _err_tail(r4, 'spice thd')
        # 0.16.6: 15 periods can end inside a coupling-cap/clamp transient (TS500 C6*R11 = 47 ms): THD FAIL 1.11 dB, 0.02 dB settled.
        # A THD FAIL with default --per/--ana is re-judged once with 240 periods; a real solver mismatch still FAILs there.
        if thd_bad and not settle_given:
            print('\nTHD FAIL at --per 15: re-running settled (--per 240 --ana 10); the result below decides.', flush=True)
            r_set = run_cmd([sys.executable, GMK, 'audit-diff', *argv0, '--per', '240', '--ana', '10'], default_timeout=2400.0, capture_output=False)
            if r_set.returncode == EXIT_TOOL_ERROR and 'FAIL timeout after ' in (r_set.stderr or ''):
                m_to = re.search(r'FAIL timeout after (\S+)', r_set.stderr or '')
                lim_s = m_to.group(1) if m_to else '2400s'
                print(f'=> FAIL audit-diff (settled rerun timed out after {lim_s})'); sys.exit(1)
            sys.exit(r_set.returncode)
        if bad and bad == len(gap):      # 0.16.20: same thresholds and exit code; the solver agrees, the card holds parameters dk does not implement
            used = {m_.upper() for (_b, _r), (_t, m_, _p) in rows_n.items() if m_}
            with open(lib_m, encoding='utf-8', errors='replace') as _f:
                drops = [l[2:].replace(' dropped (axis b)', '') for l in _f if ' dropped (axis b): ' in l and l.split()[1].upper() in used and not l.rstrip().endswith(': -')]
            print('\n=> MODEL GAP audit-diff: solver PASS; the full cards differ at ' + ' | '.join(gap)
                  + '\n   card parameters dk does not implement: ' + ('; '.join(x.strip() for x in drops) or 'see `dk match`')
                  + '\n   Check that these values are real for the part (datasheet), then write `MODEL GAP` with these numbers in the Gap list of DECISIONS.md.')
        else: print(f'\n=> {"FAIL" if bad else "PASS"} audit-diff' + (f' ({bad} row(s) above tolerance)' if bad else ''))
        sys.exit(1 if bad else 0)
    finally:
        shutil.rmtree(td, ignore_errors=True)




def cmd_curve_check(a):
    """gmk.py curve-check <models.lib> <MODEL_NAME> <data.csv> --kind diode|zener|bjt|jfet|vca|ota|opto|triode|pentode|opamp [--root <Project>] [--max-err PCT] [--out FILE|-] [--pol N|P] [--t 27] [--ia-min AMP] [--json]
    Layer 3 Quantitative Datasheet Curve Verification: sweeps MODEL_NAME in ngspice at every row of data.csv.
    --root: the Project; relative paths are read there and evidence/curve_<MODEL_NAME>.txt is written there, from whatever folder you call it."""
    args = list(a)
    o_ = {'--root': '.'}; take_opts(args, o_); root = o_['--root']
    if len(args) < 3:
        usage_exit(cmd_curve_check.__doc__)
    import numpy, scipy.optimize                         # fit_curve.py (a child process) needs both: gmk.py reports a missing one in one line
    if not os.path.isdir(root): fail(f'curve-check: --root {root}: no such folder')
    val_opts = {'--kind', '--pol', '--t', '--max-err', '--out', '--ia-min'}
    pos = [i for i, x in enumerate(args) if not x.startswith('-') and args[i - 1 if i else 0] not in val_opts]
    if len(pos) < 3:
        usage_exit(cmd_curve_check.__doc__)
    for i in (pos[0], pos[2]):
        if os.path.exists(os.path.join(root, args[i])): continue
        if not os.path.exists(args[i]): fail(f'curve-check: {args[i]} not found in {os.path.abspath(root)}')
        args[i] = os.path.relpath(args[i], root)          # typed from the current folder: the evidence must name the file as the Project sees it
    if '--out' not in args:
        is_proj = os.path.isdir(os.path.join(root, 'evidence')) or any(
            f.startswith('DECISIONS') and f.endswith('.md') for f in os.listdir(root) if os.path.isfile(os.path.join(root, f))
        )
        if is_proj:
            args.extend(['--out', os.path.join('evidence', f'curve_{args[pos[1]].upper()}.txt')])
    r = run_cmd([sys.executable, os.path.join(HERE, 'fit_curve.py'), 'verify', *args], default_timeout=180.0, capture_output=False, cwd=root)
    if r.returncode == 0 and '--out' in args:
        oi = args.index('--out')
        if oi + 1 < len(args) and args[oi + 1] != '-':
            ev = os.path.join(root, args[oi + 1])
            try:
                body = '# cmd: gmk.py curve-check ' + ' '.join(shlex.quote(x.replace('\\', '/')) for x in args if x != '--json') + '\n' + read_text(ev)
                with open(ev, 'w', encoding='utf-8') as fh: fh.write(body)
            except OSError as e: fail(f'curve-check: cannot update {ev}: {e}')
    sys.exit(r.returncode)




def dk_circuit_mismatch(dsp_dir, opt):
    """0.15.3: `// gmk dk circuit | rs R | load L | gnd G` lines of every *_dk.h under dsp_dir vs the Oracle's --rs/--load, and the --temp of its `gmk dk args` line.
    -> text of the first mismatch, or None (no header with the line = nothing to compare)."""
    import glob, re
    for h in sorted(glob.glob(os.path.join(glob.escape(dsp_dir), '**', '*_dk.h'), recursive=True)):
        try:
            with open(h, encoding='utf8', errors='replace') as _f: t_ = _f.read()
        except OSError as e: return f'{os.path.relpath(h, dsp_dir)}: unreadable ({e})'
        m = re.search(r'(?m)^// gmk dk circuit \| rs (\S+) \| load (\S+)', t_)
        if not m: continue
        try: rs_h = float(m.group(1))
        except ValueError: return f'{os.path.relpath(h, dsp_dir)}: bad rs {m.group(1)!r}'
        ld_h = '' if m.group(2) == '-' else m.group(2)
        if not abs(rs_h - float(opt['--rs'] or 0)) <= 1e-9 or ld_h != (opt['--load'] or ''):
            return f'{os.path.relpath(h, dsp_dir)} emitted with --rs {rs_h:g} --load {ld_h or "-"}, Oracle --rs {float(opt["--rs"] or 0):g} --load {opt["--load"] or "-"}'
        a_ = re.search(r'(?m)^// gmk dk args .*?--temp (\S+)', t_); c_h, c_o = (temperature({'--temp': x}) for x in (a_ and a_[1], opt.get('--temp')))
        if not abs(c_h - c_o) <= 1e-9: return f'{os.path.relpath(h, dsp_dir)} emitted with --temp {c_h:g}, Oracle --temp {c_o:g}'
    return None

ORACLE_OS = 16                              # N7: audit-4b reference matches ospick.py (16x fs; 8x has the alias of an 8x product)

def bridge_vfs(dsp_dir):
    """(V/FS in, V/FS out) written by `dk bridge --vfs-in/--vfs-out` into source/CompModel.h; (1, 1) for any other product."""
    p = os.path.join(dsp_dir, 'source', 'CompModel.h')
    try:
        with open(p, encoding='utf8', errors='replace') as _f:
            m = re.search(r'kVfsIn = ([-+0-9.e]+), kVfsOut = ([-+0-9.e]+)', _f.read())
        return (float(m.group(1)), float(m.group(2))) if m else (1.0, 1.0)
    except (OSError, ValueError): return (1.0, 1.0)

def pots_not_set(net, board, sets, controls=()):
    """-> refs of user pots (type POT, and a RHEOSTAT that is one of the `controls` of the product; trimmers are factory settings) with no position in --set."""
    parsed = parse_sets(sets)
    used = set()
    out = []
    for (b, ref), row in audit_netlist.read(net)[0].items():
        if board and b not in (board, None): continue
        if (row[0].upper() == 'POT' or row[0].upper() == 'RHEOSTAT' and knob_id(ref) in controls) and '@' not in str(row[1]) and setpos(parsed, ref, used) is None: out.append(ref)
    return sorted(out)


def knob_id(ref): return 'pot_' + re.sub(r'\W', '_', ref[:-1] if ref[-1].isalpha() and len(ref) > 2 and ref[-2].isdigit() else ref)      # the control of a pot in a bridge product; a dual pot is one knob, as in dk emit


def params_json(text):
    """--params: JSON object, or k=v[,k=v] (0.16.11: `mode=2` used to end in a traceback). -> JSON text."""
    import json
    t = (text or '{}').strip()
    finite = lambda v: math.isfinite(v) if isinstance(v, float) else all(map(finite, v.values() if isinstance(v, dict) else v)) if isinstance(v, (dict, list)) else True
    try:
        d = json.loads(t) if t.startswith('{') else {k.strip(): float(v) for k, v in (kv.split('=', 1) for kv in t.split(','))}
        if not isinstance(d, dict) or not finite(d): raise ValueError      # Python reads NaN, Infinity and 1e999
    except ValueError:
        sys.exit(f"FAIL audit-4b: --params {text!r} is neither JSON ({{\"mode\":2}}) nor k=v (mode=2) with finite numbers")
    return json.dumps(d, separators=(',', ':'))


def product_controls(dsp_dir):
    """(control ids, config names) of a `dk bridge` product, from source/Params.h; ([], []) for any other product."""
    p = os.path.join(dsp_dir, 'source', 'Params.h')
    try:
        with open(p, encoding='utf8', errors='replace') as _f: t = _f.read()
    except OSError: return ([], [])
    return tuple(re.findall(r'"([^"]*)"', m.group(1)) if m and 'GMK dk bridge' in t else [] for m in (re.search(k + r'\[\]=\{([^}]*)\}', t) for k in ('kId', 'kConfigNames')))


def config_here(names, params):
    """-> name of the product's config that `params` select (none given = the first one)."""
    k = params.get('config', 0)
    if isinstance(k, bool) or k not in range(len(names)): fail(f'--params config={k}: the product has config 0..{len(names) - 1} ({", ".join(names)})')
    return names[int(k)]


def other_switches(net, board, dsp_dir, name, sets):
    """The `// NAME: --set ..` line of a generated header says which switches config `name` was built with. -> text when `sets` puts one elsewhere, or None (also: no such line). Pots are controls, not compared."""
    import glob
    from gmk.core import setpos
    found = []; same = lambda x, y: x == y or bool(re.fullmatch(r'[\d.]+', x) and re.fullmatch(r'[\d.]+', y)) and float(x) == float(y)
    for h in sorted(glob.glob(os.path.join(glob.escape(dsp_dir), 'source', '*_dk.h'))):
        with open(h, encoding='utf8', errors='replace') as _f:
            m = re.search(rf'(?m)^// {re.escape(name)}: --set (.*?) \| ', _f.read())
        if not m: continue
        built = parse_sets(m.group(1)); off = []
        for (b, ref), (typ, _, _) in sorted(audit_netlist.read(net)[0].items()):
            if board and b not in (board, None) or typ in ('POT', 'RHEOSTAT'): continue
            here, prod = (setpos(s, ref, set()) or {'SWITCH': 'MID'}.get(typ, '0000' if typ.startswith('DG41') else '0.5') for s in (sets, built))      # defaults of ac.elaborate
            if not same(here, prod): off.append(f'{ref} is {here} here and {prod} in the product')
        if off: found.append(f'{", ".join(off)} ({os.path.basename(h)}: --set {m.group(1)})')      # a product in stages has one header per part: every one counts
    return f'config {name}: {"; ".join(found)}; give the text that `dk bridge` got' if found else None


def _audit_4b_suite(argv):
    """audit-4b with --config, --neg or several --f: one plain audit-4b per config and frequency (up to four at a time), --params of each config from the product's own list, one evidence file."""
    import json, shlex
    t0 = time.time()
    from concurrent.futures import ThreadPoolExecutor
    from gmk.core import setpos
    from gmk.spice import _ac_configs
    a = [x for x in argv if x not in ('--neg', '--json', '--allow-quiet')]; neg, want_json, allow_quiet = '--neg' in argv, '--json' in argv, '--allow-quiet' in argv
    opt = {'--config': None, '--set': '', '--f': '1000', '--params': '{}', '--levels': None, '--level': '0', '--dsp': None, '--board': None, '--decisions': None}; take_opts(a, opt)
    if opt['--config'] is None: opt['--config'] = ''
    elif not opt['--config'].strip(' ;'): fail('--config is empty; give the text that `dk bridge` got, e.g. --config "LOW=SW1=LO;HIGH=SW1=HI,P1=0.5"')
    if (opt['--config'] or neg) and not opt['--dsp']: fail('audit-4b --config / --neg need --dsp <the dk bridge product> (they set its controls); a --product wav holds one config at one frequency')
    if not a or a[0].startswith('--'): usage_exit(cmd_audit_4b.__doc__)
    net = a[0]; levs = opt['--levels'] if opt['--levels'] is not None else opt['--level']; n_lev = len(parse_levels(levs)); params = json.loads(params_json(opt['--params']))
    freqs = [f'{num(x, "--f", "30,1000,5000", positive=True, hi=1e6):g}' for x in opt['--f'].split(',')]
    keep = [x for k in ('--dsp', '--board', '--decisions') if opt[k] for x in (k, opt[k])]
    cfgs = _ac_configs(opt); ids, names = product_controls(opt['--dsp']) if opt['--dsp'] else ([], []); prm = {nm: dict(params) for nm, _, _ in cfgs}
    for nm, sets, st in cfgs if opt['--config'] else ():
        typed = [k for k in params if k == 'config' or k.startswith('pot_')]
        if typed: fail(f'--params {", ".join(typed)}: with --config these are read from the product and --set; leave them out')
        if nm not in names: fail(f'--config {nm}: the product {opt["--dsp"]} has ' + (f'config(s) {", ".join(names)}; give the same --config as to `dk bridge`' if names else 'no config list (not made by `dk bridge`): give --set and --params'))
        miss = pots_not_set(net, opt['--board'], st, ids)
        if miss: fail(f'--config {nm}: POT {", ".join(miss)} not set; state it there or in --set, e.g. --set {miss[0]}=1')
        off = other_switches(net, opt['--board'], opt['--dsp'], nm, sets)
        if off: fail(f'audit-4b: {off}')
        for (b, ref), row in audit_netlist.read(net)[0].items():
            v = setpos(sets, ref, set()) if row[0].upper() in ('POT', 'RHEOSTAT') and (not opt['--board'] or b in (opt['--board'], None)) else None
            if v is not None and knob_id(ref) in ids: prm[nm][knob_id(ref)] = num(v, f'--set {ref}', '0.5', lo=0, hi=1)
        if len(names) > 1: prm[nm]['config'] = names.index(nm)
    seen_cfg = set(prm) if opt['--config'] else {config_here(names, params)} if names else set(); out = [nm for nm in names if nm not in seen_cfg]
    def one(job, lv=levs):
        (nm, _, st), f, p = job
        return run_cmd([sys.executable, '-X', 'utf8', '-I', GMK, 'audit-4b', *a, *keep, '--set', st, '--f', f, '--levels', lv, '--params', json.dumps(p, separators=(',', ':')), *(['--json'] if want_json else []), *(['--allow-quiet'] if allow_quiet else [])], default_timeout=3600.0)
    print('# cmd: python3 -I ' + ' '.join(shlex.quote(x) for x in [os.path.relpath(GMK).replace('\\', '/'), 'audit-4b', *argv]))
    print(f'# netlist {net} sha256 {sha(net, 8)}'); print(dsp_stamp_line('.', opt['--decisions']), flush=True)
    jobs = [(c, f, prm[c[0]]) for c in cfgs for f in freqs]; bad, js = [], []
    print(f'audit-4b: {len(jobs)} runs{" + 1 negative control" if neg else ""}, {n_lev} level(s) each', file=sys.stderr, flush=True)
    with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as ex:
        ctrl = ex.submit(one, (cfgs[0], '1000' if '1000' in freqs else freqs[0], {**prm[cfgs[0][0]], 'output': prm[cfgs[0][0]].get('output', 0) + 1}), levs.split(',')[0]) if neg else None
        for (c, f, p), r in zip(jobs, ex.map(one, jobs)):
            print(f'--- config {c[0]}, {f} Hz: --set {c[2] or "-"}'); ls = r.stdout.splitlines()
            if want_json and ls and ls[-1].startswith('{'): js += [{'config': c[0], 'f': float(f), **x} for x in json.loads(ls.pop())['levels']]
            print('\n'.join(l for l in ls if not l.startswith(('# cmd:', '# netlist ', '# dsp ', '# took ', 'WARN configs:'))), flush=True)
            if r.returncode: bad.append(f'{c[0]} {f} Hz')
            if r.returncode and '=> SỬA' not in r.stdout: print(f'FAIL {c[0]} {f} Hz: {(r.stderr.strip().splitlines() or ["no output"])[-1][:300]}')
    if neg:
        r = ctrl.result(); seen = r.returncode == 1 and '=> SỬA' in r.stdout; g = re.search(r'Gain tuyệt đối B/A\s+(\S+) dB', r.stdout); nf = '1000' if '1000' in freqs else freqs[0]
        print(f'# diag negative control: config {cfgs[0][0]}, the product with Output +1 dB: ' + ('NOT rejected' if not seen else f'not conclusive: the product itself already fails at that config and {nf} Hz' if f'{cfgs[0][0]} {nf} Hz' in bad
              else f'rejected, as it must be (gain {g.group(1) if g else "?"} dB)'))
        if not seen: print('=> SỬA negative control: the product with Output +1 dB was not rejected, so this check sees nothing'); bad.append('negative control (the product with Output +1 dB was not rejected: this check sees nothing)')
    print(f'# took {time.time() - t0:.0f} s')      # freeze lists it
    if out and (want_json or bad): print(f'WARN configs: not in this evidence: {", ".join(out)}')
    if want_json: print(json.dumps(json_schema_v1('audit-4b', not bad, levels=js)))
    if bad: sys.exit('FAIL audit-4b: ' + '; '.join(bad))
    if not want_json: print(f'=> PASS audit-4b: {len(cfgs)} config(s) x {len(freqs)} frequencies x {n_lev} level(s)' + (', negative control rejected' if neg else '') + (f'; NOT IN THIS EVIDENCE: config {", ".join(out)}' if out else ''))


def cmd_audit_4b(a):
    """gmk.py audit-4b <net> --models lib --map m --in A[,B] --out C[,D] (--product <4b.wav[,...]> | --dsp <dir> [--params JSON] [--fs 48000] [--sec 1] [--vfs-in 1 --vfs-out 1])
                [--board B] [--set S] [--gnd 0V,GND] [--load A[,B]=24k] [--rs 150] [--temp C] [--f 1000] [--level 0 | --levels -20,0,15] [--null -60] [--sum] [--band 20000] [--json] [--allow-quiet]
                [--config "A=SET;B=SET"] [--f 30,1000,5000] [--neg]
    --config: the text given to `dk bridge` (--set = the defaults): every config x every --f in one run and one evidence file; pot_* and config of --params come from the product.
    --neg: also one negative control (the product with Output +1 dB must be rejected); its line is in the same file. A config of the product that is not covered is named.
    --rs/--load: the SAME source impedance / load as `dk emit` of the product (header line `// gmk dk circuit`); --dsp FAILs on a mismatch.
    A netlist with a transformer core: add a 20-50 Hz run at nominal level (core H2 lives there; 1 kHz levels cannot see it).
    --band HZ (default 20000, 0 = off): the null is judged on both signals through the same phase-linear low-pass (a sharper 4b anti-alias filter than the
    4a resampler is not a defect above the audible band); the full-band null is printed as a diagnostic. THD/aliasing is NOT filtered (gate alias test stays independent).
    --json: last output line = {"pass":bool,"levels":[{"level","null","thd"}]}
    Render 4a DK Oracle to WAV matching <4b.wav> sample rate and compare 4b vs 4a via ear --align --null + THD.
    --dsp: the product is rendered here through the plugin's own Engine (dsp/tools/diagnostics.Probe: Params.h controls,
    oversampling, Block), same sine and units as the Oracle (dBu -> V, 1.0 FS = 1 V); --params '{"drive":0,...}' sets controls."""
    if '--config' in a or '--neg' in a or '--f' in a[:-1] and ',' in a[a.index('--f') + 1]: return _audit_4b_suite(a)
    import json, shlex, tempfile, numpy as np
    orig_a = list(a); t0 = time.time()
    from scipy.io import wavfile
    from scipy.signal import resample_poly
    use_sum = '--sum' in a
    want_json = '--json' in a
    allow_quiet = '--allow-quiet' in a
    a = [x for x in a if x not in ('--sum', '--json', '--allow-quiet')]
    opt = {'--board': None, '--set': '', '--close': '', '--gnd': 'GND,0V', '--map': '', '--models': None, '--load': '',
           '--in': None, '--out': None, '--product': None, '--f': '1000', '--level': '0', '--levels': None, '--null': '-60',
           '--rs': '0', '--temp': '27', '--core': 'on', '--fit': '', '--linearize': '', '--ppc': 'auto', '--dsp': None, '--params': '{}', '--fs': '48000', '--sec': '1', '--vfs-in': None, '--vfs-out': None, '--band': '20000', '--decisions': None}
    take_opts(a, opt)
    if len(a) != 1 or not opt['--in'] or not opt['--out'] or bool(opt['--product']) == bool(opt['--dsp']): usage_exit(cmd_audit_4b.__doc__)
    if opt['--levels'] is not None: parse_levels(opt['--levels'])       # '' / abc / nan / 100 levels: FAIL now (an empty list used to fall back to --level silently, nan ran for minutes)
    else: parse_levels(opt['--level'], '--level', '0')
    num(opt['--f'], '--f', '1000', positive=True, hi=1e6); num(opt['--sec'], '--sec', '1', positive=True, hi=600); num(opt['--fs'], '--fs', '48000', positive=True, integer=True)
    num(opt['--null'], '--null', '-60'); num(opt['--band'], '--band', '20000', lo=0); num(opt['--rs'] or '0', '--rs', '150', lo=0)
    vb_ = bridge_vfs(opt['--dsp']) if opt['--dsp'] else (1.0, 1.0)      # 0.16.19: a bridge product states its own volts per full scale
    for k_, v_ in (('--vfs-in', vb_[0]), ('--vfs-out', vb_[1])): opt[k_] = opt[k_] if opt[k_] is not None else repr(v_)
    for k_ in ('--vfs-in', '--vfs-out'): num(opt[k_], k_, '1', positive=True)       # also the value read from CompModel.h
    opt['--params'] = params_json(opt['--params'])
    null_thr = float(opt['--null'])
    if null_thr > -60.0:
        sys.exit(f'FAIL audit-4b: --null {null_thr:g} > -60 dB forbidden (a looser null hides audible errors)')
    if opt['--linearize']:   # 0.16.24: it went to the Oracle, so product and reference were simplified alike and the null hid the error (JFET DI, P1=1, +6 dBu: -76 dB shown, -24 dB real)
        sys.exit('FAIL audit-4b: --linearize would simplify the Oracle too; leave it out (the product header already carries it, the Oracle must be the full circuit)')
    net = a[0]
    ids_, cfg_ = product_controls(opt['--dsp']) if opt['--dsp'] else ([], [])
    miss_ = pots_not_set(net, opt['--board'], opt['--set'], ids_)
    if miss_:   # 0.16.11: an unset POT defaults to 0.5 in the Oracle while the product may sit elsewhere (TS500 P2: 0.5 vs 1)
        sys.exit(f'FAIL audit-4b: POT {", ".join(miss_)} not in --set; state each position (the one the product is rendered with), e.g. --set {miss_[0]}=1')
    here = config_here(cfg_, json.loads(opt['--params'])) if cfg_ else None
    off_ = other_switches(net, opt['--board'], opt['--dsp'], here, parse_sets(opt['--set'])) if here else None
    if off_: sys.exit(f'FAIL audit-4b: {off_}')
    circ = dk_circuit_mismatch(opt['--dsp'], opt) if opt['--dsp'] else None
    if circ: sys.exit(f'FAIL audit-4b: Oracle circuit != product header ({circ}); pass the same --rs/--load/--temp as dk emit')
    levs = [l.strip() for l in (opt['--levels'] or opt['--level']).split(',') if l.strip()]
    f_sig = float(opt['--f'])
    sine = lambda lev_s, n, fs_: math.sqrt(2.0) * 0.7745966692414834 * 10.0 ** (float(lev_s) / 20.0) * np.sin(2.0 * math.pi * f_sig * np.arange(n) / fs_)
    lag = None
    td = tempfile.mkdtemp(prefix='gmk_4b_')
    bad_4b = False; lv_res = []
    try:
        vin, vout = float(opt['--vfs-in']), float(opt['--vfs-out'])   # volts per full scale at --in / --out (bridge: 1, 1)
        if opt['--dsp'] and os.path.isfile(os.path.join(opt['--dsp'], 'tests', 'render_wav.cpp')):
            # VDL SAT base: its own offline renderer (stdin/stdout f32), measurement=1 (no loudness reference gain),
            # latency = vdl::kLatencySamples read from the compiled source
            import importlib.util, json as _json
            dd = os.path.abspath(opt['--dsp']); spec = importlib.util.spec_from_file_location('vdl_cc', os.path.join(dd, 'tools', 'compiler.py'))
            cc_ = importlib.util.module_from_spec(spec); spec.loader.exec_module(cc_)
            rnd = cc_.compile_cpp(os.path.join(dd, 'tests', 'render_wav.cpp'), os.path.join(td, 'render'), [os.path.join(dd, 'source')])
            with open(os.path.join(td, 'lat.cpp'), 'w', encoding='utf-8') as _f:
                _f.write('#include "DspCore.h"\n#include <cstdio>\nint main(){std::printf("%d",vdl::kLatencySamples);}\n')
            r_lat = run_cmd([str(cc_.compile_cpp(os.path.join(td, 'lat.cpp'), os.path.join(td, 'lat'), [os.path.join(dd, 'source')]))], default_timeout=60.0, exit_on_error=True)
            L = int(r_lat.stdout)
            fs_p = int(opt['--fs']); n_p = int(round(float(opt['--sec']) * fs_p)); prods = []
            ctl = [f'{k}={v:g}' for k, v in {'measurement': 1, **_json.loads(opt['--params'])}.items()]
            pp_src = os.path.join(dd, 'tests', 'pots_probe.cpp')
            if os.path.isfile(pp_src):   # 0.16.32 TS-X8: the product states its pot positions; --set must match them (TS500 P1 0.5 vs 0.525886 hid 0.6 dB)
                r_pp = run_cmd([str(cc_.compile_cpp(pp_src, os.path.join(td, 'pots_probe'), [os.path.join(dd, 'source')])), *ctl], default_timeout=60.0, exit_on_error=True)
                if r_pp.returncode: sys.exit(f'FAIL audit-4b: tests/pots_probe rc {r_pp.returncode} (controls {ctl})')
                sets_ = parse_sets(opt['--set'])
                bad_p = []
                pots_ = [kv.split('=') for kv in r_pp.stdout.strip().rstrip(',').split(',')]
                try: whole = all(len(p_) == 2 and p_[0].strip() and math.isfinite(float(p_[1])) for p_ in pots_)      # one token that cannot be read = the list is not read
                except ValueError: whole = False
                if not whole: sys.exit(f'FAIL audit-4b: tests/pots_probe printed no NAME=position list ({r_pp.stdout.strip()[:80]!r})')
                used_p = set()
                for k_, v_ in pots_:
                    raw_ = setpos(sets_, k_, used_p)
                    try: given = float(raw_) if raw_ is not None else float('nan')
                    except ValueError: bad_p.append(f'POT {k_} not a number in --set (product renders at {k_}={float(v_):g})'); continue
                    if not math.isfinite(given): bad_p.append(f'POT {k_} not a number in --set (product renders at {k_}={float(v_):g})'); continue
                    if abs(given - float(v_)) > 1e-3: bad_p.append(f'POT {k_}: --set {given:g} but the product renders at {k_}={float(v_):.6f}')
                if bad_p: sys.exit('FAIL audit-4b: ' + '; '.join(bad_p) + f' (controls {ctl}; tests/pots_probe.cpp)')
                print(f'pots: product {r_pp.stdout.strip()} = --set (tol 1e-3)')
            else: print('pots: NOT CHECKED (no tests/pots_probe.cpp: the product does not state its pot positions; --set is trusted)')
            for idx, lev_s in enumerate(levs):
                x = (sine(lev_s, n_p + L, fs_p) / vin).astype('<f4')
                r_ = run_cmd([str(rnd), str(fs_p), *ctl], input=x.tobytes(), text=False, default_timeout=180.0, exit_on_error=True)
                if r_.returncode: sys.exit(f'FAIL audit-4b: SAT renderer rc {r_.returncode} (controls {ctl})')
                if len(r_.stdout) != 4 * (n_p + L): sys.exit(f'FAIL audit-4b: the SAT renderer gave {len(r_.stdout)} bytes for {n_p + L} samples of 4 (cut output)')
                prods.append(os.path.join(td, f'product_4b_{idx}.wav')); wavfile.write(prods[-1], fs_p, np.frombuffer(r_.stdout, '<f4')[L:] * vout)
            print(f'product: {opt["--dsp"]} SAT renderer @ {fs_p} Hz, latency {L} samples removed, controls {ctl}, V/FS in {vin:g} out {vout:g}'); lag = 0
        elif opt['--dsp']:                  # render the product here: no hand-written harness, no stimulus mismatch
            import importlib.util, json as _json
            dg = os.path.join(os.path.abspath(opt['--dsp']), 'tools', 'diagnostics.py')
            if not os.path.isfile(dg): sys.exit(f'FAIL audit-4b: {dg} not found (--dsp = the VDL base folder of the product)')
            spec = importlib.util.spec_from_file_location('vdl_diag', dg); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            fs_p = int(opt['--fs']); n_p = int(round(float(opt['--sec']) * fs_p)); prods = []
            pr = mod.Probe(os.path.dirname(os.path.dirname(dg)), _json.loads(opt['--params']))
            try:
                for idx, lev_s in enumerate(levs):             # the Engine's reported latency (PDC) is removed: lag 0
                    h = pr.create(float(fs_p)); L = pr.lib.probeLatency(h)
                    y = pr.process(h, (sine(lev_s, n_p + L, fs_p) / vin).astype(np.float32)[:, None])[L:, 0]; pr.free(h)
                    if len(y) != n_p: sys.exit(f'FAIL audit-4b: the Engine gave {len(y)} of {n_p} samples')
                    prods.append(os.path.join(td, f'product_4b_{idx}.wav')); wavfile.write(prods[-1], fs_p, y * vout)
                print(f'product: {opt["--dsp"]} Engine @ {fs_p} Hz, latency {L} samples removed, controls {pr.settings}'); lag = 0
            finally:
                pr.close()
        else:
            prods = [p.strip() for p in opt['--product'].split(',') if p.strip()]
        if len(prods) != len(levs):
            sys.exit(f'FAIL audit-4b: {len(prods)} --product files != {len(levs)} levels')
        for prod_wav in prods:
            if not os.path.isfile(prod_wav): sys.exit(f'FAIL product wav not found: {prod_wav}')
        S = dk_setup(net, opt)
        if S['unsup']:
            sys.exit(f'FAIL audit-4b: unsupported elements in Oracle: {S["unsup"]}')
        rel_gmk = os.path.relpath(GMK).replace('\\', '/')
        print('# cmd: python3 -I ' + ' '.join(shlex.quote(x) for x in [rel_gmk, 'audit-4b', *orig_a]))
        print(f'# netlist {net} sha256 {sha(net, 8)}')
        print(dsp_stamp_line('.', opt['--decisions']))
        print(f'Oracle config: board {opt["--board"]} | --set {opt["--set"] or "-"} | --load {opt["--load"] or "-"} | --rs {float(opt["--rs"] or 0):g} | --close {opt["--close"] or "-"} | core {opt["--core"]} | product controls {opt["--params"]}')   # L38b/#74/#77: the switch/DG412 state is part of every result
        for idx, (prod_wav, lev_s) in enumerate(zip(prods, levs)):
            fs, x_prod = wavfile.read(prod_wav)
            n_spl = len(x_prod)
            if not n_spl or not np.all(np.isfinite(x_prod)): sys.exit(f'FAIL audit-4b: the product output at {lev_s} dBu is empty or holds NaN/inf')
            if x_prod.dtype.kind == 'f':
                _clamp_thr = 16.0 * vout
                _n_clamp = int(np.sum(np.abs(np.asarray(x_prod, dtype=float)) >= _clamp_thr - 1e-5))
                if _n_clamp:
                    _vfs_note = f', i.e. ±16 * vfs-out {vout:g}' if vout != 1.0 else ''
                    print(f'WARN audit-4b: product output hits ±{_clamp_thr:g} clamp ({_n_clamp} sample(s) >= ±{_clamp_thr:g}{_vfs_note})')
            S['model'].set_fs(float(fs) * ORACLE_OS)             # alias-free reference: 16x, then band-limited to fs
            y_4a = resample_poly(S['model'].run(sine(lev_s, n_spl * ORACLE_OS, fs * ORACLE_OS)), 1, ORACLE_OS)
            if not getattr(S['model'], 'dc_ok', True) or S['model'].stats.get('fail', 0) > 0:
                sys.exit(f'FAIL audit-4b: Oracle failed to converge (dc_ok={getattr(S["model"], "dc_ok", None)}, newton_fails={S["model"].stats.get("fail", 0)})')
            if not np.all(np.isfinite(y_4a)): sys.exit(f'FAIL audit-4b: the Oracle output at {lev_s} dBu holds NaN/inf')
            if np.sqrt(np.mean(y_4a ** 2)) < 1e-6 * 0.7745966692414834 * 10.0 ** (float(lev_s) / 20.0):
                sys.exit('FAIL audit-4b: no signal at --out in the Oracle (switch in MUTE/OFF, or a differential output on one leg: --out A,B)')
            w4a = os.path.join(td, f'oracle_4a_{idx}.wav')
            wavfile.write(w4a, int(fs), y_4a.astype(np.float32))
            print(f'=== 4B vs 4A ORACLE ({n_spl} samples @ {fs} Hz, {f_sig:g} Hz @ {lev_s} dBu, Oracle {ORACLE_OS}x) ===')
            ear_args = [w4a, prod_wav] + (['--lag', str(lag)] if lag is not None else ['--align']) + ['--abs-gain', '--no-fr', '--null', opt['--null']] + (['--sum'] if use_sum else [])
            band = float(opt['--band'])
            if 0 < band < 0.49 * fs:
                from scipy.signal import firwin, oaconvolve
                hlp = firwin(1025, band, fs=fs)                       # linear phase; mode='same' removes the 512-sample delay
                def _lp(x):
                    x = np.asarray(x, dtype=float)
                    if x.dtype.kind == 'i': x = x / float(np.iinfo(np.asarray(x_prod).dtype).max)
                    return oaconvolve(x, hlp, mode='same', axes=0)
                import contextlib, io
                _buf = io.StringIO()
                with contextlib.redirect_stdout(_buf): cmd_ear(ear_args)
                print('--- full-band null (diagnostic, not gated) ---')
                for _l in _buf.getvalue().splitlines(): print('# diag ' + _l.replace('=>', 'verdict').replace('FAIL', 'over'))   # keeps the evidence verdict reader (=> SỬA / FAIL) on the gated lines only
                w4a_b, prod_b = w4a[:-4] + '_lp.wav', prod_wav[:-4] + '_lp.wav'
                wavfile.write(w4a_b, int(fs), _lp(y_4a).astype(np.float32))
                xp = np.asarray(x_prod, dtype=float) / (float(np.iinfo(x_prod.dtype).max) if x_prod.dtype.kind == 'i' else 1.0)
                wavfile.write(prod_b, int(fs), oaconvolve(xp, hlp, mode='same', axes=0).astype(np.float32))
                print(f'--- null band-limited to {band:g} Hz (gated) ---')
                v_null = cmd_ear([w4a_b, prod_b] + ear_args[2:])
            else:
                v_null = cmd_ear(ear_args)
            print('--- THD (4a vs 4b) ---')
            v_thd = cmd_ear(['--thd', '--band', str(band), w4a, prod_wav])
            if v_thd == 'BỎ QUA':
                loud = loudest(*(harmonics(x_, r_)[1] for r_, x_ in (wav(w4a), wav(prod_wav))))
                print(bo_qua_note(lev_s, loud)); v_thd = 'PASS' if loud else v_thd
            for w_ in S['model'].drive_warn(): print(w_)
            lv_res.append({'level': lev_s, 'null': v_null, 'thd': v_thd})
            if 'SỬA' in (v_null, v_thd):
                bad_4b = True
    finally:
        shutil.rmtree(td, ignore_errors=True)
    print(f'# took {time.time() - t0:.0f} s')      # freeze lists it
    if len(cfg_) > 1: print(f'WARN configs: the product has {", ".join(cfg_)}; this run covers {here} only (not {", ".join(c for c in cfg_ if c != here)}): --config "A=..;B=.." covers all')
    all_bo_qua = (not allow_quiet) and bool(lv_res) and all(r['thd'] == 'BỎ QUA' for r in lv_res)
    if want_json:
        import json
        extra = {'inconclusive': True} if all_bo_qua else {}
        print(json.dumps(json_schema_v1('audit-4b', (not bad_4b) and (not all_bo_qua), levels=lv_res, **extra)))
    if bad_4b and opt['--dsp'] and f_sig >= 3000:      # 0.16.25
        print('Hint: if gain and every H row above are BỎ QUA, what fails is alias of a lone sine. Up to the working level it must pass (raise --os); above it (overload) os-pick decides, on music: run this frequency up to the working level and give os-pick the overload level')
    if bad_4b:                              # gate: 4b must not need a fix vs the 4a Oracle (rc != 0 for scripts/CI)
        sys.exit('FAIL audit-4b: 4b product differs from 4a Oracle above the ear thresholds (verdict SỬA)')
    if all_bo_qua:                          # fail-closed: 0 levels exercised audible harmonics
        sys.exit('FAIL audit-4b: all levels returned THD BỎ QUA (0 harmonics above hearing threshold — inconclusive, NOT a PASS; supply at least one drive level that excites harmonics above hearing threshold)')
