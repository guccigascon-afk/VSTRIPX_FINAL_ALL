
### V-C1  rc=0  2.94s  sha256=3082b6a4882c8834  chain=35eccd11d3e2
`python3 -I t/src_attack.py wt/gearmodkit/kit/tools/gmk.py`  (cwd `/home/claude/scratchV`)
```
    logged S001 [web] B/zxl OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=39c6f530d3e4
## malformed Location: rc=2 log=[('BLOCKED', '-', 'B/zxm')]
    logged S001 [web] B/zxm BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=c7a38c899941 / BLOCKED B/zxm: direct:0:0B wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web B/zxm --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/tmp5ot34mr9/p`
## ftp Location: rc=2 log=[('BLOCKED', '-', 'B/zxn')]
    logged S001 [web] B/zxn BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=2e2e4b30d5a5 / BLOCKED B/zxn: direct:0:0B wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web B/zxn --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/tmph5jqydmb/p`
## odd percent Location: rc=2 log=[('BLOCKED', '-', 'B/zxo')]
    logged S001 [web] B/zxo BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=6e971a554bef / BLOCKED B/zxo: direct:302:0B:sent on to B/a%ZZ%FF%20b wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web B/zxo --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/tmpb28_
## query added: rc=2 log=[('BLOCKED', '-', 'B/zxp')]
    logged S001 [web] B/zxp BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=07aed0cee9eb / BLOCKED B/zxp: direct:302:0B:sent on to B/zxp?x=1 wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web B/zxp --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/tmpwd1_0v6r
## uppercase scheme: rc=2 log=[('BLOCKED', '-', 'BHTTP://127.0.0.1:40335/plain')]
    logged S001 [web] BHTTP://127.0.0.1:40335/plain BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=b2e47bde3c62 / BLOCKED BHTTP://127.0.0.1:40335/plain: direct:0:0B wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web BHTTP://127.0.0.1:40335/plain --text FILE [--shot PNG] --quote "verbat
## redirect loop: rc=2 log=[('BLOCKED', '-', 'B/loop')]
    logged S001 [web] B/loop BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=a31bc1cd65d7 / BLOCKED B/loop: direct:302:0B: wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web B/loop --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/tmpynvx39hn/p`
## ask new URL named in message: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/other')]
    logged S001 [web] B/other OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=21c22fa76008
```

### V-C2  rc=0  0.31s  sha256=aeded49fc6c6bbef  chain=6c2762939540
`python3 -I t/attach.py`  (cwd `/home/claude/scratchV`)
```
rc 2 logged S001 [web] B/patent/US9zz BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=4b522a787451
BLOCKED B/patent/US9zz: direct:302:0B:sent on to B/other wayback:404:0B
NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web B/patent/US9zz --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/tmpmrooxip2/p`

--- the printed NEXT command, followed to the letter
rc 0 logged S002 [web] B/patent/US9zz#browser OPENED NOT_FOUND tool=browser evidence=sources/ev/S002.txt sha=2286bfac1eb8

--- without quote
rc 0 logged S003 [web] B/patent/US9zz#browser OPENED NOT_FOUND tool=browser evidence=sources/ev/S003.txt sha=2286bfac1eb8

S001	web	B/patent/US9zz	BLOCKED	2026-12-26	sources/ev/S001.txt	4b522a787451eeb1f798bea1da5689e0b7f612882b434b3e648487a86ea46989	-	tool=kit-fetch
S003	web	B/patent/US9zz#browser	OPENED	2026-12-26	sources/ev/S003.txt	2286bfac1eb810bcb3e83dc5bfdfb1d3fb7ac15c3f5ff3b0ed9e09b5a4044091	NOT_FOUND	tool=browser

```

### V-B1  rc=0  61.47s  sha256=126fc6a7fa2c2095  chain=698d93a30e97
`python3 -I t/hph_attack.py wt/gearmodkit/kit`  (cwd `/home/claude/scratchV`)
```
ok   #23 heap in process: first rc=1 rerun rc=0 gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (2 heap call(s) on the audio thread inside process()): superseded/ is for older builds; fix the plugin and build again
ok   #24 Bypass FAIL: first rc=1 rerun rc=0 gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (hph [FAIL]: Bypass & Smoothing): superseded/ is for older builds; fix the plugin and build again
ok   #25 NaN 3: first rc=1 rerun rc=0 gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (NaNs: 3, Infs: 0, Subnormals: 0): superseded/ is for older builds; fix the plugin and build again
ok   #26 bad then clean run appended: first rc=1 rerun rc=0 gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (FAIL block-size difference 1.04e0 (limit 0.0001; the [PASS] of hph does not judge it)): superseded/ is for older builds; fix the plugin and buil
ok   #27 clean then clean appended: first rc=0 rerun rc=0 gate rc=0 want=pass | 
DIFF #28 hph cannot load the plugin, said on stdout: first rc=1 rerun rc=0 gate rc=0 want=BLOCK | 
   |# hph validate MP566.vst3 (rc 1)
   |# hph compares the left channel only (block size, reset)
   |FAIL holds 0 whole hph report(s), expected 1
   |=> FAIL (1)
ok   #29 pluginval FAILED after: first rc=0 rerun rc=0 gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (!!! Test 3 failed: x): superseded/ is for older builds; fix the plugin and build again
ok   #30 wrapper FAIL line after: first rc=0 rerun rc=0 gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (FAIL the plugin is not the engine: gain +0.5 dB): superseded/ is for older builds; fix the plugin and build again
DIFF #31 wrapper FAIL "missing" after: first rc=0 rerun rc=0 gate rc=0 want=BLOCK | 
DIFF #32 wrapper bare => FAIL after: first rc=0 rerun rc=0 gate rc=0 want=BLOCK | 
DIFF #33 pluginval timeout/crash text after: first rc=0 rerun rc=0 gate rc=0 want=BLOCK | 
```

### V-B2  rc=0  61.59s  sha256=17228b51f6470c9c  chain=e6dc078ca997
`python3 -I t/hph_attack.py base/gearmodkit/kit`  (cwd `/home/claude/scratchV`)
```
ok   #23 heap in process: first rc=1 rerun rc=0 gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (FAIL 2 heap call(s) on the audio thread inside process()): superseded/ is for older builds; fix it and build again
ok   #24 Bypass FAIL: first rc=1 rerun rc=0 gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (FAIL hph [FAIL]: Bypass & Smoothing): superseded/ is for older builds; fix it and build again
ok   #25 NaN 3: first rc=1 rerun rc=0 gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (FAIL NaNs: 3, Infs: 0, Subnormals: 0): superseded/ is for older builds; fix it and build again
DIFF #26 bad then clean run appended: first rc=1 rerun rc=0 gate rc=0 want=BLOCK | 
ok   #27 clean then clean appended: first rc=0 rerun rc=0 gate rc=0 want=pass | 
ok   #28 hph cannot load the plugin, said on stdout: first rc=1 rerun rc=0 gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (=> FAIL (1)): superseded/ is for older builds; fix it and build again
   |# hph validate MP566.vst3 (rc 1)
   |# hph compares the left channel only (block size, reset)
   |FAIL holds 0 whole hph report(s), expected 1
   |=> FAIL (1)
DIFF #29 pluginval FAILED after: first rc=0 rerun rc=0 gate rc=0 want=BLOCK | 
ok   #30 wrapper FAIL line after: first rc=0 rerun rc=0 gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (FAIL the plugin is not the engine: gain +0.5 dB): superseded/ is for older builds; fix it and build again
ok   #31 wrapper FAIL "missing" after: first rc=0 rerun rc=0 gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (=> FAIL): superseded/ is for older builds; fix it and build again
ok   #32 wrapper bare => FAIL after: first rc=0 rerun rc=0 gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (=> FAIL): superseded/ is for older builds; fix it and build again
DIFF #33 pluginval timeout/crash text after: first rc=0 rerun rc=0 gate rc=0 want=BLOCK | 
```

