#!/usr/bin/env python3
"""dk_engine.py — nodal DK model from the elaborated netlist (Gear Mod Kit, version in ../VERSION). Used by `gmk.py dk`.

Linear part (v0.8 / P1). Same element list and same element models as `gmk.py ac` (elaborate()):
  R, C, L, switch/pot halves as R, op-amp = A0 / (1 + s A0 / (2 pi GBW)), XFMR ideal or coupled (--map).
Descriptor MNA:  G x + Cd dx/dt = b u,   Cd = U Q  (one column of U / row of Q per reactive element).
Trapezoidal companion per reactive element (K = 2 fs):
  x_n = Ainv (b u_n + U s_{n-1}),   s_n = 2K Q x_n - s_{n-1},   y_n = d x_n,   Ainv = (G + K Cd)^-1
State space:  s_n = A s_{n-1} + B u_n,  y_n = C s_{n-1} + D u_n,  H(z) = D + C (zI - A)^-1 B  =  H_ac(s = K (z-1)/(z+1)).
Parallel capacitors on the same node pair are merged (one state). Capacitor loops leave unexcited modes at z = -1.
"""
import copy, math
import numpy as np


def build(el, src, out, gnd, A0, GBW, GMIN, RW, vsrc=None, extra_nodes=(), nl_opamps=(), op_pole=None):
    """-> dict with G, Cd, U, Q, b, d, n (unknowns), states (names). Stamps written independently of gmk.solve.
    op_pole: {op-amp element name: (A0, GBW)} from its .MODEL OPAMP card; an op-amp not in it takes A0, GBW."""
    nodes, sealed = {}, []
    def ix(n):
        if n is None or n in gnd: return -1
        if sealed and n not in nodes: raise SystemExit(f'FAIL node {n} is not on the modelled circuit')      # an index past the nodes reads a branch current; -1 would read as ground
        return nodes.setdefault(n, len(nodes))

    drop = {e[1] for e in el if e[0] == 'A' and e[2] == src[0]}
    el = [e for e in el if e[1] not in drop]
    el, islands = prune(el, [n for v in (vsrc or [('src', src[0], src[1], 0, 0)]) for n in v[1:3]] + list(extra_nodes), gnd)
    caps = {}
    for e in el:                                          # merge parallel capacitors (same unordered node pair)
        if e[0] == 'C':
            k = tuple(sorted((e[2], e[3])))
            caps.setdefault(k, [0.0, []]); caps[k][0] += e[4]; caps[k][1].append(e[1])
    el = [e for e in el if e[0] != 'C'] + [('C', '+'.join(v[1]), k[0], k[1], v[0]) for k, v in caps.items()]
    for e in el:
        if e[0] in 'RCL': ix(e[2]); ix(e[3])
        elif e[0] == 'A': [ix(n) for n in e[2:5]]
        elif e[0] == 'X': [ix(n) for a, b, _ in e[2] for n in (a, b)]
        elif e[0] == 'XL': [ix(n) for a, b, _, _ in e[2] for n in (a, b)]
        elif e[0] == 'F': ix(e[2]); ix(e[3])
        elif t_ := e[0]:
            if t_ == 'REG': [ix(n) for n in e[2:5]]
            elif t_ == 'VCA': [ix(n) for n in e[2:5]]
            elif t_ == 'OTA': [ix(n) for n in e[2:6]]
    vs = vsrc or [('src', src[0], src[1], 1.0, 0.0)]
    for _, p_, n_, _, _ in vs: ix(p_); ix(n_)
    for n in extra_nodes: ix(n)
    for n in (*src, *out):
        if n and n not in gnd and n not in nodes: raise SystemExit(f'FAIL node {n} is not on the modelled circuit')
    if not nodes:
        hint = f' (pruned islands: {", ".join(islands)})' if islands else ''
        raise SystemExit(f'FAIL dk: no active non-ground nodes remain on the modelled circuit{hint}')
    sealed.append(1); N = len(nodes); extra = [f'V:{v[0]}' for v in vs]
    for e in el:
        if e[0] == 'A':
            extra.append('A:' + e[1])
            if e[1] in nl_opamps: extra.append('AX:' + e[1])     # internal pole node x: stage 1 (slew limit) -> pole -> stage 2 (rail clamp) -> output
        elif e[0] == 'X': extra += [f'W:{e[1]}.{k}' for k in range(len(e[2]))]
        elif e[0] == 'XL': extra += [f'M:{e[1]}.{k}' for k in range(len(e[2]))]
        elif e[0] == 'L': extra.append('L:' + e[1])
        elif e[0] == 'F': extra.append('F:' + e[1])
        elif e[0] == 'REG': extra.append('G:' + e[1])
    M = N + len(extra); pos = {name: N + i for i, name in enumerate(extra)}
    G = np.zeros((M, M)); b = np.zeros(M); bdc = np.zeros(M); Ucols, Qrows, states = [], [], []
    for k in range(N): G[k, k] += GMIN

    def g2(a, c, y):
        ia, ic = ix(a), ix(c)
        if ia >= 0: G[ia, ia] += y
        if ic >= 0: G[ic, ic] += y
        if ia >= 0 and ic >= 0: G[ia, ic] -= y; G[ic, ia] -= y

    def branch(k, a, c):                                  # current unknown k leaves a, enters c; row k gets Va - Vc
        ia, ic = ix(a), ix(c)
        if ia >= 0: G[ia, k] += 1; G[k, ia] += 1
        if ic >= 0: G[ic, k] -= 1; G[k, ic] -= 1

    def unit(i):
        v = np.zeros(M)
        if i >= 0: v[i] = 1.0
        return v

    for name, p_, n_, cu, dc in vs:
        k = pos[f'V:{name}']; branch(k, p_, n_); b[k] = cu; bdc[k] = dc
    wind = {}
    for e in el:
        t = e[0]
        if t == 'R': g2(e[2], e[3], 1.0 / e[4])
        elif t == 'VCA':
            _, _, ni, no, ng, g_in, g_m = e
            g2(ni, ng, g_in)
            for row, sg in ((ix(no), -1), (ix(ng), 1)):
                if row >= 0:
                    if ix(ni) >= 0: G[row, ix(ni)] += sg * g_m
                    if ix(ng) >= 0: G[row, ix(ng)] -= sg * g_m
        elif t == 'OTA':
            _, _, np_, nm_, no, ng, g_m = e
            for row, sg in ((ix(no), -1), (ix(ng), 1)):
                if row >= 0:
                    if ix(np_) >= 0: G[row, ix(np_)] += sg * g_m
                    if ix(nm_) >= 0: G[row, ix(nm_)] -= sg * g_m
        elif t == 'C':
            u = unit(ix(e[2])) - unit(ix(e[3]))
            Ucols.append(u); Qrows.append(e[4] * u); states.append(f'C {e[1]}')
        elif t == 'L':
            k = pos['L:' + e[1]]; branch(k, e[2], e[3])     # row: Va - Vb - L di/dt = 0
            Ucols.append(unit(k)); Qrows.append(-e[4] * unit(k)); states.append(f'L {e[1]}')
        elif t == 'A':
            k = pos['A:' + e[1]]; o, p, m = e[2], e[3], e[4]; a0, gbw = (op_pole or {}).get(e[1], (A0, GBW))
            io = ix(o)
            if io >= 0: G[io, k] += 1; G[k, io] += 1        # output current unknown; row: v_o (1 + s tau) - A0 v_d = 0
            if e[1] not in nl_opamps:
                if ix(p) >= 0: G[k, ix(p)] -= a0
                if ix(m) >= 0: G[k, ix(m)] += a0
                Ucols.append(unit(k)); Qrows.append(a0 / (2 * math.pi * gbw) * unit(io)); states.append(f'opamp pole {e[1]}')
            else:                                         # row k: v_o = g(x) (device OPAMP_O); row kx: x (1 + s tau) = f1(v_d) (device OPAMP); pole on x, not on the output
                kx = pos['AX:' + e[1]]; G[kx, kx] += 1.0
                Ucols.append(unit(kx)); Qrows.append(a0 / (2 * math.pi * gbw) * unit(kx)); states.append(f'opamp pole {e[1]}')
        elif t == 'F':                                    # core flux of winding 0: lam' + lam/tau = Va - Vb - R i_w
            k = pos['F:' + e[1]]; ia, ib = ix(e[2]), ix(e[3])
            if ia >= 0: G[k, ia] -= 1
            if ib >= 0: G[k, ib] += 1
            G[k, pos[e[4]]] += e[5]; G[k, k] += 1.0 / e[6]
            Ucols.append(unit(k)); Qrows.append(unit(k)); states.append(f'flux {e[1]}')
        elif t == 'REG':                                  # ideal LDO: v(out) - v(adj) = vref (DC only); -i_k leaves IN and enters ADJ
            k = pos['G:' + e[1]]; branch(k, e[3], e[4]); bdc[k] = e[5]
            if ix(e[2]) >= 0: G[ix(e[2]), k] -= 1
            if ix(e[4]) >= 0: G[ix(e[4]), k] += 1
        elif t == 'X':
            for j, w in enumerate(e[2]): wind.setdefault(e[1], []).append((pos[f'W:{e[1]}.{j}'], w))
        elif t == 'XL':
            ks = [pos[f'M:{e[1]}.{j}'] for j in range(len(e[2]))]
            Lm = np.array([[w[2] if i == j else e[3] * math.sqrt(w[2] * v[2]) for j, v in enumerate(e[2])] for i, w in enumerate(e[2])])
            for kk, (a, c, L, R) in zip(ks, e[2]): branch(kk, a, c); G[kk, kk] -= R
            for i, kk in enumerate(ks):
                Ucols.append(unit(kk)); Qrows.append(-sum(Lm[i, j] * unit(kj) for j, kj in enumerate(ks))); states.append(f'XFMR {e[1]}.{i}')
    for ref, ws in wind.items():                          # ideal multi-winding transformer, same equations as gmk.solve
        (k1, (a1, b1, n1)) = ws[0]
        for k, (a, c, nk) in ws:
            if ix(a) >= 0: G[ix(a), k] += 1
            if ix(c) >= 0: G[ix(c), k] -= 1
        for k, (a, c, nk) in ws[1:]:
            for node, sg in ((a, n1), (c, -n1), (a1, -nk), (b1, nk)):
                if ix(node) >= 0: G[k, ix(node)] += sg
            G[k, k] -= n1 * RW; G[k, k1] += nk * RW
        for k, (a, c, nk) in ws: G[k1, k] += nk
    U = np.array(Ucols).T if Ucols else np.zeros((M, 0)); Q = np.array(Qrows) if Qrows else np.zeros((0, M))
    d = unit(ix(out[0])) - unit(ix(out[1]))
    return dict(G=G, U=U, Q=Q, Cd=U @ Q, b=b, bu=b, bdc=bdc, d=d, M=M, states=states, drop=sorted(drop), nodes=nodes, unit=unit,
                ix=ix, islands=islands, pos=pos)


