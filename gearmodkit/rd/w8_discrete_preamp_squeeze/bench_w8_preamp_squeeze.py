#!/usr/bin/env python3
"""W8-T4: Interleaved A/B CPU squeeze benchmark for discrete_preamp (E-10, NV=18/col20).

Emits discrete_preamp into a temporary directory, patches an isolated temp copy
of gmk_dk_runtime.h (never modifies gearmodkit/kit/*), compiles with
-O3 -Wall -Wextra -Werror (both -march=native and -mavx2 -mfma), and runs
interleaved 5-trial A/B benchmarks comparing:
  - base_unmod      : unmodified gmk_dk_runtime.h
  - col20           : PR #126 (s11a) AVX2 col20 baseline
  - w1_avx2_bjt     : col20 + SoA-prepacked full AVX2 batched BJT/diode eval
  - w2_chord_newton : col20 + selective Jacobian reuse with strict residual-drop guard
  - w3_schur_s13a   : read-only s13a Schur-complement block solver (B=64)
  - combined        : col20 + w1_avx2_bjt + block-only Jf copy + no-memset solve + threshold pivot

Also supports --sanitizer (ASan/UBSan/LSan) and --mutate (Gate 3 mutation kills).
Stdlib-only. Never writes binaries or temp artifacts into the repo.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
GMK_PY = REPO / "gearmodkit" / "kit" / "tools" / "gmk.py"
RUNTIME_H = REPO / "gearmodkit" / "kit" / "templates" / "gmk_dk_runtime.h"
S13A_DIR = REPO / "gearmodkit" / "rd" / "s13a_schur_complement"
S11A_DIR = REPO / "gearmodkit" / "rd" / "s11a_discrete_preamp_cpu"

# Import s11a col20 helper read-only
sys.path.insert(0, str(S11A_DIR))
import bench_s11a_discrete_preamp as s11a  # noqa: E402

SOA_BJT_CODE = r"""
struct SoaBjtDiode {
    bool active = false;
    int nDio = 0, nBjt = 0;
    int dK[8]{}, bK[8]{};
    alignas(32) double dIS[8]{}, dInvNvt[8]{};
    alignas(32) double bIS[8]{}, bISE[8]{}, bISC[8]{};
    alignas(32) double bc0[8]{}, bc1[8]{}, bc2[8]{}, bc3[8]{};
    alignas(32) double bc4[8]{}, bc5[8]{}, bc6[8]{}, bc7[8]{};
    alignas(32) double bc8[8]{}, bc9[8]{};
};

