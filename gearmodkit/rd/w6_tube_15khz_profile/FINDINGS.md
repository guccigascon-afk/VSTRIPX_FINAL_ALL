# W6-T1 Findings: `tube 96kHz 15kHz_loud` `maxit=100 / 8.09x` Root-Cause Profile & A/B Benchmark

- **Task ID**: `W6-T1`
- **Date**: `2026-12-29`
- **Branch**: `rd/w6-tube-15khz-profile`
- **Base SHA**: `cdca74990322b7109c24a2541878922f25e28fe9` (`origin/feat/v1-kit-and-vstripx`, post-PR `#133` P3 `chordOnClamp`)
- **Circuit**: Koren triode gain stage with grid diode (`makeTubeStage()` from `gearmodkit/kit/tests/test_p21b_p3_chord_flatness.py`: `M=4, ns=1, nv=2, kind=4, mu=100, ex=1.4, kg1=1060, kp=600, kvb=300, isg=1e-9, ng=1.5, C_plate=47 pF`).
- **Stimuli (`fs=96000 Hz, N=4096`)**:
  - `1kHz_nom`: `0.5 * sin(2*pi*1000*i/fs)`
  - `15kHz_loud`: `6.0 * sin(2*pi*15000*i/fs)`
  - `step_clip`: `i < 16 ? 0.0 : ((i / 64) % 2 == 0 ? 12.0 : -12.0)`
- **Compile flags**: `-std=c++17 -O3 -Wall -Wextra -Werror -DGMK_DEV_MASK=((1u<<0)|(1u<<1)|(1u<<4)) -DGMK_DK_FASTPATH=0 -DGMK_DK_STEP_TOL=1e-7` (reference: `-DGMK_DK_STEP_TOL=0.0 -DGMK_DK_LIBM_REF`).

## 1. Root-Cause Telemetry (Instrumented Temp Copy of `gmk_dk_runtime.h`)

| Stimulus | `mean_it` | `p50` | `p95` | `p99` | `max_it` (`s`) | `hits>=20` | `hits>=100` | `fail100` | `damped` | `srcStep` | `clamps` (`vgkClamps`) | `dmax_grow` | `max_cd` (V) | `fails` | `nan_inf` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `1kHz_nom` | `1.7104` | `2` | `2` | `2` | `3` (`s=1`) | `0` | `0` | `0` | `0` | `0` | `0` (`0`) | `0` | `0.000000` | `0` | `0` |
| `15kHz_loud` | `13.8408` | `7` | `107` | `128` | `128` (`s=13`) | `255` | `255` | `255` | `255` | `0` | `16587` (`16587`) | `21448` | `5.222986` | `0` | `0` |
| `step_clip` | `1.1716` | `1` | `2` | `5` | `13` (`s=16`) | `0` | `0` | `0` | `0` | `0` | `33` (`33`) | `161` | `10.919345` | `0` | `0` |

- **`iter_ratio` (`15kHz_loud / 1kHz_nom`)**: `13.8408 / 1.7104 = 8.0921x` (exact match to dispatch `1.710 / 13.841 / 8.09x`).
- Every single `15kHz_loud` spike (`255 / 4096 = 6.23%` of samples) fails the undamped `newton(pin.data(), 100, GMK_DK_NEWTON_TOL, false, kStepTol)` call at `maxiter=100`, rolls back to `vprev`, enters `damped=true`, and converges in up to `28` additional iterations (`128` total). Zero samples fall through to `sourceStep()`.

## 2. Exact Verbatim Line-Number Anchors (Post-PR `#133` `cdca7499`)

- `gearmodkit/kit/templates/dk_rt/02_model_core.h`:
  - Line `738`: `if (!newton(pin.data(), 100, GMK_DK_NEWTON_TOL, false, kStepTol)) {`
  - Line `740`: `if (!newton(pin.data(), 200, GMK_DK_NEWTON_TOL, true) && !sourceStep()) {`
- `gearmodkit/kit/templates/dk_rt/04_model_newton.h`:
  - Lines `883-890`: `limit()` for `d.kind == 4` (uses `pnjlim(b, vold[k + 1], vt, vcrit[k + 1])` when `p[5] > 0.0 && !(p[7] > 0.0)`).
  - Line `1590`: `template <int N> bool newtonN(const double* p, int maxiter, double tol, bool damped, double stepTol) noexcept {`
  - Line `1595`: `const bool needJ = it == 1 || !luValid || damped || (it == 2 && prev > 1e-2);`
  - Line `1634`: `bool clamped = limit(vn.data(), v.data());`
  - Lines `1639-1648`: `if (damped) {` backtracking loop (`while (lam > 1e-4 && !(rn < rmax))`).
  - Lines `1683-1693`: P3 `chordOnClamp` `if (clamped) { if (!damped && luValid && !windupChanged(it) && clampDelta <= 0.1 ... ) ... } else if (dmax > 0.25 * prev || windupChanged(it)) { luValid = false; chordOnClamp = 0; }`.
