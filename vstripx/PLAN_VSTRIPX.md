# V-STRIP X | Kế hoạch HW (giai đoạn 0–3)

> **SUPERSEDED** (v1, 2026-12-03). Hiện hành: `PLAN_VSTRIPX_v4_LOCK.md`. Giữ làm lịch sử, không dùng để kiểm.

Kit 0.4.1 · Dossier v1 (01–04) · Ngày 2026-12-03 · Vai: HW (gmk-modmaster nghĩ, gmk-hw ghi netlist)

## Kết luận

X không cần 5 board. Cấu trúc tối thiểu = **3 donor có schematic + 2 proxy**, xoay quanh một móc chính:
MP573 làm **khung vào/ra** (gánh input XFMR, tầng Class-A, makeup và output XFMR); GSSL VCA + khe Colour **chèn vào giữa** hai tầng của MP573.
Nếu móc này đứng được thì bỏ hẳn tầng input buffer, line driver và khối "Output XFMR" riêng của dossier.

Gate hiện tại: `gmk 0.4.1 check` → `kit 0.4.1 MANIFEST ok` · `DECISIONS FAIL (chưa có)` · netlist: chưa có. Đúng trạng thái giai đoạn 0.

## 1. Chuỗi tín hiệu đề xuất

```
MP573 IN-XFMR -> BA283 front -> [INSERT] -> BA283 out/makeup -> MP573 OUT-XFMR
                                   |
            [Relay K1 PRE] -> Colour slot (+10k log trim) -> [Relay K1 POST]
                                   |
                     GSSL VCA (THAT 218x) -> FATSO HF clamp (JFET shunt)
                         ^ SC: [Flat | GSSL HPF | Thrust tilt | Derr emphasis]
                   Blend (GSSL 20th) + Harpo bypass-kill
```

