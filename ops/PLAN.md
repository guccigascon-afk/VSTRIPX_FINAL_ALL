# GMK Execution Plan — 100% NO-CLAUDE FULL OPERATION (`feat/v1-kit-and-vstripx`)

- **Base HEAD:** `3fb7097a26928b2e1bd3455813d37d9eebbc411b` (after PR `#155` `319ecedc`, `VERSION 0.16.32`; prior baseline `e61a55ff8385da40b94cf972dc2ad7d109a500eb`)
- **System of Record:** `ops/ZERO_DROP_MASTER_LEDGER.md` (45-row 126p forensic audit), `ops/PLAN.md`, `ops/LEDGER.md`, Issue `#62` (`<!-- GMK_STATE_V1 -->`).
- **Mode:** **EXTREME OPERATIONAL PHASE — 100% KIT-ONLY, 100% NO-CLAUDE AUTONOMOUS** (Claude OFF — zero Claude dispatch tags; DO NOT build unrequested plain VST3 plugins; `gmk-gears` FROZEN; zero new LA-2A/Pultec R&D tasks).
- **Large-File Policy (Zero-Excuse):**
  - `gmk_dk_runtime.h` (`305,938 B`): **NEVER push manually** — `.github/workflows/manifest.yml` (`1309f742`) auto-rebuilds `gmk_dk_runtime.h` + `MANIFEST` on push to `feat/v1-kit-and-vstripx` touching `gearmodkit/kit/**`.
  - `<= 60 KB`: `push_files` or `create_or_update_file`.
  - `60–100 KB` (`tools.tsv` `72,271 B`, `CHANGELOG.md` `95,090 B`, `USER_PROMPTS.md` `51,821 B`): single-file `create_or_update_file` + mandatory post-push SHA-256 & line-count verify.
  - `> 100 KB` (`AGENT_ERRORS.md` `105,802 B`, `selftest.py` `141,444 B`): rotate/split (`< 80 KB`), Antigravity local `git push`, or GitHub Web UI / Stagehand `setInputFiles` (25 MiB limit).

## Completed Gates
- **Gate 1 & Gate 2:** DONE (`PR #83`–`#106` merged, incl. `EC2` PR `#106` `42694764`, `EC3` PR `#102` `7d4eed81`, `manifest.yml` PR `#100` `09537057`).
- **Merged `#107`–`#120` (DONE):**
  - **PR `#108`** (`b61775c9` — `S6a`): EC7 V-STRIP X & DK Runtime stress harness harvest.
  - **PR `#109`** (`6153f43b` — `S7`): `tools.tsv` schema/PHSI/Batch 1–5 + `USER_PROMPTS.md` & `AGENT_ERRORS.md`.
  - **PR `#110`** (`c2a92b60` — `S8a`): 17 bare `open()` UTF-8 in `soundskulptor` scripts + `TrueGrit` + 32 TODOs.
  - **PR `#111`** (`73d63b62` — `S6b`): Harvest `vstrix_shared_os` from `rd/carbon-vstrix-os` (`EC4`).
  - **PR `#107`** (`0c1b223f`): Ops/Docs sync to `v0.16.32` + permanent Zero-Drop Master Ledger (`100% NO-CLAUDE`).
  - **PR `#112`** (`123d18fd` — `H1`): Fail-closed on unknown or empty `--models` in `run_stress.py`.
  - **PR `#113`** (`278e4171` — `S14`, `A-04`): `.github/workflows/ledger-sync.yml` + idempotent `ops/scripts/sync_ledger.py`.
  - **PR `#114`** (`e00ea0e0` — `S12b`): Wire non-pytest `Hypothesis` property tests into closed-loop suite.
  - **PR `#116`** (`839500af` — `S1`, `B-01`): `selftest.py` `K6`/`L11` accept FAIL ngspice `review_job` in aborted tran checks.
  - **PR `#117`** (`565f9241`): Restore verbatim North Star, bans, T6/T8 & F1–F7 from `d201dbf9` (0 deletions).
  - **PR `#118`** (`ed0f568d` — `S10` runtime): `EC1+EC5` AVX2 `luSolve1Col` + `EC7` `resetStatesToDC()` fix.
  - **PR `#120`** (`e61a55ff` — `S11c`, `E-12`): `jfet_cs` lower `C2` `10u->1u` for `<= -40 dB` S4 DC recovery.

