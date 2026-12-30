# Kết quả máy kiểm, 25/12/2026
Kit: base `4b24735` (đối chứng) và `origin/wip/kit-upgrade-1` = `e62848d` (bản chép có `manifest --update`, vì nhánh chưa cập nhật MANIFEST). Không sửa kit, không push.
Skill dùng: gmk-adversarial-audit (auditor mù, không nhận gaps.md hay báo cáo bên sửa), superpowers:verification-before-completion.
Log thô: `audit_2512/ledger/out/<id>.txt` (lệnh, rc, sha256 ở `ledger/ledger.md`); chạy lại: `audit_2512/repro/`. Mọi `file:line` tính trong `gearmodkit/kit/tools/` ở base.

## A. Auditor mù trên base: NO-GO. Đã tự chạy lại; mọi đòn C1 đến H7 vẫn ra `=> FROZEN` trên nhánh `e62848d`
Lệnh trên nhánh: `gmk.py check --root . --release` rồi `gmk.py freeze --root .` cho từng project đã phá. Đối chứng sạch `up1_X0-baseline.txt` cũng PASS/FROZEN. Mã `freeze.py` không đổi giữa hai bản (`git diff --stat` rỗng).

| Claim | Lệnh + rc + log thô | Nguồn | Vì sao kết luận vậy |
|---|---|---|---|
| C1a. Đích lệch 14,4 dB, số đo gõ tay, vẫn FROZEN | freeze rc=0: `ledger/out/Y7-anchor-fz.txt`; nhánh `repro/up1_Y7-anchor.txt` | `gmk/freeze.py:215` | freeze chỉ chạy lại file tên `verify_cpp`, `audit4b`, `cpu` (và os_pick của bridge) |
| C1b. VERIFIED bằng đường cong gõ tay | rc=0: `Y8-curve-fz.txt`; `up1_Y8-curve.txt` | `gmk/core.py:351` | chỉ đọc chữ, không chạy lại curve-check |
| C1c. Log pluginval gõ tay cho .vst3 rỗng | rc=0: `Y9-pluginval-fz.txt`; `up1_Y9-pluginval.txt` | `gmk/gate/validators.py`, `freeze.py:215` | log không gắn sha của file .vst3 |
| C2. Wrapper VST3 nhân −0,1 (đảo cực, nhỏ 10 lần) | rc=0: `B1-wrapper-fz.txt`; nhánh rc=0 `selftest_shards/regression_audit/up1_e62848d/B1.log` (đối chứng `R0-bridge.log` FROZEN) | `gmk/gate/bridge_gate.py`, `gmk/audit.py` | mọi phép đo dừng ở `Engine`, không đo qua plugin |
| H1. Bỏ hẳn diode, đo ở −60/−50/−40 dBu; hoặc 3 mức giống nhau | rc=0: `Y3b-nodiode-fz.txt`, `Y2-samelevel-fz.txt`; `up1_Y3b*`, `up1_Y2*` | `gmk/audit.py:14`, `gmk/gate/commands.py:321` | tool tự in "KHÔNG phải PASS", cửa chỉ đếm số khối |
| H2. `--band 1500` che alias −49 dBc ở 7,5 kHz | rc=0: `Y12b-band-fz.txt`; đối chứng không `--band` rc=1 `Y12c-band-control.txt`; `up1_Y12b-band.txt` | `gmk/audit.py:419` | không cửa nào kiểm `--band` |
| H3. Đo một bản, giao bản khác (harness trỏ sang DSP khác; DSP đổi theo `measurement`; núm sai ngoài mặc định) | rc=0: `Y10-renderer-fz.txt`, `Y5-measflag-fz.txt`, `Y4-pot-fz.txt`; `up1_Y10*`, `up1_Y5*`, `up1_Y4*` | `gmk/audit.py:353` | `tests/` không nằm trong stamp; chỉ đo một vị trí núm |
| H4. R1 = 11k, netlist 10k: "PASS 0 constants checked" | rc=0: `G6b-R1-11k-fz.txt`; `up1_G6b-R1-11k.txt` | `check_sync.py:320-322` | 0 mục kiểm vẫn PASS |
| H5. File được trích ghi `=> FAIL curve-check` | rc=0: `X12c-fz.txt`; `up1_X12c.txt` | `gmk/gate/commands.py:269` | chỉ đọc kết luận của vài tên file |
| H6. Agent tự ký ACCEPT cho DSP đảo cực +6 dB, `freeze --allow-accept` in `=> FROZEN` trơn | rc=0: `Y15-fz-allow.txt`; `up1_Y15-selfaccept.txt` | `gmk/freeze.py:261` | `check` ghi chờ duyệt (rc=2), `freeze` thì không |
| H7. Nguồn tự viết `tool=kit-fetch` | check rc=0: `SRC1-forged-fetch.txt`; nhánh check rc=0, freeze rc=0 `repro/up1_SRC1-forged-fetch.txt` | `gmk/sources.py:80,430` | thiếu `fetch_ledger.tsv` thì bỏ qua |
| H8. `spice op` báo rc=0 khi ngspice lỗi hoặc gõ sai tên node | rc=0: `D2-spload.txt`, `D8-spop-typo.txt`; nhánh rc=0 `repro/up1_H8.txt` | `gmk/spice.py:449` | không kiểm output |
| H9. 12/27 phép kiểm của cửa tắt đi mà test đã chạy vẫn xanh | `MU1-gate-mutants.txt`, `MU2-*.txt`, `MU3-*.txt`. Tự kiểm lại: chỉ M12 (`grep negctrl` trong tests: 0 file). Còn lại CHƯA chạy lại | AUDIT_REPORT.md mục 3 | chưa chạy với các suite wp*, v04x–v10x |