- `gearmodkit/kit/templates/dk_rt/01_preamble_simd.h`:
  - Lines `220-226`: `pnjlim()` only clamps when `vnew > vcrit && std::fabs(vnew - vold) > 2 * vt`. Negative-going steps are completely unclamped.
- `gearmodkit/kit/templates/gmk_dk_runtime.h`:
  - Lines `5195-5263`: bundled `newtonN()` mirror (`5239`: `bool clamped = limit(vn.data(), v.data());`, `5244`: `if (damped) {`).

## 3. Exact 4-Cycle Limit Orbit Trace at `s=13` (`15kHz_loud`)

True solution (converged by damped fallback): `v_pk = 99.422850 V`, `v_gk = 0.357710 V`, `rmax = 2.842171e-14`.

| Pass | `it` | `v_pk` (V) | `v_gk` (V) | `dv_pk` (V) | `dv_gk` (V) | `post_pk` (V) | `post_gk` (V) | `clamped` | `clamp_delta` (V) | `rmax` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| undamped | `1` | `247.243548` | `0.126090` | `-1.794261e+02` | `8.373970e-01` | `67.817399` | `0.247031` | `1` | `0.716456` | `3.750680e+02` |
| undamped | `2` | `67.817399` | `0.247031` | `1.962727e+01` | `3.663191e-01` | `87.444667` | `0.613350` | `0` | `0.000000` | `9.413152e+01` |
| undamped | `3` | `87.444667` | `0.613350` | `1.308532e+04` | `-2.388005e+02` | `13172.763853` | `-238.187173` | `0` | `0.000000` | `4.670524e+02` |
| undamped | `4` | `13172.763853` | `-238.187173` | `-1.292270e+04` | `2.391877e+02` | `250.062914` | `0.126090` | `1` | `0.874481` | `1.293128e+04` |
| undamped | `5` | `250.062914` | `0.126090` | `-1.819670e+02` | `8.373970e-01` | `68.095897` | `0.247031` | `1` | `0.716456` | `3.836396e+02` |
| undamped | `6` | `68.095897` | `0.247031` | `1.930770e+01` | `3.663191e-01` | `87.403598` | `0.613350` | `0` | `0.000000` | `9.347108e+01` |
| undamped | `7` | `87.403598` | `0.613350` | `1.309728e+04` | `-2.388005e+02` | `13184.683561` | `-238.187173` | `0` | `0.000000` | `4.670524e+02` |
| undamped | `8` | `13184.683561` | `-238.187173` | `-1.293461e+04` | `2.391877e+02` | `250.070919` | `0.126090` | `1` | `0.874481` | `1.294333e+04` |

