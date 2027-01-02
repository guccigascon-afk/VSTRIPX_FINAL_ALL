"""0.16.28: `dk emit --table K,R,N` (port table instead of Newton).
1. preamp 7T (evidence/table_engine_20261217, 18 ports): table emitted at 96 kHz (gate: NMR <= -6 dB, 43 ms frame <= -3 dB at +6 dBFS), Model::tableOn(),
   and the table is within -40 dB of Newton on a 41 Hz sine at +6 dBFS.
2. negative controls: discrete_preamp with a 256 grid, and a grid of 8, FAIL the gate -> no table in the header (runtime stays on Newton).
3. a config with live pots (triode_12ax7) gets no table."""
import os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.dirname(HERE); ROOT = os.path.dirname(KIT)
GMK = os.path.join(KIT, 'tools', 'gmk.py'); FX = os.path.join(ROOT, 'fixtures', 'bridge_suite')

H = r'''#include <cstdio>
#include <cmath>
#include <vector>
#include "t_dk.h"
int main(){ gmkdk::Model m; m.prepare(*t::configs[0],96000,nullptr); printf("on %d\n",int(m.tableOn())); if(!m.tableOn()) return 0;
 const int n=48000; std::vector<double> a(n),b(n); m.setTable(false); for(int i=0;i<n;++i)a[i]=m.process(2.0*std::sin(6.2831853*41*i/96000.)); m.setTable(true); for(int i=0;i<n;++i)b[i]=m.process(2.0*std::sin(6.2831853*41*i/96000.));
 double e=0,s=0; for(int i=n/2;i<n;++i){e+=(a[i]-b[i])*(a[i]-b[i]); s+=a[i]*a[i];} printf("null_db %.1f\n",10*std::log10(e/s+1e-30)); }
'''

H2 = r'''#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <new>
#include <atomic>
#include <vector>
#include <array>
#include <complex>
#include <memory>
#include <algorithm>
#include <string>
#include <map>
#include <functional>
#include <sstream>
#include <iostream>
#define private public
#include "CompModel.h"
#undef private
static std::atomic<long> g_cnt{0}; static std::atomic<bool> g_on{false};
void* operator new(std::size_t n){ if(g_on.load()) g_cnt.fetch_add(1); void*p=std::malloc(n?n:1); if(!p) throw std::bad_alloc(); return p; }
void operator delete(void*p) noexcept { std::free(p); }
void operator delete(void*p, std::size_t) noexcept { std::free(p); }
int main(){ static vdl_comp::CompModel m; m.prepare(96000.0); auto& L=m.dk_[0][0]; auto& R=m.dk_[1][0];
 printf("share %d %d %d %d\n",int(L.tableOn()),int(R.tableOn()),int(R.tblSrc==&L),int(R.tblOwn.empty()));
 g_on=true; g_cnt=0; float in[2],out[2]; double mx=0; long bad=0;
 for(int i=0;i<48000;++i){ float u=0.5f*std::sin(6.2831853f*41.f*i/96000.f)+0.2f*std::sin(6.2831853f*7001.f*i/96000.f); in[0]=u; in[1]=0.7f*u; m.processFrame(in,nullptr,out,2); mx=std::fmax(mx,std::fabs(out[1])); bad+=!std::isfinite(out[0])||!std::isfinite(out[1]); }
 printf("allocs %ld bad %ld maxout %.3f\n",g_cnt.load(),bad,mx); }
'''


def emit(td, net, extra, name='t', lib=None, mp=None):
    out = os.path.join(td, 'o_' + name)
    r = subprocess.run([sys.executable, '-I', GMK, 'dk', 'emit', net, '--models', lib or os.path.join(FX, 'models.lib'), '--map', mp or os.path.join(FX, 'sync_map.tsv'),
                        '--gnd', '0V,GND', '--in', 'IN', '--out', 'OUT', '--config', 'MAIN=', '--outdir', out, '--name', name, *extra],
                       capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=900)
    return r, out


