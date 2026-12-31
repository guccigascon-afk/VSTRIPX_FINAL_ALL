#!/usr/bin/env python3
"""Wave 3 Worker 2 TDD unit tests:
- Isothermal diode I_S(T) in dk_engine.py, dk/emit.py, and dk/common.py
- Chan RPAR resistor emission in dk/setup.py before dk.build
- --inner-steps validation, --table fail-fast, kLatencyOs guards (s=1,2,4,8 and once=true at kOsMax=2), CompModel.h InnerSteps emission
- ospick.py forwarding --inner-steps to dk bridge
- --stereo-link emission (GMK_DK_BRIDGE_SC, sc_, setEc, bEc, with_tables_apply safety)
- OPTO p[11..14] parity across emit.py, common.py, and dk_engine.py
- MOSFET kind=11 smoke test + Jacobian finite-difference check + dk match support
- Guard verifying dk_engine.py:144 is untouched
"""
import math
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
TOOLS = os.path.join(KIT, 'tools')
GMK = os.path.join(TOOLS, 'gmk.py')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import dk_engine as dk
from gmk.dk.bridge import dk_bridge, inner_steps_latency_2x
from gmk.dk.common import _config_cpp_literal
from gmk.dk.emit import dk_emit, with_tables_apply
from gmk.dk.setup import dk_setup


def _extract_dev_pv(header_text, kind_num):
    """Extract the 17-float parameter array of the first device with the given kind."""
    m = re.search(rf'\{{{kind_num},\d+,\{{([^}}]+)\}}', header_text)
    if not m:
        return None
    return [float(x) for x in m.group(1).split(',')]


def _write_comp_base(dsp_dir):
    src = os.path.join(dsp_dir, 'source')
    os.makedirs(src, exist_ok=True)
    with open(os.path.join(src, 'Params.h'), 'w', encoding='utf-8') as f:
        f.write(
            '#pragma once\n'
            'inline constexpr int kParamCount=1;\n'
            'static_assert(kParamCount>0,"ok");\n'
        )
    with open(os.path.join(src, 'Block.h'), 'w', encoding='utf-8') as f:
        f.write('#pragma once\n')
    with open(os.path.join(src, 'Transport.h'), 'w', encoding='utf-8') as f:
        f.write('#pragma once\n')
    return src


def _diode_fixture(td):
    net = os.path.join(td, 'd.net')
    lib = os.path.join(td, 'd.lib')
    with open(net, 'w', encoding='utf-8') as f:
        f.write('R1 R 1k 1=IN 2=OUT\nD1 D DTEST A=OUT K=0V\n')
    with open(lib, 'w', encoding='utf-8') as f:
        f.write('* gmk: UNVERIFIED src=test\n.MODEL DTEST D (IS=1e-14 N=1.2 RS=0.5 EG=1.11 XTI=3.0 TNOM=27.0)\n')
    return net, lib


def _base_opt(lib, **extra):
    opt = {
        '--board': None, '--set': '', '--close': '', '--gnd': '0V,GND', '--map': '',
        '--models': lib, '--load': '', '--in': 'IN', '--out': 'OUT', '--f': '1000',
        '--levels': '0', '--per': '30', '--ana': '10', '--ppc': 'auto', '--csv': None,
        '--print': '', '--rs': '0', '--core': 'on', '--at': '', '--linearize': '',
        '--param': None, '--target': None, '--fit': '', '--config': 'MAIN=',
        '--outdir': None, '--name': 'tmod', '--table': '', '--table-fs': '',
        '--table-vin': '', '--opamp': '', '--os': '4', '--os-max': None,
        '--inner-steps': '0', '--stereo-link': '', '--vfs-in': '1', '--vfs-out': '1',
        '--names': '', '--cut': '', '--no-sym-fold': True, '--temp': '27',
    }
    opt.update(extra)
    return opt


