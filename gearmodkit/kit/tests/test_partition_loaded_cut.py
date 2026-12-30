#!/usr/bin/env python3
"""V3: `dk partition` ran every upstream stage OPEN-circuit at its cut and drove the next stage from Thevenin (v_open, Re Z_out). Exact for a
linear upstream only: a nonlinear upstream then swings as if unloaded (rude_tube OD configs: null -33.5/-39.6 dB, flat in frequency), and the
linear cut-check cannot see it (-152 dB 'ok' below). 0.16.32 `--cut-load on` (default): the upstream stage is loaded by the downstream input
network (a copy of it when it holds a knob, so loading tracks the knob) and outputs v_cut + Rs*i_load.
Negative control: `--cut-load off` on the same circuit must FAIL the -60 dB null (otherwise this test proves nothing)."""
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GMK = os.path.join(ROOT, 'tools', 'gmk.py')

MODELS = "* gmk: VERIFIED src=KIT1\n.model 1N4148 D(IS=2.52e-9 N=1.752 RS=0.568)\n"
MAP = "# name\texpr\tsource\tstatus\tvalue\n"
NET = ("# nonlinear source (diode pair at N1) -> cut MID -> coupling cap + drive pot + diode load (grid-current analog) -> output\n"
       "R1  R  10k  A=IN B=N1\nD1  D  1N4148 A=N1 K=0V\nD2  D  1N4148 A=0V K=N1\nR2  R  22k  A=N1 B=MID\nC1  C  1u  A=MID B=PT\n"
       "P1  POT 100k HI=PT W=W LO=0V\nR3  R  2k2  A=W B=N3\nD3  D  1N4148 A=N3 K=0V\nR4  R  10k  A=N3 B=OUT\nRL  R  10k  A=OUT B=0V\n")


def run(args, cwd):
    return subprocess.run([sys.executable, '-I', GMK] + args, capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=cwd)


def _setup(td):
    for n, t in (('c.net', NET), ('models.lib', MODELS), ('map.tsv', MAP)):
        with open(os.path.join(td, n), 'w', encoding='utf-8') as _f:
            _f.write(t)
    return ['--models', 'models.lib', '--map', 'map.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V', '--config', 'MAIN=', '--name', 'syn']


def _cpp_null(td, common, mode):
    out = f'o_{mode}'
    p = run(['dk', 'partition', 'c.net', '--cut', 'MID', '--os', '2', '--outdir', out] + (['--cut-load', mode] if mode != 'default' else []) + common, td)
    assert p.returncode == 0, f'partition {mode} rc={p.returncode}\n{p.stdout}\n{p.stderr}'
    v = run(['dk', 'verify-cpp', 'c.net', '--outdir', out, '--fs', '48000', '--os', '2', '--level', '4', '--dur', '0.02', '--bench-sec', '0.05'] + common, td)
    m = re.search(r'null@f \[1k (-?[\d.]+), 5k (-?[\d.]+), 15k (-?[\d.]+)\] dB', v.stdout)
    assert m and '# mode: partitioned' in v.stdout, f'verify-cpp {mode}: no partitioned null line\n{v.stdout}\n{v.stderr}'
    return v.returncode, [float(x) for x in m.groups()], p.stdout


def test_loaded_cut_cpp_null_and_negative_control():
    with tempfile.TemporaryDirectory(prefix='gmk_ldcut_') as td:
        common = _setup(td)
        rc_on, n_on, out_on = _cpp_null(td, common, 'default')
        rc_off, n_off, _ = _cpp_null(td, common, 'off')
        assert 'loaded by a copy of its downstream input network' in out_on, f'knob in the downstream input network was not copied:\n{out_on}'
        assert rc_on == 0 and max(n_on) <= -60.0, f'default (--cut-load on) C++ null {n_on} dB, rc={rc_on}: must be <= -60 at 1k/5k/15k'
        assert rc_off != 0 and max(n_off) > -60.0, f'negative control --cut-load off gave {n_off} dB rc={rc_off}: expected FAIL, the test does not bite'
    print(f'PASS test_loaded_cut_cpp_null_and_negative_control (on {max(n_on):.1f} dB, off {max(n_off):.1f} dB)')


def test_loaded_cut_tracks_the_knob():
    with tempfile.TemporaryDirectory(prefix='gmk_ldcut2_') as td:
        common = _setup(td)
        r = run(['dk', 'partition', 'c.net', '--cut', 'MID', '--level', '4', '--oracle-monolithic', '--test-freqs', '1000,15000', '--test-pots', '0.25,1'] + common, td)
        rows = re.findall(r'oracle MAIN pot=([\d.]+) f=\s*([\d.]+) Hz .* null\s+(-?[\d.]+) dB', r.stdout)
        assert len(rows) == 4 and r.returncode == 0, f'rc={r.returncode} rows={rows}\n{r.stdout}\n{r.stderr}'
        worst = max(float(x[2]) for x in rows)
        assert worst <= -60.0, f'knob moved away from the emitted position: null {rows}'
    print(f'PASS test_loaded_cut_tracks_the_knob (worst {worst:.1f} dB over pot 0.25/1)')


if __name__ == '__main__':
    test_loaded_cut_cpp_null_and_negative_control()
    test_loaded_cut_tracks_the_knob()
    print('ALL LOADED-CUT PARTITION TESTS PASSED')
