# KIỂM TOÁN PHÁP Y TOÀN DIỆN — GEAR MOD KIT (28/12/2026)

**Snapshot thời gian:** `2026-12-28T00:55:24Z` (`2026-12-28 13:55 NZDT`)

**Repo mục tiêu:** `guccigascon-afk/VSTRIPX_FINAL_ALL` (nhánh `feat/v1-kit-and-vstripx` @ `16e828946cb3495c16c5d629dd1753c8e31019ff`, `VERSION: 0.16.31`, 598 git tree entries) & `guccigascon-afk/gmk-gears` (`main` @ `75a4f62`, **ĐÓNG BĂNG** đến khi W2+W3+W4 đều `[AUDIT-GO]`).

**Phạm vi:** 8 nhánh kiểm toán song song (310 công cụ `tools.tsv`, 26+5 công cụ test sống, Proposals V1–V5.1, lịch sử Dec 22–28, toàn bộ 5 repo / 16 nhánh / 81 PR tháng 12, cây file `gearmodkit/`, Issue `#62` 38 comments, 10 PR mở + 32/32 file PR `#69`, 4 user skills + workspace, và kho vũ khí White-Box nguồn mở ngoài).

**Luật bằng chứng:** Mọi khẳng định đều gắn SHA, check-run ID, tên file:dòng, hoặc log chạy thật nguyên văn. Không lược bỏ bất kỳ công cụ/ý tưởng/bản vá đã kiểm chứng nào.

## 1. MÂU THUẪN NGHIÊM TRỌNG & LỖI CẦN VÁ NGAY (PHÁT HIỆN MỚI)

1. **Xung đột lệnh CẤM VĨNH VIỄN (`NEXT_AGENT_PROMPT.md:65` vs `tools.tsv` vs lịch tự hành cũ):**

   * `gearmodkit/docs/NEXT_AGENT_PROMPT.md:65` (`"Loại trừ vĩnh viễn (CẤM đề xuất lại)"`) cấm vĩnh viễn: `Spotify pedalboard`, `Eigen`, `lmfit`, `optuna`, `auraloss`, `visqol` (khớp `gmk_reproposal_for_dev_2026_12_27.md` Mục 2).

   * **Mâu thuẫn trong repo:** `gearmodkit/kit/tools.tsv` vẫn để `OPTION` ở 4 dòng: `lmfit` (`L114`), `optuna` (`L115`), `Eigen` (`L188`), `pedalboard` (`L255`) — chỉ `auraloss` (`L311`) và `ViSQOL` (`L313`) mới là `NO`.

   * **Mâu thuẫn trong lịch Control Tower cũ:** Hạng mục 3b từng nhắc `pedalboard` → **phải rút ngay** (giữ `hph v0.2.0`, `bpts`, `rtcheck`, `DawDreamer`, `clap-validator`, `pluginval`).

   * **Xung đột M3b vs `gmk_reproposal`:** `KiCad-Spice-Library` (50,093 models, GPLv3 mixed provenance) từng nằm trong backlog M3b (`c_1c9b9670fda4f5e3`) nhưng bị loại khỏi kit core ở `gmk_reproposal_for_dev_2026_12_27.md` §2 (chỉ dùng out-of-process làm nguồn tra cứu ngoài nếu kiểm license từng model).

2. **`tools.tsv` trên GitHub (`16e82894`) bị lệch lý do của 9 công cụ Batch 1 đã test sống:**

   * 9 công cụ (`ddgs` L29, `waybackpy` L50, `mutmut` L37, `scikit-rf` L150, `chowdsp_wdf` L198, `ctrack` L262, `dsp-props` L263, `hyperfine` L264, `picobench` L273) đã nâng `state=USE` trên GitHub, **nhưng cột lý do vẫn ghi `"chưa đo"` / `"thử từ máy đám mây hỏng"`** thay vì dán log chạy thật `rc=0` của Wave 2 (`2026-12-26`).

