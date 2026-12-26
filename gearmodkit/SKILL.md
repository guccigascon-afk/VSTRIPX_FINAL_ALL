---
name: gear-mod-kit
description: "Dựng và kiểm chứng mô hình DSP analog-modeling (C++/JUCE/VST3) từ netlist gear thật — netlist → ngspice + nodal DK → C++, gate máy kiểm (gmk.py check/lock/audit-diff/curve-check/audit-4b/dk bridge). Dùng khi làm white/grey-box emulation, mod mạch donor, kiểm model linh kiện, rút gọn CPU, hoặc người dùng nhắc gmk, gate, Gear Mod Kit, VDL, ROLE: HW, ROLE: DSP."
compatibility: Any agent that can run shell commands (Claude Code, Codex, Gemini CLI, Cursor...). Needs Python 3 with numpy and scipy, ngspice, a C++17 compiler; Node.js for the graph digitizer; CMake and JUCE 8 to build VST3.
---

# Gear Mod Kit 0.16.31

## Vào việc
1. Đọc `kit/AGENTS.md` (luật, 4 lớp Oracle). Không đọc cả chat.
2. Vai theo dòng mở chat: `ROLE: HW` → `skills/gmk-hw/SKILL.md`; `ROLE: DSP` → `skills/gmk-dsp/SKILL.md`; Project / gate / lỗi `check` → `skills/gmk-gate/SKILL.md`. Runbook: `kit/stages/S0_init.md` .. `kit/stages/S5_release_gate.md`; cờ CLI: `kit/README.md`.
3. Tool: `gmk.py` = `python -X utf8 -I <thư mục skill này>/kit/tools/gmk.py` (Windows) hoặc `python3 -I <thư mục skill này>/kit/tools/gmk.py` (macOS/Linux; `<kit>` = `<thư mục skill này>/kit`). Cần numpy, scipy, ngspice, g++. Chạy từ cwd sạch, trên bản copy.
4. Trước khi tự viết script hay đọc số bằng mắt: tra `kit/TOOLS.md` (đồ thị → CSV, PDF, fit). `gmk.py doctor` in tool nào thiếu và cách cài.
5. Trạng thái nằm trong file: người dùng gửi lại `DECISIONS.md` mỗi thread mới. Chỉ báo "xong" khi đã cập nhật `DECISIONS.md` và dán khối `gmk.py check --root <Project>`.

## Không làm
Không điền `.model`/trị số từ trí nhớ; không đọc đồ thị bằng mắt; không chạy `selftest` khi chưa sửa `kit/tools/*.py` hay `gmk_dk_runtime.h`; không nói "xong/khớp" khi chưa có output lệnh.
