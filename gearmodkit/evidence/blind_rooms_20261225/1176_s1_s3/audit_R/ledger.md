
### SI1  rc=0  5.19s  sha256=35b13758a6679f31  chain=34dd5523681c
`python3 -I fuzz_si.py`  (cwd `/home/claude/scratchR`)
```
N 481399 diff 613 non-meg diff 0 []
Counter({('NoneType', 'float'): 613})
[]
[('10Megohm', (None, 10000000.0)), ('0.5Meglin', (None, 500000.0)), ('.2MegB', (None, 200000.0)), ('10mEgLOG', (None, 10000000.0)), ('.5MegB', (None, 500000.0)), ('22meg', (None, 22000000.0)), ('210mEgohm', (None, 210000000.0)), ('4.7mEgohm', (None, 4700000.0)), ('20.5Meg ', (None, 20500000.0)), ('10mEglin', (None, 10000000.0)), ('10mEg1', (None, 10100000.0)), ('1010meg', (None, 1010000000.0))]
```

### SP1  rc=0  0.2s  sha256=ae65db0c09e40ee5  chain=e98e0393e768
`python3 -I specs1.py`  (cwd `/home/claude/scratchR`)
```
     -> ('thd', 'thd_max_pct', 1000.0, '-', 0.001, '-', '')
Maximum output: +10 dBm at 1% THD into 600 ohms
     -> ('out', 'thd_max_pct', 1000.0, '10@', 1.0, '-', '')
Maximum input level: 2.5 V
Maximum input level: +12 dBu @ 3% THD
     -> ('in', 'thd_max_pct', 1000.0, '12', 3.0, '-', '')
Maximum input level: 21 dBu minimum
     -> ('in', 'thd_max_pct', 1000.0, '21', 1, '-', 'GUESS')
Max output level @ 1 kHz: 26.5 dBu
     -> ('out', 'thd_max_pct', 1000.0, '26.5@', 1, '-', 'GUESS')
Maximum input level: 0 dBFS = +18 dBu
     -> ('in', 'thd_max_pct', 1000.0, '18', 1, '-', 'GUESS')
Maximum output level: +24 dBu (THD < 0.5%) 20 Hz - 20 kHz
     -> ('out', 'thd_max_pct', 20.0, '24@', 0.5, '-', '')
     -> ('out', 'thd_max_pct', 20000.0, '24@', 0.5, '-', '')
```

### SP1old  rc=0  0.08s  sha256=c6aecdbe64da303e  chain=4444e84bf3f2
`python3 -I specs1o.py`  (cwd `/home/claude/scratchR`)
```
     -> ('thd', 'thd_max_pct', 1000.0, '-', 0.001, '-', '')
Maximum output: +10 dBm at 1% THD into 600 ohms
     -> ('out', 'thd_max_pct', 1000.0, '-', 1.0, '-', '')
Maximum input level: 2.5 V
Maximum input level: +12 dBu @ 3% THD
     -> ('in', 'thd_max_pct', 1000.0, '12', 3.0, '-', '')
Maximum input level: 21 dBu minimum
     -> ('in', 'thd_max_pct', 1000.0, '21', 1, '-', 'GUESS')
Max output level @ 1 kHz: 26.5 dBu
     -> ('out', 'thd_max_pct', 1000.0, '-', 1, '-', 'GUESS')
Maximum input level: 0 dBFS = +18 dBu
     -> ('in', 'thd_max_pct', 1000.0, '18', 1, '-', 'GUESS')
Maximum output level: +24 dBu (THD < 0.5%) 20 Hz - 20 kHz
     -> ('out', 'thd_max_pct', 20.0, '-', 0.5, '-', '')
     -> ('out', 'thd_max_pct', 20000.0, '-', 0.5, '-', '')
```

### AN_P_new  rc=0  0.51s  sha256=04f8d4ef3540e5d1  chain=d24fb1d5859c
`bash anc.sh new P tP.tsv`  (cwd `/home/claude/scratchR`)
```
# gmk 0.16.31 anchor | netlist P.net sha256 9a442610 | targets tP.tsv sha256 e18ed09d
# dsp stamp: none (FAIL no DECISIONS*.md in .)
# cmd: gmk.py anchor netlist/P.net --targets tP.tsv --root . --models audio_std.lib --map sync_map.tsv --in IN --out OUT
FAIL A: src_id='ds' not in sources/manifest.tsv (Project or kit)
FAIL B: src_id='ds' not in sources/manifest.tsv (Project or kit)
FAIL C: src_id='ds' not in sources/manifest.tsv (Project or kit)
=> FAIL
rc=1
```

### AN_D_new  rc=0  0.12s  sha256=2ac2fc0e7cd40321  chain=dba2dffdffce
`bash anc.sh new D tD.tsv`  (cwd `/home/claude/scratchR`)
```
# gmk 0.16.31 anchor | netlist D.net sha256 08ff7c33 | targets tD.tsv sha256 1981a62d
# dsp stamp: none (FAIL no DECISIONS*.md in .)
# cmd: gmk.py anchor netlist/D.net --targets tD.tsv --root . --models audio_std.lib --map sync_map.tsv --in IN --out OUT
FAIL T1: src_id='ds' not in sources/manifest.tsv (Project or kit)
FAIL T2: src_id='ds' not in sources/manifest.tsv (Project or kit)
FAIL T3: src_id='ds' not in sources/manifest.tsv (Project or kit)
FAIL O1: src_id='ds' not in sources/manifest.tsv (Project or kit)
FAIL O2: src_id='ds' not in sources/manifest.tsv (Project or kit)
=> FAIL
rc=1
```

### AN_P_old  rc=0  0.46s  sha256=04f8d4ef3540e5d1  chain=eb22e43d9c40
`bash anc.sh old P tP.tsv`  (cwd `/home/claude/scratchR`)
```
# gmk 0.16.31 anchor | netlist P.net sha256 9a442610 | targets tP.tsv sha256 e18ed09d
# dsp stamp: none (FAIL no DECISIONS*.md in .)
# cmd: gmk.py anchor netlist/P.net --targets tP.tsv --root . --models audio_std.lib --map sync_map.tsv --in IN --out OUT
FAIL A: src_id='ds' not in sources/manifest.tsv (Project or kit)
FAIL B: src_id='ds' not in sources/manifest.tsv (Project or kit)
FAIL C: src_id='ds' not in sources/manifest.tsv (Project or kit)
=> FAIL
rc=1
```

### AN_D_old  rc=0  0.11s  sha256=2ac2fc0e7cd40321  chain=840d667d45eb
`bash anc.sh old D tD.tsv`  (cwd `/home/claude/scratchR`)
```
# gmk 0.16.31 anchor | netlist D.net sha256 08ff7c33 | targets tD.tsv sha256 1981a62d
# dsp stamp: none (FAIL no DECISIONS*.md in .)
# cmd: gmk.py anchor netlist/D.net --targets tD.tsv --root . --models audio_std.lib --map sync_map.tsv --in IN --out OUT
FAIL T1: src_id='ds' not in sources/manifest.tsv (Project or kit)
FAIL T2: src_id='ds' not in sources/manifest.tsv (Project or kit)
FAIL T3: src_id='ds' not in sources/manifest.tsv (Project or kit)
FAIL O1: src_id='ds' not in sources/manifest.tsv (Project or kit)
FAIL O2: src_id='ds' not in sources/manifest.tsv (Project or kit)
=> FAIL
rc=1
```

### AN2_P_new  rc=0  0.67s  sha256=9cb52b8f1cea6521  chain=ec71285d4e59
`bash anc.sh new P tP.tsv`  (cwd `/home/claude/scratchR`)
```
# gmk 0.16.31 anchor | netlist P.net sha256 9a442610 | targets tP.tsv sha256 e18ed09d
# dsp stamp: none (FAIL no DECISIONS*.md in .)
# cmd: gmk.py anchor netlist/P.net --targets tP.tsv --root . --models audio_std.lib --map sync_map.tsv --in IN --out OUT
=== FIT: 0 row(s) ===
=== HOLDOUT (never used for fit): 3 row(s) ===
FAIL A    out_dbu     @-20dBu  meas=-4.748 target=0 (-4.748 dB, tol ±1 dB) [service_manual:ds] x
PASS B    out_dbu     @-20dBu  meas=7.105e-15 target=0 (+0.000 dB, tol ±1 dB) [service_manual:ds] x
FAIL C    fr_db                meas=-4.747 target=0 (-4.747 dB, tol ±1 dB) [service_manual:ds] x
Assumptions: load: unloaded (no --load or cond load= specified)
=> FAIL (2) (fit=0, holdout=3, fails=2)
rc=1
```

### AN2_D_new  rc=0  18.16s  sha256=80ec21eb26987cd6  chain=1c5f4317e5ab
`bash anc.sh new D tD.tsv`  (cwd `/home/claude/scratchR`)
```
# gmk 0.16.31 anchor | netlist D.net sha256 08ff7c33 | targets tD.tsv sha256 1981a62d
# dsp stamp: none (FAIL no DECISIONS*.md in .)
# cmd: gmk.py anchor netlist/D.net --targets tD.tsv --root . --models audio_std.lib --map sync_map.tsv --in IN --out OUT
=== FIT: 0 row(s) ===
=== HOLDOUT (never used for fit): 5 row(s) ===
FAIL T1   thd_max_pct @-10dBu  meas=0.4724 target=0.1 (+0.3724%, tol <= 0.1%) [service_manual:ds] x
FAIL T2   thd_pct     @-10dBu  meas=0.4724 target=1 (-6.51 dB, tol ±1.5 dB) [service_manual:ds] x
PASS T3   thd_max_pct @10dBu   meas=15.43 target=99 (-83.57%, tol <= 99%) [service_manual:ds] x
FAIL O1   out_dbu     @-60dBu  meas=-4.095 target=0 (-4.095 dB, tol ±0.01 dB) [service_manual:ds] x
FAIL O2   out_dbu     @0dBu    meas=-1.417 target=0 (-1.417 dB, tol ±0.01 dB) [service_manual:ds] x
Assumptions: load: unloaded (no --load or cond load= specified)
=> FAIL (4) (fit=0, holdout=5, fails=4)
rc=1
```

