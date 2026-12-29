# S13c — Enhanced Level-1 MOSFET in DK Nodal: Findings & Merge Checklist

- **Base SHA:** `cf0de71eb14891fe7c944a03866d36ad790b7fd7`
- **Branch:** `rd/w7-s13c-mosfet-hardening`
- **Toolchain:** `g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0`, `ngspice-42`, Python 3.12 (`numpy 2.6.0`), stdlib `unittest`
- **Files (strictly scoped to `gearmodkit/rd/s13c_mosfet_dk_nodal/`):**
  - `mosfet_dk_nodal.h` — header-only C++17 RT-safe enhanced Level-1 MOSFET DK nodal kernel
  - `mosfet_dk_nodal.py` — exact Python mirror & real `ngspice-42` 4-circuit parity suite
  - `bench_s13c_mosfet.cpp` — Gate 1/2/3 verifier, waveform dumper, and interleaved A/B CPU benchmark vs `gmk_dk_runtime.h` `kind == 11`
  - `test_s13c_mosfet_dk_nodal.py` — stdlib `unittest` Gate 1/2/3 runner (compiles strictly into `tempfile.TemporaryDirectory()`)
  - `FINDINGS.md` — this report

---

## 1. Gap Audit vs Existing Wave 3 `kind == 11`

| Area | Source Citation | Current State | Gap / Bug |
|---|---|---|---|
| C++ Level-1 kernel | `gearmodkit/kit/templates/dk_rt/04_model_newton.h:637-690` | Shichman-Hodges Level-1 (`p[0]=KP, p[1]=VTO, p[2]=LAMBDA, p[3]=IS_BD, p[4]=N_BD`) with reverse D/S swap and body diode | Missing `W/L` scaling (`beta = KP * W / L`), body effect (`GAMMA`, `PHI`, `V_SB`), smooth C1 subthreshold transition (`N_SUB`), and intrinsic/overlap/junction cap helpers (`CGSO`, `CGDO`, `CBD`, `CBS`). |
| PMOS signed `VTO` | `04_model_newton.h:641,644`, `gmk/dk/setup.py:169-171`, `gmk/dk/emit.py:72` | `setup.py` passes `pol = -1` into `Nv/Ni`, so `vgs = V_SG`, while `04_model_newton.h` computes `vgst = vgs - vto` **without** multiplying `VTO` by `pol` | Feeding an ngspice `.model BS250 PMOS (VTO=-2.0 ...)` yields `vgst = V_SG - (-2.0) = V_SG + 2.0` (wrongly always ON) unless caller manually pre-negates `VTO`. `mosfet_dk_nodal.h` fixes this via `vto_eff = pol * vto` (with `vto_already_unsigned` legacy opt-in). |
| Python DK keys/model | `gearmodkit/kit/tools/dk_engine.py:323,335,513-557` | `MOSFET_KEYS = ('KP', 'VTO', 'LAMBDA', 'IS_BD', 'N_BD')` | Missing `W`, `L`, `RD`, `RS`, `GAMMA`, `PHI`, `N_SUB`, `CGSO`, `CGDO`, `CBD`, `CBS`. |
| Parasitic `RD`/`RS` stamping | `gearmodkit/kit/tools/gmk/dk/setup.py:50-54` | Uses `n = dict(P)` directly; unlike JFET (`setup.py:47-48`), does **not** stamp `RD`/`RS` resistors or create internal `D`/`S` nodes | Parasitic `RD`/`RS` silently dropped into `ignored[val]`. |
| Bulk terminal `B` | `gearmodkit/kit/tools/gmk/dk/setup.py:50,169-171` | Only maps `D`, `G`, `S` (no `B` node) | Body diode & body effect cannot reference external bulk node `B`. Confirmed empirically in `neg_vds_body_diode`: tying `B` to internal `s_int` instead of external `0` (matching ngspice `M1 d 0 0 0`) added `13.8 mA * 0.5 Ohm = 6.68 mV` error; fixing `nB = -1` reduced DC error to `4.17e-6 V`. |
| Stale warning | `gearmodkit/kit/tools/gmk/spice.py:317` | Emits `WARN {ref} {val}: MOSFET is spice-only (no dk/C++ model, no curve-check kind): the DSP path refuses it` | Stale since Wave 3 added `kind == 11` in `04_model_newton.h`, `dk_engine.py`, `gmk/dk/setup.py`, and `gmk/dk/emit.py`. |
| ngspice unit conventions | Verified on `ngspice-42` | `PHI = 2 * phi_F`; `CGSO`/`CGDO` are in `F/m` (multiplied by `W`) | `MosfetParams::fromSpiceCard(...)` handles both conversions explicitly (`phi = 0.5 * phi_ngspice`, `cgso = cgso_per_m * w`, `cgdo = cgdo_per_m * w`). |

