# WIP: Phase 2.1, theta-damping 15 kHz @ 96 kHz (dừng 2026-12-24, chờ plan chốt)

Runtime: `178aaed`. Patch thử: `phase2_1_runtime_solver.patch` (áp ở worktree riêng, CHƯA vào kit). Gear: header có sẵn trong `gmk-gears` (MP573_R2 MIC10, AB528, rude_tube), build `-O2 -mavx2 -mfma -DGMK_TK_OFF`.
Script: `nm*.py` (NMR của `gmk.ospick.nmr`, ref = lõi theta 0,5 ở 16x), `den.cpp` (FTZ), `bit.cpp` (so từng bit, chưa chạy xong). Đường dẫn trong script là của máy đã đo.

## Đã đo
- **Tái hiện:** `lyap 96000 15000 0 .3`, hai model lệch đầu vào 1e-9: null -17 .. -9 dB ở 0 dBFS, -10 .. -6 dB ở +3 dBFS. 192 kHz và 384 kHz, 0 dBFS: -176 .. -179 dB.
- **theta hết hỗn loạn:** 0,5263: -179 .. -181 dB ở 0 dBFS, còn -27 -> -117 dB ở +3. 0,5556 và 0,625: -179 dB trở xuống ở cả hai mức.
- **Phần không phải hài trong dải nghe, 15 kHz 0 dBFS:** 2x -15,1 | 2x theta 0,5263 -34,5 | 2x theta 0,5556 -36,9 | 4x -34,9 | 8x -62,6 dBc (nhãn 2x/4x/8x = lõi 96/192/384 kHz).
- **Giá ở 20 kHz, -40 dBFS, so lõi 1536 kHz:** theta 0,5 -0,111 dB / -6,51 độ | 0,5263 -0,381 / -6,22 | 0,5556 -0,674 / -5,74 | 0,625 -1,320 / -3,99.
- **NMR, MP573 P1=0,5 (<= 0 là không nghe ra):** 0 dBFS, cymbal 5-16 kHz: 2x +13,8, 2x theta 0,5263 +14,0, 4x -2,5, 4x theta 0,5263 +2,2. Nốt cao 3,1 kHz: +9,6 / +10,2 / -16,4 / -13,7. theta >= 0,5556 làm cymbal và full mix ở -18 dBFS từ dưới ngưỡng (-8,1 / -9,1) lên trên ngưỡng (+4,1 / +2,9).
- **Giảm chấn riêng vài trạng thái** (prototype 23/12: 13,14 | 14 | 13,14,16 | 14,16), 2x, 0 dBFS cymbal: +13,3 / +15,7 / +13,5 / +14,6; cũng không đạt.
- **AB528, rude_tube:** ở 0 dBFS theta không chuyển ca nào từ trượt sang đạt.
- **`os-pick` MP573 (`--no-auto`, -18 và 0 dBFS), rc=1:** ca xấu nhất đều ở P1=1, 0 dBFS: 2x +45,2, 4x +22,7, 8x +5,8 dB. Ở P1=1 CHƯA thử theta.
- **FTZ/DAZ:** không guard, mạch RC tuyến tính ở đuôi im lặng tốn 0,13 -> 5,3 % CPU, mạch diode 1,2 -> 10,8 %; MP573, AB528, rude_tube không đổi khi im lặng tuyệt đối. Hai base plugin đã đặt `juce::ScopedNoDenormals` ở đầu `processBlock` (COMP `PluginProcessor.cpp:36`, SAT `:22`), nên patch không thêm được gì trên đường plugin.

## Chưa xong
- So từng bit theta=0,5 với bản cũ (mono, stereo, AVX2, SSE2, kernel đèn): `bit.cpp` đã build, bị dừng giữa chừng, KHÔNG có kết quả.
- theta ở P1=1. Test hồi quy trong kit: chưa viết. Selftest: NOT RUN (chưa sửa file nào trong `gearmodkit/kit`).
- Nghi (đọc mã, chưa chạy): `setTheta()` gọi trước `prepare()` bị bỏ qua ở mạch nhiều stage; gọi sau `prepare()` thì các anchor SMW của núm vẫn theo theta cũ.
