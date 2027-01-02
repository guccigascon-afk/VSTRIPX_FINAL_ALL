#!/usr/bin/env python3
"""M-B: `dk partition|bridge --table` fitted and gated each stage table with the knobs FIXED, but the runtime (Model::tblSetup) keeps Newton
for a stage where 2+ live pot groups change the nonlinear part (`nNlGrps > 1`). The bridge printed PASS and embedded a table that never
switched on (rude_tube S3: 3 nonlinear pots, CPU stayed on Newton, silently). Now the emitted stage is prepared in the real runtime with its
live pots; a table the runtime will not use is reported (`runtime keeps Newton`) and dropped. Positive control: a one-pot stage keeps its table."""
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GMK = os.path.join(ROOT, 'tools', 'gmk.py')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_partition_loaded_cut import MODELS, MAP, NET as NET_ONE   # noqa: E402

NET_TWO = NET_ONE.replace("R3  R  2k2  A=W B=N3", "P2  POT 10k HI=W W=N3 LO=0V")


def _part(td, net):
    with open(os.path.join(td, 'c.net'), 'w', encoding='utf-8') as f:
        f.write(net)
    for n, t in (('models.lib', MODELS), ('map.tsv', MAP)):
        with open(os.path.join(td, n), 'w', encoding='utf-8') as f:
            f.write(t)
    p = subprocess.run([sys.executable, '-I', GMK, 'dk', 'partition', 'c.net', '--cut', 'MID', '--os', '2', '--outdir', 'o', '--table', '1,1,64',
                        '--table-fs', '96000', '--models', 'models.lib', '--map', 'map.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V',
                        '--config', 'MAIN=', '--name', 'syn'], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=td)
    assert p.returncode == 0, f'partition rc={p.returncode}\n{p.stdout}\n{p.stderr}'
    with open(os.path.join(td, 'o', 'syn_dk.h'), encoding='utf-8') as f:
        hdr = f.read()
    return p.stdout, hdr.count('{96000.0,')


def test_two_nonlinear_pots_table_reported_and_dropped():
    with tempfile.TemporaryDirectory(prefix='gmk_tlp2_') as td:
        out, n = _part(td, NET_TWO)
        assert re.search(r'--table MAIN_S2: runtime keeps Newton', out), f'unusable table not reported:\n{out}'
        assert n == 0, f'unusable table still embedded ({n})\n{out}'
    print('PASS test_two_nonlinear_pots_table_reported_and_dropped')


def test_one_pot_table_kept():
    with tempfile.TemporaryDirectory(prefix='gmk_tlp1_') as td:
        out, n = _part(td, NET_ONE)
        assert 'runtime keeps Newton' not in out and n == 1, f'one-pot stage lost its table (n={n})\n{out}'
    print('PASS test_one_pot_table_kept')


MOCK = r"""
import runpy, sys
sys.path.insert(0, sys.argv[1])
import gmk.tablegen as tg
_orig = tg._cc
def _cc(cxx, src, exe, inc, extra=()):
    if src.endswith('live.cpp'):
        raise RuntimeError('mock: live-pot harness does not compile')
    return _orig(cxx, src, exe, inc, extra)
tg._cc = _cc
gmk_py = sys.argv[2]; sys.argv = [gmk_py] + sys.argv[3:]
runpy.run_path(gmk_py, run_name='__main__')
"""


def test_live_check_failure_drops_table():
    """Audit D3: when the live-pot check itself cannot run, the table must not ship unverified (it may be one the runtime never uses)."""
    with tempfile.TemporaryDirectory(prefix='gmk_tlp3_') as td:
        with open(os.path.join(td, 'c.net'), 'w', encoding='utf-8') as f:
            f.write(NET_ONE)
        for n, t in (('models.lib', MODELS), ('map.tsv', MAP)):
            with open(os.path.join(td, n), 'w', encoding='utf-8') as f:
                f.write(t)
        p = subprocess.run([sys.executable, '-I', '-c', MOCK, os.path.dirname(GMK), GMK, 'dk', 'partition', 'c.net', '--cut', 'MID', '--os', '2',
                            '--outdir', 'o', '--table', '1,1,64', '--table-fs', '96000', '--models', 'models.lib', '--map', 'map.tsv', '--in', 'IN',
                            '--out', 'OUT', '--gnd', '0V', '--config', 'MAIN=', '--name', 'syn'], capture_output=True, text=True, encoding='utf-8',
                           errors='replace', cwd=td)
        assert p.returncode == 0, f'partition rc={p.returncode}\n{p.stdout}\n{p.stderr}'
        with open(os.path.join(td, 'o', 'syn_dk.h'), encoding='utf-8') as f:
            n = f.read().count('{96000.0,')
        assert 'live-pot check failed' in p.stdout and 'table dropped' in p.stdout and n == 0, f'unverified table shipped (n={n})\n{p.stdout}'
    print('PASS test_live_check_failure_drops_table')


if __name__ == '__main__':
    test_two_nonlinear_pots_table_reported_and_dropped()
    test_one_pot_table_kept()
    test_live_check_failure_drops_table()
    print('ALL TABLE LIVE-POT TESTS PASSED')
