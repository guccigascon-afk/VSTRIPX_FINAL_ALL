"""tablegen: low-rank port table for `gmk.py dk emit --table K,R,N` (0.16.28).

Why: Newton on an 18-port circuit costs 0.6-10 us per sample and jumps with the music (preamp 7T: 94 % of a core at 2x). A table of the
port equations on k axes (the k directions the circuit output is most sensitive to) is read in constant time, ~100 ns per sample.
How: (1) a C++ dump of the Newton model run on training signals (music, lone sines, bass + noise, up to +10 dBFS), (2) numpy: the k axes
(eigenvectors of the output sensitivity), the r residual directions, the axis range, per solve rate, (3) the runtime (gmk_dk_runtime.h,
Model::tblSetup) fills the table at prepare(), (4) GATE: the finished header is compiled and the table is compared with Newton on 22 signals
at +6 dBFS peak (and -3 dBFS); a rate whose worst NMR > TBL_NMR_DB or worst 43 ms frame > TBL_FRAME_DB gets no table (runtime stays on Newton there).
Evidence 18/12: evidence/preamp7t_20261218/. Bass training matters: without LF22/45/70 the preamp table is +21 dB over at bass + snare."""
import math, os, shutil, subprocess, sys, tempfile
import numpy as np

TBL_NMR_DB, TBL_FRAME_DB = -6.0, -3.0     # margin below the kit's 0 dB so another host / compiler does not flip a PASS
TRAIN_DBFS = (-19.0, -3.0, 7.5, 10.5)     # peak levels of the training signals (the gate level is +6 dBFS; the table must cover the clip above it)
GATE_DBFS = (-30.0, -3.0, 6.0)            # includes -30 dBFS (Lee & Geddes 2003: zero-crossing / low-level cubic-interpolation grain)

DUMP = r'''#include <cstdio>
#include <cstdlib>
#include <vector>
#include <cmath>
#include "@NS@_dk.h"
int main(int c,char**v){ gmkdk::Model m; m.prepare(*@NS@::configs[@IDX@],atof(v[1]),nullptr); int nv=m.nv; FILE*k=fopen(v[2],"wb");
 double h[2]={double(nv),double(m.ns)}; fwrite(h,8,2,k); fwrite(m.Km.data(),8,nv*nv,k); fwrite(m.vdc.data(),8,nv,k);
 std::vector<double> J(nv*nv),cu(nv); m.eval(m.vdc.data(),cu.data(),J.data()); fwrite(cu.data(),8,nv,k); fwrite(J.data(),8,nv*nv,k);
 FILE*mf=fopen(v[3],"wb"); for(auto*a:{&m.SU,&m.SN,&m.DU,&m.DN,&m.PU})fwrite(a->data(),8,a->size(),mf); fclose(mf);
 for(int a=4;a<c;++a){ m.prepare(*@NS@::configs[@IDX@],atof(v[1]),nullptr); FILE*f=fopen(v[a],"rb"); double u; long t=0; while(fread(&u,8,1,f)==1){ m.process(u); if(++t>20000*atof(v[1])/96000&&t%11==0){ m.eval(m.v.data(),cu.data(),J.data()); fwrite(m.v.data(),8,nv,k); fwrite(cu.data(),8,nv,k); fwrite(J.data(),8,nv*nv,k);} } fclose(f);} fclose(k); }
'''
RUN = r'''#include <cstdio>
#include <cstdlib>
#include <vector>
#include "@NS@_dk.h"
int main(int c,char**v){ gmkdk::Model m; m.prepare(*@NS@::configs[@IDX@],atof(v[1]),nullptr); if(!m.tableOn()) return 3;
 for(int a=2;a+1<c;a+=2){ FILE*f=fopen(v[a],"rb"); std::vector<double> x; double u; while(fread(&u,8,1,f)==1) x.push_back(u); fclose(f); std::vector<double> y0(x.size()),y1(x.size());
  m.setTable(false); for(size_t n=0;n<x.size();++n) y0[n]=m.process(x[n]); m.setTable(true); for(size_t n=0;n<x.size();++n) y1[n]=m.process(x[n]);
  f=fopen(v[a+1],"wb"); fwrite(y0.data(),8,y0.size(),f); fwrite(y1.data(),8,y1.size(),f); fclose(f); } return 0; }
'''


