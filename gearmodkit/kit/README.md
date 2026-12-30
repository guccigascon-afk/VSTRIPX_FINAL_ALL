# Gear Mod Kit 0.16.32

Phiên bản: file `VERSION`. Đây là tài liệu tra lệnh và gate; luật làm việc ở `AGENTS.md`. Kit sống trong plugin/skill gear-mod-kit; Project không chứa kit hay AGENTS. Cần Python 3 + numpy, scipy (WAV), ngspice, g++.

Mod một mạch donor có schematic theo bằng chứng về gear đích, dịch netlist sang DSP, rút gọn CPU có kiểm, ở ngưỡng tai người.
Bản đồ linh hồn, dây chuyền tìm mạch/số liệu, câu hỏi "có nghe ra không" trước khi đào: `AGENTS.md` › HW.

## Định dạng netlist (một linh kiện một dòng: `REF KIỂU TRỊ pin=node …`)
```
.section MAIN 1
J1  EDGE     IO      1=IN 2=OUT 3=0V 4=V+ 5=V-     # khai node vào/ra/nguồn; thiếu thì lock báo `floating net IN / V+ / V-`
R1  R        10k     1=IN 2=N1                     # R, C, L: pin 1, 2
P1  POT      10kA    HI=N1 W=OUT LO=0V             # RHEOSTAT/TRIMMER 2 pin: 1, 2 · đuôi A = log, B = tuyến tính
TR1 TRIMMER  2k@506  HI=N2 W=B LO=0V               # @<ohm W-LO> = trimmer đã chỉnh, khóa tại đó; chưa khóa và không có --set thì đứng ở 0.5 kèm WARN
SW1 SWITCH   SPDT    C=OUT HI=N9 LO=-              # `-` = không nối; DPDT khai SW1a, SW1b
SW4a60 SWITCH 4x6    C=IN HI=N2                 # công tắc xoay: cực a, nấc 60, mỗi tiếp điểm một dòng; BOM vẫn là một SW4
D1  DIODE    1N4148  A=N1 K=0V                     # TRỊ = tên .model trong spice/models.lib
U1  OPA2134  OPA2134 1=OUT 2=INV 3=NINV 4=V- 8=V+  # op-amp kép: nửa A 1/2/3, nửa B 7/6/5 · đơn: 6/2/3
```
Mọi pin của `J1 EDGE` phải nối vào một linh kiện khác, pin không dùng thì xóa khỏi dòng `J1` (nếu không `lock` báo `floating net`); đất là `0V` hoặc `GND`. Điện áp nguồn: hai dòng `V+`, `V-` trong `sync_map.tsv` (node, `-`, ghi chú, nguồn, volt). Mỗi `.model` cần tag `* gmk: VERIFIED|UNVERIFIED|PROXY src=<nguồn>`. Kiểu khác (BJT, JFET, XFMR, đèn, VCA…): xem netlist mẫu `fixtures/ts500_r2/TS500.net` ở thư mục gốc của gói, cạnh `kit/` (công tắc, biến áp, op-amp).

## Netlist → plugin (không viết C++)