GMK_AVX2_FN inline void fastBjtDiodeSoa_avx2(
    const SoaBjtDiode& s,
    const double* __restrict vv,
    double* __restrict outI,
    double* __restrict outJo, int nv,
    double gmin) noexcept {
    const __m256d vGmin = _mm256_set1_pd(gmin);
    const __m256d vOne  = _mm256_set1_pd(1.0);
    const __m256d vTwo  = _mm256_set1_pd(2.0);
    const __m256d vFour = _mm256_set1_pd(4.0);
    const __m256d vTiny = _mm256_set1_pd(1e-30);
    const __m256d vDenMin = _mm256_set1_pd(1e-12);
    const __m256d vZero = _mm256_setzero_pd();
    const __m256d vSignMask = _mm256_set1_pd(-0.0);

    // Diodes: 4-wide AVX2 with unaligned loads/stores
    for (int d0 = 0; d0 < s.nDio; d0 += 4) {
        const int cnt = (s.nDio - d0 >= 4) ? 4 : (s.nDio - d0);
        double va[4] = {0.0, 0.0, 0.0, 0.0};
        for (int b = 0; b < cnt; ++b) va[b] = vv[s.dK[d0 + b]];
        const __m256d vV = _mm256_loadu_pd(va);
        const __m256d vIS = _mm256_loadu_pd(s.dIS + d0);
        const __m256d vIN = _mm256_loadu_pd(s.dInvNvt + d0);
        const __m256d vE = fastExpCutoff4Avx2(_mm256_mul_pd(vV, vIN));
        const __m256d vI = _mm256_fmadd_pd(vIS, _mm256_sub_pd(vE, vOne), _mm256_mul_pd(vGmin, vV));
        double oi[4];
        _mm256_storeu_pd(oi, vI);
        if (outJo) {
            const __m256d vG = _mm256_fmadd_pd(_mm256_mul_pd(vIS, vE), vIN, vGmin);
            double og[4];
            _mm256_storeu_pd(og, vG);
            for (int b = 0; b < cnt; ++b) {
                const int k = s.dK[d0 + b];
                outI[k] = oi[b];
                outJo[k * nv + k] = og[b];
            }
        } else {
            for (int b = 0; b < cnt; ++b) outI[s.dK[d0 + b]] = oi[b];
        }
    }

    // BJTs: SoA-prepacked 4-wide AVX2 Ebers-Moll + Jacobian with unaligned loads/stores
    for (int b0 = 0; b0 < s.nBjt; b0 += 4) {
        const int cnt = (s.nBjt - b0 >= 4) ? 4 : (s.nBjt - b0);
        double vbe_a[4] = {0.0, 0.0, 0.0, 0.0};
        double vbc_a[4] = {0.0, 0.0, 0.0, 0.0};
        for (int b = 0; b < cnt; ++b) {
            const int k = s.bK[b0 + b];
            vbe_a[b] = vv[k];
            vbc_a[b] = vv[k + 1];
        }
        const __m256d vbe = _mm256_loadu_pd(vbe_a);
        const __m256d vbc = _mm256_loadu_pd(vbc_a);
        const __m256d vIS = _mm256_loadu_pd(s.bIS + b0);
        const __m256d vISE = _mm256_loadu_pd(s.bISE + b0);
        const __m256d vISC = _mm256_loadu_pd(s.bISC + b0);
        const __m256d vc0 = _mm256_loadu_pd(s.bc0 + b0);
        const __m256d vc1 = _mm256_loadu_pd(s.bc1 + b0);
        const __m256d vc2 = _mm256_loadu_pd(s.bc2 + b0);
        const __m256d vc3 = _mm256_loadu_pd(s.bc3 + b0);
        const __m256d vc4 = _mm256_loadu_pd(s.bc4 + b0);
        const __m256d vc5 = _mm256_loadu_pd(s.bc5 + b0);
        const __m256d vc6 = _mm256_loadu_pd(s.bc6 + b0);
        const __m256d vc7 = _mm256_loadu_pd(s.bc7 + b0);
        const __m256d vc8 = _mm256_loadu_pd(s.bc8 + b0);
        const __m256d vc9 = _mm256_loadu_pd(s.bc9 + b0);

        const __m256d ef  = fastExpCutoff4Avx2(_mm256_mul_pd(vbe, vc0));
        const __m256d er_ = fastExpCutoff4Avx2(_mm256_mul_pd(vbc, vc1));
        const __m256d enf = fastExpCutoff4Avx2(_mm256_mul_pd(vbe, vc2));
        const __m256d enr = fastExpCutoff4Avx2(_mm256_mul_pd(vbc, vc3));

        const __m256d cbe  = _mm256_fmadd_pd(vIS, _mm256_sub_pd(ef, vOne), _mm256_mul_pd(vGmin, vbe));
        const __m256d cbc  = _mm256_fmadd_pd(vIS, _mm256_sub_pd(er_, vOne), _mm256_mul_pd(vGmin, vbc));
        const __m256d cben = _mm256_mul_pd(vISE, _mm256_sub_pd(enf, vOne));
        const __m256d cbcn = _mm256_mul_pd(vISC, _mm256_sub_pd(enr, vOne));

        __m256d den = _mm256_fnmadd_pd(vc7, vbe, _mm256_fnmadd_pd(vc6, vbc, vOne));
        const __m256d absDen = _mm256_andnot_pd(vSignMask, den);
        const __m256d smallDen = _mm256_cmp_pd(absDen, vDenMin, _CMP_LT_OQ);
        const __m256d clampDen = _mm256_blendv_pd(
            _mm256_sub_pd(vZero, vDenMin), vDenMin,
            _mm256_cmp_pd(den, vZero, _CMP_GE_OQ));
        den = _mm256_blendv_pd(den, clampDen, smallDen);

        const __m256d q2  = _mm256_fmadd_pd(vc8, cbe, _mm256_mul_pd(vc9, cbc));
        const __m256d arg = _mm256_max_pd(_mm256_fmadd_pd(vFour, q2, vOne), vTiny);
        const __m256d sq  = _mm256_sqrt_pd(arg);
        const __m256d invDen = _mm256_div_pd(vOne, den);
        const __m256d invOp  = _mm256_div_pd(vOne, _mm256_add_pd(vOne, sq));
        const __m256d iqb = _mm256_mul_pd(_mm256_mul_pd(vTwo, den), invOp);
        const __m256d it  = _mm256_mul_pd(_mm256_sub_pd(cbe, cbc), iqb);

        const __m256d i0 = _mm256_sub_pd(_mm256_fnmadd_pd(cbc, vc5, it), cbcn);
        const __m256d i1 = _mm256_add_pd(_mm256_fmadd_pd(cbe, vc4, cben), _mm256_fmadd_pd(cbc, vc5, cbcn));
        double oi0[4], oi1[4];
        _mm256_storeu_pd(oi0, i0);
        _mm256_storeu_pd(oi1, i1);

        if (outJo) {
            const __m256d gbe  = _mm256_fmadd_pd(_mm256_mul_pd(vIS, ef), vc0, vGmin);
            const __m256d gbc  = _mm256_fmadd_pd(_mm256_mul_pd(vIS, er_), vc1, vGmin);
            const __m256d gben = _mm256_mul_pd(_mm256_mul_pd(vISE, enf), vc2);
            const __m256d gbcn = _mm256_mul_pd(_mm256_mul_pd(vISC, enr), vc3);
            const __m256d posArg = _mm256_cmp_pd(arg, vTiny, _CMP_GT_OQ);
            const __m256d dsqInvOp = _mm256_and_pd(posArg, _mm256_div_pd(vTwo, _mm256_add_pd(sq, arg)));
            const __m256d idqbe = _mm256_fmadd_pd(invDen, vc7, _mm256_mul_pd(dsqInvOp, _mm256_mul_pd(vc8, gbe)));
            const __m256d idqbc = _mm256_fmadd_pd(invDen, vc6, _mm256_mul_pd(dsqInvOp, _mm256_mul_pd(vc9, gbc)));
            const __m256d j00 = _mm256_fnmadd_pd(it, idqbe, _mm256_mul_pd(gbe, iqb));
            const __m256d j01 = _mm256_sub_pd(
                _mm256_fnmadd_pd(it, idqbc, _mm256_fnmadd_pd(gbc, iqb, _mm256_mul_pd(_mm256_sub_pd(vZero, gbc), vc5))),
                gbcn);
            const __m256d j10 = _mm256_fmadd_pd(gbe, vc4, gben);
            const __m256d j11 = _mm256_fmadd_pd(gbc, vc5, gbcn);
            double oj00[4], oj01[4], oj10[4], oj11[4];
            _mm256_storeu_pd(oj00, j00);
            _mm256_storeu_pd(oj01, j01);
            _mm256_storeu_pd(oj10, j10);
            _mm256_storeu_pd(oj11, j11);
            for (int b = 0; b < cnt; ++b) {
                const int k = s.bK[b0 + b];
                outI[k] = oi0[b];
                outI[k + 1] = oi1[b];
                outJo[k * nv + k] = oj00[b];
                outJo[k * nv + k + 1] = oj01[b];
                outJo[(k + 1) * nv + k] = oj10[b];
                outJo[(k + 1) * nv + k + 1] = oj11[b];
            }
        } else {
            for (int b = 0; b < cnt; ++b) {
                const int k = s.bK[b0 + b];
                outI[k] = oi0[b];
                outI[k + 1] = oi1[b];
            }
        }
    }
}
"""


def apply_soa_bjt(rt: str, mutate_bjt_sign: bool = False) -> str:
    code = SOA_BJT_CODE
    if mutate_bjt_sign:
        old_line = "const __m256d it  = _mm256_mul_pd(_mm256_sub_pd(cbe, cbc), iqb);"
        new_line = "const __m256d it  = _mm256_mul_pd(_mm256_add_pd(cbe, cbc), iqb);"
        assert old_line in code
        code = code.replace(old_line, new_line, 1)
    rt = rt.replace(
        "GMK_AVX2_FN inline void stereoPinAvx2(",
        code + "\nGMK_AVX2_FN inline void stereoPinAvx2(",
        1,
    )
    rt = rt.replace(
        "bool hasKmT20 = false;",
        "bool hasKmT20 = false;\n    SoaBjtDiode soaBjt{};",
        1,
    )
    rt = rt.replace(
        "hasKmT20 = true;\n        }",
        """hasKmT20 = true;
        }
        soaBjt = SoaBjtDiode{};
        if (hasAvx2 && !dev.empty() && dev.size() <= 16) {
            bool ok = true;
            const double invVt = 1.0 / VT;
            for (const auto& d : dev) {
                if (d.kind == 0 && d.p[3] == 0.0 && soaBjt.nDio < 8) {
                    const int idx = soaBjt.nDio++;
                    soaBjt.dK[idx] = d.k;
                    soaBjt.dIS[idx] = d.p[0];
                    soaBjt.dInvNvt[idx] = invVt / d.p[1];
                } else if (d.kind == 1 && d.p[13] == 0.5 && d.p[17] == 0.0 &&
                           d.p[9] != 0.0 && d.p[11] != 0.0 && soaBjt.nBjt < 8) {
                    const int idx = soaBjt.nBjt++;
                    soaBjt.bK[idx] = d.k;
                    soaBjt.bIS[idx] = d.p[0];
                    soaBjt.bISE[idx] = d.p[9];
                    soaBjt.bISC[idx] = d.p[11];
                    soaBjt.bc0[idx] = d.c[0]; soaBjt.bc1[idx] = d.c[1];
                    soaBjt.bc2[idx] = d.c[2]; soaBjt.bc3[idx] = d.c[3];
                    soaBjt.bc4[idx] = d.c[4]; soaBjt.bc5[idx] = d.c[5];
                    soaBjt.bc6[idx] = d.c[6]; soaBjt.bc7[idx] = d.c[7];
                    soaBjt.bc8[idx] = d.c[8]; soaBjt.bc9[idx] = d.c[9];
                } else { ok = false; break; }
            }
            soaBjt.active = ok && (soaBjt.nBjt > 0);
        }""",
        1,
    )
    rt = rt.replace(
        "bool evalSemiIL(const double* vv, double* i, double* Jo, uint64_t& doneMask, bool& joZeroed) noexcept {",
        """bool evalSemiIL(const double* vv, double* i, double* Jo, uint64_t& doneMask, bool& joZeroed) noexcept {
#if defined(GMK_X64_AVX2) && !defined(GMK_DK_LIBM_REF)
        if (soaBjt.active) {
            fastBjtDiodeSoa_avx2(soaBjt, vv, i, Jo, nv, GMIN_DEV);
            doneMask = (uint64_t(1) << dev.size()) - 1u;
            joZeroed = (Jo != nullptr);
            return true;
        }
#endif""",
        1,
    )
    return rt


