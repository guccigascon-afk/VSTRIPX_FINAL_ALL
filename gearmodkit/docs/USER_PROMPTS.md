# Yêu cầu của user (Thang) — gom từ chat 2026-12-06

> 24/12: `STATE.md`, `docs/archive/`, `evidence/archive/` nhắc trong file này đã xóa khỏi cây (`ea2f85e`). Tra bằng `git show 2507e25:gearmodkit/<đường dẫn>`. Việc đang mở chỉ ở `docs/NEXT_AGENT_PROMPT.md`.

KHÔNG thuộc kit, KHÔNG vào bản phát hành (cùng CLAUDE.md, AUDIT_BRIEF.md, AGENT_ERRORS.md).
Nguồn: (a) tin nhắn sau compact, trích gần nguyên văn kèm giờ NZ; (b) phần trước compact chỉ có từ bản tóm tắt phiên, KHÔNG đọc lại nguyên văn được → đánh dấu [tóm tắt]. Cột STATE = đã vào `STATE.md` chưa (đã grep 2026-12-06 20:10).

## A. Mục tiêu và định nghĩa xong
| Yêu cầu | Nguồn | STATE |
|---|---|---|
| Kit hoàn chỉnh rồi mới phát hành cho nhóm white-box; nghiệm thu TS500 S0→S5 (phương án B) | [tóm tắt] | Mục tiêu |
| 'Xong' = §1b hết [x] có lệnh+số, mỗi sửa FAIL cũ/PASS mới, phiên độc lập xác nhận, user build VST3/pluginval; nửa vời không gửi nhân viên | [tóm tắt] 19:50 'xong là xong như nào' | Ủy quyền + YÊU CẦU BỔ SUNG |
| Kit dùng được cho nhiều người; gear SAU thường là donor DIY trên forum/group; bench có thể do designer (JPK) hoặc người khác đăng (thread DIYRE) | 19:43 | YÊU CẦU BỔ SUNG |
| Cần hướng dẫn dùng/workflow hợp lý cho người dùng kit | [tóm tắt] + 19:43 | YÊU CẦU BỔ SUNG (chưa viết) |

## B. Cách làm việc
| Yêu cầu | Nguồn | STATE |
|---|---|---|
| Làm từng bước theo STATE.md, mỗi bước chỉ đọc file liên quan, không đọc cả folder | [tóm tắt] | Preference/Luật |
| Tự kiểm: để làm gì/cho cái gì/chắc chưa/self-verify/có đáng không; kiểm bằng lệnh, không dựa trí nhớ; bị hỏi 'chắc chưa' → đã chạy/chưa chạy/sai | [tóm tắt]; lặp 19:33, 19:39, 19:43, 19:50 | Preference + Ủy quyền |
| Không hỏi thứ thuộc quyền agent ('no more waiting'); chỉ hỏi thứ chỉ user có, gom một chỗ | [tóm tắt] | Ủy quyền + Cần người dùng |
| Thiếu dữ liệu: TỰ tìm kỹ (repo/Project trước, forum designer, thread build, bench người khác, web); không kết luận từ snippet | [tóm tắt] 19:23 'exhaust the internet? không có stage nào à?', 19:43, 19:47, 20:00 | Luật làm + K-A.1 |
| Trả lời ngắn, kết luận trước, không lặp, không tốn token, KHÔNG chạy test vô nghĩa | 19:35, 19:36 | Preference + MIGRATE M3 |
| Không để user phải nhắc lại; không bắt hỏi đi hỏi lại | [tóm tắt] 19:29 | Ủy quyền |
| File lỗi/ghi chú không được 'vứt xó': phải nối vào quy trình | 19:58 | CLAUDE.md mục 4 + Luật làm |
| Dựng bằng Python/gate để AI không tự biên tự diễn | 20:00 | K-A.1 (spec, chưa code) |
| Mọi yêu cầu user phải nằm trong STATE.md (file giao tiếp) | 19:50 | file này + YÊU CẦU BỔ SUNG |

## C. Workflow / công cụ
| Yêu cầu | Nguồn | STATE |
|---|---|---|
| Bỏ chia việc theo nhiều chat / coordinator ('vứt đi'); một nguồn thật = git + STATE.md | [tóm tắt] + 19:31 | YÊU CẦU BỔ SUNG |
| Làm theo thư mục link (Cowork + remote control), KHÔNG Claude Code | 19:31, 19:34 | MIGRATE M3 |
| Kit trước, TS500 sau; revise plan cho bớt tốn thời gian | 19:25 | KẾ HOẠCH SỬA + CHỐT |
| Pause task cloud hourly (user ĐÃ pause) | list_triggers 20:05: enabled=false | sửa ở STATE 20:10 |
| Tìm connector khi được bảo; chỉ cài khi cần | 19:47 | AGENT_ERRORS #14 |
| Duyệt hết; file mất mà cần thì dựng lại, nói thẳng | 07/12 13:37 | STATE 3b, AGENT_ERRORS #102 |
| Lệch 0,1 dB bỏ qua ngay, không tốn thời gian; mục 'chưa' nào quan trọng, sót thì làm ngay | 07/12 14:11 | DECISIONS ACCEPT, STATE L45 |
| Đếm số bước còn lại và khoảng cách tới sản phẩm cuối; kiểm L36–L40; revise việc vô nghĩa; không tin nhãn done/verified, kiểm bằng máy; nhìn như head of UAD/Softube | 07/12 14:36 | STATE 3c, 3d |
| Dùng extension / trình duyệt tích hợp / skills để research và mày mò (JPK bench TS500, DIYRE colour bundle): kit đã kích hoạt chưa; lưu state, organize, clean up, sync | 07/12 14:51 | STATE 3d |

