"""Regression test: two Probe instances built with different defaults in one Python process must stay isolated.
On Linux with g++, inline/static variables in generated headers became STB_GNU_UNIQUE ('u') symbols, so the
second Probe silently reused the first Probe's cfg_MAIN and kDefault even after close()."""
import importlib.util, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
ROOT = os.path.dirname(KIT)
GMK = os.path.join(KIT, 'tools', 'gmk.py')
BASE = os.path.join(ROOT, 'VDL_COMP_DSP_Base_1_0_4')

NET = '.section MAIN 1\nR1 R 1k 1=IN 2=A\nP1 POT 10kB HI=A W=OUT LO=0V\n'


def main():
    import numpy as np
    bad = 0
    if shutil.which('g++'):
        os.environ['CXX'] = 'g++'    # the Probe picks clang++ first when present; STB_GNU_UNIQUE only comes out of g++, so force the compiler that has the bug (audit 18/12)

    def say(ok, msg):
        nonlocal bad
        print(f"{'PASS' if ok else 'FAIL'} {msg}")
        bad += not ok

    with tempfile.TemporaryDirectory(prefix='gmk_probe_iso_') as td:
        net = os.path.join(td, 'div.net')
        with open(net, 'w', encoding='utf-8') as _f:
            _f.write(NET)
        outs = {}
        defs = {}
        u_syms = []
        for tag, pval in (('hi', '1.0'), ('lo', '0.25')):
            dsp = os.path.join(td, f'dsp_{tag}')
            shutil.copytree(BASE, dsp)
            r = subprocess.run(
                [sys.executable, '-I', GMK, 'dk', 'bridge', net, '--in', 'IN', '--out', 'OUT',
                 '--gnd', '0V', '--set', f'P1={pval}', '--outdir', dsp, '--name', 'osp', '--os', '2'],
                capture_output=True, text=True, encoding='utf-8', errors='replace',
            )
            if r.returncode != 0:
                say(False, f'dk bridge {tag}: {(r.stderr or r.stdout)[-200:]}')
                sys.exit(1)
            spec = importlib.util.spec_from_file_location(f'vdl_diag_{tag}', os.path.join(dsp, 'tools', 'diagnostics.py'))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            pr = mod.Probe(dsp)
            try:
                if sys.platform.startswith('linux') and shutil.which('nm'):
                    so = os.path.join(pr.tmp.name, 'probe.so')
                    nm_out = subprocess.run(['nm', '-D', so], capture_output=True, text=True).stdout
                    u_syms.extend([ln.strip() for ln in nm_out.splitlines() if ' u ' in ln])
                defs[tag] = pr.settings.get('pot_P1')
                h = pr.create(48000.0)
                t = np.arange(4800) / 48000.0
                x = (0.5 * np.sin(2 * np.pi * 1000.0 * t)).astype(np.float32)
                y = pr.process(h, x[:, None])[:, 0]
                pr.free(h)
                outs[tag] = float(np.sqrt(np.mean(y[1000:] ** 2)))
            finally:
                pr.close()
        say(abs((defs['hi'] or 0.0) - 1.0) < 1e-4 and abs((defs['lo'] or 0.0) - 0.25) < 1e-4,
            f"Probe default isolation: hi={defs['hi']}, lo={defs['lo']} (want 1.0, 0.25)")
        ratio = outs['lo'] / max(outs['hi'], 1e-12)
        say(abs(ratio - 0.25) < 0.02,
            f"Probe output isolation: rms_hi={outs['hi']:.5f}, rms_lo={outs['lo']:.5f}, ratio={ratio:.4f} (want ~0.25)")
        if sys.platform.startswith('linux') and shutil.which('nm'):
            say(len(u_syms) == 0, f"probe.so has 0 STB_GNU_UNIQUE symbols (found {len(u_syms)}: {u_syms[:3]})")
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