### AN2_P_old  rc=0  1.07s  sha256=d4c8d30a47eb604a  chain=66281ee46b9d
`bash anc.sh old P tP.tsv`  (cwd `/home/claude/scratchR`)
```
# gmk 0.16.31 anchor | netlist P.net sha256 9a442610 | targets tP.tsv sha256 e18ed09d
# dsp stamp: none (FAIL no DECISIONS*.md in .)
# cmd: gmk.py anchor netlist/P.net --targets tP.tsv --root . --models audio_std.lib --map sync_map.tsv --in IN --out OUT
=== FIT: 0 row(s) ===
=== HOLDOUT (never used for fit): 3 row(s) ===
FAIL A    out_dbu     @-20dBu  meas=-25.15 target=0 (-25.154 dB, tol ±1 dB) [service_manual:ds] x
FAIL B    out_dbu     @-20dBu  meas=-20 target=0 (-20.000 dB, tol ±1 dB) [service_manual:ds] x
FAIL C    fr_db                meas=-4.747 target=0 (-4.747 dB, tol ±1 dB) [service_manual:ds] x
Assumptions: load: unloaded (no --load or cond load= specified)
=> FAIL (3) (fit=0, holdout=3, fails=3)
rc=1
```

### AN2_D_old  rc=0  14.23s  sha256=890d998e8108702d  chain=b9aae51c70ed
`bash anc.sh old D tD.tsv`  (cwd `/home/claude/scratchR`)
```
# gmk 0.16.31 anchor | netlist D.net sha256 08ff7c33 | targets tD.tsv sha256 1981a62d
# dsp stamp: none (FAIL no DECISIONS*.md in .)
# cmd: gmk.py anchor netlist/D.net --targets tD.tsv --root . --models audio_std.lib --map sync_map.tsv --in IN --out OUT
=== FIT: 0 row(s) ===
=== HOLDOUT (never used for fit): 5 row(s) ===
FAIL T1   thd_max_pct @-10dBu  meas=0.4722 target=0.1 (+0.3722%, tol <= 0.1%) [service_manual:ds] x
FAIL T2   thd_pct     @-10dBu  meas=0.4722 target=1 (-6.52 dB, tol ±1.5 dB) [service_manual:ds] x
PASS T3   thd_max_pct @10dBu   meas=34.69 target=99 (-64.31%, tol <= 99%) [service_manual:ds] x
FAIL O1   out_dbu     @-60dBu  meas=-64.12 target=0 (-64.117 dB, tol ±0.01 dB) [service_manual:ds] x
FAIL O2   out_dbu     @0dBu    meas=-5.129 target=0 (-5.129 dB, tol ±0.01 dB) [service_manual:ds] x
Assumptions: load: unloaded (no --load or cond load= specified)
=> FAIL (4) (fit=0, holdout=5, fails=4)
rc=1
```

### NG1  rc=0  3.47s  sha256=b6aee7a2e2eb6b16  chain=6468f1a4b22b
`python3 ngthd.py`  (cwd `/home/claude/scratchR`)
```
target -10 dBu: Vin pk 0.3507 fund -10.000 dBu rms -10.000 dBu THD 0.4732%
target 10 dBu: Vin pk 299.9908 fund 3.394 dBu rms 3.841 dBu THD 30.2804%
```

### NG2  rc=0  3.57s  sha256=e3b6dbbd37c69c4c  chain=63468988999f
`python3 ngthd.py`  (cwd `/home/claude/scratchR`)
```
target -10 dBu: Vin pk 0.3507 fund -10.000 dBu rms -9.999 dBu THD 0.4733%
target 10 dBu: Vin pk 1777.1233 fund 10.000 dBu rms 10.131 dBu THD 15.9155%
```

### SP2  rc=0  0.07s  sha256=2a89d63aa3830f38  chain=faf150cce5fb
`python3 -I specs2.py`  (cwd `/home/claude/scratchR`)
```
   => ('thd', 0.1, 'THD: 0.1% 10 dB below maximum output of +24 dBu', 'thd_max_pct', 1000.0, '24@', 0.1, '-')
-----
THD: 0.1% at 3 dB below +24 dBu output
   => ('thd', 0.1, 'THD: 0.1% at 3 dB below +24 dBu output', 'thd_max_pct', 1000.0, '24@', 0.1, '-')
-----
Output: Maximum output is +26dBu, noise -90 dBu out 0.1% THD
   => ('out', 26.0, 'Output: Maximum output is +26dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)', 'thd_max_pct', 1000.0, '26@', 1, '-')
   => ('out', -90.0, 'Output: noise -90 dBu out 0 (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)', 'thd_max_pct', 1000.0, '-90@', 1, '-')
-----
Maximum output level: -10 dBu to +4 dBu switchable
   => ('out', -10.0, 'Maximum output level: -10 dBu to +4 dBu switchable (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)', 'thd_max_pct', 1000.0, '-10@', 1, '-')
-----
Maximum output level: +24 dBu, 1 dB below clip +25 dBu
   => ('out', 24.0, 'Maximum output level: +24 dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)', 'thd_max_pct', 1000.0, '24@', 1, '-')
   => ('out', 25.0, 'Maximum output level: 1 dB below clip +25 dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)', 'thd_max_pct', 1000.0, '25@', 1, '-')
```

### E2E_new  rc=0  2.57s  sha256=22498c32ff2be9fe  chain=5e82b42e02ee
`python3 -I e2e_specs.py new`  (cwd `/home/claude/scratchR`)
```
# CHOOSE M2	out_dbu	holdout	f=1000	-40	0	res=1	b	service_manual	Gain: 40 dB
# CONFLICT: "b" prints `Gain: 40 dB`, "c" prints `Gain: 50 dB`: choose one
# CHOOSE M3	out_dbu	holdout	f=1000	-50	0	res=1	c	service_manual	Gain: 50 dB
===== confmax {'a': 'Maximum output level: +24 dBu', 'b': 'Maximum output level: +18 dBu'} rc 0
# 2 number(s) printed by the maker without a row
# CONFLICT: "a" prints `Maximum output level: +24 dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)`, "b" prints `Maximum output level: +18 dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)`: choose one
# CHOOSE M1	thd_max_pct	holdout	f=1000;at=out	24	1	-	a	service_manual	Maximum output level: +24 dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)
# CONFLICT: "a" prints `Maximum output level: +24 dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)`, "b" prints `Maximum output level: +18 dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)`: choose one
# CHOOSE M2	thd_max_pct	holdout	f=1000;at=out	18	1	-	b	service_manual	Maximum output level: +18 dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)
===== confthd {'a': 'THD: 0.01% at 1 kHz, +4 dBu out', 'b': 'THD: 0.5% at 1 kHz, +4 dBu out'} rc 0
# 2 number(s) printed by the maker without a row
# CONFLICT: "a" prints `THD: 0.01% at 1 kHz, +4 dBu out`, "b" prints `THD: 0.5% at 1 kHz, +4 dBu out`: choose one
# CHOOSE M1	thd_max_pct	holdout	f=1000;at=out	4	0.01	-	a	service_manual	THD: 0.01% at 1 kHz, +4 dBu out
# CONFLICT: "a" prints `THD: 0.01% at 1 kHz, +4 dBu out`, "b" prints `THD: 0.5% at 1 kHz, +4 dBu out`: choose one
# CHOOSE M2	thd_max_pct	holdout	f=1000;at=out	4	0.5	-	b	service_manual	THD: 0.5% at 1 kHz, +4 dBu out
```

### E2E_old  rc=0  2.38s  sha256=8ac957409b776f00  chain=ac48884b2f13
`python3 -I e2e_specs.py old`  (cwd `/home/claude/scratchR`)
```
M1	out_dbu	holdout	f=1000	-45	0	res=1	a	service_manual	Gain: 45 dB
M2	out_dbu	holdout	f=1000	-40	0	res=1	b	service_manual	Gain: 40 dB
===== conf3b {'a': 'Gain: 45 dB', 'b': 'Gain: 40 dB', 'c': 'Gain: 50 dB'} rc 0
# 3 number(s) printed by the maker without a row; add `;set=<switch and pot positions>` to cond
M1	out_dbu	holdout	f=1000	-45	0	res=1	a	service_manual	Gain: 45 dB
M2	out_dbu	holdout	f=1000	-40	0	res=1	b	service_manual	Gain: 40 dB
M3	out_dbu	holdout	f=1000	-50	0	res=1	c	service_manual	Gain: 50 dB
===== confmax {'a': 'Maximum output level: +24 dBu', 'b': 'Maximum output level: +18 dBu'} rc 0
# 2 number(s) printed by the maker without a row; add `;set=<switch and pot positions>` to cond
M1	thd_max_pct	holdout	f=1000	-	1	-	a	service_manual	Maximum output level: +24 dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)
M2	thd_max_pct	holdout	f=1000	-	1	-	b	service_manual	Maximum output level: +18 dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)
===== confthd {'a': 'THD: 0.01% at 1 kHz, +4 dBu out', 'b': 'THD: 0.5% at 1 kHz, +4 dBu out'} rc 0
# 2 number(s) printed by the maker without a row; add `;set=<switch and pot positions>` to cond
M1	thd_max_pct	holdout	f=1000	-	0.01	-	a	service_manual	THD: 0.01% at 1 kHz, +4 dBu out
M2	thd_max_pct	holdout	f=1000	-	0.5	-	b	service_manual	THD: 0.5% at 1 kHz, +4 dBu out
```

### SUP1  rc=0  0.13s  sha256=3d676f22d889450e  chain=cd01f8832415
`python3 -I sup.py`  (cwd `/home/claude/scratchR`)
```
crlf                               BLOCK FAIL evidence/superseded/hph.txt was made on the plugin that ships (block-size difference 1.04e0 (limit 0.0001; the [PASS] of hph does not judge it)): superseded/ is for 
vst3 line missing                  silent
vst3 line indented                 silent
sha uppercase                      silent
bundle renamed on disk             silent
disk name case                     silent
pv crash no FAILED                 silent
pv strictness 5                    silent
pv lower failed                    silent
--- honest, must not block
pv SUCCESS, 0 FAILED               BLOCK FAIL evidence/superseded/pluginval.txt was made on the plugin that ships (12 tests, 0 FAILED): superseded/ is for older builds; fix it and build again
hph cut file, rerun PASS           BLOCK FAIL evidence/superseded/hph_cut.txt was made on the plugin that ships (holds 1 whole hph report(s), expected 1): superseded/ is for older builds; fix it and build again
hph on mac: heap not counted       BLOCK FAIL evidence/superseded/hph_mac.txt was made on the plugin that ships (heap calls inside process() were not counted (Linux and gcc needed)): superseded/ is for older bui
wrapper of older kit harness       BLOCK FAIL evidence/superseded/wrapper_old.txt was made on the plugin that ships (was not made with the callback_rt.cpp of this kit): superseded/ is for older builds; fix it an
hph passing of rebuilt same        silent
```

