#!/usr/bin/env python3
"""0.14.3 test: beta CASE_STUDY.md template, telemetry.jsonl, and gmk.py study check/digest.

Usage: test_study_telemetry.py [gmk.py]
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, 'reconfigure'):
        _s.reconfigure(encoding='utf-8', errors='replace')

_DEFAULT_GMK = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'tools',
    'gmk.py',
)
if len(sys.argv) > 1 and not sys.argv[1].startswith('-'):
    GMK = os.path.abspath(sys.argv[1])
else:
    GMK = _DEFAULT_GMK
TOOLS = os.path.dirname(GMK)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import gmk.study as gmk_study  # noqa: E402


def run_gmk(*args, cwd=None):
    r = subprocess.run(
        [sys.executable, '-X', 'utf8', '-I', GMK, *args],
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        cwd=cwd,
        timeout=180,
    )
    return r.returncode, r.stdout, r.stderr


class TestStudyTelemetryCLI(unittest.TestCase):
    def test_study_telemetry_cli_13_checks(self):
        tmp = tempfile.mkdtemp(prefix='gmk_study_')
        try:
            # 1. init creates CASE_STUDY.md by default; --no-study skips it
            proj = os.path.join(tmp, 'BetaGear')
            rc, o, e = run_gmk('init', proj, '--name', 'BetaGear', '--code', 'Bg01')
            self.assertTrue(
                rc == 0 and os.path.isfile(os.path.join(proj, 'CASE_STUDY.md')),
                f'init creates CASE_STUDY.md ({o + e})',
            )

            proj_ns = os.path.join(tmp, 'NoStudy')
            rc, o, e = run_gmk('init', proj_ns, '--no-study')
            self.assertTrue(
                rc == 0 and not os.path.exists(os.path.join(proj_ns, 'CASE_STUDY.md')),
                f'init --no-study skips CASE_STUDY.md ({o + e})',
            )

            # 2. CASE_STUDY.md does NOT block S0/S1 gates when DECISIONS.md is filled
            dec_p = os.path.join(proj, 'DECISIONS.md')
            with open(dec_p, encoding='utf-8') as f:
                dec = f.read()
            dec = (
                dec.replace('<capture / spec / plot: file hoặc manual, trang>', 'Manual p.2')
                .replace('<5 dòng, máy phải làm gì với âm nhạc>', 'Clean JFET boost.')
                .replace('<mức vào, núm, mode>', '0 dBu')
                .replace('<tài liệu hiệu chỉnh, test point>', 'TP1 = 1 V')
                .replace('<biến áp ra>', 'JFET stage')
                .replace('<méo LF theo mức>', 'H2 warm')
                .replace('<THD @20 Hz, +4…+20 dBu>', 'THD @1kHz')
                .replace('<Lm, lõi, THD@LF>', 'Idss, Vp')
                .replace('<manual/review, trang>', 'Manual p.2')
            )
            with open(dec_p, 'w', encoding='utf-8') as f:
                f.write(dec)
            rc, o, e = run_gmk('stage', 'check', 'S0', '--root', proj)
            self.assertEqual(
                rc,
                0,
                f'stage check S0 passes even while CASE_STUDY.md still has placeholders ({o + e})',
            )

            # 3. study check reports incomplete before fill, then passes on filled S0
            rc, o, _ = run_gmk('study', 'check', '--stage', 'S0', '--root', proj, '--json')
            self.assertTrue(
                rc == 1 and not json.loads(o)['pass'],
                f'study check S0 incomplete initially ({o})',
            )

            cs_p = os.path.join(proj, 'CASE_STUDY.md')
            with open(cs_p, encoding='utf-8') as f:
                cs = f.read()
            cs = (
                cs.replace(
                    '<vì sao chọn donor này; phương án khác đã loại>',
                    'Donor matches single-ended JFET topology.',
                )
                .replace(
                    '<mấy nguồn mở được, tường chặn 403/login nào, browser/attach có mượt không>',
                    '2 datasheets opened cleanly.',
                )
                .replace(
                    '<bước nào dễ quên, cờ CLI hoặc hướng dẫn nào gây nhầm>',
                    'Easy to forget --map on ac.',
                )
                .replace(
                    '<điểm 1–5; giả định nào chưa chứng minh>',
                    '4/5; Idss spread assumed typical.',
                )
                .replace(
                    '<`gmk.py stage check S0` + file/sha chính>',
                    'gmk.py stage check S0 PASS',
                )
            )
            with open(cs_p, 'w', encoding='utf-8') as f:
                f.write(cs)
            rc, o, _ = run_gmk('study', 'check', '--stage', 'S0', '--root', proj, '--json')
            self.assertTrue(
                rc == 0 and json.loads(o)['pass'],
                f'study check S0 passes once filled ({o})',
            )

            # 4. Seed synthetic telemetry.jsonl inside Project (hookless) for study digest checks
            os.makedirs(os.path.join(proj, 'evidence'), exist_ok=True)
            with open(
                os.path.join(proj, 'evidence', 'telemetry.jsonl'), 'w', encoding='utf-8'
            ) as tf:
                for row in (
                    {'stage': 'S0', 'subcmd': 'ac', 'ok': False, 'err': 'exit status 1: OPEN path'},
                    {'stage': 'S0', 'subcmd': 'ac', 'ok': False, 'err': 'exit status 1: OPEN path'},
                    {'stage': 'S0', 'subcmd': 'ac', 'ok': True, 'err': None},
                    {'stage': 'S0', 'subcmd': 'stage', 'ok': True, 'err': None},
                ):
                    tf.write(json.dumps(row) + '\n')

            # 5. study digest summarizes retry loops, friction, and CASE_STUDY highlights
            rc, o, e = run_gmk('study', 'digest', '--root', proj, '--json')
            self.assertEqual(rc, 0, f'study digest --json rc 0 ({o + e})')
            dig = json.loads(o)
            self.assertTrue(
                dig['telemetry_events'] == 4 and dig['total_fails'] == 2,
                f'digest counts 4 events and 2 fails ({dig})',
            )
            self.assertTrue(
                any(x['subcmd'] == 'ac' and x['consecutive_fails'] == 2 for x in dig['retry_loops']),
                f'digest detects ac retry loop x2 ({dig})',
            )
            self.assertTrue(
                any('Easy to forget --map on ac.' in h for h in dig['case_study']['highlights']),
                f'digest extracts S0 friction highlight ({dig})',
            )

            rc, o, e = run_gmk('study', 'digest', '--root', proj)
            self.assertTrue(
                rc == 0 and 'Retry loops' in o and 'ac 2/3 fail' in o,
                f'study digest human output prints Friction & Retry loops ({o + e})',
            )

            # 6. Error handling regressions (0.15.1): corrupt/non-dict telemetry, --stage Tổng kết, nonexistent --root
            with open(
                os.path.join(proj, 'evidence', 'telemetry.jsonl'), 'a', encoding='utf-8'
            ) as tf:
                tf.write('{bad json\n[]\n')
            rc_d2, o_d2, e_d2 = run_gmk('study', 'digest', '--root', proj, '--json')
            self.assertTrue(
                rc_d2 == 0 and json.loads(o_d2).get('corrupt_events') == 2,
                f'study digest skips corrupt/non-dict JSONL lines and counts them ({o_d2 + e_d2})',
            )

            rc_tk, o_tk, e_tk = run_gmk('study', 'check', '--stage', 'Tổng kết', '--root', proj)
            self.assertTrue(
                rc_tk == 1 and 'unknown stage' not in (o_tk + e_tk) and 'TODO' in o_tk,
                f'study check --stage Tổng kết recognizes section (not unknown stage) ({o_tk + e_tk})',
            )

            rc_nr, o_nr, e_nr = run_gmk('study', 'digest', '--root', os.path.join(tmp, 'missing_dir'))
            self.assertEqual(
                rc_nr,
                1,
                f'study digest fails on nonexistent --root ({o_nr + e_nr})',
            )
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TestReadTelemetryUnit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='gmk_study_unit_')
        os.makedirs(os.path.join(self.tmp, 'evidence'), exist_ok=True)
        self.tp = os.path.join(self.tmp, 'evidence', 'telemetry.jsonl')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_read_telemetry_propagates_unexpected_errors(self):
        with open(self.tp, 'w', encoding='utf-8') as f:
            f.write('{"stage": "S0"}\n')
        for exc in (RuntimeError('boom'), AttributeError('attr bug')):
            with mock.patch.object(gmk_study.json, 'loads', side_effect=exc):
                with self.assertRaises(type(exc)):
                    gmk_study.read_telemetry(self.tmp, return_bad=True)

    def test_read_telemetry_skips_malformed_json_and_non_dict(self):
        valid_dict = {'stage': 'S0', 'subcmd': 'ac', 'ok': True}
        with open(self.tp, 'w', encoding='utf-8') as f:
            f.write(json.dumps(valid_dict) + '\n')
            f.write('   \n')
            f.write('{bad json\n')
            f.write('[]\n')
            f.write('42\n')
        events, bad = gmk_study.read_telemetry(self.tmp, return_bad=True)
        self.assertEqual(events, [valid_dict])
        self.assertEqual(bad, 3)

    def test_read_telemetry_missing_file(self):
        missing = os.path.join(self.tmp, 'no_such_dir')
        self.assertEqual(gmk_study.read_telemetry(missing, return_bad=True), ([], 0))
        self.assertEqual(gmk_study.read_telemetry(missing, return_bad=False), [])


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
