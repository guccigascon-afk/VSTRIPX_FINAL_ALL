#!/usr/bin/env python3
"""Unit tests for Phase 2: dk partition (0-feedback-loop check), HIL anchor wav_null_db/wav_fr_db, and anchor fit-physical."""
import json
import math
import os
import subprocess
import sys
import tempfile
import numpy as np
from scipy.io import wavfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GMK = os.path.join(ROOT, 'tools', 'gmk.py')


def run(args, cwd=None):
    return subprocess.run([sys.executable, GMK] + args, cwd=cwd, capture_output=True, text=True)


def test_partition_rejects_feedback_loop():
    with tempfile.TemporaryDirectory(prefix='gmk_p2_fb_') as td:
        net = os.path.join(td, 'fb.net')
        with open(net, 'w', encoding='utf-8') as f:
            f.write(
                "# Feedback loop across cut MID\n"
                "R1  R  1k   A=IN B=MID\n"
                "R2  R  1k   A=MID B=OUT\n"
                "RFB R  10k  A=OUT B=IN\n"
                "RL  R  10k  A=OUT B=0V\n"
            )
        m = os.path.join(td, 'map.tsv')
        with open(m, 'w', encoding='utf-8') as f:
            f.write("ref\tvalue\tsrc_id\n")
        r = run(['dk', 'partition', net, '--cut', 'MID', '--map', m, '--in', 'IN', '--out', 'OUT',
                 '--gnd', '0V', '--json'])
        assert r.returncode != 0, f'Expected feedback loop rejection, got rc=0: {r.stdout}'
        j = json.loads(r.stdout.strip().splitlines()[-1])
        assert j['pass'] is False and 'feedback' in j.get('error', '').lower(), j
    print('PASS test_partition_rejects_feedback_loop')