3. **`gearmodkit/kit/TOOLS.md:132-133` mâu thuẫn `tools.tsv`:**

   * `TOOLS.md:133` vẫn liệt kê `aliasingMeasurement` trong mục `External Arsenal` dù `tools.tsv:257` đã đóng là **`NO`**.

   * `TOOLS.md:132` vẫn liệt kê `VTSpicer` như công cụ chính dù `tools.tsv:63` đã hạ xuống **`OPTION`**.

4. **2 lỗi HIGH trong skill `user:gmk-autopilot` v2.1 & drift trên `user:gear-mod-kit`:**

   * **Bug #1 (`assets/claude/settings.json:9`):** `"python3 \"${ADVERSARIAL_AUDITOR_DIR:-$CLAUDE_PROJECT_DIR/.claude/hooks}/hooks/pre_tool_use_guard.py\""` → khi `ADVERSARIAL_AUDITOR_DIR` chưa đặt, đường dẫn bị lặp **`hooks/hooks/`**.

   * **Bug #2 (`scripts/gmk_stage_runner.py:173` & `s5-gate.toml.txt`):** gọi `audit_runner.py --target <project>`, trong khi `adversarial-auditor` v5.2 `SKILL.md` quy định `audit_runner.py --root <sandbox> --ledger <ngoài-sandbox>`.

   * **Drift skill `user:gear-mod-kit` (`0.16.31` v5.3) so với GitHub `16e82894`:** `AGENTS.md` (-1,325 B), `TOOLS.md` (-1,430 B), `tools.tsv` (-709 B; `USE=17` thay vì `23`, cả 9 tool Batch 1 vẫn ghi `UNTRIED`), thiếu `tools/bundle_runtime.py` (3,438 B), vẫn còn `tools/gmk_hooks.py` (đã xóa khỏi repo).

   * **Version drift:** `gmk-autopilot` ghi `adversarial-auditor v5.1` và `Mull v0.40.0+`, trong khi `adversarial-auditor` là `v5.2` và ghi `Mull v0.39.2`.

5. **Tài liệu repo bị cũ (`USER_PROMPTS.md`, `NEXT_AGENT_PROMPT.md`, `VERSION`):**

   * `USER_PROMPTS.md` (283 L) dừng ở `25/12 22:07 NZ` (thiếu 26–28/12).

   * `NEXT_AGENT_PROMPT.md` (65 L) dòng 2 vẫn ghi `PR #68` (chưa cập nhật `#70, #72, #73, #74, #75, #77`).

   * `VERSION` vẫn `0.16.31` dù đã merge `#60–#77`.

## 2. TRẠNG THÁI LIVE GITHUB (`guccigascon-afk`, 5 Repos, 16 Branches, 81 PRs)

### 2.1. 5 Kho lưu trữ dưới `user:guccigascon-afk`

| Repo | Chế độ | Ngôn ngữ | Default Branch | Open Issues/PRs | Vai trò | 
| ----- | ----- | ----- | ----- | ----- | ----- | 
| `VSTRIPX_FINAL_ALL` | public | Python | `main` (`d6085a12`, đóng băng 11/12) | 11 (10 PR + Issue `#62`) | GMK Core (`feat/v1-kit-and-vstripx` @ `16e82894`, +561 commits vs `main`) | 
| `gmk-gears` | public | C++ | `main` (`75a4f62`) | 1 | Dự án gear thật — **ĐÓNG BĂNG** tới khi W2+W3+W4 `[AUDIT-GO]` | 
| `Colour-Strip-4---V-Doan-Customized` | private | Python | `main` | 1 | Dự án liên quan | 
| `batroc-e-diggin` | public | Python | `main` | 0 | Skill e-digging v14.1 | 
| `TrueGrit` | private | Python | `main` | 0 | Dự án riêng | 

### 2.2. Thống kê 81 PR tháng 12/2026 (`#1–#82` trừ Issue `#62`)

* **64 MERGED** (`#1` vào `main`; 63 vào `feat/v1-kit-and-vstripx`, mới nhất: `#70`, `#72`, `#73`, `#74`, `#75`, `#77`).

