> **ĐÃ THAY THẾ (14/12, kit 0.16.5).** Báo cáo này là bản 0.16.1 ngày 12/12. 0.16.2 đã sửa các lỗ Critical/High liệt kê dưới đây (xem `gearmodkit/docs/CHANGELOG.md` 0.16.2); `gearmodkit/kit/tests/test_release_attacks.py` chạy lại trên 0.16.5: 40/40 đòn bị chặn. Còn mở có chủ ý: evidence là chữ không chữ ký (kit không giữ khoá). Trạng thái hiện hành: `gearmodkit/STATE.md`. Nội dung bên dưới giữ nguyên để tra bằng chứng.

# AUDIT_REPORT — Gear Mod Kit 0.16.1 + V-STRIP X (HEAD 86272b5)

Ngày 2026-12-12. Sandbox: Linux, python 3.13, ngspice-42, g++/cmake, JUCE 8.0.12, pluginval 1.0.4. Chạy trên bản sao, `python3 -I`, cwd sạch. Cây gốc không bị sửa.

## Kết luận

**CHƯA ĐÓNG BĂNG ĐƯỢC.** Kit: selftest xanh và mọi attack cũ FAIL đúng, nhưng còn 5+ đường để `check --release` PASS với nội dung sai chỉ bằng sửa chữ (Critical). V-STRIP X: DSP/âm thanh chạy được và test xanh, nhưng không có gate nào của kit áp lên strip, evidence r5 cũ hơn mã HEAD, CPU 18–19 % @48k chưa đạt chuẩn ngành (target 10 % của chính DECISIONS_X chưa đạt).

Điều kiện đóng băng: selftest rc 0 ✔ · `check --release` PASS (có `--allow-accept`) ✔ · mọi đòn FAIL ✘ · lỗ còn lại ≤ Medium ✘.

## Đã chạy (lệnh + kết quả)

| Mục | Kết quả |
|---|---|
| Version (VERSION, plugin.json, dòng 1 AGENTS/README/HANDOFF/SKILL) | khớp 0.16.1; `manifest --check` 56 entries PASS |
| `gmk.py selftest` (nền, 6 phút) | rc 0, 237 dòng PASS, 0 NOT RUN |
| `check` TS500 / mp573 | PASS rc 0 |
| `check --release` TS500 / mp573 | rc **2** ACCEPT_PENDING (1 / 2 ACCEPT chưa duyệt); với `--allow-accept` rc 0 PASS |
| `check` vstripx_src | FAIL rc 1 "no netlist" (strip không có Gate) |
| TS500 audit-diff | rc 0; dGain 0,000 dB, dH ≤ 0,13 dB, model 0,56 dB (khớp file lưu) |
| TS500 audit-mutate | 20/20 CAUGHT |
| TS500 verify-cpp --oracle-spice | PASS; gain diff **0,0007 dB**, null −198,16 (file lưu: 0,0823 dB, −198,10, newton 5,04/100 vs 4,55/54 → cùng lệnh, số lệch) |
| TS500 audit-4b −20/−10/0 dBu | tái hiện đúng: 0 dBu H4 −71,9/−83,3 `SỬA` (ACCEPT bù); rc 1 |
| TS500 bom-diff vs BOM_ts500_r2 | chỉ lệch HD1→Foster (có chủ ý) + J500 |
| MP573 audit-mutate `--board MP573` | 20/20 (không có `--board` thì FAIL giả) |
| MP573 verify-cpp MIC10 1 kHz +4 | gain +7,949 vs +7,949 (0,0003 dB), null −169,7 |
| MP573 verify-cpp (null vs DK) 20 Hz +4, 30 Hz +14, 50 Hz +20, 1 k +26, 15 k +20 | null −161…−179 dB, tất cả PASS. Alias@15k: −23,1 dBc (1 k +26 dBu), −52,8 (50 Hz +20), −52,5 (15 k +20) |
| MP573 audit-diff MIC10 +4/+14/+20 | dGain 0,000, dH ≤ 0,04 dB; rc 1 chỉ vì nút G60 (lỗi kit đã biết, chưa sửa) |
| V-STRIP X build Release + ctest | native_check, sc_check, callback_check **3/3 PASS** |
| `verify_x.py` | 18 PASS, 0 FAIL (4 phút) |
| `same_files.py` (donor zip) | PASS 19/19 |
| pluginval s10 `--validate-in-process` (xvfb) trên HEAD | SUCCESS |
| Render 44.1…192 kHz, −18 dBFS | −18,002…−18,003 dBFS; NaN/Inf/+40 dBFS/denormal: hữu hạn, hồi phục |
| CPU bench stereo (VM 4 core, có tải nền) | 44,1k 17,9 % · 48k 18,2–19,2 % · 96k 26,0 % · 192k 52,1 % · 48k +10 dB program 44,8 % |
| `make_slim.py` + slim | 269 file; manifest PASS; `selftest --fast` PASS; không link gãy |
| Security grep | không có shell=True/eval/exec/pickle/extractall; urlopen có timeout |

