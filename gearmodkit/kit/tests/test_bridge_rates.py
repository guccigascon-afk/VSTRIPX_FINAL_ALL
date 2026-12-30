"""0.16.15: (1) a bridge product keeps its solve rate (8x at 48k, 4x at 96k, 2x at 192k) with one latency, and still nulls the Oracle at 192 kHz
(0.16.14 solved 8x at every host rate: one triode stage took > 100 % of a core at 192 kHz); (2) os-pick NMR ignores a step at the array edge;
(4) 0.16.25: --os 2 solves once per host sample at 88.2 kHz and up (same latency, same output); the first guess of the runtime keeps Newton short on a fast
signal; os-pick takes out an unheard level/phase offset and nothing more;
(3) a tube grid driven positive on a card without ISG prints a WARN, a card with ISG does not."""
import math, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.dirname(HERE); ROOT = os.path.dirname(KIT)
sys.path.insert(0, os.path.join(KIT, 'tools'))
GMK = os.path.join(KIT, 'tools', 'gmk.py'); FX = os.path.join(ROOT, 'fixtures', 'bridge_suite'); BASE = os.path.join(ROOT, 'VDL_COMP_DSP_Base_1_0_4')
CPP = r'''#include "DspCore.h"
#include <cstdio>
int main(){ for(double sr:{44100.,48000.,88200.,96000.,176400.,192000.}){ static vdl_comp::Engine e; e.prepare(sr); float p[vdl_comp::kParamCount];
 for(int k=0;k<vdl_comp::kParamCount;++k)p[k]=vdl_comp::kDefault[k];
 float b[512]={}; b[0]=0.001f; float* ch[]{b}; e.process(ch,1,512,p,false); int at=0; for(int i=1;i<512;++i) if(std::abs(b[i])>std::abs(b[at])) at=i;
 std::printf("%g:%d:%d:%d ",sr,int(e.block.runtime.model.rate*e.block.runtime.model.sub/sr+.5),e.latencySamples(),at);} }'''
TUBE = ('.section MAIN 1\nC1 C 22n 1=IN 2=G0\nRG R 1M 1=G0 2=0V\nRGS R 68k 1=G0 2=G\nV1 TRIODE 12AX7 P=P G=G K=K\nRP R 100k 1=BPLUS 2=P\nRK R 1k5 1=K 2=0V\n'
        'CK C 22u 1=K 2=0V\nC2 C 22n 1=P 2=OUT\nRL R 1M 1=OUT 2=0V\n')


