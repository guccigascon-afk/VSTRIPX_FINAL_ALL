"""gmk.ac — netlist -> MNA, gmk ac, reach, sens. Tách từ gmk.py (0.13.8, Bước 2 / 1B); logic giữ nguyên."""
import cmath, math, os, re, sys
from gmk.core import (
    usage_exit, A0, GBW, GMIN, REG_VREF, RW, VERSION,
    NO_PART, opamp_layout, rcl, register_opamps_from_lib, register_opamps_from_spec, setpos, sha, trim_warn, xfmr_params,
)
from gmk.ear import EAR, fr_dev, verdict, worst
from gmk.spice import fixtures
from gmk.inputs import check_map, fail, freq_range, num, parse_sets, take_opts
import audit_netlist, check_sync

_ACTIVE_NL_TYPES = {
    'NPN', 'PNP', 'NJF', 'PJF', 'BJT', 'JFET',
    'MOSFET', 'NMOS', 'PMOS',
    'TRIODE', 'PENTODE', 'V', 'TUBE',
    'D', 'DIODE', 'ZENER', 'LED',
    'VCA', 'OTA', 'OPTO', 'OPAMP', 'SUBCKT',
}

def _is_active_nl(typ):
    t = (typ or '').strip().upper()
    return t in _ACTIVE_NL_TYPES or t.startswith(('OPAMP', 'OPA'))

