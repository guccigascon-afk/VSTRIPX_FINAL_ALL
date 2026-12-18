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
        hdr = open(os.path.join(out, 't_dk.h'), encoding='utf8').read() if r.returncode == 0 else ''
        say(r.returncode == 0 and 'PASS' in r.stdout and hdr.count('96000.0,512,2,3,') == 1, f'preamp 7T --table auto: rc {r.returncode}, table in header: {tl(r)}')
        if hdr and cxx:
            open(os.path.join(td, 'h.cpp'), 'w').write(H)
            c = subprocess.run([cxx, '-O2', '-std=c++17', '-Wall', '-Wextra', '-Werror', '-I' + out, os.path.join(td, 'h.cpp'), '-o', os.path.join(td, 'h')], capture_output=True, text=True)
            say(c.returncode == 0, 'harness compiles -Wall -Wextra -Werror ' + c.stderr[-200:])
            o = subprocess.run([os.path.join(td, 'h')], capture_output=True, text=True).stdout if c.returncode == 0 else ''
            m = re.search(r'null_db (-?[\d.]+)', o)
            say('on 1' in o and m is not None and float(m.group(1)) < -40, f'table active, null vs Newton on 41 Hz sine at +6 dBFS: {m.group(1) if m else "?"} dB (want < -40)')
        for tag, net, ex in (('n1', 'discrete_preamp.net', ['--table', '2,3,256']), ('n2', 'ce_bjt.net', ['--table', '2,2,8'])):
            r2, out2 = emit(td, os.path.join(FX, net), [*ex, '--table-fs', '96000'], tag)
            h2 = open(os.path.join(out2, f'{tag}_dk.h'), encoding='utf8').read() if r2.returncode == 0 else 'x'
            say(r2.returncode == 0 and 'FAIL (limits' in r2.stdout and '96000.0,' not in h2, f'negative control {net} {ex[1]}: gate FAIL, no table in header: {tl(r2)[:140]}')
        r3, out3 = emit(td, os.path.join(FX, 'triode_12ax7.net'), ['--table', '2,2,64', '--table-fs', '96000'], 'w')
        h3 = open(os.path.join(out3, 'w_dk.h'), encoding='utf8').read() if r3.returncode == 0 else 'x'
        say(r3.returncode == 0 and 'live pots' in r3.stdout and '96000.0,' not in h3, 'config with live pots: no table: ' + tl(r3)[:120])
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