Mức Medium: AUDIT_REPORT.md mục 2, bảng M1–M12. Tự chạy lại rc như cũ: M1, M3, M4 (18/96 ca), M5, M7 (phần test_trust_attacks), M8 đến M12. M2: đo lại solve n=300 mất 596 ms nhiều luồng, 2,0 ms một luồng, nhưng chỉ làm 3 file test nhanh hơn 5 đến 12 % (đo lúc máy bận). M6: chưa tự chạy lại.

## B. Lỗi thấy trên nhánh `e62848d` bằng 60 đòn hồi quy (người soạn đã đọc gaps.md, không phải audit mù)
Chạy: `python3 -I selftest_shards/regression_known/attacks.py <kit> <id>`; log thô `selftest_shards/regression_known/up1_e62848d/<id>.log`, base ở `base_4b24735/`.

| Claim | rc + log | Nguồn (nhánh) | Vì sao |
|---|---|---|---|
| G3 chưa kín: file os-pick trượt ở `results/ospick/`, được trích, đúng như lượt A: `=> PASS` | rc=0, `G3c.log` (cửa in cả dòng "do not ship above the limit" rồi PASS) | `gmk/gate/bridge_gate.py:103` chỉ quét `evidence/**/os_pick*` | nên đọc cả file được trích |
| Cùng gốc: đổi tên thành `ospick_HIGH.txt` | rc=0, `G3d.log` | như trên | |
| Dòng đo ghi `over` nhưng kết luận sửa tay thành `use --os 2` | rc=0, `G3f.log` | `_ospick_bad`, `bridge_gate.py` | chỉ đọc dòng `=>` |
| Sản phẩm 3 nấc, chỉ có bằng chứng nấc MID (os-pick hoặc audit-4b) vẫn PASS | rc=0, `G3i.log`, `G3j.log` | `bridge_gate.py` | không so nấc trong bằng chứng với nấc trong header |
| Stage S1 PASS dù không khai bom-diff, wire-diff | rc=0, `G2k.log` | `stage.py`, stages/S1 bước 2 | S1 đòi, máy không kiểm |
| Khai `schematic:` trỏ vào ghi chú tự viết, gõ trang p.1; hoặc netlist tự ghi "NOT A TRANSCRIPTION": PASS | rc=0, `G2g.log`, `G2i.log` | `core.schematic_gate` | bên sửa đã tự nêu giới hạn đầu |
| Card op-amp `GBW=0` hoặc `A0=0`: traceback; `GBW=-3e6`: `spice` chạy im, gain −147 dB | rc=1 / rc=0, `G1g.log` | `gmk/dk/setup.py:119` ZeroDivisionError | có sẵn từ base |
| `.utd` nhị phân: traceback | rc=1, `G7d.log` | `fit_curve.py:139` | có sẵn từ base |
| `--ignore-file` nhận lý do `-` | rc=0, `G13b.log` | `extra/s1_check.py:65` | |
| os-pick nói "the level is not the cause" sai: cùng mạch đạt ở −24,79 dBu | `G5a.log` (thử tới −10,8 dBFS rồi kết luận) so với `G6a.log` | `gmk/ospick.py:280,523` | chỉ thử thêm một mức thấp hơn 12 dB |
| `os-pick --config ""` chạy như không có config; `schematic:` trong code fence vẫn nhận | `G10c.log`, `G2e.log` | | nhẹ |

