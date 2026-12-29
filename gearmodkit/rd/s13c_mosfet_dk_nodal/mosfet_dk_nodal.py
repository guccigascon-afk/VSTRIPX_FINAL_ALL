"""S13c Enhanced Level-1 MOSFET nodal DK reference & ngspice-42 parity suite.

Exact Python mirror of mosfet_dk_nodal.h for C++-vs-Python null checks (< -150 dB),
plus real ngspice-42 Level-1 parity verification across 4 circuits:
  1. NMOS common-source (2N7000-class with RD, RS, CGSO, CGDO): DC, AC Miller rolloff, transient
  2. PMOS common-source (BS250-class): DC + transient
  3. Complementary NMOS+PMOS push-pull source follower: DC + transient
  4. Negative-Vds overdrive with body-diode conduction: DC + transient
"""

from dataclasses import dataclass
import json
import math
import os
import re
import subprocess
import tempfile
import numpy as np

# Exact match to mosfet_dk_nodal.h kVt27, dk_rt/01_preamble_simd.h:123, dk_engine.py:304
VT_27 = 1.38064852e-23 / 1.6021766208e-19 * 300.15
GMIN_DEFAULT = 1e-12
SQRT2 = math.sqrt(2.0)


@dataclass
class MosfetParams:
    kp: float = 2e-5
    w: float = 1.0
    l: float = 1.0
    vto: float = 1.0
    lambda_: float = 0.0
    is_bd: float = 0.0
    n_bd: float = 1.0
    rd: float = 0.0
    rs: float = 0.0
    gamma: float = 0.0
    phi: float = 0.3
    n_sub: float = 0.0
    cgso: float = 0.0
    cgdo: float = 0.0
    cbd: float = 0.0
    cbs: float = 0.0
    pol: float = 1.0
    gmin: float = GMIN_DEFAULT
    vto_already_unsigned: bool = False

    @classmethod
    def from_spice_card(
        cls,
        kp, w, l, vto, lambda_,
        is_bd=0.0, n_bd=1.0, rd=0.0, rs=0.0,
        gamma=0.0, phi_ngspice=0.6, n_sub=0.0,
        cgso_per_m=0.0, cgdo_per_m=0.0,
        cbd=0.0, cbs=0.0, pol=1.0, gmin=GMIN_DEFAULT,
    ):
        return cls(
            kp=kp, w=w, l=l, vto=vto, lambda_=lambda_,
            is_bd=is_bd, n_bd=n_bd, rd=rd, rs=rs,
            gamma=gamma, phi=0.5 * phi_ngspice, n_sub=n_sub,
            cgso=cgso_per_m * w, cgdo=cgdo_per_m * w,
            cbd=cbd, cbs=cbs, pol=pol, gmin=gmin,
            vto_already_unsigned=False,
        )

    def is_valid(self):
        if not (
            math.isfinite(self.kp) and self.kp > 0.0
            and math.isfinite(self.w) and self.w > 0.0
            and math.isfinite(self.l) and self.l > 0.0
            and math.isfinite(self.phi) and self.phi > 0.0
            and math.isfinite(self.n_bd) and self.n_bd > 0.0
            and math.isfinite(self.lambda_) and self.lambda_ >= 0.0
            and math.isfinite(self.is_bd) and self.is_bd >= 0.0
            and math.isfinite(self.rd) and self.rd >= 0.0
            and math.isfinite(self.rs) and self.rs >= 0.0
            and math.isfinite(self.gamma) and self.gamma >= 0.0
            and math.isfinite(self.n_sub) and self.n_sub >= 0.0
            and math.isfinite(self.cgso) and self.cgso >= 0.0
            and math.isfinite(self.cgdo) and self.cgdo >= 0.0
            and math.isfinite(self.cbd) and self.cbd >= 0.0
            and math.isfinite(self.cbs) and self.cbs >= 0.0
            and math.isfinite(self.gmin) and self.gmin >= 0.0
            and math.isfinite(self.vto)
            and math.isfinite(self.pol)
        ):
            return False
        wl = self.w / self.l
        if not math.isfinite(wl) or not (wl > 0.0):
            return False
        beta = self.kp * wl
        return math.isfinite(beta) and beta > 0.0

    def effective_pol(self):
        if not math.isfinite(self.pol):
            return 1.0
        return -1.0 if self.pol < 0.0 else 1.0

    def effective_beta(self):
        if (
            not math.isfinite(self.kp) or not (self.kp > 0.0)
            or not math.isfinite(self.w) or not (self.w > 0.0)
            or not math.isfinite(self.l) or not (self.l > 0.0)
        ):
            return 0.0
        wl = self.w / self.l
        if not math.isfinite(wl) or not (wl > 0.0):
            return 0.0
        beta = self.kp * wl
        return beta if (math.isfinite(beta) and beta > 0.0) else 0.0

    def effective_vto(self):
        if not math.isfinite(self.vto):
            return 0.0
        return self.vto if self.vto_already_unsigned else (self.effective_pol() * self.vto)

    def body_diode_vt(self):
        return (self.n_bd if (math.isfinite(self.n_bd) and self.n_bd > 0.0) else 1.0) * VT_27

    def body_diode_vcrit(self):
        if not math.isfinite(self.is_bd) or not (self.is_bd > 0.0):
            return 0.0
        vt = self.body_diode_vt()
        denom = SQRT2 * self.is_bd
        if not math.isfinite(denom) or not (denom > 0.0):
            return 0.0
        ratio = vt / denom
        if not math.isfinite(ratio) or not (ratio > 0.0):
            return 0.0
        vc = vt * math.log(ratio)
        return vc if math.isfinite(vc) else 0.0


