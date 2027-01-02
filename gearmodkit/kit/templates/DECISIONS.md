# <Donor> → <Gear đích> | Sổ

Sổ duy nhất của Project. Bảng Netlist và mục Block do `gmk.py lock` ghi; phần còn lại viết một lần, sửa khi đổi.

## Gate

Netlist hiện hành = dòng cuối bảng Netlist. `map:` = fixture cho `spice`/`dk` (`check` đếm PLACEHOLDER/PROXY/UNVERIFIED).
`lib:` = model SPICE (`init` chép `audio_std.lib` của kit; nhãn `src=` tra sổ Project rồi sổ kit). `dsp:` cần từ giai đoạn DSP:
mỗi mục là `header[+sync_map][@BOARD]` (thiếu `@BOARD` thì dùng `board:`); `<…>` = chưa điền, `check` bỏ qua.
`dsp_src:` = mọi file nguồn DSP sản phẩm (glob được; cộng `lib:`): `--release` đòi evidence mang `# dsp sha256` của đúng các file này.

- board: <MAIN>
- map: sync_map.tsv
- lib: spice/models.lib
- sources: sources/manifest.tsv
- schematic: <chỉ ghi id của bản vẽ đã đọc dây (`sources add … --drawing`), cách nhau dấu phẩy; không mở được bản vẽ: NONE + lý do>
- family: <mạch gốc và các máy cùng mạch, cách nhau dấu phẩy; thiết kế riêng: NONE + lý do>
- bom_args: <sources/BOM.csv: trị số chép từ bản vẽ; thêm `--allow "S9:SPST=Toggle SPST 3A"`, `--ignore-file` khi cần>
- op_args: <tp.tsv --models spice/models.lib --map sync_map.tsv; hãng không in điện áp: NONE + lý do>
- dsp: <dsp/source/net_consts.h> <dsp/source/gear_dk.h>
- dsp_src: <dsp/source/*>

## Netlist (nguồn duy nhất)

## Đích và cách đo (chốt một lần)

- Tham chiếu: <capture / spec / plot: file hoặc manual, trang>
- Sound brief: <5 dòng, máy phải làm gì với âm nhạc>
- Điều kiện: <mức vào, núm, mode>
- Mốc mức của donor: <tài liệu hiệu chỉnh, test point>

## Bản đồ linh hồn (AGENTS › HW)

| Khối linh hồn | Tai nghe gì | Đại lượng + mức | Dữ liệu cần | Số đích có (nguồn) |
|---|---|---|---|---|
| <biến áp ra> | <méo LF theo mức> | <THD @20 Hz, +4…+20 dBu> | <Lm, lõi, THD@LF> | <manual/review, trang> |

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