---

## 2. TDD RED -> GREEN & Gate 1/2/3 Raw Results

### TDD RED (before implementation)
Command: `python3 -I gearmodkit/rd/s13c_mosfet_dk_nodal/test_s13c_mosfet_dk_nodal.py`
Result: `Ran 8 tests in 0.006s` / `FAILED (failures=8)` / `RC=1`.

### Gate 1 — Strict Compile & Sanitizers
- `g++ -std=c++17 -O2 -Wall -Wextra -Werror` -> `rc=0`, empty stderr (0 warnings).
- `g++ -std=c++17 -O3 -Wall -Wextra -Werror` -> `O3_COMPILE_RC= 0 STDERR_LEN= 0`.
- `g++ -std=c++17 -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -Wall -Wextra -Werror` + run `--mode=verify` -> `rc=0`, zero ASan/UBSan findings (`test_03_gate1_asan_ubsan` PASS).

### Gate 2 — Jacobian FD, Continuity, RT Allocs, Cap Companions
Raw JSON from `bench_s13c_mosfet --mode=verify` (`-O3`, `VERIFY_RC=0`):
```json
{"verify_pass":true,"max_jac_rel_err":4.223767591612653e-09,"regions_covered":{"cutoff":true,"triode":true,"saturation":true,"reverse_triode":true,"reverse_saturation":true,"body_diode_forward":true,"body_effect":true,"smooth_subthreshold":true,"pmos":true},"pinchoff_id_jump":3.781697177629439e-16,"pinchoff_gm_jump":1.283695372222837e-16,"pinchoff_gds_jump":1.335737076502141e-16,"vds0_id_jump":1.200000235535341e-16,"vds0_gds_jump":2.42861286636753e-16,"subth_kink_gm_jump":1.076940728435283e-14,"is_bd_zero_leak":0,"rt_allocs":0,"cap_trap_ok":true,"cap_be_ok":true}
```
Note on `check4TermFD`: when evaluating `gmin = 1e-12` alongside `|i_D| = 1.16 mA` body-diode current, `double`-precision central FD rounding noise is `eps * |i_D| / h = 2.6e-13`, so `check4TermFD` guards against entries below `1e3 * eps * |i_row| / h` rather than reporting a spurious `relErr=1.0` cancellation artifact.