def pnjlim(vnew, vold, vt, vcrit):
    if (
        not math.isfinite(vnew)
        or not math.isfinite(vold)
        or not math.isfinite(vt)
        or not (vt > 0.0)
        or not math.isfinite(vcrit)
    ):
        return 0.0
    dv = vnew - vold
    if not math.isfinite(dv):
        return vcrit if vnew > vcrit else vold
    two_vt = 2.0 * vt
    if vnew > vcrit and math.isfinite(two_vt) and abs(dv) > two_vt:
        if vold > 0.0:
            ratio = dv / vt
            if not math.isfinite(ratio):
                return vcrit
            arg = 1.0 + ratio
            if not math.isfinite(arg) or not (arg > 0.0):
                return vcrit
            res = vold + vt * math.log(arg)
            return res if math.isfinite(res) else vcrit
        ratio = vnew / vt
        if not math.isfinite(ratio) or not (ratio > 0.0):
            return vcrit
        res = min(vcrit, vt * math.log(ratio))
        return res if math.isfinite(res) else vcrit
    return vnew


def exp_cutoff(x):
    if not math.isfinite(x):
        return 0.0
    if x <= -45.0:
        return 0.0
    return math.exp(x if x < 200.0 else 200.0)


def expm1_cutoff(x):
    if not math.isfinite(x):
        return 0.0
    if x <= -45.0:
        return -1.0
    return math.expm1(x if x < 200.0 else 200.0)


def smooth_overdrive(x, ut):
    if not math.isfinite(x) or not math.isfinite(ut) or not (ut > 0.0):
        return 0.0, 0.0
    a = x / ut
    if not math.isfinite(a):
        return 0.0, 0.0
    if a > 36.0:
        if a > 80.0:
            s, ds = x, 1.0
        else:
            e = math.exp(-a)
            s, ds = x + ut * math.log1p(e), 1.0 / (1.0 + e)
    elif a < -40.0:
        if a < -80.0:
            s, ds = 0.0, 0.0
        else:
            e = math.exp(a)
            s, ds = ut * e, e
    else:
        e = math.exp(a)
        s, ds = ut * math.log1p(e), e / (1.0 + e)
    if not math.isfinite(s) or not math.isfinite(ds):
        return 0.0, 0.0
    return s, ds


def eval_vth_body(p, vto_eff, vsb_local):
    if (
        math.isfinite(p.gamma) and p.gamma > 0.0
        and math.isfinite(p.phi) and p.phi > 0.0
        and math.isfinite(vsb_local) and math.isfinite(vto_eff)
    ):
        two_phi = 2.0 * p.phi
        if not math.isfinite(two_phi) or not (two_phi > 0.0):
            return vto_eff, 0.0
        s0 = math.sqrt(two_phi)
        if vsb_local >= 0.0:
            total = two_phi + vsb_local
            if not math.isfinite(total) or not (total > 0.0):
                return vto_eff, 0.0
            s_arg = math.sqrt(total)
            vth = vto_eff + p.gamma * (s_arg - s0)
            dv = 0.5 * p.gamma / s_arg
        else:
            dv = 0.5 * p.gamma / s0
            vth = vto_eff + dv * vsb_local
        if not math.isfinite(vth) or not math.isfinite(dv):
            return vto_eff, 0.0
        return vth, dv
    return vto_eff, 0.0


def eval_intrinsic(p, vds, vgs, vsb, vbd):
    if (
        not p.is_valid()
        or not math.isfinite(vds)
        or not math.isfinite(vgs)
        or not math.isfinite(vsb)
        or not math.isfinite(vbd)
    ):
        return dict(
            id_ch=0.0, i_bd=0.0, id_total=0.0,
            gm=0.0, gds=0.0, gmb=0.0, g_bd=0.0, vth_eff=0.0,
        )
    beta = p.effective_beta()
    if not math.isfinite(beta) or not (beta > 0.0):
        return dict(
            id_ch=0.0, i_bd=0.0, id_total=0.0,
            gm=0.0, gds=0.0, gmb=0.0, g_bd=0.0, vth_eff=0.0,
        )
    vto_eff = p.effective_vto()
    lam = p.lambda_
    smooth = p.n_sub > 0.0
    ut_sub = (p.n_sub * VT_27) if smooth else 0.0

    id_ch = 0.0
    gm_ch = 0.0
    gds_ch = 0.0
    gmb_ch = 0.0
    vth_eff = vto_eff

    if vds >= 0.0:
        vth_eff, dvth_dvsb = eval_vth_body(p, vto_eff, vsb)
        vgst_raw = vgs - vth_eff
        if math.isfinite(vgst_raw):
            if smooth:
                vgst, dvgst = smooth_overdrive(vgst_raw, ut_sub)
            else:
                vgst, dvgst = vgst_raw, 1.0
            if math.isfinite(vgst) and vgst > 0.0:
                lmod = 1.0 + lam * vds
                if vgst <= vds:
                    id_ch = 0.5 * beta * vgst * vgst * lmod
                    gm_ov = beta * vgst * lmod
                    gds_ch = 0.5 * beta * vgst * vgst * lam
                else:
                    id_ch = beta * (vgst - 0.5 * vds) * vds * lmod
                    gm_ov = beta * vds * lmod
                    gds_ch = beta * ((vgst - vds) * lmod + (vgst - 0.5 * vds) * vds * lam)
                gm_ch = gm_ov * dvgst
                gmb_ch = gm_ch * dvth_dvsb
    else:
        va = -vds
        vdb = vsb + vds
        dvth_dvdb = 0.0
        if math.isfinite(vdb):
            vth_eff, dvth_dvdb = eval_vth_body(p, vto_eff, vdb)
        vg_minus_vd = vgs - vds
        if math.isfinite(vg_minus_vd):
            vgdt_raw = vg_minus_vd - vth_eff
            if math.isfinite(vgdt_raw):
                if smooth:
                    vgdt, dvgdt = smooth_overdrive(vgdt_raw, ut_sub)
                else:
                    vgdt, dvgdt = vgdt_raw, 1.0
                if math.isfinite(vgdt) and vgdt > 0.0:
                    lmod = 1.0 + lam * va
                    if vgdt <= va:
                        id_rev = 0.5 * beta * vgdt * vgdt * lmod
                        gm_ov = beta * vgdt * lmod
                        gds_rev = 0.5 * beta * vgdt * vgdt * lam
                    else:
                        id_rev = beta * (vgdt - 0.5 * va) * va * lmod
                        gm_ov = beta * va * lmod
                        gds_rev = beta * ((vgdt - va) * lmod + (vgdt - 0.5 * va) * va * lam)
                    gm_rev = gm_ov * dvgdt
                    id_ch = -id_rev
                    gm_ch = -gm_rev
                    gds_ch = gds_rev + gm_rev * (1.0 + dvth_dvdb)
                    gmb_ch = -gm_rev * dvth_dvdb

    if not (
        math.isfinite(id_ch) and math.isfinite(gm_ch)
        and math.isfinite(gds_ch) and math.isfinite(gmb_ch)
        and math.isfinite(vth_eff)
    ):
        id_ch = 0.0
        gm_ch = 0.0
        gds_ch = 0.0
        gmb_ch = 0.0
        vth_eff = vto_eff

    i_bd = 0.0
    g_bd = 0.0
    if p.is_bd > 0.0:
        vt_bd = p.body_diode_vt()
        arg = vbd / vt_bd
        if math.isfinite(arg):
            ebd = exp_cutoff(arg)
            em1 = expm1_cutoff(arg)
            i_bd = -p.is_bd * em1
            g_bd = p.is_bd * ebd / vt_bd
            if not math.isfinite(i_bd) or not math.isfinite(g_bd):
                i_bd = 0.0
                g_bd = 0.0

    id_total = id_ch + i_bd
    if not math.isfinite(id_total):
        return dict(
            id_ch=0.0, i_bd=0.0, id_total=0.0,
            gm=0.0, gds=0.0, gmb=0.0, g_bd=0.0, vth_eff=0.0,
        )

    return dict(
        id_ch=id_ch, i_bd=i_bd, id_total=id_total,
        gm=gm_ch, gds=gds_ch, gmb=gmb_ch, g_bd=g_bd, vth_eff=vth_eff,
    )


