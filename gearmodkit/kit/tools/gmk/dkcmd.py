import hashlib
"""gmk.dkcmd — dk fr/ir/op/thd/fit/emit/bridge/verify-cpp. Tách từ gmk.py (0.13.8, Bước 2 / 1B); logic giữ nguyên."""
import cmath, fnmatch, math, os, re, shutil, subprocess, sys
from gmk.core import ngspice_bin, json_schema_v1, usage_exit, A0, EXIT_TOOL_ERROR, GBW, GMIN, GMK, HALVES1, HALVES2, HERE, KIT, OPAMP1, OPAMP2, RW, VERSION, build_cpp, dsp_stamp_line, rel_or_abs, run_cmd, setpos, sha
from gmk.ear import align, shift
from gmk.spice import _harm_ok, _harm_res_dbc, fixtures, gr_measure, lib_gate, lib_tags
from gmk.ac import elaborate, reach, solve
import audit_netlist, check_sync

# ---------------------------------------------------------------- dk (nodal DK from the netlist)
def cmd_dk(a):
    """gmk.py dk fr|ir <net> --in N[,M] --out N[,M] [--map sync_map.tsv] [--board B] [--set ..] [--close ..] [--gnd 0V,V+,V-]
         [--fs 48000] [--os 1] [--f 10:20000:240] [--n 65536] [--csv f.csv] [--wav ir.wav]
    fr: H(e^jw) of the DK state space (the recursion the plugin runs), checked against gmk ac at the bilinear-warped
        frequency (independent stamping). ir: impulse through the time-domain recursion, FFT -> csv (tail must decay)."""
    import numpy as np, dk
    if a and a[0] in ('op', 'thd', 'match', 'fit', 'emit', 'gr', 'verify-cpp', 'bridge', 'partition'): return dk_nl(a)
    if len(a) < 2 or a[0] not in ('fr', 'ir'): usage_exit(cmd_dk.__doc__)
    mode, a = a[0], list(a[1:])
    opt = {'--in': None, '--out': None, '--board': None, '--set': '', '--close': '', '--gnd': '0V,V+,V-', '--map': None,
           '--fs': '48000', '--os': '1', '--f': '10:20000:240', '--n': '65536', '--csv': None, '--wav': None}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1 or not opt['--in'] or not opt['--out']: usage_exit(cmd_dk.__doc__)
    net = a[0]; sets = dict(kv.split('=', 1) for kv in opt['--set'].split(',') if kv); gnd = set(opt['--gnd'].split(','))
    pair = lambda x: (x.split(',') + [None])[:2]
    src, dst = pair(opt['--in']), pair(opt['--out'])
    fx = fixtures([p for p in opt['--map'].split(',') if p])[0] if opt['--map'] is not None else None
    el, open_, notes = elaborate(net, opt['--board'], sets, [c for c in opt['--close'].split(',') if c], gnd, fx)
    if not any(n in reach(el, src, gnd) for n in dst if n and n not in gnd):
        sys.exit(f'FAIL --out {opt["--out"]} is not reached from --in {opt["--in"]} through modelled parts (see gmk ac)')
    fs = float(opt['--fs']) * int(opt['--os'])
    m = dk.build(el, src, dst, gnd, A0, GBW, GMIN, RW); ss = dk.discretize(m, fs)
    f0, f1, n = opt['--f'].split(':'); f0, f1, n = float(f0), min(float(f1), 0.499 * fs), int(n)
    if n < 1: sys.exit('FAIL --f N must be >= 1')
    freqs = [f0] if n == 1 else [f0 * (f1 / f0) ** (i / (n - 1)) for i in range(n)]
    Hz = dk.fr_z(ss, freqs)
    Ha, _ = solve(el, src, dst, dk.warp(freqs, fs), gnd)
    dev = max(abs(20 * math.log10(abs(x) / abs(y))) for x, y in zip(Hz, Ha))
    dph = max(abs((math.degrees(cmath.phase(x / y)) + 180) % 360 - 180) for x, y in zip(Hz, Ha))
    head = [f'# gmk {VERSION} dk {mode} | netlist {net} sha256 {sha(net, 8)} | board {opt["--board"] or "-"} | set {opt["--set"] or "-"}'
            f' | close {opt["--close"] or "-"} | map {opt["--map"] or "-"}',
            f'# in {opt["--in"]} out {opt["--out"]} | fs {fs:g} (os {opt["--os"]}) | states {ss["n"]} | cond {ss["cond"]:.2e} | '
            f'spectral radius {ss["rho"]:.9f} | op-amp A0 {A0:g} GBW {GBW:g}',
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
        di = max(abs(20 * math.log10(x / abs(h))) for x, h in zip(Hi, Hz))
        head.append(f'# impulse N {N}: tail energy {tail:.1f} dB, FFT vs H(z) max {di:.2e} dB'
                    + (' (tail not decayed: use dk fr)' if tail > -100 else ''))
        rows = [f'{f:.6g},{20 * math.log10(max(x, 1e-30)):.6f}' for f, x in zip(freqs, Hi)]
        if opt['--wav']:
            from scipy.io import wavfile
            wavfile.write(opt['--wav'], int(fs), (y * 0.01).astype(np.float32))
    txt = '\n'.join(head + ['f_hz,db,deg' if mode == 'fr' else 'f_hz,db'] + rows) + '\n'
    if opt['--csv']: open(opt['--csv'], 'w', encoding='utf-8').write(txt)
    print('\n'.join(head) + (f'\n-> {opt["--csv"]}' if opt['--csv'] else ''))
    if not opt['--csv']: print(txt[txt.index('f_hz'):], end='')
    if dev >= 1e-6 or dph >= 1e-4 or ss['rho'] > 1 + 1e-9: sys.exit(1)

DK_TAU = 100.0  # s, leak of the core flux integrator: only fixes DC (flux 0 at the op point); physics sets the decay (Lm/R)


def S_ok(n, el):
    import dk
    return any(n in dk.element_nodes(e) for e in el)


def dk_setup(net, opt, prune_dead=True):
    """elaborated netlist -> (dk.NLModel, head lines, ix, model dict, devices). Shared by op / thd / fit / emit."""
    import numpy as np, dk
    sets = dict(kv.split('=', 1) for kv in opt['--set'].split(',') if kv); gnd = set(opt['--gnd'].split(','))
    fx = fixtures([p for p in opt['--map'].split(',') if p])[0]
    for kv in [x for x in opt.get('--fit', '').split(',') if x]:       # fit values tried by `dk fit` (override the map)
        k_, _, v_ = kv.partition('='); fx[k_] = float(v_)
    el, open_, notes = elaborate(net, opt['--board'], sets, [c for c in opt['--close'].split(',') if c], gnd, fx)
    rows = {r: v for (b, r), v in audit_netlist.read(net)[0].items() if not opt['--board'] or b in (opt['--board'], None)}
    cards = dk.parse_models(opt['--models']) if opt['--models'] else {}
    devs, dnodes, ignored, k, unsup = [], [], {}, 0, []
    for o in open_:
        ref = o.split()[0]; typ, val, pins = rows[ref]; P = {q: n for q, n in pins.items() if n != '-'}
        if typ in ('NPN', 'PNP', 'BJT') and {'C', 'B', 'E'} <= set(P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            kind, p = cards[val.upper()]; pp = dict(dk.BJT_DEF); pp.update({q: p[q] for q in dk.BJT_KEYS if q in p})
            ignored[val] = sorted(set(p) - set(dk.BJT_KEYS)); n = dict(P)
            for t, key in (('B', 'RB'), ('C', 'RC'), ('E', 'RE')):
                if pp[key] > 0: el.append(('R', f'{ref}.{key}', P[t], f'{ref}:{t}', pp[key])); n[t] = f'{ref}:{t}'
            devs.append(dict(kind='Q', ref=ref, k=k, p=pp, pol=1 if kind == 'npn' else -1, n=n)); k += 2; dnodes += list(n.values())
        elif typ in ('D', 'DIODE', 'ZENER', 'LED') and {'A', 'K'} <= set(P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            _, p = cards[val.upper()]; pp = dict(dk.DIODE_DEF); pp.update({q: p[q] for q in dk.DIODE_KEYS if q in p})
            ignored[val] = sorted(set(p) - set(dk.DIODE_KEYS)); n = dict(P)
            if pp['RS'] > 0: el.append(('R', f'{ref}.RS', P['A'], f'{ref}:A', pp['RS'])); n['A'] = f'{ref}:A'
            devs.append(dict(kind='D', ref=ref, k=k, p=pp, pol=1, n=n)); k += 1; dnodes += list(n.values())
        elif typ in ('NJF', 'PJF', 'JFET') and {'D', 'G', 'S'} <= set(P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            kind, p = cards[val.upper()]; pp = dict(dk.JFET_DEF); pp.update({q: p[q] for q in dk.JFET_KEYS if q in p})
            ignored[val] = sorted(set(p) - set(dk.JFET_KEYS)); n = dict(P)
            for t, key in (('D', 'RD'), ('S', 'RS')):
                if pp[key] > 0: el.append(('R', f'{ref}.{key}', P[t], f'{ref}:{t}', pp[key])); n[t] = f'{ref}:{t}'
            devs.append(dict(kind='J', ref=ref, k=k, p=pp, pol=1 if kind == 'njf' else -1, n=n)); k += 2; dnodes += list(n.values())
        elif typ == 'VCA' and {'IN', 'OUT'} <= set(P) and ('ECP' in P or 'EC' in P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            _, p = cards[val.upper()]; pp = dict(dk.VCA_DEF); pp.update({q: p[q] for q in dk.VCA_KEYS if q in p})
            ignored[val] = sorted(set(p) - set(dk.VCA_KEYS))
            n = {'IN': P['IN'], 'OUT': P['OUT'], 'ECP': P.get('ECP') or P['EC'], 'ECN': P.get('ECN', '0V'), 'GND': P.get('GND', '0V')}
            devs.append(dict(kind='VCA', ref=ref, k=k, p=pp, pol=1, n=n)); k += 2; dnodes += list(n.values())
        elif typ == 'OTA' and {'IP', 'IM', 'IABC', 'OUT'} <= set(P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            _, p = cards[val.upper()]; pp = dict(dk.OTA_DEF); pp.update({q: p[q] for q in dk.OTA_KEYS if q in p})
            ignored[val] = sorted(set(p) - set(dk.OTA_KEYS))
            n = {'IP': P['IP'], 'IM': P['IM'], 'IABC': P['IABC'], 'OUT': P['OUT'], 'VEE': P.get('VEE', '0V'), 'GND': P.get('GND', '0V')}
            devs.append(dict(kind='OTA', ref=ref, k=k, p=pp, pol=1, n=n)); k += 2; dnodes += list(n.values())
        elif typ == 'OPTO' and {'CP', 'CN', 'A', 'B'} <= set(P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            _, p = cards[val.upper()]; pp = dict(dk.OPTO_DEF); pp.update({q: p[q] for q in dk.OPTO_KEYS if q in p})
            ignored[val] = sorted(set(p) - set(dk.OPTO_KEYS)); n = dict(P)
            if pp['R_LED'] > 0: el.append(('R', f'{ref}.RLED', P['CP'], f'{ref}:CP', pp['R_LED'])); n['CP'] = f'{ref}:CP'
            devs.append(dict(kind='OPTO', ref=ref, k=k, p=pp, pol=1, n=n)); k += 2; dnodes += list(n.values())
        elif typ == 'PENTODE' and {'P', 'G2', 'G', 'K'} <= set(P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            _, p = cards[val.upper()]; pp = dict(dk.PENTODE_DEF); pp.update({q: p[q] for q in dk.PENTODE_KEYS if q in p})
            ignored[val] = sorted(set(p) - set(dk.PENTODE_KEYS))
            n = {'P': P['P'], 'G2': P['G2'], 'G': P['G'], 'K': P['K']}
            devs.append(dict(kind='PENTODE', ref=ref, k=k, p=pp, pol=1, n=n)); k += 3; dnodes += list(n.values())
        elif typ in ('TRIODE', 'V', 'TUBE') and ('P' in P or 'A' in P) and {'G', 'K'} <= set(P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            _, p = cards[val.upper()]; pp = dict(dk.TRIODE_DEF); pp.update({q: p[q] for q in dk.TRIODE_KEYS if q in p})
            ignored[val] = sorted(set(p) - set(dk.TRIODE_KEYS))
            n = {'P': P.get('P') or P['A'], 'G': P['G'], 'K': P['K']}
            devs.append(dict(kind='V', ref=ref, k=k, p=pp, pol=1, n=n)); k += 2; dnodes += list(n.values())
        else: unsup.append(o)
    wm = lib_gate(opt['--models'], {rows[d_['ref']][1].upper() for d_ in devs}) if devs and opt['--models'] else None
    cores = []
    if opt.get('--core', 'on') != 'off':                     # target-fit layer: REF_SAT in sync_map adds the core of REF
        for e in [e for e in el if e[0] == 'XL' and f'{e[1]}_SAT' in fx]:
            a_, b_, L1, R1 = e[2][0]
            el.append(('F', e[1], a_, b_, f'M:{e[1]}.0', R1, DK_TAU))
            devs.append(dict(kind='CORE', ref=e[1], k=k, p=dict(LS=fx[f'{e[1]}_SAT'], LM=L1, L0=0.0, HYST=fx.get(f'{e[1]}_HYST', 0.0), L_HIST=0.0), pol=1, n={'A': a_, 'K': b_},
                             wnames=[f'M:{e[1]}.{j}' for j in range(len(e[2]))], wratio=[math.sqrt(w[2] / L1) for w in e[2]]))
            cores.append(f'{e[1]}_SAT={fx[e[1] + "_SAT"]:g}'); k += 1
    for ld in [x for x in opt['--load'].split(';') if x]:
        nn_, _, r = ld.partition('='); a_, _, b_ = nn_.partition(','); el.append(('R', 'RLOAD', a_, b_ or opt['--gnd'].split(',')[0], check_sync.si(r)))   # 0.15.3: was 'GND' even when --gnd names 0V (load floated)
    netnodes = {v for _, (_, _, p) in rows.items() for v in p.values()}
    pin = (opt['--in'] or '').split(',') + [None]; po = ((opt['--out'] or '').split(',') + [None])[:2]
    rs = float(opt.get('--rs', '0') or 0)
    if rs and pin[0]:                                         # source impedance, split over the legs
        legs = [x for x in pin[:2] if x]
        for q, nd in enumerate(legs): el.append(('R', f'RSRC{q}', f'SRC{q}', nd, rs / len(legs)))
        pin = [f'SRC{q}' for q in range(len(legs))] + [None]
    vs = ([('in+', pin[0], None, 0.5, 0.0), ('in-', pin[1], None, -0.5, 0.0)] if pin[1] else [('in', pin[0], None, 1.0, 0.0)]) if pin[0] else []
    vs += [(f'rail {r}', r, None, 0.0, v) for r, v in fx.items() if r in netnodes and r not in gnd]
    anyn = next((n_ for n_ in sorted(netnodes - gnd) if n_ != '-' and not n_.startswith('?') and S_ok(n_, el)), None)
    if not anyn and (not pin[0] or not po[0]): sys.exit('FAIL dk: no valid node found in netlist')
    nl_opamps = set()
    for ref, (typ, val, pins) in rows.items():
        if typ in OPAMP2 or val in OPAMP2 or typ in OPAMP1 or val in OPAMP1:
            is_dual = (typ in OPAMP2 or val in OPAMP2)
            vpp_pin = '8' if is_dual else '7'
            op_p = dict(dk.OPAMP_DEF); op_p['A0'] = A0; op_p['GBW'] = GBW
            if val.upper() in cards and cards[val.upper()][0] == 'opamp':
                op_p.update(cards[val.upper()][1])
            vhr_ = op_p['VHR']
            if pins.get(vpp_pin) in fx and pins.get('4') in fx and fx[pins[vpp_pin]] > fx[pins['4']] + 2 * vhr_:
                vhi, vlo = fx[pins[vpp_pin]] - vhr_, fx[pins['4']] + vhr_
                for i, (o, a, b) in enumerate(HALVES2 if is_dual else HALVES1):
                    h = f'{ref}{"AB"[i]}'
                    if all(q in pins for q in (o, a, b)) and pins[o] != (pin[0] or anyn) and any(e[0] == 'A' and e[1] == h for e in el):
                        nl_opamps.add(h)
                        tau_ = op_p['A0'] / (2 * math.pi * op_p['GBW'])
                        devs.append(dict(kind='OPAMP', ref=h, k=k, p=dict(A0=op_p['A0'], VSL=op_p['SR'] * tau_, VMID=0.5 * (vhi + vlo), VHALF=0.5 * (vhi - vlo)),
                                         pol=1, n={'O': pins[o], 'P': pins[a], 'M': pins[b]}))
                        devs.append(dict(kind='OPAMP_O', ref=h, k=k + 1, p=dict(VMID=0.5 * (vhi + vlo), VHALF=0.5 * (vhi - vlo)),
                                         pol=1, n={'O': pins[o]}))
                        k += 2; dnodes += [pins[o], pins[a], pins[b]]
    dead_refs = []
    if prune_dead and po[0]:
        at_nodes = [x_ for x_ in (opt.get('--at') or '').split(',') if x_]
        pr_nodes = [x_ for x_ in (opt.get('--print') or '').split(',') if x_]
        roots = [x_ for x_ in (pin[0], pin[1], po[0], po[1], *at_nodes, *pr_nodes) if x_]
        roots += [n_ for _, p_, n_, cu, _ in vs if cu != 0.0 for n_ in (p_, n_) if n_]
        el, devs, dead_refs = dk.prune_signal_dead(el, devs, roots, gnd, vs)
        if dead_refs:
            k = 0
            for dv in devs:
                dv['k'] = k
                k += 3 if dv['kind'] == 'PENTODE' else 2 if dv['kind'] in ('Q', 'J', 'V', 'OPTO', 'VCA', 'OTA') else 1
            dnodes = [n_ for dv in devs for n_ in dv['n'].values()]
            live_a = {e[1] for e in el if e[0] == 'A'}
            nl_opamps = {h for h in nl_opamps if h in live_a}
            used_nodes = set(roots) | set(dnodes) | {n_ for e in el for n_ in dk.element_nodes(e)}
            vs = [v_ for v_ in vs if v_[3] != 0.0 or v_[1] in used_nodes or (v_[2] is not None and v_[2] in used_nodes)]
    m = dk.build(el, (pin[0] or anyn, None), (po[0] or anyn, po[1]), gnd, A0, GBW, GMIN, RW, vsrc=vs, extra_nodes=dnodes, nl_opamps=nl_opamps)
    nv = k; Nv = np.zeros((nv, m['M'])); Ni = np.zeros((m['M'], nv)); u = m['unit']; ix = m['ix']
    for dv in devs:
        n, j, pol = dv['n'], dv['k'], dv['pol']
        if dv['kind'] == 'D':
            Nv[j] = u(ix(n['A'])) - u(ix(n['K'])); Ni[:, j] = u(ix(n['A'])) - u(ix(n['K']))
        elif dv['kind'] == 'CORE':
            Nv[j, m['pos']['F:' + dv['ref']]] = 1.0; Ni[:, j] = u(ix(n['A'])) - u(ix(n['K']))
            dv['wpos'] = [m['pos'][w] for w in dv['wnames']]
        elif dv['kind'] == 'J':
            Nv[j] = pol * (u(ix(n['G'])) - u(ix(n['S']))); Nv[j + 1] = pol * (u(ix(n['G'])) - u(ix(n['D'])))
            Ni[:, j] = pol * (u(ix(n['D'])) - u(ix(n['S']))); Ni[:, j + 1] = pol * (u(ix(n['G'])) - u(ix(n['S'])))
        elif dv['kind'] == 'PENTODE':
            Nv[j] = u(ix(n['P'])) - u(ix(n['K'])); Nv[j + 1] = u(ix(n['G2'])) - u(ix(n['K'])); Nv[j + 2] = u(ix(n['G'])) - u(ix(n['K']))
            Ni[:, j] = u(ix(n['P'])) - u(ix(n['K'])); Ni[:, j + 1] = u(ix(n['G2'])) - u(ix(n['K'])); Ni[:, j + 2] = u(ix(n['G'])) - u(ix(n['K']))
        elif dv['kind'] == 'V':
            Nv[j] = u(ix(n['P'])) - u(ix(n['K'])); Nv[j + 1] = u(ix(n['G'])) - u(ix(n['K']))
            Ni[:, j] = u(ix(n['P'])) - u(ix(n['K'])); Ni[:, j + 1] = u(ix(n['G'])) - u(ix(n['K']))
        elif dv['kind'] == 'VCA':
            Nv[j] = u(ix(n['IN'])) - u(ix(n['GND'])); Nv[j + 1] = u(ix(n['ECP'])) - u(ix(n['ECN']))
            Ni[:, j] = u(ix(n['IN'])) - u(ix(n['GND'])); Ni[:, j + 1] = u(ix(n['OUT'])) - u(ix(n['GND']))
        elif dv['kind'] == 'OTA':
            Nv[j] = u(ix(n['IP'])) - u(ix(n['IM'])); Nv[j + 1] = u(ix(n['IABC'])) - u(ix(n['VEE']))
            Ni[:, j] = u(ix(n['OUT'])) - u(ix(n['GND'])); Ni[:, j + 1] = u(ix(n['IABC'])) - u(ix(n['VEE']))
        elif dv['kind'] == 'OPTO':
            Nv[j] = u(ix(n['CP'])) - u(ix(n['CN'])); Nv[j + 1] = u(ix(n['A'])) - u(ix(n['B']))
            Ni[:, j] = u(ix(n['CP'])) - u(ix(n['CN'])); Ni[:, j + 1] = u(ix(n['A'])) - u(ix(n['B']))
        elif dv['kind'] == 'OPAMP':
            Nv[j] = u(ix(n['P'])) - u(ix(n['M'])); Ni[:, j] = u(m['pos']['AX:' + dv['ref']])
        elif dv['kind'] == 'OPAMP_O':
            Nv[j] = u(m['pos']['AX:' + dv['ref']]); Ni[:, j] = u(m['pos']['A:' + dv['ref']])
        else:
            Nv[j] = pol * (u(ix(n['B'])) - u(ix(n['E']))); Nv[j + 1] = pol * (u(ix(n['B'])) - u(ix(n['C'])))
            Ni[:, j] = pol * (u(ix(n['C'])) - u(ix(n['E']))); Ni[:, j + 1] = pol * (u(ix(n['B'])) - u(ix(n['E'])))
    f = float(opt['--f']); ppc = int(opt['--ppc']) if opt['--ppc'] != 'auto' else max(256, math.ceil(192000 / f))
    model = dk.NLModel(m, Nv, Ni, devs, f * ppc)
    lin = [d_ for d_ in devs if d_['kind'] != 'CORE' and any(fnmatch.fnmatchcase(d_['ref'], g) for g in opt.get('--linearize', '').split(',') if g)]
    if lin:                                                   # 4b: small-signal model at the exact DC op point (op unchanged)
        model.dc(); v0 = model.v_dc; i0, J0 = model.dev.eval(v0)
        idx = [q for d_ in lin for q in range(d_['k'], d_['k'] + (3 if d_['kind'] == 'PENTODE' else 2 if d_['kind'] in ('Q', 'J', 'V', 'OPTO', 'VCA', 'OTA') else 1))]
        Nl, Il, Jl = Nv[idx], Ni[:, idx], J0[np.ix_(idx, idx)]
        m['G'] = m['G'] + Il @ Jl @ Nl
        m['bdc'] = m['bdc'] - Il @ (i0[idx] - Jl @ v0[idx])
        keep = [d_ for d_ in devs if d_ not in lin]; kk = [q for d_ in keep for q in range(d_['k'], d_['k'] + (3 if d_['kind'] == 'PENTODE' else 2 if d_['kind'] in ('Q', 'J', 'V', 'OPTO', 'VCA', 'OTA') else 1))]
        Nv, Ni = Nv[kk], Ni[:, kk]; nk = 0
        for d_ in keep: d_['k'] = nk; nk += 3 if d_['kind'] == 'PENTODE' else 2 if d_['kind'] in ('Q', 'J', 'V', 'OPTO', 'VCA', 'OTA') else 1
        devs = keep; nv = nk
        model = dk.NLModel(m, Nv, Ni, devs, f * ppc)
    head = [f'# gmk {VERSION} dk | netlist {net} sha256 {sha(net, 8)} | set {opt["--set"] or "-"} | models {opt["--models"] or "-"} '
            f'{sha(opt["--models"], 8) if opt["--models"] else ""} | map {opt["--map"] or "-"} | load {opt["--load"] or "-"} | rs {rs:g}',
            '# floating at DC (common mode held by GMIN only): ' + (' | '.join(' '.join(g) for g in dk.dc_floating(
                el, [[v[1], None] for v in vs] + [list(dv['n'].values()) for dv in devs], gnd)) or '-'),
            f'# devices {len(devs)} (nl dims {nv}) | states {m["U"].shape[1]} | core (target-fit, UNVERIFIED): {" ".join(cores) or "off"}'
            f' | ignored params (axis b): ' + ('; '.join(f'{k_}: {" ".join(v) or "-"}' for k_, v in ignored.items()) or '-')
            + (f' | linearized at op (4b): {" ".join(d_["ref"] for d_ in lin)}' if lin else '')
            + (f' | pruned signal-dead: {len(dead_refs)}' if dead_refs else '')]
    if wm: head.append('# ' + wm)
    if unsup: head.append(f'# FAIL not modelled in dk (OPEN): {", ".join(unsup)}')
    return dict(model=model, head=head, ix=ix, m=m, devs=devs, el=el, vs=vs, unsup=unsup, ppc=ppc, f=f, po=po)


def per_auto(f, per):
    """periods to simulate: at least 1.5 s below 200 Hz, so LF poles (coupling caps, Lm resonance) have settled."""
    return per if per != 'auto' else (30 if f >= 200 else max(30, math.ceil(1.5 * f)))


def dk_sweep(S, levels, per, ana, at=None, amps=None):
    """sine sweep -> rows (in_dbu, out_dbu, gain, h2..h7, settled, amp). `at` = (node+, node-) whose fundamental sets the level
    (calibrated once per level unless `amps` gives the input amplitudes). settled = harmonics above -100 dBc agree within 0.3 dB
    between the last two analysis windows."""
    import numpy as np
    model, ppc, ix, u = S['model'], S['ppc'], S['ix'], S['m']['unit']
    probe = (u(ix(at[0])) - (u(ix(at[1])) if at[1] else 0)) if at else None
    rows = []; N = ana * ppc
    def harm(y, end):
        Y = np.abs(np.fft.rfft(y[len(y) - end - N:len(y) - end])) / N * 2; return [Y[ana * q] for q in range(1, 8)]
    for i_, lev in enumerate(levels):
        A = amps[i_] if amps else math.sqrt(2) * 0.7746 * 10 ** (lev / 20)
        for _ in range(2 if (at and not amps) else 1):
            t = np.arange(per * ppc); r = model.run(A * np.sin(2 * math.pi * t / ppc), probe)
            y, y2 = r if at else (r, None)
            if at and not amps:
                A *= math.sqrt(2) * 0.7746 * 10 ** (lev / 20) / (np.abs(np.fft.rfft(y2[-N:]))[ana] / N * 2)
        h, h0 = harm(y, 0), harm(y, N)
        db = lambda hh: [20 * math.log10(max(x, 1e-15) / hh[0]) for x in hh[1:]]
        settled = all(abs(a - b) < 0.3 for a, b in zip(db(h), db(h0)) if max(a, b) > -100)
        rows.append((lev, 20 * math.log10(h[0] / (math.sqrt(2) * 0.7746)), 20 * math.log10(h[0] / A), db(h), settled, A))
    return rows


def thd_pct(h): return 100 * math.sqrt(sum(10 ** (x / 10) for x in h))


def dk_nl(a):
    _raw_a = list(a)
    """gmk.py dk op|thd|fit|match ...  (non-linear DK; README)
      dk match <models.lib> <out.lib>       model cards reduced to what dk implements (for the ngspice twin run)
      dk op  <net> --models lib [--map m] [--set ..] [--gnd GND,0V] [--print N1,N2]
      dk thd <net> --models lib [--map m] [--set ..] [--load A,B=24k] [--rs 150] --in A,B --out C,D [--f 1000] [--levels 0,10,20]
             [--at N1,N2] [--per 30] [--ana 10] [--ppc auto] [--core off] [--csv f.csv]
             --at: level measured at those nodes (e.g. a transformer primary); csv adds thd_pct
      dk fit <net> ... --param T1_SAT --target target.csv   one named core parameter, bisection on the FIT row (first row),
             the other rows are the check; prints `ear` verdict lines; writes --csv (in_dbu,thd_pct) for `gmk ear`"""
    import numpy as np, dk
    mode, a = a[0], list(a[1:])
    _or_sp = '--oracle-spice' in a
    _or_mono = '--oracle-monolithic' in a
    _want_json = '--json' in a
    a = [x for x in a if x not in ('--oracle-spice', '--oracle-monolithic', '--json')]
    if mode == 'match':
        if len(a) != 2: usage_exit(dk_nl.__doc__)
        cards = dk.parse_models(a[0]); tg = lib_tags(a[0]); out = [f'* gmk {VERSION} dk match | from {a[0]} sha256 {sha(a[0], 8)} | parameters dk implements only']
        for name, (kind, p) in cards.items():
            if kind not in ('npn', 'pnp', 'd', 'njf', 'pjf', 'triode', 'opamp', 'opto', 'vca', 'ota', 'pentode'): out.append(f'* {name} {kind}: not implemented in dk'); continue
            card, dropped = dk.matched_card(name, kind, p)
            out += ([tg[name]['line']] if tg.get(name, {}).get('line') else []) + [f'* {name} dropped (axis b): {" ".join(dropped) or "-"}', card]
        open(a[1], 'w', encoding='utf-8').write('\n'.join(out) + '\n'); print('\n'.join(l for l in out if l.startswith('*'))); return
    opt = {'--board': None, '--set': '', '--close': '', '--gnd': 'GND,0V', '--map': '', '--models': None, '--load': '', '--in': None,
           '--out': None, '--f': '1000', '--levels': '0', '--per': 'auto', '--ana': '10', '--ppc': 'auto', '--csv': None, '--print': '',
           '--rs': '0', '--core': 'on', '--at': '', '--linearize': '', '--param': None, '--target': None, '--fit': '', '--config': '', '--outdir': None, '--name': 'gear', '--table': '', '--table-fs': '', '--table-vin': '',
           '--lo': '-30', '--hi': '0', '--pre': '0.05', '--atk': '0.2', '--rel': '0.5', '--fs': '48000', '--os': None, '--level': '0', '--dur': '0.05', '--bench-sec': '0.5', '--oracle-wav': None, '--cut': '', '--linearize-stage1': '', '--null': '-60', '--test-pots': '', '--names': '', '--vfs-in': '1', '--vfs-out': '1', '--test-freqs': '50,1000,15000'}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1: usage_exit(dk_nl.__doc__)
    net = a[0]
    if mode == 'partition':
        opt['--oracle-monolithic'] = _or_mono
        opt['--json'] = _want_json
        return dk_partition(net, opt)
    if mode == 'op':
        S = dk_setup(net, opt, prune_dead=False); x, ok = S['model'].dc()
        print('\n'.join(S['head'])); print(f'# op {"converged" if ok else "FAIL not converged"} | equilibrated cond(G) {dk.eq_cond(S["m"]["G"]):.2e}')
        for dv in S['devs']:
            if dv['kind'] == 'CORE': print(f'# core {dv["ref"]}: DC flux offset {dv["p"]["L0"]:.4g} V.s (LS {dv["p"]["LS"]:g})')
        for nm in [x_ for x_ in opt['--print'].split(',') if x_]:
            print(f'v({nm.lower()}) = {x[S["ix"](nm)] if S["ix"](nm) >= 0 else 0.0:.6e}')
        sys.exit(0 if ok and not S['unsup'] else 1)
    if not opt['--in'] or not opt['--out']: sys.exit(f'FAIL {mode} needs --in and --out')
    at = (opt['--at'].split(',') + [None])[:2] if opt['--at'] else None
    per, ana = per_auto(float(opt['--f']), opt['--per'] if opt['--per'] == 'auto' else int(opt['--per'])), int(opt['--ana'])
    if mode == 'thd':
        S = dk_setup(net, opt); rows = dk_sweep(S, [float(x_) for x_ in opt['--levels'].split(',')], per, ana, at)
        model = S['model']; st = model.stats
        out = S['head'] + [f'# f {S["f"]:g} Hz | in {opt["--in"]} out {opt["--out"]} | level at {opt["--at"] or "input"} | {per} periods, '
                           f'last {ana} analysed | fs {S["f"] * S["ppc"]:g} ({S["ppc"]}/period)',
                           f'# newton: {st["samples"]} samples, mean {st["iters"] / max(st["samples"], 1):.2f} it, max {st["max_iter"]}, '
                           f'not converged {st["fail"]} | op {"ok" if model.dc_ok else "FAIL"} | equilibrated cond(Aw) {model.cond:.2e}',
                           'in_dbu,out_dbu,gain_db,h2,h3,h4,h5,h6,h7' + (',thd_pct' if at else '')]
        out += [f'{lv:g},{od:.3f},{g:.3f},' + ','.join(f'{x_:.2f}' for x_ in h) + (f',{thd_pct(h):.5f}' if at else '') for lv, od, g, h, _, _ in rows]
        bad = [f'{r[0]:g}' for r in rows if not r[4]]
        if bad: out.insert(len(S['head']) + 1, f'# WARN not settled at {", ".join(bad)} dBu (last two windows differ > 0.3 dB): raise --per')
        if model.grid_warn(): out.insert(len(S['head']) + 1, '# ' + model.grid_warn())
        txt = '\n'.join(out) + '\n'
        if opt['--csv']: open(opt['--csv'], 'w', encoding='utf-8').write(txt)
        print(txt, end='')
        if st['fail'] or not model.dc_ok or S['unsup']: sys.exit(1)
        return
    if mode == 'fit':
        if not opt['--param'] or not opt['--target']: usage_exit(dk_nl.__doc__)
        if not opt['--param'].endswith('_SAT'): sys.exit('FAIL dk fit --param must end with _SAT (e.g. T1_SAT)')
        tg = [[float(x_) for x_ in l.split(',')] for l in open(opt['--target']) if l[:1].isdigit() or l[:1] == '-']
        ceiling = 'thd_max_pct' in open(opt['--target']).read()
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
        lo, hi = 1e-4, 1e2                                  # bisection in log(LS): THD falls as LS grows (monotone)
        if base >= want: sys.exit(f'FAIL circuit alone gives {base:.4f} % >= target {want} % at {lev0:g}: no room for the core')
        for _ in range(40):
            mid = math.sqrt(lo * hi)
            try: t_, _ = thd_at(mid, lev0)
            except (OverflowError, np.linalg.LinAlgError) as e: sys.exit(f'FAIL dk fit: solver diverged at {opt["--param"]}={mid:g} ({e})')
            if t_ > want: lo = mid
            else: hi = mid
            if hi / lo < 1.002: break
        val = hi if ceiling else math.sqrt(lo * hi)        # a ceiling must hold: take the side at or below it
        res = [(lv, thd_at(val, lv)[0]) for lv, _ in tg]
        out = [f'# gmk {VERSION} dk fit {opt["--param"]} = {val:.6g} | netlist {net} sha256 {sha(net, 8)} | target {opt["--target"]} '
               f'{sha(opt["--target"], 8)} | fit row {lev0:g} -> {want} % ({"ceiling" if ceiling else "point"}); other rows = check',
               f'# set {opt["--set"] or "-"} | rs {opt["--rs"]} | load {opt["--load"] or "-"} | f {opt["--f"]} Hz | level at {opt["--at"] or "input"}'
               f' | circuit without core at {lev0:g}: {base:.5f} % | {per} periods, settled', 'in_dbu,thd_pct']
        out += [f'{lv:g},{t_:.5f}' for lv, t_ in res]
        txt = '\n'.join(out) + '\n'
        if opt['--csv']: open(opt['--csv'], 'w', encoding='utf-8').write(txt)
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
        if opt['--csv']: open(opt['--csv'], 'w', encoding='utf-8').write(txt)
        print('\n'.join(out_l[:len(S['head']) + 2]) + (f' -> {opt["--csv"]}' if opt['--csv'] else ''))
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


def dk_emit(net, opt):
    """dk emit <net> --models lib --map m --config NAME=SET[;NAME=SET..] --name ns --outdir DIR [--load ..] [--rs ..] --in A,B --out C,D
    -> DIR/<ns>_dk.h (one gmkdk::Config per switch configuration; pots stay live) + DIR/gmk_dk_runtime.h."""
    import numpy as np
    cfgs = [c.split('=', 1) for c in opt['--config'].split(';') if c]
    outdir, ns_ = opt['--outdir'], opt['--name']
    if not outdir: sys.exit('FAIL dk emit needs --outdir DIR')
    os.makedirs(outdir, exist_ok=True)
    rows = {r: v for (b, r), v in audit_netlist.read(net)[0].items() if not opt['--board'] or b in (opt['--board'], None)}
    livepots = sorted({r for r, (t, v, p) in rows.items() if t in ('POT', 'RHEOSTAT') and '@' not in v})
    groups = sorted({r[:-1] if r[-1].isalpha() and len(r) > 2 and r[-2].isdigit() else r for r in livepots})
    tri = lambda Mx: [(i, j, float(Mx[i, j])) for i, j in zip(*np.nonzero(Mx))]
    fmt = lambda T: '{' + ','.join(f'{{{i},{j},{v!r}}}' for i, j, v in T) + '}'
    lines = [f'// GENERATED by gmk {VERSION} dk emit | netlist {os.path.basename(net)} sha256 {sha(net)} | models {opt["--models"]} '
             f'{sha(opt["--models"], 8) if opt.get("--models") else "-"} | map {opt.get("--map") or "-"} | do not edit',
             '// gmk dk inputs' + ''.join(f' | {k} {rel_or_abs(f, outdir)} sha256 {sha(f)}'
                                          for k, fl in (('models', opt.get('--models')), ('map', opt.get('--map'))) for f in (fl or '').split(',') if f),
             f'// gmk dk circuit | rs {float(opt.get("--rs") or 0):g} | load {opt.get("--load") or "-"} | gnd {opt.get("--gnd") or "-"}',   # 0.15.3: audit-4b must rebuild this
             '#pragma once', '#include "gmk_dk_runtime.h"',
             '// gmk:off generated by gmk dk emit',
             f'namespace {ns_} {{', f'inline const char* potGroups[] = {{{", ".join(chr(34) + g + chr(34) for g in groups) or "nullptr"}}};',
             f'constexpr int nPotGroups = {len(groups)};']
    names = []; tail = []
    dev_mask = 0; max_M = 0; max_NS = 0; max_NV = 0
    for name, st in cfgs:
        set_keys = {kv.split('=', 1)[0].strip() for kv in st.split(',') if '=' in kv}
        o2 = dict(opt); o2['--set'] = st + (',' if st else '') + ','.join(f'{g}=0.5' for g in groups if g not in set_keys)
        S = dk_setup(net, o2); m = S['m']
        if S['unsup']: sys.exit(f'FAIL {name}: not modelled in dk: {S["unsup"]}')
        G = m['G'].copy(); pots = []
        for e in S['el']:
            if e[0] != 'R': continue
            base = e[1].split('.')[0]
            if base not in livepots: continue
            ia, ib = m['ix'](e[2]), m['ix'](e[3])
            if ia < 0 and ib < 0: continue
            g = 1 / e[4]
            if ia >= 0: G[ia, ia] -= g
            if ib >= 0: G[ib, ib] -= g
            if ia >= 0 and ib >= 0: G[ia, ib] += g; G[ib, ia] += g
            grp = base[:-1] if base[-1].isalpha() and len(base) > 2 and base[-2].isdigit() else base
            tot = check_sync.si(rows[base][1].split('@')[0])
            pots.append((ia, ib, tot, 1 if e[1].endswith('.HI') else 0, groups.index(grp)))
        model = S['model']; devs = []
        for dv in S['devs']:
            p = dv['p']
            if dv['kind'] == 'Q': kind, pv = 1, [p[k_] for k_ in ('IS', 'BF', 'BR', 'NF', 'NR', 'VAF', 'VAR', 'IKF', 'IKR', 'ISE', 'NE', 'ISC', 'NC', 'NKF', 'RB', 'RC', 'RE')]
            elif dv['kind'] == 'D': kind, pv = 0, [p['IS'], p['N'], p['RS'], p.get('BV', 0.0), p.get('IBV', 1e-3), p.get('NBV') or 0.0]
            elif dv['kind'] == 'J': kind, pv = 3, [p[k_] for k_ in ('VTO', 'BETA', 'LAMBDA', 'IS', 'N', 'RD', 'RS')]
            elif dv['kind'] == 'V': kind, pv = 4, [p[k_] for k_ in ('MU', 'EX', 'KG1', 'KP', 'KVB', 'ISG', 'NG', 'GG', 'XI', 'CG')]
            elif dv['kind'] == 'OPAMP': kind, pv = 5, [p['A0'], p['VSL'], p['VMID'], p['VHALF']]
            elif dv['kind'] == 'OPAMP_O': kind, pv = 10, [p['VMID'], p['VHALF']]
            elif dv['kind'] == 'OPTO': kind, pv = 6, [p[k_] for k_ in ('IS_LED', 'N_LED', 'R_LED', 'I_REF', 'R_DARK', 'R_ON', 'GAMMA', 'TAU_A', 'TAU_R')] + [p.get('R_MIN', 0.0), 0.0]
            elif dv['kind'] == 'VCA': kind, pv = 7, [p[k_] for k_ in ('EC_MV', 'R_IN', 'I_MAX')]
            elif dv['kind'] == 'OTA': kind, pv = 8, [p[k_] for k_ in ('VT_OTA', 'IS_ABC', 'N_ABC')]
            elif dv['kind'] == 'PENTODE': kind, pv = 9, [p[k_] for k_ in ('MU', 'EX', 'KG1', 'KG2', 'KP', 'KVB', 'ISG', 'NG')]
            else: kind, pv = 2, [p['LS'], p['LM'], 0.0, p.get('HYST', 0.0), 0.0]
            dev_mask |= (1 << kind)
            pv += [0.0] * (17 - len(pv))
            devs.append(f'{{{kind},{dv["k"]},{{{",".join(repr(float(x)) for x in pv)}}},{{{",".join(str(x) for x in dv.get("wpos", []))}}},'
                        f'{{{",".join(repr(float(x)) for x in dv.get("wratio", []))}}}}}')
        max_M = max(max_M, int(m['M'])); max_NS = max(max_NS, int(m['U'].shape[1])); max_NV = max(max_NV, int(model.Nv.shape[0]))
        sets_c = dict(kv.split('=', 1) for kv in o2['--set'].split(',') if '=' in kv)
        pot0 = []
        for g_ in groups:
            v_ = next((setpos(sets_c, r_, set()) for r_ in livepots if (r_[:-1] if r_[-1].isalpha() and len(r_) > 2 and r_[-2].isdigit() else r_) == g_), None)
            pot0.append(min(max(float(v_ if v_ is not None else 0.5), 0.0), 1.0))
        vec = lambda v: fmt([(i, 0, float(v[i])) for i in np.nonzero(v)[0]])
        cid = 'cfg_' + re.sub(r'\W', '_', name)
        lines += [f'// {name}: --set {st} | M {m["M"]} states {m["U"].shape[1]} nl ports {model.Nv.shape[0]}',
                  f'inline const gmkdk::Config {cid} = {{"{name}", {m["M"]}, {m["U"].shape[1]}, {model.Nv.shape[0]},',
                  f'  {fmt(tri(G))},', f'  {fmt(tri(m["U"]))},', f'  {fmt(tri(m["Q"]))},', f'  {fmt(tri(model.Nv))},', f'  {fmt(tri(model.Ni))},',
                  f'  {vec(m["bu"])}, {vec(m["bdc"])}, {vec(m["d"])},', f'  {{{",".join(devs)}}},',
                  f'  {{{",".join(f"{{{a},{b},{t!r},{h},{g}}}" for a, b, t, h, g in pots)}}}, {len(groups)},',
                  f'  {{{",".join(repr(x) for x in pot0)}}}' + (f', {{}}, 0.0, {m["gshift"]!r}' if m.get('gshift') else '') + '};']
        names.append((name, cid)); tail.append((len(lines) - 1, bool(m.get('gshift')), not pots, name))
    lines += [f'constexpr int M = {max_M};',
              f'constexpr int NS = {max_NS};',
              f'constexpr int NV = {max_NV};',
              f'constexpr unsigned kDevMask = 0x{dev_mask:x}u;',
              f'inline const gmkdk::Config* configs[] = {{{", ".join("&" + c for _, c in names)}}};',
              f'constexpr int nConfigs = {len(names)};', f'inline const char* configNames[] = {{{", ".join(chr(34) + n + chr(34) for n, _ in names)}}};', '}', '// gmk:on', '']
    if opt.get('--table'):
        lines = _emit_tables(lines, tail, opt, outdir, ns_, net, cfgs)
    open(os.path.join(outdir, f'{ns_}_dk.h'), 'w').write('\n'.join(lines))
    rt_src, rt_dst = os.path.join(KIT, 'templates', 'gmk_dk_runtime.h'), os.path.join(outdir, 'gmk_dk_runtime.h')
    if os.path.isfile(rt_dst) and sha(rt_dst) != sha(rt_src):        # 0.15.3: a hand-edited runtime (e.g. a ported fast path) was overwritten silently
        bak = f'{rt_dst}.bak-{sha(rt_dst, 8)}'; shutil.copy2(rt_dst, bak)
        print(f'WARN gmk_dk_runtime.h in {outdir} differs from the kit runtime: saved as {os.path.basename(bak)}, replaced by the kit copy '
              f'(kit runtime has GMK_DK_FASTPATH / GMK_DK_NEWTON_TOL opt-ins; move hand edits there or diff the .bak)')
    shutil.copy(rt_src, outdir)
    print(f'{ns_}_dk.h: {len(names)} configs, pot groups {groups or "-"} -> {outdir}')




def _emit_tables(lines, tail, opt, outdir, ns_, net, cfgs):
    """--table K,R,N|auto [--table-fs 96000,...]: port table per config without live pots and per solve rate that passes the tablegen gate (0.16.28)."""
    import tempfile
    from gmk import tablegen
    spec = opt['--table']; k, r, N = (2, 3, 512) if spec == 'auto' else (int(x) for x in spec.split(','))
    rates = [float(x) for x in opt['--table-fs'].split(',') if x] or tablegen.solve_rates(int(opt.get('--os') or 8))
    vin = float(opt.get('--table-vin') or opt.get('--vfs-in') or 1)
    kit_rt = os.path.join(KIT, 'templates', 'gmk_dk_runtime.h')
    tmps = []
    got = {}
    for idx, (li, gs, ok, nm) in enumerate(tail):
        if not ok: print(f'WARN --table: config {nm} has live pots, no table (the table is for fixed circuits)'); continue
        def build(tabs, idx=idx):
            d = tempfile.mkdtemp(prefix='gmk_tblh_'); tmps.append(d)
            open(os.path.join(d, f'{ns_}_dk.h'), 'w').write('\n'.join(with_tables_apply(lines, tail, idx, tabs) if tabs else lines))
            shutil.copy(kit_rt, d); return d
        try: t = tablegen.make(build, ns_, idx, rates, k, r, N, vin, log=print)
        except Exception as e: print(f'WARN --table config {nm}: {e}: Newton'); t = {}
        if t: got[idx] = t
    for d in tmps: shutil.rmtree(d, ignore_errors=True)
    out = list(lines)
    for idx, t in got.items(): out = with_tables_apply(out, tail, idx, t)
    return out

def with_tables_apply(ls, tail, idx, tabs):
    li, gs, ok, nm = tail[idx]; ls = list(ls)
    assert ls[li].endswith('};'); ls[li] = ls[li][:-2] + ('' if gs else ', {}, 0.0, 0.0') + ', {' + ','.join(tabs.values()) + '}};'
    return ls

def _pot_skew(net, board, group):
    """Host knob travel from the pot's taper letter (10kA log: 15 % of the track at half travel; C reverse log: 85 %). The parameter stays the track position."""
    for (b, r), (t, v, _p) in audit_netlist.read(net)[0].items():
        if board and b not in (board, None) or t not in ('POT', 'RHEOSTAT') or not (r == group or r[:-1] == group): continue
        k = str(v).split('@')[0].strip().upper()[-1:]
        return math.log(0.5) / math.log(0.15) if k == 'A' else math.log(0.5) / math.log(0.85) if k == 'C' else 1.0
    return 1.0


def _merge_cfgs_set(cfg_str, set_str):
    """Merge global --set defaults into each --config entry without overriding keys already specified per config."""
    if not cfg_str: return 'MAIN=' + (set_str or '')
    if not set_str: return cfg_str
    extra_kvs = [kv.strip() for kv in set_str.split(',') if '=' in kv]
    if not extra_kvs: return cfg_str
    out = []
    for c in cfg_str.split(';'):
        if not c: continue
        name, st = c.split('=', 1) if '=' in c else (c, '')
        have = {kv.split('=', 1)[0].strip() for kv in st.split(',') if '=' in kv}
        add = [kv for kv in extra_kvs if kv.split('=', 1)[0].strip() not in have]
        merged = ','.join(x for x in (st.strip(), *add) if x)
        out.append(f'{name}={merged}')
    return ';'.join(out)


def bridge_controls(src_dir, ns_, net=None, board=None, names=''):
    """Params.h + Block.h of a bridge product: Drive/Output/Mix + one control per circuit pot + switch configuration.
    (Before 0.16.13 the compressor-demo controls stayed and no pot of the circuit could be moved.)"""
    h = open(os.path.join(src_dir, f'{ns_}_dk.h'), encoding='utf8').read()
    q = lambda name: re.findall(r'"([^"]*)"', re.search(name + r'\[\] = \{([^}]*)\}', h).group(1))
    groups, cfgs = q('potGroups'), q('configNames')
    pot0 = re.findall(r'\},\s*\d+,\s*\{([0-9.eE+, -]*)\}', h)  # pot0 right after `{pots}, npotgroups,` (works for plain, gshift, --table, and dk partition)
    defs = [float(x) for x in pot0[0].split(',') if x.strip()] if pot0 else []
    nm = dict(kv.split('=', 1) for kv in names.split(',') if '=' in kv)
    if set(nm) - set(groups): sys.exit(f'FAIL dk bridge --names: no pot {", ".join(sorted(set(nm) - set(groups)))} (pots: {", ".join(groups) or "-"})')
    has_drv_pot = any('DRIVE' in g.upper() or 'GAIN' in g.upper() for g in groups)
    has_out_pot = any('OUT' in g.upper() or 'LEVEL' in g.upper() for g in groups)
    drv_lbl, drv_hi = ('Input Trim dB', 12) if has_drv_pot else ('Drive dB', 24)
    out_lbl, out_hi = ('Output Trim dB', 12) if has_out_pot else ('Output dB', 24)
    ctl = [('drive', drv_lbl, -24, drv_hi, 0, 0.1, 1.0), ('output', out_lbl, -48, out_hi, 0, 0.1, 1.0), ('mix', 'Mix', 0, 1, 1, 0.001, 1.0)]
    ctl += [('pot_' + re.sub(r'\W', '_', g), nm.get(g, g), 0, 1, defs[i] if i < len(defs) else 0.5, 0.001, _pot_skew(net, board, g) if net else 1.0) for i, g in enumerate(groups)]
    if len(cfgs) > 1: ctl.append(('config', 'Mode', 0, len(cfgs) - 1, 0, 1, 1.0))
    arr = lambda k: ','.join(f'{float(c[k]):.6g}' + ('f' if float(c[k]) != int(float(c[k])) else '') for c in ctl)
    cstr = lambda k: ','.join('"' + c[k].replace('\\', '').replace('"', '') + '"' for c in ctl)
    base_h = open(os.path.join(src_dir, 'Params.h'), encoding='utf8').read()
    tail = base_h[base_h.index('static_assert(kParamCount>0'):]
    params = f"""#pragma once
// GENERATED by gmk {VERSION} dk bridge: controls of the circuit (GMK dk bridge). Re-run dk bridge after a netlist/config change.
#include <iterator>
#include <limits>
namespace vdl_comp {{
inline constexpr int kParamCount={len(ctl)};
inline constexpr const char* kId[]={{{cstr(0)}}};
inline constexpr const char* kName[]={{{cstr(1)}}};
inline constexpr float kMin[]={{{arr(2)}}},kMax[]={{{arr(3)}}},kDefault[]={{{arr(4)}}},kStep[]={{{arr(5)}}};
inline constexpr float kSkew[]={{{arr(6)}}};   // host knob travel (pot taper A/C in the netlist); the parameter value is the track position, as in --set
inline constexpr int kConfigCount={len(cfgs)};
inline constexpr const char* kConfigNames[]={{{','.join('"' + c.replace('"', '') + '"' for c in cfgs)}}};
static_assert(std::size(kSkew)==kParamCount,"kSkew size mismatch");
static_assert(std::size(kConfigNames)==kConfigCount,"kConfigNames size mismatch");

""" + tail
    sets = ''.join(f't.model.pot[{i}]=p[{3 + i}];' for i in range(len(groups)))
    if groups: sets += 't.model.usePots=true;'
    if len(cfgs) > 1: sets += f't.model.config=int(p[{3 + len(groups)}]+0.5f);'
    block = f"""#pragma once
// GENERATED by gmk {VERSION} dk bridge (GMK dk bridge): host controls -> circuit model.
#include "CompRuntime.h"
#include "Params.h"
namespace vdl_comp {{
static_assert(kParamCount=={len(ctl)},"Re-run gmk dk bridge");
struct Block {{
 CompRuntime runtime; double rate=48000;
 void prepare(double sr,int) noexcept {{rate=sr;runtime.prepare(sr);}}
 void reset() noexcept {{runtime.reset();}}
 int latencySamples() const noexcept {{return CompRuntime::kLatency;}}
 static Targets targets(const float* p,bool bypass) noexcept {{
  Targets t;t.driveDb=p[0];t.outputDb=p[1];t.mix=p[2];t.bypass=bypass;{sets}return t;
 }}
 void process(float* const* ch,int nc,int n,const float* p,bool bypass,const float* const* sc=nullptr,int scChannels=0) noexcept {{runtime.process(ch,nc,n,targets(p,bypass),sc,scChannels);}}
}};
}}
"""
    for fn, text in (('Params.h', params), ('Block.h', block)):
        dst = os.path.join(src_dir, fn)
        old = open(dst, encoding='utf8').read()
        if 'GMK dk bridge' not in old:
            shutil.copy2(dst, f'{dst}.bak-{sha(dst, 8)}')       # base / hand-written file is kept next to it
        open(dst, 'w', encoding='utf8').write(text)
    print(f'dk bridge: controls {[c[0] for c in ctl]} -> Params.h, Block.h')


def dk_bridge(net, opt):
    """dk bridge <net> --models lib --map m --outdir <dsp_dir> --in A[,B] --out C[,D] [--config ...] [--name ns]
    Emit <ns>_dk.h + gmk_dk_runtime.h into <dsp_dir>/source and generate a CompModel.h adapter for VDL_COMP_DSP_Base."""
    dsp_dir = opt.get('--outdir')
    if not dsp_dir: sys.exit('FAIL dk bridge needs --outdir <proj/dsp>')
    src_dir = os.path.join(dsp_dir, 'source')
    missing = [f for f in ('Params.h', 'Transport.h') if not os.path.isfile(os.path.join(src_dir, f))]
    if missing: sys.exit(f'FAIL dk bridge: {", ".join(missing)} not found in {src_dir}; --outdir must be the dsp/ folder of a project made by `gmk.py init <dir> --comp-base`')
    ns_ = opt.get('--name') or 'gear'
    os_f = int(opt.get('--os') or 8)          # total oversampling of the circuit solve (runtime gives 2x, the adapter the rest)
    if os_f not in (2, 4, 8): sys.exit('FAIL dk bridge --os must be 2, 4 or 8')
    cfgs_str = _merge_cfgs_set(opt.get('--config'), opt.get('--set'))
    o_emit = dict(opt); o_emit['--os'] = str(os_f); o_emit['--outdir'] = src_dir; o_emit['--name'] = ns_; o_emit['--config'] = cfgs_str
    if opt.get('--cut'):
        dk_partition(net, o_emit)
    else:
        dk_emit(net, o_emit)
    bridge_controls(src_dir, ns_, net, opt.get('--board'), opt.get('--names') or '')
    vin_, vout_ = float(opt.get('--vfs-in') or 1), float(opt.get('--vfs-out') or 1)
    if not (vin_ > 0 and vout_ > 0): sys.exit('FAIL dk bridge --vfs-in/--vfs-out must be > 0 volts')
    comp_h = os.path.join(src_dir, 'CompModel.h')
    open(comp_h, 'w', encoding='utf8').write(f"""#pragma once
#define GMK_DK_BRIDGE 1
// GENERATED by gmk {VERSION} dk bridge: VDL_COMP_DSP_Base adapter for the Gear Mod Kit DK model {ns_}_dk.h. Do not edit;
// re-run `gmk.py dk bridge`. Circuit units: 1.0 float = {vin_:g} V at --in and {vout_:g} V at --out (--vfs-in / --vfs-out).
// Controls: the circuit's pots are the gear controls (setPot, positions of the emitted config by default).
// ModelTargets (threshold/ratio/attack/release/knee) are NOT used by a circuit model.
// Oversampling: the runtime calls processFrame at 2x; this adapter solves the circuit at {os_f}x a 44.1/48 kHz host (--os), and halves the
// factor per octave of host rate (88.2/96 kHz: half, 176.4/192 kHz: a quarter, never below 1x host): same solve rate, same alias, same CPU. Latency is constant.
// 1x host (0.16.25): the second frame of each pair is the host sample itself (centre tap of the runtime's half-band), so only that one is solved.
// Metering: grDb() = small-signal gain at 1 kHz (linearised at the operating point of the last prepare/reset) minus the
// RMS output/input ratio, >= 0: level-dependent gain loss only, not insertion loss or EQ of the circuit.
#include <algorithm>
#include <array>
#include <cmath>
#include "{ns_}_dk.h"
#include "Transport.h"

namespace vdl_comp {{
constexpr int kMaxPots = std::max({ns_}::nPotGroups, 1);
struct ModelTargets {{
    float thresholdDb=-18, ratio=4, attackMs=10, releaseMs=100, kneeDb=6;
    std::array<float, size_t(kMaxPots)> pot{{}};
    bool usePots = false;   // false: keep the positions of the emitted config / setPot()
    int config = 0;         // switch configuration ({ns_}::configNames)
}};
inline float safe(float x, float lo, float hi, float fallback) noexcept {{
    return std::isfinite(x) ? std::clamp(x, lo, hi) : fallback;
}}
constexpr int latencyOf(int s) noexcept {{ return s == 1 ? 0 : (s == 2 ? 14 : 20); }}      // 2x samples
struct CompModel {{
    CompModel() = default;
    CompModel(const CompModel&) = delete;                      // the right channel's Model points into the left one (tblShare): a copy would dangle
    CompModel& operator=(const CompModel&) = delete;
    static constexpr double kVfsIn = {vin_!r}, kVfsOut = {vout_!r};   // volts at 1.0 full scale
    static constexpr int kOs = {os_f};
    static constexpr int kSub = kOs / 2;                       // circuit solves per processFrame at 44.1/48 kHz
    static int subAt(double osRate) noexcept {{ int s = kSub; for (double r = 1.1 * 96000.0; s > 1 && osRate > r; r *= 2.0) s /= 2; return s; }}
    // the solve rate asked by --os is below the 2x rate of the runtime (--os 2 at 96 kHz, --os 2/4 at 192 kHz): solve once per host sample
    static bool onceAt(double osRate) noexcept {{ return osRate > 1.1 * 48000.0 * kOs; }}
    int sub = kSub, phase = 0;
    bool once = false;
    // halfband pair delay 13 lower-rate samples + 2 pad samples per chain: even integer at 2x
    static constexpr int kLatencyOs = latencyOf(kSub);
    static constexpr double kGrRefHz = 1000.0;
    double rate = 96000.0, inEnv = 0.0, outEnv = 0.0, envCoeff = 0.0, lastGrDb = 0.0, restGainDb = 0.0;
    bool restGainOk = false;
    std::array<double, {ns_}::nConfigs> restGainCache_{{}};
    std::array<bool, {ns_}::nConfigs> restGainCacheOk_{{}};
    ModelTargets t;
    std::array<std::array<gmkdk::Model, {ns_}::nConfigs>, 2> dk_;
    std::array<double, size_t(kMaxPots)> pots_{{}}, potTarget_{{}};
    int cfg_ = 0, prevCfg_ = 0, wantCfg_ = 0, tick_ = 0, grTick_ = 0;
    double fade_ = 1.0, fadeStep_ = 0.0, potCoeff_ = 0.0;
    bool potsMoving_ = false, primed_ = false;
    struct Stage {{
        vdl::Up2<2 * vdl::kBM + 2, vdl::kBM> up1{{vdl::kBE}}, up2{{vdl::kBE}};
        vdl::Down2<2 * vdl::kBM + 2, vdl::kBM> down1{{vdl::kBE}}, down2{{vdl::kBE}};
        float pad[2] = {{0.0f, 0.0f}}; int pp = 0;
        float hold[kLatencyOs + 1] = {{}}; int hp = 0;             // keeps the reported latency when the host rate needs fewer stages
        float delayN(float v, int n) noexcept {{ if (n <= 0) return v; const float o = hold[hp]; hold[hp] = v; if (++hp >= n) hp = 0; return o; }}
        void reset() noexcept {{
            std::fill(std::begin(hold), std::end(hold), 0.0f); hp = 0;
            up1.reset(); up2.reset(); down1.reset(); down2.reset();
            pad[0] = pad[1] = 0.0f; pp = 0;
        }}
        float delay2(float v) noexcept {{ const float o = pad[pp]; pad[pp] = v; pp ^= 1; return o; }}
    }};
    std::array<Stage, 2> st_;
    void prepare(double osRate) noexcept {{
        sub = subAt(osRate); once = sub == 1 && onceAt(osRate); phase = 0;
        rate = once ? 0.5 * osRate : osRate;                       // frames solved per second
        inEnv = 0.0; outEnv = 0.0; lastGrDb = 0.0;
        envCoeff = 1.0 - std::exp(-1.0 / (0.010 * std::max(rate, 1.0)));
        fadeStep_ = 1.0 / (0.025 * std::max(rate, 1.0));
        potCoeff_ = 1.0 - std::exp(-8.0 / (0.010 * std::max(rate, 1.0)));
        cfg_ = prevCfg_ = wantCfg_ = 0; fade_ = 1.0; tick_ = 0; potsMoving_ = false; primed_ = false;
        const auto& c0 = *{ns_}::configs[0];
        for (int g = 0; g < {ns_}::nPotGroups; ++g) pots_[size_t(g)] = size_t(g) < c0.pot0.size() ? c0.pot0[size_t(g)] : 0.5;
        potTarget_ = pots_;
        for (size_t c = 0; c < dk_.size(); ++c) {{
            auto& ch = dk_[c];
            for (int k = 0; k < {ns_}::nConfigs; ++k) {{
                ch[size_t(k)].tblShare = c ? &dk_[0][size_t(k)] : nullptr;      // 0.16.30: right channel reads the left channel's port table (built once)
                ch[size_t(k)].prepare(*{ns_}::configs[k], rate * sub, {ns_}::nPotGroups ? pots_.data() : nullptr);
                ch[size_t(k)].setRtMode(true);
                if (c == 0) {{
                    ch[size_t(k)].prepareGainAt();
                    const double g = ch[size_t(k)].gainAt(std::min(kGrRefHz, 0.25 * rate * sub)) * kVfsIn / kVfsOut;
                    restGainCacheOk_[size_t(k)] = std::isfinite(g) && g > 1e-9;
                    restGainCache_[size_t(k)] = restGainCacheOk_[size_t(k)] ? 20.0 * std::log10(g) : 0.0;
                }}
            }}
        }}
        for (auto& s : st_) s.reset();
        restGainOk = restGainCacheOk_[0]; restGainDb = restGainCache_[0];
    }}
    void reset() noexcept {{
        inEnv = 0.0; outEnv = 0.0; lastGrDb = 0.0; fade_ = 1.0; prevCfg_ = cfg_; primed_ = false; phase = 0;
        for (auto& ch : dk_) settle(ch[size_t(cfg_)], true);
        for (auto& s : st_) s.reset();
        dk_[0][size_t(cfg_)].prepareGainAt();
        updateRestGain();
        restGainCacheOk_[size_t(cfg_)] = restGainOk;
        restGainCache_[size_t(cfg_)] = restGainDb;
    }}
    // Direct (unsmoothed) pot position; from the host use ModelTargets::pot.
    void setPot(int group, double val01) noexcept {{
        if (group < 0 || group >= {ns_}::nPotGroups) return;
        pots_[size_t(group)] = potTarget_[size_t(group)] = std::isfinite(val01) ? std::clamp(val01, 0.0, 1.0) : 0.5;
        applyPots();
        updateRestGain();
    }}
    void setTargets(const ModelTargets& in) noexcept {{
        t.thresholdDb = safe(in.thresholdDb, -60, 0, -18);
        t.ratio = safe(in.ratio, 1, 20, 4);
        t.attackMs = safe(in.attackMs, 0.1f, 200, 10);
        t.releaseMs = safe(in.releaseMs, 5, 3000, 100);
        t.kneeDb = safe(in.kneeDb, 0, 24, 6);
        wantCfg_ = std::clamp(in.config, 0, {ns_}::nConfigs - 1);
        if (wantCfg_ != cfg_ && fade_ >= 1.0) {{
            prevCfg_ = cfg_; cfg_ = wantCfg_;
            for (auto& ch : dk_) {{
                if ({ns_}::nPotGroups) ch[size_t(cfg_)].setPots(pots_.data(), false);
                ch[size_t(cfg_)].resetStatesToDC();
            }}
            fade_ = primed_ ? 0.0 : 1.0;
            restGainOk = restGainCacheOk_[size_t(cfg_)]; restGainDb = restGainCache_[size_t(cfg_)];
        }}
        if (in.usePots) {{
            for (int g = 0; g < {ns_}::nPotGroups; ++g) {{
                const double v = safe(in.pot[size_t(g)], 0.0f, 1.0f, 0.5f);
                if (std::abs(v - potTarget_[size_t(g)]) > 1e-6) {{ potTarget_[size_t(g)] = v; potsMoving_ = true; }}
            }}
            if (!primed_ && potsMoving_) {{      // first block after prepare/reset: jump, no sweep from the defaults (RT-safe: no dc() solve)
                pots_ = potTarget_; potsMoving_ = false; applyPots();
                for (auto& ch : dk_) ch[size_t(cfg_)].resetStatesToDC();
                updateRestGain();
            }}
        }}
    }}
    double grDb() const noexcept {{ return lastGrDb; }}
    void processFrame(const float* input, const float* /*sc*/, float* output, int channels) noexcept {{
        const int n = std::min(channels, 2);
        double inSq = 0.0, outSq = 0.0;
        if (once && (phase ^= 1)) {{                                 // interpolated frame: not solved; the runtime's decimator takes the other one
            for (int c = 0; c < channels; ++c) output[c] = c < n ? 0.0f : input[c];
            return;
        }}
        primed_ = true;
        if (potsMoving_ && ++tick_ >= 8) smoothPots();
        const bool fading = fade_ < 1.0;
        float u[2][4] = {{}}, v[2][4] = {{}};
        for (int c = 0; c < n; ++c) {{
            const float x = input[c];
            auto& s = st_[size_t(c)];
            u[c][0] = x;
            if (sub == 2) s.up1.process(x, u[c][0], u[c][1]);
            if (sub == 4) {{ float a, b; s.up1.process(x, a, b); s.up2.process(a, u[c][0], u[c][1]); s.up2.process(b, u[c][2], u[c][3]); }}
        }}
        if (n == 2 && !fading) {{
            auto& m0 = dk_[0][size_t(cfg_)];
            auto& m1 = dk_[1][size_t(cfg_)];
            for (int k = 0; k < sub; ++k) {{
                double y0 = 0.0, y1 = 0.0;
                m0.processStereo(m1, double(u[0][k]) * kVfsIn, double(u[1][k]) * kVfsIn, y0, y1);
                v[0][k] = float(y0 / kVfsOut);
                v[1][k] = float(y1 / kVfsOut);
            }}
        }} else {{
            for (int c = 0; c < n; ++c) {{
                for (int k = 0; k < sub; ++k) {{
                    const double uv = double(u[c][k]) * kVfsIn;
                    double y = dk_[size_t(c)][size_t(cfg_)].process(uv);
                    if (fading) {{
                        const double old = dk_[size_t(c)][size_t(prevCfg_)].process(uv);
                        y = old + fade_ * (y - old);
                    }}
                    v[c][k] = float(y / kVfsOut);
                }}
            }}
        }}
        for (int c = 0; c < n; ++c) {{
            auto& s = st_[size_t(c)];
            float y = v[c][0];
            if (sub == 2) {{ const float a = s.delay2(v[c][0]), b = s.delay2(v[c][1]); y = s.down1.process(a, b); }}
            if (sub == 4) {{
                float d[4]; for (int k = 0; k < 4; ++k) d[k] = s.delay2(v[c][k]);
                const float a = s.down2.process(d[0], d[1]);      // one filter, in stream order
                const float b = s.down2.process(d[2], d[3]);
                y = s.down1.process(a, b);
            }}
            y = s.delayN(y, (kLatencyOs - latencyOf(sub)) / (once ? 2 : 1));
            const float yOut = once ? 2.0f * y : y;                 // centre tap of the decimator = 0.5
            output[c] = yOut;
            inSq += double(input[c]) * input[c];
            outSq += double(yOut) * yOut;
        }}
        if (fading) {{
            fade_ = std::min(1.0, fade_ + fadeStep_);
            if (fade_ >= 1.0 && wantCfg_ != cfg_) {{
                prevCfg_ = cfg_; cfg_ = wantCfg_;
                for (auto& ch : dk_) {{
                    if ({ns_}::nPotGroups) ch[size_t(cfg_)].setPots(pots_.data(), false);
                    ch[size_t(cfg_)].resetStatesToDC();
                }}
                fade_ = 0.0;
                restGainOk = restGainCacheOk_[size_t(cfg_)]; restGainDb = restGainCache_[size_t(cfg_)];
            }}
        }}
        for (int c = n; c < channels; ++c) output[c] = input[c];
        inEnv += envCoeff * (inSq / std::max(n, 1) - inEnv);
        outEnv += envCoeff * (outSq / std::max(n, 1) - outEnv);
        if (++grTick_ >= 32) {{
            grTick_ = 0;
            lastGrDb = (restGainOk && inEnv > 1e-24 && outEnv > 1e-24)
                       ? std::max(0.0, restGainDb - 10.0 * std::log10(outEnv / inEnv)) : 0.0;
        }}
    }}
private:
    static void settle(gmkdk::Model& m, bool allowDc = false) noexcept {{ if (allowDc && m.dcStale) m.recomputeDC(); else m.resetStatesToDC(); }}
    void applyPots() noexcept {{
        if ({ns_}::nPotGroups) for (auto& ch : dk_) ch[size_t(cfg_)].setPots(pots_.data(), false);
    }}
    void smoothPots() noexcept {{
        tick_ = 0;
        bool moving = false;
        for (int g = 0; g < {ns_}::nPotGroups; ++g) {{
            const size_t i = size_t(g);
            pots_[i] += potCoeff_ * (potTarget_[i] - pots_[i]);
            if (std::abs(potTarget_[i] - pots_[i]) < 1e-4) pots_[i] = potTarget_[i];
            else moving = true;
        }}
        potsMoving_ = moving;
        applyPots();
        if (!moving) updateRestGain();
    }}
    void updateRestGain() noexcept {{
        const double g = dk_[0][size_t(cfg_)].gainAt(std::min(kGrRefHz, 0.25 * rate * sub)) * kVfsIn / kVfsOut;
        restGainOk = std::isfinite(g) && g > 1e-9;
        restGainDb = restGainOk ? 20.0 * std::log10(g) : 0.0;
    }}
}};
}} // namespace vdl_comp
""")
    print(f'dk bridge: CompModel.h + {ns_}_dk.h + gmk_dk_runtime.h -> {src_dir}')
    if not opt.get('--os'): print('dk bridge: no --os given = 8x, 2-4 times the CPU many circuits need: run `gmk.py os-pick` with the same options and bridge again with the --os it prints')

def dk_verify_cpp(net, opt):
    """dk verify-cpp <net> --models lib --map m [--config NAME=SET;..] [--name ns] [--outdir DIR] --in A[,B] --out C[,D]
       [--fs 48000] [--os 4] [--f 1000] [--level 0] [--dur 0.05] [--bench-sec 0.5]
    Automated WP6 pipeline: emit -> check_sync -> g++ -Werror -> null <= -120 dB -> CPU benchmark -> aliasing floor."""
    import tempfile, numpy as np
    keep_out = bool(opt.get('--outdir'))
    want_json = bool(opt.get('--json'))
    outdir = os.path.abspath(opt['--outdir'] or tempfile.mkdtemp(prefix='gmk_vcpp_'))
    os.makedirs(outdir, exist_ok=True)
    ns_ = opt.get('--name') or 'gear'
    cfgs_str = _merge_cfgs_set(opt.get('--config'), opt.get('--set'))
    o_emit = dict(opt); o_emit['--outdir'] = outdir; o_emit['--name'] = ns_; o_emit['--config'] = cfgs_str
    j_cfgs = []; j_oracle = {}
    hdr = os.path.join(outdir, f'{ns_}_dk.h')
    def _hdr_is_partitioned(p):
        if not os.path.exists(p): return False
        txt = open(p, encoding='utf-8', errors='replace').read()
        l1 = txt.splitlines()[0] if txt else ''
        return (bool(re.match(r'^//\s*GENERATED\s+by\s+gmk\s+\S+\s+dk\s+partition\s*\|', l1))
                and bool(re.search(r'\|\s*partitioned\s+@\s+\S+', txt))
                and bool(re.search(r'"\w+_S1"', txt)) and bool(re.search(r'"\w+_S2"', txt)))
    is_partitioned = keep_out and _hdr_is_partitioned(hdr)
    null_lim = float(opt.get('--null') or -60.0) if is_partitioned else -120.0
    work_dir = tempfile.mkdtemp(prefix='gmk_vcpp_run_')
    model_cls = 'gmkdk::StageChain' if is_partitioned else 'gmkdk::Model'
    try:
        if not is_partitioned:
            dk_emit(net, o_emit)
        import shlex as _shlex
        if opt.get('_raw_a'):
            _rg = os.path.relpath(GMK).replace('\\', '/')
            print('# cmd: python3 -I ' + ' '.join(_shlex.quote(x) for x in [_rg, 'dk', *opt['_raw_a']]))
        print(f'# netlist {net} sha256 {sha(net, 8)}')
        print(f'# mode: {"partitioned" if is_partitioned else "monolithic"}')
        print(dsp_stamp_line('.'))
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
        N_alias = max(4096, 1 << int(math.ceil(math.log2(max(4096, int(0.05 * fs_eff))))))
        drv = os.path.join(work_dir, 'verify_dk.cpp'); binp = os.path.join(work_dir, 'verify_dk' + ('.exe' if os.name == 'nt' else ''))
        open(drv, 'w', encoding='utf-8').write(f"""#include "{ns_}_dk.h"
#include <cstdio>
#include <cmath>
#include <chrono>
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif
int main() {{
    const double fs = {fs_eff!r}, f = {f_sig!r}, amp = {amp!r}, fa = {f_alias!r};
    const int N = {N}, Mb = {M_bench}, Na = {N_alias};
    for (int c = 0; c < {ns_}::nConfigs; ++c) {{
        {model_cls} m;
        m.prepare(*{ns_}::configs[c], fs, nullptr);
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
        all_ok = cs_ok
        for idx, (cname, st) in enumerate(cfgs):
            set_keys = {kv.split('=', 1)[0].strip() for kv in st.split(',') if '=' in kv}
            o2 = dict(opt); o2['--set'] = st + (',' if st else '') + ','.join(f'{g}=0.5' for g in groups if g not in set_keys)
            S = dk_setup(net, o2); S['model'].set_fs(fs_eff)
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
            j_cfgs.append({'name': cname, 'pass': ok_c, 'null_db': round(null_db, 4), 'dc_err_v': dc_err, 'ns_per_spl': round(ns_ps, 3), 'cpu_pct': round(cpu_pct, 3), 'alias_dbc': round(spur_db, 2)})
            print(f'{cname:12s}: null {null_db:7.2f} dB ({"PASS" if null_db <= null_lim else "FAIL"} <= {null_lim:g} dB) | dc {dc_err:.1e} V ({"PASS" if dc_err <= 1e-4 else "FAIL"} <= 1e-4) | CPU {ns_ps:7.1f} ns/spl ({cpu_pct:5.2f}% @ {fs_eff/1000:g}k, {xrt:5.1f}x RT) | nl={nv_c} state={st_c} newton={mit_c:.2f}/{mx_c} | alias@{f_alias/1000:g}k {spur_db:6.1f} dBc (re max(15k, 1k out))')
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
                    sr = [l.split(',') for l in open(ng_csv) if l[:1].isdigit() or l[:1] == '-']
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
        if want_json:
            import json; print(json.dumps(json_schema_v1('dk verify-cpp', bool(all_ok), compile=True, check_sync=bool(cs_ok), configs=j_cfgs, oracle=j_oracle)))
        if not all_ok: sys.exit(1)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
        if not keep_out:
            shutil.rmtree(outdir, ignore_errors=True)


def _config_cpp_literal(name, S, rows, livepots, groups, pot0, dc_out_sub=0.0):
    import numpy as np
    m = S['m']; model = S['model']
    tri = lambda Mx: [(i, j, float(Mx[i, j])) for i, j in zip(*np.nonzero(Mx))]
    fmt = lambda T: '{' + ','.join(f'{{{i},{j},{v!r}}}' for i, j, v in T) + '}'
    vec = lambda v: fmt([(i, 0, float(v[i])) for i in np.nonzero(v)[0]])
    G = m['G'].copy(); pots = []
    for e in S['el']:
        if e[0] != 'R': continue
        base = e[1].split('.')[0]
        if base not in livepots: continue
        ia, ib = m['ix'](e[2]), m['ix'](e[3])
        if ia < 0 and ib < 0: continue
        g = 1 / e[4]
        if ia >= 0: G[ia, ia] -= g
        if ib >= 0: G[ib, ib] -= g
        if ia >= 0 and ib >= 0: G[ia, ib] += g; G[ib, ia] += g
        grp = base[:-1] if base[-1].isalpha() and len(base) > 2 and base[-2].isdigit() else base
        tot = check_sync.si(rows[base][1].split('@')[0])
        pots.append((ia, ib, tot, 1 if e[1].endswith('.HI') else 0, groups.index(grp)))
    devs = []; dev_mask = 0
    for dv in S['devs']:
        p = dv['p']
        if dv['kind'] == 'Q': kind, pv = 1, [p[k_] for k_ in ('IS', 'BF', 'BR', 'NF', 'NR', 'VAF', 'VAR', 'IKF', 'IKR', 'ISE', 'NE', 'ISC', 'NC', 'NKF', 'RB', 'RC', 'RE')]
        elif dv['kind'] == 'D': kind, pv = 0, [p['IS'], p['N'], p['RS'], p.get('BV', 0.0), p.get('IBV', 1e-3), p.get('NBV') or 0.0]
        elif dv['kind'] == 'J': kind, pv = 3, [p[k_] for k_ in ('VTO', 'BETA', 'LAMBDA', 'IS', 'N', 'RD', 'RS')]
        elif dv['kind'] == 'V': kind, pv = 4, [p[k_] for k_ in ('MU', 'EX', 'KG1', 'KP', 'KVB', 'ISG', 'NG', 'GG', 'XI', 'CG')]
        elif dv['kind'] == 'OPAMP': kind, pv = 5, [p['A0'], p['VSL'], p['VMID'], p['VHALF']]
        elif dv['kind'] == 'OPAMP_O': kind, pv = 10, [p['VMID'], p['VHALF']]
        elif dv['kind'] == 'OPTO': kind, pv = 6, [p[k_] for k_ in ('IS_LED', 'N_LED', 'R_LED', 'I_REF', 'R_DARK', 'R_ON', 'GAMMA', 'TAU_A', 'TAU_R')] + [p.get('R_MIN', 0.0), 0.0]
        elif dv['kind'] == 'VCA': kind, pv = 7, [p[k_] for k_ in ('EC_MV', 'R_IN', 'I_MAX')]
        elif dv['kind'] == 'OTA': kind, pv = 8, [p[k_] for k_ in ('VT_OTA', 'IS_ABC', 'N_ABC')]
        elif dv['kind'] == 'PENTODE': kind, pv = 9, [p[k_] for k_ in ('MU', 'EX', 'KG1', 'KG2', 'KP', 'KVB', 'ISG', 'NG')]
        else: kind, pv = 2, [p['LS'], p['LM'], 0.0, p.get('HYST', 0.0), 0.0]
        dev_mask |= (1 << kind)
        pv += [0.0] * (17 - len(pv))
        devs.append(f'{{{kind},{dv["k"]},{{{",".join(repr(float(x)) for x in pv)}}},{{{",".join(str(x) for x in dv.get("wpos", []))}}},'
                    f'{{{",".join(repr(float(x)) for x in dv.get("wratio", []))}}}}}')
    npg = len(groups) if pots else 0
    p0_str = ','.join(repr(x) for x in (pot0 if pots else []))
    expr = (
        f'{{"{name}", {m["M"]}, {m["U"].shape[1]}, {model.Nv.shape[0]},\n'
        f'  {fmt(tri(G))},\n  {fmt(tri(m["U"]))},\n  {fmt(tri(m["Q"]))},\n  {fmt(tri(model.Nv))},\n  {fmt(tri(model.Ni))},\n'
        f'  {vec(m["bu"])}, {vec(m["bdc"])}, {vec(m["d"])},\n  {{{",".join(devs)}}},\n'
        f'  {{{",".join(f"{{{a},{b},{t!r},{h},{g}}}" for a, b, t, h, g in pots)}}}, {npg},\n'
        f'  {{{p0_str}}}, {{}}, {dc_out_sub!r}' + (f', {m["gshift"]!r}' if m.get('gshift') else '') + '}'
    )
    return expr, dev_mask, int(m['M']), int(m['U'].shape[1]), int(model.Nv.shape[0])


def dk_partition(net, opt):
    """dk partition <net> --cut NODE[,NODE2,...] --models lib --map m --in A[,B] --out C[,D] [--board B]
       --config NAME=SET[;...] --name ns [--outdir DIR] [--table auto|K,R,N] [--table-fs 96000,...] [--vfs-in V] [--os 2|4|8]
       [--linearize-stage1 Q1,Q2,Q3] [--oracle-monolithic] [--fs 96000] [--level 20] [--null -60] [--test-pots 0.0,0.5,1.0] [--json]"""
    import fnmatch, json, tempfile
    import numpy as np, dk
    cut_nodes = [c.strip() for c in opt.get('--cut', '').split(',') if c.strip()]
    if not cut_nodes or not opt.get('--in') or not opt.get('--out'):
        usage_exit(dk_partition.__doc__)
    cut_label = ','.join(cut_nodes)
    want_json = bool(opt.get('--json'))
    do_oracle = bool(opt.get('--oracle-monolithic'))
    fs_test = float(opt.get('--fs') or 96000.0)
    level_dbu = float(opt.get('--level') or 20.0)
    null_lim = float(opt.get('--null') or -60.0)
    test_freqs = [float(x) for x in opt.get('--test-freqs', '50,1000,15000').split(',') if x.strip()]
    cfgs = [c.split('=', 1) for c in opt['--config'].split(';') if c] if opt.get('--config') else [('CFG', opt.get('--set', ''))]
    rows = {r: v for (b, r), v in audit_netlist.read(net)[0].items() if not opt['--board'] or b in (opt['--board'], None)}
    livepots = sorted({r for r, (t, v, p) in rows.items() if t in ('POT', 'RHEOSTAT') and '@' not in v})
    groups = sorted({r[:-1] if r[-1].isalpha() and len(r) > 2 and r[-2].isdigit() else r for r in livepots})
    gnd = set(opt['--gnd'].split(','))
    src_nodes = [x for x in opt['--in'].split(',') if x]
    dst_nodes = [x for x in opt['--out'].split(',') if x]

    def write_subnet(orig_path, keep_refs, out_path):
        out_l = []; refs_p = set()
        for l in open(orig_path, encoding='utf-8').read().splitlines():
            s = l.strip()
            if not s or s.startswith('#') or s.startswith('.'):
                out_l.append(l)
            elif s.split()[0] in keep_refs:
                out_l.append(l); refs_p.add(s.split()[0])
        open(out_path, 'w', encoding='utf-8').write('\n'.join(out_l) + '\n')
        return refs_p

    def filter_set(set_str, refs_p):
        kept = []
        for tok in set_str.split(','):
            if '=' not in tok: continue
            k, v = tok.split('=', 1)
            if any(r == k or (r[:-1] == k and r[-1].isalpha() and len(r) > 2 and r[-2].isdigit()) or fnmatch.fnmatchcase(r, k) for r in refs_p):
                kept.append(f'{k}={v}')
        return ','.join(kept)

    def _fit_stage_tables(stage_label, e_lit_fixed, has_gs, nv_st, vin_st, td_root):
        from gmk import tablegen
        spec = opt.get('--table') or ''
        if not spec or nv_st <= 0:
            return {}
        rates = [float(x) for x in opt.get('--table-fs', '').split(',') if x] or tablegen.solve_rates(int(opt.get('--os') or 8))
        kit_rt = os.path.join(KIT, 'templates', 'gmk_dk_runtime.h')
        tmps = []
        def build_h(tabs):
            d = tempfile.mkdtemp(prefix='gmk_ptbl_', dir=td_root); tmps.append(d)
            c_lit = e_lit_fixed
            if tabs:
                assert c_lit.endswith('}')
                c_lit = c_lit[:-1] + ('' if has_gs else ', 0.0') + ', {' + ','.join(tabs.values()) + '}}'
            hdr = '\n'.join([
                '#pragma once', '#include "gmk_dk_runtime.h"',
                'namespace st {',
                f'inline const gmkdk::Config cfg_0 = {c_lit};',
                'inline const gmkdk::Config* configs[] = { &cfg_0 };',
                'constexpr int nConfigs = 1;',
                '}'
            ])
            open(os.path.join(d, 'st_dk.h'), 'w', encoding='utf-8').write(hdr)
            shutil.copy(kit_rt, d)
            return d
        got = {}
        try:
            if spec == 'auto':
                r_def = min(3, nv_st)
                tries = [(2, r_def, 64), (2, r_def, 128), (2, r_def, 256), (2, r_def, 512)]
                if nv_st >= 3:
                    tries += [(3, r_def, 48), (3, r_def, 64)]
                rem_rates = list(rates)
                for v_scale in (1.0, 0.55):
                    if not rem_rates: break
                    vs = vin_st * v_scale
                    prev_nmr_k2 = None
                    skip_k2 = False
                    for k_, r_, N_ in tries:
                        if not rem_rates: break
                        if k_ == 2 and skip_k2: continue
                        print(f'  --table {stage_label} (vin={vs:.4g} V): trying k={k_} r={r_} N={N_} on {rem_rates}', flush=True)
                        logs = []
                        res = tablegen.make(build_h, 'st', 0, rem_rates, k_, r_, N_, vs, log=lambda m: (logs.append(m), print('   ', m, flush=True)))
                        got.update(res)
                        rem_rates = [rt for rt in rem_rates if rt not in got]
                        if rem_rates and any('not active' in ln for ln in logs):
                            break
                        if rem_rates and k_ == 2:
                            nmrs = [float(m.group(1)) for ln in logs for m in [re.search(r'worst NMR\s+([+-]?\d+(?:\.\d+)?)', ln)] if m]
                            if nmrs:
                                cur_nmr = max(nmrs)
                                if prev_nmr_k2 is not None and cur_nmr > prev_nmr_k2 - 2.0:
                                    skip_k2 = True
                                prev_nmr_k2 = cur_nmr
            else:
                k_, r_, N_ = (int(x) for x in spec.split(','))
                print(f'  --table {stage_label} (vin={vin_st:.4g} V): k={k_} r={r_} N={N_} on {rates}')
                got = tablegen.make(build_h, 'st', 0, rates, k_, min(r_, nv_st), N_, vin_st, log=lambda m: print('   ', m))
        except Exception as e:
            print(f'WARN --table {stage_label}: {e}: Newton')
        finally:
            for d in tmps: shutil.rmtree(d, ignore_errors=True)
        return got

    outdir = opt.get('--outdir')
    ns_ = opt.get('--name') or 'gear'
    lines = []
    if outdir:
        os.makedirs(outdir, exist_ok=True)
        lines = [
            f'// GENERATED by gmk {VERSION} dk partition | netlist {os.path.basename(net)} sha256 {sha(net)} | cut {cut_label} | models {opt["--models"]} '
            f'{sha(opt["--models"], 8) if opt.get("--models") else "-"} | map {opt.get("--map") or "-"} | do not edit',
            '// gmk dk inputs' + ''.join(f' | {k} {rel_or_abs(f, outdir)} sha256 {sha(f)}'
                                         for k, fl in (('models', opt.get('--models')), ('map', opt.get('--map'))) for f in (fl or '').split(',') if f),
            f'// gmk dk circuit | rs {float(opt.get("--rs") or 0):g} | load {opt.get("--load") or "-"} | gnd {opt.get("--gnd") or "-"}',
            '#pragma once', '#include "gmk_dk_runtime.h"',
            '// gmk:off generated by gmk dk partition',
            f'namespace {ns_} {{',
            f'inline const char* potGroups[] = {{{", ".join(chr(34) + g + chr(34) for g in groups) or "nullptr"}}};',
            f'constexpr int nPotGroups = {len(groups)};',
        ]

    names = []; dev_mask = 0; max_M = 0; max_NS = 0; max_NV = 0; tbl_cache = {}
    oracle_rows = []; all_ok = True; stage_summary = []
    td = tempfile.mkdtemp(prefix='gmk_part_')
    try:
        for name, st in cfgs:
            set_keys = {kv.split('=', 1)[0].strip() for kv in st.split(',') if '=' in kv}
            full_set = st + (',' if st else '') + ','.join(f'{g}=0.5' for g in groups if g not in set_keys)
            o_mono = dict(opt, **{'--set': full_set, '--f': '1000', '--ppc': str(max(16, int(round(fs_test / 1000.0))))})
            S_mono = dk_setup(net, o_mono)
            if S_mono['unsup']:
                sys.exit(f'FAIL {name}: not modelled in dk: {S_mono["unsup"]}')

            # Sequential multi-cut split into len(cut_nodes) + 1 stages
            cur_net = net; cur_in = opt['--in']; cur_rs = str(opt.get('--rs') or '0')
            stages_data = []
            for ci, cnode in enumerate(cut_nodes):
                cur_refs = {r for (b, r) in audit_netlist.read(cur_net)[0] if not opt['--board'] or b in (opt['--board'], None)}
                o_cur = dict(o_mono, **{'--in': cur_in, '--rs': cur_rs, '--set': filter_set(full_set, cur_refs)})
                S_cur = dk_setup(cur_net, o_cur)
                rails = {v[1] for v in S_cur['vs']} - set(cur_in.split(',')) - set(dst_nodes)
                try:
                    up_refs, dn_refs, _, _ = dk.partition_graph(S_cur['el'], S_cur['devs'], cur_in.split(','), dst_nodes, [cnode], gnd, rails)
                except ValueError as e:
                    if want_json:
                        print(json.dumps(json_schema_v1('dk partition', False, error=str(e), cut=cnode)))
                    sys.exit(f'FAIL dk partition @ {cnode}: {e}')
                n_up = os.path.join(td, f'{name}_s{ci}.net')
                n_dn = os.path.join(td, f'{name}_rem{ci}.net')
                r_up = write_subnet(cur_net, up_refs, n_up)
                write_subnet(cur_net, dn_refs, n_dn)
                set_up = filter_set(full_set, r_up)
                o_up = dict(o_cur, **{'--set': set_up, '--out': cnode, '--load': '', '--linearize': opt.get('--linearize-stage1', '') if ci == 0 else ''})
                S_up = dk_setup(n_up, o_up); M_up = S_up['model']; x_dc, ok_up = M_up.dc()
                if not ok_up:
                    sys.exit(f'FAIL dk partition Stage {ci + 1} DC failed for {name}')
                _, J_up = M_up.dev.eval(M_up.v_dc)
                Y_up = S_up['m']['G'] + 1j * 2 * math.pi * 1000.0 * (S_up['m']['U'] @ S_up['m']['Q']) + M_up.Ni @ J_up @ M_up.Nv
                e_cut = np.zeros(S_up['m']['M'], dtype=complex); e_cut[S_up['ix'](cnode)] = 1.0
                z_out = np.linalg.solve(Y_up, e_cut)[S_up['ix'](cnode)]
                rs_next = max(1e-3, float(z_out.real))
                v_dc = float(x_dc[S_up['ix'](cnode)])
                stages_data.append({'net': n_up, 'refs': r_up, 'opt': o_up, 'S': S_up, 'cut': cnode, 'z_out': z_out, 'rs_next': rs_next, 'v_dc': v_dc})
                cur_net, cur_in, cur_rs = n_dn, cnode, f'{rs_next:.8g}'

            r_last = {r for (b, r) in audit_netlist.read(cur_net)[0] if not opt['--board'] or b in (opt['--board'], None)}
            o_last = dict(o_mono, **{'--in': cur_in, '--rs': cur_rs, '--set': filter_set(full_set, r_last), '--linearize': ''})
            S_last = dk_setup(cur_net, o_last); M_last = S_last['model']; _, ok_last = M_last.dc()
            if not ok_last:
                sys.exit(f'FAIL dk partition final stage DC failed for {name}')
            stages_data.append({'net': cur_net, 'refs': r_last, 'opt': o_last, 'S': S_last, 'cut': None, 'z_out': 0j, 'rs_next': 0.0, 'v_dc': 0.0})

            st_dims = [{'M': int(sd['S']['m']['M']), 'ns': int(sd['S']['m']['U'].shape[1]), 'nv': int(sd['S']['model'].Nv.shape[0])} for sd in stages_data]
            st_info = {'config': name, 'cut': cut_label, 'stages': st_dims}
            if len(stages_data) == 2:
                st_info.update({'z_out_ohm': round(float(stages_data[0]['z_out'].real), 4), 'v1_dc': round(stages_data[0]['v_dc'], 6),
                                'stage1': st_dims[0], 'stage2': st_dims[1]})
            stage_summary.append(st_info)
            desc = ' -> '.join(f'S{i+1}(M={d["M"]},ns={d["ns"]},nv={d["nv"]})' for i, d in enumerate(st_dims))
            print(f'partition {name} @ {cut_label}: {desc}')

            if do_oracle:
                pot_vals = [float(x) for x in opt['--test-pots'].split(',') if x.strip()] if opt.get('--test-pots') else ([0.0, 0.5, 1.0] if groups else [0.5])
                vpk = 0.7746 * (10.0 ** (level_dbu / 20.0)) * math.sqrt(2.0)
                for pv in pot_vals:
                    s_p = st + (',' if st else '') + ','.join(f'{g}={pv:g}' for g in groups if g not in set_keys)
                    Sm = dk_setup(net, dict(o_mono, **{'--set': s_p}))
                    st_models = []
                    for sd in stages_data:
                        Sp = dk_setup(sd['net'], dict(sd['opt'], **{'--set': filter_set(s_p, sd['refs'])}))
                        x_dc_p, _ = Sp['model'].dc()
                        vdc_p = float(x_dc_p[Sp['ix'](sd['cut'])]) if sd['cut'] else 0.0
                        st_models.append((Sp['model'], vdc_p))
                    for f0 in test_freqs:
                        dur = max(0.01, min(0.12, 6.0 / f0))
                        N = int(round(fs_test * dur))
                        t = np.arange(N) / fs_test
                        u = vpk * np.sin(2.0 * np.pi * f0 * t)
                        ym = Sm['model'].run(u)
                        sig = u
                        for mdl, vdc_p in st_models:
                            sig = mdl.run(sig) - vdc_p
                        sl = slice(N // 2, N)
                        ndb = float(10.0 * np.log10(max(np.mean((sig[sl] - ym[sl]) ** 2), 1e-30) / max(np.mean(ym[sl] ** 2), 1e-30)))
                        ok_case = ndb <= null_lim
                        all_ok &= ok_case
                        oracle_rows.append({'config': name, 'pot': pv, 'freq_hz': f0, 'level_dbu': level_dbu, 'null_db': round(ndb, 2), 'pass': ok_case})
                        print(f'  oracle {name} pot={pv:g} f={f0:7.1f} Hz {level_dbu:+g} dBu -> null {ndb:7.2f} dB {"PASS" if ok_case else "FAIL"} (lim {null_lim:g} dB)')

            if outdir:
                sets_c = dict(kv.split('=', 1) for kv in full_set.split(',') if '=' in kv)
                pot0 = []
                for g_ in groups:
                    v_ = next((setpos(sets_c, r_, set()) for r_ in livepots if (r_[:-1] if r_[-1].isalpha() and len(r_) > 2 and r_[-2].isdigit() else r_) == g_), None)
                    pot0.append(min(max(float(v_ if v_ is not None else 0.5), 0.0), 1.0))

                # Propagate nominal --vfs-in through stages to size each stage's tablegen vin accurately
                stage_vins = [float(opt.get('--table-vin') or opt.get('--vfs-in') or 1.0)]
                if opt.get('--table'):
                    fs_prop = float(opt.get('--fs') or 96000.0)
                    t_p = np.arange(2400) / fs_prop
                    sig_p = stage_vins[0] * np.sin(2.0 * np.pi * 1000.0 * t_p)
                    hi_pots = {r for r, (t, v, p) in rows.items() if t == 'POT' and '@' not in v}
                    hi_grps = {r[:-1] if r[-1].isalpha() and len(r) > 2 and r[-2].isdigit() else r for r in hi_pots}
                    hi_set = ','.join(f'{k}=1.0' if k in hi_grps else f'{k}={v}' for kv in full_set.split(',') if '=' in kv for k, v in [kv.split('=', 1)])
                    sig_nom = sig_p.copy()
                    for sd in stages_data[:-1]:
                        x_n, _ = sd['S']['model'].dc()
                        vdc_n = float(x_n[sd['S']['ix'](sd['cut'])]) if sd['cut'] else 0.0
                        y_n = sd['S']['model'].run(sig_nom) - vdc_n
                        pk_n = float(np.max(np.abs(y_n[1200:]))) if np.all(np.isfinite(y_n)) else stage_vins[-1]
                        Sp_hi = dk_setup(sd['net'], dict(sd['opt'], **{'--set': filter_set(hi_set, sd['refs'])})) if hi_grps else sd['S']
                        x_hi, _ = Sp_hi['model'].dc()
                        vdc_hi = float(x_hi[Sp_hi['ix'](sd['cut'])]) if sd['cut'] else 0.0
                        y_p = Sp_hi['model'].run(sig_p) - vdc_hi
                        pk_hi = float(np.max(np.abs(y_p[1200:]))) if np.all(np.isfinite(y_p)) else pk_n
                        pk = max(pk_n, min(pk_hi, max(4.0 * pk_n, stage_vins[0] * 10.0), 30.0))
                        stage_vins.append(max(1e-3, pk))
                        sig_nom = y_n
                        sig_p = y_p * (pk / pk_hi) if pk_hi > pk and pk_hi > 1e-12 else y_p

                stage_exprs = []
                sum_ns = 0; sum_nv = 0; cfg_max_M = 0
                for si, sd in enumerate(stages_data):
                    e_i, dm_i, m_i, ns_i, nv_i = _config_cpp_literal(f'{name}_S{si+1}', sd['S'], rows, livepots, groups, pot0, dc_out_sub=sd['v_dc'])
                    if opt.get('--table') and nv_i > 0:
                        # Fit table basis at nominal pot0 (with empty livepots for tablegen's fixed-circuit dump/run)
                        e_fix, _, _, _, _ = _config_cpp_literal(f'S{si+1}', sd['S'], rows, [], [], [], dc_out_sub=sd['v_dc'])
                        has_gs = bool(sd['S']['m'].get('gshift'))
                        ckey = hashlib.sha256(f'{e_fix}|{stage_vins[si]:.6g}'.encode()).hexdigest()[:16]
                        if ckey in tbl_cache:
                            tabs = tbl_cache[ckey]
                            print(f'  --table {name}_S{si+1} (vin={stage_vins[si]:.4g} V): reused cached table ({len(tabs)} rates)')
                        else:
                            tabs = _fit_stage_tables(f'{name}_S{si+1}', e_fix, has_gs, nv_i, stage_vins[si], td)
                            tbl_cache[ckey] = tabs
                        if tabs:
                            assert e_i.endswith('}')
                            e_i = e_i[:-1] + ('' if has_gs else ', 0.0') + ', {' + ','.join(tabs.values()) + '}}'
                    stage_exprs.append(e_i)
                    dev_mask |= dm_i
                    max_M = max(max_M, m_i); max_NS = max(max_NS, ns_i); max_NV = max(max_NV, nv_i)
                    cfg_max_M = max(cfg_max_M, m_i); sum_ns += ns_i; sum_nv += nv_i

                cid = 'cfg_' + re.sub(r'\W', '_', name)
                p0_str = ','.join(repr(x) for x in pot0)
                lines += [
                    f'// {name}: --set {st} | partitioned @ {cut_label} | {desc}',
                    f'inline const gmkdk::Config {cid} = {{"{name}", {cfg_max_M}, {sum_ns}, {sum_nv},',
                    f'  {{}}, {{}}, {{}}, {{}}, {{}}, {{}}, {{}}, {{}}, {{}}, {{}}, {len(groups)}, {{{p0_str}}},',
                    f'  {{{", ".join(stage_exprs)}}}, 0.0}};',
                ]
                names.append((name, cid))

        if outdir and all_ok:
            lines += [
                f'constexpr int M = {max_M};',
                f'constexpr int NS = {max_NS};',
                f'constexpr int NV = {max_NV};',
                f'constexpr unsigned kDevMask = 0x{dev_mask:x}u;',
                f'inline const gmkdk::Config* configs[] = {{{", ".join("&" + c for _, c in names)}}};',
                f'constexpr int nConfigs = {len(names)};',
                f'inline const char* configNames[] = {{{", ".join(chr(34) + n + chr(34) for n, _ in names)}}};',
                '}', '// gmk:on', '',
            ]
            open(os.path.join(outdir, f'{ns_}_dk.h'), 'w', encoding='utf-8').write('\n'.join(lines))
            shutil.copy(os.path.join(KIT, 'templates', 'gmk_dk_runtime.h'), outdir)
            print(f'{ns_}_dk.h (partitioned @ {cut_label}): {len(names)} configs -> {outdir}')
    finally:
        shutil.rmtree(td, ignore_errors=True)

    if want_json:
        print(json.dumps(json_schema_v1('dk partition', all_ok, cut=cut_label, stages=stage_summary, oracle=oracle_rows)))
    if not all_ok:
        sys.exit(1)
