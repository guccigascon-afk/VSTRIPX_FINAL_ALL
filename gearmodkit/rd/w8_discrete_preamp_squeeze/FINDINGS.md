# W8-T4 Findings: `discrete_preamp` (`E-10`, `NV=18`/`col20`) White-Box CPU Squeeze

- **Date:** 2026-12-29 (NZDT)
- **Branch / Base SHA:** `rd/w8-discrete-preamp-squeeze` / `7d5eff601c5f8013d6235c1f8ba6bd0a4320717a`
- **Host CPU:** `Intel(R) Xeon(R) Platinum 8481C` (AVX2, FMA, AVX-512; `g++ 12.2.0`)
- **Circuit:** `gearmodkit/fixtures/bridge_suite/discrete_preamp.net` (`M=49`, `NS=6`, `NV=18`: 4× `1N4148` diodes `RS=0` + 7× BJT `BC550C`/`BC557B` `NKF=0.5`, `VBBE=0`, `ISE!=0`, `ISC!=0`). Note: the emitted fixture is `NV=18` (covered by the `17 <= NV <= 20` `col20` specialization from S11a / PR #126).
- **Locked paths touched:** `gearmodkit/rd/w8_discrete_preamp_squeeze/{bench_w8_preamp_squeeze.py,test_w8_preamp_squeeze.py,FINDINGS.md}` (0 diff in `gearmodkit/kit/*`, `gmk_dk_runtime.h`, `MANIFEST`, `ops/*`, `s11a_*`, `s13a_*`).
- **Status:** **Clears `20.83 us/smp` 1-core @ 48 kHz budget with `~14%` margin (`17.9660 us/smp` median / `86.25%` core with `-O3 -mavx2 -mfma`, `18.4172 us/smp` / `88.42%` core with `-O3 -march=native`), beating PR #126 `col20` by `-15.1%` (`2.24×` vs unmodified baseline) at `RMS null = -182.00 dB` (`0` fails, `0` NaN/Inf). Stretch target `< 15.0 us/smp` NOT reached on this host without sacrificing quadratic Newton convergence or white-box accuracy.**

## 1. Root-Cause Profile (`col20` on `15 kHz @ 2.0 FS`, 48 kHz SR)

Instrumented `rdtsc` profiling of `col20` (`n_eval=1,017,003`, `avg_it=21.174`, `n_clamp=565,599` / `55.6%`, `n_refj=844,702` / `83.1%`):

| Hot-Loop Phase | Cycles / Sample | Share | Calls / Sample | Cycles / Call |
|---|---:|---:|---:|---:|
| `refj` (`refreshJN<0>` + `luFactor_col20_avx2`) | `18,887` | `46.1%` | `17.60` | `1,073` |
| `eval` (`evalSemiIL`: 4 diodes + 7 BJTs) | `12,460` | `30.4%` | `21.19` | `588` |
| `sol` (`luSolveCol20_N_avx2<18>`) | `5,170` | `12.6%` | `21.17` | `244` |
| `lim` (`pnjlim`) | `3,096` | `7.5%` | `21.19` | `146` |
| `gemv` (`gemvT_col20_avx2`) | `1,400` | `3.4%` | `21.19` | — |

Key observations:
1. `evalSemiIL` only vectorized `bjt4HighInjAvx2` (div/sqrt/div) for the first 4 BJTs, leaving the remaining 3 BJTs (`43%`) and all Ebers-Moll current/Jacobian arithmetic scalar.
2. `newtonN<0>` copied the entire `18×18` `Ji` matrix (`2,592 B`) into `Jf` on every refactor (`~2.19 GB` per 48k-sample block) even though `tryKeptN` only hit `980 / 844,702` (`0.12%`).
3. `luFactor_col20_avx2` ran a full `k+1..n-1` pivot search on every column even when `|ck[k]| >= 1.0`.
4. `luSolveCol20_N_avx2<18>` executed `std::memset(bt, 0, sizeof(bt))` on every solve.

## 2. Interleaved A/B Results (`ABABAB...` rotated, `5` trials, `48,000` smp @ 48 kHz)

### A. `-O3 -mavx2 -mfma -Wall -Wextra -Werror`

| Variant | `15k @ 2.0 FS` med (`us/smp`) | mean (`us/smp`) | Trials (`us/smp`) | `avg_it` | Fails / NaN | `RMS null` (dB) | `1k @ 0.5 FS` med (`us/smp`) | `1k` null (dB) | vs `col20` |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| `base_unmod` | `40.3083` | `40.4179` | `40.31, 40.69, 40.71, 40.09, 40.29` | `21.193` | `0 / 0` | `-300.00` | `3.3560` | `-300.00` | — |
| `col20` (PR #126) | `21.1672` | `21.1237` | `20.99, 21.20, 21.30, 21.17, 20.97` | `21.174` | `0 / 0` | `-181.81` | `1.7466` | `-235.44` | `0.00%` |
| `w1_avx2_bjt` | `20.1151` | `20.0605` | `19.81, 20.35, 19.89, 20.12, 20.14` | `21.194` | `0 / 0` | `-180.78` | `1.6901` | `-227.74` | `-4.97%` |
| `w2_chord_newton` | `21.6106` | `21.6235` | `21.43, 21.64, 21.57, 21.61, 21.87` | `23.062` | `0 / 0` | `-168.53` | `1.8076` | `-226.09` | `+2.10%` |
| `w3_schur_s13a` | `37.2018` | `37.1593` | `36.76, 37.48, 37.00, 37.35, 37.20` | `20.993` | `0 / 0` | `-168.96` | `2.9925` | `-155.23` | `+75.75%` |
| **`combined`** | **`17.9660`** | **`17.9499`** | `17.97, 18.03, 17.80, 18.06, 17.89` | `21.179` | **`0 / 0`** | **`-182.00`** | **`1.5102`** | **`-230.39`** | **`-15.12%`** |

### B. `-O3 -march=native -Wall -Wextra -Werror`

| Variant | `15k @ 2.0 FS` med (`us/smp`) | mean (`us/smp`) | Trials (`us/smp`) | `avg_it` | Fails / NaN | `RMS null` (dB) | `1k @ 0.5 FS` med (`us/smp`) | `1k` null (dB) | vs `col20` |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| `base_unmod` | `39.2522` | `39.3979` | `39.25, 39.14, 39.66, 39.11, 39.83` | `21.193` | `0 / 0` | `-300.00` | `3.3220` | `-300.00` | — |
| `col20` (PR #126) | `21.6864` | `21.6968` | `21.69, 21.92, 21.73, 21.58, 21.57` | `21.174` | `0 / 0` | `-181.81` | `1.9104` | `-235.44` | `0.00%` |
| `w1_avx2_bjt` | `20.3477` | `20.3068` | `20.55, 20.45, 20.15, 20.35, 20.04` | `21.194` | `0 / 0` | `-180.78` | `1.8338` | `-227.74` | `-6.17%` |
| `w2_chord_newton` | `22.3986` | `22.3863` | `22.46, 22.40, 22.43, 22.32, 22.32` | `23.062` | `0 / 0` | `-168.53` | `1.9511` | `-226.09` | `+3.28%` |
| `w3_schur_s13a` | `37.1798` | `37.1231` | `37.01, 37.20, 36.78, 37.18, 37.45` | `20.993` | `0 / 0` | `-168.96` | `2.9895` | `-155.23` | `+71.44%` |
| **`combined`** | **`18.4172`** | **`18.5407`** | `19.08, 18.36, 18.22, 18.42, 18.63` | `21.179` | **`0 / 0`** | **`-182.00`** | **`1.6676`** | **`-230.39`** | **`-15.07%`** |

## 3. Verdict on Each Workaround

1. **`w1_avx2_bjt` (SoA-prepacked Full AVX2 Batched Diode + BJT Ebers-Moll, unaligned `_mm256_loadu_pd`/`_mm256_storeu_pd`) — WIN (`-5.0%` to `-6.2%` vs `col20`, `-180.78 dB` null):**
   Prepacking `d.p[]` / `d.c[]` once in `syncKmT()` eliminates per-call gather loops, evaluates all 4 diodes and all 7 BJTs in 4-wide AVX2 passes, and skips redundant `Jo` zeroing.
2. **`w2_chord_newton` (Selective Jacobian Reuse with strict residual-drop guard `rmax < 0.5 * prevRmax`, `chordAge < 4`) — LOSS (`+2.1%` to `+3.3%` vs `col20`):**
   Even with a strict residual-drop guard, reusing a stale Jacobian inside the exponential BJT knee drops quadratic convergence (`avg_it 21.174 -> 23.062`, `+1.89` extra iterations), outweighing saved factorizations. Relaxing the clamp guard (`allow_clamp=True`) diverged (`278–714 us/smp`, `1,504–12,444` fails, `null_db -6.51` to `-0.08 dB`).
3. **`w3_schur_s13a` (S13a Block Schur-Complement Solver, `B=64`, scalar fallback) — LOSS (`+71.4%` to `+75.8%` vs `col20`):**
   At `15 kHz @ 2.0 FS` (and even `1 kHz @ 0.5 FS` with closed-loop gain), all 18 ports are active so `SchurBlockSolver<64>` always bails out to scalar `processFullNewton()`, losing the AVX2 `col20` + batched `eval` speedup.
4. **Additional `combined` micro-wins (stack cleanly on `w1_avx2_bjt`, `-182.00 dB` null):**
   - **Threshold pivot (`if (std::fabs(ck[k]) < 1.0)`):** skips inner pivot scan on diagonally dominant columns (`-1.55 us/smp` standalone vs `col20`, `null_db=-182.16 dB`).
   - **No-`memset` `luSolveCol20_N_avx2`:** zero-pads only the tail `N..19` with unaligned `_mm256_loadu_pd` (`-0.23 us/smp`).
   - **Block-only `Jf` copy:** copies only `blk/bsz` non-zero block entries instead of full `N*N` `memcpy`.

## 4. Exact Porting Notes for `gearmodkit/kit/templates/dk_rt/*`

- **`01_preamble_simd.h`:** add `struct SoaBjtDiode` and `fastBjtDiodeSoa_avx2(...)` (strictly using unaligned `_mm256_loadu_pd` / `_mm256_storeu_pd`). Keep all existing `col20` helpers (`luFactor_col20_avx2`, `luSolveCol20_N_avx2`, `gemvT_col20_avx2`) with the `if (best < 1.0)` threshold pivot guard (fallback to full partial pivot when small) and tail-only zeroing in `luSolveCol20_N_avx2`.
- **`02_model_core.h`:** add `SoaBjtDiode soaBjt{};` member and populate it in `syncKmT()` only when all devices are `kind==0 (RS==0)` or `kind==1 (NKF==0.5, VBBE==0, ISE!=0, ISC!=0)` and `nDio <= 8, nBjt <= 8`.
- **`04_model_newton.h`:**
  - Early-return from `evalSemiIL()` to `fastBjtDiodeSoa_avx2(...)` when `soaBjt.active` is true (guarded by `#if defined(GMK_X64_AVX2) && !defined(GMK_DK_LIBM_REF)`).
  - Replace full `std::memcpy(Jf.data(), Ji.data(), sizeof(double)*n*n)` inside `newtonN<N>` with the block-diagonal `blk[q]..blk[q]+bsz[q]` copy.
- **Note:** Always run the full S1..S6 stress suite across BJT/diode fixtures before upstreaming threshold pivoting to confirm zero conditioning regressions on ill-conditioned high-gain stages.
- **Reproduce:** `python3 -I gearmodkit/rd/w8_discrete_preamp_squeeze/bench_w8_preamp_squeeze.py --flags avx2 --trials 5 --json`
