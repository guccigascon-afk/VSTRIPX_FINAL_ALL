"""gmk.dk.setup — Netlist elaboration and DK operating-point / sweep setup."""
import fnmatch, math, sys
from gmk.core import (
    A0, GBW, GMIN, HALVES1, HALVES2, OPAMP1, OPAMP2, RW, VERSION,
    register_opamps_from_lib, register_opamps_from_spec, sha,
)
import gmk.core as _core
from gmk.spice import fixtures, lib_gate, card_gate, subckts
from gmk.ac import elaborate
import audit_netlist, check_sync

from gmk.dk.common import DK_TAU, S_ok, grid_bias_errors, temperature

def chan_constants(ref, fx, LM):
    """REF_BS .. REF_KMIN of sync_map -> the numbers of a Chan core, None without any of them; FAIL on a half or impossible set."""
    import dk_engine as dk
    have = {k: fx[f'{ref}_{k}'] for k in dk.CHAN_KEYS if f'{ref}_{k}' in fx}
    if not have: return None
    both = [f'{ref}_{k}' for k in ('SAT', 'HYST') if f'{ref}_{k}' in fx]
    if both: sys.exit(f'FAIL {ref}: {", ".join(both)} (sinh core) and {ref}_{next(iter(have))} (Chan core) in the map; one core per transformer, remove one set')
    lack = [f'{ref}_{k}' for k in dk.CHAN_KEYS if k not in have and k not in ('LGAP', 'KMIN')]
    if lack: sys.exit(f'FAIL {ref}: a Chan core also needs {", ".join(lack)} (BS BR tesla, HC A/m, AREA m2, LPATH LGAP metres, TURNS of the first winding)')
    p = {'LGAP': 0.0, 'KMIN': 20.0, **have, 'LM': LM}
    for k, ok, rule in (*((k, p[k] > 0, '> 0') for k in ('BS', 'HC', 'AREA', 'LPATH', 'TURNS', 'KMIN')), ('LGAP', p['LGAP'] >= 0, '>= 0'), ('BR', 0 < p['BR'] < p['BS'], f'between 0 and {ref}_BS')):
        if not (ok and math.isfinite(p[k])): sys.exit(f'FAIL {ref}_{k}={p[k]:g} must be {rule}')
    return dk.chan_card(p)


def mosfet(ref, val, kind, card, P, el):
    """devices of a SPICE level 1 card. Everything linear goes into `el` (RD, RS, overlap capacitances); W/L goes into KP and the sign of a PMOS into VTO, so the solvers see one
    law. Bulk = pin B, else the source terminal, as `spice` writes it. Bulk on the source: the body diode stays inside the channel device; elsewhere it is two diodes."""
    import dk_engine as dk
    p = {**dk.MOSFET_DEF, **{q: card[q] for q in dk.MOSFET_KEYS if q in card}}; pol = 1 if kind == 'nmos' else -1; leff = p['L'] - 2 * p['LD']; bad = []
    if p['LEVEL'] != 1: bad.append(f'LEVEL={p["LEVEL"]:g} (the kit has level 1 only)')
    if 'TOX' in card and ('KP' not in card or 'NSUB' in card and not {'VTO', 'GAMMA', 'PHI'} <= set(card)): bad.append('TOX without KP, or TOX and NSUB without VTO GAMMA PHI: ngspice derives them, write them out')
    bad += [f'{q}={p[q]:g} (must be > 0)' for q in ('KP', 'W', 'L', 'PHI', 'N_BD') if not 0 < p[q] < math.inf] + [f'{q}={p[q]:g} (must be >= 0)' for q in ('LAMBDA', 'IS', 'LD', 'RD', 'RS', 'GAMMA', 'CGSO', 'CGDO', 'CGBO') if not 0 <= p[q] < math.inf]
    if not leff > 0: bad.append(f'L={p["L"]:g} is not longer than 2 LD')
    if not bad and not 0 < p['KP'] * (p['W'] / leff) <= 1e6: bad.append(f'KP W/L = {p["KP"] * (p["W"] / leff):g} A/V2 (must be above 0 and at most 1e6: from 1e8 the C++ solver gives volts beyond the rails, 0 or inf is no transistor)')
    if bad or not math.isfinite(p['VTO']): sys.exit(f'FAIL {ref}: .model {val}: ' + ('; '.join(bad) or 'VTO is not a number'))
    n = {t: P[t] for t in 'DGS'}; b = P.get('B') or P['S']; is_ = p.get('IS_BD', p['IS'])
    for t in 'DS':
        if p['R' + t] > 0: el.append(('R', f'{ref}.R{t}', P[t], f'{ref}:{t}', p['R' + t])); n[t] = f'{ref}:{t}'
    for q, t, c in (('CGSO', n['S'], p['CGSO'] * p['W']), ('CGDO', n['D'], p['CGDO'] * p['W']), ('CGBO', b, p['CGBO'] * leff)):
        if c > 0: el.append(('C', f'{ref}.{q}', n['G'], t, c))
    own = b == n['S']; pp = dict(KP=p['KP'] * (p['W'] / leff), VTO=pol * p['VTO'], LAMBDA=p['LAMBDA'], IS_BD=is_ if own else 0.0, N_BD=p['N_BD'], GAMMA=0.0 if own else p['GAMMA'], PHI=p['PHI'])
    out = [dict(kind='M', ref=ref, p=pp, pol=pol, n={**n, 'B': b} if pp['GAMMA'] > 0 else n)]
    if not own and is_ > 0: out += [dict(kind='D', ref=ref, p={**dk.DIODE_DEF, 'IS': is_, 'N': p['N_BD']}, pol=1, n={'A': b, 'K': n[t]} if pol > 0 else {'A': n[t], 'K': b}) for t in 'SD']
    return out


