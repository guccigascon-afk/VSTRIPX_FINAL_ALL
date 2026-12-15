# V-STRIP X 0.1.0-r5 (kit 0.16.1; r3 gate table below is historical) | Sổ

Strip = composition of locked donors. No netlist of its own: each block keeps its donor's netlist/ledger. Gate here = donor
byte identity + per-block identity gates + strip gates. Evidence: `evidence/` (source sha of all `source/*` = 20caf8b6 at
the CPU run; recompute before reuse).

## Gate (machine)

| Gate | Command | Result 2026-12-10 |
|---|---|---|
| **r3 regate (2026-12-10, MP573 fast path keeps cores exact)** | rebuilt from r2 src zip on cloud, same commands; MP573 canonical = `x/r3/mp573/` (runtime r3b, mp573_dk.h fac5c508, mp573_trim.h 156f821e) | ctest 3/3, verify_x 16 PASS/0 FAIL (numbers identical to r2), validator 47/47, pluginval s10 SUCCESS: `evidence/*_r3b.txt`. r2 re-run first, same results as recorded (`evidence/*_rerun.txt`) |
| **r2 regate (MP573 re-emit)** | same as rows below, MP573 canonical = `mp573_reemit/` (mp573_dk.h fac5c508, gmk_dk_runtime.h 1572142e, mp573_trim.h 156f821e) | same_files 19/19, verify_x 16 PASS/0 FAIL, ctest 3/3, validator 47/47, pluginval s10 (GUI incl.) SUCCESS: `evidence/*_011.txt`, `verify_x_mp573reemit.txt` |
| Donor byte identity | `python3 tests/same_files.py <TGL 1.3.3> <VDLTS500_0_1_6> <VDLMU524 1.2.1> <MP573DK>` | PASS 19/19 (`evidence/same_files.txt`) |
| Strip gates | `python3 tests/verify_x.py build/render x <ts500_render>` (+ ablated renders, see header) | 18 PASS / 0 FAIL (`evidence/verify_x.txt`) |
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
- kMp573LineUp 1.0631 (+0.532 dB, r5; was 1.0459 in r3), kOptoLineUp 1.0525676 (TGL), kTapeLineUp 1.2363 (+1.844 dB; TS500 at knob 5), muRackGain 1.0.

## Gate corrections (disclosed; criteria changed after a run)

