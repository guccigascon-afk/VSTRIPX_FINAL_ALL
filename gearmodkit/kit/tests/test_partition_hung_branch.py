#!/usr/bin/env python3
"""V2: `dk partition` dropped, from BOTH stages, every element that hangs on a cut node through a chain that reaches neither the source
nor the output (rude_tube: Zobel C13 + R1 on T1_SEC; R1 vanished, C13 floated). The cut node then lost its load: the cut looked
'reactive-source' (-36 dB linear error, null -35 dB at 15 kHz) although the source is just R+L. Every element must land in a stage.
Negative control: the same circuit WITHOUT the Zobel branch was always transparent."""
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, 'tools')
GMK = os.path.join(TOOLS, 'gmk.py')

MODELS = "* gmk: VERIFIED src=KIT1\n.model 1N4148 D(IS=2.52e-9 N=1.752 RS=0.568)\n"
MAP = "# name\texpr\tsource\tstatus\tvalue\n"
NET = ("# resistive source -> cut node MID with a Zobel branch (CZ + RZ) hung on it -> diode clipper\n"
       "R1  R  1k  A=IN B=MID\nCZ  C  20p  A=MID B=ZM\nRZ  R  1k  A=ZM B=0V\nR2  R  10k  A=MID B=N2\n"
       "D1  D  1N4148 A=N2 K=0V\nD2  D  1N4148 A=0V K=N2\nR4  R  10k  A=N2 B=OUT\nRL  R  10k  A=OUT B=0V\n")


def run(args):
    return subprocess.run([sys.executable, '-I', GMK] + args, capture_output=True, text=True, encoding='utf-8', errors='replace')


def test_every_element_lands_in_a_stage():
    sys.path.insert(0, TOOLS)
    import dk_engine as dk
    from gmk.dk import dk_setup
    with tempfile.TemporaryDirectory(prefix='gmk_hung_') as td:
        net, models, mp = (os.path.join(td, n) for n in ('c.net', 'models.lib', 'map.tsv'))
        with open(net, 'w', encoding='utf-8') as f:
            f.write(NET)
        with open(models, 'w', encoding='utf-8') as f:
            f.write(MODELS)
        with open(mp, 'w', encoding='utf-8') as f:
            f.write(MAP)
        S = dk_setup(net, {'--board': None, '--set': '', '--close': '', '--gnd': '0V', '--map': mp, '--models': models, '--load': '', '--in': 'IN', '--out': 'OUT',
                           '--f': '1000', '--ppc': 'auto', '--rs': '0', '--core': 'on', '--linearize': '', '--fit': ''})
        rails = {v[1] for v in S['vs']} - {'IN'} - {'OUT'}
        up, dn, _, _ = dk.partition_graph(S['el'], S['devs'], ['IN'], ['OUT'], ['MID'], {'0V'}, rails)
        every = {e[1].split(':', 1)[0] for e in S['el']} | {d['ref'] for d in S['devs'] if d['kind'] != 'CORE'}
        lost = sorted(every - up - dn)
        assert not lost, f'elements dropped from BOTH stages by the cut at MID: {lost}'
        assert {'CZ', 'RZ'} <= up, f'the Zobel branch hung on the cut node belongs to stage 1 (the node it loads): up={sorted(up)}'
    print('PASS test_every_element_lands_in_a_stage')


def test_zobel_on_cut_node_is_transparent_at_1k_5k_15k():
    with tempfile.TemporaryDirectory(prefix='gmk_hung2_') as td:
        net, models, mp, out = (os.path.join(td, n) for n in ('c.net', 'models.lib', 'map.tsv', 'out'))
        with open(net, 'w', encoding='utf-8') as f:
            f.write(NET)
        with open(models, 'w', encoding='utf-8') as f:
            f.write(MODELS)
        with open(mp, 'w', encoding='utf-8') as f:
            f.write(MAP)
        common = ['--models', models, '--map', mp, '--in', 'IN', '--out', 'OUT', '--gnd', '0V', '--config', 'MAIN=', '--name', 'syn']
        r = run(['dk', 'partition', net, '--cut', 'MID', '--os', '2', '--outdir', out] + common)          # default --cut-check fail
        assert r.returncode == 0, f'cut with a Zobel on the cut node rejected as not transparent:\n{r.stdout}\n{r.stderr}'
        v = run(['dk', 'verify-cpp', net, '--outdir', out, '--fs', '48000', '--os', '2', '--level', '4', '--dur', '0.02', '--bench-sec', '0.05'] + common)
        m = re.search(r'null@f \[1k (-?[\d.]+), 5k (-?[\d.]+), 15k (-?[\d.]+)\] dB', v.stdout)
        assert v.returncode == 0 and m and all(float(x) <= -60.0 for x in m.groups()), f'verify-cpp rc={v.returncode}\n{v.stdout}\n{v.stderr}'
    print(f'PASS test_zobel_on_cut_node_is_transparent_at_1k_5k_15k ({"/".join(m.groups())} dB)')


if __name__ == '__main__':
    test_every_element_lands_in_a_stage()
    test_zobel_on_cut_node_is_transparent_at_1k_5k_15k()
    print('ALL HUNG-BRANCH PARTITION TESTS PASSED')
