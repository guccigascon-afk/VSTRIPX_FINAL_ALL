"""Stdlib unittest suite for gmk.dk.emit."""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.join(os.path.dirname(TESTS_DIR), 'tools')
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from gmk.core import KIT, sha
from gmk.dk import emit


class _FakeMat:
    def __init__(self, rows):
        self._d = [[float(x) for x in r] for r in rows]
        self.shape = (len(self._d), len(self._d[0]) if self._d else 0)
    def copy(self): return _FakeMat([list(r) for r in self._d])
    def __getitem__(self, key): return self._d[key[0]][key[1]]
    def __setitem__(self, key, val): self._d[key[0]][key[1]] = float(val)


class _FakeVec:
    def __init__(self, vals): self._d = [float(x) for x in vals]
    def __len__(self): return len(self._d)
    def __getitem__(self, idx): return self._d[idx]


class _FakeNp:
    @staticmethod
    def nonzero(obj):
        if isinstance(obj, _FakeMat):
            rs, cs = [], []
            for i in range(obj.shape[0]):
                for j in range(obj.shape[1]):
                    if obj._d[i][j] != 0.0: rs.append(i); cs.append(j)
            return (rs, cs)
        return ([i for i, v in enumerate(obj) if v != 0.0],)


def _base_opt(outdir, **extra):
    opt = {'--outdir': outdir, '--name': 'tst', '--config': 'MAIN=', '--models': '', '--map': '', '--board': '',
           '--set': '', '--rs': '0', '--load': '', '--gnd': 'GND', '--no-sym-fold': True, '--table': '',
           '--table-fs': '', '--table-vin': '', '--os': '8', '--vfs-in': '1'}
    opt.update(extra)
    return opt


def _make_state(M=2, gshift=0.0, bEc=None, el=None, devs=None, unsup=None):
    nodes = {'A': 0, 'B': 1}
    return {
        'm': {'M': M, 'G': _FakeMat([[1.0, 0.0], [0.0, 1.0]]), 'U': _FakeMat([[1.0, 0.0], [0.0, 0.0]]),
              'Q': _FakeMat([[0.0, 1.0], [0.0, 0.0]]), 'bu': _FakeVec([1.0, 0.0]), 'bdc': _FakeVec([0.0, 0.5]),
              'd': _FakeVec([0.0]), 'gshift': gshift, 'ix': lambda n: nodes.get(n, -1)},
        'model': SimpleNamespace(Nv=_FakeMat([[1.0, 0.0]]), Ni=_FakeMat([[0.0, 1.0]])),
        'el': el if el is not None else [], 'devs': devs if devs is not None else [],
        'unsup': unsup if unsup is not None else [], 'bEc': bEc,
    }


def _emit_patches(rows, setup_fn, fold_fn=None, args_fn=None, highway_place=None):
    stack = [
        mock.patch.dict(sys.modules, {'numpy': _FakeNp}),
        mock.patch.object(emit.audit_netlist, 'read', return_value=(rows, {})),
        mock.patch.object(emit, 'dk_setup', side_effect=setup_fn),
        mock.patch.object(emit, 'grid_bias_warn', return_value=None),
        mock.patch.object(emit, 'full_scale_warn', return_value=[]),
        mock.patch.object(emit, 'pots_live', return_value=None),
        mock.patch.object(emit, 'args_line', side_effect=args_fn or (lambda *a: ['// gmk dk args: tst'])),
        mock.patch.object(emit.highway, 'place', side_effect=highway_place or (lambda *a: None)),
    ]
    if fold_fn is not None:
        stack.append(mock.patch.object(emit, 'fold_parallel_symmetry', side_effect=fold_fn))
    return stack