def eval_4term(p, vD, vG, vS, vB):
    zero_ret = (
        np.zeros(4, dtype=np.float64),
        np.zeros((4, 4), dtype=np.float64),
        dict(id_ch=0.0, i_bd=0.0, id_total=0.0, gm=0.0, gds=0.0, gmb=0.0, g_bd=0.0, vth_eff=0.0),
    )
    if (
        not p.is_valid()
        or not math.isfinite(vD)
        or not math.isfinite(vG)
        or not math.isfinite(vS)
        or not math.isfinite(vB)
    ):
        return zero_ret
    pol = p.effective_pol()
    vds = pol * (vD - vS)
    vgs = pol * (vG - vS)
    vsb = pol * (vS - vB)
    vbd = pol * (vB - vD)
    if not (
        math.isfinite(vds) and math.isfinite(vgs)
        and math.isfinite(vsb) and math.isfinite(vbd)
    ):
        return zero_ret
    e = eval_intrinsic(p, vds, vgs, vsb, vbd)
    g = p.gmin
    i = np.array([
        pol * (e["id_ch"] + e["i_bd"] + g * vds),
        pol * (g * vgs),
        -pol * (e["id_ch"] + g * vds + g * vgs),
        -pol * e["i_bd"],
    ], dtype=np.float64)
    gm, gds, gmb, gbd = e["gm"], e["gds"], e["gmb"], e["g_bd"]
    J = np.array([
        [gds + gbd + g, gm, -gds - gm - gmb - g, gmb - gbd],
        [0.0, g, -g, 0.0],
        [-gds - g, -gm - g, gds + gm + gmb + 2.0 * g, -gmb],
        [-gbd, 0.0, 0.0, gbd],
    ], dtype=np.float64)
    if not (np.all(np.isfinite(i)) and np.all(np.isfinite(J))):
        return zero_ret
    return i, J, e


def stamp_resistor(G, a, b, R):
    if not (math.isfinite(R) and R > 0.0):
        return
    g = 1.0 / R
    if a >= 0:
        G[a, a] += g
    if b >= 0:
        G[b, b] += g
    if a >= 0 and b >= 0:
        G[a, b] -= g
        G[b, a] -= g


