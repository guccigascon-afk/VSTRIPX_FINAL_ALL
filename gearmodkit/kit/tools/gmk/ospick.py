"""gmk.ospick — os-pick: lowest oversampling of a `dk bridge` plugin whose deviation from the 8x Oracle stays under the masking threshold.
Measure (not a listening test): error = product - Oracle (everything the product adds: alias, filter, gain), noise-to-mask ratio per Bark band against
a simplified Schroeder/Terhardt model (same as VDLTS500 tests/probe_nmr.py). NMR <= 0 dB = model says inaudible. Strict assumption: loudest tone = 85 dB SPL."""
import os, re, shlex, shutil, subprocess, sys, tempfile
from gmk.core import GMK, VERSION, build_cpp, sha, usage_exit
from gmk.dkcmd import dk_setup

def _bark(f): import numpy as np; return 13 * np.arctan(0.00076 * f) + 3.5 * np.arctan((f / 7500) ** 2)
def _tq(f): import numpy as np; k = np.maximum(f, 20) / 1000; return 3.64 * k ** -0.8 - 6.5 * np.exp(-0.6 * (k - 3.3) ** 2) + 1e-3 * k ** 4
def _spread(dz): import numpy as np; return 15.81 + 7.5 * (dz + 0.474) - 17.5 * np.sqrt(1 + (dz + 0.474) ** 2)

def nmr(ref, err, fs, spl_loud=85.0):
    """Worst NMR (dB) and its centre frequency. ref/err: equal-length arrays. Hann window (0.16.15): with a rectangular one a step at the end of the
    array (resampler tail, coupling-cap drift) spread over every bin and read as noise: xfmr_amp +1.1 dB at 8x was that, not the product (-22 dB)."""
    import numpy as np
    n = len(ref); h = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(n) / n); ref = ref * h; err = err * h
    R = np.abs(np.fft.rfft(ref)) * 4 / n; E = np.abs(np.fft.rfft(err)) * 4 / n       # 4/n: tone peak = its amplitude
    cal = spl_loud - 20 * np.log10(max(R.max(), 1e-30))
    LR = 20 * np.log10(R + 1e-30) + cal; LE = 20 * np.log10(E + 1e-30) + cal
    fr = np.arange(len(R)) * fs / n; band = (fr >= 20) & (fr <= 20000)
    m = np.where((LR > -20) & band)[0]; zm = _bark(fr[m]); worst = (-999.0, 0.0)
    for zc in np.arange(0.5, 25, 0.5):
        sel = np.where(band & (np.abs(_bark(fr) - zc) <= 0.5) & (LE > -40))[0]
        if not len(sel): continue
        noise = 10 * np.log10(np.sum(10 ** (LE[sel] / 10)) / 1.5)          # 1.5 = Hann noise bandwidth (a tone fills 3 bins)
        fc = fr[sel][np.argmax(LE[sel])]
        thr = 10 ** (_tq(fc) / 10) + np.sum(10 ** ((LR[m] + _spread(zc - zm) - (14.5 + zm)) / 10)) / 1.5
        v = noise - 10 * np.log10(thr)
        if v > worst[0]: worst = (v, float(fc))
    return worst

def cmd_os_pick(a):
    if '--cpu-only' in a: return _os_pick(a)      # writes evidence/cpu_product.txt only, never the os_pick file
    import io, contextlib, datetime
    save = a[a.index('--save') + 1] if '--save' in a else os.path.join('evidence', f'os_pick_{datetime.date.today():%Y%m%d}.txt')
    buf = io.StringIO(); code = 0
    class _Tee:
        def write(self, t): sys.__stdout__.write(t); buf.write(t)
        def flush(self): sys.__stdout__.flush()
    try:
        with contextlib.redirect_stdout(_Tee()): _os_pick(list(a))
    except SystemExit as e: code = e.code if isinstance(e.code, int) else (1 if e.code else 0); (print(e.code, file=sys.stderr) if isinstance(e.code, str) else None)
    finally:
        if buf.getvalue():
            os.makedirs(os.path.dirname(os.path.abspath(save)), exist_ok=True); open(save, 'w', encoding='utf-8').write(buf.getvalue()); sys.__stdout__.write(f'(saved {save})\n')
    sys.exit(code)