def eq_cond(A):
    """condition number after row/column equilibration (what an LU with scaling sees); raw cond is dominated by GMIN."""
    r = 1 / np.sqrt(np.abs(A).max(1)); c = 1 / np.sqrt(np.abs(A).max(0))
    return float(np.linalg.cond(A * r[:, None] * c[None, :]))


def dc_floating(el, groups, gnd):
    """node groups with no DC path to ground (through R, L, windings, op-amp outputs, sources, devices): their common
    mode is held only by GMIN. groups = extra node lists that conduct (sources, device terminals)."""
    par = {}
    def f(n):
        while par.setdefault(n, n) != n: par[n] = par[par[n]]; n = par[n]
        return n
    G0 = '__gnd__'; nn = lambda n: G0 if (n is None or n in gnd) else n
    links = []
    for e in el:
        if e[0] in 'RL': links.append([e[2], e[3]])
        elif e[0] == 'A': links.append([e[2], None])
        elif e[0] == 'REG': links.append([e[3], e[4]])
        elif e[0] in ('X', 'XL'): links += [[w[0], w[1]] for w in e[2]]
    for g in list(groups) + links:
        g = [nn(n) for n in g]
        for n in g[1:]: par[f(g[0])] = f(n)
    allnodes = {nn(n) for e in el for n in element_nodes(e)}
    out = {}
    for n in allnodes:
        if f(n) != f(G0): out.setdefault(f(n), []).append(n)
    return sorted(sorted(v) for v in out.values())


def element_nodes(e):
    if e[0] in 'RCL': return [e[2], e[3]]
    if e[0] == 'A': return list(e[2:5])
    if e[0] in ('X', 'XL'): return [n for w in e[2] for n in w[:2]]
    if e[0] == 'F': return [e[2], e[3]]
    if e[0] == 'REG': return [e[2], e[3], e[4]]
    if e[0] == 'VCA': return list(e[2:5])
    if e[0] == 'OTA': return list(e[2:6])
    return []


def prune(el, keep, gnd):
    """drop elements on islands: node groups joined to no source, rail, device or ground (open switch positions, unused
    taps). They only add GMIN-held nodes (cond ~1e19) and never carry signal. Returns (elements, removed refs)."""
    par = {}
    def f(n):
        while par.setdefault(n, n) != n: par[n] = par[par[n]]; n = par[n]
        return n
    G0 = '__gnd__'
    nn = lambda n: G0 if (n is None or n in gnd) else n
    for e in el:
        ns = [nn(n) for n in element_nodes(e)]
        for n in ns[1:]: par[f(ns[0])] = f(n)
    live = {f(G0)} | {f(nn(n)) for n in keep if n is not None}
    out = [e for e in el if not element_nodes(e) or f(nn(element_nodes(e)[0])) in live]
    return out, sorted(e[1] for e in el if e not in out)


def prune_signal_dead(el, devs, roots, gnd, vs):
    """Exact graph pruning of stages disconnected from the signal path (connected only via GND and ideal
    zero-impedance DC voltage rails where cu == 0). Mathematically identical to the full circuit (null < -170 dB)
    because ideal DC rails enforce constant voltage regardless of current drawn by isolated/bypassed stages.
    Returns (elements, devs, removed refs)."""
    boundary = set(gnd) | {None}
    for _, p_, n_, cu, _ in (vs or ()):
        if cu == 0.0 and (n_ is None or n_ in gnd) and p_ is not None:
            boundary.add(p_)
    par = {}
    def f(n):
        while par.setdefault(n, n) != n:
            par[n] = par[par[n]]
            n = par[n]
        return n
    def link(ns):
        nb = [n for n in ns if n not in boundary]
        for n in nb[1:]:
            par[f(nb[0])] = f(n)
    for e in el:
        link(element_nodes(e))
    for dv in devs:
        link(dv['n'].values())
    for _, p_, n_, cu, _ in (vs or ()):
        if cu != 0.0 or (n_ is not None and n_ not in gnd):
            link((p_, n_))
    live = {f(n) for n in roots if n not in boundary}
    if not live:
        return el, devs, []
    out_el, drop = [], []
    for e in el:
        nb = [n for n in element_nodes(e) if n not in boundary]
        if nb and any(f(n) in live for n in nb):
            out_el.append(e)
        else:
            drop.append(e[1])
    out_devs = []
    for dv in devs:
        nb = [n for n in dv['n'].values() if n not in boundary]
        if nb and any(f(n) in live for n in nb):
            out_devs.append(dv)
        else:
            drop.append(dv['ref'])
    return out_el, out_devs, sorted(set(drop))


def fr_s(m, freqs):
    """H(s) of the descriptor system (consistency with gmk.solve)."""
    return np.array([m['d'] @ np.linalg.solve(m['G'] + 2j * math.pi * f * m['Cd'], m['b']) for f in freqs])


def discretize(m, fs):
    K = 2.0 * fs
    Aw = m['G'] + K * m['Cd']
    try:
        Ainv_b = np.linalg.solve(Aw, m['b']); Ainv_U = np.linalg.solve(Aw, m['U']) if m['U'].shape[1] else np.zeros((m['M'], 0))
    except np.linalg.LinAlgError:
        raise SystemExit('FAIL singular circuit: two sources drive one node or a part loop has no reference to ground')
    n = m['U'].shape[1]
    A = 2 * K * m['Q'] @ Ainv_U - np.eye(n)
    B = 2 * K * m['Q'] @ Ainv_b
    C = m['d'] @ Ainv_U
    D = float(m['d'] @ Ainv_b)
    return dict(A=A, B=B, C=C, D=D, fs=fs, cond=eq_cond(Aw),
                rho=float(max(abs(np.linalg.eigvals(A)))) if n else 0.0, n=n)


def fr_z(ss, freqs):
    n = ss['A'].shape[0]; out = []
    for f in freqs:
        z = np.exp(2j * math.pi * f / ss['fs'])
        out.append(ss['D'] + (ss['C'] @ np.linalg.solve(z * np.eye(n) - ss['A'], ss['B']) if n else 0))
    return np.array(out)


def warp(freqs, fs):
    """analog frequency that the bilinear map sends to digital f: K tan(pi f / fs) / (2 pi)."""
    return [2 * fs * math.tan(math.pi * f / fs) / (2 * math.pi) for f in freqs]


def simulate(ss, u):
    """time-domain recursion, float64: y_n = C s_{n-1} + D u_n; s_n = A s_{n-1} + B u_n."""
    A, B, C, D = ss['A'], ss['B'], ss['C'], ss['D']
    s = np.zeros(A.shape[0]); y = np.empty(len(u))
    for i, x in enumerate(u):
        y[i] = C @ s + D * x
        s = A @ s + B * x
    return y


# ================================================================ non-linear part (v0.9 / P2)
# Device equations = SPICE3/ngspice DC equations (Gummel-Poon without charges, Shockley diode), so that ngspice run on
# the `matched` model card (same parameters, charges and RB modulation removed) is a pure test of this solver.
def vt_at(temp_c=27.0):
    """Thermal voltage k*T/q in volts (ngspice-42 constants; default TNOM 27 C)."""
    return 1.38064852e-23 / 1.6021766208e-19 * (273.15 + float(temp_c))

VT = vt_at(27.0)                                          # ngspice-42 constants at TNOM 27 C
VT_27 = VT

def diode_is_at(is0, n, temp_c, eg=1.11, xti=3.0, tnom=27.0):
    """SPICE diode saturation current I_S(T) and effective emission coeff N_eff (N_eff * VT_27 == N * VT(T))."""
    t0 = 273.15 + float(tnom)
    t = 273.15 + float(temp_c)
    n_ = float(n)
    if abs(t - t0) < 1e-12:
        return float(is0), n_ * (vt_at(temp_c) / VT_27)
    ratio = t / t0
    vt0 = vt_at(tnom)
    is_eff = float(is0) * (ratio ** (float(xti) / n_)) * math.exp((float(eg) / (n_ * vt0)) * (1.0 - t0 / t))
    n_eff = n_ * (vt_at(temp_c) / VT_27)
    return is_eff, n_eff

def bjt_at(p, temp_c):
    """Gummel-Poon card (TNOM 27 C) at temp_c: SPICE law for IS, ISE, ISC (EG, XTI) and BF, BR (XTB). The emission coefficients stay; the caller uses kT/q of temp_c."""
    r = (273.15 + float(temp_c)) / 300.15
    if abs(r - 1.0) < 1e-12: return p
    a = (r - 1.0) * p.get('EG', 1.11) / vt_at(temp_c) + p.get('XTI', 3.0) * math.log(r); b = r ** p.get('XTB', 0.0)
    return {**p, 'IS': p['IS'] * math.exp(a), 'BF': p['BF'] * b, 'BR': p['BR'] * b, 'ISE': p['ISE'] * math.exp(a / p['NE']) / b, 'ISC': p['ISC'] * math.exp(a / p['NC']) / b}

NO_TEMP_LAW = {'J': 'JFET', 'M': 'MOSFET', 'OPTO': 'opto cell', 'OTA': 'OTA'}      # kinds whose card holds at 27 C only. Not here: tubes (the cathode sets their temperature), op-amps, VCAs, cores (no kT/q in their laws)