1. trim gate expected shaft ends → knob value. 2. alias "driven" = +10 dB over 0 VU (TGL definition), +20 dB is INFO.
3. stress release 10 → 20 s (TGL donor itself holds 0.32 dB at 10 s). 4. GR meter gate −8 → −18 dBFS (canonical MU524
extrapolated region at +14 dBu). 5. alias vs TS500: first gate fed the donor a sine at DRIVE 0 dB while X default is −0.604
dB; replaced by ablation gates (alias-chain ≤ −60 dBc TGL rule; alias-ts500 identity ≤ 0.1 dB; alias-strip = X ≤ max(−60,
donor fed the strip's own pre-TS500 signal) + 0.5 dB). Residual +2.25 dB at −66.6 dBc (trim +10, 7.1 kHz, 48 k) traced
to LA502/MU524 ultrasonic products (vanishes with dynamics ablated: 0.00 dB). 6. sc-level ≤ 0.1 dB came from the
non-canonical bell; canonical G2 bell is +0.371 dB at 1 kHz → bound = filter response + 0.02 dB. 7. sc-hpf now Stock vs
90 at 150 Hz (theory +4.8 dB detector level).

## CPU (Xeon 2.3 GHz cloud, stereo, % of one core, `evidence/cpu_X.txt`)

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

## r5 status (verified 2026-12-10)

- **Kit 0.16.1 selftest:** `python3 -I gearmodkit/kit/tools/gmk.py selftest` full = **PASS** (0 FAIL, 0 NOT RUN; `gearmodkit/evidence/selftest_0.16.1_2026-12-10.txt`), including `C6` (16 curves <= 10%) and `C4` (`ce` fixture `audit4b.log` updated with numeric Null/Gain lines and MANIFEST updated).
- **2N6488 (`UNVERIFIED`):** 12-point curve `gearmodkit/kit/models/curves/2N6488_vbe_hfe.csv` (`method=vector`) extracted programmatically from vector Bezier paths of onsemi `2N6487/D` Rev.16 PDF (`gearmodkit/evidence/extract_2n6488_vector.py`), replacing the 6 hand-digitized points. Keeping existing `.MODEL 2N6488` avoids making downstream DSP `STALE`: `hFE` median error = `3.96%` (max `10.82%`), `Ic` median error = `20.24%` (max `71.56%`; ill-conditioned because 1 px on Fig.10 ≈ 19 mV ≈ 2× `Ic`). Declared `> max 10%` in `gearmodkit/kit/models/audio_std.lib` and remains **UNVERIFIED** (10% gate threshold unchanged).
- **`same_files.py`:** **PASS 19/19** (`evidence/same_files_r5.txt`). `mp573_gate/dsp/MP573DK/Source` synced to `mp573_gate/dsp/source` and X (`gmk_dk_runtime.h` `b5580878`, `mp573_dk.h` `e94bc347`, `mp573_trim.h` `156f821e`). Older `be5177fe` / `d3c0ffad` / `fac5c508` hashes in the historical r2/r3 rows above are superseded.
- **`kDynPadDb = -16.0` + `cvFtScale = kDynPad` (S5 staging + r5 fix):** Measuring `kDynPadDb = 0.0` vs `-16.0` (`evidence/sound_probe_r5.txt`) showed `0.0` re-introduced severe dynamics overload H3 (`60 Hz -6 dBFS FULL`: THD `-18.5` / H3 `-19.9 dBc` vs `-34.8` / `-43.8 dBc`; dynamics-only `60 Hz comp=0 +26 dBu` H3 `-3.5 dBc` vs `-40.2 dBc`), while naive `-16.0` amplified MU524 CV feedthrough `CM::kKappa * m.vft[0]` by `+16 dB` (`kDynMakeup`), failing `native_check` `(d2)` stereo-link silent-R thump at `-33.57 dBFS` (`0.0`: `-49.55 dBFS`). Adding `MuCell::cvFtScale` (`dynamics_x/DynamicsX.h`, `Voice::prepare` sets `cvFtScale = kDynPad`, leaving `mu524/CompModel.h` byte-identical) keeps CV feedthrough at 1x canonical hardware level while retaining the `-16 dB` audio pad: `stereo-link silent-R thump = -49.55 dBFS` (PASS `< -48 dBFS`), H3 stays `-23.9..-62.7 dB` lower at overload, and `verify_x.py` passes **16/16** (`alias-chain -82.4 dBc`, `alias-strip +0.08 dB`, `evidence/verify_x_r5.txt`).
- **CPU (`evidence/bench_r5.txt`, same 2-core Xeon 2.30 GHz VM, CMake Release `-O3 -DNDEBUG`, stereo % of 1 core):** `r5` final `48k nominal = 40.118%`, `48k MP573-only = 22.140%`, `48k gain=10 level=5 = 66.709%`, `96k nominal = 55.466%`, `96k MP573-only = 23.106%`. Same-VM `r4b` baseline: `39.119%` / `35.300%` / `67.345%` / `54.465%` / `51.264%`. The earlier 47% vs 24.6% delta came from different container hardware, not a code regression (`r5` MP573-only is faster than `r4b`). However, **10%/25% CPU targets remain UNMET**.
- **ASAN + UBSAN (`evidence/asan_ubsan_r5.txt`):** **PASS 2/2** (`native_check`, `sc_check`, rc 0, 0 ASAN/UBSAN/LSAN errors, `alloc=0 free=0`, `dcCallsDelta=0`, `silent-R thump = -49.55 dBFS`). Earlier rc 9 (`1755`/`2355 us >= 1000 us`) was sanitizer instrumentation overhead on `byMp573` wall-clock timing; `native_check.cpp` now guards only the two wall-clock checks (`maxUs < 1000`, `all-5-bypassed < 1%`) under `kSanitizedBuild` (`__SANITIZE_ADDRESS__` / `__SANITIZE_UNDEFINED__`), keeping both strict in Release (`ctest_r5.txt`: **3/3 PASS**, `maxBlock = 291.25 us`, `all-5-bypassed = 0.283%`).
- **`pluginval` strictness 10 incl. GUI (`evidence/pluginval_s10_r5.txt`):** **SUCCESS** under `xvfb-run -a` (Editor, Open editor whilst processing, and Editor Automation tests all ran and passed; replaces `--skip-gui-tests`).
- **r5 scope (documented beyond commit `a7e94ed` subject):** added custom `VsxEditor` (`PluginEditor.{h,cpp}`, replacing generic editor note above), `stateVersion=2` XML persistence (`PluginProcessor.cpp`), realtime reset paths (`resetWetRealtime`, `resetTape`, `tapeIdle`), per-block bypass idle/re-entry resets, TS500 2x bypass delay path (`tape2xDelay`), `GMK_DK_FASTPATH=1`/`GMK_DK_NEWTON_TOL=1e-7`/`GMK_DEV_MASK` in `Mp573Line.h`, and `MuCell::cvFtScale` in `DynamicsX.h` — verified via `ctest` 3/3 (`native_check` + `callback_check`), `verify_x` 16/16, ASAN/UBSAN 2/2, and `pluginval` s10 (GUI incl.).
- **Kit stamp & out-of-scope caveats:** `mp573_dk.h` (`e94bc347`) and `audit4b_r5_*.txt` carry `0.16.0` stamps (`dk emit`/`ear` code unchanged in `0.16.1`), while `gmk check --release --allow-accept` passes under `0.16.1` (`kit 0.16.1 MANIFEST ok`, `evidence/gmk_check_release_r5.txt`). Windows MSVC build/`pluginval` and DAW ABX listening remain outside this Linux container.

## 2026-12-12 · Final Release Audit (H1 / M2 / M3 + Exact Pruned MIC10 CPU Floor)

- **H1 (RT-safe PDC reporting)**: `VsxProcessor` kế thừa `juce::AsyncUpdater`; `parameterChanged()` và `run()` (khi `isNonRealtime()` đổi trạng thái) chỉ cập nhật `desiredLatency` atomic và gọi `triggerAsyncUpdate()`, trì hoãn `setLatencySamples()` về message thread (`handleAsyncUpdate()`), hủy trong destructor (`cancelPendingUpdate()`). `callback_check.cpp` bổ sung test tự động hóa `quality` trong vòng RT `armed = true` (`allocations == 0 && frees == 0`) và gọi `flushPendingLatencyUpdate()` trước khi kiểm `getLatencySamples()`.
- **M2 (Dead code cleanup)**: bỏ `kFixedLink = 1` không dùng trong `source/Params.h:55` và cập nhật chú thích sang `MP573 MIC10 (RLY2=LO, SW4=10)`.
- **M3 (CI hardening)**: thêm `set -euo pipefail`, tách `sound_probe.py` khỏi pipe `| head -n 30`, và thêm bước `cmp` kiểm tra đồng bộ byte-for-byte giữa `gearmodkit`, `mp573_gate`, và `vstripx_src/source/mp573/` trong `.github/workflows/ci.yml`.
- **CPU Floor (`mp573_dk.h` `dc8fd130`, `gmk_dk_runtime.h` `88c3afed`)**: nhờ `dk.prune_signal_dead()` cắt chính xác tầng `A1` bị bypass trong `MIC10` (`M=92->61, ns=35->24, nv=14->8`, `null -170.36 dB`), CPU toàn chuỗi V-STRIP X stereo 48 kHz (Linux Release `-O2`) giảm:
  - HQ `0 dBu`: `25.00% -> 20.96%` (`-16.2%`)
  - HQ `+14 dBu`: `82.29% -> 55.04%` (`-33.1%`)
  - HQ `+20 dBu`: `126.01% -> 80.80%` (`-35.9%`, từ vượt 100% RT xuống chạy mượt real-time)
  - Live `0 dBu`: `18.56% -> 17.36%` | Zero-Latency `0 dBu`: `9.52% -> 8.57%`
- **Verification**: `ctest` Release 2/2 PASS (`native_check`, `sc_check`), ASAN+UBSAN 2/2 PASS (0 leak, 0 UB), `verify_x.py` PASS (`mix-phase 0.0039 dB`, `polarity-null -137.76 dB`), `sound_probe.py` đã chạy nhưng KHÔNG có tiêu chí pass (sửa 2026-12-12; kết quả r6 khác r5 do MIC10, giải thích trong `evidence/hw_refs_20261212.txt` mục I).

## r6 status (2026-12-12, kiểm toán đối kháng; r5 trong `evidence/*_r5.txt` là CŨ: MIC10, hash mới)

Cây: git `438bbb2^` (sau commit `2762cc3`), `mp573_dk.h` `dc8fd130`, `gmk_dk_runtime.h` `88c3afed`. Mỗi file `evidence/*_r6.txt` có dòng đầu = hash danh sách nguồn + dòng `# cmd`.
- `ctest_r6.txt`: 3/3 PASS (`native_check`, `sc_check`, `callback_check`).
- `verify_x_r6.txt`: `RESULT: PASS` (19 dòng PASS; cal −18.002 dBFS @44.1/48/96k).
- `same_files_r6.txt`: `RESULT: PASS`, `mp573_dk.h` `dc8fd130`, `mp573_trim.h` `33a50951`, runtime = bản template (cmp OK).
- `pluginval_s10_r6.txt`: strictness 10, `--validate-in-process`, `SUCCESS`, rc 0 (Linux, xvfb).
- `bench_r6.txt` (4 nhân, VM nhiễu: 20–27% @48 k trong các lần chạy khác): 44.1 k 16.3%, 48 k 19.3%, 96 k 28.0% stereo % 1 nhân.
- **Chưa đạt / chưa đo:** CPU 48 k vẫn trên mục tiêu 10% ghi trong tài liệu (mục tiêu tự đặt; không có chuẩn ngành công khai để so). Aliasing ở trim +10 (−32 dBc @19,1 kHz) và +20 dB trên 0 VU (−6,47 dBc) chưa có cổng. ASAN/UBSAN và `sound_probe` r6 chưa chạy lại trên cây này. Strip chưa có Project gate (`gmk check` báo "no netlist"). Tham chiếu hardware: schematic + manual (LA502 78/78, MP573 partslist/manual), không có capture máy thật; xem `AUDIT_REPORT.md` addendum.

## 2026-12-12 · Hardware references without a real unit (`evidence/hw_refs_20261212.txt`, `evidence/ref/`)
- Opened in full: Sound Skulptor LA502 / MP573 manuals, setup guides, LA502 schematic, forum boards 7 / 14 / 30, Moore et al. AES 2016 (LA-2A). Blocked: groupdiy.com (403), fandom (403), DAFx26 paper 30.
- **Gap found (measured, not decided): LA502 GR is frequency dependent on hardware, flat in the strip.** Builder + designer (topic 285): 10 dB GR at 1 kHz -> 5.5 dB at 10 kHz -> 2.5 dB at 20 kHz, cause C14 (U5b pole 7.2 kHz, schematic). Strip (`tests/gr_freq.py`, LA502 only): 12.4 / 12.5 / 12.5 dB. Cause in source: the opto is driven by the MU524-derived sidechain (`DynamicsX.h`); LA502's own sidechain (U5b, C14, HPF, ATTK, ratio) is not modelled. Not changed: it is an architecture decision of the X fusion, not a bug fix.
- Candidate anchors not yet checked against the model: MP573 output impedance 66 ohm at 1 kHz (topic 536); LA502 setup-guide meter points 15 V -> 10.6 V (-3 dB) / 1.5 V (-20 dB) and TP8 DC 0 / 0.03-0.05 / 0.39-0.59 V (topic 7438); LA502 decay ~200-300 ms (topic 7437).

## 2026-12-12 · Quyết định: giữ thiết kế lai (user)
LA502 GR theo tần số: hardware 10 / 5,5 / 2,5 dB ở 1 / 10 / 20 kHz (cực U5b ~7,2 kHz); strip phẳng ~12,5 dB (đo bằng tests/gr_freq.py). User quyết: GIỮ thiết kế lai (opto do sidechain MU524), KHÔNG thêm cực 7,2 kHz. Đây là sai lệch đã biết so với hardware, không phải lỗi chưa phát hiện; không claim 1:1 ở mục này.

## 2026-12-15 · Đồng bộ TS500 donor (PDC 76 → 77)
- CI đỏ từ 14/12 (`ab8a035`): donor TS500 đổi (tắt kHd1CoreFit, ADAA Mid) mà `source/ts500/` giữ bản cũ. Đã chép lại `RawBlocks.h`, `ModelData.h`; dry 4x 2 → 6 mẫu, dry 2x 14 → 16, Zero-Latency pad 0 (4 mẫu 1x, trước 2).
- Trước/sau (`evidence/ts500_sync_null_20261215.txt`): FR -30 dBFS lệch ≤0,045 dB (20 Hz–20 kHz, 48/96k); null chương trình -53 / -35 / -30 dB rel ở -18 / -6 / 0 dBFS (mức ra +0,01 / +0,14 / +0,24 dB, do tắt core-fit); lệch pha TS500 bật/bypass không đổi; CPU 48k 17,1–17,7 % → 17,0–17,2 %.
- Alias OUTPUT +12 19,1 kHz @48k: -49,2 → -79,5 dBc. Gate `alias-driver` thêm sàn -60 dBc (như `alias-strip`): driver cộng +2,9 dB ở -79,5 dBc, trước đây bị che bởi alias TS500.
- Gates: ctest 3/3, `verify_x_sync_20261215.txt` RESULT PASS, `same_files` PASS.
- Luật: đổi `gearmodkit/VDLTS500_0_1_6/source/` thì đồng bộ strip + chạy `verify_x` trong cùng commit.
- TS500 donor còn X3/X4 FAIL (`gearmodkit/STATE.md`); strip thừa hưởng đến khi donor sửa xong.

## 2026-12-15 · TS500 class-A output (đồng bộ donor)
Tầng ra TS500 đổi theo donor (xem VDLTS500 DECISIONS 15/12). ctest 3/3, verify_x PASS (`evidence/verify_x_classA_20261215.txt`). Âm ở mức nóng đổi: hết kẹp một phía.
