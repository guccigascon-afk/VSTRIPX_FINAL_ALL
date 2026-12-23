2026-12-23 12:1x step 1 done: worktree /home/user/kit-solver, branch fix/solver-converge from origin/feat/v1-kit-and-vstripx (45ebdc9)
2026-12-23 12:15 step 2 done: RED test tests/test_rt_mode_converges.py pushed (37 points fail; logs/red_kit.txt, logs/red_rude.txt: P1_OD2 1k 0 dBFS 10 fails, TR 15k 0 dBFS 4529 fails)
2026-12-23 12:25 step 3 measured: Highway kernel = hand kernel (instructions -1 %, wall within noise), Highway own Exp/Log +20 % so own polynomials stay; low-order polynomials null -128.1 dB (same as accurate). Scalar path: caps lifted, kit test 0 fails. DECISION Highway
2026-12-23 12:27 WIP pushed 3aada9c
2026-12-23 12:32 step 3 GREEN for the kit test
2026-12-23 12:42 step 5 partly: gears 8640fd3 = new DSP; 13 cfg x 8 points 0 fails, worst null -100.0 dB; mono/pots/reset/NaN/blocks/alloc OK. Running verify-cpp + audit-4b
2026-12-23 12:46 step 4 done: MP573 and TS500 circuits bit-identical to the uncapped old solver (15 points each); old RT caps failed there too (MP573 15 V 15 kHz 2633, TS500 from 1 V). Reset fault fixed in COMP base (RED 4.42, GREEN rc 0)