class TestWithTablesApply(unittest.TestCase):
    def test_has_ec_false_gs_false_inserts_padding_once(self):
        orig = ['inline const gmkdk::Config cfg_A = {..., {0.5}};']
        tail = [(0, False, True, 'A', False)]
        out = emit.with_tables_apply(orig, tail, 0, {48000.0: 'tab48', 96000.0: 'tab96'})
        self.assertEqual(out[0], 'inline const gmkdk::Config cfg_A = {..., {0.5}, {}, 0.0, 0.0, {tab48,tab96}};')
        self.assertEqual(orig[0], 'inline const gmkdk::Config cfg_A = {..., {0.5}};')

    def test_has_ec_false_gs_true_does_not_repeat_padding(self):
        # Mandatory mutant kill for emit.py:167: gs=True MUST NOT insert ', {}, 0.0, 0.0' again.
        orig = ['inline const gmkdk::Config cfg_B = {..., {0.5}, {}, 0.0, 0.001};']
        tail = [(0, True, True, 'B', False)]
        out = emit.with_tables_apply(orig, tail, 0, {96000.0: 'tab96'})
        self.assertEqual(out[0], 'inline const gmkdk::Config cfg_B = {..., {0.5}, {}, 0.0, 0.001, {tab96}};')
        self.assertEqual(out[0].count('{}, 0.0'), 1)
        self.assertNotIn(', {}, 0.0, 0.0, {tab96}', out[0])

    def test_has_ec_false_gs_true_and_false_empty_tabs(self):
        ls_no_gs = ['cfg = {x}};']
        out_no_gs = emit.with_tables_apply(ls_no_gs, [(0, False, True, 'A', False)], 0, {})
        self.assertEqual(out_no_gs[0], 'cfg = {x}, {}, 0.0, 0.0, {}};')

        ls_gs = ['cfg = {x}, {}, 0.0, 0.25};']
        out_gs = emit.with_tables_apply(ls_gs, [(0, True, True, 'B', False)], 0, {})
        self.assertEqual(out_gs[0], 'cfg = {x}, {}, 0.0, 0.25, {}};')

    def test_has_ec_true_replaces_stereo_link_placeholder(self):
        for gs in (False, True):
            with self.subTest(gs=gs):
                ls = ['cfg = {x}, {}, 0.0, 0.0, {}, true, {{0,0,1.5}}};']
                tail = [(0, gs, True, 'SL', True)]
                out = emit.with_tables_apply(ls, tail, 0, {48000.0: 't1', 96000.0: 't2'})
                self.assertEqual(out[0], 'cfg = {x}, {}, 0.0, 0.0, {t1,t2}, true, {{0,0,1.5}}};')

    def test_has_ec_true_empty_tabs(self):
        ls = ['cfg = {x}, {}, 0.0, 0.0, {}, true, {{0,0,2.0}}};']
        out = emit.with_tables_apply(ls, [(0, False, True, 'SL', True)], 0, {})
        self.assertEqual(out[0], 'cfg = {x}, {}, 0.0, 0.0, {}, true, {{0,0,2.0}}};')

    def test_has_ec_true_bad_tail_raises(self):
        ls = ['cfg = {x}, {}, 0.0, 0.0};']
        with self.assertRaisesRegex(AssertionError, 'unexpected stereo-link Config tail'):
            emit.with_tables_apply(ls, [(0, False, True, 'BAD', True)], 0, {48000.0: 't1'})

    def test_legacy_4tuple_tail_defaults_has_ec_false(self):
        ls = ['cfg = {x}};']
        out = emit.with_tables_apply(ls, [(0, False, True, 'LEG')], 0, {48000.0: 't'})
        self.assertEqual(out[0], 'cfg = {x}, {}, 0.0, 0.0, {t}};')

    def test_missing_closing_brace_semicolon_raises(self):
        with self.assertRaises(AssertionError):
            emit.with_tables_apply(['cfg = {x}'], [(0, False, True, 'BAD', False)], 0, {})


