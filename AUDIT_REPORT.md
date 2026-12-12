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
