# SỔ VIỆC DUY NHẤT — Gear Mod Kit (`VSTRIPX_FINAL_ALL`, nhánh `feat/v1-kit-and-vstripx`)
> **Cập nhật:** 2026-12-25. **Giữ file này < 100 dòng.** Đích, luật, trạng thái, hàng đợi chỉ nằm ở đây; KHÔNG tự lập plan mới, không tạo file plan khác. Luật nền và hướng đã loại: `docs/HANDOFF.md`.

## 1. Đích & Luật Cứng (từ `USER_PROMPTS.md`)
- **Đích duy nhất:** Một bộ kit mỏng (`slim kit`) giúp **một agent lạ** tự dựng bất kỳ gear analog mới nào từ netlist + internet công khai (S0 → S5 VST3 + `pluginval 10`) với **số chỗ phải làm tay tối thiểu**, 0 gate PASS giả, chất lượng ngang hãng (**NMR ≤ 0 dB + sàn méo dải trầm `<100 Hz`**), CPU thấp & phẳng nhất.
- **Thước đo kit:** Số chỗ agent lạ phải làm tay (bài thi MP566 lần 1: `55` dòng `HANDWORK.md`, dừng ở S4 → mục tiêu thi lại lần 2: **đạt S5, ≤ 10 dòng, 0 script vá tay**).
- **Cấm làm tay trên gear:** Đóng băng mọi việc sửa lẻ trên `gmk-gears` cho tới khi **Phase 3 (Thi lại MP566)** đạt (danh sách ở §4). Phép thử `"7749"`: thứ định đưa vào repo kit có nhân lên theo số gear / số người dùng không? Có thì để ngoài kit; sửa gì phải cộng hưởng cho mọi gear tương lai.
- **Không bao giờ đòi máy thật:** Theo thang nguồn 7 bậc trong `kit/AGENTS.md`.
- **Zero AI-police bloat:** Không thêm Stop hook, `Canny`/`nullius`, hay regex policing.
- **Không refactor kiến trúc** khi chưa có lý do đo được (Thang 24/12).
- **Luật bằng chứng:** Mọi claim phải dán output lệnh thật (`rc`) hoặc nguồn sơ cấp / `file:line`; chưa chạy thì ghi `ĐOÁN`. Ô chỉ được tick khi có lệnh + `rc`.
- **Không ngồi chờ CI / full selftest (Thang 24/12):** Sửa docs: `test_slim_portable` + `manifest --check`. Sửa `.py` trong `kit/`: test riêng + 1 negative-control + `selftest --fast`. `selftest` đầy đủ chạy 1 lần khi gom xong, để máy/CI chạy nền, trong lúc đó làm việc kế.
- **Git:** PR nhỏ vào `feat/v1-kit-and-vstripx` (kit) và `main` (gears). Không đụng `main` của kit, không force, không rewrite history. Merge xong thì xóa nhánh.

