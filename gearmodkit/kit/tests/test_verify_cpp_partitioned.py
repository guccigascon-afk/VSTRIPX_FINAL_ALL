#!/usr/bin/env python3
"""Regression tests for partitioned `dk verify-cpp --outdir` (StageChain), clean outdir,
Newton stats aggregation, and anchor HIL inverted-polarity rejection."""
import math
import os
import re
import subprocess
import sys
import tempfile
import numpy as np
from scipy.io import wavfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GMK = os.path.join(ROOT, 'tools', 'gmk.py')


def run(args, cwd=None):
    return subprocess.run([sys.executable, '-I', GMK] + args, cwd=cwd, capture_output=True, text=True)


def test_verify_cpp_partitioned_stagechain():
    with tempfile.TemporaryDirectory(prefix='gmk_vcpp_part_') as td:
        net = os.path.join(td, 'two_stage.net')
        with open(net, 'w', encoding='utf-8') as f:
            f.write(
                "# Two-stage nonlinear diode clipper split at MID\n"
                "R1  R  1k   A=IN B=N1\n"
                "D1  D  1N4148 A=N1 K=0V\n"
                "D2  D  1N4148 A=0V K=N1\n"
                "R2  R  1k   A=N1 B=MID\n"
                "R3  R  10k  A=MID B=0V\n"
                "R4  R  1k   A=MID B=OUT\n"
                "D3  D  1N4148 A=OUT K=0V\n"
                "D4  D  1N4148 A=0V K=OUT\n"
                "RL  R  10k  A=OUT B=0V\n"
            )
        models = os.path.join(td, 'models.lib')
        with open(models, 'w', encoding='utf-8') as f:
            f.write(
                "* gmk: VERIFIED src=KIT1\n"
                ".model 1N4148 D(IS=2.52e-9 N=1.752 RS=0.568)\n"
            )
        mp = os.path.join(td, 'map.tsv')
        with open(mp, 'w', encoding='utf-8') as f:
            f.write("# name\texpr\tsource\tstatus\tvalue\n")
        outdir = os.path.join(td, 'dsp_out')

        # 1. Partition at MID -> generates partdut_dk.h with empty monolithic arrays and .stages
        r_p = run([
            'dk', 'partition', net, '--cut', 'MID', '--models', models, '--map', mp,
            '--in', 'IN', '--out', 'OUT', '--gnd', '0V',
            '--config', 'MAIN=', '--name', 'partdut', '--outdir', outdir,
        ])
        assert r_p.returncode == 0, f'dk partition failed:\n{r_p.stdout}\n{r_p.stderr}'
        hdr = os.path.join(outdir, 'partdut_dk.h')
        assert os.path.isfile(hdr), 'partdut_dk.h missing'
        with open(hdr, encoding='utf-8') as f:
            assert 'dk partition' in f.readline()
        before_files = sorted(os.listdir(outdir))

        # 2. Verify-cpp --outdir must use gmkdk::StageChain, report real Newton iters (> 0), and not pollute outdir
        r_v = run([
            'dk', 'verify-cpp', net, '--models', models, '--map', mp,
            '--config', 'MAIN=', '--name', 'partdut', '--outdir', outdir,
            '--in', 'IN', '--out', 'OUT', '--gnd', '0V',
            '--fs', '48000', '--os', '2', '--f', '1000', '--level', '0',
            '--dur', '0.02', '--bench-sec', '0.05', '--null', '-20',
        ])
        assert r_v.returncode == 0, f'dk verify-cpp partitioned failed:\n{r_v.stdout}\n{r_v.stderr}'
        after_files = sorted(os.listdir(outdir))
        assert before_files == after_files, f'verify-cpp polluted --outdir: before={before_files} after={after_files}'

        m = re.search(r'newton=([0-9.]+)/(\d+)', r_v.stdout)
        assert m, f'missing newton stats in verify-cpp output:\n{r_v.stdout}'
        mean_it, max_it = float(m.group(1)), int(m.group(2))
        assert mean_it > 0.0 and max_it >= 1, f'StageChain reported zero Newton stats (silent failure): {m.group(0)}'
    print(f'PASS test_verify_cpp_partitioned_stagechain (newton={mean_it:.2f}/{max_it}, clean outdir)')


def test_anchor_hil_rejects_inverted_polarity():
    with tempfile.TemporaryDirectory(prefix='gmk_hil_pol_') as td:
        net = os.path.join(td, 'rc.net')
        with open(net, 'w', encoding='utf-8') as f:
            f.write(
                "# RC filter\n"
                "R1  R  1k   A=IN B=OUT\n"
                "C1  C  100n A=OUT B=0V\n"
                "R2  R  10k  A=OUT B=0V\n"
            )
        os.makedirs(os.path.join(td, 'sources'), exist_ok=True)
        with open(os.path.join(td, 'sources', 'manifest.tsv'), 'w', encoding='utf-8') as f:
            f.write(
                "# id\tkind\ttarget\tdate\tsha256\tpage\tnote\n"
                "CAP1\turl\thttps://example.invalid/inv.wav\t2026-12-10\t-\t-\tpolarity test\n"
            )
        mp = os.path.join(td, 'map.tsv')
        with open(mp, 'w', encoding='utf-8') as f:
            f.write("# name\texpr\tsource\tstatus\tvalue\n")

        fs = 48000
        t = np.arange(int(0.05 * fs)) / fs
        x = (0.5 * np.sin(2.0 * math.pi * 1000.0 * t)).astype(np.float32)
        in_wav = os.path.join(td, 'in.wav')
        out_wav = os.path.join(td, 'out_inv.wav')
        wavfile.write(in_wav, fs, x)

        sys.path.insert(0, os.path.join(ROOT, 'tools'))
        from gmk.dk import dk_setup
        S = dk_setup(net, {
            '--board': None, '--set': '', '--close': '', '--gnd': '0V', '--map': mp,
            '--models': None, '--load': '', '--in': 'IN', '--out': 'OUT',
            '--f': '1000', '--ppc': 'auto', '--rs': '0', '--core': 'on', '--linearize': '', '--fit': '',
        })
        S['model'].set_fs(float(fs))
        # Negate reference capture to simulate inverted polarity
        y_inv = (-S['model'].run(x.astype(np.float64))).astype(np.float32)
        wavfile.write(out_wav, fs, y_inv)

        tgt = os.path.join(td, 'targets.tsv')
        with open(tgt, 'w', encoding='utf-8') as f:
            f.write(
                "# id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n"
                f"C1\twav_null_db\tholdout\tin_wav={in_wav};out_wav={out_wav}\t-\t-40\t0\tCAP1\tcapture\tinv pol\n"
            )
        r = run(['anchor', net, '--targets', tgt, '--root', td, '--map', mp, '--in', 'IN', '--out', 'OUT', '--gnd', '0V'])
        assert r.returncode != 0, f'Expected inverted polarity rejection, got rc=0:\n{r.stdout}'
        assert 'inverted polarity' in (r.stdout + r.stderr).lower(), r.stdout + r.stderr
    print('PASS test_anchor_hil_rejects_inverted_polarity')


if __name__ == '__main__':
    test_verify_cpp_partitioned_stagechain()
    test_anchor_hil_rejects_inverted_polarity()
    print('ALL PARTITIONED VERIFY-CPP & HIL REGRESSION TESTS PASSED')