def _os_pick(a):
    """gmk.py os-pick <net> --models lib --map m --in A[,B] --out C[,D] [--set S] [--gnd 0V,GND] [--board B] [--load L] [--rs R] [--levels -6,6] [--params JSON] [--linearize REF,..] [--os-list 2,4,8] [--nmr-limit 0] [--wav DIR] [--save FILE] [--vfs-in 1 --vfs-out 1] [--dsp dsp]
    gmk.py os-pick --cpu-only --dsp dsp      only the CPU of the product (20 s)
    For each OS: dk bridge into a copy of VDL_COMP_DSP_Base, render 3 music-like signals (3 tones 1245/2637/6007 Hz, 5003 Hz, 9001+11003 Hz) per level through the product Engine,
    compare with the 8x Oracle, report NMR (dB, <= limit = pass) and CPU (% of one core, stereo 48 kHz). Prints the lowest passing OS.
    --linearize REF,..: the same parts as in your `dk bridge`; the product is linearised, the Oracle is not, and every POT is also measured at 1.
    --dsp dsp: also measures the CPU of that product as it ships (stereo, 48/96/192 kHz) into evidence/cpu_product.txt with the dsp stamp the gate reads.
    The report is also written to --save FILE (default evidence/os_pick_<date>.txt in the current folder).
    --wav DIR: also writes, per OS, the product and the Oracle of that OS's worst signal (float32 wav, 48 kHz) for `gmk.py abx make <oracle.wav> <product.wav> <dir>`: the person decides."""
    import fnmatch, numpy as np, importlib.util, json
    from scipy.signal import resample_poly
    from gmk.audit import ORACLE_OS, bridge_vfs, params_json, pots_not_set
    opt = {'--board': None, '--set': '', '--close': '', '--gnd': 'GND,0V', '--map': '', '--models': None, '--load': '', '--in': None, '--out': None, '--levels': '-6,6',
           '--rs': '0', '--core': 'on', '--fit': '', '--linearize': '', '--ppc': 'auto', '--params': '{}', '--os-list': '2,4,8', '--nmr-limit': '0', '--base': None, '--f': '1000', '--wav': None, '--save': None, '--vfs-in': '1', '--vfs-out': '1', '--dsp': None}
    argv0 = list(a)
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    cpu_only = '--cpu-only' in argv0 and bool(opt['--dsp'])
    a = [x for x in a if x != '--cpu-only']
    if not cpu_only and (len(a) != 1 or not opt['--in'] or not opt['--out']): usage_exit(_os_pick.__doc__)
    if cpu_only: return _cpu_product(opt['--dsp'])
    net = a[0]; fs = 48000; sec = 1.5; lim = float(opt['--nmr-limit']); params = json.loads(params_json(opt['--params']))
    here = os.path.dirname(os.path.abspath(__file__)); kit = os.path.dirname(os.path.dirname(here))
    base = opt['--base'] or os.path.join(os.path.dirname(kit), 'VDL_COMP_DSP_Base_1_0_4')
    if not os.path.isdir(base): sys.exit(f'FAIL os-pick: base {base} not found (--base)')
    gmk = os.path.join(os.path.dirname(here), 'gmk.py'); n = int(fs * sec)
    sigs = {'3 tones 1.2/2.6/6 kHz': (1245, 2637, 6007), '5 kHz': (5003,), 'cymbal 9+11 kHz': (9001, 11003)}
    levels = [float(x) for x in opt['--levels'].split(',')]
    amp = lambda lev: np.sqrt(2.0) * 0.7745966692414834 * 10.0 ** (lev / 20.0)
    mk = lambda fl, lev: sum(amp(lev) / len(fl) * np.sin(2 * np.pi * f * np.arange(n) / fs) for f in fl)
    lin = opt['--linearize']; opt['--linearize'] = ''      # 0.16.24: --linearize simplifies the PRODUCT; the Oracle stays the full circuit (before: the reverse, so the simplification was never measured)
    pots = pots_not_set(net, opt['--board'], '')
    full = ','.join([kv for kv in opt['--set'].split(',') if kv and not any(fnmatch.fnmatchcase(p_, kv.split('=')[0]) for p_ in pots)] + [f'{p_}=1' for p_ in pots])
    posn = [opt['--set']] + ([full] if lin and pots and full != opt['--set'] else [])   # a linearised part is right near its bias point only: measure it with every pot up too
    refs = {}
    for ps in posn:
        S = dk_setup(net, {**opt, '--set': ps})
        if getattr(S['model'], 'unsup', None): sys.exit(f'FAIL os-pick: unsupported elements in Oracle: {S["model"].unsup}')
        S['model'].set_fs(float(fs) * ORACLE_OS)
        for sn, fl in sigs.items():
            for lev in levels:
                x = mk(fl, lev); S['model'].reset() if hasattr(S['model'], 'reset') else None
                refs[(ps, sn, lev)] = (x, resample_poly(S['model'].run(mk_up(fl, lev, fs, n, ORACLE_OS, amp)), 1, ORACLE_OS))
    nl = [net, '--models', opt['--models'], '--in', opt['--in'], '--out', opt['--out'], '--gnd', opt['--gnd']]
    if opt['--dsp']: opt['--vfs-in'], opt['--vfs-out'] = map(repr, bridge_vfs(opt['--dsp']))
    vin, vout = float(opt['--vfs-in']), float(opt['--vfs-out']); nl += ['--vfs-in', opt['--vfs-in'], '--vfs-out', opt['--vfs-out']]
    for k in ('--map', '--load', '--board', '--rs', '--close'):
        if opt[k] and opt[k] != '0': nl += [k, opt[k]]
    if lin: nl += ['--linearize', lin]
    print('# cmd: python3 -I ' + ' '.join(shlex.quote(x_) for x_ in [os.path.relpath(GMK).replace('\\', '/'), 'os-pick', *argv0]))      # 0.16.24: `freeze` re-runs it
    print(f'# gmk {VERSION} os-pick | netlist {net} sha256 {sha(net, 8)}')      # the release gate ties this result to the locked netlist
    print(f'os-pick {net}: NMR limit {lim:g} dB, host {fs} Hz, levels {levels} dBu, loudest tone = 85 dB SPL (assumption), error = product - {ORACLE_OS}x Oracle')
    print(f'product: --set {" ; ".join(x_ or "-" for x_ in posn)} | --linearize {lin or "-"} (Oracle: full circuit)')
    best = None; results = []; cpu_src = r'''#include "DspCore.h"
#include <chrono>
#include <cmath>
#include <cstdio>
int main(){ vdl_comp::Engine e; e.prepare(48000); float l[64],r[64]; float* ch[]{l,r}; float p[vdl_comp::kParamCount];
 for(int k=0;k<vdl_comp::kParamCount;++k)p[k]=vdl_comp::kDefault[k];
 double best=1e9;for(int q=0;q<10;++q){double ph=0; auto t0=std::chrono::steady_clock::now(); int N=48000/2/64;
 for(int j=0;j<N;++j){for(int i=0;i<64;++i){l[i]=r[i]=0.5f*std::sin(ph);ph+=6.283185307179586*1000/48000;} e.process(ch,2,64,p,false);}
 best=std::min(best,std::chrono::duration<double>(std::chrono::steady_clock::now()-t0).count()/(N*64/48000.)*100);}
 std::printf("%.2f\n",best);}'''
    for osf in [int(v) for v in opt['--os-list'].split(',')]:
        d = tempfile.mkdtemp(prefix='gmk_ospick_'); dsp = os.path.join(d, 'dsp'); worst = (-999.0, 0.0, ''); wv = None; failed = ''
        for pi, ps in reversed(list(enumerate(posn))):           # the --set position last: its build is the one the CPU line below measures
            shutil.rmtree(dsp, ignore_errors=True); shutil.copytree(base, dsp)
            rb = subprocess.run([sys.executable, gmk, 'dk', 'bridge', *nl, *(['--set', ps] if ps else []), '--outdir', dsp, '--name', 'osp', '--os', str(osf)], capture_output=True, text=True, encoding='utf-8', errors='replace')
            if rb.returncode: failed = rb.stderr[-300:]; break
            spec = importlib.util.spec_from_file_location('vdl_diag', os.path.join(dsp, 'tools', 'diagnostics.py')); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            pr = mod.Probe(dsp, params if pi == 0 else {k_: v_ for k_, v_ in params.items() if not k_.startswith('pot_')})
            try:
                for (ps_, sn, lev), (x, yref) in refs.items():
                    if ps_ != ps: continue
                    h = pr.create(float(fs)); L = pr.lib.probeLatency(h)
                    xx = (np.concatenate([x, np.zeros(L)]) / vin).astype(np.float32)
                    y = pr.process(h, xx[:, None])[L:L + n, 0].astype(float) * vout; pr.free(h)
                    w = slice(n - fs - 2400, n - 2400)                    # 1 s, ends 50 ms before the array end (resampler tail)
                    v, fc = nmr(yref[w], y[w] - yref[w], fs)
                    if v > worst[0]: worst = (v, fc, f'{sn} @ {lev:g} dBu' + (f', {ps}' if pi else '')); wv = (sn, lev, y[w].copy(), yref[w].copy())
            finally: pr.close()
        if failed: print(f'  {osf}x: bridge FAIL {failed}'); shutil.rmtree(d, ignore_errors=True); continue
        if opt['--wav'] and wv:
            from scipy.io import wavfile
            os.makedirs(opt['--wav'], exist_ok=True); tag = f"{os.path.splitext(os.path.basename(net))[0]}_{wv[0].split()[0]}_{wv[1]:g}dBu".replace(' ', '').replace('+', '')
            wavfile.write(os.path.join(opt['--wav'], f'{tag}_oracle_for_{osf}x.wav'), fs, (wv[3] / max(1.0, np.abs(wv[3]).max() * 1.05)).astype(np.float32))
            wavfile.write(os.path.join(opt['--wav'], f'{tag}_product_{osf}x.wav'), fs, (wv[2] / max(1.0, np.abs(wv[3]).max() * 1.05)).astype(np.float32))
        open(os.path.join(d, 'cpu.cpp'), 'w', encoding='utf-8').write(cpu_src)
        cpu = '-'
        exe = os.path.join(d, 'cpu' + ('.exe' if os.name == 'nt' else ''))
        if build_cpp(os.path.join(d, 'cpu.cpp'), exe, [os.path.join(dsp, 'source')], opt='-O3')[0] == 0:
            cpu = subprocess.run([exe], capture_output=True, text=True).stdout.strip()
        ok = worst[0] <= lim
        print(f'  {osf}x: worst NMR {worst[0]:7.1f} dB @ {worst[1]:6.0f} Hz ({worst[2]}) | CPU {cpu} % | {"PASS" if ok else "over"}', flush=True)
        results.append((worst[0], osf))
        if ok and best is None: best = osf
        shutil.rmtree(d, ignore_errors=True)
    if best is None:
        near = min(results) if results else None
        if lin: print(f'   --linearize {lin} is measured here against the full circuit: run again without it; if that passes, the linearised part is what is heard (do not ship it)')
        print('=> os-pick: no tested OS reaches the limit' + (f' (closest: --os {near[1]}, {near[0]:+.1f} dB)' if near else '') + '; raise the OS, drop --linearize or fix the circuit model (do not ship above the limit)')
        sys.exit(1)
    if opt['--dsp']: _cpu_product(opt['--dsp'])
    print(f'=> os-pick: use --os {best} in dk bridge (lowest OS under the masking threshold on these signals)')

