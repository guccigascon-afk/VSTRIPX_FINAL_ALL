# W25-T8-PREP: VDLMU524 2-Koren Vari-Mu Pre-Staging Findings

- **Package Path**: `gearmodkit/rd/vdlmu524_2koren/`
- **Base SHA**: `f448bc97edcaadd80b709900abc41a04b2fa128a`
- **Status**: **Experimental pre-staging package** completing `6/6` T8/M4 packages for `gmk-gears` unfreeze. **NOT yet integrated into `gearmodkit/kit/`.**
- **Reference Cross-Check**: Companion ngspice-39 push-pull bench lives in `gearmodkit/rd/w11_vdlmu524_varimu_ngspice/FINDINGS.md` (which cites `varimu_2koren.py` as its Python reference model).

> **Superseding Provenance Note (K9, 2026-12-31):** The legacy synthetic 2-Koren fixture defaults (`MU1=46.0, EX1=1.10, KG1_1=140.0, KP1=130.0, KVB1=300.0, MU2=11.0, EX2=2.20, KG1_2=54000.0, KP2=25.0, KVB2=5.0`) have been **superseded** by the promoted real **`ECC189`** card in `gearmodkit/kit/models/vdlmu524_varimu.lib` (fit on Philips PCC189 graphs, plate rail `B+ = 45..48 V`, nominal `46.5 V`):
> - Section 1: `MU1=79.756, EX1=1.0, KG1_1=71.07, KP1=124.79, KVB1=241.775`
> - Section 2: `MU2=12.0107, EX2=1.40896, KG1_2=7737.81, KP2=48.546, KVB2=991.943`
> - Grid conduction (unchanged DAFx-11 params): `GG=6.177e-4, XI=1.314, CG=9.901` (`gmin=1e-12`, `delta_p=1e-2`).
>
> `varimu_2koren.h`, `test_varimu_2koren.py`, and `test_varimu_2koren_cpp.cpp` (including M3 golden anchors) now default to these promoted `ECC189` values (`varimu_2koren.py` requires `mu1..kvb2` explicitly and already carries only the unchanged `gg/xi/cg/gmin/delta_p` defaults). The parameter table and verification numbers in Sections 2.1 and 3 below are preserved as **historical baseline** from the original W25-T8-PREP synthetic fixture run.

## 1. Package Contents

| File | Size (bytes) | Lines | Role |
| :--- | ---: | ---: | :--- |
| `varimu_2koren.py` | 9687 | 264 | Python stdlib + `numpy` C1-smooth (C2 at `Vp = 0`, C-inf elsewhere) 2-Koren vari-mu model, analytic Jacobian, and 2-port DK Newton-Raphson solver. |
| `varimu_2koren.h` | 11448 | 320 | Standalone header-only C++17 mirror (`namespace gmkdk_rd`, 0 external libraries, 0 heap allocations). |
| `test_varimu_2koren.py` | 23378 | 479 | Stdlib `unittest` suite (14 tests, 0 `pytest`): full-grid FD Jacobian check, C1 boundary continuity, Newton-Raphson sweep, adversarial/regression tests, banned-dep scan, and C++ build/ASan/UBSan/parity harness. |
| `test_varimu_2koren_cpp.cpp` | 17770 | 391 | Standalone C++17 verification harness (`--dump` emits 64 parity points; default mode runs full-grid FD Jacobian, Newton sweep, adversarial/NaN/Inf regressions, and M2/M3/M6/M8 checks). |

## 2. Model Architecture & Key Equations

### 2.1 Topology & `Varimu2KorenParams` Defaults

Two parallel Koren triode sections plus smooth DAFx-11 positive grid conduction (Dempwolf & Zoelzer) and a numerical conductance floor `gmin`. Section 1 models the high-mu sharp-cutoff core; Section 2 models the low-mu remote-cutoff tail.