- **Merged `#115` & `#121`–`#155` (DONE — 35 PRs post-`#120`, 47 unique merged PRs in `#107`–`#155`; `#119` superseded by `#124`; Wave 12 3/3 COMPLETE):**
  - **Wave 5 / S8b–S14 Closure:** PR `#121` (`aef0703d` `S8b` SoundSkulptor 57 TODO + 28 SKIM -> 0/0), PR `#122` (`3859bbd5` `S9` `ec6_batch6` + S5 tools + `EF86`), PR `#123` (`9140edbc` `S14` `ledger-sync` schema test), PR `#124` (`542f7e16` `S11b` SSL G-Bus pot smoother/slew, supersedes `#119`), PR `#125` (`fa04b2b3` `S12a` `6AS6`/`5725` pin 7 audit), PR `#115` (`3b29bf31` `S12c` `OPAMP` `CURVE_TYPES`), PR `#126` (`c4c5c4e9` `S11a` `discrete_preamp` root-cause), PR `#127` (`e6fef9d0` `S13b` Chan hysteresis), PR `#128` (`58886846` `S13c` MOSFET DK nodal), PR `#129` (`319464fc` `S13a` Schur block solver), PR `#130` (`12948cb5` `W5-PR-A1` `test_p21b_p1_p2_simd.py`), PR `#131` (`39fe5041` 14 soul-fuzz evidence files), PR `#132` (`573674a9` `START_HERE.md`), PR `#133` (`533a3b73` `dk_rt` P3 `chordOnClamp`).
  - **Waves 6–12 R&D + Runtime Ports (`#134`–`#153`):** PR `#134` (`ea3aa48d` `W6-T2` 1176LN 11/11 sources), PR `#135` (`adf9f4ca` `W6-T1` tube 96kHz 15kHz profile), PR `#136` (`24d0b802` `W7-T3` SSL G-Bus S0-S2), PR `#137` (`0b89b9bb` `W7-T1` S13c NaN guards), PR `#138` (`1ee59b33` `W7-T2` S13a guards), PR `#139` (`45402730` `W8-T1` SSL timing), PR `#140` (`f97951e2` `W8-T3` LA-2A/EQP-1A bench), PR `#141` (`229daac7` `W8-T2` 1176LN W2 gaps), PR `#142` (`79cf6bf8` `dk_rt` AVX2 `col20`), PR `#143` (`144711a5` `W8-T4` `discrete_preamp` squeeze), PR `#144` (`4bd61a44` `W9-T1` `12BH7A`/`6AQ5A`), PR `#145` (`1738d930` `W9-T3` S13c overflow guards), PR `#146` (`d9a1484d` `W10-T3` LA-2A chain), PR `#147` (`18a372ec` `W10-T1` S13b Chan guards), PR `#148` (`dc8763df` `W11-T1` LA-2A closed-loop), PR `#149` (`390e3489` `W11-T3` VDLMU524 vari-mu), PR `#150` (`be9474f0` `W11-T2` S13a extreme guards), PR `#151` (`5b4d0fb6` `W12-T1` SSL G-Bus stereo VCA), PR `#153` (`d10cfeb9` `W12-T3` Rude Tube stale-state `reset()`), PR `#152` (`353cca9f` `W12-T2` Chan DC-bias sub-step), PR `#155` (`319ecedc` `W13-T2` MOSFET DK extreme-double guards).

## Active Open PRs (In-Flight CI / Audit)
- **PR `#115`** — **MERGED** (`3b29bf31`, historical note preserved).
- **PR `#119`** — **SUPERSEDED** by merged PR `#124` (`542f7e16`, historical note preserved).
- **PR `#152`** — **MERGED** (`353cca9f`, historical note preserved).
- **PR `#155`** — **MERGED** (`319ecedc`, historical note preserved).
- **PR `#154`** (`rd/w13-mp573-t2-sat-vbbe-sweep` @ `34a2a118`, Factory `W13-T1`) — **OPEN** (`3/3 CI GREEN` + `[AUDIT-GO]`, ready for Board 3a merge).
- **PR `#156`** (`rd/w9-eqp1a-pultec-s1-lcr` @ `49e43097`, Factory `W9-T2` final archive) — **OPEN** (`[AUDIT-GO]`, CI re-triggered, `2/3 GREEN`).
- **PR `#157`** (`feat/w6-t1-usedamp-newton` @ `9ebe1a4a`, Antigravity `AG-P1`) — **BLOCKED (`NO-GO`)**: `selftest` CI red; ungated `useDamp` breaks BJT `discrete_preamp` (`NV=18`, `1,451` failed solves) & `test_avx2_col20.py` — needs `tubeOnly` gate fix.
- **PR `#158`** (`kit/w14-python-dk-core-gaps` @ `d9dd1304`, Factory `W14-T2`), **PR `#159`** (`kit/w14-arsenal-licenses-and-doctor` @ `85e7887e`, Factory `W14-T1`), **PR `#160`** (`kit/w14-models-and-digitize-ear` @ `7a821a55`, Factory `W14-T3`) — **OPEN** (Wave 14 KIT-ONLY, in CI / Aide pre-audit).
- **PR `#71`** (`wip/exam-1176` @ `124a57dd`) — **OBSOLETE** (close once `S10` nonlinear `Q8` PR opens).
- **PR `#2`** (`feat/v1-kit-and-vstripx` -> `main`) — **PROTECTED** integration PR (hold for final human approval after `S1`–`S14`).

