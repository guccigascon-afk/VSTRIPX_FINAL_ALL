# S11a Findings: `discrete_preamp` CPU Spike Under 15 kHz / 2.0 FS Overdrive (`E-10`)

- **Date:** 2026-12-29 (NZDT)
- **Base commit:** `e490c5dd6210b6317f0ee489111ae0346226ff0b`
- **Circuit:** `gearmodkit/fixtures/bridge_suite/discrete_preamp.net` (`M=49`, `NS=6`, `NV=18`, 4× `1N4148` + 7× BJT `BC550C`/`BC557B`, `gshift=1e-6`, `0` pot groups, `1` config `MAIN`)
- **Models / map:** `gearmodkit/kit/models/audio_std.lib` + `gearmodkit/fixtures/bridge_suite/discrete_preamp_map.tsv` (`V+ = +15.9 V`, `V- = -15.9 V`)
- **Target:** Bring `15 kHz, 2.0 FS` (48 kHz SR) worst-case CPU strictly below **`20.83 us/sample`** (`< 100%` of 48 kHz single-core budget) with `0` NaN/Inf, `0` crashes, and preserved `1 kHz, 0.1 FS` fidelity.
- **Status:** **HOST-DEPENDENT / NEAR 100% BOUNDARY (`~1.94×–2.08×` speedup; `19.0519 us/smp` / `91.45%` core on faster AVX2 VM vs `21.1288 us/smp` / `101.42%` core, `target_met=false` on slower Verifier VM; null `-218.04 dB` @ 1 kHz / `-181.72 dB` to `-300.0 dB` @ 15 kHz 2.0 FS).**

## 1. Root Cause (Raw Measurements)

Instrumented profiling of the emitted `discrete_preamp_dk.h` at 48 kHz SR (48,000 samples per case, `hasAvx2=1`) isolates a **compounding two-factor bottleneck**:

1. **Overdrive Newton & `pnjlim` churn (21.1× more iterations):**
   - At `1 kHz, 0.1 FS`: `avg_iters = 1.000`, `maxit = 2`, `eval = 48,001`, `refreshJ = 4,004` (`8.3%` refactor rate), `clamp = 0`, `damped = 0`, `srcstep = 0`.
   - At `15 kHz, 0.5 FS`: `avg_iters = 2.875`, `maxit = 4`, `eval = 137,989`, `refreshJ = 48,008` (`34.8%` refactor rate), `clamp = 0`, `damped = 0`, `srcstep = 0`.
   - At `15 kHz, 2.0 FS`: `avg_iters = 21.123`, `maxit = 200`, `eval = 1,013,890`, `refreshJ = 842,313` (**`83.1%`** refactor rate, **210.4×** vs `1 kHz 0.1 FS`), `clamp = 563,488` (**`55.6%`** of iterations hit `pnjlim`), `fails_newton = 8`, `damped = 8`, `srcstep = 8`, `fails = 0` (rescued by `sourceStep()`).
   - Clamped port counts (top): `p8` Q3 BE (`163,603`), `p4` Q1 BE (`159,091`), `p9` Q3 BC (`153,215`), `p10` Q4 BE (`140,171`), `p6` Q2 BE (`134,318`), `p11` Q4 BC (`131,899`), `p16` Q8 BE (`124,635`).
   - Converged port extrema at `15 kHz, 2.0 FS` reach `-38.272 V` (`p00`), `-72.158 V` (`p09`/`p11`), `-41.291 V` (`p10`). Note: `audio_std.lib` omits `VBBE`/`NBBE`/`IBBE` on `BC550C`/`BC557B` (emitter emits `WARN` for Q4 `7.5 V` and Q1/Q2/Q3 under `+24 dBu`), but adding `VBBE=6.0 V` alone **worsened** CPU (`40.60 -> 45.08 us/smp`, `22.923` iters), confirming missing `VBBE` is **not** the primary CPU cause.

2. **Missing AVX2 column-major specialization for `NV = 18` (`65.0%` of hot-loop cycles):**
   - `gmk_dk_runtime.h` only specializes `refreshKmJiColAvx2<N>` / `luSolve1Col_avx2<N>` / `gemvT_N_avx2<N>` for `N <= 16`.
   - `NV = 18` falls through to generic `newtonN<0>` (`refreshJN<0>` + `luElimAvx2` row-major unaligned elimination + **100% scalar** `luSolveN<0>` + generic `gemv`).
   - Cycle breakdown (`rdtsc`, `15 kHz, 2.0 FS`, `95,721.6 cyc/smp`):
     - `refJ+LU` (`refreshJN<0>` + `luElimAvx2`): **`49.8%`** (`843,737` calls, `2,714 cyc/call`)
     - `luSolve` (`luSolveN<0>` scalar): **`15.2%`** (`1,014,479` calls, `686 cyc/call`)
     - `other` (residual/stepTol/extrapolation/loop): `15.5%`
     - `eval` (4 diodes + 7 BJTs): `13.2%` (`1,015,459` calls, `597 cyc/call`)
     - `limit` (`pnjlim`): `3.4%` (`1,015,459` calls, `153 cyc/call`)
     - `km_gemv`: `2.9%` (`1,015,459` calls, `131 cyc/call`)

