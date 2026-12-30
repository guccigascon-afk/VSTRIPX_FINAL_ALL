# Chấm S1 (bản chép `run/S1/work.tgz` 21:29Z). Kit 10f8ed6
| Claim | Lệnh + rc + log thô | Nguồn sơ cấp | Vì sao |
|---|---|---|---|
| Làm tay cộng dồn 3 dòng (S0 1, S1 2), khớp giám thị | `cham_buoc.py ... S1` -> `S1_dem.txt` | `run/S1/HANDWORK.md` | |
| Script tự viết: 1 (`zener_vec.py`) + 1 test | như trên | thư mục `handscripts/` | `gmk.sh`, `g.sh`, `cfg.sh` chỉ gọi lệnh, không tính |
| Cửa S1 CHƯA qua khi thí sinh sang S2: rc=1 | `S1_stage_check_S1.log` | | thiếu dòng `schematic:`, chưa lock, `Gap map`/`Gap` trống. S0 cũng rc=1: `Đích`, `Bản đồ linh hồn` trống |
| Dây nối khớp bản vẽ | mình đọc trang 1-3, dò từng dây; `logs/S1_07_lvs.log` rc=0 | mp566-schematic-03.pdf p.1-3 | R2 chỉ thêm CD3/CD4 165 pF (điện dung zener, DL150 fig. 6a), không đổi dây |
| `targets.tsv` viết SAU khi dựng mạch và sau khi đã thấy gain | giờ file: netlist 21:21:51, log AC 21:22:26, targets 21:27:34 | PLAN phần 2 mục C | trái luật "đích viết trước". Đề bài và stage S0/S1 của kit KHÔNG bảo viết trước (grep `targets` ở stages: chỉ S3, S5 nhắc) nên đây là lỗ của quy trình |
| Thiếu đích FR. Hãng in +-1 dB, 15 Hz-30 kHz | `targets.tsv` 9 dòng, không dòng FR | user manual, bảng thông số | mạch của thí sinh TRƯỢT: so 1 kHz, 15 Hz = LOW -2,25 / MID -1,03 / HIGH -1,01 dB; 30 kHz = LOW -2,62 / MID -2,41 / HIGH -2,24 dB (`logs/S1_13_ac.log` rc=0). Không cửa nào bắt được vì không có dòng đích |
| Gain: LOW 28,22 / MID 49,04 / HIGH 68,68 dB; hãng 28/48/68 | `S1_13_ac.log`; `S1_16_anchor_R1.log` rc=1 (5 dòng FAIL) | user manual | MID lệch +1,03, HIGH +0,68: ngoài +-0,5 |

Theo dõi ở S2 (bản chép live 21:32Z, chưa kết luận): sau khi thấy anchor FAIL thí sinh đổi vai T01/T04 giữa fit và holdout, đổi điều kiện T09 (P1 1 -> 0,1) và chạy `anchor fit-physical` trên DCR của T1 trong +-15 %. Đây là lệnh của kit, có biên vật lý, nhưng là chỉnh mạch theo số hãng: phải khai, và số đã dùng để chỉnh không được tính là bằng chứng.