## 2. Trạng thái (2026-12-24, xem lại bằng `git fetch` + danh sách PR trước khi tin)
- **Đã merge vào `feat/v1-kit-and-vstripx`:** `kit#42` (303 tool + thang nguồn), `#44` (sổ việc này), `#46` (1.1), `#47` (1.4), `#51` (`71e5203`, phần còn lại của Phase 1), `#52` (`8ca88f9`, sổ việc này). **gears `main`:** `#23` (MP573), `#24` (bài thi MP566), `#25` (docs).
- `#45`, `#48`, `#49`, `#50` đã đóng, nội dung nằm trong `#51`. **Đang chạy:** chồng PR 55–59, xem chặng 3.
- **Thứ tự: vá kit → thi → nâng cấp → quay lại gear.** Thang chốt 24/12 20:11: "Ừ, thi trước". Số mục cũ giữ nguyên, nên chặng 2 mang số Phase 3 và chặng 3 mang số Phase 2.
- **Mở việc phải chỉ ra mục ở §3** và mục "Trước" của nó đã xong (`AGENT_ERRORS` #163, #172). Plan đã chốt thì phần nào không đụng file nhau tách ra máy rảnh ngay, không để máy ngồi chờ (#177). Prompt hoặc bản vá mới: ghi vào sổ trước, không chạy ngay.
- **Việc cất:** `feat/phase2-1-runtime-solver` (`f3b2b96`, chỉ script và số đo). `wip/phase2-2-fit-and-check-deck` đã gộp vào PR nâng cấp.

## 3. Hàng đợi thực thi (Strict TDD)
### Chặng 1 — Vá kit (Phase 1)
*Lời thường: sửa những chỗ kit báo đạt mà thật ra sai, lộ ra khi làm MP566 và MP573.*

Tick = test riêng của mục chạy `rc=0` trên `178aaed` (đầu `kit#51`), 24/12, Ubuntu 24.04, ngspice 42: `python3 -I gearmodkit/kit/tests/<test>.py gearmodkit/kit/tools/gmk.py`.
- [x] **1.1** Nền SAT có `reset()`. Dựng với JUCE 8.0.12: `ctest` 2/2 rc=0 (`realtime_core`, `realtime_callback`).
- [x] **1.2** `dk regen`, kể cả case `bridge`. `test_dk_regen` rc=0; `NBV`/vòng kín `test_fit_closed_loop` rc=0; cảnh báo `VBBE` `test_bjt_be_warn` rc=0; câu báo THD `test_thd_note` rc=0.
- [x] **1.3** `sources.py`: bỏ giả UA Chrome khi 403, `NO_TEXT`, `_pending`, `grep` bỏ sổ của chính kit, giữ link `.pdf`. `test_sources_fetch` (32 ý) và `test_sources_browser` (8 ý) rc=0.
- [x] **1.4** `gmk ac` từ chối phần tử tích cực/phi tuyến trên đường tín hiệu, trừ `--allow-open`. `test_anchor_signal_path` (19 ý) rc=0.
- [x] **1.5** `os-pick`: in rõ điểm Oracle hỏng, không in `PASS` trước khi hỏng, giữ pot đã `--set`, `--flag=val`, cảnh báo gain > 20 dB, in `V/FS`. `test_ospick_rules` rc=0.
- [x] **1.6a** Op-amp mở rộng qua `.lib`/cờ CLI. `test_opamp_slew` rc=0.
- [x] **1.6b** Card `12AT7`/`ECC81` có `GG/XI/CG`. `test_tube_grid` rc=0 (lưới bị đẩy +67 V: `Vgk` 1,357 V).
- [x] **1.6c** `bom-diff` in `ignored=N`, ghi schema CSV trong `-h`. `test_s1_check` rc=0.
- [x] **1.6d** Docs: đơn vị `T_SAT`, `--comp-base` bắt buộc, tìm 4-hop ở `S0_init.md`. Xem `S0_init.md`, `S3_dsp_oracle.md`; `test_slim_portable` rc=0.
- [x] **Cửa ra chặng 1:** `#51` merge `71e5203`. `selftest` đầy đủ trên Linux và đường đi Windows đều `success` trên `178aaed` (run 51530682398; gồm `test_d1_verify_cpp_shipped`, `test_freeze`), cây sau merge trùng `178aaed`. `#52` đưa hướng dẫn `dk regen` trở lại gói slim; phải có trước khi thi.

### Chặng 2 — Thi: agent lạ dựng lại MP566 (Phase 3)
*Lời thường: đưa kit cho một agent chưa biết gì, bảo nó tự dựng con preamp MP566 từ đầu, rồi đếm xem nó phải làm tay bao nhiêu chỗ. Lần 1: 55 chỗ, dừng ở S4.*
- [x] **3.1 Thi lại MP566, lượt A (24/12, trên `8ca88f9`): CHƯA ĐẠT.** Tới S5, VST3, `pluginval 10` SUCCESS; 30 dòng làm tay; `check --release` FAIL (4); dây nối là đoán vì máy không mở được bản vẽ. Số liệu và 18 chỗ thiếu G1–G18: `exam_mp566_2/gaps.md` (kho chung của Project).
- [ ] **3.2 Bài thi trên `10f8ed6` (25/12), làm từng bước.** Xong bước nào mổ ngay bước đó: chỗ làm tay nào do kit thì vá rồi chỉ phát lại đúng bước đó (`exam_mp566_final/run/S*/work.tgz`). KHÔNG thi lại MP566 lần nữa. Dừng ở S4 với 5 dòng làm tay, nhưng nấc LOW và MID không còn phần phi tuyến mà mọi cửa vẫn PASS: chưa đạt.
- [ ] **3.3 Nghiệm thu MỘT lần, cuối cùng:** một gear nén khác loại, không đưa tài liệu, sau khi hết hàng đợi ở chặng 3.

### Chặng 3 — Nâng cấp kit (Phase 2)
**Trạng thái 25/12 đêm NZ: chồng PR 55–59 đã gộp, trunk `361d2d4`, full CI 3/3 trên `2e10101` (cùng nội dung; selftest đầy đủ PASS, 129 file test).** Chuyển file giữa các nhánh bằng `git merge`, không chép tay: bản chép qua GitHub API từng làm sai 6 dòng mà MANIFEST tính lại nên không báo. `E` = `gearmodkit/evidence/` trên nhánh ghi ở cột giữa. Môi trường: Python 3 (numpy, scipy, pdfplumber, pypdf, hypothesis), ngspice, g++, poppler-utils.
Chưa làm: hai file `DECISIONS*.md` ở gốc thì `freeze --decisions` vẫn báo NOT FROZEN (`dsp_stamp_line` tự tìm sổ); `fit_triode` bỏ cả bản fit khi profile từ chối; đường `taskkill` của `gmk.py run` trên Windows: NOT RUN.
Mỗi mục đi 4 bước: **đ** test đỏ từ chỗ hỏng thật, **x** xanh, **l** agent lạ chỉ có kit làm lại bước đó, **2** gear thứ hai. Đủ 4 mới xong; chỉ đúng cho MP566 thì không nhận.

| # | Kit phải tự làm được | Nhánh, sha, đã tới đâu | Việc kế |
|---|---|---|---|
| N1 | Tìm nguồn theo từng linh kiện và họ mạch (G18) | `wip/after-exam` `1fd26cd`: đ x; câu tìm kit in ra tìm được đồ thị OEP issue 7 và EDCOR | l; 2 = MP573 |
| N2 | Đồ thị vector trong PDF ra CSV bằng một lệnh (G7) | `wip/part-pdf-curve` `be16ce9`: đ x, đọc cả nét tô đặc; 4 đồ thị OEP và JJ E88CC ra số, 4 test chạm rc=0 | l |
| N3 | Đồ thị biến áp ra model; cận "tối thiểu" không dùng làm trị số (G12) | `wip/part-xfmr-fr` (code `e9d79c4`, log `fb9c55b`): `test_fit_xfmr_fr` có; `test_freeze` rc=0 (lần đỏ trước là MANIFEST lệch giữa lúc chạy) | l |
| N4 | `os-pick`: phần phi tuyến còn sống ở mọi nấc, 0 phần thì không PASS (G6) | `wip/part-ospick-vfs` (code `21c5716`, log `807ad01`), tách từ `10f8ed6`; đã gộp | l |
| N5 | Số hãng in thành dòng đích, trước netlist (G2) | `1fd26cd` + `wip/part-specs` `0a1c68e`: đ x; 9 tài liệu của nhiều hãng 77/77 số, 0 đọc sai (trước 16/77, 9 sai); 2 tài liệu để riêng 12/13; 1 % THD của mức ra tối đa ghi ĐOÁN | l |
| N6 | Chép bản vẽ, card zener 5V1, zener kẹt, node hở, `fit-physical`, `MODEL GAP` | `wip/after-exam` `bafba4c`, `1fd26cd`: đ x; làm lại S1, S3 trên bản lưu rc=0 | l; `bom-diff` nhận `12AT7/ECC81`, `Relay DPDT 24V`. `dk` chưa có tụ phi tuyến: `CJO` zener làm H3 lệch 18 dB ở -75 dBc |
| N7 | Méo số khi op-amp cắt cứng (G5), rung 15 kHz ở 96 kHz (2.1a) | `wip/part-clip-alias` `ba51c64`: có gốc lỗi và 2 mẫu thử, chưa hướng nào đạt 5 ca, chưa đụng kit | `E/n7_clip_20261225/README.md`, mục "Làm tiếp từ đâu" |
| N8 | CPU nhẹ hết cỡ và phẳng (2.1b) | `wip/part-cpu` `f159599`: chưa giữ bản nào; `GMK_DEV_MASK` bớt 2,9 tới 4,5 % số lệnh; code trên nhánh là bản thử, KHÔNG gộp | `E/cpu_20261225/RESULT.md`: đo gộp `mask` + `g` |

**26/12 03:30 NZ, nhánh sống `wip/friction-rooms`** (chưa vào trunk; full CI run 51796661597; auditor mới đang chấm `150843e`): 5 chỗ vướng lặp lại ở ba phòng mù đã vá (nguồn qua connector, targets từ tài liệu hãng, `s1_check.py read2`, bom), cộng patch Gemini và A1, A6. Gemini A2 (netgen đường dẫn tuyệt đối) KHÔNG tái hiện trên `1.5.133`, chưa vá, cần log thô. N8 `blockMul`: KHÔNG lấy, cả engine chỉ -6,8 % đến +2,2 % (`wip/part-cpu`, `cpu_20261225/RESULT.md:10`), 37 % là số micro-benchmark. `os-pick` đo thêm mọi chiết áp = 1 dù có `--set`: cố ý (0.16.25), giữ.
Còn mở: `wip/friction-A4` (S3: `audit-diff --timeout` không tới tiến trình con, phải đặt `GMK_TIMEOUT`; núm hai tầng quay ngược; S2 hiệu chỉnh) CHƯA làm. `wip/n7-average` (3 bước TR-BDF2, 4x: 5/5 ca đạt; tốn 65–87 % CPU của 32x thường, `opclip` thì 16x thường rẻ hơn; mặc định TẮT) chờ audit. `wip/exam-1176`: agent lạ, 1176LN S1 PASS, S2 PASS, `audit-diff` PASS, đang `os-pick` (2x +0,8 dB). Zip 694.398/700.000 B: thêm gì phải bớt nấy. Gears ghim `KIT_REF` ở `8ca88f9` (PR gmk-gears#26 chờ gộp): kit mới làm MP573 FAIL 16, TS500 FAIL 17 cho tới khi migrate. Sau đó, đúng thứ tự: agent lạ làm S0–S1 (nhánh `wip/blind-rooms` nếu đã có; mỗi dòng làm tay nhiều gear cùng vấp thành test đỏ) → N7 → N8.
Sau N8, đúng thứ tự: kho nguồn (`items:77-94`) → gear nén (OPTO, VCA, vari-mu, MOSFET, §4) → `gmk.py run` (§4), chi², `Compatibility modes`, `Hypothesis` (2.2) → Windows và một LLM khác Claude → 3.3.

Mỗi mục một PR: cập nhật `CHANGELOG.md` và ô tick; `manifest --update` sau cùng, `manifest --check` rc=0; `selftest --fast` rc=0. Số có dấu † do task 24/12 20:07 báo, chưa ai chạy lại.
- [ ] **2.0 Chỗ vướng từ bài thi (G1–G18) và lỗ PASS giả do audit mù.** Đã vá trong PR nâng cấp; tick khi 3.2 đếm lại số dòng làm tay. Bảng từng mục, lệnh + rc: mô tả PR nâng cấp và `CHANGELOG.md` (25/12). **Còn lại, chưa chữa:**
  - G5: op-amp cắt cứng ở 0 dBFS vẫn rè quá ngưỡng ở 8x; `os-pick` nay chỉ in mức cao nhất còn đạt. Khử alias (ADAA) chưa làm, chưa khảo sát.
  - G14: chưa có loại op-amp hồi tiếp dòng (LT1206 dùng macro hồi tiếp áp, GBW quy đổi); `OPA2604`, `LM4562S` chưa có card. `OPA2134` chỉ có `.SUBCKT`: `dk` chạy trị số chung (1e6/10 MHz) mà không báo.
  - G7: card `12AT7` fit lại theo số in của Philips (≤ 7,1 % ở 6 điểm in), nhưng một ống ECC81 đo thật vẫn lệch trung vị 11 %.
  - `audit-4b` chưa nói thẳng khi sản phẩm chạm mức kẹp ±16; `--levels` dùng chung cho mọi nấc. `discrete_preamp` 48 kHz +24 dBu mất 49 mẫu (cả trước và sau PR).
  - Audit mù để lại: giả mạo cố ý (tráo harness, cờ `measurement`, tự khai bản vẽ), 12/27 phép kiểm của gate chưa có ca phải-FAIL riêng, bảng M1–M12 (`audit_2512/AUDIT_REPORT.md`).
  - Kiểm mù 25/12 (`audit_2512/FINDINGS_kiem.md` E2, E3), chưa sửa. Giả mạo: `pluginval.txt` gõ tay, sửa số trong `wrapper.txt` (chỉ `freeze` thấy), `render_wav.cpp` trỏ sang DSP khác. Thật thà: nhật ký nguồn PASS khi mọi trang bị mạng chặn; dòng "chưa chạy ear" tính là đã kiểm; plugin viết tay chỉ `NOT CHECKED`; ACCEPT ghi tên trần thành "file missing"; chữ "không thể", "PLACEHOLDER" trong ghi chú làm FAIL; `lock` sai đường dẫn không nêu lý do; đầu vào bẩn ra traceback; diode clipper gain cao trượt ở 8x; Y5, G2i, os-pick trượt dời vào `superseded/` rồi hạ mức.
  - `bom-diff`: linh kiện ngoài phần mô hình (MP566: 83 ref) vẫn phải khai tay thành khoảng 10 dòng `--ignore-file`; kit chưa tự liệt kê cho người duyệt.
  - **Gear cũ phải làm lại một lần:** thêm `- schematic: <id>` (nguồn `--drawing`), `- bom_args:`, `- op_args:` vào Gate, `s1_check.py lvs`, `audit-diff`; đo lại gear dùng `NE5532/NE5534/TL072/LM4562/12AT7`; thêm một lượt `audit-4b` với pot ở chỗ khác; `wrapper_check.py`; log pluginval có `dsp-stamp --vst3`. FAIL in sẵn lệnh.
- [ ] **2.1a Rung 15 kHz ở 96 kHz: MỞ LẠI (N7).** Cách theta đã thử, không đưa vào kit: Hết hỗn loạn (null −179 dB†) nhưng 2x vẫn NMR +14,0 dB (cần ≤ 0), 4x không theta đạt −2,5†, theta mất 0,27 dB ở 20 kHz. Gốc của rung 15 kHz ở 96 kHz vẫn chưa chữa. Số đo: `f3b2b96`.
- [ ] **2.1b SIMD floor** — FTZ/DAZ: hai nền plugin đã có `juce::ScopedNoDenormals` trong `processBlock` (COMP `PluginProcessor.cpp:36`, SAT `:22`), đề xuất khép cùng 2.1a. Còn lại: đánh giá minimax `Exp/Tanh/Log` (~−100 dB) bằng `llvm-mca-19` (`V2.1:L48-60`, `AGENT_ERRORS #165`); không nhanh hơn ≥ 5 % thì ghi số và bỏ.
  - **Đo cùng lúc:** `HWY_RESTRICT`, `HWY_COMPILE_ONLY_STATIC` (`V2.1:L54,L58`; 0 hit trong `kit/`); nạp căn lề cho nhân ma trận còn dùng `_mm256_loadu_pd` (`templates/dk_rt/01_preamble_simd.h:184-207`). Kernel đèn đã dùng `hn::Load`/`Store` căn lề (`00_tube_kernel.h:15-16,44-45`).
- [x] **2.2 `fit_curve.py` & `check_deck`**: đọc `.utd`, bỏ điểm dưới bước đọc (`--ia-min`), `sanitize` card tải về, `check_deck.py` bắt lệch chân và bẫy `1M`. `linear` là mặc định, `soft_l1` tùy chọn. `test_fit_curve_v2`, `test_check_deck` rc=0. Chưa làm: khoảng tin cậy chi² (`V1:L98,L132`), đọc dòng `Compatibility modes` của ngspice, `Hypothesis` cho `closedloop.py`.
- [x] **2.3 S5 Smoke `hph` 0.2.0**: gate đọc con số chứ không đọc chữ `[PASS]`; job Linux dựng VST3 mẫu rồi chạy `hph`. `test_hph_validator` rc=0. Binary chỉ có cho Linux; Windows, macOS: NOT RUN.

### Chặng 4 — Quay lại gear
*Lời thường: hoàn thiện `rude_tube`, MP573, TS500 bằng kit mới.* **Trước:** 3.2 đạt. Danh sách ở §4; sau đó tới Arsenal ngoài: `@ADI` CSV exporter, `WebPlotDigitizer v5.5.1 cli.js`, `visqol-jax`, `TONE3000`/`NAM`.

## 4. Để sau bài thi (không làm bây giờ, ghi để khỏi quên)
Chi tiết từng dòng: `git show 745046e:gearmodkit/docs/NEXT_AGENT_PROMPT.md` (số `#` là số trong bản đó). Trong sổ này, `V1`, `V2.1` = `gmk_hw_enhancement_proposal.md`, `…proposal_v2_1.md`; `items:N` = dòng N của `proposal_items.tsv`; đều ở gears `docs/evidence_2026-12-23/checkpoint/proposal/`.
- **`rude_tube` (#8):** trầm `TR_OUT_LM` 15 → 6 H đang ở gears nhánh `feat/rude-tube-out-lm`; alias `P1_OD2`; `audit-diff` 4 dòng; `check --release` rc=1. CPU đang tạm dừng, chỉ nối lại khi tiếng đã khóa: `v2` AVX2 ít lệnh hơn 5,8 đến 6,4 lần, `v3` chưa đo số lệnh, rồi tới bảng 1-D cho `softplus^x` và FIR AVX (gears `docs/evidence_2026-12-23/checkpoint/cpu/report.md`, mục "Next steps").
- **MP573 (#10, #34):** CPU chưa đo bằng `os-pick`; quá một nhân ở 5 kHz +6 dBFS; `os-pick` 2x, 4x, 8x đều vượt ngưỡng khi `P1`=1 ở 0 dBFS (+45,2 / +22,7 / +5,8 dB, task 24/12, chưa chạy lại); H2 dải giữa thấp hơn Neve 1084 đo thật; nguồn `T1_SAT`.
- **TS500 (#9):** H3 ở TP3, phổ bypass, 80 Hz, mã `T2`. **V-STRIP X (#20):** CPU, gate riêng, alias; H3 của MU524 cao hơn máy thật 17 đến 21 dB ở các điểm xấu nhất, không núm đơn nào chữa được (gears `vstripx_src/evidence/mu524_h3_investigation_20261213.txt`).
- **Kit:** test neo DC bằng `circuit-codex` (#16); điện dung liên cực triode (#19); dòng lưới `12AU7` (#11); tiêu chí "hết cỡ" vào `kit/AGENTS.md` (#24); bỏ chữ ABX còn sót (#26); máy sạch Windows/macOS + DAW thật (#25); LLM khác Claude chạy trọn một gear (#13); trích 219 bài SoundSkulptor (#22) rồi mới gỡ `refs/soundskulptor` khỏi kit (#28); 146 tool chưa thử trong `kit/tools.tsv`; đề xuất V5.1 phần chưa làm (#48); tag 1.0 (#14).
- **Kit, mở rộng model (không phải lỗi):** `CURVE_TYPES` (`gmk/core.py:331`) chưa có OPTO/VCA/OTA/OPAMP, `dk` chưa có MOSFET; kit cố ý cảnh báo hoặc từ chối, `test_coverage_matrix.py` giữ. Đèn vari-mu: nguồn `items:69,79`, hoặc thử hai Koren song song (gears `checkpoint/replace/report.md` §13, chưa thử; có giúp H3 MU524 hay không là ĐOÁN). Opto ngoài `VTL5C3`: `items:71,80`, mở link gốc và kiểm license trước. Lõi biến áp: đã có `*_HYST`; còn thiếu mô hình Chan theo số liệu vật liệu (`items:53`).
- **Lệnh gộp `gmk.py run`** (ý mượn từ `trailofbits/calcifier`, không cài nó): chạy liền S3 đến S5 đủ mọi nấc và tần số, dừng ở `FAIL` đầu tiên. Nhắm vào dòng 14, 19, 22, 26, 27, 28 của bài thi 24/12; bớt được bao nhiêu là ĐOÁN.
- **Công cụ phụ, thử khi cần:** `items:12` (`netlistsvg`), `:44` (`mull`/`mutmut`), `:62` (`reaper-harness`, chỉ Windows), `:87` (`pedalboard`, GPL-3: chỉ chạy, không chép), `:89` (`rtcheck`, `sccache`), `:78,:81` (link trong tài liệu là Google redirect: mở trang gốc trước khi đưa vào kit).
- **Chờ Thang quyết:** `LICENSE` cho hai repo public (#44); viết lại lịch sử git để bỏ PDF bên thứ ba. **Chờ tín hiệu:** VS1 segfault pluginval (cần backtrace từ gears `tools/run_crashcatch.sh`).