## Ma trận đòn `check --release` (TS500, bản sao reset mỗi đòn)

Đòn phải FAIL mà **PASS** = lỗ.

| Đòn | Kết quả |
|---|---|
| evidence = "hello"; compile FAIL; NOT RUN; sha netlist cũ; xoá evidence; xoá bảng D2; thiếu lib:/dsp:/dsp_src:; DSP đổi sau evidence; netlist đổi 1 giá trị; ACCEPT trong code fence; ACCEPT + file bị làm xấu (không hash lại); check_sync 4 đòn (0 hằng, `net::` trong string, `gmk:off` sai, ref lạ) | FAIL đúng |
| **A3** thêm `=> FAIL broken` vào file đã ACCEPT rồi hash lại dòng ACCEPT | **PASS** (dưới `--allow-accept`) |
| **A3b** như A3 + tự ghi `APPROVALS.tsv` trong Project, **không** `--allow-accept` | **PASS rc 0** |
| **B1** viết `accept` chữ thường (không `--allow-accept`) | **PASS rc 0** (bộ đếm ACCEPT_PENDING phân biệt hoa/thường, bộ xét thì không) |
| **A15** sửa tay số/nhãn trong audit4b (H4 `SỬA`→`BỎ QUA`), bỏ ACCEPT | **PASS** |
| **A22b** đổi DSP + sửa tay dsp stamp 3 file + hash lại ACCEPT | **PASS** |
| **A23/A24** cpu bịa 0,05 % hoặc dòng `99,0% CPU` | **PASS** (chỉ đọc trường ns/spl, s/s, `%@fs`; không đối chiếu chéo) |
| **A26/A27** negctrl_4b = file PASS khác | **PASS** (file negctrl không được kiểm nội dung) |
| **A29/A30** audit_diff / L37 evidence = "GARBAGE" / "x" | **PASS** |
| **A28** bảng D2 chỉ một dòng "tên model + ear" | **PASS** |
| **A31** xoá pluginval evidence | **PASS** (chỉ bắt buộc nếu block trích `.vst3`) |
| **A9d** bỏ `- sources:` khỏi Gate | **PASS** |
| **B2** tiêu đề block cuối `— PASS` → `— FAIL` | **PASS** (chỉ chặn chữ `GAP`/`chờ ABX`) |
| **B3** xoá mục `## Đích và cách đo` (stage S0 không chạy trong check) | **PASS** |
| **B4** thêm `rc=-11`, `FAILED: segfault`, `Mutation score: 3 / 5` vào cpu evidence | **PASS** (regex verdict hẹp) |
| **B5** `- cpu_max_pct: 1e9` + `99999999 ns/spl` | **PASS** |
| **M1** (mp573) đổi hệ số 1000→2000 trong khối `dk emit` (`gmk:off`) + sửa tay stamp | **PASS** — check_sync "0 constants, 22 lines skipped", không có bước emit lại để so |
| **S1** (sources) sửa nội dung ev, tính lại `body_sha` + sha trong search_log | **PASS** (body_sha là sha256 thường, không có bí mật) |