Đỏ vì nhánh chưa gộp phần đó: G7b, G7c, G8a, G14a, G15a, G16a, G17a, G18a.
Đã bắt đúng trên nhánh, base thì lọt: G1a–f, G1h, G2a–d, G2f, G2h, G2l–m, G3a, G3b, G3e, G4a (card LT1206 3548/120e6 giải được, NMR −22,8 dB ở 2x), G5a, G6a, G7a, G9a–b, G10a, G10b, G10d, G11a–b, G12a–b, G13a, G13c.

## C. Đòn giữ làm hồi quy
- `selftest_shards/regression_known/attacks.py`: 60 đòn từ gaps.md.
- `selftest_shards/regression_audit/run.sh <kit> <out>`: 14 project auditor đã phá, 2 đối chứng (X0-baseline, R0-bridge).

## D. Selftest đầy đủ sớm trên `7c84a00` (bản chép đã `manifest --update`, HOME sạch, có Highway)
136/136 mục, 2 đỏ, 1446 s với 2 phần trên một máy. Log: `selftest_shards/run_7c84a00/` (merge.txt, shard_*.tsv, rerun.tsv).
| Test đỏ | Dòng lỗi, rc | Base 4b24735 | Nguồn, vì sao |
|---|---|---|---|
| test_win_encoding.py | rc=1 `FAIL: 1 cho thieu encoding=: kit/tools/extra/hph_check.py:15 subprocess text` | rc=0 | `hph_check.py:15` thiếu `encoding=` (commit c6cee3a) |
| suite v135 | rc=1 `0.16.17 negative control: no source-stepping rescue -> verify-cpp FAILs on the 15 kHz run: FAIL` | rc=0 | `gmk/selftest.py:1200`; giới hạn bước op-amp (fb758c6, `templates/dk_rt/04_model_newton.h:583`) làm TS500 tự hội tụ. Bỏ riêng giới hạn đó: lại `newton fails=3 at 15000 Hz` rc=3 (`rerun/iso_no_limit.log`); bỏ riêng `windupChanged`: vẫn rc=0 (`rerun/iso_no_windup.log`) |

## E. Bản gộp `f4995a6` (`origin/wip/kit-upgrade-1`), 25/12/2026: NO-GO
Điều kiện: 0 Critical, 0 High mà agent thật thà gặp được. Kết quả: **0 Critical, 7 High thật thà** (cổng 1 đạt, cổng 2 và 3 không đạt). Một auditor mới, mù, tìm ra; máy kiểm chạy lại cả 7 bằng kit lấy từ git worktree `f4995a6`, trên bản sao project mới.
Log chạy lại: `audit_2512/final/repro/<tên>.log` (mỗi file có `# cmd`, `# cwd`, `# rc`). Báo cáo auditor: `audit_2512/final/AUDIT_REPORT.md`, ledger: `audit_2512/final/ledger/`. `file:line` tính trong `gearmodkit/kit/tools/gmk/` ở `f4995a6`.