Exact defaults from `varimu_2koren.h` (`struct Varimu2KorenParams`, mirrored in `test_varimu_2koren.py:VDLMU524_DEFAULT`; note `varimu_2koren.py:Varimu2KorenParams` requires `mu1..kvb2` explicitly and supplies defaults only for `gg`, `xi`, `cg`, `gmin`, `delta_p`):

| Group | Field | Default Value | Conceptual `Dev::kind == 4` Slot |
| :--- | :--- | ---: | :--- |
| Section 1 (high-mu sharp-cutoff) | `mu1` | `46.0` | `p[0]` (`MU`) |
| Section 1 | `ex1` | `1.10` | `p[1]` (`EX`) |
| Section 1 | `kg1_1` | `140.0` | `p[2]` (`KG1`) |
| Section 1 | `kp1` | `130.0` | `p[3]` (`KP`) |
| Section 1 | `kvb1` | `300.0` | `p[4]` (`KVB`) |
| Section 2 (low-mu remote-cutoff tail) | `mu2` | `11.0` | `p[10]` (`MU2`) |
| Section 2 | `ex2` | `2.20` | `p[11]` (`EX2`) |
| Section 2 | `kg1_2` | `54000.0` | `p[12]` (`KG1_2`) |
| Section 2 | `kp2` | `25.0` | `p[13]` (`KP2`) |
| Section 2 | `kvb2` | `5.0` | `p[14]` (`KVB2`) |
| Grid conduction (DAFx-11) | `gg` | `6.177e-4` | `p[7]` (`GG`) |
| Grid conduction | `xi` | `1.314` | `p[8]` (`XI`) |
| Grid conduction | `cg` | `9.901` | `p[9]` (`CG`) |
| Numerical floor | `gmin` | `1e-12` | — |
| Plate turn-on knee | `delta_p` | `1e-2` | — |

Total terminal currents and analytic Jacobian entries:

- `Ip(Vp, Vg) = Ip1(Vp, Vg) + Ip2(Vp, Vg) + gmin * Vp`
- `Ig(Vp, Vg) = Ig_nl(Vg) + gmin * Vg`
- `dIp/dVp = dIp1/dVp + dIp2/dVp + gmin`
- `dIp/dVg = dIp1/dVg + dIp2/dVg`
- `dIg/dVg = dIg_nl/dVg + gmin`

### 2.2 Smooth Plate Gate & Koren Section Branches (`_eval_koren_section` / `evalKorenSection`)

- Guard: if `vp <= 0.0 || kg1 <= 0.0 || kp <= 0.0 || mu <= 0.0`, return `(0.0, 0.0, 0.0)`.
- **Rational C2 plate gate** (`delta_p > 0.0`; `w = 1, dw = 0` when `delta_p <= 0.0`):
  - `w(Vp) = Vp^2 / (Vp^2 + delta_p^2)`
  - `dw/dVp = (2 * Vp * delta_p^2) / (Vp^2 + delta_p^2)^2`
  - Ensures `Ip(0, Vg) = 0`, `Ip >= 0` for `Vp >= 0`, and C2 continuity at `Vp = 0` even as `EX -> 1+`.
- **Safe radial denominator**:
  - `kvb_pos = max(kvb, 0.0)`
  - `r = sqrt(kvb_pos + Vp^2)` when `1e-100 <= Vp <= 1e100` and `kvb_pos <= 1e200`; otherwise `hypot(sqrt(kvb_pos), Vp)` (prevents subnormal underflow to zero when `kvb = 0`).
  - `q = Vg / r`, `vp_over_r = Vp / r`, `a = kp * (1/mu + q)`, `log_vp_kp = log(Vp / kp)`, `inv_kg1 = 2 / kg1`.
