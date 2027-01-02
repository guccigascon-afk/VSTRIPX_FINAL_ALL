"""gmk.dk.cli — cmd_dk, dk_nl, and dk_verify_cpp entry points."""
import cmath, math, os, re, shutil, sys, time
from gmk.core import (
    ngspice_bin, json_schema_v1, usage_exit, A0, EXIT_TOOL_ERROR, GBW, GMIN, GMK, HERE, RW, VERSION,
    build_cpp, dsp_stamp_line, is_generated_dk_header, is_partitioned_header, parse_dk_circuit_line,
    find_ledger, gate_cfg, read_text, setpos, register_opamps_from_lib, register_opamps_from_spec, rel_or_abs, run_cmd, sha,
)
from gmk.ear import align, shift
from gmk.spice import _harm_ok, _harm_res_dbc, fixtures, gr_measure, heat_warn, lib_tags
from gmk.ac import elaborate, op_poles, reach, solve
import audit_netlist, check_sync
from gmk.inputs import levels as _levels, num as _num, take_opts, table_vin as _table_vin, fail as _fail

from gmk.dk.common import grid_bias_warn, per_auto, thd_pct, _merge_cfgs_set
from gmk.dk.setup import dk_setup, dk_sweep
from gmk.dk.emit import dk_emit
from gmk.dk.bridge import dk_bridge
from gmk.dk.partition import dk_partition
from gmk.dk.regen import dk_regen, header_fields

def op_solve(net, opt):
    """dk op --solve P2:TP4=3.0 | P2:C,E=6 : the position of a trimmer or pot that puts a node (or the difference of two) at a voltage. Leaves it in opt['--set'], so that dk op goes on with it."""
    bad = f'dk op --solve {opt["--solve"]}: '; m_ = re.fullmatch(r'([^:=,]+):([^:=,]+)(?:,([^:=,]+))?=([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)', opt['--solve'])
    if not m_: _fail(bad + 'write P2:NODE=V or P2:NODE1,NODE2=V, for example P2:TP4=3.0')
    knob, hi, lo, want = m_[1], m_[2], m_[3], float(m_[4]); rows = {r: row for (b, r), row in audit_netlist.read(net)[0].items() if not opt['--board'] or b in (opt['--board'], None)}
    parts = [r for r, row in rows.items() if row[0].upper() in ('POT', 'TRIMMER', 'RHEOSTAT') and setpos({knob: '0'}, r, set()) is not None]
    if not parts: _fail(bad + f'{knob} is no POT, TRIMMER or RHEOSTAT of this netlist')
    locked = [f'{r} {rows[r][1]}' for r in parts if '@' in rows[r][1]]
    if locked: _fail(bad + f'{", ".join(locked)} is locked in the netlist: take the @ part away first')
    also = [kv for kv in opt['--set'].split(',') if '=' in kv and kv.split('=', 1)[0] != knob and any(setpos({kv.split('=', 1)[0]: ''}, r, set()) is not None for r in parts)]
    if also: _fail(bad + f'--set {",".join(also)} holds {" and ".join(parts)} as well: name the part once, in --solve only')
    base = ','.join(kv for kv in opt['--set'].split(',') if kv and kv.split('=', 1)[0] != knob); lost = []

    def off(x):
        S = dk_setup(net, {**opt, '--set': f'{base},{knob}={x:.6f}'.lstrip(',')}, prune_dead=False); nd = S['m']['nodes']; gnd = opt['--gnd'].split(',')
        for n in (hi, lo):
            if n and n not in nd and n not in gnd: _fail(bad + f'{n} is no node that dk solves')
        v, ok = S['model'].dc(); volt = lambda n: 0.0 if not n or n in gnd else float(v[S['ix'](n)])
        if not ok: lost.append(f'{x:.3g}'); return None
        return volt(hi) - volt(lo) - want
    grid = [(x, off(x)) for x in [k / 16 for k in range(17)]]; grid = [p for p in grid if p[1] is not None]
    if not grid: _fail(bad + 'no position has an operating point')
    near = min(grid, key=lambda p: abs(p[1])); cross = [(p, q) for p, q in zip(grid, grid[1:]) if (p[1] <= 0) != (q[1] <= 0)]; name = hi + (f' - {lo}' if lo else '')
    if not cross and abs(near[1]) > 1e-4:
        vs_ = [p[1] + want for p in grid]; print(f'FAIL {bad}{name} reaches {min(vs_):.4g} .. {max(vs_):.4g} V' + (f' (no operating point at {", ".join(lost)})' if lost else ''), file=sys.stderr); sys.exit(1)
    found = []
    for (a, fa), (b, fb) in cross:
        for _ in range(40):
            if min(abs(fa), abs(fb)) < 1e-5 or b - a < 2e-6: break
            x = min(max(a + (b - a) * fa / (fa - fb), a + 0.05 * (b - a)), b - 0.05 * (b - a)); f = off(x)
            if f is None: break
            if (f <= 0) == (fa <= 0): a, fa = x, f
            else: b, fb = x, f
        found.append((a, fa) if abs(fa) <= abs(fb) else (b, fb))
    x, err = found[0] if found else near
    if abs(err) > 1e-3: print(f'FAIL {bad}{name} jumps over {want:g} V near {knob}={x:.4f}: closest {err + want:.4g} V', file=sys.stderr); sys.exit(1)
    opt['--set'] = f'{base},{knob}={x:.6f}'.lstrip(','); lock = [f'{r} {rows[r][1]}@{check_sync.si(rows[r][1]) * round(x, 6):.6g}' for r in parts]
    print(f'# solve: {name} = {want:g} V\n=> --set {knob}={x:.6f}   (no knob of the product: write {", ".join(lock)} in the netlist)')
    if len(found) > 1: print('# WARN more than one position gives this voltage: ' + ', '.join(f'{p[0]:.4f}' for p in found) + '; the first is used')