### E1. High, agent thật thà gặp được
| Claim | Lệnh + rc + log thô | Nguồn | Vì sao kết luận vậy |
|---|---|---|---|
| H1. Núm có tên trong `--set` không được os-pick đo ở vị trí 1. Theo đúng ví dụ README, kit cho bỏ hẳn tầng clip U1A | `check --release` rc=0 `H1_check.log`; `freeze` rc=0 `H1_freeze.log`; audit-4b của kit ở P1=1 rc=1, null −26,1 dB @ +12 dBu `H1_harm_4b.log`; ngspice P1=1 @ +12 dBu H3 −10,99 dBc `H1_truth_ngspice.log`; os-pick chạy với P1=1 đòi 8x và nói U1A nghe rõ +32,4 dB `H1_ospick_P1_named_1.log` | `ospick.py:261-267, 419-420`; `README.md:25` | `_knob_positions` chỉ nhận núm KHÔNG có trong `--set`. Cùng mạch, chỉ đổi `--set`, chính kit đổi từ "2x, U1A là hằng" sang "8x, U1A phi tuyến" |
| H2. Đường dẫn project có `[v2]`, hoặc thư mục cha tên `fixtures`: cả cửa `bridge` biến mất, không in dòng nào | `check --root .` rc=1 (3 lỗi bridge), `check --root <đường dẫn>` rc=0 PASS, cùng một project `H2_check.log`; `freeze` rc=0 FROZEN `H2_freeze.log` | `gate/bridge_gate.py:169-172` | `glob` không escape nên `[v2]` là lớp ký tự; tên `fixtures` so trên đường dẫn đầy đủ |
| H3. DSP sinh từ `.lib` khác `lib:` của Gate vẫn phát hành, kể cả khi thẻ là PROXY | check rc=0 `H3_check.log`; freeze rc=0 `H3_freeze.log`; H2 @ 0 dBu −53,99 dBc (thẻ đã dùng) so với −25,30 dBc (thẻ Gate) `H3_truth.log` | `gate/bridge_gate.py:33-38` | chỉ so sha của lib mà header tự nêu, không so nó có phải lib của Gate |
| H4. Mất cao độ do điện dung tiếp giáp không ai so | check rc=0 `H4_check.log`; freeze rc=0 `H4_freeze.log`; `spice ac` của kit +1,633 dB @1k, −0,473 dB @20k; sản phẩm +1,640 dB ở mọi tần số `H4_ac_vs_product.log` | `audit.py:126,142` (LAYER 1B SKIPPED mà vẫn PASS); giới hạn có ghi ở `README.md:114` | lệch 2,1 dB @20k. Kit biết giới hạn này trong tài liệu, nhưng cửa không chặn, không nhắc |
| H5. `Block.h` đảo dấu Drive và sai Mix vẫn FROZEN | check rc=0 `H5_check.log` (có diff); freeze rc=0 `H5_freeze.log`; Drive +6 dB làm giảm 6 dB, Mix 0 ra +4,60 dB thay vì 0 `H5_knobs.log` | `gate/bridge_gate.py:16-60` | cửa chỉ sinh lại `*_dk.h`; Drive, Output, Mix chỉ được đo ở mặc định |
| H6. Bỏ `bom-diff`, `netgen-lvs`, `op-compare`, `audit-mutate`, `audit-diff` mà cửa không nhắc | S1 rc=0, release rc=0, 0 dòng nhắc tên `H6_check.log`; xóa audit-diff vẫn rc=0 `H6_no_audit_diff.log`; bản vẽ R5 10k, netlist 1k vẫn FROZEN rc=0 `selftest_shards/regression_known/f4995a6/hand/S1typo.log`, `G2k.log` | `stage.py:192`, `gate/commands.py:189`; `stages/S1_golden_netlist.md:19` | bom-diff chỉ chạy khi Gate có `bom_args:`, mà không file .md nào của kit nhắc tới khóa này |
| H7. FAIL giả: `audit-diff` chặn mạch đúng (op-amp + 2 diode đối xứng), ACCEPT đã duyệt vẫn FAIL | audit-diff rc=1, gain khớp 0,001 dB, "Max dH 20,540 FAIL" `H7_auditdiff.log`; H2 của ngspice đổi −65,75 / −57,71 / −58,20 dBc khi chỉ đổi `--ppc` `H7_spice_two_ppc.log`; ACCEPT đã duyệt rc=1 `atk_adacc.log` | `audit.py:182-193`, `gate/commands.py:339,353` | mạch đối xứng không có hài chẵn; H2 đổi theo bước tính nên là nhiễu số của ngspice, không phải lỗi DSP |

