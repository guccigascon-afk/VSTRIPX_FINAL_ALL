# V-STRIP X 0.1.0-r3 (plan v4.1 LOCK, MP573 re-emit + exact-core fast path) | Sổ

> Bàn giao audit: `/mnt/project-files/AUDIT_HANDOFF.md`. Bản này (project files) mới hơn `docs/DECISIONS_X.md` trong src zip r3 (chỉ thêm dòng same_files r3 + sửa đường dẫn/nhãn r1).

Strip = composition of locked donors. No netlist of its own: each block keeps its donor's netlist/ledger. Gate here = donor
byte identity + per-block identity gates + strip gates. Evidence: `evidence/` (source sha of all `source/*` = 20caf8b6 at
the CPU run; recompute before reuse).

## Gate (machine)

| Gate | Command | Result 2026-12-10 |
|---|---|---|
| **r3 regate (2026-12-10, MP573 fast path keeps cores exact)** | rebuilt from r2 src zip on cloud, same commands; MP573 canonical = `x/r3/MP573X/Source/` (runtime r3b 9d37f681, mp573_dk.h fac5c508, mp573_trim.h 156f821e) | ctest 3/3, verify_x 16 PASS/0 FAIL (numbers identical to r2), validator 47/47, pluginval s10 SUCCESS: `evidence/*_r3b.txt`. r2 re-run first, same results as recorded (`evidence/*_rerun.txt`) |
| **r2 regate (MP573 re-emit)** | same as rows below, MP573 canonical = `mp573_reemit/` (mp573_dk.h fac5c508, gmk_dk_runtime.h 1572142e, mp573_trim.h 156f821e) | same_files 19/19, verify_x 16 PASS/0 FAIL, ctest 3/3, validator 47/47, pluginval s10 (GUI incl.) SUCCESS: `evidence/*_011.txt`, `verify_x_mp573reemit.txt` |
| **same_files r3 (2026-12-10, handoff)** | same script, TGL 1.3.3 zip staged from PC (`pc_mirror/work/TGL_Levels_1.3.3.zip` 4be897f9), TS500 from kit 0.15.3 full zip, MP573 `x/r3/MP573X` | 19/19 PASS (MU524 = `pc_mirror/ext/mu524/VDLMU524_Hardware_1_2_1_Source.zip`): `r3/evidence/same_files_r3_19of19.txt` (17/19 run before MU524 was pulled: `same_files_r3_17of19.txt`) |
| Donor byte identity (r1/r2) | `python3 tests/same_files.py <TGL 1.3.3> <VDLTS500_0_1_6> <VDLMU524 1.2.1> <MP573DK>` | PASS 19/19 (`evidence/same_files.txt`) |
| Strip gates (r1) | `python3 tests/verify_x.py build/render x <ts500_render>` (+ ablated renders, see header) | 16 PASS / 0 FAIL (sửa 2026-12-10: sổ cũ ghi 18; file bằng chứng r1 có 16 [PASS] + dòng [INFO], cùng tên gate với r2/r3) (`evidence/verify_x.txt`) |
| Engine RT / automation / bypass PDC 76 | ctest `native_check` | PASS, alloc 0 |
| G2 SC = ColourStrip det.py analog | ctest `sc_check` | PASS, worst 0.0008 dB |
| JUCE wrapper, state, host bypass | ctest `callback_check` | PASS |
| VST3 (Linux, JUCE 8.0.12) | Steinberg `validator` (vst3sdk master build) | 47/47 PASS |
| pluginval 1.0.4 strictness 10 | `pluginval --strictness-level 10 --validate-in-process` | SUCCESS (its own `--vst3validator` wrapper fails: passes the .so path, validator needs the bundle; validator run directly = 47/47) |
| CPU | `tests/bench.cpp` | see CPU: ≤ 26 % @48 k up to +20 dBu peaks; 77 % only past MP573 clip |

## Donors (version, source, what X uses)