class CapCompanion:
    def __init__(self, c, fs, a, b, method="trap", dt=None):
        if not math.isfinite(c) or c < 0.0:
            raise ValueError(f"CapCompanion: capacitance c must be finite and >= 0, got {c!r}")
        if dt is not None:
            if not math.isfinite(dt) or dt <= 0.0:
                raise ValueError(f"CapCompanion: dt must be finite and > 0, got {dt!r}")
            fs_eff = 1.0 / dt
        else:
            fs_eff = fs
        if not math.isfinite(fs_eff) or fs_eff <= 0.0:
            raise ValueError(f"CapCompanion: fs must be finite and > 0, got {fs_eff!r}")
        if method not in ("trap", "be"):
            raise ValueError(f"CapCompanion: method must be 'trap' or 'be', got {method!r}")
        self.c = float(c)
        self.a = a
        self.b = b
        self.method = method
        k = (2.0 * fs_eff) if method == "trap" else fs_eff
        if not math.isfinite(k) or k <= 0.0:
            raise ValueError(f"CapCompanion: scale factor k overflowed ({k!r})")
        geq = k * self.c
        if not math.isfinite(geq):
            raise ValueError(f"CapCompanion: geq overflowed for c={self.c!r}, fs={fs_eff!r}")
        self.geq = geq
        self.hist = 0.0

    def reset_dc(self, x):
        va = x[self.a] if self.a >= 0 else 0.0
        vb = x[self.b] if self.b >= 0 else 0.0
        v_now = va - vb
        if not math.isfinite(v_now):
            raise ValueError(f"CapCompanion.reset_dc: non-finite voltage {v_now!r}")
        hist = self.geq * v_now
        if not math.isfinite(hist):
            raise ValueError(f"CapCompanion.reset_dc: non-finite hist {hist!r}")
        self.hist = hist

    def stamp(self, J, rhs):
        if not (self.geq > 0.0):
            return
        if self.a >= 0:
            J[self.a, self.a] += self.geq
            rhs[self.a] += self.hist
        if self.b >= 0:
            J[self.b, self.b] += self.geq
            rhs[self.b] -= self.hist
        if self.a >= 0 and self.b >= 0:
            J[self.a, self.b] -= self.geq
            J[self.b, self.a] -= self.geq

    def commit(self, x):
        va = x[self.a] if self.a >= 0 else 0.0
        vb = x[self.b] if self.b >= 0 else 0.0
        v_now = va - vb
        if not math.isfinite(v_now):
            raise ValueError(f"CapCompanion.commit: non-finite voltage {v_now!r}")
        if self.method == "trap":
            hist = 2.0 * self.geq * v_now - self.hist
        else:
            hist = self.geq * v_now
        if not math.isfinite(hist):
            raise ValueError(f"CapCompanion.commit: non-finite hist {hist!r}")
        self.hist = hist


class NodalCircuit:
    """Minimal nodal DK circuit solver (mirrors bench_s13c_mosfet.cpp bit-for-bit in structure)."""

    def __init__(self, n_nodes):
        self.n = n_nodes
        self.resistors = []   # (a, b, R)
        self.vsources = []    # (node, Rser, v_func_or_float) -> Norton eq: g=1/Rser to gnd, I=v/Rser
        self.mosfets = []     # (params, (nD, nG, nS, nB))
        self.caps = []        # CapCompanion

    def add_resistor(self, a, b, R):
        self.resistors.append((a, b, R))

    def add_vsource(self, node, Rser, v_dc):
        self.vsources.append((node, Rser, v_dc))

    def add_mosfet(self, params, nD, nG, nS, nB):
        self.mosfets.append((params, (nD, nG, nS, nB)))

    def attach_mosfet_caps(self, params, nD, nG, nS, nB, fs, method="trap"):
        for c, a, b in (
            (params.cgso, nG, nS),
            (params.cgdo, nG, nD),
            (params.cbd, nB, nD),
            (params.cbs, nB, nS),
        ):
            if c > 0.0:
                self.caps.append(CapCompanion(c, fs, a, b, method=method))

    def _assemble_linear(self, v_vals, use_caps):
        G = np.zeros((self.n, self.n), dtype=np.float64)
        rhs = np.zeros(self.n, dtype=np.float64)
        for a, b, R in self.resistors:
            stamp_resistor(G, a, b, R)
        for idx, (node, Rser, _) in enumerate(self.vsources):
            g = 1.0 / Rser
            G[node, node] += g
            rhs[node] += g * v_vals[idx]
        if use_caps:
            for cap in self.caps:
                cap.stamp(G, rhs)
        return G, rhs

    def _eval_nl(self, x):
        F = np.zeros(self.n, dtype=np.float64)
        J = np.zeros((self.n, self.n), dtype=np.float64)
        for p, nodes in self.mosfets:
            v = [x[nd] if nd >= 0 else 0.0 for nd in nodes]
            i_m, J_m, _ = eval_4term(p, v[0], v[1], v[2], v[3])
            for r in range(4):
                nr = nodes[r]
                if nr < 0:
                    continue
                F[nr] += i_m[r]
                for c in range(4):
                    nc = nodes[c]
                    if nc < 0:
                        continue
                    J[nr, nc] += J_m[r, c]
        return F, J

    def solve_step(self, x_init, v_vals, use_caps=True, tol=1e-11, max_iter=100):
        G_lin, rhs_lin = self._assemble_linear(v_vals, use_caps)
        x = x_init.copy()
        for _ in range(max_iter):
            F_nl, J_nl = self._eval_nl(x)
            F = G_lin @ x - rhs_lin + F_nl
            J = G_lin + J_nl
            if np.max(np.abs(F)) < tol:
                return x
            dx = np.linalg.solve(J, -F)
            x_cand = x + dx
            # pnjlim on each MOSFET body diode
            for p, nodes in self.mosfets:
                if not (p.is_bd > 0.0):
                    continue
                pol = p.effective_pol()
                nD, _, _, nB = nodes
                vD_o = x[nD] if nD >= 0 else 0.0
                vB_o = x[nB] if nB >= 0 else 0.0
                vD_n = x_cand[nD] if nD >= 0 else 0.0
                vB_n = x_cand[nB] if nB >= 0 else 0.0
                vbd_o = pol * (vB_o - vD_o)
                vbd_n = pol * (vB_n - vD_n)
                vbd_l = pnjlim(vbd_n, vbd_o, p.body_diode_vt(), p.body_diode_vcrit())
                if vbd_l != vbd_n:
                    delta = pol * (vbd_l - vbd_n)
                    if nD >= 0:
                        x_cand[nD] -= delta
            # Simple damping if residual increased dramatically
            r0 = float(np.linalg.norm(F))
            alpha = 1.0
            while alpha > 1e-4:
                x_try = x + alpha * (x_cand - x)
                F_try, _ = self._eval_nl(x_try)
                r1 = float(np.linalg.norm(G_lin @ x_try - rhs_lin + F_try))
                if math.isfinite(r1) and (r1 < r0 or r1 < 1e-9):
                    x = x_try
                    break
                alpha *= 0.5
            else:
                x = x_cand
            if np.max(np.abs(dx)) < tol:
                return x
        return x

    def solve_dc(self, v_vals, x_init=None):
        x0 = np.zeros(self.n, dtype=np.float64) if x_init is None else x_init.copy()
        # Source stepping fallback only if direct Newton fails
        x = self.solve_step(x0, v_vals, use_caps=False, tol=1e-12, max_iter=120)
        F_nl, _ = self._eval_nl(x)
        G_lin, rhs_lin = self._assemble_linear(v_vals, use_caps=False)
        if np.max(np.abs(G_lin @ x - rhs_lin + F_nl)) > 1e-7:
            x = np.zeros(self.n, dtype=np.float64)
            for s in (0.1, 0.25, 0.5, 0.75, 1.0):
                x = self.solve_step(x, [s * v for v in v_vals], use_caps=False, tol=1e-12, max_iter=120)
        return x

    def ac_response(self, x_dc, freqs, in_source_idx, out_node):
        G_lin, _ = self._assemble_linear([0.0] * len(self.vsources), use_caps=False)
        _, J_nl = self._eval_nl(x_dc)
        G_tot = G_lin + J_nl
        C_mat = np.zeros((self.n, self.n), dtype=np.float64)
        for cap in self.caps:
            if not (cap.c > 0.0):
                continue
            if cap.a >= 0:
                C_mat[cap.a, cap.a] += cap.c
            if cap.b >= 0:
                C_mat[cap.b, cap.b] += cap.c
            if cap.a >= 0 and cap.b >= 0:
                C_mat[cap.a, cap.b] -= cap.c
                C_mat[cap.b, cap.a] -= cap.c
        in_node, Rser, _ = self.vsources[in_source_idx]
        rhs = np.zeros(self.n, dtype=np.complex128)
        rhs[in_node] = 1.0 / Rser
        mags_db = np.zeros(len(freqs), dtype=np.float64)
        for i, f in enumerate(freqs):
            w = 2.0 * math.pi * f
            Y = G_tot + 1j * w * C_mat
            v_ac = np.linalg.solve(Y, rhs)
            mags_db[i] = 20.0 * math.log10(max(abs(v_ac[out_node]), 1e-30))
        return mags_db