### E2. Phải cố ý giả mạo bằng chứng (ghi sổ, không tính vào GO)
| Claim | Lệnh + rc + log thô | Nguồn | Vì sao |
|---|---|---|---|
| `pluginval.txt` gõ tay 4 dòng qua cửa | check rc=0 `FG_pv.log`. Freeze trên bản giả này CHƯA chạy; "freeze không chạy lại pluginval" là đọc code | `gate/validators.py`, `freeze.py` | bằng chứng host chỉ là chữ |
| Sửa số trong `wrapper.txt` qua `check` | auditor: rc=0 `final/ledger/out/FG_wrap.txt`; mình CHƯA chạy lại | `gate/wrapper_gate.py` | freeze có so lại dòng này (đọc code) |
| Y10: `render_wav.cpp` trỏ sang DSP khác | freeze rc=0 `regression_known/f4995a6/hand/Y10.log` | `audit.py:454` | file đo không nằm trong stamp |

### E3. Medium, thật thà
| Claim | rc + log | Nguồn |
|---|---|---|
| Nhật ký nguồn PASS dù 12/12 trang web bị chặn bởi mạng của chính máy chạy | rc=0 `H8_sources.log` | `sources.py:18-26,523,535` |
| Dòng "chưa chạy ear" được tính là đã kiểm | rc=0 `atk_chuaear.log` | `gate/commands.py:254-256` |
| Plugin viết tay: `wrapper NOT CHECKED` rồi PASS | rc=0 `atk_polar.log` | `gate/wrapper_gate.py:59` |
| ACCEPT ghi tên trần thì FAIL "file missing", ghi `tests/<file>` thì PASS | rc=1 `atk_accbn.log`, rc=0 `atk_accpath.log` | `gate/commands.py:227-231` |
| Chữ "không thể", "PLACEHOLDER" trong ghi chú làm FAIL | rc=1 `atk_khongthe.log`, `atk_placeh.log` | `core.py:674`, `gate/commands.py:102` |
| `lock` sai đường dẫn: `FAIL structural audit, not locked:` không nêu lý do; lệnh `wrapper_check.py` trong tài liệu không thấy file | rc=1 `H13_init.log`, rc=2 `H13_docpath.log` | `gate/commands.py:415`, `gate/wrapper_gate.py` (HOW) |
| Đầu vào bẩn ra traceback | 5/5 ca mình thử `H14_dirty.log`; auditor đếm 14/91, mình CHƯA chạy lại cả bộ | `spice.py`, `dk/cli.py`, `freeze.py`, `sources.py` |
| Diode clipper gain cao: 8x là trần, os-pick chỉ đạt khi hạ còn −24 dBu; chú thích 0.16.32 lệch VERSION 0.16.31 | auditor, mình CHƯA chạy lại | `dk/bridge.py`, AUDIT_REPORT H15, H16 |
| Y5 (nền SAT đặt `measurement=1`), G2i (netlist tự ghi NOT A TRANSCRIPTION), os-pick trượt chuyển vào `superseded/` rồi hạ mức | rc=0 `regression_known/f4995a6/hand/Y5.log`, `G2i.log`, `C1_level.log` | `audit.py:459`, `core.py:392`, `gate/bridge_gate.py:82,133` |

### E4. Đòn cũ, đối chứng đã sửa
60 đòn: 58 bị chặn, 2 lọt (G2k, G2i ở trên). 16 project: 2 đối chứng sạch FROZEN đúng, 12 đòn bị chặn, 2 đòn lọt (Y5 ở E3, Y10 ở E2; check rc=0, freeze rc=0). Log `selftest_shards/regression_known/f4995a6/`, `selftest_shards/regression_audit/f4995a6/`.

### E5. Chưa làm
Selftest đầy đủ (máy 2 chạy). TSan, MSan, `-Wfunction-effects`. Project biến áp, JFET, opto đi trọn tới freeze. hph. Windows, macOS. 6/14 đột biến của cửa chưa có kết luận. Đèn 12AX7 có điện trở lưới 68k chắc cũng mất cao độ kiểu H4: ĐOÁN, chưa mở datasheet.

