# SỔ VIỆC DUY NHẤT — Gear Mod Kit (`VSTRIPX_FINAL_ALL`, nhánh `feat/v1-kit-and-vstripx`)
> **Cập nhật:** 2026-12-24. **Giữ file này < 100 dòng.** Đích, luật, trạng thái, hàng đợi chỉ nằm ở đây; KHÔNG tự lập plan mới, không tạo file plan khác. Luật nền và hướng đã loại: `docs/HANDOFF.md`.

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
- `#45`, `#48`, `#49`, `#50` đã đóng, nội dung nằm trong `#51`. **Đang chạy: 3.1 Thi lại MP566** (từ 24/12 20:31, trên `8ca88f9`).
- **Thứ tự: vá kit → thi → nâng cấp → quay lại gear.** Thang chốt 24/12 20:11: "Ừ, thi trước". Số mục cũ giữ nguyên, nên chặng 2 mang số Phase 3 và chặng 3 mang số Phase 2.
- **Mở việc phải chỉ ra mục ở §3** và mục "Trước" của nó đã xong (`AGENT_ERRORS` #163, #172). Plan đã chốt thì phần nào không đụng file nhau tách ra máy rảnh ngay, không để máy ngồi chờ (#177). Prompt hoặc bản vá mới: ghi vào sổ trước, không chạy ngay.
- **Việc dở đang cất, không làm tiếp trước khi thi xong:** `feat/phase2-1-runtime-solver` (`f3b2b96`, chỉ script và số đo), `wip/phase2-2-fit-and-check-deck` (`ac2274a`).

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
- [ ] **3.1 Thi lại MP566**
  - **Mục đích:** biết kit thật sự thiếu gì trước khi nâng cấp. **Trước:** cửa ra chặng 1.
  - **File:** không sửa kit trong lúc thi. Kết quả nộp vào gears `docs/`, cùng cấu trúc `docs/evidence_2026-12-23/checkpoint/exam_mp566/` (mốc so là `HANDWORK.md` ở đó).
  - **Cách làm:** agent mới, chỉ có gói `make_slim.py` và internet công khai, bắt đầu từ `kit/stages/S0_init.md`; ghi `HANDWORK.md` cùng cột như lần 1. Không ai mách nước.
  - **Đạt khi:** tới S5 với VST3 + `pluginval 10`, 0 false-PASS, NMR ≤ 0 dB + sàn trầm `<100 Hz`, làm tay `≤ 10` dòng, 0 script vá tay. (`hph` chưa có trong kit nên lần thi này không tính; bản kế hoạch cũ có đòi `hph`.)
  - **Xong khi:** có kết quả, đạt hay không đạt. Mỗi dòng làm tay còn lại thành một mục ở chặng 3.
  - **Biết trước:** chặng 1 không xử lý các chỗ sau của lần 1, nên có thể chưa đạt: BOM PDF → CSV; suy số biến áp thiếu dữ liệu từ spec hãng; `dk` và `spice` lệch nhau lúc bắt đầu clip; chọn mức đo cho preamp gain cao ở `audit-diff`/`audit-4b`.

### Chặng 3 — Nâng cấp kit (Phase 2)
*Lời thường: sửa đúng những chỗ bài thi cho thấy còn vướng, cộng ba việc đã có sẵn dưới đây.* Thứ tự trong chặng này xếp lại theo kết quả thi.

Mỗi mục một PR: cập nhật `CHANGELOG.md` và ô tick; `manifest --update` sau cùng, `manifest --check` rc=0; `selftest --fast` rc=0. Số có dấu † do task 24/12 20:07 báo, chưa ai chạy lại.
- [ ] **2.0 Chỗ vướng từ bài thi** (điền sau 3.1). **Trước:** 3.1.
  - **Ứng viên Gemini đưa 24/12, xếp lại theo kết quả thi:** (a) `spice --sens/--override`: `-h` của `spice` hiện không có; (b) `sources -h`, `anchor -h` in đủ cờ: hiện chỉ in tên lệnh (đã chạy trên `178aaed`); (c) `dk op` in áp mọi nút mà không cần `--print`; (d) `audit --rs` + log đủ, `dk bridge` tự ghi Gate: chưa kiểm. Câu "còn 31 dòng làm tay" của Gemini chưa ai đếm lại.
  - **Ứng viên tự gặp trên máy trống 24/12:** `dk op` khi thiếu `numpy` chết bằng `ModuleNotFoundError`, không chỉ cách cài (đã chạy lại trên `8ca88f9`); `S0_init.md` không nhắc chạy `doctor` đầu tiên (0 hit).
- [ ] **2.1a Solver 96 kHz** — **ĐỀ XUẤT KHÉP LẠI, Thang quyết sau bài thi**
  - **Mục đích:** hết rung/loạn 15 kHz ở bước 96 kHz khi tầng ra clip (`MP573 3b-f`). Số 23/12: hai lần chạy lệch nhau −9…−16 dB; gears `docs/evidence_2026-12-23/checkpoint/mp573_m4/b_15k/`.
  - **Vì sao đề xuất khép:** bản vá `phase2_1_runtime_solver.patch` (sha256 `a612d9a9…`) hết hỗn loạn (null −179 dB†) nhưng tai vẫn nghe ra: 2x NMR +13,8 dB, thêm theta +14,0 (cần ≤ 0); 4x không theta đạt −2,5†. Theta 0,5263 mất 0,27 dB ở 20 kHz. Bản vá không kèm test và không chỗ nào trong kit gọi tới.
  - **Nếu làm tiếp:** file `kit/templates/dk_rt/*.h` → `bundle_runtime.py`; test đỏ là mạch tổng hợp trong `fixtures/` ở 96 kHz, xanh khi NMR ≤ 0 dB; `theta=0.5` phải trùng từng bit bản cũ (NOT RUN); xong thì đồng bộ 4 bản runtime ở gears (`docs/HANDOFF.md` §2).
- [ ] **2.1b SIMD floor** — FTZ/DAZ: hai nền plugin đã có `juce::ScopedNoDenormals` trong `processBlock` (COMP `PluginProcessor.cpp:36`, SAT `:22`), đề xuất khép cùng 2.1a. Còn lại: đánh giá minimax `Exp/Tanh/Log` (~−100 dB) bằng `llvm-mca-19` (`V2.1:L48-60`, `AGENT_ERRORS #165`); không nhanh hơn ≥ 5 % thì ghi số và bỏ.
  - **Đo cùng lúc:** `HWY_RESTRICT`, `HWY_COMPILE_ONLY_STATIC` (`V2.1:L54,L58`; 0 hit trong `kit/`); nạp căn lề cho nhân ma trận còn dùng `_mm256_loadu_pd` (`templates/dk_rt/01_preamble_simd.h:184-207`). Kernel đèn đã dùng `hn::Load`/`Store` căn lề (`00_tube_kernel.h:15-16,44-45`).
- [ ] **2.2 `fit_curve.py` & `check_deck`**
  - **Mục đích:** bớt làm tay ở S1/S2: đọc thẳng file uTracer `.utd`, điểm số hóa hỏng không kéo lệch đường fit, làm sạch card đèn tải về, bắt lệch chân và bẫy `1M` = milli (`V1:L132-133`).
  - **Trước:** 3.1. **File:** `kit/tools/fit_curve.py`, `kit/tools/extra/check_deck.py` (mới), 2 test mới, `selftest.py` (đăng ký), `kit/README.md`, `kit/TOOLS.md`, `S1_golden_netlist.md`. Làm tiếp từ `wip/phase2-2-fit-and-check-deck`.
  - **Hiện trạng:** bản vá gốc `phase2_2_fit_and_check_deck.patch` (sha256 `ced3348a…`) làm `curve-check` FAIL 11/11 card BJT đã thử và không đọc được `.utd` thật†; WIP đã sửa cả hai†. Hai test mới của bản vá gốc rc=1 khi selftest truyền đường dẫn `gmk.py`; trong WIP `test_fit_curve_v2` rc=0†, `test_check_deck` còn rc=1†.
  - **Lỗi thêm của bản vá gốc:** `wrdata … -i(VC) -i(VB)` bị ngspice hiểu là phép trừ, ra một cột, nên BJT verify ra `nan` (Gemini báo, coordinator chạy lại trên ngspice 42: đúng). WIP dùng `i(VC) i(VB)` nên không dính; còn thiếu test BJT trong `test_fit_curve_v2`.
  - **Chờ Thang quyết:** đề xuất giữ `linear` làm mặc định, `soft_l1` là tùy chọn, vì `soft_l1` mặc định tăng sai số tối đa ở 18/23 bộ số liệu của kit†.
  - **Test:** đỏ rồi xanh: `test_check_deck` với tham số `gmk.py`. Đối chứng: `10mohm` và deck kit tự sinh từ `fixtures/` không bị báo nhầm; `test_fit_closed_loop`, `test_bjt_models` vẫn rc=0.
  - **Bổ sung Gemini 24/12 (đã mở dòng gốc; (a), (b) 0 hit trong `kit/`):** (a) khoảng tin cậy tham số theo profile chi² (Δχ² = 3,841) trong `fit_curve.py`, để lộ tham số sai dù R² > 0,999 (`V1:L98,L132`); (b) `gmk/spice.py` đọc dòng `Note: Compatibility modes selected:` trong log và chặn ký tự cấm trong đường dẫn `.control` (`V1:L123,L124,L133`); (c) `Hypothesis` (mới có tên ở `kit/tools.tsv`, chưa thử) bọc `closedloop.py` (gears `checkpoint/replace/work/`), so với 5 seed cố định (`items:6`).
  - **Xong khi:** `selftest --fast` chạy được cả hai test mới và S1 có dòng gọi `check_deck`.
- [ ] **2.3 S5 Smoke `hph`**
  - **Mục đích:** thêm phép kiểm plugin độc lập với `pluginval 10`: cấp phát trong `process()`, đổi block, trạng thái sót sau reset.
  - **Trước:** 2.2 (cùng đụng `selftest.py`). **File:** `ci.yml`, `kit/tools/gmk/gate/validators.py` (`_validate_hph()`), `kit/tools.tsv`, `S5_release_gate.md`, 1 test mới.
  - **Biết trước:** sha256 trong tin của Gemini là của `hph-x86_64-unknown-linux-gnu.tar.gz`†, nên không gắn vào `bridge-windows` được. CI chỉ dựng VST3 ở job Windows (`ci.yml:205`), job Linux chưa dựng: phải thêm bước dựng VST3 Linux. Chi phí: bước Build VST3 trên Windows mất 5 phút 51 giây (run 51530682398); Linux ĐOÁN tương đương. `hph` 0.1.0 in `PASS` ở dòng đổi block dù sai lệch 1,04 (gears `docs/evidence_2026-12-23/checkpoint/replace/report.md:160`), nên gate phải đọc con số.
  - **Bản vá có sẵn** `phase2_3_hph_smoke.patch` (sha256 `16e1dad6…`): áp sạch trên `178aaed`; `test_hph_validator` 17/17 rc=0 (coordinator chạy). Chưa đủ: CI chỉ gọi `hph --version` và `validate --help`, chưa chạy trên VST3 nào; test chưa đăng ký trong `selftest.py`; log ghi `PASS` kèm sai lệch 1,04 vẫn được `_validate_hph` cho qua. GLIBC 2.38+ là lời Gemini, chưa kiểm.
  - **Test:** đỏ: log có `free()` trong `process()` hoặc sai lệch lớn kèm chữ `PASS` phải FAIL. Xanh: log thật của mạch mẫu qua.
  - **Xong khi:** CI chạy `hph` trên VST3 mẫu rc=0; máy thiếu `hph` thì báo NOT RUN, không chặn gear cũ.

### Chặng 4 — Quay lại gear
*Lời thường: hoàn thiện `rude_tube`, MP573, TS500 bằng kit mới.* **Trước:** 3.1 đạt (thi lại nếu lần này chưa đạt). Danh sách ở §4; sau đó tới Arsenal ngoài: `@ADI` CSV exporter, `WebPlotDigitizer v5.5.1 cli.js`, `visqol-jax`, `TONE3000`/`NAM`.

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