def elaborate(net, board, sets, closes, gnd, fx=None):
    rows, err = audit_netlist.read(net)
    if err: raise SystemExit('FAIL netlist structure: ' + err[0] if len(err) == 1 else 'FAIL netlist structure:\n' + '\n'.join(err))
    rows = {r: v for (b, r), v in rows.items() if not board or b in (board, None)}
    used, el, open_, notes = set(), [], [], []; trim_warn(rows, sets)
    def pos(ref, default):
        v = setpos(sets, ref, used)
        if v is None: notes.append(f'{ref} default {default}'); return default
        return v
    def knob(ref, default):                               # POT / RHEOSTAT / TRIMMER position: a number in [0, 1]
        v = pos(ref, default)
        if isinstance(v, str): v = num(v, f'--set {ref}', f'--set {ref}=0.5', lo=0.0, hi=1.0)
        return float(v)
    for ref, (typ, val, pins) in sorted(rows.items()):
        P = {p: n for p, n in pins.items() if n != '-'}
        v = check_sync.si(val) if val != '-' else None
        if typ in NO_PART: continue
        if (rcl(typ) or typ in ('RHEOSTAT', 'TRIMMER', 'POT')) and v is None:
            raise SystemExit(f'FAIL {ref}: unreadable value {val}')
        two = list(P.values())[:2]
        if rcl(typ) and len(P) == 2: el.append((rcl(typ), ref, *two, v))
        elif typ in ('RHEOSTAT', 'TRIMMER') and len(P) == 2:
            if '@' in val:
                tot = check_sync.si(val.split('@')[0])
                r_set = check_sync.si(val.split('@')[-1])
                if tot is None or tot <= 0 or r_set is None:
                    raise SystemExit(f'FAIL {ref}: unreadable value {val}')
                if r_set < 0 or r_set > tot:
                    raise SystemExit(f'FAIL {ref}: wiper value {r_set:g} outside [0, {tot:g}] in {val}')
                el.append(('R', ref, *two, max(r_set, RW)))
            else:
                x = knob(ref, 0.5)
                el.append(('R', ref, *two, max(v * x, RW)))
        elif typ in ('POT', 'TRIMMER') and {'HI', 'W', 'LO'} <= set(P):
            tot = check_sync.si(val.split('@')[0])
            if '@' in val:
                if tot is None or tot <= 0 or v < 0 or v > tot:
                    raise SystemExit(f'FAIL {ref}: wiper value {v:g} outside [0, {tot if tot is not None else "?"}] in {val}')
                x = v / tot
            else:
                x = knob(ref, 0.5)
            el += [('R', ref + '.LO', P['LO'], P['W'], max(tot * x, RW)), ('R', ref + '.HI', P['W'], P['HI'], max(tot * (1 - x), RW))]
        elif typ == 'SWITCH':
            p = pos(ref, 'MID')
            if p not in ('HI', 'MID', 'LO'): raise SystemExit(f'FAIL {ref}: position {p} is not HI/MID/LO')
            if 'C' in P and p in P: el.append(('R', ref, P['C'], P[p], RW))
        elif typ == 'BUSSED_RN' and 'COM' in P:
            if v is None: raise SystemExit(f'FAIL {ref}: unreadable value {val}')
            for pk, pn in sorted(P.items()):
                if pk != 'COM': el.append(('R', f'{ref}.{pk}', P['COM'], pn, v))
        elif typ == 'HEAD_COIL' and len(P) == 2:
            ns_h = list(P.values()); hv_l = (fx or {}).get(f'{ref}_L', 0.1); hv_r = (fx or {}).get(f'{ref}_R', 100.0)
            el += [('R', f'{ref}.R', ns_h[0], f'{ref}_m', hv_r), ('L', f'{ref}.L', f'{ref}_m', ns_h[1], hv_l)]
        elif typ == 'REG_ADJ' and {'IN', 'OUT', 'ADJ'} <= set(P):
            # Adjustable regulator (LM1086/LM317): ideal one-way pass. OUT is held REG_VREF above ADJ (ADJ pin draws no current); every
            # amp that leaves OUT is drawn from IN and enters ADJ (L28: the old 10R pass + 1e4 ADJ resistor did neither).
            el.append(('REG', ref, P['IN'], P['OUT'], P['ADJ'], REG_VREF))
        elif typ in ('DG411', 'DG412', 'DG413'):
            mask = pos(ref, '0000')
            if not re.fullmatch(r'[01]{4}', str(mask)): raise SystemExit(f'FAIL {ref}: DG412 mask {mask} must be 4 bits e.g. 1010')
            for ch_i, (pa, pb) in enumerate((('2', '3'), ('6', '7'), ('10', '11'), ('14', '15'))):
                if mask[ch_i] == '1' and pa in P and pb in P: el.append(('R', f'{ref}.CH{ch_i+1}', P[pa], P[pb], 25.0))
        elif typ == 'XFMR':
            m = re.fullmatch(r'(\d*\.?\d+):(\d*\.?\d+)', val)
            w = {}
            for p, n in pins.items():
                k, _, end = p.rpartition('_')
                if end in ('TOP', 'BOTTOM'): w.setdefault(k, {})[end] = n
            if not m or not w or any(len(e) != 2 for e in w.values()): raise SystemExit(f'FAIL {ref}: cannot read transformer {val} {pins}')
            wl = [(e['TOP'], e['BOTTOM'], float(m.group(1) if k.startswith('P') else m.group(2))) for k, e in sorted(w.items())]
            if fx is None: el.append(('X', ref, wl))
            else:
                a_, _, lm, kc, dp, ds, cw = xfmr_params(ref, val, fx, notes)
                el.append(('XL', ref, [(t, b_, lm * (n_ / a_) ** 2, dp if k.startswith('P') else ds) for (t, b_, n_), k in zip(wl, sorted(w))], kc))
                if cw > 0: el += [('C', f'{ref}_C.{k}', e['TOP'], e['BOTTOM'], cw) for k, e in sorted(w.items()) if not k.startswith('P')]
        elif (lay := opamp_layout(typ, val)) is not None:
            for i, (o, a, b) in enumerate(lay[0]):
                if all(k in pins for k in (o, a, b)): el.append(('A', f'{ref}{lay[3][i]}', pins[o], pins[a], pins[b]))
        else:
            open_.append(f'{ref} {typ}')
    for c in closes:
        m = re.fullmatch(r'(\w+):(\w+)-(\w+)(?:=(\S+))?', c)
        if not m or m.group(1) not in rows: raise SystemExit(f'FAIL --close {c}: use REF:pinA-pinB[=ohms] with a ref of this board')
        pins = rows[m.group(1)][2]
        if m.group(2) not in pins or m.group(3) not in pins or pins[m.group(2)] == '-' or pins[m.group(3)] == '-':
            raise SystemExit(f'FAIL --close {c}: pin not found or open on {m.group(1)}')
        rv = check_sync.si(m.group(4)) if m.group(4) else RW
        if rv is None: raise SystemExit(f'FAIL --close {c}: invalid resistance {m.group(4)}')
        el.append(('R', c, pins[m.group(2)], pins[m.group(3)], rv))
        open_ = [o for o in open_ if o.split()[0] != m.group(1)]
    unk = set(sets) - used
    if unk: raise SystemExit(f'FAIL --set names not found: {", ".join(sorted(unk))}')
    return el, open_, notes