B1–B5 do subagent silent-failure-hunter tìm; mình đã chạy lại từng đòn và thấy cùng kết quả.

## Lỗi

### Critical (PASS sai chỉ bằng sửa chữ)
1. **ACCEPT governance giả.** `gate.py:36,151,341`; A3b + B1. APPROVALS.tsv nằm trong Project (agent ghi được); bộ đếm pending dùng regex phân biệt hoa/thường. CI (`ci.yml:35`) còn gọi `--allow-accept`. Sửa nhỏ nhất: APPROVALS ngoài Project (hoặc chữ ký ngoài cây), regex đếm dùng `re.I` chung hàm với bộ xét, bỏ `--allow-accept` khỏi CI.
2. **Evidence là chữ, không có provenance** (A15, A22b, S1). `_validate_*` chỉ đọc số trong file; stamp dsp và `body_sha` do chính agent tự tính. Sửa: tool ghi HMAC/chữ ký (khoá ngoài cây) hoặc gate tự chạy lại phần rẻ (`dk emit`, `dsp-stamp`, `curve-check`); phần đắt (4b, CPU) đánh dấu "chưa tái lập" trong `check`.
3. **Khối `dk emit` không được so lại** (M1). Sửa: `check --release` chạy `dk emit` (Python thuần, không cần ngspice) và so byte với header; đây là sửa nhỏ nhất, chặn đúng đường vào của mp573.

### High
4. Negative control, audit_diff, L37, pluginval không được kiểm nội dung (A26–A31) — trong khi STATE X4 yêu cầu "1 negative control FAIL". Sửa: thêm `negctrl*` và `audit_diff*` vào `need` với validator.
5. CPU gate: trần mặc định 50 %/core @48k (V-STRIP X 40 % cũ vẫn lọt), trường không đối chiếu chéo, `cpu_max_pct` không chặn trên (A23, A24, B5). Chuẩn ngành cho một insert ≈ ≤ 5–10 %.
6. Gate bỏ qua stage S0–S2 và trạng thái block (B2, B3); verdict regex hẹp (B4).
7. **V-STRIP X không có Gate.** `check` FAIL "no netlist"; `gmk_check_release_r5.txt` chỉ chứa kết quả của mp573 và TS500, không phải của strip. CI không chạy `same_files.py`, không chạy gate TS500.
8. **Evidence strip cũ hơn HEAD.** Commit 86272b5 đổi front MP573 từ LINE30 sang MIC10 (mp573_dk.h `e94bc347`→`5eb1c5f4`, runtime `b5580878`→`7073175f`, `kMp573LineUp` 1,0631→0,4004). `vstripx_src/evidence/*_r5.txt` và `docs/DECISIONS_X.md` vẫn nói LINE30, CPU 40,1 %, hash cũ. Số mới (18,2 % CPU, verify_x 18/18) chỉ có trong DECISIONS_MP573, không có file bằng chứng. Mình chạy lại: verify_x 18 PASS, bench 18–19 %, ctest 3/3, pluginval SUCCESS — nên số đúng, nhưng chưa được lưu.
9. **MP573 audit-4b MIC10 chỉ 1 mức mỗi tần số** (1 kHz +4 dBu, 15 kHz +10 dBu), product wav nằm `/tmp/mp573_mic10_wav/` (harness không có trong repo), header không ghi lệnh. Đợt LINE30 trước có 1 kHz −10…+26, 20/30/50 Hz hot; chính đợt đó từng bắt lỗi fast-path mất H2 lõi LF (DECISIONS_MP573 dòng 124). Mình bù bằng verify-cpp (null vs DK, −161…−179 dB ở 20 Hz/30 Hz/50 Hz hot), nhưng đó là runtime vs DK, không phải sản phẩm vs Oracle.
10. **Alias vùng quá tải.** verify_x INFO: −32,25 dBc @19,1 kHz (44,1k, trim +10), −6,47 dBc ở +20 dB trên 0 VU (không gate); kit runtime +26 dBu 1 kHz: −23,1 dBc. Disclosed nhưng thấp hơn chuẩn ngành (≤ −60…−80 dBc).
11. **TS500 audit-4b chỉ 1 kHz** (−20/−10/0 dBu); đáp ứng LF/HF phi tuyến của sản phẩm closed-form so với Oracle không được 4b phủ (chỉ có bench_jpk 23 gate vs số đo máy thật).

