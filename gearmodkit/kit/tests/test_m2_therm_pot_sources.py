#!/usr/bin/env python3
"""M2 Items 6 & 7 RED->GREEN tests:
- Item 6a: dk_engine.vt_at(temp_c) & NLModel(..., temp_c=...) thermal parameterization (100% backward compatible default 27 C).
- Item 6b: gmk.ac.elaborate RHEOSTAT/TRIMMER 2-pin @pos sets exact resistance (100@30 -> 30, 2k@506 -> 506, out-of-range rejected).
- Item 7a: gmk.sources patent fetch without --plan strips URL/patent boilerplate, pulls search_plan.tsv kws, requires hit for FOUND.
- Item 7b: gmk.py model-swap CLI swaps REF or MODEL in temp netlist, compares baseline vs swapped via dk/ear, emits BỎ QUA / NGHE RA.
"""
import math
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), 'tools')
GMK = os.path.join(TOOLS, 'gmk.py')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import dk_engine as dk
from gmk.ac import elaborate
import gmk.sources as gs


def _run_gmk(*args, cwd=None, env=None):
    return subprocess.run(
        [sys.executable, '-X', 'utf8', '-I', GMK, *args],
        capture_output=True, text=True, encoding='utf-8', errors='replace',
        cwd=cwd, env=env, timeout=120,
    )


class TestThermalParameterization(unittest.TestCase):
    def test_vt_at_matches_default_and_scales_with_kelvin(self):
        self.assertTrue(hasattr(dk, 'vt_at'), 'dk_engine.vt_at missing')
        self.assertAlmostEqual(dk.vt_at(27.0), dk.VT, places=15)
        self.assertAlmostEqual(dk.vt_at(), dk.VT, places=15)
        k_over_q = 1.38064852e-23 / 1.6021766208e-19
        self.assertAlmostEqual(dk.vt_at(0.0), k_over_q * 273.15, places=15)
        self.assertAlmostEqual(dk.vt_at(85.0), k_over_q * (273.15 + 85.0), places=15)
        self.assertGreater(dk.vt_at(85.0), dk.vt_at(27.0))

    def test_nlmodel_temp_c_backward_compat_and_diode_shift(self):
        import numpy as np
        # Simple diode + 1k resistor from 1V DC source
        el = [('R', 'R1', 'IN', 'A', 1000.0)]
        devs = [dict(kind='D', ref='D1', k=0, p=dict(dk.DIODE_DEF, IS=1e-14, N=1.0), pol=1, n={'A': 'A', 'K': '0V'})]
        vs = [('in', 'IN', None, 1.0, 1.0)]
        m = dk.build(el, ('IN', None), ('A', None), {'0V'}, 1e5, 1e7, 1e-12, 1e-3, vsrc=vs, extra_nodes=['A'])
        Nv = np.zeros((1, m['M']))
        Ni = np.zeros((m['M'], 1))
        Nv[0] = m['unit'](m['ix']('A'))
        Ni[:, 0] = m['unit'](m['ix']('A'))

        m_default = dk.NLModel(m, Nv, Ni, devs, 48000.0)
        m_27 = dk.NLModel(m, Nv, Ni, devs, 48000.0, temp_c=27.0)
        m_85 = dk.NLModel(m, Nv, Ni, devs, 48000.0, temp_c=85.0)

        x_def, ok_def = m_default.dc()
        x_27, ok_27 = m_27.dc()
        x_85, ok_85 = m_85.dc()
        self.assertTrue(ok_def and ok_27 and ok_85)
        vd_def = float(x_def[m['ix']('A')])
        vd_27 = float(x_27[m['ix']('A')])
        vd_85 = float(x_85[m['ix']('A')])
        # Backward compat: default == explicit 27 C
        self.assertAlmostEqual(vd_def, vd_27, places=12)
        # Higher temp -> exponential IS(T) growth dominates VT(T) increase (~-110 mV / -2 mV/K for 27->85 C silicon diode)
        self.assertLess(vd_85, vd_27 - 0.05)