def op_poles(net, board, models):
    """{op-amp element: (A0, GBW)} of the parts with a .MODEL OPAMP card in `models` (the rule of spice_deck and dk_setup), and the header text that names them ('' = none)."""
    if not models: return {}, ''
    if not os.path.isfile(models): fail(f'--models {models}: file not found')
    import dk_engine as dk
    cards = dk.parse_models(models); pole, txt = {}, []
    for (b, ref), (typ, val, _) in sorted(audit_netlist.read(net)[0].items(), key=lambda r: r[0][1]):
        kind, p = cards.get(val.upper(), ('', {}))
        lay = opamp_layout(typ, val)
        if kind != 'opamp' or (board and b not in (board, None)) or lay is None: continue
        v = (p.get('A0', A0), p.get('GBW', GBW)); pole.update({f'{ref}{h}': v for h in lay[3]}); txt.append(f'{ref} A0 {v[0]:g} GBW {v[1]:g}')
    return pole, ' | card: ' + ', '.join(txt) if txt else ''

def solve(el, src, out, freqs, gnd, op_pole=None):
    """op_pole: {op-amp element: (A0, GBW)} from its card (op_poles); an op-amp not in it takes the kit-wide pair."""
    nodes = {}
    def ix(n):
        if n in gnd or n is None: return -1
        return nodes.setdefault(n, len(nodes))
    drop = {e[1] for e in el if e[0] == 'A' and e[2] == src[0]}
    el = [e for e in el if e[1] not in drop]
    for e in el:
        if e[0] in 'RCL': ix(e[2]); ix(e[3])
        elif e[0] == 'A': [ix(n) for n in e[2:]]
        elif e[0] == 'X': [ix(n) for a, b, _ in e[2] for n in (a, b)]
        elif e[0] == 'XL': [ix(n) for a, b, _, _ in e[2] for n in (a, b)]
        elif e[0] == 'REG': [ix(n) for n in e[2:5]]
        elif e[0] == 'VCA': [ix(n) for n in e[2:5]]
        elif e[0] == 'OTA': [ix(n) for n in e[2:6]]
    for n in (*src, *out):
        if n and n not in gnd and n not in nodes: raise SystemExit(f'FAIL node {n} is not on the modelled circuit')
    ex = []                                               # extra unknowns: source, op-amp outputs, windings
    ex.append(('V', src))
    ex += [('A', e) for e in el if e[0] == 'A']
    ex += [('G', e) for e in el if e[0] == 'REG']
    for e in el:
        if e[0] == 'X': ex += [('W', (e, k)) for k in range(len(e[2]))]
        if e[0] == 'XL': ex += [('M', (e, k)) for k in range(len(e[2]))]
    import numpy as np
    N = len(nodes); M = N + len(ex); H = []
    for f in freqs:
        s = 2j * math.pi * f
        Y = np.zeros((M, M), complex); rhs = np.zeros(M, complex)
        for k in range(N): Y[k, k] += GMIN
        def stamp(a, b, y):
            ia, ib = ix(a), ix(b)
            if ia >= 0: Y[ia, ia] += y
            if ib >= 0: Y[ib, ib] += y
            if ia >= 0 and ib >= 0: Y[ia, ib] -= y; Y[ib, ia] -= y
        for e in el:
            if e[0] == 'R': stamp(e[2], e[3], 1 / e[4])
            elif e[0] == 'C': stamp(e[2], e[3], s * e[4])
            elif e[0] == 'L': stamp(e[2], e[3], 1 / (s * e[4]) if f else 1e12)
            elif e[0] == 'VCA':
                _, _, ni, no, ng, g_in, g_m = e
                stamp(ni, ng, g_in)
                for row, sg in ((ix(no), -1), (ix(ng), 1)):
                    if row >= 0:
                        if ix(ni) >= 0: Y[row, ix(ni)] += sg * g_m
                        if ix(ng) >= 0: Y[row, ix(ng)] -= sg * g_m
            elif e[0] == 'OTA':
                _, _, np_, nm_, no, ng, g_m = e
                for row, sg in ((ix(no), -1), (ix(ng), 1)):
                    if row >= 0:
                        if ix(np_) >= 0: Y[row, ix(np_)] += sg * g_m
                        if ix(nm_) >= 0: Y[row, ix(nm_)] -= sg * g_m
        def vs(k, p, n):
            ip, in_ = ix(p), ix(n)
            if ip >= 0: Y[ip, k] += 1; Y[k, ip] += 1
            if in_ >= 0: Y[in_, k] -= 1; Y[k, in_] -= 1
        winding, coupled = {}, {}
        for j, (kind, d) in enumerate(ex):
            k = N + j
            if kind == 'V': vs(k, d[0], d[1]); rhs[k] = 1
            elif kind == 'G':                             # REG_ADJ: v(out) = v(adj) (small signal); i_k (out->adj) is drawn from IN into ADJ
                vs(k, d[3], d[4])
                if ix(d[2]) >= 0: Y[ix(d[2]), k] -= 1
                if ix(d[4]) >= 0: Y[ix(d[4]), k] += 1
            elif kind == 'A':
                _, _, o, a, b = d; vs(k, o, None)
                a0, gbw = (op_pole or {}).get(d[1], (A0, GBW)); A = a0 / (1 + s * a0 / (2 * math.pi * gbw))
                if ix(a) >= 0: Y[k, ix(a)] -= A
                if ix(b) >= 0: Y[k, ix(b)] += A
            elif kind == 'M':
                coupled.setdefault(d[0][1], (d[0], []))[1].append(k)
            else:
                winding.setdefault(d[0][1], []).append((k, d[0][2][d[1]]))
        for ref, (e, ks) in coupled.items():              # coupled windings (ac --map, dk)
            w, kc = e[2], e[3]
            for i, k in enumerate(ks):
                a, b, L, R = w[i]
                if ix(a) >= 0: Y[ix(a), k] += 1; Y[k, ix(a)] += 1
                if ix(b) >= 0: Y[ix(b), k] -= 1; Y[k, ix(b)] -= 1
                Y[k, k] -= R + s * L
                for j, kj in enumerate(ks):
                    if j != i: Y[k, kj] -= s * kc * math.sqrt(L * w[j][2])
        for ref, ws in winding.items():                   # ideal multi-winding transformer, RW per winding
            (k1, (a1, b1, n1)) = ws[0]
            for k, (a, b, nk) in ws:
                if ix(a) >= 0: Y[ix(a), k] += 1
                if ix(b) >= 0: Y[ix(b), k] -= 1
            for k, (a, b, nk) in ws[1:]:                  # n1 (Va-Vb-RW ik) - nk (Va1-Vb1-RW i1) = 0
                for node, sg in ((a, n1), (b, -n1), (a1, -nk), (b1, nk)):
                    if ix(node) >= 0: Y[k, ix(node)] += sg
                Y[k, k] -= n1 * RW; Y[k, k1] += nk * RW
            for k, (a, b, nk) in ws: Y[k1, k] += nk       # ampere-turns sum = 0, on the first winding's row
        try: x = np.linalg.solve(Y, rhs)
        except np.linalg.LinAlgError:
            sys.exit('FAIL singular circuit: two sources drive one node (op-amp outputs tied, parked half wired to a '
                     'used node, transformer winding across a source) or a part loop with no reference to ground')
        V = lambda n: 0 if (n is None or ix(n) < 0) else x[ix(n)]
        H.append((V(out[0]) - V(out[1])) / (V(src[0]) - V(src[1])))
    return H, sorted(drop)