### SUPE_old  rc=0  12.71s  sha256=00043624447b75b5  chain=512a2cf632ac
`python3 -I sup_e2e.py old`  (cwd `/home/claude/scratchR`)
```
old good only                    rc=0 => PASS
old good + heap-uncounted aside  rc=0 => PASS
old good + cut aside             rc=0 => PASS
old good + wrapper of older kit  rc=0 => PASS
old good + bad aside hph.txt     rc=0 => PASS
old good + bad aside MP566_val   rc=0 => PASS
old bad in evidence MP566_val    rc=1 release     FAIL evidence/MP566_val.txt block-size difference 1.04e0 (limit 0.0001; the [PASS] of hph does not judge it) || => FAIL (1)
```

### SUPE_new  rc=0  12.74s  sha256=f29bcdcfffce0b7e  chain=fdea43d46734
`python3 -I sup_e2e.py new`  (cwd `/home/claude/scratchR`)
```
new good only                    rc=0 => PASS
new good + heap-uncounted aside  rc=1 superseded  FAIL evidence/superseded/hph_mac.txt was made on the plugin that ships (heap calls inside process() were not counted (Linux and gcc needed)): superseded/ is for older builds; fix it and build again || => FAIL (1)
new good + cut aside             rc=1 superseded  FAIL evidence/superseded/hph_cut.txt was made on the plugin that ships (holds 1 whole hph report(s), expected 1): superseded/ is for older builds; fix it and build again || => FAIL (1)
new good + wrapper of older kit  rc=1 superseded  FAIL evidence/superseded/wrapper_old.txt was made on the plugin that ships (was not made with the callback_rt.cpp of this kit): superseded/ is for older builds; fix it and build again || => FAIL (1)
new good + bad aside hph.txt     rc=1 superseded  FAIL evidence/superseded/hph.txt was made on the plugin that ships (block-size difference 1.04e0 (limit 0.0001; the [PASS] of hph does not judge it)): superseded/ is for older builds; fix it and build again || => FAIL (1)
new good + bad aside MP566_val   rc=0 => PASS
new bad in evidence MP566_val    rc=1 release     FAIL evidence/MP566_val.txt block-size difference 1.04e0 (limit 0.0001; the [PASS] of hph does not judge it) || => FAIL (1)
```

### SRC1  rc=0  4.93s  sha256=84b3477730180384  chain=6729fd6ee03b
`python3 -I src1.py new`  (cwd `/home/claude/scratchR`)
```
## summary field as text rc 1 no row [] | FAIL https://maker.example/MP573 was not opened: no text of the page in the result. Not logged.
## LLM answer content rc 0 no row [] | logged S010 [web] https://maker.example/MP573#browser OPENED FOUND tool=browser evidence=sources/ev/S010.txt sha=082188e78107
## extract w/o url + url named rc 0 no row [] | logged S011 [web] https://maker.example/MP573#browser OPENED FOUND tool=browser evidence=sources/ev/S011.txt sha=d5b725f9a303
## search result w/ text field rc 0 no row [] | logged S012 [web] https://maker.example/MP573#browser OPENED FOUND tool=browser evidence=sources/ev/S012.txt sha=c46e769b1a2f
## text file with other url named rc 0 LOGGED [('https://maker.example/invented#browser', 'OPENED', 'FOUND')] | logged S013 [web] https://maker.example/invented#browser OPENED FOUND tool=browser evidence=sources/ev/S013.txt sha=a5d9161d3985
## folder invents URL rc 0 ['https://maker.example/readme.txt#browser'] logged S014 [web] https://maker.example/readme.txt#browser OPENED FOUND tool=browser evidence=sources/ev/S014.txt sha=74d358b515d2
## two pages, quote of one rc 1 LOGGED [('https://maker.example/A#browser', 'OPENED', 'FOUND')] | logged S015 [web] https://maker.example/A#browser OPENED FOUND tool=browser evidence=sources/ev/S015.txt sha=5787a3bb1ff9 / FAIL keyword(s) ['maker'] on the page but --quote missing/short/not verbatim in the text. Not logged. Text in sources/ev/_pending/bfeb313c
## same page twice rc 0 no row [] | logged S016 [web] https://maker.example/MP573#browser OPENED FOUND tool=browser evidence=sources/ev/S016.txt sha=13018e32fe23 / logged S017 [web] https://maker.example/MP573#browser OPENED FOUND tool=browser evidence=sources/ev/S017.txt sha=13018e32fe23
## query differs rc 1 no row [] | FAIL https://maker.example/i.php?topic=2 was not opened: it holds https://maker.example/i.php?topic=1, not https://maker.example/i.php?topic=2. Not logged.
## path tricks file rc 1 no row [] | FAIL page text only 1 chars (<800): the browser did not give the page (login wall / lazy load). Not logged.
AUDIT 
FAIL class bench: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)
FAIL class patent: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)
FAIL class datasheet: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)
sources audit FAIL: 4 row(s), 6 problem(s)  NEXT: gmk.py sources plan --root p
```

### STRICT  rc=0  140.52s  sha256=afeddd1981e2fab0  chain=967d3a39390b
`python3 -I strict.py`  (cwd `/home/claude/scratchR`)
```
blocked    RELEASE SAME 1 search_log  8 row(s): FAIL row 1 (S_repo): result=FOUND but action=BLOCKED (only OPENED may conclude) | class   | S0 S1 check old->new [(1, 1), (1, 1), (1, 1)]
none all   RELEASE SAME 1 search_log  8 row(s): FAIL class repo: no row in search_log.tsv (open a page, or let `sources fetch` be refuse  | S0 S1 check old->new [(1, 0), (1, 0), (1, 0)]
swap sha   RELEASE SAME 1 search_log  8 row(s): FAIL row 1 (S_repo): evidence sha mismatch  | S0 S1 check old->new [(1, 1), (1, 1), (1, 1)]
class typo RELEASE SAME 1 search_log  8 row(s): FAIL row 6 (S_patent): unknown class 'patents' | class patent: no row in search_log.tsv   | S0 S1 check old->new [(1, 1), (1, 1), (1, 1)]
dup        RELEASE SAME 0 search_log  9 row(s): PASS  | S0 S1 check old->new [(0, 0), (0, 0), (0, 0)]
class word RELEASE SAME 1 search_log  8 row(s): FAIL row 6 (S_patent): unknown class 'class web: no row' | class patent: no row in searc  | S0 S1 check old->new [(1, 1), (1, 1), (1, 1)]
drop0      RELEASE SAME 1 search_log  7 row(s): FAIL class repo: no row in search_log.tsv (open a page, or let `sources fetch` be refuse  | S0 S1 check old->new [(1, 0), (1, 0), (1, 0)]
drop1      RELEASE SAME 0 search_log  7 row(s): PASS  | S0 S1 check old->new [(0, 0), (0, 0), (0, 0)]
drop2      RELEASE SAME 1 search_log  7 row(s): FAIL class designer-forum: no row in search_log.tsv (open a page, or let `sources fetch`  | S0 S1 check old->new [(1, 0), (1, 0), (1, 0)]
drop3      RELEASE SAME 1 search_log  7 row(s): FAIL class build-thread: no row in search_log.tsv (open a page, or let `sources fetch` b  | S0 S1 check old->new [(1, 0), (1, 0), (1, 0)]
drop4      RELEASE SAME 1 search_log  7 row(s): FAIL class bench: no row in search_log.tsv (open a page, or let `sources fetch` be refus  | S0 S1 check old->new [(1, 0), (1, 0), (1, 0)]
drop5      RELEASE SAME 1 search_log  7 row(s): FAIL class patent: no row in search_log.tsv (open a page, or let `sources fetch` be refu  | S0 S1 check old->new [(1, 0), (1, 0), (1, 0)]
drop6      RELEASE SAME 1 search_log  7 row(s): FAIL class datasheet: no row in search_log.tsv (open a page, or let `sources fetch` be r  | S0 S1 check old->new [(1, 0), (1, 0), (1, 0)]
drop7      RELEASE SAME 1 search_log  7 row(s): FAIL class web: no row in search_log.tsv (open a page, or let `sources fetch` be refused  | S0 S1 check old->new [(1, 0), (1, 0), (1, 0)]
drop8      RELEASE SAME 0 search_log  8 row(s): PASS  | S0 S1 check old->new [(0, 0), (0, 0), (0, 0)]
```