```
NL="netlist/<MÁY>_R1.net --models spice/models.lib --map sync_map.tsv --in IN --out OUT"
# Thử lần đầu: init <Proj> ... --comp-base, chép fixtures/bridge_suite/ce_bjt.net (+ models.lib, sync_map.tsv cạnh nó) vào; IN/OUT ở đó đúng là IN và OUT. Tên IN/OUT của gear thật lấy từ netlist/DECISIONS của gear đó; `ac` và `spice ac` có cú pháp --set khác nhau (xem `gmk.py ac --help`).
gmk.py os-pick $NL --set P1=0.3 --levels -6,6   # TRƯỚC bridge, 1-10 phút: OS nhẹ nhất + linh kiện không ai nghe ra là phi tuyến -> evidence/os_pick_<netlist>_<nấc hoặc --set>.txt (cả khi trượt: gate chặn tới khi chạy lại đạt); chép nguyên `--os N [--linearize ...]` nó in ra cho dk bridge. --levels: mức làm việc và mức ép mạnh nhất. Gear nhiều nấc: thêm `--config "OFF=..;ON=.."` của bridge (mỗi nấc một kết quả, dòng cuối đúng cho mọi nấc). Gain > 20 dB: nó in sẵn cặp `--vfs-in/--vfs-out`, đưa cho cả os-pick lẫn bridge. Mọi OS `over`: nó in mức vào cao nhất mỗi OS còn đạt
gmk.py dk bridge $NL --set P1=1 --outdir dsp --name ns [--config "OFF=SW1=LO;ON=SW1=HI"] [--os 8|4|2] [--names "P1=Volume"] [--vfs-out 50]
python3 dsp/run.py check                      # 5/5. Gate của project cần thêm dòng `- emit: dsp/source/ns_dk.h --in IN --out OUT` (kèm `--linearize …` nếu bridge có dùng) (thông báo của check nói rõ)
gmk.py audit-4b $NL --dsp dsp --config "OFF=SW1=LO;ON=SW1=HI" --set P1=0.3 --levels -20,-10,0 --f 1000,5000 --neg > evidence/audit4b.txt   # mọi nấc x mọi tần số + 1 negative control, `--params` tự lấy; một nấc: --set P1=0.3 --params pot_P1=0.3
gmk.py os-pick --cpu-only --dsp dsp            # CPU stereo của plugin -> evidence/cpu_product.txt
python3 -I kit/tools/extra/wrapper_check.py dsp --juce <JUCE> --save <Project>/evidence/wrapper.txt   # build VST3, rồi so chính plugin với Engine (mọi núm ở hai đầu, stereo + mono, bằng nhau tới bit cuối): các phép đo khác dừng ở Engine
python3 kit/tools/extra/bridge_suite.py       # 5 mạch mẫu (BJT, JFET, biến áp+lõi, opto, đèn) qua bridge, ~10 phút ở 8x
```
`check --release` của một project dùng bridge đòi: `evidence/os_pick*.txt` có dòng `=> os-pick: use --os N` với N = kOs của sản phẩm (nặng hơn cũng FAIL) và cùng `--linearize` như dòng `- emit:` trong `DECISIONS.md`, và audit-4b ở ≥ 2 tần số (1 kHz che alias); cả hai phải làm trên netlist đã lock, audit-4b phải đúng DSP source hiện tại và không có `SỬA`. Còn đòi CPU stereo (`<Project>/evidence/cpu_product.txt`), log pluginval 10 SUCCESS, và `<Project>/evidence/wrapper.txt` PASS trên đúng .vst3 và DSP source hiện tại (plugin không qua bridge: `NOT CHECKED`). Không biết bước kế: `gmk.py stage next`.
Bridge sinh `CompModel.h`, `Params.h`, `Block.h`: núm plugin = Drive, Output, Mix, một núm mỗi pot (`pot_<ref>`), chọn config (file demo cũ giữ thành `.bak-*`). Phải đo cả `--f 5000`: ở 1 kHz alias trùng lên hài nên không thấy. `--os` lấy từ `os-pick` (không truyền = 8x). Host 88.2/96k và 176.4/192k tự giảm số lần giải, latency không đổi; với `--os 2` sàn là một lần giải mỗi mẫu host. `os-pick` chấm 5 tín hiệu (3 tông, saw lead, cymbal, full mix, solo nốt cao) so Oracle 16x; lệch gain < 0,1 dB và pha < 5° không tính. Mạch mẫu ở −6/+6 dBu: 12AX7 2x; BJT, biến áp+lõi 4x; JFET common-source và JFET DI 8x; MP573 (+4/+18 dBu) 2x. Sine đơn ở mức quá tải không có gì che nên cần OS cao hơn: thêm `--strict` nếu gear dùng cho test tone/mastering. Đèn: thấy `WARN tube grid driven positive` nghĩa là card thiếu dòng lưới, overdrive không giống đèn thật (tầng 12AX7, lưới 68k, +10 dBu: lệch 2,6 dB mức ra, 11 dB H2). `12AX7`, `12AU7` và `12AT7` đã có (`GG`/`XI`/`CG`, số đo thật); đèn khác: thêm ba tham số này từ đường Ig(Vgk) có nguồn, hoặc giữ mức dưới đó. Hạ `--os` chỉ khi `os-pick` cho phép.
`--linearize REF`: `os-pick` tự tìm (so với mạch đầy đủ tới +6 dBFS vào plugin, nên vẫn clip đúng; preamp 7 transistor 81 → 23 % CPU ở clip); tự chọn tay cũng được. Đưa cùng cờ đó cho `dk bridge`, `dk verify-cpp` và `os-pick`, KHÔNG đưa cho `audit-4b` (Oracle phải là mạch đủ). `os-pick` đo thêm với mọi pot ở 1, kể cả pot có tên trong `--set`; báo `over` thì bỏ linearize.

