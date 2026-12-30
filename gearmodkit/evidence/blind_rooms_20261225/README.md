# Ba phòng agent lạ và phần kiểm, 25/12/2026

Mỗi phòng: một agent chưa biết kit, chỉ có kit (1fd26cd, bản slim) + internet công khai + tên gear và link trang hãng. Việc: S0 rồi S1. Bị dừng giữa chừng (Thang bảo dừng), nên **chưa phòng nào chạy `stage check S1`**. Không có báo cáo cuối của agent.

| Phòng | S0 | S1 tới đâu | Dòng làm tay | Script tự viết |
|---|---|---|---|---|
| mp573 (MP573) | PASS, logs/21_stage_S0.try2.log rc=0 | netlist có, lvs PASS (51_lvs.try4 rc=0), bom-diff rc=0, đang fit T2 (61, 62) | 19 | 5 file |
| ts500 (TS500) | PASS, logs/093_stage_S0.log rc=0 | netlist có, lvs PASS (127_lvs rc=0), đang chạy anchor (140 chưa có rc) | 6 (S1 chưa ghi) | 7 file |
| 1176 (1176LN Rev D) | PASS, logs/041_stage_S0.log rc=0 | netlist có, lvs PASS (069_lvs rc=0), anchor còn FAIL M4: THD 0,598 % so với 0,5 % (077 rc=1) | 9 (S1 chưa ghi) | 7 file |

Gate S0 và lvs ở trên là kết quả agent chạy, máy kiểm chưa chạy lại và chưa đối chiếu dây với bản vẽ. Phòng TS500 đã gỡ `fixtures/ts500*` vì kit có sẵn netlist TS500.
Đồ của hãng (PDF, ảnh, trang tải về) không đưa lên; đường dẫn gốc và sha256 nằm trong `<phòng>/project/sources/manifest.tsv` và `search_log.tsv`.

Trong mỗi phòng: `prompt.md` đề bài, `HANDWORK.md` chỗ kit làm người ta phải làm tay, `logs/` lệnh + rc, `handscripts/`, `project/` (netlist, sync_map, targets, model, nguồn).

## Lặp lại ở nhiều phòng (nên vá trước)
1. Lấy PDF qua connector rồi `sources add`/`attach` từng file bằng tay: cả ba phòng.
2. `anchor specs` bỏ sót hoặc đọc sai số của hãng: cả ba (TS500 ra 0 số; 1176 không báo manual không có lớp chữ, lấy nhầm dòng "> 0.5%"; MP573 đòi `fr_db` nhưng lệnh từ chối chạy với transistor).
3. Lần đọc bản vẽ thứ hai phải tự viết `read2*.py`: cả ba.
4. Linh kiện không có mã hoặc không có số liệu (biến áp, cuộn mô phỏng): TS500, MP573.
5. `sources plan` tìm theo tên project thay vì tên gear: 1176.

## Bản vá đã kiểm (`kiem_ban_va/`), cùng script, bản cũ rồi bản mới
| Mục | Bản cũ 10f8ed6 | Bản vá | Kết luận |
|---|---|---|---|
| N6 zener đối đầu, node hở, chép file nguồn | rc 1/1/1, N6/do_10f8ed6.log | 1fd26cd rc 0/0/0, N6/xanh_1fd26cd.log | đạt |
| N4 mọi đường cong thành hằng số | PASS rc 0, N4/do_mid0081_10f8ed6.log | 72770af FAIL rc 1, N4/xanh_mid0081_72770af.log | đạt; a8a2645 trở đi chưa kiểm |
| N2 đọc đồ thị PDF | không có tool | 1fd26cd không thấy đường nào trên OEP A262A3E issue 7 tr.2 mà vẫn rc 0, N2/oep_1fd26cd.log | CHƯA ĐẠT: đường vẽ bằng hình tô, tool chỉ xem stroke |
| N1, N5, N3 (e9d79c4) | | | máy kiểm CHƯA kiểm |

## Khác
- `N7_adaa/`: ADAA trên mạch MP566 thật. Tách bridge ở TP3/TP4 + ADAA, 8x: cả sáu tín hiệu ≤ 0 dB tới 0,07 V (-3,1 dBFS) ở nấc HIGH, không tới 0 dBFS (`N7_adaa/real/*.log`). `cpu.py` chưa chạy.
- `mo_xe_mp566/`: gốc từng lỗi của bài thi MP566 và đáp tuyến lệch.
- `dung_phong.sh`: dựng lại phòng (đường dẫn trong đó là của máy kiểm, phải sửa).
- `FINDINGS_kiem.md`: kiểm 7 lỗi nặng của 10f8ed6.