### V-A1  rc=1  110.44s  sha256=5ecd76f9f756816c  chain=639c9f7620da
`python3 -I t/pots.py wt/gearmodkit/kit`  (cwd `/home/claude/scratchV`)
```
mix10 rc 1 elements 10 groups 5 M 12 ns 2 nv 0 | moves 84 silent 0 | worst matrix rel err 2.10e-04 (start 1 move 0) worst |dy| 2.90e-11 | allocs 0 | setPotsRt us mean 1.2 max 4.3 | anchors 0 fails
mix16 rc 1 elements 16 groups 8 M 18 ns 3 nv 0 | moves 84 silent 0 | worst matrix rel err 1.88e-04 (start 1 move 3) worst |dy| 6.44e-11 | allocs 0 | setPotsRt us mean 2.9 max 5.7 | anchors 0 fails
mix32 rc 1 elements 32 groups 16 M 34 ns 6 nv 0 | moves 84 silent 0 | worst matrix rel err 1.59e-04 (start 1 move 0) worst |dy| 1.39e-13 | allocs 0 | setPotsRt us mean 12.7 max 28.3 | anchors 0 fails
nl10 emit rc 1 FAIL models without a `* gmk: VERIFIED|UNVERIFIED|PROXY src=<source>` tag in models.lib: 1N4148. Add the tag with the real source (datasheet, measurement, fit); never fill parameters from memory.

nl16 emit rc 1 FAIL models without a `* gmk: VERIFIED|UNVERIFIED|PROXY src=<source>` tag in models.lib: 1N4148. Add the tag with the real source (datasheet, measurement, fit); never fill parameters from memory.

nl32 emit rc 1 FAIL models without a `* gmk: VERIFIED|UNVERIFIED|PROXY src=<source>` tag in models.lib: 1N4148. Add the tag with the real source (datasheet, measurement, fit); never fill parameters from memory.

nlmix10 emit rc 1 FAIL models without a `* gmk: VERIFIED|UNVERIFIED|PROXY src=<source>` tag in models.lib: 1N4148. Add the tag with the real source (datasheet, measurement, fit); never fill parameters from memory.

nlmix32 emit rc 1 FAIL models without a `* gmk: VERIFIED|UNVERIFIED|PROXY src=<source>` tag in models.lib: 1N4148. Add the tag with the real source (datasheet, measurement, fit); never fill parameters from memory.

hiz_1M_open10M rc 1 elements 10 groups 5 M 12 ns 2 nv 0 | moves 84 silent 0 | worst matrix rel err 3.85e-01 (start 1 move 6) worst |dy| 6.01e-09 | allocs 0 | setPotsRt us mean 1.2 max 3.4 | anchors 0 fails
hiz_2M2x2 (4 elements) rc 1 elements 4 groups 2 M 6 ns 1 nv 0 | moves 84 silent 0 | worst matrix rel err 5.38e-02 (start 1 move 0) worst |dy| 1.39e-08 | allocs 0 | setPotsRt us mean 0.3 max 1.7 | anchors 0 fails
```

### V-A2  rc=1  193.58s  sha256=440291ac6d90615c  chain=b19ce1d5d669
`python3 -I t/pots2.py wt/gearmodkit/kit`  (cwd `/home/claude/scratchV`)
```
rheo32 rc 1 elements 32 groups 32 M 35 ns 32 nv 0 | moves 84 silent 0 | worst matrix rel err 6.92e-09 (start 2 move 1) worst dy/y 3.83e-03 | allocs 0 | setPotsRt us mean 41.0 max 62.4 | anchors 0 fails
rheo32nl rc 1 elements 32 groups 32 M 37 ns 32 nv 2 | moves 84 silent 0 | worst matrix rel err 1.15e-08 (start 0 move 1) worst dy/y 3.82e-03 | allocs 0 | setPotsRt us mean 58.2 max 93.4 | anchors 0 fails
laddernl10 rc 0 elements 10 groups 5 M 14 ns 2 nv 2 | moves 84 silent 0 | worst matrix rel err 1.52e+07 (start 1 move 3) worst dy/y 3.75e-07 | allocs 0 | setPotsRt us mean 2.0 max 5.5 | anchors 0 fails
laddernl32 rc 0 elements 32 groups 16 M 42 ns 6 nv 8 | moves 84 silent 0 | worst matrix rel err 3.51e+00 (start 1 move 0) worst dy/y 3.76e-09 | allocs 0 | setPotsRt us mean 21.1 max 32.0 | anchors 0 fails
grid_500k_x2 rc 0 elements 4 groups 2 M 5 ns 0 nv 0 | moves 84 silent 0 | worst matrix rel err 1.80e-08 (start 2 move 4) worst dy/y 1.80e-08 | allocs 0 | setPotsRt us mean 0.3 max 1.3 | anchors 0 fails
grid_1M_x2 rc 0 elements 4 groups 2 M 5 ns 0 nv 0 | moves 84 silent 0 | worst matrix rel err 4.04e-08 (start 1 move 6) worst dy/y 4.04e-08 | allocs 0 | setPotsRt us mean 0.3 max 1.2 | anchors 0 fails
grid_2M2_x2 rc 0 elements 4 groups 2 M 5 ns 0 nv 0 | moves 84 silent 0 | worst matrix rel err 1.46e-07 (start 1 move 5) worst dy/y 1.46e-07 | allocs 0 | setPotsRt us mean 0.3 max 1.3 | anchors 0 fails
grid_5M_x2 rc 1 SILENT: start 0 move 4 kept old knobs
  SILENT: start 0 move 5 kept old knobs
  SILENT: start 0 move 5 kept old knobs
elements 4 groups 2 M 5 ns 0 nv 0 | moves 84 silent 3 | worst matrix rel err 3.47e-07 (start 1 move 4) worst dy/y 3.47e-07 | allocs 0 | setPotsRt us mean 0.3 max 1.2 | anchors 0 fails
grid_10M_x2 rc 1 SILENT: start 0 move 4 kept old knobs
  SILENT: start 0 move 5 kept old knobs
  SILENT: start 0 move 6 kept old knobs
elements 4 groups 2 M 5 ns 0 nv 0 | moves 84 silent 18 | worst matrix rel err 2.70e-07 (start 2 move 4) worst dy/y 2.70e-07 | allocs 0 | setPotsRt us mean 0.5 max 17.4 | anchors 0 fails
```

### V-B3  rc=1  0.86s  sha256=1dcf674bbd5ea180  chain=cd2a34876543
`python3 -I t/fuzz.py`  (cwd `/home/claude/scratchV`)
```
Traceback (most recent call last):
  File "/home/claude/scratchV/t/fuzz.py", line 21, in <module>
    else: L[i]=L[i][:r.randrange(len(L[i]))]
                     ~~~~~~~~~~~^^^^^^^^^^^
  File "/usr/local/lib/python3.13/random.py", line 313, in randrange
    raise ValueError("empty range for randrange()")
ValueError: empty range for randrange()
```

### V-C3  rc=0  0.53s  sha256=3967acbe1532b7db  chain=b6e3f4b5daee
`python3 -I t/audit_row.py`  (cwd `/home/claude/scratchV`)
```
NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach bench B/m1 --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/tmpj6_dz2yw/p`

$ sources fetch bench B/m2 
rc 2 logged S003 [bench] B/m2 BLOCKED - tool=kit-fetch evidence=sources/ev/S003.txt sha=bba0316fd235
BLOCKED B/m2: direct:302:0B:sent on to B/other wayback:404:0B
NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach bench B/m2 --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/tmpj6_dz2yw/p`

$ sources audit 
rc 1 FAIL class repo: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)
FAIL class designer-forum: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)
FAIL class build-thread: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)
FAIL class datasheet: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)
FAIL class web: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)
sources audit FAIL: 3 row(s), 5 problem(s)  NEXT: gmk.py sources plan --root /home/claude/scratchV/tmpj6_dz2yw/p

```

### V-A3  rc=1  6.16s  sha256=fc209260d7107bbc  chain=5fdf5003009d
`bash t/sing.sh wt`  (cwd `/home/claude/scratchV`)
```
syn_dk.h: 1 configs, pot groups ['P1', 'P2'] -> o
volume 5M, session opened at 0.0000, moved to 0.6: before 0.000000 after setPotsRt 0.000000 fresh build 0.535714 fails=0 <-- DEAD, no sign
volume 5M, session opened at 0.0001, moved to 0.6: before 0.000100 after setPotsRt 0.535714 fresh build 0.535714 fails=0 ok
volume 5M, session opened at 0.0010, moved to 0.6: before 0.001000 after setPotsRt 0.535714 fresh build 0.535714 fails=0 ok
volume 5M, session opened at 0.5000, moved to 0.6: before 0.444444 after setPotsRt 0.535714 fresh build 0.535714 fails=0 ok
volume 5M, session opened at 1.0000, moved to 0.6: before 1.000000 after setPotsRt 1.000000 fresh build 0.535714 fails=0 <-- DEAD, no sign
```

### V-A4  rc=1  6.35s  sha256=fc209260d7107bbc  chain=bbf9e1649946
`bash t/sing.sh base`  (cwd `/home/claude/scratchV`)
```
syn_dk.h: 1 configs, pot groups ['P1', 'P2'] -> o
volume 5M, session opened at 0.0000, moved to 0.6: before 0.000000 after setPotsRt 0.000000 fresh build 0.535714 fails=0 <-- DEAD, no sign
volume 5M, session opened at 0.0001, moved to 0.6: before 0.000100 after setPotsRt 0.535714 fresh build 0.535714 fails=0 ok
volume 5M, session opened at 0.0010, moved to 0.6: before 0.001000 after setPotsRt 0.535714 fresh build 0.535714 fails=0 ok
volume 5M, session opened at 0.5000, moved to 0.6: before 0.444444 after setPotsRt 0.535714 fresh build 0.535714 fails=0 ok
volume 5M, session opened at 1.0000, moved to 0.6: before 1.000000 after setPotsRt 1.000000 fresh build 0.535714 fails=0 <-- DEAD, no sign
```

### V-B4  rc=0  7.52s  sha256=dc905ca1d6c818ec  chain=c21bdb48e7bc
`python3 -I t/fuzz.py`  (cwd `/home/claude/scratchV`)
```
cases 60000 accepted by new 10406 old rejects and new accepts 0 verdict differs 0
```

