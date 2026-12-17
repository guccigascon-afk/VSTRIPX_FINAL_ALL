# STATE — Gear Mod Kit 0.16.27 (17/12/2026) — file kế hoạch DUY NHẤT; tin file này hơn chat
Bản cũ nguyên văn: `docs/archive/STATE_until_20261217.md`. Trạng thái: **kit chạy được, CHƯA hết cỡ ở cả tiếng lẫn CPU.** Plan dưới đã được kiểm bằng số; làm khi Thang giao.

## 1. Đích (lời Thang 17/12)
Một kit, nhiều gear, không có máy thật. Sản phẩm ngang các hãng đầu ngành ở hai mặt:
1. **Tiếng:** giống hardware tới mức có bắt agent làm gì thêm cũng không giống hơn được nữa. Không có bench thì tìm bench trên mạng, bench của máy lân cận, hoặc suy luận có căn cứ. Cấm bỏ cuộc. Tự động hoá để agent và nhân viên ít việc nhất.
2. **CPU:** thấp nhất có thể, phẳng, không nhảy theo tiếng; giảm thêm một nấc là tai nghe ra.

## 2. "Hết cỡ" đo bằng gì (máy chấm, không chấm bằng lời)
**Tiếng.** Không có máy thật và **không bao giờ lấy số đo máy thật làm điều kiện phát hành** (Thang 08/12, 14/12). Mỗi khối trong Bản đồ linh hồn lấy dữ liệu từ bậc cao nhất có trên mạng: bench đúng máy → cùng model → clone → máy lân cận chung khối → capture công khai → datasheet + vật lý mạch → spec hãng. Không có bậc trên thì dùng bậc dưới và đi tiếp, ghi rõ đang đứng ở bậc nào.
Dừng tìm khi mọi dòng `sources plan` đã đóng (đã mở, không có, hoặc bị chặn cả ở browser) và hai vòng truy vấn liên tiếp không ra đầu mối mới.

**CPU.** Đạt khi: (1) chậm nhất / nhanh nhất ≤ 1,10 từ im lặng tới clip và 15 kHz; (2) NMR ≤ 0 dB ở mọi mức và mọi vị trí núm; (3) hạ riêng từng núm chi phí xuống một nấc (oversampling, số trục, độ mịn bảng, số linh kiện phi tuyến) thì nấc đó FAIL. (3) là bằng chứng "không giảm thêm được".