## Dựng Project (một lần mỗi gear)

1. Chạy một lệnh: `gmk.py init <proj_dir> --name <TênPlugin> --code <Mã4KýTự> --comp-base` (tạo sẵn `DECISIONS.md` có Gate điền sẵn `map/lib/sources`, `CASE_STUDY.md` đi kèm cho beta/tổng kết, `sync_map.tsv` (ví dụ đã comment), `sources/manifest.tsv`, `spice/models.lib` = `audio_std.lib` của kit (nhãn `src=` tra sổ kit), `netlist/`, `results/`, và `dsp/` từ `VDL_COMP_DSP_Base_1_0_4` kèm `gmk_dk_runtime.h`).
2. Golden netlist xong: `gmk.py lock netlist/<MÁY>_R1.net`.

## Mở mỗi chat bằng một dòng

| Gõ | Agent làm | Bạn làm |
|---|---|---|
| `ROLE: HW · Mở đầu · đích X, donor Y` | Golden netlist, gap map, sound brief, đích đo | Duyệt một lần |
| `ROLE: HW · <block>` | Tính tay → `ac --sens` → `ac` trước/sau → `ear` → `lock` | Duyệt chỉ khi đổi cấu trúc |
| `ROLE: DSP · 4a` | Dịch netlist (`net::`), FR DSP vs `ac`, render | Nghe |
| `ROLE: DSP · 4b` | Rút gọn CPU: trùng bit → dưới ngưỡng → `os-pick` → xin duyệt | Duyệt bậc "nghe ra" |

## Lệnh

```
gmk.py freeze [--root P] [--decisions F] [--timeout S]      # bước cuối: chạy lại verify-cpp / audit-4b / CPU / anchor / curve-check / wrapper_check (plugin = Engine; build VST3 lại nếu bản trên đĩa đã khác, cần JUCE: đặt JUCE_DIR) theo dòng `# cmd` rồi chấm số MỚI; rc 0 = FROZEN, 1 = NOT FROZEN, 2 = FROZEN WITH n UNAPPROVED ACCEPT
gmk.py [--timeout SEC] check [--root P] [--decisions F] [--release] [--allow-accept] [--approvals FILE] [--json]
                                            # gate + handoff; exit codes: 0=PASS, 1=FAIL, 2=ACCEPT_PENDING, 3=TOOL_ERROR/TIMEOUT
                                            # --release: numeric threshold re-validation on verify_cpp/audit4b/curve-check/cpu/pluginval
gmk.py stage [check S0|S1|S2 | next] [--root P] [--json]  # cổng giai đoạn S0–S2 (chỉ rõ bước chưa đạt)
gmk.py study [check|digest] [--root P] [--json]            # kiểm CASE_STUDY.md và tóm tắt telemetry.jsonl (1 trang)
gmk.py anchor <net> --targets targets.tsv [--root P] [--in A] [--out B] [--save <project>/evidence/anchor_main.txt]   # Lớp 5: neo bench công khai (có holdout)
gmk.py anchor A.net B.net C.net ... --targets targets.tsv ...   # xếp hạng nhiều cách nối: 1 bảng, ít đích trượt trước, rồi RMS lệch/dung sai; không phải bằng chứng phát hành
gmk.py lock <net> [--name R3]               # block PASS: audit, ghi sha + bảng thay đổi sinh từ diff vào sổ
gmk.py ac <net> --in A --out B [--map sync_map.tsv] [--models lib] [--set SW1=HI,SW4?30=HI,P1=0.5] [--close D1:A-K] [--csv f.csv] [--sens 5%]
                                            # --map: biến áp ghép (REF_LM, _DCR_P/S, _K) giống spice; không --map = lý tưởng như cũ