class TestEmitTables(unittest.TestCase):
    def test_rejects_per_stage_table_vin(self):
        opt = _base_opt('/tmp', **{'--table': 'auto', '--table-vin': 'S1=0.5'})
        buf = io.StringIO()
        with redirect_stderr(buf), self.assertRaises(SystemExit) as ctx:
            emit._emit_tables(['cfg = {x}};'], [(0, False, True, 'A', False)], opt, '/tmp', 'ns', 'x.net', [('A', '')])
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn('--table-vin S<n>=<vin>', buf.getvalue())

    def test_skips_live_pot_config_and_emits_fixed_config(self):
        lines = [
            'cfg0 = {a}};',
            'cfg1 = {b}, {}, 0.0, 0.1};',
        ]
        tail = [
            (0, False, False, 'POTCFG', False),
            (1, True, True, 'FIXCFG', False),
        ]
        opt = _base_opt('/tmp', **{'--table': '2,3,256', '--table-fs': '96000,192000', '--table-vin': '2.5'})
        seen = {}

        def fake_make(build, ns, idx, rates, k, r, N, vin, log=print):
            seen['args'] = (ns, idx, rates, k, r, N, vin)
            d_empty = build({})
            seen['empty_hdr'] = Path(d_empty, f'{ns}_dk.h').read_text(encoding='utf-8')
            seen['rt_copied'] = Path(d_empty, 'gmk_dk_runtime.h').is_file()
            d_tab = build({96000.0: 'TAB96'})
            seen['tab_hdr'] = Path(d_tab, f'{ns}_dk.h').read_text(encoding='utf-8')
            seen['tmp_dirs'] = (d_empty, d_tab)
            return {96000.0: 'TAB96', 192000.0: 'TAB192'}

        buf = io.StringIO()
        with mock.patch('gmk.tablegen.make', side_effect=fake_make), redirect_stdout(buf):
            out = emit._emit_tables(lines, tail, opt, '/tmp', 'ns', 'x.net', [('POTCFG', ''), ('FIXCFG', '')])

        self.assertIn('WARN --table: config POTCFG has live pots', buf.getvalue())
        self.assertEqual(seen['args'], ('ns', 1, [96000.0, 192000.0], 2, 3, 256, 2.5))
        self.assertTrue(seen['rt_copied'])
        self.assertIn('cfg1 = {b}, {}, 0.0, 0.1};', seen['empty_hdr'])
        self.assertIn('cfg1 = {b}, {}, 0.0, 0.1, {TAB96}};', seen['tab_hdr'])
        for d in seen['tmp_dirs']:
            self.assertFalse(os.path.exists(d))
        self.assertEqual(out[0], 'cfg0 = {a}};')
        self.assertEqual(out[1], 'cfg1 = {b}, {}, 0.0, 0.1, {TAB96,TAB192}};')

    def test_tablegen_exception_falls_back_to_newton(self):
        lines = ['cfg0 = {a}};']
        tail = [(0, False, True, 'ERRCFG', False)]
        opt = _base_opt('/tmp', **{'--table': 'auto', '--table-fs': '48000'})
        buf = io.StringIO()
        with mock.patch('gmk.tablegen.make', side_effect=RuntimeError('boom')), redirect_stdout(buf):
            out = emit._emit_tables(lines, tail, opt, '/tmp', 'ns', 'x.net', [('ERRCFG', '')])
        self.assertIn('WARN --table config ERRCFG: boom: Newton', buf.getvalue())
        self.assertEqual(out, lines)