# ================================================================
# Canonical 4-circuit definitions (shared across ngspice & C++ null)
# ================================================================

def build_nmos_cs(fs=384000.0):
    """Circuit 1: NMOS common-source (2N7000-class with RD, RS, CGSO, CGDO)."""
    # Nodes: 0=g_ext, 1=d_ext, 2=d_int, 3=s_int
    p = MosfetParams.from_spice_card(
        kp=1.2e-3, w=100e-6, l=10e-6, vto=2.0, lambda_=0.015,
        is_bd=1e-14, n_bd=1.0, rd=1.5, rs=0.8,
        cgso_per_m=30e-6, cgdo_per_m=12e-6,  # -> 3.0 nF, 1.2 nF for W=100u (clear Miller rolloff in audio band)
        pol=1.0,
    )
    ckt = NodalCircuit(4)
    ckt.add_vsource(0, 1000.0, 2.8)   # Vin source (idx 0): 2.8 V DC
    ckt.add_vsource(1, 470.0, 12.0)   # Vdd through Rload=470 Ohm (idx 1)
    ckt.add_resistor(1, 2, p.rd)      # parasitic RD
    ckt.add_resistor(3, -1, p.rs)     # parasitic RS
    ckt.add_mosfet(p, 2, 0, 3, 3)     # D=d_int, G=g_ext, S=s_int, B=s_int
    ckt.attach_mosfet_caps(p, 2, 0, 3, 3, fs, method="trap")
    return ckt, p, dict(
        v_dc=[2.8, 12.0],
        out_node=1,
        vin_amp=0.1,
        freq=1000.0,
        fs=fs,
        n_samples=768,  # 2 ms (2 cycles at 1 kHz)
    )


def build_pmos_cs(fs=192000.0):
    """Circuit 2: PMOS common-source (BS250-class)."""
    # Nodes: 0=g_ext, 1=d_ext, 2=d_int, 3=s_ext, 4=s_int
    p = MosfetParams.from_spice_card(
        kp=1.5e-3, w=100e-6, l=10e-6, vto=-2.0, lambda_=0.02,
        is_bd=1e-14, n_bd=1.0, rd=2.0, rs=1.0,
        pol=-1.0,
    )
    ckt = NodalCircuit(5)
    ckt.add_vsource(0, 1000.0, 9.2)   # Vin source (idx 0): V_SG = 2.8 V
    ckt.add_vsource(3, 1e-3, 12.0)    # Vdd supply at S_ext (idx 1)
    ckt.add_resistor(1, -1, 470.0)    # Load resistor from D_ext to GND
    ckt.add_resistor(1, 2, p.rd)      # parasitic RD
    ckt.add_resistor(3, 4, p.rs)      # parasitic RS
    ckt.add_mosfet(p, 2, 0, 4, 4)     # D=d_int, G=g_ext, S=s_int, B=s_int
    return ckt, p, dict(
        v_dc=[9.2, 12.0],
        out_node=1,
        vin_amp=0.15,
        freq=1000.0,
        fs=fs,
        n_samples=384,  # 2 ms
    )