* **7 CLOSED UNMERGED:** `#7`, `#9`, `#45`, `#48`, `#49`, `#50`, `#68` (thay bằng `#72` + `#73`).

* **10 OPEN PRs (Raw `check_runs` snapshot `2026-12-28T00:55:24Z`):**

| PR | Branch @ Head SHA | `mergeable_state` | Raw CI Check Runs | Hành động chính xác | 
| ----- | ----- | ----- | ----- | ----- | 
| **#81** | `fix/vdl-default-program-name-rebased` @ `51c08620` | `clean` | Run `52193254955`: **3/3 GREEN** (`hph`, `Windows`, `selftest`) | **MERGE NGAY** (thay thế `#80`) | 
| **#82** *(MỚI)* | `fix/bridge-mode-after-knob` @ `2ba6fb13` | `clean` | Run `52195868877`: **3/3 GREEN** (`selftest`, `hph`, `Windows`) | **MERGE NGAY** (3 files `+6/-2`: `restGainDirty_ = true` trong `enterConfig`, vá lệch GR meter `11.7 dB` sau `#75`) | 
| **#76** | `fix/gate-evidence-origin` @ `5de35966` | `unstable` | Run `52195862231`: 2/3 GREEN, Linux `selftest` `in_progress` (`161406049030`) | Chờ CI xanh rồi merge (đóng `#131/#136/#70`) | 
| **#79** | `feat/scan-curve-fit` @ `17a2dd19` | `unstable` | Run `52195861961`: 2/3 GREEN, Linux `selftest` `in_progress` (`161406048578`) | Chờ CI + review diff `.github/workflows/ci.yml` (`tesseract-ocr` + `pillow`); `scan_curve.py` 136/160 đúng / 24 từ chối / 0 sai, ECC189 `137%->7.9%`, Z5V1 `78%->14%` | 
| **#80** | `fix/vdl-default-program-name` @ `137eea27` | `dirty` | Run `52185705998`: 3/3 GREEN | **ĐÓNG** (đã bị `#81` thay thế) | 
| **#71** | `wip/exam-1176` @ `53413bd5` (W2) | `dirty` | Run `52180282192`: **3/3 GREEN** | Rebase + kiểm toán độc lập `--approvals` (`ALL` top `0.7 dB` NMR `+2.0 dB @ 9391 Hz`), sửa typo `R20` `-17.9 -> -17.8 dB`, chạy `gmk.py freeze` | 
| **#78** | `feat/p21b-cpu-flat` @ `2bc9c6ef` | `dirty` | Run `52182758373`: 2/3 GREEN, Linux `selftest` **FAIL** (`161363961897`) | **PARKED** (thiếu `gmk_dk_runtime.h` `294,722 B` vượt trần MCP `push_files`). **Giải pháp Web-Only:** tách Gate CPU Addendum (6 file nhỏ, bỏ `CPU_WARN=25%`, thêm `cpu_report()`) thành PR riêng merge trước | 
| **#69** | `rd/deep-solver-soul-fuzz` @ `58bd3d66` | `dirty` | Run `52132071617`: **3/3 GREEN** | **CẤM RAW-MERGE.** Cherry-pick 3 viên ngọc chưa merge (Mục 3) | 
| **#67** | `wip/exam-ssl-gbus` @ `4a198da8` (W4) | `clean` | Run `52114456772`: 3/3 GREEN | **`[AUDIT-REJECT]`** (4 lỗi chặn ở `#62`). Dựng lại bằng `SSL_GBUS_R3.net` (`9f6930cb...`) + `SSL_GBUS_R3_AUTO.net` (`cb73447a...`) đã `APPROVE WITH CAVEATS` ở `#issuecomment-8131596723` | 
| **#2** | `feat/v1-kit-and-vstripx` → `main` | `clean` | Run `52193324689`: 3/3 GREEN | **FORBIDDEN — KHÔNG ĐỘNG TỚI** | 

