#!/usr/bin/env python3
"""Exact Python reference mirror of chan_core.h + real ngspice parity harness.

Matches gearmodkit/rd/s13b_chan_hysteresis/chan_core.h equation-for-equation
for < -200 dB bit-level waveform null verification, and runs real ngspice-42
transient parity on a 600 ohm -> XFMR (Chan B-source) -> 10k ohm circuit at
30 Hz, 100 Hz, and 1 kHz.
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from typing import Any

MU0 = 1.2566370614359172953850573533118e-6  # 4e-7 * pi
M_MAX = 1.0 - 1.0e-12
M_EPS = 1.0e-12
DEFAULT_A_ANHYST = 10.0
MAX_FINITE_B = 0.25 * MU0 * sys.float_info.max
MAX_ITER = 32


@dataclass
class ChanParams:
    Bs: float = 0.75
    Br: float = 0.45
    Hc: float = 4.0
    A: float = 1.2e-4
    Lm: float = 0.085
    Lg: float = 5.0e-6
    N: float = 900.0
    k_minor: float = 20.0
    a_override: float = 0.0

    def __post_init__(self) -> None:
        vals = (self.Bs, self.Br, self.Hc, self.A, self.Lm, self.Lg, self.N, self.k_minor, self.a_override)
        if not all(math.isfinite(float(x)) for x in vals):
            raise ValueError(f"Non-finite ChanParams: {self}")
        if (
            self.Bs <= 0.0
            or self.Hc < 0.0
            or self.A <= 0.0
            or self.Lm <= 0.0
            or self.Lg < 0.0
            or self.N <= 0.0
            or self.k_minor <= 0.0
            or self.a_override < 0.0
        ):
            raise ValueError(f"Out-of-range ChanParams: {self}")
        if self.Hc > 0.0:
            if not (self.Br > 0.0 and self.Br < self.Bs):
                raise ValueError(f"Require 0 < Br < Bs when Hc > 0: {self}")
        else:
            if not (self.Br >= 0.0 and self.Br < self.Bs):
                raise ValueError(f"Require 0 <= Br < Bs when Hc == 0: {self}")
        a_cand = self.a_eff
        na = self.N * self.A
        n2a = self.N * na
        if not (math.isfinite(a_cand) and a_cand > 0.0 and math.isfinite(na) and na > 0.0 and math.isfinite(n2a) and n2a > 0.0):
            raise ValueError(f"Derived overflow/underflow in ChanParams: {self}")
        inv_na = 1.0 / na
        inv_n2a = 1.0 / n2a
        lm_div_n = self.Lm / self.N
        lg_div_mu0 = self.Lg / MU0
        lg_div_mu0n = lg_div_mu0 / self.N
        if not (
            math.isfinite(inv_na) and inv_na > 0.0
            and math.isfinite(inv_n2a) and inv_n2a > 0.0
            and math.isfinite(lm_div_n)
            and math.isfinite(lg_div_mu0)
            and math.isfinite(lg_div_mu0n)
        ):
            raise ValueError(f"Derived scaling overflow/underflow in ChanParams: {self}")
        if self.Hc > 0.0 and not math.isfinite(2.0 * self.k_minor * self.Hc):
            raise ValueError(f"k_minor*Hc overflow in ChanParams: {self}")

    @property
    def a_eff(self) -> float:
        if self.a_override > 0.0:
            return self.a_override
        if self.Hc > 0.0:
            return self.Hc * (self.Bs / self.Br - 1.0)
        return DEFAULT_A_ANHYST


def sowter_line_params() -> ChanParams:
    """Representative synthetic reference specs modeled on a Sowter-class
    600:10k 80% NiFe Permalloy line transformer (not measured from one unit)."""
    return ChanParams(
        Bs=0.75,
        Br=0.45,
        Hc=4.0,
        A=1.2e-4,
        Lm=0.085,
        Lg=5.0e-6,
        N=900.0,
        k_minor=20.0,
        a_override=0.0,
    )


class ChanCore:
    """Exact Python mirror of gmk_rd::ChanCore in chan_core.h."""

    def __init__(self, params: ChanParams | None = None) -> None:
        self.p = params if params is not None else sowter_line_params()
        self.p.__post_init__()
        self.a_eff = self.p.a_eff
        na = self.p.N * self.p.A
        self.inv_NA = 1.0 / na
        self.inv_N2A = 1.0 / (self.p.N * na)
        self.Lm_div_N = self.p.Lm / self.p.N
        self.Lg_div_mu0 = self.p.Lg / MU0
        self.Lg_div_mu0N = self.Lg_div_mu0 / self.p.N
        self.reset()

    def reset(self) -> None:
        self.x_rev = 0.0
        self.m_rev = 0.0
        self.h_rev = 0.0
        self.x_prev = 0.0
        self.m_prev = 0.0
        self.h_prev = 0.0
        self.B_prev = 0.0
        self.lambda_prev = 0.0
        self.dir = 0

    def _normalized_m(self, x: float) -> float:
        if not math.isfinite(x):
            return 0.0
        ax = abs(x)
        a = self.a_eff
        if ax >= 1.0e150 or a >= 1.0e150:
            if ax >= a:
                return math.copysign(1.0 / (1.0 + a / ax), x)
            return (x / a) / (1.0 + ax / a)
        return x / (ax + a)

    def b_upper_major(self, H: float) -> float:
        if not math.isfinite(H):
            return 0.0
        xp = H + self.p.Hc
        m = self._normalized_m(xp) if math.isfinite(xp) else math.copysign(1.0, H)
        out = self.p.Bs * m + MU0 * H
        return out if math.isfinite(out) else 0.0

    def b_lower_major(self, H: float) -> float:
        if not math.isfinite(H):
            return 0.0
        xm = H - self.p.Hc
        m = self._normalized_m(xm) if math.isfinite(xm) else math.copysign(1.0, H)
        out = self.p.Bs * m + MU0 * H
        return out if math.isfinite(out) else 0.0

    def h_asc_major_from_b_core(self, B_core: float) -> float:
        if not math.isfinite(B_core):
            return 0.0
        m = max(-M_MAX, min(M_MAX, B_core / self.p.Bs))
        out = self.a_eff * m / (1.0 - abs(m)) + self.p.Hc
        return out if math.isfinite(out) else 0.0

    def h_desc_major_from_b_core(self, B_core: float) -> float:
        if not math.isfinite(B_core):
            return 0.0
        m = max(-M_MAX, min(M_MAX, B_core / self.p.Bs))
        out = self.a_eff * m / (1.0 - abs(m)) - self.p.Hc
        return out if math.isfinite(out) else 0.0

    def _m_diff(self, x1: float, x2: float) -> float:
        if not (math.isfinite(x1) and math.isfinite(x2)):
            return 0.0
        a = self.a_eff
        if x1 >= 0.0 and x2 >= 0.0:
            if x1 < 1.0e150 and x2 < 1.0e150 and a < 1.0e150:
                return a * (x1 - x2) / ((x1 + a) * (x2 + a))
            hi = max(x1, x2)
            lo = min(x1, x2)
            diff = x1 - x2
            inv_hi = (1.0 / hi) / (1.0 + a / hi) if hi >= a else 1.0 / (hi + a)
            inv_lo = (1.0 / lo) / (1.0 + a / lo) if lo >= a else 1.0 / (lo + a)
            out = (diff * inv_hi) * (a * inv_lo)
            return out if math.isfinite(out) else 0.0
        if x1 <= 0.0 and x2 <= 0.0:
            if x1 > -1.0e150 and x2 > -1.0e150 and a < 1.0e150:
                return a * (x1 - x2) / ((a - x1) * (a - x2))
            a1 = -x1
            a2 = -x2
            hi = max(a1, a2)
            lo = min(a1, a2)
            diff = x1 - x2
            inv_hi = (1.0 / hi) / (1.0 + a / hi) if hi >= a else 1.0 / (hi + a)
            inv_lo = (1.0 / lo) / (1.0 + a / lo) if lo >= a else 1.0 / (lo + a)
            out = (diff * inv_hi) * (a * inv_lo)
            return out if math.isfinite(out) else 0.0
        return self._normalized_m(x1) - self._normalized_m(x2)

    def _phi_and_deriv(self, u: float) -> tuple[float, float]:
        if not math.isfinite(u):
            return 0.0, 0.0
        uu = u if u > 0.0 else 0.0
        t = 1.0 + self.p.k_minor * uu
        if not (math.isfinite(t) and t > 0.0):
            return 0.0, 0.0
        inv = 1.0 / t
        phi = inv * inv
        dp = -2.0 * self.p.k_minor * phi * inv
        dphi = dp if math.isfinite(dp) else 0.0
        return phi, dphi

    def _eval_h_off_x(self, x: float, dir_eff: int, x_rev_eff: float, h_rev_eff: float) -> tuple[float, float]:
        if self.p.Hc <= 0.0:
            return 0.0, 0.0
        if dir_eff > 0:
            phi, dphi = self._phi_and_deriv(self._m_diff(x, x_rev_eff))
            span = self.p.Hc - h_rev_eff
            return self.p.Hc - span * phi, -span * dphi
        if dir_eff < 0:
            phi, dphi = self._phi_and_deriv(self._m_diff(x_rev_eff, x))
            span = h_rev_eff + self.p.Hc
            return -self.p.Hc + span * phi, -span * dphi
        return 0.0, (2.0 * self.p.k_minor * self.p.Hc) if (self.p.Hc > 0.0 and self.p.k_minor > 0.0) else 0.0

    def _select_branch(self, B: float) -> tuple[int, float, float]:
        if B > self.B_prev:
            if self.dir == 1 or self.dir == 0:
                return 1, self.x_rev, self.h_rev
            return 1, self.x_prev, self.h_prev
        if B < self.B_prev:
            if self.dir == -1 or self.dir == 0:
                return -1, self.x_rev, self.h_rev
            return -1, self.x_prev, self.h_prev
        return self.dir, self.x_rev, self.h_rev

    def _anhyst_solve_x(self, B: float) -> float:
        absB = abs(B)
        if absB == 0.0 or not math.isfinite(absB) or absB >= MAX_FINITE_B:
            return 0.0
        a = self.a_eff
        c0 = self.p.Bs + MU0 * a - absB
        cross = 2.0 * math.sqrt(MU0 * a) * math.sqrt(absB)
        disc = math.hypot(c0, cross)
        u = (2.0 * a * absB) / (c0 + disc) if c0 >= 0.0 else (-c0 + disc) / (2.0 * MU0)
        if not math.isfinite(u):
            return 0.0
        return u if B >= 0.0 else -u

    def _solve_core(
        self, B: float, dir_eff: int, x_rev_eff: float, h_rev_eff: float
    ) -> tuple[float, float, float, float, float]:
        if not math.isfinite(B) or abs(B) >= MAX_FINITE_B:
            return 0.0, 0.0, 0.0, 1.0 / MU0, 0.0
        if B == 0.0 and self.dir == 0 and dir_eff == 0:
            h_off0, dh_dm0 = self._eval_h_off_x(0.0, 0, 0.0, 0.0)
            dH_dx0 = (1.0 + dh_dm0 / self.a_eff) if self.a_eff > 0.0 else 1.0
            dB_dx0 = (self.p.Bs / self.a_eff + MU0 * dH_dx0) if self.a_eff > 0.0 else MU0
            slope0 = (dH_dx0 / dB_dx0) if (math.isfinite(dH_dx0) and math.isfinite(dB_dx0) and dB_dx0 > 0.0) else (1.0 / MU0)
            if not (math.isfinite(slope0) and slope0 > 0.0):
                slope0 = 1.0 / MU0
            return 0.0, 0.0, h_off0, slope0, h_off0

        a = self.a_eff
        x = self._anhyst_solve_x(B)
        absB = abs(B)
        hc_b = MU0 * self.p.Hc
        x_lo_guess = self._anhyst_solve_x(B - hc_b) - self.p.Hc
        x_hi_guess = self._anhyst_solve_x(B + hc_b) + self.p.Hc
        lo = min(x_lo_guess, x_hi_guess) - 1.0
        hi = max(x_lo_guess, x_hi_guess) + 1.0
        if not (math.isfinite(x) and math.isfinite(lo) and math.isfinite(hi)):
            return 0.0, 0.0, 0.0, 1.0 / MU0, 0.0
        x = max(lo, min(hi, x))

        tol = 1.0e-14 * (self.p.Bs + absB)
        for _ in range(MAX_ITER):
            den = abs(x) + a
            if not (math.isfinite(den) and den > 0.0):
                m = self._normalized_m(x)
                dm_dx = 0.0
            else:
                inv_den = 1.0 / den
                m = x * inv_den
                dm_dx = a * inv_den * inv_den
            h_off, dh_dm = self._eval_h_off_x(x, dir_eff, x_rev_eff, h_rev_eff)
            g = self.p.Bs * m + MU0 * (x + h_off) - B
            if not math.isfinite(g):
                break
            if g < 0.0:
                lo = x
            else:
                hi = x
            span_lh = hi - lo
            if abs(g) <= tol or (math.isfinite(span_lh) and span_lh <= 1.0e-14 * (1.0 + abs(x))):
                break
            dH_dx = 1.0 + dh_dm * dm_dx
            dg = self.p.Bs * dm_dx + MU0 * dH_dx
            x_next = (x - g / dg) if (math.isfinite(dg) and dg > 0.0) else (lo + 0.5 * span_lh)
            if not (math.isfinite(x_next) and lo < x_next < hi):
                x_next = (lo + 0.5 * span_lh) if math.isfinite(span_lh) else (0.5 * lo + 0.5 * hi)
            if not math.isfinite(x_next):
                break
            x = x_next

        den = abs(x) + a
        if not (math.isfinite(den) and den > 0.0):
            m = self._normalized_m(x)
            dm_dx = 0.0
        else:
            inv_den = 1.0 / den
            m = x * inv_den
            dm_dx = a * inv_den * inv_den
        h_off, dh_dm = self._eval_h_off_x(x, dir_eff, x_rev_eff, h_rev_eff)
        dH_dx = 1.0 + dh_dm * dm_dx
        dB_dx = self.p.Bs * dm_dx + MU0 * dH_dx
        H_cand = x + h_off
        slope_cand = (dH_dx / dB_dx) if (math.isfinite(dH_dx) and math.isfinite(dB_dx) and dB_dx > 0.0) else (1.0 / MU0)
        if not (math.isfinite(H_cand) and math.isfinite(slope_cand) and slope_cand > 0.0):
            return 0.0, 0.0, 0.0, 1.0 / MU0, 0.0
        return x, m, H_cand, slope_cand, h_off

    def eval_H(self, B: float) -> tuple[float, float]:
        if not math.isfinite(B) or abs(B) >= MAX_FINITE_B:
            return 0.0, 1.0 / MU0
        dir_eff, x_rev_eff, h_rev_eff = self._select_branch(B)
        _, _, H, dH_dB, _ = self._solve_core(B, dir_eff, x_rev_eff, h_rev_eff)
        return H, dH_dB

    def eval(self, lam: float) -> tuple[float, float]:
        safe_di = self.inv_N2A * (self.p.Lm / MU0 + self.Lg_div_mu0)
        safe_di_out = safe_di if (math.isfinite(safe_di) and safe_di > 0.0) else 0.0
        if not math.isfinite(lam):
            return 0.0, safe_di_out
        B = lam * self.inv_NA
        if not math.isfinite(B) or abs(B) >= MAX_FINITE_B:
            return 0.0, safe_di_out
        H, dH_dB = self.eval_H(B)
        i_val = self.Lm_div_N * H + self.Lg_div_mu0N * B
        di_dlam = self.inv_N2A * (self.p.Lm * dH_dB + self.Lg_div_mu0)
        if not (math.isfinite(i_val) and math.isfinite(di_dlam) and di_dlam > 0.0):
            return 0.0, safe_di_out
        return i_val, di_dlam

    def commit(self, lam: float) -> None:
        if not math.isfinite(lam):
            return
        B = lam * self.inv_NA
        if not math.isfinite(B) or abs(B) >= MAX_FINITE_B:
            return
        dir_eff, x_rev_eff, h_rev_eff = self._select_branch(B)
        x_new, m_new, H_new, dH_dB_new, h_off_new = self._solve_core(B, dir_eff, x_rev_eff, h_rev_eff)
        if not (
            math.isfinite(x_new) and math.isfinite(m_new) and math.isfinite(h_off_new)
            and math.isfinite(H_new) and math.isfinite(dH_dB_new)
        ):
            return
        dm = self._m_diff(x_new, self.x_prev)
        if not math.isfinite(dm):
            return
        if dm > M_EPS:
            if self.dir != 1:
                self.x_rev = 0.0 if self.dir == 0 else self.x_prev
                self.m_rev = 0.0 if self.dir == 0 else self.m_prev
                self.h_rev = 0.0 if self.dir == 0 else self.h_prev
                self.dir = 1
            self.x_prev = x_new
            self.m_prev = m_new
            self.h_prev = h_off_new
            self.B_prev = B
            self.lambda_prev = lam
        elif dm < -M_EPS:
            if self.dir != -1:
                self.x_rev = 0.0 if self.dir == 0 else self.x_prev
                self.m_rev = 0.0 if self.dir == 0 else self.m_prev
                self.h_rev = 0.0 if self.dir == 0 else self.h_prev
                self.dir = -1
            self.x_prev = x_new
            self.m_prev = m_new
            self.h_prev = h_off_new
            self.B_prev = B
            self.lambda_prev = lam


def _loop_area_h_db(h_pts: list[float], b_pts: list[float]) -> float:
    """Trapezoidal integral oint H dB (positive for passive CCW loop)."""
    area = 0.0
    n = len(h_pts)
    for k in range(n - 1):
        area += 0.5 * (h_pts[k] + h_pts[k + 1]) * (b_pts[k + 1] - b_pts[k])
    return area


def _zero_crossing_interp(xs: list[float], ys: list[float]) -> list[float]:
    """Return all x values where y crosses 0 (linear interpolation)."""
    out: list[float] = []
    for k in range(len(xs) - 1):
        y0, y1 = ys[k], ys[k + 1]
        if y0 == 0.0:
            out.append(xs[k])
        elif (y0 < 0.0 and y1 > 0.0) or (y0 > 0.0 and y1 < 0.0):
            t = -y0 / (y1 - y0)
            out.append(xs[k] + t * (xs[k + 1] - xs[k]))
    return out


def measure_major_loop(params: ChanParams, h_peak_mult: float = 60.0, steps_per_quarter: int = 400) -> dict[str, float]:
    core_p = ChanParams(
        Bs=params.Bs, Br=params.Br, Hc=params.Hc,
        A=params.A, Lm=params.Lm, Lg=0.0, N=params.N,
        k_minor=params.k_minor, a_override=params.a_override,
    )
    core = ChanCore(core_p)
    h_peak = max(h_peak_mult * max(params.Hc, 1.0), 10.0 * core_p.a_eff)
    b_peak = core.b_lower_major(h_peak)
    # 1 warmup cycle + 1 measured cycle
    total = 4 * steps_per_quarter
    h_pts: list[float] = []
    b_pts: list[float] = []
    na = core_p.N * core_p.A
    for cyc in range(2):
        if cyc == 1:
            h_pts.clear()
            b_pts.clear()
        for s in range(total + 1):
            b = b_peak * math.sin(2.0 * math.pi * s / total)
            lam = b * na
            h, _ = core.eval_H(b)
            core.commit(lam)
            if cyc == 1:
                h_pts.append(h)
                b_pts.append(b)
    b_at_h0 = _zero_crossing_interp(b_pts, h_pts)
    h_at_b0 = _zero_crossing_interp(h_pts, b_pts)
    return {
        "Br_pos": max(b_at_h0),
        "Br_neg": min(b_at_h0),
        "Hc_pos": max(h_at_b0),
        "Hc_neg": min(h_at_b0),
        "loop_area": _loop_area_h_db(h_pts, b_pts),
        "b_peak": b_peak,
    }


def measure_minor_loop(
    params: ChanParams,
    b_peak: float,
    n_cycles: int = 20,
    steps_per_cycle: int = 256,
) -> dict[str, float]:
    core = ChanCore(params)
    na = params.N * params.A
    h_last: list[float] = []
    b_last: list[float] = []
    max_viol = 0.0
    mean_h_mid = 0.0
    mean_h_end = 0.0
    mid_cyc = n_cycles // 2
    for cyc in range(n_cycles):
        h_cyc: list[float] = []
        b_cyc: list[float] = []
        for s in range(steps_per_cycle + 1):
            b = b_peak * math.sin(2.0 * math.pi * s / steps_per_cycle)
            lam = b * na
            h, _ = core.eval_H(b)
            core.commit(lam)
            b_core = b - MU0 * h
            h_hi = core.h_asc_major_from_b_core(b_core)
            h_lo = core.h_desc_major_from_b_core(b_core)
            if h > h_hi:
                max_viol = max(max_viol, h - h_hi)
            if h < h_lo:
                max_viol = max(max_viol, h_lo - h)
            h_cyc.append(h)
            b_cyc.append(b)
        if cyc == mid_cyc:
            mean_h_mid = sum(h_cyc[:-1]) / steps_per_cycle
        if cyc == n_cycles - 1:
            mean_h_end = sum(h_cyc[:-1]) / steps_per_cycle
            h_last = h_cyc
            b_last = b_cyc
    return {
        "loop_area": _loop_area_h_db(h_last, b_last),
        "max_major_violation": max_viol,
        "dc_ratchet": abs(mean_h_end - mean_h_mid),
    }


def generate_parity_waveform(params: ChanParams) -> list[tuple[float, float, float]]:
    """Deterministic multi-amplitude excitation matching bench_s13b_chan.cpp dump_wave."""
    core = ChanCore(params)
    na = params.N * params.A
    out: list[tuple[float, float, float]] = []
    n_samples = 512
    for k in range(n_samples):
        env = 0.25 + 0.70 * math.sin(math.pi * k / float(n_samples - 1))
        b = env * params.Bs * math.sin(2.0 * math.pi * 6.0 * k / float(n_samples))
        lam = b * na
        i_val, di_dlam = core.eval(lam)
        core.commit(lam)
        out.append((lam, i_val, di_dlam))
    return out


# ----------------------------------------------------------------------
# Real ngspice-42 transient parity harness (600 ohm -> XFMR -> 10k ohm)
# ----------------------------------------------------------------------
def _solve_xfmr_trap(
    params: ChanParams,
    freq: float,
    v_pk: float,
    r_src: float,
    r_load: float,
    dt: float,
    t_stop: float,
    hysteretic_mode: str = "reversal",
    v_sw: float = 0.05,
) -> tuple[list[float], list[float], list[float], list[float]]:
    """Implicit trapezoidal solver for Rsrc -> (ChanCore || Rload) with ideal 1:1 XFMR.

    Circuit equation:
      v_pri = d(lambda)/dt
      (v_src - v_pri) / R_src = i_mag(lambda, v_pri) + v_pri / R_load
      => v_pri = (v_src / R_src - i_mag) / G_eq,  where G_eq = 1/R_src + 1/R_load
      Trapezoidal step:
        lambda_n - lambda_{n-1} = 0.5 * dt * (v_pri_n + v_pri_{n-1})
    """
    if not all(math.isfinite(float(x)) for x in (freq, v_pk, r_src, r_load, dt, t_stop, v_sw)):
        raise ValueError("Non-finite argument to _solve_xfmr_trap")
    if freq <= 0.0 or r_src <= 0.0 or r_load <= 0.0 or dt <= 0.0 or t_stop <= 0.0 or v_sw <= 0.0:
        raise ValueError("Non-positive argument to _solve_xfmr_trap")
    g_eq = 1.0 / r_src + 1.0 / r_load
    if not (math.isfinite(g_eq) and g_eq > 0.0):
        raise ValueError("Invalid g_eq in _solve_xfmr_trap")
    core = ChanCore(params)
    if hysteretic_mode == "anhyst":
        p_anh = ChanParams(
            Bs=params.Bs, Br=params.Br, Hc=0.0,
            A=params.A, Lm=params.Lm, Lg=params.Lg, N=params.N,
            k_minor=params.k_minor, a_override=params.a_eff,
        )
        core = ChanCore(p_anh)

    na = params.N * params.A
    a_eff = params.a_eff
    lm_div_n = params.Lm / params.N
    lg_div_mu0n = params.Lg / (MU0 * params.N)
    inv_na = 1.0 / na

    def _i_mag_smooth(lam_v: float, v_pri: float) -> tuple[float, float, float]:
        """Exact closed-form anhysteretic + smooth Hc*tanh(v_pri/v_sw) matching ngspice B_mag."""
        if not (math.isfinite(lam_v) and math.isfinite(v_pri)):
            return 0.0, 0.0, 0.0
        B = lam_v * inv_na
        if not math.isfinite(B) or abs(B) >= MAX_FINITE_B:
            return 0.0, 0.0, 0.0
        absB = abs(B)
        if absB == 0.0:
            x = 0.0
            dx_dB = a_eff / (params.Bs + MU0 * a_eff)
        else:
            c0 = params.Bs + MU0 * a_eff - absB
            cross = 2.0 * math.sqrt(MU0 * a_eff) * math.sqrt(absB)
            disc = math.hypot(c0, cross)
            u = (2.0 * a_eff * absB) / (c0 + disc) if c0 >= 0.0 else (-c0 + disc) / (2.0 * MU0)
            if not math.isfinite(u):
                return 0.0, 0.0, 0.0
            x = u if B >= 0.0 else -u
            den = abs(x) + a_eff
            if math.isfinite(den) and den > 0.0:
                dm_dx = a_eff / (den * den)
                dx_dB = 1.0 / (params.Bs * dm_dx + MU0)
            else:
                dx_dB = 1.0 / MU0
        if hysteretic_mode == "smooth" and params.Hc > 0.0:
            th = math.tanh(v_pri / v_sw)
            h_off = params.Hc * th
            dh_dv = (params.Hc / v_sw) * (1.0 - th * th)
        else:
            h_off = 0.0
            dh_dv = 0.0
        i_val = lm_div_n * (x + h_off) + lg_div_mu0n * B
        di_dlam = (lm_div_n * dx_dB + lg_div_mu0n) * inv_na
        di_dv = lm_div_n * dh_dv
        if not (math.isfinite(i_val) and math.isfinite(di_dlam) and math.isfinite(di_dv)):
            return 0.0, 0.0, 0.0
        return i_val, di_dlam, di_dv

    n_steps = int(round(t_stop / dt))
    ts = [0.0]
    v_secs = [0.0]
    i_mags = [0.0]
    lams = [0.0]
    lam_prev = 0.0
    v_prev = 0.0
    i_prev = 0.0
    omega = 2.0 * math.pi * freq

    for n in range(1, n_steps + 1):
        t = n * dt
        v_src = v_pk * math.sin(omega * t)
        lam = lam_prev + dt * v_prev
        for _ in range(24):
            v_pri = (2.0 / dt) * (lam - lam_prev) - v_prev
            if hysteretic_mode in ("anhyst", "smooth"):
                i_m, di_dl, di_dv = _i_mag_smooth(lam, v_pri)
                res = g_eq * v_pri + i_m - v_src / r_src
                jac = (g_eq + di_dv) * (2.0 / dt) + di_dl
            else:
                i_m, di_dl = core.eval(lam)
                res = g_eq * v_pri + i_m - v_src / r_src
                jac = g_eq * (2.0 / dt) + di_dl
            if not (math.isfinite(res) and math.isfinite(jac) and jac > 0.0):
                break
            step = res / jac
            if not math.isfinite(step):
                break
            lam -= step
            if abs(step) <= 1.0e-15 * (1.0 + abs(lam)):
                break
        v_pri = (2.0 / dt) * (lam - lam_prev) - v_prev
        if hysteretic_mode in ("anhyst", "smooth"):
            i_m, _, _ = _i_mag_smooth(lam, v_pri)
        else:
            i_m, _ = core.eval(lam)
            core.commit(lam)
        ts.append(t)
        v_secs.append(v_pri)
        i_mags.append(i_m)
        lams.append(lam)
        lam_prev = lam
        v_prev = v_pri
        i_prev = i_m
    _ = i_prev
    return ts, v_secs, i_mags, lams


def _run_ngspice_xfmr(
    params: ChanParams,
    freq: float,
    v_pk: float,
    r_src: float,
    r_load: float,
    dt: float,
    t_stop: float,
    hysteretic: bool,
    v_sw: float = 0.05,
) -> tuple[int, list[float], list[float], list[float], list[float], str]:
    ngspice = shutil.which("ngspice")
    if ngspice is None:
        return 127, [], [], [], [], "ngspice not found"

    a_eff = params.a_eff
    na = params.N * params.A
    lm_div_n = params.Lm / params.N
    lg_div_mu0n = params.Lg / (MU0 * params.N)

    # Exact closed-form anhysteretic Chan flux law B -> x(B), cancellation-free for all B
    b_expr = f"(V(lam)/{na:.17g})"
    ab_expr = f"abs({b_expr})"
    c0_expr = f"({params.Bs:.17g}+{MU0 * a_eff:.17g}-{ab_expr})"
    disc_expr = f"sqrt({c0_expr}*{c0_expr}+{4.0 * MU0 * a_eff:.17g}*{ab_expr})"
    u_expr = f"(({c0_expr}>=0)?(2*{a_eff:.17g}*{ab_expr}/({c0_expr}+{disc_expr})):((-{c0_expr}+{disc_expr})/{2.0 * MU0:.17g}))"
    x_expr = f"((({b_expr}>=0)?1:-1)*{u_expr})"
    h_term = f"({x_expr}+{params.Hc:.17g}*tanh(V(pri)/{v_sw:.17g}))" if hysteretic else x_expr
    i_expr = f"({lm_div_n:.17g}*{h_term}+{lg_div_mu0n:.17g}*{b_expr})"

    with tempfile.TemporaryDirectory(prefix="s13b_ng_") as td:
        cir_path = os.path.join(td, "xfmr.cir")
        out_path = os.path.join(td, "xfmr.dat")
        netlist = f"""* S13b Chan XFMR parity test ({freq} Hz, hysteretic={int(hysteretic)})