def cmd_dk(a):
    """gmk.py dk fr|ir <net> --in N[,M] --out N[,M] [--map sync_map.tsv] [--board B] [--set ..] [--close ..] [--gnd 0V,V+,V-]
         [--fs 48000] [--os 1] [--f 10:20000:240] [--n 65536] [--csv f.csv] [--wav ir.wav] [--models lib] [--opamp NAME[:1|2],...]
    fr: H(e^jw) of the DK state space (the recursion the plugin runs), checked against gmk ac at the bilinear-warped
        frequency (independent stamping). ir: impulse through the time-domain recursion, FFT -> csv (tail must decay)."""
    import numpy as np, dk_engine as dk
    if a and a[0] in ('op', 'thd', 'match', 'fit', 'emit', 'gr', 'verify-cpp', 'bridge', 'partition', 'regen'): return dk_nl(a)
    if a and a[0] == 'sensitivity': from gmk.dk.sensitivity import main; return main(a[1:])
    if len(a) < 2 or a[0] not in ('fr', 'ir'): usage_exit(cmd_dk.__doc__)
    mode, a = a[0], list(a[1:])
    opt = {'--in': None, '--out': None, '--board': None, '--set': '', '--close': '', '--gnd': '0V,V+,V-', '--map': None,
           '--fs': '48000', '--os': '1', '--f': '10:20000:240', '--n': '65536', '--csv': None, '--wav': None, '--opamp': '', '--models': None}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1 or not opt['--in'] or not opt['--out']: usage_exit(cmd_dk.__doc__)
    if opt['--models']: register_opamps_from_lib(opt['--models'])
    if opt['--opamp']: register_opamps_from_spec(opt['--opamp'])
    net = a[0]; sets = dict(kv.split('=', 1) for kv in opt['--set'].split(',') if kv); gnd = set(opt['--gnd'].split(','))
    pair = lambda x: (x.split(',') + [None])[:2]
    src, dst = pair(opt['--in']), pair(opt['--out'])
    fx = fixtures([p for p in opt['--map'].split(',') if p])[0] if opt['--map'] is not None else None
    el, open_, notes = elaborate(net, opt['--board'], sets, [c for c in opt['--close'].split(',') if c], gnd, fx)
    if open_:
        has_vca_ota = any(o.split()[1].upper() in ('VCA', 'OTA') for o in open_)
        if has_vca_ota and opt['--models'] and os.path.isfile(opt['--models']):
            cards_dk = dk.parse_models(opt['--models'])
            rows_dk = {r: v for (b, r), v in audit_netlist.read(net)[0].items() if not opt['--board'] or b in (opt['--board'], None)}
            op_opt = dict(opt)
            op_opt['--f'] = '1000'
            op_opt.setdefault('--ppc', 'auto')
            if op_opt['--map'] is None: op_opt['--map'] = ''
            for k_def, v_def in (('--load', ''), ('--rs', '0'), ('--core', 'on'), ('--fit', ''), ('--linearize', '')):
                op_opt.setdefault(k_def, v_def)
            S_op = dk_setup(net, op_opt, prune_dead=False)
            x_op, ok_op = S_op['model'].dc()
            if ok_op:
                ix_op = S_op['ix']
                v_op = lambda nd_: float(x_op[ix_op(nd_)]) if ix_op(nd_) >= 0 else 0.0
                kept_open = []
                for o in open_:
                    ref_o, typ_o = o.split()[:2]
                    typ_u = typ_o.upper()
                    val_o, pins_o = rows_dk[ref_o][1], {k: v for k, v in rows_dk[ref_o][2].items() if v != '-'}
                    if typ_u == 'VCA' and {'IN', 'OUT'} <= set(pins_o) and ('ECP' in pins_o or 'EC' in pins_o) and val_o.upper() in cards_dk:
                        _, p_ = cards_dk[val_o.upper()]
                        ec_mv = float(p_.get('EC_MV', dk.VCA_DEF['EC_MV']))
                        r_in = float(p_.get('R_IN', dk.VCA_DEF['R_IN']))
                        i_max = float(p_.get('I_MAX', dk.VCA_DEF['I_MAX']))
                        ng_ = pins_o.get('GND', '0V')
                        v_ec = v_op(pins_o.get('ECP') or pins_o['EC']) - v_op(pins_o.get('ECN', '0V'))
                        v_in = v_op(pins_o['IN']) - v_op(ng_)
                        alpha = math.log(10.0) / (20.0 * ec_mv)
                        gain = math.exp(max(-10.0, min(10.0, alpha * v_ec)))
                        g_in = 1.0 / max(r_in, 1e-6)
                        if i_max > 0.0:
                            th_ = math.tanh(-(v_in * g_in) * gain / i_max)
                            sech2 = 1.0 - th_ * th_
                        else:
                            sech2 = 1.0
                        g_m = g_in * gain * sech2
                        el.append(('VCA', ref_o, pins_o['IN'], pins_o['OUT'], ng_, g_in, g_m))
                    elif typ_u == 'OTA' and {'IP', 'IM', 'IABC', 'OUT'} <= set(pins_o) and val_o.upper() in cards_dk:
                        _, p_ = cards_dk[val_o.upper()]
                        vt_o = float(p_.get('VT_OTA', dk.OTA_DEF['VT_OTA']))
                        is_abc = float(p_.get('IS_ABC', dk.OTA_DEF['IS_ABC']))
                        n_abc = float(p_.get('N_ABC', dk.OTA_DEF['N_ABC']))
                        ng_ = pins_o.get('GND', '0V')
                        v_ab = v_op(pins_o['IABC']) - v_op(pins_o.get('VEE', '0V'))
                        i_abc = max(0.0, is_abc * (math.exp(min(v_ab / (n_abc * dk.VT), 200.0)) - 1.0))
                        v_diff = v_op(pins_o['IP']) - v_op(pins_o['IM'])
                        t_ = math.tanh(max(-50.0, min(50.0, v_diff / (2.0 * vt_o))))
                        g_m = (i_abc / max(2.0 * vt_o, 1e-6)) * (1.0 - t_ * t_)
                        el.append(('OTA', ref_o, pins_o['IP'], pins_o['IM'], pins_o['OUT'], ng_, g_m))
                    else:
                        kept_open.append(o)
                open_ = kept_open
    if not any(n in reach(el, src, gnd) for n in dst if n and n not in gnd):
        sys.exit(f'FAIL --out {opt["--out"]} is not reached from --in {opt["--in"]} through modelled parts (see gmk ac)')
    fs = float(opt['--fs']) * int(opt['--os']); op_pole, cards_ = op_poles(net, opt['--board'], opt['--models'])
    m = dk.build(el, src, dst, gnd, A0, GBW, GMIN, RW, op_pole=op_pole); ss = dk.discretize(m, fs)
    f0, f1, n = opt['--f'].split(':'); f0, f1, n = float(f0), min(float(f1), 0.499 * fs), int(n)
    if n < 1: sys.exit('FAIL --f N must be >= 1')
    freqs = [f0] if n == 1 else [f0 * (f1 / f0) ** (i / (n - 1)) for i in range(n)]
    Hz = dk.fr_z(ss, freqs)
    Ha, _ = solve(el, src, dst, dk.warp(freqs, fs), gnd, op_pole)
    dev = max(abs(20 * math.log10(max(abs(x), 1e-30) / max(abs(y), 1e-30))) for x, y in zip(Hz, Ha))
    dph = max(abs((math.degrees(cmath.phase(x / y)) + 180) % 360 - 180) if (abs(x) > 1e-30 and abs(y) > 1e-30) else 0.0 for x, y in zip(Hz, Ha))
    head = [f'# gmk {VERSION} dk {mode} | netlist {net} sha256 {sha(net, 8)} | board {opt["--board"] or "-"} | set {opt["--set"] or "-"}'
            f' | close {opt["--close"] or "-"} | map {opt["--map"] or "-"}',
            f'# in {opt["--in"]} out {opt["--out"]} | fs {fs:g} (os {opt["--os"]}) | states {ss["n"]} | cond {ss["cond"]:.2e} | '
            f'spectral radius {ss["rho"]:.9f} | op-amp A0 {A0:g} GBW {GBW:g}{cards_}',
            f'# check vs gmk ac at bilinear-warped f: max {dev:.2e} dB, {dph:.2e} deg ({"PASS" if dev < 1e-6 and dph < 1e-4 else "FAIL"} < 1e-6 dB)',
            f'# OPEN (not modelled): {", ".join(open_) or "-"}']
    if ss['rho'] > 1 + 1e-9: head.append('# FAIL unstable: spectral radius > 1')
    fl = dk.dc_floating(el, [[src[0], src[1] or None]], gnd)
    if fl: head.append('# floating at DC (common mode held by GMIN only): ' + ' | '.join(' '.join(g) for g in fl))
    if ss['cond'] > 1e13: head.append(f'# WARN equilibrated cond {ss["cond"]:.1e} > 1e13: float64 margin thin')
    if mode == 'fr':
        rows = [f'{f:.6g},{20 * math.log10(max(abs(h), 1e-30)):.6f},{math.degrees(cmath.phase(h)):.4f}' for f, h in zip(freqs, Hz)]
    else:
        N = int(opt['--n']); u = np.zeros(N); u[0] = 0.01           # impulse at -40 dBFS (linear: level-free)
        y = dk.simulate(ss, u) / 0.01
        tail = 10 * math.log10(max(float(np.sum(y[-N // 10:] ** 2)), 1e-300) / max(float(np.sum(y ** 2)), 1e-300))
        Y = np.fft.rfft(y); fb = np.fft.rfftfreq(N, 1 / fs)
        Hi = np.interp(np.log(freqs), np.log(fb[1:]), np.abs(Y[1:]))
        di = max(abs(20 * math.log10(max(x, 1e-30) / max(abs(h), 1e-30))) for x, h in zip(Hi, Hz))
        head.append(f'# impulse N {N}: tail energy {tail:.1f} dB, FFT vs H(z) max {di:.2e} dB'
                    + (' (tail not decayed: use dk fr)' if tail > -100 else ''))
        rows = [f'{f:.6g},{20 * math.log10(max(x, 1e-30)):.6f}' for f, x in zip(freqs, Hi)]
        if opt['--wav']:
            from scipy.io import wavfile
            wavfile.write(opt['--wav'], int(fs), (y * 0.01).astype(np.float32))
    txt = '\n'.join(head + ['f_hz,db,deg' if mode == 'fr' else 'f_hz,db'] + rows) + '\n'
    if opt['--csv']:
        with open(opt['--csv'], 'w', encoding='utf-8') as fh: fh.write(txt)
    print('\n'.join(head) + (f'\n-> {opt["--csv"]}' if opt['--csv'] else ''))
    if not opt['--csv']: print(txt[txt.index('f_hz'):], end='')
    if dev >= 1e-6 or dph >= 1e-4 or ss['rho'] > 1 + 1e-9: sys.exit(1)


def dk_nl(a):
    """gmk.py dk op|thd|fit|match|emit|verify-cpp|bridge|partition|regen|gr ...  (non-linear DK; README)
      dk emit       <net> --models lib --in A,B --out C,D --outdir DIR [--name gear] [--os 2] [--temp C] [--config ...] [--table ...] [--no-sym-fold]
      dk verify-cpp <net> --models lib --in A,B --out C,D --outdir DIR [--oracle-spice] [--os 4] [--config ...] [--null-freqs 1000,5000,15000]
                    (null judged at --f AND every --null-freqs tone, one verdict per config = the worst tone)
                    in a Project whose Gate names a `dk bridge` header, leave out --outdir: it tests that header, as it ships (this is the release evidence)
      dk bridge     <net> --models lib --in A,B --out C,D --outdir dsp [--name gear] [--os 2|4|6|8] [--os-max 2|4|6|8] [--os-config NAME=2,NAME=4] [--inner-steps 0..8] [--temp C] [--stereo-link [NODE[,REF]]] [--stereo-link-det peak|none] [--vfs-in V] [--vfs-out V] [--config ...] [--no-sym-fold]
      dk partition  <net> --models lib --in A,B --out C,D --cut N1,N2 [--cut-check fail|warn|off] --outdir DIR [--table ...] [--no-sym-fold]
      dk regen <dsp folder | x_dk.h>        rebuild a generated DSP from its own header after a value changed; before/after numbers
      dk match <models.lib> <out.lib>       model cards reduced to what dk implements (for the ngspice twin run)
      dk op  <net> --models lib [--map m] [--set ..] [--gnd GND,0V] [--print N1,N2] [--opamp NAME[:1|2|4],...]      without --print: every net, `node,volts`
             [--solve P2:TP4=3.0 | P2:C,E=6]      the position of trimmer P2 that puts node TP4 (or C minus E) at that voltage; prints the --set and the value to lock it with
      dk thd <net> --models lib [--map m] [--set ..] [--load A,B=24k] [--rs 150] --in A,B --out C,D [--f 1000] [--levels 0,10,20]
             [--at N1,N2] [--per 30] [--ana 10] [--ppc auto] [--core off] [--csv f.csv]
             --at: level measured at those nodes (e.g. a transformer primary); csv adds thd_pct
      dk fit <net> ... --param T1_SAT --target target.csv   one named core parameter, bisection on the FIT row (first row),
             the other rows are the check; prints `ear` verdict lines; writes --csv (in_dbu,thd_pct) for `gmk ear`
      dk fit <net> --map m --xfmr T1 --spec "1% 0dBu 30Hz rs=600 rl=10k" [--spec ...] --src ID     T1_SAT from the distortion line of the datasheet: builds the test circuit itself
             (source, rs, T1 with the ratio of the netlist and LM, DCR, K of the map, rl), fits the first --spec, checks the others, prints the sync_map row. Level = across the primary;
             0dBm@600 = 0 dBm in 600 ohm; `<1%` = a limit; several windings: as wired in the netlist, or pri=series|parallel|P1, sec=series|parallel|S1
      dk fit <net> --map m --xfmr T1 --fr curve.csv --spec "rs=600 rl=6k pri=series sec=parallel [ref=1k] [tol=0.5]" --src ID     T1_LM, T1_K (leakage), T1_C (winding capacitance, F across each
             S winding) from the response graph of the maker (`f_hz,db` lines); a part the curve does not determine comes out as a BOUND.
             Several graphs (other loads): --fr a.csv --spec .. --fr b.csv --spec .., one transformer for all; that is what tells leakage from capacitance. Run it before the --spec with the distortion line"""
    _raw_a = list(a)
    import numpy as np, dk_engine as dk
    mode, a = a[0], list(a[1:])
    if mode == 'regen': return dk_regen(a)
    if '--help' in a or '-h' in a:
        print(dk_nl.__doc__)
        sys.exit(0)
    _or_sp = '--oracle-spice' in a
    _or_mono = '--oracle-monolithic' in a
    _want_json = '--json' in a
    _no_sym_fold = '--no-sym-fold' in a
    a = [x for x in a if x not in ('--oracle-spice', '--oracle-monolithic', '--json', '--no-sym-fold')]
    if mode == 'match':
        if len(a) != 2: usage_exit(dk_nl.__doc__)
        cards = dk.parse_models(a[0]); tg = lib_tags(a[0]); out = [f'* gmk {VERSION} dk match | from {a[0]} sha256 {sha(a[0], 8)} | parameters dk implements only']
        for name, (kind, p) in cards.items():
            if kind not in ('npn', 'pnp', 'd', 'njf', 'pjf', 'nmos', 'pmos', 'triode', 'opamp', 'opto', 'vca', 'ota', 'pentode'): out.append(f'* {name} {kind}: not implemented in dk'); continue
            card, dropped = dk.matched_card(name, kind, p)
            out += ([tg[name]['line']] if tg.get(name, {}).get('line') else []) + [f'* {name} dropped (axis b): {" ".join(dropped) or "-"}', card]
        with open(a[1], 'w', encoding='utf-8') as fh: fh.write('\n'.join(out) + '\n')
        print('\n'.join(l for l in out if l.startswith('*'))); return
    opt = {'--board': None, '--set': '', '--close': '', '--gnd': 'GND,0V', '--map': '', '--models': None, '--load': '', '--in': None,
           '--out': None, '--f': '1000', '--levels': '0', '--per': 'auto', '--ana': '10', '--ppc': 'auto', '--csv': None, '--print': '', '--solve': '',
           '--rs': '0', '--core': 'on', '--at': '', '--linearize': '', '--param': None, '--target': None, '--fit': '', '--config': '', '--outdir': None, '--name': 'gear', '--table': '', '--table-fs': '', '--table-vin': '', '--opamp': '',
           '--lo': '-30', '--hi': '0', '--pre': '0.05', '--atk': '0.2', '--rel': '0.5', '--fs': '48000', '--os': None, '--os-max': None, '--os-config': '', '--inner-steps': '0', '--temp': '27', '--stereo-link': '', '--stereo-link-det': 'peak', '--level': '0', '--dur': '0.05', '--bench-sec': '0.5', '--oracle-wav': None, '--cut': '', '--cut-check': 'fail', '--cut-load': 'on', '--linearize-stage1': '', '--null': '-60', '--test-pots': '', '--names': '', '--knob-report': '', '--vfs-in': None, '--vfs-out': '1', '--test-freqs': '50,1000,15000', '--null-freqs': '1000,5000,15000', '--decisions': None}
    if '--stereo-link' in a:
        _si = a.index('--stereo-link')
        if _si + 1 >= len(a) or a[_si + 1].startswith('-'):
            a[_si:_si + 1] = ['--stereo-link', '1']
    xf = None
    if mode == 'fit' and '--xfmr' in a:                    # --spec may be given several times
        sp_, fr_ = [], []; o_ = {'--xfmr': None, '--src': None}; take_opts(a, o_)
        while '--spec' in a: q_ = {'--spec': None}; take_opts(a, q_); sp_.append(q_['--spec'])
        while '--fr' in a: q_ = {'--fr': None}; take_opts(a, q_); fr_.append(q_['--fr'])
        xf = (o_['--xfmr'], sp_, o_['--src'])
    take_opts(a, opt)
    opt['--no-sym-fold'] = _no_sym_fold; opt['_raw_a'] = _raw_a
    if opt['--opamp']: register_opamps_from_spec(opt['--opamp'])
    try:
        _temp_c = float(opt['--temp'] if opt.get('--temp') not in (None, '') else 27.0)
    except ValueError:
        sys.exit(f'FAIL dk {mode} --temp must be a number in C (> -273.15), got {opt.get("--temp")!r}')
    if not __import__('math').isfinite(_temp_c) or _temp_c <= -273.15:
        sys.exit(f'FAIL dk {mode} --temp must be finite and > -273.15 C, got {opt.get("--temp")!r}')
    if len(a) != 1: usage_exit(dk_nl.__doc__)
    net = a[0]
    if xf:
        from gmk.dk.xfmr_spec import fit_xfmr, fit_xfmr_fr
        return fit_xfmr_fr(net, opt, xf[0], fr_, *xf[1:]) if fr_ else fit_xfmr(net, opt, *xf)
    if mode == 'thd': _levels(opt['--levels'])                            # '' / abc / nan / 100 levels: one FAIL line before any simulation
    if mode == 'verify-cpp':                                             # a bad number here used to surface as a traceback after the emit + g++ steps
        for k_, ex_, kw_ in (('--level', '0', {}), ('--f', '1000', {'positive': True}), ('--dur', '0.05', {'positive': True}), ('--bench-sec', '0.5', {'positive': True}),
                             ('--fs', '48000', {'positive': True}), ('--os', '4', {'positive': True, 'integer': True}), ('--null', '-60', {})):
            if opt.get(k_): _num(opt[k_], k_, ex_, **kw_)
        _null_freqs(opt.get('--null-freqs'))                             # V1: a bad list is one FAIL line, not a traceback after g++
    if opt.get('--table-vin') and mode not in ('emit', 'partition', 'bridge'):
        print(f'WARN dk {mode}: --table-vin is only used by emit/partition with --table (ignored here)', file=sys.stderr)
    elif opt.get('--table-vin') and mode in ('emit', 'partition', 'bridge') and not opt.get('--table'):
        print(f'WARN dk {mode}: --table-vin has no effect without --table (ignored)', file=sys.stderr)
    if opt.get('--table-vin') and mode in ('emit', 'partition', 'bridge'):         # P1: bad spec = one FAIL line before any simulation
        _, per_vin = _table_vin(opt['--table-vin'])
        if per_vin and (mode == 'emit' or (mode == 'bridge' and not opt.get('--cut'))):
            _fail(f'--table-vin {opt["--table-vin"]!r}: per-stage S<n>=<vin> items need dk partition / dk bridge --cut (this circuit has no stages); give one number, e.g. --table-vin 0.8')
    if mode == 'partition':
        opt['--oracle-monolithic'] = _or_mono
        opt['--json'] = _want_json
        return dk_partition(net, opt)
    if opt['--solve'] and mode != 'op': _fail(f'dk {mode}: --solve belongs to dk op')
    if mode == 'op':
        if opt['--solve']: op_solve(net, opt)
        S = dk_setup(net, opt, prune_dead=False); x, ok = S['model'].dc()
        print('\n'.join(S['head'])); print(f'# op {"converged" if ok else "FAIL not converged"} | equilibrated cond(G) {dk.eq_cond(S["m"]["G"]):.2e}')
        if S['model'].stuck: print(f'FAIL dk op, stuck part: {S["model"].stuck}', file=sys.stderr)
        w_ = grid_bias_warn(S, {})
        if w_: print('# ' + w_)
        if ok and S['devs']:
            v = S['model'].v_dc; i = S['model'].dev._eval(v)[0]; p2 = lambda k: i[k] * (v[k] - v[k + 1]) + i[k + 1] * v[k]      # ports of Q: vbe, vbc with Ic, Ib; of J: vgs, vgd with Id, Ig
            w_ = heat_warn({dv['ref']: abs(i[dv['k']] * v[dv['k']] if dv['kind'] == 'D' else p2(dv['k'])) for dv in S['devs'] if dv['kind'] in 'QJD'})
            if w_: print(w_)
        for dv in S['devs']:
            if dv['kind'] == 'CORE': print(f'# core {dv["ref"]}: DC flux offset {dv["p"]["L0"]:.4g} V.s (LS {dv["p"]["LS"]:g})')
        nd = S['m']['nodes']; gnd = opt['--gnd'].split(','); nets = sorted({v_ for (b_, _), (_, _, p_) in audit_netlist.read(net)[0].items() if not opt['--board'] or b_ in (opt['--board'], None) for v_ in p_.values()} - set(gnd) - {'-'})
        if opt['--print']:                               # names as in ngspice: upper and lower case are one node
            known = {n_.lower(): n_ for n_ in (*nets, *nd, *gnd)}; ask = [x_.strip() for x_ in opt['--print'].split(',') if x_.strip()]; at_ = {q: q if q in nd or q in gnd or q in nets else known.get(q.lower()) for q in ask}
            lost = [q for q in ask if at_[q] is None]
            if lost: _fail(f'dk op: no node named {", ".join(lost)} in this netlist' + (f' (board {opt["--board"]})' if opt['--board'] else ''))
            off = [q for q in ask if at_[q] not in nd and at_[q] not in gnd]
            for q in ask:
                if q not in off: print(f'v({q.lower()}) = {0.0 if at_[q] in gnd else x[nd[at_[q]]]:.6e}')
            if off: print(f'# no voltage, only on parts dk leaves open: {" ".join(off)}')
        else:
            print('\n'.join(['node,volts'] + [f'{n_},{x[nd[n_]]:.6e}' for n_ in nets if n_ in nd])); off = [n_ for n_ in nets if n_ not in nd]
            if off: print(f'# no voltage, only on parts dk leaves open: {" ".join(off)}')
        sys.exit(0 if ok and not S['unsup'] else 1)
    if not opt['--in'] or not opt['--out']: sys.exit(f'FAIL {mode} needs --in and --out')
    at = (opt['--at'].split(',') + [None])[:2] if opt['--at'] else None
    per, ana = per_auto(float(opt['--f']), opt['--per'] if opt['--per'] == 'auto' else int(opt['--per'])), int(opt['--ana'])
    if mode == 'thd':
        S = dk_setup(net, opt); rows = dk_sweep(S, _levels(opt['--levels']), per, ana, at)
        model = S['model']; st = model.stats
        out = S['head'] + [f'# f {S["f"]:g} Hz | in {opt["--in"]} out {opt["--out"]} | level at {opt["--at"] or "input"} | {per} periods, '
                           f'last {ana} analysed | fs {S["f"] * S["ppc"]:g} ({S["ppc"]}/period)',
                           f'# newton: {st["samples"]} samples, mean {st["iters"] / max(st["samples"], 1):.2f} it, max {st["max_iter"]}, '
                           f'not converged {st["fail"]} | op {"ok" if model.dc_ok else "FAIL"} | equilibrated cond(Aw) {model.cond:.2e}',
                           'in_dbu,out_dbu,gain_db,h2,h3,h4,h5,h6,h7' + (',thd_pct' if at else '')]
        out += [f'{lv:g},{od:.3f},{g:.3f},' + ','.join(f'{x_:.2f}' for x_ in h) + (f',{thd_pct(h):.5f}' if at else '') for lv, od, g, h, _, _ in rows]
        bad = [f'{r[0]:g}' for r in rows if not r[4]]
        if bad: out.insert(len(S['head']) + 1, f'# WARN not settled at {", ".join(bad)} dBu (last two windows differ > 0.3 dB): raise --per')
        for w_ in model.drive_warn(): out.insert(len(S['head']) + 1, '# ' + w_)
        w_ = grid_bias_warn(S, {})
        if w_: out.insert(len(S['head']) + 1, '# ' + w_)
        txt = '\n'.join(out) + '\n'
        if opt['--csv']:
            with open(opt['--csv'], 'w', encoding='utf-8') as fh: fh.write(txt)
        print(txt, end='')
        if model.stuck: print(f'FAIL dk thd: {st["fail"]} of {st["samples"]} samples not solved. Stuck part: {model.stuck}', file=sys.stderr)
        if st['fail'] or not model.dc_ok or S['unsup']: sys.exit(1)
        return
    if mode == 'fit':
        if not opt['--param'] or not opt['--target']: usage_exit(dk_nl.__doc__)
        if not opt['--param'].endswith('_SAT'): sys.exit('FAIL dk fit --param must end with _SAT (e.g. T1_SAT)')
        with open(opt['--target'], encoding='utf-8') as fh: tg_txt = fh.read()
        tg = [[float(x_) for x_ in l.split(',')] for l in tg_txt.split('\n') if re.match(r'\s*(-|[+.]*\d)', l)]      # `+4,0.5` is a row too: a dropped first row made the next one the fit row
        ceiling = 'thd_max_pct' in tg_txt
        lev0, want = tg[0]
        off = dk_setup(net, dict(opt, **{'--core': 'off'}))
        cal = dk_sweep(off, [lv for lv, _ in tg], per, ana, at)          # input amplitude per level, calibrated once (core off)
        if not all(r[4] for r in cal): sys.exit('FAIL not settled with the core off: raise --per')
        amps = {lv: r[5] for (lv, _), r in zip(tg, cal)}; base = thd_pct(cal[0][3])
        def thd_at(val, lev):
            o2 = dict(opt); o2['--fit'] = f'{opt["--param"]}={val}'
            r = dk_sweep(dk_setup(net, o2), [lev], per, ana, at, [amps[lev]])[0]
            if not r[4]: sys.exit(f'FAIL not settled at {lev:g} dBu ({opt["--param"]}={val:g}): raise --per')
            return thd_pct(r[3]), r
        lo, hi = ends = 1e-4, 1e2                           # bisection in log(LS): THD falls as LS grows (monotone)
        if base >= want: sys.exit(f'FAIL circuit alone gives {base:.4f} % >= target {want} % at {lev0:g}: no room for the core')
        for _ in range(40):
            mid = math.sqrt(lo * hi)
            try: t_, _ = thd_at(mid, lev0)
            except (OverflowError, np.linalg.LinAlgError) as e: sys.exit(f'FAIL dk fit: solver diverged at {opt["--param"]}={mid:g} ({e})')
            if t_ > want: lo = mid
            else: hi = mid
            if hi / lo < 1.002: break
        if lo == ends[0] or hi == ends[1]:                 # one side was never seen: the bisection ran into the end of the search range, the target is not there
            sys.exit(f'FAIL dk fit: no {opt["--param"]} from {ends[0]:g} to {ends[1]:g} V.s gives {want} % at {lev0:g} dBu (at {mid:.4g}: {t_:.4g} %). Check --rs, the _DCR_P and _LM rows of the map, and the target')
        val = hi if ceiling else math.sqrt(lo * hi)        # a ceiling must hold: take the side at or below it
        res = [(lv, thd_at(val, lv)[0]) for lv, _ in tg]
        out = [f'# gmk {VERSION} dk fit {opt["--param"]} = {val:.6g} | netlist {net} sha256 {sha(net, 8)} | target {opt["--target"]} '
               f'{sha(opt["--target"], 8)} | fit row {lev0:g} -> {want} % ({"ceiling" if ceiling else "point"}); other rows = check',
               f'# set {opt["--set"] or "-"} | rs {opt["--rs"]} | load {opt["--load"] or "-"} | f {opt["--f"]} Hz | level at {opt["--at"] or "input"}'
               f' | circuit without core at {lev0:g}: {base:.5f} % | {per} periods, settled', 'in_dbu,thd_pct']
        out += [f'{lv:g},{t_:.5f}' for lv, t_ in res]
        txt = '\n'.join(out) + '\n'
        if opt['--csv']:
            with open(opt['--csv'], 'w', encoding='utf-8') as fh: fh.write(txt)
        print(txt, end='')
        return
    if mode == 'gr':
        f = float(opt['--f']); ppc = int(opt['--ppc']) if opt['--ppc'] != 'auto' else max(64, math.ceil(48000 / f))
        o2 = dict(opt); o2['--ppc'] = str(ppc)
        S = dk_setup(net, o2)
        lo, hi = float(opt['--lo']), float(opt['--hi'])
        t_pre, t_atk, t_rel = float(opt['--pre']), float(opt['--atk']), float(opt['--rel'])
        n_pre, n_atk, n_rel = int(round(t_pre * f)) * ppc, int(round(t_atk * f)) * ppc, int(round(t_rel * f)) * ppc
        A_lo = math.sqrt(2) * 0.7745966692414834 * 10 ** (lo / 20)
        A_hi = math.sqrt(2) * 0.7745966692414834 * 10 ** (hi / 20)
        t_arr = np.arange(n_pre + n_atk + n_rel) / (f * ppc)
        env = np.empty_like(t_arr)
        env[:n_pre] = A_lo; env[n_pre:n_pre + n_atk] = A_hi; env[n_pre + n_atk:] = A_lo
        u = env * np.sin(2.0 * math.pi * f * t_arr)
        y = S['model'].run(u)
        res = gr_measure(y, f, ppc, t_pre, t_atk, t_rel, lo, hi)
        out_l = S['head'] + [f'# f {f:g} Hz | lo {lo:g} hi {hi:g} dBu | pre {t_pre:g} atk {t_atk:g} rel {t_rel:g} s | ppc {ppc}',
                             f'# gr_ss {res["gr_ss_db"]:.3f} dB | tau63_atk {res["tau_atk_ms"]:.2f} ms | tau63_rel {res["tau_rel_ms"]:.2f} ms',
                             't_ms,in_dbu,gain_db,gr_db']
        out_l += [f'{t:.3f},{idb:.2f},{gdb:.3f},{gr:.3f}' for t, idb, gdb, gr in zip(res['t_ms'], res['in_dbu'], res['gain_db'], res['gr_db'])]
        txt = '\n'.join(out_l) + '\n'
        if opt['--csv']:
            with open(opt['--csv'], 'w', encoding='utf-8') as fh: fh.write(txt)
        print('\n'.join(out_l[:len(S['head']) + 2]) + (f' -> {opt["--csv"]}' if opt['--csv'] else ''))
        if S['model'].stuck: print(f'FAIL dk gr: {S["model"].stats["fail"]} of {S["model"].stats["samples"]} samples not solved. Stuck part: {S["model"].stuck}', file=sys.stderr)
        if S['model'].stats['fail'] or not S['model'].dc_ok or S['unsup']: sys.exit(1)
        return
    if mode == 'emit':
        return dk_emit(net, opt)
    if mode == 'verify-cpp':
        if _or_sp: opt['--oracle-spice'] = True
        if _want_json: opt['--json'] = True
        opt['_raw_a'] = _raw_a
        return dk_verify_cpp(net, opt)
    if mode == 'bridge':
        return dk_bridge(net, opt)
    usage_exit(dk_nl.__doc__)


def _null_freqs(txt):
    """--null-freqs 1000,5000,15000 -> [1000.0, 5000.0, 15000.0] (V1). Empty/zero/negative/non-numeric item = one FAIL line."""
    out = []
    for item in str(txt if txt is not None else '1000,5000,15000').split(','):
        out.append(_num(item, '--null-freqs', '--null-freqs 1000,5000,15000', positive=True))
    return out


def _fk(f):
    """1000 -> '1k', 15000 -> '15k', 50 -> '50'."""
    return f'{f / 1000:g}k' if f >= 1000 else f'{f:g}'


def _gate_header(net, opt):
    """--outdir/--name not given and the Gate of the Project in the current folder names one `dk bridge` header: test that header as it ships. Fills in `opt` and `_raw_a` (the `# cmd` line) what the
    command left out: --outdir, --name and the --config, --linearize, --rs, --load, --gnd of the header. An option that was given stays: it is compared with the header. -> line to print, or ''."""
    raw = opt.get('_raw_a') or []; dec, _ = find_ledger('.', opt.get('--decisions'))
    if not dec or not raw or '--outdir' in raw or '--name' in raw: return ''
    hs = {h for d in gate_cfg(read_text(dec)).get('dsp', []) for h in [os.path.normpath(d.split('+')[0].split('@')[0]).replace('\\', '/')] if h.endswith('_dk.h') and is_generated_dk_header(h)
          and os.path.isfile(os.path.join(os.path.dirname(h), 'CompModel.h')) and 'GMK_DK_BRIDGE' in read_text(os.path.join(os.path.dirname(h), 'CompModel.h'))[:400]}
    if len(hs) != 1: return ''
    h = hs.pop(); f = header_fields(read_text(h).splitlines())
    if f['inputs'] and f['inputs'][0][2] != sha(net, 64): return f'# header from the Gate not used: {h} was made on another state of the netlist. This run is no release evidence: run it again after `dk bridge` / `dk regen`'
    args = f['args'] or []; add = ['--outdir', os.path.dirname(h) or '.', '--name', os.path.basename(h)[:-5]]
    for k, v in (('--config', ';'.join(f['cfgs']) if '--set' not in raw or len(f['cfgs']) > 1 else ''), ('--linearize', args[args.index('--linearize') + 1] if '--linearize' in args else ''), *((f'--{c}', f['circ'].get(c)) for c in ('rs', 'load', 'gnd'))):
        if k not in raw and v and v not in ('-', opt.get(k)): add += [k, v]
    opt.update(zip(add[::2], add[1::2])); opt['_raw_a'] = [*raw, *add]
    return '# header from the Gate: ' + ' '.join(add) + ' (the product as it ships)'


def _cfg_mismatch(net, board, hdr_cfgs, cmd_cfgs):
    """The first config (`NAME=SET`) whose switch or knob positions differ between a header and a command; '' = the same positions (names, order inside a SET, wildcards, gangs and defaults said out loud do not count)."""
    cut = lambda c: (c.partition('=')[0].strip(), dict((x.strip() for x in kv.split('=', 1)) for kv in c.partition('=')[2].split(',') if '=' in kv))
    h, c = [cut(x) for x in hdr_cfgs], [cut(x) for x in cmd_cfgs]
    if len(h) != len(c): return f'header has {len(h)} config(s) ({", ".join(n for n, _ in h)}), cmd {len(c)} ({", ".join(n for n, _ in c)})'
    rest = lambda typ: {'SWITCH': 'MID'}.get(typ, '0000' if typ.startswith('DG41') else '0.5')      # where ac.elaborate leaves a part that is not set
    knobs = {r: rest(v[0]) for (b, r), v in sorted(audit_netlist.read(net)[0].items(), key=lambda x: x[0][1]) if (not board or b in (board, None)) and re.match('POT$|RHEOSTAT$|TRIMMER$|SWITCH$|DG41', v[0]) and '@' not in str(v[1])}
    def val(sets, ref):
        v = setpos(sets, ref, set()); v = knobs[ref] if v is None else v
        try: return f'{float(v):g}'
        except ValueError: return v.upper()
    for (n, a), (_, b) in zip(h, c):
        d = [f'{r} header={val(a, r)} vs cmd={val(b, r)}' for r in knobs if val(a, r) != val(b, r)]
        if d: return f'{n}: ' + ', '.join(d[:6])
    return ''


def dk_verify_cpp(net, opt):
    """dk verify-cpp <net> --models lib --map m [--config NAME=SET;..] [--name ns] [--outdir DIR] --in A[,B] --out C[,D]
       [--fs 48000] [--os 4] [--f 1000] [--null-freqs 1000,5000,15000] [--level 0] [--dur 0.05] [--bench-sec 0.5]
    Automated WP6 pipeline: emit -> check_sync -> g++ -Werror -> null <= -120 dB (partitioned: --null, -60) at --f and at every --null-freqs tone
    (worst tone = the verdict) -> CPU benchmark -> aliasing floor."""
    import tempfile, numpy as np
    given = [k for k in ('--config', '--set') if opt.get(k)]; from_gate = _gate_header(net, opt); t0 = time.time()
    keep_out = bool(opt.get('--outdir'))
    want_json = bool(opt.get('--json'))
    outdir = os.path.abspath(opt['--outdir'] or tempfile.mkdtemp(prefix='gmk_vcpp_'))
    os.makedirs(outdir, exist_ok=True)
    ns_ = opt.get('--name') or 'gear'
    cfgs_str = _merge_cfgs_set(opt.get('--config'), opt.get('--set'))
    o_emit = dict(opt); o_emit['--outdir'] = outdir; o_emit['--name'] = ns_; o_emit['--config'] = cfgs_str
    j_cfgs = []; j_oracle = {}
    hdr = os.path.join(outdir, f'{ns_}_dk.h')
    _hdr_is_partitioned = is_partitioned_header
    is_partitioned = keep_out and _hdr_is_partitioned(hdr)
    is_existing_gen = keep_out and os.path.isfile(hdr) and is_generated_dk_header(hdr)
    null_lim = float(opt.get('--null') or -60.0) if is_partitioned else -120.0
    work_dir = tempfile.mkdtemp(prefix='gmk_vcpp_run_')
    model_cls = 'gmkdk::StageChain' if is_partitioned else 'gmkdk::Model'

    def _norm_rs(v):
        try:
            return f'{float(v or 0):g}'
        except (TypeError, ValueError):
            return str(v or '0').strip() or '0'

    def _norm_tok(v):
        s = str(v or '-').strip()
        return s if s else '-'

    cur_circ = {'rs': _norm_rs(opt.get('--rs')), 'load': _norm_tok(opt.get('--load')), 'gnd': _norm_tok(opt.get('--gnd'))}
    try:
        if is_existing_gen:
            hdr_circ = parse_dk_circuit_line(hdr)
            if not hdr_circ:
                print(f'FAIL existing header {hdr} has no `// gmk dk circuit | rs ... | load ... | gnd ...` line')
                sys.exit(1)
            mism = []
            for k, norm_fn in (('rs', _norm_rs), ('load', _norm_tok), ('gnd', _norm_tok)):
                hv = norm_fn(hdr_circ.get(k))
                cv = cur_circ[k]
                if hv != cv:
                    mism.append(f'{k}: header={hv} vs cmd={cv}')
            if mism:
                print(f'FAIL existing header {hdr} circuit options mismatch ({"; ".join(mism)}); pass matching --rs/--load/--gnd or emit a new header')
                sys.exit(1)
            own = header_fields(read_text(hdr).splitlines())['cfgs']; diff = _cfg_mismatch(net, opt.get('--board'), own, [c for c in cfgs_str.split(';') if c.strip()]) if own else ''
            if diff:
                rest = [k for k in given if from_gate or k != '--config']; out_ = f'leave out {" and ".join(rest)}' if rest else ''
                cure = out_ if from_gate else f'give it --config "{";".join(own)}"' + (f' and {out_}' if out_ else '')
                print(f'FAIL existing header {rel_or_abs(hdr, ".")} was made at other switch / knob positions than this command: {diff}. verify-cpp measures the header as it ships: {cure} (other positions: a new header, `dk bridge`)')
                sys.exit(1)
        elif not is_partitioned:
            dk_emit(net, o_emit)
        import shlex as _shlex
        if opt.get('_raw_a'):
            _rg = os.path.relpath(GMK).replace('\\', '/')
            print('# cmd: python3 -I ' + ' '.join(_shlex.quote(x) for x in [_rg, 'dk', *opt['_raw_a']]))
        print(f'# netlist {net} sha256 {sha(net, 8)}')
        print(f'# mode: {"partitioned" if is_partitioned else "monolithic"}')
        print(dsp_stamp_line('.', opt.get('--decisions')))
        _hdr_label = (hdr if not keep_out else rel_or_abs(hdr, '.')).replace('\\', '/')
        _hdr_tag = ' (temp)' if not keep_out else ''
        print(f'# verify-cpp header: {_hdr_label}{_hdr_tag} sha256 {sha(hdr, 8)} | rs {cur_circ["rs"]} | load {cur_circ["load"]} | gnd {cur_circ["gnd"]}')
        if from_gate: print(from_gate)
        # 1. check_sync (no SHADOW)
        cs_cmd = [sys.executable, os.path.join(HERE, 'check_sync.py'), net, hdr]
        if opt.get('--map'): cs_cmd += [opt['--map']]
        if opt.get('--board'): cs_cmd += ['--board', opt['--board']]
        r_cs = run_cmd(cs_cmd, default_timeout=60.0)
        cs_ok = r_cs.returncode == 0 and 'PASS' in r_cs.stdout
        print(f'check_sync  : {"PASS" if cs_ok else "FAIL"} ({r_cs.stdout.strip().splitlines()[-1] if r_cs.stdout.strip() else r_cs.stderr.strip()})')
        # 2. Compile C++ driver with -Wall -Wextra -Werror
        fs_base = float(opt.get('--fs') or 48000); os_fac = int(opt.get('--os') or 4)
        fs_eff = fs_base * os_fac; f_sig = float(opt.get('--f') or 1000); lev = float(opt.get('--level') or 0)
        amp = math.sqrt(2.0) * 0.7745966692414834 * (10.0 ** (lev / 20.0))
        N = max(256, int(round(float(opt.get('--dur') or 0.05) * fs_eff)))
        M_bench = max(4096, int(round(float(opt.get('--bench-sec') or 0.5) * fs_eff)))
        f_alias = min(15000.0, 0.35 * fs_base)
        # V1: one verdict per config over several tones. 0.16.31 judged --f only (1 kHz): a cut with a reactive Thevenin source
        # nulled -70 dB at 1k and -35 dB at 15k. Extra tones above 0.45 fs are not testable at this rate and are dropped (named below).
        f_extra = sorted({x for x in _null_freqs(opt.get('--null-freqs')) if abs(x - f_sig) > 1e-9})
        f_drop = [x for x in f_extra if x >= 0.45 * fs_base]
        freqs = [f_sig] + [x for x in f_extra if x < 0.45 * fs_base]
        if f_drop: print(f'# null tones {", ".join(_fk(x) for x in f_drop)} dropped: >= 0.45 x fs ({fs_base:g} Hz); judged at {", ".join(_fk(x) for x in freqs)}')
        N_alias = max(4096, 1 << int(math.ceil(math.log2(max(4096, int(0.05 * fs_eff))))))
        drv = os.path.join(work_dir, 'verify_dk.cpp'); binp = os.path.join(work_dir, 'verify_dk' + ('.exe' if os.name == 'nt' else ''))
        with open(drv, 'w', encoding='utf-8') as fh: fh.write(f"""#include "{ns_}_dk.h"
#include <cstdio>
#include <cmath>
#include <chrono>
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif
int main() {{
    const double fs = {fs_eff!r}, f = {f_sig!r}, amp = {amp!r}, fa = {f_alias!r};
    const int N = {N}, Mb = {M_bench}, Na = {N_alias};
    const double fx[] = {{{', '.join(repr(x) for x in freqs[1:]) or '0.0'}}};     // extra null tones (index 1..); fx[k-1]
    const int nfx = {len(freqs) - 1};
    for (int c = 0; c < {ns_}::nConfigs; ++c) {{
        {model_cls} m;
        m.prepare(*{ns_}::configs[c], fs, nullptr); m.setRtMode(true);          // the mode the plugin runs (dk bridge)
        if (!m.dcok) {{ std::fprintf(stderr, "FAIL config %d dcok=0\\n", c); return 2; }}
        char fn[64]; std::snprintf(fn, sizeof(fn), "y_%d.f64", c);
        FILE* fp = std::fopen(fn, "wb");
        for (int i = 0; i < N; ++i) {{
            double u = amp * std::sin(2.0 * M_PI * f * i / fs);
            double y = m.process(u);
            std::fwrite(&y, sizeof(double), 1, fp);
        }}
        std::fclose(fp);
        if (m.fails > 0) {{ std::fprintf(stderr, "FAIL config %d newton fails=%ld\\n", c, m.fails); return 3; }}
        // V1: the same render at each extra tone (fresh state each): y_<cfg>_<k>.f64
        for (int k = 1; k <= nfx; ++k) {{
            m.resetToDC();
            std::snprintf(fn, sizeof(fn), "y_%d_%d.f64", c, k);
            FILE* fk = std::fopen(fn, "wb");
            for (int i = 0; i < N; ++i) {{
                double u = amp * std::sin(2.0 * M_PI * fx[k - 1] * i / fs);
                double y = m.process(u);
                std::fwrite(&y, sizeof(double), 1, fk);
            }}
            std::fclose(fk);
            if (m.fails > 0) {{ std::fprintf(stderr, "FAIL config %d newton fails=%ld at %g Hz\\n", c, m.fails, fx[k - 1]); return 3; }}
        }}
        // Aliasing test at f_alias
        m.resetToDC();
        std::snprintf(fn, sizeof(fn), "alias_%d.f64", c);
        FILE* fa_p = std::fopen(fn, "wb");
        for (int i = 0; i < Na; ++i) {{
            double u = amp * std::sin(2.0 * M_PI * fa * i / fs);
            double y = m.process(u);
            std::fwrite(&y, sizeof(double), 1, fa_p);
        }}
        std::fclose(fa_p);
        // 0.16.17: only the {f_sig:g} Hz run was checked; a solver that stalls on a fast signal passed with alias +3.9 dBc
        if (m.fails > 0) {{ std::fprintf(stderr, "FAIL config %d newton fails=%ld of %d at %g Hz (the 1 kHz run converged)\\n", c, m.fails, Na, fa); return 3; }}
        // CPU benchmark
        m.resetToDC();
        volatile double sink = 0.0;
        const double w = 2.0 * M_PI * f / fs;
        auto t0 = std::chrono::steady_clock::now();
        for (int i = 0; i < Mb; ++i) {{
            sink += m.process(amp * std::sin(w * i));
        }}
        auto t1 = std::chrono::steady_clock::now();
        double ns = std::chrono::duration<double, std::nano>(t1 - t0).count() / Mb;
        (void)sink;
        double mean_it = m.samples > 0 ? double(m.iters) / double(m.samples) : 0.0;
        std::printf("BENCH %d %s %.3f %d %d %.2f %ld\\n", c, {ns_}::configNames[c], ns, m.nv, m.ns, mean_it, m.maxit);
    }}
    return 0;
}}
""")
        cc_rc, cc_log, cc_label = build_cpp(drv, binp, [outdir], warn=True)
        if cc_rc is None:
            print('NOT RUN: ' + cc_log, file=sys.stderr); sys.exit(EXIT_TOOL_ERROR)
        print(f'compile     : {"PASS" if cc_rc == 0 else "FAIL"} ({cc_label})')
        if cc_rc != 0:
            print(cc_log)
            if want_json:
                import json; print(json.dumps(json_schema_v1('dk verify-cpp', False, compile=False, configs=[])))
            sys.exit(1)
        rc_r = run_cmd([binp], cwd=work_dir, default_timeout=300.0)
        if rc_r.returncode != 0:
            print(f'run         : FAIL ({rc_r.stderr.strip()})')
            if want_json:
                import json; print(json.dumps(json_schema_v1('dk verify-cpp', False, compile=True, run_rc=rc_r.returncode, configs=[])))
            sys.exit(rc_r.returncode if rc_r.returncode == EXIT_TOOL_ERROR else 1)
        bench = {}
        for l in rc_r.stdout.splitlines():
            if l.startswith('BENCH '):
                _, idx_s, cname, ns_s, nv_s, st_s, mit_s, mx_s = l.split(None, 7)
                bench[int(idx_s)] = (cname, float(ns_s), int(nv_s), int(st_s), float(mit_s), int(mx_s))
        # 3. Null <= -120 dB vs Python dk & Aliasing check
        rows = {r: v for (b, r), v in audit_netlist.read(net)[0].items() if not opt['--board'] or b in (opt['--board'], None)}
        livepots = sorted({r for r, (t, v, p) in rows.items() if t in ('POT', 'RHEOSTAT') and '@' not in v})
        groups = sorted({r[:-1] if r[-1].isalpha() and len(r) > 2 and r[-2].isdigit() else r for r in livepots})
        cfgs = [c.split('=', 1) for c in cfgs_str.split(';') if c]
        u = amp * np.sin(2.0 * math.pi * f_sig * np.arange(N) / fs_eff)
        all_ok = cs_ok; bias_seen = {}
        for idx, (cname, st) in enumerate(cfgs):
            set_keys = {kv.split('=', 1)[0].strip() for kv in st.split(',') if '=' in kv}
            o2 = dict(opt); o2['--set'] = st + (',' if st else '') + ','.join(f'{g}=0.5' for g in groups if g not in set_keys)
            S = dk_setup(net, o2); S['model'].set_fs(fs_eff)
            w_ = grid_bias_warn(S, bias_seen) if is_existing_gen or is_partitioned else ''      # a header emitted by this run: dk_emit has said it
            if w_: print(w_)
            py = S['model'].run(u)
            cy = np.fromfile(os.path.join(work_dir, f'y_{idx}.f64'), '<f8')
            rms_py = max(float(np.sqrt(np.mean(py ** 2))), 1e-30)
            if rms_py < 1e-6 * amp:                     # a null against silence measures nothing
                print(f'{cname:12s}: FAIL no signal at --out (rms {rms_py:.1e} V, -120 dB re input): switch in MUTE/OFF, '
                      f'or a floating/differential output measured on one leg (use --out A,B)'); all_ok = False; continue
            # signal null and operating point apart: a large circuit (TS500, cond 1e11) carries a few uV of DC rounding
            # between two LU solvers; it is an .op difference (judged at 0.1 mV, audit-diff allows 1 mV), not a signal error
            dc_err = abs(float(np.mean(cy) - np.mean(py)))
            rms_err = max(float(np.sqrt(np.mean(((cy - np.mean(cy)) - (py - np.mean(py))) ** 2))), 1e-30)
            null_db = 20.0 * math.log10(rms_err / max(float(np.std(py)), 1e-30))
            null_by_f = {f_sig: null_db}; dc_by_f = {f_sig: dc_err}
            for k_f, f_k in enumerate(freqs[1:], 1):                    # V1: the same null at each extra tone (own fresh reference + C++ render)
                u_k = amp * np.sin(2.0 * math.pi * f_k * np.arange(N) / fs_eff)
                S_k = dk_setup(net, o2); S_k['model'].set_fs(fs_eff)
                py_k = S_k['model'].run(u_k)
                cy_k = np.fromfile(os.path.join(work_dir, f'y_{idx}_{k_f}.f64'), '<f8')
                if max(float(np.sqrt(np.mean(py_k ** 2))), 1e-30) < 1e-6 * amp:   # the circuit filters this tone away (LP, de-emphasis): nothing to null
                    null_by_f[f_k] = None; dc_by_f[f_k] = 0.0; continue
                dc_by_f[f_k] = abs(float(np.mean(cy_k) - np.mean(py_k)))
                e_k = max(float(np.sqrt(np.mean(((cy_k - np.mean(cy_k)) - (py_k - np.mean(py_k))) ** 2))), 1e-30)
                null_by_f[f_k] = 20.0 * math.log10(e_k / max(float(np.std(py_k)), 1e-30))
            nan_top = lambda v_: math.inf if math.isnan(v_) else v_              # max() alone skips a NaN that is not first: NaN at 5 kHz passed
            null_db = max((v_ for v_ in null_by_f.values() if v_ is not None), key=nan_top)     # ONE verdict per config: the worst tone (the gate validators read this first `null X dB`)
            dc_err = max(dc_by_f.values(), key=nan_top)
            nb_txt = ', '.join(f'{_fk(f_k)} {null_by_f[f_k]:.2f}' if null_by_f[f_k] is not None else f'{_fk(f_k)} n/a' for f_k in freqs)
            _, ns_ps, nv_c, st_c, mit_c, mx_c = bench[idx]
            cpu_pct = ns_ps * fs_eff / 1e9 * 100.0
            xrt = 1e9 / max(ns_ps * fs_eff, 1e-9)
            # Aliasing FFT on second half of alias buffer
            ay = np.fromfile(os.path.join(work_dir, f'alias_{idx}.f64'), '<f8')[N_alias // 2:]
            win = np.hanning(len(ay))
            spec = np.abs(np.fft.rfft((ay - np.mean(ay)) * win))
            fb = np.fft.rfftfreq(len(ay), 1.0 / fs_eff)
            k0 = int(np.argmin(np.abs(fb - f_alias)))
            # reference: the 15 kHz output, or the 1 kHz output when the circuit filters 15 kHz away (LP, de-emphasis):
            # spurs are judged against the programme level, never against an attenuated tone
            fund = max(float(spec[k0]), math.sqrt(2.0) * rms_py * win.sum() / 2.0, 1e-30)
            # Mask out DC, fundamental, and valid harmonics below Nyquist
            mask = (fb >= 20.0) & (fb <= 20000.0)
            for h_k in range(1, int(0.5 * fs_eff / f_alias) + 1):
                mask &= np.abs(fb - h_k * f_alias) > (4.0 * fs_eff / len(ay))
            spur_db = 20.0 * math.log10(max(float(np.max(spec[mask])) if np.any(mask) else 1e-30, 1e-30) / fund)
            ok_c = null_db <= null_lim and dc_err <= 1e-4
            all_ok &= ok_c
            j_cfgs.append({'name': cname, 'pass': ok_c, 'null_db': round(null_db, 4), 'dc_err_v': dc_err, 'ns_per_spl': round(ns_ps, 3), 'cpu_pct': round(cpu_pct, 3), 'alias_dbc': round(spur_db, 2),
                          'null_by_f_db': {f'{f_k:g}': (round(v_, 4) if v_ is not None else None) for f_k, v_ in null_by_f.items()}})
            print(f'{cname:12s}: null {null_db:7.2f} dB ({"PASS" if null_db <= null_lim else "FAIL"} <= {null_lim:g} dB) | dc {dc_err:.1e} V ({"PASS" if dc_err <= 1e-4 else "FAIL"} <= 1e-4) | null@f [{nb_txt}] dB | CPU {ns_ps:7.1f} ns/spl ({cpu_pct:5.2f}% @ {fs_eff/1000:g}k, {xrt:5.1f}x RT) | nl={nv_c} state={st_c} newton={mit_c:.2f}/{mx_c} | alias@{f_alias/1000:g}k {spur_db:6.1f} dBc (re max(15k, 1k out))')
        if '--oracle-spice' in sys.argv or opt.get('--oracle-spice'):
            if ngspice_bin():
                ng_csv = os.path.join(work_dir, 'ng_thd.csv')
                r_ng = run_cmd([sys.executable, GMK, 'spice', 'thd', net,
                                *(['--board', opt['--board']] if opt.get('--board') else []),
                                *(['--models', opt['--models']] if opt.get('--models') else []),
                                *(['--map', opt['--map']] if opt.get('--map') else []),
                                *(['--set', cfgs[0][1]] if cfgs and cfgs[0][1] else []),
                                *(['--load', opt['--load']] if opt.get('--load') else []),     # 0.15.3: was dropped (oracle != product circuit)
                                '--rs', str(opt.get('--rs') or 0),
                                '--gnd', opt.get('--gnd', 'GND,0V'),
                                '--in', opt['--in'], '--out', opt['--out'],
                                '--f', str(f_sig), '--levels', str(lev),
                                '--ppc', str(max(256, int(round(fs_eff / f_sig)))),
                                '--per', '15', '--ana', '4', '--csv', ng_csv],
                               default_timeout=600.0)
                if r_ng.returncode == 0 and os.path.exists(ng_csv):
                    with open(ng_csv, encoding='utf-8') as fh: sr = [l.split(',') for l in fh if l[:1].isdigit() or l[:1] == '-']
                    cy0 = np.fromfile(os.path.join(work_dir, 'y_0.f64'), '<f8')
                    ppc_c = int(round(fs_eff / f_sig))
                    N_c = 4 * ppc_c                                    # same window as spice thd: periods 11..15 after the op
                    if len(cy0) >= 15 * ppc_c and sr:
                        Yc = np.abs(np.fft.rfft(cy0[11 * ppc_c:15 * ppc_c])) / N_c * 2
                        hc = [Yc[4 * q] for q in range(1, 8)]
                        g_cpp = 20.0 * math.log10(max(hc[0], 1e-30) / max(amp, 1e-30))
                        g_sp = float(sr[0][2])
                        # csv columns: in_dbu,out_dbu,gain_db,h2..h7 -> harmonic k+1 (hc[k]) is column 2 + k. A harmonic passes when
                        # |dB diff| <= 1.0 (ear table) or the residual |a - b| <= -70 dBc (10 dB under the H2 ear floor): a weak harmonic next to
                        # strong ones carries the DK discretisation error of the product rate, ngspice the one of its own step.
                        hk = [(20.0 * math.log10(max(hc[k], 1e-15) / max(hc[0], 1e-30)), float(sr[0][2 + k])) for k in range(1, 7)]
                        hk = [(a_, b_) for a_, b_ in hk if b_ > -90.0]
                        mdh = max((abs(a_ - b_) for a_, b_ in hk), default=0.0)
                        res = max((_harm_res_dbc(a_, b_) for a_, b_ in hk), default=-300.0)
                        ok_o = abs(g_cpp - g_sp) <= 0.1 and all(_harm_ok(a_, b_) for a_, b_ in hk)
                        all_ok &= ok_o
                        j_oracle['ngspice'] = {
                            'pass': bool(ok_o),
                            'gain_cpp_db': round(g_cpp, 4),
                            'gain_spice_db': round(g_sp, 4),
                            'gain_diff_db': round(abs(g_cpp - g_sp), 5),
                            'max_harm_diff_db': round(mdh, 3),
                            'max_residual_dbc': round(res, 2),
                        }
                        print(f'oracle ngspice: gain {g_cpp:+.3f} vs {g_sp:+.3f} dB (diff {abs(g_cpp - g_sp):.4f} dB) | max harm diff (> -90 dBc) {mdh:.2f} dB,'
                              f' max residual {res:.1f} dBc ({"PASS" if ok_o else "FAIL"}: gain <= 0.1 dB; each harmonic <= 1.0 dB or residual <= -70 dBc)')
                    else:
                        j_oracle['ngspice'] = {'pass': False, 'error': 'short_render_or_no_row'}
                        print('oracle ngspice: FAIL C++ render too short or no ngspice row'); all_ok = False
                else:
                    j_oracle['ngspice'] = {'pass': False, 'error': 'spice_thd_failed'}
                    print(f'oracle ngspice: FAIL spice thd ({(r_ng.stdout + r_ng.stderr).strip().splitlines()[-1:]})'); all_ok = False
            else:
                j_oracle['ngspice'] = {'pass': False, 'error': 'ngspice_not_installed'}
                print('oracle ngspice: NOT RUN (ngspice not installed)'); all_ok = False
        if opt.get('--oracle-wav'):
            if not os.path.isfile(opt['--oracle-wav']):
                j_oracle['wav'] = {'pass': False, 'error': 'file_not_found'}
                print(f'oracle wav  : FAIL file not found: {opt["--oracle-wav"]}'); all_ok = False
            else:
                from scipy.io import wavfile
                rw, xw = wavfile.read(opt['--oracle-wav'])
                xw = xw.astype(float) / (np.iinfo(xw.dtype).max + 1 if xw.dtype.kind == 'i' else 1)
                if xw.ndim > 1: xw = xw[:, 0]
                cy0 = np.fromfile(os.path.join(work_dir, 'y_0.f64'), '<f8')
                m_len = min(len(xw), len(cy0))
                if rw != int(round(fs_eff)):
                    j_oracle['wav'] = {'pass': False, 'error': 'sample_rate_mismatch'}
                    print(f'oracle wav  : FAIL sample rate {rw} != {int(round(fs_eff))}'); all_ok = False
                elif m_len <= 256:
                    j_oracle['wav'] = {'pass': False, 'error': 'too_short'}
                    print(f'oracle wav  : FAIL too short ({m_len} samples)'); all_ok = False
                else:
                    lag, gain = align(xw[:m_len], cy0[:m_len])
                    xa_al, xb_al = shift(xw[:m_len], cy0[:m_len], lag, abs(gain))
                    nd_w = 10.0 * math.log10(max(float(np.mean((xb_al - xa_al) ** 2)), 1e-30) / max(float(np.mean(xa_al ** 2)), 1e-30))
                    ok_w = nd_w <= -60.0 and gain > 0.0
                    all_ok &= ok_w
                    j_oracle['wav'] = {
                        'pass': bool(ok_w),
                        'null_db': round(nd_w, 4),
                        'lag_spl': round(float(lag), 3),
                        'gain_diff_db': round(20.0 * math.log10(max(abs(gain), 1e-30)), 4),
                    }
                    print(f'oracle wav  : null {nd_w:7.2f} dB ({"PASS" if ok_w else "FAIL"} <= -60 dB) | lag {lag:+.2f} spl | gain_diff {20*math.log10(max(abs(gain),1e-30)):+.3f} dB')
        print(f'# took {time.time() - t0:.0f} s')      # freeze lists it
        if want_json:
            import json; print(json.dumps(json_schema_v1('dk verify-cpp', bool(all_ok), compile=True, check_sync=bool(cs_ok), configs=j_cfgs, oracle=j_oracle)))
        if not all_ok: sys.exit(1)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
        if not keep_out:
            shutil.rmtree(outdir, ignore_errors=True)
