"""Wave 14 T2 tests for Python DK Core gaps (stdlib unittest only)."""
import math
import os
import sys
import tempfile
import unittest

TOOLS = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'tools'))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import dk_engine as dk
from gmk import core
from gmk.dk import bridge as dk_bridge_mod
from gmk.dk import cli as dk_cli
from gmk.dk import common as dk_common
from gmk.dk import emit as dk_emit_mod
from gmk.dk import setup as dk_setup_mod


DIODE_LIB = (
    "* gmk: UNVERIFIED src=test\n"
    ".MODEL D_W14 D (IS=1e-14 N=1.2 RS=0.5 EG=1.11 XTI=3.0 TNOM=27)\n"
)

DIODE_NET = (
    "R1 R 1k 1=IN 2=N1\n"
    "D1 D D_W14 A=N1 K=0V\n"
)

MOS_LIB = (
    "* gmk: UNVERIFIED src=test\n"
    ".MODEL M_N14 NMOS (KP=2e-3 VTO=1.0 LAMBDA=0.02 IS_BD=1e-14 N_BD=1.0)\n"
    ".MODEL M_P14 PMOS (KP=1.5e-3 VTO=-1.2 LAMBDA=0.01)\n"
)

MOS_NET = (
    "R1 R 1k 1=VDD 2=D1\n"
    "M1 NMOS M_N14 D=D1 G=IN S=0V\n"
)


def _write(path, text):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


def _read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


