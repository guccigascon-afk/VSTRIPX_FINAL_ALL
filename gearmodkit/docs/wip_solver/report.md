# rude_tube CPU study: CHECKPOINT (paused by coordinator, resume when the rude_tube sound is locked)
State studied: gmk-gears 48e12f6, 8x OS, 48 kHz host, stereo, g++ 13.3 -O3, no -march. All work in this directory; no repo touched.

## Setup / files
- base/ = pristine export. truth/ = same runtime, step tolerance 1e-13, Newton caps 300/400, source stepping 32x60 (fully converged reference).
- tk/gmk_dk_tubes.h = the new kernel (now = v3). mk.py NAME = copies base, adds the kernel, hooks gmk_dk_runtime.h by string replace -> NAME/.
- v2/, v3/ = built variants. patch_v2_runtime.diff (runtime hooks), v2/gmk_dk_tubes.h (new file), patch_v3_over_v2_tubes.diff (predictor).
  mk.py asserts on each anchor: if the runtime has changed when resuming, it stops instead of patching wrongly. mk.py takes the kernel from tk/ (v3); for v2 use v2/ as is.
- h.cpp = harness: `./h cfg freq dBFS N out|- mode(sine two noise nan step) P_DRIVE reps nch`. sine: R = -6 dB, 1 rad phase. cfg: 0 TR, 3 P1, 5 P1_OD2.
- sweep.py REF VAR cfgs pots = nulls (worst of L/R, first 4800 of 24000 samples skipped), max H2-H5 difference, iterations, failed solves. ins.sh BIN = instructions/host sample (callgrind, inside CompRuntime::process).

## Commands
    cd /tmp/claude-0/s/965460109556/scratchpad/cpu
    B=base/rude_tube_proj_src/dsp/source
    g++ -O3 -std=c++17 -g -I$B h.cpp -o h_base ; g++ -O3 -std=c++17 -g -Itruth h.cpp -o h_truth
    g++ -O3 -std=c++17 -g -Iv2 h.cpp -o h_v2                                   # tolerance 1e-7 (default)
    python3 mk.py v3 && g++ -O3 -std=c++17 -g -DGMK_TK_TOL=1e-4 -DGMK_TK_PRED=1 -Iv3 h.cpp -o h_v3
    python3 sweep.py h_truth h_v3 0,3,5 0.5     # > 2 min: run in background
    ./ins.sh h_v3                               # > 2 min: run in background
If the sound (header, runtime) changes: re-export base, rebuild truth (sed edits = `diff truth/gmk_dk_runtime.h $B/gmk_dk_runtime.h`), and DELETE out/ (sweep.py caches h_base/h_truth renders there).

## Finding 0: the shipped solver does not converge on some loud signals (h_base vs h_truth null)
TR 15 kHz 0 dBFS -32.7 dB (4529 failed solves); P1 15 kHz 0 dBFS -35.0 (469).
P1_OD2: 1 kHz -6/0 dBFS -58.4/-57.8; 5 kHz -18/-6/0 -60.7/-40.5/-33.8; 15 kHz -18/-6/0 -33.7/-25.9/-23.6 (up to 6000 failed solves).
All other points: -136 dB or better. Cause not isolated (suspects: real-time iteration caps, 1 V/iteration grid limiter).
Consequence: at those points a variant that is right cannot null against the shipped output; its sound differs from the shipped one there. So nulls below are against h_truth.

## Profile of the shipped DSP, TR, % of instructions
| | 1 kHz -18 dBFS | 15 kHz 0 dBFS |
|---|---|---|
| instructions / host sample (stereo) | 162,281 | 323,122 |
| exp/log1p/pow/atan (libm) | 21.6 | 29.4 |
| tube law outside libm | 16.1 | 17.7 |
| Newton loop with inlined LU | 22.8 | 28.5 |
| other LU / kept LU / matvec | 10.9 | 6.3 |
| predictor + limiter | 12.4 | 9.4 |
| state update, port sources, guard | 12.3 | 6.2 |
| up/down FIR + wrapper | 1.9 | 0.9 |
| other | 1.9 | 1.6 |
Newton iterations per chain solve (both partitions summed, minimum possible 2): 2.83 / 6.44. Split per partition: not measured. FIR + wrapper share is by function name, so it is approximate.