### Gate 2 — Real `ngspice-42` Level-1 Parity (All 4 Circuits)
Raw JSON from `python3 -I gearmodkit/rd/s13c_mosfet_dk_nodal/mosfet_dk_nodal.py` (`rc=0`):
```json
{
  "nmos_cs": {
    "py_dc_vout": 9.944358853113258,
    "ng_dc_vout": 9.944359,
    "dc_vout_err_v": 1.4688674276897018e-07,
    "ac_max_mag_err_db": 7.78855522298727e-08,
    "ac_miller_rolloff_db": 16.56333332,
    "tran_null_rms_db": -123.71313132102102,
    "tran_ac_null_rms_db": -94.66396715849714
  },
  "pmos_cs": {
    "py_dc_vout": 2.64005426280207,
    "ng_dc_vout": 2.64009,
    "dc_vout_err_v": 3.573719792981933e-05,
    "tran_null_rms_db": -97.27345481972124
  },
  "push_pull": {
    "py_dc_vout": 1.0344712808880472,
    "ng_dc_vout": 1.034471,
    "dc_vout_err_v": 2.808880472660036e-07,
    "tran_null_rms_db": -90.27716798126599
  },
  "neg_vds_body_diode": {
    "py_dc_vout": -0.6177568269989248,
    "ng_dc_vout": -0.617761,
    "dc_vout_err_v": 4.173001075247207e-06,
    "tran_null_rms_db": -95.41708263576623,
    "max_body_diode_current_a": 0.013822431730010751
  }
}
```
Note: `nmos_cs` exercises `RD=1.5`, `RS=0.8`, `CGSO*W=3.0 nF`, `CGDO*W=1.2 nF`, producing `16.56 dB` Miller rolloff across `100 Hz – 100 kHz` matched to `7.79e-8 dB`. `neg_vds_body_diode` initially showed `6.68 mV` DC error when `B` was tied to internal `s_int`; connecting `B` to external node `0` (matching ngspice `M1 d 0 0 0`) dropped it to `4.17 uV`.

### Gate 2 — Python vs C++ Waveform Null RMS dB
Raw JSON (`PY_CPP_NULL_JSON`):
```json
{
  "nmos_cs": {"n_samples": 768, "max_abs_err": 6.501466032204917e-13, "null_rms_db": -274.21596302963906},
  "pmos_cs": {"n_samples": 384, "max_abs_err": 1.5005774400833616e-12, "null_rms_db": -256.18104099942235},
  "push_pull": {"n_samples": 384, "max_abs_err": 3.4477087851314536e-11, "null_rms_db": -231.98515444430097},
  "neg_vds_body_diode": {"n_samples": 384, "max_abs_err": 2.4868995751603507e-14, "null_rms_db": -283.62498251635856}
}
```
All 4 circuits are far below the `-150 dB` target (`-231.99 dB` to `-283.62 dB`).

### Gate 2 — Interleaved A/B CPU Benchmark (`ABABAB...`, 7 trials, 20,000 samples @ 192 kHz, `-O3`)
Raw JSON (`BENCH_RC=0`):
```json
{"trials":7,"samples_per_trial":20000,"cases":{"cs_exact":{"baseline_ns_per_sample":168.949,"enhanced_ns_per_sample":664.552,"ratio":3.93344,"sink":0},"cs_smooth_cap":{"baseline_ns_per_sample":199.302,"enhanced_ns_per_sample":1020.73,"ratio":5.12152,"sink":0},"pp_exact":{"baseline_ns_per_sample":375.419,"enhanced_ns_per_sample":999.231,"ratio":2.66164,"sink":0},"pp_smooth_cap":{"baseline_ns_per_sample":393.04,"enhanced_ns_per_sample":1403.12,"ratio":3.56991,"sink":0}}}
```
**Honest architectural interpretation:** `bench_s13c_mosfet.cpp` compares the pre-reduced `gmk_dk_runtime.h` `2x2` port-space `Km` Newton solver (no `RD`/`RS` internal nodes, no `CGSO`/`CGDO`/`CBD`/`CBS`, no backtracking line search) against the unreduced standalone `StackCircuit` solving the full `4x4` MNA matrix with parasitic `RD`/`RS` internal nodes, full re-stamping, and backtracking line search on every Newton iteration. When promoted into `dk_rt/04_model_newton.h`, linear `RD`/`RS` and linear `CGSO`/`CGDO`/`CBD`/`CBS` belong in the pre-factored MNA `G` and `Cd` matrices (off-thread), keeping the hot-path Newton strictly in `2x2` port space.

### Gate 3 — Mutation Testing (3/3 Killed)
- `MUTATE_MOS_JACOBIAN`: `compile_rc=0`, `verify_rc=1` (`max_jac_rel_err=1`, `body_effect=false`, `smooth_subthreshold=false`, `pmos=false`) — **KILLED**
- `MUTATE_DROP_BODY_DIODE`: `compile_rc=0`, `verify_rc=1` (`body_diode_forward=false`) — **KILLED**
- `MUTATE_FLIP_PMOS_POL`: `compile_rc=0`, `verify_rc=1` (`max_jac_rel_err=1`, `pmos=false`) — **KILLED**

