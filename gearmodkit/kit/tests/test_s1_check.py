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
                ('typed rail contradicts the test guide', 'VCC\t24\nBIAS\t15', 1, ('FAIL VCC', 'the rail you typed'), ()),
            ):
                tp = os.path.join(td, 'tp.tsv'); open(tp, 'w', encoding='utf-8').write('node\texpected_v\n' + pts + '\n')
                r = run_s1('op-compare', rnet, tp, '--mode', mode, '--map', rmap); o = r.stdout + r.stderr
                chk(f'op-compare {mode}: {name}', r.returncode == rc and all(w in o for w in want) and not any(w in o for w in no), f'rc={r.returncode} out={o!r}')
        if not shutil.which('ngspice'): print('op-compare --mode spice: NOT RUN (no ngspice)')

    if fails:
        print('FAIL:\n' + '\n'.join(fails))
        sys.exit(1)
    print('PASS test_s1_check')


if __name__ == '__main__':
    main()