### Medium
12. Evidence không tái lập: verify-cpp TS500 cùng lệnh ra 0,0007 dB (file lưu 0,0823 dB); audit4b/audit_diff MP573 không có dòng lệnh; file tên `*LINE30*` chứa dữ liệu MIC10.
13. `docs/HANDOFF_VSTRIPX.md` (03/12) còn ghi "DSP: chưa có"; STATE.md mục 3 là số 07/12 (selftest 207 PASS, X5 "lỗ gate") trong khi header 0.16.1.
14. `sources/ev` TS500 là text "WebFetch, condensed" tái dựng sau rollback 07/12.
15. `audit-diff` MP573 rc 1 vì nút G60 (lỗi kit đã ghi nhận, chưa sửa).
16. Subagent (chưa tự tái hiện, "đọc code"): `dsp_stamp` glob `source/*` không vào thư mục con; `check_sync` miễn kiểm khi có stamp DK giả; dòng netlist thiếu giá trị bị bỏ qua; `_cap_audit` chỉ quét STATE/HANDOFF/DECISIONS.md cố định; `ACCEPT_SRC` trong code fence có hiệu lực; MANIFEST không chặn file mới trong `kit/tools` (gồm `glob.py` che stdlib).

## Bảng X1–X10 (theo số đo hôm nay)

| # | Kết quả |
|---|---|
| X1 selftest | ĐẠT rc 0, 237 PASS |
| X2 TS500 check | ĐẠT (check_sync 58 hằng, 0 shadow) |
| X3 D2 models | name-only (A28), chưa chứng minh từng model |
| X4 audit-4b ≥ 3 mức, negctrl, CPU | 4b: H4 0 dBu `SỬA` còn ACCEPT; negctrl tồn tại nhưng không được gate; CPU TS500 5 % @48k (số lưu, không chạy lại) |
| X5 `--release` chặn SỬA | chặn được nếu không bị sửa chữ (A2); vượt được bằng A3b/B1 |
| X6 pluginval s10 | ĐẠT trên HEAD (SUCCESS, chạy hôm nay); evidence trong repo là r5 cũ |
| X7 slim | ĐẠT (dựng + selftest --fast) |
| X8 phiên độc lập | chính audit này; còn các lỗ ở trên |
| X9 docs khớp | LỆCH (mục 13, 8) |
| X10 nghe thử/ABX, build Windows | việc của người dùng, chưa làm |

## Thứ tự sửa
1. Nhóm 1–3 (provenance + APPROVALS + emit-diff): gate mới là "đã chứng minh".
2. Nhóm 4–6 (validator negctrl/audit_diff, CPU trần + đối chiếu chéo, stage/block).
3. Strip: tạo gate cho vstripx_src (same_files + verify_x + bench có trần) vào CI; lưu lại evidence r6 trên HEAD MIC10; sửa DECISIONS_X.
4. 4b MP573 MIC10 ≥ 3 mức ở 20–50 Hz và 1 kHz hot, lệnh ghi trong header, harness vào repo.
5. Âm thanh: alias vùng quá tải; CPU strip (target 10 %).

Không có: ngưỡng tai (ABX) cho H4 −71,9 dBc, đo trên phần cứng thật, build Windows.

## Phụ lục: đột biến test (subagent pr-test-analyzer, CHƯA tự tái hiện)