class TestRheostatTrimmerAt(unittest.TestCase):
    def _elaborate_text(self, text, sets=None):
        with tempfile.TemporaryDirectory(prefix='gmk_m2_pot_') as td:
            net = os.path.join(td, 't.net')
            with open(net, 'w', encoding='utf-8') as f:
                f.write(text)
            return elaborate(net, None, sets or {}, [], {'0V'})

    def test_2pin_rheostat_and_trimmer_at_uses_exact_resistance(self):
        el, open_, _ = self._elaborate_text(
            'RV1 RHEOSTAT 100@30 1=IN 2=M1\n'
            'TR1 TRIMMER 2k@506 1=M1 2=M2\n'
            'TR2 TRIMMER 10k@10k 1=M2 2=OUT\n'
            'TR3 TRIMMER 10k@1k5 1=OUT 2=0V\n'
        )
        self.assertEqual(open_, [])
        by_ref = {e[1]: e[4] for e in el if e[0] == 'R'}
        self.assertAlmostEqual(by_ref['RV1'], 30.0, places=6)
        self.assertAlmostEqual(by_ref['TR1'], 506.0, places=6)
        self.assertAlmostEqual(by_ref['TR2'], 10000.0, places=6)
        self.assertAlmostEqual(by_ref['TR3'], 1500.0, places=6)

    def test_2pin_rheostat_at_out_of_range_fails(self):
        with self.assertRaises(SystemExit) as cm:
            self._elaborate_text('RV1 RHEOSTAT 100@150 1=IN 2=0V\n')
        self.assertIn('RV1', str(cm.exception))
        with self.assertRaises(SystemExit) as cm2:
            self._elaborate_text('TR1 TRIMMER 1k@-10 1=IN 2=0V\n')
        self.assertIn('TR1', str(cm2.exception))

    def test_3pin_pot_and_unset_2pin_still_work(self):
        el, open_, _ = self._elaborate_text(
            'P1 POT 10k@2k5 HI=IN W=M LO=0V\n'
            'RV2 RHEOSTAT 1k 1=M 2=OUT\n',
            sets={'RV2': 0.25},
        )
        self.assertEqual(open_, [])
        by_ref = {e[1]: e[4] for e in el if e[0] == 'R'}
        self.assertAlmostEqual(by_ref['P1.LO'], 2500.0, places=6)
        self.assertAlmostEqual(by_ref['P1.HI'], 7500.0, places=6)
        self.assertAlmostEqual(by_ref['RV2'], 250.0, places=6)