### V-A5  rc=1  6.13s  sha256=ec77ca5714e227f1  chain=2e378b71c114
`bash t/sing2.sh`  (cwd `/home/claude/scratchV`)
```
syn_dk.h: 1 configs, pot groups ['P1', 'P2'] -> o
smoothed as dk bridge does, 5M volume from 0 to 0.6: output 0.258340, fresh build 0.535714 (-6.3 dB) WRONG
smoothed as dk bridge does, 5M volume from 1 to 0.6: output 0.600185, fresh build 0.535714 (1.0 dB) WRONG
```

### V-B5  rc=0  5.07s  sha256=e61c88e21990cff8  chain=e93b01a5ae8a
`python3 -I t/accept.py wt/gearmodkit/kit`  (cwd `/home/claude/scratchV`)
```
rerun rc 0
as is gate rc 1 ['superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (FAIL TGL 1176.vst3 is older than spice/models.lib (file times): build it again): superseded/ is for older builds; fix the plugin and build again']
with ACCEPT gate rc 1 []
file deleted gate rc 1 []
```

### V-B6  rc=0  5.16s  sha256=a1a7e88e116430da  chain=292e57df2f33
`python3 -I t/accept.py wt/gearmodkit/kit`  (cwd `/home/claude/scratchV`)
```
rerun rc 0
as is gate rc 1 ['superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (FAIL TGL 1176.vst3 is older than spice/models.lib (file times): build it again): superseded/ is for older builds; fix the plugin and build again', '=> FAIL (1)']
with ACCEPT gate rc 1 ['bằng chứng  FAIL hph_first.txt cited in the last block, file missing', 'release     FAIL stage S2 FAIL: file bằng chứng thiếu: hph_first.txt', '=> FAIL (2) (1 ACCEPT chờ người duyệt)']
file deleted gate rc 1 ['bằng chứng  FAIL hph_first.txt cited in the last block, file missing', 'release     FAIL stage S2 FAIL: file bằng chứng thiếu: hph_first.txt', '=> FAIL (2) (1 ACCEPT chờ người duyệt)']
```

### V-B7  rc=0  5.04s  sha256=fb855a9959e951f7  chain=6b628156eaad
`python3 -I t/accept.py wt/gearmodkit/kit`  (cwd `/home/claude/scratchV`)
```
rerun rc 0
as is gate rc 1 ['superseded  FAIL evidence/superseded/hph_first.txt was made on the plugin that ships (FAIL TGL 1176.vst3 is older than spice/models.lib (file times): build it again): superseded/ is for older builds; fix the plugin and build again', '=> FAIL (1)']
with ACCEPT gate rc 2 ['ACCEPT      ACCEPT evidence/superseded/hph_first.txt sha256=9baac74d: file times only, same binary, rerun is clean', 'bằng chứng  evidence/superseded/hph_first.txt  => FAIL (1)']
file deleted, no ACCEPT gate rc 0 []
```

### V-C4  rc=0  0.04s  sha256=7a709f9bf7905529  chain=3b9c2cf948d0
`python3 -I t/key.py`  (cwd `/home/claude/scratchV`)
```
same  https://x.com:443/a -> https://x.com/a
OTHER https://x.com/A -> https://x.com/a
OTHER https://x.com/a -> https://x.com/a/en
OTHER https://x.com/a -> https://m.x.com/a
same  https://x.com/a?PHPSESSID=1 -> https://x.com/a
same  https://x.com/a?b=1&c=2 -> https://x.com/a?c=2&b=1
OTHER https://x.com/index.php?topic=5.0 -> https://x.com/topic/slug-5
OTHER https://x.com/ -> https://x.com/index.html
OTHER https://x.com/a?u=1 -> https://x.com/a?u=1&jsessionid=2
OTHER https://x.com/a;jsessionid=2 -> https://x.com/a
CRASH file:///etc/passwd AttributeError 'NoneType' object has no attribute 'groups'
CRASH ftp://x/a AttributeError 'NoneType' object has no attribute 'groups'
CRASH about:blank AttributeError 'NoneType' object has no attribute 'groups'
CRASH chrome-error://chromewebdata/ AttributeError 'NoneType' object has no attribute 'groups'
CRASH data:text/html,x AttributeError 'NoneType' object has no attribute 'groups'
```

### V-C5  rc=0  0.21s  sha256=0cbed1a2b79533a7  chain=2681fb7946d4
`bash t/file.sh`  (cwd `/home/claude/scratchV`)
```
== wt
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'groups'
rc 1
== base
BLOCKED file:///home/claude/scratchV/f/x.html: direct:None:0B wayback:0:0B
NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web file:///home/claude/scratchV/f/x.html -
rc 2
```

### V-M1  rc=124  1500.1s  sha256=abe5298a9c5f1550  chain=a5dc2ca3c436
`python3 -I t/mut.py`  (cwd `/home/claude/scratchV`)
```
SURVIVED A3 limit 33: 
KILLED A3b limit 34: test_d4_rt_pot_ydc rc=1 55s 
KILLED A4 no check in emit: test_d4_rt_pot_ydc rc=1 55s 
SURVIVED A5 no check in partition literal: 
SURVIVED A6 singular limit 1e-2: 
KILLED B1 !!! not kept: test_hph_validator rc=1 86s FAIL  no hph file: still PASS and says NOT RUN ::  netgen   PASS tests/netgen_ref.txt: netlist/REF.net = sourc ; => FAIL (1) ; FAIL  good report: PASS :: 1N4148) ; => FAIL (1) ; FAIL  notes about hph are not a report: rc 0 ::  netgen   PASS tests/netgen_ref.tx
KILLED B2 FAILED not kept: test_hph_validator rc=1 92s FAIL  no hph file: still PASS and says NOT RUN ::  netgen   PASS tests/netgen_ref.txt: netlist/REF.net = sourc ; => FAIL (1) ; FAIL  good report: PASS :: 1N4148) ; => FAIL (1) ; FAIL  notes about hph are not a report: rc 0 ::  netgen   PASS tests/netgen_ref.tx
KILLED B3 gone off: test_hph_validator rc=1 106s FAIL  no hph file: still PASS and says NOT RUN ::  netgen   PASS tests/netgen_ref.txt: netlist/REF.net = sourc ; => FAIL (1) ; FAIL  good report: PASS :: 1N4148) ; => FAIL (1) ; FAIL  notes about hph are not a report: rc 0 ::  netgen   PASS tests/netgen_ref.tx
KILLED B4 older not excused: test_hph_validator rc=1 107s FAIL  no hph file: still PASS and says NOT RUN ::  netgen   PASS tests/netgen_ref.txt: netlist/REF.net = sourc ; => FAIL (1) ; FAIL  good report: PASS :: 1N4148) ; => FAIL (1) ; FAIL  notes about hph are not a report: rc 0 ::  netgen   PASS tests/netgen_ref.tx
KILLED B5 RT excuse always: test_hph_validator rc=1 110s FAIL  no hph file: still PASS and says NOT RUN ::  netgen   PASS tests/netgen_ref.txt: netlist/REF.net = sourc ; => FAIL (1) ; FAIL  good report: PASS :: 1N4148) ; => FAIL (1) ; FAIL  notes about hph are not a report: rc 0 ::  netgen   PASS tests/netgen_ref.tx
KILLED B6 other tools FAIL lines ignored: test_hph_validator rc=1 106s FAIL  no hph file: still PASS and says NOT RUN ::  netgen   PASS tests/netgen_ref.txt: netlist/REF.net = sourc ; => FAIL (1) ; FAIL  good report: PASS :: 1N4148) ; => FAIL (1) ; FAIL  notes about hph are not a report: rc 0 ::  netgen   PASS tests/netgen_ref.tx
KILLED B7 gone excuses any crash: test_hph_validator rc=1 82s FAIL  no hph file: still PASS and says NOT RUN ::  netgen   PASS tests/netgen_ref.txt: netlist/REF.net = sourc ; => FAIL (1) ; FAIL  good report: PASS :: 1N4148) ; => FAIL (1) ; FAIL  notes about hph are not a report: rc 0 ::  netgen   PASS tests/netgen_ref.tx
KILLED B8 validator returns at a cut report: test_hph_validator rc=1 81s FAIL  no hph file: still PASS and says NOT RUN ::  netgen   PASS tests/netgen_ref.txt: netlist/REF.net = sourc ; => FAIL (1) ; FAIL  good report: PASS :: 1N4148) ; => FAIL (1) ; FAIL  notes about hph are not a report: rc 0 ::  netgen   PASS tests/netgen_ref.tx

[ledger] TIMEOUT after 1500s
```

### V-M2  rc=0  441.9s  sha256=74ac0647212148d1  chain=30e6307a8622
`python3 -I t/mut2.py C1 C2 C3 C4 C5 B1 B2 B3 B4 B5`  (cwd `/home/claude/scratchV`)
```
SURVIVED B1 !!! not kept: 
SURVIVED B2 FAILED not kept: 
KILLED B3 gone off: test_hph_validator rc=1 84s timed out, as hph_check.py writes it: not blocked ; hph not started, as hph_check.py writes it: not blocked
KILLED B4 older not excused: test_hph_validator rc=1 85s older than the source, as hph_check.py writes it: not blocked
SURVIVED B5 RT excuse always: 
KILLED C1 to_page off: test_sources_fetch rc=1 3s 3b a page that sends on to another page is not that page: no NOT_FOUND, the new 
SURVIVED C2 render redirect off: 
KILLED C3 any html redirect refused: test_sources_fetch rc=1 3s 3c sent on to the same page with a slash: logged as before
SURVIVED C4 html test dropped: 
KILLED C5 reason not shown: test_sources_fetch rc=1 3s 3b a page that sends on to another page is not that page: no NOT_FOUND, the new 
```

