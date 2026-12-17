# STATE — Gear Mod Kit 0.16.27 (17/12/2026) — file kế hoạch DUY NHẤT; tin file này hơn chat
Bản cũ nguyên văn: `docs/archive/STATE_until_20261217.md`. Trạng thái: **kit chạy được, CHƯA hết cỡ ở cả tiếng lẫn CPU.** Plan dưới là đề xuất, Thang chưa duyệt; việc Thang giao agent mới là chạy từ bước 1 sau khi Thang nói "duyệt".

## 1. Đích (lời Thang 17/12)
Một kit, nhiều gear, không có máy thật. Sản phẩm ngang các hãng đầu ngành ở hai mặt:
1. **Tiếng:** giống hardware tới mức có bắt agent làm gì thêm cũng không giống hơn được nữa. Không có bench thì tìm bench trên mạng, bench của máy lân cận, hoặc suy luận có căn cứ. Cấm bỏ cuộc. Tự động hoá để agent và nhân viên ít việc nhất.
2. **CPU:** thấp nhất có thể, phẳng, không nhảy theo tiếng; giảm thêm một nấc là tai nghe ra.

## 2. "Hết cỡ" đo bằng gì (máy chấm, không chấm bằng lời)
**Tiếng.** Với mỗi khối trong Bản đồ linh hồn × mỗi phép đo (đáp tuyến; H2, H3 theo mức; méo ở 20–50 Hz; nén và thời gian nếu là comp) phải có một dòng trong `targets.tsv`, lấy từ bậc cao nhất tìm được:
| Bậc | Nguồn |
|---|---|
| A | bench đúng máy (designer, thợ sửa, builder) |
| B | bench đúng model, máy khác |
| C | clone cùng mạch |
| D | máy lân cận dùng chung khối: cùng biến áp, cùng transistor, cùng tầng |
| E | capture neural của máy thật (NAM trên tone3000), kit tự quét sine để đo |
| F | datasheet linh kiện + vật lý mạch |
| G | giới hạn trong spec hãng |

Được dừng tìm khi đủ cả bốn: mọi dòng `sources plan` đã đóng; hai vòng truy vấn liên tiếp không ra đầu mối mới; mọi ảnh/PDF có đồ thị đã số hoá; link trong trang đã mở đều đã theo. Ô nào chỉ có bậc D–G: lấy giá trị giữa dải của các nguồn, ghi dải lệch, đo xem dải đó có nghe ra không.

**CPU.** Đạt khi: (1) chậm nhất / nhanh nhất ≤ 1,10 từ im lặng tới clip và 15 kHz; (2) NMR ≤ 0 dB ở mọi mức và mọi vị trí núm; (3) hạ riêng từng núm chi phí xuống một nấc (oversampling, số trục, độ mịn bảng, số linh kiện phi tuyến) thì nấc đó FAIL. (3) là bằng chứng "không giảm thêm được".

## 3. Hiện trạng (kiểm 17/12, có lệnh)
| # | Sự thật | Bằng chứng |
|---|---|---|
| S1 | Release PASS dù không có số đo máy thật nào; chỉ in `UNANCHORED` | `kit/tools/gmk/gate.py:727` |
| S2 | Một lớp nguồn chỉ cần mở MỘT trang là qua. TS500 PASS trong khi `sources plan` còn 24/33 dòng TODO | `sources.py` `_sources_audit`; `gmk.py sources plan --root VDLTS500_0_1_6` |
| S3 | Kit không có công cụ số hoá đồ thị từ ảnh/PDF; chỉ có một script làm riêng cho 2N6488 | `evidence/extract_2n6488_vector.py` |
| S4 | Không có lớp tìm riêng cho luận văn/AES, bài đo của tạp chí, service manual, clone, capture neural | danh sách lớp trong `sources.py` |
| S5 | TS500 neo 5 dòng, toàn đáp tuyến; MP573 neo 14 dòng, toàn DC. **0 dòng hài từ máy thật** | hai file `targets.tsv` |
| C1 | CPU nhảy theo tiếng: lõi preamp 7 transistor 756–10 417 ns/mẫu | `evidence/table_engine_20261217/results.txt` |
| C2 | Bản thử tra bảng: cùng mạch 118–133 ns, phẳng, dưới ngưỡng NMR, cả với tín hiệu lạ. JFET DI và 12AX7 cũng đạt | cùng file |
| C3 | Bản thử KHÔNG đạt ở MP573 +24 dBu (NMR tới +23 dB). Núm P1 của JFET DI làm đổi bảng. Comp chưa thử | cùng file |

