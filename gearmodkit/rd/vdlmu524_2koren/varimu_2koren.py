#!/usr/bin/env python3
"""C1-smooth (C2 at Vp=0, C-inf elsewhere) 2-Koren vari-mu model + analytic Jacobian + DK Newton solver.

Constraints:
- Python stdlib + numpy/scipy only (0 pytest, 0 lmfit, 0 SymPy).
- Exact mirror of varimu_2koren.h (0 external libraries in C++).
- Standalone prototype using Dev::kind == 4 layout concept (p[0..4], p[7..9], p[10..14]).
  Note: current GMK evalDev (04_model_newton.h:691-728), 01_preamble_simd.h:90, and
  dk_engine.py:324,336 only read p[0..9], and 04_model_newton.h uses dense nv x nv Km
  with opposite sign p_in - v - Km*i(v) = 0; integration requires either 2 parallel
  TRIODE cards (fit_curve.py) or coordinated runtime updates.
"""
from dataclasses import dataclass
import math
import numpy as np


@dataclass(frozen=True)
class Varimu2KorenParams:
    """Two-section parallel Koren triode + smooth DAFx-11 grid conduction."""
    # Section 1 (high-mu sharp-cutoff) -> Dev::p[0..4]
    mu1: float
    ex1: float
    kg1_1: float
    kp1: float
    kvb1: float
    # Section 2 (low-mu remote-cutoff tail) -> Dev::p[10..14]
    mu2: float
    ex2: float
    kg1_2: float
    kp2: float
    kvb2: float
    # Smooth positive grid conduction (Dempwolf & Zoelzer DAFx-11) -> Dev::p[7..9]
    gg: float = 6.177e-4
    xi: float = 1.314
    cg: float = 9.901
    # Numerical floor & smooth Vp->0+ turn-on knee
    gmin: float = 1e-12
    delta_p: float = 1e-2


def _eval_koren_section(vp: float, vg: float, mu: float, ex: float, kg1: float, kp: float, kvb: float, delta_p: float):
    """Evaluate one smooth Koren section -> (Ip_s, dIp_s/dVp, dIp_s/dVg).

    Uses rational C2 plate gate w(Vp) = Vp^2 / (Vp^2 + delta_p^2) for Vp > 0 (0 for Vp <= 0),
    guaranteeing Ip(0, Vg) = 0, Ip >= 0 for Vp >= 0, and C2 continuity at Vp = 0 even when EX -> 1+.
    Deep cutoff (a < -37) is evaluated in log-space with no hard e1 <= 1e-30 truncation.
    """
    if vp <= 0.0 or kg1 <= 0.0 or kp <= 0.0 or mu <= 0.0:
        return 0.0, 0.0, 0.0

    if delta_p <= 0.0:
        w = 1.0
        dw = 0.0
    else:
        vp2 = vp * vp
        dp2 = delta_p * delta_p
        den_w = vp2 + dp2
        w = vp2 / den_w
        dw = (2.0 * vp * dp2) / (den_w * den_w)

    kvb_pos = kvb if kvb > 0.0 else 0.0
    r = (
        math.sqrt(kvb_pos + vp * vp)
        if (1e-100 <= vp <= 1e100 and kvb_pos <= 1e200)
        else math.hypot(math.sqrt(kvb_pos), vp)
    )
    if r <= 0.0:
        return 0.0, 0.0, 0.0
    inv_r = 1.0 / r
    q = vg * inv_r
    vp_over_r = vp * inv_r
    vp_over_r2 = vp_over_r * vp_over_r
    a = kp * (1.0 / mu + q)

    log_vp_kp = math.log(vp / kp)
    inv_kg1 = 2.0 / kg1

    if a < -37.0:
        # Exact to IEEE-754 double precision (< 1e-16): ln(softplus(a)) = a, sig(a) = exp(a).
        log_e1 = log_vp_kp + a
        ip_raw = inv_kg1 * math.exp(ex * log_e1)
        # Factor exp(a) into the exponent so dIp/dE1 * exp(a) never underflows prematurely or divides by 0.
        dip_de1_ea = (ex * inv_kg1) * math.exp((ex - 1.0) * log_vp_kp + ex * a)
        dip_raw_dvp = dip_de1_ea * ((1.0 / kp) - vp_over_r2 * q)
        dip_raw_dvg = dip_de1_ea * vp_over_r
    else:
        if a > 37.0:
            em = math.exp(-a)
            l1p = a + math.log1p(em)
            sig = 1.0 / (1.0 + em)
        else:
            ea = math.exp(a)
            l1p = math.log1p(ea)
            sig = ea / (1.0 + ea)
        log_e1 = log_vp_kp + math.log(l1p)
        ip_raw = inv_kg1 * math.exp(ex * log_e1)
        dip_de1 = (ex * inv_kg1) * math.exp((ex - 1.0) * log_e1)
        de1_dvp = (l1p / kp) - (vp_over_r2 * q) * sig
        de1_dvg = vp_over_r * sig
        dip_raw_dvp = dip_de1 * de1_dvp
        dip_raw_dvg = dip_de1 * de1_dvg

    ip = w * ip_raw
    dip_dvp = dw * ip_raw + w * dip_raw_dvp
    dip_dvg = w * dip_raw_dvg
    return ip, dip_dvp, dip_dvg