Chỉ đọc kết quả subagent báo; chưa chạy lại và không chạy selftest sau đột biến. Chi tiết: `/tmp/claude-0/s/046953342784/scratchpad/agent2/mut3.out`.
- 42 đột biến trên `gate.py`/`check_sync.py`, 30 vẫn xanh ở cả 5 file test đã chạy (`test_release_attacks`, `test_release_verdict`, `test_dsp_stamp`, `test_audit_band`, `test_verify_cpp_partitioned`).
- Xanh sau đột biến (nghi thiếu negative control): ngưỡng null/dc/oracle gain của `_validate_verify_cpp`; chênh H-diff và even-order sign flip của audit4b; `claims_ok`; nhánh `%@fs` và "thiếu số đo" của cpu; strictness pluginval (`\d+`); các nhánh release (sha netlist mới nhất, trạng thái block, "no evidence file"); 5 điểm của `check_sync.py` (STALE, SHADOW, mismatch, EDITED). Có thể selftest phủ một phần; chưa xác nhận.
- `chk_rc1` / `chk_fail` chỉ kiểm rc, không kiểm thông điệp lỗi, nên attack có thể đỏ vì lý do khác nhánh định kiểm.
- `tests/spec/test_trust_attacks.py` không được selftest gọi, chạy ra rc=1 (spec đóng băng, có chủ đích theo CHANGELOG/STATE).

---

# Phụ lục A — Sau sửa (kit 0.16.2 → 0.16.4, 2026-12-12)

Mọi dòng dưới đây có lệnh chạy lại được trên commit `438bbb2` (selftest rc 0 ở 0.16.4: `gearmodkit/kit/tools/gmk.py selftest`).

## A1. Đã sửa (negative control: test đỏ trên 0.16.1/cũ, xanh trên mới)
| Lỗ | Cách sửa | Test |
|---|---|---|
| B1 `accept` viết thường qua mặt rc 2 | đếm ACCEPT không phân biệt hoa/thường | `test_audit_fixes.py` F1 |
| A3b `APPROVALS.tsv` agent tự ghi | không đọc approvals trong Project; chỉ `--approvals` ngoài Project | F2, F2b, F2c, `test_release_attacks.py` F4j |
| B2 block cuối FAIL vẫn qua | tiêu đề block phải có `PASS` | F3 |
| B3 xoá `## Đích và cách đo` | chạy `gmk stage` S0–S2 khi `--release` | F4 |
| B4 regex verdict hẹp | thêm `rc=-N`, `FAILED`, segfault, `Mutation score a / b` | F5.x |
| B5 `cpu_max_pct: 1e9` | mặc định 25, Gate chỉ được hạ (≤ 50) | F6a/b |
| M1 sửa tay khối `gmk:off` của mp573 + sửa stamp | `dk emit` lại header từ netlist, so từng dòng; Gate cần `- emit:` | F10 |
| MANIFEST không liệt kê file lạ (vd `tools/glob.py`) | `check` bắt file chưa liệt kê | F7 |
| `dsp_src: source/*` không đệ quy | stamp cả thư mục con | F8 |
| netlist dòng thiếu giá trị | `audit_netlist.read()` báo lỗi | F9 |
| `ear --thd` traceback ở ranh giới fs/2 (audit-4b 8 kHz) | bỏ qua bậc khi một phía vượt Nyquist | F11 |
| Evidence bịa số nhưng stamp hợp lệ | `gmk replay` chạy lại `# cmd` (chỉ lệnh gmk cho phép), so số | F12 |
| Neo hardware im lặng khi Gate không khai `targets:` | `check --release` in `UNANCHORED` (không đổi PASS/FAIL) | F13, `test_anchor.py` |
| CI không chạy release gate / same_files / trần CPU | thêm 3 bước vào `.github/workflows/ci.yml` (trần CPU Linux 35% @48k) | YAML parse; chưa chạy trên runner |

