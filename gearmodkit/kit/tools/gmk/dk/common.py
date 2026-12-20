"""gmk.dk.common — Shared helpers for DK setup, emit, bridge, and partition."""
import math, os, shutil
from gmk.core import KIT, sha
import audit_netlist, check_sync

DK_TAU = 100.0  # s, leak of the core flux integrator: only fixes DC (flux 0 at the op point); physics sets the decay (Lm/R)


def S_ok(n, el):
    import dk
    return any(n in dk.element_nodes(e) for e in el)


def per_auto(f, per):
    """periods to simulate: at least 1.5 s below 200 Hz, so LF poles (coupling caps, Lm resonance) have settled."""
    return per if per != 'auto' else (30 if f >= 200 else max(30, math.ceil(1.5 * f)))


def thd_pct(h): return 100 * math.sqrt(sum(10 ** (x / 10) for x in h))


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


def pot_group(base):
    """Canonical ganged-pot group name (e.g. P1A -> P1, P_DRIVE -> P_DRIVE)."""
    return base[:-1] if base and base[-1].isalpha() and len(base) > 2 and base[-2].isdigit() else base


def encode_config(name, S, rows, livepots, groups, pot0, dc_out_sub=0.0):
    """Canonical C++ gmkdk::Config literal encoder (shared across emit and partition)."""
    return _config_cpp_literal(name, S, rows, livepots, groups, pot0, dc_out_sub=dc_out_sub)


def sync_runtime_header(outdir, backup_dir='.gmk_bak'):
    """Copy canonical templates/gmk_dk_runtime.h into outdir, backing up any modified copy into <outdir>/.gmk_bak/."""
    rt_src = os.path.join(KIT, 'templates', 'gmk_dk_runtime.h')
    rt_dst = os.path.join(outdir, 'gmk_dk_runtime.h')
    os.makedirs(outdir, exist_ok=True)
    if os.path.isfile(rt_dst) and sha(rt_dst) != sha(rt_src):
        bak_dir = os.path.join(outdir, backup_dir)
        os.makedirs(bak_dir, exist_ok=True)
        bak = os.path.join(bak_dir, f'gmk_dk_runtime.h.bak-{sha(rt_dst, 8)}')
        shutil.copy2(rt_dst, bak)
        print(f'WARN gmk_dk_runtime.h in {outdir} differs from the kit runtime: saved as {backup_dir}/{os.path.basename(bak)}, replaced by the kit copy')
    shutil.copy2(rt_src, rt_dst)
    return rt_dst