## 3. CÁC VIÊN NGỌC & BẢN VÁ ĐÃ CHỨNG MINH NHƯNG CHƯA MERGE (ZERO-DROP LEDGER)

1. **3 viên ngọc chỉ có trong PR `#69` (`32/32` files, CI 3/3 GREEN — đã trích xuất xong `#74` double-double LU & `#75/#82` `enterConfig`):**

   * **Ngọc 2A — Directed SCC Port Blocks (`03b_port_blocks.h`) + VCA `case 7:` Curvature Fix (`02_model_core.h`):** SSL G-Bus (11 ports) tăng tốc **`1.35x`** (`96 kHz/1 kHz/1 V`: `1638 -> 1217 ns/spl`), **`2.03x`** (`96 kHz/15 kHz/3 V`: `3687 -> 1813 ns/spl`), **`1.84x`** (`192 kHz/15 kHz/3 V`: `3070 -> 1673 ns/spl`); null **`-157.2..-166.0 dB`**, DC max `4.3e-11 V`, ngspice gain diff `0.0003 dB`. Kèm fix `case 7:` VCA curvature vá lỗi `0.25%` sau reset. (1176LN tự động giữ dense.)

   * **Ngọc 2B — Soul-Gap Scripts (`h3_two_terms.py`, `core_bounds.py`, `report.txt`):** Định lượng chuẩn cho 1176LN `T1_K = 0.99981982` (Sowter `1.117 mH`, hiện `0.99993794` = `0.385 mH`), `T1_LM >= 3.16–3.24 H`, MU524 H3 (`100 Hz R0 med err 0.9 dB`, `R1 0.4 dB`), và đầu mối DAFx26 paper 30 SSL G384 (`doi.org/10.60593/ur.d.31892026`).

   * **Ngọc 2D — V-STRIP X Shared OS (`vstripx/resample_chain.py`):** Thiết kế 1 cặp linear-phase FIR dùng chung (loại `HIIR 12` ripple `69–76 dB`), domain `4x @ 44.1/48k`, `2x @ 88.2/96k`, `1x @ 176.4/192k`, 1176LN inner 14-tap B pair, `0 dBFS = +22 dBu = 13.79 V pk`.

2. **Bản vá `pr68b_audit4b_ci_minimal.patch.txt`** (`sha256: 7d7a8d236bac...`): Phần `ci.yml:218` (`--levels "0"`) đã vào qua PR `#73`, nhưng phần Python fail-closed **`all_bo_qua`** trong `audit.py:633-638` + gỡ skip `test_kit_hardening_task2.py:23` **CHƯA vào repo** (có thể mở PR sạch ngay mà không chạm `ci.yml`!).

3. **Netlist `SSL_GBUS_R3.net` & `SSL_GBUS_R3_AUTO.net`** (`ngspice-39` `APPROVE WITH CAVEATS` tại Issue `#62` `#issuecomment-8131596723`): Slopes `0.48 / 0.75 / 0.90`, fixed release `84.0 / 284.4 / 538.1 / 1026.5 ms`, Auto Dual-RC `tau_slow = 4.88 s` (lý thuyết `5.10 s`). Caveat: đo `0.1 ms` attack với cửa sổ `>= 80–100 ms`.

4. **Drift `FILES_SHA256.json` có sẵn trên base `d6d80e27`:** 4/28 file trong `VDL_COMP_DSP_Base_1_0_4` (`CHECK_RESULTS.json`, `CompModel.h`, `Transport.h`, `core_check.cpp`) và 6/25 file trong `VDL_SAT_DSP_Base_1_0_0` (`DspCore.h`, `RawBlocks.h`, `RESULTS.json`, `callback_rt.cpp`, `rt_probe.cpp`, `compiler.py`).