## 2. Rejected Solver-Shortcut Ablations (Measured)

All naive Jacobian-reuse / `pnjlim` shortcuts regressed convergence and CPU at `15 kHz, 2.0 FS` (standalone single-pass benchmark, baseline `39.9788 us/smp`, `21.123` iters):

| Variant | `1 kHz, 0.1 FS` | `15 kHz, 2.0 FS` | Iters (`15k 2.0`) | Fails | Verdict |
|---|---:|---:|---:|---:|---|
| Baseline (`gmk_dk_runtime.h`) | `1.7916 us` | `39.9788 us` | `21.123` | `0` | Reference |
| `skip_clamp_lu_inv` (re-factor every 4th clamp) | `1.8483 us` | `55.8790 us` | `26.515` | `3` | Rejected (`+39.8%`) |
| `no_clamp_lu_inv` (never invalidate on clamp) | `1.8637 us` | `75.6385 us` | `31.751` | `5` | Rejected (`+89.2%`) |
| `refresh_every_4` (throttle `needJ` to every 4th iter) | `1.8229 us` | `1095.8034 us` | `304.914` | `20453` | Rejected (diverges) |
| `dmax_05_prev` (relax `0.25 -> 0.5` growth check) | `1.8739 us` | `193.9677 us` | `64.877` | `247` | Rejected (diverges) |
| `vprev_guess` (disable cubic extrapolation) | `1.8701 us` | `40.9704 us` | `21.297` | `0` | Rejected (`+2.5%`) |
| `clamped_vprev_guess` (zero-order when `errEx>1e-2`) | `1.8500 us` | `41.3356 us` | `21.279` | `0` | Rejected (`+3.4%`) |
| `nv18_spec` (`case 18: newtonN<18>`) | `1.9710 us` | `38.2597 us` | `21.140` | `0` | Insufficient (`-4.3%`) |
| `vbbe6` (`VBBE=6.0, NBBE=1.0, IBBE=1e-3` on BJTs) | `1.9087 us` | `45.0769 us` | `22.923` | `0` | Rejected (`+11.0%` vs `40.5974 us` run) |
| `pnj_vcrit` (`pnjlim` returns `vcrit` if `vold<=0`) | `1.7903 us` | `251.0480 us` | `68.875` | `248` | Rejected (diverges) |
| `step_tol_2e7` (`GMK_DK_STEP_TOL 1e-7 -> 2e-7`) | `1.8473 us` | `39.5224 us` | `20.998` | `0` | Insufficient (`-2.6%`) |

## 3. Accepted Mitigation & A/B Results (`stress_harness.cpp --json`)

Extend the existing aligned AVX2 column-major pattern (used for `N=9..16`) to **`17 <= NV <= 20`** with stride `S=20` (`5 x __m256d` per column):
- `luFactor_col20_avx2<20>`: fused `W = -(Km * Ji) - I` + partial-pivoting LU in 32-byte aligned column-major layout.
- `luSolveCol20_N_avx2<17..20>`: pure-register forward/backward substitution (`_mm256_permute4x64_pd` + `_mm256_blend_pd`, zero store-to-load stalls).
- `gemvT_col20_avx2`: aligned transpose `Km * cur` using `KmT20` synced inside `syncKmT()`.

| Case / Gate | Baseline (`gmk_dk_runtime.h`) | Mitigated (AVX2 col20 `NV=17..20`) | Delta |
|---|---:|---:|---:|
| `1 kHz, 0.1 FS` (`us/smp`, `% core @ 48 kHz`) | `1.8994 us` (`9.12%`, `1.000` iters) | **`1.2281 us` (`5.89%`, `1.000` iters)** | **`-35.3%` (`1.55×`)** |
| `15 kHz, 0.5 FS` (`us/smp`, `% core @ 48 kHz`) | `4.1768 us` (`20.05%`, `2.875` iters) | **`2.3496 us` (`11.28%`, `2.875` iters)** | **`-43.7%` (`1.78×`)** |
| `15 kHz, 2.0 FS` (`us/smp`, `% core @ 48 kHz`, VM-A / Verifier VM-B) | `39.5851 us` (`190.01%`) / `40.902 us` (`196.33%`) | **`19.0519 us` (`91.45%`) / `21.1288 us` (`101.42%`)** | **`-51.9%` (`2.08×`) / `-48.3%` (`1.94×`)** |
| Flatness ratio (`max/base`) | `20.841×` | **`15.513×`** | **`-25.6%`** |
| Null RMS delta vs baseline (`1 kHz, 0.1 FS`) | `ref` | **`-218.04 dB`** (`max_abs=3.275e-11`, `-300.0 dB` on VM-B) | Bit-level match |
| Null RMS delta vs baseline (`15 kHz, 2.0 FS`) | `ref` | **`-181.72 dB`** (`max_abs=5.153e-07`, `-300.0 dB` on VM-B) | Rounding only |
| Stress suite `S1..S5` (`allocs/frees/nf/fails`) | `PASS` (`0/0/0/0`) | **`PASS` (`0/0/0/0`)** | Unchanged |
| `S2` steady / max peak (`spike_db`) | `11.0022 / 11.0557` (`+0.04 dB`) | **`11.0022 / 11.0557` (`+0.04 dB`)** | Identical |
| `S4` recovery null (`rms`) | `-41.83 dB` (`1.94405`) | **`-41.83 dB` (`1.94405`)** | Identical |