def apply_chord_newton(
    rt: str,
    rho: float = 0.5,
    max_chord: int = 4,
    skip_resid_guard: bool = False,
    bad_fallback: bool = False,
) -> str:
    old_state = "int chordOnClamp = 0;"
    new_state = "int chordOnClamp = 0;\n        double prevRmax = 1e300;\n        int chordAge = 0;"
    assert old_state in rt
    rt = rt.replace(old_state, new_state, 1)
    old_inv = """            if (clamped) {
                if (!damped && luValid && !windupChanged(it) && clampDelta <= 0.1 && (dmax <= 0.25 * prev || it == 1) && chordOnClamp < 2) {
                    ++chordOnClamp;
                } else {
                    luValid = false;
                    chordOnClamp = 0;
                }
            } else if (dmax > 0.25 * prev || windupChanged(it)) {
                luValid = false;
                chordOnClamp = 0;
            }
            prev = dmax;"""
    assert old_inv in rt
    if skip_resid_guard:
        # Mutation: reuse Jacobian on clamp without residual-drop guard
        new_inv = """            if (clamped) {
                if (!damped && luValid && !windupChanged(it)) {
                    ++chordOnClamp;
                    ++chordAge;
                } else {
                    luValid = false;
                    chordOnClamp = 0;
                    chordAge = 0;
                }
            } else if (windupChanged(it)) {
                luValid = false;
                chordOnClamp = 0;
                chordAge = 0;
            }
            prev = dmax;
            prevRmax = rmax;
            (void)prevRmax; (void)chordAge;"""
    elif bad_fallback:
        # Mutation: never fall back to full Newton when residual fails to drop
        new_inv = f"""            if (clamped) {{
                if (!damped && luValid && !windupChanged(it) && clampDelta <= 0.1 && (dmax <= 0.25 * prev || it == 1) && chordOnClamp < 2) {{
                    ++chordOnClamp;
                }} else {{
                    luValid = true;
                    chordOnClamp = 0;
                }}
            }} else if (dmax > 0.25 * prev || windupChanged(it)) {{
                luValid = true;
                chordOnClamp = 0;
            }}
            prev = dmax;
            prevRmax = rmax;
            (void)prevRmax; (void)chordAge;"""
    else:
        new_inv = f"""            const bool residDropOk = (it == 1) || (rmax < {rho} * prevRmax);
            if (clamped) {{
                if (!damped && luValid && !windupChanged(it) && clampDelta <= 0.1 && (dmax <= 0.25 * prev || it == 1) && chordOnClamp < 2) {{
                    ++chordOnClamp;
                    ++chordAge;
                }} else {{
                    luValid = false;
                    chordOnClamp = 0;
                    chordAge = 0;
                }}
            }} else if ((dmax > 0.25 * prev && !residDropOk) || chordAge >= {max_chord} || windupChanged(it)) {{
                luValid = false;
                chordOnClamp = 0;
                chordAge = 0;
            }} else {{
                ++chordAge;
            }}
            prev = dmax;
            prevRmax = rmax;"""
    rt = rt.replace(old_inv, new_inv, 1)
    rt = rt.replace(
        "refreshJN<N>();\n                    std::memcpy(Jf.data(), Ji.data(), sizeof(double) * size_t(n) * size_t(n));\n                    jfOk = true; wiOk = false; keepHits = 0; luSolveN<N>(dv.data());",
        "refreshJN<N>();\n                    std::memcpy(Jf.data(), Ji.data(), sizeof(double) * size_t(n) * size_t(n));\n                    jfOk = true; wiOk = false; keepHits = 0; chordAge = 0; luSolveN<N>(dv.data());",
        1,
    )
    return rt