def main():
    import numpy as np
    from gmk.ospick import nmr
    bad = 0
    def say(ok, t):
        nonlocal bad
        print(f"{'PASS' if ok else 'FAIL'} {t}"); bad += not ok
    run = lambda *c, **k: subprocess.run([sys.executable, '-I', GMK, *c], capture_output=True, text=True, encoding='utf-8', errors='replace', **k)
    with tempfile.TemporaryDirectory() as td:
        dsp = os.path.join(td, 'dsp'); shutil.copytree(BASE, dsp)
        nl = [os.path.join(FX, 'ce_bjt.net'), '--models', os.path.join(FX, 'models.lib'), '--map', os.path.join(FX, 'sync_map.tsv'), '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND']
        r = run('dk', 'bridge', *nl, '--outdir', dsp, '--name', 'ce'); say(r.returncode == 0, 'bridge ' + r.stderr[-200:])
        with open(os.path.join(td, 'a.cpp'), 'w') as f:
            f.write(CPP)
        exe = os.path.join(td, 'a')
        g = subprocess.run(['g++', '-std=c++17', '-O2', '-I', os.path.join(dsp, 'source'), os.path.join(td, 'a.cpp'), '-o', exe], capture_output=True, text=True)
        o = subprocess.run([exe], capture_output=True, text=True).stdout.split() if g.returncode == 0 else []
        rows = [[float(x) for x in s.split(':')] for s in o]
        say([r_[1] for r_ in rows] == [8, 8, 4, 4, 2, 2], f'solve factor per host rate 44.1..192k: {[r_[1] for r_ in rows]} {g.stderr[-200:]}')
        say(bool(rows) and len({r_[2] for r_ in rows}) == 1 and all(abs(r_[3] - r_[2]) <= 1 for r_ in rows), f'reported latency = impulse peak at every rate: {[(r_[2], r_[3]) for r_ in rows]}')
        r = run('audit-4b', *nl, '--dsp', dsp, '--levels', '-6', '--f', '5000', '--fs', '192000', '--sec', '0.1', '--allow-quiet')
        say(r.returncode == 0 and bool(re.search(r'^Null .*PASS', r.stdout, re.M)), '192 kHz host nulls the Oracle: ' + (re.findall(r'^Null .*', r.stdout, re.M) or [r.stderr[-200:]])[0][:60])
        d2 = os.path.join(td, 'dsp2'); shutil.copytree(BASE, d2); r = run('dk', 'bridge', *nl, '--outdir', d2, '--name', 'ce', '--os', '2')
        g = subprocess.run(['g++', '-std=c++17', '-O2', '-I', os.path.join(d2, 'source'), os.path.join(td, 'a.cpp'), '-o', exe], capture_output=True, text=True)
        rows = [[float(x) for x in s.split(':')] for s in subprocess.run([exe], capture_output=True, text=True).stdout.split()] if g.returncode == 0 else []
        say([r_[1] for r_ in rows] == [2, 2, 1, 1, 1, 1], f'--os 2 solve factor per host rate: {[r_[1] for r_ in rows]} {r.stderr[-200:]}{g.stderr[-200:]}')
        say(bool(rows) and len({r_[2] for r_ in rows}) == 1 and all(abs(r_[3] - r_[2]) <= 1 for r_ in rows), f'--os 2 latency = impulse peak at every rate: {[(r_[2], r_[3]) for r_ in rows]}')
        r = run('audit-4b', *nl, '--dsp', d2, '--levels', '-20', '--f', '1000', '--fs', '96000', '--sec', '0.1', '--allow-quiet')
        say(r.returncode == 0 and bool(re.search(r'^Null .*PASS', r.stdout, re.M)), '--os 2, one solve per host sample at 96 kHz, nulls the Oracle: ' + (re.findall(r'^Null .*', r.stdout, re.M) or [r.stderr[-200:]])[0][:60])
        with open(os.path.join(td, 'i.cpp'), 'w') as f:
            f.write('#include "ce_dk.h"\n#include <cstdio>\nint main(){ gmkdk::Model m; m.prepare(*ce::configs[0],96000.0,nullptr); for(int i=0;i<9600;++i) m.process(0.1*std::sin(6.283185307179586*15000*i/96000.0)); std::printf("%g %ld",double(m.iters)/9600,m.fails); }')
        g = subprocess.run(['g++', '-std=c++17', '-O2', '-I', os.path.join(d2, 'source'), os.path.join(td, 'i.cpp'), '-o', exe], capture_output=True, text=True)
        it = subprocess.run([exe], capture_output=True, text=True).stdout.split() if g.returncode == 0 else ['99', '1']
        say(float(it[0]) < 1.8 and it[1] == '0', f'Newton iterations per sample, 15 kHz sine into a BJT stage at 96 kHz: {it[0]} (before 0.16.25: 2.34), fails {it[1]}')
        n = 48000; t = np.arange(n) / n; ref = 0.4 * np.sin(2 * math.pi * 9001 * t) + 0.4 * np.sin(2 * math.pi * 11003 * t)
        edge = np.zeros(n); edge[-40:] = 0.02; tone = 0.002 * np.sin(2 * math.pi * 3500 * t)
        a, b = nmr(ref, edge, n)[0], nmr(ref, tone, n)[0]
        say(a < -10 and b > 10, f'os-pick NMR: edge step {a:.1f} dB (not audible), real 3.5 kHz alias tone {b:.1f} dB (audible)')
        small, big = 10 ** (-0.04 / 20) * np.exp(-1j * np.radians(2.4)), 10 ** (-0.5 / 20)
        off = lambda c: abs(c) * np.sin(2 * math.pi * 15013 * t + np.angle(c)) - np.sin(2 * math.pi * 15013 * t); s15 = np.sin(2 * math.pi * 15013 * t)
        v = [nmr(s15, off(small), n)[0], nmr(s15, off(small), n, music=True)[0], nmr(s15, off(big), n, music=True)[0], nmr(s15, off(small) + tone, n, music=True)[0]]
        say(v[0] > 0 and v[1] < -20 and v[2] > 0 and v[3] > 10, f'os-pick NMR: -0.04 dB/-2.4 deg at 15 kHz {v[0]:.1f} -> {v[1]:.1f} dB (not heard, taken out); -0.5 dB stays {v[2]:.1f}; alias under the same offset stays {v[3]:.1f}')
        with open(os.path.join(td, 't.net'), 'w') as f:
            f.write(TUBE)
        with open(os.path.join(td, 'm.tsv'), 'w') as f:
            f.write('BPLUS\t-\tt\tt\t250\n')
        card = '* gmk: UNVERIFIED src=test\n.MODEL 12AX7 TRIODE (MU=100 EX=1.5 KG1=1315.924 KP=679.774 KVB=25690.8{})\n'
        out = {}
        for tag, ex in (('no ISG', ''), ('ISG', ' ISG=2e-9 NG=1.8')):
            with open(os.path.join(td, 'm.lib'), 'w') as f:
                f.write(card.format(ex))
            for lev in ('-20', '10'):
                out[tag, lev] = run('dk', 'thd', os.path.join(td, 't.net'), '--models', os.path.join(td, 'm.lib'), '--map', os.path.join(td, 'm.tsv'), '--in', 'IN', '--out', 'OUT', '--levels', lev).stdout
        w = {k: 'WARN tube grid driven positive' in v for k, v in out.items()}
        say(w == {('no ISG', '-20'): False, ('no ISG', '10'): True, ('ISG', '-20'): False, ('ISG', '10'): False}, f'grid WARN only when driven positive without ISG: {w}')
    sys.exit(1 if bad else 0)


if __name__ == '__main__': main()