CPU_PRODUCT = r'''#include "DspCore.h"
#include <chrono>
#include <ctime>
#include <cmath>
#include <cstdio>
// CPU time of this process, not wall time: other programs on the computer must not count (Windows has no such std clock: wall time there)
#ifdef _WIN32
static double now(){ return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
#else
static double now(){ return double(std::clock())/CLOCKS_PER_SEC; }
#endif
// rounds outside, settings inside: a slow second of the computer then hits one round of every setting, not all rounds of one
int main(){ const double F[]={48000.,96000.,192000.};
 struct Case { double fhz; float amp; const char* tag; };
 const Case C[]={{1000.,0.05f,"1 kHz at 0.05 FS"},{1000.,0.50f,"1 kHz at 0.50 FS"},{1000.,2.00f,"1 kHz at 2.00 FS (clip)"},{15000.,0.50f,"15 kHz at 0.50 FS"}};
 double best[12]; for(double& b:best)b=1e9;
 for(int q=0;q<12;++q) for(int s=0;s<12;++s){ const double fs=F[s/4]; const Case& c=C[s%4]; static vdl_comp::Engine e; e.prepare(fs); float l[64],r[64]; float* ch[]{l,r}; float p[vdl_comp::kParamCount];
 for(int k=0;k<vdl_comp::kParamCount;++k)p[k]=vdl_comp::kDefault[k];
 double ph=0; const double t0=now(); int N=int(fs*.2/64);
 for(int j=0;j<N;++j){for(int i=0;i<64;++i){l[i]=r[i]=c.amp*float(std::sin(ph));ph+=6.283185307179586*c.fhz/fs;} e.process(ch,2,64,p,false);}
 best[s]=std::min(best[s],(now()-t0)/(N*64/fs)*100);}
 for(int s=0;s<12;++s) std::printf("stereo product, %s: %.2f%% @ %gk\n",C[s%4].tag,best[s],F[s/4]/1000); }'''