def apply_skip_jf_memcpy(rt: str) -> str:
    old = "std::memcpy(Jf.data(), Ji.data(), sizeof(double) * size_t(n) * size_t(n));"
    new = (
        "for (int _q = 0; _q < n; ++_q) { const int _l0 = blk[_q], _nb = bsz[_q]; "
        "for (int _l = _l0; _l < _l0 + _nb; ++_l) "
        "Jf[size_t(_l) * size_t(n) + size_t(_q)] = Ji[size_t(_l) * size_t(n) + size_t(_q)]; }"
    )
    assert rt.count(old) >= 2
    return rt.replace(old, new)


def apply_no_memset_solve(rt: str) -> str:
    old = """    } else {
        std::memset(bt, 0, sizeof(bt));
        std::memcpy(bt, b, sizeof(double) * N);
        v0 = _mm256_load_pd(bt + 0); v1 = _mm256_load_pd(bt + 4);
        v2 = _mm256_load_pd(bt + 8); v3 = _mm256_load_pd(bt + 12); v4 = _mm256_load_pd(bt + 16);
    }"""
    new = """    } else {
        std::memcpy(bt, b, sizeof(double) * N);
        for (int _t = N; _t < 20; ++_t) bt[_t] = 0.0;
        v0 = _mm256_loadu_pd(bt + 0); v1 = _mm256_loadu_pd(bt + 4);
        v2 = _mm256_loadu_pd(bt + 8); v3 = _mm256_loadu_pd(bt + 12); v4 = _mm256_loadu_pd(bt + 16);
    }"""
    assert old in rt
    return rt.replace(old, new, 1)