gmk.py spice op|thd|ac <net> --models spice/models.lib --map sync_map.tsv [--set ..] [--load OUT_P,OUT_N=24k] --in A,B --out C,D [--f 20 | --f 10:40000:48 cho ac] [--levels 0,10,20] [--ppc 256] [--csv thd.csv]
gmk.py spice ac <net> ... --sens 20%        # độ nhạy khi có đèn/transistor: mỗi R/C/L, mỗi hằng số trong map, tham số chính của card đèn/transistor ±20%, bảng như `ac --sens`
gmk.py spice ac <net> ... --config "LOW=SW1=LO;HIGH=SW1=HI" --at 15,1000,30000 [--csv fr.csv]
                                            # mỗi cấu hình một dòng, mỗi tần số một cột (dB); --csv ghi fr_LOW.csv, fr_HIGH.csv
                                            # mỗi lần chạy ngspice tối đa 4096 MB RAM (GMK_MEM_MB=<MB>, Linux/macOS; Windows chỉ có --timeout)
gmk.py ear a.csv b.csv | a.wav b.wav [--null -90] [--align] [--abs-gain] [--ch N] | --thd [--band 20000] a.wav b.wav   (> ear_x.txt để trích)
                                            # --align bù trễ + gain (capture); --abs-gain chấm cả gain (cùng kích thích, cùng đơn vị)
                                            # csv FR, hoặc csv quét THD (spice thd / bảng đích in_dbu,thd_pct|thd_max_pct)
gmk.py dk fr|ir <net> --in A --out B [--map sync_map.tsv] [--models lib] [--set ..] [--fs 48000] [--os 4] [--csv f.csv] [--wav ir.wav]
                                            # DK tuyến tính từ netlist: H(z) tự kiểm với ac (song tuyến), ir = đệ quy thời gian
gmk.py dk match models.lib matched.lib       # card chỉ giữ tham số DC dk dùng (in phần bỏ = trục b)
gmk.py dk op|thd <net> --models matched.lib --map sync_map.tsv [--set ..] [--load A,B=24k] [--rs 150] --in A,B --out C,D [--at N1,N2] [--f 1000] [--levels ..] [--ppc auto] [--core on|off] [--linearize REF*]
                                            # csv giống spice thd; in Newton (vòng, không hội tụ), nút thả nổi DC, cond sau cân bằng
gmk.py dk op <net> --models .. --map .. --solve P2:TP4=3.0   # tự tìm vị trí trimmer P2 để TP4 đúng điện áp in trên sơ đồ (C,E=6 là hiệu hai nút); in luôn --set và giá trị khóa
gmk.py dk fit <net> --models matched.lib --map sync_map.tsv --in A,B --out C,D --param T1_SAT --target target.csv [--csv out.csv]
                                            # fit một tham số *_SAT theo dòng đầu target.csv, các dòng sau để kiểm
gmk.py dk fit <net> --map sync_map.tsv --xfmr T1 --spec "1% 0dBu 30Hz rs=600 rl=10k" [--spec ...] --src <id>
                                            # T1_SAT từ dòng méo của datasheet: tự dựng mạch thử (tỉ số ở netlist; LM, DCR, K ở map), in dòng sync_map; 0dBm@600 được; pri=/sec= chọn cách nối cuộn
gmk.py dk bridge <net> --models lib --map m --in A --out B --outdir dsp --name ns [--set ..|--config ..] [--os 8|4|2]
                                            # <ns>_dk.h + CompModel.h/Params.h/Block.h cho VDL_COMP_DSP_Base: 1.0 FS = 1 V;
                                            # núm plugin = Drive, Output, Mix, mỗi pot (mặc định vị trí --set), chọn config; OS 8x
                                            # grDb = gain tín hiệu nhỏ @1 kHz − RMS ra/vào
gmk.py dk emit <net> --models matched.lib --map sync_map.tsv --config NAME=SET[;..] --name ns --outdir DIR --in A,B --out C,D [--load ..] [--rs ..]
                                            # sinh DIR/<ns>_dk.h + DIR/gmk_dk_runtime.h; header ghi sha netlist + models + map (check bắt STALE)
