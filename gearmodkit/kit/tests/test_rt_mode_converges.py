#!/usr/bin/env python3
"""The mode the plugin runs must be the mode that is verified.

`dk bridge` ships setRtMode(true). That mode capped every solve at 16 plain + 12 damped iterations + 4 source steps, and a solve that hit the cap kept the
voltages of the sample before (audible: nulls down to -24 dB on a hard driven two-tube stage), while `dk verify-cpp` ran the uncapped mode and printed PASS.

Fixture: two pentodes, and two triodes, in one stage with measured grid current (GG/XI/CG), 8x 48 kHz, from -18 dBFS-like to hard overdrive.
1. RT mode: 0 failed solves in mono and stereo on the tube kernel (AVX2 and SSE2/NEON) and on the scalar path (-DGMK_TK_OFF), null <= -120 dB against a reference solved to 1e-9 V with no caps.
2. Left and right channel are independent: a stereo pair with two different signals equals two mono runs.
3. The program `dk verify-cpp` compiles calls setRtMode(true) before the first sample."""
import math, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.dirname(HERE)
GMK = os.path.join(KIT, 'tools', 'gmk.py')

sys.path.insert(0, os.path.join(KIT, 'tools'))
from gmk.core import build_cpp  # noqa: E402
EXE = '.exe' if os.name == 'nt' else ''
GRID = 'GG=6.177e-4 XI=1.314 CG=9.901'
LIB = (f"* gmk: VERIFIED src=KIT1\n.MODEL PEN PENTODE (MU=38 EX=1.35 KG1=1100 KG2=3300 KP=220 KVB=12 {GRID})\n"
       f"* gmk: VERIFIED src=KIT1\n.MODEL TRI TRIODE (MU=35 EX=1.3 KG1=260 KP=250 KVB=1500 {GRID})\n")
PP = (".section MAIN 1\nC1 C 100n 1=IN 2=G\nRG R 470k 1=G 2=0V\nV1 PENTODE PEN P=P G2=B2 G=G K=K\nRP R 100k 1=VCC 2=P\nR2 R 470k 1=VCC 2=B2\n"
      "C2 C 100n 1=B2 2=0V\nRK R 1k 1=K 2=0V\nCK C 22u 1=K 2=0V\nC3 C 100n 1=P 2=G3\nRG3 R 470k 1=G3 2=0V\nV2 PENTODE PEN P=P3 G2=B3 G=G3 K=K3\n"
      "RP3 R 47k 1=VCC 2=P3\nR3 R 220k 1=VCC 2=B3\nC5 C 100n 1=B3 2=0V\nRK3 R 680 1=K3 2=0V\nC4 C 100n 1=P3 2=OUT\nRL R 1M 1=OUT 2=0V\n")
TT = (".section MAIN 1\nC1 C 100n 1=IN 2=G\nRG R 470k 1=G 2=0V\nV1 TRIODE TRI P=P G=G K=K\nRP R 100k 1=VCC 2=P\nRK R 1k 1=K 2=0V\nCK C 22u 1=K 2=0V\n"
      "C3 C 100n 1=P 2=G3\nRG3 R 470k 1=G3 2=0V\nV2 TRIODE TRI P=P3 G=G3 K=K3\nRP3 R 47k 1=VCC 2=P3\nRK3 R 680 1=K3 2=0V\nC4 C 100n 1=P3 2=OUT\nRL R 1M 1=OUT 2=0V\n")
MAP = "VCC\t-\tfixture rail\thãng\t250\n"
SRC = r'''#include <cstdio>
#include <cmath>
#include <cstring>
#include "tt_dk.h"
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
int main(int argc, char** v) {                                   // mode amp freq -> stdout: L R (f64); stderr: failed solves
    const bool ref = !std::strcmp(v[1], "ref"), mono = !std::strcmp(v[1], "mono"); const double a = std::atof(v[2]), f = std::atof(v[3]), fs = 384000.0;
#ifdef _WIN32
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    gmkdk::Model L, R; L.prepare(*tt::configs[0], fs, nullptr); R.prepare(*tt::configs[0], fs, nullptr);
    if (argc < 4 || !L.dcok) return 9;
    if (!ref) { L.setRtMode(true); R.setRtMode(true); }
    if (!std::strcmp(v[1], "stereo128")) L.hasAvx2 = R.hasAvx2 = false;                    // the 2 x 2 lane build of the kernel
    for (int n = 0; n < 11520; ++n) {
        const double w = 6.283185307179586 * f * n / fs, x = a * std::sin(w), z = 0.5 * a * std::sin(w + 1.0); double y[2];
        if (ref || mono) { y[0] = L.process(x); y[1] = R.process(z); } else L.processStereo(R, x, z, y[0], y[1]);
        std::fwrite(y, 8, 2, stdout);
    }
    std::fprintf(stderr, "%ld %ld", L.fails + R.fails, L.tubeKernelIters());
    return 0;
}
'''
# builds: product path, scalar path (any CPU without the stereo kernel), reference
BUILDS = {'product': [], 'scalar': ['GMK_TK_OFF'], 'ref': ['GMK_TK_OFF', 'GMK_DK_STEP_TOL=0.0', 'GMK_DK_NEWTON_TOL=1e-9']}
POINTS = [(a, f) for a in (0.1, 1.0, 3.0, 10.0) for f in (60.0, 1000.0, 15000.0)]