def test_anchor_hil_capture_and_fit_physical():
    with tempfile.TemporaryDirectory(prefix='gmk_p2_hil_') as td:
        net = os.path.join(td, 'rc.net')
        # Simple RC low-pass with parameterized R1 = {R_VAL}
        with open(net, 'w', encoding='utf-8') as f:
            f.write(
                "# RC filter for HIL capture + fit-physical test\n"
                "R1  R  1200  A=IN B=OUT\n"
                "C1  C  100n     A=OUT B=0V\n"
                "R2  R  10k      A=OUT B=0V\n"
            )
        os.makedirs(os.path.join(td, 'sources'), exist_ok=True)
        with open(os.path.join(td, 'sources', 'manifest.tsv'), 'w', encoding='utf-8') as f:
            f.write(
                "# id\tkind\ttarget\tdate\tsha256\tpage\tnote\n"
                "CAP1\turl\thttps://example.invalid/cap_out.wav\t2026-12-10\t-\t-\tsynthetic HIL capture\n"
            )
        mp = os.path.join(td, 'map.tsv')
        with open(mp, 'w', encoding='utf-8') as f:
            f.write("# name\texpr\tsource\tstatus\tvalue\nR_VAL\t-\tCAP1\tVERIFIED\t1000\n")

        # Synthesize ground-truth capture with R_VAL = 1200 Ohm
        fs = 48000
        t = np.arange(int(0.05 * fs)) / fs
        x = (0.5 * np.sin(2.0 * math.pi * 1000.0 * t) + 0.25 * np.sin(2.0 * math.pi * 3000.0 * t)).astype(np.float32)
        in_wav = os.path.join(td, 'cap_in.wav')
        out_wav = os.path.join(td, 'cap_out.wav')
        wavfile.write(in_wav, fs, x)

        # Render ground truth through DK with R1=1200
        sys.path.insert(0, os.path.join(ROOT, 'tools'))
        from gmk.dk import dk_setup
        opt_gt = {
            '--board': None, '--set': '', '--close': '', '--gnd': '0V', '--map': mp,
            '--models': None, '--load': '', '--in': 'IN', '--out': 'OUT',
            '--f': '1000', '--ppc': 'auto', '--rs': '0', '--core': 'on',
            '--linearize': '', '--fit': 'R1=1200',
        }
        S = dk_setup(net, opt_gt)
        S['model'].set_fs(float(fs))
        y_gt = S['model'].run(x.astype(np.float64)).astype(np.float32)
        wavfile.write(out_wav, fs, y_gt)

        # 1. Test anchor wav_null_db + wav_fr_db with exact R1=1200 (via map)
        mp_exact = os.path.join(td, 'map_exact.tsv')
        with open(mp_exact, 'w', encoding='utf-8') as f:
            f.write("# name\texpr\tsource\tstatus\tvalue\nR_VAL\t-\tCAP1\tVERIFIED\t1200\n")
        tgt = os.path.join(td, 'targets.tsv')
        with open(tgt, 'w', encoding='utf-8') as f:
            f.write(
                "# id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n"
                f"C1\twav_null_db\tfit\tin_wav={in_wav};out_wav={out_wav}\t-\t-40\t0\tCAP1\tcapture\tHIL null\n"
                f"C2\twav_fr_db\tholdout\tin_wav={in_wav};out_wav={out_wav}\t-\t0.2\t0\tCAP1\tcapture\tHIL FR\n"
            )
        r1 = run(['anchor', net, '--targets', tgt, '--root', td, '--map', mp_exact,
                  '--in', 'IN', '--out', 'OUT', '--gnd', '0V', '--json'])
        assert r1.returncode == 0, f'anchor HIL failed: {r1.stdout}\n{r1.stderr}'
        j1 = json.loads(r1.stdout.strip().splitlines()[-1])
        assert j1['pass'] is True and j1['results'][0]['measured'] < -80.0, j1
        assert j1['results'][1]['measured'] < 0.05, j1

        # 2. Test anchor fit-physical recovering R1=1200 from bounded [800..1600] using fr_db fit + holdout
        # At R=1200, C=100n, R2=10k -> Z_p = 1/(1/10k + j*w*100n), H(f) = Z_p / (1200 + Z_p)
        def h_db(f, r_val=1200.0):
            zp = 1.0 / (1.0 / 10000.0 + 1j * 2.0 * math.pi * f * 100e-9)
            return 20.0 * math.log10(abs(zp / (r_val + zp)))
        tgt_fit = os.path.join(td, 'targets_fit.tsv')
        with open(tgt_fit, 'w', encoding='utf-8') as f:
            f.write(
                "# id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n"
                f"F1\tfr_db\tfit\tf=1000\t-\t{h_db(1000.0):.4f}\t0.15\tCAP1\tcapture\t1k fit\n"
                f"F2\tfr_db\tfit\tf=5000\t-\t{h_db(5000.0):.4f}\t0.15\tCAP1\tcapture\t5k fit\n"
                f"H1\tfr_db\tholdout\tf=2500\t-\t{h_db(2500.0):.4f}\t0.15\tCAP1\tcapture\t2.5k holdout\n"
            )
        r2 = run(['anchor', 'fit-physical', net, '--targets', tgt_fit, '--root', td, '--map', mp,
                  '--in', 'IN', '--out', 'OUT', '--gnd', '0V', '--bounds', 'R1=800:1600', '--json'])
        assert r2.returncode == 0, f'anchor fit-physical failed: {r2.stdout}\n{r2.stderr}'
        j2 = json.loads(r2.stdout.strip().splitlines()[-1])
        assert j2['pass'] is True, j2
        assert 800.0 <= j2['fitted']['R1'] <= 1600.0 and j2['holdout_count'] >= 1, j2
    print('PASS test_anchor_hil_capture_and_fit_physical')


if __name__ == '__main__':
    test_partition_rejects_feedback_loop()
    test_anchor_hil_capture_and_fit_physical()
    print('ALL PHASE 2 TESTS PASSED')
