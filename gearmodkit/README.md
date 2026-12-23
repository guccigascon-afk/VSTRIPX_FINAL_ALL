# Gear Mod Kit 0.16.31

Từ netlist của gear thật → ngspice + nodal DK → C++/JUCE (VST3), có gate máy kiểm (`netlist -> ngspice + nodal DK -> C++/JUCE VST3`).
Dành cho người làm mạch (white-box), không cần biết C++ để chạy gate; agent AI làm phần viết code theo `SKILL.md`.

## Chạy thử (5 phút)

Đã kiểm trên Ubuntu 24.04 (ngspice 42, g++ 13, numpy 2.5, scipy 1.18). Windows: CI đi từ netlist tới VST3 + pluginval bằng Visual Studio. macOS chưa kiểm.

Windows (cài một lần, mở PowerShell thường, không cần biết C++): Python từ python.org (tick "Add python.exe to PATH") rồi `py -m pip install numpy scipy`; `choco install ngspice cmake`; Visual Studio Build Tools, chọn "Desktop development with C++"; JUCE (`git clone https://github.com/juce-framework/JUCE C:\JUCE`); pluginval (github.com/Tracktion/pluginval/releases). Chạy `python kit\tools\gmk.py doctor`: thiếu gì nó in đúng cách cài. Đường dẫn có dấu cách hoặc chữ Việt dùng được (CI kiểm). File bằng chứng ghi bằng PowerShell 5.1 `>` (UTF-16) cũng được gate đọc.

```bash
sudo apt install ngspice g++ python3-pip
pip install --break-system-packages numpy scipy
cd gearmodkit                      # thư mục chứa README này
python3 -I kit/tools/gmk.py check --root fixtures/handwritten_ref --release   # fixture mẫu viết tay, mong đợi: => PASS
```

Gear của bạn mà ra `ACCEPT_PENDING` nghĩa là có mục phải do người duyệt (`--approvals FILE` nằm ngoài Project), không phải lỗi.

## Bắt đầu gear của bạn

```bash
python3 -I kit/tools/gmk.py init ../MyComp --name MyComp --code MyC1 --comp-base
python3 -I kit/tools/gmk.py stage next --root ../MyComp     # in đúng việc kế tiếp
```

Project mới `check` sẽ FAIL "no netlist" cho tới khi bạn `gmk.py lock <netlist.net>`: đó là bước đầu, không phải hỏng.
Làm theo `kit/stages/S0_init.md` → `S5_release_gate.md`. Làm với agent: mở chat bằng `ROLE: HW` hoặc `ROLE: DSP`.

## Cài vào agent (Claude, Codex, Gemini CLI, agent khác)

Gói slim (`gearmodkit_<phiên bản>_slim.zip`) giải nén ra đúng một thư mục `gear-mod-kit/` theo chuẩn mở Agent Skills (agentskills.io).

Một lệnh (đã đo với skills CLI 1.12.2), chạy trong thư mục project:

```
npx -y skills add <đường dẫn>/gear-mod-kit --skill gear-mod-kit -a claude-code -a codex -a cursor -a gemini-cli -a github-copilot -a windsurf -a opencode --copy -y
```

| Agent | Thư mục nhận skill | Đã đo (23/12) |
|---|---|---|
| Claude Code | `.claude/skills/` (hoặc tự chép vào `~/.claude/skills/`) | npx chép đủ 193 file, gate mẫu `=> PASS`; `claude plugin validate` 2.1.356: passed |
| Codex, Cursor, Gemini CLI, GitHub Copilot, Windsurf, OpenCode | `.agents/skills/` dùng chung (Codex: gọi bằng `$gear-mod-kit`) | npx chép đủ 193 file, gate mẫu `=> PASS` |
| Codex, tự kiểm thêm | `<project>/.agents/skills/` hoặc `~/.agents/skills/` | codex-cli 0.179.0 thấy skill |
| Gemini CLI, không dùng npx | `gemini skills install <đường dẫn>/gear-mod-kit` | 0.74.1 cài, liệt kê được, gate mẫu `=> PASS` |
| Agent khác chạy được lệnh | để đâu cũng được, bảo agent: "Đọc `gear-mod-kit/SKILL.md` rồi làm theo" | chưa kiểm từng loại |

"Cài được và gate chạy" chưa phải là "LLM đã dùng được": chưa có lượt LLM nào chạy trên các agent này. Cursor, GitHub Copilot, Windsurf, OpenCode mới đo ở mức file được chép đúng thư mục, chưa mở app để xem nó nhận skill.

Luật nằm trong lệnh `gmk.py` (exit code), không dựa vào hook của riêng hãng nào.

## Tra cứu

- Việc nào dùng tool nào (số hóa đồ thị, PDF, fit): `kit/TOOLS.md`.

- Luật làm việc: `SKILL.md`, `kit/AGENTS.md`. Lệnh và cờ: `kit/README.md`.
- Fixture mẫu: `fixtures/handwritten_ref/` (mẫu DSP viết tay; các gear thật gồm `VDLTS500_0_1_6` đã chuyển sang `gmk-gears`). Build VST3 cần CMake + JUCE 8.0.12 (bản CI đang dùng).
- Kiểm chính kit (chỉ khi sửa tool, ~10 phút): `python3 -I kit/tools/gmk.py selftest`.
- Trước khi gọi là xong: `python3 -I kit/tools/gmk.py freeze --root <Project>` tự chạy lại bằng chứng, mong đợi `=> FROZEN`.
- Gate PASS **không** chứng minh giống máy thật hay không còn alias: xem mục "Còn mở" trong `DECISIONS.md` của gear.