def null_db(a, b):
    import array
    x, y = array.array('d', a), array.array('d', b); out = -999.0
    for ch in (0, 1):
        e = sum((p - q) ** 2 for p, q in zip(x[ch::2], y[ch::2])); s = sum(q * q for q in y[ch::2]); out = max(out, 10 * math.log10(e / s + 1e-40))
    return out


def main():
    bad = []
    with tempfile.TemporaryDirectory(prefix='gmk_rtconv_') as td:
        for name, net in (('pentodes', PP), ('triodes', TT)):
            d = os.path.join(td, name); os.makedirs(d)
            for n, t in (('t.net', net), ('t.lib', LIB), ('m.tsv', MAP), ('run.cpp', SRC)):
                with open(os.path.join(d, n), 'w', encoding='utf-8') as f:
                    f.write(t)
            args = ['t.net', '--models', 't.lib', '--map', 'm.tsv', '--in', 'IN', '--out', 'OUT', '--config', 'MAIN=', '--name', 'tt']
            r = subprocess.run([sys.executable, '-I', GMK, 'dk', 'emit', *args, '--outdir', 'o'], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=d)
            assert r.returncode == 0, f'dk emit rc={r.returncode}\n{r.stdout}\n{r.stderr}'
            kernel = os.path.isfile(os.path.join(d, 'o', 'hwy', 'highway.h'))
            for tag, extra in BUILDS.items():
                rc, log, _ = build_cpp(os.path.join(d, 'run.cpp'), os.path.join(d, tag + EXE), [os.path.join(d, 'o')], warn=True, defs=extra)
                assert rc == 0, f'compile {tag} failed:\n{log[-1500:]}'
            def run(exe, mode, a, f):
                p = subprocess.run([os.path.join(d, exe + EXE), mode, str(a), str(f)], capture_output=True); assert p.returncode == 0, f'{exe} {mode} rc={p.returncode}'
                nf, tk = p.stderr.split(); return p.stdout, int(nf), int(tk)
            for a, f in POINTS:
                ref, nf, _ = run('ref', 'ref', a, f)
                if nf: bad.append(f'{name} {a:g} V {f:g} Hz: the reference itself has {nf} failed solves')
                for exe, modes in (('product', ('mono', 'stereo', 'stereo128') if kernel else ()), ('scalar', ('mono', 'stereo'))):
                    for mode in modes:
                        out, nf, tk = run(exe, mode, a, f); nd = null_db(out, ref)
                        if (tk > 0) != (exe == 'product'): bad.append(f'{name} {exe} {mode}: tube kernel iterations {tk}')
                        if nf or nd > -120.0: bad.append(f'{name} {a:g} V {f:g} Hz {exe} {mode}: {nf} failed solves, null {nd:.1f} dB')
    with open(os.path.join(KIT, 'tools', 'gmk', 'dk', 'cli.py'), encoding='utf-8') as f:
        src = f.read()
    drv = src[src.index("'verify_dk.cpp'"):]; drv = drv[:drv.index('\n""")')]
    if not 0 <= drv.find('m.setRtMode(true)') < drv.find('m.process('): bad.append('dk verify-cpp does not run the product mode (setRtMode(true) before the first sample)')
    if bad: print(f'FAIL test_rt_mode_converges: {len(bad)} point(s)\n  ' + '\n  '.join(bad)); sys.exit(1)
    if not kernel: print('NOT RUN tube kernel (no Highway headers: gmk.py highway fetch); scalar path only')
    print(f'PASS test_rt_mode_converges (pentode pair + triode pair, {len(POINTS)} points, mono/stereo, {"kernel and scalar" if kernel else "scalar"} path: 0 failed solves, null <= -120 dB; verify-cpp runs RT mode)')


if __name__ == '__main__':
    main()