def cmd_ac(a):
    opt = {'--in': None, '--out': None, '--board': None, '--set': '', '--close': '', '--gnd': '0V,V+,V-',
           '--f': '10:40000:240', '--csv': None, '--sens': None, '--map': None, '--models': None, '--opamp': None, '--load': ''}
    a = list(a)
    allow_open = '--allow-open' in a; a = [x for x in a if x != '--allow-open']
    take_opts(a, opt)
    if len(a) != 1 or not opt['--in'] or not opt['--out']: usage_exit('usage: gmk.py ac <net> --in N[,M] --out N[,M] [--board B] [--set ...] [--models LIB] [--load A,B=10k] [--opamp NAME[:1|2|4]]')
    if opt['--models']: register_opamps_from_lib(opt['--models'])
    if opt['--opamp']: register_opamps_from_spec(opt['--opamp'])
    sets = parse_sets(opt['--set'])
    gnd = set(opt['--gnd'].split(','))
    pair = lambda s: (s.split(',') + [None])[:2]
    if opt['--sens']: sens_tol(opt['--sens'])
    f0, f1, n = freq_range(opt['--f'])
    freqs = [f0] if n == 1 else [f0 * (f1 / f0) ** (i / (n - 1)) for i in range(n)]
    if opt['--map'] is not None: check_map(opt['--map'])
    fx = fixtures([p for p in opt['--map'].split(',') if p])[0] if opt['--map'] is not None else None
    el, open_, notes = elaborate(a[0], opt['--board'], sets, [c for c in opt['--close'].split(',') if c], gnd, fx)
    known = gnd | {n_ for (b, _), (_, _, p) in audit_netlist.read(a[0])[0].items() if not opt['--board'] or b in (opt['--board'], None) for n_ in p.values()}
    for ld in [x for x in opt['--load'].split(';') if x]:                  # same text as spice/dk --load; the ':' keeps it out of --sens
        nn_, _, r_ = ld.partition('='); a_, _, b_ = nn_.partition(','); ohm = check_sync.si(r_) if r_ else None
        if not a_ or not ohm or ohm <= 0: fail(f'--load {ld!r} must be NODE[,NODE]=OHMS; example: --load OUT,0V=10k')
        off = [n_ for n_ in (a_, b_) if n_ and n_ not in known]
        if off: fail(f'--load {ld!r}: no node {", ".join(off)} in the netlist, so nothing would be loaded; use a node name of {a[0]}')
        el.append(('R', f'LOAD:{ld}', a_, b_ or opt['--gnd'].split(',')[0], ohm))
    src, dst = pair(opt['--in']), pair(opt['--out']); op_pole, cards_ = op_poles(a[0], opt['--board'], opt['--models'])
    seen = reach(el, src, gnd)
    rows = {r: v for (b, r), v in audit_netlist.read(a[0])[0].items() if not opt['--board'] or b in (opt['--board'], None)}
    spice_ac = ' '.join(['`gmk.py spice ac', a[0], *(x for k in ('--in', '--out', '--board', '--set') if opt[k] for x in (k, opt[k])),       # the same question with the tubes and transistors in
                         '--models', opt['--models'] or '<lib>', '--map', opt['--map'] or '<map>', *(['--sens', opt['--sens']] if opt['--sens'] else [])]) + '`'
    touch = [o.split()[0] for o in open_ if set(rows[o.split()[0]][2].values()) & seen]
    if not any(n in seen for n in dst if n and n not in gnd):
        sys.exit(f'FAIL --out {opt["--out"]} is not reached from --in {opt["--in"]} through modelled parts.\n'
                 f'OPEN parts on nodes reached from --in: {", ".join(touch) or "-"} -> --close the ones on the signal path, '
                 f'or the op-amp type is not in OPAMP1/OPAMP2/OPAMP4.' + (f' Tubes, transistors and diodes: {spice_ac}.' if any(_is_active_nl(rows[r][0]) for r in touch) else ''))
    if touch: open_ = [o + (' *' if o.split()[0] in touch else '') for o in open_]
    _, _pnodes = signal_path(el, src, dst, gnd)
    _bad_nl = sorted({o.split()[0] for o in open_ if _is_active_nl(rows[o.split()[0]][0]) and (set(rows[o.split()[0]][2].values()) & _pnodes)})
    if _bad_nl and not allow_open:
        print(f'FAIL ac: active/nonlinear OPEN part(s) on signal path ({opt["--in"]} -> {opt["--out"]}): {", ".join(_bad_nl)}. `gmk ac` leaves them open-circuit; use {spice_ac} or pass --allow-open.', file=sys.stderr)
        sys.exit(2)
    H, drop = solve(el, src, dst, freqs, gnd, op_pole)
    lines = [f'# gmk {VERSION} ac | netlist {a[0]} sha256 {sha(a[0], 8)} | board {opt["--board"] or "-"}',
             f'# in {opt["--in"]} out {opt["--out"]} | set {opt["--set"] or "-"} | close {opt["--close"] or "-"} | gnd {opt["--gnd"]}{" | load " + opt["--load"] if opt["--load"] else ""}'
             f' | map {opt["--map"] or "-"} (XFMR {"coupled L, DCR, K" if fx is not None else "ideal"}) | op-amp A0 {A0:g} GBW {GBW:g}{cards_}',
             f'# defaults: {"; ".join(notes) or "-"}', f'# replaced by source: {", ".join(drop) or "-"}',
             f'# OPEN (not modelled; * = on a node reached from --in): {", ".join(open_) or "-"}', 'f_hz,db,deg']
    lines += [f'{f:.6g},{20 * math.log10(max(abs(h), 1e-30)):.5f},{math.degrees(cmath.phase(h)):.3f}' for f, h in zip(freqs, H)]
    txt = '\n'.join(lines) + '\n'
    if opt['--csv']:
        with open(opt['--csv'], 'w', encoding='utf-8') as _f:
            _f.write(txt)
    k = min(range(n), key=lambda i: abs(freqs[i] - 1000))
    db = [20 * math.log10(max(abs(h), 1e-30)) for h in H]
    print('\n'.join(lines[:5]) + f'\n1 kHz {db[k]:+.3f} dB | min {min(db):+.3f} max {max(db):+.3f} dB ({f0:g}-{f1:g} Hz)'
          + (f' -> {opt["--csv"]}' if opt['--csv'] else ''))
    op_ = [o[:-2] for o in open_ if o.endswith(' *')]                      # F1a: one conclusion line for the person who does not read the CSV; it sits before f_hz so the CSV stays parseable
    print(f'=> ac {"WARN" if op_ else "OK"}: {opt["--in"]} -> {opt["--out"]} at 1 kHz {db[k]:+.3f} dB, {min(db):+.3f}..{max(db):+.3f} dB over {f0:g}-{f1:g} Hz'
          + (f'; {len(op_)} part(s) on the signal path are OPEN (not modelled, so this figure ignores them): {", ".join(op_)}' if op_ else '; every part on the signal path is modelled'))
    if opt['--sens']:
        bare = sorted({o.split()[0] for o in open_ if o.endswith(' *') and _is_active_nl(rows[o.split()[0]][0])})
        if bare and not allow_open:
            print(f'FAIL --sens: {", ".join(bare)} carry the signal but `ac` leaves them OPEN, so this ranking means nothing. Use {spice_ac}.', file=sys.stderr)
            sys.exit(2)
        return sens(el, src, dst, freqs, gnd, opt['--sens'], db, op_pole)
    if not opt['--csv']: print(txt[txt.index('f_hz'):], end='')