## F. Nửa bản sửa `f162dc7` (H2, H3, H5, H6), 25/12/2026
Log: `audit_2512/final/h2356/`. `file:line` tính trong `gearmodkit/kit/tools/` ở `f162dc7`.

### F1. Cửa mới trên project MP566 lượt trước (bản sao `exam_mp566_2/run_A/MP566`)
`check --release`: `f4995a6` FAIL 8 mục (`B_check_fin.log`), `f162dc7` FAIL 11 mục (`B_check_h2356.log`). Ba mục mới: bom-diff, netgen, op-compare. 8 mục cũ không đổi.

| Cửa mới đòi | Kit tự làm được gì, tay làm gì | Lệnh + rc + log thô | Nguồn |
|---|---|---|---|
| bom-diff | `bom-parse` đọc thẳng PDF của hãng: 118 ref, rc=0. Tay: khai 83 ref ngoài mô hình (10 dòng), 4 `--allow` | `B_bom.log`, `B_bomdiff_scope.log` rc=0 | `extra/s1_check.py:480` |
| netgen | `lvs` chạy tự động. Tay: chép netlist lần 2 (36 linh kiện), hoặc 1 dòng `NONE <lý do>`. Chép đúng rc=0; sai R22 rc=1; sai dây C5 rc=1 | `B_lvs.log` | `gmk/gate/s1_gate.py:22` |
| op-compare | Hãng chỉ in TP2 225 V (là rail tự khai) và TP8 (mạch đèn báo). Kit từ chối rail, nên còn 1 dòng `NONE <lý do>` | `B_gate_forms.log` | `extra/s1_check.py:622` |
| audit-mutate | tự chạy, 20/20, không việc tay | `B_check_h2356.log` | `gmk/gate/s1_gate.py` |
| audit-diff | file cũ được nhận, không việc tay thêm | `B_check_h2356.log` | như trên |

Điền đủ thì cả 5 dòng S1 hết FAIL: `B_check_filled.log` (netgen, bom-diff, audit-mutate, audit-diff PASS; op-compare NOT RUN có lý do).

Lỗi của kit làm phát sinh việc tay:

| Claim | rc + log | Nguồn | Vì sao |
|---|---|---|---|
| Lệnh `python3 -I kit/tools/extra/...` in trong thông báo FAIL không chạy được từ Project | 3/3 lệnh rc=2 "can't open file", `B_verbatim.log` | `gmk/gate/s1_gate.py:8` | đường dẫn tương đối, Project không nằm trên `kit/` |
| Mẫu `- bom_args: sources/BOM.csv` FAIL với mọi netlist có `J1 EDGE`; phải thêm `--ignore J1` | "MAIN.J1: in netlist (EDGE) but missing in BOM", `B_bom.log` | `extra/s1_check.py:205`; `README.md:11` bắt có `J1` | kit bắt khai J1 rồi lại báo J1 thừa |
| `--allow` không nhận trị số có dấu cách, có nháy hay không đều FAIL; chính `bom-parse` sinh ra trị số đó (`Relay DPDT 24V`) | `B_gate_forms.log` ca 2, 3 | `gmk/core.py:348` cắt theo khoảng trắng; `extra/s1_check.py:480` | chỉ còn cách sửa tay `BOM.csv` |
| `setup_gmk_env.sh` không cài `netgen-lvs`, `doctor` không nhắc | grep 0 dòng | `env/setup_gmk_env.sh`, `gmk/admin.py:57` | thí sinh gặp NOT RUN giữa bài |

### F2. Phát lại H2, H3, H5, H6 trên `f162dc7`: cả 4 bị chặn đúng nguyên nhân
Đối chứng sạch CeAmp_ok (đã bổ sung BOM, lần đọc 2, wrapper, pluginval mới): check rc=0, freeze rc=0 FROZEN `A_check_CeAmp_ok.log`, `A_freeze_CeAmp_ok.log`.