- **Log-space / softplus `a` branches** (eliminates hard `e1 <= 1e-30` truncation):
  - `a < -37.0`: deep cutoff evaluated in log-space (`ln(softplus(a)) = a`, `sig(a) = exp(a)` exact to `< 1e-16` IEEE-754 double):
    - `log_e1 = log_vp_kp + a`
    - `ip_raw = inv_kg1 * exp(ex * log_e1)`
    - `dip_de1_ea = (ex * inv_kg1) * exp((ex - 1) * log_vp_kp + ex * a)` (folds `exp(a)` into exponent to avoid premature underflow or `0/0`)
    - `dip_raw_dvp = dip_de1_ea * (1/kp - vp_over_r^2 * q)`
    - `dip_raw_dvg = dip_de1_ea * vp_over_r`
  - `a > 37.0`: overflow-safe branch using `em = exp(-a)`, `l1p = a + log1p(em)`, `sig = 1 / (1 + em)`.
  - `-37.0 <= a <= 37.0`: standard branch using `ea = exp(a)`, `l1p = log1p(ea)`, `sig = ea / (1 + ea)`.
  - For both `a >= -37.0`: `log_e1 = log_vp_kp + log(l1p)`, `ip_raw = inv_kg1 * exp(ex * log_e1)`, `dip_de1 = (ex * inv_kg1) * exp((ex - 1) * log_e1)`, `de1_dvp = l1p/kp - vp_over_r^2 * q * sig`, `de1_dvg = vp_over_r * sig`.
- Product rule combines gate and raw section: `ip = w * ip_raw`, `dip_dvp = dw * ip_raw + w * dip_raw_dvp`, `dip_dvg = w * dip_raw_dvg`.

### 2.3 Smooth Positive Grid Conduction (`eval_grid_nonlinear` / `evalGridNonlinear`)

- Guard: if `gg <= 0.0 || cg <= 0.0`, return `(0.0, 0.0)`.
- `u = cg * Vg`, `log_cg = log(cg)`.
- **`u` branches** (eliminates hard `a <= -14` discontinuity):
  - `u < -37.0`: `ig_nl = gg * exp(xi * (u - log_cg))`, `dig_nl = xi * gg * exp(xi * u - (xi - 1) * log_cg)`.
  - `u > 37.0`: `em = exp(-u)`, `l = u + log1p(em)`, `sig = 1 / (1 + em)`.
  - `-37.0 <= u <= 37.0`: `eu = exp(u)`, `l = log1p(eu)`, `sig = eu / (1 + eu)`.
  - For `u >= -37.0`: `s = l / cg`, `ig_nl = gg * s^xi`, `dig_nl = xi * gg * s^(xi - 1) * sig`.

### 2.4 2-Port DK Newton-Raphson Solver (`solve_dk_newton` / `solveVarimu2KorenNewton`)

- **Equation & sign convention**: Solves `F(v) = v + K * i(v) - p_in = 0` using the exact closed-form 2x2 inverse of `J_F = I + K * [[dip_dvp, dip_dvg], [0, dig_dvg]]`.
- **Relative tolerance**: `tol_eff = tol * (1.0 + max(|pin0|, |pin1|))` (default `tol = 1e-11`, `max_iter = 50`).
- **Input/residual guards**: Rejects non-finite `pin`, `v_init`, `K`, or `tol <= 0.0` immediately with `(iters=0, resid=NaN, converged=false)`; rejects `det` non-finite or `|det| < 1e-30`; checks `isfinite` on every trial step and NMT `score` to reject `+inf` overflow.
- **Conduction-aware grid cap**: `vg_cap = max(0.0, vg) + 1.0`. Caps positive overshoot beyond `+1 V` into grid conduction without throttling deep-cutoff recovery (e.g., `-50 V -> 0 V`).
- **Global damping**: Deuflhard's affine-invariant Natural Monotonicity Test (NMT) reusing frozen `J_F(v_k)^{-1}` with up to 24 backtracking halvings (`alpha *= 0.5`, stop at `alpha < 1e-9`) and acceptance condition `score <= (1 - 0.25 * alpha)^2 * ||dv||^2` or `max(|nf0|, |nf1|) <= tol_eff`. Falls back to the lowest finite `score` candidate if no halving satisfies NMT.
- **Stopping rule**: `(r_inf <= tol_eff && max(|alpha*dv0|, |alpha*dv1|) <= 1e-10) || r_inf <= tol_eff * 0.1`.