def reach(el, src, gnd):
    """Nodes reached from the source through modelled parts (ground does not conduct here)."""
    adj = {}
    def link(a, b):
        if a and b and a not in gnd and b not in gnd: adj.setdefault(a, set()).add(b); adj.setdefault(b, set()).add(a)
    for e in el:
        if e[0] in 'RCL': link(e[2], e[3])
        elif e[0] == 'A': link(e[3], e[2]); link(e[4], e[2])
        elif e[0] == 'REG': link(e[2], e[3]); link(e[3], e[4])
        elif e[0] == 'VCA': link(e[2], e[3])
        elif e[0] == 'OTA': link(e[2], e[4]); link(e[3], e[4])
        elif e[0] in ('X', 'XL'):
            ns = [n for a, b, *_ in e[2] for n in (a, b) if n not in gnd]
            for n in ns[1:]: link(ns[0], n)
    seen = {n for n in src if n and n not in gnd}; todo = list(seen)
    while todo:
        for m in adj.get(todo.pop(), ()):
            if m not in seen: seen.add(m); todo.append(m)
    return seen

def signal_path(el, src, dst, gnd):
    """Forward-reachable set and nodes on a directed src->dst path matching solve() (op-amp 'A' is in+/in- -> out only)."""
    drop = {e[1] for e in el if e[0] == 'A' and e[2] == src[0]}
    fwd, rev = {}, {}
    def dlink(a, b):
        if a and b and a not in gnd and b not in gnd:
            fwd.setdefault(a, set()).add(b)
            rev.setdefault(b, set()).add(a)
    def blink(a, b):
        dlink(a, b); dlink(b, a)
    for e in el:
        if e[1] in drop: continue
        if e[0] in 'RCL': blink(e[2], e[3])
        elif e[0] == 'A': dlink(e[3], e[2]); dlink(e[4], e[2])
        elif e[0] == 'REG': blink(e[2], e[3]); blink(e[3], e[4])
        elif e[0] == 'VCA': dlink(e[2], e[3])
        elif e[0] == 'OTA': dlink(e[2], e[4]); dlink(e[3], e[4])
        elif e[0] in ('X', 'XL'):
            ns = [n for a, b, *_ in e[2] for n in (a, b) if n not in gnd]
            for n in ns[1:]: blink(ns[0], n)
    def bfs(adj, seeds):
        seen = {n for n in seeds if n and n not in gnd}; todo = list(seen)
        while todo:
            for m in adj.get(todo.pop(), ()):
                if m not in seen: seen.add(m); todo.append(m)
        return seen
    fset = bfs(fwd, src)
    rset = bfs(rev, dst)
    return fset, fset & rset

