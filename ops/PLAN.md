# GMK Execution Plan — 100% NO-CLAUDE FULL OPERATION (`feat/v1-kit-and-vstripx`)

- **Base HEAD:** `4416e2ef586e8a5e6c25d594844f661415a8d176` (`VERSION 0.16.32`)
- **System of Record:** `ops/ZERO_DROP_MASTER_LEDGER.md` (45-row 126p forensic audit), `ops/PLAN.md`, `ops/LEDGER.md`, Issue `#62` (`<!-- GMK_STATE_V1 -->`).
- **Mode:** **100% NO-CLAUDE AUTONOMOUS** (Claude OFF — zero `[TO:CLAUDE]` tags).
- **Large-File Policy (Zero-Excuse):**
  - `gmk_dk_runtime.h` (`305,938 B`): **NEVER push manually** — `.github/workflows/manifest.yml` (`1309f742`) auto-rebuilds `gmk_dk_runtime.h` + `MANIFEST` on push to `feat/v1-kit-and-vstripx` touching `gearmodkit/kit/**`.
  - `<= 60 KB`: `push_files` or `create_or_update_file`.
  - `60–100 KB` (`tools.tsv` `68,255 B`, `USER_PROMPTS.md` `51,821 B`): single-file `create_or_update_file` + mandatory post-push SHA-256 & line-count verify.
  - `> 100 KB` (`AGENT_ERRORS.md` `105,802 B`, `selftest.py` `141,444 B`): rotate/split (`< 80 KB`), Antigravity local `git push`, or GitHub Web UI / Stagehand `setInputFiles` (25 MiB limit).

## Completed Gates
- **Gate 1 & Gate 2:** DONE (`PR #83`–`#106` merged, incl. `EC2` PR `#106` `42694764`, `EC3` PR `#102` `7d4eed81`, `manifest.yml` PR `#100` `09537057`).
- **Correction (2026-12-29 Forensic Audit):** `S1` (`selftest.py` `K6`/`L11` F4, diff `200ac139`) was **NOT** merged — removed erroneous `DONE` label and re-assigned to **Antigravity (`S1`)**.

## Active Open PRs (In-Flight CI / Audit)
- **PR `#107`** (`docs/b2b-sync-4416e2ef` — Board2b): Ops/Docs sync + `ops/ZERO_DROP_MASTER_LEDGER.md`.
- **PR `#108`** (`feat/harvest-vstripx-stress` @ `879fc2e0` — Factory `S6a`): EC7 stress harness harvest.
- **PR `#109`** (`feat/s7-tools-tsv-and-docs` @ `848d8a1d` — Antigravity `S7`): `tools.tsv` (`PHSI L147=NO`, `:65 -> :26-28`, Batch 1–5) + `USER_PROMPTS.md` + `AGENT_ERRORS.md` (`#182-#186`). *(Verify all 21 Batch 1–4 verdicts `D-04`.)*
- **PR `#110`** (`feat/s8-soundskulptor-cleanup` @ `72d302c9` — Antigravity `S8a`): 17 bare `open()` UTF-8 + `TrueGrit` + 32 TODO.