## Variants: instructions / host sample
| signal | base | v1 | v2 | v2 gain |
|---|---|---|---|---|
| TR 1k -18 | 162281 | 39566 | 27974 | 5.8x |
| TR 1k 0 | 175585 | 42141 | 30523 | 5.8x |
| TR 15k -18 | 204876 | 46046 | 34484 | 5.9x |
| TR 15k 0 | 323122 | 62084 | 50523 | 6.4x |
| P1 1k -18 | 162897 | 39637 | 28045 | 5.8x |
| P1 15k 0 | 307454 | 62189 | 50626 | 6.1x |
| P1_OD2 1k -18 | 174952 | 42094 | not measured | |
| P1_OD2 1k 0 | 179193 | 42995 | not measured | |
| P1_OD2 15k 0 | 397514 | 63364 | not measured | |
- v1: AVX2 Newton, 4 lanes = 2 tubes x 2 channels; own exp/log/atan (fit error about 1e-14); (I+KJ) solved by 2x2 blocks; no pivoting, no 1 V limiter.
- v2: v1 + port sources / state / output in one packed kernel, vector state guard. Same tolerance as shipped (1e-7).
Nulls vs h_truth at 60/1k/5k/15k Hz x -30/-18/-6/0 dBFS, H2-H5 difference 0.000 dB and 0 failed solves in every run:
| variant | configs | worst null | iterations TR 15k 0 / P1_OD2 15k 0 |
|---|---|---|---|
| v2 tol 1e-7 | TR,P1,P1_OD2 | -155.1 dB | 7.56 / 8.02 |
| v2 tol 1e-5 | TR,P1_OD2 | -139.6 dB | 7.07 / 7.53 |
| v2 tol 1e-4 | TR,P1_OD2 | -127.8 dB | 6.85 / 7.18 |
| v3 tol 1e-4 + slope-corrected predictor | TR,P1_OD2 | -128.1 dB | 5.89 / 6.45 |
v3 at -18 dBFS 5 kHz: 2.91 against 2.99 iterations; 15 kHz: 3.08 against 3.56. v3 instruction count NOT measured (predictor costs one extra solve). Tolerance 1e-3 and 1e-2: not completed.
Wall time (best of 3, not interleaved, load 1.8): TR 1k -18 base 12.30 us/sample, v1 4.07 (3.0x); TR 15k 0 27.98 -> 11.44 (2.4x). Gain in time is smaller than in instructions.
After a machine restart: v2 8.70 against v1 11.38 us (1.3x), base not rerun; do not mix the two sessions.

## Real-time safety, by reading the code
No allocation or lock in the kernel; at most 24 iterations, then the shipped scalar solver with its own caps. NaN/Inf input goes to the scalar path. State guard limits as shipped (|s|<1e7, |y|<1e6). Not tested.

## Unproven / not done
1. v2 against base wall time, interleaved. 2. v3 instructions. 3. The other 10 configs, other pot positions, moving pots, config crossfade, reset.
4. NaN/step/noise modes of h.cpp, denormals, allocation test. 5. Mono: kernel duplicates the channel, so mono should gain about half; not measured.
6. Aliasing: the 'al' column of sweep.py is INVALID (dominated by the slow DC settling, not aliasing); needs a window and a low cut-off.
7. MSVC, clang, ARM: not built. CPUs without AVX2 and ARM keep the scalar solver, no gain. 8. No web research done yet, no query log, no licences checked (kernel code is original).
9. No trade-off variant (lower OS, halfband IIR, ADAA) tried. 10. No listening, no DAW.

## Next steps, in order
1. If the locked sound changed, rebuild base/truth/v2 as above. 2. ./ins.sh h_v3; keep the predictor only if it lowers instructions. 3. Interleaved wall time base/v2/v3 with load.
4. Items 3-6 above. 5. 1-D tables for softplus^x, and AVX FIR. 6. Web research, then trade-off variants.
Proposed patch order: v2 (with a decision by the user, since it changes the output where the shipped solver fails), then tolerance 1e-4, then v3 predictor if measured cheaper.
