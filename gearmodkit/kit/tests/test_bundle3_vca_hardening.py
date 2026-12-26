"""Bundle #3 TDD tests: Exam 3.3 VCA/OTA `dk fr` + gate hardening + ospick polish."""
import contextlib
import hashlib
import io
import math
import os
from pathlib import Path
import re
import shutil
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

    def test_ospick_onset_advice_only_handles_system_exit_not_keyboard_interrupt(self):
        """(d1) `gmk.ospick._onset()` is advice-only: swallows `SystemExit` (returns None) but propagates `KeyboardInterrupt`."""
        from gmk import ospick

        with patch('gmk.dk.dk_setup', side_effect=SystemExit('boom')):
            self.assertIsNone(ospick._onset('dummy.net', {}, '', top=1.0))
        with patch('gmk.dk.dk_setup', side_effect=KeyboardInterrupt()):
            with self.assertRaises(KeyboardInterrupt):
                ospick._onset('dummy.net', {}, '', top=1.0)

    def _make_full_release_fixture(self, tmp_path):
        """Copy fixtures/handwritten_ref (which already passes `check --release`)."""
        src = Path(KIT).parent / 'fixtures' / 'handwritten_ref'
        dst = tmp_path / 'proj'
        shutil.copytree(src, dst)
        return dst

    def test_superseded_audit4b_old_dsp_and_accept_do_not_block(self):
        """High 3.1: old failing audit4b (other # dsp sha256) in superseded/ must not block; ACCEPT of superseded/ must not trigger STALE dsp source."""
        from gmk import core as gm

        with tempfile.TemporaryDirectory() as td:
            P = self._make_full_release_fixture(Path(td))
            nsha = gm.sha(str(P / 'netlist' / 'REF.net'), 8)
            sup = P / 'tests' / 'superseded'
            sup.mkdir(parents=True, exist_ok=True)
            f_old = sup / 'audit4b_first.txt'
            f_old.write_text(
                '# cmd: gmk.py audit-4b --f 1000\n'
                '# dsp sha256 source/DspCore.h=00000000 source/ModelData.h=00000000 spice/models.lib=00000000\n'
                f'netlist netlist/REF.net sha256 {nsha}\n'
                'product: REF, 1000 Hz @ -10 dBu, Oracle\n'
                '=> SỬA\n',
                encoding='utf-8',
            )
            r = _run_gmk(str(P), 'check', '--release', '--root', '.')
            self.assertEqual(r.returncode, 0, f'old-DSP audit4b in superseded/ blocked honest project:\n{r.stdout}\n{r.stderr}')

            # With ACCEPT line citing tests/superseded/audit4b_first.txt: must be rc=2 (ACCEPT_PENDING), NOT rc=1 STALE dsp source
            dec = P / 'DECISIONS.md'
            fsha = gm.sha(str(f_old), 8)
            dec.write_text(
                dec.read_text(encoding='utf-8') + f'\n- ACCEPT tests/superseded/audit4b_first.txt sha256={fsha}: made on the DSP before R5 fix, replaced\n',
                encoding='utf-8',
            )
            r_acc = _run_gmk(str(P), 'check', '--release', '--root', '.')
            self.assertEqual(r_acc.returncode, 2, f'ACCEPT of superseded/ audit4b should be rc=2 ACCEPT_PENDING, got {r_acc.returncode}:\n{r_acc.stdout}\n{r_acc.stderr}')
            r_allow = _run_gmk(str(P), 'check', '--release', '--allow-accept', '--root', '.')
            self.assertEqual(r_allow.returncode, 0, f'ACCEPT --allow-accept of superseded/ audit4b failed:\n{r_allow.stdout}\n{r_allow.stderr}')

            # Negative control: failing audit4b with CURRENT # dsp sha256 must still BLOCK (rc=1)
            cur_stamp = gm.dsp_stamp_line(str(P))
            f_cur = sup / 'audit4b_cur.txt'
            f_cur.write_text(
                '# cmd: gmk.py audit-4b --f 1000\n'
                f'{cur_stamp}\n'
                f'netlist netlist/REF.net sha256 {nsha}\n'
                'product: REF, 1000 Hz @ -10 dBu, Oracle\n'
                '=> SỬA\n',
                encoding='utf-8',
            )
            r_neg = _run_gmk(str(P), 'check', '--release', '--allow-accept', '--root', '.')
            self.assertEqual(r_neg.returncode, 1, f'current-DSP failing audit4b in superseded/ must block:\n{r_neg.stdout}\n{r_neg.stderr}')

    def test_superseded_ospick_short_list_replaced_by_higher_os(self):
        """High 3.2: failing os_pick (--os-list 1) in superseded/ replaced by passing --os 4 must pass; adversarial bypasses must block."""
        from gmk import core as gm

        with tempfile.TemporaryDirectory() as td:
            P = self._make_full_release_fixture(Path(td))
            nsha = gm.sha(str(P / 'netlist' / 'REF.net'), 8)
            sup = P / 'tests' / 'superseded'
            sup.mkdir(parents=True, exist_ok=True)
            ev = P / 'evidence'
            ev.mkdir(parents=True, exist_ok=True)
            (sup / 'os_pick_first.txt').write_text(
                f'# gmk 1 os-pick | netlist netlist/REF.net sha256 {nsha}\n'
                'product: --set P1=0.6 | --linearize - (Oracle: full circuit)\n'
                '  1x: worst NMR +12.0 dB @ 4000 Hz (sawtooth) | +6 dBFS stable | CPU 10 % | over\n'
                '=> os-pick: no tested OS reaches the limit (closest: --os 1, +12.0 dB)\n',
                encoding='utf-8',
            )
            (ev / 'os_pick_ok.txt').write_text(
                f'# gmk 1 os-pick | netlist netlist/REF.net sha256 {nsha}\n'
                'product: --set P1=0.6 | --linearize - (Oracle: full circuit)\n'
                '  2x: worst NMR +3.0 dB @ 4000 Hz (sawtooth) | +6 dBFS stable | CPU 15 % | over\n'
                '  4x: worst NMR -4.5 dB @ 4000 Hz (sawtooth) | +6 dBFS stable | CPU 20 % | PASS\n'
                '=> os-pick: use --os 4 in dk bridge\n',
                encoding='utf-8',
            )
            r = _run_gmk(str(P), 'check', '--release', '--root', '.')
            self.assertEqual(r.returncode, 0, f'superseded os-pick (--os-list 1) replaced by --os 4 blocked:\n{r.stdout}\n{r.stderr}')

            # Honest subset --linearize: failing Q1 replaced by passing full circuit (-)
            (sup / 'os_pick_lin_drop.txt').write_text(
                f'# gmk 1 os-pick | netlist netlist/REF.net sha256 {nsha}\n'
                'product: --set P1=0.6 | --linearize Q1 (Oracle: full circuit)\n'
                '  8x: worst NMR +2.0 dB @ 4000 Hz (sawtooth) | +6 dBFS stable | CPU 30 % | over\n'
                '=> os-pick: no tested OS reaches the limit (closest: --os 8, +2.0 dB)\n',
                encoding='utf-8',
            )
            r_drop = _run_gmk(str(P), 'check', '--release', '--root', '.')
            self.assertEqual(r_drop.returncode, 0, f'dropped --linearize should pass:\n{r_drop.stdout}\n{r_drop.stderr}')
            (sup / 'os_pick_lin_drop.txt').unlink()

            # Negative control 1: failing 8x os-pick with active passing 4x (same --linearize)
            f_8x = sup / 'os_pick_8x_fail.txt'
            f_8x.write_text(
                f'# gmk 1 os-pick | netlist netlist/REF.net sha256 {nsha}\n'
                'product: --set P1=0.6 | --linearize - (Oracle: full circuit)\n'
                '  8x: worst NMR +2.0 dB @ 4000 Hz (sawtooth) | +6 dBFS stable | CPU 30 % | over\n'
                '=> os-pick: no tested OS reaches the limit (closest: --os 8, +2.0 dB)\n',
                encoding='utf-8',
            )
            self.assertEqual(_run_gmk(str(P), 'check', '--release', '--root', '.').returncode, 1)
            f_8x.unlink()

            # Negative control 2: multi-run superseded file (run 1 fails 1x, run 2 fails 8x)
            f_multi = sup / 'os_pick_multi.txt'
            f_multi.write_text(
                f'# gmk 1 os-pick | netlist netlist/REF.net sha256 {nsha}\n'
                'product: --set P1=0.6 | --linearize - (Oracle: full circuit)\n'
                '  1x: worst NMR +12.0 dB @ 4000 Hz (sawtooth) | +6 dBFS stable | CPU 10 % | over\n'
                '=> os-pick: no tested OS reaches the limit (closest: --os 1, +12.0 dB)\n'
                f'# gmk 1 os-pick | netlist netlist/REF.net sha256 {nsha}\n'
                'product: --set P1=0.6 | --linearize - (Oracle: full circuit)\n'
                '  8x: worst NMR +2.0 dB @ 4000 Hz (sawtooth) | +6 dBFS stable | CPU 30 % | over\n'
                '=> os-pick: no tested OS reaches the limit (closest: --os 8, +2.0 dB)\n',
                encoding='utf-8',
            )
            self.assertEqual(_run_gmk(str(P), 'check', '--release', '--root', '.').returncode, 1)
            f_multi.unlink()

            # Negative control 3: swapped --linearize (Q2 fail vs Q1 pass) and full-circuit fail vs higher-OS linearized pass
            (ev / 'os_pick_ok.txt').write_text(
                f'# gmk 1 os-pick | netlist netlist/REF.net sha256 {nsha}\n'
                'product: --set P1=0.6 | --linearize Q1 (Oracle: full circuit)\n'
                '  8x: worst NMR -4.5 dB @ 4000 Hz (sawtooth) | +6 dBFS stable | CPU 20 % | PASS\n'
                '=> os-pick: use --os 8 --linearize Q1 in dk bridge\n',
                encoding='utf-8',
            )
            f_swap = sup / 'os_pick_swap.txt'
            f_swap.write_text(
                f'# gmk 1 os-pick | netlist netlist/REF.net sha256 {nsha}\n'
                'product: --set P1=0.6 | --linearize Q2 (Oracle: full circuit)\n'
                '  8x: worst NMR +2.0 dB @ 4000 Hz (sawtooth) | +6 dBFS stable | CPU 30 % | over\n'
                '=> os-pick: no tested OS reaches the limit (closest: --os 8, +2.0 dB)\n',
                encoding='utf-8',
            )
            self.assertEqual(_run_gmk(str(P), 'check', '--release', '--root', '.').returncode, 1)
            f_swap.unlink()
            # os_pick_first.txt is full-circuit (-) failing 1x; active is linearized Q1 passing 8x -> must BLOCK
            self.assertEqual(_run_gmk(str(P), 'check', '--release', '--root', '.').returncode, 1)

            # Negative control 4: mismatched --set and scratch path outside evidence/os_pick*.txt
            (ev / 'os_pick_ok.txt').unlink()
            notes = P / 'notes'; notes.mkdir(exist_ok=True)
            (notes / 'scratch_ospick.txt').write_text(
                f'# gmk 1 os-pick | netlist netlist/REF.net sha256 {nsha}\n'
                'product: --set P1=0.6 | --linearize - (Oracle: full circuit)\n'
                '  4x: worst NMR -4.5 dB @ 4000 Hz (sawtooth) | +6 dBFS stable | CPU 20 % | PASS\n'
                '=> os-pick: use --os 4 in dk bridge\n',
                encoding='utf-8',
            )
            self.assertEqual(_run_gmk(str(P), 'check', '--release', '--root', '.').returncode, 1)
            (notes / 'scratch_ospick.txt').unlink()
            (ev / 'os_pick_ok.txt').write_text(
                f'# gmk 1 os-pick | netlist netlist/REF.net sha256 {nsha}\n'
                'product: --set SW=LO | --linearize - (Oracle: full circuit)\n'
                '  4x: worst NMR -4.5 dB @ 4000 Hz (sawtooth) | +6 dBFS stable | CPU 20 % | PASS\n'
                '=> os-pick: use --os 4 in dk bridge\n',
                encoding='utf-8',
            )
            self.assertEqual(_run_gmk(str(P), 'check', '--release', '--root', '.').returncode, 1)

    def test_superseded_audit_diff_layer1b_replaced_by_active(self):
        """High 3.3: superseded LAYER 1B SKIPPED audit-diff passes only when an active PASSING audit-diff compares LAYER 1B."""
        with tempfile.TemporaryDirectory() as td:
            P = self._make_full_release_fixture(Path(td))
            sup = P / 'tests' / 'superseded'
            sup.mkdir(parents=True, exist_ok=True)
            ad_ok = (P / 'tests' / 'audit_diff_ref.txt').read_text(encoding='utf-8')
            ad_old = re.sub(r'(=== LAYER 1B[^\n]*\n).*?(?==== )', r'\1SKIPPED (transistors)\n', ad_ok, flags=re.S)
            self.assertNotEqual(ad_old, ad_ok)
            (sup / 'audit_diff_old.txt').write_text(ad_old, encoding='utf-8')
            r = _run_gmk(str(P), 'check', '--release', '--root', '.')
            self.assertEqual(r.returncode, 0, f'superseded LAYER 1B SKIPPED blocked despite active passing audit_diff:\n{r.stdout}\n{r.stderr}')

            # Negative control: active audit_diff with => SỬA must NOT silence superseded LAYER 1B SKIPPED
            (P / 'tests' / 'audit_diff_ref.txt').write_text(
                '=== LAYER 1A ===\n=== LAYER 1B ===\n=== LAYER 1C ===\ndGain 0.1 dB\n=> SỬA\n',
                encoding='utf-8',
            )
            r_sua = _run_gmk(str(P), 'check', '--release', '--root', '.')
            self.assertEqual(r_sua.returncode, 1)
            self.assertIn('LAYER 1B SKIPPED', r_sua.stdout + r_sua.stderr)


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