class TestDkEmit(unittest.TestCase):
    def test_missing_outdir_exits(self):
        with mock.patch.dict(sys.modules, {'numpy': _FakeNp}):
            with self.assertRaises(SystemExit) as ctx:
                emit.dk_emit('x.net', _base_opt(''))
        self.assertIn('--outdir', str(ctx.exception))

    def test_missing_config_exits(self):
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.dict(sys.modules, {'numpy': _FakeNp}):
                with self.assertRaises(SystemExit) as ctx:
                    emit.dk_emit('x.net', _base_opt(td, **{'--config': ''}))
        self.assertIn('--config', str(ctx.exception))

    def test_unsup_exits(self):
        with tempfile.TemporaryDirectory() as td:
            net = Path(td, 'x.net')
            net.write_text('# test\n', encoding='utf-8')
            patches = _emit_patches({}, lambda *a: _make_state(unsup=['U1']))
            with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], patches[7]:
                with self.assertRaises(SystemExit) as ctx:
                    emit.dk_emit(str(net), _base_opt(os.path.join(td, 'out')))
        self.assertIn('FAIL MAIN: not modelled in dk:', str(ctx.exception))

    def test_happy_path_pots_devices_symfold_and_tails(self):
        with tempfile.TemporaryDirectory() as td:
            net = Path(td, 'x.net')
            net.write_text('# circuit\n', encoding='utf-8')
            models = Path(td, 'm.lib')
            models.write_text('* models\n', encoding='utf-8')
            mp = Path(td, 'm.tsv')
            mp.write_text('k\tv\n', encoding='utf-8')
            outdir = os.path.join(td, 'out')

            rows = {
                ('B1', 'VR1A'): ('POT', '10k', {}), ('B1', 'VR1B'): ('POT', '10k', {}),
                ('B2', 'R_OTHER'): ('POT', '1k', {}), ('B1', 'VR2'): ('POT', '5k@0.2', {}),
            }
            devs = [
                {'kind': 'D', 'k': 0, 'p': dict.fromkeys(('IS', 'N', 'RS'), 1.0)},
                {'kind': 'Q', 'k': 1, 'p': dict.fromkeys(('IS', 'BF', 'BR', 'NF', 'NR', 'VAF', 'VAR', 'RB', 'RC', 'RE'), 1.0)},
                {'kind': 'J', 'k': 2, 'p': dict.fromkeys(('VTO', 'BETA', 'LAMBDA', 'IS', 'N', 'RD', 'RS'), 1.0)},
                {'kind': 'V', 'k': 3, 'p': dict.fromkeys(('MU', 'EX', 'KG1', 'KP', 'KVB', 'ISG', 'NG', 'GG', 'XI', 'CG'), 1.0)},
                {'kind': 'OPAMP', 'k': 4, 'p': dict.fromkeys(('A0', 'VSL', 'VMID', 'VHALF'), 1.0)},
                {'kind': 'OPAMP_O', 'k': 5, 'p': dict.fromkeys(('VMID', 'VHALF'), 1.0)},
                {'kind': 'OPTO', 'k': 6, 'p': dict.fromkeys(('IS_LED', 'N_LED', 'R_LED', 'I_REF', 'R_DARK', 'R_ON', 'GAMMA', 'TAU_A', 'TAU_R'), 1.0)},
                {'kind': 'VCA', 'k': 7, 'p': dict.fromkeys(('EC_MV', 'R_IN', 'I_MAX'), 1.0)},
                {'kind': 'OTA', 'k': 8, 'p': dict.fromkeys(('VT_OTA', 'IS_ABC', 'N_ABC'), 1.0)},
                {'kind': 'PENTODE', 'k': 9, 'p': dict.fromkeys(('MU', 'EX', 'KG1', 'KG2', 'KP', 'KVB', 'VGS', 'ISG', 'NG', 'GG', 'XI', 'CG'), 1.0)},
                {'kind': 'M', 'k': 10, 'p': dict.fromkeys(('VTO', 'KP', 'LAMBDA', 'RD', 'RS', 'CG', 'CD', 'IS_BD', 'N_BD'), 1.0)},
                {'kind': 'CORE', 'k': 11, 'p': dict.fromkeys(('IS', 'A', 'C', 'K', 'ALPHA', 'MS', 'AREA', 'LEN', 'N', 'RP', 'GAP'), 1.0)},
            ]
            el = [
                ('R', 'VR1A.HI', 'A', 'B', 1000.0), ('R', 'VR1B.LO', 'A', 'GND', 1000.0),
                ('R', 'VR1A.LO', 'GND', 'GND', 1000.0), ('R', 'RFIXED', 'A', 'B', 1000.0), ('C', 'C1', 'A', 'B', 1e-6),
            ]
            states = {
                'CFG1': _make_state(M=2, gshift=0.0, bEc=None, el=el, devs=devs),
                'CFG2': _make_state(M=2, gshift=0.02, bEc=None, el=[], devs=[]),
                'CFG3': _make_state(M=2, gshift=0.01, bEc=_FakeVec([0.0, 2.0]), el=[], devs=[]),
            }
            seen_cfg = []
            def fake_setup(n, o):
                name = ['CFG1', 'CFG2', 'CFG3'][len(seen_cfg)]
                seen_cfg.append(o['--set'])
                return states[name]
            placed = []
            buf = io.StringIO()
            opt = _base_opt(outdir, **{'--name': 'myns', '--board': 'B1', '--models': str(models), '--map': str(mp),
                                       '--config': 'CFG1=VR1=1.5;CFG2=;CFG3=', '--no-sym-fold': False, '--load': '100k', '--rs': '150'})
            patches = _emit_patches(rows, fake_setup, fold_fn=lambda S, r, lp, g: (S, ['merged VR1A+VR1B']),
                                    highway_place=lambda d, m: placed.append((d, m)))
            with (
                patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], patches[7], patches[8],
                mock.patch.object(emit, 'bjt_params', return_value=[1.0] * 10),
                mock.patch.object(emit, 'diode_params', return_value=[1.0] * 4),
                mock.patch.object(emit, 'mosfet_params', return_value=[1.0] * 6),
                mock.patch.object(emit, 'pentode_params', return_value=[1.0] * 12),
                mock.patch.object(emit, 'core_params', return_value=(2, [1.0] * 8)),
                redirect_stdout(buf),
            ):
                emit.dk_emit(str(net), opt)

            hdr = Path(outdir, 'myns_dk.h').read_text(encoding='utf-8')
            self.assertIn('// GENERATED by gmk', hdr)
            self.assertIn('// gmk dk inputs', hdr)
            self.assertIn('// gmk dk circuit | rs 150 | load 100k | gnd GND', hdr)
            self.assertIn('namespace myns {', hdr)
            self.assertIn('potGroups[] = {"VR1"};', hdr)
            self.assertIn('nPotGroups = 1;', hdr)
            self.assertIn('// sym-fold: merged VR1A+VR1B', hdr)
            self.assertIn('inline const gmkdk::Config cfg_CFG1 =', hdr)
            self.assertIn('{1.0}};', hdr)
            self.assertIn('inline const gmkdk::Config cfg_CFG2 =', hdr)
            self.assertIn(', {}, 0.0, 0.02};', hdr)
            self.assertIn('inline const gmkdk::Config cfg_CFG3 =', hdr)
            self.assertIn(', {}, 0.0, 0.01, {}, true, {{1,0,2.0}}};', hdr)
            self.assertIn('constexpr int nConfigs = 3;', hdr)
            self.assertIn('constexpr unsigned kDevMask = 0xfffu;', hdr)
            self.assertEqual(placed, [(outdir, 0xFFF)])
            self.assertTrue(Path(outdir, 'gmk_dk_runtime.h').is_file())
            self.assertIn('myns_dk.h: 3 configs, pot groups [\'VR1\']', buf.getvalue())

    def test_runtime_backup_only_when_sha_differs(self):
        kit_rt = Path(KIT, 'templates', 'gmk_dk_runtime.h')
        kit_bytes = kit_rt.read_bytes()
        with tempfile.TemporaryDirectory() as td:
            net = Path(td, 'x.net')
            net.write_text('# circuit\n', encoding='utf-8')
            outdir = os.path.join(td, 'out')
            os.makedirs(outdir)
            dst_rt = Path(outdir, 'gmk_dk_runtime.h')

            # Case 1: different SHA -> backup created and WARN printed.
            dst_rt.write_bytes(b'// hand-edited runtime\n')
            old_sha8 = sha(str(dst_rt), 8)
            patches = _emit_patches({}, lambda *a: _make_state())
            buf1 = io.StringIO()
            with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], patches[7], redirect_stdout(buf1):
                emit.dk_emit(str(net), _base_opt(outdir))
            bak = Path(outdir, '.gmk_bak', f'gmk_dk_runtime.h.bak-{old_sha8}')
            self.assertTrue(bak.is_file())
            self.assertEqual(bak.read_bytes(), b'// hand-edited runtime\n')
            self.assertEqual(dst_rt.read_bytes(), kit_bytes)
            self.assertIn('WARN gmk_dk_runtime.h in', buf1.getvalue())

            # Case 2: matching SHA -> no backup created and no WARN printed.
            outdir2 = os.path.join(td, 'out2')
            os.makedirs(outdir2)
            Path(outdir2, 'gmk_dk_runtime.h').write_bytes(kit_bytes)
            patches2 = _emit_patches({}, lambda *a: _make_state())
            buf2 = io.StringIO()
            with patches2[0], patches2[1], patches2[2], patches2[3], patches2[4], patches2[5], patches2[6], patches2[7], redirect_stdout(buf2):
                emit.dk_emit(str(net), _base_opt(outdir2))
            self.assertFalse(Path(outdir2, '.gmk_bak').exists())
            self.assertNotIn('WARN gmk_dk_runtime.h', buf2.getvalue())

    def test_dk_emit_dispatches_to_emit_tables(self):
        with tempfile.TemporaryDirectory() as td:
            net = Path(td, 'x.net')
            net.write_text('# circuit\n', encoding='utf-8')
            outdir = os.path.join(td, 'out')
            patches = _emit_patches({}, lambda *a: _make_state())
            with (
                patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], patches[7],
                mock.patch.object(emit, '_emit_tables', side_effect=lambda ls, *a: ls + ['// TABLED']) as m_tbl,
                redirect_stdout(io.StringIO()),
            ):
                emit.dk_emit(str(net), _base_opt(outdir, **{'--table': 'auto'}))
            m_tbl.assert_called_once()
            self.assertIn('// TABLED', Path(outdir, 'tst_dk.h').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