def dk_setup(net, opt, prune_dead=True):
    """elaborated netlist -> (dk.NLModel, head lines, ix, model dict, devices). Shared by op / thd / fit / emit."""
    import numpy as np, dk_engine as dk
    temp_c = temperature(opt)
    sets = dict(kv.split('=', 1) for kv in opt['--set'].split(',') if kv); gnd = set(opt['--gnd'].split(','))
    fx = fixtures([p for p in opt['--map'].split(',') if p])[0]
    for kv in [x for x in opt.get('--fit', '').split(',') if x]:       # fit values tried by `dk fit` (override the map)
        k_, _, v_ = kv.partition('='); fx[k_] = float(v_)
    if opt.get('--models'): register_opamps_from_lib(opt['--models'])
    if opt.get('--opamp'): register_opamps_from_spec(opt['--opamp'])
    el, open_, notes = elaborate(net, opt['--board'], sets, [c for c in opt['--close'].split(',') if c], gnd, fx)
    rows = {r: v for (b, r), v in audit_netlist.read(net)[0].items() if not opt['--board'] or b in (opt['--board'], None)}
    cards = dk.parse_models(opt['--models']) if opt['--models'] else {}
    devs, dnodes, ignored, k, unsup = [], [], {}, 0, []
    for o in open_:
        ref = o.split()[0]; typ, val, pins = rows[ref]; P = {q: n for q, n in pins.items() if n != '-'}
        card_gate(ref, typ, val, cards, pins, gnd)
        if typ in ('NPN', 'PNP', 'BJT') and {'C', 'B', 'E'} <= set(P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            kind, p = cards[val.upper()]; pp = dict(dk.BJT_DEF); pp.update({q: p[q] for q in dk.BJT_KEYS if q in p})
            ignored[val] = sorted(set(p) - set(dk.BJT_KEYS)); n = dict(P)
            for t, key in (('B', 'RB'), ('C', 'RC'), ('E', 'RE')):
                if pp[key] > 0: el.append(('R', f'{ref}.{key}', P[t], f'{ref}:{t}', pp[key])); n[t] = f'{ref}:{t}'
            devs.append(dict(kind='Q', ref=ref, k=k, p=pp, pol=1 if kind == 'npn' else -1, n=n, card=val)); k += 2; dnodes += list(n.values())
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
        elif typ in ('NMOS', 'PMOS', 'MOSFET') and {'D', 'G', 'S'} <= set(P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            kind, p = cards[val.upper()]; ignored[val] = sorted(set(p) - set(dk.MOSFET_KEYS))
            for dv in mosfet(ref, val, kind, p, P, el): dv['k'] = k; devs.append(dv); k += dk.n_ports(dv); dnodes += list(dv['n'].values())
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
            devs.append(dict(kind='PENTODE', ref=ref, k=k, p=pp, pol=1, n=n, card=val)); k += 3; dnodes += list(n.values())
        elif typ in ('TRIODE', 'V', 'TUBE') and ('P' in P or 'A' in P) and {'G', 'K'} <= set(P):
            if val.upper() not in cards: sys.exit(f'FAIL {ref}: .model {val} not in {opt["--models"]}')
            _, p = cards[val.upper()]; pp = dict(dk.TRIODE_DEF); pp.update({q: p[q] for q in dk.TRIODE_KEYS if q in p})
            ignored[val] = sorted(set(p) - set(dk.TRIODE_KEYS))
            n = {'P': P.get('P') or P['A'], 'G': P['G'], 'K': P['K']}
            devs.append(dict(kind='V', ref=ref, k=k, p=pp, pol=1, n=n, card=val)); k += 2; dnodes += list(n.values())
        else: unsup.append(o)
    wm = lib_gate(opt['--models'], {rows[d_['ref']][1].upper() for d_ in devs}) if devs and opt['--models'] else None
    cores = []
    if opt.get('--core', 'on') != 'off':                     # target-fit layer: REF_SAT in sync_map adds the core of REF
        for e in [e for e in el if e[0] == 'XL']:
            if not e[2]:
                sys.exit(f'FAIL {e[1]}: transformer XL has no windings')
            a_, b_, L1, R1 = e[2][0]; chan_ = chan_constants(e[1], fx, L1)
            if not chan_ and f'{e[1]}_SAT' not in fx: continue
            el.append(('F', e[1], a_, b_, f'M:{e[1]}.0', R1, DK_TAU))
            rpar_ = fx.get(f'{e[1]}_RPAR')
            if rpar_ is not None and rpar_ > 0:
                el.append(('R', f'{e[1]}.RPAR', a_, b_, rpar_))
            devs.append(dict(kind='CORE', ref=e[1], k=k, p=chan_ or dict(LS=fx[f'{e[1]}_SAT'], LM=L1, L0=0.0, HYST=fx.get(f'{e[1]}_HYST', 0.0), L_HIST=0.0), pol=1, n={'A': a_, 'K': b_},
                             wnames=[f'M:{e[1]}.{j}' for j in range(len(e[2]))], wratio=[math.sqrt(w[2] / L1) for w in e[2]]))
            cores.append(f'{e[1]}_BS={chan_["BS"]:g}' if chan_ else f'{e[1]}_SAT={fx[e[1] + "_SAT"]:g}'); k += 1
    netnodes = {v for _, (_, _, p) in rows.items() for v in p.values()}
    for ld in [x for x in opt['--load'].split(';') if x]:                  # same checks as `ac --load`
        nn_, _, r = ld.partition('='); a_, _, b_ = nn_.partition(','); ohm = check_sync.si(r) if r else None
        if not a_ or not ohm or ohm <= 0: sys.exit(f'FAIL --load {ld!r} must be NODE[,NODE]=OHMS; example: --load OUT,0V=10k')
        off = [n_ for n_ in (a_, b_) if n_ and n_ not in netnodes | gnd]
        if off: sys.exit(f'FAIL --load {ld!r}: no node {", ".join(off)} in the netlist, so nothing would be loaded; use a node name of {net}')
        el.append(('R', 'RLOAD', a_, b_ or opt['--gnd'].split(',')[0], ohm))   # 0.15.3: was 'GND' even when --gnd names 0V (load floated)
    pin = (opt['--in'] or '').split(',') + [None]; po = ((opt['--out'] or '').split(',') + [None])[:2]
    rs = float(opt.get('--rs', '0') or 0)
    if rs and pin[0]:                                         # source impedance, split over the legs
        legs = [x for x in pin[:2] if x]
        for q, nd in enumerate(legs): el.append(('R', f'RSRC{q}', f'SRC{q}', nd, rs / len(legs)))
        pin = [f'SRC{q}' for q in range(len(legs))] + [None]
    vs = ([('in+', pin[0], None, 0.5, 0.0), ('in-', pin[1], None, -0.5, 0.0)] if pin[1] else [('in', pin[0], None, 1.0, 0.0)]) if pin[0] else []
    vs += [(f'rail {r}', r, None, 0.0, v) for r, v in fx.items() if r in netnodes and r not in gnd]
    amps_ = {e[2] for e in el if e[0] == 'A'}      # build() drops an op-amp whose output is the source
    anyn = next((n_ for n_ in sorted(netnodes - gnd, key=lambda q: (q in amps_, q)) if n_ != '-' and not n_.startswith('?') and S_ok(n_, el)), None)
    if not anyn and (not pin[0] or not po[0]): sys.exit('FAIL dk: no valid node found in netlist')
    nl_opamps = set(); op_pole = {}; gen_op = []; sub_op = []; no_pole = []; lib_subs = subckts(opt['--models'])[1] if opt['--models'] else {}
    op4 = getattr(_core, 'OPAMP4', ())
    for ref, (typ, val, pins) in rows.items():
        if typ in op4 or val in op4 or typ in OPAMP2 or val in OPAMP2 or typ in OPAMP1 or val in OPAMP1:
            halves, vpp_pin, vnn_pin, labels = _core.opamp_layout(typ, val)
            op_p = dict(dk.OPAMP_DEF); op_p['A0'] = A0; op_p['GBW'] = GBW
            if val.upper() in cards and cards[val.upper()][0] == 'opamp':
                card = cards[val.upper()][1]; op_p.update(card); lack = [f'{q} {op_p[q]:g}' for q in ('A0', 'GBW') if q not in card]
                if lack: no_pole.append(f'{ref} {val} {" ".join(lack)}')
            elif opt['--models'] and val.upper() not in lib_subs and typ.upper() not in lib_subs: gen_op.append(f'{ref} {val}')
            elif opt['--models']: sub_op.append(f'{ref} {val}')
            op_pole.update({f'{ref}{h}': (op_p['A0'], op_p['GBW']) for h in labels})
            vhr_ = op_p['VHR']
            if pins.get(vpp_pin) in fx and pins.get(vnn_pin) in fx and fx[pins[vpp_pin]] > fx[pins[vnn_pin]] + 2 * vhr_:
                vhi, vlo = fx[pins[vpp_pin]] - vhr_, fx[pins[vnn_pin]] + vhr_
                for i, (o, a, b) in enumerate(halves):
                    h = f'{ref}{labels[i]}'
                    if all(q in pins for q in (o, a, b)) and any(e[0] == 'A' and e[1] == h for e in el):
                        if pins[o] == (pin[0] or anyn):
                            sys.exit(f'FAIL dk: driven node {pins[o]!r} collides with op-amp output {h}')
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
                k += dk.n_ports(dv)
            dnodes = [n_ for dv in devs for n_ in dv['n'].values()]
            live_a = {e[1] for e in el if e[0] == 'A'}
            nl_opamps = {h for h in nl_opamps if h in live_a}
            used_nodes = set(roots) | set(dnodes) | {n_ for e in el for n_ in dk.element_nodes(e)}
            vs = [v_ for v_ in vs if v_[3] != 0.0 or v_[1] in used_nodes or (v_[2] is not None and v_[2] in used_nodes)]
    if abs(temp_c - 27.0) > 1e-9 and (cold := [f'{d_["ref"]} ({dk.NO_TEMP_LAW[d_["kind"]]})' for d_ in devs if d_['kind'] in dk.NO_TEMP_LAW]):
        sys.exit(f'FAIL --temp {temp_c:g}: the kit has no temperature law for {", ".join(cold)}, whose card holds at 27 C; leave --temp out')
    m = dk.build(el, (pin[0] or anyn, None), (po[0] or anyn, po[1]), gnd, A0, GBW, GMIN, RW, vsrc=vs, extra_nodes=dnodes, nl_opamps=nl_opamps, op_pole=op_pole)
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
        elif dv['kind'] == 'M':
            if dk.n_ports(dv) == 3: Nv[j + 2] = pol * (u(ix(n['B'])) - u(ix(n['S']))); Ni[:, j + 2] = Nv[j + 2]
            Nv[j] = pol * (u(ix(n['D'])) - u(ix(n['S']))); Nv[j + 1] = pol * (u(ix(n['G'])) - u(ix(n['S'])))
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
    bEc = None
    sl_ = opt.get('--stereo-link')
    if sl_ and str(sl_).lower() not in ('0', 'off', 'false'):
        sl_s = str(sl_).strip()
        if sl_s.lower() in ('1', 'on', 'true', 'yes'):
            vca_ = next((dv for dv in devs if dv['kind'] == 'VCA'), None)
            if vca_ is not None:
                ecp_, ecn_ = vca_['n'].get('ECP'), vca_['n'].get('ECN')
            else:
                ecp_, ecn_ = (pin[0] or anyn), None
        else:
            ecp_, _, ecn_ = sl_s.partition(',')
            ecp_, ecn_ = ecp_.strip(), (ecn_.strip() or None)
        nodes = m['nodes']
        if not ecp_ or (ecp_ not in nodes and ecp_ not in gnd):
            sys.exit(f'FAIL --stereo-link {sl_!r}: control node {ecp_!r} not found in circuit')
        if ecn_ and ecn_ not in nodes and ecn_ not in gnd:
            sys.exit(f'FAIL --stereo-link {sl_!r}: reference node {ecn_!r} not found in circuit')
        iecp = nodes.get(ecp_, -1)
        iecn = nodes.get(ecn_, -1) if ecn_ else -1
        if iecp < 0 and iecn < 0:
            sys.exit(f'FAIL --stereo-link {sl_!r}: control node(s) resolve to ground only')
        bEc = np.zeros(m['M'])
        if iecp >= 0: bEc[iecp] = 1.0
        if iecn >= 0: bEc[iecn] = -1.0
    f = float(opt['--f']); ppc = int(opt['--ppc']) if opt['--ppc'] != 'auto' else max(256, math.ceil(192000 / f))
    model = dk.NLModel(m, Nv, Ni, devs, f * ppc, temp_c)
    bias = None
    lin = [d_ for d_ in devs if d_['kind'] != 'CORE' and any(fnmatch.fnmatchcase(d_['ref'], g) for g in opt.get('--linearize', '').split(',') if g)]
    if lin:                                                   # 4b: small-signal model at the exact DC op point (op unchanged)
        bias = grid_bias_errors(model, ix)                    # a linearised tube keeps its bias but leaves the device list: judge it here
        model.dc(); v0 = model.v_dc; i0, J0 = model.dev.eval(v0)
        idx = [q for d_ in lin for q in range(d_['k'], d_['k'] + dk.n_ports(d_))]
        Nl, Il, Jl = Nv[idx], Ni[:, idx], J0[np.ix_(idx, idx)]
        m['G'] = m['G'] + Il @ Jl @ Nl
        m['bdc'] = m['bdc'] - Il @ (i0[idx] - Jl @ v0[idx])
        keep = [d_ for d_ in devs if d_ not in lin]; kk = [q for d_ in keep for q in range(d_['k'], d_['k'] + dk.n_ports(d_))]
        Nv, Ni = Nv[kk], Ni[:, kk]; nk = 0
        for d_ in keep: d_['k'] = nk; nk += dk.n_ports(d_)
        devs = keep; nv = nk
        model = dk.NLModel(m, Nv, Ni, devs, f * ppc, temp_c)
    head = [f'# gmk {VERSION} dk | netlist {net} sha256 {sha(net, 8)} | set {opt["--set"] or "-"} | models {opt["--models"] or "-"} '
            f'{sha(opt["--models"], 8) if opt["--models"] else ""} | map {opt["--map"] or "-"} | load {opt["--load"] or "-"} | rs {rs:g}',
            '# floating at DC (common mode held by GMIN only): ' + (' | '.join(' '.join(g) for g in dk.dc_floating(
                el, [[v[1], None] for v in vs] + [list(dv['n'].values()) for dv in devs], gnd)) or '-'),
            f'# devices {len(devs)} (nl dims {nv}) | states {m["U"].shape[1]} | core (target-fit, UNVERIFIED): {" ".join(cores) or "off"}'
            f' | ignored params (axis b): ' + ('; '.join(f'{k_}: {" ".join(v) or "-"}' for k_, v in ignored.items()) or '-')
            + (f' | linearized at op (4b): {" ".join(d_["ref"] for d_ in lin)}' if lin else '')
            + (f' | pruned signal-dead: {len(dead_refs)}' if dead_refs else '')]
    if wm: head.append('# ' + wm)
    if gen_op: head.append(f'# WARN op-amp with no .model OPAMP and no .subckt in the lib: generic A0 {A0:g} GBW {GBW:g} (no source): {", ".join(gen_op)}')
    if sub_op: head.append(f'# WARN op-amp with .subckt only (no .model OPAMP card); dk uses generic A0 {A0:g} GBW {GBW:g} (no source): {", ".join(sub_op)}')
    if no_pole: head.append(f'# WARN op-amp card without A0 or GBW, the value of the kit is used (no source): {", ".join(no_pole)}')
    if unsup: head.append(f'# FAIL not modelled in dk (OPEN): {", ".join(unsup)}')
    return dict(model=model, head=head, ix=ix, m=m, devs=devs, el=el, vs=vs, unsup=unsup, ppc=ppc, f=f, po=po, grid_bias=bias, bEc=bEc)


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