## Master Closure Queue (`S1`–`S14`, Zero-Drop, Disjoint `locked_paths`)
1. **`S6b` (Factory):** Push local `a8221761` (`EC4` `rd/carbon-vstrix-os` @ `21eb4a2e`, `gearmodkit/rd/vstrix_shared_os/*`) -> open PR. *(Do NOT open duplicate `S8a` PR — PR `#110` exists.)*
2. **`S1` (Antigravity):** Apply verified `selftest.py` `K6`/`L11` diff `200ac139` (`+80/-3`) -> open PR.
3. **`S8b` (Factory, after PR `#110`):** Clear remaining **57 `TODO`** (`MP566 14`, `EQP501 10`, `AB528 9`, +24) + **28 `SKIM`** (`CP4500`) in `QUEUE_staff_numeric_posts.tsv` -> `0 TODO / 0 SKIM`.
4. **`S9a` + `S9b` (Factory):** `tools.tsv` Batch 6 + 6 S5/headless tools (`DawDreamer`, `universal-netlist`, `bpts`, `rtcheck`, `reaper-harness`, `sccache-action`) + `EC6` (`LA-2A + EQP-1A` S0–S2) + `EF86` sign-off.
5. **`S10` (Antigravity):** `rd/carbon-1176-w2-ready` — integrate `01a09d3c` (`EC1+EC5`) + fix `Model::resetStatesToDC()` (`dk_rt/02_model_core.h:201-216`) + re-enable nonlinear `Q8` (`T-Q8-nonlinear`) + `gmk.py check --release` 0 blockers -> replace & close obsolete PR `#71`.
6. **`S11a`/`S11b`/`S11c` (Antigravity):** Fix 3 EC7 runtime defects — `discrete_preamp` `40.41 µs/smp`, `ssl_gbus` `RV2 +18.2 dB`, `jfet_cs` `+5.8 dB` 1s DC recovery.
7. **`S12a` (Factory) & `S12b`/`S12c` (Antigravity):** `6AS6 pin 7` verification (`F-01`), `Hypothesis` non-pytest in `closedloop.py` (`F-04`), `CURVE_TYPES` (`OPAMP`/`MOSFET` + `test_coverage_matrix.py`, `F-05`).
8. **`S13a`/`S13b`/`S13c` (Antigravity, `rd/*`):** `Schur` 32–64 smp (`F-03`), `Chan` hysteresis `dk` (`F-06`), `MOSFET` `dk` nodal (`F-07`).
9. **`S14` (Antigravity + Board2b):** `.github/workflows/ledger-sync.yml` (`A-04`), delete stray `docs/ops-system-of-record` (`A-02`), close PR `#71` after `S10` (`G-01`). Final human merge of protected PR `#2` (`G-02`) after `S1`–`S14` pass.

## 1. Mục tiêu gốc (North Star)
Xây **1 công xưởng white-box analog modeling + kho vũ khí (Arsenal) tái sử dụng cho mọi gear về sau**, không dựng tay từng plugin riêng lẻ:
- **Độ chân thực:** Đúng mạch hardware từ dữ liệu sơ cấp (multi-hop), không bịa số, không đọc đồ thị bằng mắt.
- **CPU:** Thấp nhất và phẳng nhất có thể cho laptop yếu — chấm theo `os-pick` tại ranh giới tai người `NMR <= 0 dB` + báo độ phẳng `worst / 1 kHz`. **Không dùng trần `CPU_WARN = 25%`**; chỉ giữ `CPU_FAIL = 95%` làm cầu chì chống vỡ real-time.
- **Kiểm định:** Thay `1-ear ABX` thủ công bằng dữ liệu sơ cấp + cổng kiểm định tự động headless (`gmk.py` + `hph v0.2.0`, `bpts`, `Tracktion/rtcheck`, `clap-validator`, `pluginval`, `DawDreamer`).

## 2. Luật cấm vĩnh viễn & Lối cụt đã đóng (CẤM đề xuất lại)
- **Tools/thư viện bị cấm vĩnh viễn (`NEXT_AGENT_PROMPT.md:65` + `FORENSIC_AUDIT_2026_12_28.md` §5):** `Spotify pedalboard`, `Eigen`, `lmfit`, `optuna`, `auraloss`, `visqol`, `Browserbase MCP` (`archived 2026-07-20`, thay bằng `Stagehand` CLI), `aliasingMeasurement`, `apify--rag-web-browser`, `pcbparts-mcp` (cho bóng cổ), `SymPy` (`77.2 vs 76.4 ns`), `jafit`, `lcapy`, `PHSI`.
- **Nguồn chỉ được dùng tra cứu ngoài (KHÔNG nhúng kit core):** `KiCad-Spice-Library` (50,093 models, GPLv3 mixed provenance — chỉ tra cứu out-of-process khi kiểm license từng model theo `gmk_reproposal` §2); `wdf_compiler` DAFx26 (JAI beta); `LiveSPICE` (Windows/.NET).
- **Thuật toán/tối ưu đã bác bỏ bằng thực nghiệm:**
  - `Capped-Step Newton`, `math_approx` trong `double` (`fastTanhPade` `-80.4 dB`), `Holters ADAA`/`PolyADAA`/`theta` (`MP573 4x -2.5 -> +2.2 dB`).
  - `gemvAvx2` aligned (`_mm256_load_pd`, UBSan crash khi `cols % 4 != 0`), `HWY_RESTRICT` (`0.00%`), `blockMul` toàn engine (`-6.8%..+2.2%`).
  - `04b_inner_steps.h` trên `1176LN` (chậm `26%–3.9x`), tách port-block trên `1176LN`, `Q7` linearize trên `1176LN` (`ALL +9.3 dB @ 9391 Hz`).
  - `mp573p1 <= 16x` null (`-8/-19 dB`: giới hạn nội tại, đạt `-139/-150 dB` ở `32x`), `loss='soft_l1'` default, `wrdata -i(VC) -i(VB)` trên ngspice-39/42, bỏ `ospick.py:264-270` ép `pot=1` (luật an toàn `H1`), `.gitattributes merge=union`.
