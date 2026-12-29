#!/usr/bin/env python3
"""S11a (E-10): Reproducible A/B benchmark for discrete_preamp 40 us/smp CPU spike.

Emits discrete_preamp into a temporary directory, applies the minimal AVX2
column-major LU/solve/gemvT mitigation for 17 <= NV <= 20 strictly to an
isolated temp copy of gmk_dk_runtime.h, compiles both baseline and mitigated
binaries with -O3 -Wall -Wextra -Werror, and reports timing + null deltas as JSON.

Stdlib-only. Never modifies tracked repo files or writes binaries into the repo.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
GMK_PY = REPO / "gearmodkit" / "kit" / "tools" / "gmk.py"
TEMPLATES_DIR = REPO / "gearmodkit" / "kit" / "templates"
RUNTIME_H = TEMPLATES_DIR / "gmk_dk_runtime.h"
STRESS_CPP = REPO / "gearmodkit" / "rd" / "vstripx_stress" / "stress_harness.cpp"

COL20_AVX2_CODE = r"""
template <int S>
GMK_AVX2_FN inline void luFactor_col20_avx2(
    const double* __restrict KmT_s, const double* __restrict Jp,
    const int* __restrict bk, const int* __restrict bz, int n,
    double* __restrict col, int* __restrict jpiv, double* __restrict invd) noexcept {
    static_assert(S == 20, "S must be 20");
    alignas(32) static const int64_t kLMasks[4][4] = {
        {0LL, -1LL, -1LL, -1LL},
        {0LL,  0LL, -1LL, -1LL},
        {0LL,  0LL,  0LL, -1LL},
        {0LL,  0LL,  0LL,  0LL},
    };
    for (int j = 0; j < n; ++j) {
        const int l0 = bk[j], nb = bz[j];
        const double* __restrict kr0 = KmT_s + l0 * 20;
        const __m256d a0 = _mm256_set1_pd(-Jp[l0 * n + j]);
        __m256d s0 = _mm256_mul_pd(_mm256_load_pd(kr0 + 0), a0);
        __m256d s1 = _mm256_mul_pd(_mm256_load_pd(kr0 + 4), a0);
        __m256d s2 = _mm256_mul_pd(_mm256_load_pd(kr0 + 8), a0);
        __m256d s3 = _mm256_mul_pd(_mm256_load_pd(kr0 + 12), a0);
        __m256d s4 = _mm256_mul_pd(_mm256_load_pd(kr0 + 16), a0);
        for (int l = 1; l < nb; ++l) {
            const double* __restrict kr = KmT_s + (l0 + l) * 20;
            const __m256d al = _mm256_set1_pd(-Jp[(l0 + l) * n + j]);
            s0 = _mm256_fmadd_pd(_mm256_load_pd(kr + 0), al, s0);
            s1 = _mm256_fmadd_pd(_mm256_load_pd(kr + 4), al, s1);
            s2 = _mm256_fmadd_pd(_mm256_load_pd(kr + 8), al, s2);
            s3 = _mm256_fmadd_pd(_mm256_load_pd(kr + 12), al, s3);
            s4 = _mm256_fmadd_pd(_mm256_load_pd(kr + 16), al, s4);
        }
        double* __restrict cj = col + j * 20;
        _mm256_store_pd(cj + 0, s0);
        _mm256_store_pd(cj + 4, s1);
        _mm256_store_pd(cj + 8, s2);
        _mm256_store_pd(cj + 12, s3);
        _mm256_store_pd(cj + 16, s4);
        cj[j] -= 1.0;
    }
    for (int k = 0; k < n; ++k) {
        double* __restrict ck = col + k * 20;
        int pv = k;
        double best = std::fabs(ck[k]);
        for (int i = k + 1; i < n; ++i) {
            const double a = std::fabs(ck[i]);
            if (a > best) { best = a; pv = i; }
        }
        jpiv[k] = pv;
        if (pv != k) {
            for (int j = 0; j < n; ++j) {
                double* __restrict cj = col + j * 20;
                const double t = cj[k]; cj[k] = cj[pv]; cj[pv] = t;
            }
        }
        double pivv = ck[k];
        if (pivv == 0.0) { pivv = 1e-30; ck[k] = pivv; }
        const double inv = 1.0 / pivv;
        invd[k] = inv;
        const __m256d vinv = _mm256_set1_pd(inv);
        const int kb = k >> 2;
        const __m256d m = _mm256_castsi256_pd(_mm256_load_si256(reinterpret_cast<const __m256i*>(kLMasks[k & 3])));
        if (kb == 0) {
            const __m256d orig0 = _mm256_load_pd(ck + 0);
            const __m256d l0 = _mm256_and_pd(_mm256_mul_pd(_mm256_and_pd(orig0, m), vinv), m);
            const __m256d l1 = _mm256_mul_pd(_mm256_load_pd(ck + 4), vinv);
            const __m256d l2 = _mm256_mul_pd(_mm256_load_pd(ck + 8), vinv);
            const __m256d l3 = _mm256_mul_pd(_mm256_load_pd(ck + 12), vinv);
            const __m256d l4 = _mm256_mul_pd(_mm256_load_pd(ck + 16), vinv);
            _mm256_store_pd(ck + 0, _mm256_blendv_pd(orig0, l0, m));
            _mm256_store_pd(ck + 4, l1); _mm256_store_pd(ck + 8, l2);
            _mm256_store_pd(ck + 12, l3); _mm256_store_pd(ck + 16, l4);
            for (int j = k + 1; j < n; ++j) {
                double* __restrict cj = col + j * 20;
                const __m256d u = _mm256_set1_pd(cj[k]);
                _mm256_store_pd(cj + 0,  _mm256_fnmadd_pd(l0, u, _mm256_load_pd(cj + 0)));
                _mm256_store_pd(cj + 4,  _mm256_fnmadd_pd(l1, u, _mm256_load_pd(cj + 4)));
                _mm256_store_pd(cj + 8,  _mm256_fnmadd_pd(l2, u, _mm256_load_pd(cj + 8)));
                _mm256_store_pd(cj + 12, _mm256_fnmadd_pd(l3, u, _mm256_load_pd(cj + 12)));
                _mm256_store_pd(cj + 16, _mm256_fnmadd_pd(l4, u, _mm256_load_pd(cj + 16)));
            }
        } else if (kb == 1) {
            const __m256d orig1 = _mm256_load_pd(ck + 4);
            const __m256d l1 = _mm256_and_pd(_mm256_mul_pd(_mm256_and_pd(orig1, m), vinv), m);
            const __m256d l2 = _mm256_mul_pd(_mm256_load_pd(ck + 8), vinv);
            const __m256d l3 = _mm256_mul_pd(_mm256_load_pd(ck + 12), vinv);
            const __m256d l4 = _mm256_mul_pd(_mm256_load_pd(ck + 16), vinv);
            _mm256_store_pd(ck + 4, _mm256_blendv_pd(orig1, l1, m));
            _mm256_store_pd(ck + 8, l2); _mm256_store_pd(ck + 12, l3); _mm256_store_pd(ck + 16, l4);
            for (int j = k + 1; j < n; ++j) {
                double* __restrict cj = col + j * 20;
                const __m256d u = _mm256_set1_pd(cj[k]);
                _mm256_store_pd(cj + 4,  _mm256_fnmadd_pd(l1, u, _mm256_load_pd(cj + 4)));
                _mm256_store_pd(cj + 8,  _mm256_fnmadd_pd(l2, u, _mm256_load_pd(cj + 8)));
                _mm256_store_pd(cj + 12, _mm256_fnmadd_pd(l3, u, _mm256_load_pd(cj + 12)));
                _mm256_store_pd(cj + 16, _mm256_fnmadd_pd(l4, u, _mm256_load_pd(cj + 16)));
            }
        } else if (kb == 2) {
            const __m256d orig2 = _mm256_load_pd(ck + 8);
            const __m256d l2 = _mm256_and_pd(_mm256_mul_pd(_mm256_and_pd(orig2, m), vinv), m);
            const __m256d l3 = _mm256_mul_pd(_mm256_load_pd(ck + 12), vinv);
            const __m256d l4 = _mm256_mul_pd(_mm256_load_pd(ck + 16), vinv);
            _mm256_store_pd(ck + 8, _mm256_blendv_pd(orig2, l2, m));
            _mm256_store_pd(ck + 12, l3); _mm256_store_pd(ck + 16, l4);
            for (int j = k + 1; j < n; ++j) {
                double* __restrict cj = col + j * 20;
                const __m256d u = _mm256_set1_pd(cj[k]);
                _mm256_store_pd(cj + 8,  _mm256_fnmadd_pd(l2, u, _mm256_load_pd(cj + 8)));
                _mm256_store_pd(cj + 12, _mm256_fnmadd_pd(l3, u, _mm256_load_pd(cj + 12)));
                _mm256_store_pd(cj + 16, _mm256_fnmadd_pd(l4, u, _mm256_load_pd(cj + 16)));
            }
        } else if (kb == 3) {
            const __m256d orig3 = _mm256_load_pd(ck + 12);
            const __m256d l3 = _mm256_and_pd(_mm256_mul_pd(_mm256_and_pd(orig3, m), vinv), m);
            const __m256d l4 = _mm256_mul_pd(_mm256_load_pd(ck + 16), vinv);
            _mm256_store_pd(ck + 12, _mm256_blendv_pd(orig3, l3, m));
            _mm256_store_pd(ck + 16, l4);
            for (int j = k + 1; j < n; ++j) {
                double* __restrict cj = col + j * 20;
                const __m256d u = _mm256_set1_pd(cj[k]);
                _mm256_store_pd(cj + 12, _mm256_fnmadd_pd(l3, u, _mm256_load_pd(cj + 12)));
                _mm256_store_pd(cj + 16, _mm256_fnmadd_pd(l4, u, _mm256_load_pd(cj + 16)));
            }
        } else {
            const __m256d orig4 = _mm256_load_pd(ck + 16);
            const __m256d l4 = _mm256_and_pd(_mm256_mul_pd(_mm256_and_pd(orig4, m), vinv), m);
            _mm256_store_pd(ck + 16, _mm256_blendv_pd(orig4, l4, m));
            for (int j = k + 1; j < n; ++j) {
                double* __restrict cj = col + j * 20;
                const __m256d u = _mm256_set1_pd(cj[k]);
                _mm256_store_pd(cj + 16, _mm256_fnmadd_pd(l4, u, _mm256_load_pd(cj + 16)));
            }
        }
    }
}