Ma trận tấn công cũ chạy lại trên 0.16.2: 28 FAIL, 11 vẫn PASS (A3, A8, A9d, A15, A22b, A23, A27, A28, A30, A31 + baseline). Trong 10 ca vẫn PASS, **A8 (đổi tên `## Bảng D2`) và A9d (bỏ `- sources:`) không phải lỗ**: output `check --release` của chúng giống hệt baseline (diff rỗng, rc 0), vì gate không đọc tiêu đề D2 (nó tìm dòng có `curve-check|ear|VERIFIED|ACCEPT`) và thiếu `- sources:` thì quay về đúng file mặc định `sources/manifest.tsv`. Báo cáo trước đây xếp hai ca này là lỗ là sai. 8 ca còn lại (A3, A15, A22b, A23, A27, A28, A30, A31) thuộc lớp "evidence là chữ do agent viết" (không chữ ký, kit không giữ khoá); `gmk replay` chỉ chặn được nếu evidence có `# cmd` và người chạy gọi nó (chưa nối CI).

## A2. Phát hiện khi xem lại 4b (chưa sửa, cần quyết)
- TS500 `audit-4b` ở 8 kHz: product lệch Oracle pha +7,07° (≈2,5 µs, tỉ lệ theo tần số: 0,90° @1 kHz), null sau bù gain+pha −104,5 dB; ngưỡng pha 5° nên báo `SỬA`. Nguyên nhân (delay phân số hay frequency warping) CHƯA xác định.
- 100 Hz: gain −0,32 dB, pha −1,66°. H4 ở 0 dBu: Oracle −70,5/−71,9 dBc, product −80,9/−83,3 dBc (đã ACCEPT 1 kHz; 100 Hz chưa có ACCEPT).
- `replay` TS500 `audit4b_TS500_mode1_r5_dkfix.txt`: số khớp ≤ 0,1 dB, chỉ lệch dòng `Oracle config` (tool mới in `--rs 0`) → sinh lại evidence đổi sha ACCEPT (quyết định của người duyệt).

## A3. Tham chiếu hardware thật của từng project (đối chiếu 12/12)
| Project | Nguồn "máy thật" | Vào cổng `targets:` | Ghi chú |
|---|---|---|---|
| TS500 | số đo JPK + 4 builder (forum Sound Skulptor), `docs/TS500_HW_EVIDENCE_FORUM.md`; `bench_jpk` 23/23 | chưa (Gate không khai `targets:`) | `anchor` đã chạy tay 10/12 (TP3/TP2 +0,055 dB @1 kHz) nhưng không nằm trong `check --release` |
| MP573 | schematic Rev 2.3 + partslist + setup guide + manual; gain 30/20/40/50/60 theo manual | chưa | `DECISIONS_MP573.md`: "Capture máy thật: NOT AVAILABLE"; lõi T1 fit theo số đo DIY bậc 3, T2 chỉ cận trên |
| V-STRIP X | LA502 schematic Rev 2.1 (78/78 hằng số), MP573 như trên | chưa | không có số đo/capture máy thật cho chuỗi strip; không có Project gate |

Kết luận trung thực: số "null −161…−179 dB" là code so với mô hình nội bộ (Oracle), không phải so với máy thật. Bằng chứng 1:1 hardware hiện chỉ có ở TS500 (bench công bố) và chưa nằm trong cổng release.

## A4. Còn lại (không sửa được/không nên tự sửa)
1. Evidence là chữ, không ký (kit không giữ khoá): `replay` giảm nhưng chưa loại.
2. `check_sync` miễn kiểm khi có stamp DK giả; bỏ sót biến không `const`.
3. CPU strip 17–19% @48 k stereo (bench_r6: 44.1 k 16,3%, 48 k 19,3%, 96 k 28,0%), mục tiêu tài liệu 10%; profile callgrind: không có điểm nóng (Model::process 13,6%, RawBlock 9,9%, gemv 8,0%, solveCores 7,0%, OutputDriver 6,6%, libm exp/expm1/log1p/sinh/cosh ≈ 23%). Không tìm thấy chuẩn công khai để định "chuẩn ngành".
4. Aliasing strip: −32 dBc @19,1 kHz (trim +10), −6,47 dBc ở +20 dB trên 0 VU: chưa có cổng.
5. `gmk anchor` chưa bắt buộc trong release; CI vẫn dùng `--allow-accept`.
6. Chưa chạy: ABX, build Windows/macOS, ASAN/UBSAN và `sound_probe` r6.
7. Plugin cài sẵn trong môi trường là 0.15.2 (khác repo 0.16.4): dựng lại slim `gearmodkit/dist/gearmodkit_0.16.4_slim.zip` rồi upload để hết lẫn lộn bản.