### 2.5 Integration & Compiler Guard Notes

1. **Runtime parameter-layout mismatch**: The prototype uses the `Dev::kind == 4` layout concept (`p[0..4]`, `p[7..9]`, `p[10..14]`). Current GMK runtime code — `04_model_newton.h:691-728`, `01_preamble_simd.h:90`, and `dk_engine.py:333` (`TRIODE_KEYS`) — only reads `p[0..9]`.
2. **Sign convention & matrix structure**: `04_model_newton.h` uses a dense `nv x nv` `Km` matrix with the **opposite sign** (`p_in - v - Km * i(v) = 0`), whereas this standalone solver uses `v + K * i(v) - p_in = 0`.
3. **Integration path**: Moving into `gearmodkit/kit/` requires either **2 parallel `TRIODE` cards** (`fit_curve.py`) or **coordinated runtime updates** across `04_model_newton.h`, `01_preamble_simd.h`, and `dk_engine.py`.
4. **Compiler flag warning (`-ffinite-math-only`)**: Do **NOT** compile `varimu_2koren.h` translation units with `-ffinite-math-only` (enabled by `-ffast-math`), or explicitly pass `-fno-finite-math-only`, so that all `std::isfinite` / `std::isnan` guards remain active.
5. **Realtime / dependency constraints**: Zero heap allocations, no bare `std::fma()`, no global `VT` override in C++; Python uses stdlib + `numpy` only (0 `pytest`, 0 `lmfit`, 0 `SymPy`). Enforced by `test_no_banned_deps_in_sources`.

## 3. Reproducible Verification & Live Results

Executed inside the clean worktree on base SHA `f448bc97edcaadd80b709900abc41a04b2fa128a`:

### 3.1 Python Test Suite (`test_varimu_2koren.py`)

Command:

```bash
python3 -I gearmodkit/rd/vdlmu524_2koren/test_varimu_2koren.py
```

Result (`rc=0`, 14 tests in 8.036s, includes internal `-O2`, `-fsanitize=address,undefined`, and 64-point Python-vs-C++ parity run):

```text
----------------------------------------------------------------------
Ran 14 tests in 8.036s

OK
[CPP GRID] pts=7598 max_abs_err=1.269e-10 active_checks=12142 max_true_rel_err=5.615e-09 worst=(dIp/dVp, Vp=350, Vg=1.5)
[CPP NEWTON] solves=925 failures=0 worst_iters=24 max_resid=3.278e-10
[PY-CPP PARITY] pts=64 max_true_rel_err=0.000e+00
[GRID VDLMU524_DEFAULT] pts=8880 max_abs_err=1.269e-10 active_checks=13246 max_true_rel_err=5.615e-09 worst_abs=('dIp/dVp', 350.0, 1.5, 0.000976703206468733, 0.0009767030795249099) worst_rel=('dIp/dVg', 145.0, -48.5, 1.0196405992283133e-09, 1.0196406049538467e-09)
[GRID VDLMU524_STRESS] pts=8880 max_abs_err=7.518e-10 active_checks=14120 max_true_rel_err=8.798e-09 worst_abs=('dIp/dVp', 350.0, 2.0, 0.0033424551761441408, 0.003342454424348773) worst_rel=('dIp/dVg', 0.1, -0.5, 2.8520185373269863e-08, 2.852018562418151e-08)
[NEWTON PYTHON] solves=923 failures=0 worst_iters=24 max_resid=3.278e-10 worst=('REFUTE_PATHO_EXT', 10.0, 10.0, (-10.0, -50.0), [0.004415792692196263, 9.524000706298212], np.float64(1.7763568394002505e-14))
```

