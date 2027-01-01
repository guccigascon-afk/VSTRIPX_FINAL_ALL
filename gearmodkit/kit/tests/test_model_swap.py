"""Stdlib unit tests for gmk.model_swap (offline-safe, deterministic)."""
import cmath, contextlib, io, math, os, sys, tempfile, types, unittest
from unittest import mock

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools')
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from gmk import model_swap as ms


class _Arr(list):
    def _op(self, other, fn):
        if isinstance(other, (list, tuple)):
            return _Arr(fn(a, b) for a, b in zip(self, other))
        return _Arr(fn(a, other) for a in self)

    __mul__ = lambda self, o: self._op(o, lambda a, b: a * b)
    __rmul__ = lambda self, o: self._op(o, lambda a, b: b * a)
    __truediv__ = lambda self, o: self._op(o, lambda a, b: a / b)
    __sub__ = lambda self, o: self._op(o, lambda a, b: a - b)
    __pow__ = lambda self, p: _Arr(a ** p for a in self)

    def __getitem__(self, item):
        res = super().__getitem__(item)
        return _Arr(res) if isinstance(item, slice) else res


def _fake_np():
    def _rfft(seq):
        n = len(seq)
        return _Arr(sum(x * cmath.exp(-2j * math.pi * k * t / n) for t, x in enumerate(seq)) for k in range(n // 2 + 1))

    return types.SimpleNamespace(
        asarray=lambda seq, dtype=None: _Arr(float(x) for x in seq),
        arange=lambda n: _Arr(float(i) for i in range(int(n))),
        sin=lambda seq: _Arr(math.sin(x) for x in seq),
        abs=lambda seq: _Arr(abs(x) for x in seq),
        sqrt=math.sqrt,
        mean=lambda seq: (sum(seq) / len(seq)) if seq else 0.0,
        fft=types.SimpleNamespace(rfft=_rfft),
    )


def _fake_dk(cards):
    return types.SimpleNamespace(parse_models=lambda _path: cards)


class TestSwapNetlistText(unittest.TestCase):
    def _write(self, td, text, name='c.net'):
        p = os.path.join(td, name)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(text)
        return p

    def test_swap_by_ref_case_insensitive_preserves_comments(self):
        src = '# hdr\n  q1   C,B,E   2N3904   AREA=1.0  # drv\nQ2 C,B,E 2N3904\nR1 A,B 10k\n'
        with tempfile.TemporaryDirectory() as td:
            out, matched = ms._swap_netlist_text(self._write(td, src), 'Q1', 'BC547')
        self.assertEqual(matched, ['q1(2N3904->BC547)'])
        self.assertIn('  q1   C,B,E   BC547   AREA=1.0  # drv\n', out)
        self.assertIn('Q2 C,B,E 2N3904\n', out)

    def test_swap_by_model_name_replaces_all_matching_parts(self):
        src = 'Q1 N1,N2,0 2n3904\nQ2 N3,N4,0 2N3904 # hit\nQ3 N5,N6,0 2N2222\n.model 2N3904 NPN\n'
        with tempfile.TemporaryDirectory() as td:
            out, matched = ms._swap_netlist_text(self._write(td, src), '2N3904', 'BC550')
        self.assertEqual(matched, ['Q1(2n3904->BC550)', 'Q2(2N3904->BC550)'])
        self.assertIn('Q1 N1,N2,0 BC550\n', out)
        self.assertIn('Q2 N3,N4,0 BC550 # hit\n', out)
        self.assertIn('Q3 N5,N6,0 2N2222\n', out)
        self.assertIn('.model 2N3904 NPN\n', out)

    def test_swap_respects_board_section_and_global_header(self):
        src = (
            'Q0 G1,G2,0 2N3904\n'
            '.section MAIN # primary\n'
            'Q1 M1,M2,0 2N3904\n'
            '.section AUX\n'
            'Q2 A1,A2,0 2N3904\n'
            '.section\n'
            'Q3 X1,X2,0 2N3904\n'
        )
        with tempfile.TemporaryDirectory() as td:
            out, matched = ms._swap_netlist_text(self._write(td, src), '2N3904', 'BC547', board='MAIN')
        self.assertEqual(matched, ['Q0(2N3904->BC547)', 'Q1(2N3904->BC547)', 'Q3(2N3904->BC547)'])
        self.assertIn('Q2 A1,A2,0 2N3904\n', out)

    def test_swap_skips_short_blank_comment_and_directive_lines(self):
        src = '\n# Q1 C,B,E 2N3904\n.include lib.inc\nSHORT LINE\nR1 A\n'
        with tempfile.TemporaryDirectory() as td:
            out, matched = ms._swap_netlist_text(self._write(td, src), 'Q1', 'BC547')
        self.assertEqual((out, matched), (src, []))

    def test_swap_no_match_returns_original_text(self):
        src = 'Q1 C,B,E 2N2222\n'
        with tempfile.TemporaryDirectory() as td:
            out, matched = ms._swap_netlist_text(self._write(td, src), '2N3904', 'BC547')
        self.assertEqual((out, matched), (src, []))


class TestRunDkCase(unittest.TestCase):
    def test_collects_sweep_and_steady_state_waveforms(self):
        class _Model:
            dc_ok = True
            stats = {'iters': 3}

            def run(self, x):
                return _Arr(2.0 * v for v in x)

        rows = [(-20.0, -14.0, 6.0, [-80.0, -90.0], True, 0.1), (0.0, 6.0, 6.0, [-60.0, -70.0], True, 1.0)]
        with mock.patch.dict(sys.modules, {'numpy': _fake_np()}), \
             mock.patch.object(ms, 'dk_setup', return_value={'model': _Model(), 'ppc': 8}), \
             mock.patch.object(ms, 'dk_sweep', return_value=rows):
            sweep, wavs, dc_ok, stats, fs = ms._run_dk_case('a.net', {}, [-20.0, 0.0], 1000.0, 4, 2)
        self.assertTrue(dc_ok)
        self.assertEqual((stats, fs, sorted(sweep.keys())), ({'iters': 3}, 8000, [-20.0, 0.0]))
        self.assertAlmostEqual(sweep[0.0]['gain_db'], 6.0)
        self.assertAlmostEqual(sweep[0.0]['h2'], -60.0)
        self.assertAlmostEqual(sweep[0.0]['h3'], -70.0)
        self.assertEqual(len(wavs[0.0]), 16)
        self.assertAlmostEqual(wavs[0.0][2], 2.0, places=6)


class TestRunSpiceCase(unittest.TestCase):
    def _opt(self, **over):
        d = {
            '--gnd': '0V,GND', '--set': '', '--map': '', '--load': '',
            '--in': 'IN', '--out': 'OUT', '--rs': '0', '--board': None, '--models': 'm.lib',
        }
        d.update(over)
        return d

    def test_missing_ngspice_exits(self):
        with mock.patch.dict(sys.modules, {'numpy': _fake_np()}), \
             mock.patch.object(ms, 'ngspice_bin', return_value=None):
            with self.assertRaises(SystemExit) as cm:
                ms._run_spice_case('a.net', self._opt(), [-20.0], 1000.0, 4, 2, 16)
        self.assertIn('ngspice not found on PATH', str(cm.exception))

    def test_single_ended_gain_and_thd_math(self):
        ppc, ana, per, lev = 16, 2, 4, 0.0
        amp = math.sqrt(2.0) * 0.7746 * 10.0 ** (lev / 20.0)
        y = [2.0 * amp * math.sin(2.0 * math.pi * i / ppc) for i in range(per * ppc)]
        cap = {}

        def _deck(net, board, sets, models, fx, gnd, load, src, an):
            cap['src'], cap['an'] = src, an
            return 'DECK', None, None

        with mock.patch.dict(sys.modules, {'numpy': _fake_np()}), \
             mock.patch.object(ms, 'ngspice_bin', return_value='/usr/bin/ngspice'), \
             mock.patch.object(ms, 'spice_deck', side_effect=_deck), \
             mock.patch.object(ms, 'run_ngspice', return_value='OK'), \
             mock.patch.object(ms, 'ng_tran', return_value=y):
            sweep, wavs, dc_ok, stats, fs = ms._run_spice_case(
                'a.net', self._opt(**{'--out': 'OUT,GND'}), [lev], 1000.0, per, ana, ppc,
            )
        self.assertEqual((dc_ok, stats, fs, len(wavs[0.0])), (True, {}, 16000, ana * ppc))
        self.assertIn('V_IN0 IN 0 sin(', cap['src'])
        self.assertIn('wrdata y.txt v(OUT)', cap['an'])
        self.assertAlmostEqual(sweep[0.0]['gain_db'], 20.0 * math.log10(2.0), places=3)
        self.assertLess(sweep[0.0]['thd_pct'], 1e-6)

    def test_differential_source_resistance_and_gnd_mapping(self):
        cap = {}
        opt = self._opt(**{'--in': 'INP,INN', '--out': 'OUTP,OUTN', '--rs': '600', '--set': 'R1=1k'})

        def _deck(net, board, sets, models, fx, gnd, load, src, an):
            cap['sets'], cap['src'], cap['an'] = sets, src, an
            return 'DECK', None, None

        with mock.patch.dict(sys.modules, {'numpy': _fake_np()}), \
             mock.patch.object(ms, 'ngspice_bin', return_value='/usr/bin/ngspice'), \
             mock.patch.object(ms, 'spice_deck', side_effect=_deck), \
             mock.patch.object(ms, 'run_ngspice', return_value='OK'), \
             mock.patch.object(ms, 'ng_tran', return_value=[0.0] * 32):
            ms._run_spice_case('a.net', opt, [-20.0], 1000.0, 2, 1, 16)
        self.assertEqual(cap['sets'], {'R1': '1k'})
        self.assertIn('R_GMKSRC0 gmk_src0 INP 300', cap['src'])
        self.assertIn('R_GMKSRC1 gmk_src1 INN 300', cap['src'])
        self.assertIn('V_IN1 gmk_src1 0 sin(', cap['src'])
        self.assertIn('linearize v(OUTP) v(OUTN)', cap['an'])
        self.assertIn('wrdata y.txt v(OUTP)-v(OUTN)', cap['an'])

    def test_tmpdir_cleaned_up_on_error(self):
        created = []
        real_mkdtemp = tempfile.mkdtemp

        def _track(**kw):
            d = real_mkdtemp(**kw)
            created.append(d)
            return d

        with mock.patch.dict(sys.modules, {'numpy': _fake_np()}), \
             mock.patch.object(ms, 'ngspice_bin', return_value='/usr/bin/ngspice'), \
             mock.patch.object(ms, 'spice_deck', return_value=('DECK', None, None)), \
             mock.patch.object(ms, 'run_ngspice', side_effect=RuntimeError('boom')), \
             mock.patch.object(tempfile, 'mkdtemp', side_effect=_track):
            with self.assertRaises(RuntimeError):
                ms._run_spice_case('a.net', self._opt(), [-20.0], 1000.0, 2, 1, 16)
        self.assertEqual(len(created), 1)
        self.assertFalse(os.path.exists(created[0]))


class TestCmdModelSwap(unittest.TestCase):
    def _files(self, td, net_text='Q1 C,B,E 2N3904\n'):
        net, lib = os.path.join(td, 'c.net'), os.path.join(td, 'm.lib')
        with open(net, 'w', encoding='utf-8') as f:
            f.write(net_text)
        with open(lib, 'w', encoding='utf-8') as f:
            f.write('.model BC547 NPN\n')
        return net, lib

    def _run(self, args, cards=None):
        buf = io.StringIO()
        with mock.patch.dict(sys.modules, {'dk_engine': _fake_dk(cards if cards is not None else {'BC547': {}}), 'numpy': _fake_np()}), \
             contextlib.redirect_stdout(buf):
            with self.assertRaises(SystemExit) as cm:
                ms.cmd_model_swap(args)
        return cm.exception.code, buf.getvalue()

    def test_missing_required_args_exits_nonzero(self):
        code, _ = self._run(['only_net.net'])
        self.assertNotEqual(code, 0)

    def test_missing_netlist_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            _, lib = self._files(td)
            code, _ = self._run([os.path.join(td, 'no.net'), '--models', lib, '--ref', 'Q1', '--alt', 'BC547', '--in', 'IN', '--out', 'OUT'])
        self.assertIn('netlist not found', str(code))

    def test_missing_models_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            net, _ = self._files(td)
            code, _ = self._run([net, '--models', os.path.join(td, 'no.lib'), '--ref', 'Q1', '--alt', 'BC547', '--in', 'IN', '--out', 'OUT'])
        self.assertIn('models library not found', str(code))

    def test_invalid_engine_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            net, lib = self._files(td)
            code, _ = self._run([net, '--models', lib, '--ref', 'Q1', '--alt', 'BC547', '--in', 'IN', '--out', 'OUT', '--engine', 'bad'])
        self.assertIn('--engine must be dk or spice', str(code))

    def test_unknown_alt_model_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            net, lib = self._files(td)
            code, _ = self._run([net, '--models', lib, '--ref', 'Q1', '--alt', 'NOPE', '--in', 'IN', '--out', 'OUT'])
        self.assertIn('alt model NOPE not found', str(code))

    def test_no_matching_ref_with_board_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            net, lib = self._files(td, '.section OTHER\nQ1 C,B,E 2N3904\n')
            code, _ = self._run([net, '--models', lib, '--ref', 'Q1', '--alt', 'BC547', '--in', 'IN', '--out', 'OUT', '--board', 'MAIN'])
        self.assertIn("no part or model matching 'Q1'", str(code))
        self.assertIn('on board MAIN', str(code))

    def test_dk_identical_verdict_bo_qua_and_save(self):
        sw = {-20.0: {'in_dbu': -20.0, 'out_dbu': -14.0, 'gain_db': 6.0, 'thd_pct': 0.01, 'h2': -80.0}}
        wav = {-20.0: _Arr([1.0, -1.0, 1.0, -1.0])}
        with tempfile.TemporaryDirectory() as td:
            net, lib = self._files(td)
            save = os.path.join(td, 'nested', 'out.txt')
            with mock.patch.object(ms, '_run_dk_case', return_value=(sw, wav, True, {}, 8000)):
                code, out = self._run([net, '--models', lib, '--ref', 'Q1', '--alt', 'BC547', '--in', 'IN', '--out', 'OUT', '--levels', '-20', '--save', save])
            with open(save, encoding='utf-8') as f:
                saved = f.read()
        self.assertEqual(code, 0)
        self.assertIn('=> BỎ QUA (model-swap Q1 -> BC547)', out)
        self.assertIn('# swap Q1 -> BC547: Q1(2N3904->BC547)', out)
        self.assertEqual(saved, out)

    def test_dk_audible_diff_warns_dc_op_and_propagates_ear_row(self):
        sw_a = {0.0: {'in_dbu': 0.0, 'out_dbu': 6.0, 'gain_db': 6.0, 'thd_pct': 0.01, 'h2': -80.0}}
        sw_b = {0.0: {'in_dbu': 0.0, 'out_dbu': 9.0, 'gain_db': 9.0, 'thd_pct': 0.50, 'h2': -46.0}}
        wav_a = {0.0: _Arr([1.0, -1.0, 1.0, -1.0])}
        wav_b = {0.0: _Arr([1.4, -1.4, 1.4, -1.4])}
        with tempfile.TemporaryDirectory() as td:
            net, lib = self._files(td)
            with mock.patch.object(ms, '_run_dk_case', side_effect=[(sw_a, wav_a, True, {}, 8000), (sw_b, wav_b, True, {}, 8000)]), \
                 mock.patch.object(ms, 'compare_sweep', side_effect=lambda _a, _b, eo: eo['rows'].append('H2: +34.0 dB | SỬA')):
                code, out = self._run([net, '--models', lib, '--ref', 'Q1', '--alt', 'BC547', '--in', 'IN', '--out', 'OUT', '--levels', '0'])
        self.assertEqual(code, 0)
        self.assertIn('ear SỬA', out)
        self.assertIn('=> NGHE RA (model-swap Q1 -> BC547)', out)

    def test_dk_dc_op_non_convergence_fails_closed(self):
        sw = {0.0: {'in_dbu': 0.0, 'out_dbu': 6.0, 'gain_db': 6.0, 'thd_pct': 0.01, 'h2': -80.0}}
        wav = {0.0: _Arr([1.0, -1.0, 1.0, -1.0])}
        with tempfile.TemporaryDirectory() as td:
            net, lib = self._files(td)
            with mock.patch.object(ms, '_run_dk_case', side_effect=[(sw, wav, False, {}, 8000), (sw, wav, True, {}, 8000)]):
                code, out = self._run([net, '--models', lib, '--ref', 'Q1', '--alt', 'BC547', '--in', 'IN', '--out', 'OUT', '--levels', '0'])
        self.assertNotEqual(code, 0)
        self.assertNotIn('=> BỎ QUA', out)
        self.assertIn('FAIL model-swap', str(code))

    def test_dk_non_finite_gain_thd_wav_fails_closed(self):
        wav_ok = {0.0: _Arr([1.0, -1.0, 1.0, -1.0])}
        sw_ok = {0.0: {'in_dbu': 0.0, 'out_dbu': 6.0, 'gain_db': 6.0, 'thd_pct': 0.01, 'h2': -80.0}}
        cases = [
            ('nan_gain', {0.0: {'in_dbu': 0.0, 'out_dbu': 6.0, 'gain_db': float('nan'), 'thd_pct': 0.01, 'h2': -80.0}}, wav_ok),
            ('inf_thd', {0.0: {'in_dbu': 0.0, 'out_dbu': 6.0, 'gain_db': 6.0, 'thd_pct': float('inf'), 'h2': -80.0}}, wav_ok),
            ('nan_wav', sw_ok, {0.0: _Arr([1.0, float('nan'), 1.0, -1.0])}),
        ]
        for label, sw_b, wav_b in cases:
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as td:
                    net, lib = self._files(td)
                    with mock.patch.object(ms, '_run_dk_case', side_effect=[(sw_ok, wav_ok, True, {}, 8000), (sw_b, wav_b, True, {}, 8000)]):
                        code, out = self._run([net, '--models', lib, '--ref', 'Q1', '--alt', 'BC547', '--in', 'IN', '--out', 'OUT', '--levels', '0'])
                self.assertNotEqual(code, 0)
                self.assertNotIn('=> BỎ QUA', out)
                self.assertIn('FAIL model-swap', str(code))

    def test_spice_engine_passes_ppc_and_expands_per(self):
        sw = {0.0: {'in_dbu': 0.0, 'out_dbu': 0.0, 'gain_db': 0.0, 'thd_pct': 0.01, 'h2': -100.0}}
        wav = {0.0: _Arr([1.0, -1.0, 1.0, -1.0])}
        seen = []

        def _sp(_net, _opt, _levs, _f, per, ana, ppc):
            seen.append((per, ana, ppc))
            return sw, wav, True, {}, int(1000 * ppc)

        with tempfile.TemporaryDirectory() as td:
            net, lib = self._files(td)
            with mock.patch.object(ms, '_run_spice_case', side_effect=_sp):
                code, out = self._run([
                    net, '--models', lib, '--ref', 'Q1', '--alt', 'BC547', '--in', 'IN', '--out', 'OUT',
                    '--engine', 'spice', '--levels', '0', '--per', '5', '--ana', '10', '--ppc', '128',
                ])
        self.assertEqual((code, seen), (0, [(20, 10, 128), (20, 10, 128)]))
        self.assertIn('engine spice', out)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