- **Mechanism**: When `v_gk` reaches `+0.613 V` (`it=2`), the exponential grid-diode slope explodes and the undamped Newton step shoots negative (`dv_gk = -238.80 V`, coupled via `mu = 100` to `dv_pk = +13,085.32 V`). Because `pnjlim()` does not clamp negative-going steps, `it=3` lands at `(13172.76, -238.19)`. On `it=4`, the step shoots positive and `pnjlim()` clamps `v_gk` right back to `0.126090 V`, locking the undamped loop into a 4-cycle limit orbit until `maxiter=100`.
- **Why PR `#133` P3 `chordOnClamp` had `delta_it=+0.000`**: Every clamped step in the orbit has `clamp_delta = 0.716456 V` or `0.874481 V` (7.2x–8.7x above P3's `clampDelta <= 0.1` gate), and `it=3` invalidates `luValid` via `dmax > 0.25 * prev`.
- **Post-PR `#133` P3 Interaction Note**: Changing only `if (damped)` to `if (damped || it >= 12)` without updating `needJ` and P3's `!damped` guard lets `chordOnClamp` reuse stale LU during early damping, degrading `MIT_D` from `7.955` iters (`4.651x`) to `8.921` iters (`5.216x`, `max_it=34`). Using `const bool useDamp = damped || it >= 12;` across `needJ`, `if (useDamp)`, and `!useDamp` in `chordOnClamp` eliminates that interaction cleanly.

## 4. Interleaved A/B Mitigation Benchmark (5 Trials, Median `ns/smp`, Isolated Temp Copies)

Variants tested against unpatched `BASE` and reference `REF` (`-DGMK_DK_STEP_TOL=0.0 -DGMK_DK_LIBM_REF`):
- `MIT_D_early_damp_only`: minimal `useDamp = damped || it >= 12` in `newtonN()` applied to `needJ`, `if (useDamp)`, and P3 `!useDamp` `chordOnClamp` guard.
- `MIT_B_bt_early_damp`: overshoot step backtracking (`lam *= 0.5`, up to 12 halvings when `!damped && it >= 2 && it < 12 && dtry > 2.0 * prev`) plus `useDamp = damped || it >= 12`.

| Variant | Stimulus | `mean_it` | `max_it` | `hits>=100` | `iter_ratio` | `med_ns/smp` | `null_vs_base` (RMS / Peak dB) | `null_vs_ref` (RMS / Peak dB) | `fails` / `nan_inf` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `BASE` | `1kHz_nom` | `1.7104` | `3` | `0` | `8.0921x` | `301.0` | `-300.0 / -300.0` | `-202.6 / -187.9` | `0 / 0` |
| `BASE` | `15kHz_loud` | `13.8408` | `100` | `255` | `8.0921x` | `2374.3` | `-300.0 / -300.0` | `-190.9 / -185.4` | `0 / 0` |
| `BASE` | `step_clip` | `1.1716` | `13` | `0` | `8.0921x` | `192.7` | `-300.0 / -300.0` | `-213.6 / -196.4` | `0 / 0` |
| `MIT_B_bt_early_damp` | `1kHz_nom` | `1.7104` | `3` | `0` | `4.340x` | `306.6` | `-300.0 / -300.0` | `-202.6 / -187.9` | `0 / 0` |
| `MIT_B_bt_early_damp` | `15kHz_loud` | `7.424` | `16` | `0` | `4.340x` | `1168.9` | `-192.3 / -186.8` | `-191.5 / -185.4` | `0 / 0` |
| `MIT_B_bt_early_damp` | `step_clip` | `1.218` | `14` | `0` | `4.340x` | `212.2` | `-213.6 / -196.4` | `-260.5 / -245.1` | `0 / 0` |
| `MIT_D_early_damp_only` | `1kHz_nom` | `1.7104` | `3` | `0` | `4.651x` | `304.4` | `-300.0 / -300.0` | `-202.6 / -187.9` | `0 / 0` |
| `MIT_D_early_damp_only` | `15kHz_loud` | `7.955` | `23` | `0` | `4.651x` | `1295.3` | `-193.9 / -185.8` | `-193.5 / -185.4` | `0 / 0` |
| `MIT_D_early_damp_only` | `step_clip` | `1.172` | `13` | `0` | `4.651x` | `197.1` | `-230.8 / -198.6` | `-213.7 / -196.4` | `0 / 0` |

### Summary Deltas vs `BASE` on `15kHz_loud` (Host-Dependent Timing Note)
- `MIT_B_bt_early_damp`: `hits>=100`: `255 -> 0`; `mean_it`: `13.841 -> 7.424` (`-46.4%`); `iter_ratio`: `8.092x -> 4.340x`; `med_ns/smp`: `2374.3 -> 1168.9` (`2.03x` faster, `-50.8%` on this VM); `max_it`: `100 -> 16`; fidelity `<= -185.4 dB` vs both `BASE` and `REF`. Minor `step_clip` overhead: `+0.046` mean iters (`+19.5 ns/smp`).
- `MIT_D_early_damp_only`: `hits>=100`: `255 -> 0`; `mean_it`: `13.841 -> 7.955` (`-42.5%`); `iter_ratio`: `8.092x -> 4.651x`; `med_ns/smp`: `2374.3 -> 1295.3` (`1.83x` faster, `-45.4%` on this VM); `max_it`: `100 -> 23`; fidelity `<= -185.4 dB` vs both `BASE` and `REF`. Zero `step_clip` iteration regression (`1.172 -> 1.172`, `max_it=13`).

## 5. Next-Step Patch Spec for `dk_rt/` Promotion

1. **Recommended minimal promotion candidate**: `MIT_D_early_damp_only` (`const bool useDamp = damped || it >= 12;` wired into `needJ` at line `1595`, `if (useDamp)` at line `1639`, and `!useDamp` in P3 `chordOnClamp` at line `1684` of `gearmodkit/kit/templates/dk_rt/04_model_newton.h`, regenerated into `gmk_dk_runtime.h`). Zero regression on `1kHz_nom` (bit-identical `-300.0 dB`) or `step_clip`, eliminates `255/255` `maxiter=100` limit-orbit hangs, and cuts `15kHz_loud` latency nearly in half (`~1.83x–1.90x`).
2. **Optional follow-up**: If further `15kHz_loud` reduction below `4.4x` is desired, test a `pnjlim` / `gridStepLimit` negative-going step guard for `d.kind == 4` or `MIT_B_bt_early_damp` across diode/BJT/pentode regression suites (`test_p21b_p1_p2_simd.py`, `test_tube_grid_current.py`, `test_m3a_cpp_rt.py`) before promoting.
3. **RT safety**: Both `MIT_D` and `MIT_B` introduce `0` heap allocations, `0` NaN/Inf, and pass `-O3 -Wall -Wextra -Werror` + ASan/UBSan cleanly.
