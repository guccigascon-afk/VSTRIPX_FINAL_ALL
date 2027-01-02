# GMK Execution Plan — 4-Lane Flow-Like-Water OS (`feat/v1-kit-and-vstripx`)

- **Base HEAD:** `070ad65a920c7bd7cc1d523464f2922f161420c3` (`VERSION 0.16.32`, 45 PRs merged; parent PR merge `c55d098d` `#159`)
- **System of Record:** `ops/CONTROL_TOWER.md` (single source of truth for thin-heartbeat crons), `ops/ZERO_DROP_MASTER_LEDGER.md` (45-row 126p forensic audit), `ops/PLAN.md`, `ops/LEDGER.md`, Issue `#62` (`<!-- GMK_STATE_V1 -->`).
- **Mode:** **4-Lane Flow-Like-Water OS (`100% KIT-ONLY`, `QUALITY > TIME PRESSURE`)** — Two-Way Issue `#62` Bus (zero human screenshot relay), Single Verification Budget, `AGENT_ERRORS.md` explicitly excluded from Board/Aide ops scope.
- **Large-File Policy (Zero-Excuse):**
  - `gmk_dk_runtime.h` (`305,938 B`): **NEVER push manually** — `.github/workflows/manifest.yml` (`1309f742`) auto-rebuilds `gmk_dk_runtime.h` + `MANIFEST` on push to `feat/v1-kit-and-vstripx` touching `gearmodkit/kit/**`.
  - `<= 60 KB`: `push_files` or `create_or_update_file`.
  - `60–100 KB` (`tools.tsv` `68,255 B`, `USER_PROMPTS.md` `51,821 B`): single-file `create_or_update_file` + mandatory post-push SHA-256 & line-count verify.
  - `> 100 KB` (`selftest.py` `141,444 B`): rotate/split (`< 80 KB`), local `git push`, or GitHub Web UI / Stagehand `setInputFiles` (25 MiB limit). (`AGENT_ERRORS.md` excluded from Board/Aide ops scope.)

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
- **Merged `#121`–`#165` (DONE — 45 PRs merged total through `070ad65a`):**
  - **Waves `S8b`–`S13` & W10–W14 (`#121`–`#158`, `#160`):** `QUEUE_staff_numeric_posts.tsv` (`0 TODO / 0 SKIM`), `tools.tsv` Batch 6 + S5 tools, `EC6` (`LA-2A + EQP-1A` S0–S2), `6AS6 pin 7` (`S12a`), `CURVE_TYPES` (`S12c`), `Schur`/`Chan`/`MOSFET` (`S13a–c`), `EC7` stress/hygiene hardening, and `W14` contract gates (`#154` `ecaccf97`, `#156` `6f298254`, `#160` `4d81dacc`, `#158` `4b92b14b`).
  - **PR `#162`** (`42286ea7` — `AG-P1`): `tubesOnly()` runtime fix (supersedes closed `#157`).
  - **PR `#163`** (`03c27659` — `AG-P2`): `cache.py` hardening.
  - **PR `#164`** (`8f6248b7` — `W15-T1`): `test_ec6_dossier.py`.
  - **PR `#165`** (`7f03c420` — `W15-T2`): `audio_promoted_rd.lib` promotion.
  - **PR `#159`** (`c55d098d` — `W14-T1-fix`): 14/14 banned-tools enforcement.

## Active Open PRs & 4-Lane Priority Queue (see `ops/CONTROL_TOWER.md`)
- **PR `#166`** (`fix/ag-p3-device-memory-commit` @ `78532f3a` — `AG-P3`): `3/3 CI GREEN`, under Board 3a Tier-3 Fresh-Context Refuting Verifier (`#8203597383`).
- **PR `#71`** (`wip/exam-1176` @ `124a57dd`) — **PARKED / OBSOLETE** (close once `S10` nonlinear `Q8` lands; NEVER touch directly).
- **PR `#2`** (`feat/v1-kit-and-vstripx` -> `main`) — **PROTECTED** integration PR (hold for final human approval).
- **Active Priority Queue (`ops/CONTROL_TOWER.md`):**
  1. **Lane A (Claude — C++ core / `dk_rt/*`):** `AG-P3` (PR `#166` in audit) -> `AG-P5` (`0x1FFFu`) -> `AG-P4` -> `AG-P6/P7` -> close `#71`.
  2. **Lane B (Factory — Python `kit/`):** Wave 16 (`W15-T3` `sources.py`, `W16-T1` `kit/tests/` `open()` cleanup, `W16-T2` `kit/`+`rd/` AST contract gate).
  3. **Lane C (Board 3a + Trợ Lý — Merge Gate, `ops/*` & hygiene):** Single Verification Budget per PR (Board 3a), `ops/CONTROL_TOWER.md` + `sync_ledger.py --check` (`rc=0`) + batched `ops/PLAN.md`/`NEXT_AGENT_PROMPT.md` sync every 4–6 merges (Trợ Lý).
  4. **Lane D (Antigravity Devbox — Heavy Bench & Non-`dk_rt`):** Heavy `ngspice`/stress benchmarks (`[AG-BENCH]`) + non-`dk_rt` `rd/` -> `kit/` promotions (`AG-D1`).

## Master Closure Queue (`S1`–`S14`, Zero-Drop, Disjoint `locked_paths`)
1. **`S6b` (Factory):** **DONE** via PR `#111` (`73d63b62`, `EC4` `vstrix_shared_os`).
2. **`S1` (Antigravity):** **DONE** via PR `#116` (`839500af`, `selftest.py` `K6`/`L11`).
3. **`S8b` (Factory):** **DONE** (`0 TODO / 0 SKIM` in `QUEUE_staff_numeric_posts.tsv`).
4. **`S9a` + `S9b` (Factory):** **DONE** (`tools.tsv` Batch 6 + S5 tools + `EC6` S0–S2 + `test_ec6_dossier.py` `#164`).
5. **`S10` (C++ Core):** Runtime (`EC1+EC5` + `Model::resetStatesToDC()`) **DONE** via PR `#118` (`ed0f568d`). Remaining: `AG-P3..AG-P7` + nonlinear `Q8` (`T-Q8-nonlinear`) -> replace & close obsolete PR `#71`.
6. **`S11a`/`S11b`/`S11c`:** `S11c` (`jfet_cs` DC recovery) **DONE** via PR `#120` (`e61a55ff`). Remaining: `discrete_preamp` `40.41 µs/smp` (`S11a`) and `ssl_gbus` `RV2 +18.2 dB` (`S11b`).
7. **`S12a`/`S12b`/`S12c`:** **DONE** (`Hypothesis` non-pytest `#114`, `6AS6 pin 7`, `CURVE_TYPES`).
8. **`S13a`/`S13b`/`S13c`:** **DONE** (`Schur` 32–64 smp, `Chan` hysteresis `dk`, `MOSFET` `dk` nodal).
9. **`S14` (Ops + Board 3a):** `.github/workflows/ledger-sync.yml` (`A-04`) **DONE** via PR `#113` (`278e4171`); `sync_ledger.py` bot-commit self-drift fixed in this PR. Remaining: close PR `#71` after `S10` (`G-01`), final human merge of protected PR `#2` (`G-02`).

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