gmk.py dk regen <dsp | x_dk.h> [--force]    # đổi trị số linh kiện / model / netlist xong: sinh lại DSP (emit, partition, bridge) bằng lệnh ghi trong header;
                                            # IDENTICAL, hoặc CHANGED kèm gain, đáp tuyến, hài trước/sau. Header cũ: thêm --in, --out như dòng FAIL chỉ.
gen_consts.py <net> <out.h> --board MAIN --name R2
gmk.py sources init|add|check [--root P]   # WP1 sổ nguồn (sources/manifest.tsv): hash file, url=UNVERIFIED
fit_curve.py diode|zener|bjt|jfet|triode <data.csv|.utd> --name P --src ID [--pol N|P] [--ia-min AMP] [--loss soft_l1] [--verify-spice]   # fit .MODEL + nhãn nguồn; đèn đọc thẳng .utd của uTracer
fit_curve.py sanitize <tube.sub> --out <FILE|->            # .SUBCKT đèn PSpice/LTspice tải về -> cú pháp ngspice
extra/check_deck.py <deck.cir> [--lib audio_std.lib]       # soi deck .cir/.sub tải về: 1M = milli, lệch thứ tự chân
gmk.py init <dir> [--name N --code C] --comp-base  # dựng Project + VDL_COMP_DSP_Base -> dsp/ (bắt buộc cho dk bridge)
gmk.py audit-diff <net> --models lib --map m --in A --out B [--levels -10,0,10]   # Lớp 1: dk vs ngspice (OP, FR, THD)
extra/audit_mutate.py audit-mutate <net> [--board B]       # Lớp 2: Mutation Testing 20 ca bắt buộc FAIL đúng ref/node
gmk.py curve-check <lib> <MODEL> <data.csv> --kind diode|zener|bjt|jfet|triode [--root <Project>] [--pol N|P] [--ia-min AMP] [--max-err 10]   # Lớp 3 (BJT: Ic + hFE); CSV cần `# src=<id> page=<p> method=table` để gắn VERIFIED (`method=plot tool=<tên>` giữ UNVERIFIED; thiếu `tool=` là FAIL, xem `TOOLS.md`)
gmk.py dk verify-cpp <net> ... [--set ..|--config ..] [--fs 48000 --os 4] [--oracle-spice] [--oracle-wav cap.wav] [--outdir DIR]
                                            # Lớp 4: C++ -Werror null ≤ −120 dB vs Python DK; --oracle-spice: gain ≤ 0.1 dB, H2..H7
                                            # ≤ 0.2 dB hoặc phần dư ≤ −70 dBc vs ngspice (cùng cửa sổ chu kỳ 11–15)
