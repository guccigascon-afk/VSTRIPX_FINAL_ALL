"""gmk.dk.common — Shared helpers for DK setup, emit, bridge, and partition."""
import sys, fnmatch, math, os, shutil
from gmk.core import KIT, sha
import audit_netlist, check_sync

DK_TAU = 100.0  # s, leak of the core flux integrator: only fixes DC (flux 0 at the op point); physics sets the decay (Lm/R)


def S_ok(n, el):
    import dk_engine as dk
    return any(n in dk.element_nodes(e) for e in el)


def per_auto(f, per):
    """periods to simulate: at least 1.5 s below 200 Hz, so LF poles (coupling caps, Lm resonance) have settled."""
    return per if per != 'auto' else (30 if f >= 200 else max(30, math.ceil(1.5 * f)))


def thd_pct(h): return 100 * math.sqrt(sum(10 ** (x / 10) for x in h))


def mosfet_params(p):
    """numbers of a kind 11 device; GAMMA > 0 gives it the third port (bulk to source)"""
    return [p[k] for k in ('KP', 'VTO', 'LAMBDA')] + [p.get('IS_BD', 0.0), p.get('N_BD', 1.0)] + ([p['GAMMA'], p['PHI']] if p.get('GAMMA', 0.0) > 0.0 else [])


def pentode_params(p):
    """numbers of a kind 9 device. GG XI CG only when GG is on: without it the list (and the emitted header) is the one of cards that never had it."""
    return [p[k] for k in ('MU', 'EX', 'KG1', 'KG2', 'KP', 'KVB', 'ISG', 'NG') + (('GG', 'XI', 'CG') if p['GG'] > 0 else ())]


def temperature(opt):
    """--temp in C (default 27); FAIL when it is not a temperature."""
    t = opt.get('--temp')
    try: c = 27.0 if t in (None, '') else float(t)
    except ValueError: c = math.nan
    if not (math.isfinite(c) and c > -273.15): sys.exit(f'FAIL --temp must be a finite number in C (> -273.15), got {t!r}')
    return c


def diode_params(p, temp_c=27.0):
    """numbers of a kind 0 device at temp_c, in the kT/q of 27 C the runtime uses."""
    import dk_engine as dk
    is_, n = dk.diode_is_at(p['IS'], p['N'], temp_c, p.get('EG', 1.11), p.get('XTI', 3.0), p.get('TNOM', 27.0))
    return [is_, n, p['RS'], p.get('BV', 0.0), p.get('IBV', 1e-3), (p.get('NBV') or 0.0) * (dk.vt_at(temp_c) / dk.VT_27)]


def bjt_params(p, temp_c=27.0):
    """numbers of a kind 1 device at temp_c, in the kT/q of 27 C the runtime uses. VBBE NBBE IBBE only when the card has a breakdown: without it the list (and the emitted header) is the one of cards that never had it."""
    import dk_engine as dk
    p = dk.bjt_at(p, temp_c); r = dk.vt_at(temp_c) / dk.VT_27; p = {**p, **{k: p[k] * r for k in ('NF', 'NR', 'NE', 'NC', 'NBBE')}}
    return [p[k] for k in ('IS', 'BF', 'BR', 'NF', 'NR', 'VAF', 'VAR', 'IKF', 'IKR', 'ISE', 'NE', 'ISC', 'NC', 'NKF', 'RB', 'RC', 'RE') + (('VBBE', 'NBBE', 'IBBE') if p['VBBE'] > 0 else ())]


def core_params(p):
    """-> (kind, numbers) of a CORE device: 12 with the constants of a Chan core (T1_BS ..), else 2 (T1_SAT). The runtime fills in the memory."""
    if 'BS' in p: return 12, [p[k] for k in ('BS', 'BR', 'HC', 'AREA', 'LPATH', 'LGAP', 'TURNS', 'KMIN', 'LM')]
    return 2, [p['LS'], p['LM'], 0.0, p.get('HYST', 0.0), 0.0]


GRID_BIAS_LIM = 0.010      # V: a false grid bias below this is not reported


def grid_bias_errors(model, ix):
    """-> [(ref, grid node, error in V or None, ISG, card)] of the tubes whose ISG reverse current moves their own grid by more than GRID_BIAS_LIM."""
    out = []
    for dv, x, x2 in model.grid_bias() or []:
        q = ix(dv['n']['G'])
        if q < 0: continue
        err = None if x2 is None else float(x[q] - x2[q])
        if err is None or abs(err) > GRID_BIAS_LIM: out.append((dv['ref'], dv['n']['G'], err, dv['p']['ISG'], dv.get('card', '?')))
    return out


