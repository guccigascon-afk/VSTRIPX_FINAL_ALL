# V-STRIP X | Kế hoạch v2 (tái dùng module đã emulate)

> **SUPERSEDED** (v2, 2026-12-03) bởi v3 rồi v4.1 LOCK (`PLAN_VSTRIPX_v4_LOCK.md`). Giữ làm lịch sử.

Thay v1 (`PLAN_VSTRIPX.md`). Kit 0.4.1 · 2026-12-03 · Vai HW. Nguồn: quét `DSP Proj in prog` và `Colour Strip 4` trên máy BATROC. Chưa chạy lại gate/test của các project cũ; trạng thái dưới là trích từ DECISIONS/REPORT/HANDOFF của chúng.

## Kết luận

**Phần lớn X đã tồn tại.** Gần như mọi khối của dossier đã có netlist golden + DSP: SS VCA (THAT2181) kèm detector Derr-style, 3 khe Colour nhẹ CPU, Palette host với THAT1256/1646. Việc HW mới còn lại chỉ là **MP573 golden netlist** (khối duy nhất chưa có netlist) cộng ghép nối mức. X = `MP573 -> Palette(CTX -> SS VCA[G2] -> 15IPS -> JFT)`, gần như không thiết kế lại gì.

v1 bị sửa 4 chỗ:
1. **Bỏ S1 (chèn VCA vào giữa 2 tầng MP573).** Không có bằng chứng, rủi ro cao, và Palette đã có I/O riêng. MP573 đặt nối tiếp phía trước. Giữ S1 là PROPOSAL cho phiên bản sau.
2. **Bỏ relay K1 PRE/POST.** Palette đã có thứ tự khe cố định: CTX trước VCA, 15IPS và JFT sau VCA, mỗi khe có công tắc IN riêng. PRE/POST có sẵn dưới dạng "khe trước / khe sau".
3. **Derr emphasis (S3) đã làm xong**, không phải việc mới (xem kho dưới).
4. **THAT2181 đã chốt** (không còn mâu thuẫn 2180/2181): SS VCA dùng 2181; chỉ CP4500 (bus comp SSL) dùng 2180A.

## Kho module đã có (đường dẫn trên máy BATROC)

| Khối của X | Đã có | Trạng thái (theo sổ của project đó) | Dùng cho X |
|---|---|---|---|
| Palette host (THAT1256 vào, THAT1646 ra, drive/trim gang, master, bypass) | `colourstrip1/ColourStrip` netlist G4b `8a73ebaa`, plugin 0.5.3 | 0 dBFS = +18 dBu (Thang duyệt). Oracle 28 PASS, test_engine PASS, pluginval s10 SUCCESS (0.5.2). MSVC 0.5.3 chưa build | **Nền chính** |
| SS VCA (THAT2181) | slot 2, section VCA | CPU ~100 ns/frame (48k) | **VCA core** |
| Derr-style detector (HPF 90 Hz bậc 2 + bell +6 dB @ 6 kHz) | G2 `463fbecc`: SW3, SW4, 19 ref | audit PASS, null ≤ −60 dB, CPU +1,5 %. Nhãn: "kiểu Distressor", chưa so với Derr (NOT AVAILABLE) → UNVERIFIED | **S3 xong** |
| Colour trước VCA | slot 1 CTX mkII | `x1core` bão hòa biến áp là lớp target-fit UNVERIFIED | Colour PRE |
| Colour sau VCA | slot 3 15IPS mkIII, slot 4 JFT mkII (G4b, T1 = LSK170B) | oracle PASS, alias ≥ 200 Hz −71,9 dBc | Colour POST |
| FA38 / Toneloc / Mojo (Colour Strip 4) | `Colour Strip 4/DSP`, netlist FA38_R1, TL_R4, MOJO_R1 | oracle PASS, pluginval PASS, **real-time stereo FAIL (~4–5× chậm)** | **Không đưa vào X lần này** (nặng CPU) |
| Bus comp 2180A + Mix + HP100/50 + HF lift | `CP4500 Vca Bus DSP` 0.1.3 (từ schematic/BOM, chưa có `.net` kiểu kit) | 6/6 test, CPU 3,9–4,8 % stereo 96k | Nguồn tham khảo cho Blend/HP; không thay VCA |
| FET Distressor mod (Brit, Dist 2/3) | `EL8x Distressor DSP`: CP5176 golden v4, BritStress Q1-B3 `c6c740b5` | SPICE xong; **DSP chưa port** | Không cần cho X |
| Vari-Mu tube | `MU524 Vari mu DSP` 1.2.0, netlist `9faf3753` | CPU ~3,1 %, check_sync 85/85 | Dành cho V-STRIP 1/3 |
| EQ thụ động | `EQP501` chỉ có PDF; `EQ531T` có netlist+DSP 0.3.0 | EQP501 chưa có netlist | V-STRIP 1 cần golden EQP501 |
| MP573 (Neve 1073-type) | **chỉ PDF** (schematic-04, partslist-04, assembly, setup, manual) | **Chưa có netlist, chưa có DSP** | **Gap HW duy nhất của X** |
| Mic pre khác | MP566 tube pre (netlist + DSP 0.4.0), MP4500 và AB528 chỉ PDF | | Dự phòng nếu MP573 vướng |

