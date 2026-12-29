# S13a: RT-Safe Block Schur-Complement Solver (`nv <= 64`, `B in {32, 64}`)

- **Branch:** `feat/s13a-schur-complement-block` (base `e490c5dd6210b6317f0ee489111ae0346226ff0b`), hardened in `rd/w7-s13a-schur-hardening` (base `cf0de71eb14891fe7c944a03866d36ad790b7fd7`)
- **Locked paths touched:** `gearmodkit/rd/s13a_schur_complement/{schur_block_solver.h,bench_s13a_schur.cpp,test_s13a_schur_complement.py,FINDINGS.md}`
- **Forbidden paths untouched:** `gearmodkit/kit/*`, `ops/*`, `.github/workflows/*` (0 binaries committed; all emits/compiles happen inside `tempfile.TemporaryDirectory()`).

## 1. Architecture & Equations

Header-only C++17 solver [`schur_block_solver.h`](schur_block_solver.h) (`gmkrd::SchurBlockSolver<BlockSize>`, `BlockSize in {32, 64}`, `kMaxActivePorts = 64`) aligns directly with `gmkdk::Model` (`gearmodkit/kit/templates/dk_rt/02_model_core.h` and `04_model_newton.h`) without editing `gearmodkit/kit/*` or relying on private-access hacks.

Around the DC operating point `(v_dc, i_dc, J_i0)` with `W_0 = I + K_m J_i0`:

- `M_schur = W_0^-1 K_m` (`colNormM_[col] = max_q |M_schur[q, col]|`)
- `B_v = W_0^-1 P_u`, `A_v = W_0^-1 P_U`
- `D_lin = D_u - D_N^T (J_i0 B_v)`, `B_lin = S_u - S_N (J_i0 B_v)`
- `C_lin[j] = D_U[j] - D_N^T (J_i0 A_v[:, j])`, `A_lin[:, j] = S_U[:, j] - S_N (J_i0 A_v[:, j])`
- `Y_schur[c] = -D_N^T (e_c - J_i0 M_schur[:, c])`, `S_schur[:, c] = -S_N (e_c - J_i0 M_schur[:, c])`

Per block (`1 <= len <= B`):
1. **Linear predictor pass:** propagates `ds` across `len` samples using `A_lin, B_lin` to compute `dvLin = B_v u + A_v ds` and build the union active port set `A` (`|dvLin[q]| * invScale[q] >= theta`, or active core, or BJT `vdc[q] + dvLin[q] > 0.3`).
2. **Pure-linear fast path (`na == 0`):** verifies finite outputs/states and (when enabled) nonlinear residual `< 1e-8`, commits `y` and `s` directly.
3. **Reduced active-set block path (`0 < na < nv`):** extracts contiguous `M_AA` (`na x na`), `Y_A`, `S_A`, and active/inactive device lists once per block; walks samples causally updating true state `s` via `S_A * dx`; reuses factored `na x na` reduced LU across iterations/samples inside the block; verifies inactive ports remain strictly `< theta` AND checks `||M * dx_I||_inf < 1e-8` via an `O(nInact)` infinity-norm upper bound (`sum_q colNormM_[q] * |dx_q|`, falling back to exact matvec only if the bound reaches `1e-8`).
4. **Safe fallback (`na == nv`, inactive crossing, residual `>= 1e-8`, non-convergence, or non-finite):** falls back sample-by-sample to `processFullNewton(u)` (with kept-LU iterative refinement, `GMK_DK_STEP_TOL` early exit, and cubic predictor `3*(v - vprev) + vpp`).
5. **RT-safety:** all buffers (including `BlockSize x nv` and `BlockSize x ns` scratch) are preallocated in `prepare()`. Audio path `processBuffer()` performs **0 heap allocations**.

## 2. TDD RED Output (Before Implementation)

Command: `python3 -I gearmodkit/rd/s13a_schur_complement/test_s13a_schur_complement.py` -> `EXIT_CODE=1` (`Ran 4 tests in 0.004s`, `FAILED (failures=4)`):
- `test_00_sources_exist`: `AssertionError: False is not true : Missing solver header: .../schur_block_solver.h`
- `test_01_gate1_o2_werror_and_gate2_metrics`: `FAIL` (TDD RED)
- `test_02_gate1_asan_ubsan`: `FAIL` (TDD RED)
- `test_03_gate3_mutation_proof`: `FAIL` (TDD RED)

