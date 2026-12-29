# W12-T2 — Chan Asymmetric DC-Bias Core & Inner-Step `save/restore` Rollback Parity

- **Branch:** `rd/w12-chan-dc-bias-substep`
- **Base SHA:** `451b3fe84d84125834614da41c7c6d03ed348ca9`
- **Scope:** Standalone R&D prototype under `gearmodkit/rd/w12_chan_dc_bias_substep/*` (`0` edits outside locked path; `s13b_chan_hysteresis/*`, `kit/*`, `dk_rt/*`, and `MANIFEST` untouched).

---

## 1. Model & Numerical Design

Standalone header-only C++17 `gmk_rd::w12::ChanDcBiasCore` (`chan_dc_bias_substep.hpp`) extends the single-reversal-point Chan hysteresis concept from `gearmodkit/rd/s13b_chan_hysteresis/chan_core.h` to Class-A single-ended output transformers biased by a steady DC magnetizing field `H_dc`:

- **Effective field:** `H_eff = H_dc + H_ac`
- **Bounded magnetization law:** `B(x) = Bs * x / (|x| + a_eff)` where `x = H_eff - h_off(x)` guarantees `|B| < Bs` strictly for all finite drives.
- **Bracketed safeguarded Newton:** Solves `f(x) = x + h_off(x) - H_eff = 0` on `[H_eff - Hc, H_eff + Hc]` with `f'(x) >= 1` globally, eliminating the oscillation seen with un-damped fixed-point sweeps when `k_minor = 10` is stiff.
- **Single-reversal-point rational decay:** `phi(u) = (1 + k_minor * u)^(-2)` with zero `exp()` calls; setting `Hc = 0` recovers the exact anhysteretic law matched against `ngspice`.
- **Substepping & explicit rollback:** `step(H_ac_next, dt, n_substeps)` advances in `n_substeps` equal trapezoidal intervals `dt_sub = dt / n_substeps`, accumulating `flux_int` (`int B dt`) and `energy_loss` (`int H dB`). `save()` / `restore(const State&)` snapshots and restores the full `State { H, B, H_prev, B_prev, h_off_prev, h_rev, m_rev, flux_int, energy_loss, dir }`.

Synthetic Class-A reference parameters (`classASingleEndedParams`): `Bs = 1.2 T`, `Br = 0.6 T`, `Hc = 12.0 A/m` (`0.0` in anhysteretic parity mode), `k_minor = 10.0`, `a_eff = 12.0 A/m`, drive `H_ac = 24.0 A/m` at `100 Hz`, DC bias `H_dc = 12.0 A/m` (vs `0.0 A/m` symmetric baseline), `N_cyc = 256` samples/cycle.

---

## 2. Verification & Sanitizer Commands (`rc=0`)

- C++17 compile + ASan/UBSan (`-Wall -Wextra -Werror`):
  `g++ -std=c++17 -O2 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-omit-frame-pointer -I gearmodkit/rd/w12_chan_dc_bias_substep gearmodkit/rd/w12_chan_dc_bias_substep/chan_dc_bias_bench.cpp -o <temp_bin>` -> `rc=0` (0 warnings, 0 ASan/UBSan findings).
- Parity runner: `python3 gearmodkit/rd/w12_chan_dc_bias_substep/bench_chan_dc_bias.py` -> `rc=0`.
- TDD unittest suite: `python3 gearmodkit/rd/w12_chan_dc_bias_substep/test_w12_chan_dc_bias_substep.py -v` -> `Ran 4 tests in 5.827s — OK`, `rc=0`.

---

## 3. Exact Rollback, Physics & `ngspice` Parity Metrics

| Metric | Value | Requirement |
|---|---:|---|
| `rollback_exact` (speculative multi-substep retries) | `1` | Bit-exact (`1`) |
| `rollback_max_abs_diff` | `0` | `0.0` |
| `rollback_state_diff` | `0` | `0.0` |
| `hyst_loop_energy` (steady-state cycle, `Hc=12 A/m`) | `+15.19492006 J/m^3` | `> 0` (passive CCW) |
| `extreme_finite_ok` (`±1e3..±1e12`, `NaN`, `±Inf`) | `1` | `1` (no NaN/Inf) |
| `extreme_max_abs_B` (`Bs = 1.2 T`) | `1.199999999986 T` | `< Bs` |
| `sym_odd_err` (`H_dc = 0`) | `0.0` | `< 1e-12` |
| `asym_odd_err` (`H_dc = 12 A/m`) | `0.300000000 T` | `> 1e-2` |
| `sym_h2_over_h1` (C++ / `ngspice`) | `1.171e-16` / `3.456e-08` | `< 1e-5` (odd-only) |
| `asym_h2_over_h1` (C++ / `ngspice`) | `0.288271365` / `0.288270517` | `> 1e-2` |
| `asym_h2_ratio_delta` (C++ vs `ngspice`) | `8.479e-07` | `< 1e-4` |
| `sym_max_abs_B_err` (C++ vs `ngspice`) | `7.955e-06 T` | `< 1e-5` |
| `asym_max_abs_B_err` (C++ vs `ngspice`) | `7.290e-06 T` | `< 1e-5` |
| `substep_dt_err` (1 vs 4 substeps) | `0.0` | `< 1e-12` |

Note on `ngspice` batch setup: omitting `uic` from `.tran` avoids skipping `t = 0`, and dropping `linearize` eliminates resampling distortion, reducing the `H2/H1` delta from `9.67e-05` to `8.48e-07`.

---

## 4. Mutation-Kill Proof (`3/3` KILLED)

| Mutant Flag | `verify` `rc` | Killed | Trigger Metric |
|---|---:|---|---|
| `-DMUTATE_CORRUPT_RESTORE=1` | `1` | **YES** | `rollback_exact = 0`, `rollback_state_diff = 2.379683e+01` |
| `-DMUTATE_DROP_HDC=1` | `0` | **YES** | `asym_h2_over_h1 = 1.076649e-16` (fails `> 1e-2` assertion) |
| `-DMUTATE_BREAK_SUBSTEP_DT=1` | `0` | **YES** | `substep_dt_err = 1.800000e-03` (fails `< 1e-12` assertion) |

All three mutants were compiled in temporary directories and never written to the git worktree.