def apply_threshold_pivot(rt: str) -> str:
    old = """        int pv = k;
        double best = std::fabs(ck[k]);
        for (int i = k + 1; i < n; ++i) {
            const double a = std::fabs(ck[i]);
            if (a > best) { best = a; pv = i; }
        }"""
    new = """        int pv = k;
        double best = std::fabs(ck[k]);
        if (best < 1.0) {
            for (int i = k + 1; i < n; ++i) {
                const double a = std::fabs(ck[i]);
                if (a > best) { best = a; pv = i; }
            }
        }"""
    assert old in rt
    return rt.replace(old, new, 1)


def build_variant_rt(base_rt: str, variant: str, mutation: str | None = None) -> str:
    if variant == "base_unmod":
        return base_rt
    col20 = s11a.apply_col20_mitigation(base_rt)
    if variant == "col20":
        return col20
    if variant == "w1_avx2_bjt":
        return apply_soa_bjt(col20, mutate_bjt_sign=(mutation == "MUTATE_BJT_SIGN"))
    if variant == "w2_chord_newton":
        return apply_chord_newton(
            col20,
            rho=0.5,
            max_chord=4,
            skip_resid_guard=(mutation == "MUTATE_SKIP_RESID_GUARD"),
            bad_fallback=(mutation == "MUTATE_BAD_CHORD_FALLBACK"),
        )
    if variant == "combined":
        rt = apply_soa_bjt(col20, mutate_bjt_sign=(mutation == "MUTATE_BJT_SIGN"))
        rt = apply_skip_jf_memcpy(rt)
        rt = apply_no_memset_solve(rt)
        rt = apply_threshold_pivot(rt)
        if mutation in ("MUTATE_SKIP_RESID_GUARD", "MUTATE_BAD_CHORD_FALLBACK"):
            rt = apply_chord_newton(
                rt,
                skip_resid_guard=(mutation == "MUTATE_SKIP_RESID_GUARD"),
                bad_fallback=(mutation == "MUTATE_BAD_CHORD_FALLBACK"),
            )
        return rt
    raise ValueError(f"Unknown variant: {variant}")