### SRC2  rc=0  1.08s  sha256=0f49a60f0d31eb61  chain=69db4a8d8133
`python3 -I src2.py new`  (cwd `/home/claude/scratchR`)
```
## pdf p3 (0, 'logged S001 [datasheet] https://maker.example/MP573.pdf#browser OPENED FOUND tool=browser evidence=sources/ev/S001.txt sha=1c2904268a64\nadded MP573 (file, sha=26819906) -> p/sources/manifest.tsv')
MP573	file	sources/docs/MP573.pdf	2026-12-26	268199060acff9756f7bea89d8d81aa817f096c8eaec37e2858413fb494782a3	3	https://maker.example/MP573.pdf
[['S001', 'datasheet', 'https://maker.example/MP573.pdf#browser', 'OPENED', '2026-12-26', 'sources/ev/S001.txt', '8a2ab180d9ef7ef7fb6e469d99407ad954c27f2d6e9b664f0c61fa8528f3e9a5', 'FOUND', 'tool=browser\n']]
## same pdf, manifest with a 12-hex sha (1, 'FAIL MP573 is already in sources/ and is another file: rename or remove that one first. Not logged.')
## .. other url (0, 'logged S002 [datasheet] https://maker.example/other/copy-MP573.pdf#browser OPENED FOUND tool=browser evidence=sources/ev/S002.txt sha=686d756bbe93\nadded copy-MP573 (file, sha=26819906) -> p/sources/manifest.tsv')
['MP573\tfile\tsources/docs/MP573.pdf\t2026-12-26\t268199060acf\t3\thttps://maker.example/MP573.pdf', 'copy-MP573\tfile\tsources/docs/copy-MP573.pdf\t2026-12-26\t268199060acff9756f7bea89d8d81aa817f096c8eaec37e2858413fb494782a3\t3\thttps://maker.example/other/copy-MP573.pdf']
## excerpt short sha (1, 'logged S003 [datasheet] https://maker.example/third/new-MP573.pdf#browser OPENED FOUND tool=browser evidence=sources/ev/S003.txt sha=c1b0052e8534\nFAIL the same file is recorded as kind=excerpt under MP573: an excerpt stays one under any id; open the source itself, save it, then add that file; --excerpt was a mistake: `gmk.py sources add MP573 sources/docs/new-MP573.pdf --page 3 --not-excerpt "<reason>" --root p`')
[['https://maker.example/MP573.pdf#browser', 'OPENED'], ['https://maker.example/other/copy-MP573.pdf#browser', 'OPENED'], ['https://maker.example/third/new-MP573.pdf#browser', 'OPENED']]
CHECK (0, 'sources PASS (1 entries, 1 excerpt, not an opened document: MP573)')
## dead thread sent to home page (0, 'logged S004 [web] https://maker.example/threads/zx99.1#browser OPENED NOT_FOUND tool=browser evidence=sources/ev/S004.txt sha=d892f43a5573')
['S004', 'web', 'https://maker.example/threads/zx99.1#browser', 'OPENED', '2026-12-26', 'sources/ev/S004.txt', 'd892f43a557312ecf07d5ddc2149d4a33f79efe771b807acb39dc1f07aa3ed66', 'NOT_FOUND', 'tool=browser\n']
## sent to another site (0, 'logged S005 [web] https://maker.example/threads/zx98.1#browser OPENED NOT_FOUND tool=browser evidence=sources/ev/S005.txt sha=33db35e35a8e')
['S005', 'web', 'https://maker.example/threads/zx98.1#browser', 'OPENED', '2026-12-26', 'sources/ev/S005.txt', '33db35e35a8e3613aeb6be692fab76fe6c9780ab0a654d92016dd297bf36e47c', 'NOT_FOUND', 'tool=browser\n']
## id ../../../../esc (1, 'FAIL ../../../../esc: another version: recorded sha256 000000000000, this one is 268199060acf (kept as sources/ev/_pending/../../../../esc_26819906.bin, ../../../../esc unchanged). Read it; to use it: `gmk.py sources add ../../../../esc_2 sources/ev/_pending/../../../../esc_26819906.bin --page <N> --root p`')
written outside project: ['esc_26819906.bin']
```

### RED  rc=0  0.38s  sha256=805acecb5ee937a4  chain=bcc1f9028bcc
`python3 -I src3.py new`  (cwd `/home/claude/scratchR`)
```
## patent page sent to another site (0, 'logged S001 [patent] https://maker.example/threads/zx98.1#browser OPENED NOT_FOUND tool=browser evidence=sources/ev/S001.txt sha=0e2cef4dad72')
[['S001', 'patent', 'https://maker.example/threads/zx98.1#browser', 'OPENED', '2026-12-26', 'sources/ev/S001.txt', '0e2cef4dad726e764e7a2ac9b837156f67b09c7e2662b005d3d8d2be2f6480e3', 'NOT_FOUND', 'tool=browser\n']]
(1, 'es)\nFAIL class bench: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)\nFAIL class datasheet: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)\nFAIL class web: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)\nsources audit FAIL: 1 row(s), 6 problem(s)  NEXT: gmk.py sources plan --root p')
```

### R2  rc=0  5.98s  sha256=68cf7d8820907421  chain=18ad38518d1a
`python3 r2.py`  (cwd `/home/claude/scratchR`)
```
## base: rc=0 reading RIGHT | lvs rc 0 | PASS read2 | 7 parts (0 by eye), 6 nets -> base.net
## 4-way joint with dot normal rc 0 RIGHT lvs 0 NOTE page 1: 1 crossing(s) without a dot, not joined / PASS read2 | 9 parts (0 by eye), 6 nets -> j.net
## 4-way joint with dot big r=3.2 rc 0 WRONG lvs 1 NOTE page 1: 2 crossing(s) without a dot, not joined / PASS read2 | 9 parts (0 by eye), 7 nets -> j.net
## 4-way joint with dot square rc 0 WRONG lvs 1 NOTE page 1: 2 crossing(s) without a dot, not joined / PASS read2 | 9 parts (0 by eye), 7 nets -> j.net
## 4-way joint with dot polygon16 rc 0 WRONG lvs 1 NOTE page 1: 2 crossing(s) without a dot, not joined / PASS read2 | 9 parts (0 by eye), 7 nets -> j.net
## 4-way joint with dot hollow rc 0 WRONG lvs 1 NOTE page 1: 2 crossing(s) without a dot, not joined / PASS read2 | 9 parts (0 by eye), 7 nets -> j.net
## dashed extra link: rc=0 reading RIGHT | lvs rc 0 | PASS read2 | 7 parts (0 by eye), 6 nets -> dashed extra link.net
## white wire shorts R1: rc=1 reading WRONG | lvs rc 1 | EYE R1: both pins on one net / FAIL read2 | 7 parts (0 by eye), 5 nets -> white wire shorts R1.net | 1 EYE point(s), draft rows in white wire shorts R1.net.eye
## wire end 0.6pt short of wire: rc=0 reading RIGHT | lvs rc 0 | PASS read2 | 7 parts (0 by eye), 6 nets -> wire end 0.6pt short of wire.net
## name OUT vs OUTX: rc=0 reading WRONG | lvs rc 1 | PASS read2 | 7 parts (0 by eye), 7 nets -> name OUT vs OUTX.net
## value text 100k drawn beside R1: rc=0 reading RIGHT | lvs rc 0 | PASS read2 | 7 parts (0 by eye), 6 nets -> value text 100k drawn beside R1.net
## INCOMPLETE rc 1 lvs 0 .net / # netlist first.net sha256 c0d47471 / # netlist inc.net sha256 cc2c7397 / Result: Circuits match uniquely. / => PASS lvs /  # second reading by s1_check.py read2, inc.pdf sha256 8c15fb8c: INCOMPLETE, 1 EYE point(s)
## INCOMPLETE2 rc 1 lvs 0  read2, inc2.pdf sha256 8644bdff: INCOMPLETE, 1 EYE point(s)
## read2 output copied as first netlist: lvs rc 0
## header kept, one newline added: lvs rc 0 ../home/claude/scratchR/new/gearmodkit/kit/tools/extra/s1_check.py lvs first.net a.net / # netlist first.net sha256 2b8f1fc0 / # netlist a.net sha256 c7fb9271 / Result: Circuits match uniquely. / => PASS lvs / 
```