def _cpu_product(dsp):
    """CPU of the shipped product Engine, stereo, default knobs, best of 12 runs -> evidence/cpu_product.txt (no C++ to write by hand)."""
    from gmk.core import dsp_stamp_line
    with tempfile.TemporaryDirectory(prefix='gmk_cpu_') as d:
        src, exe = os.path.join(d, 'cpu.cpp'), os.path.join(d, 'cpu' + ('.exe' if os.name == 'nt' else '')); open(src, 'w', encoding='utf-8').write(CPU_PRODUCT)
        rc, log, label = build_cpp(src, exe, [os.path.join(os.path.abspath(dsp), 'source')])
        if rc != 0: print(f'  CPU of {dsp}: NOT RUN ({log.strip()[-200:]})'); return
        out = subprocess.run([exe], capture_output=True, text=True).stdout; runs = 1
        pct = re.compile(r'([0-9.]+)% @')
        while runs < 5 and any(float(x_) > 25.0 for x_ in pct.findall(out)):      # 0.16.24: a busy/throttled computer only adds time, so the minimum is the estimate:
            new = subprocess.run([exe], capture_output=True, text=True).stdout       # repeat only when over the ceiling (same plugin: 23 % or 29 % on a shared cloud CPU)
            out = '\n'.join(min(p_, key=lambda l_: float((pct.findall(l_) or ['1e9'])[0])) for p_ in zip(out.splitlines(), new.splitlines())) + '\n'; runs += 1
    os.makedirs('evidence', exist_ok=True)
    rel_gmk = os.path.relpath(GMK, os.getcwd()).replace('\\', '/')
    dsp_rel = os.path.relpath(os.path.abspath(dsp), os.getcwd()).replace('\\', '/')
    open(os.path.join('evidence', 'cpu_product.txt'), 'w', encoding='utf-8').write(f'# cmd: python3 -I {rel_gmk} os-pick --cpu-only --dsp {dsp_rel}\n{dsp_stamp_line(".")}\n# gmk {VERSION} os-pick --dsp {dsp} | {label} | stereo, CPU time, best of {12 * runs} x 0.2 s (1 kHz + clip + 15 kHz), default knobs\n{out}')
    print('\n'.join('  ' + l for l in out.splitlines()) + '\n  (saved evidence/cpu_product.txt)')


def mk_up(fl, lev, fs, n, osf, amp):
    import numpy as np
    t = np.arange(n * osf) / (fs * osf)
    return sum(amp(lev) / len(fl) * np.sin(2 * np.pi * f * t) for f in fl)
