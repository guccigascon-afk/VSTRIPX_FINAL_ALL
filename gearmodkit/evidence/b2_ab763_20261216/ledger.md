# AB763 Normal channel preamp (donor = đích) | Sổ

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
- mod: none
- bom_args: sources/BOM_normal.csv --board MAIN --ignore J1,RPAD1,RPAD2 --allow RKV2:1640=820
- wire_args: sources/WIRE_GROUPS.txt --board MAIN
- dsp: dsp/source/ab763n_dk.h@MAIN
- emit: dsp/source/ab763n_dk.h --in IN --out OUT
- dsp_src: dsp/source/*.h dsp/source/*.cpp

## Netlist (nguồn duy nhất)

| Tên | File | sha256 (8) | Ngày | Từ |
|---|---|---|---|---|
| R1 | `netlist/AB763N_R1.net` | 82d64180 | 2026-12-16 | golden |
| R2 | `netlist/AB763N_R2.net` | 1376c6f4 | 2026-12-16 | R1 |

## Đích và cách đo (chốt một lần)

- Tham chiếu: điện áp in trên schematic AB763 (`sources/voltages.yaml`, ±20%); không có số đo THD/FR máy thật
- Sound brief: sạch, scoop mid của tone stack blackface; treble/bass tương tác; volume cao thì tầng 2 cắt lệch, H2 trước H3; không hum/tremolo/reverb; đáp ứng pick attack nhanh, bass không bệt
- Điều kiện: jack 1 (1 V = 0 dBFS), treble/bass/volume 0,5 (vị trí điện), tải 220k+220k
- Mốc mức của donor: `sources/tp.csv`: PN1 180 V, KN1 1,3 V, PN2 180 V, KA 1,3 V

## Bản đồ linh hồn (AGENTS › HW)

| Khối linh hồn | Tai nghe gì | Đại lượng + mức | Dữ liệu cần | Số đích có (nguồn) |
|---|---|---|---|---|
| V1a, V1b 12AX7 | H2 tăng theo mức, cắt lệch + dòng lưới khi nóng | THD 1 kHz, -20…+10 dBu tại jack | card Koren + dòng lưới | DC 4 điểm in (cc_voltages); THD máy thật: không có |
| Tone stack treble/bass | mid scoop, tương tác núm | FR 20 Hz-20 kHz | R/C từ BOM | trị số BOM (cc_bom) |

## Gap map

| Khối của đích | Donor có gì | Khoảng cách | Móc sẵn có | Phụ thuộc gap |
|---|---|---|---|---|
| Kênh Normal | V1a, tone stack, V1b | có, đủ trị số | không mod | rail BD suy từ giải DC; cathode chung [A] gộp 1640 ohm |

Đã tìm: circuit-codex amps/ab763 (netlist, BOM, layout, bảng điện áp)
Thứ tự block: 1. Kênh Normal nguyên bản

## Gap

| Gap | Nghe ra? (lệnh) | Dây chuyền (bậc: nguồn → có gì) | Đang dùng | Trạng thái |
|---|---|---|---|---|
| Cathode chung [A]: tầng 2 kênh Vibrato bị cắt, RKV2 820 -> 1640 | `spice ac` 3 đèn vs 2 đèn: 0,32 dB @20 Hz, 0,16 dB @36 Hz = GHI (`evidence/ear_shared_cathode.txt`) | mạch gốc 3 đèn có sẵn, chọn 2 đèn vì phạm vi | 1640 ohm + 25 uF | mở, nhỏ |
| Rail BD không in trên bản vẽ | suy từ +325 V in (`work/op_full.txt`) | giải DC netlist gốc | 270,186 V cố định, không sag | đóng cho DC |
| Taper audio của 3 núm | bridge dùng vị trí điện 0..1 tuyến tính | không có đường taper trong nguồn | tuyến tính | mở |

## Block

### R2 · Kênh Normal + pad ngõ ra 1:100 — PASS (netlist R2 1376c6f4, từ R1)

| Ref | Cũ → mới | Pin | Lý do / nguồn |
|---|---|---|---|
| CCN2 | 47n → 47n | 2: OUT→LINKX | chỉ đổi tên node, OUT chuyển ra sau pad |
| RMN2 | 220k → 220k | 1: OUT→LINKX | như trên |
| RPAD1 | — → 9.9M | added | fixture: bridge lấy 1 V = 1.0 FS, link X ra tới hàng chục V (+32 dBFS); không có trong ampli |
| RPAD2 | — → 100k | added | như trên, 100 V tại link X = 1.0 FS |

- Kết quả S1: DC `evidence/op_compare_dk.txt`, `evidence/op_compare_spice.txt` 4/4 điểm trong ±20% bản vẽ. Pad: hình FR lệch ≤ 0,011 dB, pha ≤ 0,73°, mức −40,07 dB (chủ ý).
- Oracle: `evidence/audit_diff_R2.txt`, `evidence/audit_mutate_R2.txt`, `evidence/verify_cpp_R2.txt`.
- Sản phẩm 8x vs Oracle: `evidence/audit4b_R2_100.txt`, `evidence/audit4b_R2_1000.txt`, `evidence/audit4b_R2_5000.txt`, `evidence/audit4b_R2_15000.txt`, `evidence/audit4b_R2_vol10.txt`; negative control `evidence/negctrl_4b_R2.txt`; oversampling `evidence/os_pick_20261216.txt`.
- CPU: `evidence/cpu_product_stereo_R2.txt`
- VST3: bundle AB763Pre trong thư mục `dsp/build/plugin/VDLComp_artefacts/Release/VST3/` (bundle Linux là thư mục, gate 0.16.16 chỉ nhận file), pluginval strictness 10: `evidence/pluginval_R2.txt`
- Model 12AX7 UNVERIFIED (ds_rca_12ax7, dafx11_triode): `ear` đổi card dòng lưới RSD-1 → EHX-1 ở −20/−10/0 dBu: `evidence/ear_12AX7_gridcard.txt` = GHI (gain ≤ 0,1 dB, H6 ở 0 dBu lệch 2,1 dB); KG1 +10% đổi gain 0,4–0,6 dB (dung sai đèn, không phải lỗi mạch).
- Phương án đã bỏ: giữ OUT tại link X (R1): `python3 dsp/run.py check` báo lỗi core vì ngưỡng 1e-6 tuyệt đối với tín hiệu 19 V.

## CPU (mỗi phiên bản DSP, cùng máy)

| DSP | Netlist | CPU | Cách đo | Null với oracle |
|---|---|---|---|---|
| 8x, runtime mặc định | R2 | stereo 35,6% @48k (1 kHz 0,5 FS) | Engine sản phẩm, -O2, min 20 x 0,5 s CPU time (`work/diag/cpu_stereo.cpp`) | audit-4b −80,8 dB @1 kHz 0 dBu |
| 8x, GMK_DK_STEP_TOL 3e-3, -O2 | R2 | stereo 22,5% @48k (0,5 FS); nóng nhất (0 dBFS, 3 núm = 1) 23,8–27,3% tuỳ lần chạy | như trên, `evidence/cpu_product_stereo_R2.txt` | audit-4b không đổi; null với bản 1e-7: −182…−134 dB |

## Trả lại từ DSP

- (chưa có)