def solve_rates(os_f):
    """Solve rates the dk bridge adapter (CompModel) can reach for --os os_f at 44.1 ... 192 kHz hosts (same formulas as its subAt / onceAt)."""
    out = set()
    for host in (44100, 48000, 88200, 96000, 176400, 192000):
        osr = 2.0 * host
        if os_f == 6: out.add(3.0 * host * (2 if host < 50000 else 1) if host < 100000 else osr); continue      # 3x step of the adapter (dk/os_config.py add_third)
        sub, r = os_f // 2, 1.1 * 96000.0
        while sub > 1 and osr > r: sub //= 2; r *= 2.0
        once = sub == 1 and osr > 1.1 * 48000.0 * os_f
        out.add((0.5 * osr if once else osr) * sub)
    return sorted(out)


def compiler():
    return next((p for p in (shutil.which(os.environ.get('CXX', '') or 'x'), shutil.which('clang++'), shutil.which('g++'), shutil.which('c++')) if p), None)


def _cc(cxx, src, exe, inc, extra=()):
    from gmk import cache as _gmk_cache
    fl = ['-O2', '-std=c++17', *extra]
    ckey = _gmk_cache.cpp_build_key(_gmk_cache.tool_id(cxx), fl, (), src, (inc,)) if _gmk_cache.enabled() else None
    if ckey:
        hit = _gmk_cache.get_dir('cpp', ckey, required=('bin',))
        if hit and os.path.isfile(os.path.join(hit, 'bin')):
            shutil.copy2(os.path.join(hit, 'bin'), exe)
            if os.name != 'nt':
                os.chmod(exe, 0o755)
            return
    try:
        r = subprocess.run([cxx, '-O2', '-std=c++17', '-I' + inc, *extra, src, '-o', exe], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
    except subprocess.TimeoutExpired:
        raise RuntimeError('compile timed out')
    except OSError as e:
        raise RuntimeError(f'compile failed to launch: {e}')
    if r.returncode: raise RuntimeError('compile failed: ' + r.stderr[-600:])
    if ckey and os.path.isfile(exe):
        _gmk_cache.put_dir('cpp', ckey, {'bin': exe})


def train_signals(fs, vin):
    from gmk.ospick import MUSIC, SINES, wave
    n = int(32000 * fs / 96000); t = np.arange(n) / fs; out = []
    for s in list(MUSIC) + list(SINES) + ['LF22', 'LF45', 'LF70']:
        if s.startswith('LF'):
            x = .75 * np.sin(2 * np.pi * float(s[2:]) * t) * (.7 + .3 * np.sin(2 * np.pi * 1.7 * t)) + .25 * np.random.default_rng(5).normal(size=n).clip(-3, 3) / 3 * (((t * 5) % 1) < .3)
        else:
            x = wave(s, fs, n)
        for d in TRAIN_DBFS: out.append(vin * 10 ** (d / 20) * x)
    return out


def val_signals(fs):
    """22 signals the table was NOT trained on (attack.py set, lone bass sines, burst, music)."""
    from scipy.signal import butter, sosfilt
    from gmk.ospick import MUSIC, wave
    n = int(fs); t = np.arange(n) / fs; rg = np.random.default_rng(99); nz = lambda x: x / np.abs(x).max()
    S = {'sine 30': np.sin(2 * np.pi * 30 * t), 'sine 80+7k': .8 * np.sin(2 * np.pi * 80 * t) + .2 * np.sin(2 * np.pi * 7013 * t),
         'bass+snare': nz(np.sin(2 * np.pi * 41 * t) + .9 * rg.normal(size=n) / 3 * np.exp(-((t + .1) % .3) * 30)),
         'burst 400': np.sin(2 * np.pi * 400 * t) * (((t * 4) % 1) < .4),
         'square 110': nz(sosfilt(butter(4, 18000, 'lp', fs=fs, output='sos'), np.sign(np.sin(2 * np.pi * 110 * t + .1)))),
         'white': nz(sosfilt(butter(6, 20000, 'lp', fs=fs, output='sos'), rg.normal(size=n)).clip(-3, 3)),
         'chord': nz(sum(np.sin(2 * np.pi * f * h * t + h * f) / h ** 1.3 for f in (110, 138.6, 164.8, 220) for h in range(1, 30)) * (.3 + .7 * np.exp(-(t % .5) * 5))),
         'asym pulse': nz(np.exp(-((t % (1 / 90.)) * 2500)))}
    for f in (20, 41, 55, 120): S[f'sine {f}'] = np.sin(2 * np.pi * f * t)
    S['sine 20+hf'] = .7 * np.sin(2 * np.pi * 20 * t) + .3 * np.sin(2 * np.pi * 3333 * t)
    S['bass burst 55'] = np.sin(2 * np.pi * 55 * t) * (((t * 6) % 1) < .25)
    for s in MUSIC: S[s] = wave(s, fs, n)
    return S


def _basis(kf, mf, fs, k, r):
    z = np.fromfile(kf)
    if len(z) < 2 or not np.all(np.isfinite(z)):
        raise ValueError('invalid or non-finite basis dump')
    nv = int(z[0]); ns = int(z[1]); p = 2
    if nv <= 0 or ns < 0:
        raise ValueError(f'invalid basis dimensions nv={nv} ns={ns}')
    K = z[p:p + nv * nv].reshape(nv, nv); p += nv * nv; v0 = z[p:p + nv]; p += nv; i0 = z[p:p + nv]; p += nv; J0 = z[p:p + nv * nv].reshape(nv, nv); p += nv * nv
    X = z[p:].reshape(-1, 2 * nv + nv * nv)
    if len(X) == 0:
        raise ValueError('empty basis training matrix')
    Vv, I = X[:, :nv], X[:, nv:2 * nv]
    p0 = v0 + K @ i0; dP = Vv + I @ K.T - p0; G0 = J0 @ np.linalg.inv(np.eye(nv) + K @ J0)
    w = np.fromfile(mf)
    if not np.all(np.isfinite(w)):
        raise ValueError('non-finite state-space matrices')
    c = np.cumsum([0, ns * ns, ns * nv, ns, nv, nv * ns]); SU, SN, DU, DN, PU = [w[c[i]:c[i + 1]] for i in range(5)]
    SU = SU.reshape(ns, ns); SN = SN.reshape(ns, nv); PU = PU.reshape(nv, ns)
    AA = SU - SN @ G0 @ PU; CC = DU - DN @ G0 @ PU; H = []
    for f in (60, 200, 700, 2000, 5000, 10000, 16000, 24000):
        h = -CC @ np.linalg.solve(np.exp(2j * np.pi * min(f, 0.45 * fs) / fs) * np.eye(ns) - AA, SN) - DN; H += [h.real, h.imag]
    H = np.array(H); JJ = X[:, 2 * nv:].reshape(-1, nv, nv); E1 = np.eye(nv)
    sP = dP.std(0) + 1e-12; _, sv0, U8 = np.linalg.svd(dP / sP, full_matrices=False)
    if sv0.size == 0 or not (sv0[0] > 0.0):
        raise ValueError('degenerate basis singular values')
    m8 = int((sv0 > sv0[0] * 1e-6).sum())
    if m8 <= 0:
        raise ValueError('no active basis modes')
    sc = sv0[:m8] / np.sqrt(len(dP))
    B8 = (U8[:m8] * sP).T * sc; W8 = U8[:m8] / sP / sc[:, None]
    DD = np.zeros((m8, m8))
    for j in JJ[::7]:
        dg = H @ (j @ np.linalg.inv(E1 + K @ j) - G0) @ B8; DD += dg.T @ dg
    ev, Q = np.linalg.eigh(DD); Q = Q[:, ::-1]; ev = ev[::-1]
    if ev.size == 0 or not (abs(float(ev[0])) > 0.0):
        raise ValueError('degenerate sensitivity eigenvalues')
    k = min(k, m8); W = Q[:, :k].T; Wi = W @ W8; B = B8 @ W.T; q = dP @ Wi.T
    rest = I - i0 - dP @ G0.T; Y_ = rest @ H.T; _, sy, UY = np.linalg.svd(Y_, full_matrices=False); r = min(r, nv, len(sy)); UY = UY[:r]; RT = UY @ H
    R = np.linalg.lstsq(RT @ rest.T @ rest @ RT.T, RT @ rest.T @ rest, rcond=None)[0].T
    lo, hi = q.min(0), q.max(0); m = .08 * (hi - lo); lo = lo - m; hi = hi + m
    return dict(k=k, r=r, p0=p0, i0=i0, B=B, W=Wi, G=G0, R=R, RT=RT, lo=lo, hi=hi, axes_db=np.round(10 * np.log10(np.abs(ev / ev[0]) + 1e-20))[:6].astype(int).tolist())


def literal(fs, N, b):
    if not math.isfinite(float(fs)):
        raise ValueError('non-finite table literal value')
    for key in ('p0', 'i0', 'B', 'W', 'G', 'R', 'RT', 'lo', 'hi'):
        if not all(math.isfinite(float(x)) for x in np.asarray(b[key]).ravel()):
            raise ValueError('non-finite table literal value')
    f = lambda a: '{' + ','.join(repr(float(x)) for x in np.asarray(a).ravel()) + '}'
    return '{' + f'{fs!r},{N},{b["k"]},{b["r"]},' + ','.join(f(b[x]) for x in ('p0', 'i0', 'B', 'W', 'G', 'R', 'RT', 'lo', 'hi')) + '}'


def frames_nmr(y0, y1, fs):
    from gmk.ospick import nmr
    y0 = y0[len(y0) // 3:]; y1 = y1[len(y1) // 3:]; y0c = y0 - y0.mean(); e = (y1 - y1.mean()) - y0c
    whole = nmr(y0c, e, fs, music=True)[0]
    worst, pk, N = -999.0, math.sqrt(float(np.mean(y0c ** 2))) + 1e-300, 4096
    for a in range(0, len(y0c) - N, N // 2):
        R = y0c[a:a + N]; rm = math.sqrt(float(np.mean(R ** 2)))
        if rm < pk * 10 ** (-40 / 20): continue
        worst = max(worst, nmr(R, e[a:a + N], fs, spl_loud=85 + 20 * math.log10(rm / pk), music=True)[0])
    return whole, worst


def make(build_header, ns_, cfg_idx, rates, k, r, N, vin, log=print):
    """build_header(tables_literal_or_None) -> path of a dir holding <ns_>_dk.h + gmk_dk_runtime.h for config cfg_idx.
    Returns {rate: literal} for the rates that passed the gate."""
    cxx = compiler()
    if not cxx:
        from gmk.core import install_hint
        log('WARN --table: no C++ compiler found (clang++, g++, c++): staying on Newton. Install: ' + install_hint('g++')); return {}
    done = {}
    with tempfile.TemporaryDirectory(prefix='gmk_tbl_') as td:
        d0 = build_header(None)
        src = os.path.join(td, 'dump.cpp')
        with open(src, 'w', encoding='utf-8') as _f:
            _f.write(DUMP.replace('@NS@', ns_).replace('@IDX@', str(cfg_idx)))
        exe = os.path.join(td, 'dump'); _cc(cxx, src, exe, d0, ('-fno-access-control',))
        for fs in rates:
            ar = []
            for i, x in enumerate(train_signals(fs, vin)): fn = os.path.join(td, f'x{i}'); x.tofile(fn); ar.append(fn)
            kf, mf = os.path.join(td, 'k'), os.path.join(td, 'mats')
            try:
                rc_d = subprocess.run([exe, repr(fs), kf, mf, *ar], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180)
            except subprocess.TimeoutExpired:
                log(f'WARN --table {fs:g} Hz: dump probe timed out -> Newton'); continue
            except OSError as e:
                log(f'WARN --table {fs:g} Hz: dump probe failed ({e}) -> Newton'); continue
            if rc_d.returncode:
                log(f'WARN --table {fs:g} Hz: dump probe failed (rc {rc_d.returncode}): {(rc_d.stderr or "").strip()[-200:] or "no stderr"} -> Newton'); continue
            if not os.path.isfile(kf) or not os.path.isfile(mf) or os.path.getsize(kf) < 16 or os.path.getsize(kf) % 8 != 0 or os.path.getsize(mf) < 8 or os.path.getsize(mf) % 8 != 0:
                log(f'WARN --table {fs:g} Hz: truncated dump output (k={os.path.getsize(kf) if os.path.isfile(kf) else -1}B, mats={os.path.getsize(mf) if os.path.isfile(mf) else -1}B): Newton'); continue
            try: b = _basis(kf, mf, fs, k, r)
            except (np.linalg.LinAlgError, ValueError) as e: log(f'WARN --table {fs:g} Hz: basis failed ({e}): Newton'); continue
            done[fs] = (b, literal(fs, N, b))
            for fn in ar: os.remove(fn)
        if not done: return {}
        dh = build_header({fs: lit for fs, (b, lit) in done.items()})
        src = os.path.join(td, 'run.cpp')
        with open(src, 'w', encoding='utf-8') as _f:
            _f.write(RUN.replace('@NS@', ns_).replace('@IDX@', str(cfg_idx)))
        exe = os.path.join(td, 'run'); _cc(cxx, src, exe, dh, ('-O3',))
        out = {}
        for fs, (b, lit) in done.items():
            sig = val_signals(fs); names = list(sig); ar = []
            for j, nm in enumerate(names):
                for d in GATE_DBFS:
                    fi, fo = os.path.join(td, f'v{j}_{d}'), os.path.join(td, f'o{j}_{d}'); (vin * 10 ** (d / 20) * sig[nm]).tofile(fi); ar += [fi, fo]
            try:
                rc = subprocess.run([exe, repr(fs), *ar], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180)
            except subprocess.TimeoutExpired:
                log(f'WARN --table {fs:g} Hz: table probe timed out -> Newton'); continue
            except OSError as e:
                log(f'WARN --table {fs:g} Hz: table probe failed ({e}) -> Newton'); continue
            if rc.returncode: log(f'WARN --table {fs:g} Hz: table not active in the runtime (rc {rc.returncode}): Newton'); continue
            worst = (-999.0, '', 0.0); wfr = (-999.0, '', 0.0); bad = None; trunc = None
            for j, nm in enumerate(names):
                for d in GATE_DBFS:
                    fo = os.path.join(td, f'o{j}_{d}')
                    exp_bytes = 2 * len(sig[nm]) * 8
                    got_bytes = os.path.getsize(fo) if os.path.isfile(fo) else -1
                    if got_bytes != exp_bytes:
                        trunc = f'{nm} @ {d:+g} dBFS (got {got_bytes}B, expected {exp_bytes}B)'
                        break
                    z = np.fromfile(fo).reshape(2, -1)
                    if not np.all(np.isfinite(z)): bad = (nm, d); continue
                    a, f_ = frames_nmr(z[0], z[1], fs)
                    if not (math.isfinite(a) and math.isfinite(f_)): bad = (nm, d); continue
                    if a > worst[0]: worst = (a, nm, d)
                    if f_ > wfr[0]: wfr = (f_, nm, d)
                if trunc: break
            if trunc:
                log(f'WARN --table {fs:g} Hz: truncated/missing probe output for {trunc}: Newton'); continue
            ok = bad is None and worst[0] <= TBL_NMR_DB and wfr[0] <= TBL_FRAME_DB
            log(f'table {fs:g} Hz k {b["k"]} r {b["r"]} N {N} axes {b["axes_db"]} dB: worst NMR {worst[0]:+.0f} dB ({worst[1]} @ {worst[2]:+g} dBFS), '
                f'worst 43 ms frame {wfr[0]:+.0f} dB ({wfr[1]} @ {wfr[2]:+g} dBFS)' + (f', NaN on {bad}' if bad else '')
                + f' -> {"PASS" if ok else "FAIL (limits %g / %g): no table at this rate, Newton" % (TBL_NMR_DB, TBL_FRAME_DB)}')
            if ok: out[fs] = lit
    return out
