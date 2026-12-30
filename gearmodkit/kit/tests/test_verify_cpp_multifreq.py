#!/usr/bin/env python3
"""V1: `dk verify-cpp` judged a partitioned product at ONE frequency (--f, default 1 kHz). A cut whose
Thevenin source is reactive passes at 1 kHz and is wrong at 5/15 kHz (rude_tube T1_SEC-only cut: -70 dB at 1k,
-54...-57 dB at 5k, -35...-40 dB at 15k). verify-cpp must now judge 1k, 5k and 15k in one command, one verdict
per config. Negative control: the reactive-source cut MUST FAIL at 15 kHz; positive control: a resistive cut PASSes."""
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GMK = os.path.join(ROOT, 'tools', 'gmk.py')

MODELS = "* gmk: VERIFIED src=KIT1\n.model 1N4148 D(IS=2.52e-9 N=1.752 RS=0.568)\n"
MAP = "# name\texpr\tsource\tstatus\tvalue\n"
# linear RC stage (Z_out reactive: 10k with 30 pF at MID) -> diode clipper; cut at MID
NET_REACTIVE = ("# reactive-source cut\nR1  R  10k  A=IN B=MID\nC1  C  30p  A=MID B=0V\nR2  R  10k  A=MID B=N2\n"
                "D1  D  1N4148 A=N2 K=0V\nD2  D  1N4148 A=0V K=N2\nR4  R  10k  A=N2 B=OUT\nRL  R  10k  A=OUT B=0V\n")
NET_RESISTIVE = NET_REACTIVE.replace('C1  C  30p  A=MID B=0V\n', '').replace('reactive-source', 'resistive-source')


def run(args, cwd=None):
    return subprocess.run([sys.executable, '-I', GMK] + args, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')


def build(td, tag, net_text):
    d = os.path.join(td, tag); os.makedirs(d)
    net, models, mp, out = (os.path.join(d, n) for n in ('c.net', 'models.lib', 'map.tsv', 'out'))
    with open(net, 'w', encoding='utf-8') as f:
        f.write(net_text)
    with open(models, 'w', encoding='utf-8') as f:
        f.write(MODELS)
    with open(mp, 'w', encoding='utf-8') as f:
        f.write(MAP)
    common = ['--models', models, '--map', mp, '--in', 'IN', '--out', 'OUT', '--gnd', '0V', '--config', 'MAIN=', '--name', 'syn']
    r = run(['dk', 'partition', net, '--cut', 'MID', '--cut-check', 'off', '--os', '2', '--outdir', out] + common)
    assert r.returncode == 0, f'partition {tag} failed:\n{r.stdout}\n{r.stderr}'
    vc = ['dk', 'verify-cpp', net, '--outdir', out, '--fs', '48000', '--os', '2', '--level', '4', '--dur', '0.02', '--bench-sec', '0.05'] + common
    return vc


def main_line(r):
    ls = [l for l in r.stdout.splitlines() if l.startswith('MAIN')]
    assert ls, f'no MAIN line:\n{r.stdout}\n{r.stderr}'
    return ls[0]


def test_reactive_cut_fails_at_15k_and_resistive_passes():
    with tempfile.TemporaryDirectory(prefix='gmk_vcpp_mf_') as td:
        vc = build(td, 'react', NET_REACTIVE)
        # default: 1k, 5k, 15k in one command, one verdict
        r = run(vc)
        ln = main_line(r)
        assert r.returncode != 0, f'reactive-source cut passed verify-cpp (only 1 kHz judged?):\n{r.stdout}\n{r.stderr}'
        assert 'FAIL <= -60' in ln, ln
        m = re.search(r'null@f \[1k (-?[\d.]+), 5k (-?[\d.]+), 15k (-?[\d.]+)\] dB', ln)
        assert m, f'per-frequency null missing on the config line: {ln}'
        n1, n5, n15 = (float(x) for x in m.groups())
        assert n1 <= -60.0 and n15 > -60.0, (n1, n5, n15)                 # 0.16.32 --cut-load on: 5k improved (-50.5 -> -64.4 dB); 15k still FAILs, which is the hole this test guards
        mw = re.search(r'\bnull\s+(-?[\d.]+)\s*dB', ln)                     # the gate validators read the FIRST `null X dB`: it must be the worst one
        assert mw and abs(float(mw.group(1)) - max(n1, n5, n15)) < 0.02, ln
        # the old single-frequency behaviour stays reachable: 1 kHz alone passes (this is the hole)
        r1 = run(vc + ['--null-freqs', '1000'])
        assert r1.returncode == 0, f'1 kHz alone should pass for this cut (it is the hole):\n{r1.stdout}\n{r1.stderr}'
        # positive control: resistive source -> exact cut -> PASS at all three frequencies
        vc2 = build(td, 'resist', NET_RESISTIVE)
        r2 = run(vc2 + ['--json'])
        ln2 = main_line(r2)
        assert r2.returncode == 0, f'resistive cut must pass at 1k/5k/15k:\n{r2.stdout}\n{r2.stderr}'
        m2 = re.search(r'null@f \[1k (-?[\d.]+), 5k (-?[\d.]+), 15k (-?[\d.]+)\] dB', ln2)
        assert m2 and all(float(x) <= -60.0 for x in m2.groups()), ln2
        js = json.loads([l for l in r2.stdout.splitlines() if l.startswith('{')][-1])
        c0 = js['configs'][0]
        assert set(c0['null_by_f_db']) == {'1000', '5000', '15000'}, c0
    print(f'PASS test_reactive_cut_fails_at_15k_and_resistive_passes (reactive 1k/5k/15k = {n1}/{n5}/{n15} dB)')


def test_null_freqs_bad_input():
    with tempfile.TemporaryDirectory(prefix='gmk_vcpp_mf2_') as td:
        vc = build(td, 'bad', NET_RESISTIVE)
        for bad in ('abc', '0', '-5', '1000,,x'):
            r = run(vc + ['--null-freqs', bad])
            assert r.returncode != 0 and 'Traceback' not in (r.stdout + r.stderr), f'--null-freqs {bad!r}: rc={r.returncode}\n{r.stdout}{r.stderr}'
    print('PASS test_null_freqs_bad_input')


if __name__ == '__main__':
    test_reactive_cut_fails_at_15k_and_resistive_passes()
    test_null_freqs_bad_input()
    print('ALL VERIFY-CPP MULTI-FREQUENCY TESTS PASSED')