class TestSourcesPatentNoPlan(unittest.TestCase):
    def test_src_kw_patent_strips_boilerplate_and_uses_plan_kws(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m2_src_') as td:
            os.makedirs(os.path.join(td, 'sources'))
            # Without search_plan.tsv: boilerplate URL -> empty keywords
            kws = gs._src_kw(td, 'patent', 'https://patents.google.com/patent/US1234567A/en', None)
            self.assertEqual(kws, [], f'Expected empty kws for boilerplate patent URL, got {kws}')

            # With search_plan.tsv containing a patent row
            plan_tsv = (
                '# id\tclass\tkind\ttarget\tdomain\tgap\tkeywords\tlead\tstatus\n'
                'PABCD\tpatent\tsearch\t"MX400" patent\tpatents.google.com\t-\tMX400,VTB9045\t-\tTODO\n'
            )
            with open(os.path.join(td, 'sources', 'search_plan.tsv'), 'w', encoding='utf-8') as f:
                f.write(plan_tsv)
            kws2 = gs._src_kw(td, 'patent', 'https://patents.google.com/patent/US1234567A/en', None)
            self.assertIn('MX400', kws2)
            self.assertIn('VTB9045', kws2)
            self.assertNotIn('patent', [k.lower() for k in kws2])
            self.assertNotIn('google', [k.lower() for k in kws2])

    def test_patent_fetch_without_plan_rejects_unrelated_page_even_with_valid_quote(self):
        unrelated_body = (
            'This patent describes an unrelated coffee maker heating element and thermostat controller. '
            'The water reservoir feeds a drip valve positioned above the glass carafe. '
        ) * 55
        quote = 'This patent describes an unrelated coffee maker heating element and thermostat'

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                self.send_response(200)
                self.send_header('Content-Type', 'text/html')
                self.end_headers()
                self.wfile.write(f'<html><body><p>{unrelated_body}</p></body></html>'.encode('utf-8'))

        srv = HTTPServer(('127.0.0.1', 0), H)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            url = f'http://127.0.0.1:{port}/patent/US9999999B2/en'
            env = dict(os.environ, GMK_WAYBACK=f'http://127.0.0.1:{port}/web/2/', NO_PROXY='127.0.0.1', no_proxy='127.0.0.1')
            for k in ('HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy'):
                env.pop(k, None)
            with tempfile.TemporaryDirectory(prefix='gmk_m2_pat_') as td:
                os.makedirs(os.path.join(td, 'sources'))
                plan_tsv = (
                    '# id\tclass\tkind\ttarget\tdomain\tgap\tkeywords\tlead\tstatus\n'
                    'P1234\tpatent\tsearch\t"MX400" patent\tpatents.google.com\t-\tMX400,VTB9045\t-\tTODO\n'
                )
                with open(os.path.join(td, 'sources', 'search_plan.tsv'), 'w', encoding='utf-8') as f:
                    f.write(plan_tsv)
                r = _run_gmk('sources', 'fetch', 'patent', url, '--quote', quote, '--root', td, env=env)
                log_p = os.path.join(td, 'sources', 'search_log.tsv')
                with open(log_p, encoding='utf-8') as f:
                    log_txt = f.read() if os.path.isfile(log_p) else ''
                self.assertNotIn('\tFOUND\t', log_txt, f'Unrelated patent must NOT be FOUND! rc={r.returncode} out={r.stdout + r.stderr} log={log_txt}')
                self.assertIn('\tNOT_FOUND\t', log_txt, f'Expected NOT_FOUND for unrelated patent >=4000B. rc={r.returncode} out={r.stdout + r.stderr}')
        finally:
            srv.shutdown()
            srv.server_close()

    def test_patent_fetch_without_plan_and_no_kws_never_logs_found(self):
        unrelated_body = (
            'This patent describes a bicycle chain derailleur tension spring mechanism. '
            'The pulley cage pivots around a mounting bolt attached to the rear hanger. '
        ) * 55
        quote = 'This patent describes a bicycle chain derailleur tension spring mechanism'

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                self.send_response(200)
                self.send_header('Content-Type', 'text/html')
                self.end_headers()
                self.wfile.write(f'<html><body><p>{unrelated_body}</p></body></html>'.encode('utf-8'))

        srv = HTTPServer(('127.0.0.1', 0), H)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            url = f'http://127.0.0.1:{port}/patent/US8888888A/en'
            env = dict(os.environ, GMK_WAYBACK=f'http://127.0.0.1:{port}/web/2/', NO_PROXY='127.0.0.1', no_proxy='127.0.0.1')
            for k in ('HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy'):
                env.pop(k, None)
            with tempfile.TemporaryDirectory(prefix='gmk_m2_pat2_') as td:
                os.makedirs(os.path.join(td, 'sources'))
                r = _run_gmk('sources', 'fetch', 'patent', url, '--quote', quote, '--root', td, env=env)
                log_p = os.path.join(td, 'sources', 'search_log.tsv')
                log_txt = ''
                if os.path.isfile(log_p):
                    with open(log_p, encoding='utf-8') as f:
                        log_txt = f.read()
                self.assertNotIn('\tFOUND\t', log_txt, f'Patent without keywords must NOT be FOUND! rc={r.returncode} out={r.stdout + r.stderr} log={log_txt}')
        finally:
            srv.shutdown()
            srv.server_close()


class TestModelSwapCLI(unittest.TestCase):
    def _make_clip_fixture(self, td):
        net = os.path.join(td, 'clip.net')
        lib = os.path.join(td, 'models.lib')
        with open(net, 'w', encoding='utf-8') as f:
            f.write(
                '.section MAIN 1\n'
                'R1 R 1k 1=IN 2=OUT\n'
                'D1 D D_SI A=OUT K=0V\n'
                'D2 D D_SI A=0V K=OUT\n'
            )
        with open(lib, 'w', encoding='utf-8') as f:
            f.write(
                '* gmk: UNVERIFIED src=test-fixture-si\n'
                '.MODEL D_SI D (IS=2.5e-9 N=1.75 RS=0.5)\n'
                '* gmk: UNVERIFIED src=test-fixture-same\n'
                '.MODEL D_SAME D (IS=2.5e-9 N=1.75 RS=0.5)\n'
                '* gmk: UNVERIFIED src=test-fixture-ge\n'
                '.MODEL D_GE D (IS=2e-6 N=1.1 RS=5.0)\n'
            )
        return net, lib

    def test_model_swap_identical_model_is_bo_qua(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m2_swap_') as td:
            net, lib = self._make_clip_fixture(td)
            rep = os.path.join(td, 'swap_same.txt')
            r = _run_gmk(
                'model-swap', net, '--models', lib, '--ref', 'D_SI', '--alt', 'D_SAME',
                '--in', 'IN', '--out', 'OUT', '--f', '1000', '--levels', '-10,0', '--save', rep,
            )
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, f'out={out}')
            self.assertIn('# cmd:', out)
            self.assertIn('# netlist ', out)
            self.assertIn('BỎ QUA', out)
            self.assertTrue(os.path.isfile(rep))

    def test_model_swap_different_diode_by_ref_is_nghe_ra(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m2_swap_') as td:
            net, lib = self._make_clip_fixture(td)
            r = _run_gmk(
                'model-swap', net, '--models', lib, '--ref', 'D1', '--alt', 'D_GE',
                '--in', 'IN', '--out', 'OUT', '--f', '1000', '--levels', '-10,0',
            )
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, f'out={out}')
            self.assertIn('# cmd:', out)
            self.assertIn('# netlist ', out)
            self.assertIn('D1(', out)
            self.assertIn('NGHE RA', out)

    def test_model_swap_missing_alt_or_ref_fails_cleanly(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m2_swap_') as td:
            net, lib = self._make_clip_fixture(td)
            r1 = _run_gmk(
                'model-swap', net, '--models', lib, '--ref', 'D1', '--alt', 'NO_SUCH_MODEL',
                '--in', 'IN', '--out', 'OUT',
            )
            self.assertNotEqual(r1.returncode, 0)
            self.assertIn('NO_SUCH_MODEL', r1.stdout + r1.stderr)
            r2 = _run_gmk(
                'model-swap', net, '--models', lib, '--ref', 'NO_SUCH_REF', '--alt', 'D_GE',
                '--in', 'IN', '--out', 'OUT',
            )
            self.assertNotEqual(r2.returncode, 0)
            self.assertIn('NO_SUCH_REF', r2.stdout + r2.stderr)


if __name__ == '__main__':
    unittest.main(argv=sys.argv[:1], verbosity=2)