5. **Nợ kỹ thuật kit & kiểm thử chưa đóng từ giữa tuần (Lane 2 & Lane 5):**

   * Bug `sources fetch patent` (`US3522547A` siêu âm tự ghi `FOUND` `rc=0`).

   * Residual Medium (`FINDINGS_kiem.md`): `check --release` chỉ grep chuỗi text `MODEL GAP`, chưa kiểm tra số.

   * `AGENT_ERRORS.md` các ID chưa có gate máy cứng: `#107`, `#121` (`--load`), `#131` (đang đóng ở PR `#76`), `#172`, `#173–#181`.

   * `2N5457` Fig. 2 stroke width (`407–625%` max err) & `T2` ratio `1:2.45` vs `1:1.732`.

   * Track 1–3 (`c_9097fbee0efb51e6`): `EF86_curves.csv` 6 dòng trùng (`Vg2=140, Vg1=-3.5, Va=15..65`), chân 7 `6AS6`, Schur 32–64 mẫu; `ResourceWarning: unclosed file` ở `spice.py/dk_engine.py/audit.py/fit_curve.py`; `refs/soundskulptor/QUEUE_staff_numeric_posts.tsv` còn `89 TODO + 28 SKIMMED`.

## 4. KHO VŨ KHÍ WHITE-BOX "ZERO AI HAND-CODING" (310 `tools.tsv` + 31 TEST SỐNG + ARSENAL NGOÀI)

### 4.1. Sổ cái `gearmodkit/kit/tools.tsv` (`16e82894`, 310 dòng)

* **Tổng:** `USE = 23`, `OPTION = 41`, `UNTRIED = 137`, `NO = 109`.

* **26 dòng cập nhật test sống (Wave 1: 16 + Wave 2: 10) + 5 MCP/Host test sống = 31 công cụ:**

  * **Wave 2 Linux sandbox `rc=0` — `USE` (6):**

    * `ddgs` (`v9.16.1 rc=0; zero-API-key NE5532 TI product page + PDF directly`)

    * `mutmut` (`v3.10.0 rc=0; 14.46 mut/s, 6/8 killed, 2 survived`)

    * `waybackpy` (`v3.0.6 rc=0; WaybackMachineCDXServerAPI.newest() recovers dead URLs`)

    * `chowdsp_wdf` (`header-only C++17 rc=0; RC step tau=1ms = 0.6283 (~0.6321)`)

    * `ctrack` (`single-header C++17 profiler rc=0; zero deps, 98.01% tracked`)

    * `hyperfine` (`v1.15.0 apt rc=0; statistical CLI A/B + --export-json`)

  * **Wave 1 — `USE` (3):** `scikit-rf`, `dsp-props`, `picobench`.

  * **Wave 1+2 — `OPTION` (16):** `Firecrawl MCP`, `VTSpicer`, `SIMDe`, `curl_cffi`, `Hypothesis`, `iv-curve-fitting`, `schemdraw`, `spicelib`, `ReSinc`, `Signalsmith linear`, `Catch2`, `ubench.h`, `Scrapling v0.5.4`, `netlistsvg v1.0.2`, `oversimple` (`--recurse-submodules`), `llvm-mca v14.0.6` (`znver3 IPC 3.96`).

  * **Live MCP & Host (5):**

    * `@ADI Datasheet Intelligence` (`15,685 parts`: `LT1028/1128` 38 CSV, `OP27` 26 CSV, `OP275` 25 CSV, `LT1206` 25 CSV, `AD797` 24 CSV, `SSM2019` 21 CSV, `MAT12` 14 CSV).

    * `TinyFish` (`$0.001/URL`, phá sạch `ayumi.cava.jp`, `duncanamps`, `PolyADAA`, `jaes_ferromag`, `InstaShadow`; 465 trên Carnhill PDF).

    * `Apify CALLISTO` (`apify--web-fetch`, phá HTTP 465 → `HTTP 200`, `5,413,826 B`, trích 26 trang Carnhill PDF).

    * `Bright Data MCP` (`scrape_batch` HTML tốt; timeout 45s trên PDF).

    * `HART` (MIT, bắt `3/3` lỗi cài sẵn trên Rude Tube).

  * **Đã đóng `NO`:** `aliasingMeasurement`, `Browserbase MCP` (`mcp-server-browserbase` **ARCHIVED `2026-07-20`**).

