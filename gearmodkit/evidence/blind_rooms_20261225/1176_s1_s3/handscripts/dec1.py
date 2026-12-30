p='DECISIONS.md'; t=open(p).read()
def sub(a,b):
    global t
    assert a in t,a[:60]; t=t.replace(a,b,1)
sub("- bom_args: <sources/BOM.csv: trị số chép từ bản vẽ; thêm `--allow \"S9:SPST=Toggle SPST 3A\"`, `--ignore-file` khi cần>",'- bom_args: sources/BOM.csv --ignore-file sources/scope.tsv --allow "T1:1.5811:1=UTC O-12,T2:20:1=UA-5002"')
sub("- op_args: <tp.tsv --models spice/models.lib --map sync_map.tsv; hãng không in điện áp: NONE + lý do>","- op_args: sources/tp.tsv --models spice/models.lib --map sources/tp_map.tsv --set SW9=HI,SW20A=HI,SW20B=HI")
i=t.index('| Khối của đích |'); j=t.index('## Gap\n'); 
t=t[:i]+'''| Khối của đích | Donor có gì | Khoảng cách | Móc sẵn có | Phụ thuộc gap |
|---|---|---|---|---|
| Đường tín hiệu Rev D (T1, Q1, Q2 đến Q6, Q14, T2) | đúng mạch đó, bản vẽ mnats_revd_volts đối chiếu R-10743 | không: đích là chính máy này | R59 (Q bias), R86 (distortion trim) | biến áp T1, T2; thẻ Q1 |
| Mạch điều khiển (Q7 đến Q10, CR2, CR3, R55, R56, S4) | đúng mạch đó | không | R55, R56, S4 | thẻ FDH333, 2N3707 |
| Mạch đo GR, nguồn, đồng hồ | có trên bản vẽ | bỏ: không nằm trên đường tiếng (`sources/scope.tsv`) | cổng V30, VM10 | không |

Đã tìm: `sources/search_log.tsv` (17 dòng, 8 lớp, `sources audit` PASS): sổ tay UA 2002 và 2009, UREI SN 7652+, R-10743, bộ mnats Rev D, trang hiệu chỉnh Hairball, số đo masonaudio, bài gỡ UA-5002 của Delatsch, catalogue UTC 1962-3.
Thứ tự block: 1. hiệu chỉnh R59, R86 và hFE của Q5 (R2) — máy thật nào cũng phải chỉnh hai núm này trước khi đo

'''+t[j:]
i=t.index('| <linh kiện/thông số>'); j=t.index('\n',i)
S='`work/logs/*_sens.log`'
rows=[
"| Q1 2N5457, VGS(off) từng con | `spice ac --sens 20%`: 12,7 dB khi để nguyên R59; quy trình chỉnh R59 (giảm đúng 1 dB) khử phần này | 6: datasheet onsemi trang 4 Fig. 3 → đường mẫu -1,2 V | VTO -1,2516 (bậc 6), R59 = 506 ohm | mở: đường GR theo điều khiển phụ thuộc con FET, không có số đo của con thật |",
"| T1 O-12: Lm, DCR, rò | --sens 20%: Lm dưới Bỏ qua, DCR 0,12 dB: GHI | 1: catalogue UTC 1962-3 trang 19 → 30 đến 20000 Hz ± 1 dB, 12 ohm; bảng UTC (bunkerofdoom) → 45 ohm | Lm 3,1 H, 12/45 ohm, K 0,9999 | đóng ở 1 kHz và đáp tuyến; bão hòa lõi: mở |",
"| T2 UA-5002: Lm, DCR, rò, tỉ số cuộn emitter | --sens 20%: Lm 0,091 dB, DCR 0,098 dB: BỎ QUA | 3: bản sao Kraftwerk, UTM; 2: Delatsch đo máy gỡ ra → 20:1 | Lm 2,3 H, 35 ohm, 20:1 | đóng ở đáp tuyến; bão hòa lõi T2_SAT: mở, không nguồn nào in V·s hay THD ở 50 Hz |",
"| 2N3707 (Q7 đến Q10) và Q5 | IS, BF, VAF ± 20 %: BỎ QUA | 6: TI 1973 không có đường cong; 2: điện áp in của một máy | thẻ thế BC546B, VBE hạ 66 mV theo Q7, Q9; Q5 hFE 100 | đóng: D2 2N3707 UNVERIFIED: dưới ngưỡng (`spice ac --sens 20%`, < 0,1 dB) |",
"| 2N3053 nóng (Q6 1,4 W) | BF, IS, VAF ± 20 %: BỎ QUA | 6: RCA File 432 Fig. 7, 9, đường 125 °C, số hóa bằng WebPlotDigitizer | thẻ 125 °C, lệch tối đa 14,7 % | đóng: D2 2N3053 UNVERIFIED: dưới ngưỡng (`spice ac --sens 20%`, < 0,1 dB) |",
"| 2N3391 | BF, IS, VAF ± 20 %: BỎ QUA | 6: PN100A Fig. 1, 4 | hFE 414 (khớp Q4C, trong 250 đến 500) | đóng: D2 2N3391 UNVERIFIED: dưới ngưỡng (`spice ac --sens 20%`, < 0,1 dB) |",
"| Ngưỡng từng nấc của Rev D | chưa đo được: hãng chỉ in cho SN 7652+ (đầu vào op-amp) | 4: UREI SN 7652+ trang 2 | chưa dùng làm đích | mở |",
]
t=t[:i]+'\n'.join(rows)+t[j:]
open(p,'w').write(t)