## Cấu trúc X (revise)

```
XLR/line -> [MP573 golden: Carnhill IN -> BA283 Class-A -> OUT]
         -> Palette THAT1256 -> [slot1 CTX (PRE)] -> [slot2 SS VCA 2181 + Derr det] -> [slot3 15IPS | slot4 JFT (POST)]
         -> master trim -> THAT1646 -> out
```

| # | Khối | Việc | Loại | Nhãn |
|---|---|---|---|---|
| B1 | MP573 golden netlist | dựng từ schematic-04, đối chiếu partslist-04 một lần | **HW mới (nặng nhất)** | schematic hãng |
| B2 | Ghép nối mức MP573 → Palette IN | tính tay: gain MP573 ở núm nominal, headroom, Zout vs Zin Palette (neo +18 dBu) | HW nhỏ | THEORY |
| B3 | Ghép netlist (board MP573 + ColourStrip) vào `gmk check` | audit + check_sync, không đổi trị số | Gate | — |
| B4 | DSP MP573: Class-A/biến áp | tái dùng hạ tầng MNA/oracle của ColourStrip hoặc core MP566 | DSP 4a | — |
| B5 | (Tùy chọn) Blend/parallel | lấy luật từ CP4500 MIX | Chờ Thang | DOSSIER |
| B6 | (Tùy chọn) FATSO HF clamp | JFET shunt, proxy | Chờ Thang, đặt cuối | PROXY UNVERIFIED |

Bỏ khỏi v1: S1, relay K1, tầng SC filter mới, Turbo/stereo link/meter GSSL, auto-gain Harpo riêng.

## Thứ tự và tiêu chí PASS (ghi trước)

1. **B1** dựng MP573 golden. PASS khi audit pass và trị số khớp partslist-04 (giống quy trình MU524/TS500). Rủi ro: PDF schematic vector, không có OCR trên cloud (ledger Colour Strip 4 ghi rõ). Phải đọc ảnh; ghi VERIFIED-ảnh.
2. **B2** tính tay trước, `gmk.py ac` một lượt tại ghép nối. PASS khi chênh gain tại nối < 0,1 dB và đỉnh mức không làm slot 1 vượt clip ở +4 dBu nominal (số cụ thể lấy từ MP573 setup guide).
3. **B3** `gmk check` cho netlist ghép. PASS khi audit và check_sync PASS cả hai board.
4. **B4** oracle MP573 so SPICE/`ac`. Mốc DSP theo AGENTS 4a.
5. **4b**: CPU đo bằng thread time. Ngân sách: tổng ≤ 8% một core stereo 48k (đề xuất, chờ duyệt). ColourStrip ~100 ns/frame là thấp; MP573 là khối phi tuyến duy nhất mới thêm.

## Kill criteria
- B1 không dựng đủ ref sau 2 lượt đọc schematic → dùng MP566 hoặc bỏ front, ghi gap.
- B2: MP573 đưa slot 1 vào clip ở mức nominal → thêm pad vào B2 (ghi lý do), không sửa Palette.
- B6: clamp tương đương LPF tĩnh dưới ngưỡng tai → bỏ.

## Cần Thang chốt
1. Duyệt bỏ S1 và K1 (dùng nối tiếp MP573 → Palette, thứ tự khe có sẵn)?
2. VCA = SS VCA 2181 (có sẵn Derr det, rất nhẹ) hay CP4500 2180A (có Mix/HP/HF lift, nặng hơn)? Đề xuất SS VCA.
3. B5 Blend và B6 FATSO clamp: làm sau B4, hay bỏ hẳn? Đề xuất để sau B4.
4. X xây trong thư mục nào: copy `ColourStrip` sang `V STRIP NAVY BLUE DSP` rồi thêm board MP573 (đề xuất), hay xây từ đầu?
5. Sound brief ở v1 mục 7 vẫn dùng cho X, trừ dòng 4 (HF clamp) nếu B6 để sau.