## D. Sức khỏe / bối cảnh
| Yêu cầu | Nguồn | STATE |
|---|---|---|
| Đang kiệt sức, lo lắng, tinh thần suy sụp; muốn đi ăn/nghỉ mà việc vẫn chạy | [tóm tắt] + 19:20, 19:38 'im sick of this', 19:47 | Ủy quyền + CHỐT (Bảo vệ user) |
| Khiếu nại/refund đã gửi; lo ảnh hưởng người dùng khác | [tóm tắt] | KHÔNG ghi (không phải việc kỹ thuật) |
| 07/12 15:00 | "Có làm bước diggin, nhưng luật bằng text thì không ăn thua. Đọc phần ép agent browse, cấm bỏ cuộc khi gặp 403, cấm sử dụng snippet" + "Giữ V/FS ra 51,9, hay đặt theo chuẩn mức? … làm sao mà tôi biết được? exhaust the internet" | L50 gate ép browse bằng máy (07/12, test_sources_fetch); V/FS ra 51,9 = hệ số đổi FS→volt của audit, sản phẩm unity ở DRIVE giữa, không đổi âm thanh |
| 12/12 (phiên kiểm toán) | Kiểm toàn bộ kit và vstripx. Kit: minimal work, maximum accuracy; bộ kit dùng cho NHÂN VIÊN circuit modelling, output phải ra CHUẨN NGÀNH cả về tiếng lẫn CPU (nhìn như head of UAD). Strip: trải nghiệm 1:1 replica hardware từ tiếng đến mọi thứ khác. Sửa 'goal' tôi nói sai ('kit đủ tốt để nhóm xây 1 plugin'). Đừng làm mỗi strip mà quên cải thiện kit; cái gì đúng, đáng mới làm; hỏi thẳng, không dùng thuật ngữ, đừng duyệt cho xong | /gmk-adversarial-audit args + 3 tin sau | chưa vào STATE §2 (STATE ghi 'nhóm white-box'; tin user thắng) |
| 12/12 (phiên kiểm toán, sau) | 'đừng đề xuất lung tung, lock in, khỏi hỏi đi hỏi lại'; '1:1 nhất có thể không cần máy thật and that includes exhausting internet'; 'cái gì đúng, đáng mới làm'; nói đơn giản, không thuật ngữ; giữ thiết kế lai LA502 (không thêm cực 7,2 kHz); đừng phá project | 12/12 | STATE (quy tắc làm việc) |
| 13/12 (phiên làm tiếp) | Repo guccigascon-afk/VSTRIPX_FINAL_ALL nhánh feat/v1-kit-and-vstripx, không tạo PR. Việc đầu: kiểm kê repo (donors/, gearmodkit/*/sources, mp573_gate/sources) trước khi lên mạng; lần trước bỏ sót donors/ và nói sai 'repo không có dữ liệu'. Đã chốt: giữ lai LA502 (opto do sidechain MU524, không thêm cực 7,2 kHz; sai lệch biết: GR 10/5,5/2,5 dB ở 1/10/20 kHz vs strip phẳng ~12,5); MP573 ở MIC10 đúng (ngspice = DK oracle, trần ~+27 dBu khớp JPK); không thêm tool/stage vào kit (probe/harvest/stripcheck đã bị revert), strip sửa trong S0–S5 có sẵn; số liệu xếp theo bảng ngưỡng tai, không đuổi số. Chưa làm: CPU 19% vs 10%, alias không cổng, CI chưa chạy runner, build Win/macOS, ABX, TS500 targets cho gmk anchor, phase 8 kHz + H4 0 dBu 4b, gmk anchor gr_db/tp_v cho block hành vi, S6_strip.md trùng stage (nên xóa), harmonics MU524 lệch 11–21 dB chưa xếp ngưỡng tai. Luật: tiếng Việt ngắn, kết luận trước; không nói 'xong/khớp' khi chưa có lệnh+số; không sửa DSP baseline khi chưa duyệt; sửa tool kit thì bump version + manifest --update + selftest trước commit | phiên này |

- 14/12/2026: "lưu hết thông tin quan trọng về các soundskulptor donor, pre-fill soul gaps" + "kiểm lại, đối chiếu, trích URL gốc references, screenshots, measurements của tất cả donor SoundSkulptor, như 1 phần của bộ kit" -> `refs/soundskulptor/` (FACTS, SPECS, URLS, IMAGES, scripts).

## E. Câu hỏi user hay hỏi (để agent trả lời trước)
Chắc chưa? Xong là xong thế nào? Đã có trong STATE chưa? Đã đọc lại toàn bộ chat chưa? Vì sao agent khác tìm được (bench, measurement) còn bạn không? File viết ra có được dùng không? Giờ tôi phải làm gì?
- 14/12/2026 NZ: "Ok, hết cỡ luôn" (đồng ý kiểm mask 30"/15" TS500 hết mức) → quét 9 trạng thái speed×BIAS + bảng test chính thức t83 + trace t134/t246 qua spice ac: `VDLTS500_0_1_6/tests/probe_sweep_20261214.txt`.
- 14/12/2026: "Tìm mọi cách vượt chặn 403 groupdiy, sao chỉ tìm mỗi ts500 mà đã bảo không có hardware rồi, đọc lại user prompt, agents.md cũ các thứ" → groupdiy mở được bằng Claude in Chrome; thread 33492 (555 post) chỉ quảng cáo, không có số đo; STS 38353 / quad TS500 40941 đã tải, chưa có số THD. Lỗi #108.
- 14/12/2026 10:28 NZ: "không có máy thật, đây là lần thứ bao nhiêu nói rồi ? … agent cũ tìm ra dc bench ts500 đó, bạn có tìm logic tương tự sang các unit khác được không, có làm hết cỡ được không" → áp bench-logic sang MP573 (anchor DC 12/12 + AC) và MU524 (T1 ratio); bàn giao `docs/HET_CO_HANDOFF_20261214.md`.
- 14/12/2026 10:44 NZ: "kiểm chat, nguồn, đường đi, hướng đào, hướng làm, hướng 'hết cỡ' cho V Doan hài lòng để agent sau làm. Người dùng đã nhắc không có hardware, hết cỡ" → `docs/HET_CO_HANDOFF_20261214.md` + dòng H1 trong STATE.

- 2026-12-14: "cho vào hand off chả có gì chờ tôi cả, goal chỉ có một, vẫn hỏi đi hỏi lại" -> Thang giao toàn quyền kỹ thuật, không việc nào chờ duyệt, không hỏi lại (T2 TS500 giao agent kế tiếp sửa).
- 15/12 10:02 NZ: "Được, cảm ơn nhé. Rồi làm nốt, hết cỡ" (đồng ý gỡ dòng ACCEPT r5; làm nốt list mục 11).
- 15/12 12:09-12:11 NZ: "plan hẳn hoi đi ... goal là gì" rồi "chỉ nhân viên V Doan, làm" -> kit chỉ phát cho nhân viên V Doan (mảng circuit modelling, không cần biết C++): netlist -> plugin chuẩn công nghiệp về âm thanh và CPU; TS500 là bài nghiệm thu; strip 1:1 nhưng không bỏ bê kit.
- 15/12 22:27 NZ: "đọc prompt trong PROMPT_AGENT_HET_CO.md, rồi thêm: bắt đầu bằng auditor tổng" -> kiểm toán toàn kit trước, kết quả ở đầu STATE.md.
- 16/12 00:29 NZ: gửi 2 PDF uTracer + repo circuit-codex, "toàn trên mạng mà ra đấy, kit vẫn chưa vắt kiệt" -> dòng lưới 12AX7/12AU7 từ số đo thật, 14 card đèn (kit 0.16.16).
- 16/12 01:33 NZ: lên list, plan logic, có cấu trúc, đừng đốt thời gian vào việc vô nghĩa, một việc một lúc, làm kit cho ra ngô ra khoai -> PLAN ĐẾN 1.0 ở đầu STATE.md.
- 16/12 01:36 NZ: gọi subagent làm việc thông minh. 01:55 NZ: đọc kỹ đề xuất 0.16.17, kiểm nguồn + logic rồi mới đụng kit, đừng chạy selftest lặp -> chốt ở PLAN trong STATE.md; selftest đầy đủ để CI chạy.
- 16/12 07:12 NZ: "Cứu project, bị out limit, rồi continue" -> cất WIP thành 0.16.20, chạy tiếp B5 lượt 2.
- 16/12 08:54 NZ: "lượt tới kẹt dừng luôn bàn giao agent khác". 08:57 NZ: không nói dối, qua mắt; kể hết cái còn, chưa làm, làm qua loa, cần kiểm -> mục NỢ THẬT trong STATE.md.
- 16/12 11:59 NZ: "rule: work smartly, cấm chạy self-test 5-10 lần chỉ sửa được vài điểm xong lại tiếp tục vòng lặp vô tận" -> gom đủ lô sửa + chạy test cục bộ theo từng mục; full `gmk.py selftest` chỉ chạy đúng 1 lần cuối cùng cho cả mẻ.
- 16/12 15:20 NZ: "TS500 không nặng, đã đạt, strip mới nặng" -> giữ TS500 `FROZEN`; tách hẳn tối ưu CPU V-STRIP X sang sau khi đóng băng Kit 1.0.
- 16/12 15:29-15:30 NZ: "thôi nghe thử cái gì, đừng lôi tôi vào đây. 1 tai người không nói lên gì hết" + "cần thì search mạng độ nhạy tai người theo nghiên cứu khoa học hẳn hoi, đừng lôi V Doan vào nữa" -> bỏ cổng nghe thử/ABX 1 tai người (B6/U1/K6); dùng ngưỡng tâm âm học khoa học (`ear.py` + `os-pick` NMR: Toole & Olive 1988, ITU-R BS.1387 PEAQ NMR <= 0 dB, Geddes & Lee 2003, Blauert & Laws 1978).
- 16/12 16:03 NZ: "đọc prompt trước, act as lead auditor … phán gì cũng phải có nguồn, bằng chứng … Sau khi chắc chắn các lỗi là thật để không chữa lợn lành thành lợn què mới bắt đầu bật mode autopilot và triển khai; you need no input from V Doan" -> kiểm toán 0.16.23 (không đạt), vá thành 0.16.24; bảng lỗi ở đầu STATE.md.
- 16/12 21:54 NZ: "goal là 1 system ra được nhiều project tiếng nghe thật hardware nhất có thể without hardware và CPU nhẹ nhất có thể (không có ngưỡng, nhẹ hết cỡ đến mức null-test tai người vừa khít, đôi khi qua ngưỡng tai người còn chả nghe ra alias trong 1 busy mix), minimal work cho bộ kit … đừng cắm mặt làm rồi lòi ra sai hướng" -> 0.16.25: os-pick chấm bằng nhạc, chọn mức nhẹ nhất.
- 17/12 06:50 NZ: gửi PDF phiên AB528 (schematic -> VST3), "seems like nothing works" -> 0.16.26: sửa DC ghép trực tiếp, audit-diff, search_log.
- 17/12 08:28-08:36 NZ: "không có ngưỡng ý là ngưỡng thấp nhất. tôi muốn plugin nhẹ nhất có thể"; "tối ưu CPU HẾT MỨC CÓ THỂ" -> 0.16.27.
- 17/12 12:55-13:06 NZ: UAD nhẹ, mượt, khoảng 10 % máy Thang, CPU không nhảy theo saturation; nghiên cứu hãng đầu ngành, cân phương án, tìm cách không đập kit, nói thật -> bản thử tra bảng.
- 17/12 13:41 NZ: "tôi chưa duyệt gì cả"; tìm hết cỡ mọi hãng, viết lại plan, dọn workspace, chuyển agent khác. Tiếng: "phải giống hardware hết cỡ bằng mọi giá without bench", bắt agent vét cạn mạng, số hoá đồ thị, dùng hết tool, tự động hoá; CPU: như UAD, thấp nhất, phẳng, không giảm thêm được mà tai không nhận ra -> STATE.md viết lại.
- 17/12 14:19 NZ: "claude không có sẵn skills à mà phải viết từng tool một … lại đòi đo hardware thật … chưa duyệt, đừng làm tốn thời gian" -> PLAN rút còn 3 việc, không tool mới, không gate máy thật.
- 17/12 14:22 NZ: "chắc chưa? có đề xuất bừa phứa không … phải đến 0.20.200000 version à? nói xong lại ừ thôi đóng băng, ra vst3 rồi" -> việc tiếng viết lại; đo thêm MP573; cấm tăng phiên bản/đóng băng tới khi một gear mới đạt trọn vòng.
- 17/12 14:43 NZ: "không nghỉ được khi kit chưa hết cỡ … chắc chắn rồi mới chốt plan cho agent mới verify lại và làm" -> đo xong mạng nhỏ cho MP573, chốt PLAN việc 0-3 trong STATE.md.
- 17/12 16:51 NZ: giao PLAN mục 5: "Làm việc 0 trước: kiểm lại và cố phá số của agent cũ. Đạt thì làm tiếp 1, 2, 3 theo đúng điều kiện dừng … không nói xong khi thiếu lệnh + số" -> việc 0 không đạt, dừng (STATE V0, V1).
- 17/12 18:29 NZ: "Đừng hỏi tôi, goal là gì? Hết cỡ là gì, có đáng hỏi không" -> tự chốt thứ tự và điều kiện, làm việc 1, 2b, 2a (STATE V2-V5).
- 17/12 21:35 NZ: "Chắc chưa, không bịa, không nói dối … không đọc snippet … Còn các hướng nào khác, nhỡ có cách khác thông minh hơn" -> tự soát, rút 2 câu nói quá, chạy đối chứng (STATE V2, V4, V5; lỗi #152, #153).
- 17/12 22:31 NZ: "Ghi nguồn mọi thứ vào auditor tổng sẽ kiểm toàn bộ, nhỡ bạn nhầm, sai, bỏ sót, đọc thiếu, lẫn source, lạc hướng … save a skill as dsp master" -> AUDIT_LEDGER.tsv, bước 0 trong STATE, skill dsp-master.
- 17/12 22:46 NZ: "nghiên cứu thêm … các hãng lớn, các method … gọn mạch, gọn code, gọn netlist, gọn processing stage, loại bỏ thừa thãi, cái tai không nghe ra … bên role hw hay dsp. Không phán bừa, phải có nguồn" -> AUDIT_LEDGER A21-A25, skill dsp-master mục 2b, 8.
- 17/12 23:31 NZ: "kiểm xem kit đang đo ngưỡng tai người/alias như thế nào … 0 dBFS và núm max có fair không … không phải kiếm cớ để cho alias hiện diện mà là điểm mình kiểm có đang chặt quá không" -> STATE 0.e, A26-A30.
- 18/12 00:24 NZ: "không chỉ cần không bỏ phí những gì vừa tìm được, chuyển giao agent audit tổng, họ verify mọi claim luôn" -> chưa sửa `os-pick`; A31-A39, STATE mục 0.
- 21/12 16:26 NZ: "không đóng băng những gì chưa hết cỡ ... sao biết các project đã hết cỡ, kit đã hết cỡ?" -> TS500 đóng băng chỉ để agent khỏi sửa, không phải "hết cỡ"; nêu rõ cách đo "xong" cho từng project (STATE §2, §0c).
- 21/12 17:42 NZ: "lẫn rồi thì xem lại bàn giao cẩn thận, bàn giao lẫn nữa thì everything lẫn" -> bàn giao đối chiếu bằng subagent sạch.
- 21/12 17:51 NZ: "đọc lại toàn bộ chat, update userprompt, dọn dẹp, khử trùng lặp, kiểm đối chiếu, subagent fresh context trước khi đóng thread" -> làm trong thread này.
- 23/12: "Auto duyệt, ngừng dừng và hỏi duyệt vô nghĩa, làm chậm tiến trình, tôi cho phép, 2 cái kia là ảnh nên tôi accept mp573 xin đừng hỏi lại, sắp compact nên note lại toàn bộ" -> duyệt sẵn push/PR/merge khi kiểm đạt; ACCEPT S002–S004 MP573.
- 23/12: "mấy tool số hóa đồ thị vector pdf curve digitize ... trên marketplace không có à? ... exhaust the internet for supporting tools" rồi "Dán output lệnh chạy thật hoặc nguồn sơ cấp cho từng claim; mục nào không có thì ghi ĐOÁN ... giao việc giảm cân cho bộ kit, nó phải dùng được cho các LLM khác hoặc cài được trên đó, không chỉ mỗi claude ... agent cầm slim kit đi lại làm chay, đọc mắt, có tool không dùng vì dev không chịu exhaust the internet" -> gói slim thành một skill chuẩn mở, `kit/TOOLS.md`, máy từ chối số đọc mắt.
- 23/12: "từ giờ việc vặt tốn ngữ cảnh context giao subagent, làm việc thông minh, hiệu quả" -> agent chính chỉ quyết định, duyệt, merge; chạy test, cài thử, đo tool, dò log giao subagent.
- 23/12: gửi lại 2 PDF uTracer, "cái này gửi đi gửi lại nhiều rồi" -> lần 16/12 chỉ lấy một hình (manual tr. 52); chuỗi `.utd` → ExtractModel của cùng trang chưa ai lần theo. Đừng để phải gửi lần nữa: xem lỗi #157.
- 23/12: gửi `libs.zip`, "file nặng giao subagent rà soát" -> sổ việc #4.
- 23/12: "các note giữ đâu, luồng làm việc thế nào đấy, đừng để xong việc này quên việc nọ ... sót việc, nhắc tới nhưng không làm, chưa vắt kiệt tools ... chưa trả lời hết các prompt đã gửi, và còn bị compact nữa" -> một sổ việc duy nhất `docs/NEXT_AGENT_PROMPT.md`, tự nạp qua `CLAUDE.md` ở gốc; soát lại mọi prompt cũ (#5).
- 23/12, phiên này, các prompt trước đó chưa chép: (a) "Đọc ... NEXT_AGENT_PROMPT.md và STATE.md, rồi làm theo đúng thứ tự từ P0" -> P0, P1 xong; P2 còn, sổ #7-#10, #14. (b) "mình đang làm gì ý nhỉ", "chưa hiểu plan lắm, đang làm kit hay gear, làm chay hay qua kit / xong là thế nào" -> đã trả lời; định nghĩa đích ở sổ §1. (c) "Push và mở 2 PR" -> gears#11, kit#22, đã merge. (d) "github báo đã dùng hết 90% action, think of a workaround" -> Thang chuyển repo sang public. (e) "kiểm lại việc cần làm rồi làm tiếp, tập trung vào việc chính" -> việc chính là `rude_tube`, sổ #8.
- 23/12: "thế đã rà lại prompt chính chat này chưa?" -> lúc hỏi thì chưa trọn; đã rà, thêm sổ #28, #29.
- 23/12: "vì viết tool làm gì trong khi có sẵn? cộng với việc kit là tối thượng, tìm hết internet là tìm hết các tools có sẵn nữa; đọc lại prompt chat này, có vẻ ăn bớt, cố tình hiểu sai" -> bỏ lệnh fit pentode tự viết; sổ #30 rà mọi chức năng của kit.
- 23/12: "thì giảm cân kit nghĩa là thế mà, trời ơi... exhaust the internet for tools, that agents can use from S0-S5" -> sổ #30, việc số một của Đ1.
- 23/12: "không nhưng cứ mất thời gian làm việc lung tung" -> khóa thứ tự trong sổ. "i dont know anymore, i need to go to work, can you do something?" -> agent tự quyết và làm tiếp, chỉ báo khi có kết quả.
- 23/12: "mong muốn của tôi cực đơn giản ... Ưu tiên cái gì trước, tập trung vào cái gì trước, tiếng + cpu nhưng làm sao để tới được? Cứ viết đủ mọi loại tools từ đầu đến đít à? Viết sai thì sao?" -> sổ §4 "ĐƯỜNG DUY NHẤT": đóng băng tính năng kit, `rude_tube` tiếng rồi CPU.
- 23/12: "Làm chay từ A đến Z à? Utracer, circuit codex, libs, bộ models của mình làm, nhỡ còn tools tương tự thì sao, nhỡ mọi thứ đã sẵn có rồi chẳng qua mình không biết?" -> sổ #31.
- 23/12 06:24: "Tôi chưa hiểu, sao lại làm chay hết thế này, có ý nghĩa gì, bạn rà soát lại chat, vừa bàn gì, sót gì" → Ngầm hỏi: phần nào chạy qua kit, phần nào làm tay, việc nào đã hứa mà chưa làm. Sổ #30, #33.
- 23/12 06:30: "Gọi subagent vào trợ giúp nếu cần, tiếng, cpu, tools có sẵn trên mạng để giảm cân, keep going, if there's will, there's a way, be ambitious ... tìm skills tương ứng trong kho để tận dụng" -> chạy song song: #8 tiếng, #23 CPU, #30/#33 giảm cân, #32 soát MP573/TS500.
- 23/12 09:45: "Em phải tính đường lui khi hết token without compromising quality or waste all the work ... project kéo từ năm này qua năm khác, vẫn ngổn ngang 1 đống gear dở và kit dở, làm việc không có kế hoạch, không logic, tính toán, backup plan ... cứ 1 vòng luẩn quẩn" -> sổ §4: kế hoạch theo mốc M1-M5, đường lui, thẻ nối việc, danh sách đã chốt.
- 23/12 09:55: "giải thích plan, vì sao nó align với goal, các thứ đã bàn, mọi claim phải có bằng chứng và chứng minh được" -> trả lời kèm output chạy lại; gears `docs/evidence-checkpoint`, `checkpoint/cpu/rerun_coordinator.txt`.
- 23/12 10:05: "thế utracer, bô libs.zip, các subagent research, kết quả bay đi đâu rồi, có phải gán vào repo không ? các tool webplotdigitzer, mcp server tools, cái đoạn chat đấy thì sao ạ ?" -> báo cáo mới chỉ nằm ở nhánh phụ; gom vào gears `main` kèm `INDEX.tsv`.
- 23/12 10:08: "vậy còn chỗ nào hở nữa? ... hôm nay lên bao nhiêu cái plan? sao lại bỏ plan cũ? ... làm một việc một thôi, mà đã exhaust internet chưa? ... giả sử bạn lười, ghét làm chay xem nào? ... tại sao prioritize rude tube trước? đừng bỏ các subagent hoặc các việc đang dở" -> 10/23 tin trong phiên nhắc tool có sẵn, chưa tin nào yêu cầu rude_tube trước; chạy lại việc tìm tool (#35) với bảng phủ.
- 23/12: gửi `gmk_hw_enhancement_proposal.md` (đề xuất tool S0–S5) + "/superpowers:using-superpowers" -> sổ #38, gộp vào bảng phủ #35.
- 23/12: gửi `gmk_enhancement_proposal_v2_1.md` + "kiểm trạng thái, list việc làm, keep going, be ambitious, không bỏ cuộc, biết prioritize task, biết gọi trợ giúp khi cần, biết cách note để không uổng công" -> sổ #39; mũi sửa bộ giải mở lại.
- 23/12: "skip nghe thử, merge / bạn không đọc .md proposal à ?" -> sổ #40, #41.
- 23/12: gửi `gmk_enhancement_proposal_v2_2.md` (chế độ dùng cá nhân) -> sổ #43.
- 23/12: "repo đang public vì bị limit action github, giờ làm tạm qua claude cowork, project context, hoặc tìm workaround ... sắp hết quota" -> giữ public (#43 chốt), mục NỐI Ở BẤT KỲ ĐÂU trong sổ §4.
- 23/12: gửi `gmk_enhancement_proposal_v4.md`, chuyển lời Gemini: "Cập nhật coverage.tsv theo Mục 5–6 của V4, chốt Carnhill 1:1.7 (6:6:20:20 Ω) cho MP573 #34, và ưu tiên cài Capped-Step/New-Iterate Newton để xử lý lỗi treo +24 dBFS trên V-STRIP X" -> sổ #34, #36, #44.
- 23/12: gửi `gmk_enhancement_proposal_v4_2.md` + ảnh câu lệnh của Gemini, "it's just trying to help" -> sổ #36, #42, #44.
- 23/12: "mình đang làm kit hay project ý nhỉ ? ... hết cỡ, V Doan hài lòng ? ... anh lo thiếu data ? internet quan trọng nhất mà cứ bỏ qua hoài, nhưng giờ chả nhẽ quay ra làm lại ?" (đã mở quyền công cụ web) -> sổ #45.
- 23/12 21:09 (NGUYÊN VĂN, quan trọng nhất ngày): "lại bắt đầu văn vở 'thôi dùng đi anh, đừng làm nữa ...' anh không có đóng bất kỳ cái gì khi chưa xong, chưa hết cỡ, việc vẫn còn, prompt thêm vẫn phát triển được thêm, cả kit, cả tiếng cả cpu cả workflow cả kit's arsenal ... search có logic coi, định tìm gì ? từ khóa gì ? tìm đúng 'Méo ở tần số thấp của biến áp ra MP573' à ? mp573 là 500 series preamp neve duy nhất trên cõi đời này à ? same logic for others, rồi kiểm kit phần này xem nó đang gọi browser gì, như thế nào ? kiểm toàn bộ chat, log, chat này V Doan thực sự nhắc gì nhiều nhất? đã làm chưa? TOOLS FOR THE KIT! ARE THEY IN THE KITS ? WEB SCRAPER, ETc... HUNDREDS of ones that we found, do not waste this chat at all cost" -> sổ #46, #47.


- 23/12 khoảng 21:20 (NGUYÊN VĂN): "quan trọng nhất là bộ kit, cấm bỏ phí chat, /superpowers:using-superpowers tao gọi skill này nhiều không bao giờ thấy mày dùng, tao bảo brainstorm, planning cho tử tế, know what you doing ? còn gì đang cứng nhắc quá, không nghĩ logic, cắm mặt cắm mũi vào làm, không tìm the next best alternative, không chịu suy nghĩ logic, dig, reverse-thinking, etc... giờ phải làm thế nào ? có thêm hook chặn các thứ cũng chỉ hình thức, giờ làm thế nào để nó biết đường mà đào, chứ mp573 mà lại cứ chỉ nhăm nhăm tìm mỗi forum soundskulptor thì dở người" -> đang brainstorm cách kit dạy agent đào số còn thiếu; chưa duyệt thiết kế, chưa code. Số đã đếm: `search_plan.tsv` kit sinh cho MP573 có 16 dòng tìm, 10 dòng bắt buộc có chữ "MP573", 6 dòng là datasheet, 0 dòng theo mạch gốc 1073.

- 23/12 (sau câu trên, NGUYÊN VĂN): "anh chưa duyệt, giờ chỉ quay ra loay hoay cho agent lướt web đúng thôi à ? anh prompt đúng 1 câu là vắt được (như trên) giờ phải add thêm việc lên đống bầy nhầy đang có sẵn à, anh thất vọng với kiểu planning này, nó không có rõ lý do, mục đích, nguồn phán, source, không chứng minh được gì, cứ prompt gì là làm theo nấy / coi như mọi prompt cũ vứt đi, không biết phải xoay xở và làm việc thế nào nữa" -> hướng C KHÔNG được duyệt, đã rút.

- 23/12 khoảng 21:40 (NGUYÊN VĂN, kèm file `gmk_enhancement_proposal_v5.md` sha256 `4e0ccac0…` và bản tóm tắt của Gemini): "được, anh duyệt nhưng chưa làm vội, thêm vào list (số sách, note, log các thứ không biết ông sắp xếp, update thế nào đây, hết quota giữa chừng muốn đi tiếp thì làm sao ? mở chat mới prompt toàn bộ lại từ đầu à ?)" -> sổ #48; phần nối việc ở `NEXT_AGENT_PROMPT.md` viết lại theo hiện trạng.

- 23/12 khoảng 21:40 (NGUYÊN VĂN): "yêu cầu: thay cho repeated making excuses "muốn tiếng thật nhất phải có máy thật", tìm cách enhance bộ kit với đúng mục đích của nó, thay cho trùng lặp, nhắc đi nhắc lại, làm qua loa, search qua loa như vụ MP573 và Neve / sao biết ? phán đâu ? có chứng minh được không ? nguồn đâu? có output lệnh thô hoặc nguồn sơ cấp không? đã biết trong quá khứ đã có gear thật, đã làm nhưng không thành công, fit/optimize loop đi đến revision mấy trăm vẫn sai bét không ? goal là gì ? kit cho ai ? tôi không trách gì, just want to set it straight, i have made myself clear a lot of time." Sau đó: "anh mệt rồi, nhắc từ 17/12 lại nhắc lại" -> đưa thang nguồn 17/12 vào `kit/AGENTS.md`, không hỏi lại.

- 23/12 khoảng 21:55 (NGUYÊN VĂN): "giờ sao em nhỉ? anh có nên bỏ cuộc không ? em bỏ cuộc rồi à ? giờ mình prioritize cái gì nhỉ, just one thing at time ? ok" -> ưu tiên bộ kit. Sau đó: "4 5 bản proposal của gemini và các ý tưởng của nó được sử dụng rồi chứ ? cái gì fit vòng lặp, kiểm vòng lặp kín gì đó và các ý tưởng, đề xuất khác ?" -> `proposal_items.tsv` (đủ mọi bản, gồm V4): 93 mục, 55 đã chốt, 38 chưa (33 open, 5 queued); fit + vòng kín đã thử nhưng chưa vào kit, xếp thành bước 2b.

- 23/12 khoảng 22:00 (NGUYÊN VĂN): "thế coi như chat này + chat với gemini anh ngồi từ tối qua vứt hết đi hả em ?" -> không; đã liệt kê PR đã merge, gộp đủ các bản đề xuất vào một bảng.

- 23/12 khoảng 22:03 (NGUYÊN VĂN, trọng tâm): "thôi anh mất kiên nhẫn, không muốn kéo đến 2027, gọi team ra làm việc, lead /superpowers:executing-plans carefully [trích danh sách fix gear em kể] cái này làm tay, làm chay, thì chỉ có ở trong chat này, không vào kit, gear khác không cộng hưởng thì cũng bình thường thôi, đừng ảo tưởng sức mạnh, agent khác cũng làm được, nhiệm vụ khó hơn là làm tool/kit(GMK) cho agent khác không làm chay cơ (that's the whole point of the kit)" -> thước đo của kit là số chỗ agent lạ phải làm tay; THẺ xếp lại.
- 23/12 khoảng 22:50 (NGUYÊN VĂN): "sắp hết quota, push và bàn giao" -> hai agent dừng, mọi nhánh đã push, THẺ NỐI VIỆC viết lại.

- 24/12 19:41 NZ (NGUYÊN VĂN, bỏ link phiên chat): "nhớ dùng skills/connectors sẵn có, superpower, tdd, kiểm định cơ học 3 cửa, phân tích kiến trúc, và refactor lại theo kiến trúc phù hợp, chỉ rà soát dọn dẹp, clean up, sanitize, sync, hợp nhất mọi thứ, dọn dẹp repo, branches, revise plan, lock in, etc... cái gì thừa xóa đi, bỏ ra cho đỡ nhầm lẫn, rối rắm, nhưng đừng để phải ngồi chờ CI đến hết năm [@VSTRIPX và kit agent prompt] that chat went wrong over that (just waiting for CI and full self test, etc...)" -> dọn docs, branches, gộp plan về `NEXT_AGENT_PROMPT.md`; luật "không ngồi chờ CI" vào §1.

- 24/12 19:42 NZ (NGUYÊN VĂN): "chứ bây giờ dọn thì có phải chạy lại full selftest không ? hay không ảnh hưởng ?" -> sửa docs không cần; mức test ghi ở `NEXT_AGENT_PROMPT.md` §1.

- 24/12 19:48 NZ (NGUYÊN VĂN, kèm `phase2_1_runtime_solver.patch`, `phase2_2_fit_and_check_deck.patch`): "/using-superpowers plugin
gemini báo "Cả 3 kỹ sư trong VM (0 thao tác ghi lên GitHub) đã hoàn tất: bắt được 1 lỗi Critical ẩn trên PR #51 (17eecd5) trước khi merge, dựng sẵn 2 file patch Phase 2.1 + 2.2 đã pass TDD RED→GREEN, và xác minh xong nguồn sơ cấp cho Phase 2.3 (hph v0.2.0)."
"1. SỬA KHẨN PR #51 (`feat/phase1-kit-v2-green`) TRƯỚC KHI MERGE:
   `test_d1_verify_cpp_shipped.py` đang FAIL (rc=1) trên `17eecd5` vì `dk/emit.py:31` thêm dòng 4 `// gmk dk args | ...` nhưng `gearmodkit/kit/tools/gmk/gate/bridge_gate.py:54` chưa bỏ qua dòng này khi so sánh `norm(L)`.
   - Vá `bridge_gate.py:54` để lọc bỏ dòng bắt đầu bằng `// gmk dk args |` (tương tự dòng 2).
   - Chạy `python3 -I gearmodkit/kit/tests/test_d1_verify_cpp_shipped.py` (phải rc=0), cập nhật `kit/MANIFEST`, push vào PR #51 và merge khi CI xanh.

2. SAU KHI PR #51 MERGE -> VÀO THẲNG PHASE 2 BẰNG 2 PATCH ĐÃ KIỂM ĐỊNH:
   - PR Phase 2.1: áp `phase2_1_runtime_solver.patch`, chạy `bundle_runtime.py --check`, sync vendored copies nếu cần, cập nhật `MANIFEST`.
   - PR Phase 2.2: áp `phase2_2_fit_and_check_deck.patch`, chạy `test_fit_curve_v2.py`, `test_fit_closed_loop.py`, `test_check_deck.py`, cập nhật `MANIFEST`.
   - PR Phase 2.3: gắn `hph v0.2.0` (`sha256 7dfb3bde9f2484ee203e8dc7067f6557a9e1f29ec46d65cbc0cab014b2931d04`) chạy song song `bridge-windows` trong `ci.yml` + `_validate_hph()` ở `validators.py`."" -> đoạn trong ngoặc kép là lời Gemini Thang chuyển, chưa phải bằng chứng; Phase 2.1 và 2.2 + 2.3 giao hai nhánh riêng, mỗi nhánh tự tái hiện lỗi trước.

- 24/12 19:49 NZ (NGUYÊN VĂN): "Sau đó phân công nhiệm vụ luôn cho các subagent như plan đã bàn, bỏ qua refactor kiến trúc nếu không hợp lý, vì việc vẫn còn nhiều" -> không refactor kiến trúc; ghi ở `NEXT_AGENT_PROMPT.md` §1.

- 24/12 20:05 NZ (NGUYÊN VĂN): "ủa, hợp nhất docs, chốt plan phải đi trước chứ sao lại làm song song, thế hợp nhất xong để đấy à ? plan vứt xó à ? tôi thực sử không hiểu bạn tính thế nào ? is this a joke ?" -> dừng hai việc Phase 2, chốt sổ việc trước.

- 24/12 20:06 NZ (NGUYÊN VĂN): "lại bât đầu dở chứng,... chuẩn bị 7749 plan, cứ prompt cái gì là cắm mắt cắm mũi làm, không hiểu vì sao ? thế giải thích vì sao lại chạy 3 task song song ? giải thích rõ, kiểm điểm, viết vào agent error" -> `AGENT_ERRORS` #172.

- 24/12 20:08 NZ (NGUYÊN VĂN): "thế là bạn đổ lỗi cho mình prompt, mình không biết gì, mình sai mình nhận, không sao, nhưng giờ bạn xem lại, plan lại" -> lỗi của agent, không phải của prompt; xếp lại thứ tự.

- 24/12 20:09 NZ (NGUYÊN VĂN): "thế 2 subagent kia bỏ đi à ? phase 1 là gì 2 là gì 3 là gì tôi không đọc" -> mỗi chặng trong sổ việc có một dòng lời thường.

- 24/12 20:11 NZ (NGUYÊN VĂN): "Ừ, thi trước" (trả lời câu "Làm theo thứ tự vá, thi, rồi nâng cấp nhé?") -> thứ tự đã chốt ở `NEXT_AGENT_PROMPT.md` §2.

- 24/12 20:15 NZ (NGUYÊN VĂN): "Ừ, merge #52 luôn" (trả lời câu "Khi PR #51 đã merge và test của #52 xanh, mình cho merge #52 luôn nhé?").

- 24/12 20:15 NZ (NGUYÊN VĂN, kèm `phase2_3_hph_smoke.patch` sha256 `16e1dad6…`): "gemini báo "Cập nhật tiếp sức cho Phase 2 (đã kiểm chứng thực tế trên `ngspice-39` và `178aaed`):
1. LỖI THẬT TRONG `phase2_2_fit_and_check_deck.patch` (`gearmodkit/kit/tools/fit_curve.py:487`):
   `wrdata ver_out.txt -i(VC) -i(VB)` bị `ngspice-39` parse thành phép trừ (chỉ xuất 1 cột -> 100% BJT verify ra `nan`).
   Khi áp 2.2, đổi dòng 487 thành:
   `ctrl_lines += [f'alter VB = {vbe:g}', f'alter VC = {vce:g}', 'op', 'let _ic = -i(VC)', 'let _ib = -i(VB)', 'wrdata ver_out.txt _ic _ib', 'destroy all']`
   và thêm 1 test BJT vào `test_fit_curve_v2.py`.
2. ĐÃ CÓ SẴN PATCH PHASE 2.3 (`phase2_3_hph_smoke.patch`, áp sạch trên `178aaed`, 17/17 test PASS, `S5_release_gate.md`=2046B <=2KB, `ci.yml` YAML OK):
   Lưu ý binary `hph v0.2.0` cần GLIBC 2.38/2.39 (chạy được trên CI `ubuntu-24.04`, không chạy trên Debian 12 cũ).
3. CẢNH BÁO TRƯỚC PHASE 3: Đối chiếu đủ 55 dòng `HANDWORK.md` (`gmk-gears#24`) cho thấy sau 2.1+2.2+2.3 vẫn còn 31 dòng làm tay phía kit (mục tiêu `<=10`, 0 script tay). Sau khi xong 2.1–2.3, ưu tiên chốt thêm Top 5 micro-fix 7749 (`spice --sens/--override`, `audit --rs` + full log, `sources/gmk -h`, `dk op` mặc định in áp + `dk bridge` tự ghi Gate, `anchor -h`) rồi mới chạy Phase 3 MP566 Re-Exam."" -> ghi vào mục 2.0, 2.2, 2.3; thứ tự vá, thi, nâng cấp giữ nguyên.

- 24/12 20:15 NZ (NGUYÊN VĂN): "cấm hỏi duyệt nữa, auto pilot on, tôi đi ra ngoài" -> chạy tiếp theo sổ đã chốt, không dừng để hỏi.

- 24/12 20:37 NZ (NGUYÊN VĂN): "kit dựa vào scipy, ngspice các thứ mà lại không có thì vô dụng à ? what's going on ?" -> máy tạm chưa cài; `doctor` báo đủ món thiếu, nhưng `dk op` và `S0_init.md` thì không: ghi vào mục 2.0.

- 24/12 20:38 NZ (NGUYÊN VĂN): "setup your environment properly, what do you need so no more excuses?" -> mọi phiên chạy kit phải cài đủ môi trường trước; không bỏ test vì thiếu công cụ.

- 24/12 20:49 NZ (NGUYÊN VĂN): "thôi thôi, tìm cách workaround, ỉa ra project xong bắt người dùng dọn, vớ vẩn, làm được, đừng có excuses" (về 21 nhánh cũ mà agent không xóa được, HTTP 403).

- 24/12 20:53 NZ (NGUYÊN VĂN): "ko có git, mở terminal code ra chạy, hoặc bảo cooridinator tìm cách".

- 24/12 20:57 NZ (NGUYÊN VĂN): "bỏ mẹ hình như xóa nhầm rồi, trời ơi phiền phức quá, vào ngay claude in chrome xóa toàn bộ cho tôi" -> không xóa nhầm: chỉ mất `docs/ledger-2312n` (`70411a1`) và `feat/kit-no-handwork` (`67ad5d4`), đều trong danh sách. 19 nhánh cũ để nguyên, không ảnh hưởng gì; đừng đòi Thang dọn tay nữa.

- 24/12 21:05 NZ (NGUYÊN VĂN, lời Gemini Thang chuyển, chưa phải bằng chứng): "gemini proposal: "Đối chiếu line-by-line giữa `VSTRIPX_FINAL_ALL` (`feat/v1-kit-and-vstripx` @ `8ca88f9`) và `gmk-gears` (`main` @ `75a4f62`, `proposal_items.tsv` 93 dòng + `checkpoint/cpu/report.md`). Các mục dưới đây THẬT SỰ BỊ RỚT khỏi `gearmodkit/docs/NEXT_AGENT_PROMPT.md` §3/§4 (đã lọc bỏ mục done/closed, mục cấm AI-police, và không tự viết tay `fit_pentode`). Đề nghị ghi bổ sung vào sổ (không phá thứ tự thi 3.1 đang chốt):

1. [Kẹp vào Phase 2.2 — fit_curve.py & spice.py]
   - Profile chi2 CI (delta_chi2 = 3.841, V1:L98,L132) trong `fit_curve.py` (hiện 0 hit trên cả `8ca88f9` và `ac2274a`) để bắt suy biến tham số khi R^2 > 0.999.
   - `Hypothesis` property test bọc `closedloop.py` (`proposal_items.tsv:6`, queued).
   - `gmk/spice.py`: parse dòng `Note: Compatibility modes selected:` đầu log ngspice + guard `control_path` (V1:L122-124,L133; hiện 0 hit toàn `kit/`).

2. [Kẹp vào Phase 2.1b / §4 CPU — M-B phần dở]
   - Đo thêm Highway `Load`/`Store` căn lề + `HWY_RESTRICT` + `HWY_COMPILE_ONLY_STATIC` cùng `llvm-mca` (V2.1:L54-58).
   - Ghi lại đầu mối đang pause ở `gmk-gears/docs/evidence_2026-12-23/checkpoint/cpu/report.md` (`v2` AVX2 4-lane giảm 5.8x–6.4x ins, `v3` predictor chưa đo `./ins.sh`, 1-D table `softplus^x`, AVX FIR) để nối lại sau khi khóa tiếng `rude_tube`.

3. [Ghi vào §4 Kit / V-STRIP X — Opto & Vari-Mu & Core]
   - `CURVE_TYPES` (`gmk/core.py:331`) hiện thiếu `OPTO`, `VCA`, `OTA`, `OPAMP` (chỉ báo WARN không có kênh `curve-check`).
   - Vari-Mu remote-cutoff: `04_model_newton.h:374-411,443-473` chỉ có Koren chuẩn. Cần kiểm nguồn `proposal_items.tsv:69,79` (`ExtractModel V4`, `ECC189.i5`, `Raffensperger DAFx-12`) hoặc thử nghiệm 2 Koren song song (`replace/report.md:185`, chưa kiểm) để xử lý gap H3 MU524 (`+17..21 dB`).
   - Opto cell sources ngoài `VTL5C3`: mở link gốc & kiểm license `VTL5C2` (Eichas-Zölzer 2016), `NSL-32`, `T4B` (`proposal_items.tsv:71,80`).
   - Transformer hysteresis (`04_model_newton.h:309-319` hiện anhysteretic `sinh`; `proposal_items.tsv:53` Chan core / Sowter 1987) và MOSFET `dk` (hiện `spice`-only).

4. [Ghi gọn vào §4 Tooling phụ nếu cần sau thi]
   - `netlistsvg` (`L12`), `mull`/`mutmut` (`L44`), `reaper-harness` Windows (`L62`), `rtcheck`+`sccache` (`L89`), `pedalboard` CI (`L87`), mở link gốc thay Google redirect ở danh sách archive V5.1 (`L78`, `L81`)." -> đã đối chiếu, ghi vào mục 2.1b, 2.2 và §4; thứ tự giữ nguyên. Chỗ không đúng: lõi biến áp đã có hysteresis (`*_HYST`); kernel đèn đã nạp căn lề; OPTO/VCA/MOSFET là giới hạn cố ý, không phải bị rớt.

## Bổ sung 24/12 tối, rà lại toàn bộ chat (25/12 00:22; các tin đã có ở trên không chép lại)

- 24/12 18:53 NZ (NGUYÊN VĂN, main channel): "thế còn các skills workflow cần thiết như superpower hay plugins của riêng tôi" -> đã chuyển cho task PR #51; xem `AGENT_ERRORS` #175.

- 24/12 18:54 NZ (NGUYÊN VĂN, main channel): "gear mod kit đang làm dở mà, đây là bản cũ" -> chỉ dùng kit trong repo, không dùng plugin đã cài.

- 24/12 18:55 NZ (NGUYÊN VĂN, main channel): "ồ vậy là context bạn chống trơn, coi như không hề có thông tin gì, mà cũng không đọc được web hay có tool gì à ? bạn vô dujgn à" -> phiên mới phải đọc sổ việc, sổ lỗi, lời gốc trước khi nói.

- 24/12 18:56 NZ (NGUYÊN VĂN, main channel): "thôi cứ làm theo plan đi, chán giải thích rồi" -> không bắt Thang giải thích lại plan.

- 24/12 19:24 NZ (NGUYÊN VĂN, main channel, trích): "anh cần lãnh đạo tư tưởng, thinking partner và 1 quản lý subagent chạy task" -> vai của coordinator.

- 24/12 19:29 NZ (NGUYÊN VĂN): "chán thật, vừa vào đã phán luyên tuyên" -> GitHub đã connect; đừng gửi link Connect GitHub.

- 24/12 19:31 NZ (NGUYÊN VĂN): "bạn giải thích toàn bộ context giúp, và docs, plan bạn định theo, những thứ bạn đã đọc, hiểu, nắm bắt được, etc..." -> đã trả lời.

- 24/12 19:35 NZ (NGUYÊN VĂN): "tôi cũng không hiểu gì toàn agent tự lên plan tự sửa tự làm nên nó messy, bạn chỉ cần nắm rõ context, đọc agent-errors, user prompts, các docs thôi, hay cũng không làm nổi hay nhờ nhân viên làm ?" -> coordinator giữ context, không tự đẻ plan.

- 24/12 19:41 NZ (NGUYÊN VĂN): "chờ kết quả pr51 trước" -> đã chờ, #51 merge `71e5203`.

- 24/12 22:10 NZ (NGUYÊN VĂN): "Gọi connector ra, lý do lý trấu" -> mạng máy bị chặn thì gọi connector web trước; `AGENT_ERRORS` #173.

- 24/12 22:17 NZ (NGUYÊN VĂN): "Thế lại chạy lại từ đầu? This is ridiculous, mệt mỏi thật, đã prompt kỹ rồi mà nhỉ, bảo dùng superpower cũng không bao giờ dùng, chả hiểu bạn lãnh đạo kiểu gì, lại xin lỗi xong lại sửa plan, push docs lại đợi CI xanh từ năm này sang năm sau / Thi xong lại qua ra phase 2 update lại thi lại, rồi lại chờ ci xanh, thật ngớ ngẩn" -> một chu kỳ: gom lỗi, một PR, một lần CI, một lần thi; #174, #175.

- 24/12 22:20 NZ (NGUYÊN VĂN): "Ừ nói thì nhiều, plan thì ngu" -> bớt nói, nhắn khi có kết quả.

- 24/12 22:22 NZ (NGUYÊN VĂN): "Mà vừa kêu chưa đạt mà, vẫn phải viết tay 1 đống mà ? Mày lại bắt đầu đóng project cho xong à" -> không đóng; bỏ dòng làm tay là việc đầu tiên. Chỉ xong khi agent lạ dựng lại MP566: tối đa 10 dòng làm tay, 0 script, `check --release` PASS; #176.

- 24/12 22:24 NZ (NGUYÊN VĂN): "Thế giờ sao?" -> đã trả lời trạng thái.

- 24/12 23:42 NZ (NGUYÊN VĂN, main channel): "cậu tìm hiểu về "trailofbits/calcifier (29★, 10/2026 — hidden gem đắt giá nhất): biên dịch SKILL.md thành workflow Python thực thi được" bật built-in browser hoặc connector, xem có áp vào gear mod kit gmk được không" -> main channel đọc code: không áp calcifier; ý mượn được là một lệnh `gmk.py run` chạy liền S3 đến S5, dừng ở FAIL đầu tiên. Ghi vào sổ §4, chưa làm.

- 25/12 00:14 NZ (NGUYÊN VĂN): "sao anh thấy tiến triển chậm quá vậy ?" -> một máy ôm hết, agent ngồi đợi lệnh dài; #177.

- 25/12 00:16 NZ (NGUYÊN VĂN): "ok đẩy nhanh tiến triển lên, làm việc logic tý, nói bao lần rồi" -> tách fit curve và hph sang máy thứ hai.

- 25/12 00:18 NZ (NGUYÊN VĂN): "thế lại phải đổi plan hay thế nào, haizzz ra lệnh subagent ra sao, có cần lên plan riêng cho bạn giao việc thế nào không ? có cần củng cố logic tý, objective là gì vậy ? đang làm gì vậy ? ngồi chờ nhau à ?" -> plan giữ nguyên, chỉ đổi người làm; mẫu giao việc dùng chung.

- 25/12 00:20 NZ (NGUYÊN VĂN): "điều kiện gì ? người dùng có bao nhiêu connectors và plugins ? có để xảy ra lỗi cũ hay tương tự nữa ? dự đoán còn những gì làm chậm tiến triển project nữa? chỉ có 2 máy thôi à ? có cách nào thông minh hơn, hiệu quả hơn không ? /brainstorm" -> thêm máy thứ ba chuyên kiểm; selftest đầy đủ chia phần; thi song song với CI.

- 25/12 00:21 NZ (NGUYÊN VĂN): "rà soát toàn bộ promp và chat ngày hôm nay, tự thêm vào agent error và user prompt / tự kiểm điểm, nạp hết skills vào đây, setup this up" -> mục này và `AGENT_ERRORS` #173 đến #180.

- 25/12 00:22 NZ (NGUYÊN VĂN): "tôi prompt gì ? bao lần ? phần lớn là gì ? repeat bao lần ?" -> 51 tin về kit từ 18:45, 31 tin nhắc lại chuyện cũ.

- 25/12 00:24 NZ (NGUYÊN VĂN): "request gì yêu cầu nhiều nhất, nhì, ba, etc... chi tiết prompt ngày hôm nay hoặc user prompt, agent error / trong skills arsenal có gì ? liệu còn excuses gì không ? không fetch được web, không có tools, không có spice etc.... ? cứ sửa xong push, đợi CI xanh từ năm này sang năm sau à ? add thêm vào kit rồi lại bỏ ra à ? proposal thì sao ? cái prompt của gemini đã vào plan chưa ? giờ sao ? như nào ? ông quản lý kiểu gì ? sổ của ông đâu? subagent báo lại ông kiểm kiểu gì ?" -> đã trả lời từng câu; coordinator tự chạy lại test của subagent.

- 25/12 00:26 NZ (NGUYÊN VĂN): "thôi ông lại bịa cách  chặn ở đâu ra ? không đọc skill audit à? tdd, cơ học 3 cửa, zero trust, blind/no context subagent audit, đói toán kiểm kháng ? dùng cái này kiểu gì ý nhỉ ? bất tiện quá" -> dùng đúng `gmk-adversarial-audit`, auditor mới không ngữ cảnh; `AGENT_ERRORS` #181.

- 25/12 09:47 NZ (NGUYÊN VĂN): "anh giao deadline trong sáng nay, hoặc đến trưa, chiều phải xong việc, không có chill chill ngồi đợi nhau nữa đâu em ạ, em check và giám sát nhân viên liên tục, máy ngừng cái mà có việc vào chạy luôn, mỗi máy còn gọi thêm được nhân viên cho nó nữa, em lên plan sao cho chuẩn" -> hạn trong ngày; máy rảnh lấy việc kế ngay.

- 25/12 10:26 NZ (NGUYÊN VĂN): "đến 3h là vẫn chưa xong đâu đúng không ? còn phase 2 nữa nhỉ ? em kiểm plan, so sánh đối chiếu với goal, objective, preference, proposals, etc... reply của gemini mà tôi copy tay, etc... xem rồi add vào lại plan hay thế nào ? tốt nhất như thế nào ? anh để em làm quản lý mà anh phải nói khản cả cổ" -> đối chiếu lại, hàng đợi ở sổ §3 chặng 3.

- 25/12 10:27 NZ (NGUYÊN VĂN): "thế xong nâng cấp xong lại thi lại lại 1 vòng lặp hả em ? y xì két thế này ? hay nâng cấp trước rồi mới thi ? hay thế nào ? /brainstorm" -> không thi lại MP566; nâng cấp chạy song song; nghiệm thu một lần bằng gear nén.

- 25/12 10:56 NZ (NGUYÊN VĂN): "Sao mình không cho nó làm từng bước rồi mổ sẻ ngay tại chỗ? Cứ làm 1 lượt làm gì" -> làm từng bước, vá và phát lại đúng bước đó.

- 25/12 11:14 NZ (NGUYÊN VĂN): "kiểm tra tiến độ, hối thúc nhân viên, rà soát hiện trạng, revise lại plan đi em, đây là lần thứ bao nhiêu đổi plan rồi, em không nghĩ hướng à ?" -> plan một trang, không đổi nữa.

- 25/12 11:16 NZ (NGUYÊN VĂN): "ừ em hứa thế xong đến deadline vẫn chưa có tiến triển gì lại ngồi đợi nhau há hốc mồm, thì vẫn giữ đúng lời hứa nhưng cái cần hứa thì không hứa lol, có hướng nhanh hơn thì không nghĩ, anh có LLM ngoài gemini neon em có cần trợ giúp không" -> kit phải tự tìm, không nhờ LLM khác.

- 25/12 11:19 NZ (NGUYÊN VĂN): "anh không cần file nghe, nghe cái gì ? so với cái gì ? sao lại bắt gemini tìm" -> bỏ file nghe.

- 25/12 11:20 NZ (NGUYÊN VĂN): "nhận vst3 làm gì khi chưa hết cỡ và vá tay, không dùng kit, chưa hiểu logic plan lắm, revise everything, youre not using the skills or connector" -> sản phẩm là kit, không giao VST3 vá tay; bảng N1-N8.

- 25/12 11:21 NZ (NGUYÊN VĂN): "sao bây giờ mới tìm ra, bị làm sao thế ? thế giờ dùng kit lại phải thêm 1 bước gọi llm khác, mở chat khác đi tra à ?" -> không; N1: `sources plan` tìm theo từng linh kiện.

- 25/12 11:22 NZ (NGUYÊN VĂN): "thế đang làm gì ? lại quay ra goal là MP566 hay là kit hay cả 2 ? hay như nào ? tôi cần cái gì ? chat này sinh ra làm gì ? đọc lại toàn bộ mọi thứ" -> đích là kit; MP566 chỉ để lòi ra kit thiếu gì.

- 25/12 11:30 NZ (NGUYÊN VĂN): "repo thế nào, các file ra sao ? workspace ở đâu? nếu bị hết quota thì đợi sang năm à ? bàn giao ra sao ? note ở đâu ? sổ làm việc ở đâu ? commit chưa? push chưa ?" -> sổ này là bản gốc, mỗi mục một commit và đẩy ngay.

- 25/12 11:56 NZ (NGUYÊN VĂN): "thôi dừng lại em ơi, anh bỏ cuộc, em đẩy hết lên github, dừng mọi thứ lại, anh không đủ quota dùng ở đây, anh không thể đợi đến năm sau được, hoặc em nghĩ thế nào tốt nhất, chứ anh muốn bỏ cuộc quả" -> dừng, đẩy hết lên GitHub, bàn giao ở sổ chặng 3.

- 25/12 19:46 NZ (NGUYÊN VĂN): "Kiểm việc gemini làm trước, setup environment, làm việc theo nhóm, subagents" -> cả 5 PR 55–59 bị 4 auditor trả NO-GO, vá xong, full CI 3/3 trên `2e10101`.

- 25/12 22:07 NZ (NGUYÊN VĂN): "Được, tôi giao cho bạn take over, không bỏ cuộc, kiểm plan và goal, mọi thứ có đang align không, xem user prompts [...] Luôn luôn kiểm tra hối thúc nhân viên, soi mói, giám sát, bắt đưa raw output log lệnh chạy thật, nguồn sơ cấp cho mọi claim. Cả bạn cũng thế. Làm việc có hệ thống, nhìn trước nhìn sau, không để cả team ngồi nhìn nhau đợi 1 thằng CI xanh xong vá xong lặp đi lặp lại no result, wasting time and tokens. Be ambitious, dont ignore the skills loaded, or available connectors" -> gộp #59 (`361d2d4`, chứa đủ 55–58); lấy ba phòng thi mù làm đường găng: ba người vá chỗ vướng lặp lại, một agent lạ làm tiếp 1176LN từ S1, chạy cùng lúc.

---

## Tóm tắt quyết định đã chốt 26–29/12 (TỔNG HỢP TỪ SỔ GỐC — không phải trích nguyên văn)

> Mục này chỉ tổng hợp các quyết định đã được ghi nhận trong tài liệu gốc của repo và GitHub Issue `#62` (không bịa lời nguyên văn).

- **Hướng 1 — Full repo + gói slim `MAX_ZIP <= 5 MB`:** Công xưởng white-box analog modeling + Arsenal đặt trên full GitHub repo (`VSTRIPX_FINAL_ALL`), đóng gói slim `MAX_ZIP = 5_000_000` (5 MB), cấm tuyệt đối binary (`.wav`, `.vst3`, `.so`, `.dll`, `.exe`, `.dylib`, `.a`), chỉ dùng stdlib `unittest` (`0` `pytest`). Nguồn: `gearmodkit/docs/NEXT_AGENT_PROMPT.md:4-6`, `ops/PLAN.md:8,32`.
- **Cầu chì CPU & bỏ ABX 1 tai:** Giữ duy nhất cầu chì `CPU_FAIL = 95%` (bỏ trần `CPU_WARN = 25%`), báo `worst / 1 kHz`; bỏ ABX 1 tai và `0` AI-police hooks. Nguồn: `gearmodkit/docs/NEXT_AGENT_PROMPT.md:5-6,29`, `ops/PLAN.md:8`.
- **Đóng băng `gmk-gears @ 75a4f62` tới `T8`:** Không sửa lẻ trên `gmk-gears` (`rude_tube`, `MP573`, `TS500`, `V-STRIP X`) cho tới khi mở khóa `T8` (đủ `[AUDIT-GO]` các wave cổng). Nguồn: `gearmodkit/docs/NEXT_AGENT_PROMPT.md:7,25`, `ops/PLAN.md:4,31`.
- **Gate 1 (`#100`, `09537057`) — `.github/workflows/manifest.yml`:** Tự động hóa cập nhật `MANIFEST` sau khi merge, bỏ nút cổ chai nối tiếp Branch A/B trên `MANIFEST`. Nguồn: `ops/LEDGER.md:5,16`, `ops/PLAN.md:12,20`.
- **Gate 2 (`#103`, `82431a1d`) — `SSL_GBUS_R4`:** Vá `Makeup`/`Threshold`/`U4B` + full freeze (`3/3` CI GREEN `52339534516`, `freeze 7/7`, `anchor 19/19`, CPU `34%/75%`). Nguồn: `ops/LEDGER.md:20`, `gearmodkit/docs/NEXT_AGENT_PROMPT.md:22`.
- **Chế độ `v2 Exhaust-Mode` Swarm:** Chuyển sang 2 Hubs + Parallel Subagent Swarm (`2–3` lát cắt rời `locked_paths` mỗi vòng, `Fresh-Context Refuting Verifier` trả `[AUDIT-GO]` cho Tier 2/3). Nguồn: `ops/PLAN.md:1,20-22`, `ops/LEDGER.md:5,35-37`.
- **Chế độ `100% NO-CLAUDE`:** Claude đã OFF; thu hồi (`[RETRACTED]`) các chỉ thị `[TO:CLAUDE]` (`#8164992001`, `#8165087488`) và chuyển toàn bộ điều phối sang `100% NO-CLAUDE` (file `> 290 KB` như `gmk_dk_runtime.h` do `.github/workflows/manifest.yml` tự build sau khi merge `dk_rt/*.h`). Nguồn: GitHub Issue `#62` [`#8165353725`](https://github.com/guccigascon-afk/VSTRIPX_FINAL_ALL/issues/62#issuecomment-8165353725).
- **Danh sách công cụ cấm vĩnh viễn:** `Spotify pedalboard`, `Eigen`, `lmfit`, `optuna`, `auraloss`, `visqol`, `Browserbase MCP` (archived `2026-07-20`), `aliasingMeasurement`, `apify--rag-web-browser`, `pcbparts-mcp` (cho bóng cổ), `SymPy`, `jafit`, `lcapy`, `PHSI`. Nguồn: `gearmodkit/docs/NEXT_AGENT_PROMPT.md:26-28`, `ops/PLAN.md:32`.
- 27/12 (tóm tắt lệnh `/anthropic-skills:superpowers`): Track 1 chốt xanh Wave 2 1176LN trên `wip/exam-1176` tới `check --release` PASS, mở PR, đăng READY lên Issue #62; Track 2 R&D trên `rd/deep-solver-soul-fuzz` (solver khối, soul-gap, fuzz, V-STRIP X), push, chưa merge. -> PR #71, PR #69.
- 27/12 (bấm thẻ): "Cho tải qua Firecrawl/TinyFish"; "Bỏ Q8, giữ thẻ 2N3707 mới", rồi sau khi có số CPU 152 %: "Đổi sang thẻ 2N3707 cũ, giữ Q8". Sau khi tìm được đường cong National: "Thẻ thật, ký miễn nấc ALL" (nấc ALL +2,0 dB, CPU 84 %).
