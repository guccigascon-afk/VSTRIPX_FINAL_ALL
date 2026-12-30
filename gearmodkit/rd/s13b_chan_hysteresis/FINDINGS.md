# S13b — Chan (1991) Ferromagnetic Hysteresis Core (`chan_core.h` / `chan_core.py`)

**Branch:** `feat/s13b-chan-hysteresis-dk`  
**Base HEAD:** `e490c5dd6210b6317f0ee489111ae0346226ff0b`  
**Scope:** Research & development prototype under `gearmodkit/rd/s13b_chan_hysteresis/*` (no edits to `gearmodkit/kit/*`, `MANIFEST` untouched).

---

## 1. Chan (1991) Formulation & Numerical Design

### 1.1 Major-Loop Equations & Passive Sign Convention

Following Chan, Vladimirescu, Gao, Liebmann, & Valainis (IEEE Trans. CAD, 1991), with stiffness parameter `a = Hc * (Bs / Br - 1)` (smoothly falling back to `a_override` or `10.0 A/m` when `Hc == 0`):

- **Upper (descending) major branch** (`dH/dt < 0`, `dir = -1`):
  $$B_+(H) = B_s \frac{H + H_c}{|H + H_c| + a} + \mu_0 H$$
  Holds `B(0) = +Br`, crosses `B = 0` near `H = -Hc`.
- **Lower (ascending) major branch** (`dH/dt > 0`, `dir = +1`):
  $$B_-(H) = B_s \frac{H - H_c}{|H - H_c| + a} + \mu_0 H$$
  Holds `B(0) = -Br`, crosses `B = 0` near `H = +Hc`.

Traversal in the `(H, B)` plane is **counter-clockwise**, so the enclosed hysteresis loss $\oint H\,dB > 0$ is strictly passive (whereas flipping the sign of `Hc` produces clockwise active loops with $\oint H\,dB < 0$).

### 1.2 Cancellation-Free `x`-Space Solver & Reversal-Point Memory

An initial `m`-space formulation (`m = B_core / Bs`, `x = a*m/(1-|m|)`) failed the Gate 2 central finite-difference Jacobian test in deep saturation (`B = 0.7936 T > Bs = 0.75 T`, `err = 1.176e+00`) due to catastrophic IEEE-754 cancellation in `1 - |m|` when `|m| ≈ 0.999923`.

Reformulating directly in scaled field $x = H - h_{\text{off}} \in (-\infty, +\infty)$ eliminates both the `kMMax` clamp and cancellation completely:

- $m(x) = x / (|x| + a) \in (-1, +1)$, $\;\;dm/dx = a / (|x| + a)^2 > 0$ ($C^1$ everywhere).
- Cancellation-free difference `mDiff(x1, x2)` computes $a(x_1 - x_2)/((|x_1|+a)(|x_2|+a))$ when `x1, x2` share sign.
- Hysteresis offset $h_{\text{off}}(x) \in [-H_c, +H_c]$ uses strictly convex rational decay $\phi(u) = (1 + k_{\text{minor}} u)^{-2}$ (`k_minor = 20.0`, zero `exp()` calls):
  - Ascending (`dir = +1`): $h_{\text{off}} = +H_c - (H_c - h_{\text{rev}})\,\phi(m - m_{\text{rev}})$
  - Descending (`dir = -1`): $h_{\text{off}} = -H_c + (h_{\text{rev}} + H_c)\,\phi(m_{\text{rev}} - m)$
  - Virgin (`dir = 0`, `x_rev = 0`, `h_rev = 0`): smooth odd-symmetric ramp through origin with $h_{\text{off}}(0) = 0$ and exact $C^1$ slope $dh_{\text{off}}/dm(0) = 2 k_{\text{minor}} H_c$ (note: `h_off''` flips sign across 0, giving $O(\varepsilon)$ central-FD convergence: `1e-7 -> 2.948e-06`, `1e-8 -> 2.943e-07`, `1e-9 -> 3.340e-08`).
