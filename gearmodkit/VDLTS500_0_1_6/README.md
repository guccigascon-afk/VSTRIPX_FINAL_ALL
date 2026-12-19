# VDLTS500

Mô phỏng Sound Skulptor TS500. Trạng thái, cách kiểm và giới hạn: `START_HERE.md`.

Build (Windows, cần Python 3, Visual Studio C++, CMake, JUCE tại máy):
```
SAT_BASE.bat check .
SAT_BASE.bat build . --juce C:\JUCE
```
Runtime lấy từ VDL SAT DSP Base 1.0.0 (nguồn gốc: `UPSTREAM_SOURCE.json`). Tham số plugin: `drive`, `speed` (tape speed), `mode`, `eq` (Bias/EQ), `output`, `bypass`. Không có GUI riêng, dùng bảng tham số của DAW.