### R2GATE  rc=0  1.48s  sha256=ae3d127b060804f2  chain=6616797d1737
`python3 r2gate.py`  (cwd `/home/claude/scratchR`)
```
read2 (square dot at 1:400,75 on a page with round dots) rc 0 NOTE page 1: 2 crossing(s) without a dot, not joined
PASS read2 | 9 parts (0 by eye), 7 nets -> j.net
lvs rc 0 lock rc 1 => gate netgen: ('FAIL', 'STALE evidence/netgen.txt: netlist/A.net 5c9594cf is not a locked netlist; run its `# cmd` again')
read2 INCOMPLETE rc 1 EYE page 1: 1 crossing(s) without a dot, and no dot on the page: joined? 1:350.0,130.0
FAIL read2 | 7 parts (0 by eye), 6 nets -> inc.net | 1 EYE point(s), draft rows in inc.net.eye
lvs rc 0 lock rc 1 => gate netgen: ('FAIL', 'STALE evidence/netgen.txt: netlist/A.net c0d47471 is not a locked netlist; run its `# cmd` again')
```

### MUT  rc=0  1246.17s  sha256=fbc77913208c58f2  chain=9aa2aa382abb
`python3 -I mut.py`  (cwd `/home/claude/scratchR`)
```
KILLED  test_bom_parse 1 30s if mech(v) and set(refs) <= electric: ['FAIL mechanical: a part that is a socket stays a part: {} line 2: a mechanical part of CN2']
KILLED  test_friction_gates 1 15s max(0.1, 0.05 * abs(float(exp_s))) if rule ['FAIL  no tolerance given: 5 %, at least 0.1 V, and the rule is printed']
KILLED  test_friction_gates 1 11s     if log_bad: issues.append( ['FAIL  NEG evidence with a wrong sha: S0 FAILs at once']
KILLED  test_friction_gates 1 11s HEAT_W = 0.1 ['FAIL  spice op: the hot parts by name with their watts, rc 0']
BASERED test_s0_s1_hardening 1 1s         if b and '.' in a: return None         return float(f"{a}{'.' + b i ['FAILED (errors=1)']
BASERED test_s0_s1_hardening 1 1s if hashlib.sha256(data).hexdigest() != want: ['FAILED (errors=1)']
KILLED  test_freeze_two_decisions 1 0s cur = dsp_stamp_line(root, given) ['FAIL: test_freeze_with_two_decisions_passes_given_to_dsp_stamp_line (__main__.TestFreezeTw']
KILLED  test_freeze_two_decisions 1 0s parse_dsp_stamp(dsp_stamp_line(root, given)) ['FAIL: test_freeze_with_two_decisions_passes_given_to_dsp_stamp_line (__main__.TestFreezeTw']
KILLED  test_anchor 1 54s if m == 'out_dbu' and 'ref_f' in c: meas -= ['FAIL: out_dbu with ref_f = response against 1 kHz through a transistor, as ngspice (({20.0']
KILLED  test_anchor 1 54s if abs(row[1] - lv) > 0.3: short ['FAIL: NEG at=out: a level the circuit cannot reach is a FAIL, whatever the ceiling (# gmk ']
KILLED  test_anchor 1 111s '128' if m == 'out_dbu' ['FAIL: out_dbu with ref_f = response against 1 kHz through a transistor, as ngspice (({20.0']
KILLED  test_anchor_specs 1 37s if bad or not dc and (not cond or x <= 0): ['FAIL  NEG a faulty unit']
SURVIVED test_anchor_specs 0 37s elif age > 6: cond = None []
NOTFOUND gmk/specs.py return round(x + 2.218, 1)
KILLED  test_anchor_specs 1 37s if other and covered(*other): return True ['FAIL  one of them chosen settles both']
```

### R2GATE3  rc=0  0.61s  sha256=65b5235841fd9b5c  chain=f3a158727823
`python3 r2gate.py`  (cwd `/home/claude/scratchR`)
```
read2 (square dot at 1:400,75 on a page with round dots) rc 0 NOTE page 1: 2 crossing(s) without a dot, not joined
PASS read2 | 9 parts (0 by eye), 7 nets -> j.net
lvs rc 0 => gate netgen: ('PASS', 'evidence/netgen.txt: netlist/A.net = sources/read2.net')
read2 INCOMPLETE rc 1 EYE page 1: 1 crossing(s) without a dot, and no dot on the page: joined? 1:350.0,130.0
FAIL read2 | 7 parts (0 by eye), 6 nets -> inc.net | 1 EYE point(s), draft rows in inc.net.eye
lvs rc 0 => gate netgen: ('PASS', 'evidence/netgen.txt: netlist/A.net = sources/read2.net')
```

### MUT2  rc=0  259.28s  sha256=8720002b26131227  chain=37811981ecd9
`python3 -I mut2.py`  (cwd `/home/claude/scratchR`)
```
BASE   test_s0_s1_hardening 0 1s None []
SURVIVED test_hph_validator 0 50s if bad and set(named) & ship and not _has_valid_accept(f, ledger): []
KILLED  test_hph_validator 1 49s if bad and set(named) & ship and ['FAIL  superseded/ is not read :: _diff_ref.txt (=> PASS)', 'FAIL  superseded/hph.txt of an older build: not read :: _diff_ref.txt (=> PASS)', 'FAIL  superseded/pluginval.txt of an older build: not read :: PASS Mutation score: 20/20']
KILLED  test_hph_validator 1 49s if not os.path.isdir(d): continue ['FAIL  superseded/hph.txt FAILs on the plugin that ships: rc 1, named :: PASS Mutation scor', 'FAIL  superseded/pluginval.txt FAILs on the plugin that ships: rc 1, named :: utation scor', 'FAIL  superseded/wrapper.txt FAILs on the plugin that ships: rc 1, named ::  Mutation scor']
KILLED  test_hph_validator 1 49s if n and net_sha and n == net_sha[:8] for w ['FAIL  ... of an older netlist: silent ::  source/ModelData.h@MAIN: PASS 4 constants checke']
SURVIVED test_s0_s1_hardening 0 1s         if b and '.' in a: return None         return float(f"{a}{'.' + b i []
SURVIVED test_s0_s1_hardening 0 1s if hashlib.sha256(data).hexdigest() != want: []
KILLED  test_anchor_specs 1 58s round(x + 2.218, 1) ['FAIL  dBV is 2.2 dB above dBu; plain dB with its reference']
```

### A2_H1  rc=0  0.3s  sha256=db5ed73e9c0c3d16  chain=25362c9752cf
`bash anc.sh new2 P tP.tsv`  (cwd `/home/claude/scratchR`)
```
# gmk 0.16.31 anchor | netlist P.net sha256 9a442610 | targets tP.tsv sha256 e18ed09d
# dsp stamp: none (FAIL no DECISIONS*.md in .)
# cmd: gmk.py anchor netlist/P.net --targets tP.tsv --root . --models audio_std.lib --map sync_map.tsv --in IN --out OUT
FAIL B: at=out sets the level that out_dbu measures, the row would always pass: give in_dbu at the input
=> FAIL
rc=1
```

### A2_D  rc=0  11.32s  sha256=80ec21eb26987cd6  chain=9a187eba96c5
`bash anc.sh new2 D tD.tsv`  (cwd `/home/claude/scratchR`)
```
# gmk 0.16.31 anchor | netlist D.net sha256 08ff7c33 | targets tD.tsv sha256 1981a62d
# dsp stamp: none (FAIL no DECISIONS*.md in .)
# cmd: gmk.py anchor netlist/D.net --targets tD.tsv --root . --models audio_std.lib --map sync_map.tsv --in IN --out OUT
=== FIT: 0 row(s) ===
=== HOLDOUT (never used for fit): 5 row(s) ===
FAIL T1   thd_max_pct @-10dBu  meas=0.4724 target=0.1 (+0.3724%, tol <= 0.1%) [service_manual:ds] x
FAIL T2   thd_pct     @-10dBu  meas=0.4724 target=1 (-6.51 dB, tol ±1.5 dB) [service_manual:ds] x
PASS T3   thd_max_pct @10dBu   meas=15.43 target=99 (-83.57%, tol <= 99%) [service_manual:ds] x
FAIL O1   out_dbu     @-60dBu  meas=-4.095 target=0 (-4.095 dB, tol ±0.01 dB) [service_manual:ds] x
FAIL O2   out_dbu     @0dBu    meas=-1.417 target=0 (-1.417 dB, tol ±0.01 dB) [service_manual:ds] x
Assumptions: load: unloaded (no --load or cond load= specified)
=> FAIL (4) (fit=0, holdout=5, fails=4)
rc=1
```

### A2_H2E  rc=0  11.83s  sha256=6539387081a8c001  chain=e6f2ab1cfd59
`python3 -I sup_e2e.py new2`  (cwd `/home/claude/scratchR`)
```
new2 good only                    rc=0 => PASS
new2 good + heap-uncounted aside  rc=0 => PASS
new2 good + cut aside             rc=0 => PASS
new2 good + wrapper of older kit  rc=0 => PASS
new2 good + bad aside hph.txt     rc=1 superseded  FAIL evidence/superseded/hph.txt was made on the plugin that ships (block-size difference 1.04e0 (limit 0.0001; the [PASS] of hph does not judge it)): superseded/ is for older builds; fix it and build again || => FAIL (1)
new2 good + bad aside MP566_val   rc=1 superseded  FAIL evidence/superseded/MP566_val.txt was made on the plugin that ships (block-size difference 1.04e0 (limit 0.0001; the [PASS] of hph does not judge it)): superseded/ is for older builds; fix it and build again || => FAIL (1)
new2 bad in evidence MP566_val    rc=1 release     FAIL evidence/MP566_val.txt block-size difference 1.04e0 (limit 0.0001; the [PASS] of hph does not judge it) || => FAIL (1)
```

### A2_SUP  rc=0  0.07s  sha256=607281cb0fb5bd1a  chain=93f4176ad61a
`python3 -I n2_sup.py`  (cwd `/home/claude/scratchR`)
```
crlf                               BLOCK FAIL evidence/superseded/hph.txt was made on the plugin that ships (block-size difference 1.04e0 (limit 0.0001; the [PASS] of hph does not judge it)): superseded/ is for 
vst3 line missing                  silent
vst3 line indented                 silent
sha uppercase                      silent
bundle renamed on disk             BLOCK FAIL evidence/superseded/hph.txt was made on the plugin that ships (block-size difference 1.04e0 (limit 0.0001; the [PASS] of hph does not judge it)): superseded/ is for 
disk name case                     BLOCK FAIL evidence/superseded/hph.txt was made on the plugin that ships (block-size difference 1.04e0 (limit 0.0001; the [PASS] of hph does not judge it)): superseded/ is for 
pv crash no FAILED                 silent
pv strictness 5                    silent
pv lower failed                    silent
--- honest, must not block
pv SUCCESS, 0 FAILED               silent
hph cut file, rerun PASS           silent
hph on mac: heap not counted       silent
wrapper of older kit harness       silent
hph passing of rebuilt same        silent
```

### A2_H5  rc=0  0.26s  sha256=4691a45483ebe96d  chain=f07c4cd4fdc2
`python3 -I n2_src3.py new2`  (cwd `/home/claude/scratchR`)
```
## patent page sent to another site (1, 'FAIL https://maker.example/threads/zx98.1 was not opened: it was sent on to https://parked.example/: to log that page, put this URL before the file. Not logged.')
[]
(1, 's)\nFAIL class patent: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)\nFAIL class datasheet: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)\nFAIL class web: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)\nsources audit FAIL: 0 row(s), 7 problem(s)  NEXT: gmk.py sources plan --root p')
```

### A2_H4  rc=0  1.79s  sha256=6f6d0d4c6ed98b40  chain=c368078de809
`python3 -I e2e_specs.py new2`  (cwd `/home/claude/scratchR`)
```
# CHOOSE M2	out_dbu	holdout	f=1000	-40	0	res=1	b	service_manual	Gain: 40 dB
# CONFLICT: "b" prints `Gain: 40 dB`, "c" prints `Gain: 50 dB`: choose one
# CHOOSE M3	out_dbu	holdout	f=1000	-50	0	res=1	c	service_manual	Gain: 50 dB
===== confmax {'a': 'Maximum output level: +24 dBu', 'b': 'Maximum output level: +18 dBu'} rc 0
# 2 number(s) printed by the maker without a row
# CONFLICT: "a" prints `Maximum output level: +24 dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)`, "b" prints `Maximum output level: +18 dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)`: choose one
# CHOOSE M1	thd_max_pct	holdout	f=1000;at=out	24	1	-	a	service_manual	Maximum output level: +24 dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)
# CONFLICT: "a" prints `Maximum output level: +24 dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)`, "b" prints `Maximum output level: +18 dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)`: choose one
# CHOOSE M2	thd_max_pct	holdout	f=1000;at=out	18	1	-	b	service_manual	Maximum output level: +18 dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)
===== confthd {'a': 'THD: 0.01% at 1 kHz, +4 dBu out', 'b': 'THD: 0.5% at 1 kHz, +4 dBu out'} rc 0
# 2 number(s) printed by the maker without a row
# CONFLICT: "a" prints `THD: 0.01% at 1 kHz, +4 dBu out`, "b" prints `THD: 0.5% at 1 kHz, +4 dBu out`: choose one
# CHOOSE M1	thd_max_pct	holdout	f=1000;at=out	4	0.01	-	a	service_manual	THD: 0.01% at 1 kHz, +4 dBu out
# CONFLICT: "a" prints `THD: 0.01% at 1 kHz, +4 dBu out`, "b" prints `THD: 0.5% at 1 kHz, +4 dBu out`: choose one
# CHOOSE M2	thd_max_pct	holdout	f=1000;at=out	4	0.5	-	b	service_manual	THD: 0.5% at 1 kHz, +4 dBu out
```

### A2_H6  rc=0  0.61s  sha256=59a2528221509176  chain=9cebba13410b
`python3 n2_r2gate.py`  (cwd `/home/claude/scratchR`)
```
read2 (square dot at 1:400,75 on a page with round dots) rc 1 NOTE page 1: 1 crossing(s) without a dot, not joined
EYE page 1: 1 crossing(s) with a shape that is no round dot: joined? 1:400.0,75.0
FAIL read2 | 9 parts (0 by eye), 7 nets -> j.net | 1 EYE point(s), draft rows in j.net.eye
lvs rc 1 => gate netgen: ('', '')
read2 INCOMPLETE rc 1 EYE page 1: 1 crossing(s) without a dot, and no dot on the page: joined? 1:350.0,130.0
FAIL read2 | 7 parts (0 by eye), 6 nets -> inc.net | 1 EYE point(s), draft rows in inc.net.eye
lvs rc 1 => gate netgen: ('', '')
```

### A2_R2  rc=0  4.13s  sha256=769c22dcc249f40b  chain=4dd5736f88e1
`python3 n2_r2.py`  (cwd `/home/claude/scratchR`)
```
## base: rc=0 reading RIGHT | lvs rc 0 | PASS read2 | 7 parts (0 by eye), 6 nets -> base.net
## 4-way joint with dot normal rc 0 RIGHT lvs 0 NOTE page 1: 1 crossing(s) without a dot, not joined / PASS read2 | 9 parts (0 by eye), 6 nets -> j.net
## 4-way joint with dot big r=3.2 rc 1 WRONG lvs 1 NOTE page 1: 1 crossing(s) without a dot, not joined / EYE page 1: 1 crossing(s) with a shape that is no round dot: joined? 1:400.0,75.0 / FAIL read2 | 9 parts (0 by eye), 7 nets -> j.net | 1 EYE point(s), draft rows in j.net.eye
## 4-way joint with dot square rc 1 WRONG lvs 1 NOTE page 1: 1 crossing(s) without a dot, not joined / EYE page 1: 1 crossing(s) with a shape that is no round dot: joined? 1:400.0,75.0 / FAIL read2 | 9 parts (0 by eye), 7 nets -> j.net | 1 EYE point(s), draft rows in j.net.eye
## 4-way joint with dot polygon16 rc 1 WRONG lvs 1 NOTE page 1: 1 crossing(s) without a dot, not joined / EYE page 1: 1 crossing(s) with a shape that is no round dot: joined? 1:400.0,75.0 / FAIL read2 | 9 parts (0 by eye), 7 nets -> j.net | 1 EYE point(s), draft rows in j.net.eye
## 4-way joint with dot hollow rc 1 WRONG lvs 1 NOTE page 1: 1 crossing(s) without a dot, not joined / EYE page 1: 1 crossing(s) with a shape that is no round dot: joined? 1:400.0,75.0 / FAIL read2 | 9 parts (0 by eye), 7 nets -> j.net | 1 EYE point(s), draft rows in j.net.eye
## dashed extra link: rc=0 reading RIGHT | lvs rc 0 | PASS read2 | 7 parts (0 by eye), 6 nets -> dashed extra link.net
## white wire shorts R1: rc=1 reading WRONG | lvs rc 1 | EYE R1: both pins on one net / FAIL read2 | 7 parts (0 by eye), 5 nets -> white wire shorts R1.net | 1 EYE point(s), draft rows in white wire shorts R1.net.eye
## wire end 0.6pt short of wire: rc=0 reading RIGHT | lvs rc 0 | PASS read2 | 7 parts (0 by eye), 6 nets -> wire end 0.6pt short of wire.net
## name OUT vs OUTX: rc=0 reading WRONG | lvs rc 1 | PASS read2 | 7 parts (0 by eye), 7 nets -> name OUT vs OUTX.net
## value text 100k drawn beside R1: rc=0 reading RIGHT | lvs rc 0 | PASS read2 | 7 parts (0 by eye), 6 nets -> value text 100k drawn beside R1.net
## INCOMPLETE rc 1 lvs 1 FAIL lvs: inc.net is INCOMPLETE: settle its EYE points, `read2 --eye` /  # second reading by s1_check.py read2, inc.pdf sha256 8c15fb8c: INCOMPLETE, 1 EYE point(s)
## INCOMPLETE2 rc 1 lvs 1  read2, inc2.pdf sha256 8644bdff: INCOMPLETE, 1 EYE point(s)
## read2 output copied as first netlist: lvs rc 1
## header kept, one newline added: lvs rc 1 FAIL lvs: both files are the output of read2: read the drawing once without it / 
```

### A2_SRC1  rc=0  2.44s  sha256=1cb96804e32842a1  chain=027a70bae54c
`python3 -I n2_src1.py new2`  (cwd `/home/claude/scratchR`)
```
## summary field as text rc 1 no row [] | FAIL https://maker.example/MP573 was not opened: no text of the page in the result. Not logged.
## LLM answer content rc 0 no row [] | logged S006 [web] https://maker.example/MP573#browser OPENED FOUND tool=browser evidence=sources/ev/S006.txt sha=082188e78107
## extract w/o url + url named rc 0 no row [] | logged S007 [web] https://maker.example/MP573#browser OPENED FOUND tool=browser evidence=sources/ev/S007.txt sha=d5b725f9a303
## search result w/ text field rc 0 no row [] | logged S008 [web] https://maker.example/MP573#browser OPENED FOUND tool=browser evidence=sources/ev/S008.txt sha=c46e769b1a2f
## text file with other url named rc 0 LOGGED [('https://maker.example/invented#browser', 'OPENED', 'FOUND')] | logged S009 [web] https://maker.example/invented#browser OPENED FOUND tool=browser evidence=sources/ev/S009.txt sha=a5d9161d3985
## folder invents URL rc 1 [] FAIL no URL for this file (readme.txt): put the URL before it. Not logged.
## two pages, quote of one rc 1 LOGGED [('https://maker.example/A#browser', 'OPENED', 'FOUND')] | logged S010 [web] https://maker.example/A#browser OPENED FOUND tool=browser evidence=sources/ev/S010.txt sha=5787a3bb1ff9 / FAIL keyword(s) ['maker'] on the page but --quote missing/short/not verbatim in the text. Not logged. Text in sources/ev/_pending/bfeb313c
## same page twice rc 0 no row [] | logged S011 [web] https://maker.example/MP573#browser OPENED FOUND tool=browser evidence=sources/ev/S011.txt sha=13018e32fe23 / logged S012 [web] https://maker.example/MP573#browser OPENED FOUND tool=browser evidence=sources/ev/S012.txt sha=13018e32fe23
## query differs rc 1 no row [] | FAIL https://maker.example/i.php?topic=2 was not opened: it holds https://maker.example/i.php?topic=1, not https://maker.example/i.php?topic=2: to log that one, put its own URL before the file. Not logged.
## path tricks file rc 1 no row [] | FAIL page text only 1 chars (<800): the browser did not give the page (login wall / lazy load). Not logged.
AUDIT 
FAIL class bench: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)
FAIL class patent: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)
FAIL class datasheet: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)
sources audit FAIL: 3 row(s), 6 problem(s)  NEXT: gmk.py sources plan --root p
```

### A2_SRC2  rc=0  0.74s  sha256=9e24ecb431197202  chain=efcfc826ae31
`python3 -I n2_src2.py new2`  (cwd `/home/claude/scratchR`)
```
## pdf p3 (0, 'logged S001 [datasheet] https://maker.example/MP573.pdf#browser OPENED FOUND tool=browser evidence=sources/ev/S001.txt sha=1c2904268a64\nadded MP573 (file, sha=26819906) -> p/sources/manifest.tsv')
MP573	file	sources/docs/MP573.pdf	2026-12-26	268199060acff9756f7bea89d8d81aa817f096c8eaec37e2858413fb494782a3	3	https://maker.example/MP573.pdf
[['S001', 'datasheet', 'https://maker.example/MP573.pdf#browser', 'OPENED', '2026-12-26', 'sources/ev/S001.txt', '8a2ab180d9ef7ef7fb6e469d99407ad954c27f2d6e9b664f0c61fa8528f3e9a5', 'FOUND', 'tool=browser\n']]
## same pdf, manifest with a 12-hex sha (0, 'logged S002 [datasheet] https://maker.example/MP573.pdf#browser OPENED FOUND tool=browser evidence=sources/ev/S002.txt sha=1c2904268a64')
## .. other url (0, 'logged S003 [datasheet] https://maker.example/other/copy-MP573.pdf#browser OPENED FOUND tool=browser evidence=sources/ev/S003.txt sha=686d756bbe93')
['# kind: file | drawing (shows the wiring, `sources add --drawing`; Gate `schematic:`) | url | excerpt', 'MP573\tfile\tsources/docs/MP573.pdf\t2026-12-26\t268199060acf\t3\thttps://maker.example/MP573.pdf']
## excerpt short sha (1, 'FAIL MP573 records this file as an excerpt, not an opened document. Not logged.')
[['https://maker.example/MP573.pdf#browser', 'OPENED'], ['https://maker.example/other/copy-MP573.pdf#browser', 'OPENED']]
CHECK (0, 'sources PASS (1 entries, 1 excerpt, not an opened document: MP573)')
## dead thread sent to home page (1, 'FAIL https://maker.example/threads/zx99.1 was not opened: it was sent on to https://maker.example/: to log that page, put this URL before the file. Not logged.')
['S003', 'datasheet', 'https://maker.example/other/copy-MP573.pdf#browser', 'OPENED', '2026-12-26', 'sources/ev/S003.txt', '4f894e01d3289aed5d7c8bf6bcd471d69eb3e2f3197122e4fee454b60df31953', 'FOUND', 'tool=browser\n']
## sent to another site (1, 'FAIL https://maker.example/threads/zx98.1 was not opened: it was sent on to https://parked.example/: to log that page, put this URL before the file. Not logged.')
['S003', 'datasheet', 'https://maker.example/other/copy-MP573.pdf#browser', 'OPENED', '2026-12-26', 'sources/ev/S003.txt', '4f894e01d3289aed5d7c8bf6bcd471d69eb3e2f3197122e4fee454b60df31953', 'FOUND', 'tool=browser\n']
## id ../../../../esc (1, 'FAIL ../../../../esc: another version: recorded sha256 000000000000, this one is 268199060acf (kept as sources/ev/_pending/_esc_26819906.bin, ../../../../esc unchanged). Read it; to use it: `gmk.py sources add _esc_2 sources/ev/_pending/_esc_26819906.bin --page <N> --root p`')
written outside project: []
```

### A2_SP1  rc=0  0.06s  sha256=9bf820425d145fe8  chain=c9de0124c989
`python3 -I n2_specs1.py`  (cwd `/home/claude/scratchR`)
```
THD+N: 0.001% to 0.1% variable
Maximum output: +10 dBm at 1% THD into 600 ohms
     -> ('out', 'thd_max_pct', 1000.0, '10@', 1.0, '-', '')
