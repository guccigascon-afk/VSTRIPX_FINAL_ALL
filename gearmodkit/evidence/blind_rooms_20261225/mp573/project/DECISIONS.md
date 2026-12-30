# Sound Skulptor MP573 (donor = chính máy này, mạch gốc Neve BA283 kiểu 1290/1073) | Sổ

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
- schematic: ss_mp573_sch04
- family: Neve 1073, Neve 1290, BA283
- bom_args: <sources/BOM.csv: trị số chép từ bản vẽ; thêm `--allow "S9:SPST=Toggle SPST 3A"`, `--ignore-file` khi cần>
- op_args: <tp.tsv --models spice/models.lib --map sync_map.tsv; hãng không in điện áp: NONE + lý do>
- dsp: <dsp/source/net_consts.h> <dsp/source/gear_dk.h>
- dsp_src: <dsp/source/*>

## Netlist (nguồn duy nhất)

## Đích và cách đo (chốt một lần)

- Tham chiếu: bảng thông số của hãng (`ss_mp573_page`: FR 10 Hz–50 kHz lệch dưới 1 dB ở gain +40 dB, nguồn 150 Ω; THD dưới 0,008 % ở 1 kHz; ra tối đa +27 dBu; gain 0..+70 dB, +76 dB ở 300 Ω; DI −22..+48 dB, vào tối đa +15 dBu); Sound On Sound 04/2012 (`sos_mp573`: vào tối đa +20 dBu @1 kHz, +17 @50 Hz, +3 @20 Hz); setup guide rev 2.1 trang 1–2 (`ss_mp573_setup02`: V+ 24,0 V so TP2, TP4 = 3,0 V). Mọi dòng ở `targets.tsv`
- Sound brief: preamp mic class A hai tầng rời kiểu Neve 1290/1073
  1. Tiếng "full, silky, detailed and musical, slightly larger than life" (trang hãng); SOS: "fulsome bottom end and silky-smooth top".
  2. Trầm dày lên theo mức: biến áp vào bão hòa ở tần số thấp trước tầng transistor (SOS: vào tối đa +20 dBu @1 kHz nhưng chỉ +3 dBu @20 Hz).
  3. Mức thường: sạch, THD dưới 0,008 % ở 1 kHz, gain +40 dB; FR phẳng dưới 1 dB từ 10 Hz tới 50 kHz.
  4. Ép mạnh: tầng ra đơn 2N6488 qua biến áp khe hở clip không đối xứng (hài chẵn), ngưỡng khoảng +27 dBu ra.
  5. Gain nấc 10–60 dB + Trim ±10 dB đổi cả mức vào tầng ra lẫn hồi tiếp tầng ra: cùng tổng gain có thể cho hai màu khác nhau.
- Điều kiện: nguồn mic 150 Ω; Impedance 1200 Ω (nghỉ), 300 Ω, LINE; Gain 10..60; Trim P1 giữa = 0,5; Phase thuận; tải ngoài: không (R26 820 Ω có sẵn trong máy). Mức làm việc: ra 0..+4 dBu; mức ép: ra +27 dBu
- Mốc mức của donor: chỉnh P2 cho TP4 = 3,0 V so TP2 (3,0 V / 47 Ω = 64 mA qua sơ cấp T2), rail 24,0 V: `ss_mp573_setup02` bước 3–4

## Bản đồ linh hồn (AGENTS › HW)

| Khối linh hồn | Tai nghe gì | Đại lượng + mức | Dữ liệu cần | Số đích có (nguồn) |
|---|---|---|---|---|
| T1 Carnhill VTB9045 (biến áp mic, 1+1:2+2, lõi mumetal) | bão hòa trầm, màu 20–60 Hz; đỉnh HF cùng C5 | THD @20 Hz, +7..+9 dBu vào; FR 10 Hz–50 kHz | tỉ số, DCR (`carnhill_guide` tr. 8), L, L rò, điện dung cuộn (`gdiy_m10468`: Marinair 10468, máy cùng thiết kế), điểm bão hòa (`jlm_10468`) | 0,5 % @+7 dBm, 1 % @+9 dBm ở 20 Hz (`jlm_10468`, 10468 gốc); +3 dBu @20 Hz (`sos_mp573`, cả máy) |
| T2 Carnhill VTB1847 (biến áp ra có khe hở, 1+1:1.7+1.7, 64 mA DC) | trầm khi ra to, tải tầng ra | THD @20–50 Hz, +20..+27 dBu ra; FR 10 Hz | tỉ số, DCR (`carnhill_guide` tr. 3), L (`gdiy_lo1166_table`, `gdiy_lo1166_spence`: VTB1148 cùng điện), điểm bão hòa | +27 dBu ra @1 kHz (`ss_mp573_page`) |
| A2 BA283AM: Q4, Q5 BC550C, Q6 2N6488 class A 64 mA | clip không đối xứng, hài 2 | THD 1 kHz, 0..+27 dBu ra | card BC550C, 2N6488; điểm DC | THD dưới 0,008 % @1 kHz gain +40 dB; +27 dBu trước clip (`ss_mp573_page`) |
| A1 BA283NV: Q1, Q2, Q3 BC550C, gain 18/25/35 dB | hài 2 khi tầng một ép (nấc 50–60) | THD 1 kHz theo nấc gain | card BC550C; điểm DC | gain tầng 18/25/35 dB (`gdiy_mp573`, bài 1) |
| Q8 2SK170 (bộ đệm DI, suy 20 dB) | gần như sạch | THD 1 kHz, +15 dBu vào | đường Id–Vgs của 2SK170 | DI −22..+48 dB, tối đa +15 dBu (`ss_mp573_page`) |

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