| Block | Canonical | In X | Diff found → action |
|---|---|---|---|
| MP573 Line (SW4 30, trim P1 ±10 dB) | MP573DK (MP573_R2 42b27d1c), staged 2026-12-09 | `mp573/*` byte-identical, `preamp/Mp573Line.h` wrapper, 2x host | r2: re-emitted here with kit 0.15.2 (`dk match` models_dk b1b0cdff, 2N6488 Rev.16 card, LINE30 config, P2 0.11287); kit emit drops fast-path → ported into runtime (null vs kit runtime −125…−63 dB, 0 Newton fail). verify-cpp null −160 dB, ngspice gain −0.138/−0.139 dB. audit-4b (P1 0.5, null −60): 1 kHz −10/0/10/20/26 dBu −112.5/−111.7/−105.0/−89.3/−95.8; 15 kHz +20 −89.6; 50 Hz +20 −59.9 raw (kit PASS via gain+phase-compensated −67.7; borderline). Product/oracle gain −0.25 dB = audit run without the emit load (`--rs 150 --load OUT_P,OUT_N=24k`); with it −0.000/−0.001 dB (`evidence/audit4b_50_load_vs_noload.txt`). **r3 (bug, fixed):** the hand-ported fast path linearised the T1/T2 cores and deleted the core LF H2 (kit runtime −55.6 dBc @20 Hz +4 dBu → −170; null −54 dB on bass program at +4 dBu RMS). r3b solves the cores exactly inside the fast path (ncore×ncore Newton, BJTs linear at DC, guard on BJT junctions only). audit-4b r3b with emit load: 1 kHz −10/0/10/20/26 −119.1/−115.3/−105.4/−89.5/−96.6; 20 Hz 4/10/20 −100.5/−94.9/−91.5; 30 Hz 4/14 −107.1/−97.6 (see MP573 ledger for 50 Hz/15 kHz) |
| LA502 opto | **no standalone canonical DSP**; R3 rack (TGL 1.3.3 `dynamics/La502.h`, VTRC-FUSE-R3 33e0be39) | byte-identical to TGL | GAP open: R3 netlist not in the TGL package, LA502T 0.1.3 is the tube variant (other device). Kept as in TGL |
| MU524 vari-mu | VDLMU524_Hardware 1.2.1 (zip 1_2_1; VERSION file says 1.2.0, header 1.2.1) | canonical cell (`mu524/*` byte-identical) inside the R3 shell (`dynamics_x/DynamicsX.h`) | TGL cell was the rejected ECC189 lineage (GR ceiling ~13 dB; 10.4 dB at TP6 −8 V) → replaced. `tests/cal_mu.cpp`: gain 0.99994, TP6 2/3.6/8 V → 2.958/6.000/20.000 dB |
| SC filter | ColourStrip 0.5.3 G2 (colour_strip.net G2 463fbecc, det.py, colour_core.hpp DetBiq) | `sc/ScFilter.h` = same formulas + values; Stock = MU524 SW2A HPF in (C15, R18‖R19, 234.7 Hz) | first X draft had a hand-made bell (Q 1.4) and no Stock position (plan says Stock 235 / 90 / 90+6k) → fixed 2026-12-10 |
| TS500 | VDLTS500 0.1.6 (kit reference gear) | `ts500/*` byte-identical; frozen Mid / 15" / EQ~, P2 0 dB, DRIVE knob = P1 law (knob 5 = −0.604 dB) | none in code. Strip ran it at 2x host for host ≥ 88.2 kHz (donor = 4x) → fixed (own B pair, PDC still 76) |
| Output driver | TGL 1.3.3 native block (VTRC-IO-R1 d53e851e, G9 SRPP + LL5402) | byte-identical except include (`io/Table.h` = Mp566.h table, unchanged) | TGL 1.3.3 `Strip.h:216` passes two `drive2x()` calls as arguments (unspecified order; GCC runs y[1] first) on the 2x path → fixed in X. **Bug also live in TGL 1.3.3 at host ≥ 88.2 kHz.** |

## Calibration constants (CALIBRATION, measured)