class TestW14PythonDkGaps(unittest.TestCase):
    # --- 1. OPAMP4 / HALVES4 DIP-14 quad op-amp support ---
    def test_opamp4_halves4_layout_and_registration(self):
        self.assertIn('TL074', core.OPAMP4)
        self.assertEqual(
            core.HALVES4,
            (('1', '3', '2'), ('7', '5', '6'), ('8', '10', '9'), ('14', '12', '13')),
        )
        self.assertEqual(
            core.opamp_layout('TL074', 'TL074'),
            (core.HALVES4, '4', '11', 'ABCD'),
        )
        test_name = 'W14QUADTEST'
        try:
            core.register_opamps_from_spec(f'{test_name}:4')
            self.assertIn(test_name, core.OPAMP4)
            self.assertEqual(
                core.opamp_layout(test_name, test_name),
                (core.HALVES4, '4', '11', 'ABCD'),
            )
            # Switching to single removes it from OPAMP4
            core.register_opamp(test_name, halves=1)
            self.assertNotIn(test_name, core.OPAMP4)
            self.assertIn(test_name, core.OPAMP1)
        finally:
            core.OPAMP1.discard(test_name)
            core.OPAMP2.discard(test_name)
            core.OPAMP4.discard(test_name)

    def test_opamp4_cli_doc_mentions_quad(self):
        self.assertIn('NAME[:1|2|4]', dk_cli.dk_nl.__doc__)

    def test_opamp4_negative_invalid_halves(self):
        with self.assertRaises(ValueError):
            core.register_opamp('BADQUAD', halves=3)
        with self.assertRaises(SystemExit):
            core.register_opamps_from_spec('BADQUAD:3')

    # --- 2. nmos / pmos parser / bridge / emit wiring ---
    def test_nmos_pmos_registered_and_emit_kind_11(self):
        self.assertIn('NMOS', core.CURVE_TYPES)
        self.assertIn('PMOS', core.CURVE_TYPES)
        with tempfile.TemporaryDirectory() as td:
            lib = os.path.join(td, 'm.lib')
            net = os.path.join(td, 'm.net')
            outdir = os.path.join(td, 'out')
            _write(lib, MOS_LIB)
            _write(net, MOS_NET)
            cards = dk.parse_models(lib)
            self.assertEqual(cards['M_N14'][0], 'nmos')
            self.assertEqual(cards['M_P14'][0], 'pmos')
            opt = {
                '--board': None, '--set': '', '--close': '', '--gnd': '0V,GND',
                '--map': '', '--models': lib, '--load': '', '--in': 'IN',
                '--out': 'D1', '--f': '1000', '--ppc': 'auto', '--rs': '0',
                '--core': 'on', '--fit': '', '--linearize': '', '--config': 'MAIN=',
                '--outdir': outdir, '--name': 'mos_w14', '--table': '',
                '--table-fs': '', '--table-vin': '', '--opamp': '', '--os': '2',
                '--temp': '27', '--no-sym-fold': True, '--vfs-in': '1',
                '--vfs-out': '1', '--cut': '', '--stereo-link': '',
                '--stereo-link-det': 'peak', '--inner-steps': '0',
            }
            dk_emit_mod.dk_emit(net, opt)
            hdr = _read(os.path.join(outdir, 'mos_w14_dk.h'))
            self.assertIn('kDevMask = 0x800u', hdr)  # 1 << 11
            self.assertIn('{11,', hdr)

    # --- 3. --stereo-link flag / wiring ---
    def test_stereo_link_doc_and_negative_det(self):
        self.assertIn('--stereo-link', dk_cli.dk_nl.__doc__)
        self.assertIn('--stereo-link-det', dk_bridge_mod.dk_bridge.__doc__)
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, 'source')
            os.makedirs(src)
            _write(os.path.join(src, 'Params.h'), '// p\n')
            _write(os.path.join(src, 'Transport.h'), '// t\n')
            net = os.path.join(td, 'd.net')
            lib = os.path.join(td, 'd.lib')
            _write(net, DIODE_NET)
            _write(lib, DIODE_LIB)
            with self.assertRaises(SystemExit) as cm:
                dk_bridge_mod.dk_bridge(net, {
                    '--models': lib, '--map': '', '--outdir': td,
                    '--in': 'IN', '--out': 'N1', '--os': '2',
                    '--stereo-link': 'N1', '--stereo-link-det': 'bogus',
                })
            self.assertIn('peak or none', str(cm.exception))

    # --- 4. N7 InnerSteps CLI wiring ---
    def test_inner_steps_latency_and_negative_bounds(self):
        self.assertEqual(dk_bridge_mod.inner_steps_latency_2x(1, 0), 0)
        self.assertEqual(dk_bridge_mod.inner_steps_latency_2x(2, 4), 18)
        self.assertEqual(dk_bridge_mod.inner_steps_latency_2x(4, 4), 22)
        self.assertEqual(dk_bridge_mod.inner_steps_latency_2x(1, 4, once=True), 16)
        with self.assertRaises(ValueError):
            dk_bridge_mod.inner_steps_latency_2x(8, 2)
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, 'source')
            os.makedirs(src)
            _write(os.path.join(src, 'Params.h'), '// p\n')
            _write(os.path.join(src, 'Transport.h'), '// t\n')
            net = os.path.join(td, 'd.net')
            lib = os.path.join(td, 'd.lib')
            _write(net, DIODE_NET)
            _write(lib, DIODE_LIB)
            with self.assertRaises(SystemExit) as cm:
                dk_bridge_mod.dk_bridge(net, {
                    '--models': lib, '--map': '', '--outdir': td,
                    '--in': 'IN', '--out': 'N1', '--os': '2',
                    '--inner-steps': '9',
                })
            self.assertIn('0..8', str(cm.exception))

    # --- 5. Isothermal diode I_S(T) scaling & --temp CLI wiring ---
    def test_dk_cli_emit_accepts_temp_and_scales_diode_is(self):
        with tempfile.TemporaryDirectory() as td:
            lib = os.path.join(td, 'd.lib')
            net = os.path.join(td, 'd.net')
            out27 = os.path.join(td, 'out27')
            out85 = os.path.join(td, 'out85')
            _write(lib, DIODE_LIB)
            _write(net, DIODE_NET)

            dk_cli.dk_nl([
                'emit', net, '--models', lib, '--in', 'IN', '--out', 'N1',
                '--gnd', '0V,GND', '--config', 'MAIN=', '--outdir', out27,
                '--name', 'dw14', '--temp', '27', '--no-sym-fold',
            ])
            dk_cli.dk_nl([
                'emit', net, '--models', lib, '--in', 'IN', '--out', 'N1',
                '--gnd', '0V,GND', '--config', 'MAIN=', '--outdir', out85,
                '--name', 'dw14', '--temp', '85', '--no-sym-fold',
            ])

            h27 = _read(os.path.join(out27, 'dw14_dk.h'))
            h85 = _read(os.path.join(out85, 'dw14_dk.h'))
            self.assertNotEqual(h27, h85)
            is_85, n_85 = dk.diode_is_at(1e-14, 1.2, 85.0, eg=1.11, xti=3.0, tnom=27.0)
            self.assertIn(repr(float(is_85)), h85)
            self.assertIn(repr(float(n_85)), h85)
            self.assertGreater(is_85, 1e-14)
            self.assertTrue(math.isfinite(is_85) and math.isfinite(n_85))

    def test_dk_cli_emit_doc_mentions_temp(self):
        self.assertIn('--temp', dk_cli.dk_nl.__doc__)
        self.assertIn('--temp', dk_bridge_mod.dk_bridge.__doc__)

    def test_dk_cli_negative_temp_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            lib = os.path.join(td, 'd.lib')
            net = os.path.join(td, 'd.net')
            outdir = os.path.join(td, 'out')
            _write(lib, DIODE_LIB)
            _write(net, DIODE_NET)
            for bad in ('-300', '-273.15', 'nan', 'inf', 'abc'):
                with self.assertRaises(SystemExit) as cm:
                    dk_cli.dk_nl([
                        'emit', net, '--models', lib, '--in', 'IN', '--out', 'N1',
                        '--gnd', '0V,GND', '--config', 'MAIN=', '--outdir', outdir,
                        '--name', 'dw14', '--temp', bad, '--no-sym-fold',
                    ])
                self.assertIn('--temp', str(cm.exception))

    def test_dk_bridge_and_emit_negative_temp_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, 'source')
            os.makedirs(src)
            _write(os.path.join(src, 'Params.h'), '// p\n')
            _write(os.path.join(src, 'Transport.h'), '// t\n')
            net = os.path.join(td, 'd.net')
            lib = os.path.join(td, 'd.lib')
            _write(net, DIODE_NET)
            _write(lib, DIODE_LIB)
            with self.assertRaises(SystemExit) as cm_b:
                dk_bridge_mod.dk_bridge(net, {
                    '--models': lib, '--map': '', '--outdir': td,
                    '--in': 'IN', '--out': 'N1', '--os': '2',
                    '--temp': '-300',
                })
            self.assertIn('--temp', str(cm_b.exception))
            with self.assertRaises(SystemExit) as cm_e:
                dk_emit_mod.dk_emit(net, {
                    '--models': lib, '--map': '', '--outdir': td,
                    '--in': 'IN', '--out': 'N1', '--config': 'MAIN=',
                    '--name': 'badt', '--temp': 'nan',
                })
            self.assertIn('--temp', str(cm_e.exception))

    def test_dk_common_config_cpp_literal_temp_scaling(self):
        with tempfile.TemporaryDirectory() as td:
            lib = os.path.join(td, 'd.lib')
            net = os.path.join(td, 'd.net')
            _write(lib, DIODE_LIB)
            _write(net, DIODE_NET)
            S = dk_setup_mod.dk_setup(net, {
                '--board': None, '--set': '', '--close': '', '--gnd': '0V,GND',
                '--map': '', '--models': lib, '--load': '', '--in': 'IN',
                '--out': 'N1', '--f': '1000', '--ppc': 'auto', '--rs': '0',
                '--core': 'on', '--fit': '', '--linearize': '',
            })
            expr_27, _, _, _, _ = dk_common._config_cpp_literal('MAIN', S, {}, [], [], [], temp_c=27.0)
            expr_85, _, _, _, _ = dk_common._config_cpp_literal('MAIN', S, {}, [], [], [], temp_c=85.0)
            self.assertNotEqual(expr_27, expr_85)
            is_85, n_85 = dk.diode_is_at(1e-14, 1.2, 85.0, eg=1.11, xti=3.0, tnom=27.0)
            self.assertIn(repr(float(is_85)), expr_85)
            self.assertIn(repr(float(n_85)), expr_85)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