.options method=trap reltol=1e-7 abstol=1e-12 vntol=1e-9 itl4=80
Vsrc src 0 SIN(0 {v_pk:.17g} {freq:.17g} 0 0)
Rsrc src pri {r_src:.17g}
* Ideal 1:1 transformer coupling to 10k load (v_sec = v_pri, i_pri = i_sec)
Esec sec 0 pri 0 1.0
Vsec_s sec sec_l 0
Rload sec_l 0 {r_load:.17g}
Fpri pri 0 Vsec_s 1.0
* Flux-linkage integrator: d(lam)/dt = V(pri)
Bglam 0 lam I=V(pri)
Clam lam 0 1
Rlam lam 0 1e12
* Chan core magnetizing branch (0V sense source for exact I(Vmag_s) readback)
Vmag_s pri pri_m 0
Bmag pri_m 0 I={i_expr}
.tran {dt:.17g} {t_stop:.17g} 0 {dt:.17g} uic
.control
run
wrdata {out_path} V(sec) I(Vmag_s) V(lam)
quit
.endc
.end
"""
        with open(cir_path, "w", encoding="utf-8") as fh:
            fh.write(netlist)
        proc = subprocess.run([ngspice, "-b", cir_path], capture_output=True, text=True, check=False)
        if proc.returncode != 0 or not os.path.isfile(out_path):
            return proc.returncode or 1, [], [], [], [], proc.stdout + "\n" + proc.stderr

        ts: list[float] = []
        v_secs: list[float] = []
        i_mags: list[float] = []
        lams: list[float] = []
        with open(out_path, "r", encoding="utf-8") as fh:
            for line in fh:
                parts = line.strip().split()
                if len(parts) >= 6:
                    # wrdata repeats time column for each vector: t v(sec) t i(bmag) t v(lam)
                    ts.append(float(parts[0]))
                    v_secs.append(float(parts[1]))
                    i_mags.append(float(parts[3]))
                    lams.append(float(parts[5]))
        return 0, ts, v_secs, i_mags, lams, proc.stderr


def _interp_linear(ts_src: list[float], ys_src: list[float], ts_dst: list[float]) -> list[float]:
    out: list[float] = []
    j = 0
    n = len(ts_src)
    for t in ts_dst:
        while j + 1 < n and ts_src[j + 1] < t:
            j += 1
        if j + 1 >= n:
            out.append(ys_src[-1])
        else:
            t0, t1 = ts_src[j], ts_src[j + 1]
            if t1 == t0:
                out.append(ys_src[j])
            else:
                alpha = (t - t0) / (t1 - t0)
                out.append(ys_src[j] + alpha * (ys_src[j + 1] - ys_src[j]))
    return out


def _rms_err_db(ref: list[float], test: list[float]) -> tuple[float, float]:
    err_sq = 0.0
    ref_sq = 0.0
    max_abs = 0.0
    for r, x in zip(ref, test):
        d = x - r
        err_sq += d * d
        ref_sq += r * r
        if abs(d) > max_abs:
            max_abs = abs(d)
    rms_err = math.sqrt(err_sq / max(len(ref), 1))
    rms_ref = math.sqrt(ref_sq / max(len(ref), 1))
    db = -math.inf if rms_err == 0.0 else 20.0 * math.log10(rms_err / max(rms_ref, 1e-30))
    return max_abs, db


def run_ngspice_parity_suite() -> dict[str, Any]:
    params = sowter_line_params()
    r_src = 600.0
    r_load = 10000.0
    v_pk = 14.142135623730951  # 10 Vrms (+22 dBu)
    v_sw = 0.05
    na = params.N * params.A

    results: dict[str, Any] = {"anhysteretic": {}, "hysteretic": {}}
    for freq in (30.0, 100.0, 1000.0):
        key = f"{int(freq)}Hz"
        period = 1.0 / freq
        steps_per_cyc = 400
        n_cycles = 3
        dt = period / steps_per_cyc
        t_stop = n_cycles * period

        # 1. Exact anhysteretic ODE parity (Hc = 0, fixed a_eff)
        p_anh = ChanParams(
            Bs=params.Bs, Br=params.Br, Hc=0.0,
            A=params.A, Lm=params.Lm, Lg=params.Lg, N=params.N,
            k_minor=params.k_minor, a_override=params.a_eff,
        )
        ts_py, vs_py, im_py, _ = _solve_xfmr_trap(p_anh, freq, v_pk, r_src, r_load, dt, t_stop, hysteretic_mode="anhyst")
        rc, ts_ng, vs_ng, im_ng, _, _ = _run_ngspice_xfmr(p_anh, freq, v_pk, r_src, r_load, dt, t_stop, hysteretic=False)
        if rc == 0:
            vs_py_i = _interp_linear(ts_py, vs_py, ts_ng)
            im_py_i = _interp_linear(ts_py, im_py, ts_ng)
            # Compare last cycle (steady state)
            t_cut = (n_cycles - 1) * period
            idx = [k for k, t in enumerate(ts_ng) if t >= t_cut]
            v_max, v_db = _rms_err_db([vs_ng[k] for k in idx], [vs_py_i[k] for k in idx])
            i_max, i_db = _rms_err_db([im_ng[k] for k in idx], [im_py_i[k] for k in idx])
            results["anhysteretic"][key] = {
                "ngspice_rc": rc,
                "max_abs_v": v_max,
                "rms_db": v_db,
                "max_abs_i_mag": i_max,
                "i_mag_rms_db": i_db,
                "n_pts": len(idx),
            }
        else:
            results["anhysteretic"][key] = {"ngspice_rc": rc, "rms_db": 0.0}

        # 2. Hysteretic Chan parity (reversal-memory ChanCore vs ngspice smooth B+/B- B_mag)
        ts_ch, vs_ch, im_ch, lam_ch = _solve_xfmr_trap(params, freq, v_pk, r_src, r_load, dt, t_stop, hysteretic_mode="reversal")
        rc_h, ts_ngh, vs_ngh, im_ngh, lam_ngh, _ = _run_ngspice_xfmr(
            params, freq, v_pk, r_src, r_load, dt, t_stop, hysteretic=True, v_sw=v_sw
        )
        if rc_h == 0:
            vs_ch_i = _interp_linear(ts_ch, vs_ch, ts_ngh)
            im_ch_i = _interp_linear(ts_ch, im_ch, ts_ngh)
            lam_ch_i = _interp_linear(ts_ch, lam_ch, ts_ngh)
            t_cut = (n_cycles - 1) * period
            idx = [k for k, t in enumerate(ts_ngh) if t >= t_cut]
            v_max, v_db = _rms_err_db([vs_ngh[k] for k in idx], [vs_ch_i[k] for k in idx])
            i_max, i_db = _rms_err_db([im_ngh[k] for k in idx], [im_ch_i[k] for k in idx])
            # Also report solver-vs-solver parity when Python uses the identical smooth law
            ts_sm, vs_sm, _, _ = _solve_xfmr_trap(params, freq, v_pk, r_src, r_load, dt, t_stop, hysteretic_mode="smooth", v_sw=v_sw)
            vs_sm_i = _interp_linear(ts_sm, vs_sm, ts_ngh)
            _, smooth_v_db = _rms_err_db([vs_ngh[k] for k in idx], [vs_sm_i[k] for k in idx])
            # Loop areas (oint i dlambda) in last cycle
            area_ch = _loop_area_h_db([im_ch_i[k] for k in idx], [lam_ch_i[k] for k in idx]) / (na * params.Lm / params.N)
            area_ng = _loop_area_h_db([im_ngh[k] for k in idx], [lam_ngh[k] for k in idx]) / (na * params.Lm / params.N)
            results["hysteretic"][key] = {
                "ngspice_rc": rc_h,
                "max_abs_v": v_max,
                "rms_db": v_db,
                "max_abs_i_mag": i_max,
                "i_mag_rms_db": i_db,
                "smooth_macro_v_rms_db": smooth_v_db,
                "loop_area_chan": area_ch,
                "loop_area_ngspice": area_ng,
                "n_pts": len(idx),
            }
        else:
            results["hysteretic"][key] = {"ngspice_rc": rc_h, "rms_db": 0.0, "loop_area_chan": 0.0, "loop_area_ngspice": 0.0}

    return results


if __name__ == "__main__":
    import json

    print(json.dumps(run_ngspice_parity_suite(), indent=2, sort_keys=True))