- 0 dBFS = +22 dBu (kVfs 13.794 V); −18 dBFS sine 1 kHz → out −18.00 dBFS, PREAMP/OUTPUT 0.0 VU at 44.1/48/96 k.
- kMp573LineUp 1.0459 (+0.390 dB), kOptoLineUp 1.0525676 (TGL), kTapeLineUp 1.2363 (+1.844 dB; TS500 at knob 5), muRackGain 1.0.

## Gate corrections (disclosed; criteria changed after a run)

1. trim gate expected shaft ends → knob value. 2. alias "driven" = +10 dB over 0 VU (TGL definition), +20 dB is INFO.
3. stress release 10 → 20 s (TGL donor itself holds 0.32 dB at 10 s). 4. GR meter gate −8 → −18 dBFS (canonical MU524
extrapolated region at +14 dBu). 5. alias vs TS500: first gate fed the donor a sine at DRIVE 0 dB while X default is −0.604
dB; replaced by ablation gates (alias-chain ≤ −60 dBc TGL rule; alias-ts500 identity ≤ 0.1 dB; alias-strip = X ≤ max(−60,
donor fed the strip's own pre-TS500 signal) + 0.5 dB). Residual +2.25 dB at −66.6 dBc (trim +10, 7.1 kHz, 48 k) traced
to LA502/MU524 ultrasonic products (vanishes with dynamics ablated: 0.00 dB). 6. sc-level ≤ 0.1 dB came from the
non-canonical bell; canonical G2 bell is +0.371 dB at 1 kHz → bound = filter response + 0.02 dB. 7. sc-hpf now Stock vs
90 at 150 Hz (theory +4.8 dB detector level).

## CPU r1 (Xeon 2.3 GHz cloud, stereo, % of one core, `evidence/cpu_X.txt`; r3 numbers: Open → `r3/evidence/cpu_r2_vs_r3b.txt`)

| Host | nominal | trim +10 | trim +10, +5 dB program | trim +10, +10 dB | TGL 1.3.3 nominal |
|---|---|---|---|---|---|
| 48 k | 16.4 | 22.2 | 36.1 | 76.5 | 9.4 |
| 96 k | 34.5 | 37.2 | 62.2 | 130.9 | 15.0 |

Ablation 48 k: without MP573 10–11 % at every level. MP573 runtime/fast path byte-identical to MP573DK (gmk_dk_runtime.h
be5177fe), OS 2x host as MP573DK (not doubled). MP573 share: nominal ~6 % (= MP573 thread 6.3 %); program peaks +20 dBu
into MP573 (`level=11.6` or `gain=10 level=1.6`): X 20–26 % over two runs (cloud jitter ~±20 %), MP573 ~8–16 %. The 76.5 % / 130.9 % column is program
peaks ~+28 dBu, past the MP573 +26 dBu clip (Newton in the clip region): stress case, not normal use. No blocker; flag for
the MP573 4b pass if the clip region must be realtime at 96 k.

## Open

- r3: CPU 48 k nominal 22.8 % (r2 17.8 %, same machine interleaved, `evidence/cpu_r2_vs_r3b.txt`); 96 k gain10+level10 130 % (r2 124 %: pre-existing clip-region stress case). Windows build/ABX: `x/r3/WINDOWS_BUILD_ABX.md`.
- LA502: VtrcLa502Constants.h 78/78 values = Sound Skulptor LA502 Sch Rev 2.1 pages 1–3 (`evidence/la502_xcheck.txt`); La502.h topology (Ratio 3 shorts R3/R4, GAIN min = unity U1b, 7×12R → T2 1:2 ‖ R17, P2+R19 on the SC node, meter anchors TL431 2.495 V/P4/R37/R33) matches the schematic. LA502_R1.net not written: it would not change the DSP (behavioural pad + LDR law; OC1 law and T1/T2 DCR stay UNVERIFIED).

- (closed r3) MP573 r2 −0.25 dB offset / 50 Hz null: see r3 row above.
- LA502 canonical netlist: values cross-checked (see r3 note); .net file itself still absent (accepted gap).
- TS500 donor alias is intrinsic: −32.5 dBc at 19.1 kHz with trim +10 @44.1 k (identical to donor fed the same signal).
- Generic editor only (no skin). No DAW / ABX listening yet. Windows build not run here.