- **Mục tiêu bảo vệ tuyệt đối:** Không chạm `main` (`d6085a12`), `PR #2`, `wip/n7-average` (`789ba06`), `PR #69` (cấm raw-merge), `gmk-gears` (`75a4f62`), `.github/workflows/*` (MCP `403 workflow`).
- **Chuẩn kỹ thuật cứng:** `0` binary cấm (kể cả `.wav` fixture), `MAX_ZIP <= 5_000_000`, `NEXT_AGENT_PROMPT.md < 100` dòng, chỉ stdlib `unittest` (`0` `pytest`), tối đa **1 PR đụng `kit/MANIFEST` mở cùng lúc** (trừ khi đã có post-merge Action).

## 3. Tham chiếu đầy đủ T6 (Arsenal & LICENSE) và T8 (Mở băng `gmk-gears` & CPU M-B) — Khôi phục nguyên văn từ `d201dbf9`

| Task ID | Chặng | Tên việc & Phạm vi cụ thể | Owner đề xuất | `locked_paths` (chỉ được chạm) | Tiêu chí Done (`rc=0`) |
|---|---|---|---|---|---|
| **T6** | Chặng 3 | **Arsenal S0/S2/S3/S4/S5 Catch-up (0 tool cấm):** S0–S1: `@ADI Datasheet Intelligence`, `Partuno`, `models_ugr.7z`/`MicroCap-LIBRARY.7z`, `Bordodynov LTspice` (`magmod.txt`), `audio-projects/tube-models`, `WebPlotDigitizer v5.6` (AGPL out-of-process), `plotdigitizer`, `Universal Netlist`, `SKiDL`, `netlistsvg`, `ExtractModel V4`, `circuit-codex`, `TinyFish`/`Apify CALLISTO`/`Bright Data`/`Stagehand`, xử lý `refs/soundskulptor` (`89 TODO + 28 SKIMMED`). S2–S4: `Xyce`, `Qucs-S`, `chowdsp_wdf`, `Faust`, `RTNeural`/`RTNeural-NAM` (residual grey-box), `RTSan`, `Google Highway`, `xsimd`, `Mull`, `ast-grep`, `HART`. S5 headless: `bpts`, `Tracktion/rtcheck`, `clap-validator`, `DawDreamer` (`import dawdreamer` trước `jax`), `ARC-AudioBench`, `sccache-action`, `reaper-harness`. **Kiểm file `LICENSE` gốc** cho 6 repo (`tube-models`, `neural-amp-modeler`, `hyperfine`, `ctrack`, `dsp-props`, `ARC-AudioBench`) trước khi bundle thương mại. | **Builder Chat Arsenal** | `gearmodkit/kit/tools/extra/*`, `gearmodkit/kit/stages/*`, `gearmodkit/kit/tools.tsv`, `gearmodkit/refs/*` | Test `rc=0`, `0` tool cấm, `manifest --check` PASS |
| **T8** | Chặng 4 | **Mở băng `gmk-gears` & CPU M-B:** Chỉ mở khi W2 (`T4`) + W3 (xong) + W4 (`T5`) đều có `[AUDIT-GO]`. Nối lại CPU M-B (`v2` AVX2 4-lane `5.8x–6.4x`, `v3` predictor, 1-D `softplus^x`, AVX FIR) và build plugin làm beat. | Toàn đội (sau `[MILESTONE]`) | `gmk-gears` | Đủ 3 dấu `[AUDIT-GO]` (W2+W3+W4) trước khi mở khóa |