class TestIsothermalDiode(unittest.TestCase):
    def test_diode_is_at_identity_and_85c_physics(self):
        is0, n = 1e-14, 1.2
        is_27, n_27 = dk.diode_is_at(is0, n, 27.0)
        self.assertEqual(is_27, is0)
        self.assertEqual(n_27, n)

        is_85, n_85 = dk.diode_is_at(is0, n, 85.0, eg=1.11, xti=3.0, tnom=27.0)
        self.assertGreater(is_85, is0 * 100.0)
        self.assertAlmostEqual(n_85 * dk.VT_27, n * dk.vt_at(85.0), places=15)

    def test_emit_and_common_bake_identical_diode_is_and_n(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m3a_dio_') as td:
            net, lib = _diode_fixture(td)
            out_dir = os.path.join(td, 'out')
            opt = _base_opt(lib, **{'--outdir': out_dir, '--temp': '85'})
            dk_emit(net, opt)
            with open(os.path.join(out_dir, 'tmod_dk.h'), encoding='utf-8') as f:
                hdr = f.read()
            pv_emit = _extract_dev_pv(hdr, 0)

            S = dk_setup(net, opt)
            expr, _, _, _, _ = _config_cpp_literal('MAIN', S, {}, [], [], [], temp_c=85.0)
            pv_common = _extract_dev_pv(expr, 0)

            is_exp, n_exp = dk.diode_is_at(1e-14, 1.2, 85.0, eg=1.11, xti=3.0, tnom=27.0)
            self.assertIsNotNone(pv_emit)
            self.assertIsNotNone(pv_common)
            self.assertAlmostEqual(pv_emit[0], is_exp, delta=is_exp * 1e-12)
            self.assertAlmostEqual(pv_emit[1], n_exp, places=12)
            self.assertEqual(pv_emit, pv_common)

    def test_diode_vf_drops_approx_110mv_at_85c(self):
        el = [('R', 'R1', 'IN', 'A', 1000.0)]
        devs = [dict(kind='D', ref='D1', k=0, p=dict(dk.DIODE_DEF, IS=1e-14, N=1.0), pol=1, n={'A': 'A', 'K': '0V'})]
        vs = [('in', 'IN', None, 1.0, 1.0)]
        m = dk.build(el, ('IN', None), ('A', None), {'0V'}, 1e5, 1e7, 1e-12, 1e-3, vsrc=vs, extra_nodes=['A'])
        Nv = np.zeros((1, m['M'])); Ni = np.zeros((m['M'], 1))
        Nv[0] = m['unit'](m['ix']('A')); Ni[:, 0] = m['unit'](m['ix']('A'))
        x27, ok27 = dk.NLModel(m, Nv, Ni, devs, 48000.0, temp_c=27.0).dc()
        x85, ok85 = dk.NLModel(m, Nv, Ni, devs, 48000.0, temp_c=85.0).dc()
        self.assertTrue(ok27 and ok85)
        dv = float(x85[m['ix']('A')] - x27[m['ix']('A')])
        self.assertLess(dv, -0.08)
        self.assertGreater(dv, -0.15)


class TestChanRpar(unittest.TestCase):
    def test_chan_rpar_emitted_before_dk_build(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m3a_rpar_') as td:
            net = os.path.join(td, 'xf.net')
            mp = os.path.join(td, 'xf.tsv')
            with open(net, 'w', encoding='utf-8') as f:
                f.write('T1 XFMR 1:1 P1_TOP=IN P1_BOTTOM=0V S1_TOP=OUT S1_BOTTOM=0V\nRL R 10k 1=OUT 2=0V\n')
            with open(mp, 'w', encoding='utf-8') as f:
                f.write(
                    'T1_LM\t-\tfixture\tset\t1.0\n'
                    'T1_K\t-\tfixture\tset\t0.999\n'
                    'T1_DCR_P\t-\tfixture\tset\t10\n'
                    'T1_DCR_S\t-\tfixture\tset\t10\n'
                    'T1_SAT\t-\tfixture\tset\t0.05\n'
                    'T1_RPAR\t-\tfixture\tset\t1200\n'
                )
            opt = _base_opt(None, **{'--map': mp})
            S = dk_setup(net, opt)
            rpars = [e for e in S['el'] if e[0] == 'R' and e[1] == 'T1.RPAR']
            self.assertEqual(len(rpars), 1)
            self.assertAlmostEqual(rpars[0][4], 1200.0, places=6)
            # Verify RPAR actually stamped into conductance matrix G
            _, ia, ib = rpars[0][1], S['ix'](rpars[0][2]), S['ix'](rpars[0][3])
            self.assertGreaterEqual(ia, 0)
            self.assertGreater(S['m']['G'][ia, ia], 1.0 / 1200.0)


class TestInnerStepsAndOspick(unittest.TestCase):
    def test_latency_table_and_guards(self):
        self.assertEqual(inner_steps_latency_2x(1, 3), 8)
        self.assertEqual(inner_steps_latency_2x(2, 3), 18)
        self.assertEqual(inner_steps_latency_2x(4, 3), 22)
        self.assertEqual(inner_steps_latency_2x(1, 3, once=True), 16)
        for s in (1, 2, 4):
            self.assertEqual(inner_steps_latency_2x(s, 3) % 2, 0)
        with self.assertRaises(ValueError):
            inner_steps_latency_2x(8, 3)  # 20 + 8//8 = 21 (odd!)

    def test_bridge_inner_steps_validation_and_table_conflict(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m3a_is_') as td:
            net, lib = _diode_fixture(td)
            dsp = os.path.join(td, 'dsp')
            _write_comp_base(dsp)
            for bad in ('-1', '9', 'abc'):
                with self.assertRaises(SystemExit) as cm:
                    dk_bridge(net, _base_opt(lib, **{'--outdir': dsp, '--inner-steps': bad}))
                self.assertIn('--inner-steps', str(cm.exception))
            with self.assertRaises(SystemExit) as cm2:
                dk_bridge(net, _base_opt(lib, **{'--outdir': dsp, '--inner-steps': '3', '--table': 'auto'}))
            self.assertIn('--table', str(cm2.exception))

    def test_bridge_emits_inner_steps_and_guards_once_at_kosmax_2(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m3a_is2_') as td:
            net, lib = _diode_fixture(td)
            dsp = os.path.join(td, 'dsp')
            src = _write_comp_base(dsp)
            dk_bridge(net, _base_opt(lib, **{'--outdir': dsp, '--os': '2', '--os-max': '2', '--inner-steps': '3'}))
            with open(os.path.join(src, 'CompModel.h'), encoding='utf-8') as f:
                cm = f.read()
            self.assertIn('gmkdk::InnerSteps', cm)
            self.assertIn('kInnerSteps = 3', cm)
            self.assertIn('ch[size_t(k)].steps = kInnerSteps;', cm)
            self.assertIn('kSubMax == 1) ? 16', cm)
            self.assertIn('curLat = (kInnerSteps > 0 && once) ? 16 : latencyOfInner(sub, kInnerSteps);', cm)
            self.assertIn('kSubMax <= 4', cm)
            self.assertIn('kLatencyOs % 2 == 0', cm)

    def test_ospick_forwards_inner_steps_to_bridge(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m3a_osp_') as td:
            net, lib = _diode_fixture(td)
            base_dir = os.path.join(td, 'base')
            os.makedirs(os.path.join(base_dir, 'tools'))
            with open(os.path.join(base_dir, 'tools', 'diagnostics.py'), 'w', encoding='utf-8') as f:
                f.write('class Probe:\n    def __init__(self,*a,**k): pass\n    def close(self): pass\n')
            captured = []

            def fake_run(cmd, *a, **kw):
                captured.append(cmd)
                return subprocess.CompletedProcess(cmd, 1, stdout='', stderr='stop')

            import gmk.ospick as osp
            with mock.patch.object(osp, 'oracle_runs', return_value=[]), \
                 mock.patch.object(osp, 'wave', return_value=np.zeros(16)), \
                 mock.patch.object(osp, 'vfs_advice', return_value=True), \
                 mock.patch.object(osp, 'subprocess') as mock_sp:
                mock_sp.run.side_effect = fake_run
                with self.assertRaises(SystemExit) as cm:
                    osp._os_pick([
                        net, '--models', lib, '--in', 'IN', '--out', 'OUT', '--gnd', '0V',
                        '--base', base_dir, '--os-list', '2', '--inner-steps', '3', '--no-auto',
                    ])
                self.assertEqual(cm.exception.code, 1)
            self.assertTrue(captured, 'dk bridge was not invoked')
            cmd = captured[0]
            self.assertIn('--inner-steps', cmd)
            idx = cmd.index('--inner-steps')
            self.assertEqual(cmd[idx + 1], '3')


class TestStereoLinkAndConfigTail(unittest.TestCase):
    def test_bridge_stereo_link_emit_and_off_clean(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m3a_sl_') as td:
            net, lib = _diode_fixture(td)
            dsp_off = os.path.join(td, 'dsp_off')
            src_off = _write_comp_base(dsp_off)
            dk_bridge(net, _base_opt(lib, **{'--outdir': dsp_off, '--os': '4'}))
            with open(os.path.join(src_off, 'CompModel.h'), encoding='utf-8') as f:
                cm_off = f.read()
            self.assertNotIn('GMK_DK_BRIDGE_SC', cm_off)
            self.assertNotIn('setEc(', cm_off)

            dsp_on = os.path.join(td, 'dsp_on')
            src_on = _write_comp_base(dsp_on)
            dk_bridge(net, _base_opt(lib, **{'--outdir': dsp_on, '--os': '4', '--stereo-link': '1'}))
            with open(os.path.join(src_on, 'CompModel.h'), encoding='utf-8') as f:
                cm_on = f.read()
            with open(os.path.join(src_on, 'tmod_dk.h'), encoding='utf-8') as f:
                hdr_on = f.read()
            self.assertIn('#define GMK_DK_BRIDGE_SC 1', cm_on)
            self.assertIn('SidechainDetector sc_;', cm_on)
            self.assertIn('m0.setEc(ec); m1.setEc(ec);', cm_on)
            self.assertIn(', {}, true, {{0,0,1.0}}};', hdr_on)

    def test_setup_stereo_link_missing_node_fails_fast_without_mutating_nodes(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m3a_sl_guard_') as td:
            net, lib = _diode_fixture(td)
            # Baseline nodes snapshot without --stereo-link
            S_base = dk_setup(net, _base_opt(lib))
            base_nodes = dict(S_base['m']['nodes'])

            for sl_bad in ('SC_LINK', 'OUT,MISSING_REF', '0V'):
                opt = _base_opt(lib, **{'--stereo-link': sl_bad})
                with self.assertRaises(SystemExit) as cm:
                    dk_setup(net, opt)
                self.assertIn('FAIL --stereo-link', str(cm.exception))

            # Successful --stereo-link must not mutate nodes or collide with MNA branch rows (e.g. V:in)
            S_ok = dk_setup(net, _base_opt(lib, **{'--stereo-link': 'OUT'}))
            self.assertEqual(S_ok['m']['nodes'], base_nodes)
            self.assertIsNotNone(S_ok['bEc'])
            iecp = base_nodes['OUT']
            self.assertEqual(float(S_ok['bEc'][iecp]), 1.0)
            self.assertEqual(int(np.count_nonzero(S_ok['bEc'])), 1)
            for name, idx in S_ok['m']['pos'].items():
                if name.startswith('V:'):
                    self.assertEqual(float(S_ok['bEc'][idx]), 0.0, f'bEc collided with branch row {name}')

    def test_bridge_stereo_link_det_none_and_invalid(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m3a_sl_none_') as td:
            net, lib = _diode_fixture(td)
            dsp_none = os.path.join(td, 'dsp_none')
            src_none = _write_comp_base(dsp_none)
            dk_bridge(net, _base_opt(lib, **{'--outdir': dsp_none, '--os': '4', '--stereo-link': '1', '--stereo-link-det': 'none'}))
            with open(os.path.join(src_none, 'CompModel.h'), encoding='utf-8') as f:
                cm_none = f.read()
            self.assertIn('#define GMK_DK_BRIDGE_SC 1', cm_none)
            self.assertNotIn('SidechainDetector', cm_none)
            self.assertNotIn('sc_.', cm_none)
            self.assertNotIn('setEc(xSc * kVfsIn)', cm_none)
            self.assertIn('setEc(0.0)', cm_none)
            self.assertIn('/*sc*/', cm_none)

            dsp_bad = os.path.join(td, 'dsp_bad')
            _write_comp_base(dsp_bad)
            with self.assertRaises(SystemExit):
                dk_bridge(net, _base_opt(lib, **{'--outdir': dsp_bad, '--os': '4', '--stereo-link': '1', '--stereo-link-det': 'bogus'}))

    def test_bridge_stereo_link_det_none_vca_reproducer_cpp_oracle_parity(self):
        import shutil
        transport_src = os.path.join(os.path.dirname(KIT), 'VDL_COMP_DSP_Base_1_0_4', 'source', 'Transport.h')
        self.assertTrue(os.path.isfile(transport_src), f'missing {transport_src}')
        with tempfile.TemporaryDirectory(prefix='gmk_m3a_vca_sl_') as td:
            net = os.path.join(td, 'vca_link.net')
            lib = os.path.join(td, 'vca_link.lib')
            with open(net, 'w', encoding='utf-8') as f:
                f.write(
                    'R_IN R 10k 1=IN 2=VCA_IN\n'
                    'U1 VCA DBX202C IN=VCA_IN OUT=OUT ECP=EC ECN=0V GND=0V\n'
                    'R_LOAD R 10k 1=OUT 2=0V\n'
                    'R_LINK R 1 1=SC_LINK 2=0V\n'
                    'R_LINK_SUM R 100k 1=SC_LINK 2=EC\n'
                )
            with open(lib, 'w', encoding='utf-8') as f:
                f.write(
                    '* gmk: UNVERIFIED src=test\n'
                    '.MODEL DBX202C VCA (EC_MV=6.1e-3 R_IN=1.0 I_MAX=2e-3)\n'
                )

            dsp_base = os.path.join(td, 'dsp_base')
            src_base = _write_comp_base(dsp_base)
            shutil.copyfile(transport_src, os.path.join(src_base, 'Transport.h'))
            dk_bridge(net, _base_opt(lib, **{'--outdir': dsp_base, '--os': '4'}))

            dsp_linked = os.path.join(td, 'dsp_linked')
            src_linked = _write_comp_base(dsp_linked)
            shutil.copyfile(transport_src, os.path.join(src_linked, 'Transport.h'))
            dk_bridge(net, _base_opt(lib, **{'--outdir': dsp_linked, '--os': '4', '--stereo-link': 'SC_LINK', '--stereo-link-det': 'none'}))

            harness = os.path.join(td, 'harness.cpp')
            with open(harness, 'w', encoding='utf-8') as f:
                f.write(
                    '#include <cmath>\n'
                    '#include <cstdio>\n'
                    '#include <vector>\n'
                    '#include "CompModel.h"\n'
                    'int main() {\n'
                    '    vdl_comp::CompModel m;\n'
                    '    const double fs = 96000.0;\n'
                    '    m.prepare(fs);\n'
                    '    const int N = 2048;\n'
                    '    const double f0 = 1000.0;\n'
                    '    const double amp = 0.25;\n'
                    '    const double pi2 = 6.28318530717958647692;\n'
                    '    for (int i = 0; i < N; ++i) {\n'
                    '        const float s = static_cast<float>(amp * std::sin(pi2 * f0 * i / fs));\n'
                    '        const float in[2] = {s, s};\n'
                    '        float out[2] = {0.0f, 0.0f};\n'
                    '        m.processFrame(in, in, out, 2);\n'
                    '        std::printf("%.9g\\n", static_cast<double>(out[0]));\n'
                    '    }\n'
                    '    return 0;\n'
                    '}\n'
                )

            outputs = {}
            for label, src_dir in (('base', src_base), ('linked', src_linked)):
                bin_path = os.path.join(td, f'run_{label}')
                comp = subprocess.run(
                    ['g++', '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror', f'-I{src_dir}', harness, '-o', bin_path],
                    capture_output=True, text=True,
                )
                self.assertEqual(comp.returncode, 0, f'g++ failed for {label}:\nstdout={comp.stdout}\nstderr={comp.stderr}')
                run = subprocess.run([bin_path], capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, f'run failed for {label}: {run.stderr}')
                outputs[label] = np.array([float(line) for line in run.stdout.splitlines() if line.strip()], dtype=np.float64)

            y_base, y_linked = outputs['base'], outputs['linked']
            self.assertEqual(len(y_base), 2048)
            self.assertEqual(len(y_linked), 2048)
            max_err = float(np.max(np.abs(y_linked - y_base)))
            rms_base = float(np.sqrt(np.mean(y_base ** 2)))
            rms_err = float(np.sqrt(np.mean((y_linked - y_base) ** 2)))
            null_db = 20.0 * math.log10(max(rms_err, 1e-18) / max(rms_base, 1e-18))
            self.assertLess(max_err, 1e-6, f'max_err={max_err:.3e}, null_db={null_db:.2f} dB')
            self.assertLessEqual(null_db, -120.0, f'null_db={null_db:.2f} dB > -120 dB (max_err={max_err:.3e})')

    def test_with_tables_apply_preserves_stereo_link_tail(self):
        ls = ['inline const gmkdk::Config cfg_MAIN = {"MAIN", 2, 0, 1, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, 0, {}, {}, 0.0, 0.0, {}, true, {{0,0,1.0}}};']
        tail = [(0, False, True, 'MAIN', True)]
        out = with_tables_apply(ls, tail, 0, {96000: '{96000.0,4,1,0}'})
        self.assertIn(', {{96000.0,4,1,0}}, true, {{0,0,1.0}}};', out[0])


class TestOptoDualTauAndMosfet(unittest.TestCase):
    def test_opto_p11_14_parity_and_dual_tau_effect(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m3a_opto_') as td:
            net = os.path.join(td, 'o.net')
            lib = os.path.join(td, 'o.lib')
            with open(net, 'w', encoding='utf-8') as f:
                f.write('R1 R 1k 1=IN 2=LED\nU1 OPTO VTL5C2 CP=LED CN=0V A=OUT B=0V\nRB R 10k 1=IN 2=OUT\n')
            with open(lib, 'w', encoding='utf-8') as f:
                f.write(
                    '* gmk: UNVERIFIED src=test\n'
                    '.MODEL VTL5C2 OPTO (IS_LED=1e-12 N_LED=2.0 R_LED=100 I_REF=0.01 '
                    'R_DARK=1e6 R_ON=200 GAMMA=1.0 TAU_A=0.002 TAU_R=0.020 '
                    'TAU_A2=0.015 TAU_R2=0.200 W2=0.4)\n'
                )
            out_dir = os.path.join(td, 'out')
            opt = _base_opt(lib, **{'--outdir': out_dir})
            dk_emit(net, opt)
            with open(os.path.join(out_dir, 'tmod_dk.h'), encoding='utf-8') as f:
                hdr = f.read()
            pv_emit = _extract_dev_pv(hdr, 6)

            S = dk_setup(net, opt)
            expr, _, _, _, _ = _config_cpp_literal('MAIN', S, {}, [], [], [])
            pv_common = _extract_dev_pv(expr, 6)

            self.assertEqual(pv_emit, pv_common)
            self.assertAlmostEqual(pv_emit[11], 0.015, places=9)
            self.assertAlmostEqual(pv_emit[12], 0.200, places=9)
            self.assertAlmostEqual(pv_emit[13], 0.4, places=9)
            self.assertEqual(pv_emit[14], 0.0)

            # Behavioral check: dual-tau differs from single-tau on step input
            fs = 4800.0
            u = np.concatenate([np.full(50, 5.0), np.full(150, 0.2)])
            m_dual = dk_setup(net, opt)['model']
            m_dual.set_fs(fs)
            y_dual = m_dual.run(u)

            S_single = dk_setup(net, opt)
            S_single['devs'][0]['p']['W2'] = 0.0
            m_single = S_single['model']
            m_single.set_fs(fs)
            y_single = m_single.run(u)
            self.assertGreater(float(np.max(np.abs(y_dual - y_single))), 1e-4)

    def test_mosfet_kind11_emit_common_match_and_jacobian(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m3a_mos_') as td:
            net = os.path.join(td, 'm.net')
            lib = os.path.join(td, 'm.lib')
            with open(net, 'w', encoding='utf-8') as f:
                f.write('RD R 1k 1=IN 2=OUT\nM1 NMOS MTEST D=OUT G=IN S=0V\n')
            with open(lib, 'w', encoding='utf-8') as f:
                f.write('* gmk: UNVERIFIED src=test\n.MODEL MTEST NMOS (KP=2e-3 VTO=1.0 LAMBDA=0.05 IS_BD=1e-12 N_BD=1.1)\n')
            out_dir = os.path.join(td, 'out')
            opt = _base_opt(lib, **{'--outdir': out_dir})
            dk_emit(net, opt)
            with open(os.path.join(out_dir, 'tmod_dk.h'), encoding='utf-8') as f:
                hdr = f.read()
            pv_emit = _extract_dev_pv(hdr, 11)
            S = dk_setup(net, opt)
            expr, _, _, _, _ = _config_cpp_literal('MAIN', S, {}, [], [], [])
            pv_common = _extract_dev_pv(expr, 11)
            self.assertEqual(pv_emit, pv_common)
            self.assertEqual(pv_emit[:5], [2e-3, 1.0, 0.05, 1e-12, 1.1])
            self.assertIn('kDevMask = 0x800u', hdr)

            # dk match accepts nmos/pmos
            out_lib = os.path.join(td, 'matched.lib')
            r = subprocess.run([sys.executable, '-I', GMK, 'dk', 'match', lib, out_lib], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertNotIn('not implemented in dk', r.stdout)

        # Finite-difference Jacobian check across all (vds, vgs) operating regions
        dev = dict(kind='M', ref='M1', k=0, p=dict(KP=2e-3, VTO=1.0, LAMBDA=0.05, IS_BD=1e-12, N_BD=1.1), pol=1, n={'D': 'D', 'G': 'G', 'S': 'S'})
        dobj = dk.Devices([dev])
        dev_nobd = dict(kind='M', ref='M1', k=0, p=dict(KP=2e-3, VTO=1.0, LAMBDA=0.05, IS_BD=0.0, N_BD=1.1), pol=1, n={'D': 'D', 'G': 'G', 'S': 'S'})
        dobj_nobd = dk.Devices([dev_nobd])
        eps = 1e-7
        for dob, v_pt in (
            (dobj, [1.0, 0.5]),
            (dobj, [0.5, 3.0]),
            (dobj, [3.0, 2.0]),
            (dobj, [-0.5, 2.0]),
            (dobj, [-0.6, 0.0]),
            (dobj_nobd, [-2.0, -0.5]),  # reverse saturation (without 1e18 body diode swamp at -2V)
        ):
            v = np.array(v_pt, dtype=float)
            i0, J = dob._eval(v)
            for col in (0, 1):
                vp = v.copy(); vp[col] += eps
                vm = v.copy(); vm[col] -= eps
                num = (dob._eval(vp)[0] - dob._eval(vm)[0]) / (2.0 * eps)
                self.assertTrue(np.allclose(J[:, col], num, rtol=1e-5, atol=1e-9), f'v={v_pt} col={col} J={J[:, col]} num={num}')


class TestDkEngineLine144Guard(unittest.TestCase):
    def test_line_144_unchanged(self):
        """Guard verifying the differential output vector line in dk_engine.py appears exactly once."""
        path = os.path.join(TOOLS, 'dk_engine.py')
        with open(path, encoding='utf-8') as f:
            lines = f.read().splitlines()
        target = 'd = unit(ix(out[0])) - unit(ix(out[1]))'
        self.assertEqual([l.strip() for l in lines].count(target), 1)


class TestKitHardeningPreflight(unittest.TestCase):
    def test_bridge_controls_backup_uses_filename_not_hardcoded_compmodel(self):
        with tempfile.TemporaryDirectory(prefix='gmk_bak_name_') as td:
            net, lib = _diode_fixture(td)
            dsp = os.path.join(td, 'dsp')
            src = _write_comp_base(dsp)
            dk_bridge(net, _base_opt(lib, **{'--outdir': dsp, '--os': '2'}))
            bak_dir = os.path.join(src, '.gmk_bak')
            self.assertTrue(os.path.isdir(bak_dir))
            baks = sorted(os.listdir(bak_dir))
            self.assertTrue(any(f.startswith('Params.h.bak-') for f in baks), baks)
            self.assertTrue(any(f.startswith('Block.h.bak-') for f in baks), baks)
            self.assertFalse(any(f.startswith('CompModel.h.bak-') for f in baks), baks)

    def test_bridge_sc_upsampling_emitted_and_reset_on_reconnect(self):
        with tempfile.TemporaryDirectory(prefix='gmk_sc_up_') as td:
            net, lib = _diode_fixture(td)
            dsp = os.path.join(td, 'dsp')
            src = _write_comp_base(dsp)
            dk_bridge(net, _base_opt(lib, **{'--outdir': dsp, '--os': '8', '--stereo-link': '1'}))
            with open(os.path.join(src, 'CompModel.h'), encoding='utf-8') as f:
                cm = f.read()
            self.assertIn('scUp1', cm)
            self.assertIn('scUp2', cm)
            self.assertIn('scWas_', cm)
            self.assertIn('su[0][k]', cm)
            self.assertIn('su[1][k]', cm)

            # With --stereo-link off, no SC upsampler should be emitted
            dsp_off = os.path.join(td, 'dsp_off')
            src_off = _write_comp_base(dsp_off)
            dk_bridge(net, _base_opt(lib, **{'--outdir': dsp_off, '--os': '8'}))
            with open(os.path.join(src_off, 'CompModel.h'), encoding='utf-8') as f:
                cm_off = f.read()
            self.assertNotIn('scUp1', cm_off)
            self.assertNotIn('scWas_', cm_off)

    def test_bridge_rest_gain_refreshed_and_rt_safe(self):
        with tempfile.TemporaryDirectory(prefix='gmk_rg_') as td:
            net, lib = _diode_fixture(td)
            dsp = os.path.join(td, 'dsp')
            src = _write_comp_base(dsp)
            dk_bridge(net, _base_opt(lib, **{'--outdir': dsp, '--os': '4'}))
            with open(os.path.join(src, 'CompModel.h'), encoding='utf-8') as f:
                cm = f.read()
            self.assertIn('refreshRestGain_(', cm)
            self.assertIn('restGainDirty_', cm)
            # Ensure smoothPots never calls recomputeDC()
            m = re.search(r'void smoothPots\(\) noexcept \{(.+?)\n    \}', cm, re.S)
            self.assertIsNotNone(m)
            self.assertNotIn('recomputeDC', m.group(1))

    def test_bridge_set_oversampling_preserves_cfg_and_pots(self):
        with tempfile.TemporaryDirectory(prefix='gmk_os_keep_') as td:
            net, lib = _diode_fixture(td)
            dsp = os.path.join(td, 'dsp')
            src = _write_comp_base(dsp)
            dk_bridge(net, _base_opt(lib, **{'--outdir': dsp, '--os': '4', '--os-max': '8'}))
            with open(os.path.join(src, 'CompModel.h'), encoding='utf-8') as f:
                cm = f.read()
            m = re.search(r'void setOversampling\(int os\) \{(.+?)\n    \}', cm, re.S)
            self.assertIsNotNone(m)
            body = m.group(1)
            self.assertIn('savedCfg', body)
            self.assertIn('savedPots', body)
            self.assertIn('savedTarget', body)
            self.assertIn('setPotsRt', body)
            self.assertIn('refreshRestGain_', body)

    def test_vdl_set_state_information_null_and_size_guards(self):
        comp_pp = os.path.join(KIT, '..', 'VDL_COMP_DSP_Base_1_0_4', 'source', 'PluginProcessor.cpp')
        sat_pp = os.path.join(KIT, '..', 'VDL_SAT_DSP_Base_1_0_0', 'source', 'PluginProcessor.cpp')
        with open(comp_pp, encoding='utf-8') as f:
            comp_src = f.read()
        with open(sat_pp, encoding='utf-8') as f:
            sat_src = f.read()
        self.assertIn('if(!d||n<=0)return;', comp_src.replace(' ', ''))
        self.assertIn('if(!data||n<=0)return;', sat_src.replace(' ', ''))

    def test_vdl_comp_callback_rt_exercises_external_sc_bus(self):
        cb_path = os.path.join(KIT, '..', 'VDL_COMP_DSP_Base_1_0_4', 'tests', 'callback_rt.cpp')
        with open(cb_path, encoding='utf-8') as f:
            cb_src = f.read()
        self.assertIn('#if !defined(GMK_DK_BRIDGE) || defined(GMK_DK_BRIDGE_SC)', cb_src)
        self.assertIn('AudioBuffer<float>', cb_src)
        self.assertIn('4,512', cb_src.replace(' ', ''))


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