Maximum input level: 2.5 V
Maximum input level: +12 dBu @ 3% THD
     -> ('in', 'thd_max_pct', 1000.0, '12', 3.0, '-', '')
Maximum input level: 21 dBu minimum
     -> ('in', 'thd_max_pct', 1000.0, '21', 1, '-', 'GUESS')
Max output level @ 1 kHz: 26.5 dBu
     -> ('out', 'thd_max_pct', 1000.0, '26.5@', 1, '-', 'GUESS')
Maximum input level: 0 dBFS = +18 dBu
     -> ('in', 'thd_max_pct', 1000.0, '18', 1, '-', 'GUESS')
Maximum output level: +24 dBu (THD < 0.5%) 20 Hz - 20 kHz
     -> ('out', 'thd_max_pct', 20.0, '24@', 0.5, '-', '')
     -> ('out', 'thd_max_pct', 20000.0, '24@', 0.5, '-', '')
```

### A2_SP2  rc=0  0.06s  sha256=e13d1ad0663fe1df  chain=4f49e3c5da3c
`python3 -I n2_specs2.py`  (cwd `/home/claude/scratchR`)
```
THD: 0.1% at -10 dBu out, 1% at +20 dBu in
   => ('thd', 0.1, 'THD: 0.1% at -10 dBu out', 'thd_max_pct', 1000.0, '-10@', 0.1, '-')
   => ('thd', 1.0, 'THD: 1% at +20 dBu in', 'thd_max_pct', 1000.0, '20', 1.0, '-')