BJT_KEYS = ('IS', 'BF', 'BR', 'NF', 'NR', 'VAF', 'VAR', 'IKF', 'IKR', 'ISE', 'NE', 'ISC', 'NC', 'NKF', 'RB', 'RC', 'RE', 'VBBE', 'NBBE', 'IBBE', 'EG', 'XTI', 'XTB')     # VBBE/NBBE/IBBE: base-emitter breakdown, names and form of VBIC; VBBE 0 = none; EG/XTI/XTB: bjt_at
DIODE_KEYS = ('IS', 'N', 'RS', 'BV', 'IBV', 'NBV', 'EG', 'XTI', 'TNOM')   # NBV: breakdown emission (ngspice); absent = N; EG/XTI/TNOM: I_S(T)
JFET_KEYS = ('VTO', 'BETA', 'LAMBDA', 'IS', 'N', 'RD', 'RS')
MOSFET_KEYS = ('KP', 'VTO', 'LAMBDA', 'IS_BD', 'N_BD', 'IS', 'W', 'L', 'LD', 'RD', 'RS', 'GAMMA', 'PHI', 'CGSO', 'CGDO', 'CGBO', 'LEVEL')      # as SPICE level 1; IS_BD, N_BD: body diode of the kit, default IS and 1
TRIODE_KEYS = ('MU', 'EX', 'KG1', 'KP', 'KVB', 'ISG', 'NG', 'GG', 'XI', 'CG')     # GG/XI/CG: grid current Ig = GG (ln(1+exp(CG Vgk))/CG)^XI (Dempwolf & Zoelzer, DAFx-11 eq. 11 without Ig0)
OPAMP_KEYS = ('A0', 'GBW', 'VHR', 'SR')
AW_SPAN, AW_OVER = 3.0, 0.5            # op-amp pole-node clamp: start and maximum overrun, in VHALF units
OPTO_KEYS = ('IS_LED', 'N_LED', 'R_LED', 'I_REF', 'R_DARK', 'R_ON', 'GAMMA', 'TAU_A', 'TAU_R', 'R_MIN', 'TAU_A2', 'TAU_R2', 'W2')
VCA_KEYS = ('EC_MV', 'R_IN', 'I_MAX')
OTA_KEYS = ('VT_OTA', 'IS_ABC', 'N_ABC')
PENTODE_KEYS = ('MU', 'EX', 'KG1', 'KG2', 'KP', 'KVB', 'ISG', 'NG', 'GG', 'XI', 'CG')     # GG/XI/CG as TRIODE; GG > 0 replaces ISG
def n_ports(dv):
    """ports of a device: a MOSFET has a third one, bulk to source, only with a body effect."""
    return 3 if dv['kind'] == 'PENTODE' or (dv['kind'] == 'M' and dv['p'].get('GAMMA', 0.0) > 0.0) else 2 if dv['kind'] in ('Q', 'J', 'M', 'V', 'OPTO', 'VCA', 'OTA') else 1
BE_REV_MAX = 5.0          # V: lowest usual datasheet V(BR)EBO; a card without VBBE is wrong beyond it
BJT_DEF = dict(IS=1e-16, BF=100, BR=1, NF=1, NR=1, VAF=0, VAR=0, IKF=0, IKR=0, ISE=0, NE=1.5, ISC=0, NC=2, NKF=0.5, RB=0, RC=0, RE=0, VBBE=0, NBBE=1, IBBE=1e-6)
DIODE_DEF = dict(IS=1e-14, N=1, RS=0, BV=0, IBV=1e-3, EG=1.11, XTI=3.0, TNOM=27.0)
JFET_DEF = dict(VTO=-2.0, BETA=1e-4, LAMBDA=0.0, IS=1e-14, N=1.0, RD=0.0, RS=0.0)
MOSFET_DEF = dict(KP=2e-5, VTO=0.0, LAMBDA=0.0, IS=1e-14, N_BD=1.0, W=1e-4, L=1e-4, LD=0.0, RD=0.0, RS=0.0, GAMMA=0.0, PHI=0.6, CGSO=0.0, CGDO=0.0, CGBO=0.0, LEVEL=1)      # the defaults of ngspice
TRIODE_DEF = dict(MU=100.0, EX=1.4, KG1=1060.0, KP=600.0, KVB=300.0, ISG=0.0, NG=1.5, GG=0.0, XI=1.5, CG=10.0)
OPAMP_DEF = dict(A0=1e5, GBW=1e7, VHR=1.5, SR=1e7)   # SR in V/s (default 10 V/us, generic; datasheet value in the .MODEL OPAMP card)
OPTO_DEF = dict(IS_LED=1e-12, N_LED=2.0, R_LED=100.0, I_REF=0.01, R_DARK=1e6, R_ON=200.0, GAMMA=1.0, TAU_A=0.005, TAU_R=0.050, R_MIN=0.0, U_CELL=0.0, TAU_A2=0.0, TAU_R2=0.0, W2=0.0, U_CELL2=0.0)
VCA_DEF = dict(EC_MV=6.1e-3, R_IN=1.0, I_MAX=2e-3)
OTA_DEF = dict(VT_OTA=VT, IS_ABC=1e-12, N_ABC=2.0)
PENTODE_DEF = dict(MU=9.6, EX=1.5, KG1=1770.33, KG2=11073.8, KP=36.3127, KVB=30.0, ISG=0.0, NG=1.5, GG=0.0, XI=1.5, CG=10.0)