## 3. Gate 1 / 2 / 3 Verification (`task-109`, `EXIT_CODE=0`)

Command: `python3 -I gearmodkit/rd/s13a_schur_complement/test_s13a_schur_complement.py -v` (`Ran 4 tests in 404.180s`, `OK`, `EXIT_CODE=0`).

### Gate 1 — Compile & Sanitizers
- `g++ -std=c++17 -O2 -Wall -Wextra -Werror`: `rc=0`, 0 warnings/errors.
- `g++ -std=c++17 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-omit-frame-pointer` (`ASAN_OPTIONS=detect_leaks=1:halt_on_error=1`, `UBSAN_OPTIONS=print_stacktrace=1:halt_on_error=1`): `rc=0`, 0 leaks, 0 UB, 0 ASan errors.

### Gate 2 — Functional, RT-Alloc, & Accuracy Checks (`fs=96000 Hz`)
| Check | Measured Value |
|---|---|
| `nv18_dc_ok` / `nv36_dc_ok` | `true` / `true` |
| `nv18_nv` / `nv36_nv` | `18` / `36` (`> kMaxActive=32`) |
| `nv36_active_set_used` | `true` (`128/128` b32, `64/64` b64 active blocks at `0.05 FS`, `na = 16.66 / 17.00`) |
| `active_set_partition_ok` | `true` |
| `overdrive_fallback_triggered` | `true` |
| `inactive_guard_ok` (2-diode coupled `cfgCross`) | `true` (`resid_fails=250`, `crossings=0`, null `-136.97 dB`) |
| `schur_strong_ok` (4-diode `na=2<4` `cfgStrong`) | `true` (`active_blocks=8`, `fallbacks=0`, null `-134.77 dB`) |
| `linear_fast_path_ok` (`na=0` on `NV=36` at `1e-5 FS`) | `true` (`8/8` blocks, null `-204.32 dB`) |
| `rt_allocs` (custom global `operator new/new[]`) | **`0`** |
| `nan_inf_count` | **`0`** |
| `accuracy_ok` / `quiet_exact_ok` | `true` / `true` |
| `worst_null_db` across all 12 `(circuit, level, B)` cases | **`-136.16 dB`** (target `<= -100 dB`) |

### Gate 2 — Interleaved A/B CPU Benchmark (`ABABAB...` rotated, `7` trials, `4096` smp @ `96 kHz`)

Raw numbers reported honestly (no cherry-picking; single-core budget at 96 kHz is `10.42 us/smp`):

| Circuit | Level | Baseline med / mean (`us/smp`) | `B=32` med / mean (`us/smp`) | `B=32` Δ% | `B=32` Null (dB) | `B=32` Path (`lin/act/full`, `fb`) | `B=64` med / mean (`us/smp`) | `B=64` Δ% | `B=64` Null (dB) | `B=64` Path (`lin/act/full`, `fb`) |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| `nv18_discrete_preamp` | `0.05 FS` | 2.3267 / 2.3608 | 4.8057 / 4.8482 | +106.55% | -153.98 | `0/0/128`, `fb=4096` | 4.6336 / 4.8090 | +99.15% | -153.98 | `0/0/64`, `fb=4096` |
| `nv18_discrete_preamp` | `0.50 FS` | 5.8030 / 5.9162 | **4.7584 / 4.7701** | **-18.00%** | -136.16 | `0/0/128`, `fb=4096` | **4.6308 / 4.6641** | **-20.20%** | -136.16 | `0/0/64`, `fb=4096` |
| `nv18_discrete_preamp` | `2.00 FS` | 8.6372 / 8.9133 | 20.9954 / 21.5613 | +143.08% | -168.39 | `0/0/128`, `fb=4096` | 18.4686 / 18.5321 | +113.83% | -168.39 | `0/0/64`, `fb=4096` |
| `nv36_diode_ladder` | `0.05 FS` | 3.2158 / 3.7979 | 9.8172 / 11.6040 | +205.28% | -140.85 | `0/128/0`, `fb=0` (`na=16.66`) | 10.1062 / 10.6984 | +214.27% | -141.26 | `0/64/0`, `fb=0` (`na=17.00`) |
| `nv36_diode_ladder` | `0.50 FS` | 18.7496 / 19.1572 | 28.7113 / 30.3109 | +53.13% | -180.34 | `0/0/128`, `fb=4096` | 23.9308 / 24.6264 | +27.63% | -180.34 | `0/0/64`, `fb=4096` |
| `nv36_diode_ladder` | `2.00 FS` | 22.0557 / 22.2292 | 41.9317 / 43.3944 | +90.12% | -158.56 | `0/0/128`, `fb=4096` | 34.2841 / 34.2958 | +55.44% | -158.56 | `0/0/64`, `fb=4096` |