### V-M3  rc=0  401.12s  sha256=a46915bfd45993b8  chain=9c012dcb0ae0
`python3 -I t/mut2.py B6 B7 B8 B9 B10`  (cwd `/home/claude/scratchV`)
```
KILLED B6 other tools FAIL lines ignored: test_hph_validator rc=1 83s pluginval FAILED behind a passing hph: a measured failure, rc 1 ; pluginval FAILED before a passing hph: a measured failure, rc 1 ; wrapper FAIL behind a passing hph: a measured failure, rc 1
SURVIVED B7 gone excuses any crash: 
KILLED B8 validator returns at a cut report: test_hph_validator rc=1 83s ... in a cut report: a measured failure, rc 1
KILLED B9 validator: whole-report error dropped: test_hph_validator rc=1 80s no summary -> FAIL ::
KILLED B10 rc not judged: test_hph_validator rc=1 78s hph crashed after a complete report (rc -6) -> FAIL ::
```

### V-C6  rc=0  2.56s  sha256=0a1ae166ef2cf0c7  chain=74b01c483f9c
`python3 -I t/src_attack_f.py wt/gearmodkit/kit/tools/gmk.py`  (cwd `/home/claude/scratchV`)
```
    logged S001 [web] B/zxl OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=3ef9a027c843
## malformed Location: rc=2 log=[('BLOCKED', '-', 'B/zxm')]
    logged S001 [web] B/zxm BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=365ca94e5b4b / BLOCKED B/zxm: direct:0:0B wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web B/zxm --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## ftp Location: rc=2 log=[('BLOCKED', '-', 'B/zxn')]
    logged S001 [web] B/zxn BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=b6ba85c43593 / BLOCKED B/zxn: direct:0:0B wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web B/zxn --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## odd percent Location: rc=2 log=[('BLOCKED', '-', 'B/zxo')]
    logged S001 [web] B/zxo BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=d850ef5178aa / BLOCKED B/zxo: direct:302:0B:sent on to B/a%ZZ%FF%20b wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web B/zxo --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/fix_t/p
## query added: rc=2 log=[('BLOCKED', '-', 'B/zxp')]
    logged S001 [web] B/zxp BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=43a2762bc1c2 / BLOCKED B/zxp: direct:302:0B:sent on to B/zxp?x=1 wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web B/zxp --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## uppercase scheme: rc=2 log=[('BLOCKED', '-', 'BHTTP://127.0.0.1:18431/plain')]
    logged S001 [web] BHTTP://127.0.0.1:18431/plain BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=fbae41c86f31 / BLOCKED BHTTP://127.0.0.1:18431/plain: direct:0:0B wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web BHTTP://127.0.0.1:18431/plain --text FILE [--shot PNG] --quote "verbat
## redirect loop: rc=2 log=[('BLOCKED', '-', 'B/loop')]
    logged S001 [web] B/loop BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=693a0e050feb / BLOCKED B/loop: direct:302:0B: wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web B/loop --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## ask new URL named in message: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/other')]
    logged S001 [web] B/other OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=49e71e3a5f8a
```

### V-C7  rc=0  0.28s  sha256=30ce432b0c9e7ea8  chain=014cc5f4e85f
`python3 -I t/attach_f.py`  (cwd `/home/claude/scratchV`)
```
rc 2 logged S001 [web] B/patent/US9zz BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=1fe555c6dc46
BLOCKED B/patent/US9zz: direct:302:0B:sent on to B/other wayback:404:0B
NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web B/patent/US9zz --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`

--- the printed NEXT command, followed to the letter
rc 0 logged S002 [web] B/patent/US9zz#browser OPENED NOT_FOUND tool=browser evidence=sources/ev/S002.txt sha=72d8a8192b13

--- without quote
rc 0 logged S003 [web] B/patent/US9zz#browser OPENED NOT_FOUND tool=browser evidence=sources/ev/S003.txt sha=72d8a8192b13

S001	web	B/patent/US9zz	BLOCKED	2026-12-26	sources/ev/S001.txt	1fe555c6dc46d9d77a27dcbdc1d2b26548397e0ea2d785c4cee316ef8a5923ea	-	tool=kit-fetch
S003	web	B/patent/US9zz#browser	OPENED	2026-12-26	sources/ev/S003.txt	72d8a8192b13089f3ed281e39aba3da392b077c75bc4434c959e1497d493c3b4	NOT_FOUND	tool=browser

```

### V-C8  rc=0  0.46s  sha256=52eb55abe48293fb  chain=7edd4c3696fc
`python3 -I t/audit_row_f.py`  (cwd `/home/claude/scratchV`)
```
NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach bench B/m1 --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`

$ sources fetch bench B/m2 
rc 2 logged S003 [bench] B/m2 BLOCKED - tool=kit-fetch evidence=sources/ev/S003.txt sha=fe0c82a5a2c4
BLOCKED B/m2: direct:302:0B:sent on to B/other wayback:404:0B
NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach bench B/m2 --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`

$ sources audit 
rc 1 FAIL class repo: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)
FAIL class designer-forum: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)
FAIL class build-thread: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)
FAIL class datasheet: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)
FAIL class web: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)
sources audit FAIL: 3 row(s), 5 problem(s)  NEXT: gmk.py sources plan --root /home/claude/scratchV/fix_t/p

```

### W-C1  rc=0  3.81s  sha256=95c650a1b338aabe  chain=0a0172b510e4
`python3 -I t/src_attack_f_n.py wn/gearmodkit/kit/tools/gmk.py`  (cwd `/home/claude/scratchV`)
```
    MOVED B/zxl: sent on to B/other / NOT logged. If that is the page you want: `gmk.py sources fetch web B/other --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## malformed Location: rc=2 log=[('BLOCKED', '-', 'B/zxm')]
    logged S001 [web] B/zxm BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=365ca94e5b4b / BLOCKED B/zxm: direct:0:0B wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web B/zxm --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## ftp Location: rc=2 log=[('BLOCKED', '-', 'B/zxn')]
    logged S001 [web] B/zxn BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=b6ba85c43593 / BLOCKED B/zxn: direct:0:0B wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web B/zxn --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## odd percent Location: rc=2 log=[]
    MOVED B/zxo: sent on to B/a%ZZ%FF%20b / NOT logged. If that is the page you want: `gmk.py sources fetch web B/a%ZZ%FF%20b --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## query added: rc=2 log=[]
    MOVED B/zxp: sent on to B/zxp?x=1 / NOT logged. If that is the page you want: `gmk.py sources fetch web 'B/zxp?x=1' --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## uppercase scheme: rc=2 log=[('BLOCKED', '-', 'BHTTP://127.0.0.1:18431/plain')]
    logged S001 [web] BHTTP://127.0.0.1:18431/plain BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=fbae41c86f31 / BLOCKED BHTTP://127.0.0.1:18431/plain: direct:0:0B wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web BHTTP://127.0.0.1:18431/plain --text FILE [--shot PNG] --quote "verbat
## redirect loop: rc=2 log=[('BLOCKED', '-', 'B/loop')]
    logged S001 [web] B/loop BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=9bf1e7ca8805 / BLOCKED B/loop: direct:302:0B:sent on to  wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web B/loop --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## ask new URL named in message: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/other')]
    logged S001 [web] B/other OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=49e71e3a5f8a
```

### W-C2  rc=0  0.36s  sha256=694b034cf1513eab  chain=f6c7045e732a
`python3 -I t/attach_f_n.py`  (cwd `/home/claude/scratchV`)
```
rc 2 MOVED B/patent/US9zz: sent on to B/other
NOT logged. If that is the page you want: `gmk.py sources fetch web B/other --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`

--- the printed NEXT command, followed to the letter
rc 0 logged S001 [web] B/patent/US9zz#browser OPENED NOT_FOUND tool=browser evidence=sources/ev/S001.txt sha=72d8a8192b13

--- without quote
rc 0 logged S002 [web] B/patent/US9zz#browser OPENED NOT_FOUND tool=browser evidence=sources/ev/S002.txt sha=72d8a8192b13

S002	web	B/patent/US9zz#browser	OPENED	2026-12-26	sources/ev/S002.txt	72d8a8192b13089f3ed281e39aba3da392b077c75bc4434c959e1497d493c3b4	NOT_FOUND	tool=browser

```

### W-C3  rc=1  0.28s  sha256=bb3bb396d3d95d96  chain=fe7ff6ef07ef
`python3 -I t/audit_row_f_n.py`  (cwd `/home/claude/scratchV`)
```
$ sources fetch patent B/patent/US9zz 
rc 2 MOVED B/patent/US9zz: sent on to B/other
NOT logged. If that is the page you want: `gmk.py sources fetch patent B/other --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`

Traceback (most recent call last):
  File "/home/claude/scratchV/t/audit_row_f_n.py", line 7, in <module>
    g('sources','fetch','patent',u); print(open(P+'/sources/ev/S001.txt').read()[:420].replace(B,'B')); g('sources','audit')
                                           ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^
FileNotFoundError: [Errno 2] No such file or directory: '/home/claude/scratchV/fix_t/p/sources/ev/S001.txt'
```