- **Scope note:** This model uses **single-reversal-point memory** (`(x_rev, m_rev, h_rev)`). It does **not** implement a Preisach wipeout / return-point memory (RPM) stack.
- Total flux equation solved by safeguarded Newton in `x` with overflow-safe (`std::hypot` / `math.hypot`) exact anhysteretic quadratic seed (safe at `|B| = 1e200` without `c0*c0` overflow):
  $$g(x) = B_s\,m(x) + \mu_0\,(x + h_{\text{off}}(x)) - B = 0, \qquad g'(x) = B_s \frac{dm}{dx} + \mu_0 \left(1 + \frac{dh_{\text{off}}}{dm}\frac{dm}{dx}\right) > \mu_0 > 0$$
- Non-finite input guard (`NaN`, `±Inf`): `evalH` returns `(H=0.0, dH/dB=1/mu0)`, `eval` returns `(i=0.0, vacuum+gap slope)`, and `commit` is a no-op preserving prior committed state.
- Exact implicit derivative & air-gap MMF relation ($\lambda = N A B$):
  $$\frac{dH}{dB} = \frac{1 + \frac{dh_{\text{off}}}{dm}\frac{dm}{dx}}{B_s\frac{dm}{dx} + \mu_0\left(1 + \frac{dh_{\text{off}}}{dm}\frac{dm}{dx}\right)}, \qquad i(\lambda) = \frac{L_m}{N} H(B) + \frac{L_g}{\mu_0 N} B, \qquad \frac{di}{d\lambda} = \frac{1}{N^2 A}\left(L_m \frac{dH}{dB} + \frac{L_g}{\mu_0}\right)$$

### 1.3 Analytic Guarantees

1. **Major-loop containment:** $-H_c \le h_{\text{off}} \le +H_c$ holds identically for all `B` and all reversal histories.
2. **Global monotonicity:** $dh_{\text{off}}/dm \ge 0 \implies dH/dB \in (0, 1/\mu_0]$ everywhere.
3. **$C^0$ reversal continuity:** $\phi(0) = 1 \implies h_{\text{off}}(m_{\text{rev}}) = h_{\text{rev}}$ exactly.
4. **Strict passivity:** $\phi''(u) = 6 k^2 (1 + ku)^{-4} > 0 \implies \oint H\,dB > 0$ on every closed symmetric loop of amplitude $> 0$.
5. **Zero DC ratcheting:** symmetric cycles contract by $\phi(\Delta m)^2 < 1$ per cycle toward unique fixed point $h_\pm = \pm H_c \frac{1 - p}{1 + p}$.
6. **Exact Newton-safe commit separation:** `eval(lambda, i, di_dlam)` is strictly `const` (zero state mutation during trial iterations); `commit(lambda)` updates reversal memory once per converged sample.

### 1.4 Verifier Remediation (`[NO-GO]` on `69dd2e4bf2b786967b6d17927d6c0c662ec99919`)

- **H1 (virgin `B == 0` Jacobian bug + test blind spot):** Fixed `evalHOffX` / `_eval_h_off_x` and `solveCore` / `_solve_core` to include `dh_dm(0) = 2 * k_minor * Hc` when `Hc > 0` at virgin `B == 0`. Added explicit virgin `B == 0` FD checks (`Hc>0/Hc==0` × `Lg=5e-6/Lg=0`, both `evalH(0)` and `eval(0)`) and started the sweep at `k = 0`. TDD RED reproduced `virgin_jacobian_max_rel_err = 9.836022e-01`; GREEN achieves `3.340221e-08` (at `eps = 1e-9`).
- **M1 (`anhystSolveX` overflow & non-finite guard):** Replaced `sqrt(c0*c0 + ...)` with `hypot(c0, 2*sqrt(mu0*a)*sqrt(|B|))` and added non-finite guards on `evalH`, `eval`, and `commit`. Tested with `±1e200`, `NaN`, `±Inf` (`extreme_ok = 1`).
- **M2 (C++ `isValid` / `configure` tests & doc accuracy):** Added C++ `ChanCore::isValid()` / `configure(invalid)` preservation checks (`config_valid_ok = 1`), separated anhysteretic vs virgin initial inductance below, and documented single-reversal-point memory scope above.

---

## 2. Reference Audio Transformer Parameters

> **Note:** The parameters below (`sowterLineParams()` / `sowter_line_params()`) are **synthetic reference specifications** modeled on typical 80% NiFe Permalloy Sowter-class 600:10k studio line/input transformers for benchmarking and parity tests — they are **not** extracted from measurements of a specific physical serial number.