Note: During `test_m8_nmt_score_overflow_inf_rejected`, Python intentionally triggers and rejects `+inf` overflow in `varimu_2koren.py:213` (`norm_dv2 = dv0 * dv0 + dv1 * dv1`) and `varimu_2koren.py:235` (`score = sdv0 * sdv0 + sdv1 * sdv1`), emitting expected NumPy `RuntimeWarning: overflow encountered in scalar multiply` stderr lines while returning `ok=False`, `iters=1`, and preserving finite `v == v0`.

### 3.2 Standalone C++17 Harness (`test_varimu_2koren_cpp.cpp`)

Command (binary compiled to `/tmp` and deleted immediately after execution):

```bash
g++ -std=c++17 -O2 -Wall -Wextra -Werror -Wpedantic -I gearmodkit/rd/vdlmu524_2koren gearmodkit/rd/vdlmu524_2koren/test_varimu_2koren_cpp.cpp -o /tmp/test_varimu_2koren_cpp && /tmp/test_varimu_2koren_cpp && rm -f /tmp/test_varimu_2koren_cpp
```

Result (`rc=0`, 0 warnings under `-Wall -Wextra -Werror -Wpedantic`):

```text
[CPP GRID] pts=7598 max_abs_err=1.269e-10 active_checks=12142 max_true_rel_err=5.615e-09 worst=(dIp/dVp, Vp=350, Vg=1.5)
[CPP NEWTON] solves=925 failures=0 worst_iters=24 max_resid=3.278e-10
```

## 4. Known Limitations, Open Gaps & T8/M4 Handoff Criteria

1. **Not yet integrated into `gearmodkit/kit/`**: Standalone prototype only; `04_model_newton.h`, `01_preamble_simd.h`, and `dk_engine.py` remain untouched. Any promotion into the kit runtime must resolve the `p[0..9]` vs `p[0..14]` layout, dense `Km` formulation, and opposite residual sign convention.
2. **No hardware-fitted `SS072` / `SS100` parameter set in this package**: Default parameters (`mu1=46.0`, `mu2=11.0`, etc.) are ECC189/6BC8-class test parameters. Per `gearmodkit/rd/w11_vdlmu524_varimu_ngspice/FINDINGS.md`, direct grid-node `-3 dB` / `-6 dB` GR occurs at `Vg = -0.9967 V` / `-1.3582 V` rather than the `SS072` `TP6 = -2.0 V` / `-3.6 V` targets upstream of the bias network.
3. **Single-device 2-port scope**: No push-pull tube mismatch (`SCALE`), UTM2545 transformer core/DCR/leakage model, or sidechain/rectifier attack-release dynamics are modeled here.
4. **Python `scalar multiply` warning on extreme overflow test**: `solve_dk_newton` emits `RuntimeWarning` during the adversarial `pin = 1e200` M8 test; behavior is safe (rejected with `converged=False`), though silencing or pre-scaling could be considered during kit integration.
5. **T8/M4 unfreeze readiness criteria**:
   - Select integration path (2 parallel `TRIODE` cards via `fit_curve.py` vs extending runtime `Dev` layout to `p[0..14]` with coordinated edits to `04_model_newton.h`, `01_preamble_simd.h`, and `dk_engine.py`).
   - Fit 2-Koren parameters and full MU524 bias network against measured `SS072` / `SS100` hardware data (and resolve UTM2545 T1 turns-ratio discrepancy tracked in `w11_vdlmu524_varimu_ngspice`).
   - Ensure kit C++ build enforces `-fno-finite-math-only` (or omits `-ffast-math`) on any TU compiling `varimu_2koren.h`.
   - Keep `test_varimu_2koren.py` (including ASan/UBSan and Python-vs-C++ parity `< 1e-12`) green across any refactor.