### W-C4  rc=0  1.71s  sha256=75b2ee13cc5c32e9  chain=bd669fecbbc2
`python3 -I t/arch.py wn/gearmodkit/kit/tools/gmk.py`  (cwd `/home/claude/scratchV`)
```
    logged S001 [web] B/m3 OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=bc54dff84a29
## meta refresh of itself with url: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/m4')]
    logged S001 [web] B/m4 OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=d06a2d22ab59
## meta refresh of itself, &amp;: rc=2 log=[]
    MOVED B/m5?a=1&b=2: sent on to B/m5?a=1&amp;b=2 / NOT logged. If that is the page you want: `gmk.py sources fetch web 'B/m5?a=1&amp;b=2' --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## meta refresh in a comment: rc=2 log=[]
    MOVED B/m6: sent on to B/other / NOT logged. If that is the page you want: `gmk.py sources fetch web B/other --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## HTTP Refresh header: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/m7')]
    logged S001 [web] B/m7 OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=83358da1ff41
## JS location, long body: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/m8')]
    logged S001 [web] B/m8 OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=bf0574b9bb5a
## meta refresh to a malformed URL: rc=1 log=[]
      File "/usr/local/lib/python3.13/urllib/parse.py", line 516, in urlsplit /     raise ValueError("Invalid IPv6 URL") / ValueError: Invalid IPv6 URL
## moved, archive holds the asked page: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/n1')]
    logged S001 [web] B/n1 OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=cb11dfe7fb80
```

### W-C5  rc=0  1.62s  sha256=e03f3ec732291a15  chain=f8bb5cdc4e03
`python3 -I t/arch.py wt/gearmodkit/kit/tools/gmk.py`  (cwd `/home/claude/scratchV`)
```
    logged S001 [web] B/m3 OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=bc54dff84a29
## meta refresh of itself with url: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/m4')]
    logged S001 [web] B/m4 OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=d06a2d22ab59
## meta refresh of itself, &amp;: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/m5?a=1&b=2')]
    logged S001 [web] B/m5?a=1&b=2 OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=0b8c45625b86
## meta refresh in a comment: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/m6')]
    logged S001 [web] B/m6 OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=429dc36d7ea6
## HTTP Refresh header: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/m7')]
    logged S001 [web] B/m7 OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=83358da1ff41
## JS location, long body: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/m8')]
    logged S001 [web] B/m8 OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=bf0574b9bb5a
## meta refresh to a malformed URL: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/m9')]
    logged S001 [web] B/m9 OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=7a089ad27b8c
## moved, archive holds the asked page: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/n1')]
    logged S001 [web] B/n1 OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=cb11dfe7fb80
```

### W-B1  rc=1  94.31s  sha256=3f31531b5cf03a10  chain=8427ae27b460
`python3 -I t/hph_attack2.py wn/gearmodkit/kit`  (cwd `/home/claude/scratchV`)
```
DIFF #43 hph rc 101 (Rust panic), no output: gate rc=0 want=? | 
DIFF #44 hph rc 101 after a complete good report: gate rc=0 want=? | 
Traceback (most recent call last):
  File "/home/claude/scratchV/t/hph_attack2.py", line 89, in <module>
    raw('SIGTRAP -5','?',lambda f:f(REAL,HPH=sh('p5',"kill -5 $$")))
    ~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/claude/scratchV/t/hph_attack2.py", line 72, in raw
    t=text(tool); S=P+'/evidence/superseded/x.txt'; os.makedirs(os.path.dirname(S),exist_ok=True); open(S,'w').write(t); open(P+'/evidence/hph.txt','w').write(tool(REAL))
  File "/home/claude/scratchV/t/hph_attack2.py", line 89, in <lambda>
    raw('SIGTRAP -5','?',lambda f:f(REAL,HPH=sh('p5',"kill -5 $$")))
                                             ~~^^^^^^^^^^^^^^^^^^^
  File "/home/claude/scratchV/t/hph_attack2.py", line 8, in sh
    def sh(name,s): p=T+'/'+name; open(p,'w').write('#!/bin/sh\n'+s+'\n'); os.chmod(p,0o755); return p
                                  ~~~~^^^^^^^
IsADirectoryError: [Errno 21] Is a directory: '/home/claude/scratchV/tmpr0bbriq8/p5'
```

### X-S1  rc=0  2.25s  sha256=9e01903cdf3ebef9  chain=1a42b19292b2
`bash t/slim.sh`  (cwd `/home/claude/scratchV`)
```
=== slimN
README.md SKILL.md VDL_COMP_DSP_Base_1_0_4 VDL_SAT_DSP_Base_1_0_0 fixtures hooks kit skills CHECK_RESULTS.json CMakeLists.txt COMP_BASE.bat FILES_SHA256.json HANDOFF_COMP.md README.md UPSTREAM_SOURCE.json VERIFICATION.json VERSION run.py source start_here.md tools 
FAIL VDL DSP base not found at /home/claude/scratchV/slimN/x/gear-mod-kit/VDL_DSP_Base_2_0_0
init rc 1

FAIL dk bridge: Params.h, Transport.h not found in dsp/source; --outdir must be the dsp/ folder of a project made by `gmk.py init <dir> --comp-base`
bridge rc 1
--- wrapper_check.py
FAIL no CMakeLists.txt in dsp
rc 2
--- release gate, wrapper line
--- cmake configure
cmake rc 1
CMake Error: The source directory "/home/claude/scratchV/slimN/x/proj/dsp" does not exist.
Specify --help for usage, or press the help button on the CMake GUI.
```

### X-B1  rc=0  85.87s  sha256=a13e5f01fdc7d279  chain=e801b8c94b5b
`python3 -I t/hph_attack2.py wz/gearmodkit/kit`  (cwd `/home/claude/scratchV`)
```
ok   #38 hph bad, whole, then a clean report: gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/x.txt was made on the plugin that ships (block-size difference 1.04e0 (limit 0.0001; the [PASS] of hph does not judge it)): superseded/ is for older builds; fix th
ok   #39 hph clean, then bad: gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/x.txt was made on the plugin that ships (block-size difference 1.04e0 (limit 0.0001; the [PASS] of hph does not judge it)): superseded/ is for older builds; fix th
DIFF #40 output ends right after the bad number, whole line: gate rc=0 want=BLOCK | 
DIFF #41 same, delta 1.04 and then hph was killed (rc -15): gate rc=0 want=BLOCK | 
ok   #42 killed by -15 after delta 1.04 and more lines: gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/x.txt was made on the plugin that ships (block-size difference 1.04e0 (limit 0.0001; the [PASS] of hph does not judge it)): superseded/ is for older builds; fix th
DIFF #43 hph rc 101 (Rust panic), no output: gate rc=0 want=? | 
DIFF #44 hph rc 101 after a complete good report: gate rc=0 want=? | 
DIFF #45 SIGTRAP -5: gate rc=0 want=? | 
ok   #46 SIGABRT -6: gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/x.txt was made on the plugin that ships (hph ended with rc -6): superseded/ is for older builds; fix the plugin and build again
ok   #47 whole report, delta 1.04, uncounted: gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/x.txt was made on the plugin that ships (block-size difference 1.04e0 (limit 0.0001; the [PASS] of hph does not judge it)): superseded/ is for older builds; fix th
ok   #48 delta NaN: gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/x.txt was made on the plugin that ships (block-size difference NaN (limit 0.0001; the [PASS] of hph does not judge it)): superseded/ is for older builds; fix the p
ok   #49 delta inf: gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/x.txt was made on the plugin that ships (block-size difference inf (limit 0.0001; the [PASS] of hph does not judge it)): superseded/ is for older builds; fix the p
ok   #50 reset 4.8e-1: gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/x.txt was made on the plugin that ships (post-reset difference 4.80e-1 (limit 1e-05; the [PASS] of hph does not judge it)): superseded/ is for older builds; fix th
ok   #51 State row FAIL: gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/x.txt was made on the plugin that ships (hph [FAIL]: State & Determinism): superseded/ is for older builds; fix the plugin and build again
ok   #52 pluginval of its own when the plugin crashes it: gate rc=1 want=BLOCK | superseded  FAIL evidence/superseded/x.txt was made on the plugin that ships (*** FAILED: VALIDATION CRASHED): superseded/ is for older builds; fix the plugin and build again
```