def main():
    bad = 0

    def say(ok, msg):
        nonlocal bad
        print(f"{'PASS' if ok else 'FAIL'} {msg}"); bad += not ok
    cxx = shutil.which('g++') or shutil.which('clang++') or shutil.which('c++')
    tl = lambda r: ' '.join(l for l in r.stdout.splitlines() if l.startswith(('table', 'WARN')))[:200]
    EV = os.path.join(ROOT, 'evidence', 'table_engine_20261217')
    with tempfile.TemporaryDirectory(prefix='gmk_tbl_') as td:
        r, out = emit(td, os.path.join(EV, 'preamp7t.net'), ['--table', 'auto', '--table-fs', '96000'], 't', os.path.join(KIT, 'models', 'audio_std.lib'), os.path.join(EV, 'preamp7t_map.tsv'))
        hdr = ''
        if r.returncode == 0:
            with open(os.path.join(out, 't_dk.h'), encoding='utf8') as f:
                hdr = f.read()
        say(r.returncode == 0 and 'PASS' in r.stdout and hdr.count('96000.0,512,2,3,') == 1, f'preamp 7T --table auto: rc {r.returncode}, table in header: {tl(r)}')
        if hdr and cxx:
            with open(os.path.join(td, 'h.cpp'), 'w') as f:
                f.write(H)
            c = subprocess.run([cxx, '-O2', '-std=c++17', '-Wall', '-Wextra', '-Werror', '-I' + out, os.path.join(td, 'h.cpp'), '-o', os.path.join(td, 'h')], capture_output=True, text=True)
            say(c.returncode == 0, 'harness compiles -Wall -Wextra -Werror ' + c.stderr[-200:])
            o = subprocess.run([os.path.join(td, 'h')], capture_output=True, text=True).stdout if c.returncode == 0 else ''
            m = re.search(r'null_db (-?[\d.]+)', o)
            say('on 1' in o and m is not None and float(m.group(1)) < -40, f'table active, null vs Newton on 41 Hz sine at +6 dBFS: {m.group(1) if m else "?"} dB (want < -40)')
        if hdr and cxx:
            # 0.16.30: bridge adapter, stereo: the right channel must read the left channel's table (built once), no heap allocation, finite output
            pj = os.path.join(td, 'pj')
            ri = subprocess.run([sys.executable, '-I', GMK, 'init', pj, '--name', 'T', '--code', 'Tst1', '--comp-base'], capture_output=True, text=True, encoding='utf-8', errors='replace')
            rb = subprocess.run([sys.executable, '-I', GMK, 'dk', 'bridge', os.path.join(EV, 'preamp7t.net'), '--models', os.path.join(KIT, 'models', 'audio_std.lib'), '--map', os.path.join(EV, 'preamp7t_map.tsv'),
                                 '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND', '--outdir', os.path.join(pj, 'dsp'), '--name', 'pre', '--os', '2', '--table', 'auto', '--table-fs', '96000'],
                                capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=900)
            src = os.path.join(pj, 'dsp', 'source')
            with open(os.path.join(td, 'h2.cpp'), 'w') as f:
                f.write(H2)
            c2 = subprocess.run([cxx, '-O2', '-std=c++17', '-Wno-mismatched-new-delete', '-I' + src, os.path.join(td, 'h2.cpp'), '-o', os.path.join(td, 'h2')], capture_output=True, text=True) if rb.returncode == 0 else None
            say(ri.returncode == 0 and rb.returncode == 0 and c2 is not None and c2.returncode == 0, 'bridge adapter (CompModel) harness builds: ' + (c2.stderr[-200:] if c2 else rb.stdout[-200:]))
            o2 = subprocess.run([os.path.join(td, 'h2')], capture_output=True, text=True).stdout if c2 is not None and c2.returncode == 0 else ''
            say(o2.startswith('share 1 1 1 1'), 'stereo: right channel reads the left channel table (tableOn both, tblSrc = left, no table of its own): ' + (o2.splitlines()[0] if o2 else 'no output'))
            m2 = re.search(r'allocs (\d+) bad (\d+) maxout (\S+)', o2)
            say(m2 is not None and m2.group(1) == '0' and m2.group(2) == '0', 'RT: 0 heap allocations and finite output in processFrame, table path, stereo, +6 dBFS bass + 7 kHz: ' + (m2.group(0) if m2 else '?'))
        for tag, net, ex in (('n1', 'discrete_preamp.net', ['--table', '2,3,256']), ('n2', 'ce_bjt.net', ['--table', '2,2,8'])):
            r2, out2 = emit(td, os.path.join(FX, net), [*ex, '--table-fs', '96000'], tag)
            h2 = 'x'
            if r2.returncode == 0:
                with open(os.path.join(out2, f'{tag}_dk.h'), encoding='utf8') as f:
                    h2 = f.read()
            say(r2.returncode == 0 and 'FAIL (limits' in r2.stdout and '96000.0,' not in h2, f'negative control {net} {ex[1]}: gate FAIL, no table in header: {tl(r2)[:140]}')
        r3, out3 = emit(td, os.path.join(FX, 'triode_12ax7.net'), ['--table', '2,2,64', '--table-fs', '96000'], 'w')
        h3 = 'x'
        if r3.returncode == 0:
            with open(os.path.join(out3, 'w_dk.h'), encoding='utf8') as f:
                h3 = f.read()
        say(r3.returncode == 0 and 'live pots' in r3.stdout and '96000.0,' not in h3, 'config with live pots: no table: ' + tl(r3)[:120])
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