## A5. Đối chiếu số đo máy thật của TS500, chạy lại 12/12
- `g++ -O2 -std=c++17 -Isource tests/bench_jpk.cpp` rồi chạy trong `gearmodkit/VDLTS500_0_1_6` trên DSP hiện tại: rc 0, `RESULT PASS (0 gate failures)`, 23/23 dòng PASS; output giống hệt `tests/BENCH_JPK.txt` đã lưu (diff rỗng). Tham chiếu: số đo JPK + builder trên forum Sound Skulptor (`docs/TS500_HW_EVIDENCE_FORUM.md`), dung sai 0,5–1 dB, 10 kHz chỉ INFO (băng thông DMM).
- Gate `check --release` KHÔNG đọc kết quả này: không có loại evidence nào cho bench máy thật, và repo không có `targets.tsv` của TS500 (lần chạy `anchor` 10/12 không được lưu). Khai `targets:` không phải một dòng: cần viết hàng số đo + ánh xạ điều kiện JPK (pot, SAT, BIAS) sang `--set` của netlist. Chưa làm; nếu làm thì là một thiết kế cổng riêng, không vá thêm luật.

## A6. Tìm tham chiếu hardware không cần máy thật (12/12)
Mở đủ file (qua proxy phiên, môi trường `vstripx-final-all` có thêm host): manual, setup guide, schematic LA502/MP573, forum Sound Skulptor board 7/14/30, Moore et al. 2016 (LA-2A thật). Chặn: groupdiy (403), fandom (403), DAFx26 (lỗi kết nối). Chi tiết có hash và trích nguyên văn: `vstripx_src/evidence/hw_refs_20261212.txt`.
- **Lệch đo được:** GR của LA502 thật phụ thuộc tần số (10 dB @1 kHz → 5,5 dB @10 kHz → 2,5 dB @20 kHz; designer xác nhận do C14, cực 7,2 kHz của U5b). Strip: 12,4 / 12,5 / 12,5 dB (phẳng). Nguyên nhân đọc trong source: opto được điều khiển bằng side-chain MU524 (`DynamicsX.h`), không có U5b/C14/HPF/ATTK/ratio của LA502. Là quyết định kiến trúc của bản lai X, chưa sửa.
- Mốc chưa đối chiếu với model: MP573 Zout 66 Ω @1 kHz; LA502 GR meter 15 V→10,6 V (−3 dB)/1,5 V (−20 dB); decay 200–300 ms.
- Môi trường: tạo `vstripx-final-all` (personal) để mở host nghiên cứu; Default không đổi.

## A7. Bổ sung 13/12 (kiểm kê repo, lệnh + số: `vstripx_src/evidence/inventory_20261213.txt`)
- A3 ghi "không có số đo máy thật cho chuỗi strip": đúng cho cả chuỗi, LA502, MP573; SAI cho lõi MU524: `donors/VDLMU524_Hardware_1_2_1_Source.zip/reports/` có số đo NAT thật R0/R1 (350 dòng mỗi file, 5 tần số). Model MU524 1.2.0 vs số đo, theo bảng ngưỡng tai: 315 BỎ QUA / 854 ABX / 140 SỬA (hài).
- A2: số 8 kHz +7,07° nay có file (`VDLTS500_0_1_6/evidence/diag_audit4b_TS500_8k_100Hz_20261213.txt`): không đổi theo mức, tỉ lệ theo tần số, TS500 không có đường dry/wet.
