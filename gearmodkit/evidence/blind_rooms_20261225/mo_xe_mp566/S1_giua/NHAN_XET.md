# Chấm giữa bước S1, bản chép `run/live/work.tgz` lúc 21:22Z (chưa phải kết quả của S1)
- Ô 1, dây nối: mình tự đọc trang 1, 2, 3 của mp566-schematic-03.pdf và dò từng dây của `MP566_R1.net`: khớp, chưa thấy chỗ sai. `S1_07_lvs.log` rc=0 `Circuits match uniquely`. TP2 = HV 225 V là số tự khai nên không tính là kiểm.
- Lần đọc 2 (`read2.net` 21:22) ghi sau lần 1 (`MP566_R1.net` 21:21) một phút, do cùng một thí sinh: hai lần không độc lập hẳn.
- Ô 2, đích số hãng: `targets.tsv` CHƯA có trong khi netlist đã dựng xong. Theo mục C của plan, đích phải viết TRƯỚC khi dựng mạch.
- Ô 7: 2 dòng làm tay (S0 1, S1 1), khớp số của giám thị. Script tự viết: 1 script thật (`zener_vec.py`) + 1 test của nó. `gmk.sh`, `g.sh`, `cfg.sh` là vỏ gọi lệnh, không tính. Tiêu chí 0 script đã trượt.
- Chưa có dòng nào cho: scope.tsv (24 dòng gõ tay), sync_map, card trong models.lib, đọc lần 2. Cần hỏi giám thị có tính là làm tay không: kit bảo làm và chỉ cách, nên mình tạm KHÔNG tính.
- Bản mẫu `templates/DECISIONS.md` của kit có ví dụ `--allow "RLY1:DPDT=Relay DPDT 24V"`, đúng y dòng linh kiện của MP566: kit lộ sẵn một đáp án nhỏ.
