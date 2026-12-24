#!/usr/bin/env python3
"""Tests for kit/tools/extra/s1_check.py (H4: ignored key normalization & required CSV header validation)."""
import os, subprocess, sys, tempfile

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

    if fails:
        print('FAIL:\n' + '\n'.join(fails))
        sys.exit(1)
    print('PASS test_s1_check (3 checks)')


if __name__ == '__main__':
    main()