## Master Closure Queue (`S1`–`S14`, Zero-Drop, Disjoint `locked_paths`)
1. **`S6b` (Factory):** **DONE** via PR `#111` (`73d63b62`, `EC4` `vstrix_shared_os`).
2. **`S1` (Antigravity):** **DONE** via PR `#116` (`839500af`, `selftest.py` `K6`/`L11`).
3. **`S8b` (Factory, after PR `#110`):** Clear remaining **57 `TODO`** (`MP566 14`, `EQP501 10`, `AB528 9`, +24) + **28 `SKIM`** (`CP4500`) in `QUEUE_staff_numeric_posts.tsv` -> `0 TODO / 0 SKIM`.
4. **`S9a` + `S9b` (Factory):** `tools.tsv` Batch 6 + 6 S5/headless tools (`DawDreamer`, `universal-netlist`, `bpts`, `rtcheck`, `reaper-harness`, `sccache-action`) + `EC6` (`LA-2A + EQP-1A` S0–S2) + `EF86` sign-off.
5. **`S10` (Antigravity):** Runtime (`EC1+EC5` + `Model::resetStatesToDC()`) **DONE** via PR `#118` (`ed0f568d`). Remaining: re-enable nonlinear `Q8` (`T-Q8-nonlinear`) + `gmk.py check --release` 0 blockers -> replace & close obsolete PR `#71`.
6. **`S11a`/`S11b`/`S11c` (Antigravity):** `S11c` (`jfet_cs` DC recovery) **DONE** via PR `#120` (`e61a55ff`). Remaining: `discrete_preamp` `40.41 µs/smp` (`S11a`) and `ssl_gbus` `RV2 +18.2 dB` (`S11b`).
7. **`S12a` (Factory) & `S12b`/`S12c` (Antigravity):** `S12b` (`Hypothesis` non-pytest, `F-04`) **DONE** via PR `#114` (`e00ea0e0`). Remaining: `6AS6 pin 7` verification (`F-01`, `S12a`) and `CURVE_TYPES` (`OPAMP`/`MOSFET` + `test_coverage_matrix.py`, `F-05`, `S12c`).
8. **`S13a`/`S13b`/`S13c` (Antigravity, `rd/*`):** `Schur` 32–64 smp (`F-03`), `Chan` hysteresis `dk` (`F-06`), `MOSFET` `dk` nodal (`F-07`).
9. **`S14` (Antigravity + Board2b):** `.github/workflows/ledger-sync.yml` (`A-04`) **DONE** via PR `#113` (`278e4171`); schema synced in this update. Remaining: delete stray `docs/ops-system-of-record` (`A-02`), close PR `#71` after `S10` (`G-01`). Final human merge of protected PR `#2` (`G-02`) after `S1`–`S14` pass.