template <int N>
GMK_AVX2_FN inline void luSolveCol20_N_avx2(
    const double* __restrict W, const int* __restrict jpiv,
    const double* __restrict invd, double* __restrict b) noexcept {
    static_assert(N >= 17 && N <= 20, "N must be 17..20");
    for (int k = 0; k < N; ++k) if (jpiv[k] != k) std::swap(b[k], b[jpiv[k]]);
    alignas(32) double bt[20];
    __m256d v0, v1, v2, v3, v4;
    if constexpr (N == 20) {
        v0 = _mm256_loadu_pd(b + 0); v1 = _mm256_loadu_pd(b + 4);
        v2 = _mm256_loadu_pd(b + 8); v3 = _mm256_loadu_pd(b + 12); v4 = _mm256_loadu_pd(b + 16);
    } else {
        std::memset(bt, 0, sizeof(bt));
        std::memcpy(bt, b, sizeof(double) * N);
        v0 = _mm256_load_pd(bt + 0); v1 = _mm256_load_pd(bt + 4);
        v2 = _mm256_load_pd(bt + 8); v3 = _mm256_load_pd(bt + 12); v4 = _mm256_load_pd(bt + 16);
    }
    #define GMK_S1_F20(k) \
        if constexpr ((k) < N - 1) { \
            constexpr int kb = (k) >> 2, kr = (k) & 3; \
            constexpr int pm = (kr << 6) | (kr << 4) | (kr << 2) | kr; \
            const __m256d vbk = _mm256_permute4x64_pd((kb==0?v0:(kb==1?v1:(kb==2?v2:(kb==3?v3:v4)))), pm); \
            const double* __restrict c = W + (k) * 20; \
            if constexpr (kb == 0) { \
                if constexpr (kr < 3) v0 = _mm256_blend_pd(v0, _mm256_fnmadd_pd(_mm256_load_pd(c + 0), vbk, v0), (0xF << (kr + 1)) & 0xF); \
                v1 = _mm256_fnmadd_pd(_mm256_load_pd(c + 4), vbk, v1); \
                v2 = _mm256_fnmadd_pd(_mm256_load_pd(c + 8), vbk, v2); \
                v3 = _mm256_fnmadd_pd(_mm256_load_pd(c + 12), vbk, v3); \
                v4 = _mm256_fnmadd_pd(_mm256_load_pd(c + 16), vbk, v4); \
            } else if constexpr (kb == 1) { \
                if constexpr (kr < 3) v1 = _mm256_blend_pd(v1, _mm256_fnmadd_pd(_mm256_load_pd(c + 4), vbk, v1), (0xF << (kr + 1)) & 0xF); \
                v2 = _mm256_fnmadd_pd(_mm256_load_pd(c + 8), vbk, v2); \
                v3 = _mm256_fnmadd_pd(_mm256_load_pd(c + 12), vbk, v3); \
                v4 = _mm256_fnmadd_pd(_mm256_load_pd(c + 16), vbk, v4); \
            } else if constexpr (kb == 2) { \
                if constexpr (kr < 3) v2 = _mm256_blend_pd(v2, _mm256_fnmadd_pd(_mm256_load_pd(c + 8), vbk, v2), (0xF << (kr + 1)) & 0xF); \
                v3 = _mm256_fnmadd_pd(_mm256_load_pd(c + 12), vbk, v3); \
                v4 = _mm256_fnmadd_pd(_mm256_load_pd(c + 16), vbk, v4); \
            } else if constexpr (kb == 3) { \
                if constexpr (kr < 3) v3 = _mm256_blend_pd(v3, _mm256_fnmadd_pd(_mm256_load_pd(c + 12), vbk, v3), (0xF << (kr + 1)) & 0xF); \
                v4 = _mm256_fnmadd_pd(_mm256_load_pd(c + 16), vbk, v4); \
            } else { \
                if constexpr (kr < 3) v4 = _mm256_blend_pd(v4, _mm256_fnmadd_pd(_mm256_load_pd(c + 16), vbk, v4), (0xF << (kr + 1)) & 0xF); \
            } \
        }
    GMK_S1_F20(0)  GMK_S1_F20(1)  GMK_S1_F20(2)  GMK_S1_F20(3)  GMK_S1_F20(4)
    GMK_S1_F20(5)  GMK_S1_F20(6)  GMK_S1_F20(7)  GMK_S1_F20(8)  GMK_S1_F20(9)
    GMK_S1_F20(10) GMK_S1_F20(11) GMK_S1_F20(12) GMK_S1_F20(13) GMK_S1_F20(14)
    GMK_S1_F20(15) GMK_S1_F20(16) GMK_S1_F20(17) GMK_S1_F20(18)
    #undef GMK_S1_F20
    #define GMK_S1_B20(k) \
        if constexpr ((k) < N) { \
            constexpr int kb = (k) >> 2, kr = (k) & 3; \
            constexpr int pm = (kr << 6) | (kr << 4) | (kr << 2) | kr; \
            __m256d& vb = (kb==0?v0:(kb==1?v1:(kb==2?v2:(kb==3?v3:v4)))); \
            const __m256d vbk = _mm256_mul_pd(_mm256_permute4x64_pd(vb, pm), _mm256_set1_pd(invd[k])); \
            vb = _mm256_blend_pd(vb, vbk, (1 << kr)); \
            const double* __restrict c = W + (k) * 20; \
            if constexpr (kb == 4) { \
                if constexpr (kr > 0) v4 = _mm256_blend_pd(v4, _mm256_fnmadd_pd(_mm256_load_pd(c + 16), vbk, v4), (1 << kr) - 1); \
                v3 = _mm256_fnmadd_pd(_mm256_load_pd(c + 12), vbk, v3); \
                v2 = _mm256_fnmadd_pd(_mm256_load_pd(c + 8), vbk, v2); \
                v1 = _mm256_fnmadd_pd(_mm256_load_pd(c + 4), vbk, v1); \
                v0 = _mm256_fnmadd_pd(_mm256_load_pd(c + 0), vbk, v0); \
            } else if constexpr (kb == 3) { \
                if constexpr (kr > 0) v3 = _mm256_blend_pd(v3, _mm256_fnmadd_pd(_mm256_load_pd(c + 12), vbk, v3), (1 << kr) - 1); \
                v2 = _mm256_fnmadd_pd(_mm256_load_pd(c + 8), vbk, v2); \
                v1 = _mm256_fnmadd_pd(_mm256_load_pd(c + 4), vbk, v1); \
                v0 = _mm256_fnmadd_pd(_mm256_load_pd(c + 0), vbk, v0); \
            } else if constexpr (kb == 2) { \
                if constexpr (kr > 0) v2 = _mm256_blend_pd(v2, _mm256_fnmadd_pd(_mm256_load_pd(c + 8), vbk, v2), (1 << kr) - 1); \
                v1 = _mm256_fnmadd_pd(_mm256_load_pd(c + 4), vbk, v1); \
                v0 = _mm256_fnmadd_pd(_mm256_load_pd(c + 0), vbk, v0); \
            } else if constexpr (kb == 1) { \
                if constexpr (kr > 0) v1 = _mm256_blend_pd(v1, _mm256_fnmadd_pd(_mm256_load_pd(c + 4), vbk, v1), (1 << kr) - 1); \
                v0 = _mm256_fnmadd_pd(_mm256_load_pd(c + 0), vbk, v0); \
            } else { \
                if constexpr (kr > 0) v0 = _mm256_blend_pd(v0, _mm256_fnmadd_pd(_mm256_load_pd(c + 0), vbk, v0), (1 << kr) - 1); \
            } \
        }
    GMK_S1_B20(19) GMK_S1_B20(18) GMK_S1_B20(17) GMK_S1_B20(16) GMK_S1_B20(15)
    GMK_S1_B20(14) GMK_S1_B20(13) GMK_S1_B20(12) GMK_S1_B20(11) GMK_S1_B20(10)
    GMK_S1_B20(9)  GMK_S1_B20(8)  GMK_S1_B20(7)  GMK_S1_B20(6)  GMK_S1_B20(5)
    GMK_S1_B20(4)  GMK_S1_B20(3)  GMK_S1_B20(2)  GMK_S1_B20(1)  GMK_S1_B20(0)
    #undef GMK_S1_B20
    if constexpr (N == 20) {
        _mm256_storeu_pd(b + 0, v0); _mm256_storeu_pd(b + 4, v1);
        _mm256_storeu_pd(b + 8, v2); _mm256_storeu_pd(b + 12, v3); _mm256_storeu_pd(b + 16, v4);
    } else {
        _mm256_store_pd(bt + 0, v0); _mm256_store_pd(bt + 4, v1);
        _mm256_store_pd(bt + 8, v2); _mm256_store_pd(bt + 12, v3); _mm256_store_pd(bt + 16, v4);
        std::memcpy(b, bt, sizeof(double) * N);
    }
}