S1, S2 nghĩa là các chữ "PASS"/"FROZEN" trước nay chứng minh sản phẩm khớp netlist, không chứng minh khớp máy thật.

## 4. Các hãng làm gì (17/12)
Mức nguồn: [M] đã mở trang, [T] chỉ đọc trích đoạn từ máy tìm kiếm vì trang chặn tool; agent mới mở lại bằng browser trước khi dựa vào.
| Hãng | Cách làm | Dùng cho kit |
|---|---|---|
| Cytomic (The Glue, The Scream) | MNA + quasi-Newton, gộp sẵn phần tuyến tính [M, cytomic.com/faq/decisions]. Tác giả nhận Newton làm CPU tăng theo tần số và ratio, rồi chuyển sang solver CPU cố định [T, KVR p=6952988, t=235734 trang 207]. The Scream bản thường dùng bảng tính trước cho tầng vào/ra, tính lại khi đổi trị số [T, KVR t=477873 trang 95] | cùng xuất phát điểm, cùng bệnh, lối ra giống C2 |
| Universal Audio | % DSP cố định mỗi instance, bản chi tiết nặng hơn bản cũ nhiều lần [M, help.uaudio.com 215262223]; thuật toán không công bố | đích "phẳng" |
| Softube | chia schematic thành khối, tối ưu tay từng khối, chấm bằng nghe [M, Sound on Sound 2019] | chia khối |
| Brainworx | chỉ oversample đoạn cần, tính cho ca xấu nhất [T, Gearspace t=1020707 trang 278] | oversample theo khối |
| Waves | cần schematic, đo và nghe lặp nhiều vòng, rồi tối ưu code [T, Sound on Sound "How industry experts do it"] | vòng đo → sửa |
| Neural DSP, NAM | học từ máy thật, không cần mạch [T] | nguồn dữ liệu bậc E |

