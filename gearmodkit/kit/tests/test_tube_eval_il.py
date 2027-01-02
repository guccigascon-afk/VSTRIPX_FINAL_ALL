#!/usr/bin/env python3
"""M-B CPU: tube device evaluation interleaved across the tubes of a stage (all exp, then all log1p, then all pow) so the libm latency chains of
independent tubes overlap (rude_tube: 7-14 % less CPU per sample, measured). Same operations per value, so the output must be BIT-EXACT against
the per-device path (-DGMK_TUBE_IL_OFF) on a pentode + triode circuit from silence to grid conduction, and the interleaved path must be taken."""
import os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.dirname(HERE)
GMK = os.path.join(KIT, 'tools', 'gmk.py')

LIB = ("* gmk: VERIFIED src=KIT1\n.MODEL PEN PENTODE (MU=41.06 EX=1.07 KG1=647.3 KG2=2469 KP=216.3 KVB=12.15)\n"
       "* gmk: VERIFIED src=KIT1\n.MODEL TRI TRIODE (MU=33.46 EX=1.583 KG1=262 KP=241.5 KVB=1906)\n")
NET = (".section MAIN 1\nC1 C 100n 1=IN 2=G\nRG R 1M 1=G 2=0V\nV1 PENTODE PEN P=P G2=B2 G=G K=K\nRP R 220k 1=VCC 2=P\nR2 R 1M 1=VCC 2=B2\n"
       "C2 C 100n 1=B2 2=0V\nRK R 2k2 1=K 2=0V\nC3 C 47n 1=P 2=G3\nRG3 R 470k 1=G3 2=0V\nV2 TRIODE TRI P=P3 G=G3 K=K3\nRP3 R 100k 1=VCC 2=P3\n"
       "RK3 R 1k5 1=K3 2=0V\nC4 C 100n 1=P3 2=OUT\nRL R 1M 1=OUT 2=0V\n")
MAP = "VCC\t-\tfixture rail\thãng\t250\n"
SRC = r'''#include <cstdio>
#include <cmath>
#include "tt_dk.h"
int main(int c, char** v) {
    gmkdk::Model m; double pot = 0.5; m.prepare(*tt::configs[0], 96000.0, &pot);
    if (c > 1) { std::vector<double> vv(64, 0.0), cur(64), J(64 * 64); std::printf("IL %d\n", (int) m.evalTubesIL(vv.data(), cur.data(), J.data())); return 0; }
    const double amps[] = {0.0, 0.01, 0.3, 3.0, 30.0}; const double fr[] = {1000.0, 15000.0};
    for (double a : amps) for (double f : fr) for (int n = 0; n < 4800; ++n) { double y = m.process(a * std::sin(6.283185307179586 * f * n / 96000.0)); std::fwrite(&y, 8, 1, stdout); }
    return 0;
}
'''


def main():
    with tempfile.TemporaryDirectory(prefix='gmk_tubeil_') as td:
        for n, t in (('t.net', NET), ('t.lib', LIB), ('m.tsv', MAP), ('run.cpp', SRC)):
            with open(os.path.join(td, n), 'w', encoding='utf-8') as _f:
                _f.write(t)
        r = subprocess.run([sys.executable, '-I', GMK, 'dk', 'emit', 't.net', '--models', 't.lib', '--map', 'm.tsv', '--in', 'IN', '--out', 'OUT',
                            '--config', 'MAIN=', '--name', 'tt', '--outdir', 'o'], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=td)
        assert r.returncode == 0, f'dk emit rc={r.returncode}\n{r.stdout}\n{r.stderr}'
        outs = {}
        for tag, extra in (('il', []), ('off', ['-DGMK_TUBE_IL_OFF'])):
            exe = os.path.join(td, tag)
            c = subprocess.run(['g++', '-O2', '-std=c++17', '-fno-access-control', '-I', os.path.join(td, 'o'), *extra, os.path.join(td, 'run.cpp'), '-o', exe],
                               capture_output=True, text=True)
            assert c.returncode == 0, f'compile {tag} failed:\n{c.stderr[-1500:]}'
            outs[tag] = subprocess.run([exe], capture_output=True).stdout
        taken = subprocess.run([os.path.join(td, 'il'), 'probe'], capture_output=True, text=True).stdout.strip()
        assert taken == 'IL 1', f'interleaved tube path not taken for a pentode + triode stage: {taken!r}'
        assert len(outs['il']) == 10 * 4800 * 8 and outs['il'] == outs['off'], 'interleaved tube evaluation is not bit-exact against the per-device path'
    print('PASS test_tube_eval_il (pentode + triode, silence .. 30 V, 1k/15k: bit-exact, IL path taken)')


if __name__ == '__main__':
    main()