DRIVER_CPP = r"""
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>
#include "gmk_dk_runtime.h"
#include MODEL_HEADER
#ifdef USE_S13A_SCHUR
#include "schur_block_solver.h"
#endif

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    const std::string mode = argv[1];
    const char* refPath = (argc >= 3) ? argv[2] : nullptr;
    const double sr = 48000.0;
    const double kPi = 3.14159265358979323846;
    const gmkdk::Config& cfg = *discrete_preamp::configs[0];
    const int n = (argc >= 4) ? std::max(64, std::atoi(argv[3])) : 48000;
    const double freqs[2] = {1000.0, 15000.0};
    const double amps[2]  = {0.5, 2.0};
    const char* names[2]  = {"c1k_05", "c15k_20"};
    std::vector<double> buf(static_cast<std::size_t>(n) * 2, 0.0);
    std::vector<double> inp(static_cast<std::size_t>(n), 0.0);
    double us[2] = {0.0, 0.0};
    double avgIt[2] = {0.0, 0.0};
    long fails[2] = {0, 0};
    int nanInf = 0;

    for (int ci = 0; ci < 2; ++ci) {
        const double w = 2.0 * kPi * freqs[ci] / sr;
        for (int i = 0; i < n; ++i) inp[static_cast<std::size_t>(i)] = amps[ci] * std::sin(w * i);
        double* outp = buf.data() + static_cast<std::size_t>(ci * n);
#ifdef USE_S13A_SCHUR
        gmkrd::SchurBlockSolver<64> s;
        if (!s.prepare(cfg, sr, nullptr)) return 3;
        auto t0 = std::chrono::steady_clock::now();
        s.processBuffer(inp.data(), outp, n);
        auto t1 = std::chrono::steady_clock::now();
        us[ci] = std::chrono::duration<double, std::micro>(t1 - t0).count() / n;
        avgIt[ci] = double(s.stats.newtonIters) / std::max<long>(1, s.stats.samples);
        fails[ci] = s.stats.fails;
#else
        gmkdk::Model m;
        m.prepare(cfg, sr, nullptr);
        auto t0 = std::chrono::steady_clock::now();
        for (int i = 0; i < n; ++i) outp[i] = m.process(inp[static_cast<std::size_t>(i)]);
        auto t1 = std::chrono::steady_clock::now();
        us[ci] = std::chrono::duration<double, std::micro>(t1 - t0).count() / n;
        avgIt[ci] = double(m.iters) / std::max<long>(1, m.samples);
        fails[ci] = m.fails;
#endif
        for (int i = 0; i < n; ++i) if (!std::isfinite(outp[i])) ++nanInf;
    }

    if (mode == "dump" && refPath) {
        FILE* f = std::fopen(refPath, "wb");
        if (!f) return 4;
        std::fwrite(buf.data(), sizeof(double), buf.size(), f);
        std::fclose(f);
    }

    double nullDb[2] = {-300.0, -300.0};
    double maxAbs[2] = {0.0, 0.0};
    if (mode == "cmp" && refPath) {
        std::vector<double> ref(buf.size(), 0.0);
        FILE* f = std::fopen(refPath, "rb");
        if (!f) return 5;
        const std::size_t got = std::fread(ref.data(), sizeof(double), ref.size(), f);
        std::fclose(f);
        if (got != ref.size()) return 6;
        for (int ci = 0; ci < 2; ++ci) {
            double d2 = 0.0, r2 = 0.0, pk = 0.0;
            for (int i = 0; i < n; ++i) {
                const std::size_t idx = static_cast<std::size_t>(ci * n + i);
                const double d = buf[idx] - ref[idx];
                d2 += d * d;
                r2 += ref[idx] * ref[idx];
                pk = std::max(pk, std::fabs(d));
            }
            nullDb[ci] = (d2 == 0.0) ? -300.0 : 20.0 * std::log10(std::sqrt(d2) / (std::sqrt(r2) + 1e-30));
            maxAbs[ci] = pk;
        }
    }

    std::printf("{\"nan_inf\":%d,\"cases\":{", nanInf);
    for (int ci = 0; ci < 2; ++ci) {
        std::printf("\"%s\":{\"us\":%.4f,\"avg_it\":%.3f,\"fails\":%ld,\"null_db\":%.2f,\"max_abs\":%.3e}%s",
                    names[ci], us[ci], avgIt[ci], fails[ci], nullDb[ci], maxAbs[ci], ci == 0 ? "," : "");
    }
    std::printf("}}\n");
    return 0;
}
"""