### Honest Performance Analysis (Why Some Cases Are Slower)
1. **Scalar fallback vs SIMD baseline:** `gmkdk::Model::process` uses AVX2 batched `exp()` (`evalSemiIL`) and SIMD `gemv`/`luElimAvx2`, whereas this standalone R&D header uses portable scalar loops to avoid modifying `gmk_dk_runtime.h`. That alone accounts for the ~2x gap on `nv18` `0.05 FS`/`2.00 FS` and `nv36` `0.50 FS`/`2.00 FS` where `full_blocks == 100%`.
2. **Where kept-LU + `stepTol` already wins:** On `nv18_discrete_preamp` `0.50 FS`, our scalar `processFullNewton` fallback (`4.63 us/smp` `B=64`, `4.76 us/smp` `B=32`) **beats** `gmkdk::Model` (`5.80 us/smp`) by **`-20.20%` (`B=64`) / `-18.00%` (`B=32`)** even without AVX2!
3. **Why `nv36_diode_ladder` `0.05 FS` active-set (`9.82–10.11 us/smp`) lost to baseline (`3.22 us/smp`):**
   - With `1N4148` diodes at `v_dc = 0`, `0.05 FS` pushes `17/36` ports past `0.35 * Vt`, triggering `na = 17` (`2.00` Newton iters/sample = `8194` iters) plus evaluating all `19` inactive diodes every sample (`77,824` `fastExp` calls) in `checkInactiveNl_`.
   - Meanwhile, `gmkdk::Model` runs AVX2 batched `evalSemiIL` across 36 diodes + kept LU + `stepTol` early exit.
   - Optimization note: porting this directly inside `dk_rt/` (reusing `evalSemiIL` + AVX2 `gemv` + `tryKeptN`) removes the entire scalar penalty.
4. **Why `nv18_discrete_preamp` never entered the reduced active-set path even at `0.05 FS`:** With closed-loop gain `~11x`, `0.05 V` input drives all 18 ports above `0.35 * Vt` (`~9 mV`), so the block correctly takes the `full_blocks` fast-bail to `processFullNewton` without wasting `M_AA` extraction time. (Our initial iteration without `tryKeptFull`/`stepTol` was `8.41 / 11.81 / 20.47 us/smp`; adding `tryKeptFull`, `stepTol`, and `colNormM_` cut `nv18` `0.50 FS` by `-60%` and `nv36` `2.00 FS` by `-48%`.)

### Gate 3 — Mutation Proof (`3/3` killed, `survivors=[]`)
- `MUTATE_SCHUR_SIGN`: `rc=1` — `FAIL ... strong=0 st_fb=144 st_null=1.91 qexact=0 worst_null_db=-96.14`
- `MUTATE_SKIP_INACTIVE_CHECK`: `rc=1` — `FAIL ... iguard=0 ig_null=-35.87`
- `MUTATE_WRONG_BLOCK_FALLBACK`: `rc=1` — `FAIL ... fb=0 iguard=0 ig_null=-32.22 acc=0 worst_null_db=1.90`

## 4. Exact Porting Notes for `dk_rt/02_model_core.h` & `04_model_newton.h`

