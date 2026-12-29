# W12-T3: Rude Tube Stale-State Repro & `reset()` Idempotence Guard

- **Branch**: `rd/w12-rude-tube-stale-state`
- **Base SHA**: `451b3fe84d84125834614da41c7c6d03ed348ca9`
- **Scope**: `gearmodkit/rd/w12_rude_tube_stale_state/*` (standalone C++17, zero external deps beyond stdlib)
- **Date**: 2026-12-30 NZDT

## Problem & Model

In DAW transport stop/play cycles on tube/vari-mu/DK-nodal compressor stages (Rude Tube style), omitting quiescent re-initialization of any internal memory group inside `reset()` leaves residual state after a hot transient burst, producing an audible stale-state thump/click (`null > -80 dB` vs cold-start).

`rude_tube_stale_state_guard.hpp` models all four failure classes deterministically at `48000 Hz` with 2x polyphase FIR oversampling:

1. **DK-nodal capacitor & previous-node states**: `v_cap_couple_`, `v_cap_cathode_`, `i_cap_prev_`, `v_prev_`
2. **Dual-time-constant sidechain envelope detector**: `sc_env_fast_`, `sc_env_slow_`, `sc_gr_v_`
3. **2x polyphase FIR oversampling delay lines**: `os_up_hist_`, `os_down_hist_`
4. **Fixed-budget damped Newton-Raphson warm-start guess**: `newton_v_guess_` (plus diagnostics `last_newton_iters_`, `last_nan_events_`)

## Files

- `rude_tube_stale_state_guard.hpp`: Standalone C++17 `RudeTubeCompressorStage` with complete quiescent `reset()` and `reset_buggy_stale(mask)` negative control.
- `rude_tube_stale_state_bench.cpp`: CLI bench (`--scenario`, `--json`) exercising cold-vs-restart parity, `reset()` idempotence, NaN/Inf poisoning recovery, buggy-stale negative control, and single-fault mask probes.
- `bench_rude_tube_stale_state.py`: Deterministic runner compiling `rude_tube_stale_state_bench.cpp` inside a Python `tempfile.TemporaryDirectory()` with ASan/UBSan and `-Wall -Wextra -Werror`.
- `test_w12_rude_tube_stale_state.py`: Stdlib `unittest` suite (`0 pytest`, 6 tests).

## Compiler & Sanitizer Verification

```text
g++ -std=c++17 -O2 -Wall -Wextra -Werror -fsanitize=address,undefined -Igearmodkit/rd/w12_rude_tube_stale_state gearmodkit/rd/w12_rude_tube_stale_state/rude_tube_stale_state_bench.cpp -o <tempdir>/rude_tube_stale_state_bench
```

- Compile & run via `python3 gearmodkit/rd/w12_rude_tube_stale_state/bench_rude_tube_stale_state.py`: **`rc=0`**, `compile_ok=True`, `sanitizers=address,undefined`, `overall_pass=True`.
- Unit tests via `python3 gearmodkit/rd/w12_rude_tube_stale_state/test_w12_rude_tube_stale_state.py`: **`rc=0`**, `Ran 6 tests in 1.887s — OK`.

## Measured Null dB Results

| Scenario / Probe | `max_abs_diff` | `null_db` (vs ref peak) | Gate | Result |
| :--- | ---: | ---: | :--- | :--- |
| `cold_vs_restart` (`hot -> stop -> reset() -> play`) | `0` | `-inf` | `<= -160 dB` | PASS |
| `idempotence` (`reset(); reset();` vs single `reset()`) | `0` | `-inf` | `<= -160 dB` | PASS |
| `nan_recovery` (`NaN/Inf -> reset() -> play`) | `0` | `-inf` | `<= -160 dB` & finite | PASS |
| `buggy_stale` (negative control, `BUG_ALL_STALE`) | `0.423711819329` | `-1.043075638` | `> -60 dB` (must fire) | PASS |
| `[probe] stale_capacitor_only` | `0.109515009087` | `-12.79501434` | diagnostic | fired |
| `[probe] stale_sidechain_only` | `0.429067066789` | `-0.9339835845` | diagnostic | fired |
| `[probe] stale_oversampler_only` | `1.01779228955` | `+6.568695918` | diagnostic | fired |
| `[probe] stale_newton_only` | `1.66832342861e-06` | `-109.1388822` | diagnostic | fired |

All three `reset()` parity scenarios achieve exact bit-for-bit equality (`max_abs_diff == 0`, `-inf dB`) against a freshly constructed cold-start instance. The negative control fires loudly at `-1.04 dB`, and every single-fault mask independently violates the `-160 dB` parity threshold.

## Deliberate Mutation-Kill Proof (`3/3 KILLED`)

Each mutation temporarily skipped one quiescent reset group in `RudeTubeCompressorStage::reset()`, ran `python3 gearmodkit/rd/w12_rude_tube_stale_state/test_w12_rude_tube_stale_state.py`, and restored the original header verbatim:

| Mutation | Change in `reset()` | `rc` | Status | Failing Tests |
| :--- | :--- | ---: | :--- | :--- |
| `M1_skip_sidechain_env_reset` | Skip `sc_env_fast_`, `sc_env_slow_`, `sc_gr_v_` | `1` | KILLED | `test_asan_ubsan_compile_and_run_ok`, `test_cold_start_vs_hot_restart_null`, `test_nan_inf_poisoning_recovery` |
| `M2_skip_oversampler_delay_reset` | Skip `os_up_hist_.fill(0.0)`, `os_down_hist_.fill(0.0)` | `1` | KILLED | `test_asan_ubsan_compile_and_run_ok`, `test_cold_start_vs_hot_restart_null`, `test_nan_inf_poisoning_recovery` |
| `M3_skip_newton_warm_start_reset` | Skip `newton_v_guess_ = kQuiescentNewtonGuess` | `1` | KILLED | `test_asan_ubsan_compile_and_run_ok`, `test_cold_start_vs_hot_restart_null`, `test_nan_inf_poisoning_recovery` |