## Extreme Operational Phase — 100% KIT-ONLY Active Queue (Pre-2027 Sprint, Synced `3fb7097a`)
- **Zero-Drop Sweep Verified (`2026-12-30`):** `kit/tools/gmk/cache.py:1-268` (`AG-P2` core), all 8/8 Wave 3 Python DK items, all 6/6 Wave 3/5 Models & Tools, and `doctor --arsenal` (`admin.py:131-151`) are **ALREADY PRESENT** on `3fb7097a`.
- **Board 3a 5 Pre-Flight Landmine Gates (mandatory on all Kit/Runtime PRs):** (1) `MAX_ZIP <= 5_000_000 B` budget reported in every `[AUDIT-GO]`/`[AIDE-PREAUDIT]` (alert `>= 4.5 MB`); (2) Windows MSVC vs GCC 12 portability in `dk_rt/*`; (3) `AG-P2` hardening tests (8-worker `ProcessPoolExecutor` race + 1-byte `gmk_dk_runtime.h` invalidation + `GMK_NO_CACHE=1` parity); (4) Python/C++ enum lock (`GMK_DEV_MASK 0x7FFu->0xFFFu`, `dk/setup.py` `RPAR` strictly in `AG-P5`); (5) unified `reset()` contract (`AG-P3` + `Model::resetStatesToDC()` + Chan hooks in `AG-P5`).
- **Track A — Antigravity Devbox (`dk_rt/*`, `gmk_dk_runtime.h`, `MANIFEST`):** `AG-P1` (PR `#157` BLOCKED — fix `tubeOnly` gate first) → `AG-P2` (Landmine #3 hardening tests only; `cache.py` already in kit) → chain `AG-P3` (`reset()` guard `#153`) → `AG-P4` (`W8-T4` `#143`) → `AG-P5` (`S13b` Chan + `#147`/`#152`) → `AG-P6` (`S13c` MOSFET `#128`/`#137`/`#145`) → `AG-P7` (`S13a` Schur `#129`/`#138`/`#150`).
- **Track B — Factory Swarm (`:15`, 100% KIT-ONLY, `0` `dk_rt/*`, `0` LA-2A/Pultec, `0` plain VST3):** `#155` merged; `#154`/`#156` & Wave 14 KIT-ONLY `#158`–`#160` open; **`[DROP:W13-T3]`**; next promote real unassigned `rd/` models/tools into `kit/` (`12BH7A`/`6AQ5A`, `2N3707`, `6BC8`/`ECC189`, `vstrix_shared_os`, `vstripx_stress`, `vdlmu524_2koren`) + close remaining `T6` `tools.tsv` (`NeuralAmpModelerCore` L207, `Apify MCP` L22, remove banned `aliasingMeasurement` probe from `admin.py:134,144`).
- **Track C — Board 3a (`:00`/`:30` Gatekeeper) & Aide (`:45` Zero-Drop Sweep / Pre-Audit / Ops Sync):** Maintain zero-drop parity, pre-audit open PRs, sync `ops/*` + `docs/*`, and close remaining hygiene (`test_sync_ledger.py` drift, `test_ec6_dossier.py:160` bare `unittest.main()`).

## 1. Mục tiêu gốc (North Star)
Xây **1 công xưởng white-box analog modeling + kho vũ khí (Arsenal) tái sử dụng cho mọi gear về sau**, không dựng tay từng plugin riêng lẻ:
- **Độ chân thực:** Đúng mạch hardware từ dữ liệu sơ cấp (multi-hop), không bịa số, không đọc đồ thị bằng mắt.
- **CPU:** Thấp nhất và phẳng nhất có thể cho laptop yếu — chấm theo `os-pick` tại ranh giới tai người `NMR <= 0 dB` + báo độ phẳng `worst / 1 kHz`. **Không dùng trần `CPU_WARN = 25%`**; chỉ giữ `CPU_FAIL = 95%` làm cầu chì chống vỡ real-time.
- **Kiểm định:** Thay `1-ear ABX` thủ công bằng dữ liệu sơ cấp + cổng kiểm định tự động headless (`gmk.py` + `hph v0.2.0`, `bpts`, `Tracktion/rtcheck`, `clap-validator`, `pluginval`, `DawDreamer`).

## 2. Luật cấm vĩnh viễn & Lối cụt đã đóng (CẤM đề xuất lại)
- **Tools/thư viện bị cấm vĩnh viễn (`NEXT_AGENT_PROMPT.md:15-18` + `FORENSIC_AUDIT_2026_12_28.md` §5):** `Spotify pedalboard`, `Eigen`, `lmfit`, `optuna`, `auraloss`, `visqol`, `Browserbase MCP` (`archived 2026-07-20`, thay bằng `Stagehand` CLI), `aliasingMeasurement`, `apify--rag-web-browser`, `pcbparts-mcp` (cho bóng cổ), `SymPy` (`77.2 vs 76.4 ns`), `jafit`, `lcapy`, `PHSI`.
- **Nguồn chỉ được dùng tra cứu ngoài (KHÔNG nhúng kit core):** `KiCad-Spice-Library` (50,093 models, GPLv3 mixed provenance — chỉ tra cứu out-of-process khi kiểm license từng model theo `gmk_reproposal` §2); `wdf_compiler` DAFx26 (JAI beta); `LiveSPICE` (Windows/.NET).
- **Thuật toán/tối ưu đã bác bỏ bằng thực nghiệm:**
  - `Capped-Step Newton`, `math_approx` trong `double` (`fastTanhPade` `-80.4 dB`), `Holters ADAA`/`PolyADAA`/`theta` (`MP573 4x -2.5 -> +2.2 dB`).
  - `gemvAvx2` aligned (`_mm256_load_pd`, UBSan crash khi `cols % 4 != 0`), `HWY_RESTRICT` (`0.00%`), `blockMul` toàn engine (`-6.8%..+2.2%`).
  - `04b_inner_steps.h` trên `1176LN` (chậm `26%–3.9x`), tách port-block trên `1176LN`, `Q7` linearize trên `1176LN` (`ALL +9.3 dB @ 9391 Hz`).
  - `mp573p1 <= 16x` null (`-8/-19 dB`: giới hạn nội tại, đạt `-139/-150 dB` ở `32x`), `loss='soft_l1'` default, `wrdata -i(VC) -i(VB)` trên ngspice-39/42, bỏ `ospick.py:264-270` ép `pot=1` (luật an toàn `H1`), `.gitattributes merge=union`.
- **Mục tiêu bảo vệ tuyệt đối:** Không chạm `main` (`d6085a12`), `PR #2`, `wip/n7-average` (`789ba06`), `PR #69` (cấm raw-merge), `gmk-gears` (`75a4f62`), `.github/workflows/*` (MCP `403 workflow`).
- **Chuẩn kỹ thuật cứng:** `0` binary cấm (kể cả `.wav` fixture), `MAX_ZIP <= 5_000_000`, `NEXT_AGENT_PROMPT.md < 100` dòng, chỉ stdlib `unittest` (`0` `pytest`).

## 3. Tham chiếu đầy đủ T6 (Arsenal & LICENSE) và T8 (Mở băng `gmk-gears` & CPU M-B)

| Task ID | Chặng | Tên việc & Phạm vi cụ thể | Owner đề xuất | `locked_paths` (chỉ được chạm) | Tiêu chí Done (`rc=0`) |
|---|---|---|---|---|---|
| **T6** | Chặng 3 | **Arsenal S0/S2/S3/S4/S5 Catch-up (0 tool cấm):** S0–S1: `@ADI Datasheet Intelligence`, `Partuno`, `models_ugr.7z`/`MicroCap-LIBRARY.7z`, `Bordodynov LTspice` (`magmod.txt`), `audio-projects/tube-models`, `WebPlotDigitizer v5.6` (AGPL out-of-process), `plotdigitizer`, `Universal Netlist`, `SKiDL`, `netlistsvg`, `ExtractModel V4`, `circuit-codex`, `TinyFish`/`Apify CALLISTO`/`Bright Data`/`Stagehand`, xử lý `refs/soundskulptor` (`89 TODO + 28 SKIMMED`). S2–S4: `Xyce`, `Qucs-S`, `chowdsp_wdf`, `Faust`, `RTNeural`/`RTNeural-NAM` (residual grey-box), `RTSan`, `Google Highway`, `xsimd`, `Mull`, `ast-grep`, `HART`. S5 headless: `bpts`, `Tracktion/rtcheck`, `clap-validator`, `DawDreamer` (`import dawdreamer` trước `jax`), `ARC-AudioBench`, `sccache-action`, `reaper-harness`. **Kiểm file `LICENSE` gốc** cho 6 repo (`tube-models`, `neural-amp-modeler`, `hyperfine`, `ctrack`, `dsp-props`, `ARC-AudioBench`) trước khi bundle thương mại. | **Builder Chat Arsenal** | `gearmodkit/kit/tools/extra/*`, `gearmodkit/kit/stages/*`, `gearmodkit/kit/tools.tsv`, `gearmodkit/refs/*` | Test `rc=0`, `0` tool cấm, `manifest --check` PASS |
| **T8** | Chặng 4 | **Mở băng `gmk-gears` & CPU M-B:** Chỉ mở khi W2 (`T4`) + W3 (xong) + W4 (`T5`) đều có `[AUDIT-GO]`. Nối lại CPU M-B (`v2` AVX2 4-lane `5.8x–6.4x`, `v3` predictor, 1-D `softplus^x`, AVX FIR) và build plugin làm beat. | Toàn đội (sau `[MILESTONE]`) | `gmk-gears` | Đủ 3 dấu `[AUDIT-GO]` (W2+W3+W4) trước khi mở khóa |
