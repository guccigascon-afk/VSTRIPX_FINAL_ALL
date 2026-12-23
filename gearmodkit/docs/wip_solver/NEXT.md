# WIP solver: state and next command

Work dir: /tmp/claude-0/s/965460109556/scratchpad/cpu (may vanish; copies are here). Worktree /home/user/kit-solver, branch fix/solver-converge. Gears: feat/rude-tube-tube-cards (nothing changed yet).

## Done
- RED test tests/test_rt_mode_converges.py: 37 points failed with the old caps (up to 5377 failed solves, null +1 dB).
- Scalar path: iteration caps of setRtMode removed (dk_rt/02, 04). Kit test: 0 failed solves, null <= -120 dB on all points. verify-cpp driver now calls setRtMode(true).
- Highway 1.4.0 (commit 2607d3b5b0113992fe84d3848859eae13b3b52c1) kernel: dk_rt/00_tube_kernel.h (re-entered per instruction set, the runtime includes itself), 01b_tubes.h (data, dispatch), hooks tubeStep/tubeMats in 02.
  test_rt_mode_converges PASS (AVX2, SSE2, mono, scalar). highway fetch + placing next to the runtime done (tools/gmk/highway.py).

## Numbers (rude_tube, 8x, study builds)
- Instructions per host sample, hand AVX2 kernel vs Highway: TR 1k -18: 23953 / 23688; TR 15k 0: 49188 / 48690; P1_OD2 1k 0: 32381 / 31965. Shipped: 162281 and 323122 on the first two.
- Wall us/sample (min of 7, interleaved) shipped / hand / Highway / Highway with hwy::Exp+Log / SSE2 only: TR 1k 18.56/4.47/4.55/5.22/8.11; TR 15k 0 39.98/13.00/13.04/15.56/21.32; P1_OD2 15k 0 48.55/13.27/14.95/18.31/22.45.
- Low-order polynomials everywhere: worst null -128.1 dB, same as the accurate ones.

## Proven since
- 13 configurations x 8 points on the shipped DSP: 0 failed solves, worst null -100.0 dB (TR_LPF, a -46 dB signal), against the converged solution.
- Moving pots -141.7 dB, mono -136.0 dB, reset = fresh, NaN burst recovers like the reference, blocks 1/64/513 equal (6e-11), 0 alloc / 0 free.
- MP573 and TS500 circuits: bit-identical to the old solver without caps (15 points each). MP573's product never called setRtMode.
- Stop/start fault: COMP base PluginProcessor.h fixed (callback_rt RED 4.42, GREEN). MP573 and V-STRIP X have reset() and always prepare. TS500 always prepares but has no reset(). SAT base: same as TS500.
- Gears 8640fd3 carries the new DSP.

## Next
1. evi.py verify, then evi.py audit (39 runs) write rude_tube evidence; cpu_product, cpu_profile, pluginval, demo WAVs.
2. DECISIONS.md of rude_tube: close LOI MO, new CPU row. `gmk.py check --root rude_tube_proj_src`.
3. Bounded look at P1_OD2 aliasing. Merge the base, full gate run, delete this folder (the slim package test fails while it exists).