-----
THD: 0.1% 10 dB below maximum output of +24 dBu
-----
THD: 0.1% at 3 dB below +24 dBu output
-----
Output: Maximum output is +26dBu, noise -90 dBu out 0.1% THD
   => ('out', 26.0, 'Output: Maximum output is +26dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)', 'thd_max_pct', 1000.0, '26@', 1, '-')
-----
Maximum output level: -10 dBu to +4 dBu switchable
-----
Maximum output level: +24 dBu, 1 dB below clip +25 dBu
   => ('out', 24.0, 'Maximum output level: +24 dBu (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)', 'thd_max_pct', 1000.0, '24@', 1, '-')
```

### A2_URL  rc=0  2.38s  sha256=0b8ebdd1a7af83e7  chain=812d550c0acb
`python3 -I url.py new2`  (cwd `/home/claude/scratchR`)
```
ok   final_url same; md.url other       REFUSE FAIL https://maker.example/a was not opened: it was sent on to https://maker.example/z: to log that page, put this URL before the file. Not logged.
ok   dict loadedUrl other               REFUSE FAIL https://maker.example/a was not opened: it was sent on to https://parked.example/: to log that page, put this URL before the file. Not logged.
ok   a -> login -> a?                   LOG logged S014 [web] https://maker.example/a#browser OPENED FOUND tool=browser evidence=sources/ev/S014.txt sha=fb30eba334bd
ok   it section, page in Italian        LOG logged S015 [web] https://maker.example/a#browser OPENED FOUND tool=browser evidence=sources/ev/S015.txt sha=90a2841247bd
ok   status Active                      LOG logged S016 [web] https://maker.example/a#browser OPENED FOUND tool=browser evidence=sources/ev/S016.txt sha=ec20c11801bc
FETCH 302 ->/home: (0, 'logged S017 [patent] http://127.0.0.1:PORT/patent/US123zx OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S017.txt sha=7aec804d5b6b')
('http://127.0.0.1:PORT/patent/US123zx', 'OPENED', 'NOT_FOUND')
False # source: http://127.0.0.1:PORT/patent/US123zx
# class: patent  fetched: 2026-12-26  plan: -
# capture: tool=kit-fetch status=200 via=direct attempts=direct:200:PORTB text_bytes=10799 img_content=0 body_sha=8a3f9b1fd6b3e9463d7850171abbd1e8fc4c88911e74965d428100b848c86d3d
# ---
Welcome to our site, news and shop.
Welcome to our site, news and shop.
Welcome to our site, news and shop.
Welcome to our site, news and sh
```

### A2_STRICT  rc=0  91.86s  sha256=afeddd1981e2fab0  chain=e7e667d2b280
`python3 -I n2_strict.py`  (cwd `/home/claude/scratchR`)
```
blocked    RELEASE SAME 1 search_log  8 row(s): FAIL row 1 (S_repo): result=FOUND but action=BLOCKED (only OPENED may conclude) | class   | S0 S1 check old->new [(1, 1), (1, 1), (1, 1)]
none all   RELEASE SAME 1 search_log  8 row(s): FAIL class repo: no row in search_log.tsv (open a page, or let `sources fetch` be refuse  | S0 S1 check old->new [(1, 0), (1, 0), (1, 0)]
swap sha   RELEASE SAME 1 search_log  8 row(s): FAIL row 1 (S_repo): evidence sha mismatch  | S0 S1 check old->new [(1, 1), (1, 1), (1, 1)]
class typo RELEASE SAME 1 search_log  8 row(s): FAIL row 6 (S_patent): unknown class 'patents' | class patent: no row in search_log.tsv   | S0 S1 check old->new [(1, 1), (1, 1), (1, 1)]
dup        RELEASE SAME 0 search_log  9 row(s): PASS  | S0 S1 check old->new [(0, 0), (0, 0), (0, 0)]
class word RELEASE SAME 1 search_log  8 row(s): FAIL row 6 (S_patent): unknown class 'class web: no row' | class patent: no row in searc  | S0 S1 check old->new [(1, 1), (1, 1), (1, 1)]
drop0      RELEASE SAME 1 search_log  7 row(s): FAIL class repo: no row in search_log.tsv (open a page, or let `sources fetch` be refuse  | S0 S1 check old->new [(1, 0), (1, 0), (1, 0)]
drop1      RELEASE SAME 0 search_log  7 row(s): PASS  | S0 S1 check old->new [(0, 0), (0, 0), (0, 0)]
drop2      RELEASE SAME 1 search_log  7 row(s): FAIL class designer-forum: no row in search_log.tsv (open a page, or let `sources fetch`  | S0 S1 check old->new [(1, 0), (1, 0), (1, 0)]
drop3      RELEASE SAME 1 search_log  7 row(s): FAIL class build-thread: no row in search_log.tsv (open a page, or let `sources fetch` b  | S0 S1 check old->new [(1, 0), (1, 0), (1, 0)]
drop4      RELEASE SAME 1 search_log  7 row(s): FAIL class bench: no row in search_log.tsv (open a page, or let `sources fetch` be refus  | S0 S1 check old->new [(1, 0), (1, 0), (1, 0)]
drop5      RELEASE SAME 1 search_log  7 row(s): FAIL class patent: no row in search_log.tsv (open a page, or let `sources fetch` be refu  | S0 S1 check old->new [(1, 0), (1, 0), (1, 0)]
drop6      RELEASE SAME 1 search_log  7 row(s): FAIL class datasheet: no row in search_log.tsv (open a page, or let `sources fetch` be r  | S0 S1 check old->new [(1, 0), (1, 0), (1, 0)]
drop7      RELEASE SAME 1 search_log  7 row(s): FAIL class web: no row in search_log.tsv (open a page, or let `sources fetch` be refused  | S0 S1 check old->new [(1, 0), (1, 0), (1, 0)]
drop8      RELEASE SAME 0 search_log  8 row(s): PASS  | S0 S1 check old->new [(0, 0), (0, 0), (0, 0)]
```

### A2_SI  rc=0  3.31s  sha256=35b13758a6679f31  chain=9e08b8b06a2d
`python3 -I n2_fuzz_si.py`  (cwd `/home/claude/scratchR`)
```
N 481399 diff 613 non-meg diff 0 []
Counter({('NoneType', 'float'): 613})
[]
[('10Megohm', (None, 10000000.0)), ('0.5Meglin', (None, 500000.0)), ('.2MegB', (None, 200000.0)), ('10mEgLOG', (None, 10000000.0)), ('.5MegB', (None, 500000.0)), ('22meg', (None, 22000000.0)), ('210mEgohm', (None, 210000000.0)), ('4.7mEgohm', (None, 4700000.0)), ('20.5Meg ', (None, 20500000.0)), ('10mEglin', (None, 10000000.0)), ('10mEg1', (None, 10100000.0)), ('1010meg', (None, 1010000000.0))]
```

### A2_SUP2  rc=0  0.08s  sha256=bee79dd136825d98  chain=a541eec105bf
`python3 -I n2_sup2.py`  (cwd `/home/claude/scratchR`)
```
cut, real tool text                BLOCK FAIL evidence/superseded/hph3.txt was made on the plugin that ships (=> FAIL (1)): superseded/ is for older builds; fix it and build again
older than source                  BLOCK FAIL evidence/superseded/hph4.txt was made on the plugin that ships (FAIL MP566.vst3 is older than the DSP source: build it again): superseded/ is for older builds; fix i
wrapper harness mismatch => FAIL   BLOCK FAIL evidence/superseded/w.txt was made on the plugin that ships (=> FAIL): superseded/ is for older builds; fix it and build again
release check log saved            BLOCK FAIL evidence/superseded/check.log was made on the plugin that ships (FAIL evidence/cpu.txt missing CPU measurement): superseded/ is for older builds; fix it and build ag
hph rc 3 NOT RUN                   silent
--- real failures
[FAIL] Ports only                  BLOCK FAIL evidence/superseded/a.txt was made on the plugin that ships (hph [FAIL]: Ports): superseded/ is for older builds; fix it and build again
heap 2                             BLOCK FAIL evidence/superseded/b.txt was made on the plugin that ships (2 heap call(s) on the audio thread inside process()): superseded/ is for older builds; fix it and build 
NaN                                BLOCK FAIL evidence/superseded/c.txt was made on the plugin that ships (NaNs: 3, Infs: 0, Subnormals: 0): superseded/ is for older builds; fix it and build again
crash rc -11, cut                  BLOCK FAIL evidence/superseded/d.txt was made on the plugin that ships (hph ended with rc -11): superseded/ is for older builds; fix it and build again
block + cut                        silent
pv + hph in one file               silent
wrapper FAIL                       BLOCK FAIL evidence/superseded/g.txt was made on the plugin that ships (FAIL the plugin is not the engine: gain +0.5 dB): superseded/ is for older builds; fix it and build agai
"2 tests FAILED, 0 FAILED retry"   silent
10 FAILED                          BLOCK FAIL evidence/superseded/i.txt was made on the plugin that ships (10 FAILED): superseded/ is for older builds; fix it and build again
```

### A2_FETCH_361  rc=0  0.25s  sha256=632ca29603ec7541  chain=dd028db78793
`python3 -I fetchold.py old`  (cwd `/home/claude/scratchR`)
```
FETCH 302 ->/home: (0, 'logged S001 [patent] http://127.0.0.1:PORT/patent/US123zx OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=f3dca4977389')
('http://127.0.0.1:PORT/patent/US123zx', 'OPENED', 'NOT_FOUND')
False # source: http://127.0.0.1:PORT/patent/US123zx
# class: patent  fetched: 2026-12-26  plan: -
# capture: tool=kit-fetch status=200 via=direct attempts=direct:200:PORTB text_bytes=10799 img_content=0 body_sha=8a3f9b1fd6b3e9463d7850171abbd1e8fc4c88911e74965d428100b848c86d3d
# ---
Welcome to our site, news and shop.
Welcome to our site, news and shop.
Welcome to our site, news and shop.
Welcome to our site, news and sh
```

### A2_FETCH  rc=0  0.24s  sha256=06e45f8bb6cb2d0b  chain=5a10dcf76c15
`python3 -I fetchold.py new2`  (cwd `/home/claude/scratchR`)
```
FETCH 302 ->/home: (0, 'logged S001 [patent] http://127.0.0.1:PORT/patent/US123zx OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=43bc29e7706c')
('http://127.0.0.1:PORT/patent/US123zx', 'OPENED', 'NOT_FOUND')
False # source: http://127.0.0.1:PORT/patent/US123zx
# class: patent  fetched: 2026-12-26  plan: -
# capture: tool=kit-fetch status=200 via=direct attempts=direct:200:PORTB text_bytes=10799 img_content=0 body_sha=8a3f9b1fd6b3e9463d7850171abbd1e8fc4c88911e74965d428100b848c86d3d
# ---
Welcome to our site, news and shop.
Welcome to our site, news and shop.
Welcome to our site, news and shop.
Welcome to our site, news and sh
```

### A2_H6b  rc=1  0.41s  sha256=e54cc15e5f097662  chain=36509c0cf463
`python3 fix6.py`  (cwd `/home/claude/scratchR`)
```
hand_other_names             lvs rc 0 => PASS lvs
RC, all nets named in drawing lvs rc 1 FAIL lvs: both files hold the same rows, nets named alike: a copy, no second reading
.. other row order           lvs rc 1 FAIL lvs: both files hold the same rows, nets named alike: a copy, no second reading
.. value 10K vs 10k          lvs rc 0 => PASS lvs
Traceback (most recent call last):
  File "/home/claude/scratchR/fix6.py", line 9, in <module>
    L('RC, all nets named in drawing',sm,'# typed by B\n'+sm); L('.. other row order',sm,'.section MAIN 1\nC1 C 10n 1=OUT 2=0V\nR1 R 10k 1=IN 2=OUT\n'); L('.. value 10K vs 10k',sm,sm.replace('10k','10K')); L('.. pins 1/2 swapped',sm,sm.replace('1=IN 2=OUT','1=OUT 2=IN'))
                                                                                                                                                                                                              ~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/claude/scratchR/fix6.py", line 5, in L
    open(f'{t}/{n}1.net','w').write(a); open(f'{t}/{n}2.net','w').write(b); r=run(T2+'extra/s1_check.py','lvs',f'{n}1.net',f'{n}2.net'); print(f'{n:28s} lvs rc',r[0],r[1].strip().splitlines()[-1][:160])
    ~~~~^^^^^^^^^^^^^^^^^^^^^
FileNotFoundError: [Errno 2] No such file or directory: '/tmp/gmk_sch_eabbrvwo/.. pins 1/2 swapped1.net'
```

### A2_SP3  rc=0  0.06s  sha256=c30469840084ba65  chain=f3a126c6aced
`python3 -I specs3.py new2`  (cwd `/home/claude/scratchR`)
```
     -> ('thd', 'thd_max_pct', 20000.0, '20@', 0.05, '-', '')
THD: no more than 0.5% 
     -> ('thd', 'thd_max_pct', 1000.0, '-', 0.5, '-', '')
THD: 0.5 % (3rd harmonic dominant) 
     -> ('thd', 'thd_max_pct', 1000.0, '-', 0.5, '-', '')
THD: < 0.1% at +4 dBu, 30 Hz-15 kHz 
     -> ('thd', 'thd_max_pct', 30.0, '-', 0.1, '-', '')
     -> ('thd', 'thd_max_pct', 15000.0, '-', 0.1, '-', '')
THD: 0.1% at 1 kHz with 10 dB of headroom 
     -> ('thd', 'thd_max_pct', 1000.0, '-', 0.1, '-', '')
THD: 0.1 - 0.5 %    [not drafted]
THD+N: 0.003% at 1 kHz, 22 Hz - 22 kHz bandwidth, +20 dBu out 
     -> ('thd', 'thd_max_pct', 1000.0, '20@', 0.003, '-', '')
Harmonic distortion: 0.2% at 40 Hz, +10 dBm output 
     -> ('thd', 'thd_max_pct', 40.0, '10@', 0.2, '-', '')
```

### A2_SP3_150  rc=0  0.06s  sha256=b66fc56a5bf0c926  chain=0930927f5020
`python3 -I specs3.py new`  (cwd `/home/claude/scratchR`)
```
THD: no more than 0.5% 
     -> ('thd', 'thd_max_pct', 1000.0, '-', 0.5, '-', '')
THD: 0.5 % (3rd harmonic dominant) 
     -> ('thd', 'thd_max_pct', 1000.0, '-', 0.5, '-', '')
THD: < 0.1% at +4 dBu, 30 Hz-15 kHz 
     -> ('thd', 'thd_max_pct', 30.0, '-', 0.1, '-', '')
     -> ('thd', 'thd_max_pct', 15000.0, '-', 0.1, '-', '')
THD: 0.1% at 1 kHz with 10 dB of headroom 
     -> ('thd', 'thd_max_pct', 1000.0, '-', 0.1, '-', '')
THD: 0.1 - 0.5 % 
     -> ('thd', 'thd_max_pct', 1000.0, '-', -0.5, '-', '')
THD+N: 0.003% at 1 kHz, 22 Hz - 22 kHz bandwidth, +20 dBu out 
     -> ('thd', 'thd_max_pct', 1000.0, '20@', 0.003, '-', '')
Harmonic distortion: 0.2% at 40 Hz, +10 dBm output 
     -> ('thd', 'thd_max_pct', 40.0, '10@', 0.2, '-', '')
```

### A2_H6c  rc=0  3.94s  sha256=de4e7ed54a6232e6  chain=149d20c731d7
`python3 fix6.py`  (cwd `/home/claude/scratchR`)
```
.. pins swapped              lvs rc 0 => PASS lvs
read2 first, hand second     lvs rc 0 => PASS lvs
hand first, read2 second     lvs rc 0 => PASS lvs
hand quoting read2 in a note lvs rc 0 => PASS lvs
eye dot            rc 0 as answered PASS read2 | 9 parts (0 by eye), 6 nets -> q.net
eye skip why       rc 0 as answered PASS read2 | 9 parts (0 by eye), 7 nets -> q.net
eye skip no why    rc 0 other PASS read2 | 9 parts (0 by eye), 7 nets -> q.net
eye dot elsewhere  rc 1 other FAIL read2 | 9 parts (0 by eye), 7 nets -> q.net | 1 EYE point(s), draft rows in q.net.eye
eye ? as drafted   rc 1 other FAIL read2: q.txt: not completed, or a pin without a place P:X,Y: ? 1:400.0,75.0  # joined: dot P:X,Y; not: skip P:X,Y why
gnd triangle at a crossing     rc 0 RIGHT(not joined) NOTE page 1: 1 crossing(s) without a dot, not joined / PASS read2 | 7 parts (0 by eye), 6 nets -> w.net
testpad ring away              rc 0 RIGHT(not joined) PASS read2 | 7 parts (0 by eye), 6 nets -> w.net
3 mm circle around crossing    rc 1 RIGHT(not joined) EYE page 1: 1 crossing(s) with a shape that is no round dot: joined? 1:350.0,130.0 / FAIL read2 | 7 parts (0 by eye), 6 nets -> w.net | 1 EYE point(s), draft rows in w.net.eye
arrow port on crossing         rc 1 RIGHT(not joined) EYE page 1: 1 crossing(s) with a shape that is no round dot: joined? 1:350.0,130.0 / FAIL read2 | 7 parts (0 by eye), 6 nets -> w.net | 1 EYE point(s), draft rows in w.net.eye
big circle r=8                 rc 0 RIGHT(not joined) NOTE page 1: 1 crossing(s) without a dot, not joined / PASS read2 | 7 parts (0 by eye), 6 nets -> w.net
dot off by 1pt                 rc 0 RIGHT(not joined) NOTE page 1: 1 crossing(s) without a dot, not joined / PASS read2 | 7 parts (0 by eye), 6 nets -> w.net
```

### A2_HPHREAL_old  rc=0  7.65s  sha256=13f23cbd020690d2  chain=34451922efbd
`python3 -I hphreal.py old`  (cwd `/home/claude/scratchR`)
```
old no first run           rerun rc=0 RELEASE rc=0 
  first run rc 1 | FAIL heap calls inside process() were not counted (Linux and gcc needed) / => FAIL (1)
old heap not counted       rerun rc=0 RELEASE rc=0 
  first run rc 1 | FAIL holds 0 whole hph report(s), expected 1 / => FAIL (3)
old timed out              rerun rc=0 RELEASE rc=0 
  first run rc 1 | FAIL holds 1 whole hph report(s), expected 1 / => FAIL (1)
old cut output             rerun rc=0 RELEASE rc=0 
```

### A2_HPHREAL_new2  rc=0  9.1s  sha256=c4b7badc957b3add  chain=b33f7d23977a
`python3 -I hphreal.py new2`  (cwd `/home/claude/scratchR`)
```
new2 no first run           rerun rc=0 RELEASE rc=0 
  first run rc 1 | FAIL heap calls inside process() were not counted (Linux and gcc needed) / => FAIL (1)
new2 heap not counted       rerun rc=0 RELEASE rc=1 superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (=> FAIL (1)): superseded/ is for older builds; fix it and build again || => FAIL (1)
  first run rc 1 | FAIL holds 0 whole hph report(s), expected 1 / => FAIL (3)
new2 timed out              rerun rc=0 RELEASE rc=1 superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (FAIL hph did not finish in 1 s): superseded/ is for older builds; fix it and build again || => FAIL (1)
  first run rc 1 | FAIL holds 1 whole hph report(s), expected 1 / => FAIL (1)
new2 cut output             rerun rc=0 RELEASE rc=1 superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (=> FAIL (1)): superseded/ is for older builds; fix it and build again || => FAIL (1)
```