### Full Test Suite
Command: `python3 -I gearmodkit/rd/s13c_mosfet_dk_nodal/test_s13c_mosfet_dk_nodal.py -v`
Result: `........` / `Ran 8 tests in 378.808s` / `OK` / `RC=0`.

---

## 3. Promotion / Merge Checklist

1. **`gearmodkit/kit/tools/dk_engine.py`**:
   - Extend `MOSFET_KEYS` (`:323`) and `MOSFET_DEF` (`:335`) with `W`, `L`, `RD`, `RS`, `GAMMA`, `PHI`, `N_SUB`, `CGSO`, `CGDO`, `CBD`, `CBS` (default `W=1.0, L=1.0, N_SUB=0.0`, keeping exact backward compatibility with Wave 3 cards).
   - Port `eval_intrinsic` (`W/L`, `pol * VTO`, `GAMMA`/`PHI` with `PHI_ngspice = 2 * phi_F` conversion, `N_SUB` smooth softplus) into the `dv['kind'] == 'M'` branch (`:513-557`).
   - Add `MOSFET` bulk-voltage port (optional 3rd port `v_SB` when `GAMMA > 0` or external `B != S`).
2. **`gearmodkit/kit/tools/gmk/dk/setup.py`**:
   - Mirror JFET `RD`/`RS` resistor stamping (`:47-48`) inside `elif typ in ('NMOS', 'PMOS', 'MOSFET')` (`:50-54`).
   - Stamp linear `CGSO*W` (G-S), `CGDO*W` (G-D), `CBD` (B-D), `CBS` (B-S) into the reactive element list `el` so they enter `Cd` off-thread with zero per-sample Newton matrix growth.
   - Support optional `B` pin (defaulting to external `S`, **not** internal `s_int`, to match ngspice `M1 d g s s` when `RS > 0`).
3. **`gearmodkit/kit/tools/gmk/dk/emit.py` & `common.py`**:
   - Emit the extended parameter vector (`p[0..10]`) for `kind == 11` matching `dk_rt/04_model_newton.h`.
   - Fix PMOS `VTO` polarity contract (`vto_eff = pol * vto` in C++ or explicitly emit unsigned `VTO` and document).
4. **`gearmodkit/kit/templates/dk_rt/04_model_newton.h` & regenerate `gmk_dk_runtime.h` + `MANIFEST`**:
   - Replace `kind == 11` body (`:637-690`) with `evalIntrinsic` equations (`beta = KP * W / L`, `pol * VTO`, `GAMMA`/`PHI`, `N_SUB` softplus), keeping port-space `Km` Newton untouched.
   - Keep `IS_BD == 0` cleanly disabled and reuse existing `pnjlim` hook (`:874-882`).
5. **`gearmodkit/kit/tools/gmk/spice.py:317`**:
   - Remove the stale `WARN {ref} {val}: MOSFET is spice-only (no dk/C++ model, no curve-check kind): the DSP path refuses it` note once steps 1–4 are merged and add a `curve-check` test covering NMOS/PMOS/push-pull/body-diode parity.
6. **Follow-up check**: Run `gmk.py manifest --check --verify-copies` and full kit regression suite after promoting.

---

## 4. W7-T1 Hardening

Remediated all 3 Medium + Low Verifier findings strictly inside `gearmodkit/rd/s13c_mosfet_dk_nodal/` (base SHA `cf0de71eb14891fe7c944a03866d36ad790b7fd7`) via TDD (`RED -> GREEN`):