def eval_grid_nonlinear(params: Varimu2KorenParams, vg: float):
    """Evaluate smooth C-inf positive grid conduction Ig_nl(Vg) and dIg_nl/dVg (no a <= -14 hard cut)."""
    gg, xi, cg = params.gg, params.xi, params.cg
    if gg <= 0.0 or cg <= 0.0:
        return 0.0, 0.0

    u = cg * vg
    log_cg = math.log(cg)
    if u < -37.0:
        ig_nl = gg * math.exp(xi * (u - log_cg))
        dig_nl = xi * gg * math.exp(xi * u - (xi - 1.0) * log_cg)
        return ig_nl, dig_nl

    if u > 37.0:
        em = math.exp(-u)
        l = u + math.log1p(em)
        sig = 1.0 / (1.0 + em)
    else:
        eu = math.exp(u)
        l = math.log1p(eu)
        sig = eu / (1.0 + eu)

    s = l / cg
    ig_nl = gg * (s ** xi)
    dig_nl = xi * gg * (s ** (xi - 1.0)) * sig
    return ig_nl, dig_nl


def eval_with_jacobian(params: Varimu2KorenParams, vp: float, vg: float):
    """Return (Ip, Ig, dIp/dVp, dIp/dVg, dIg/dVg) for the 2-Koren vari-mu triode."""
    ip1, dvp1, dvg1 = _eval_koren_section(
        vp, vg, params.mu1, params.ex1, params.kg1_1, params.kp1, params.kvb1, params.delta_p
    )
    ip2, dvp2, dvg2 = _eval_koren_section(
        vp, vg, params.mu2, params.ex2, params.kg1_2, params.kp2, params.kvb2, params.delta_p
    )
    ig_nl, dig_nl = eval_grid_nonlinear(params, vg)

    g = params.gmin
    ip = ip1 + ip2 + g * vp
    ig = ig_nl + g * vg
    dip_dvp = dvp1 + dvp2 + g
    dip_dvg = dvg1 + dvg2
    dig_dvg = dig_nl + g
    return ip, ig, dip_dvp, dip_dvg, dig_dvg


def eval_currents(params: Varimu2KorenParams, vp: float, vg: float):
    """Return (Ip, Ig)."""
    ip, ig, _, _, _ = eval_with_jacobian(params, vp, vg)
    return ip, ig


