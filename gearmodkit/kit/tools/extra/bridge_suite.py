#!/usr/bin/env python3
"""bridge_suite.py — netlist -> plugin on 5 reference circuits (BJT, JFET, transformer+core, opto, triode), the path a V Doan engineer takes.
Per circuit: dk bridge -> dsp/run.py check -> audit-4b (product Engine vs Oracle) at several frequencies/levels -> CPU of the product Engine.
Usage: python3 bridge_suite.py [--only name,..] [--os 8] [--keep DIR] [--null -60]   (needs g++, scipy, numpy; ngspice not needed)"""
import math, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.dirname(os.path.dirname(HERE)); ROOT = os.path.dirname(KIT)
sys.path.insert(0, os.path.join(KIT, 'tools'))
from gmk.core import resolve_vdl_base
GMK = os.path.join(KIT, 'tools', 'gmk.py'); FX = os.path.join(ROOT, 'fixtures', 'bridge_suite'); BASE = resolve_vdl_base(ROOT)
# name: (in, out, --set, audit levels, audit freqs, --vfs-out V = full scale above the output peak at the last level: the plugin clamps at 16 full scales)
SUITE = {'ce_bjt': ('IN', 'OUT', '', '-20,-6', '1000,5000', '4'), 'jfet_cs': ('IN', 'OUT', '', '-20,-6', '1000,5000', '2'),
         'xfmr_amp': ('IN', 'SEC', '', '-10,6', '1000,5000', '40'), 'opto_comp': ('IN', 'OUT', '', '-10,10', '1000,5000', '4'),
         'triode_12ax7': ('IN', 'OUT', 'P1=0.5', '-20,0', '1000,5000', '40')}
CPU = r'''#include "DspCore.h"
#include <chrono>
#include <cstdio>
int main(){ vdl_comp::Engine e; e.prepare(48000); float l[64],r[64]; float* ch[]{l,r}; float p[vdl_comp::kParamCount];
 for(int k=0;k<vdl_comp::kParamCount;++k)p[k]=vdl_comp::kDefault[k];
 double ph=0; auto t0=std::chrono::steady_clock::now(); int N=48000*5/64;
 for(int j=0;j<N;++j){for(int i=0;i<64;++i){l[i]=r[i]=0.5f*std::sin(ph);ph+=2*M_PI*1000/48000;} e.process(ch,2,64,p,false);}
 std::printf("%.2f\n", std::chrono::duration<double>(std::chrono::steady_clock::now()-t0).count()/5*100);}'''
def cpp_build(src, out, inc):
    """M3: compile with the computer's compiler (g++/clang++; Visual Studio on Windows) via core.build_cpp. -> (rc or None, log)."""
    sys.path.insert(0, os.path.join(KIT, 'tools'))
    from gmk.core import build_cpp
    rc, log, _ = build_cpp(src, out, include=[inc], opt='-O3'); return rc, log
def run(cmd, **k): return subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', **{'timeout': 1800, **k})
def _opt(args, flag, default=None):
    if flag not in args: return default
    i = args.index(flag)
    if i + 1 >= len(args): raise ValueError(f'missing value for {flag}')
    return args[i + 1]
def main(a):
    try:
        only_s = _opt(a, '--only')
        only = [x for x in only_s.split(',') if x] if only_s is not None else list(SUITE)
        if not only: raise ValueError('empty --only list')
        unknown = [x for x in only if x not in SUITE]
        if unknown: raise ValueError(f'unknown circuit(s) in --only: {", ".join(unknown)}')
        osf = _opt(a, '--os', '8')
        thr = float(_opt(a, '--null', '-60'))
        if not math.isfinite(thr): raise ValueError('--null must be finite')
        keep = _opt(a, '--keep')
    except ValueError as e:
        print(f'FAIL bridge_suite: {e}', file=sys.stderr); return 2
    rows = []; bad = 0
    sys.path.insert(0, os.path.join(KIT, 'tools'))
    from gmk.core import install_hint
    if os.name != 'nt' and not (shutil.which('g++') or shutil.which('clang++')):
        print('FAIL bridge_suite: no C++ compiler (g++/clang++) on PATH -> ' + install_hint('g++')); return 1
    for name in only:
        i_, o_, st, levs, freqs, vfs = SUITE[name]; d = tempfile.mkdtemp(prefix=f'gmk_suite_{name}_')
        try:
            dsp = os.path.join(d, 'dsp'); shutil.copytree(BASE, dsp)
            nl = [os.path.join(FX, name + '.net'), '--models', os.path.join(FX, 'models.lib'), '--map', os.path.join(FX, 'sync_map.tsv'), '--in', i_, '--out', o_, '--gnd', '0V,GND']
            if st: nl += ['--set', st]
            try:
                rb = run([sys.executable, GMK, 'dk', 'bridge', *nl, '--outdir', dsp, '--name', name, '--os', osf, '--vfs-out', vfs])
            except (subprocess.TimeoutExpired, OSError) as e:
                rb = subprocess.CompletedProcess([], 1, '', str(e))
            rc = None
            if rb.returncode == 0:
                try:
                    rc = run([sys.executable, os.path.join(dsp, 'run.py'), 'check'])
                except (subprocess.TimeoutExpired, OSError) as e:
                    rc = subprocess.CompletedProcess([], 1, '', str(e))
            chk = 'PASS' if rc and rc.returncode == 0 else 'FAIL'
            worst = -999.0; verdicts = []
            if chk == 'PASS':
                for f in freqs.split(','):
                    try:
                        r = run([sys.executable, GMK, 'audit-4b', *nl, '--dsp', dsp, '--levels', levs, '--f', f, '--null', f'{thr:g}'], timeout=900)
                    except (subprocess.TimeoutExpired, OSError):
                        verdicts.append(f'{f}:FAIL'); bad += 1; continue
                    nulls = [float(x) for x in re.findall(r'^Null \(B-A re A rms\)\s+(-?[0-9.]+) dB', r.stdout, re.M)]
                    if not nulls: verdicts.append(f'{f}:NO-DATA'); bad += 1; continue
                    worst = max(worst, max(nulls)); verdicts.append(f'{f}:{"ok" if r.returncode == 0 else "FAIL"}')
                    if r.returncode: bad += 1
            else: bad += 1
            cpu = '-'
            if chk == 'PASS':
                with open(os.path.join(d, 'cpu.cpp'), 'w', encoding='utf-8') as _f: _f.write(CPU)
                if cpp_build(os.path.join(d, 'cpu.cpp'), os.path.join(d, 'cpu'), os.path.join(dsp, 'source'))[0] == 0:
                    try:
                        cpu = run([os.path.join(d, 'cpu')]).stdout.strip()
                    except (subprocess.TimeoutExpired, OSError):
                        cpu = '-'; bad += 1
            rows.append((name, rb.returncode == 0, chk, worst, ' '.join(verdicts), cpu))
            print(f'{name:10s} bridge {"ok" if rb.returncode == 0 else "FAIL"} | run.py check {chk} | worst null {worst:7.1f} dB (limit {thr:g}) | {" ".join(verdicts)} | CPU stereo 48k {cpu} % of one core, {osf}x', flush=True)
            if rb.returncode: print(rb.stderr[-600:] + rb.stdout[-300:])
            if keep: shutil.copytree(d, os.path.join(keep, name), dirs_exist_ok=True)
        finally:
            shutil.rmtree(d, ignore_errors=True)
    print(f'bridge_suite: {"PASS" if not bad else "FAIL"} ({len(rows)} circuits, {bad} problems)'); return 1 if bad else 0
if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