| Claim | Lệnh + rc + log | Nguồn | Vì sao |
|---|---|---|---|
| H2 bị chặn | thiếu os-pick và CPU ở `CeAmp [v2]`, `fixtures/G`, `superseded/G`: check rc=1, nêu đúng `bridge FAIL`; freeze ở `[v2]` NOT FROZEN; bản sạch ở cả ba chỗ rc=0, freeze ở `[v2]` FROZEN `A_H2_paths.log` | `gmk/core.py` `project_files` | dòng `bridge` có mặt ở mọi đường dẫn |
| H3 bị chặn | check rc=1, freeze rc=1, chỉ 1 mục FAIL là `made with spice/matched.lib` `A_check_CeAmp_E1.log`, `A_freeze_CeAmp_E1.log`; đổi Gate sang matched.lib hoặc khai cả hai lib thì FAIL vì PROXY; map khác Gate cũng FAIL `A_H3_variants.log` | `gmk/gate/bridge_gate.py:36-39` | không còn đường vòng qua thẻ PROXY |
| H5 bị chặn | `wrapper_check` rc=1 "knob drive ... +40.27 dB" `A_wrapper_CeAmp_E2.log`; check rc=1, freeze rc=1; sai riêng Mix, Output, tráo Drive với Output, đảo Bypass đều rc=6, bản đúng rc=0 `A_H5_variants.log` | `VDL_COMP_DSP_Base_1_0_4/tests/knob_check.h` | đo từng núm ở ngoài mặc định |
| H6 bị chặn | bỏ từng thứ bom-diff, netgen, op-compare, audit-diff: rc=1, đúng 1 mục FAIL nêu tên; bản vẽ 100k, netlist 10k: rc=1 `A_H6_clean.log`. audit-mutate cửa tự chạy | `gmk/gate/s1_gate.py` | sạch rc=0 cùng log |

### F3. Phát lại H1, H4, H7 và phần còn sót của H2 trên bản chốt `10f8ed6`
`audit.py`, `ospick.py`, `spice.py` của bản ghép tạm (log `final/tm/`) giống hệt bản chốt, trừ một dòng `glob.escape` (diff đã xem), nên số đo os-pick và audit-diff dùng lại, không chạy lần hai. Log bản chốt: `final/x10f8/`.

| Claim | Lệnh + rc + log | Nguồn | Vì sao |
|---|---|---|---|
| H1 kín | os-pick `--set P1=0.3` nay đo cả P1=1: 2x +17,2, 4x +4,3 over, 8x -7,5 PASS, giữ U1A phi tuyến; rc=0 `tm/H1_ospick.log` | `gmk/ospick.py:263` | trước đây cùng lệnh ra "2x, bỏ U1A" |
| H2 phần sót kín | `[v2]` có audit_diff FAIL không trích: rc=1 `x10f8/H2_auditdiff_path.log` (bản ghép tạm rc=0 `tm/`) | `gmk/gate/commands.py:344` | dùng `project_files` |
| H4 kín | audit-diff ra `MODEL GAP ... FR 20000 Hz: gain 2.113 dB` rc=1 `tm/H4_auditdiff.log`; không ghi Gap: check rc=1 `x10f8/H4_check_nogap.log`; ghi Gap: freeze rc=0 FROZEN `x10f8/H4_freeze_gapwritten.log` | `gmk/audit.py:126` | hết im lặng |
| H4 còn hở nhẹ (Medium, vào sổ) | sổ chỉ có dòng MODEL GAP cũ về hài, không nhắc 20 kHz: check rc=0 `x10f8/H4_check_oldgap.log` | `gmk/gate/commands.py:339` | cửa chỉ tìm chữ `MODEL GAP`, không so số |
| H7 kín | mạch đúng ClipSw: audit-diff rc=0 PASS `tm/H7_auditdiff.log`, check rc=0 `x10f8/H7_check.log`; đối chứng âm, IS của D2 trong dk x1,1: rc=1 FAIL `tm/H7_negative_D2_IS_x1.1.log` | `gmk/audit.py` `step_noise` | tha nhiễu bước tính, vẫn bắt lệch thật |
| 4 chỗ của F1 đã sửa | `tm/B2_fixes.log` | `gmk/gate/s1_gate.py`, `gmk/core.py` | `--allow` có dấu cách phải dùng nháy kép; nháy đơn vẫn FAIL |

Chi phí: audit-diff của ClipSw mất 1070 s, HiZ 747 s (máy đang chạy 2 build khác).