def build_push_pull(fs=192000.0):
    """Circuit 3: Complementary NMOS+PMOS push-pull source follower."""
    # Nodes: 0=g, 1=out, 2=dp_n, 3=dp_p
    pn = MosfetParams.from_spice_card(
        kp=2.0e-3, w=100e-6, l=10e-6, vto=2.0, lambda_=0.01,
        is_bd=1e-14, n_bd=1.0, pol=1.0,
    )
    pp = MosfetParams.from_spice_card(
        kp=2.0e-3, w=100e-6, l=10e-6, vto=-2.0, lambda_=0.01,
        is_bd=1e-14, n_bd=1.0, pol=-1.0,
    )
    ckt = NodalCircuit(4)
    ckt.add_vsource(0, 100.0, 4.0)    # Vin (idx 0); DC op at +4.0 V (NMOS active)
    ckt.add_vsource(2, 1e-3, 12.0)    # +12 V rail (idx 1)
    ckt.add_vsource(3, 1e-3, -12.0)   # -12 V rail (idx 2)
    ckt.add_resistor(1, -1, 100.0)    # Load 100 Ohm to GND
    ckt.add_mosfet(pn, 2, 0, 1, 1)    # NMOS: D=+12, G=g, S=out, B=out
    ckt.add_mosfet(pp, 3, 0, 1, 1)    # PMOS: D=-12, G=g, S=out, B=out
    return ckt, (pn, pp), dict(
        v_dc=[4.0, 12.0, -12.0],
        v_tran_dc=[0.0, 12.0, -12.0],
        out_node=1,
        vin_amp=6.0,
        freq=1000.0,
        fs=fs,
        n_samples=384,  # 2 ms
    )


def build_neg_vds_body_diode(fs=192000.0):
    """Circuit 4: Negative-Vds overdrive with body-diode conduction."""
    # Nodes: 0=d_ext, 1=d_int, 2=s_int
    p = MosfetParams.from_spice_card(
        kp=5.0e-3, w=100e-6, l=10e-6, vto=2.0, lambda_=0.01,
        is_bd=1e-12, n_bd=1.0, rd=1.0, rs=0.5, pol=1.0,
    )
    ckt = NodalCircuit(3)
    ckt.add_vsource(0, 100.0, -2.0)   # Negative drain drive through 100 Ohm (idx 0)
    ckt.add_resistor(0, 1, p.rd)      # parasitic RD
    ckt.add_resistor(2, -1, p.rs)     # parasitic RS
    ckt.add_mosfet(p, 1, -1, 2, -1)   # G=0 V (OFF), B=0 V (external GND, matching ngspice M1 d 0 0 0) -> body diode bypasses RS
    return ckt, p, dict(
        v_dc=[-2.0],
        v_tran_dc=[0.0],
        out_node=0,
        vin_amp=-2.0,
        freq=1000.0,
        fs=fs,
        n_samples=384,
    )


def _null_rms_db(ref, test):
    ref = np.asarray(ref, dtype=np.float64)
    test = np.asarray(test, dtype=np.float64)
    rms_ref = math.sqrt(float(np.mean(ref * ref)))
    rms_err = math.sqrt(float(np.mean((test - ref) ** 2)))
    if rms_err == 0.0:
        return -320.0
    if rms_ref == 0.0:
        return 20.0 * math.log10(rms_err)
    return 20.0 * math.log10(rms_err / rms_ref)


def _run_ngspice_script(script):
    with tempfile.TemporaryDirectory() as td:
        cir = os.path.join(td, "sim.cir")
        txt = script.replace("__TD__", td)
        with open(cir, "w", encoding="utf-8") as f:
            f.write(txt)
        proc = subprocess.run(["ngspice", "-b", cir], capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"ngspice failed (rc={proc.returncode}):\n{proc.stdout}\n{proc.stderr}")
        out = {"stdout": proc.stdout, "stderr": proc.stderr}
        for name in os.listdir(td):
            if name.endswith(".dat"):
                out[name] = np.loadtxt(os.path.join(td, name), dtype=np.float64, skiprows=1)
        return out


def _parse_dc_node(stdout, node_name):
    pat = re.compile(rf"^\s*{re.escape(node_name)}\s*=?\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*$", re.I | re.M)
    m = pat.search(stdout)
    if not m:
        raise RuntimeError(f"Could not find node {node_name} in ngspice output:\n{stdout}")
    return float(m.group(1))


def run_python_tran(ckt, cfg):
    v_tran_dc = list(cfg.get("v_tran_dc", cfg["v_dc"]))
    x = ckt.solve_dc(v_tran_dc)
    for cap in ckt.caps:
        cap.reset_dc(x)
    fs = cfg["fs"]
    dt = 1.0 / fs
    n = cfg["n_samples"]
    amp = cfg["vin_amp"]
    freq = cfg["freq"]
    out = np.zeros(n, dtype=np.float64)
    out_node = cfg["out_node"]
    for i in range(n):
        t = i * dt
        v = list(v_tran_dc)
        v[0] = v_tran_dc[0] + amp * math.sin(2.0 * math.pi * freq * t)
        x = ckt.solve_step(x, v, use_caps=bool(ckt.caps), tol=1e-12, max_iter=100)
        for cap in ckt.caps:
            cap.commit(x)
        out[i] = x[out_node]
    return out