| Parameter | Value | Unit | Note |
|---|---|---|---|
| `Bs` | `0.75` | T | Typical 80% NiFe Permalloy saturation |
| `Br` | `0.45` | T | Squareness `Br/Bs = 0.60` |
| `Hc` | `4.0` | A/m | Soft Permalloy coercivity (`a_eff = 2.6667 A/m`) |
| `A` | `1.2e-4` | m² | 1.2 cm² effective core area |
| `Lm` | `0.085` | m | 8.5 cm effective magnetic path length |
| `Lg` | `5.0e-6` | m | 5 µm effective stacking air gap |
| `N` | `900` | turns | Anhysteretic (`Hc=0`) `L_init = 22.704475 H`; virgin (`Hc=4`, `k_minor=20`) tangent `L_init = 4.337464 H` |
| `k_minor` | `20.0` | — | Rational minor-loop decay stiffness |

Operating point at **+22 dBu (10 Vrms = 14.14 Vpk)** across `600 Ω -> XFMR -> 10 kΩ`:
- `30 Hz`: `B_pk ≈ 0.695 T` (92.6% of `Bs`, deep knee saturation)
- `100 Hz`: `B_pk ≈ 0.208 T` (27.8% of `Bs`, mid-level hysteresis)
- `1000 Hz`: `B_pk ≈ 0.021 T` (2.8% of `Bs`, Rayleigh / linear region)

---

## 3. Raw Verification Results (Gates 1–3)

Command: `PYTHONDONTWRITEBYTECODE=1 python3 -I gearmodkit/rd/s13b_chan_hysteresis/test_s13b_chan_hysteresis.py -v`  
Result: `Ran 5 tests in 18.692s — OK (EXIT_RC=0)`

### 3.1 Gate 1 — Strict Compile & Sanitizers
- `g++ -std=c++17 -O2 -Wall -Wextra -Werror`: `rc=0`, 0 warnings.
- `g++ -std=c++17 -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -Wall -Wextra -Werror`: `rc=0`, 0 ASan/UBSan errors, 0 leaks.

### 3.2 Gate 2 — Physics, Numerics, RT-Safety & Python-vs-C++ Null
Raw C++ verify JSON:
```json
{"ok":true,"rt_allocs":0,"jacobian_max_rel_err":3.340221e-08,"virgin_jacobian_max_rel_err":3.340221e-08,"extreme_ok":1,"config_valid_ok":1,"major_loop_area":1.128104e+01,"minor_loop_area":3.642005e+00,"minor_max_major_violation":0.000000e+00,"reversal_continuity_err":1.332268e-15,"dc_ratchet_120_cycles":0.000000e+00,"anhyst_loop_area":6.922631e-17,"eval_pure_ok":1,"reset_ok":1}
```

Major & minor loop measurements (`chan_core.py`):
- Major loop (`h_peak = 60 * Hc`, `b_peak = 0.741922 T`): `Br_pos = +0.445387 T` (`-1.025%`), `Br_neg = -0.445387 T`, `Hc_pos = +3.981460 A/m` (`-0.463%`), `Hc_neg = -3.981460 A/m`, `loop_area = 11.281044 J/m³`.
- Minor loops (20 cycles, strictly passive & contained, zero DC ratchet):
  - `15% Bs`: `loop_area = 1.295788 J/m³`, `max_major_violation = 0.0`, `dc_ratchet = 0.0`
  - `35% Bs`: `loop_area = 3.642005 J/m³`, `max_major_violation = 0.0`, `dc_ratchet = 0.0`
  - `65% Bs`: `loop_area = 7.222110 J/m³`, `max_major_violation = 0.0`, `dc_ratchet = 0.0`
- **Python vs C++17 waveform null (512-sample swept burst):**
  `max_abs_i=0.000e+00 A, max_abs_di=0.000e+00 A/Wb, null_db=-inf dB`
- **RT heap allocations:** `0` across 100,000 samples (with `operator new` / `new[]` instrumentation).

### 3.3 Gate 2 — Real `ngspice-42` Transient Parity (`600 Ω -> XFMR -> 10 kΩ`, 10 Vrms)