### X-G1  rc=0  125.49s  sha256=45e77ce4939b015a  chain=5266be3bd104
`python3 -I t/lock.py wz/gearmodkit/kit`  (cwd `/home/claude/scratchV`)
```
clean project: gate rc=0
real audit-4b on the buggy DSP rc 1 | ['# dsp sha256 source/DspCore.h=a8876645 source/ModelData.h=b17c182c spice/models.lib=7913066a', '=> SỬA'] FAIL audit-4b: 4b product differs from 4a Oracle above the ear thresholds (verdict SỬA)

1. DSP mended, the old failing audit-4b (other dsp sha, same netlist) put in superseded/: gate rc=1
     superseded  FAIL tests/superseded/audit4b_first.txt was moved to superseded/ with failing audit-4b verdict (tests/superseded/audit4b_first.txt numeric audit4b abs gain '+1.721' dB exceeds +-0.5 dB)
   with an ACCEPT line: gate rc=1
     ACCEPT      ACCEPT tests/superseded/audit4b_first.txt sha256=c9655a84: made on the DSP before the R5 fix, replaced
     bằng chứng  tests/superseded/audit4b_first.txt  => SỬA
real os-pick --os-list 1 rc 1 | ['=> os-pick: no tested OS reaches the limit; raise the OS, drop --linearize or fix the circuit model (do not ship above the limit)']
real os-pick --os-list 2,4,8 rc 0 | ['=> os-pick: use --os 4 in dk bridge (lowest OS under the masking threshold on these signals; lone test sines not asked, see --strict)']
2. first os-pick (list too short) put in superseded/, as the kit itself says: gate rc=1
     superseded  FAIL tests/superseded/os_pick_first.txt: put away, but it ran on this netlist and says no tested OS reaches the limit
3. audit-diff of an older kit (LAYER 1B SKIPPED) put in superseded/, new one in tests/: gate rc=1
     release     FAIL tests/superseded/audit_diff_old.txt: FR not compared (LAYER 1B SKIPPED, an older kit): run audit-diff again, it now compares the response through transistors, tubes and diodes
```

### X-G2  rc=0  125.91s  sha256=8d21566097e06d9c  chain=8d1c5ef4c5fa
`python3 -I t/lock.py wn/gearmodkit/kit`  (cwd `/home/claude/scratchV`)
```
clean project: gate rc=0
real audit-4b on the buggy DSP rc 1 | ['# dsp sha256 source/DspCore.h=a8876645 source/ModelData.h=b17c182c spice/models.lib=7913066a', '=> SỬA'] FAIL audit-4b: 4b product differs from 4a Oracle above the ear thresholds (verdict SỬA)

1. DSP mended, the old failing audit-4b (other dsp sha, same netlist) put in superseded/: gate rc=0
   with an ACCEPT line: gate rc=1
     ACCEPT      ACCEPT tests/superseded/audit4b_first.txt sha256=b14a99f6: made on the DSP before the R5 fix, replaced
     bằng chứng  tests/superseded/audit4b_first.txt  => SỬA
real os-pick --os-list 1 rc 1 | ['=> os-pick: no tested OS reaches the limit; raise the OS, drop --linearize or fix the circuit model (do not ship above the limit)']
real os-pick --os-list 2,4,8 rc 0 | ['=> os-pick: use --os 4 in dk bridge (lowest OS under the masking threshold on these signals; lone test sines not asked, see --strict)']
2. first os-pick (list too short) put in superseded/, as the kit itself says: gate rc=0
     superseded  tests/superseded/os_pick_first.txt: put away, but it ran on this netlist and says no tested OS reaches the limit
3. audit-diff of an older kit (LAYER 1B SKIPPED) put in superseded/, new one in tests/: gate rc=0
```

### X-A1  rc=0  42.85s  sha256=b8c10ad1eacefb7d  chain=cedd0e44306e
`python3 -I t/cmp.py wz/gearmodkit/kit -DINNER`  (cwd `/home/claude/scratchV`)
```
mixer16 rc 0 mid-range hash b1c597fc871fb5b9
pots at ends, against an exact rebuild: worst |dy| 3.83e-15 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
InnerSteps off: 0 samples differ from Model or not finite; on: allocations 0, max |y| 1.14, fails 0 0
mixer16nl rc 0 mid-range hash 833a449986696fe7
pots at ends, against an exact rebuild: worst |dy| 2.74e-12 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
InnerSteps off: 0 samples differ from Model or not finite; on: allocations 0, max |y| 0.936, fails 0 391
rheo9nl rc 0 mid-range hash 90be6ad07fda8cb4
pots at ends, against an exact rebuild: worst |dy| 1.18e-09 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
InnerSteps off: 0 samples differ from Model or not finite; on: allocations 0, max |y| 0.502, fails 0 0
laddernl32 rc 0 mid-range hash 429925ff1b2f7c93
pots at ends, against an exact rebuild: worst |dy| 5.02e-13 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
InnerSteps off: 0 samples differ from Model or not finite; on: allocations 0, max |y| 1.52e-17, fails 0 0
grid5M rc 0 mid-range hash 8ee867cf29dfaef0
pots at ends, against an exact rebuild: worst |dy| 1.11e-15 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
InnerSteps off: 0 samples differ from Model or not finite; on: allocations 0, max |y| 0.648, fails 0 0
```

### X-A2  rc=0  39.23s  sha256=2d1ad5648419218b  chain=3ddf8d5df2d0
`python3 -I t/cmp.py wt/gearmodkit/kit`  (cwd `/home/claude/scratchV`)
```
mixer8 rc 0 mid-range hash b9fba0d9fc06e95f
pots at ends, against an exact rebuild: worst |dy| 0.00e+00 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
mixer8nl rc 0 mid-range hash f26db6ff2a998df9
pots at ends, against an exact rebuild: worst |dy| 0.00e+00 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
mixer16 rc 0 mid-range hash b1c597fc871fb5b9
pots at ends, against an exact rebuild: worst |dy| 0.00e+00 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
mixer16nl rc 0 mid-range hash 833a449986696fe7
pots at ends, against an exact rebuild: worst |dy| 0.00e+00 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
rheo9nl rc 0 mid-range hash 90be6ad07fda8cb4
pots at ends, against an exact rebuild: worst |dy| 0.00e+00 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
laddernl32 rc 0 mid-range hash 429925ff1b2f7c93
pots at ends, against an exact rebuild: worst |dy| 0.00e+00 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
grid5M rc 0 mid-range hash 8ee867cf29dfaef0
pots at ends, against an exact rebuild: worst |dy| 0.00e+00 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
```

### X-A3  rc=0  5.46s  sha256=751df222851d507f  chain=1fb97fde3257
`bash t/sing.sh wz`  (cwd `/home/claude/scratchV`)
```
syn_dk.h: 1 configs, pot groups ['P1', 'P2'] -> o
volume 5M, session opened at 0.0000, moved to 0.6: before 0.000000 after setPotsRt 0.535714 fresh build 0.535714 fails=0 ok
volume 5M, session opened at 0.0001, moved to 0.6: before 0.000100 after setPotsRt 0.535714 fresh build 0.535714 fails=0 ok
volume 5M, session opened at 0.0010, moved to 0.6: before 0.001000 after setPotsRt 0.535714 fresh build 0.535714 fails=0 ok
volume 5M, session opened at 0.5000, moved to 0.6: before 0.444444 after setPotsRt 0.535714 fresh build 0.535714 fails=0 ok
volume 5M, session opened at 1.0000, moved to 0.6: before 1.000000 after setPotsRt 0.535714 fresh build 0.535714 fails=0 ok
```

### X-A4  rc=0  5.26s  sha256=008f7f75f66e0620  chain=a29d29bea69a
`bash t/sing2.sh wz`  (cwd `/home/claude/scratchV`)
```
syn_dk.h: 1 configs, pot groups ['P1', 'P2'] -> o
smoothed as dk bridge does, 5M volume from 0 to 0.6: output 0.535714, fresh build 0.535714 (-0.0 dB) ok
smoothed as dk bridge does, 5M volume from 1 to 0.6: output 0.535714, fresh build 0.535714 (0.0 dB) ok
```

### X-T1  rc=0  2.87s  sha256=88e530eafaa1b589  chain=8a8226bfb891
`python3 -I -B t/strip.py`  (cwd `/home/claude/scratchV`)
```
same 194 VDL_SAT_DSP_Base_1_0_0/source/ModelData.h
same 21 VDL_SAT_DSP_Base_1_0_0/source/Compensation.h
same 306 VDL_SAT_DSP_Base_1_0_0/source/PluginProcessor.h
same 686 VDL_SAT_DSP_Base_1_0_0/source/PluginProcessor.cpp
--- synthetic
same      url in string 
same      digit sep 
DIFFERENT raw string blank line and trailing space ('const char* a = R"(x  \n\n// no comment\ny)";', 'const char* a = R"(x\n// no comment\ny)";')
DIFFERENT macro continued into a comment line ('int b = 1 + 2; int c; ', 'int c; ')
DIFFERENT block comment over two lines in a macro ('int b = 5; ', ' 5 int b = ; ')
same      char literal after hex letter 
same      comment ends with backslash 
same      line sep U+2028 in a string 
same      form feed 
DIFFERENT __LINE__ ('int a = 4; ', 'int a = 1; ')
```

