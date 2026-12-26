"""Bundle #3 TDD tests: Exam 3.3 VCA/OTA `dk fr` + gate hardening + ospick polish."""
import contextlib
import hashlib
import io
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(KIT, 'tools')
GMK = os.path.join(TOOLS, 'gmk.py')

if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)


def _run_gmk(cwd, *args):
    return subprocess.run(
        [sys.executable, '-I', GMK, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        timeout=60,
    )


def _make_release_project(tmp_path):
    """Minimal project layout that exercises `check --release` audit_diff disk scanning."""
    from gmk import core as gm

    P = tmp_path / 'P'
    (P / 'netlist').mkdir(parents=True)
    (P / 'spice').mkdir(parents=True)
    (P / 'source').mkdir(parents=True)
    (P / 'evidence').mkdir(parents=True)
    (P / 'superseded').mkdir(parents=True)
    (P / 'sources' / 'ev').mkdir(parents=True)

    (P / 'netlist' / 'T.net').write_text(
        '.section MAIN 1\nR0 R 10k 1=IN 2=0V\nR1 R 10k 1=IN 2=OUT\nR2 R 10k 1=OUT 2=0V\n',
        encoding='utf-8',
    )
    (P / 'spice' / 'models.lib').write_text('', encoding='utf-8')
    (P / 'sync_map.tsv').write_text('R1\t-\tsource\tschematic\t10k\n', encoding='utf-8')
    (P / 'source' / 'ModelData.h').write_text('constexpr double R1 = 10000.0;\n', encoding='utf-8')
    sch = P / 'sources' / 'sch.txt'
    sch.write_text('test drawing\n', encoding='utf-8')
    (P / 'sources' / 'manifest.tsv').write_text(
        f'sch\tdrawing\tsources/sch.txt\t2026-12-26\t{gm.sha(str(sch))}\tp.1\ttest drawing\n',
        encoding='utf-8',
    )
    (P / 'DECISIONS.md').write_text(
        '# Test — DECISIONS\n\n## Gate\n- board: MAIN\n- map: sync_map.tsv\n- lib: spice/models.lib\n'
        '- sources: sources/manifest.tsv\n- schematic: sch\n- dsp: source/ModelData.h@MAIN\n'
        '- dsp_src: source/ModelData.h\n\n## Đích và cách đo\n- Tham chiếu: test\n- Sound brief: test\n\n'
        '## Netlist (nguồn duy nhất)\n| Tên | File | sha256 (8) | Ngày | Từ |\n|---|---|---|---|---|\n\n## Block\n',
        encoding='utf-8',
    )
    r = _run_gmk(str(P), 'lock', 'netlist/T.net', '--name', 'R1', '--root', '.')
    assert r.returncode == 0, f'lock failed: {r.stdout}\n{r.stderr}'
    return P


def _parse_fr_csv(stdout):
    rows = []
    for ln in stdout.splitlines():
        if re.match(r'^\d', ln):
            parts = ln.split(',')
            if len(parts) >= 3:
                rows.append(tuple(float(x) for x in parts[:3]))
    return rows


def _ang_diff_deg(a, b):
    return abs((a - b + 180.0) % 360.0 - 180.0)


class TestBundle3VcaHardening(unittest.TestCase):
    def test_dk_fr_vca_that2181_matches_spice(self):
        """(a1) `gmk.py dk fr` matches `gmk.py spice ac` (<0.1 dB, <0.5 deg) on THAT2181 VCA at EC=0V and EC=0.0366V."""
        for ec_v in (0.0, 0.0366):
            with self.subTest(ec_v=ec_v), tempfile.TemporaryDirectory() as td:
                tmp_path = Path(td)
                net = tmp_path / 'vca_that2181.net'
                lib = tmp_path / 'vca_that2181.lib'
                mp = tmp_path / 'sync_map.tsv'
                net.write_text(
                    '.section MAIN 1\n'
                    'RIN R 20k 1=IN 2=N_IN\n'
                    'U1 VCA THAT2181 IN=N_IN OUT=OUT ECP=EC ECN=0V GND=0V\n'
                    'RLOAD R 20k 1=OUT 2=0V\n',
                    encoding='utf-8',
                )
                lib.write_text(
                    '* gmk: VERIFIED src=test\n'
                    '.MODEL THAT2181 VCA (EC_MV=6.1e-3 R_IN=1.0 I_MAX=2e-3)\n',
                    encoding='utf-8',
                )
                mp.write_text(f'EC\t-\ttest\tverified\t{ec_v}\n', encoding='utf-8')
                r_dk = _run_gmk(
                    str(tmp_path), 'dk', 'fr', str(net), '--in', 'IN', '--out', 'OUT',
                    '--models', str(lib), '--map', str(mp), '--f', '1000:1000:1',
                )
                assert r_dk.returncode == 0, f'dk fr VCA failed (rc={r_dk.returncode}):\nSTDOUT:\n{r_dk.stdout}\nSTDERR:\n{r_dk.stderr}'
                r_sp = _run_gmk(
                    str(tmp_path), 'spice', 'ac', str(net), '--in', 'IN', '--out', 'OUT',
                    '--models', str(lib), '--map', str(mp), '--f', '1000:1000:1',
                )
                assert r_sp.returncode == 0, f'spice ac VCA failed (rc={r_sp.returncode}):\nSTDOUT:\n{r_sp.stdout}\nSTDERR:\n{r_sp.stderr}'
                dk_rows = _parse_fr_csv(r_dk.stdout)
                sp_rows = _parse_fr_csv(r_sp.stdout)
                assert dk_rows and sp_rows
                _, dk_db, dk_deg = dk_rows[0]
                _, sp_db, sp_deg = sp_rows[0]
                assert math.isfinite(dk_db) and math.isfinite(dk_deg)
                assert abs(dk_db - sp_db) < 0.1, f'VCA EC={ec_v} dB mismatch: dk={dk_db:.4f} vs spice={sp_db:.4f}'
                assert _ang_diff_deg(dk_deg, sp_deg) < 0.5, f'VCA EC={ec_v} deg mismatch: dk={dk_deg:.4f} vs spice={sp_deg:.4f}'

    def test_dk_fr_ota_lm13700_matches_spice(self):
        """(a2) `gmk.py dk fr` matches `gmk.py spice ac` (<0.1 dB, <0.5 deg) on LM13700 OTA at VP=15V, 5V, 1V."""
        for vp_v in (15.0, 5.0, 1.0):
            with self.subTest(vp_v=vp_v), tempfile.TemporaryDirectory() as td:
                tmp_path = Path(td)
                net = tmp_path / 'ota_lm13700.net'
                lib = tmp_path / 'ota_lm13700.lib'
                mp = tmp_path / 'sync_map.tsv'
                net.write_text(
                    '.section MAIN 1\n'
                    'RIN R 10k 1=IN 2=N_IP\n'
                    'U1 OTA LM13700 IP=N_IP IM=0V IABC=N_ABC OUT=OUT VEE=0V GND=0V\n'
                    'RABC R 10k 1=VP 2=N_ABC\n'
                    'RLOAD R 10k 1=OUT 2=0V\n',
                    encoding='utf-8',
                )
                lib.write_text(
                    '* gmk: VERIFIED src=test\n'
                    '.MODEL LM13700 OTA (VT_OTA=0.02585 IS_ABC=1e-12 N_ABC=2.0)\n',
                    encoding='utf-8',
                )
                mp.write_text(f'VP\t-\ttest\tverified\t{vp_v}\n', encoding='utf-8')
                r_dk = _run_gmk(
                    str(tmp_path), 'dk', 'fr', str(net), '--in', 'IN', '--out', 'OUT',
                    '--models', str(lib), '--map', str(mp), '--f', '1000:1000:1',
                )
                assert r_dk.returncode == 0, f'dk fr OTA failed (rc={r_dk.returncode}):\nSTDOUT:\n{r_dk.stdout}\nSTDERR:\n{r_dk.stderr}'
                r_sp = _run_gmk(
                    str(tmp_path), 'spice', 'ac', str(net), '--in', 'IN', '--out', 'OUT',
                    '--models', str(lib), '--map', str(mp), '--f', '1000:1000:1',
                )
                assert r_sp.returncode == 0, f'spice ac OTA failed (rc={r_sp.returncode}):\nSTDOUT:\n{r_sp.stdout}\nSTDERR:\n{r_sp.stderr}'
                dk_rows = _parse_fr_csv(r_dk.stdout)
                sp_rows = _parse_fr_csv(r_sp.stdout)
                assert dk_rows and sp_rows
                _, dk_db, dk_deg = dk_rows[0]
                _, sp_db, sp_deg = sp_rows[0]
                assert math.isfinite(dk_db) and math.isfinite(dk_deg)
                assert abs(dk_db - sp_db) < 0.1, f'OTA VP={vp_v} dB mismatch: dk={dk_db:.4f} vs spice={sp_db:.4f}'
                assert _ang_diff_deg(dk_deg, sp_deg) < 0.5, f'OTA VP={vp_v} deg mismatch: dk={dk_deg:.4f} vs spice={sp_deg:.4f}'

    def test_dk_fr_and_spice_ac_ota_unbiased_zero_gain(self):
        """(a3) Unbiased LM13700 (VEE=0V, no VP bias) produces finite low gain (no fake +25.7 dB, no log10(0) crash)."""
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            net = tmp_path / 'ota_unbiased.net'
            lib = tmp_path / 'ota_unbiased.lib'
            net.write_text(
                '.section MAIN 1\n'
                'RIN R 10k 1=IN 2=N_IP\n'
                'U1 OTA LM13700 IP=N_IP IM=0V IABC=N_ABC OUT=OUT VEE=0V GND=0V\n'
                'RABC R 10k 1=N_ABC 2=0V\n'
                'RLOAD R 10k 1=OUT 2=0V\n',
                encoding='utf-8',
            )
            lib.write_text(
                '* gmk: VERIFIED src=test\n'
                '.MODEL LM13700 OTA (VT_OTA=0.02585 IS_ABC=1e-12 N_ABC=2.0)\n',
                encoding='utf-8',
            )
            r_dk = _run_gmk(
                str(tmp_path), 'dk', 'fr', str(net), '--in', 'IN', '--out', 'OUT',
                '--models', str(lib), '--f', '1000:1000:1',
            )
            assert r_dk.returncode == 0, f'dk fr unbiased OTA failed (rc={r_dk.returncode}):\nSTDOUT:\n{r_dk.stdout}\nSTDERR:\n{r_dk.stderr}'
            r_sp = _run_gmk(
                str(tmp_path), 'spice', 'ac', str(net), '--in', 'IN', '--out', 'OUT',
                '--models', str(lib), '--f', '1000:1000:1',
            )
            assert r_sp.returncode == 0, f'spice ac unbiased OTA failed (rc={r_sp.returncode}):\nSTDOUT:\n{r_sp.stdout}\nSTDERR:\n{r_sp.stderr}'
            _, dk_db, dk_deg = _parse_fr_csv(r_dk.stdout)[0]
            _, sp_db, sp_deg = _parse_fr_csv(r_sp.stdout)[0]
            assert math.isfinite(dk_db) and dk_db < -100.0, f'Expected unbiased OTA low gain, got dk={dk_db:.4f} dB'
            assert math.isfinite(sp_db) and sp_db < -100.0, f'Expected unbiased OTA low gain, got spice={sp_db:.4f} dB'
            assert math.isfinite(dk_deg) and math.isfinite(sp_deg)

    def test_release_catches_nbsp_audit_diff(self):
        """(b) `check --release` catches NBSP (\\u00a0) obfuscated `=> FAIL\\u00a0audit-diff` and `MODEL\\u00a0GAP`."""
        with tempfile.TemporaryDirectory() as td:
            P = _make_release_project(Path(td))
            (P / 'evidence' / 'audit_diff_nbsp.txt').write_text(
                '=== LAYER 1A ===\n'
                '=== LAYER 1C ===\n'
                'dGain 1.5 dB\n'
                'MODEL\u00a0GAP: 2.3 dB at 1 kHz\n'
                '=> FAIL\u00a0audit-diff (dk and ngspice disagree)\n',
                encoding='utf-8',
            )
            r = _run_gmk(str(P), 'check', '--release', '--root', '.')
            out = r.stdout + '\n' + r.stderr
            assert r.returncode != 0
            assert 'audit_diff_nbsp.txt' in out
            assert 'FAIL audit-diff' in out

    def test_release_catches_superseded_layer1b_skipped(self):
        """(c) `check --release` catches `=== LAYER 1B FR ===\\nSKIPPED` inside `superseded/audit_diff_old.txt`."""
        with tempfile.TemporaryDirectory() as td:
            P = _make_release_project(Path(td))
            (P / 'superseded' / 'audit_diff_old.txt').write_text(
                '=== LAYER 1A ===\n'
                '=== LAYER 1B FR ===\n'
                'SKIPPED\n'
                '=== LAYER 1C ===\n'
                'dGain 0.1 dB\n',
                encoding='utf-8',
            )
            r = _run_gmk(str(P), 'check', '--release', '--root', '.')
            out = r.stdout + '\n' + r.stderr
            assert r.returncode != 0
            assert 'superseded/audit_diff_old.txt' in out
            assert 'LAYER 1B SKIPPED' in out

    def test_ospick_onset_does_not_swallow_system_exit(self):
        """(d1) `gmk.ospick._onset()` must NOT swallow `SystemExit`."""
        from gmk import ospick

        with patch('gmk.dk.dk_setup', side_effect=SystemExit('boom')):
            with self.assertRaises(SystemExit):
                ospick._onset('dummy.net', {}, '', top=1.0)

    def test_ospick_auto_linearize_plain_float_repr(self):
        """(d2) `auto_linearize()` formats levels as plain Python floats (no `np.float64(...)`)."""
        from gmk import ospick

        class _DummyDev:
            def __init__(self):
                self.devs = []

        with patch('gmk.dk.dk_setup', return_value={'devs': []}), \
             patch.object(ospick, 'oracle_runs', return_value=[np.zeros(4096)]):
            _, lines = ospick.auto_linearize(
                gmk=GMK,
                net='dummy.net',
                opt={'--fs': '48000', '--models': 'm.lib', '--in': 'IN', '--out': 'OUT'},
                posn=[''],
                osf=2,
                levels=[-18.0, 0.0],
                vin=1.0,
                sigs=[ospick.MUSIC[0]],
                lim=0.0,
                input_gain_db=0.0,
            )
        joined = '\n'.join(lines)
        assert 'np.float64' not in joined, f'Found np.float64 repr in auto_linearize output:\n{joined}'
        assert 'auto-linearize at 2x, levels [' in joined

    def test_spice_thd_zero_gain_no_crash(self):
        """(e) `spice thd` must NOT crash (ValueError/ZeroDivisionError) when h[0] == 0.0."""
        from gmk import spice

        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            net = tmp_path / 'zero.net'
            net.write_text(
                '.section MAIN 1\n'
                'R1 R 10k 1=IN 2=0V\n'
                'R2 R 10k 1=OUT 2=0V\n',
                encoding='utf-8',
            )
            buf = io.StringIO()
            with patch.object(spice, 'run_ngspice', return_value=''), \
                 patch.object(spice, 'ng_tran', return_value=np.zeros(4 * 16)), \
                 contextlib.redirect_stdout(buf):
                spice.cmd_spice([
                    'thd', str(net),
                    '--in', 'IN', '--out', 'OUT',
                    '--f', '1000', '--levels', '0',
                    '--per', '4', '--ana', '2', '--ppc', '16',
                ])
            out = buf.getvalue()
            assert 'in_dbu,out_dbu,gain_db,h2,h3,h4,h5,h6,h7' in out
            data_line = [ln for ln in out.splitlines() if ln and not ln.startswith('#') and not ln.startswith('in_dbu')][0]
            vals = [float(x) for x in data_line.split(',')]
            assert all(math.isfinite(v) for v in vals), f'Non-finite values in spice thd output: {data_line}'


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