def sens_tol(tol):
    """`20%` or `0.2` -> 0.2; between 0 and 100 %, both excluded."""
    try: t = float(tol.rstrip('%')) / (100 if tol.endswith('%') else 1)
    except ValueError: t = 0.0
    if not 0 < t < 1: sys.exit(f'FAIL --sens {tol}: invalid tolerance; give a part of the value between 0 and 100 %, e.g. --sens 20%')
    return t

def sens_row(ref, value, freqs, base, moved):
    """One line of the --sens table: the worst broad / peak / dip change (dB) of the FRs in `moved` against `base`, and the ear verdict."""
    import numpy as np
    m = [0.0, 0.0, 0.0]
    for db in moved:
        _, _, broad, nar = fr_dev(freqs, base, freqs, db)
        if not (np.all(np.isfinite(broad)) and np.all(np.isfinite(nar))):
            sys.exit(f'FAIL --sens {ref}: non-finite FR deviation (broad/narrow contains NaN or Inf)')
        m = [max(m[0], float(np.abs(broad).max())), max(m[1], float(max(nar.max(), 0))), max(m[2], float(max(-nar.min(), 0)))]
    if not all(math.isfinite(x) for x in m):
        sys.exit(f'FAIL --sens {ref}: non-finite sensitivity metric {m!r}')
    v = worst([verdict(x, lo, hi) for x, (_, lo, hi) in zip(m, EAR[:3])])
    return max(m[0] / EAR[0][1], m[1] / EAR[1][1], m[2] / EAR[2][1]), ref, value, m, v