| # | Quyết định cấu trúc | Móc sẵn có | Bỏ được | Nhãn |
|---|---|---|---|---|
| S1 | Chèn VCA/Colour vào điểm nối giữa tầng vào và tầng ra của MP573 | MP573 đã có 2 tầng + 2 biến áp | GSSL input stage, GSSL line driver, block Output XFMR riêng | PROPOSAL (chưa thấy schematic MP573) |
| S2 | VCA core = GSSL (detector, attack/release, ratio, SC-HPF, Blend) | GSSL schematic công khai | — | DOSSIER; chip 2180 hay 2181 do schematic quyết |
| S3 | 4 chế độ SC trên **cùng op-amp SC-HPF** của GSSL, đổi RC bằng switch | SC-HPF đã có | tầng lọc SC mới | Thrust: DOSSIER · Derr: PROXY UNVERIFIED |
| S4 | FATSO HF clamp lấy CV từ detector GSSL có sẵn, 1 JFET + 1 C shunt sau VCA | CV detector | tầng khuếch đại riêng | PROXY UNVERIFIED |
| S5 | 1 khe Colour, relay K1 đảo PRE/POST VCA, trim 10k log sau slot | footprint Colour (Gustav) | khe thứ 2 | VERIFIED theo log dossier (GroupDIY #88092) |
| S6 | Blend của GSSL 20th + mẹo Harpo nối wiper makeup xuống mass khi bypass | Blend + switch bypass có sẵn | mạch auto-gain riêng | DOSSIER |

Ghi chú phản biện:
- "Harpo auto-gain blend" trong dossier gộp 2 việc khác nhau: Harpo là bypass-kill gain (0 linh kiện), Blend là của GSSL 20th. Tách ra như S6.
- Turbo mod chỉ có nghĩa khi stereo link. X là channel strip mono thì **bỏ Turbo** (xem câu hỏi Q1).
- K1 đảo khối **có tầng tích cực** (Colour module), khác EQ thụ động: phải kiểm DC ở 2 đầu relay (coupling cap) trước khi coi là "không bụp".

## 2. Gap map sơ bộ

| Khối đích | Donor | Khoảng cách | Phụ thuộc gap |
|---|---|---|---|
| Input XFMR + Class-A | MP573 | có sẵn | schematic MP573 |
| Insert point (S1) | MP573 | cần xác định node, mức, trở kháng | schematic MP573 |
| VCA + detector | GSSL | có sẵn; bỏ phần stereo/meter | 2180 vs 2181 |
| SC filter 4 chế độ | GSSL SC-HPF | thêm RC + switch | Derr emphasis = NOT AVAILABLE |
| FATSO HF clamp | — | khối mới (proxy) | Derr = NOT AVAILABLE; model JFET |
| Colour slot + K1 | Colour netlist có sẵn của V Doan | DC/mức tại 2 vị trí | netlist Colour đã kiểm (Q2) |
| Blend + bypass | GSSL 20th | có sẵn | pha dry/wet |
| Makeup + Output XFMR | MP573 | có sẵn nếu S1 đứng | S1 |

## 3. Thứ tự block (nghe được + có móc trước)

1. **Golden netlist** MP573 + GSSL (đối chiếu Parts List một lần). Chốt 2180/2181 tại đây.
2. **S1 insert** — quyết định cả kiến trúc; FAIL thì rơi về phương án dự phòng (cascade MP573 → GSSL nguyên khối, giữ line driver GSSL).
3. **VCA core + Blend/bypass** (S2, S6) — linh hồn nén, tuyến tính ngoài VCA.
4. **SC filter 4 chế độ** (S3) — tuyến tính thuần, `gmk.py ac` là đủ.
5. **Colour slot + K1** (S5) — dùng lại netlist Colour đã kiểm.
6. **FATSO HF clamp** (S4) — cuối cùng vì proxy, không chặn block khác.

## 4. Việc theo giai đoạn

| GĐ | Ra | PASS khi |
|---|---|---|
| 0 | Sound brief X (riêng, không dùng chung mẫu với V-STRIP 1), đích đo từng block theo tài liệu donor | Thang duyệt 1 lần |
| 1 | `netlist/VSTRIPX_R1.net` (board IN/OUT = MP573, VCA = GSSL, COLOUR) + sha256 | audit PASS, trị số khớp schematic |
| 2 | `GAPMAP.md`, `DECISIONS.md` (Gate, đích đo, Gap) | `gmk.py check` PASS |
| 3 | Mỗi block: bảng `ref cũ → mới`, `ac` trước/sau, `ear`; SPICE transient chỉ cho VCA, JFET clamp, XFMR, mức tại insert | theo ngưỡng tai trong AGENTS |

Tiêu chí ghi trước cho các block rủi ro:
- **S1**: headroom tại insert ≥ mức clip của THAT 218x ở +4 dBu nominal (số cụ thể lấy từ datasheet ở bước 1); FR đoạn MP573 trước/sau khi cắt lệch < 0,1 dB băng rộng.
- **S3**: chế độ Flat/HPF trùng GSSL gốc < 0,1 dB; Derr/Thrust chỉ kiểm hình dạng (proxy).
- **S4**: ở GR = 0 dB, FR toàn máy lệch < 0,1 dB so với tắt clamp (clamp không được tô màu khi không nén).
- **K1**: DC offset 2 đầu relay ≈ 0 (coupling cap trên đường), không đổi mức > 0,1 dB giữa PRE/POST khi Colour bypass.

## 5. Kill criteria

- S1: không có node giữa 2 tầng MP573 đủ headroom/trở kháng mà không thêm buffer → dùng cascade, ghi gap.
- S3 Derr: proxy lệch đặc tả manual Empirical Labs về hình dạng (vị trí đỉnh, HPF) mà không sửa được trong 2 lần → giữ Thrust, Derr để UNVERIFIED tắt mặc định.
- S4: tác dụng nghe được tương đương 1 LPF tĩnh (lệch < ngưỡng tai) → bỏ, dùng LPF tĩnh, rẻ CPU hơn.
- K1 POST: Colour post-VCA lệch không nghe ra so với PRE ở 2–4 dB GR (ABX < 12/16) → bỏ relay, giữ 1 vị trí.

## 6. Cần Thang chốt

- **Q1**: X là channel strip mono hay stereo? Đề xuất mono → bỏ Turbo, stereo link, meter GSSL.
- **Q2**: Netlist MP573 / GSSL / Colour đã kiểm đang nằm ở đâu (colourstrip1–4?) để dùng lại thay vì dựng lại.
- **Q3**: Duyệt sound brief X ở mục 7.

## 7. Sound brief X (nháp, chờ duyệt)

1. Glue + punch kiểu VCA console; attack chậm giữ đầu transient, release nhanh đẩy năng lượng.
2. Front Class-A + iron: bậc 2 trội ở drive vừa, low-end dày, không ù.
3. Nén 2–6 dB GR mượt; Derr emphasis bật thì dải mid gắt bị ghìm trước, sub không kích nén.
4. HF clamp: transient vẫn sáng ở GR thấp, sibilance/cymbal mềm đi khi GR lớn.
5. Colour PRE = nén một tín hiệu đã méo (dày, đặc); POST = màu khóa đỉnh. Đo: FR/THD/timing GR theo tài liệu từng donor; Derr = proxy UNVERIFIED.