### X-T2  rc=0  39.49s  sha256=bf09f3fa65e4ebc3  chain=9df1da4338cf
`python3 -I -B t/cmp.py slimN/x/gear-mod-kit/kit`  (cwd `/home/claude/scratchV`)
```
mixer8 rc 0 mid-range hash b9fba0d9fc06e95f
pots at ends, against an exact rebuild: worst |dy| 2.05e-15 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
mixer8nl rc 0 mid-range hash f26db6ff2a998df9
pots at ends, against an exact rebuild: worst |dy| 1.77e-11 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
mixer16 rc 0 mid-range hash b1c597fc871fb5b9
pots at ends, against an exact rebuild: worst |dy| 3.83e-15 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
mixer16nl rc 0 mid-range hash 833a449986696fe7
pots at ends, against an exact rebuild: worst |dy| 2.74e-12 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
rheo9nl rc 0 mid-range hash 90be6ad07fda8cb4
pots at ends, against an exact rebuild: worst |dy| 1.18e-09 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
laddernl32 rc 0 mid-range hash 429925ff1b2f7c93
pots at ends, against an exact rebuild: worst |dy| 5.02e-13 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
grid5M rc 0 mid-range hash 8ee867cf29dfaef0
pots at ends, against an exact rebuild: worst |dy| 1.11e-15 worst |d op point| 0.00e+00 worst idle drift 0.00e+00
```

### X-C1  rc=0  3.18s  sha256=95c650a1b338aabe  chain=3a4a9e0d5d2f
`python3 -I t/src_attack_f_z.py wz/gearmodkit/kit/tools/gmk.py`  (cwd `/home/claude/scratchV`)
```
    MOVED B/zxl: sent on to B/other / NOT logged. If that is the page you want: `gmk.py sources fetch web B/other --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## malformed Location: rc=2 log=[('BLOCKED', '-', 'B/zxm')]
    logged S001 [web] B/zxm BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=365ca94e5b4b / BLOCKED B/zxm: direct:0:0B wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web B/zxm --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## ftp Location: rc=2 log=[('BLOCKED', '-', 'B/zxn')]
    logged S001 [web] B/zxn BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=b6ba85c43593 / BLOCKED B/zxn: direct:0:0B wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web B/zxn --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## odd percent Location: rc=2 log=[]
    MOVED B/zxo: sent on to B/a%ZZ%FF%20b / NOT logged. If that is the page you want: `gmk.py sources fetch web B/a%ZZ%FF%20b --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## query added: rc=2 log=[]
    MOVED B/zxp: sent on to B/zxp?x=1 / NOT logged. If that is the page you want: `gmk.py sources fetch web 'B/zxp?x=1' --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## uppercase scheme: rc=2 log=[('BLOCKED', '-', 'BHTTP://127.0.0.1:18431/plain')]
    logged S001 [web] BHTTP://127.0.0.1:18431/plain BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=fbae41c86f31 / BLOCKED BHTTP://127.0.0.1:18431/plain: direct:0:0B wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web BHTTP://127.0.0.1:18431/plain --text FILE [--shot PNG] --quote "verbat
## redirect loop: rc=2 log=[('BLOCKED', '-', 'B/loop')]
    logged S001 [web] B/loop BLOCKED - tool=kit-fetch evidence=sources/ev/S001.txt sha=9bf1e7ca8805 / BLOCKED B/loop: direct:302:0B:sent on to  wayback:404:0B / NEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach web B/loop --text FILE [--shot PNG] --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## ask new URL named in message: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/other')]
    logged S001 [web] B/other OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=49e71e3a5f8a
```

### X-C2  rc=0  1.12s  sha256=75b2ee13cc5c32e9  chain=649fa4899548
`python3 -I t/arch.py wz/gearmodkit/kit/tools/gmk.py`  (cwd `/home/claude/scratchV`)
```
    logged S001 [web] B/m3 OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=bc54dff84a29
## meta refresh of itself with url: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/m4')]
    logged S001 [web] B/m4 OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=d06a2d22ab59
## meta refresh of itself, &amp;: rc=2 log=[]
    MOVED B/m5?a=1&b=2: sent on to B/m5?a=1&amp;b=2 / NOT logged. If that is the page you want: `gmk.py sources fetch web 'B/m5?a=1&amp;b=2' --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## meta refresh in a comment: rc=2 log=[]
    MOVED B/m6: sent on to B/other / NOT logged. If that is the page you want: `gmk.py sources fetch web B/other --quote "verbatim line" --root /home/claude/scratchV/fix_t/p`
## HTTP Refresh header: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/m7')]
    logged S001 [web] B/m7 OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=83358da1ff41
## JS location, long body: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/m8')]
    logged S001 [web] B/m8 OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=bf0574b9bb5a
## meta refresh to a malformed URL: rc=1 log=[]
      File "/usr/local/lib/python3.13/urllib/parse.py", line 516, in urlsplit /     raise ValueError("Invalid IPv6 URL") / ValueError: Invalid IPv6 URL
## moved, archive holds the asked page: rc=0 log=[('OPENED', 'NOT_FOUND', 'B/n1')]
    logged S001 [web] B/n1 OPENED NOT_FOUND tool=kit-fetch evidence=sources/ev/S001.txt sha=cb11dfe7fb80
```

### X-M1  rc=0  12.04s  sha256=364118b4ece03109  chain=fbf9c4d93ab5
`bash t/misc.sh`  (cwd `/home/claude/scratchV`)
```
    raise ValueError(f'FAIL invalid GMK_TIMEOUT value: {env!r} (must be a finite number > 0 and <= {MAX_TIMEOUT:g})')
ValueError: FAIL invalid GMK_TIMEOUT value: '90000' (must be a finite number > 0 and <= 86400)
== NOT RUN claims
- claim, no probe: capability  0 claim line(s): PASS|=> PASS|
- claim in a fence: capability  0 claim line(s): PASS|=> PASS|
- claim with ./evidence probe: capability  0 claim line(s): PASS|=> PASS|
- claim with evidence probe: capability  0 claim line(s): PASS|=> PASS|
t/misc.sh: line 3: printf: -1: invalid option
printf: usage: printf [-v var] format [arguments]
t/misc.sh: line 7: printf: - : invalid option
printf: usage: printf [-v var] format [arguments]
t/misc.sh: line 7: printf: - : invalid option
printf: usage: printf [-v var] format [arguments]
t/misc.sh: line 7: printf: - : invalid option
printf: usage: printf [-v var] format [arguments]
```

### X-M2  rc=0  11.86s  sha256=82894862c180c362  chain=239c9af085f9
`bash t/misc.sh`  (cwd `/home/claude/scratchV`)
```
== bad GMK_TIMEOUT
- abc
    raise ValueError(f'FAIL invalid GMK_TIMEOUT value: {env!r} (must be a finite number > 0 and <= {MAX_TIMEOUT:g})')
ValueError: FAIL invalid GMK_TIMEOUT value: 'abc' (must be a finite number > 0 and <= 86400)
- 0
    raise ValueError(f'FAIL invalid GMK_TIMEOUT value: {env!r} (must be a finite number > 0 and <= {MAX_TIMEOUT:g})')
ValueError: FAIL invalid GMK_TIMEOUT value: '0' (must be a finite number > 0 and <= 86400)
- 90000
    raise ValueError(f'FAIL invalid GMK_TIMEOUT value: {env!r} (must be a finite number > 0 and <= {MAX_TIMEOUT:g})')
ValueError: FAIL invalid GMK_TIMEOUT value: '90000' (must be a finite number > 0 and <= 86400)
== NOT RUN claims
- claim, no probe: capability  1 claim line(s): FAIL DECISIONS.md:35: claim without probe citation: - pluginval NOT RUN|=> FAIL (1)|
- claim in a fence: capability  0 claim line(s): PASS|=> PASS|
- claim with ./evidence probe: capability  1 claim line(s): FAIL DECISIONS.md:35: invalid probe path: ./evidence/probe_2026-12-26.txt|=> FAIL (1)|
- claim with evidence probe: capability  1 claim line(s): PASS|=> PASS|
```

### X-M3  rc=0  16.29s  sha256=ae3de74d49fa0380  chain=370292eb86ef
`bash t/misc_n.sh`  (cwd `/home/claude/scratchV`)
```
== bad GMK_TIMEOUT
- abc
freeze      CHƯA CHẠY: check --release chỉ đọc chữ; trọng tài phát hành là `gmk.py freeze --root .` (chạy lại `# cmd`, so kết quả mới)
=> PASS
- 0
freeze      CHƯA CHẠY: check --release chỉ đọc chữ; trọng tài phát hành là `gmk.py freeze --root .` (chạy lại `# cmd`, so kết quả mới)
=> PASS
- 90000
freeze      CHƯA CHẠY: check --release chỉ đọc chữ; trọng tài phát hành là `gmk.py freeze --root .` (chạy lại `# cmd`, so kết quả mới)
=> PASS
== NOT RUN claims
- claim, no probe: capability  1 claim line(s): FAIL DECISIONS.md:35: claim without probe citation: - pluginval NOT RUN|=> FAIL (1)|
- claim in a fence: capability  1 claim line(s): FAIL DECISIONS.md:36: claim without probe citation: - pluginval NOT RUN|=> FAIL (1)|
- claim with ./evidence probe: capability  1 claim line(s): PASS|=> PASS|
- claim with evidence probe: capability  1 claim line(s): PASS|=> PASS|
```

### X-M4  rc=0  0.38s  sha256=e66216a7cd2f5320  chain=25cc0c4f7285
`bash t/rail.sh`  (cwd `/home/claude/scratchV`)
```
== wn: dk op reads the rail +24V from the map
+24V,2.400000e+01
OUT,1.200000e+01
-- check_sync
netlist c.net sha256 1577ad7b
PASS 3 constants checked, 0 shadow, 0 mismatch
rc 0
== wz: dk op reads the rail +24V from the map
+24V,2.400000e+01
OUT,1.200000e+01
-- check_sync
FAIL sync_map map.tsv: invalid identifier '+24V'
rc 1
```

### X-L1  rc=0  1.45s  sha256=9b663894ecfc3902  chain=5fc1bd9a6fb8
`python3 -I -B t/last.py`  (cwd `/home/claude/scratchV`)
```
fence in a list item, 5 spaces -> []
quoted fence -> []
plain -> []
tilde -> []
grep rc 0 logged S001 [repo] grep:Testgear FOUND evidence=sources/ev/S001.txt sha=a005a4a42247

