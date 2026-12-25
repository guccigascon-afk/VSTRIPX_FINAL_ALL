#!/usr/bin/env python3
"""Tests for kit/tools/extra/s1_check.py (H4: ignored key normalization & required CSV header validation; op-compare: a typed rail is no test point)."""
import os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
S1_CHECK = os.path.join(KIT, 'tools', 'extra', 's1_check.py')


def run_s1(*args):
    return subprocess.run(
        [sys.executable, '-X', 'utf8', '-I', S1_CHECK, *args],
        capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60,
    )


def main():
    fails = []

    def chk(name, ok, extra=''):
        if not ok:
            fails.append(f'{name}: {extra}' if extra else name)

    with tempfile.TemporaryDirectory(prefix='gmk_s1_check_') as td:
        # 1. H4a: 1 ignored ref appears in BOM with board=MAIN and in netlist without board prefix -> ignored=1
        net = os.path.join(td, 't.net')
        open(net, 'w', encoding='utf-8').write(
            'R1 R 10k 1=IN 2=OUT\n'
            'J1 EDGE IO 1=IN 2=OUT\n'
        )
        bom = os.path.join(td, 'bom.csv')
        open(bom, 'w', encoding='utf-8').write(
            'board,refs,value\n'
            'MAIN,R1,10k\n'
            'MAIN,J1,IO\n'
        )
        r = run_s1('bom-diff', net, bom, '--board', 'MAIN', '--ignore', 'J1')
        out = r.stdout + r.stderr
        chk('H4a ignored key normalized (ignored=1)',
            r.returncode == 0 and 'ignored=1' in out,
            f'rc={r.returncode} out={out!r}')

        # 2. H4b: missing required CSV header columns (no refs/ref) -> non-zero exit with clear error
        bom_noref = os.path.join(td, 'bom_noref.csv')
        open(bom_noref, 'w', encoding='utf-8').write(
            'part_name,value\n'
            'R1,10k\n'
        )
        r2 = run_s1('bom-diff', net, bom_noref)
        out2 = r2.stdout + r2.stderr
        chk('H4b missing refs/ref column exits non-zero with clear error',
            r2.returncode != 0 and 'missing' in out2.lower() and ('ref' in out2.lower()),
            f'rc={r2.returncode} out={out2!r}')

        # 3. H4c: missing required CSV value column -> non-zero exit with clear error
        bom_noval = os.path.join(td, 'bom_noval.csv')
        open(bom_noval, 'w', encoding='utf-8').write(
            'refs,description\n'
            'R1,resistor\n'
        )
        r3 = run_s1('bom-diff', net, bom_noval)
        out3 = r3.stdout + r3.stderr
        chk('H4c missing value column exits non-zero with clear error',
            r3.returncode != 0 and 'missing' in out3.lower() and 'value' in out3.lower(),
            f'rc={r3.returncode} out={out3!r}')

        # 4. op-compare: a test point on a rail the user typed into the map compares the typed number with itself -> FIXTURE, never counted
        rnet = os.path.join(td, 'r.net'); rmap = os.path.join(td, 'map.tsv')
        open(rnet, 'w', encoding='utf-8').write('.section MAIN 1\nR1 R 10k 1=VCC 2=BIAS\nR2 R 10k 1=BIAS 2=0V\n')
        open(rmap, 'w', encoding='utf-8').write('VCC\t-\trail typed by the user\tUNVERIFIED\t30\n')
        only = 'FAIL op-compare: every test point is a rail you typed in, nothing was compared'
        for mode in ('dk', 'spice') if shutil.which('ngspice') else ('dk',):
            for name, pts, rc, want, no in (
                ('only the typed rail', 'VCC\t30', 1, (only, 'FIXTURE VCC'), ('PASS',)),
                ('rail to ground as a pair', 'VCC-0V\t30', 1, (only, 'FIXTURE VCC-0V'), ('PASS',)),
                ('rail + a real point: only the real one counts', 'VCC\t30\nBIAS\t15', 0, ('FIXTURE VCC', 'PASS BIAS', '1/1 test points within tolerance'), ('2/2', 'PASS VCC')),
                ('drop across a resistor on the rail is a real point', 'VCC-BIAS\t15', 0, ('PASS VCC-BIAS', '1/1'), ('FIXTURE',)),
                ('a wrong real point is not hidden by a good rail', 'VCC\t30\nBIAS\t12', 1, ('FAIL BIAS', '1/1 test points out of tolerance'), ()),
                ('a node against itself is always 0 V', 'BIAS\t15\nBIAS-BIAS\t0', 1, ('BIAS-BIAS', 'one node against itself'), ('PASS',)),
                ('typed rail contradicts the test guide', 'VCC\t24\nBIAS\t15', 1, ('FAIL VCC', 'the rail you typed'), ()),
            ):
                tp = os.path.join(td, 'tp.tsv'); open(tp, 'w', encoding='utf-8').write('node\texpected_v\n' + pts + '\n')
                r = run_s1('op-compare', rnet, tp, '--mode', mode, '--map', rmap); o = r.stdout + r.stderr
                chk(f'op-compare {mode}: {name}', r.returncode == rc and all(w in o for w in want) and not any(w in o for w in no), f'rc={r.returncode} out={o!r}')
        if not shutil.which('ngspice'): print('op-compare --mode spice: NOT RUN (no ngspice)')

        # 5. bom-diff --ignore-file (G13): `REF[-REF] <reason>` for parts outside the modelled part of the machine; each line needs a reason and may not name a modelled part
        inet = os.path.join(td, 'i.net'); ibom = os.path.join(td, 'i.csv'); ign = os.path.join(td, 'scope.tsv')
        open(inet, 'w', encoding='utf-8').write('.section MAIN 1\nR1 R 10k 1=IN 2=OUT\nV1a TRIODE 12AX7 P=OUT G=IN K=0V\n')
        open(ibom, 'w', encoding='utf-8').write('board,refs,value\nMAIN,R1,10k\nMAIN,V1,12AX7\nMAIN,C20 C21 C22,100n\nMAIN,RLY1,24V\nMAIN,D1A,1N4148\n')
        for name, body, rc, want in (
            ('a list of refs is no reason', 'C20-C22 supply\nRLY1 D1A\n', 1, ('FAIL scope.tsv line 2', 'no reason')),
            ('comma list on one line, comment and BOM mark', '\ufeff# outside the audio path\nC20-C22,RLY1,D1A\tsupply and logic\n', 0, ('ignored=5',)),
            ('a part neither modelled nor listed still FAILs', 'C20-C22 supply\nRLY1 relay\n', 1, ('D1A: in BOM',)),
            ('all four covered: counted', 'C20-C22\tpower supply\n\nRLY1 relay, logic only\nD1A\tLED\n', 0, ('PASS', 'ignored=5')),
            ('range written C20-22', 'C20-22 power supply\nRLY1 relay\nD1A LED\n', 0, ('ignored=5',)),
            ('board prefix', 'MAIN.C20-C22 power supply\nMAIN.RLY1 relay\nD1A LED\n', 0, ('ignored=5',)),
            ('a line without a reason', 'C20-C22\nRLY1 relay\nD1A LED\n', 1, ('FAIL scope.tsv line 1', 'no reason')),
            ('a ref that is in the netlist', 'C20-C22 power supply\nRLY1 relay\nD1A LED\nR1 too hard\n', 1, ('FAIL', 'R1', 'is in the netlist')),
            ('a range over a netlist ref', 'C20-C22 power supply\nRLY1 relay\nD1A LED\nR1-R3 supply\n', 1, ('R1', 'is in the netlist')),
            ('V1 when the netlist holds V1a', 'C20-C22 power supply\nRLY1 relay\nD1A LED\nV1 heater\n', 1, ('V1', 'is in the netlist')),
            ('not a ref', 'the supply\n', 1, ('FAIL scope.tsv line 1',)),
            ('a backwards range', 'C22-C20 power supply\nRLY1 relay\nD1A LED\n', 1, ('FAIL scope.tsv line 1',)),
        ):
            open(ign, 'w', encoding='utf-8').write(body)
            r = run_s1('bom-diff', inet, ibom, '--ignore-file', ign); o = r.stdout + r.stderr
            chk(f'--ignore-file: {name}', r.returncode == rc and all(w in o for w in want) and 'Traceback' not in o, f'rc={r.returncode} out={o!r}')
        # a second ref behind a blank is no part of the reason: `R1 R2 supply` left R2 unlisted without a word
        lnet = os.path.join(td, 'l.net'); lbom = os.path.join(td, 'l.csv'); open(lnet, 'w', encoding='utf-8').write('.section MAIN 1\nR3 R 1k 1=A 2=B\n'); open(lbom, 'w', encoding='utf-8').write('refs,value\nR3,1k\nR1 R2,10k\n')
        for name, body, rc, want in (
            ('`R1 R2 reason`: FAIL that shows the row to write', 'R1 R2 power supply\n', 1, ('FAIL scope.tsv line 1', '`R1,R2 power supply`')),
            ('a range and a ref behind blanks', 'R1-R2 C5-C7 Q1 power supply\n', 1, ('FAIL scope.tsv line 1', '`R1-R2,C5-C7,Q1 power supply`')),
            ('the row the message shows is accepted', 'R1,R2 power supply\n', 0, ('PASS', 'ignored=2')),
            ('a ref later in the reason is no list', 'R1,R2 gate network of Q7\n', 0, ('PASS', 'ignored=2')),
        ):
            open(ign, 'w', encoding='utf-8').write(body); r = run_s1('bom-diff', lnet, lbom, '--ignore-file', ign); o = r.stdout + r.stderr
            chk(f'--ignore-file: {name}', r.returncode == rc and all(w in o for w in want) and 'Traceback' not in o, f'rc={r.returncode} out={o!r}')
        # rotary switch: one row per contact, SW4<pole><position>, is the one SW4 of the parts list
        rows = ''.join(f'SW4{p}{n} SWITCH 4x6 C=C{p} HI=T{n}\n' for p in 'abcd' for n in (60, 50, 40, 30, 20, 10))
        for name, net_, val, args, rc, want in (
            ('24 rows are one SW4', rows, '4 x 6 pos', (), 0, ('PASS', '0 mismatches')),
            ('another switch in the BOM is seen', rows, '2 x 6 pos', (), 1, ('SW4a60', 'value mismatch')),
            ('a fifth pole is no contact of a 4x6', rows + 'SW4e60 SWITCH 4x6 C=Ce HI=T60\n', '4 x 6 pos', (), 1, ('SW4', '5 poles')),
            ('a seventh position is no contact of a 4x6', rows + 'SW4a70 SWITCH 4x6 C=Ca HI=T70\n', '4 x 6 pos', (), 1, ('SW4', '7 positions')),
            ('SW40 is not a contact of SW4', rows + 'SW40 SWITCH SPST C=X HI=Y\n', '4 x 6 pos', (), 1, ('SW40', 'missing in BOM')),
            ('R4a60 is no rotary switch', 'R4a60 R 1k 1=A 2=B\n', '4 x 6 pos', (), 1, ('R4a60', 'missing in BOM')),
        ):
            open(lnet, 'w', encoding='utf-8').write('.section MAIN 1\nR3 R 1k 1=A 2=B\n' + net_); open(lbom, 'w', encoding='utf-8').write(f'refs,value\nR3,1k\nSW4,{val}\n')
            r = run_s1('bom-diff', lnet, lbom, *args); o = r.stdout + r.stderr; chk(f'rotary: {name}', r.returncode == rc and all(w in o for w in want) and 'Traceback' not in o, f'rc={r.returncode} out={o!r}')
        open(ign, 'w', encoding='utf-8').write('SW4 gain switch\n'); open(lnet, 'w', encoding='utf-8').write('.section MAIN 1\nR3 R 1k 1=A 2=B\n' + rows); r = run_s1('bom-diff', lnet, lbom, '--ignore-file', ign); o = r.stdout + r.stderr; chk('rotary: a modelled switch cannot be ignored', r.returncode == 1 and 'SW4 is in the netlist' in o, o)
        r = run_s1('bom-diff', inet, ibom, '--ignore-file', os.path.join(td, 'none.tsv')); chk('--ignore-file missing -> FAIL', r.returncode == 1 and 'FAIL' in r.stdout + r.stderr and 'none.tsv' in r.stdout + r.stderr, r.stdout + r.stderr)

    if fails:
        print('FAIL:\n' + '\n'.join(fails))
        sys.exit(1)
    print('PASS test_s1_check')


if __name__ == '__main__':
    main()