Using ideal 1:1 transformer coupling (`Esec` + `Vsec_s` + `Rload` + `Fpri`), flux integrator `Bglam`/`Clam`, 0 V sense source `Vmag_s`, and exact closed-form `B_mag` (ngspice-42 does not expose a native Chan core device; anhysteretic tests the exact same ODE, hysteretic compares reversal-memory `ChanCore` against a smooth `Hc * tanh(V(pri)/0.05)` major-branch switching macro):

| Mode | Freq | `ngspice_rc` | `V(sec)` max err [V] | `V(sec)` RMS err [dB] | `I_mag` max err [A] | `I_mag` RMS err [dB] | Loop area (Chan / ngspice) [J/m³] |
|---|---|---:|---:|---:|---:|---:|---|
| Anhysteretic (`Hc=0`) | 30 Hz | 0 | `4.138e-04` | **`-92.46`** | `3.983e-07` | **`-87.92`** | `0 / 0` |
| Anhysteretic (`Hc=0`) | 100 Hz | 0 | `4.119e-04` | **`-90.36`** | `3.274e-08` | **`-91.99`** | `0 / 0` |
| Anhysteretic (`Hc=0`) | 1000 Hz | 0 | `1.527e-04` | **`-104.86`** | `2.758e-09` | **`-106.06`** | `0 / 0` |
| Hysteretic (`Hc=4`) | 30 Hz | 0 | `4.265e-01` | **`-39.54`** (`-74.86` smooth) | `7.534e-04` | `-23.80` | `9.788 / 10.335` |
| Hysteretic (`Hc=4`) | 100 Hz | 0 | `4.229e-01` | **`-36.82`** (`-73.43` smooth) | `7.472e-04` | `-11.81` | `2.659 / 3.177` |
| Hysteretic (`Hc=4`) | 1000 Hz | 0 | `3.460e-01` | **`-33.05`** (`-71.37` smooth) | `6.112e-04` | `-0.78` | `0.066 / 0.307` |

**Physical note on 1 kHz hysteretic `I_mag` delta:** At 1 kHz (`B_pk = 2.8% Bs`), `ChanCore` accurately shrinks the minor-loop area quadratically (`0.066 J/m³`), whereas the stateless `tanh(V(pri)/0.05)` SPICE macro always jumps to the full `±Hc` major branch (`0.307 J/m³`). When both solvers evaluate the identical smooth law, `V(sec)` parity is `-71.37` to `-74.86 dB`.

### 3.4 Gate 2 — Interleaved A/B CPU Benchmark (`ABABAB...`, 7 trials × 200k samples, `-O2`)

Comparing `ChanCore` (`chan_core.h`) against baseline `kind == 2` (`sinh` + 1-pole `HYST` verbatim from `01_preamble_simd.h:131-217`, `04_model_newton.h:572-582`, `02_model_core.h:760`):

```json
{"trials":7,"samples_per_trial":200000,"baseline_median_ns":77.433,"baseline_iqr_ns":17.722,"chan_median_ns":442.403,"chan_iqr_ns":30.179,"ratio_chan_over_baseline":5.713,"sink":6.204438e-01}
```

- Baseline `kind == 2`: **77.43 ns/sample** (IQR `17.72 ns`).
- `ChanCore`: **442.40 ns/sample** (IQR `30.18 ns`, **5.71×** baseline — ~2.12% of one core at 48 kHz; plenty of headroom for RT audio).

### 3.5 Gate 3 — Mutation Proof (3/3 KILLED)

| Mutant | Compiler Flag | Result | Primary Failure Trigger |
|---|---|---|---|
| `MUTATE_CHAN_JACOBIAN` | `-DMUTATE_CHAN_JACOBIAN=1` | **KILLED** (`rc=1`) | `jacobian_max_rel_err = 1.500000e-01`, `virgin_jacobian_max_rel_err = 1.500000e-01`, `extreme_ok = 0` |
| `MUTATE_DROP_REVERSAL` | `-DMUTATE_DROP_REVERSAL=1` | **KILLED** (`rc=1`) | `virgin_jacobian_max_rel_err = 1.000000e+00`, `reversal_continuity_err = 7.999964e+00 A/m` (`≈ 2*Hc` jump) |
| `MUTATE_FLIP_HC_SIGN` | `-DMUTATE_FLIP_HC_SIGN=1` | **KILLED** (`rc=1`) | `major_loop_area = -1.186595e+01`, `minor_loop_area = -4.199339e+00` (active CW loop) |