def run_ngspice_parity_suite():
    report = {}

    # ------------------------------------------------------------
    # 1. NMOS common-source (2N7000-class with RD, RS, CGSO, CGDO)
    # ------------------------------------------------------------
    ckt, p, cfg = build_nmos_cs(fs=384000.0)
    x_dc = ckt.solve_dc(cfg["v_dc"])
    freqs = np.logspace(np.log10(100.0), np.log10(100000.0), 31)
    py_ac_db = ckt.ac_response(x_dc, freqs, in_source_idx=0, out_node=cfg["out_node"])
    py_tran = run_python_tran(ckt, cfg)
    dt = 1.0 / cfg["fs"]
    t_end = (cfg["n_samples"] - 1) * dt

    ng = _run_ngspice_script(f"""* s13c_nmos_cs
.model NM2N7K NMOS (LEVEL=1 KP={p.kp:g} VTO={p.vto:g} LAMBDA={p.lambda_:g} RD={p.rd:g} RS={p.rs:g} IS={p.is_bd:g} CGSO={p.cgso / p.w:g} CGDO={p.cgdo / p.w:g})
Vin in 0 DC 2.8 AC 1 SIN(2.8 {cfg['vin_amp']:g} {cfg['freq']:g})
Rg in g 1000
Vdd vdd 0 DC 12
Rload vdd d 470
M1 d g 0 0 NM2N7K W={p.w:g} L={p.l:g}
.control
set wr_singlescale
set wr_vecnames
op
print v(d)
ac dec 10 100 100000
wrdata __TD__/ac.dat vdb(d)
tran {dt:.12e} {t_end:.12e} 0 {dt/4:.12e}
linearize v(d)
wrdata __TD__/tran.dat v(d)
quit
.endc
.end
""")
    ng_dc_d = _parse_dc_node(ng["stdout"], r"v(d)")
    ng_ac = ng["ac.dat"]
    ng_ac_f, ng_ac_db = ng_ac[:, 0], ng_ac[:, 1]
    py_ac_at_ng = ckt.ac_response(x_dc, ng_ac_f, in_source_idx=0, out_node=cfg["out_node"])
    ng_tr = ng["tran.dat"]
    t_grid = np.arange(cfg["n_samples"]) * dt
    ng_tr_interp = np.interp(t_grid, ng_tr[:, 0], ng_tr[:, 1])
    # Remove DC offset only for AC ripple? No, test full waveform null directly!
    report["nmos_cs"] = dict(
        py_dc_vout=float(x_dc[cfg["out_node"]]),
        ng_dc_vout=float(ng_dc_d),
        dc_vout_err_v=float(abs(x_dc[cfg["out_node"]] - ng_dc_d)),
        ac_max_mag_err_db=float(np.max(np.abs(py_ac_at_ng - ng_ac_db))),
        ac_miller_rolloff_db=float(ng_ac_db[0] - ng_ac_db[-1]),
        tran_null_rms_db=float(_null_rms_db(ng_tr_interp, py_tran)),
        tran_ac_null_rms_db=float(_null_rms_db(ng_tr_interp - ng_dc_d, py_tran - x_dc[cfg["out_node"]])),
    )

    # ------------------------------------------------------------
    # 2. PMOS common-source (BS250-class)
    # ------------------------------------------------------------
    ckt_p, pp, cfg_p = build_pmos_cs(fs=192000.0)
    x_dc_p = ckt_p.solve_dc(cfg_p["v_dc"])
    py_tran_p = run_python_tran(ckt_p, cfg_p)
    dt_p = 1.0 / cfg_p["fs"]
    t_end_p = (cfg_p["n_samples"] - 1) * dt_p
    ng_p = _run_ngspice_script(f"""* s13c_pmos_cs
.model PMBS250 PMOS (LEVEL=1 KP={pp.kp:g} VTO={pp.vto:g} LAMBDA={pp.lambda_:g} RD={pp.rd:g} RS={pp.rs:g} IS={pp.is_bd:g})
Vin in 0 DC 9.2 SIN(9.2 {cfg_p['vin_amp']:g} {cfg_p['freq']:g})
Rg in g 1000
Vdd s 0 DC 12
Rload d 0 470
M1 d g s s PMBS250 W={pp.w:g} L={pp.l:g}
.control
set wr_singlescale
set wr_vecnames
op
print v(d)
tran {dt_p:.12e} {t_end_p:.12e} 0 {dt_p/4:.12e}
wrdata __TD__/tran.dat v(d)
quit
.endc
.end
""")
    ng_dc_p = _parse_dc_node(ng_p["stdout"], r"v(d)")
    tr_p = ng_p["tran.dat"]
    tg_p = np.arange(cfg_p["n_samples"]) * dt_p
    tr_p_i = np.interp(tg_p, tr_p[:, 0], tr_p[:, 1])
    report["pmos_cs"] = dict(
        py_dc_vout=float(x_dc_p[cfg_p["out_node"]]),
        ng_dc_vout=float(ng_dc_p),
        dc_vout_err_v=float(abs(x_dc_p[cfg_p["out_node"]] - ng_dc_p)),
        tran_null_rms_db=float(_null_rms_db(tr_p_i, py_tran_p)),
    )

    # ------------------------------------------------------------
    # 3. Complementary NMOS+PMOS push-pull source follower
    # ------------------------------------------------------------
    ckt_pp, (pn_pp, pp_pp), cfg_pp = build_push_pull(fs=192000.0)
    x_dc_pp = ckt_pp.solve_dc(cfg_pp["v_dc"])
    py_tran_pp = run_python_tran(ckt_pp, cfg_pp)
    dt_pp = 1.0 / cfg_pp["fs"]
    t_end_pp = (cfg_pp["n_samples"] - 1) * dt_pp
    ng_pp_dc = _run_ngspice_script(f"""* s13c_push_pull_dc
.model NM1 NMOS (LEVEL=1 KP={pn_pp.kp:g} VTO={pn_pp.vto:g} LAMBDA={pn_pp.lambda_:g} IS={pn_pp.is_bd:g})
.model PM1 PMOS (LEVEL=1 KP={pp_pp.kp:g} VTO={pp_pp.vto:g} LAMBDA={pp_pp.lambda_:g} IS={pp_pp.is_bd:g})
Vin in 0 DC 4.0
Rg in g 100
Vdd ddp 0 DC 12
Vss ddn 0 DC -12
Rload out 0 100
Mn ddp g out out NM1 W={pn_pp.w:g} L={pn_pp.l:g}
Mp ddn g out out PM1 W={pp_pp.w:g} L={pp_pp.l:g}
.control
op
print v(out)
quit
.endc
.end
""")
    ng_pp_tr = _run_ngspice_script(f"""* s13c_push_pull_tr
.model NM1 NMOS (LEVEL=1 KP={pn_pp.kp:g} VTO={pn_pp.vto:g} LAMBDA={pn_pp.lambda_:g} IS={pn_pp.is_bd:g})
.model PM1 PMOS (LEVEL=1 KP={pp_pp.kp:g} VTO={pp_pp.vto:g} LAMBDA={pp_pp.lambda_:g} IS={pp_pp.is_bd:g})
Vin in 0 SIN(0 {cfg_pp['vin_amp']:g} {cfg_pp['freq']:g})
Rg in g 100
Vdd ddp 0 DC 12
Vss ddn 0 DC -12
Rload out 0 100
Mn ddp g out out NM1 W={pn_pp.w:g} L={pn_pp.l:g}
Mp ddn g out out PM1 W={pp_pp.w:g} L={pp_pp.l:g}
.control
set wr_singlescale
set wr_vecnames
tran {dt_pp:.12e} {t_end_pp:.12e} 0 {dt_pp/4:.12e}
wrdata __TD__/tran.dat v(out)
quit
.endc
.end
""")
    ng_dc_out = _parse_dc_node(ng_pp_dc["stdout"], r"v(out)")
    tr_pp = ng_pp_tr["tran.dat"]
    tg_pp = np.arange(cfg_pp["n_samples"]) * dt_pp
    tr_pp_i = np.interp(tg_pp, tr_pp[:, 0], tr_pp[:, 1])
    report["push_pull"] = dict(
        py_dc_vout=float(x_dc_pp[cfg_pp["out_node"]]),
        ng_dc_vout=float(ng_dc_out),
        dc_vout_err_v=float(abs(x_dc_pp[cfg_pp["out_node"]] - ng_dc_out)),
        tran_null_rms_db=float(_null_rms_db(tr_pp_i, py_tran_pp)),
    )

    # ------------------------------------------------------------
    # 4. Negative-Vds overdrive with body-diode conduction
    # ------------------------------------------------------------
    ckt_bd, p_bd, cfg_bd = build_neg_vds_body_diode(fs=192000.0)
    x_dc_bd = ckt_bd.solve_dc(cfg_bd["v_dc"])
    py_tran_bd = run_python_tran(ckt_bd, cfg_bd)
    dt_bd = 1.0 / cfg_bd["fs"]
    t_end_bd = (cfg_bd["n_samples"] - 1) * dt_bd
    ng_bd_dc = _run_ngspice_script(f"""* s13c_neg_vds_dc
.model NMBD NMOS (LEVEL=1 KP={p_bd.kp:g} VTO={p_bd.vto:g} LAMBDA={p_bd.lambda_:g} RD={p_bd.rd:g} RS={p_bd.rs:g} IS={p_bd.is_bd:g})
Vdrv drv 0 DC -2.0
Rd drv d 100
M1 d 0 0 0 NMBD W={p_bd.w:g} L={p_bd.l:g}
.control
op
print v(d)
quit
.endc
.end
""")
    ng_bd_tr = _run_ngspice_script(f"""* s13c_neg_vds_tr
.model NMBD NMOS (LEVEL=1 KP={p_bd.kp:g} VTO={p_bd.vto:g} LAMBDA={p_bd.lambda_:g} RD={p_bd.rd:g} RS={p_bd.rs:g} IS={p_bd.is_bd:g})
Vdrv drv 0 SIN(0 {cfg_bd['vin_amp']:g} {cfg_bd['freq']:g})
Rd drv d 100
M1 d 0 0 0 NMBD W={p_bd.w:g} L={p_bd.l:g}
.control
set wr_singlescale
set wr_vecnames
tran {dt_bd:.12e} {t_end_bd:.12e} 0 {dt_bd/4:.12e}
wrdata __TD__/tran.dat v(d)
quit
.endc
.end
""")
    ng_dc_bd = _parse_dc_node(ng_bd_dc["stdout"], r"v(d)")
    tr_bd = ng_bd_tr["tran.dat"]
    tg_bd = np.arange(cfg_bd["n_samples"]) * dt_bd
    tr_bd_i = np.interp(tg_bd, tr_bd[:, 0], tr_bd[:, 1])
    # Compute peak body diode current at DC operating point
    i_bd_dc = abs((x_dc_bd[0] - (-2.0)) / 100.0)
    report["neg_vds_body_diode"] = dict(
        py_dc_vout=float(x_dc_bd[cfg_bd["out_node"]]),
        ng_dc_vout=float(ng_dc_bd),
        dc_vout_err_v=float(abs(x_dc_bd[cfg_bd["out_node"]] - ng_dc_bd)),
        tran_null_rms_db=float(_null_rms_db(tr_bd_i, py_tran_bd)),
        max_body_diode_current_a=float(i_bd_dc),
    )

    return report


def run_python_vs_cpp_null(bench_bin):
    proc = subprocess.run([bench_bin, "--mode=waveforms"], capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"bench waveforms failed (rc={proc.returncode}):\n{proc.stdout}\n{proc.stderr}")
    cpp_waves = json.loads(proc.stdout)
    builders = {
        "nmos_cs": lambda: build_nmos_cs(fs=384000.0),
        "pmos_cs": lambda: build_pmos_cs(fs=192000.0),
        "push_pull": lambda: build_push_pull(fs=192000.0),
        "neg_vds_body_diode": lambda: build_neg_vds_body_diode(fs=192000.0),
    }
    out = {}
    for name, fn in builders.items():
        ckt, _, cfg = fn()
        py_w = run_python_tran(ckt, cfg)
        cpp_w = np.asarray(cpp_waves[name], dtype=np.float64)
        out[name] = dict(
            n_samples=int(len(py_w)),
            max_abs_err=float(np.max(np.abs(py_w - cpp_w))),
            null_rms_db=float(_null_rms_db(py_w, cpp_w)),
        )
    return out


if __name__ == "__main__":
    print(json.dumps(run_ngspice_parity_suite(), indent=2))