1. **Medium 1 — NaN ternary in body-diode `expm1` (and `expCutoff` / `pnjlim`):**
   - Added `expm1Cutoff(double)` (C++) and `expm1_cutoff(x)` (Python) with explicit `!std::isfinite` / `not math.isfinite` fail-closed guards returning `0.0` before any comparison or ternary clamp (previously `arg < 200.0 ? arg : 200.0` evaluated false for `NaN` and returned `expm1(200.0)`).
   - Hardened `expCutoff` / `exp_cutoff` and `pnjlim` with explicit finite checks returning `0.0` on non-finite inputs, and guarded the body-diode block inside `evalIntrinsic` / `eval_intrinsic` with `isfinite(arg)`.
2. **Medium 2 — Parameter validation guards (`W`, `L`, `KP`, `LAMBDA`, `PHI`, `N_SUB`, `N_BD`, plus `IS_BD`, `RD`, `RS`, `GAMMA`, `CGSO`, `CGDO`, `CBD`, `CBS`, `GMIN`, `VTO`, `POL`):**
   - Added `MosfetParams::isValid()` (C++) and `MosfetParams.is_valid()` (Python).
   - Strictly positive & finite: `kp`, `w`, `l`, `phi`, `n_bd`.
   - Non-negative & finite: `lambda`, `is_bd`, `rd`, `rs`, `gamma`, `n_sub` (`n_sub == 0.0` preserved as valid exact Shichman-Hodges default; `< 0` or non-finite rejected), `cgso`, `cgdo`, `cbd`, `cbs`, `gmin`.
   - Finite: `vto`, `pol`.
   - Hardened `effectivePol`/`effective_pol`, `effectiveBeta`/`effective_beta`, `effectiveVto`/`effective_vto`, `bodyDiodeVt`/`body_diode_vt`, `bodyDiodeVcrit`/`body_diode_vcrit`, `smoothOverdrive`/`smooth_overdrive`, `evalVthBody`/`eval_vth_body`, `stampResistor`/`stamp_resistor`, `stampParasiticResistors`, and `CapCompanion::prepare`.
3. **Medium 3 — NaN/Inf guards in `evalIntrinsic` and callers:**
   - Guarded `evalIntrinsic` / `eval_intrinsic`, `eval4Term` / `eval_4term`, and `evalKind11` against invalid parameters and non-finite terminal voltages `(vds, vgs, vsb, vbd)` / `(vD, vG, vS, vB)`, failing closed to all-zero outputs and Jacobian (zero silent `NaN`/`Inf` propagation including `gmin * vds` / `gmin * vgs`).
4. **Low hygiene & negative regression tests:**
   - Updated Base SHA and Branch in `FINDINGS.md`; zero ephemeral temp-path literals, zero `pytest`, zero warnings under `-Wall -Wextra -Werror`.
   - Added `test_09_gate2_python_nan_and_param_guards` and `test_10_gate2_cpp_nan_and_param_guards` in `test_s13c_mosfet_dk_nodal.py` (keeps `unittest.main(argv=[sys.argv[0]])`).

### W7-T1 TDD RED -> GREEN & Gate Outputs
- **TDD RED:** `python3 -I gearmodkit/rd/s13c_mosfet_dk_nodal/test_s13c_mosfet_dk_nodal.py` -> `Ran 10 tests in 374.058s`, `FAILED (failures=2)` (`test_09`: `exp_cutoff(nan) = nan`; `test_10`: missing `expm1Cutoff` / `isValid`).
- **TDD GREEN / Gate 1 + 2 + 3:** `python3 -I gearmodkit/rd/s13c_mosfet_dk_nodal/test_s13c_mosfet_dk_nodal.py dummy_gmk_path` -> `Ran 10 tests in 251.435s`, `OK`, `rc=0`.
- **Kit contract:** `python3 -I gearmodkit/kit/tests/test_selftest_contract.py` -> `Ran 2 tests in 1.073s`, `OK`, `rc=0`.
- **Kit portable:** `python3 -I gearmodkit/kit/tests/test_slim_portable.py` -> `PASS (slim package installs as an open Agent Skill; graph data must name its digitizer)`, `rc=0`.

---

## 5. W9-T3 Extreme-Double Edge-Case Hardening