### 4.2. Kho vũ khí White-Box nguồn mở đã kiểm chứng URL thực tế (2025–2026)

* **S0–S1 (Dữ liệu & Số hóa):**

  * `ngspice Model Collections` (`https://ngspice.sourceforge.io/modelparams.html`: `models_ugr.7z`, `MicroCap-LIBRARY.7z`, `set ngbehavior=ltpsa`)

  * `Bordodynov LTspice` (`http://bordodynov.ltwiki.org/`, mạnh về `magmod.txt` core/transformer)

  * `audio-projects/tube-models` (`https://github.com/audio-projects/tube-models`, Koren + Derk Reefman, đọc `.utd`, xuất `.SUBCKT` + Hessian)

  * `WebPlotDigitizer v5.6` (`https://github.com/automeris-io/WebPlotDigitizer`, AGPL-3.0 out-of-process)

  * `plotdigitizer` (`https://pypi.org/project/plotdigitizer/`, LGPL-3.0, CLI headless 1 đường đen trắng)

  * `Universal Netlist` (`https://github.com/IntelligentElectron/universal-netlist`, Apache-2.0, MCP + CLI đọc Altium/OrCAD/KiCad 4–10)

  * `SKiDL` (`https://github.com/devbisme/skidl`, MIT, circuit-as-code Python)

  * `KiCad-Spice-Library` (`https://github.com/kicad-spice-library/KiCad-Spice-Library`, 50,093 models — **CHỈ dùng tra cứu ngoài**, không nhúng vào kit core theo `gmk_reproposal` §2)

* **S2 (Oracle Mô phỏng):** `ngspice` (`https://github.com/ngspice/ngspice`, BSD-3), `Xyce` (`https://github.com/Xyce/Xyce`, GPL-3.0), `scikit-rf` (`https://github.com/scikit-rf/scikit-rf`, BSD-3), `Qucs-S` (`https://github.com/ra3xdh/qucs_s`, GPL-2.0; bản WASM `telmomm/qucs-s-web`).

* **S3 (Circuit-to-C++ chống viết tay):** `chowdsp_wdf` (`https://github.com/Chowdhury-DSP/chowdsp_wdf`, BSD-3), `Faust` (`https://github.com/grame-cncm/faust` + `faust-actions` MIT), `RTNeural` (`https://github.com/jatinchowdhury18/RTNeural`, BSD-3, chỉ dùng cho phần dư grey-box), `RTNeural-NAM` (`https://github.com/jatinchowdhury18/RTNeural-NAM`, BSD-3). *(Ghi chú: `wdf_compiler` DAFx26 cần compiler JAI beta nên giữ ngoài kit; `LiveSPICE` gắn Windows/.NET.)*

* **S4 (CPU / SIMD / RT-Safety / Mutation):** `RTSan` (`https://github.com/realtime-sanitizer/rtsan`, Apache-2.0, Clang 20+ `-fsanitize=realtime`), `Tracktion/rtcheck` (`https://github.com/Tracktion/rtcheck`, GPL-3.0), `Google Highway` (`https://github.com/google/highway`), `xsimd` (`https://github.com/xtensor-stack/xsimd`), `picobench` (`https://github.com/iboB/picobench`, MIT), `hyperfine` (`https://github.com/sharkdp/hyperfine`), `ctrack` (`https://github.com/Compaile/ctrack`), `Mull` (`https://github.com/mull-project/mull`, Apache-2.0), `mutmut` (`https://github.com/boxed/mutmut`, BSD-3), `ast-grep` (`https://github.com/ast-grep/ast-grep`, MIT), `dsp-props` (`https://github.com/clement-basdevant/dsp-props`), `librosa` (`https://github.com/librosa/librosa`, ISC).

