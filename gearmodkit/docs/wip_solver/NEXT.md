# WIP solver: state and next command

Work dir: /tmp/claude-0/s/965460109556/scratchpad/cpu (may vanish; copies are here). Worktree /home/user/kit-solver, branch fix/solver-converge. Gears: feat/rude-tube-tube-cards (nothing changed yet).

## Done
- RED test tests/test_rt_mode_converges.py: 37 points failed with the old caps (up to 5377 failed solves, null +1 dB).
- Scalar path: iteration caps of setRtMode removed (dk_rt/02, 04). Kit test: 0 failed solves, null <= -120 dB on all points. verify-cpp driver now calls setRtMode(true).
- Highway 1.4.0 (commit 2607d3b5b0113992fe84d3848859eae13b3b52c1) kernel: dk_rt/00_tube_kernel.h (re-entered per instruction set, the runtime includes itself), 01b_tubes.h (data, dispatch), hooks tubeStep/tubeMats in 02.
  NOT TESTED YET in this form; the study build of the same kernel was.

## Numbers (rude_tube, 8x, study builds)
- Instructions per host sample, hand AVX2 kernel vs Highway: TR 1k -18: 23953 / 23688; TR 15k 0: 49188 / 48690; P1_OD2 1k 0: 32381 / 31965. Shipped: 162281 and 323122 on the first two.
- Wall us/sample (min of 7, interleaved) shipped / hand / Highway / Highway with hwy::Exp+Log / SSE2 only: TR 1k 18.56/4.47/4.55/5.22/8.11; TR 15k 0 39.98/13.00/13.04/15.56/21.32; P1_OD2 15k 0 48.55/13.27/14.95/18.31/22.45.
- Low-order polynomials everywhere: worst null -128.1 dB, same as the accurate ones.

## Next
1. `g++ -std=c++17 -O2 -Wall -Wextra -Werror` build of the runtime with and without the Highway headers, -mavx2, -march=haswell, -march=native, clang++.
2. tools/gmk/highway.py: fetch the pinned headers (sha256 per file) to a user cache; dk emit / bridge / partition copy them next to gmk_dk_runtime.h; offline = scalar solver, WARN line.
3. `python3 -I tests/test_rt_mode_converges.py` with the kernel on, then manifest --update, selftest --fast. Merge the base (feat/v1-kit-and-vstripx) before the final gate run.
4. MP573, TS500 null; rude_tube regeneration; state-survives-stop/start fault: PluginProcessor.h has no reset() override (RED test first; kit template VDL_COMP_DSP_Base_1_0_4 and VDL_SAT_DSP_Base_1_0_0 have the same file).
5. VST3, pluginval 10, demo WAVs, one bounded look at P1_OD2 aliasing. Delete this folder before merge.
