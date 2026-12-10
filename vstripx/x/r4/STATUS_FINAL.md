# V-STRIP X r4b — STATUS FINAL (2026-12-10)

## r4b là gì
r3 + (1) MP573 chạy 1x host khi host >= 88.2 kHz, (2) cập nhật pot kiểu Sherman-Morrison-Woodbury (sửa CPU chạy theo nút Gain), (3) chính sách Newton nới (refresh LU it==1, residual 1e-7), (4) bypass từng khối + SC Off, (5) staging: pad -16 dB trước LA502/MU524 + make-up sau (kDynPadDb, lùi = 0), (6) AVX2/FMA gemv trong MP573 (tự dò CPU, có fallback). Nguồn: VDLVStripX_0_1_0r4b_src.zip.

## Đã tự chạy (số thật)
- Cloud Linux, r4b: ctest 3/3 (alloc=0), verify_x 17 PASS rc=0, pluginval strict 10 SUCCESS, VST3 validator 47/47.
- MSVC máy Thang, min của 3, r3 -> r4b: 48k nominal 37.5 -> 28.3 %; 44.1k 32.8 -> 25.8; 96k 68.8 -> 39.6; 44.1k g10 l5 59.8 -> 42.2; 48k g10 l10 111.5 -> 94.7; 96k g10 l5 141.6 -> 63.5; 96k g10 l10 253.5 -> 108.2. ctest r4b MSVC 3/3.
- Null (render float): r4b pad 0 vs r3 ở 44.1/48k: -135..-156 dB; AVX2 vs scalar: -145..-178 dB. Ở 96k khác r3 có chủ đích (MP573 1x). Với pad -16 dB: null vs r4 -54 dB (mặc định), -43 dB (Compress 40) = âm đổi có chủ đích.
- MP573 đứng riêng, r3 vs r4b ở 96k: null <= -200 dB ở 20/30/50 Hz +4 dBu, 50 Hz +20, 1 kHz +4/+20, 15 kHz, 60 Hz/1 kHz gain 10; H2/H3 giống hệt.
- H2/H3 chuỗi đầy đủ 44.1k: 60 Hz -6 dBFS H3 -10.4 -> -27.7 dBc (staging), 1 kHz -6 dBFS H3 -12.4 -> -50.7 dBc.
- Thử và loại (đo, ghi DECISIONS_r4b S7-S10): solveCores, -march v3 (3-4 %), MP573 1x ở 44.1/48k (null -32 dB, FR -4.7 dB @20k), TS500 2x (FR -0.79 dB @15k, alias xấu hơn, latency lệch), giảm bậc MP573 (tối đa ~13 % MP573), MP573 thích nghi (cận trên 28 -> ~22 % MSVC).

## CHƯA kiểm
- Chưa nghe/ABX bản r4b nào (chưa ai nghe staging -16 dB; đó là quyết định kỹ thuật chưa nghe).
- Chưa so với phần cứng hay plugin tham chiếu.
- audit-4b với oracle ngspice chưa chạy lại cho r4b (bộ chạy cũ mất); chỉ có bằng chứng MP573 r4b trùng r3 (null <= -200 dB), và r3 đã PASS audit-4b.
- pluginval và validator chưa chạy trên bản MSVC r4b (chỉ Linux).
- Chưa kiểm chéo từng donor (TS500 0.1.6, MU524 1.2.1, LA502) trong chuỗi ghép ngoài same_files/verify_x; vùng MU524 > +10 dBu vẫn là ngoại suy (donor doc).
- Chưa có .vst3 Windows r4b trên cloud.
- Chưa đo alias/FR r4b ở mọi tốc độ ngoài các điểm trong verify_x.

## Giới hạn đã biết
- CPU MSVC: 28 % nominal 48k, 95 % ở 48k Gain 10 Level 10 (mục tiêu 10 %/25 % KHÔNG đạt). Sàn CPU: bỏ hẳn MP573 thì TS500+driver+dynamics vẫn ~10 % trên cloud.
- Staging pad -16 dB đổi âm vùng nóng so với r4 (null -54 dB).
- 96k: MP573 1x khác 2x 0.06 dB @20k; overload null -36..-41 dB.