GMK_AVX2_FN inline void gemvT_col20_avx2(
    const double* __restrict KmT_s, const double* __restrict x, int n, double* __restrict y) noexcept {
    __m256d s0 = _mm256_mul_pd(_mm256_load_pd(KmT_s + 0),  _mm256_set1_pd(x[0]));
    __m256d s1 = _mm256_mul_pd(_mm256_load_pd(KmT_s + 4),  _mm256_set1_pd(x[0]));
    __m256d s2 = _mm256_mul_pd(_mm256_load_pd(KmT_s + 8),  _mm256_set1_pd(x[0]));
    __m256d s3 = _mm256_mul_pd(_mm256_load_pd(KmT_s + 12), _mm256_set1_pd(x[0]));
    __m256d s4 = _mm256_mul_pd(_mm256_load_pd(KmT_s + 16), _mm256_set1_pd(x[0]));
    for (int j = 1; j < n; ++j) {
        const __m256d xj = _mm256_set1_pd(x[j]);
        const double* __restrict r = KmT_s + j * 20;
        s0 = _mm256_fmadd_pd(_mm256_load_pd(r + 0),  xj, s0);
        s1 = _mm256_fmadd_pd(_mm256_load_pd(r + 4),  xj, s1);
        s2 = _mm256_fmadd_pd(_mm256_load_pd(r + 8),  xj, s2);
        s3 = _mm256_fmadd_pd(_mm256_load_pd(r + 12), xj, s3);
        s4 = _mm256_fmadd_pd(_mm256_load_pd(r + 16), xj, s4);
    }
    alignas(32) double t[20];
    _mm256_store_pd(t + 0,  s0);
    _mm256_store_pd(t + 4,  s1);
    _mm256_store_pd(t + 8,  s2);
    _mm256_store_pd(t + 12, s3);
    _mm256_store_pd(t + 16, s4);
    std::memcpy(y, t, sizeof(double) * size_t(n));
}
"""

NULL_CPP = r"""
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <vector>
#include "gmk_dk_runtime.h"
#include MODEL_HEADER
int main(int argc, char** argv) {
    if (argc < 3) return 2;
    const char* mode = argv[1];
    const char* path = argv[2];
    const double sr = 48000.0, kPi = 3.14159265358979323846;
    const gmkdk::Config& cfg = *discrete_preamp::configs[0];
    const int n = 48000;
    const double freqs[2] = {1000.0, 15000.0};
    const double amps[2]  = {0.1, 2.0};
    const char* names[2]  = {"1kHz_0.1FS", "15kHz_2.0FS"};
    std::vector<double> buf(static_cast<std::size_t>(n) * 2, 0.0);
    for (int ci = 0; ci < 2; ++ci) {
        gmkdk::Model m;
        m.prepare(cfg, sr, nullptr);
        const double w = 2.0 * kPi * freqs[ci] / sr;
        for (int i = 0; i < n; ++i) {
            buf[static_cast<std::size_t>(ci * n + i)] = m.process(amps[ci] * std::sin(w * i));
        }
    }
    if (std::string(mode) == "dump") {
        FILE* f = std::fopen(path, "wb");
        if (!f) return 3;
        std::fwrite(buf.data(), sizeof(double), buf.size(), f);
        std::fclose(f);
        return 0;
    }
    std::vector<double> ref(buf.size(), 0.0);
    FILE* f = std::fopen(path, "rb");
    if (!f) return 4;
    const std::size_t got = std::fread(ref.data(), sizeof(double), ref.size(), f);
    std::fclose(f);
    if (got != ref.size()) return 5;
    std::printf("{");
    for (int ci = 0; ci < 2; ++ci) {
        double d2 = 0.0, r2 = 0.0, pk = 0.0;
        for (int i = 0; i < n; ++i) {
            const std::size_t idx = static_cast<std::size_t>(ci * n + i);
            const double d = buf[idx] - ref[idx];
            d2 += d * d;
            r2 += ref[idx] * ref[idx];
            pk = std::max(pk, std::fabs(d));
        }
        const double rmsDb = (d2 == 0.0) ? -300.0 : 20.0 * std::log10(std::sqrt(d2) / (std::sqrt(r2) + 1e-30));
        std::printf("\"%s\":{\"rms_delta_db\":%.2f,\"max_abs\":%.3e}%s",
                    names[ci], rmsDb, pk, ci == 0 ? "," : "");
    }
    std::printf("}\n");
    return 0;
}
"""


def apply_col20_mitigation(runtime_text: str) -> str:
    """Apply minimal AVX2 column-major LU/solve/gemvT patch for 17 <= NV <= 20."""
    s = runtime_text
    replacements = [
        (
            "GMK_AVX2_FN inline void stereoPinAvx2(",
            COL20_AVX2_CODE + "\nGMK_AVX2_FN inline void stereoPinAvx2(",
        ),
        (
            "alignas(32) double JluCol[16 * 16]{};",
            "alignas(32) double JluCol[16 * 16]{};\n"
            "    alignas(32) double KmT20[20 * 20]{};\n"
            "    alignas(32) double JluCol20[20 * 20]{};\n"
            "    bool hasKmT20 = false;",
        ),
        (
            "void syncKmT() noexcept {",
            "void syncKmT() noexcept {\n"
            "#ifdef GMK_X64_AVX2\n"
            "        hasKmT20 = false;\n"
            "        if (hasAvx2 && nv >= 17 && nv <= 20) {\n"
            "            std::memset(KmT20, 0, sizeof(KmT20));\n"
            "            for (int l = 0; l < nv; ++l)\n"
            "                for (int i = 0; i < nv; ++i)\n"
            "                    KmT20[l * 20 + i] = Km[size_t(i) * size_t(nv) + size_t(l)];\n"
            "            hasKmT20 = true;\n"
            "        }\n"
            "#endif",
        ),
        (
            "template <int N> void refreshJN() noexcept {",
            "template <int N> void refreshJN() noexcept {\n"
            "#ifdef GMK_X64_AVX2\n"
            "        if constexpr (N == 0) {\n"
            "            if (hasKmT20) {\n"
            "                luFactor_col20_avx2<20>(KmT20, Ji.data(), blk.data(), bsz.data(), nv, JluCol20, jpiv.data(), invd.data());\n"
            "                luValid = true;\n"
            "                return;\n"
            "            }\n"
            "        }\n"
            "#endif",
        ),
        (
            "template <int N> void luSolveN(double* b) const noexcept {",
            "template <int N> void luSolveN(double* b) const noexcept {\n"
            "#ifdef GMK_X64_AVX2\n"
            "        if constexpr (N == 0) {\n"
            "            if (hasKmT20) {\n"
            "                switch (nv) {\n"
            "                    case 17: luSolveCol20_N_avx2<17>(JluCol20, jpiv.data(), invd.data(), b); return;\n"
            "                    case 18: luSolveCol20_N_avx2<18>(JluCol20, jpiv.data(), invd.data(), b); return;\n"
            "                    case 19: luSolveCol20_N_avx2<19>(JluCol20, jpiv.data(), invd.data(), b); return;\n"
            "                    case 20: luSolveCol20_N_avx2<20>(JluCol20, jpiv.data(), invd.data(), b); return;\n"
            "                    default: break;\n"
            "                }\n"
            "            }\n"
            "        }\n"
            "#endif",
        ),
        (
            "else gemv(Km.data(), nv, nv, cur.data(), gtmp.data(), hasAvx2);",
            "\n#ifdef GMK_X64_AVX2\n"
            "            else if (hasKmT20) gemvT_col20_avx2(KmT20, cur.data(), nv, gtmp.data());\n"
            "#endif\n"
            "            else gemv(Km.data(), nv, nv, cur.data(), gtmp.data(), hasAvx2);",
        ),
    ]
    for old, new in replacements:
        if old not in s:
            raise ValueError(f"Anchor not found in gmk_dk_runtime.h: {old!r}")
        s = s.replace(old, new, 1)
    return s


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


def run_benchmark() -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="s11a_bench_") as td:
        tmp = Path(td)
        model_h = emit_discrete_preamp(tmp)
        patch_inc = tmp / "patch_inc"
        patch_inc.mkdir()
        (patch_inc / "gmk_dk_runtime.h").write_text(
            apply_col20_mitigation(RUNTIME_H.read_text(encoding="utf-8")),
            encoding="utf-8",
        )
        null_cpp = tmp / "null_cmp.cpp"
        null_cpp.write_text(NULL_CPP, encoding="utf-8")

        def compile_bin(src: Path, out: Path, extra_inc: list[Path]) -> None:
            cmd = ["g++", "-std=c++17", "-O3", "-Wall", "-Wextra", "-Werror"]
            for inc in extra_inc:
                cmd.append(f"-I{inc}")
            cmd.extend([
                f'-DMODEL_HEADER="{model_h}"',
                "-DMODEL_NS=discrete_preamp",
                '-DMODEL_NAME="discrete_preamp"',
                str(src), "-o", str(out),
            ])
            subprocess.run(cmd, check=True)

        stress_base = tmp / "stress_base"
        stress_mit = tmp / "stress_mit"
        null_base = tmp / "null_base"
        null_mit = tmp / "null_mit"
        ref_bin = tmp / "ref.bin"

        compile_bin(STRESS_CPP, stress_base, [TEMPLATES_DIR])
        compile_bin(STRESS_CPP, stress_mit, [patch_inc, TEMPLATES_DIR])
        compile_bin(null_cpp, null_base, [TEMPLATES_DIR])
        compile_bin(null_cpp, null_mit, [patch_inc, TEMPLATES_DIR])

        base_res = json.loads(subprocess.check_output([str(stress_base), "--json"], text=True))
        mit_res = json.loads(subprocess.check_output([str(stress_mit), "--json"], text=True))
        subprocess.run([str(null_base), "dump", str(ref_bin)], check=True)
        null_res = json.loads(subprocess.check_output([str(null_mit), "cmp", str(ref_bin)], text=True))

        return {
            "model": "discrete_preamp",
            "baseline": base_res,
            "mitigated": mit_res,
            "null_delta": null_res,
            "target_15k20_us": 20.83,
            "target_met": bool(mit_res["s6"]["c15k_20"]["us"] < 20.83 and mit_res["pass"]),
        }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="Print JSON output")
    args = ap.parse_args()
    result = run_benchmark()
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        b = result["baseline"]["s6"]
        m = result["mitigated"]["s6"]
        nd = result["null_delta"]
        print(f"1kHz_0.1FS : {b['c1k_01']['us']:.4f} -> {m['c1k_01']['us']:.4f} us/smp (null {nd['1kHz_0.1FS']['rms_delta_db']:.2f} dB)")
        print(f"15kHz_0.5FS: {b['c15k_05']['us']:.4f} -> {m['c15k_05']['us']:.4f} us/smp")
        print(f"15kHz_2.0FS: {b['c15k_20']['us']:.4f} -> {m['c15k_20']['us']:.4f} us/smp (null {nd['15kHz_2.0FS']['rms_delta_db']:.2f} dB)")
        print(f"target_met : {result['target_met']}")
    return 0 if result["target_met"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