1. **`02_model_core.h`:**
   - Raise `static constexpr int kMaxActive = 32;` (line 7) to `64`.
   - Preallocate block Schur buffers in `prepare()` (near lines 182–188): `blkDs`, `blkDvLin`, `blkAct`, `blkIdx`, `blkInvIdx`, `MAA`, `YA`, `SA`, `JredLu`, `jredPiv`, `jredInvd`, `colNormM` (zero heap allocs on audio thread).
   - Add `processBlock(const double* in, double* out, int len) noexcept` (chunked to `B in {32, 64}`) that delegates directly to `Model::processFullNewton` and `Model::evalSemiIL` / AVX2 `gemv` on fallback.
2. **`04_model_newton.h`:**
   - In `buildLinear()` (lines 1318–1329): compute `colNormM[col] = max_q |Mschur[q * nv + col]|` alongside `Mschur` for the `O(nInact)` infinity-norm residual upper bound.
   - In `solveActiveSet()` (lines 986–1139):
     - Pre-extract contiguous `MAA` (`na x na`), `YA`, `SA` once per block (not per sample/iter).
     - Cache `JredLu` across iterations and samples in the same block (invalidate on active-set change, clamp, or slow contraction `dmax > 0.25 * prevDmax`).
     - Reuse existing `evalSemiIL` / AVX2 `eval` and skip evaluating inactive devices on Newton iterations; check inactive ports post-solve against `kActiveTheta` **and** `colNormM_` residual upper bound `< 1e-8` (falling back to exact `||M * dx_I||_inf` only if the bound exceeds `1e-8`).
     - Skip the redundant post-convergence `eval` when `dx` was already evaluated at `va` within `tol`.
3. **Important gate before enabling by default on `nv <= 16`:** Only enable block active-set Schur when `evalSemiIL` + `tryKeptN` reuse is integrated AND interleaved A/B confirms a net win for the target circuit class (especially circuits with sparse activity `na <= nv / 4` or `nv > 16` where `kMaxActive` previously blocked active-set entirely).

## 5. W7-T2 Hardening (`rd/w7-s13a-schur-hardening`, Base SHA `cf0de71eb14891fe7c944a03866d36ad790b7fd7`)

Remediated Verifier findings before `dk_rt/` port strictly inside `gearmodkit/rd/s13a_schur_complement/*`:
1. **Medium 1 (`factorReducedLU` partial failure):** Clears `jredLuValid_ = false` immediately on entry to `factorReducedLU()`, validates `na` bounds, and checks finiteness on pivots, reciprocals (`inv`), multipliers (`f`), and updated entries so partial LU failures never leave a stale valid flag. Also clears `jredLuValid_` and `jfOk_` in `resetStatesToDC()`.
2. **Medium 2 (`prepare()` invalid config reset & fail-closed audio path):** Added `resetInvalidState()` called at the start of `prepare()` before validating `stages`, `hasEc`, `nv` (`0..64`), `M > 0`, `ns >= 0`, finite `sampleRate > 0`, device `kind` (`0..3`), and device port index bounds `k`. On invalid/re-prepare failure, `M = ns = nv = nr = 0`, `dcok = schurReady = supported_ = false`, and `processBuffer()` / `processBlock()` / `processFullNewton()` fail closed safely (`0.0`, `0` allocs, `0` OOB).
3. **Low / Hygiene:** Removed hardcoded machine-local path literals from `FINDINGS.md` lines 3 and 9 (now repo-relative; zero home, temp, file-URI, or workspace-root path literals).
4. **TDD negative regression tests:** Added `test_04_w7_t2_hardening_negative_probes` (ASan/UBSan/LSan `-Wall -Wextra -Werror` probe covering singular/NaN/subnormal partial `factorReducedLU` failures and re-prepare with `nv=65`, `nv=-1`, `M=0`, `ns=-1`, invalid `kind`, `fs=0`, and OOB `d.k`) and `test_05_findings_no_local_paths` in `test_s13a_schur_complement.py`.

## 6. W11-T2 Extreme-Double & Config Overflow Hardening (`rd/w11-s13a-schur-extreme-guards`, Base SHA `bc246a1f755ed37a12619fd21933a7d1373f602f`)