- **Base SHA:** `613a76aa9f7ec861f3ba0d277b7cf5d464b4fc3a`
- **Branch:** `rd/w9-s13c-extreme-double-guards`
- **Scope:** Strictly `gearmodkit/rd/s13c_mosfet_dk_nodal/*` (`0` diff outside locked path).

Closed both Medium extreme-double edge cases flagged during PR `#137` (`W7-T1`) audit via TDD (`RED -> GREEN`):

1. **C++ (and Python mirror) extreme-double overflow guards (`eval4Term` / `evalIntrinsic` / `evalKind11` / `pnjlim` / `kp/w/l`):**
   - `MosfetParams::isValid()` / `effectiveBeta()` (and Python mirrors): guard `wl = w / l` and `beta = kp * wl` against overflow to `Inf`, underflow to `0.0`, and non-finite/non-positive values.
   - `MosfetParams::bodyDiodeVcrit()` (and Python mirror): guard `denom = kSqrt2 * is_bd`, `ratio = vt / denom`, and `std::log(ratio)` against non-finite/non-positive values.
   - `pnjlim()` (and Python mirror): guard `dv = vnew - vold`, `two_vt = 2.0 * vt`, `ratio`, `arg = 1.0 + ratio`, and final `res` against overflow (failing closed to finite `vcrit` or `vold`).
   - `smoothOverdrive()` / `evalVthBody()` (and Python mirrors): guard `a = x / ut`, `two_phi`, `two_phi + vsb_local`, and outputs against overflow/non-finite values.
   - `evalIntrinsic()` / `evalKind11()` / `eval4Term()` (and Python mirrors): guard `vds`, `vgs`, `vsb`, `vbd` **before** calling `evalIntrinsic` or forming `gmin * vds` / `gmin * vgs`, guard `vdb = vsb + vds`, `vg_minus_vd = vgs - vds`, `vgst_raw`/`vgdt_raw`, and verify all returned currents and Jacobian entries are finite (fail closed to all zeros on overflow).
   - C++ `CapCompanion::prepare()`: guard `K * c` overflow (zeroes `c` and `geq` cleanly, `noexcept`).
   - Normal physical operating ranges remain bit-exact (`0` regression across all existing ngspice parity, Python-vs-C++ null, and Jacobian tests).
2. **Python `CapCompanion` input validation guards:**
   - Added explicit `ValueError` validation in `CapCompanion.__init__(c, fs, a, b, method="trap", dt=None)` rejecting non-finite or negative `c`, non-finite or `<= 0` `fs` / `dt`, invalid `method`, and `k` / `geq` (`C / dt` or `k * c`) overflow.
   - Added matching finite-state `ValueError` checks in `CapCompanion.reset_dc()` and `CapCompanion.commit()`.

### W9-T3 TDD RED -> GREEN & Gate Outputs
- **TDD RED:** Targeted `unittest` run of `test_11_gate2_cpp_extreme_double_and_beta_guards` + `test_12_gate2_python_cap_companion_and_extreme_guards` -> `Ran 2 tests in 0.665s`, `FAILED (failures=2)` (`test_11`: `rc=10` non-finite output in `eval4Term`; `test_12`: `ValueError not raised : CapCompanion should reject c=nan`).
- **TDD GREEN (targeted):** `Ran 2 tests in 0.623s`, `OK`, `rc=0` (ASan + UBSan `-Wall -Wextra -Werror` clean).
- **Full S13c Suite:** `python3 -I gearmodkit/rd/s13c_mosfet_dk_nodal/test_s13c_mosfet_dk_nodal.py dummy_gmk_path` -> `Ran 12 tests in 253.983s`, `OK`, `rc=0`.
- **Kit Contract:** `python3 -I gearmodkit/kit/tests/test_selftest_contract.py` -> `Ran 2 tests in 1.055s`, `OK`, `rc=0`.
- **Kit Portable:** `python3 -I gearmodkit/kit/tests/test_slim_portable.py` -> `PASS (slim package installs as an open Agent Skill; graph data must name its digitizer)`, `rc=0`.