def get_cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def emit_discrete_preamp(outdir: Path) -> Path:
    cmd = [
        sys.executable, "-I", str(GMK_PY), "dk", "emit",
        str(REPO / "gearmodkit/fixtures/bridge_suite/discrete_preamp.net"),
        "--models", str(REPO / "gearmodkit/kit/models/audio_std.lib"),
        "--map", str(REPO / "gearmodkit/fixtures/bridge_suite/discrete_preamp_map.tsv"),
        "--gnd", "0V,GND", "--in", "IN", "--out", "OUT",
        "--name", "discrete_preamp", "--config", "MAIN=",
        "--outdir", str(outdir),
    ]
    subprocess.run(cmd, cwd=str(REPO), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return outdir / "discrete_preamp_dk.h"


def compile_driver(
    tmp: Path,
    model_h: Path,
    src: Path,
    out_exe: Path,
    opt_flags: list[str],
    use_s13a: bool = False,
) -> None:
    cmd = ["g++", "-std=c++17", *opt_flags, "-Wall", "-Wextra", "-Werror", f"-I{tmp}"]
    if use_s13a:
        cmd.extend([f"-I{S13A_DIR}", "-DUSE_S13A_SCHUR"])
    cmd.extend([f'-DMODEL_HEADER="{model_h}"', str(src), "-o", str(out_exe)])
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def run_benchmark(
    trials: int = 5,
    flags_mode: str = "native",
    variants: list[str] | None = None,
    sanitizer: bool = False,
    mutation: str | None = None,
    n_samples: int = 48000,
) -> dict[str, Any]:
    if variants is None:
        variants = ["base_unmod", "col20", "w1_avx2_bjt", "w2_chord_newton", "w3_schur_s13a", "combined"]
    if sanitizer:
        opt_flags = ["-O1", "-g", "-fsanitize=address,undefined", "-fno-omit-frame-pointer"]
    elif flags_mode == "avx2":
        opt_flags = ["-O3", "-mavx2", "-mfma"]
    else:
        opt_flags = ["-O3", "-march=native"]

    base_rt = RUNTIME_H.read_text(encoding="utf-8")
    env = os.environ.copy()
    if sanitizer:
        env["ASAN_OPTIONS"] = "detect_leaks=1:halt_on_error=1"
        env["UBSAN_OPTIONS"] = "print_stacktrace=1:halt_on_error=1"

    with tempfile.TemporaryDirectory(prefix="w8_t4_") as td:
        tmp = Path(td)
        model_h = emit_discrete_preamp(tmp)
        src = tmp / "driver.cpp"
        src.write_text(DRIVER_CPP, encoding="utf-8")
        ref_bin = tmp / "ref.bin"

        exes: dict[str, Path] = {}
        for v in variants:
            use_s13a = (v == "w3_schur_s13a")
            rt_text = build_variant_rt(base_rt, "base_unmod" if use_s13a else v, mutation=mutation)
            (tmp / "gmk_dk_runtime.h").write_text(rt_text, encoding="utf-8")
            exe = tmp / f"bin_{v}"
            compile_driver(tmp, model_h, src, exe, opt_flags, use_s13a=use_s13a)
            exes[v] = exe

        # Dump reference from base_unmod (or first variant if base_unmod omitted)
        ref_var = "base_unmod" if "base_unmod" in exes else variants[0]
        subprocess.run([str(exes[ref_var]), "dump", str(ref_bin), str(n_samples)], check=True, env=env, stdout=subprocess.PIPE)

        # Interleaved rotated A/B/C/... trials
        raw: dict[str, list[dict[str, Any]]] = {v: [] for v in variants}
        n_trials = 1 if sanitizer else trials
        for t in range(n_trials):
            order = variants[t % len(variants):] + variants[:t % len(variants)]
            for v in order:
                out = subprocess.check_output([str(exes[v]), "cmp", str(ref_bin), str(n_samples)], text=True, env=env)
                raw[v].append(json.loads(out.strip()))

        summary: dict[str, Any] = {}
        for v in variants:
            rows = raw[v]
            c15_us = [r["cases"]["c15k_20"]["us"] for r in rows]
            c1k_us = [r["cases"]["c1k_05"]["us"] for r in rows]
            summary[v] = {
                "c15k_20": {
                    "trials_us": c15_us,
                    "median_us": round(statistics.median(c15_us), 4),
                    "mean_us": round(statistics.mean(c15_us), 4),
                    "avg_it": rows[0]["cases"]["c15k_20"]["avg_it"],
                    "fails": max(r["cases"]["c15k_20"]["fails"] for r in rows),
                    "null_db": max(r["cases"]["c15k_20"]["null_db"] for r in rows),
                    "max_abs": max(r["cases"]["c15k_20"]["max_abs"] for r in rows),
                },
                "c1k_05": {
                    "trials_us": c1k_us,
                    "median_us": round(statistics.median(c1k_us), 4),
                    "mean_us": round(statistics.mean(c1k_us), 4),
                    "avg_it": rows[0]["cases"]["c1k_05"]["avg_it"],
                    "fails": max(r["cases"]["c1k_05"]["fails"] for r in rows),
                    "null_db": max(r["cases"]["c1k_05"]["null_db"] for r in rows),
                    "max_abs": max(r["cases"]["c1k_05"]["max_abs"] for r in rows),
                },
                "nan_inf": sum(r["nan_inf"] for r in rows),
            }

        return {
            "task": "W8-T4",
            "model": "discrete_preamp",
            "nv": 18,
            "ns": 6,
            "cpu_model": get_cpu_model(),
            "compiler_flags": " ".join(opt_flags),
            "trials": n_trials,
            "sanitizer": sanitizer,
            "mutation": mutation,
            "timestamp_epoch": int(time.time()),
            "variants": summary,
        }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="Output JSON")
    ap.add_argument("--trials", type=int, default=5, help="Interleaved A/B trials")
    ap.add_argument("--flags", choices=["native", "avx2"], default="native", help="Optimization flags")
    ap.add_argument("--sanitizer", action="store_true", help="Run ASan/UBSan/LSan check")
    ap.add_argument("--mutate", type=str, default=None, help="Run named Gate 3 mutation")
    args = ap.parse_args()
    res = run_benchmark(
        trials=args.trials,
        flags_mode=args.flags,
        sanitizer=args.sanitizer,
        mutation=args.mutate,
    )
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"CPU: {res['cpu_model']} | flags: {res['compiler_flags']} | trials: {res['trials']}")
        for v, data in res["variants"].items():
            c15 = data["c15k_20"]
            c1k = data["c1k_05"]
            print(
                f"  {v:16s} | 15k_2.0 med={c15['median_us']:7.4f} us (null {c15['null_db']:7.2f} dB, fails={c15['fails']}) "
                f"| 1k_0.5 med={c1k['median_us']:6.4f} us (null {c1k['null_db']:7.2f} dB)"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