Nghiên cứu: decomposition + bảng của Holters/Zölzer và Mačák (hsu-hh.de), mạng nhỏ thay solver (DAFx20in22 #13), ADAA bằng bảng (DAFx25 #30).

**Nguồn đo tìm thấy ngay trong lượt này** (chứng minh mạng còn nhiều): JLM Audio, méo 20 Hz của Neve 10468 và 5 biến áp thay thế, có số [M, jlmaudio.com/Neve transformer info]; luận văn Moore (Huddersfield) đo 1176, LA-2A, Fairchild 670, dbx165A [chặn bot, mở bằng browser]; bài đo 6 máy LA-2A [T]; ms-tas.com đo Neve 1081, Fairchild bằng APx515 [T]; Gearspace t=1106998 trang 6, đồ thị méo 3 module Colour của Bart HRK [T]; dataset SSL bus comp, DAFx25 và arXiv 2606.18573 [T]; tone3000 có nhiều capture Neve 1073, LA-2A [T].

Bẫy của bậc E: ESR 0,0001 nghĩa là năng lượng sai lệch chỉ thấp hơn tín hiệu khoảng 40 dB, nên hài yếu hơn khoảng −40 dBc từ capture không tin được. Dùng cho đáp tuyến, đường nén, hài mạnh. Đọc điều khoản của từng capture trước khi dùng.

## 5. PLAN (một danh sách, đúng thứ tự, xong bước này mới sang bước sau)
**Tiếng trước, CPU sau. Mỗi bước có điều kiện dừng. Selftest đầy đủ chạy một lần cho mỗi lô sửa kit.**
1. **`gmk digitize`:** ảnh đồ thị hoặc PDF vector → CSV (trục log/dB, nhiều đường màu). Xong khi dựng lại đồ thị biết trước đáp số lệch ≤ 0,3 dB, và số hoá được một đồ thị đo thật trên mạng.
2. **`gmk capture-meter`:** đọc file `.nam` hoặc cặp WAV, tự quét ra đáp tuyến, H2–H7 theo mức, đường nén, kèm sàn tin cậy. Xong khi đo một mạng học từ mạch của chính kit ra đúng số của mạch đó, trong sàn đã ghi.
3. **Planner vét cạn:** thêm lớp luận văn/AES, tạp chí, service manual, clone, linh kiện dùng chung, capture, video; tự sinh truy vấn từ từng linh kiện linh hồn, nhiều ngôn ngữ; tự theo link và ảnh. Xong khi chạy cho máy có đáp án sẵn mà ra đúng: bài bench TS500 của JPK và bài đo 3 module Colour.
4. **Gate tiếng:** release đòi bảng ở mục 2 đủ ô và đủ bốn điều kiện dừng; đóng S1, S2. Xong khi TS500 hiện tại bị gate mới chỉ ra đúng các ô còn trống, và một project điền số bịa bị FAIL. (TS500 là bài kiểm, không sửa sản phẩm.)
5. **Engine CPU phẳng trên MP573 clip:** so ba cách trên cùng phép đo: chia tầng; mạng nhỏ thay bảng 4 trục; bảng + đúng một bước sửa. Chọn bằng số. Cả ba trượt thì ghi số, giữ solver hiện tại cho loại mạch đó và báo Thang trước khi đi tiếp.
6. **Núm và compressor:** thêm trục núm (JFET DI P1); một comp opto/FET/VCA, có nhớ trạng thái sidechain.
7. **Đưa engine vào kit:** chỉ thay phần chạy trong plugin. Giữ netlist, Oracle, ngspice, NMR, base plugin. `os-pick` tự tìm cấu hình nhẹ nhất và chứng minh điều kiện (3); gate chấm độ phẳng.
8. **Gear mới trọn vòng bằng gói slim, phiên độc lập:** netlist → VST3 chạy trên Windows, đạt mục 2 cả tiếng lẫn CPU, không mở source kit.
9. **So với UAD trên máy Thang:** cùng DAW, cùng buffer. Việc duy nhất cần Thang.

**1.0 = bước 1–9 đạt.** Không gọi "xong", "đóng băng" trước đó.

### Rủi ro đã biết
- Trang chặn tool (KVR, Gearspace, Huddersfield): mở bằng browser. Built-in browser phải bật ở tin đầu của chat mới; giữa chat không thêm được.
- Bảng phụ thuộc sample rate và núm nối vào khối phi tuyến: dựng ở `prepare()`, mất 0,01–1,6 s tuỳ mạch.
- Số CPU ở đây là lõi DSP trên VM, không so trực tiếp với 10 % của UAD.

### Việc treo, không chen vào plan
MP573: 2 dòng ACCEPT chờ Thang; nặng ở host 192k; `TR=800us` trong `mp573_gate/spice/models.lib`. B5: thiếu `search_log`. AB528 đang làm ở phiên khác. `kit/tools/download_wp1_sources.py` không ai gọi: xoá trong lô sửa kit đầu tiên. Project phụ: `docs/SECONDARY_PROJECTS.md`.

## 6. Luật làm việc (lời Thang)
- Tiếng Việt, kết luận trước, ngắn. Việc đã làm kèm lệnh + số. Trước và sau mỗi việc tự hỏi: chắc chưa, tự kiểm chưa, có đáng không.
- Phương pháp: đọc nguồn đầy đủ, cân phương án, rồi mới đề xuất. Không đổi hướng giữa chừng khi chưa có số mới.
- TS500 (`VDLTS500_0_1_6`) đóng băng: chỉ kiểm, không sửa. `vstripx_src`: chỉ đồng bộ runtime; sửa khác phải hỏi. MP573 là mạch thử.
- Không có máy thật, không đòi đo máy thật. Không cổng nghe bằng một tai người; dùng ngưỡng tâm âm học.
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