## 3. Hiện trạng (kiểm 17/12, có lệnh)
| # | Sự thật | Bằng chứng |
|---|---|---|
| S1 | PASS chứng minh khớp netlist, không chứng minh khớp máy thật; đây là giới hạn phải nói rõ, không phải lỗi gate | `kit/tools/gmk/gate.py:727` |
| S2 | Một lớp nguồn chỉ cần mở MỘT trang là qua. TS500 PASS trong khi `sources plan` còn 24/33 dòng TODO | `sources.py` `_sources_audit`; `gmk.py sources plan --root VDLTS500_0_1_6` |
| S3 | Số hoá đồ thị không cần tool mới: skill `pdf-reading` xuất trang PDF thành ảnh, agent đọc ảnh, ghi CSV, rồi `fit_curve.py` / `ear` có sẵn | `S0_init.md`, `S1` hiện không nhắc tới các skill này |
| S5 | Số hài máy thật CÓ trong kho nhưng không nằm trong `targets.tsv`: TS500 bypass H3 ≈ −60 dBc và SAT của 5 máy; MU524 capture 70 mức. TS500 neo 5 dòng đáp tuyến, MP573 neo 14 dòng DC | `VDLTS500_0_1_6/docs/TS500_HW_EVIDENCE_FORUM.md`; `donors/VDLMU524…zip` `reports/` |
| C1 | CPU nhảy theo tiếng: lõi preamp 7 transistor 756–10 417 ns/mẫu | `evidence/table_engine_20261217/results.txt` |
| C2 | Bản thử tra bảng: cùng mạch 118–133 ns, phẳng, dưới ngưỡng NMR, cả với tín hiệu lạ. JFET DI và 12AX7 cũng đạt | cùng file |
| C3 | MP573 cần khoảng 5 trục nên bảng trượt. Mạng nhỏ 48+32 nút, học từ solver của kit: 447–499 ns phẳng; đạt hết 10 tín hiệu ở +4 và +18 dBu; ở +24 dBu (clip sâu) đạt 4/5 tín hiệu nhạc, "solo" vượt +4 dB, sine và tín hiệu lạ vượt tới +13 dB | `evidence/table_engine_20261217/results_net.txt` |
| C4 | Mạng học ở một vị trí núm: đúng khi vặn P2 xuống 0,05, sai hẳn ở 0,5 và 0,9 (+18 dBu NMR +5…+34 dB), vì núm đẩy mạch vào vùng ngoài bài học | cùng file |
| C5 | Mạng KHÔNG thay bảng ở mọi mạch: preamp 18 cổng phân kỳ, JFET DI cỡ 16 nút vượt ngưỡng ở 6 tín hiệu lúc clip. Hai mạch này dùng bảng thì đạt | cùng file |
| C6 | Mạng chỉ phẳng chứ không nhẹ hơn ở mức thường: MP573 lúc yên Newton cũng chỉ 393–700 ns. Lợi là ca xấu nhất 2 650–2 980 → dưới 500 ns | cùng file |
| T1 | Tìm theo tên LINH KIỆN ra số méo thật, tìm theo tên máy thì không. "Carnhill VTB1148 THD" ra ngay luận văn Woods (THD+N theo tần số và mức) và bài ruffrecords (+16 dBm: 0,03 % ở 1 kHz, 0,16 % ở 20 Hz) [T]. Kho MP573 đã trích Woods từ 10/12 nhưng chỉ lấy DCR và đáp tuyến, bỏ phần méo | `mp573_gate/sources/manifest.tsv` S015 |

## 4. Các hãng làm gì (17/12)
Mức nguồn: [M] đã mở trang, [T] chỉ đọc trích đoạn từ máy tìm kiếm vì trang chặn tool; agent mới mở lại bằng browser trước khi dựa vào.
| Hãng | Cách làm | Dùng cho kit |
|---|---|---|
| Cytomic (The Glue, The Scream) | MNA + quasi-Newton, gộp sẵn phần tuyến tính [M, cytomic.com/faq/decisions]. Tác giả nhận Newton làm CPU tăng theo tần số và ratio, rồi chuyển sang solver CPU cố định [T, KVR p=6952988, t=235734 trang 207]. The Scream bản thường dùng bảng tính trước cho tầng vào/ra, tính lại khi đổi trị số [T, KVR t=477873 trang 95] | cùng xuất phát điểm, cùng bệnh, lối ra giống C2 |
| Universal Audio | % DSP cố định mỗi instance, bản chi tiết nặng hơn bản cũ nhiều lần [M, help.uaudio.com 215262223]; thuật toán không công bố | đích "phẳng" |
| Softube | chia schematic thành khối, tối ưu tay từng khối, chấm bằng nghe [M, Sound on Sound 2019] | chia khối |
| Brainworx | chỉ oversample đoạn cần, tính cho ca xấu nhất [T, Gearspace t=1020707 trang 278] | oversample theo khối |
| Waves | cần schematic, đo và nghe lặp nhiều vòng, rồi tối ưu code [T, Sound on Sound "How industry experts do it"] | vòng đo → sửa |
| Neural DSP, NAM | học từ máy thật, không cần mạch [T] | capture công khai làm nguồn dữ liệu |