def grid_bias_warn(S, seen):
    """-> '' or one WARN line for the tubes with a false grid bias. seen {ref: error} is shared by the configs of one command: a tube is named
    again only when a later config makes its error more than GRID_BIAS_LIM worse."""
    errs = S['grid_bias'] if S['grid_bias'] is not None else grid_bias_errors(S['model'], S['ix'])
    size = lambda e: 0.0 if e is None else abs(e)
    new = [e for e in errs if e[0] not in seen or size(e[2]) > size(seen[e[0]]) + GRID_BIAS_LIM]
    seen.update({e[0]: e[2] for e in new})
    if not new: return ''
    return ('WARN tube grid bias is false: the reverse saturation current of the ISG grid (Vgk < 0) moves the grid at the operating point: '
            + ', '.join(f'{ref} v({nd}) ' + (f'{e:+.3f} V' if e is not None else 'not known (no operating point without that current)') + f' (card {card} ISG={isg:g})' for ref, nd, e, isg, card in new)
            + '. A real grid does not source it: use GG/XI/CG on the card, or a smaller ISG')


def full_scale_warn(setup, sets, groups, opt, seen):
    """-> WARN lines for transistors without VBBE that the plugin can drive into reverse breakdown: 30 ms of 1 kHz at +6 dBFS (the hottest input os-pick tests), pots as set and
    all at 1. setup(sets) -> dk_setup result. Without --vfs-in full scale is not known (dk emit for a hand-written plugin): a NOTE when +24 dBu = 0 dBFS would do it.
    A circuit without such a transistor costs nothing. seen = refs already named (shared by the configs of one command)."""
    import numpy as np
    out = []; full = ','.join([kv for kv in sets.split(',') if kv and not any(fnmatch.fnmatchcase(g, k := kv.split('=')[0]) or k[:-1] == g for g in groups)] + [f'{g}=1' for g in groups])
    for st in dict.fromkeys((sets, full)):
        S = setup(st)
        if all(dv['kind'] != 'Q' or dv['p']['VBBE'] > 0 or dv['ref'] in seen for dv in S['devs']): continue
        M = S['model']; M.set_fs(48000.0)
        for vfs in ([float(opt['--vfs-in'])] if opt.get('--vfs-in') else [1.0, 17.36]):
            M.be_rev = {}; M.run(2.0 * vfs * np.sin(2 * math.pi * 1000 / 48000 * np.arange(1440))); M.grid_pos = {}
            w = M.drive_warn(seen)
            out += w if vfs < 17 or opt.get('--vfs-in') else ['NOTE --vfs-in not given; if 0 dBFS is +24 dBu (17.36 V) in your plugin: ' + x for x in w]
    return out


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


def pots_live(name, pots):
    """above kMaxSmwPots (templates/dk_rt/02_model_core.h) setPotsRt keeps the old value: the knobs of the plugin would stand still"""
    if len(pots) > 32: sys.exit(f'FAIL {len(pots)} pot elements in config {name}: the runtime keeps 32 live, the knobs would stand still. Lock those that are no knob of the product (`100k@0.3`)')

def _config_cpp_literal(name, S, rows, livepots, groups, pot0, dc_out_sub=0.0, temp_c=None):
    import numpy as np, dk_engine as dk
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
    pots_live(name, pots)
    temp_c = S['model'].temp_c if temp_c is None else temp_c; devs = []; dev_mask = 0
    for dv in S['devs']:
        p = dv['p']
        if dv['kind'] == 'Q': kind, pv = 1, bjt_params(p, temp_c)
        elif dv['kind'] == 'D': kind, pv = 0, diode_params(p, temp_c)
        elif dv['kind'] == 'J': kind, pv = 3, [p[k_] for k_ in ('VTO', 'BETA', 'LAMBDA', 'IS', 'N', 'RD', 'RS')]
        elif dv['kind'] == 'M': kind, pv = 11, mosfet_params(p)
        elif dv['kind'] == 'V': kind, pv = 4, [p[k_] for k_ in ('MU', 'EX', 'KG1', 'KP', 'KVB', 'ISG', 'NG', 'GG', 'XI', 'CG')]
        elif dv['kind'] == 'OPAMP': kind, pv = 5, [p['A0'], p['VSL'], p['VMID'], p['VHALF']]
        elif dv['kind'] == 'OPAMP_O': kind, pv = 10, [p['VMID'], p['VHALF']]
        elif dv['kind'] == 'OPTO': kind, pv = 6, [p[k_] for k_ in ('IS_LED', 'N_LED', 'R_LED', 'I_REF', 'R_DARK', 'R_ON', 'GAMMA', 'TAU_A', 'TAU_R')] + [p.get('R_MIN', 0.0), 0.0, p.get('TAU_A2', 0.0), p.get('TAU_R2', 0.0), p.get('W2', 0.0), 0.0]
        elif dv['kind'] == 'VCA': kind, pv = 7, [p[k_] for k_ in ('EC_MV', 'R_IN', 'I_MAX')]
        elif dv['kind'] == 'OTA': kind, pv = 8, [p[k_] for k_ in ('VT_OTA', 'IS_ABC', 'N_ABC')]
        elif dv['kind'] == 'PENTODE': kind, pv = 9, pentode_params(p)
        else: kind, pv = core_params(p)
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