6 classes refused twice (404), repo by grep, 0 page opened: audit rc 0 sources audit PASS: 13 row(s), 0 problem(s)

```

### X-V1  rc=0  5.49s  sha256=8fc0530998ef53dc  chain=6c49ca5ff2d6
`bash t/vca.sh`  (cwd `/home/claude/scratchV`)
```
    f0, f1, n = opt['--f'].split(':'); f0, f1, n = float(f0), min(float(f1), 0.499 * fs), int(n)
    ^^^^^^^^^
ValueError: not enough values to unpack (expected 3, got 1)
nonlinear core small signal at 1 kHz -7.8843 dB
```

### X-V2  rc=0  5.81s  sha256=66ba356d58d7ed0b  chain=8914020ba090
`bash t/vca.sh`  (cwd `/home/claude/scratchV`)
```
f_hz,db,deg
1000,-7.884340,-32.1511
1001,-7.886802,-32.1769
nonlinear core small signal at 1 kHz -7.8843 dB
```

### X-N1  rc=0  302.02s  sha256=2bcd5cd7cce62949  chain=7275b79f6502
`python3 -I t/mut3.py base E1 E2 E3 E4 F1 F2 F3 F4`  (cwd `/home/claude/scratchV`)
```
BASE base: test_a2_timeout_hardening rc=1 0s FAILED (errors=1) | test_bundle3_vca_hardening rc=0 0s  | test_bundle3b_freeze_wrapper rc=0 40s  | test_w8_v4_fixes rc=0 1s  | test_w10_slot1_phase20 rc=1 0s FAILED (errors=1) | test_w12_hardening rc=0 1s  | test_inner_steps rc=0 27s  | test_selftest_contract rc=1 1s FAIL: test_no_bare_unittest_main_in_kit_tests (__main__.TestSelftestContract.test_no_bare_unittest_main_in_kit ; AssertionError: Lists differ: ['test_a2_timeout_hardening.py:105', 'test_w10_slot1_phase20.py:208'] != [] ; FAIL: tes | test_slim_portable rc=0 6s  | test_sources_fetch rc=0 4s  | test_gate_integrity rc=0 56s 
SURVIVED E1 archive step not compared: 
KILLED E2 meta refresh ignored: test_sources_fetch rc=1 4s FAIL: 3b /meta-old sends on to another page: rc 2, no row, the command for the new URL
KILLED E3 browser step not compared: test_sources_fetch rc=1 4s FAIL: 3b in the browser step too
SURVIVED E4 archive prefix not taken off: 
KILLED F1 superseded audit-4b not read: test_w8_v4_fixes rc=1 1s FAIL B5a_b5b_superseded_blocking: B5a audit4b_5k.txt did not block: hits=[] lines=[('FAIL evidence/superseded/ | test_gate_integrity rc=1 54s FAIL:
KILLED F2 wrapper: hidden .h not seen: test_a2_timeout_hardening rc=1 0s FAILED (errors=1) | test_bundle3b_freeze_wrapper rc=1 42s FAILED tests/test_bundle3b_freeze_wrapper.py::test_wrapper_gate_w2_loose_shadow_bak_and_dot_files | test_w10_slot1_phase20 rc=1 0s FAILED (errors=1)
KILLED F3 probe outside the project: test_a2_timeout_hardening rc=1 0s FAILED (errors=1) | test_w10_slot1_phase20 rc=1 0s FAILED (errors=1) | test_w12_hardening rc=1 1s FAIL: test_c_symlinked_probe_outside_root_rejected (__main__.TestHighBypassBCapAudit.test_c_symlinked_probe_ou ; AssertionError: [] is not true : Expected symlink outside root to be rejected, got bad=[] ; FAILED (failures=1)
KILLED F4 all-blocked rule off: test_w8_v4_fixes rc=1 1s FAIL B3a_all_classes_blocked: B3a: all 7 classes BLOCKED returned PASS (n=14, bad=[])
```

### X-N2  rc=0  621.11s  sha256=b4962bcc4e8a34aa  chain=4f6bf38b554e
`python3 -I t/mut3.py D1 D2 D3 D4 G1 G2 G3`  (cwd `/home/claude/scratchV`)
```
KILLED D1 anchor not moved off the ends: test_d4_rt_pot_ydc rc=1 62s AssertionError: 5M pot 0.000 -> 0.6: setPotsRt 0.000000 fresh 0.535714 FAIL
KILLED D2 no way back to the real pots: test_d4_rt_pot_ydc rc=1 57s AssertionError: 5M pot 0.000 -> 0.6: setPotsRt 0.535714 fresh 0.535714 ok
SURVIVED D3 fails not counted: 
KILLED D4 no check in partition: test_d4_rt_pot_ydc rc=1 50s AssertionError:   cut N16: loaded by a copy of its downstream input network (P17 R_OUT C1; |Zin 1k| 9758.68 oh
KILLED G1 FAILED of the whole file not read: test_hph_validator rc=1 127s FAIL  superseded/pluginval.txt FAILs on the plugin that ships: rc 1, named :: utation score: 20/20 ; FAIL  pluginval under another name: still found, rc 1 :: utate PASS Mutation score: 20/20 ; FAIL  pluginval FAILED behind a passi
KILLED G2 crash rc list: test_hph_validator rc=1 127s FAIL  crash: a measured failure, rc 1 :: tate PASS Mutation score: 20/20 ; FAIL  crash without compares line: a measured failure, rc 1 :: tate PASS Mutation score: 20/20
KILLED G3 last line kept: test_hph_validator rc=1 136s FAIL  cut inside a number, as hph_check.py writes it: not blocked :: xt (=> PASS)
```

### X-R1  rc=0  52.17s  sha256=96913f63053a27e1  chain=5f8be1111022
`bash t/red.sh`  (cwd `/home/claude/scratchV`)
```
tests/test_bundle3b_freeze_wrapper.py::test_attack_c_env_var_bypass_freeze PASSED [100%]

============================== 5 passed in 49.71s ==============================
rc 0
== who runs them
193:    """P0 of v1.0: one transformer + op-amp model in ac --map and spice ac; glob --set in ac; plugin.json = VERSION."""
211:    ok('ac glob --set SW?=HI closes SWA (same matcher as spice)', any(e[1] == 'SWA' for e in el))
1036:        sys.path.insert(0, os.path.join(KIT, 'tests')); from s1_ready import s1_ready; s1_ready(P, 'netlist/CE_R1.net')      # the five checks of S1/S3 (tests/test_s1_evidence.py)
1200:            kms = j('kit_mut_step'); shutil.copytree(KIT, kms, ignore=shutil.ignore_patterns('sources', 'tests', '__pycache__'))
1210:            kmut = j('kit_mut'); shutil.copytree(KIT, kmut, ignore=shutil.ignore_patterns('sources', 'tests', '__pycache__'))
1228:            k36 = j('kit_l36'); shutil.copytree(KIT, k36, ignore=shutil.ignore_patterns('sources', 'tests', '__pycache__'))
1289:    """Chạy mọi file kit/tests/test_*.py (auto-discovered, chạy song song mặc định; --serial để chạy tuần tự). -> failures."""
1296:    tdir = os.path.join(KIT, 'tests')
1297:    discovered = sorted(p.name for p in Path(tdir).glob('test_*.py')) if os.path.isdir(tdir) else []
1298:    ok('auto-discovery found kit/tests/test_*.py', len(discovered) > 0, f'tdir={tdir}')
```

### X-R2  rc=0  7.65s  sha256=074a08cd420d3463  chain=c651f7d76792
`bash t/pt.sh`  (cwd `/home/claude/scratchV`)
```
        with patch('gmk.dk.dk_setup', side_effect=SystemExit('boom')):
>           with pytest.raises(SystemExit):
                 ^^^^^^^^^^^^^^^^^^^^^^^^^
E           Failed: DID NOT RAISE SystemExit

tests/test_bundle3_vca_hardening.py:238: Failed
=========================== short test summary info ============================
FAILED tests/test_bundle3_vca_hardening.py::test_ospick_onset_does_not_swallow_system_exit
1 failed, 10 passed in 5.09s
  FAIL fake
freeze      FAIL check --release does not pass: nothing was re-run (--all re-runs the evidence anyway)
=> NOT FROZEN (1)
Ran 9 tests in 1.453s

OK
```