RESID_FLOOR = 1e-8      # V: Newton residual floor, same as the C++ runtime (TS500 cond(Aw) 3e12: rounding floor of the residual is 1e-9..6e-9; ngspice VNTOL is 1e-6)
_SPICE_SCALE = {'f': 1e-15, 'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'm': 1e-3, 'k': 1e3, 'meg': 1e6, 'g': 1e9, 't': 1e12}

def _spice_num(v):
    import re as _re
    m = _re.fullmatch(r'([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)(meg|[fpnumkgt])?(?:hz|ohm|sec|v|a|f|h|s)?', v, _re.I)
    if not m: return None
    return float(m.group(1)) * (_SPICE_SCALE[m.group(2).lower()] if m.group(2) else 1.0)

def parse_models(path):
    """-> {NAME: (kind, {PARAM: value})} from .MODEL cards (+ continuation lines, * comments)."""
    import re as _re
    text, cards = [], {}
    with open(path, encoding='utf8', errors='replace') as _f:
        for l in _f:
            l = l.split(';')[0].rstrip()
            if not l.strip() or l.lstrip().startswith('*'): continue
            if l.lstrip().startswith('+') and text: text[-1] += ' ' + l.lstrip()[1:]
            else: text.append(l)
    for l in text:
        f = l.replace('(', ' ').replace(')', ' ').split()
        if len(f) >= 3 and f[0].lower() == '.model':
            p = {}
            for k, v in _re.findall(r'(\w+)\s*=\s*([^\s=]+)', ' '.join(f[3:])):
                x = _spice_num(v)
                if x is None:
                    raise SystemExit(f'FAIL {path}: model {f[1]} param {k}={v} is not a SPICE number')
                p[k.upper()] = x
                if f[2].lower() == 'opamp' and k.upper() in ('A0', 'GBW', 'SR') and not 0.0 < x < math.inf:      # tau = A0 / (2 pi GBW), slew = SR tau
                    raise SystemExit(f'FAIL {path}: model {f[1]} OPAMP {k.upper()}={x:g} must be above 0')
            cards[f[1].upper()] = (f[2].lower(), p)
    return cards


def matched_card(name, kind, p):
    if kind in ('npn', 'pnp'): keys = BJT_KEYS
    elif kind in ('njf', 'pjf'): keys = JFET_KEYS
    elif kind in ('nmos', 'pmos'): keys = MOSFET_KEYS
    elif kind == 'triode': keys = TRIODE_KEYS
    elif kind == 'opamp': keys = OPAMP_KEYS
    elif kind == 'opto': keys = OPTO_KEYS
    elif kind == 'vca': keys = VCA_KEYS
    elif kind == 'ota': keys = OTA_KEYS
    elif kind == 'pentode': keys = PENTODE_KEYS
    else: keys = DIODE_KEYS
    kept = {k: p[k] for k in keys if k in p}
    return f'.MODEL {name} {kind} (' + ' '.join(f'{k}={v:g}' for k, v in kept.items()) + ')', sorted(set(p) - set(kept))


def grid_current(vg, gg, xi, cg):
    """-> (Ig, dIg/dVg) of the GG/XI/CG grid law; smooth through 0 V, ~GG Vg^XI above, exponential below."""
    a = cg * vg
    if a > 40.0: s, sig = vg, 1.0
    elif a <= -14.0: return 0.0, 0.0        # < 1 pA; same cut as gmk_dk_runtime.h
    else: ea = math.exp(a); s, sig = math.log1p(ea) / cg, ea / (1.0 + ea)
    ig = gg * s ** xi
    return ig, xi * ig / s * sig


CHAN_KEYS = ('BS', 'BR', 'HC', 'AREA', 'LPATH', 'LGAP', 'TURNS', 'KMIN')
CHAN_MEM = ('L0', 'I0', 'XT', 'HT', 'XP', 'HP', 'BP', 'DIR')      # DC flux and current | last turn: field, offset | last sample: field, offset, B, direction
MU0 = 4e-7 * math.pi


def chan_card(p):
    """core constants (tesla, A/m, m2, m, m, turns, -, H) -> device numbers with a blank memory. Same model as kind 12 in gmk_dk_runtime.h, equations there. LS = saturation flux linkage."""
    return {**{k: float(p[k]) for k in (*CHAN_KEYS, 'LM')}, 'LS': p['BS'] * p['AREA'] * p['TURNS'], **dict.fromkeys(CHAN_MEM, 0.0)}


def _chan_anhyst(B, bs, a):
    b = abs(B); q = bs + MU0 * a - b; r = math.sqrt(q * q + 4 * MU0 * a * b)
    return math.copysign(2 * a * b / (q + r) if q >= 0 else (r - q) / (2 * MU0), B)


def chan_eval(p, lam):
    """-> (i, di/dlam, (x, h, B, x_turn, h_turn, dir)) at flux linkage lam; changes nothing."""
    bs, hc, k, n = p['BS'], p['HC'], p['KMIN'], p['TURNS']; a = hc * (bs / p['BR'] - 1); na = n * p['AREA']; B = lam / na; lg = p['LGAP'] / MU0
    dr, xt, ht = (1.0 if B >= p['BP'] else -1.0), p['XT'], p['HT']
    if not abs(B) < 1e60: g = (p['LPATH'] / MU0 + lg) / (n * na); return g * lam, g, None
    if p['DIR'] and (B == p['BP'] or dr == p['DIR']): dr = p['DIR']
    elif p['DIR']: xt, ht = p['XP'], p['HP']
    mt = xt / (abs(xt) + a); span = dr * hc - ht

    def at(x):
        r = 1 / (abs(x) + a); m = x * r; dm = a * r * r
        u = dr * (a * (x - xt) * r / (abs(xt) + a) if x * xt >= 0 else m - mt); t = 1 / (1 + k * max(u, 0.0))
        h = dr * hc - span * t * t; return bs * m + MU0 * (x + h) - B, h, dm, 2 * k * t ** 3 * span * dr * dm
    lo, hi = _chan_anhyst(B - MU0 * hc, bs, a), _chan_anhyst(B + MU0 * hc, bs, a); x = max(lo, min(hi, _chan_anhyst(B - MU0 * p['HP'], bs, a)))
    pad = 1e-12 * (abs(lo) + abs(hi) + a); lo -= pad; hi += pad
    for _ in range(40):
        e, _h, dm, dh = at(x)
        if e < 0: lo = x
        else: hi = x
        xn = x - e / (bs * dm + MU0 * (1 + dh)); done = abs(xn - x) <= 1e-9 * (abs(x) + 1e-9 * a)
        x = xn if done or lo < xn < hi else 0.5 * (lo + hi)
        if done: break
    _, h, dm, dh = at(x)
    return ((x + h) * p['LPATH'] + lg * B) / n, (p['LPATH'] * (1 + dh) / (bs * dm + MU0 * (1 + dh)) + lg) / (n * na), (x, h, B, xt, ht, dr)


def chan_commit(p, lam):
    """the core's memory after a solved sample."""
    s = chan_eval(p, lam)[2]; a = p['HC'] * (p['BS'] / p['BR'] - 1)
    if s and abs(s[0] / (abs(s[0]) + a) - p['XP'] / (abs(p['XP']) + a)) > 1e-12: p['XP'], p['HP'], p['BP'], p['XT'], p['HT'], p['DIR'] = s


def chan_bias(p, idc):
    """memory at the operating point: magnetised once, from nothing, by the DC magnetising current."""
    p.update(dict.fromkeys(CHAN_MEM, 0.0))
    if idc == 0.0 or not math.isfinite(idc): return
    a = p['HC'] * (p['BS'] / p['BR'] - 1); lo, hi = 0.0, abs(idc) * p['TURNS'] / p['LPATH']
    for _ in range(200):
        x = 0.5 * (lo + hi); m = x / (x + a); H = x + p['HC'] * (1 - 1 / (1 + p['KMIN'] * m) ** 2); B = p['BS'] * m + MU0 * H
        if (H * p['LPATH'] + p['LGAP'] / MU0 * B) / p['TURNS'] < abs(idc): lo = x
        else: hi = x
    p['L0'] = math.copysign(B * p['TURNS'] * p['AREA'], idc); chan_commit(p, p['L0']); p['I0'] = chan_eval(p, p['L0'])[0]


def tube_grid(p, vg, no_reverse=False, vt_therm=None):
    """-> (Ig, dIg/dVg) of a triode/pentode card: GG/XI/CG when GG > 0, else the ISG/NG junction, else none (GMIN is added by the caller).
    no_reverse: leave out the reverse saturation current of the ISG junction (Vgk < 0); only NLModel.grid_bias asks for it."""
    if p.get('GG', 0.0) > 0.0: return grid_current(vg, p['GG'], p['XI'], p['CG'])
    if not p['ISG'] > 0.0 or (no_reverse and vg < 0.0): return 0.0, 0.0
    vt = p['NG'] * (VT if vt_therm is None else vt_therm); eg = math.exp(min(vg / vt, 200.0))
    return p['ISG'] * (eg - 1.0), p['ISG'] * eg / vt


def pnjlim(vnew, vold, vt, vcrit):
    if vnew > vcrit and abs(vnew - vold) > 2 * vt:
        if vold > 0:
            arg = 1 + (vnew - vold) / vt
            return vold + vt * math.log(arg) if arg > 0 else vcrit
        return min(vcrit, vt * math.log(vnew / vt))
    return vnew


class Devices:
    """Junction voltages v (2 per BJT: vbe, vbc; 1 per diode) -> device currents i (2 per BJT: Ic, Ib; 1 per diode), Jacobian."""

    def __init__(self, devs, gmin=1e-12, gshift=0.0, vt=None, temp_c=None):
        self.d = devs; self.gmin = gmin; self.gshift = gshift
        if temp_c is not None:
            self.temp_c = float(temp_c)
            self.vt = vt_at(self.temp_c) if vt is None else float(vt)
        else:
            self.vt = VT if vt is None else float(vt)
            self.temp_c = self.vt / (1.38064852e-23 / 1.6021766208e-19) - 273.15
        self.hot = {id(dv): q for dv in devs if dv['kind'] == 'Q' for q in [bjt_at(dv['p'], self.temp_c)] if q is not dv['p']}      # transistors away from 27 C
        self.no_reverse = frozenset()     # ports k of tubes, see tube_grid

    def shift(self, nv):
        """0.16.26: S of the exact split i(v) = S v + i'(v): `gshift` siemens across every junction (diode; BE and BC, GS and GD) sits in the linear matrix, not here."""
        S = np.zeros((nv, nv)); g = self.gshift
        for dv in self.d:
            k = dv['k']
            if dv['kind'] == 'D': S[k, k] = g
            elif dv['kind'] == 'M':
                for q in range(k, k + n_ports(dv)): S[q, q] = g
            elif dv['kind'] in ('Q', 'J'): S[k, k + 1] = -g; S[k + 1, k] = S[k + 1, k + 1] = g
        return S

    def eval(self, v):
        i, J = self._eval(v)
        if self.gshift:
            S = self.shift(len(v)); i = i - S @ v; J = J - S
        return i, J

    def _eval(self, v):
        nv = len(v); i = np.zeros(nv); J = np.zeros((nv, nv)); g = self.gmin
        for dv in self.d:
            k, p = dv['k'], dv['p']
            if dv['kind'] == 'CORE' and 'BS' in p:        # Chan core, beyond linear Lm
                ik, gk, _ = chan_eval(p, p['L0'] + v[k]); i[k] = ik - p['I0'] - v[k] / p['LM']; J[k, k] = gk - 1 / p['LM']
                continue
            if dv['kind'] == 'CORE':                      # excess magnetising current beyond linear Lm + optional HYST
                ls, L, l0 = p['LS'], p['LM'], p['L0']; a = (v[k] + l0) / ls
                a0 = max(-50.0, min(50.0, l0 / ls)); c0 = math.cosh(a0); s0 = math.sinh(a0); ac = max(-50.0, min(50.0, a)); sh = math.sinh(ac) + (a - ac) * math.cosh(ac); ch = math.cosh(ac)
                ik = ls / L * (sh - s0) - c0 * v[k] / L; gk = (ch - c0) / L
                hyst = p.get('HYST', 0.0)
                if hyst > 0.0:
                    lh = p.get('L_HIST', 0.0); th = math.tanh((v[k] - lh) / ls)
                    ik += hyst * th; gk += hyst * (1.0 - th * th) / ls
                i[k], J[k, k] = ik, gk
                continue
            if dv['kind'] == 'D':
                is_eff, _ = diode_is_at(p['IS'], p['N'], self.temp_c, p.get('EG', 1.11), p.get('XTI', 3.0), p.get('TNOM', 27.0))
                vt = p['N'] * self.vt; e = math.exp(min(v[k] / vt, 200.0))
                ik = is_eff * (math.expm1(v[k] / vt) if v[k] / vt < 200.0 else e - 1.0) + g * v[k]; gk = is_eff * e / vt + g
                bv = p.get('BV', 0.0)
                if bv > 0.0 and v[k] < 0.0:
                    ibv = p.get('IBV', 1e-3); vb = (p.get('NBV') or p['N']) * self.vt
                    er = math.exp(min(-(v[k] + bv) / vb, 200.0))
                    er0 = math.exp(max(-bv / vb, -200.0))
                    ik -= ibv * (er0 * math.expm1(-v[k] / vb) if -(v[k] + bv) / vb < 200.0 and -bv / vb > -200.0 else er - er0); gk += ibv * er / vb
                i[k], J[k, k] = ik, gk
                continue
            if dv['kind'] == 'J':
                vgs, vgd = v[k], v[k + 1]
                vt = p['N'] * self.vt
                egs = math.exp(min(vgs / vt, 200.0)); egd = math.exp(min(vgd / vt, 200.0))
                iggs = p['IS'] * (egs - 1.0) + g * vgs; ggs = p['IS'] * egs / vt + g
                iggd = p['IS'] * (egd - 1.0) + g * vgd; ggd = p['IS'] * egd / vt + g
                vds = vgs - vgd; vto, beta, lam = p['VTO'], p['BETA'], p['LAMBDA']
                if vds >= 0.0:
                    vgst = vgs - vto
                    if vgst <= 0.0: cd, dcd_gs, dcd_gd = 0.0, 0.0, 0.0
                    else:
                        lmod = 1.0 + lam * vds
                        if vgst <= vds:
                            cd = beta * vgst * vgst * lmod
                            dcd_gs = 2.0 * beta * vgst * lmod + beta * vgst * vgst * lam
                            dcd_gd = -beta * vgst * vgst * lam
                        else:
                            cd = beta * vds * (2.0 * vgst - vds) * lmod
                            dcd_gs = beta * (2.0 * vgst * lmod + vds * (2.0 * vgst - vds) * lam)
                            dcd_gd = -beta * ((2.0 * vgst - 2.0 * vds) * lmod + vds * (2.0 * vgst - vds) * lam)
                else:
                    vgdt = vgd - vto
                    if vgdt <= 0.0: cd, dcd_gs, dcd_gd = 0.0, 0.0, 0.0
                    else:
                        lmod = 1.0 - lam * vds; va = -vds
                        if vgdt <= va:
                            cd = -beta * vgdt * vgdt * lmod
                            dcd_gs = beta * vgdt * vgdt * lam
                            dcd_gd = -2.0 * beta * vgdt * lmod - beta * vgdt * vgdt * lam
                        else:
                            cd = -beta * va * (2.0 * vgdt - va) * lmod
                            dcd_gs = beta * ((2.0 * vgdt - 2.0 * va) * lmod + va * (2.0 * vgdt - va) * lam)
                            dcd_gd = -beta * (2.0 * vgdt * lmod + va * (2.0 * vgdt - va) * lam)
                i[k], i[k + 1] = cd - iggd, iggs + iggd
                J[k, k], J[k, k + 1] = dcd_gs, dcd_gd - ggd
                J[k + 1, k], J[k + 1, k + 1] = ggs, ggd
                continue
            if dv['kind'] == 'M':
                # Shichman-Hodges Level 1 MOSFET matching 04_model_newton.h:596-646 (v0 = v_DS, v1 = v_GS)
                vds, vgs = v[k], v[k + 1]
                kp_, vto, lam = p['KP'], p['VTO'], p['LAMBDA']
                is_bd, n_bd = p.get('IS_BD', 0.0), (p.get('N_BD', 1.0) or 1.0)
                id_ch, gds_ch, gm_ch, arg, gam = 0.0, 0.0, 0.0, 0.0, p.get('GAMMA', 0.0)
                if gam > 0.0:                # body effect (v2 = v_BS), as ngspice mos1: the junction seen from the end that acts as source
                    vb, s0 = v[k + 2] - min(vds, 0.0), math.sqrt(p['PHI']); s = math.sqrt(p['PHI'] - vb) if vb <= 0.0 else max(0.0, s0 - vb / (2.0 * s0))
                    vto += gam * (s - s0); arg = (gam / (2.0 * s) if vb <= 0.0 else gam / (2.0 * s0)) if s > 0.0 else 0.0
                if vds >= 0.0:
                    vgst = vgs - vto
                    if vgst > 0.0:
                        lmod = 1.0 + lam * vds
                        if vgst <= vds:
                            id_ch = 0.5 * kp_ * vgst * vgst * lmod
                            gm_ch = kp_ * vgst * lmod
                            gds_ch = 0.5 * kp_ * vgst * vgst * lam
                        else:
                            id_ch = kp_ * (vgst - 0.5 * vds) * vds * lmod
                            gm_ch = kp_ * vds * lmod
                            gds_ch = kp_ * ((vgst - vds) * lmod + (vgst - 0.5 * vds) * vds * lam)
                else:
                    va = -vds
                    vgdt = (vgs - vds) - vto
                    if vgdt > 0.0:
                        lmod = 1.0 + lam * va
                        if vgdt <= va:
                            id_rev = 0.5 * kp_ * vgdt * vgdt * lmod
                            gm_rev = kp_ * vgdt * lmod
                            gds_rev = 0.5 * kp_ * vgdt * vgdt * lam
                        else:
                            id_rev = kp_ * (vgdt - 0.5 * va) * va * lmod
                            gm_rev = kp_ * va * lmod
                            gds_rev = kp_ * ((vgdt - va) * lmod + (vgdt - 0.5 * va) * va * lam)
                        id_ch = -id_rev
                        gm_ch = -gm_rev
                        gds_ch = gds_rev + gm_rev
                i_bd, g_bd = 0.0, 0.0
                if is_bd > 0.0:
                    vt_b = n_bd * self.vt
                    arg_b = -vds / vt_b
                    eb = math.exp(min(arg_b, 200.0))
                    i_bd = -is_bd * (math.expm1(arg_b) if arg_b < 200.0 else eb - 1.0)
                    g_bd = is_bd * eb / vt_b
                i[k], i[k + 1] = id_ch + i_bd + g * vds, g * vgs
                J[k, k], J[k, k + 1] = gds_ch + g_bd + g, gm_ch
                J[k + 1, k], J[k + 1, k + 1] = 0.0, g
                if gam > 0.0:
                    i[k + 2] = g * v[k + 2]; J[k, k + 2] = gm_ch * arg; J[k + 2, k + 2] = g
                    if vds < 0.0: J[k, k] -= gm_ch * arg
                continue
            if dv['kind'] == 'V':
                vpk, vgk = v[k], v[k + 1]
                mu_, ex_, kg1_, kp_, kvb_ = p['MU'], p['EX'], p['KG1'], p['KP'], p['KVB']
                if vpk <= 0.0:
                    i[k], J[k, k], J[k, k + 1] = g * vpk, g, 0.0
                else:
                    sv = math.sqrt(kvb_ + vpk * vpk)
                    a = kp_ * (1.0 / mu_ + vgk / sv)
                    if a > 50.0:
                        ea = math.exp(-a); l1p = a + math.log1p(ea); sig = 1.0 / (1.0 + ea)
                    elif a < -50.0:
                        ea = math.exp(a); l1p = ea; sig = ea / (1.0 + ea)
                    else:
                        ea = math.exp(a); l1p = math.log1p(ea); sig = ea / (1.0 + ea)
                    e1 = (vpk / kp_) * l1p
                    if e1 <= 1e-30:
                        i[k], J[k, k], J[k, k + 1] = g * vpk, g, 0.0
                    else:
                        de1_pk = l1p / kp_ - (vpk * vpk * vgk / (sv * sv * sv)) * sig
                        de1_gk = (vpk / sv) * sig
                        coef = (2.0 / kg1_) * (e1 ** ex_)
                        dcoef = (2.0 * ex_ / kg1_) * (e1 ** (ex_ - 1.0))
                        i[k] = coef + g * vpk
                        J[k, k] = dcoef * de1_pk + g
                        J[k, k + 1] = dcoef * de1_gk
                ig, dig = tube_grid(p, vgk, k in self.no_reverse)
                i[k + 1] = ig + g * vgk; J[k + 1, k + 1] = dig + g
                continue
            if dv['kind'] == 'OPTO':
                vctrl, vab = v[k], v[k + 1]
                vt = p['N_LED'] * self.vt; e = math.exp(min(vctrl / vt, 200.0))
                i[k] = p['IS_LED'] * (e - 1.0) + g * vctrl
                J[k, k] = p['IS_LED'] * e / vt + g
                w2 = p.get('W2', 0.0)
                if w2 > 0.0 and p.get('TAU_A2', 0.0) > 0.0 and p.get('TAU_R2', 0.0) > 0.0:
                    u_eff = (1.0 - w2) * p['U_CELL'] + w2 * p.get('U_CELL2', 0.0)
                else:
                    u_eff = p['U_CELL']
                xc = (max(u_eff, 0.0) / p['I_REF']) ** p['GAMMA']
                gldr = 1.0 / p['R_DARK'] + xc / (p['R_ON'] + p.get('R_MIN', 0.0) * xc)
                i[k + 1] = gldr * vab; J[k + 1, k + 1] = gldr
                continue
            if dv['kind'] == 'VCA':
                ec_mv, r_in, i_max = p['EC_MV'], p['R_IN'], p['I_MAX']
                alpha = math.log(10.0) / (20.0 * ec_mv)
                arg = max(-10.0, min(10.0, alpha * v[k + 1])); gain = math.exp(arg)
                iin = v[k] / r_in; iraw = -iin * gain
                i[k] = iin; J[k, k] = 1.0 / r_in
                if i_max > 0.0:
                    th = math.tanh(iraw / i_max); sech2 = 1.0 - th * th
                    i[k + 1] = i_max * th
                    J[k + 1, k] = -(gain / r_in) * sech2
                    J[k + 1, k + 1] = (-iin * gain * alpha) * sech2 if -10.0 < alpha * v[k + 1] < 10.0 else 0.0
                else:
                    i[k + 1] = iraw; J[k + 1, k] = -gain / r_in
                    J[k + 1, k + 1] = (-iin * gain * alpha) if -10.0 < alpha * v[k + 1] < 10.0 else 0.0
                continue
            if dv['kind'] == 'OTA':
                vt_o, is_a, n_a = p['VT_OTA'], p['IS_ABC'], p['N_ABC']
                vt_a = n_a * self.vt; ea = math.exp(min(v[k + 1] / vt_a, 200.0))
                i_abc = is_a * (ea - 1.0) + g * v[k + 1]; g_abc = is_a * ea / vt_a + g
                arg = max(-50.0, min(50.0, v[k] / (2.0 * vt_o))); th = math.tanh(arg); sech2 = 1.0 - th * th
                i[k] = -i_abc * th; i[k + 1] = i_abc
                J[k, k] = -i_abc * sech2 / (2.0 * vt_o); J[k, k + 1] = -g_abc * th
                J[k + 1, k + 1] = g_abc
                continue
            if dv['kind'] == 'PENTODE':
                vpk, vg2k, vg1k = v[k], v[k + 1], v[k + 2]
                mu_, ex_, kg1_, kg2_, kp_, kvb_ = p['MU'], p['EX'], p['KG1'], p['KG2'], p['KP'], p['KVB']
                if vpk <= 0.0 or vg2k <= 1e-6:
                    i[k] = g * vpk; J[k, k] = g
                else:
                    a = kp_ * (1.0 / mu_ + vg1k / vg2k)
                    if a > 50.0: ea = math.exp(-a); l1p = a + math.log1p(ea); sig = 1.0 / (1.0 + ea)
                    elif a < -50.0: ea = math.exp(a); l1p = ea; sig = ea / (1.0 + ea)
                    else: ea = math.exp(a); l1p = math.log1p(ea); sig = ea / (1.0 + ea)
                    e1 = (vg2k / kp_) * l1p
                    if e1 <= 1e-30:
                        i[k] = g * vpk; J[k, k] = g
                    else:
                        at = math.atan(vpk / kvb_); dat = (kvb_ / (kvb_ * kvb_ + vpk * vpk))
                        base = (e1 ** ex_) / kg1_; dbase = (ex_ * (e1 ** (ex_ - 1.0))) / kg1_
                        de1_g2 = l1p / kp_ - (vg1k / vg2k) * sig
                        de1_g1 = sig
                        i[k] = base * at + g * vpk
                        J[k, k] = base * dat + g
                        J[k, k + 1] = dbase * de1_g2 * at
                        J[k, k + 2] = dbase * de1_g1 * at
                if vg2k <= 0.0 or (vg2k / mu_ + vg1k) <= 1e-30:
                    i[k + 1] = g * vg2k; J[k + 1, k + 1] = g
                else:
                    u2 = vg2k / mu_ + vg1k
                    i[k + 1] = (u2 ** ex_) / kg2_ + g * vg2k
                    du2 = ex_ * (u2 ** (ex_ - 1.0)) / kg2_
                    J[k + 1, k + 1] = du2 / mu_ + g; J[k + 1, k + 2] = du2
                ig, dig = tube_grid(p, vg1k, k in self.no_reverse)
                i[k + 2] = ig + g * vg1k; J[k + 2, k + 2] = dig + g
                continue
            if dv['kind'] == 'OPAMP':                     # stage 1: current-limited gm stage into the pole (slew rate = VSL / tau)
                a0, vsl = p['A0'], p['VSL']
                th = math.tanh(max(-50.0, min(50.0, a0 * v[k] / vsl)))
                i[k] = -vsl * th
                J[k, k] = -a0 * (1.0 - th * th)
                # anti-windup: stage 2's input x = v[k+1] may not run past the output rails (a real op-amp recovers in ~1 us);
                # zero inside VMID +- AW_SPAN*VHALF, so nothing changes below clipping
                e = v[k + 1] - p['VMID']; lim = AW_SPAN * p['VHALF']
                if abs(e) > lim:
                    aw = vsl / (AW_OVER * p['VHALF'])      # full drive then stops AW_OVER*VHALF past the start
                    i[k] += aw * (e - math.copysign(lim, e))
                    J[k, k + 1] = aw
                continue
            if dv['kind'] == 'OPAMP_O':                   # stage 2: output swing limit after the pole, v_o = VMID + VHALF tanh((x - VMID) / VHALF)
                vmid, vhalf = p['VMID'], p['VHALF']
                th = math.tanh(max(-50.0, min(50.0, (v[k] - vmid) / vhalf)))
                i[k] = -(vmid + vhalf * th)
                J[k, k] = -(1.0 - th * th)
                continue
            vbe, vbc = v[k], v[k + 1]; p = self.hot.get(id(dv), p)
            ef = math.exp(min(vbe / (p['NF'] * self.vt), 200)); er = math.exp(min(vbc / (p['NR'] * self.vt), 200))
            cbe = p['IS'] * (ef - 1) + g * vbe; gbe = p['IS'] * ef / (p['NF'] * self.vt) + g
            cbc = p['IS'] * (er - 1) + g * vbc; gbc = p['IS'] * er / (p['NR'] * self.vt) + g
            if p['ISE']:
                en = math.exp(min(vbe / (p['NE'] * self.vt), 200)); cben = p['ISE'] * (en - 1); gben = p['ISE'] * en / (p['NE'] * self.vt)
            else: cben = gben = 0.0
            if p['ISC']:
                en = math.exp(min(vbc / (p['NC'] * self.vt), 200)); cbcn = p['ISC'] * (en - 1); gbcn = p['ISC'] * en / (p['NC'] * self.vt)
            else: cbcn = gbcn = 0.0
            ova = 1 / p['VAF'] if p['VAF'] else 0.0; ovb = 1 / p['VAR'] if p['VAR'] else 0.0
            den = 1 - ova * vbc - ovb * vbe
            if abs(den) < 1e-12: den = 1e-12 if den >= 0 else -1e-12
            q1 = 1 / den; dq1be = q1 * q1 * ovb; dq1bc = q1 * q1 * ova
            oik = 1 / p['IKF'] if p['IKF'] else 0.0; oikr = 1 / p['IKR'] if p['IKR'] else 0.0
            q2 = oik * cbe + oikr * cbc
            arg = max(1 + 4 * q2, 1e-30); sq = arg ** p['NKF']
            qb = q1 * (1 + sq) / 2
            dsq = p['NKF'] * 4 * arg ** (p['NKF'] - 1) if 1 + 4 * q2 > 0 else 0.0
            dqbbe = dq1be * (1 + sq) / 2 + q1 * dsq * oik * gbe / 2
            dqbbc = dq1bc * (1 + sq) / 2 + q1 * dsq * oikr * gbc / 2
            it = (cbe - cbc) / qb
            ic = it - cbc / p['BR'] - cbcn
            ib = cbe / p['BF'] + cben + cbc / p['BR'] + cbcn
            dic_be = gbe / qb - it / qb * dqbbe
            dic_bc = -gbc / qb - it / qb * dqbbc - gbc / p['BR'] - gbcn
            dib_be = gbe / p['BF'] + gben
            if p.get('VBBE', 0.0) > 0.0:                    # base-emitter breakdown: Ib -= IBBE exp(-(vbe + VBBE)/(NBBE Vt)); nothing above the cutoff exp(-45)
                vb = p['NBBE'] * self.vt; a = -(vbe + p['VBBE']) / vb
                if a > -45.0: eb = p['IBBE'] * math.exp(min(a, 200.0)); ib -= eb; dib_be += eb / vb
            dib_bc = gbc / p['BR'] + gbcn
            # polarity: v already multiplied by pol; currents returned in the device's own sign (pol applied by the incidence)
            i[k], i[k + 1] = ic, ib
            J[k, k], J[k, k + 1], J[k + 1, k], J[k + 1, k + 1] = dic_be, dic_bc, dib_be, dib_bc
        return i, J

    def limit(self, vnew, vold):
        out = vnew.copy()
        for dv in self.d:
            k, p = dv['k'], dv['p']
            if dv['kind'] == 'CORE': continue
            if dv['kind'] == 'D':
                is_eff, _ = diode_is_at(p['IS'], p['N'], self.temp_c, p.get('EG', 1.11), p.get('XTI', 3.0), p.get('TNOM', 27.0))
                vt = p['N'] * self.vt; is_ = max(is_eff, 1e-30)
                vn = pnjlim(vnew[k], vold[k], vt, vt * math.log(vt / (math.sqrt(2) * is_)))
                bv = p.get('BV', 0.0)
                if bv > 0.0 and vn < -bv:
                    ibv = max(p.get('IBV', 1e-3), 1e-30); vb = (p.get('NBV') or p['N']) * self.vt
                    vn = -bv - pnjlim(-(vn + bv), -(vold[k] + bv), vb, vb * math.log(vb / (math.sqrt(2) * ibv)))
                out[k] = vn
            elif dv['kind'] == 'J':
                vt = p['N'] * self.vt; vc = vt * math.log(vt / (math.sqrt(2) * max(p['IS'], 1e-30)))
                out[k] = pnjlim(vnew[k], vold[k], vt, vc); out[k + 1] = pnjlim(vnew[k + 1], vold[k + 1], vt, vc)
            elif dv['kind'] == 'M':
                is_bd = p.get('IS_BD', 0.0)
                if is_bd > 0.0:
                    vt_b = (p.get('N_BD', 1.0) or 1.0) * self.vt
                    vc_b = vt_b * math.log(vt_b / (math.sqrt(2) * max(is_bd, 1e-30)))
                    vbd_n = -vnew[k]
                    vbd_o = -vold[k]
                    vbd_l = pnjlim(vbd_n, vbd_o, vt_b, vc_b)
                    if vbd_l != vbd_n:
                        out[k] = -vbd_l
            elif dv['kind'] == 'V':
                if p['ISG'] > 0.0 and not p.get('GG', 0.0) > 0.0:
                    vt = p['NG'] * VT; out[k + 1] = pnjlim(vnew[k + 1], vold[k + 1], vt, vt * math.log(vt / (math.sqrt(2) * p['ISG'])))
            elif dv['kind'] == 'OPTO':
                vt = p['N_LED'] * self.vt; out[k] = pnjlim(vnew[k], vold[k], vt, vt * math.log(vt / (math.sqrt(2) * max(p['IS_LED'], 1e-30))))
            elif dv['kind'] == 'VCA': continue
            elif dv['kind'] == 'OTA':
                vt = p['N_ABC'] * self.vt; out[k + 1] = pnjlim(vnew[k + 1], vold[k + 1], vt, vt * math.log(vt / (math.sqrt(2) * max(p['IS_ABC'], 1e-30))))
            elif dv['kind'] == 'PENTODE':
                if p['ISG'] > 0.0 and not p.get('GG', 0.0) > 0.0:
                    vt = p['NG'] * VT; out[k + 2] = pnjlim(vnew[k + 2], vold[k + 2], vt, vt * math.log(vt / (math.sqrt(2) * p['ISG'])))
            elif dv['kind'] == 'OPAMP':
                vc = p['VMID'] / p['A0']; vw = 2.0 * p['VHALF'] / p['A0']      # Newton guard: jump across the rail-clamp transition of stage 2 (VMID/VHALF are stage 2's)
                if (vold[k] - vc) * (vnew[k] - vc) < 0.0 and abs(vnew[k] - vold[k]) > 5.0 * vw:
                    out[k] = vc
            elif dv['kind'] == 'OPAMP_O':                 # G4: a saturated tanh has no slope to come back on, so a step may not cross from rail to rail (it stops at the middle)
                a, b, vh = vold[k] - p['VMID'], vnew[k] - p['VMID'], p['VHALF']      # nor grow |x - VMID| more than twofold beyond VHALF; two fast op-amps in series cycled for ever
                if a * b < 0.0 and abs(b - a) > vh: out[k] = p['VMID']
                elif abs(b) > max(vh, 2.0 * abs(a)): out[k] = p['VMID'] + math.copysign(max(vh, 2.0 * abs(a)), b)
            else:
                p = self.hot.get(id(dv), p)
                for j, n in ((k, p['NF']), (k + 1, p['NR'])):
                    vt = n * self.vt; out[j] = pnjlim(vnew[j], vold[j], vt, vt * math.log(vt / (math.sqrt(2) * max(p['IS'], 1e-30))))
                bv = p.get('VBBE', 0.0)
                if bv > 0.0 and out[k] < -bv:
                    vb = p['NBBE'] * self.vt; out[k] = -bv - pnjlim(-(out[k] + bv), -(vold[k] + bv), vb, vb * math.log(vb / (math.sqrt(2) * p['IBBE'])))
        return out


KPORT_MAX, GSHIFT = 1e9, 1e-6        # ohm, S: see NLModel.__init__
PORTS = dict(Q=('Vbe', 'Vbc'), D=('Vak',), J=('Vgs', 'Vgd'), M=('Vds', 'Vgs', 'Vbs'), V=('Vpk', 'Vgk'), PENTODE=('Vpk', 'Vg2k', 'Vgk'), CORE=('flux (V.s)',), OPAMP=('v(+)-v(-)',), OPAMP_O=('output stage input',),
             VCA=('Vin', 'Vec'), OTA=('v(+)-v(-)', 'Vabc'), OPTO=('Vled', 'Vcell'))
_JUNC = ('a junction switched hard within one sample: check the level, the series resistance in its .MODEL (RS, RB) and what limits its current')
_TUBE = ('the grid driven hard positive or the plate pulled near 0 V: check the level, the grid stopper and GG XI CG of its .MODEL')
STUCK = dict(Q=('transistor', _JUNC), D=('diode', _JUNC), J=('JFET', _JUNC), M=('MOSFET', _JUNC), V=('triode', _TUBE), PENTODE=('pentode', _TUBE),
             OPAMP=('op-amp', 'driven far past its rails while its loop gain within one sample is high ({g:.0f}x at {fs:g} kHz), so Newton jumps from rail to rail: raise the rate (--ppc, --os) or lower the level; '
                              'do not lower the A0 or GBW of its .MODEL card'),
             CORE=('transformer core', 'flux far above <REF>_SAT: check the level, the lowest frequency and the value of <REF>_SAT (or <REF>_BS, _AREA, _TURNS)'),
             VCA=('VCA', 'control voltage far outside the range of the card'), OTA=('OTA', 'control current far outside the range of the card'), OPTO=('opto cell', 'LED current far above I_REF of the card'))

def resid_dd(A, X, B):
    """B - A X with the sum carried in double-double (Dekker split, no FMA in numpy): plain rounding of a residual is as large as the residual itself."""
    def split(a): c = 134217729.0 * a; h = c - (c - a); return h, a - h
    hi, lo = B.copy(), np.zeros_like(B)
    for j in range(A.shape[1]):
        r = np.nonzero(A[:, j])[0]
        if not len(r): continue
        a, x = -A[r, j][:, None], X[j][None, :]; p = a * x; (ah, al), (xh, xl) = split(a), split(x)
        e = ((ah * xh - p) + ah * xl + al * xh) + al * xl
        h = hi[r]; t = h + p; z = t - h; lo[r] += ((h - (t - z)) + (p - z)) + e; hi[r] = t
    return hi + lo

class NLModel:
    """x = Ainv (b_u u + b_dc + U s_{n-1}) - Ainv Ni i(v),  v = Nv x,  s_n = 2K Q x_n - s_{n-1}."""

    def __init__(self, m, Nv, Ni, devs, fs, temp_c=27.0):
        self.temp_c = float(temp_c); self.vt = vt_at(temp_c)
        self.m, self.Nv, self.Ni, self.dev = m, Nv, Ni, Devices(devs, gshift=m.get('gshift', 0.0), vt=self.vt, temp_c=self.temp_c)
        if 'gshift' not in m:
            # 0.16.26: a node that touches transistors/diodes only (direct coupling, LED bias, current-source load) is held by GMIN alone: port resistances of 1e11 ohm,
            # and Newton cannot get below its own rounding noise (C++: dcok=0). Move GSHIFT from the devices into the matrix: same equations, well conditioned.
            m['gshift'] = 0.0
            if Nv.shape[0]:
                self.set_fs(0)
                if np.max(np.abs(self.Kmat)) > KPORT_MAX:
                    m['gshift'] = self.dev.gshift = GSHIFT; m['G'] = m['G'] + Ni @ self.dev.shift(Nv.shape[0]) @ Nv
        self.stats = dict(max_iter=0, fail=0, samples=0, iters=0); self.stuck = ''     # stuck: text of name_stuck() for the first solve that failed
        self.grid_pos = {}; self.be_rev = {}
        self.set_fs(fs)

    def set_fs(self, fs):
        m = self.m; self.fs = fs; K = 2 * fs if fs else 0.0; self.K = K
        Aw = m['G'] + K * m['Cd']; self.cond = eq_cond(Aw)
        try:
            dr = np.max(np.abs(Aw), axis=1); dr = np.where(dr > 0, 1.0 / dr, 1.0)
            As = Aw * dr[:, None]
            dc_ = np.max(np.abs(As), axis=0); dc_ = np.where(dc_ > 0, 1.0 / dc_, 1.0)
            B = np.column_stack([m['bu'], m['bdc'], m['U'], self.Ni])
            S = np.linalg.solve(As * dc_[None, :], B * dr[:, None]) * dc_[:, None]
            S = S + np.linalg.solve(As * dc_[None, :], resid_dd(Aw, S, B) * dr[:, None]) * dc_[:, None]      # one refinement step, same as factorSolve() of the C++ runtime
        except np.linalg.LinAlgError:
            raise SystemExit('FAIL singular circuit: two sources drive one node or a part loop has no reference to ground')
        ns = m['U'].shape[1]
        self.Xu, self.Xdc, self.XU, self.XN = S[:, 0], S[:, 1], S[:, 2:2 + ns], S[:, 2 + ns:]
        self.Kmat = self.Nv @ self.XN
        self.P = [self.Nv @ X for X in (self.Xu, self.Xdc)] + [self.Nv @ self.XU]

    def newton(self, p, v0, maxit=100, tol=1e-10, damped=False):
        """damped: halve the step until max|r| does not grow (same rule as the C++ runtime's rescue pass; used by dc() only after a plain failure)."""
        v = v0.copy(); nv = len(v)
        if nv == 0: return v, 0, True
        for it in range(1, maxit + 1):
            i, Ji = self.dev.eval(v)
            r = p - self.Kmat @ i - v
            J = -self.Kmat @ Ji - np.eye(nv)
            try: dv = np.linalg.solve(J, -r)
            except np.linalg.LinAlgError: return v, it, False
            vn = self.dev.limit(v + dv, v)
            if damped:
                rmax = np.max(np.abs(r)); lam = 1.0
                while lam > 1e-4:
                    ib, _j = self.dev.eval(vn)
                    if np.max(np.abs(p - self.Kmat @ ib - vn)) < rmax: break
                    lam *= 0.5; vn = self.dev.limit(v + lam * dv, v)
            rt = max(RESID_FLOOR, 1e-14 * float(np.max(np.abs(self.Kmat) @ np.abs(i) + np.abs(p) + np.abs(v))))
            if np.max(np.abs(vn - v)) < max(tol, rt) and np.max(np.abs(r)) < rt: return vn, it, True
            v = vn
        if not damped and maxit < 1000: return self.newton(p, v0, maxit=maxit, tol=tol, damped=True)
        return v, maxit, False

    def dc(self, steps=20):
        """operating point: capacitors open, inductors short; rails ramped (source stepping)."""
        fs = self.fs; self.set_fs(0)
        v = np.zeros(self.Nv.shape[0]); ok = True
        for dv in self.dev.d:                             # a second dc()/run() must start from the same device state
            if dv['kind'] == 'CORE' and 'BS' in dv['p']: chan_bias(dv['p'], 0.0)
            elif dv['kind'] == 'CORE': dv['p']['L0'] = 0.0; dv['p']['L_HIST'] = 0.0
            if dv['kind'] == 'OPTO': dv['p']['U_CELL'] = 0.0; dv['p']['U_CELL2'] = 0.0
        for ns_ in (steps, 10 * steps):                   # 0.16.26: the ramp is only a path: a bias network that switches on at 20 % of the rails may stall there; full rails decide
            v = np.zeros(self.Nv.shape[0])
            for a in np.linspace(1 / ns_, 1, ns_):
                p = a * self.P[1]
                vprev = v
                v, it, ok = self.newton(p, v, maxit=200)
                if not ok: v, it, ok = self.newton(p, vprev, maxit=200, damped=True)   # rescue (op-amp stage 2 saturates: plain steps stall)
            if ok: break
        i, _ = self.dev.eval(v)
        optos = [dv for dv in self.dev.d if dv['kind'] == 'OPTO']
        settled = not optos
        for _ in range(100):                              # re-solve until the cell state matches the LED current
            if settled: break
            dm = 0.0
            for dv in optos:
                ic = max(float(i[dv['k']]), 0.0); dm = max(dm, abs(ic - dv['p']['U_CELL'])); dv['p']['U_CELL'] = ic
                if dv['p'].get('W2', 0.0) > 0.0 and dv['p'].get('TAU_A2', 0.0) > 0.0 and dv['p'].get('TAU_R2', 0.0) > 0.0:
                    dm = max(dm, abs(ic - dv['p'].get('U_CELL2', 0.0))); dv['p']['U_CELL2'] = ic
            if dm < 1e-12: settled = True; break
            v, it, conv = self.newton(self.P[1], v, maxit=200); ok &= conv
            i, _ = self.dev.eval(v)
        ok &= settled
        if not ok and not self.stuck: self.stuck = f'{self.name_stuck(self.P[1], np.zeros(len(v)))} [DC operating point]'
        x = self.Xdc - self.XN @ i
        for dv in self.dev.d:                             # DC magnetisation of the core (e.g. class-A current in a gapped output)
            if dv['kind'] != 'CORE': continue
            im = sum(r * x[q] for q, r in zip(dv['wpos'], dv['wratio']))
            if 'BS' in dv['p']: chan_bias(dv['p'], float(im))
            else: dv['p']['L0'] = dv['p']['LM'] * im
        self.set_fs(fs)
        self.x_dc, self.v_dc, self.dc_ok = x, v, ok
        return x, ok

    def name_stuck(self, p, v0):
        """-> one line: the part whose port still moves most when plain Newton runs from v0 (the last solved ports) to the port sources p, with its terminals, its voltages at v0 and the usual cause.
        No part is named when Newton does solve that sample here (os-pick asks about samples its C++ core lost): then the core is what failed."""
        if self.fs and self.newton(p, np.array(v0, float))[2]: return 'none: Python solves this sample, the C++ core does not. That is a limit of the core, not a fault of the circuit: raise the rate or lower the level'
        v = np.array(v0, float); mv = np.zeros(len(v)); K = self.Kmat
        for it in range(40):
            i, J = self.dev.eval(v)
            try: vn = self.dev.limit(v + np.linalg.solve(K @ J + np.eye(len(v)), p - K @ i - v), v)
            except np.linalg.LinAlgError: break
            if not np.isfinite(vn).all(): break
            mv = np.maximum(mv, np.abs(vn - v)) if it > 25 else np.abs(vn - v); v = vn
        top = {}                                          # ref -> its largest step
        for dv in self.dev.d:
            for q in range(dv['k'], dv['k'] + n_ports(dv)): top[dv['ref']] = max(top.get(dv['ref'], 0.0), float(mv[q]))
        order = sorted(top, key=lambda r: -top[r])
        if not order: return 'no nonlinear part'
        ds = [dv for dv in self.dev.d if dv['ref'] == order[0]]; near = [r for r in order[1:4] if top[r] > 0.1 * top[order[0]]]
        volts = ', '.join(f'{nm} {v0[dv["k"] + j] * dv["pol"]:.4g}' for dv in ds for j, nm in enumerate(PORTS[dv['kind']][:n_ports(dv)]))
        kind, why = STUCK[ds[0]['kind']]
        if not self.fs: why = 'no operating point found: check the rails, the bias and the DC feedback path of this part'
        if kind == 'op-amp':
            k, d_ = ds[0]['k'], ds[0]['p']; volts += f', swing {d_["VMID"] - d_["VHALF"]:+.4g} .. {d_["VMID"] + d_["VHALF"]:+.4g}'
            why = why.format(g=d_['A0'] * abs(K[k + 1, k]), fs=self.fs / 1000)
        return (f'{order[0]} ({kind}; ' + ' '.join(f'{a}={b}' for a, b in ds[0]['n'].items()) + f') at the last solved point: {volts} V' + (f'; moving with it: {", ".join(near)}' if near else '')
                + f'. Usual cause: {why}')

    def source_step(self, p, v0, v_bad):
        """0.16.17 rescue, same as gmk_dk_runtime.h sourceStep(): walk the port sources from the previous sample (v0 solves p0 exactly) to p in 4, then 32 steps."""
        p0 = v0 + self.Kmat @ self.dev.eval(v0)[0]; tot = 0
        for n in (4, 32):
            v, ok = v0, True
            for k in range(1, n + 1):
                v, it, ok = self.newton(p0 + k / n * (p - p0), v, maxit=60); tot += it
                if not ok: break
            if ok: return v, tot, True
        return v_bad, tot, False

    def drive_warn(self, seen=None):
        """-> WARN lines about physics the cards lack and this run needed. BJT: base-emitter junction driven beyond BE_REV_MAX in reverse on a card without VBBE.
        Tube (0.16.15): the grid went positive on a card without ISG (no grid conduction: blocking and H2 are then wrong by dBs). seen: set of transistors already named, extended here."""
        rev = {r: (v, c) for r, (v, c) in self.be_rev.items() if v < -BE_REV_MAX and r not in (seen or ())}
        if seen is not None: seen.update(rev)
        hot = {r: g for r, g in self.grid_pos.items() if g > 0.1}
        return ([] if not rev else ['WARN transistor base-emitter junction driven far into reverse, but its .MODEL has no breakdown (VBBE): ' + ', '.join(f'{r} ({c}) {-v:.1f} V' for r, (v, c) in sorted(rev.items()))
                                   + '. A real junction conducts there; without it the coupling capacitor over-charges and the plugin stays silent long after a loud pulse. Add VBBE=<volts> NBBE=<slope> IBBE=<amps at VBBE>'
                                     ' to the .MODEL from a measured reverse base-emitter curve of this part or its family. V(BR)EBO in the datasheet (5 to 6 V) is a guaranteed minimum, not the breakdown voltage: '
                                     'used as VBBE it is a lower bound, tag it UNVERIFIED']) + ([] if not hot else ['WARN tube grid driven positive but its .MODEL has no grid current (GG/XI/CG or ISG): ' + ', '.join(f'{r} Vgk max +{g:.2f} V' for r, g in sorted(hot.items()))
                                   + '; level and harmonics above this drive are NOT the real tube. Add GG/XI/CG from a sourced Ig(Vgk) curve, or stay below this level'])

    def grid_bias(self):
        """-> [(device, x with its reverse grid current, x without it)] at the operating point, one per tube whose grid is an ISG junction at Vgk < 0.
        That junction then sources up to ISG out of the grid (a real grid does not), which biases the grid leak. x is the full solution vector; the
        second one is None when that solve fails. Grids that hang on the same leak are switched off together: the bias is the sum of their currents.
        Known limit: "the same leak" = grid b has more than half of the leak of a in common with it; a smaller share is left out. Four grids with 1M each into
        a common 900k at ISG=1e-6 are reported +1.900 V, the true shift is +4.600 V; at 5e-9 the true +23 mV gives no WARN. A 1 nA tube that a 1 uA
        neighbour moves 41 mV through a common 40k (1M each) is not named; the neighbour is.
        Works on a copy, so the model keeps its state; None = no operating point to judge."""
        gp = {dv['k']: dv['k'] + (1 if dv['kind'] == 'V' else 2) for dv in self.dev.d
              if dv['kind'] in ('V', 'PENTODE') and dv['p'].get('ISG', 0.0) > 0.0 and not dv['p'].get('GG', 0.0) > 0.0}
        if not gp: return []
        M = copy.deepcopy(self); dev = M.dev
        x, ok = M.dc(); v = M.v_dc
        if not ok: return None
        M.set_fs(0); R = M.Kmat                                  # DC resistance of the circuit around the tubes: same leak = most of it in common
        out = []; done = {}
        for dv in dev.d:
            a = gp.get(dv['k'])
            if a is None or not v[a] < 0.0: continue
            grp = frozenset(k for k, b in gp.items() if b == a or R[a, b] > 0.5 * R[a, a])
            if grp not in done:
                dev.no_reverse = grp; x2, ok2 = M.dc(); done[grp] = x2 if ok2 else None
            out.append((dv, x, done[grp]))
        return out

    def run(self, u, probe=None):
        """time domain from the operating point; returns y (= d x) per sample (and probe . x when probe is given)."""
        m = self.m; K = self.K
        x0, ok = self.dc()
        s = K * (m['Q'] @ x0)
        v = self.v_dc.copy(); y = np.empty(len(u)); y2 = np.empty(len(u)); Q2 = 2 * K * m['Q']
        Pu, Pdc, PU = self.P; Xu, Xdc, XU, XN = self.Xu, self.Xdc, self.XU, self.XN; d = m['d']
        bare = [(dv['ref'], dv['k'] + (1 if dv['kind'] == 'V' else 2)) for dv in self.dev.d if dv['kind'] in ('V', 'PENTODE') and not dv['p'].get('ISG', 0.0) > 0.0 and not dv['p'].get('GG', 0.0) > 0.0]   # tubes whose card has no grid current
        open_be = [(dv['ref'], dv['k'], dv.get('card', '?')) for dv in self.dev.d if dv['kind'] == 'Q' and not dv['p'].get('VBBE', 0.0) > 0.0]     # transistors whose card has no base-emitter breakdown
        for n, un in enumerate(u):
            p = Pu * un + Pdc + PU @ s
            v0 = v; v, it, conv = self.newton(p, v)
            if not conv: v, it, conv = self.source_step(p, v0, v)
            if not conv and not self.stuck: self.stuck = f'{self.name_stuck(p, v0)} [first at {n / self.fs * 1000:.4g} ms]'
            st = self.stats; st['samples'] += 1; st['iters'] += it; st['max_iter'] = max(st['max_iter'], it); st['fail'] += not conv
            i, _ = self.dev.eval(v)
            for r_, q_ in bare:
                if v[q_] > self.grid_pos.get(r_, 0.0): self.grid_pos[r_] = float(v[q_])
            for r_, q_, c_ in open_be if conv else ():
                if v[q_] < self.be_rev.get(r_, (0.0,))[0]: self.be_rev[r_] = (float(v[q_]), c_)
            x = Xu * un + Xdc + XU @ s - XN @ i
            for dv in self.dev.d:
                if dv['kind'] == 'CORE' and 'BS' in dv['p']: chan_commit(dv['p'], dv['p']['L0'] + float(v[dv['k']]))
                elif dv['kind'] == 'CORE' and dv['p'].get('HYST', 0.0) > 0.0:
                    lh = dv['p'].get('L_HIST', 0.0)
                    dv['p']['L_HIST'] = lh + (1.0 - math.exp(-1.0 / (self.fs * 0.002))) * (float(v[dv['k']]) - lh)
                if dv['kind'] == 'OPTO':
                    ic = max(float(i[dv['k']]), 0.0); uc = dv['p']['U_CELL']
                    tau = dv['p']['TAU_A'] if ic > uc else dv['p']['TAU_R']
                    dv['p']['U_CELL'] = uc + (1.0 - math.exp(-1.0 / (self.fs * max(tau, 1e-9)))) * (ic - uc)
                    if dv['p'].get('W2', 0.0) > 0.0 and dv['p'].get('TAU_A2', 0.0) > 0.0 and dv['p'].get('TAU_R2', 0.0) > 0.0:
                        uc2 = dv['p'].get('U_CELL2', 0.0)
                        tau2 = dv['p']['TAU_A2'] if ic > uc2 else dv['p']['TAU_R2']
                        dv['p']['U_CELL2'] = uc2 + (1.0 - math.exp(-1.0 / (self.fs * max(tau2, 1e-9)))) * (ic - uc2)
            y[n] = d @ x
            if probe is not None: y2[n] = probe @ x
            s = Q2 @ x - s
        return (y, y2) if probe is not None else y


def partition_graph(el, devs, src_nodes, dst_nodes, cut_nodes, gnd, rails):
    """Split circuit into strictly unidirectional Stage 1 (upstream) and Stage 2 (downstream) at cut_nodes.
    Raises ValueError if any feedback/bypass path connects Stage 1 and Stage 2 outside cut_nodes."""
    common = set(gnd) | set(rails)
    cut = set(cut_nodes)
    items = []
    for e in el:
        r = e[1].split(':', 1)[0]
        ns = set(element_nodes(e)) - common
        items.append((r, ns))
    for dv in devs:
        if dv['kind'] == 'CORE':
            continue
        ns = set(dv['n'].values()) - common
        items.append((dv['ref'], ns))
    adj = {}
    for idx, (_, ns) in enumerate(items):
        for n in ns:
            adj.setdefault(n, []).append(idx)

    def bfs(starts):
        vis_n = {n for n in starts if n and n not in common and n not in cut}
        vis_i = set()
        q = list(vis_n)
        while q:
            u = q.pop()
            for ii in adj.get(u, ()):
                vis_i.add(ii)
                for v in items[ii][1]:
                    if v not in cut and v not in vis_n:
                        vis_n.add(v)
                        q.append(v)
        return vis_n, vis_i

    up_n, up_i = bfs(src_nodes)
    dn_n, dn_i = bfs(dst_nodes)
    overlap_n = sorted(up_n & dn_n)
    overlap_e = sorted({items[i][0] for i in (up_i & dn_i)})
    if overlap_n or overlap_e:
        raise ValueError(f'feedback/bypass loop crosses cut {sorted(cut)}: nodes={overlap_n} refs={overlap_e}')
    # Elements hung on a cut node reach neither the source nor the output: a shunt (R/C to ground) or a CHAIN of them (Zobel C13 + R1 on T1_SEC).
    # They load the cut node, so they stay on Stage 1 with it. 0.16.31 kept only the element that touches the cut node itself: the rest of the
    # chain (R1) was in NO stage, the node lost its load and the cut looked like a reactive source (null -35 dB at 15 kHz).
    hung = {i for i, (_, ns) in enumerate(items) if i not in up_i and i not in dn_i and (ns & cut)}
    grew = True
    while grew:
        grew = False
        hn = set().union(*(items[j][1] for j in hung)) - cut if hung else set()
        for i, (_, ns) in enumerate(items):
            if i not in up_i and i not in dn_i and i not in hung and (ns - cut) & hn:
                hung.add(i); grew = True
    up_i |= hung

    def expand_refs(idxs):
        out = set()
        for i in idxs:
            r = items[i][0]
            out.add(r)
            for suf in ('_HI', '_LO', '_hi', '_lo', '.HI', '.LO', 'a', 'b'):
                if r.endswith(suf) and len(r) > len(suf):
                    out.add(r[:-len(suf)])
        return out

    return expand_refs(up_i), expand_refs(dn_i), up_n, dn_n
