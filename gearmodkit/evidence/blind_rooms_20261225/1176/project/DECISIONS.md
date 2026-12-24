# UREI 1176LN Rev D → 1176LN | Sổ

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
- schematic: mnats_revd_volts, ua_manual_2002, urei_r10743
- family: Universal Audio 1108, UREI 1176
- bom_args: <sources/BOM.csv: trị số chép từ bản vẽ; thêm `--allow "S9:SPST=Toggle SPST 3A"`, `--ignore-file` khi cần>
- op_args: <tp.tsv --models spice/models.lib --map sync_map.tsv; hãng không in điện áp: NONE + lý do>
- dsp: <dsp/source/net_consts.h> <dsp/source/gear_dk.h>
- dsp_src: <dsp/source/*>

## Netlist (nguồn duy nhất)

## Đích và cách đo (chốt một lần)

- Tham chiếu: sổ tay Universal Audio 1176LN 2002, trang 1 (`sources/ua1176ln_2002.pdf`, trang PDF 6): gain 45 dB ± 1, đáp tuyến ± 1 dB 20 Hz đến 20 kHz, ra +22 dBm với THD không quá 0,5 %, attack 20 đến 800 µs, release 50 ms đến 1,1 s; ngưỡng từng nấc: sổ tay UREI SN 7652+ trang 2 (`sources/urei1176ln_sn7652.pdf`, trang PDF 5). Revision dựng: Rev D (Rev C/D/E cùng mạch theo sổ tay UA 2002 trang 9).
- Sound brief: limiter FET hồi tiếp ngưỡng cố định; núm Input đẩy tín hiệu qua ngưỡng nên quyết định lượng nén.
  1. Attack cực nhanh (20 đến 800 µs): bắt đỉnh trống và phụ âm ngay trong một chu kỳ.
  2. Release 50 ms đến 1,1 s: đặt nhanh thì nghe "pump", đặt chậm thì mượt.
  3. Bốn nấc 4:1, 8:1, 12:1, 20:1 đổi cả tỉ số lẫn ngưỡng; bấm cả bốn nấc làm méo tăng mạnh và lệch bias.
  4. Tắt nén (Attack ở OFF) máy vẫn cho "màu": tầng ra class A 2N3053 và biến áp ra có cuộn hồi tiếp.
  5. Mạch LN giữ FET ở vùng tuyến tính: nén sâu mà méo hài thấp; méo tần số thấp tăng khi release nhanh.
- Điều kiện: nguồn vào 0 Ω nối thẳng, tải ra 600 Ω; đo tĩnh với Input và Output vặn hết (R1A=0, R1B=1, R23=1), tắt nén (SW9=LO); 0 dBm = 0,775 V
- Mốc mức của donor: hiệu chỉnh Q bias (R59) để đầu ra giảm 1 dB, sổ tay UA 2002 trang 5 và UREI SN 7652+ trang 20; điện áp DC điển hình của một máy đã hiệu chỉnh: `sources/mnats_revD_volts.pdf` trang 1

## Bản đồ linh hồn (AGENTS › HW)

| Khối linh hồn | Tai nghe gì | Đại lượng + mức | Dữ liệu cần | Số đích có (nguồn) |
|---|---|---|---|---|
| Q1 2N5457 (FET chia áp) + mạch LN (C28, R6/C3, R7/C6, R86) | nén cực nhanh, hài bậc 2 và 3 khi nén sâu | H2/H3 @1 kHz theo dB nén 0 đến 20 | ID(VGS), VGS(off), rDS | onsemi 2N5457/D trang 3 Fig. 3 (đường VGS(off) = -1,2 V) |
| Mạch điều khiển Q7 đến Q10, CR2/CR3, C22, R55, R56 | attack, release, tỉ số, ngưỡng, all-button | GR theo mức vào mỗi nấc; attack 20 đến 800 µs; release 50 đến 1100 ms | ngưỡng từng nấc, VF của FDH333 | UREI SN 7652+ trang 2 (bảng ngưỡng), UA 2002 trang 1 |
| Tầng ra class A Q4, Q5, Q6 2N3053 | bão hòa lệch đáy và đỉnh, hài bậc 2 | THD @1 kHz tới +22 dBm | IC(VBE), hFE của 2N3053 | UA 2002 trang 1: +22 dBm, THD không quá 0,5 %; RCA File 432 Fig. 7, 9 |
| T2 UA-5002 (biến áp ra, cuộn hồi tiếp 20:1, cuộn emitter) | độ dày tiếng trầm, méo LF, độ mở tiếng cao | đáp tuyến 20 Hz đến 20 kHz ± 1 dB, THD @50 Hz | tỉ số, Lm, DCR, mức bão hòa | UA 2002 trang 1 (± 1 dB); số cuộn dây: bản sao (Kraftwerk 5002-A, UTM3502), không có số của UA |
| T1 UTC O-12 (biến áp vào, dùng ngược 500:200) | hụt trầm nhẹ, méo LF khi vào to | đáp tuyến 30 Hz đến 20 kHz ± 1 dB, tối đa +8 dBm | tỉ số, Lm, DCR | catalogue UTC, dòng O-12 |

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
