# Wave 13 Task W13-T2 — MOSFET DK Extreme-Double Guards Findings

Standalone C++17 (`-std=c++17 -O2 -Wall -Wextra -Werror -fsanitize=address,undefined`, LSan enabled where supported) guard bench closing the 4 residual edge cases from PR #137 (`s13c_mosfet_dk_nodal`) with zero modifications to `s13c_mosfet_dk_nodal/*`.

## Residual Edge Cases Closed

| Component | Residual Gap in `s13c_mosfet_dk_nodal` | Hardened Guard in `mosfet_dk_extreme_guards.hpp` | Extreme Vectors Verified |
| --- | --- | --- | --- |
| `eval4Term` | Intermediate `beta * vgst * vgst` and `2.0 * gmin` / `gmin * vds` overflow before final finite check | `safeSquareTerm()`, pre-eval `g * vds`, `g * vgs`, `2.0 * g` checks, full 4x4 finite fail-closed return | `±1e308`, `±DBL_MAX`, `±1e-315`, `±0.0`, `±inf`, `NaN`, `gmin=DBL_MAX` |
| `pnjlim` | When `vt = 1e308`, `two_vt = 2.0 * vt` overflows to `inf`, skipping the clamp branch and returning unlimited `vnew` | Explicit `!std::isfinite(two_vt)` clamp to `vcrit`, plus `dv`, `ratio`, `arg = 1 + ratio`, and `std::log` finite guards | `vt=1e308`, `±1e308`, `±DBL_MAX`, `±1e-315`, `±0.0`, `±inf`, `NaN` |
| `kp/w` | `w / l` computed before `kp *` causes spurious `0.0` when `kp * w / l` is finite (e.g. `1e-200 * 1e308 / 1e-10`) | `kp_w_guard(kp, w, l)` tries `w/l`, `(kp*w)/l`, then log-domain fallback with strict overflow/underflow bounds | Representable extremes, `±DBL_MAX`, `±1e-315`, `±0.0`, `±inf`, `NaN`, negatives |
| `CapCompanion` | `resetDC`, `current`, and `commit` lacked `isfinite` / overflow guards, allowing permanent `hist` poisoning | Guards on `prepare`, `resetDC`, `current`, `commit`, and bounds-checked `stamp` (fail closed to `0.0`) | `±1e308`, `±DBL_MAX`, `±1e-315`, `±0.0`, `±inf`, `NaN`, Trap & BE |

## Verification Summary

- **Compiler / Sanitizers:** `g++ -std=c++17 -O2 -Wall -Wextra -Werror -fno-omit-frame-pointer -fsanitize=address,undefined` with `ASAN_OPTIONS=detect_leaks=1:abort_on_error=1` and `UBSAN_OPTIONS=print_stacktrace=1:halt_on_error=1`.
- **RT Allocation Proof:** `rt_allocs=0` verified across 10,000 hot-loop iterations of all 4 components via global `operator new` / `operator new[]` counters.
- **No Worktree Binaries:** Runner compiles exclusively inside `tempfile.TemporaryDirectory()`.

## Mutation-Kill Matrix (3/3 Killed)

| Mutation | Description | Expected Failure | Status |
| --- | --- | --- | --- |
| `--mutate=1` | Removes `kp_w_guard` overflow/NaN/sign checks (naive `(w / l) * kp`) | Non-finite / wrong `kp/w` outputs (`rc != 0`) | Killed |
| `--mutate=2` | Restores `pnjlim` `two_vt` overflow bypass on `vt = 1e308` | Unlimited `vnew = 1e308` instead of `vcrit` (`rc != 0`) | Killed |
| `--mutate=3` | Removes `CapCompanion::commit` finite/overflow guard | `hist` poisoned with `Inf`/`NaN` (`rc != 0`) | Killed |
