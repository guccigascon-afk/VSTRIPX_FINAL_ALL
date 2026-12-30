# Sound Skulptor TS500 (chính máy, có schematic hãng) → TS500 | Sổ

Sổ duy nhất của Project. Bảng Netlist và mục Block do `gmk.py lock` ghi; phần còn lại viết một lần, sửa khi đổi.

## Gate

Netlist hiện hành = dòng cuối bảng Netlist. `map:` = fixture cho `spice`/`dk` (`check` đếm PLACEHOLDER/PROXY/UNVERIFIED).
`lib:` = model SPICE (`init` chép `audio_std.lib` của kit; nhãn `src=` tra sổ Project rồi sổ kit). `dsp:` cần từ giai đoạn DSP:
mỗi mục là `header[+sync_map][@BOARD]` (thiếu `@BOARD` thì dùng `board:`); `<…>` = chưa điền, `check` bỏ qua.
`dsp_src:` = mọi file nguồn DSP sản phẩm (glob được; cộng `lib:`): `--release` đòi evidence mang `# dsp sha256` của đúng các file này.

- board: MAIN
- map: sync_map.tsv
- lib: spice/models.lib
- sources: sources/manifest.tsv
- schematic: ss_ts500_sch04
- family: Sound Skulptor STS
- bom_args: <sources/BOM.csv: trị số chép từ bản vẽ; thêm `--allow "S9:SPST=Toggle SPST 3A"`, `--ignore-file` khi cần>
- op_args: tp.tsv --models spice/models.lib --map sync_map.tsv
- targets: targets.tsv
- dsp: <dsp/source/net_consts.h> <dsp/source/gear_dk.h>
- dsp_src: <dsp/source/*>

## Netlist (nguồn duy nhất)

## Đích và cách đo (chốt một lần)

- Tham chiếu: bảng đo AC của hãng, forum topic 83 "Testing your TS500" (`ss_forum83`, 17 số, `targets.tsv` B01..B17); điểm DC: topic 196 (`ss_forum196`); clip meter: setup guide bước 5 (`ss_ts500_setup`, TP2 = 6,5 VAC là 3 dB dưới clip). Bản vẽ: `ss_ts500_sch04` (Sch Rev 1.4, 12/06/20, 3 tờ + meter); partslist `ss_ts500_pl04` (ghi Schematic Rev 1.5, PCB Rev 1.5, 22/08/2025).
- Sound brief: giả lập đường tín hiệu máy băng từ (trang sản phẩm + manual hãng `ss_ts500_um`):
  1. Méo hài bậc 3 ở tần số thấp do vật liệu từ, có ngay ở mức nhỏ, tăng theo mức: dày tiếng trầm.
  2. Cao tần được pre-emphasis rồi mới bão hòa: trên +4 dB cao tần bão hòa trước, đỉnh bị cuộn cao sau de-emphasis.
  3. 3 mức tape saturation [-] [~] [+] (SW1: Lo / Mid / Hi sat).
  4. 3 tốc độ 7.5/15/30 ips dời head bump và điểm cuộn cao; BIAS/EQ chọn: bump + cuộn cao (trái), chỉ bump (giữa), phẳng (phải).
  5. Biến áp vào, tầng ra class A và biến áp ra thêm màu; siêu âm bị lọc.
- Điều kiện: sin 1 kHz 0,4 VAC; 40/60/80 Hz và 10 kHz 0,25 VAC giữa chân 2-3 XLR vào; đo VAC ở XLR ra bằng DMM (không tải); TS500 ON, cả hai núm ở 10; công tắc theo từng dòng `targets.tsv`.
- Mốc mức của donor: TP2 = 6,5 VAC là 3 dB dưới clip (setup guide tr.1 bước 5; ghi lại trên sheet 3 "clip: TP2=6.5VAC"); rail ±16 V (setup guide bước 3). Hãng nói các số trong topic 83 là xấp xỉ; pot ±20 % làm lệch giữa các máy (JPK, topic 350).

## Bản đồ linh hồn (AGENTS › HW)

| Khối linh hồn | Tai nghe gì | Đại lượng + mức | Dữ liệu cần | Số đích có (nguồn) |
|---|---|---|---|---|
| Cuộn đầu từ giả HD1 (lõi sắt, U3–U5 lái qua 5×620R) | méo bậc 3 ở LF, tăng khi tần số giảm và mức tăng | mức ra 40–80 Hz; THD LF | L, R, độ bão hòa lõi | mức ra B04–B13; THD: hãng không công bố số |
| Diode D1/D2 (Z2V4) + D3 (1N914), SW1 | nén mềm, Mid không đối xứng (D3 chỉ dẫn một nửa) | mức ra 1 kHz ở 3 nấc | đường I-V zener 2V4 vùng µA–mA | B01/B02/B03 = 9,2 / 7,4 / 7,1 V |
| Op-amp chạm rail (U3b, U2b, U10–U12) | clip ở mức cao | TP2 6,5 VAC = −3 dB clip | VHR OPA2134 | setup guide bước 5 |
| Bộ lọc head bump U9/U10 + DG412 | bump và cuộn cao theo tốc độ | mức ra 40/60/80 Hz, 10 kHz | trị số R, C (có đủ) | B04–B17 |
| Biến áp vào T1 1:1 | màu LF nhẹ, mất mức theo DCR | insertion loss; THD @20 Hz | hãng/mã, Lm, DCR | partslist chỉ ghi "Ratio 1:1" |
| Tầng ra class A Q1/U13 + biến áp ra T2 1:2 | méo LF theo mức, trở ra | mức clip, THD @LF | mã, Lm, DCR, lõi | partslist chỉ ghi "Ratio 1:2" |

## Gap map

| Khối của đích | Donor có gì | Khoảng cách | Móc sẵn có | Phụ thuộc gap |
|---|---|---|---|---|
| <khối> | <ref, tầng> | <có / thiếu / khác trị số> | <ref, node, op-amp rảnh; `ac --sens` top ref> | <không / gap> |

Đã tìm: <manual, service manual, kho schematic, thread build, patent, datasheet, số đo công bố: nguồn nào, có gì>
Thứ tự block: 1. <block> — <lý do>

## Gap

| Gap | Nghe ra? (lệnh) | Dây chuyền (bậc: nguồn → có gì) | Đang dùng | Trạng thái |
|---|---|---|---|---|
| <linh kiện/thông số> | <`ac --sens 5%` / `spice thd` swap + `ear`: BỎ QUA / GHI / SỬA> | <1: datasheet → không có; 3: … → …> | <số, bậc> | <đóng / mở / NOT AVAILABLE> |

## Block

## CPU (mỗi phiên bản DSP, cùng máy)

| DSP | Netlist | CPU | Cách đo | Null với oracle |
|---|---|---|---|---|

## Trả lại từ DSP

- <ngày> · <block> · <hành vi nghe hoặc sai lệch truy về mạch>