def solve_dk_newton(params: Varimu2KorenParams, K: np.ndarray, p_in: np.ndarray,
                    v_init: np.ndarray, tol: float = 1e-11, max_iter: int = 50):
    """Solve 2-port DK nonlinear equation F(v) = v + K @ i(v) - p_in = 0 via Newton-Raphson.

    Uses exact 2x2 closed-form analytic inverse of J_F = I + K @ J_i, conduction-aware grid cap
    (limits excursion past max(0, Vg)+1V without throttling deep-cutoff recovery from -50V),
    and Deuflhard's affine-invariant Natural Monotonicity Test (NMT) reusing J_F(v_k)^{-1}
    to guarantee global convergence across both stiff curved valleys and the Vp=0 shelf.
    Returns (v, iters, residual_inf, converged).
    """
    v = np.array(v_init, dtype=float, copy=True)
    k00, k01 = float(K[0, 0]), float(K[0, 1])
    k10, k11 = float(K[1, 0]), float(K[1, 1])
    pin0, pin1 = float(p_in[0]), float(p_in[1])

    if (
        not all(math.isfinite(x) for x in (pin0, pin1, v[0], v[1], k00, k01, k10, k11, tol))
        or tol <= 0.0
    ):
        return v, 0, math.nan, False

    def _res(vp_, vg_):
        ip_, ig_, gp_, gm_, gg_ = eval_with_jacobian(params, vp_, vg_)
        f0_ = vp_ + k00 * ip_ + k01 * ig_ - pin0
        f1_ = vg_ + k10 * ip_ + k11 * ig_ - pin1
        return f0_, f1_, gp_, gm_, gg_

    tol_eff = tol * (1.0 + max(abs(pin0), abs(pin1)))

    f0, f1, gp, gm, gg = _res(v[0], v[1])
    if not (math.isfinite(f0) and math.isfinite(f1) and math.isfinite(tol_eff)):
        return v, 0, math.nan, False
    r_inf = max(abs(f0), abs(f1))
    if r_inf <= tol_eff:
        return v, 0, r_inf, True

    for it in range(1, max_iter + 1):
        # J_F = I + K * [[gp, gm], [0, gg]]
        a00 = 1.0 + k00 * gp
        a01 = k00 * gm + k01 * gg
        a10 = k10 * gp
        a11 = 1.0 + k10 * gm + k11 * gg

        det = a00 * a11 - a01 * a10
        if not math.isfinite(det) or abs(det) < 1e-30:
            return v, it, r_inf, False

        inv_det = 1.0 / det
        dv0 = -(a11 * f0 - a01 * f1) * inv_det
        dv1 = -(-a10 * f0 + a00 * f1) * inv_det
        norm_dv2 = dv0 * dv0 + dv1 * dv1

        # Conduction-aware grid cap: allow full jump across cutoff (-50V -> 0V),
        # only cap overshoot deeper than +1V into positive grid conduction.
        scale = 1.0
        vg_cap = max(0.0, v[1]) + 1.0
        if dv1 > 0.0 and v[1] + dv1 > vg_cap:
            scale = min(scale, (vg_cap - v[1]) / dv1)

        # Deuflhard affine-invariant Natural Monotonicity Test (reuses frozen J_F^{-1})
        alpha = scale
        accepted = False
        best_score = math.inf
        best_state = None

        for _ in range(24):
            vn0 = v[0] + alpha * dv0
            vn1 = v[1] + alpha * dv1
            nf0, nf1, ngp, ngm, ngg = _res(vn0, vn1)
            if math.isfinite(nf0) and math.isfinite(nf1):
                sdv0 = -(a11 * nf0 - a01 * nf1) * inv_det
                sdv1 = -(-a10 * nf0 + a00 * nf1) * inv_det
                score = sdv0 * sdv0 + sdv1 * sdv1
                if math.isfinite(score) and score < best_score:
                    best_score = score
                    best_state = (vn0, vn1, nf0, nf1, ngp, ngm, ngg, alpha)
                rhs = 1.0 - 0.25 * alpha
                if (math.isfinite(score) and score <= rhs * rhs * norm_dv2) or max(abs(nf0), abs(nf1)) <= tol_eff:
                    v[0], v[1] = vn0, vn1
                    f0, f1, gp, gm, gg = nf0, nf1, ngp, ngm, ngg
                    accepted = True
                    break
            alpha *= 0.5
            if alpha < 1e-9:
                break

        if not accepted:
            if best_state is None:
                return v, it, r_inf, False
            vn0, vn1, nf0, nf1, ngp, ngm, ngg, alpha = best_state
            v[0], v[1] = vn0, vn1
            f0, f1, gp, gm, gg = nf0, nf1, ngp, ngm, ngg

        if not (math.isfinite(f0) and math.isfinite(f1)):
            return v, it, math.nan, False
        r_inf = max(abs(f0), abs(f1))
        if r_inf <= tol_eff and max(abs(alpha * dv0), abs(alpha * dv1)) <= 1e-10:
            return v, it, r_inf, True
        if r_inf <= tol_eff * 1e-1:
            return v, it, r_inf, True

    return v, max_iter, r_inf, (r_inf <= tol_eff)