gmk.py audit-4b <net> ... (--dsp <dsp> [--params JSON | --config "A=..;B=.."] | --product <w1.wav,..>) --levels <d1,..> [--f 1000,5000] [--neg] [--null -60]   # 4b vs 4a Oracle (16x): null, gain tuyệt đối, THD; --dsp render qua Engine plugin, bù PDC
extra/hph_check.py <plugin.vst3> --root P [--save P/evidence/hph.txt]   # soi VST3 lần hai bằng hph v0.2.0: khối dài ngắn, reset (hph chỉ so kênh trái), NaN, cấp phát bộ nhớ trong process(). Chỉ Linux, cần gcc. Không có hph: NOT RUN (rc 3)
extra/s1_check.py bom-parse <partslist.pdf|.txt|.csv> -o BOM.csv [--board B]    # S1 parts list của hãng -> BOM.csv; đọc hết các dòng `not read`
extra/s1_check.py bom-diff <net> <BOM.csv> --board B [--allow [B.]REF:NET=BOM,..] [--ignore REF,..] [--ignore-file scope.tsv]    # S1 netlist vs BOM; scope.tsv: `C20-C28 <lý do>` mỗi dòng, linh kiện ngoài phần mô hình
extra/s1_check.py op-compare <net> <tp.tsv> --mode dk|spice --models lib --map m [--tol 0.1]            # S1 điểm DC vs test point
extra/s1_check.py read2 <schematic.pdf> --bom <BOM.csv> -o read2.net   # S1 đọc bản vẽ lần 2 từ nét vector
extra/s1_check.py lvs <net> <net đọc lần 2> [--board B] [--save evidence/netgen.txt]      # S1 hai lần đọc schematic có ra cùng một mạch (netgen-lvs)
gmk.py dk gr | spice gr <net> --models lib --map m --in A --out B [--lo -30 --hi 0 --atk .. --rel ..]   # compressor: gr_ss, tau63
gmk.py selftest
```

`check` chỉ FAIL ở thứ máy kiểm được: kit MANIFEST, netlist = dòng cuối sổ, audit cấu trúc, check_sync (SHADOW), file trích trong block cuối (có thật, làm trên netlist trong sổ). Ô `<…>` chưa điền hiện ở CHƯA LÀM.
Fixture: dòng `sync_map.tsv` với biểu thức `-` và cột 5 = số (rail đặt tên như node; `T1_LM` Lm mỗi cuộn sơ cấp, `T1_DCR_P`/`_S`, `T1_K`). `check` in dòng `fixture` đếm PLACEHOLDER/PROXY/UNVERIFIED.
Model SPICE & Sổ nguồn (WP1): nhãn `* gmk: VERIFIED|UNVERIFIED|PROXY src=<id>`; khi có `sources/manifest.tsv` (hoặc `sources:` ở Gate), `check` kiểm `id` tồn tại, `sha256` khớp file, `VERIFIED` bắt buộc `kind=file` hoặc `drawing` + có `page`. Không đóng gói `sources/` vào bản phát hành. Nhãn nằm ngay trên mỗi `.model`/`.subckt`; `lib:` trong Gate cho `check` đếm theo nhãn; `spice`/`dk` FAIL khi model đang dùng thiếu nhãn hoặc `src=`; `dk match` giữ nhãn.
`dk` hỗ trợ: Diode/Zener (`BV/IBV`), BJT, JFET, Triode, Pentode (`6V6GT`), Op-amp clip, Opto (`VTL5C3`), VCA (`THAT2181`), OTA (`LM13700`), MOSFET (thẻ SPICE `LEVEL=1`: `KP VTO LAMBDA IS W L LD RD RS GAMMA PHI CGSO CGDO CGBO`, PMOS ghi `VTO` âm, chân `B` tùy chọn; `LEVEL` khác thì FAIL), `DG412`, `BUSSED_RN`, `HEAD_COIL`, `REG_ADJ`, `CORE` (`*_SAT`, `*_HYST` một cực; hoặc lõi trễ Chan `*_BS *_BR` (T) `*_HC` (A/m) `*_AREA` (m²) `*_LPATH *_LGAP` (m) `*_TURNS` `*_KMIN`, `*_LGAP` mặc định 0, `*_KMIN` 20: vòng lặp nhỏ là quy tắc của kit, không phải của bài báo Chan). `--temp C` (mặc định 27) đặt một nhiệt độ cho cả mạch, dùng được với mọi lệnh `dk`, `os-pick`, `audit-4b`: diode và BJT theo luật SPICE (`EG XTI XTB`), đèn giữ nguyên thẻ, JFET/MOSFET/opto/OTA chưa có luật nên FAIL. Chưa có: Jiles-Atherton, điện dung tiếp giáp (`audit-diff` so đáp tuyến với thẻ đủ: lệch > 0,1 dB ra `MODEL GAP`).
check_sync: mảng sinh bằng script bọc `// gmk:off <lý do>` … `// gmk:on`.

## Chuyển Project cũ sang v0.5 (một lần, vì định dạng sổ đổi)

1. Xoá `AGENTS.md` và thư mục kit khỏi Project; Project instructions: `Dùng plugin gear-mod-kit`.
2. Bảng Netlist: thêm cột File (đường dẫn `.net`) cho ít nhất dòng cuối; hoặc giữ `netlist:` trong `## Gate`.
3. REPORT cũ giữ làm lịch sử; block mới ghi trong sổ qua `lock`. Gộp GAPMAP vào mục `Gap map` khi tiện, không bắt buộc.
4. `gmk.py check`. Từ v0.5 trở đi, nâng kit = cài plugin mới. v0.6–0.7 không đổi định dạng sổ hay netlist; cột 5 của `sync_map.tsv` là tùy chọn.
