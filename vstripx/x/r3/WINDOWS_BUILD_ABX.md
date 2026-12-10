# V-STRIP X 0.1.0-r3 — Windows build + ABX (chạy trên máy BATROC; cloud không làm được)

## 1. Build (Developer PowerShell for VS, MSVC x64; JUCE ở C:\JUCE được CMakeLists tự nhận)
```
cd "<thư mục giải nén VDLVStripX_0_1_0r3_src.zip>\vsx"
cmake --preset x64-release
cmake --build --preset x64-release
ctest --test-dir out\build\x64-release --output-on-failure        # kỳ vọng 3/3 (native_check, sc_check, callback_check)
& "$env:USERPROFILE\tools\pluginval\pluginval.exe" --strictness-level 10 --validate-in-process --validate "out\build\x64-release\VDLVStripX_artefacts\Release\VST3\V-STRIP X.vst3"
out\build\x64-release\bench.exe 48000 10                          # CPU %, so với cloud Xeon 22,8 % (r3b) / 17,8 % (r2)
out\build\x64-release\bench.exe 48000 10 gain=10 level=5
```
Đạt = ctest 3/3, pluginval SUCCESS, CPU ghi lại (không có ngưỡng cứng; báo nếu nominal > 25 %).
Cài: copy `V-STRIP X.vst3` vào `C:\Program Files\Common Files\VST3\`. Xóa bản cũ `0_1_1wip` nếu còn.

## 2. Nghe nhanh trên DAW (10 phút, quyết định freeze)
Mặc định: Gain 0, Compress 0, Drive 5, Output 0, Timing Auto, SC Stock. Mức vào −18 dBFS RMS.
| # | Bài | Kỳ vọng (sound brief) | Fail nếu |
|---|---|---|---|
| 1 | Bypass vs plugin, mọi knob mặc định, mix đầy đủ | gần trong suốt, mức giống (cal −18 → −18,00 dBFS) | nghe đổi mức/âm sắc rõ, click khi bypass |
| 2 | Bass/kick DI, Gain 0 → +10 | nửa trên knob thêm "LF weight" (H2 lõi biến áp), không vỡ | bass mỏng đi, rè, méo HF |
| 3 | Vocal, Compress 0 → 10, Timing F/S/A | opto/vari êm, transient lọt, release Auto tự nhiên | bơm, méo khi nén sâu, nhảy mức khi đổi Timing |
| 4 | Full mix, SC Stock / 90 / 90+6k ở Compress ~6 | 90: bớt nén theo kick; +6k: nén theo sibilance | không thấy khác biệt nào |
| 5 | Drive 0 → 10 (TS500) | bão hòa HF trước, đầy dần | aliasing (tiếng kim loại) ở 44,1 kHz với Drive 10 + Gain +10 |
| 6 | Automation: quét Gain/Output nhanh | không zipper/click | click |

## 3. ABX (chỉ khi bài 2 còn nghi): r2 vs r3b, Gain +10, bass DI −18 dBFS
- r2 = `VDLVStripX_0_1_0r2_linux_vst3` (chỉ Linux) → trên Windows build r2 từ `VDLVStripX_0_1_0r2_src.zip`, đặt tên khác.
- Foobar2000 ABX hoặc DAW 2 track cân mức (đã cân trong DSP, gain lệch 0,000 dB), 16 lượt. ≥ 12/16 = nghe ra.
- Ghi kết quả vào `x/DECISIONS_X.md` mục Open → Listening.