---

## 4. Integration Path into `dk_engine.py` & `dk_rt/`

No kit files were modified in S13b. When promoting S13b into the main DK runtime (separate PR + manifest refresh):

1. **`gearmodkit/kit/tools/dk_engine.py` (`_eval`, line 454; reset, line 852; commit, line 980):**
   - Add an optional `kind == 'CORE_CHAN'` (or `HYST_MODE == 'CHAN'` flag on `'CORE'`) storing `{Bs, Br, Hc, A, Lm, Lg, N, k_minor}` plus committed state `{x_rev, m_rev, h_rev, x_prev, m_prev, h_prev, B_prev, dir}`.
   - Call pure `eval()` inside `_eval()` (subtracting linear `v[k] / L_lin` if partitioned into linear `Lm`), call `commit()` inside the post-Newton advance hook (line 980), and reset state at line 852.
2. **`gearmodkit/kit/templates/dk_rt/04_model_newton.h` (`evalDev`, line 572; DC swap, line 1274; reset, line 1693):**
   - Add a dedicated device kind (e.g. `kind == 12`, preserving full bit-compatibility for existing `kind == 2` presets) or inline `gmk_rd::ChanCore` behind `GMK_DEV_MASK`.
   - Keep `eval()` pure during Newton + line search; save/restore `ChanCore::State` across DC-point solve swap (matching line 1274).
3. **`gearmodkit/kit/templates/dk_rt/02_model_core.h` (`advanceDevices`, line 758):**
   - Invoke `chan.commit(v[d.k])` once per converged audio sample alongside existing `kind == 2` line 760.
4. **`gearmodkit/kit/templates/dk_rt/03_model_table.h` (line 549) & `04b_inner_steps.h` (line 96):**
   - Bypass lookup-table collapse when a Chan core is present (same rule as `kind == 2 && d.p[3] > 0.0`).
   - Register the Chan state block in `04b_inner_steps.h` save/restore hooks for substep/inner-step solvers.
5. **Re-run `bundle_runtime.py` + `gmk.py manifest` + full DK parity/RT-safety suite** in the integration PR.

---

## 5. W10-T1 Extreme-Double & Degenerate-Parameter Hardening

- **Base SHA:** `bc246a1f755ed37a12619fd21933a7d1373f602f`
- **Branch:** `rd/w10-s13b-chan-hysteresis-guards`
- **Scope:** Strictly `gearmodkit/rd/s13b_chan_hysteresis/*` (`0` diff outside locked path).

Hardened both `chan_core.h` (C++17) and `chan_core.py` (Python reference mirror) against `NaN`, `±Inf`, extreme doubles (`±1e308`, `±DBL_MAX/2`), subnormals, and degenerate/overflowing core parameters (`Hc == 0` preserved as valid anhysteretic limit):

1. **Derived parameter overflow/underflow validation (`ChanCore::isValid()` / `ChanParams.__post_init__()` / `ChanCore.__init__()`):**
   - Rejects non-finite or out-of-range inputs (`Bs<=0`, `Br<=0` when `Hc>0`, `Br<0` when `Hc==0`, `Br>=Bs`, `Hc<0`, `A<=0`, `Lm<=0`, `Lg<0`, `N<=0`, `k_minor<=0`, `a_override<0`).
   - Validates derived scalars (`a_eff`, `N*A`, `N*N*A`, `1/(N*A)`, `1/(N*N*A)`, `Lm/N`, `Lg/mu0`, `Lg/(mu0*N)`, and `2*k_minor*Hc` when `Hc>0`) are finite and strictly positive where required. Failed `configure()` leaves prior params and state untouched.