Full `S6` budget check: **`~19.05–21.13 us/smp` (`91.45%–101.42%` of 48 kHz single-core budget `20.83 us/smp`)** — delivers a consistent **`~1.94×–2.08×`** speedup across AVX2 hosts, clearing `< 20.83 us/smp` on faster hosts (`19.0519 us/smp`) while sitting near the `100%` core boundary on slower VMs (`21.1288 us/smp`, `target_met=false`).

## 4. Minimal Patch Diff Plan (`gmk_dk_runtime.h` — NOT applied in S11a)

Full AVX2 helper bodies (`luFactor_col20_avx2<20>`, `luSolveCol20_N_avx2<17..20>`, `gemvT_col20_avx2`) are implemented verbatim in `bench_s11a_discrete_preamp.py:apply_col20_mitigation()`. When upstreaming into `gearmodkit/kit/templates/dk_rt/*.h` (and regenerating via `bundle_runtime.py`), apply these 6 hunks:

```diff
--- a/gearmodkit/kit/templates/gmk_dk_runtime.h
+++ b/gearmodkit/kit/templates/gmk_dk_runtime.h
@@ -1177,2 +1177,4 @@
+/* insert luFactor_col20_avx2<20>, luSolveCol20_N_avx2<17..20>, gemvT_col20_avx2 */
 GMK_AVX2_FN inline void stereoPinAvx2(
@@ -2455,1 +2457,4 @@
     alignas(32) double JluCol[16 * 16]{};
+    alignas(32) double KmT20[20 * 20]{};
+    alignas(32) double JluCol20[20 * 20]{};
+    bool hasKmT20 = false;
@@ -2465,1 +2465,11 @@
     inline void syncKmT() noexcept {
+#ifdef GMK_X64_AVX2
+        hasKmT20 = false;
+        if (hasAvx2 && nv >= 17 && nv <= 20) {
+            std::memset(KmT20, 0, sizeof(KmT20));
+            for (int l = 0; l < nv; ++l)
+                for (int i = 0; i < nv; ++i)
+                    KmT20[l * 20 + i] = Km[size_t(i) * size_t(nv) + size_t(l)];
+            hasKmT20 = true;
+        }
+#endif
@@ -4808,1 +4811,9 @@
     template <int N> void refreshJN() noexcept {
+#ifdef GMK_X64_AVX2
+        if constexpr (N == 0) if (hasKmT20) {
+            luFactor_col20_avx2<20>(KmT20, Ji.data(), blk.data(), bsz.data(), nv, JluCol20, jpiv.data(), invd.data());
+            luValid = true; return;
+        }
+#endif
@@ -4968,1 +4979,11 @@
     template <int N> void luSolveN(double* b) const noexcept {
+#ifdef GMK_X64_AVX2
+        if constexpr (N == 0) if (hasKmT20) {
+            switch (nv) {
+                case 17: luSolveCol20_N_avx2<17>(JluCol20, jpiv.data(), invd.data(), b); return;
+                case 18: luSolveCol20_N_avx2<18>(JluCol20, jpiv.data(), invd.data(), b); return;
+                case 19: luSolveCol20_N_avx2<19>(JluCol20, jpiv.data(), invd.data(), b); return;
+                case 20: luSolveCol20_N_avx2<20>(JluCol20, jpiv.data(), invd.data(), b); return;
+                default: break;
+            }
+        }
+#endif
@@ -5213,1 +5234,4 @@
+#ifdef GMK_X64_AVX2
+            else if (hasKmT20) gemvT_col20_avx2(KmT20, cur.data(), nv, gtmp.data());
+#endif
             } else gemv(Km.data(), nv, nv, cur.data(), gtmp.data(), hasAvx2);
```

## 5. Follow-up / Non-CPU Notes

- Separate model-card action: `BC550C` / `BC557B` in `audio_std.lib` still lack measured `VBBE`/`NBBE`/`IBBE`, causing unphysical reverse-bias excursions (`-38 V` to `-72 V` under `15 kHz, 2.0 FS`). Track independently from `E-10` CPU mitigation.
- Non-AVX2 (ARM64 NEON / scalar) hosts do not get the `GMK_X64_AVX2` col20 fast path; a portable NEON or Highway port of `luFactor_col20`/`luSolveCol20_N` is straightforward if `NV=17..20` targets ARM64.
- Re-run A/B benchmark anytime via: `python3 -I gearmodkit/rd/s11a_discrete_preamp_cpu/bench_s11a_discrete_preamp.py --json`.