* **S5 (Headless DAW / Plugin Torture — tuân thủ lệnh cấm `pedalboard`):** `hph v0.2.0` (MIT), `Tracktion pluginval` (`https://github.com/Tracktion/pluginval`, GPL-3.0, v1.0.4 & v2.0.0-beta `--json-results`), `clap-validator` (`https://github.com/free-audio/clap-validator`, MIT), `Bellweather Audio Attest / bpts` (`https://github.com/keithhetrick/bellweather-audio-attest`, Apache-2.0, v1.0.0 DSSE/RSA-SHA256 WAV regression), `DawDreamer` (`https://github.com/DBraun/DawDreamer`, GPL-3.0 — nhớ `import dawdreamer` trước `jax`), `ARC-AudioBench` (`https://github.com/GareBear99/ARC-AudioBench`).

* **Hạ tầng 100% Web-Only:** `github/github-mcp-server` (MIT), `upstash/context7` (MIT), `firecrawl/firecrawl`, `deedy5/ddgs` (MIT), `akamhy/waybackpy` (MIT), `browserbase/stagehand` (MIT, CLI `browse` thay thế `mcp-server-browserbase` đã archive), `chdsbd/kodiak` (AGPL-3.0 Eco Merge).

## 5. LỐI CỤT ĐÃ ĐÓNG BẰNG THỰC NGHIỆM (CẤM ĐỀ XUẤT LẠI)

* **Thư viện/Tool bị cấm vĩnh viễn:** `Spotify pedalboard`, `Eigen`, `lmfit`, `optuna`, `auraloss`, `visqol`, `Browserbase MCP` (`archived 2026-07-20`), `aliasingMeasurement`, `apify--rag-web-browser`, `pcbparts-mcp` (cho bóng cổ), `SymPy` (`77.2 vs 76.4 ns`), `jafit`, `lcapy`, `PHSI`.

* **Thuật toán/Tối ưu đã bác bỏ:** `Capped-Step Newton`, `math_approx` trong `double` (`fastTanhPade` `-80.4 dB`), `Holters ADAA`/`PolyADAA`/`theta` (`MP573 4x -2.5 -> +2.2 dB`), `gemvAvx2` aligned (`_mm256_load_pd` UBSan crash), `HWY_RESTRICT` (`0.00%`), `blockMul`, `04b_inner_steps.h` trên `1176LN` (chậm `26%–3.9x`), tách port-block trên `1176LN`, `Q7` linearize trên `1176LN` (`ALL +9.3 dB @ 9391 Hz`), `loss='soft_l1'` default, `wrdata -i(VC) -i(VB)` trên ngspice-39/42, `mp573p1 <=16x`, `.gitattributes merge=union`.

## 6. UNVERIFIED / GAPS (CÔNG KHAI TRUNG THỰC)

1. **Transcript chat thô (Lanes 1–3):** Subagents không có tool `conversations:read`, nên Lanes 1–3 kiểm toán 100% từ primary artifacts/patches/worktrees/logs trên đĩa + live GitHub MCP (chưa đọc lời thoại chat thô của các hội thoại cũ). Thư mục `c_86888f04927f80ea` không tồn tại trên đĩa.

2. **Blobstore `user:adversarial-auditor`:** `get_skill_resources` trả `permission denied`, nên chưa đọc trực tiếp mã nguồn `audit_runner.py` để xác nhận cờ `--target` vs `--root` (mới đối chiếu `gmk_stage_runner.py:173` với `adversarial-auditor/SKILL.md`).

3. **CI đang chạy tại thời điểm snapshot (`00:55:24Z`):** `Gear Mod Kit selftest (Linux)` trên PR `#76` (`161406049030`) và PR `#79` (`161406048578`) đang `in_progress`.

4. **License cần mở file `LICENSE` gốc trước khi bundle thương mại:** `audio-projects/tube-models`, `sdatkinson/neural-amp-modeler`, `sharkdp/hyperfine`, `Compaile/ctrack`, `clement-basdevant/dsp-props`, `GareBear99/ARC-AudioBench`.
