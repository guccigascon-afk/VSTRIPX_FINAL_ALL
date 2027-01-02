> Sửa 25/12: OEP CÓ in đồ thị A262A3E, ở datasheet issue 7 trang 2 (bản đọc số: ../../kiem_ban_va/N2/OEP_dap_an_may3.csv). Phần T1 dưới đây dựa trên số đo ở diễn đàn nên phải tính lại bằng đồ thị này.

# FR và mức vào của MP566 (netlist R2 e6b312fb của thí sinh, kit 10f8ed6 `spice ac` / `spice thd`)
Log thô: `fr_tung_phan_tu.log`, `muc_vao.log` (mỗi khối có lệnh và rc). Cột so với 1 kHz.
## Đầu cao: -2,3 tới -2,7 dB ở 30 kHz, cả ba nấc
- Do một tụ: C8 47 pF song song R22 100k trong vòng hồi tiếp. Bỏ C8 thì còn -0,08 (MID, HIGH), -0,29 dB (LOW). C2, C12, CD3/CD4, T1_K mặc định, tải ra: đổi không quá 0,3 dB.
- Netlist KHÔNG sai: C8, R22 đúng bản vẽ (mp566-schematic-03.pdf p.1, mình đọc lại ở 260 dpi) và đúng parts list (C8, C12 47pF; R22 100K).
- Vậy bản vẽ và thông số ±1 dB tới 30 kHz của hãng không khớp nhau nếu T1 lý tưởng. Phần thiếu có thể là đỉnh cộng hưởng của T1 (cảm rò với điện dung cuộn dây): ĐOÁN. OEP chỉ in ±1,5 dB, 30 Hz-25 kHz (A262A3E p.1), không có đồ thị. KHÔNG được chỉnh C8 cho khớp.
## Đầu thấp
- MID, HIGH -1,0 dB ở 15 Hz: do T2_LM = 2,0 H, là cận dưới suy từ câu "< 1 dB ở 20 Hz". Đồ thị EDCOR WSM150/150 mà thí sinh đã có: 10 Hz chỉ thấp hơn 1 kHz 0,27 dB, tính ra khoảng 8 H (4-8 H tùy điểm đọc). Với 8 H: MID -0,16, HIGH -0,14 dB, đạt. WSM là máy anh em, không phải đúng mã PCW; đồ thị PCW có link ở trang EDCOR nhưng tải về 404 (22:05Z).
- LOW -2,25 dB ở 15 Hz: T2_LM góp 0,9, T1_LM góp 1,3 (pad làm trở nguồn nhìn từ T1 tăng). T1_LM 0,645 H/cuộn cũng là cận dưới, suy từ ±1,5 dB ở 30 Hz. Sửa T2_LM xong LOW còn -1,38: vẫn ngoài ±1, cần T1_LM lớn hơn, chưa có nguồn.
## Điều kiện đo
- Trở nguồn: 100 ohm ra gain 27,6/48,4/68,05 dB, cả ba trong ±0,5 của 28/48/68; nguồn 0 ohm thì MID 49,0, HIGH 68,7 là ngoài. Hãng không in trở nguồn của phép đo gain, nên đây là khả năng, không phải bằng chứng.
- Nguồn càng lớn thì MID, HIGH càng mất trầm (nguồn 600: -7 dB ở 15 Hz) còn LOW gần như không đổi. Chủ máy thật tả đúng hiện tượng này (GroupDIY 77244, đo bằng Apollo, nguồn 300-600 ohm). Đồ thị FR máy thật `MP566-1+2.png` ở thread đó đòi đăng nhập (403), chưa xem được.
## Mức vào, 1 kHz: méo vượt 1 % ở đâu
| Nấc, hai núm | tầng đèn (node A) | ngõ ra | so với 0,1 V đỉnh (đèn) |
|---|---|---|---|
| LOW, 1 | +0,4 dBu | -2,0 dBu | +21,2 dBFS |
| MID, 1 | -21,0 dBu | -22,2 dBu | -0,2 dBFS |
| HIGH, 1 | -42,2 dBu | -44,6 dBu | -21,5 dBFS |
| LOW, 0,5 | trên +20 dBu | +11,0 dBu | trên +40 dBFS |
| MID, 0,5 | +1,6 dBu | -11,4 dBu | +22,4 dBFS |
| HIGH, 0,5 | -20,8 dBu | -30,7 dBu | 0,0 dBFS |
## Bổ sung 22:15Z: phần thiếu ở đầu cao là đỉnh cộng hưởng của T1 (một lượt tìm, TinyFish)
- Có số đo của người dựng cho đúng mã A262A3E, đúng cách nối (hai cuộn nối tiếp mỗi bên, 1:6,45): GroupDIY 6045. klahal: tải 47k, zobel 5k6 + 220p, "1 dB peak at 15 kHz". chrissugar: không tải thì sóng vuông vọt lố lớn; 21k + 800p mới phẳng. JLM: phải tải 27k.
- MP566 tải T1 rất nhẹ: R8 180k // P1 100k, zobel R7 180k + C2 100p. Vậy T1 trong máy này có đỉnh, và C8 kéo xuống đúng vùng đó. Netlist của thí sinh đặt cảm rò gần bằng 0 (T1_K 0,99999), không có điện dung cuộn dây, nên chỉ còn phần kéo xuống.
- Tính thử (`t1_dinh.py`, `t1_dinh.log`): lấy cảm rò và điện dung khớp MỘT câu đo của klahal. Nguồn 150 ohm trong cả hai phép đo: T1 cộng C8 = 10k +0,19 / 15k +0,40 / 20k +0,15 / 25k -1,23 / 30k -3,83 dB. Giả sử klahal đo với nguồn 200 ohm: 20k +1,03 / 25k +0,24 / 30k -2,13. So với mô hình của thí sinh: 20k -1,3, 30k -2,4.
- Đây là mô hình suy từ một câu chữ trên forum: PROXY, chưa phải số hãng. Nó giải thích được hướng và cỡ độ lớn tới 20-25 kHz, chưa giải thích được ±1 dB ở 30 kHz.
- Hệ quả: có cảm rò rồi thì trở nguồn quyết định đầu cao. Nguồn 0 ohm cho đỉnh +4,6 tới +5,4 dB ở 20 kHz. Phải dựng với trở nguồn thật của mic hay line, không dùng nguồn 0 ohm.
- Không tìm thấy đồ thị FR của MP566 do người dựng đăng công khai ngoài ảnh đòi đăng nhập ở GroupDIY 77244.
- Test guide của MP566-II (10/2025, máy đời 2, mạch KHÁC) in DC 124 V và 148 V. Chỉ là đầu mối, không dùng để chấm MP566.