Nghiên cứu: decomposition + bảng của Holters/Zölzer và Mačák (hsu-hh.de), mạng nhỏ thay solver (DAFx20in22 #13), ADAA bằng bảng (DAFx25 #30).

**Nguồn đo tìm thấy ngay trong lượt này** (chứng minh mạng còn nhiều): JLM Audio, méo 20 Hz của Neve 10468 và 5 biến áp thay thế, có số [M, jlmaudio.com/Neve transformer info]; luận văn Moore (Huddersfield) đo 1176, LA-2A, Fairchild 670, dbx165A [chặn bot, mở bằng browser]; bài đo 6 máy LA-2A [T]; ms-tas.com đo Neve 1081, Fairchild bằng APx515 [T]; Gearspace t=1106998 trang 6, đồ thị méo 3 module Colour của Bart HRK [T]; dataset SSL bus comp, DAFx25 và arXiv 2606.18573 [T]; tone3000 có nhiều capture Neve 1073, LA-2A [T].

Bẫy của capture neural: ESR 0,0001 nghĩa là năng lượng sai lệch chỉ thấp hơn tín hiệu khoảng 40 dB, nên hài yếu hơn khoảng −40 dBc từ capture không tin được. Dùng cho đáp tuyến, đường nén, hài mạnh. Đọc điều khoản của từng capture trước khi dùng.

## 5. PLAN (17/12 16 giờ, dựa trên số ở mục 3; đúng thứ tự)
**Luật cứng:** không thêm lệnh hay stage mới vào kit. Không bước nào cần Thang đo, nghe, build. Không tăng phiên bản, không nói "đóng băng" trước khi việc 3 đạt. Bước nào trượt điều kiện dừng thì báo số và dừng, không đắp thêm.

**Việc 0. Kiểm lại người trước (≤ 30 phút).** Trong thư mục nháp: `python3 -B <evidence>/table_engine_20261217/tab.py preamp 2 3 256`, `tab.py jfetdi 2 4 512`, `net_eval.py 0.12039 0.5`. Số phải khớp `results.txt`, `results_net.txt` (NMR ±1 dB; ns tuỳ máy, chỉ xét độ phẳng). Thêm ít nhất 2 tín hiệu tự nghĩ ra để tìm chỗ sai. Lệch thì dừng, báo.

**Việc 1. Tiếng: kit tự tìm theo linh kiện.**
- Sửa `_src_plan` trong `sources.py`: truy vấn sinh từ từng linh kiện trong Bản đồ linh hồn (biến áp, transistor, đèn, lõi, opto) kèm "THD / distortion / measurement", và máy khác dùng chung linh kiện đó. Bỏ rác: mã sổ (S009), tên test point (TP2), link JUCE/GitHub, tên máy khác tìm như datasheet.
- S0/S1: trang chặn thì mở bằng browser; đồ thị thì dùng skill `pdf-reading` xuất ảnh, đọc ra CSV, đưa vào `targets.tsv` hoặc `fit_curve.py`. Nguồn đã có trong manifest phải lấy hết loại số, không chỉ số đang cần (lỗi #127, T1).
- Xong khi: (a) plan TS500 không còn dòng rác; (b) plan MP573 tự dẫn tới Woods và ruffrecords; (c) méo biến áp ra của MP573 được so với hai nguồn đó, có số, lệch nghe ra thì sửa netlist/model theo quy trình sẵn có. Không gate nào đòi phải có bench.

**Việc 2. CPU phẳng.**
- Bộ chọn: ≤ 2 trục dùng bảng; nhiều hơn dùng mạng; cả hai trượt thì `os-pick` ghi FAIL và giữ Newton, nói rõ là không phẳng.
- 2a. MP573 trên nháp: cho mạng học cả dải núm P2 (thêm núm làm đầu vào) và mức clip. Đạt khi 5 tín hiệu nhạc NMR ≤ 0 ở +4/+18/+24 dBu tại P2 = 0,05/0,12/0,5/0,9, chậm nhất/nhanh nhất ≤ 1,10. Ngân sách: tối đa 3 lượt học. Trượt thì báo số, MP573 giữ Newton, đi tiếp 2b.
- 2b. JFET DI bằng bảng có thêm trục núm P1, cùng điều kiện. Một compressor có trạng thái nhớ (opto trong `fixtures/bridge_suite`).
- 2c. Đưa vào kit: `dk emit` sinh bảng/mạng thay lời giải trong plugin. Newton vẫn ở lại vì Oracle cần nó; chỉ xoá được các đường tắt CPU cũ của sản phẩm. Cần `torch` lúc tạo plugin cho mạch dùng mạng (không cần lúc chạy); hệ số phải học riêng cho từng sample rate nội bộ.
- Xong khi `os-pick` cho thấy hạ thêm một nấc là FAIL, và `audit-4b`, `verify-cpp`, pluginval PASS. Selftest đầy đủ một lần cho cả lô.

**Việc 3. Một gear mới đi trọn vòng** bằng gói slim, do phiên độc lập làm, không mở source kit. Xong khi có VST3 đạt mục 2. Chỉ khi đó mới lên phiên bản và gọi là đạt.

### Rủi ro đã biết
- Trang chặn tool (KVR, Gearspace, Huddersfield): mở bằng browser. Built-in browser phải bật ở tin đầu của chat mới; giữa chat không thêm được.
- Bảng phụ thuộc sample rate và núm nối vào khối phi tuyến: dựng ở `prepare()`, 0,01–0,5 s với mạch ≤ 2 trục. Mạng mất khoảng 25 phút học mỗi mạch trên 2 nhân.
- Ngang UAD về CPU là đích, hiện không có số so trực tiếp.
- Số CPU ở đây là lõi DSP trên VM, không so trực tiếp với 10 % của UAD. Chấm bằng độ phẳng và điều kiện (3).

### Việc treo, không chen vào plan
MP573: 2 dòng ACCEPT chờ Thang; nặng ở host 192k; `TR=800us` trong `mp573_gate/spice/models.lib`. B5: thiếu `search_log`. AB528 đang làm ở phiên khác. `kit/tools/download_wp1_sources.py` không ai gọi: xoá trong lô sửa kit đầu tiên. Project phụ: `docs/SECONDARY_PROJECTS.md`.

## 6. Luật làm việc (lời Thang)
- Kit đã gọi đóng băng ở 0.13.8 và 0.16.23, cả hai lần đều phải mở lại.
- Tiếng Việt, kết luận trước, ngắn. Việc đã làm kèm lệnh + số. Trước và sau mỗi việc tự hỏi: chắc chưa, tự kiểm chưa, có đáng không.
- Phương pháp: đọc nguồn đầy đủ, cân phương án, rồi mới đề xuất. Không đổi hướng giữa chừng khi chưa có số mới.
- TS500 (`VDLTS500_0_1_6`) đóng băng: chỉ kiểm, không sửa. `vstripx_src`: chỉ đồng bộ runtime; sửa khác phải hỏi. MP573 là mạch thử.
- Không có máy thật, không đòi đo máy thật, không biến nó thành gate. Skill có sẵn thì dùng, không viết lại thành tool. Không cổng nghe bằng một tai người; dùng ngưỡng tâm âm học.
- Không viết lại sha/bằng chứng bằng tay. Agent không ký ACCEPT.
- Không chạy lại test vô ích; không sửa thứ đang chạy tốt; không thêm file `.md` kế hoạch mới.

## 7. File nào để làm gì
| File | Dùng khi |
|---|---|
| `STATE.md` | đầu phiên: đích, hiện trạng, plan |
| `kit/AGENTS.md`, `kit/stages/` | luật và từng bước làm một gear |
| `docs/HANDOFF.md` | cách sửa và phát hành kit |
| `docs/AGENT_ERRORS.md` | trước khi nói "không có" hoặc "xong" |
| `docs/USER_PROMPTS.md` | lời gốc của Thang |
| `docs/CHANGELOG.md` | lịch sử phiên bản |
| `refs/soundskulptor/` | kho số Sound Skulptor; danh mục kho nguồn khác: `docs/archive/HET_CO_HANDOFF_20261214.md` mục 2 |
| `evidence/table_engine_20261217/` | bản thử tra bảng, chạy lại được |