def sens_table(res, tol):
    res.sort(reverse=True)
    low = [r for r in res if r[4] == 'BỎ QUA']
    print(f'# sens +-{tol} at this --set: {len(res)} refs, {len(low)} below "ignore" (no tuning, no measurement needed)')
    print(f'{"ref":10s} {"value":>10s} {"broad":>7s} {"peak":>7s} {"dip":>7s}  verdict')
    for _, r, v, m, vd in [x for x in res if x[4] != 'BỎ QUA'] + low[:5]:
        print(f'{r:10s} {v:10.4g} {m[0]:7.3f} {m[1]:7.3f} {m[2]:7.3f}  {vd}')
    if len(low) > 5: print(f'... {len(low) - 5} more below ignore: {" ".join(x[1] for x in low[5:])}')

def sens(el, src, dst, freqs, gnd, tol, base, op_pole=None):
    """Move each R/C/L by +-tol, rank by the ear table. Knob halves (P1.LO) and --close links are not moved."""
    t = sens_tol(tol); res = []
    for i, e in enumerate(el):
        if e[0] not in 'RCL' or '.' in e[1] or ':' in e[1]: continue
        moved = [solve(el[:i] + [e[:4] + (e[4] * k,)] + el[i + 1:], src, dst, freqs, gnd, op_pole)[0] for k in (1 + t, 1 - t)]
        res.append(sens_row(e[1], e[4], freqs, base, [[20 * math.log10(max(abs(h), 1e-30)) for h in H] for H in moved]))
    sens_table(res, tol)