2. **Overflow-safe & non-finite guards across all numeric methods:**
   - Added `kMaxFiniteB = 0.25 * kMu0 * DBL_MAX` (`MAX_FINITE_B` in Python) so `B / mu0` cannot overflow `anhystSolveX` / `solveCore` at `±1e308` or `±DBL_MAX/2` while preserving full accuracy at `|B| = 1e200` (`dH/dB` matches `1/mu0` within `1e-6`).
   - `normalizedM` / `bUpperMajor` / `bLowerMajor` / `hAscMajorFromBCore` / `hDescMajorFromBCore`: guard non-finite inputs to `0.0` and avoid `|x| + a_eff` or `Bs * x` overflow for `|x| >= 1e150`.
   - `mDiff`: guard non-finite inputs to `0.0`; use factored overflow-free form `((x1 - x2) * inv_hi) * (a_eff * inv_lo)` when `max(|x1|, |x2|, a_eff) >= 1e150` while keeping the original formula bit-exact below `1e150`.
   - `phiAndDeriv`: guard non-finite `u`, overflowing `1 + k_minor * u`, and non-finite `dphi`.
   - `solveCore`: guard virgin `B == 0` slope, bracket bounds (`lo`, `hi`, `x`), `den` overflow, safe midpoint `lo + 0.5 * (hi - lo)`, residual/derivative finiteness, and final `(H, dH/dB)` finiteness (`dH/dB > 0`).
   - `eval` / `commit`: guard `B = lambda * inv_NA` against overflow / `>= kMaxFiniteB`, verify finite outputs (`di_dlam > 0`), and keep `commit()` a strict no-op on invalid/extreme inputs.
   - Python `_solve_xfmr_trap`: validate `freq`, `r_src`, `r_load`, `dt`, `t_stop`, `v_sw` strictly positive & finite (and `v_pk` finite), switch `_i_mag_smooth` from `math.sqrt(c0*c0 + ...)` to `math.hypot`, and guard Newton step finiteness.

### W10-T1 TDD RED -> GREEN & Gate Outputs
- **TDD RED:** Added `test_gate2_cpp_extreme_double_and_degenerate_guards` (compiled with `-Wall -Wextra -Werror -fsanitize=address,undefined`) and `test_gate2_python_extreme_double_and_degenerate_guards` -> `Ran 7 tests in 20.989s`, `FAILED (failures=2)` (C++ harness caught overflow/underflow `configure()` acceptance + state mutation, non-finite `bUpperMajor`/`bLowerMajor`/`evalH`/`eval`/`mDiff`, and `commit()` state mutation at `±1e308`/`±DBL_MAX/2`; Python caught `ChanParams({'N': 1e+200, 'A': 1e+200})`).
- **TDD GREEN (full S13b suite):** `python3 -I gearmodkit/rd/s13b_chan_hysteresis/test_*.py gearmodkit/kit/tools/gmk.py` -> `Ran 7 tests in 24.709s`, `OK`, `rc=0`.
  - Verify JSON: `rt_allocs=0`, `jacobian_max_rel_err=3.340221e-08`, `virgin_jacobian_max_rel_err=3.340221e-08`, `extreme_ok=1`, `config_valid_ok=1`, `reversal_continuity_err=1.332268e-15`, `dc_ratchet_120_cycles=0.000000e+00`, `anhyst_loop_area=6.922631e-17`.
  - Python vs C++17 null: `max_abs_i=0.000e+00 A`, `max_abs_di=0.000e+00 A/Wb`, `null_db=-inf dB` (bit-exact).
  - Mutation proof: `3/3` killed (`MUTATE_CHAN_JACOBIAN`, `MUTATE_DROP_REVERSAL`, `MUTATE_FLIP_HC_SIGN`).
  - ASan/UBSan (`-Wall -Wextra -Werror -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer`): clean, `rc=0`.
- **Kit contract:** `python3 -I gearmodkit/kit/tests/test_selftest_contract.py gearmodkit/kit/tools/gmk.py` -> `Ran 2 tests in 2.895s`, `OK`, `rc=0`.
- **Kit portable:** `python3 -I gearmodkit/kit/tests/test_slim_portable.py gearmodkit/kit/tools/gmk.py` -> `PASS`, `rc=0`.
- **No unclosed files:** `python3 -I gearmodkit/kit/tests/test_no_unclosed_files.py` -> `Ran 15 tests in 1.647s`, `OK`, `rc=0`.