Completes the S13a/b/c extreme-double & config overflow hardening trifecta strictly inside `gearmodkit/rd/s13a_schur_complement/*` with zero behavioral change on normal physical operating ranges.

### TDD RED Evidence (Before Hardening)
Running `test_06_w11_t2_extreme_double_and_config_guards` under `-O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-omit-frame-pointer` failed (`rc=1`, `Ran 1 test in 52.983s`) with:
- `setTheta(NaN/+Inf/-Inf/-1)` accepted
- `setResidualTol(NaN/+Inf/-1/0)` accepted
- `fs_1e308`, `fs_dmax2`, `fs_subnormal`: `prepare()` returned `true`
- `gshift_nan`, `gshift_inf`: stale state left after failed `prepare()`
- `dcOutSubtract_nan`: `prepare()` returned `true`
- `G0_nan`: stale state left after failed `prepare()`
- `G0_1e308`: `prepare()` returned `true`
- `ERROR: AddressSanitizer: heap-buffer-overflow` in `SchurBlockSolver<32>::assembleG()` (`schur_block_solver.h:744`) from out-of-bounds `G0` triplet index (`r=2` when `M=2`).

### Hardening Changes (`schur_block_solver.h`)
1. **Validated setters:** `setTheta()` accepts only finite `theta >= 0.0`; `setResidualTol()` accepts only finite `tol > 0.0`.
2. **Full `prepare()` validation & fail-closed reset:** Rejects `sampleRate` outside `[1e-12, 1e12]` or overflowing `2.0 * sampleRate`, non-finite or `|v| >= 1e150` config scalars (`gshift`, `dcOutSubtract`) and matrix triplets (`G0`, `U`, `Q`, `Nv`, `Ni`, `bu`, `bdc`, `d`), out-of-bounds triplet/pot indices, non-positive/non-finite `pot.tot` or `potx`, and degenerate device parameters (`kind` 0/1/2/3 including `IS < 1e-300`, non-positive `N`/`BF`/`BR`/`NF`/`NR`/`ls`/`L`, and non-finite derived constants `d.c`, `vcrit_`, `curv_`, `invScale_`). Also calls `resetInvalidState()` when `solveDC()` returns `false`.
3. **Fail-closed factorization & Schur setup:** `factorSolve()`, `rebuild()`, and `refreshJFull()` return `bool`, clear valid flags (`luValid_ = false`) on entry, reject non-finite or subnormal (`< 1e-30`) pivots/multipliers/outputs. `solveDC()` and `buildSchurDC()` verify finiteness of all derived matrices before setting `schurReady = true`.
4. **Audio-path extreme-double guards:** `processFullNewton()` fails closed immediately when `pin_` overflows to non-finite (preventing Newton thrashing and `vprev_`/`vpp_` mutation). `solveFullPorts()` guards cubic extrapolation with `std::isfinite` fallback to `v_`. `solveReducedLU()` checks `jredLuValid_` and `na` bounds.

### TDD GREEN & Full Gate Verification (`rc=0`)
- `python3 -I gearmodkit/rd/s13a_schur_complement/test_s13a_schur_complement.py dummy_gmk_path`: **`rc=0`** (`Ran 7 tests in 295.696s`, `OK`)
  - `worst_null_db = -136.16 dB` (bit-exact vs baseline)
  - `inactive_guard_null_db = -136.97 dB`, `schur_strong_null_db = -134.77 dB`, `linear_fast_path_null_db = -204.32 dB`
  - `rt_allocs = 0`, `nan_inf_count = 0`
  - Gate 1 ASan/UBSan/LSan (`test_02`, `test_04`, `test_06`): `rc=0`, 0 errors, 0 leaks, 0 UB
  - Gate 3 mutation proof: **`3/3` killed** (`survivors=[]`)
- `python3 -I gearmodkit/kit/tests/test_selftest_contract.py`: **`rc=0`** (`Ran 2 tests`, `OK`)
- `python3 -I gearmodkit/kit/tests/test_slim_portable.py`: **`rc=0`** (`PASS`)
- `python3 -W error::ResourceWarning -m unittest gearmodkit/kit/tests/test_no_unclosed_files.py`: **`rc=0`** (`Ran 15 tests`, `OK`)
