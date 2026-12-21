# VDLTS500 0.1.6: đọc file này trước

Plugin JUCE/VST3 mô phỏng Sound Skulptor TS500 (tape simulator, 500 series). Là bài nghiệm thu của Gear Mod Kit. Đích: nghe như máy thật (ngưỡng tai người), rồi CPU thấp, rồi mới khớp số. Không có máy thật trong tay: chỉ dùng nguồn công khai.

## Chuỗi tín hiệu
T1 (OEP Z3002) → DRIVE → pre-emphasis → clamp Lo/Mid/Hi → U3b → HD1 (cuộn lõi sắt) → playback → head bump → low-pass → de-emphasis → P2 (Output) → class A (Q1/U13) → T2. Oversampling 4x (2x từ 176,4 kHz), Mid dùng ADAA, latency 77 mẫu (71 ở ≥176,4 kHz). Lớp fit lõi HD1 (`kHd1CoreFit`) đang TẮT.

## Trạng thái (15/12/2026): CHƯA phát hành

`check --release` PASS chỉ nói bằng chứng máy đầy đủ, không có nghĩa là phát hành được: còn nghe, DAW, Windows và các mục UNVERIFIED dưới đây.
| Đã kiểm | Kết quả |
|---|---|
| Số đo máy thật (`tests/bench_jpk.cpp`) | 23/23 PASS |
| `tests/product_test.cpp` | 19 PASS, 0 FAIL |
| `tests/check.py` (realtime, không cấp phát, bypass PDC 77) | PASS |
| `check_sync.py` (hằng số khớp netlist) | 59 hằng, 0 lệch |
| Sản phẩm so Oracle, Mid 1 kHz −20…+6 dBu | không SỬA (`tests/audit4b_TS500_mode1_r12_p1fix.txt`, P1=0,525886) |
| VST3 Linux, pluginval strictness 10 | SUCCESS (chạy trước khi sửa tầng class A) |

Còn lệch so Oracle (`tests/diag_4b_sweep_20261215.txt`): +10/+12 dBu vài hài cao lệch ở mức −50…−70 dBc; Hi từ +6 dBu null −41…−38 dB; 15 kHz lệch pha khoảng 6,6°; 40 Hz null −23 dB do lệch pha (dư sau bù −73 dB).

Chưa kiểm chứng (UNVERIFIED): card zener Z2V4 (đổi BV ±5 % lệch hài 1,6…2,2 dB ở 0 dBu Hi), transistor 2N6488 (đổi hFE cả dải: dưới ngưỡng), lõi T1/T2 (T2 giả định 10 H), tải sau T2 10 kΩ.

Chưa làm: build Windows/macOS, chạy trong DAW, nghe thử.

## Chạy kiểm (g++ C++17, Python 3; chạy trong thư mục này)
```
g++ -O2 -std=c++17 -Isource tests/bench_jpk.cpp -o bench && ./bench      # RESULT PASS
g++ -O2 -std=c++17 -Isource tests/product_test.cpp -o prod && ./prod     # RESULT PASS
python3 tests/check.py
python3 ../kit/tools/check_sync.py netlist/TS500.net source/ModelData.h sync_map.tsv --board MAIN
python3 ../kit/tools/gmk.py check --root . --release
```

## Đọc tiếp
`DECISIONS.md` (sổ quyết định; mục mới nhất ở cuối thắng mục cũ) · `netlist/TS500.net` (nguồn trị số linh kiện) · `docs/TS500_HW_EVIDENCE_FORUM.md` (số đo máy thật) · `source/RawBlocks.h`, `ModelData.h`, `Ts500Circuit.h`, `DspCore.h`.
