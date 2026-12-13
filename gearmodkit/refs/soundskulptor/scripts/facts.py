F='https://www.soundskulptor.com/forum/index.php?topic=%s.0'
def fp(t,m): return 'https://www.soundskulptor.com/forum/index.php?topic=%s.msg%s#msg%s'%(t,m,m)
def doc(n): return 'https://www.soundskulptor.com/skdocs/%s.pdf'%n
def prod(p): return 'https://www.soundskulptor.com/en/'+p
MP573=prod('mic-preamps-di/1-1-mp573-microphone-preamplifier-for-the-500-series.html')
R=[]  # donor, area, parameter, value, conditions, grade, url, locator, note
def a(*x): R.append(x)
# ---------------- MP573 ----------------
a('MP573','DC-OP','node A..L reference DC voltages (REV2.2 board photo)','A 2.5; B 4.0; C 22; D 13.3; E 2.0; F 12.7; G 0.9; H 4.2; I 0.35; J 3.6; K 22.3; L 3.0 V','no input; ref TP2; tolerance +-10% (staff text); output xfmr connected','staff-forum',fp(5,5),'t5 m5 (JPK) + attachment image images/mp573_t5_a75.jpg','node->netlist mapping NOT done; candidate anchor for DC OP (gmk anchor tp_v) once mapped')
a('MP573','AC-trace','signal trace 0.5 VAC in','T1 pin7 0.9 VAC; TP1 4.8 VAC; output xfmr yellow wire 8.4 VAC','0.5 VAC at input XLR pins 2-3 (measured with preamp connected); Gain=40, TRIM=Min; ref TP2','staff-forum',fp(5,5),'t5 m5 (JPK, edited 2024-04-19); repeated t462 m2631, t520 m3180','Z switch position not stated (assume 1200); ratios: T1 7 vs XLR +5.1 dB, TP1/pin7 +14.5 dB, yellow/TP1 +4.9 dB; "yellow wire" = output xfmr primary side (not confirmed)')
a('MP573','impedance','output impedance at 1 kHz','66 ohm','measured by JPK 2024-12-31','staff-forum',fp(536,3251),'t536 m3251','supersedes older "600 ohm" claim quoted by user in same thread (not a staff number)')
a('MP573','power','inrush limiter','U1 LM317T + R27 7R5 -> 170 mA; R27=10R -> 125 mA; 12R -> 100 mA','slow start; JPK warns higher R27 affects sound near saturation','staff-forum',fp(358,2008),'t358 m2008','also: shorting U1 pins disables limiter (t520 m3164)')
a('MP573','power','Q6 output transistor dissipation','~1.25 W','normal','staff-forum',fp(7361,10713),'t7361 m10713','')
a('MP573','LED','clip/activity LED thresholds','green ~140 mVAC; red ~1.4 VAC at input','1 kHz, Z=1200; green: Gain=10 Trim=-10; red: Gain=10 Trim=+10; measured with preamp connected','staff-forum',fp(7361,10713),'t7361 m10713 (JPK)','red = 20 dB above green incl. 20 dB trim span; LED level vs absolute output dBu NOT stated by staff')
a('MP573','AC-trace','R50 AC level','left 0.14 VAC; right 0.57 VAC','100 mVAC 1 kHz in; Gain=20; Trim=+10; Z=1200; ref 0V','staff-forum',fp(7361,10664),'t7361 m10664 (JPK)','staff gave no explanation of R50 role')
a('MP573','transformer','input xfmr primary DC via XLR 2-3 (module powered)','48 ohm @1200 ; 12 ohm @300','JPK check for "no low end"','staff-forum',fp(232,1135),'t232 m1135','')
a('MP573','transformer','output xfmr Carnhill VTB1847 DCR','yellow-orange 7.6; red-brown 6.4; blue-green 21; violet-black 21 ohm','unplugged; JPK values','staff-forum',fp(7342,10521),'t7342 m10521','user builds report 7.8-8.2 / 6.6-6.9 / 20.8-21.9 ohm (t75 m344, t101 m479, t399 m2230) = within normal spread')
a('MP573','transformer','input xfmr VTB9045 DCR (user-measured, good unit)','2-4 and 3-5 ~25 ohm; 7-9 and 8-10 ~126-136 ohm','unplugged; user readings','user-forum',fp(101,479),'t101 m479 (Dolbah); t7349 m10584','not staff-published; use only as sanity range')
a('MP573','impedance','older board input Z jumper JMP1','"o o - o o" = 1200 ohm ; "o - o o - o" = 300 ohm','non-switchable older MP573','staff-forum',fp(506,3083),'t506 m3083 (JPK)','confirms 1200 default / 300 alt convention; newer board uses RLY3 (TQ2-24V) for 300 ohm (t520 m3164)')
a('MP573','bias','output stage bias','staff post: bias voltage drifts with Q6 temperature; ~2.9 V acceptable (JPK 2025-06-05). The 3.0 V across R39 (TP4+ / TP2-) via P2 comes from the setup guide PDF, not from this post','JPK 2025-06-05','staff-forum',fp(7342,10521),'t7342 m10521; 3.0 V/R39: '+doc('mp573-setup-guide-02')+' (setup step)','number 3.0 not in the post text')
a('MP573','power','supply references','V+ to TP2 about 24.2 V (24.0 V with output xfmr; 24.2 from setup guide PDF, users report 23.7-25.1); TP2 about -9 V vs 0V; D4 anode -15 V; U1/U2 case -15 V; R24 = 12 ohm','JPK replies','staff-forum',fp(399,2245),'t399 m2245; t217 m1038; t7359 m10618','')
a('MP573','topology','ICs not in audio path','IC(s) only drive the clip LED; audio path = discrete transistors','JPK','staff-forum',fp(228,1109),'t228 m1109','')
a('MP573','manual','gain structure','gain 10-60 dB in 6 steps; trim +-10 dB (0..70 total); 300 ohm = +6 dB; LINE = -26 dB and 10 kohm; 10 and 20 dB steps bypass first stage; LED fed by both stages','manual rev 2.1 (19/12/2015)','manual',doc('mp573-usermanual-02'),'p.1','')
# ---------------- TS500 ----------------
a('TS500','test-table','official 1 kHz level test (output VAC at XLR 2-3)','TAPE SAT left 9.2; center 7.4; right 7.1 VAC','in sine 1 kHz 0.4 VAC measured at input XLR; BIAS right; TS500 ON; both pots 10','staff-forum',fp(83,377),'t83 m377 (JPK 2021-03-25)','approximate, meter dependent; user units spread about +-12 % (pot tolerance 20 %, t270 m1501)')
a('TS500','test-table','official LF tests','40 Hz 0.25 VAC (SAT left, BIAS center): 7.5/15/30 ips = 9.4/8.5/7.5 VAC; 60 Hz: 7.5/9.3/8.7 (order as published); 80 Hz: 5.4/7.9/9.3 (+BIAS right 6.1)','pots 10','staff-forum',fp(83,377),'t83 m377','HTML table garbled in extraction: verify cell order on the page before using; 60 Hz row order assumed 7.5/15/30 ips')
a('TS500','test-table','official 10 kHz test','7.5/15/30 ips = 2.5/4.1/5.1 VAC; 7.5 ips + BIAS right 5.1 VAC','0.25 VAC in; SAT left; BIAS left','staff-forum',fp(83,377),'t83 m377','JPK: 10 kHz reading is meter limited; user multimeters with autorange read low (t270 m1506)')
a('TS500','AC-trace','TP trace A','TP1 1.4; TP2 6.0; TP3/TP4/TP5 2.7; TP6 2.5; TP7 4.9 VAC','1 kHz 0.4 VAC in; pots 10; SPEED 30; SAT left; BIAS right; ref 0V; +-10% unit to unit','staff-forum',fp(134,597),'t134 m597 (JPK 2021-06-05)','')
a('TS500','AC-trace','TP trace B','TP1 0.9; TP2 3.8; TP3/TP4/TP5 1.5; TP6 1.3; TP7 4.8 VAC (+-15%)','0.25 VAC in; all switches left except bypass right; pots max','staff-forum',fp(246,1247),'t246 m1247 (JPK 2022-04-30)','gives gain along chain TP1..TP7 for DSP stage-by-stage compare')
a('TS500','DC-OP','TP DC with no signal','TP1..TP7 = 0 V DC','no input','staff-forum',fp(246,1247),'t246 m1247','')
a('TS500','switch','U6 (analog switch) DC swing for LF/HF speed tests','pin 8: +12 to -13 V; pin 9: +15 to -13 V; D1,D2 = 2V4 zener, D8,D9 = 1N914','JPK 2022-07-13','staff-forum',fp(270,1503),'t270 m1503','')
a('TS500','setup','vu-meter calibration','1 kHz ~1 VAC in; DRIVE until 6.5 VAC at TP2 (0V ref) = 3 dB below clipping; P1 sets last red LED','setup guide','manual',doc('ts500-setup-guide-01'),'step 5','6.5 VAC at TP2 = TP2 clip reference (~9.2 V peak)')
a('TS500','manual','speed/tape/bias-eq','3 speeds 7.5/15/30 ips; 3 tape formulations (light/medium/heavy saturation); BIAS/EQ: left = head bump + HF roll-off, center = head bump only, right = full correction','manual rev 1.1 (21/09/16)','manual',doc('ts500-usermanual-01'),'p.2','')
# ---------------- True Grit ----------------
a('TRUEGRIT','supply','rails and heater','V+/V- a little above +-15 V; tube heater 12 V across the 2 extreme pins of tube PCB','JPK 2024-12-10','staff-forum',fp(528,3211),'t528 m3211','')
a('TRUEGRIT','component','R25, R26','56k (layout doc was wrong, corrected)','','staff-forum',fp(528,3211),'t528 m3211','check project copy of layout doc revision')
a('TRUEGRIT','topology','tube stage location','between TP3 and TP4','','staff-forum',fp(528,3211),'t528 m3211','')
# ---------------- CP4500 ----------------
a('CP4500','DC-OP','rails and control voltages','+-15..16 V; +-12 V (11.1..12.9); TP12 0 -> -2.3 VDC as makeup 0 -> +20; TP13 -1.8 -> +2.8 VDC as threshold -15 -> +15','Mix 100%, Ratio 10, Attack 0.1, Release 1.2, IN pressed','staff-forum',fp(3,3),'t3 m3 (JPK sticky)','')
a('CP4500','AC-trace','input chain','3 VAC in -> TP6 = TP7 = TP8 = 1.5 VAC; TP1/TP2/TP3 = 1.5 VAC; output = 2 x TP2 (bypassed/ON equal)','threshold +15; makeup 0','staff-forum',fp(37,87),'t37 m87; t303 m1698','')
a('CP4500','control','side chain','R95 left pin goes -12 V..+12 V with Threshold pot; trimmer action +-0.8 dB; removing one VCA drops output by 0.75 V','','staff-forum',fp(353,1954),'t353 m1954; t303 m1698; t422 m2355','')
# ---------------- CP5176 ----------------
a('CP5176','AC-trace','side-chain/audio levels','1 VAC in -> TP1 0.65 VAC; 100 mVAC in -> bypass out 100 mV, TP1 73 mV, TP2 1.4 VAC, L1 top 8 VAC; U1 pin1 1.4 VAC, pin5 0.7 VAC','compressor engaged','staff-forum',fp(402,2291),'t402 m2291; t258 m1405; t7380 m10805','')
a('CP5176','DC-OP','TP6','-4.5 to -1.2 VDC over P6 range','JMP1 on 2-3','staff-forum',fp(235,1141),'t235 m1141','')
a('CP5176','DC-OP','DOA output offset','a few mV max at L1 top pin','','staff-forum',fp(7,7),'t7 m7 sticky','')
# ---------------- CP554 ----------------
a('CP554','AC-trace','transformer chain','4 VAC in: T1 sec (7-10) ~0.9; T2 prim (2-5) ~0.1; T2 sec (7-10) ~0.19; TP1 ~4.7 VAC (output xfmr disconnected ok)','','staff-forum',fp(466,2640),'t466 m2640','3 Carnhill transformers in path (t290 m1607)')
a('CP554','DC-OP','bias and control','TP3 -10..-11 V; output bias 3 V (TP2-TP3); CV pin 3 V; D14 anode ~1.05 V; D20 zener a little above 4 V; JMP1 pin1 4.7 VDC','','staff-forum',fp(389,2169),'t389 m2169; t275 m1529; t295 m1637; t7405 m10972','')
a('CP554','AC-trace','threshold setup','input 1 kHz 6.15 VAC at threshold -6 dB; TP4 = TP5 = 2.8 VAC (JMP1 removed); R43 top ~0.3 VAC','','staff-forum',fp(295,1637),'t295 m1637; t327 m1746','')
# ---------------- LA502 / LA502T ----------------
a('LA502','transformer','DCR','primary (TP1 to 0V) ~5-5.5 ohm; secondary ~23 ohm','','staff-forum',fp(181,850),'t181 m850; t82 m393','')
a('LA502','setup','output level','1 VAC in -> 15 VAC across R17 (27 VAC possible, 0.73 W); -20 dB LED set at 1.5 VAC; output is floating (measure XLR 2-3, extender pin2 vs pin4)','','staff-forum',fp(82,649),'t82 m649; t242 m1410; t524 m3191','')
a('LA502','AC-trace','PEAK pot','TP2 0..14 VAC without U6; 0..1.9 VAC with U6; TP3 DC 0..1.2 V','1 VAC in; SW1,2 left; SW3,4 center; GAIN 0','staff-forum',fp(242,1412),'t242 m1412','')
a('LA502','spec','LF response and noise','20 Hz attenuation <= 0.3 dB when driven from low Z; staff run converters at +24 dBu to improve noise','','staff-forum',fp(214,10567),'t214 m10567; t82 m655','')
a('LA502T','spec','optical cell decay','about 200-300 ms, not shown by LEDs (side chain driven)','','staff-forum',fp(7437,11133),'t7437 m11133','')
a('LA502T','DC-OP','test points','TP4/TP5 11-12 VAC at 15 VAC out; TP8 DC 0 V at no GR; U4 pin13 0.08 -> 0 V over TR1; U3 pin2 0.75 -> 0.2 V over TR2; step: 15 VAC / 10.6 V (-3 dB) / 1.5 V (-20 dB)','','staff-forum',fp(7438,11138),'t7438 m11135, m11138','')
a('LA502T','mod','REV1.4 corrections','soft-clip diodes D1-D4 connections missing on REV1.4 PCB; replace R16 by 100 nF film (C5 leakage causes ~20 mV offset at gain 0)','JPK','staff-forum',fp(7419,11032),'t7419 m11032','')
# ---------------- MU524 ----------------
a('MU524','heater','tube heater','6 VDC between side pins; rises 1 -> 2 V then to 6 V after ~10 s','','staff-forum',fp(341,1893),'t341 m1893; t404 m2415','')
a('MU524','AC-trace','input chain','input xfmr: 0.65 VAC on pins 7-10 (IN pot max), 0.27 VAC on pins 2-5; TP3 1.8 VAC +-20 % (also with ICs removed)','','staff-forum',fp(352,1950),'t352 m1950; t378 m2121','')
a('MU524','dynamics','max gain reduction','1.5 VAC (+6 dBu) drive gives > 15 dB attenuation; lower R16 to raise max GR','','staff-forum',fp(349,1919),'t349 m1919','')
# ---------------- EQ573 ----------------
a('EQ573','AC-trace','bypass/in levels','2 VAC in: TP1 1; TP2 1; TP3 0.9; TP4 0.8 VAC (black PCB); bypass = half input at U1 pin1 (1 VAC)','','staff-forum',fp(355,1988),'t355 m1977, m1988','')
a('EQ573','response','HF behaviour','~-1 dB at 20 kHz = original 1073; flat to 20 kHz by C47 100p (not 470p) and C60 47p (not 150p); 16 kHz attenuation EQ in <0.7 dB','JPK 2026-09-12 / 2023-05-10','staff-forum',fp(7425,11125),'t7425 m11125; t368 m2056','')
a('EQ573','DC-OP','rails','V+ +16 V, V- -16 V; relay coil D1 > 20 V when EQ on; TP1 0.68 VAC','','staff-forum',fp(7375,10780),'t7375 m10780; t355 m1964','')
a('EQ573','image','DC voltage pictures','EQ573 and EQ573-II DC test-point pictures (board photos)','','staff-forum',fp(25,41),'t25 m41 sticky','image URLs return 404 as guest (img/cms/debug/eq573-volts.jpg); ask staff or view logged in')
# ---------------- EQP501 ----------------
a('EQP501','AC-trace','levels','2 VAC in -> TP1 1.3 VAC; 3 VAC in -> TP1 2, TP3 0.17, TP2 1.7 VAC; P5 top 0.11 VAC at 2 VAC (0.22 at 4)','','staff-forum',fp(51,231),'t51 m231; t105 m501; t69 m308','<1 dB gain change when engaged = pot tolerance, R13 15k tweak (t105 m10966)')
# ---------------- AB528 / MP566 / MP512 / DI503J / others ----------------
a('AB528','impedance','300 vs 1200','300 ohm +6 dB; mic Z must be < Zin/10 (1200: <120 ohm; 300: <30 ohm); output xfmr secondary B2-B4 ~38 ohm; Q5 heatsink test point I ~ -0.5 V','','staff-forum',fp(519,3186),'t519 m3157, m3186; t530 m3221; t7417 m11026','')
a('MP566','impedance','input Z','~1k2 (post says "1k2")','','staff-forum',fp(202,962),'t202 m962; t213 m1026','HV rail 225 V TP2; +-16 V; U7 LM1086 12 V; PTC2 ~1 ohm, L2 < 1 ohm')
a('MP566-II','response','HF','-3 dB point above 40 kHz; C10 22p; C19 100n (1u only if clip LED does not turn off)','','staff-forum',fp(7442,11158),'t7442 m11158','')
a('MP512','transformer','DC resistances','in hot-cold powered 36 ohm; out hot-cold pad max 37 ohm; xfmr pins 1-4 38 ohm, 5-8 3.2 kohm; R3 150R','','staff-forum',fp(471,2853),'t372 m2074; t471 m2853; t356 m1987','')
a('DI503J','ratio','Jensen DI xfmr','1 VAC in -> 80 mVAC out (-22 dB, 12:1) ; preamp mode up to 9 VAC out; JPK also says "10:1" (t376 m2094) - inconsistent, -22 dB measurement preferred','','staff-forum',fp(441,2497),'t441 m2497; t376 m2094','')
a('EQ531T','response','HPF','<= 0.5 dB loss at 1 kHz with HPF fully CW; LA502 and EQ573 loadable with 600 ohm flat to 20 Hz','','staff-forum',fp(7344,10578),'t7344 m10578; t7352 m10596','')
a('MC624','spec','steps','-63..0 dB in 1 dB steps; offsets added to main level; 1% resistor mismatch = 0.09 dB','','staff-forum',fp(567,3371),'t567 m3371; t185 m872','')
a('SK49','heater','tube heater current','~140 mA, R13 ~27 ohm -> ~3.78 V; lower R13 if < 133 mA (3.6 V)','','staff-forum',fp(7376,10774),'t7376 m10774','')
a('501','power','phantom','55 V from switcher (T1 D1 R6 C6 C9 C14 L1) measured on R7','','staff-forum',fp(110,525),'t110 m525','')
# ---- DC point pictures read from staff images ----
a('CP554','DC-OP','node A..G reference DC voltages (REV1.3 board photo)','A 0.9; B 4.0; C 0.36; D 23.7; E 3.5; F 3.0; G 24.6 V','black probe on TP3 (picture legend)','staff-forum',fp(389,2169),'t389 m2169 (JPK) images/cp554_t389_a110.jpg','values transcribed by eye from picture; tolerance not stated in the legend; netlist mapping not done')
a('CP5176','DC-OP','node A..G reference DC voltages (REV1 board photo)','A 12.8; B -0.6; C 13.3; D -0.2; E 15.1; F -0.8; G -15.1 V','reference probe not shown in picture (0V assumed, UNVERIFIED)','staff-forum',fp(7,7),'t7 m7 (JPK) images/cp5176_t7_a73.jpg','transcribed by eye; t7393 m10864: JPK accepts D = -0.133 V vs -0.2 V as probably OK')
a('AB528','DC-OP','node A..M reference DC voltages (REV1.4 board photo)','A +3.9; B +0.65; C +4.5; D +5.5; E +15.3; F -0.5; G +14.7; H -5; I -0.5; J -12.9; K -13.4; L +15.2; M -15.3 V','reference probe not shown (0V assumed, UNVERIFIED)','staff-forum',fp(498,2966),'t498 m2966 (JPK) images/ab528_t498_a77.png','F label reads "-0V5" and I "-0V5" in the picture; transcribed by eye')
a('MP573','DC-OP','older REV1.3 board photo (partial)','12.7; 13.3; 2.0; 2.5; 4.0; 22 V at unlabeled points','no letters in picture','staff-forum',fp(7363,10715),'t7363 m10715 (JPK) images/mp573_t7363_a105.jpg','same values as REV2.2 D/F/E/A/B/C: DC operating point unchanged between revisions (inference from numbers, mapping unconfirmed)')
