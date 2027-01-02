"""gmk.ospick — os-pick: lowest oversampling of a `dk bridge` plugin whose deviation from the 16x Oracle stays under the masking threshold.
Measure (not a listening test): error = product - Oracle (everything the product adds: alias, filter, gain), noise-to-mask ratio per Bark band against
a simplified Schroeder/Terhardt model (same as VDLTS500 tests/probe_nmr.py). NMR <= 0 dB = model says inaudible. Strict assumption: loudest tone = 85 dB SPL."""
import hashlib, math, os, pathlib, re, shlex, shutil, subprocess, sys, tempfile, time
from gmk.core import GMK, VERSION, build_cpp, read_text, rel_or_abs, resolve_vdl_base, seal, sha, usage_exit
from gmk.inputs import fail, num

def _bark(f): import numpy as np; return 13 * np.arctan(0.00076 * f) + 3.5 * np.arctan((f / 7500) ** 2)
def _tq(f): import numpy as np; k = np.maximum(f, 20) / 1000; return 3.64 * k ** -0.8 - 6.5 * np.exp(-0.6 * (k - 3.3) ** 2) + 1e-3 * k ** 4
def _spread(dz): import numpy as np; return 15.81 + 7.5 * (dz + 0.474) - 17.5 * np.sqrt(1 + (dz + 0.474) ** 2)

DBU_PK = -20.0 * math.log10(math.sqrt(2.0) * 0.7745966692414834)      # dBu of a sine of 1 V peak
LIN_DB, LIN_DEG = 0.1, 5.0        # AGENTS ear table: a level/phase offset below this is not heard (also safe vs 35 us L/R phase cue, A38)
BASS_HARM_CAP_DB = -60.0          # 0.a (A21/A22): below 100 Hz fundamental, cap each harmonic error at 0.1% (-60 dB)

def _nums(text, flag, many=True):
    """Parse a numeric CLI value; a malformed one exits with a one-line FAIL, not a traceback (audit 18/12)."""
    try:
        v = [float(x) for x in str(text).split(',')]
    except ValueError:
        sys.exit(f'FAIL os-pick {flag}: want {"comma-separated numbers (e.g. -18,0)" if many else "one number"}, got {text!r}')
    if not many and len(v) != 1: sys.exit(f'FAIL os-pick {flag}: want one number, got {text!r}')
    if not all(math.isfinite(x) for x in v): sys.exit(f'FAIL os-pick {flag}: values must be finite, got {text!r}')
    return v if many else v[0]

def dbfs_to_dbu(dbfs_list, vin, input_gain_db=0.0):
    """Convert peak dBFS levels (anchored to vin V/FS) + optional pre-circuit input gain (dB) to equivalent sine dBu levels."""
    if not (math.isfinite(float(vin)) and float(vin) > 0): raise ValueError(f'V/FS must be a number above 0, got {vin!r}')
    dbu0 = 20.0 * math.log10(max(float(vin), 1e-12) / (math.sqrt(2.0) * 0.7745966692414834))
    return [round(dbu0 + float(db) + float(input_gain_db), 2) for db in dbfs_list]

def _measurable(ref, err):
    """(ref, err) as float arrays that can be squared, or ValueError: a NaN is in no band and above no limit, so it read as `nobody hears it`. Both are scaled alike when a square would overflow (only the ratio is used)."""
    import numpy as np
    ref, err = np.asarray(ref, dtype=float), np.asarray(err, dtype=float)
    if len(ref) != len(err) or not len(ref) or not (np.isfinite(ref).all() and np.isfinite(err).all()): raise ValueError('NMR: empty, unequal or non-finite signals')
    top = max(np.abs(ref).max(), np.abs(err).max())
    return (ref / top, err / top) if top > 1e100 else (ref, err)

def _music_nmr(yref, y, fs):
    """nmr(music=True) of a product against its reference; (999, 0) when one of them cannot be measured: over every limit."""
    import numpy as np
    if len(y) != len(yref) or not (np.isfinite(y).all() and np.isfinite(yref).all()) or not np.isfinite(y - yref).all(): return 999.0, 0.0
    v, fc = nmr(yref, y - yref, fs, music=True); return (v, fc) if math.isfinite(v) else (999.0, 0.0)

def linear_and_alias(ref, err, fs, spl_loud=85.0):
    """Separate worst linear mag/phase offset per third-octave band from alias-only NMR (0.e / A28)."""
    import numpy as np
    ref, err = _measurable(ref, err); n = len(ref); h = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(n) / n); ref_w = ref * h; err_w = err * h
    Rc = np.fft.rfft(ref_w) * 4 / n; Ec = np.fft.rfft(err_w) * 4 / n; R = np.abs(Rc)
    fq = np.arange(len(R)) * fs / n; Ec_al = Ec.copy()
    worst_db, worst_deg, lin_fc = 0.0, 0.0, 0.0
    tot_p = float(np.sum(R ** 2))
    for k in range(31):
        b = (fq >= 20 * 2 ** (k / 3)) & (fq < 20 * 2 ** ((k + 1) / 3)); p = float(np.sum(R[b] ** 2))
        if p <= 0: continue
        g = np.sum(Ec[b] * np.conj(Rc[b])) / p
        Ec_al[b] -= g * Rc[b]
        if tot_p > 0 and p / tot_p < 1e-3: continue
        db = float(20 * np.log10(abs(1 + g) + 1e-30)); deg = float(np.degrees(np.angle(1 + g)))
        if abs(db) > abs(worst_db): worst_db, lin_fc = db, float(20 * 2 ** ((k + 0.5) / 3))
        if abs(deg) > abs(worst_deg): worst_deg = deg
    cal = spl_loud - 10 * np.log10(max(np.sum(R ** 2) / 1.5, 1e-60))
    E = np.abs(Ec_al); LR = 20 * np.log10(R + 1e-30) + cal; LE = 20 * np.log10(E + 1e-30) + cal
    band = (fq >= 20) & (fq <= 20000); m = np.where((LR > -20) & band)[0]; zm = _bark(fq[m]); al = (-999.0, 0.0)
    for zc in np.arange(0.5, 25, 0.5):
        sel = np.where(band & (np.abs(_bark(fq) - zc) <= 0.5) & (LE > -40))[0]
        if not len(sel): continue
        noise = 10 * np.log10(np.sum(10 ** (LE[sel] / 10)) / 1.5); fc = fq[sel][np.argmax(LE[sel])]
        thr = 10 ** (_tq(fc) / 10) + np.sum(10 ** ((LR[m] + _spread(zc - zm) - (14.5 + zm)) / 10)) / 1.5
        v = float(noise - 10 * np.log10(thr))
        if v > al[0]: al = (v, float(fc))
    return {'lin_db': worst_db, 'lin_deg': worst_deg, 'lin_fc': lin_fc, 'alias_nmr': al[0], 'alias_fc': al[1]}

def nmr(ref, err, fs, spl_loud=85.0, music=False):
    """Worst NMR (dB) and its centre frequency. ref/err: equal-length arrays. Hann window (0.16.15): with a rectangular one a step at the end of the
    array (resampler tail, coupling-cap drift) spread over every bin and read as noise: xfmr_amp +1.1 dB at 8x was that, not the product (-22 dB).
    music=True (0.16.25): (1) a plain level/phase offset of a third-octave band is not noise: below 0.1 dB AND 5 deg it is taken out, above it stays in
    (MP573 2x, 15 kHz: -0.04 dB, -2.4 deg read as NMR +5.4 dB; the alias itself is -24 dB); (2) spl_loud is the level of the whole signal, not of its loudest line."""
    import numpy as np
    ref, err = _measurable(ref, err); n = len(ref); h = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(n) / n); ref = ref * h; err = err * h
    Rc = np.fft.rfft(ref) * 4 / n; Ec = np.fft.rfft(err) * 4 / n; R = np.abs(Rc)       # 4/n: tone peak = its amplitude
    cal = spl_loud - 20 * np.log10(max(R.max(), 1e-30))
    if music:
        fq = np.arange(len(R)) * fs / n
        for k in range(31):                                                   # third octaves from 20 Hz
            b = (fq >= 20 * 2 ** (k / 3)) & (fq < 20 * 2 ** ((k + 1) / 3)); p = np.sum(R[b] ** 2)
            if p <= 0: continue
            g = np.sum(Ec[b] * np.conj(Rc[b])) / p                            # product = (1 + g) x Oracle in this band
            if abs(20 * np.log10(abs(1 + g) + 1e-30)) < LIN_DB and abs(np.degrees(np.angle(1 + g))) < LIN_DEG: Ec[b] -= g * Rc[b]
        cal = spl_loud - 10 * np.log10(max(np.sum(R ** 2) / 1.5, 1e-60))
    E = np.abs(Ec)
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
    band_idx = np.where(band)[0]
    if len(band_idx):
        i0 = band_idx[int(np.argmax(R[band_idx]))]; tot_p = float(np.sum(R[band_idx] ** 2))
        sl0 = slice(max(0, i0 - 1), i0 + 2); p0 = float(np.sum(R[sl0] ** 2))
        f0 = float(np.sum(fr[sl0] * (R[sl0] ** 2)) / p0) if p0 > 0.0 else float(fr[i0])
        if 20.0 <= f0 < 100.0 and tot_p > 0.0 and p0 / tot_p >= 0.1:
            r0 = np.sqrt(p0 / 1.5)
            for k in range(2, 11):
                fk = k * f0
                if fk > 20000.0: break
                ik = int(round(fk * n / fs))
                if ik - 1 <= i0 + 1 or ik >= len(E): continue
                ek = np.sqrt(float(np.sum(E[max(0, ik - 1):ik + 2] ** 2)) / 1.5)
                if ek > 0.0:
                    v_bass = float(20.0 * np.log10(ek / max(r0, 1e-30)) - BASS_HARM_CAP_DB)
                    if v_bass > worst[0]: worst = (v_bass, float(fk))
    return worst

# 0.16.25: what the pick is made on. Partials on a 1 Hz grid with fixed phases: the same periodic waveform at every sample rate, no resampler in the source.
MUSIC = ('3 tones 1.2/2.6/6 kHz', 'sawtooth lead 523 Hz', 'cymbal noise 5-16 kHz', 'full mix (pink noise)', 'solo high note 3.1 kHz', 'bass note 41 Hz + snare')   # 0.a: the bass note puts >=10% of the power in one <100 Hz line, so the -60 dB harmonic cap can fire; the solo: little to mask its alias, and real (JFET DI 2x: passes the other 4, +19 dB here)
SINES = {'5 kHz sine': (5003,), '9+11 kHz sines': (9001, 11003)}                # one pure tone at overload level: --strict only

def wave(name, fs_out, n, fs=48000):
    """Test signal `name` at fs_out (a multiple of fs), n samples at fs long, peak <= 1."""
    import numpy as np
    osf = int(round(fs_out / fs)); N = n * osf
    tones = (1245, 2637, 6007) if name == MUSIC[0] else SINES.get(name)
    if tones:
        t = np.arange(N) / fs_out; return sum(np.sin(2 * np.pi * f * t) for f in tones) / len(tones)
    if name == MUSIC[4]:
        t = np.arange(N) / fs_out; return sum(a_ * np.sin(2 * np.pi * 3136 * k * t + k) for k, a_ in ((1, 1.0), (2, 0.25), (3, 0.06))) / 1.31
    f = np.arange(20, 18000); ph = np.random.default_rng(7).uniform(0, 2 * np.pi, len(f))
    a = {MUSIC[1]: np.where(f % 523 == 0, 523.0 / f, 0.0), MUSIC[2]: np.where((f > 5000) & (f < 16000), 1.0, 0.0), MUSIC[3]: 1 / np.sqrt(f),
         MUSIC[5]: np.where(f == 41, 1.0, 0.0) + np.where(f == 82, 0.3, 0.0) + np.where(f == 123, 0.1, 0.0) + np.where((f >= 200) & (f <= 5000), 0.008, 0.0)}[name]
    def syn(k): S = np.zeros(fs * k // 2 + 1, complex); S[f] = a * np.exp(1j * ph) * k; return np.fft.irfft(S, fs * k)
    x = syn(osf) / np.abs(syn(8)).max()                                           # one scale for every rate
    return np.tile(x, N // len(x) + 1)[:N]

ORACLE_CPP = r'''#include "orc_dk.h"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>
struct SolvedPorts { using type = std::vector<double> gmkdk::Model::*; friend type get(SolvedPorts); }; struct PortSources { using type = std::vector<double> gmkdk::Model::*; friend type get(PortSources); };
template <class T, typename T::type M> struct Peek { friend typename T::type get(T) { return M; } }; template struct Peek<SolvedPorts, &gmkdk::Model::v>; template struct Peek<PortSources, &gmkdk::Model::pin>;   // read-only look at two private vectors: Python names the stuck part from them
static void dump(const char* nm, const std::vector<double>& a) { std::fprintf(stderr, " %s=", nm); for (size_t q = 0; q < a.size(); ++q) std::fprintf(stderr, "%s%.17g", q ? "," : "", a[q]); }
int main(int c, char** v) { long bad = 0; for (int k = 2, si = 0; k + 1 < c; k += 2, ++si) {
    std::FILE* f = std::fopen(v[k], "rb"); if (!f) return 2; std::fseek(f, 0, SEEK_END); const size_t n = size_t(std::ftell(f)) / 8; std::rewind(f);
    std::vector<double> x(n); if (std::fread(x.data(), 8, n, f) != n) return 2; std::fclose(f);
    static gmkdk::Model m; m.prepare(*orc::configs[0], std::atof(v[1]), nullptr);
    long f0 = -1, prev = 0, lost = 0; for (size_t i = 0; i < n; ++i) { x[i] = m.process(x[i]); lost += !std::isfinite(x[i]); if (m.fails > prev && f0 < 0) { f0 = long(i); if (!bad) { std::fprintf(stderr, "stuck_at"); dump("p", m.*get(PortSources{})); dump("v", m.*get(SolvedPorts{})); std::fprintf(stderr, "\n"); } } prev = m.fails; }
    if (m.fails > 0) std::fprintf(stderr, "sig_idx=%d sample_idx=%ld failed_count=%d\n", si, f0, int(m.fails));
    if (lost > 0) std::fprintf(stderr, "sig_idx=%d nonfinite_count=%ld\n", si, lost);
    bad += m.fails + lost;
    f = std::fopen(v[k + 1], "wb"); if (!f) return 2; const size_t put = std::fwrite(x.data(), 8, n, f); if (std::fclose(f) != 0 || put != n) return 2; }
    std::printf("%ld\n", bad); return 0; }'''

def _resolve_step_timeout(raw=None):
    """Resolve os-pick per-step timeout (seconds) from CLI flag or GMK_OSPICK_TIMEOUT env var (default 300)."""
    val = os.environ.get('GMK_OSPICK_TIMEOUT', '300') if raw is None else raw
    try:
        t = int(val)
    except (TypeError, ValueError):
        sys.exit(f'FAIL os-pick --step-timeout: expected positive integer seconds, got {val!r}')
    if t <= 0:
        sys.exit(f'FAIL os-pick --step-timeout: expected positive integer seconds, got {t}')
    return t

def _run_step(cmd, timeout, **kw):
    """Run a subprocess step with timeout, converting TimeoutExpired into a clean FAIL SystemExit (no raw traceback)."""
    try:
        return subprocess.run(cmd, timeout=timeout, **kw)
    except subprocess.TimeoutExpired:
        label = os.path.basename(str(cmd[0])) if cmd else 'command'
        sys.exit(f'FAIL os-pick: step timed out after {timeout}s: {label}')

def emit_cmd(gmk, net, opt, d, step_timeout=None):
    t = _resolve_step_timeout(opt.get('--step-timeout') if step_timeout is None else step_timeout)
    c = [sys.executable, gmk, 'dk', 'emit', net, '--models', opt['--models'], '--in', opt['--in'], '--out', opt['--out'], '--gnd', opt['--gnd'], '--config', 'MAIN=' + opt['--set'], '--name', 'orc', '--outdir', d]
    for k in ('--map', '--load', '--board', '--rs', '--close', '--core', '--fit', '--linearize', '--temp'):
        if opt.get(k) and opt[k] not in (('27',) if k == '--temp' else ('0', 'on')): c += [k, opt[k]]
    return _run_step(c, t, capture_output=True, text=True, encoding='utf-8', errors='replace')

def _stuck_part(net, opt, fs8, line):
    """Text of dk_engine name_stuck() for the first sample the C++ core did not solve (its port sources and last solved ports are in `line`); '' when Python cannot rebuild that circuit."""
    import contextlib, io
    from gmk.dk import dk_setup
    try:
        p, v = ([float(x) for x in f.split('=')[1].split(',')] for f in line.split()[1:3])
        with contextlib.redirect_stdout(io.StringIO()): m = dk_setup(net, opt)['model']; m.dc(); m.set_fs(fs8)
        return m.name_stuck(p, v) if len(p) == len(v) == m.Nv.shape[0] else ''
    except (Exception, SystemExit): return ''             # this only explains a FAIL that is already certain

def oracle_runs(gmk, net, opt, fs8, xs, strict=True, levels=None, step_timeout=None):
    """Full circuit (never linearised) through the kit's C++ core at rate fs8 -> [output]. 0.16.25: was the Python solver, > 8 minutes on full-band signals. This tool
    compares oversampling factors of one solver; the solver itself is held against Python and ngspice by `dk verify-cpp` and `audit-4b`."""
    import numpy as np
    t = _resolve_step_timeout(opt.get('--step-timeout') if step_timeout is None else step_timeout)
    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix='gmk_orc_') as d:
        r = emit_cmd(gmk, net, opt, d, step_timeout=t)
        if r.returncode and not strict: return None
        if r.returncode: sys.exit(f'FAIL os-pick: Oracle circuit: {(r.stderr or r.stdout)[-400:]}')
        src, exe = os.path.join(d, 'orc.cpp'), os.path.join(d, 'orc' + ('.exe' if os.name == 'nt' else '')); nv_ = int((re.findall(r'nl ports (\d+)', read_text(os.path.join(d, 'orc_dk.h'))) or ['0'])[0])
        pathlib.Path(src).write_text(f'#define GMK_DK_NV_ONLY {nv_ if nv_ <= 10 or nv_ == 12 else 0}\n' + ORACLE_CPP, encoding='utf-8')
        rc, log, _ = build_cpp(src, exe, [d])
        if rc != 0: sys.exit(f'FAIL os-pick: Oracle build: {log[-400:]}')
        fl = []
        for i, x in enumerate(xs): fl += [os.path.join(d, f'x{i}'), os.path.join(d, f'y{i}')]; np.asarray(x, dtype=np.float64).tofile(fl[-2])
        if opt.get('estimate'): opt['estimate'](exe, d, time.time() - t0, t)
        r = _run_step([exe, repr(fs8), *fl], t, capture_output=True, text=True, encoding='utf-8', errors='replace')
        if not strict and (r.returncode or r.stdout.strip() != '0'): return None
        if r.returncode or r.stdout.strip() != '0':
            _lines = []; levels = levels or opt.get('levels')
            stuck = next((f'. Stuck part: {t_}' for ln in r.stderr.splitlines() if ln.startswith('stuck_at p=') for t_ in [_stuck_part(net, opt, fs8, ln)] if t_), ''); core = 'Stuck part: none' in stuck      # the C++ core lost it, the circuit is fine
            for ln in [l_ for l_ in r.stderr.strip().splitlines() if not l_.startswith('stuck_at')][:4]:
                m_si = re.match(r'^sig_idx=(\d+)\s+(.*)$', ln)
                if m_si and levels and int(m_si.group(1)) < len(levels):
                    _lines.append(f'sig_idx={m_si.group(1)} level={levels[int(m_si.group(1))]} {m_si.group(2)}')
                else:
                    _lines.append(ln)
            det = '; '.join(_lines)
            sys.exit(f'FAIL os-pick: the Oracle did not solve every sample at {fs8 / 1000:g} kHz (rc {r.returncode}, {r.stdout.strip() or "?"} failed{f"; {det}" if det else ""}): lower --levels{"" if core else " or fix the circuit model"}{stuck}')
        ys = [np.fromfile(p_) for p_ in fl[1::2]]
        cut = [i for i, (x, y) in enumerate(zip(xs, ys)) if len(y) != len(x) or not np.isfinite(y).all()]
        if cut and not strict: return None
        if cut: sys.exit(f'FAIL os-pick: the Oracle output of signal {cut[0]} is cut or holds NaN/inf ({len(ys[cut[0]])} of {len(xs[cut[0]])} samples)')
        return ys

def _estimate(speed, build, positions, cases, auto_cases, oss, parts):
    """-> (least, most) seconds of one os-pick run. speed: s of computer time per s of signal in the full circuit at 16x; build: s to emit and compile one circuit (little when it is in the cache; the test library of a product never is: 10 s at least); cases: signals x levels;
    parts: nonlinear parts the search for constant ones tries (0 = no search). Least: the first OS passes and every part is heard. Most: the last OS passes and no part is."""
    sig = 1.5 * speed; one = lambda n, osf: build + n * sig * osf / 16
    def search(osf, every): return (one(auto_cases, osf) * ((positions + parts * (positions if every else 1)) / 2 + (positions * (2 + math.log2(parts)) if every else 0))) if parts else 0.0      # 2 at a time
    product = lambda osf: positions * (build + max(build, 10.0) + cases * sig * osf / 16) + build      # bridge, the test library, the signals; then the CPU bench
    orc = positions * one(cases, 16); oss = sorted(oss)
    return orc + product(oss[0]) + search(oss[0], False), orc + sum(map(product, oss)) + search(oss[-1], True) + (product(oss[-1]) if parts else 0.0)

def _say_estimate(amp_top, **work):
    """-> the hook that oracle_runs calls between its build and its run: 0.25 s of music through the full circuit at 16x, and from its time how long the rest takes (stderr: stdout is the evidence file)."""
    def hook(exe, d, build, timeout):
        x = os.path.join(d, 'est'); (amp_top * wave(MUSIC[3], 48000 * 16, 12000)).tofile(x); t = time.time()
        if _run_step([exe, repr(48000.0 * 16), x, x + '.y'], timeout, capture_output=True).returncode: return      # the run that follows says what is wrong
        lo, hi = (v / 60 for v in _estimate(speed=(time.time() - t) * 4, build=build, **work)); f = lambda v: f'{v:.0f}' if v >= 10 else f'{max(v, 0.1):.1f}'
        print(f'os-pick: about {f(lo)}' + (f' to {f(hi)}' if f(hi) != f(lo) else '') + ' min on this computer (more if no OS passes)', file=sys.stderr, flush=True)
    return hook

def auto_linearize(gmk, net, opt, posn, osf, levels, vin, sigs, lim, input_gain_db=0.0):
    """0.16.27 -> (parts, text lines). The parts (transistor, diode, tube, op-amp) whose curve nobody hears at any level the plugin can receive: they become constants and
    leave the solver. Judged against the full circuit at the same oversampling (so its error cannot hide behind alias that is already there), on the same signals as the OS, at
    --levels AND at +6 dBFS, every knob position: a combination stays only if every case is under the masking limit. Clipping is kept: it is one of the cases."""
    import numpy as np
    from concurrent.futures import ThreadPoolExecutor
    from scipy.signal import resample_poly
    from gmk.dk import dk_setup
    fs = 48000; n = int(fs * 1.5); w = slice(n - fs - 2400, n - 2400); amp = lambda lev: np.sqrt(2.0) * 0.7745966692414834 * 10.0 ** (lev / 20.0)
    hot = 20 * np.log10(2 * vin * 10.0 ** (input_gain_db / 20.0) / amp(0.0)); lv = sorted({round(float(x), 2) for x in (*levels, max(float(hot), max(levels)))}); cases = [(sn, l) for l in reversed(lv) for sn in sigs]
    refs_ = []
    for d_ in dk_setup(net, {**opt, '--set': posn[0], '--linearize': ''})['devs']:
        if d_['kind'] != 'CORE' and d_['ref'] not in refs_: refs_.append(d_['ref'])
    def render(ps, lin, k, cs, strict=True):
        ys = oracle_runs(gmk, net, {**opt, '--set': ps, '--linearize': lin, 'levels': [f'{l:g} dBu' for _, l in cs]}, float(fs * k), [amp(l) * wave(sn, fs * k, n) for sn, l in cs], strict)
        return None if ys is None else [resample_poly(y, 1, k)[w] for y in ys]
    with ThreadPoolExecutor(2) as ex:
        own = dict(zip(posn, ex.map(lambda ps: render(ps, '', osf, cases), posn)))
        def over(parts):                                   # dB above what is allowed, worst case; <= 0 = nobody hears it
            o = -999.0
            for ps in posn:
                ys = render(ps, ','.join(parts), osf, cases, False)
                if ys is None or len(ys) != len(own[ps]): return 999.0
                for r, y in zip(own[ps], ys):
                    v = _music_nmr(r, y, fs)[0] - lim; o = max(o, v if math.isfinite(v) else 999.0)
                if o > 0: return o
            return o
        one = dict(zip(refs_, ex.map(lambda r: over([r]), refs_)))
        good = sorted((r for r in refs_ if one[r] <= 0), key=lambda r: one[r]); keep = []; lo, hi = 0, len(good)
        while lo < hi:                                      # longest prefix that still passes, then the rest one by one
            mid = (lo + hi + 1) // 2
            if over(good[:mid]) <= 0: lo = mid
            else: hi = mid - 1
        keep = good[:lo]
        for r in good[lo + 1:]:
            if over(keep + [r]) <= 0: keep.append(r)
    keep = [r for r in refs_ if r in keep]
    return keep, [f'auto-linearize at {osf}x, levels {lv} dBu (the last one = +6 dBFS or the top of --levels), {len(refs_)} nonlinear part(s):',
                  '  kept nonlinear (heard)    : ' + (', '.join(f'{r} {one[r]:+.1f} dB' if one[r] < 900 else f'{r} (unstable)' for r in refs_ if r not in keep) or '-'),
                  '  constant, nobody hears it : ' + (', '.join(keep) or '-')]

def _save_path(a):
    """--save, or evidence/os_pick_<netlist>[_<board>]_<in>_<out>[_<config names, else --set>]_<hash>.txt. The hash is over the circuit and its setting (netlist path, board, in, out, load, rs, close, every switch and pot;
    order and way of writing do not matter): a run that passes takes the place of the one that failed at that setting, and of no other."""
    val = lambda k: next((a[i + 1] if x == k else x.split('=', 1)[1] for i, x in enumerate(a) if x == k and i + 1 < len(a) or x.startswith(k + '=')), '').strip()
    if val('--save'): return val('--save')
    def num(v):
        try: return f'{float(v):g}'
        except ValueError: return v.strip()
    kv = lambda s: {k.strip(): num(v) for k, _, v in (x.partition('=') for x in s.split(',') if x.strip())}
    txt = lambda d: ','.join(f'{k}={v}' for k, v in sorted(d.items()))
    cfgs = {n.strip(): txt({**kv(val('--set')), **kv(st)}) for n, _, st in (c.partition('=') for c in val('--config').split(';') if c.strip())}
    if len(cfgs) < 2: cfgs = {'': next(iter(cfgs.values()), txt(kv(val('--set'))))}      # one --config is measured as a --set
    net = next((x for x in a if x.endswith('.net')), 'x'); safe = lambda s: re.sub(r'[^\w.-]+', '-', s.replace('+', 'p'))
    key = [rel_or_abs(net, '.').replace('\\', '/'), *map(val, ('--board', '--in', '--out', '--load', '--close')), num(val('--rs') or '0'), *([f'temp {val("--temp")}'] if val('--temp') not in (None, '', '27') else []), *(f'{n}={st}' for n, st in sorted(cfgs.items()))]
    tag = [safe(x) for x in (os.path.splitext(os.path.basename(net))[0], val('--board'), val('--in'), val('--out'), '-'.join(sorted(cfgs)) or cfgs.get('', ''))]
    return os.path.join('evidence', '_'.join(['os_pick', *(x for x in tag if x and len(x) <= 60), hashlib.sha256('\n'.join(key).encode()).hexdigest()[:8]]) + '.txt')

def cmd_os_pick(a):
    if '--cpu-only' in a: return _os_pick(a)      # writes evidence/cpu_product.txt only, never the os_pick file
    import io, contextlib
    save = _save_path(a); t0 = time.time()
    buf = io.StringIO(); code = 0
    class _Tee:
        def write(self, t): sys.__stdout__.write(t); buf.write(t)
        def flush(self): sys.__stdout__.flush()
    try:
        with contextlib.redirect_stdout(_Tee()): _os_pick(list(a))
    except SystemExit as e: code = e.code if isinstance(e.code, int) else (1 if e.code else 0); (print(e.code, file=sys.stderr), buf.write(e.code + '\n')) if isinstance(e.code, str) else None
    # no `finally`: a run that a crash or Ctrl-C ended half-way has measured nothing to the end, so no evidence file of it
    if buf.getvalue() and (code == 0 or re.search(r'^=> os-pick: |NOT SOLVED:|^FAIL os-pick: every curve', buf.getvalue(), re.M)):      # a product that was measured and is over must be seen by the gate as well
        buf.write(f'# took {time.time() - t0:.0f} s\n')
        os.makedirs(os.path.dirname(os.path.abspath(save)), exist_ok=True); pathlib.Path(save).write_text(buf.getvalue(), encoding='utf-8'); sys.__stdout__.write(f'(saved {save})\n')
    sys.exit(code)

def _knob_positions(sets, pots):
    """-> [sets, sets with every pot at 1]: os-pick measures both, the worst case decides (0.16.25). `pots` = every pot, named in --set or not: in the plugin all of them turn."""
    import fnmatch
    grp = lambda p_: p_[:-1] if p_[-1].isalpha() and len(p_) > 2 and p_[-2].isdigit() else p_      # a dual pot (P1A, P1B) is one knob: P1, as in dk emit
    pots = sorted({grp(p_) for p_ in pots})
    full = ','.join([kv for kv in sets.split(',') if kv and not any(fnmatch.fnmatchcase(p_, kv.split('=')[0]) or grp(kv.split('=')[0]) == p_ for p_ in pots)] + [f'{p_}=1' for p_ in pots])
    return [sets] + ([full] if pots and set(full.split(',')) != {kv for kv in sets.split(',') if kv} else [])

def _onset(net, opt, st, top=10.0):
    """One setting at 1 kHz -> (gain, V peak in where --out holds 1 % of H2..H7 or loses 1 dB, why the search ended); why '' = clean up to `top` V. None = the circuit does not build or has no gain.
    The curve is y(a) minus a x the small-signal run, so the settling of the coupling capacitors is not read as distortion."""
    import numpy as np
    from gmk.dk import dk_setup
    u = np.sin(2 * np.pi * np.arange(6 * 64) / 64)        # 6 periods from the operating point, the last 2 are read
    try: m = dk_setup(net, {**opt, '--set': st, '--linearize': '', '--f': '1000', '--ppc': '64'})['model']
    except (Exception, SystemExit): return None           # only advice: the Oracle that follows builds the same circuit and says what is wrong with it
    def out(a): bad = m.stats['fail']; y = m.run(a * u)[-128:]; return None if m.stats['fail'] > bad or not m.dc_ok or not np.isfinite(y).all() else y
    y0 = out(1e-5)
    if y0 is None or not (g := float(y0.max() - y0.min()) / 2e-5) > 0: return None
    lo, hi, a, why = 1e-5, None, min(1.0 / g, top), ''    # 10 dB steps from 1 V out, then halves down to 0.25 dB
    while hi is None and lo < top or hi and hi / lo > 10 ** 0.0125:
        y = out(a)
        if y is None: hi, why = a, 'the model is solved only up to'
        else:
            h = np.abs(np.fft.rfft(y - a / 1e-5 * y0)); f1 = np.abs(np.fft.rfft(y))[2]
            if float(np.sqrt((h[4:15:2] ** 2).sum())) > 0.01 * f1 or f1 < 10 ** -0.05 * a / 1e-5 * np.abs(np.fft.rfft(y0))[2]: hi, why = a, 'the output holds 1 % of distortion from'
            else: lo = a
        a = math.sqrt(lo * hi) if hi else min(lo * 10 ** 0.5, top)
    return g, lo, why

def _pair(g, a):                                          # --vfs-in/--vfs-out that put 0 dBFS at `a` V in and take the gain out again
    v = float(f'{g * a:.2g}'); return f'--vfs-in {v / g:.3g} --vfs-out {v:g}', v / g

def vfs_advice(net, opt, sets, argv, names=None):
    """No --vfs-in/--vfs-out/--dsp given and more than 20 dB of gain at 1 kHz in one of `sets`: print the pair to use; -> True if printed. `sets` holds one --set per switch position, or a list of them (its knob positions: the hottest counts).
    1 V = full scale drives such a circuit far into clipping. 0 dBFS in = where the MIDDLE setting (in order of gain, the upper one of two) starts to distort: taken from the hottest one, the others never reach their curve."""
    if any(x.split('=', 1)[0] in ('--vfs-in', '--vfs-out', '--dsp') for x in argv): return False
    hot = []
    for k, group in enumerate(sets):
        got = [(*r, st) for st in ([group] if isinstance(group, str) else group) for r in [_onset(net, opt, st)] if r]
        if not got: return False
        hot.append((*max(got, key=lambda r: r[0]), names[k] if names else ''))
    hot.sort(key=lambda r: r[0]); top = hot[-1]
    if not top[0] > 10.0: return False
    g, a, why, st, _ = hot[len(hot) // 2]; a = min(a, 1.0); pair, a = _pair(g, a); db = lambda x: 20 * math.log10(x)
    print(f'WARN os-pick: high-gain stage detected ({db(top[0]):+.1f} dB at 1 kHz' + (f', --set {top[3]}' if top[3] else '') + f'); without --vfs-in/--vfs-out 0 dBFS = 1 V in and 1 V out. Recommended: {pair}'
          + f' ({why or "no distortion up to"} {a:.3g} V peak in' + (f' at the middle setting, --set {st}' if len(hot) > 1 else '') + ': 0 dBFS in = that level, and the plugin has no gain of its own there). Give both flags to os-pick and to dk bridge.', file=sys.stderr, flush=True)
    for g_, a_, why_, _, nm in hot if len(hot) > 1 else ():
        print(f'  {nm}: gain {db(g_):+.1f} dB, ' + (f'1 % distortion at {db(a_) + DBU_PK:+.1f} dBu in = {db(a_ / a):+.1f} dBFS' if why_.startswith('the output') else f'{why_ or "clean up to"} {db(a_) + DBU_PK:+.1f} dBu in = {db(a_ / a):+.1f} dBFS')
              + f'; 0 dBFS in = {db(a * g_) + DBU_PK:+.1f} dBu out', file=sys.stderr, flush=True)
    for nm in [nm for _, a_, _, _, nm in hot if db(a_ / a) > 24.0]:                  # Rude Tube: overdrive 0.46 mV, clean path 113 mV: no pair serves both
        print(f'  WARN {nm}: at 0 dBFS this setting is far below its distortion, so the product may hold no curve of it at all. Check that against the level the gear works at in this setting; if it does reach its curve there, run os-pick for {nm} alone (--set) with the pair of that level', file=sys.stderr, flush=True)
    return True

def nothing_left(net, opt, sets, lin):
    """'' or a FAIL line: --linearize makes a constant of every curve of a circuit with a tube, transistor or powered op-amp, although it does distort at some level (10 V in at most). Such a product is an equaliser, no model of the amplifier."""
    from gmk.dk import dk_setup
    if not lin: return ''
    dv = [d_ for d_ in dk_setup(net, {**opt, '--set': sets[0], '--linearize': '', '--f': '1000', '--ppc': '64'})['devs'] if d_['kind'] != 'CORE']; const = {x.strip() for x in lin.split(',')}
    if {d_['ref'] for d_ in dv} - const or not any(d_['kind'] not in ('D', 'OPTO') for d_ in dv): return ''
    got = [(st, _onset(net, opt, st)) for st in sets]; lost = [st or 'default' for st, r in got if r is None]
    hot = max((r for _, r in got if r and r[2]), key=lambda r: r[0], default=None)
    if hot is None and not lost: return ''      # clean up to 10 V in every setting: no curve was lost
    if hot is None:
        return (f'FAIL os-pick: every curve became a constant ({lin}) in every setting: '
                f'its distortion could not be measured at {"; ".join(lost)} (the circuit does not solve there or has no gain), so nobody knows what was lost. '
                f'Check that setting with `dk op`, or keep every curve: --no-auto')
    pair, a = _pair(*hot[:2])
    return (f'FAIL os-pick: every curve became a constant ({lin}) in every setting: the product would hold no tube, transistor or op-amp curve at all. The levels are too low: {hot[2]} {20 * math.log10(a) + DBU_PK:+.1f} dBu in. '
            f'Run again with 0 dBFS at that level: {pair} (or raise --levels to there), and give the same pair to dk bridge')

def level_limits(tested, judge, runs=6, linear=lambda lev: True):
    """Every OS is over somewhere in `tested` = {os: {dBFS: passes}}: bisect on the level. judge(level, [os, ..]) -> {os: passes} is one more Oracle run (at most `runs`),
    shared by every OS still open at that level. An OS over at the lowest tested level goes down in steps of 12 dB until it passes or
    linear(level) says that the circuit has nothing left to distort there: over there as well = the level is not the cause.
    -> {os: (highest level that passes with everything tested below it, or None; lowest level that is over)}, 1 dB apart when the runs suffice."""
    lim = {}
    for v, t in tested.items():
        hi = min(l for l in t if not t[l]); lim[v] = (max((l for l in t if l < hi), default=None), hi)
    first = {v: lim[v][1] for v in lim}; cleared = lambda v: lim[v][0] is None and lim[v][1] < first[v] and linear(lim[v][1])
    width = lambda v: 0.0 if cleared(v) else 99.0 if lim[v][0] is None else lim[v][1] - lim[v][0]
    for _ in range(runs):
        v = max(lim, key=lambda k: (width(k), k))
        if width(v) <= 1.0: break
        lo, hi = lim[v]; lev = round(hi - 12.0, 1) if lo is None else round((lo + hi) / 2, 1)
        for k, ok in judge(lev, [k for k, (lo, hi) in lim.items() if lev < hi and (lo is None or lev > lo) and not cleared(k)]).items():
            lim[k] = (lev, lim[k][1]) if ok else (lim[k][0], lev)
    return lim

def _without(argv, *flags):
    """argv without `--flag value` / `--flag=value` of these flags."""
    out, skip = [], False
    for x in argv:
        if not skip and x.split('=', 1)[0] not in flags: out.append(x)
        skip = not skip and x in flags
    return out

def _ckpt_load(path, key):
    import json
    if not path or not os.path.isfile(path):
        return {}
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding='utf-8'))
        if isinstance(data, dict) and data.get('key') == key and isinstance(data.get('completed'), dict):
            whole = lambda c: isinstance(c, dict) and 'best' in c and (c['best'] is None or type(c['best']) is int) and isinstance(c.get('ok'), dict) and all(k.isdigit() and type(v) is bool for k, v in c['ok'].items())
            return {nm: c for nm, c in data['completed'].items() if whole(c)}      # bool('false') is True: a hand-edited or cut entry is measured again
    except (OSError, ValueError):
        pass
    return {}

def _ckpt_save(path, key, completed):
    import json
    if not path:
        return
    try:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        pathlib.Path(path).write_text(json.dumps({'key': key, 'completed': completed}, indent=2, sort_keys=True), encoding='utf-8')
    except OSError:
        pass

def _os_pick_configs(argv, opt, cfgs, auto):
    """os-pick --config: the product holds every switch position and has one OS and one list of constant parts, so both must hold in all of them.
    1. the lowest OS of each config; 2. the lowest OS that passes in every config; 3. at that OS the parts nobody hears in ANY config, measured again in every config."""
    rest = [*_without(argv, '--config', '--set', '--os-list', '--wav', '--save', '--checkpoint'), '--no-auto']; memo = {nm: {'ok': {}} for nm, _, _ in cfgs}; lin = opt['--linearize']; tag = max(len(nm) for nm in memo)
    ckpt_path = opt.get('--checkpoint') or ''
    _files = [f'{p_} {sha(p_, 16) if os.path.isfile(p_) else "-"}' for p_ in (str(opt.get('net') or ''), str(opt.get('--models') or ''), *str(opt.get('--map') or '').split(',')) if p_]
    ckpt_key = hashlib.sha256('\n'.join([
        VERSION, *_files, *_without(argv, '--checkpoint', '--save', '--step-timeout'),      # every flag that can change a verdict (--nmr-limit, --strict, --in, --rs ..), not a list of some
        *(f'{n}={st}' for n, _, st in cfgs)
    ]).encode('utf-8')).hexdigest()[:16]
    completed = _ckpt_load(ckpt_path, ckpt_key)
    def run(nm, os_list):
        return _os_pick([*rest, '--set', next(st for n_, _, st in cfgs if n_ == nm), '--os-list', os_list] + (['--wav', os.path.join(opt['--wav'], nm)] if opt['--wav'] else []), memo[nm])
    from gmk.audit import pots_not_set
    posn = {nm: _knob_positions(st, pots_not_set(opt['net'], opt['--board'], '')) for nm, _, st in cfgs}
    vfs_advice(opt['net'], opt, list(posn.values()), argv, list(posn))
    _print_cmd(argv, opt['net']); best = {}
    try:
        for nm, _, st in cfgs:
            if nm in completed and isinstance(completed[nm], dict) and 'best' in completed[nm]:
                print(f'--- config {nm}: --set {st or "-"} (from checkpoint)', flush=True)
                best[nm] = completed[nm]['best']
                memo[nm]['ok'].update({int(k): bool(v) for k, v in (completed[nm].get('ok') or {}).items()})
                continue
            print(f'--- config {nm}: --set {st or "-"}', flush=True)
            t_cfg = time.time(); best[nm] = run(nm, opt['--os-list'])
            completed[nm] = {'best': best[nm], 'ok': {str(k): bool(v) for k, v in memo[nm]['ok'].items()}}
            _ckpt_save(ckpt_path, ckpt_key, completed)
            left = [x for x, _, _ in cfgs[[x for x, _, _ in cfgs].index(nm) + 1:] if x not in completed]
            if left: print(f'os-pick: {len(cfgs) - len(left)} of {len(cfgs)} configs done, about {max(0.1, (time.time() - t_cfg) * len(left) / 60):.1f} min to go' + (', then the search for parts nobody hears' if auto and not lin else ''), file=sys.stderr, flush=True)
    except BaseException:
        if completed:
            _ckpt_save(ckpt_path, ckpt_key, completed)
        raise
    for nm, _, st in cfgs: print(f'config {nm:{tag}s} : ' + (f'--os {best[nm]}' if best[nm] else 'no tested OS reaches the limit'))
    over = [nm for nm in best if not best[nm]]
    if over: print(f'=> os-pick: no tested OS reaches the limit in config {", ".join(over)}; raise the OS, drop --linearize or fix the circuit model (do not ship above the limit)'); sys.exit(1)
    def holds(nm, osf):                                   # each config stopped at its own OS: the heavier one of the product is measured too
        if osf not in memo[nm]['ok']: memo[nm]['again'] = True; print(f'--- config {nm} at {osf}x'); run(nm, str(osf))
        return memo[nm]['ok'].get(osf)
    osf = next((v for v in sorted(int(v) for v in opt['--os-list'].split(',')) if v >= max(best.values()) and all(holds(nm, v) for nm in best)), None)
    if osf is None: print('=> os-pick: no tested OS reaches the limit in every config; raise the OS, drop --linearize or fix the circuit model (do not ship above the limit)'); sys.exit(1)
    if auto and not lin:
        keep = None
        for nm in best:
            if keep == []: break                           # nothing left that is constant in every config
            print(f'--- config {nm}'); parts, txt = memo[nm]['auto'](osf); print('\n'.join(txt), flush=True); keep = [x for x in parts if keep is None or x in keep]
        for nm in best if keep else ():
            memo[nm]['light'] = keep; print(f'--- config {nm}, constant in every config: {",".join(keep)}')
            if not run(nm, str(osf)): keep = []; break
        lin = ','.join(keep)
        if keep and min(best.values()) < osf:             # the OS of each config was found with the full circuit: ask again with the lighter one
            for nm in best:
                if best[nm] < osf and not run(nm, str(best[nm])): best[nm] = osf; print(f'config {nm:{tag}s} : --os {osf} (with the constant parts)')
    if (none := nothing_left(opt['net'], opt, [ps for p_ in posn.values() for ps in p_], lin)): print(none); sys.exit(1)
    if opt['--dsp']: _cpu_product(opt['--dsp'], decisions=opt.get('--decisions'), step_timeout=opt.get('--step-timeout'))
    print(f'product: --set {" ; ".join(f"{nm}={st}" for nm, _, st in cfgs)} | --linearize {lin or "-"} (Oracle: full circuit)')      # the gate reads the last `product:` line
    print(f'=> os-pick: use --os {osf}' + (f' --linearize {lin}' if lin else '') + f' in dk bridge (the heaviest of {len(cfgs)} configs: {", ".join(f"{nm} {v}x" for nm, v in best.items())}' + (', lone sines included' if '--strict' in argv else '; lone test sines not asked, see --strict') + ')')
    low = [f'{nm}={v}' for nm, v in best.items() if v < osf]
    if low: print(f'os-pick per config: --os {osf} --os-config {",".join(low)} in dk bridge: the same sound, the heavy oversampling only where it is heard')

def _parse_cpu_pct(cpu):
    try:
        v = float(cpu)
        return v if math.isfinite(v) else float('inf')
    except (TypeError, ValueError):
        return float('inf')

def pareto_front(candidates):
    """Non-dominated Pareto front minimizing (cpu_pct, nmr_db) across evaluated os-pick candidates."""
    items = [c for c in candidates if math.isfinite(float(c.get('nmr_db', float('inf'))))]      # a NaN is dominated by nothing
    if not items:
        return []
    front = []
    for i, a in enumerate(items):
        ca, na = _parse_cpu_pct(a.get('cpu')), float(a.get('nmr_db', float('inf')))
        dominated = False
        for j, b in enumerate(items):
            if i == j:
                continue
            cb, nb = _parse_cpu_pct(b.get('cpu')), float(b.get('nmr_db', float('inf')))
            if cb <= ca and nb <= na and (cb < ca or nb < na):
                dominated = True
                break
        if not dominated:
            front.append(a)
    front.sort(key=lambda c: (_parse_cpu_pct(c.get('cpu')), float(c.get('nmr_db', 0.0)), int(c.get('osf', 0))))
    return front

def _format_pareto(candidates):
    front = pareto_front(candidates)
    if not front:
        return ''
    parts = []
    for c in front:
        tag = f"{c['osf']}x" + (f"({c['lin']})" if c.get('lin') else '')
        cpu_s = c['cpu'] if isinstance(c.get('cpu'), str) else f"{c['cpu']:.2f}"
        parts.append(f"{tag} nmr={c['nmr_db']:.1f}dB cpu={cpu_s}% {'PASS' if c.get('ok') else 'over'}")
    return '# pareto: ' + ' | '.join(parts)

def _print_cmd(argv, net):
    print('# cmd: python3 -I ' + ' '.join(shlex.quote(x_) for x_ in [os.path.relpath(GMK).replace('\\', '/'), 'os-pick', *argv]))      # 0.16.24: `freeze` re-runs it
    print(f'# gmk {VERSION} os-pick | netlist {net} sha256 {sha(net, 8)}')      # the release gate ties this result to the locked netlist

def _os_pick(a, memo=None):
    """gmk.py os-pick <net> --models lib --map m --in A[,B] --out C[,D] [--set S] [--config "A=SET;B=SET"] [--gnd 0V,GND] [--board B] [--load L] [--rs R] [--temp C] [--dbfs -18,0 | --levels dBu,..] [--input-gain 0] [--params JSON] [--linearize REF,..] [--os-list 2,4,8] [--inner-steps 0..8] [--nmr-limit 0] [--step-timeout SEC] [--checkpoint FILE] [--strict] [--no-auto] [--wav DIR] [--save FILE] [--vfs-in 1 --vfs-out 1] [--dsp dsp]
    gmk.py os-pick --cpu-only --dsp dsp      only the CPU of the product (20 s)
    For each OS, lowest first: dk bridge into a copy of VDL_COMP_DSP_Base, render 6 signals (3 tones 1245/2637/6007 Hz, sawtooth lead, cymbal noise, full mix, solo high note) per level
    through the product Engine, compare with the 16x Oracle, report NMR (dB, <= limit = pass) and CPU (% of one core, stereo 48 kHz). Stops at the first OS that passes: the lightest one.
    --os-list 4,6,8: also tries 6x (a 3x step after the runtime's 2x: a quarter fewer solves than 8x, same latency). Worth it when 4x fails by a few dB and 8x passes with room.
    --levels: give the level the gear works at AND the hottest level a user will push it to; the pick is only valid up to there.
    --strict: also one lone sine (5 kHz, 9+11 kHz) at the same levels. Nothing masks the alias of a lone sine, so this asks more OS than music needs: for test-tone or mastering gear.
    Then (0.16.27) it finds by itself which transistors/diodes/tubes nobody hears as nonlinear, up to +6 dBFS into the plugin, and prints them as --linearize: pass that to
    `dk bridge` (7-transistor preamp: 98 -> 20 % CPU, clipping kept). --no-auto skips this. The gate refuses a product heavier than what is printed here.
    --table K,R,N|auto: the product reads a low-rank port table (dk emit --table, gate inside) instead of Newton; then no auto-linearize.
    --config "A=SET;B=SET" (the same text as in `dk bridge`; --set gives the defaults): every config is measured, one verdict each; the last line is the OS and
    the --linearize that hold in all of them, for the one product that has them all.
    --step-timeout SEC: per-step subprocess timeout in seconds (default GMK_OSPICK_TIMEOUT or 300).
    --checkpoint FILE: optional per-config JSON checkpoint path for multi-config resume on timeout.
    --linearize REF,..: your own choice instead of the search, the same parts as in your `dk bridge`; the product is linearised, the Oracle is not.
    Every POT is also measured at 1, at the lowest of --levels (--linearize: at all of them); the worst case decides.
    --dsp dsp: also measures the CPU of that product as it ships (stereo, 48/96/192 kHz) into evidence/cpu_product.txt with the dsp stamp the gate reads.
    The report is also written to --save FILE (default evidence/os_pick_<netlist>[_<board>]_<in>_<out>[_<config names or --set>]_<hash of all that>.txt in the current folder), also when no OS
    passes: the gate then says so, until a run of the same netlist and setting passes.
    --wav DIR: also writes, per OS, the product and the Oracle of that OS's worst signal (float32 wav, 48 kHz), to listen to."""
    import numpy as np, importlib.util, json
    from scipy.signal import resample_poly
    from gmk.audit import bridge_vfs, params_json, pots_not_set
    ORACLE_OS = 16                          # 0.16.25: an 8x reference has the alias of an 8x product, so 8x could never fail
    opt = {'--board': None, '--set': '', '--close': '', '--gnd': 'GND,0V', '--map': '', '--models': None, '--load': '', '--in': None, '--out': None, '--levels': None, '--dbfs': None, '--input-gain': '0',
           '--rs': '0', '--temp': '27', '--core': 'on', '--fit': '', '--linearize': '', '--ppc': 'auto', '--table': '', '--inner-steps': '0', '--params': '{}', '--os-list': '2,4,8', '--nmr-limit': '0', '--base': None, '--f': '1000', '--wav': None, '--save': None, '--vfs-in': '1', '--vfs-out': '1', '--dsp': None, '--config': None, '--decisions': None, '--step-timeout': None, '--checkpoint': None}      # memo: the Oracle, verdicts and part search of one config of --config, kept between its runs
    argv0 = list(a)
    for k in opt:
        eq = [idx for idx, tok in enumerate(a) if tok.startswith(k + '=')]
        if eq: i = eq[0]; opt[k] = a[i].split('=', 1)[1]; del a[i]
        elif k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    step_timeout = _resolve_step_timeout(opt.get('--step-timeout'))
    opt['--step-timeout'] = str(step_timeout)
    if opt['--levels'] is not None and opt['--dbfs'] is not None:
        sys.exit('FAIL os-pick: pass --dbfs or --levels, not both')
    try:
        _in_steps = int(opt['--inner-steps'] or 0)
    except ValueError:
        sys.exit(f'FAIL os-pick --inner-steps must be an integer 0..8, got {opt["--inner-steps"]!r}')
    if not (0 <= _in_steps <= 8):
        sys.exit(f'FAIL os-pick --inner-steps must be 0..8, got {_in_steps}')
    if _in_steps > 0 and opt['--table']:
        sys.exit('FAIL os-pick: --inner-steps cannot be combined with --table')
    cpu_only = '--cpu-only' in argv0 and bool(opt['--dsp'])
    strict = '--strict' in a; auto = '--no-auto' not in a; a = [x for x in a if x not in ('--cpu-only', '--strict', '--no-auto')]
    if not cpu_only and (len(a) != 1 or not opt['--in'] or not opt['--out']): usage_exit(_os_pick.__doc__)
    if cpu_only: return _cpu_product(opt['--dsp'], decisions=opt['--decisions'], step_timeout=step_timeout)
    if opt['--config'] is not None and not opt['--config'].strip(' ;'): fail('--config is empty; example: --config "LOW=SW1=LO;HIGH=SW1=HI,P1=0.5" (or leave it out: --set is then the one position measured)')
    net = a[0]; fs = 48000; sec = 1.5; lim = _nums(opt['--nmr-limit'], '--nmr-limit', False); params = json.loads(params_json(opt['--params']))
    if opt['--config']:
        from gmk.spice import _ac_configs
        cfgs = _ac_configs(opt)
        if len(cfgs) > 1: return _os_pick_configs(argv0, {**opt, 'net': net}, cfgs, auto and not opt['--table'])
        opt['--set'] = cfgs[0][2]
    here = os.path.dirname(os.path.abspath(__file__)); kit = os.path.dirname(os.path.dirname(here))
    base = opt['--base'] or resolve_vdl_base(os.path.dirname(kit))
    if not os.path.isdir(base): sys.exit(f'FAIL os-pick: base {base} not found (--base)')
    gmk = os.path.join(os.path.dirname(here), 'gmk.py'); n = int(fs * sec)
    sigs = (*MUSIC, *(SINES if strict else ()))
    amp = lambda lev: np.sqrt(2.0) * 0.7745966692414834 * 10.0 ** (lev / 20.0)
    nl = [net, '--models', opt['--models'], '--in', opt['--in'], '--out', opt['--out'], '--gnd', opt['--gnd']]
    if opt['--dsp']: opt['--vfs-in'], opt['--vfs-out'] = map(repr, bridge_vfs(opt['--dsp']))
    vin, vout = (num(opt[k_], k_, '1', positive=True) for k_ in ('--vfs-in', '--vfs-out')); nl += ['--vfs-in', opt['--vfs-in'], '--vfs-out', opt['--vfs-out']]
    input_gain_db = _nums(opt['--input-gain'], '--input-gain', False)
    dbfs_mode = opt['--levels'] is None
    if dbfs_mode:
        dbfs_levels = _nums(opt['--dbfs'] or '-18,0', '--dbfs')
        levels = dbfs_to_dbu(dbfs_levels, vin, input_gain_db)
    else:
        levels = _nums(opt['--levels'], '--levels')
        dbu0 = 20.0 * math.log10(max(vin, 1e-12) / (math.sqrt(2.0) * 0.7745966692414834))
        dbfs_levels = [round(l - dbu0 - input_gain_db, 1) for l in levels]
    lin = opt['--linearize']; opt['--linearize'] = ''      # 0.16.24: --linearize simplifies the PRODUCT; the Oracle stays the full circuit (before: the reverse, so the simplification was never measured)
    pots = pots_not_set(net, opt['--board'], '')
    posn = _knob_positions(opt['--set'], pots)
    hot = memo is not None or vfs_advice(net, opt, [posn], argv0)
    for k in ('--map', '--load', '--board', '--rs', '--close', '--temp'):
        if opt[k] and opt[k] != ('27' if k == '--temp' else '0'): nl += [k, opt[k]]
    refs = {} if memo is None else memo.setdefault('refs', {}); fresh = not refs
    if fresh:
        from gmk.dk import dk_setup
        try: n_parts = len({d_['ref'] for d_ in dk_setup(net, {**opt, '--set': posn[0]})['devs'] if d_['kind'] != 'CORE'}) if auto and not lin and not opt['--table'] else 0
        except (Exception, SystemExit): n_parts = 0
        opt['estimate'] = _say_estimate(amp(max(levels)), positions=len(posn), cases=len(sigs) * len(levels), auto_cases=len(sigs) * (len(set(levels)) + 1), oss=[int(v) for v in opt['--os-list'].split(',')], parts=n_parts)
    if fresh: print(f'os-pick: Oracle (full circuit, {ORACLE_OS}x oversampled) over {len(sigs)} signals x {len(posn)} knob position(s): the slow first step, nothing prints until it ends', file=sys.stderr, flush=True)   # F1c: stderr, stdout is the evidence file
    for ps in posn if fresh else ():                                                # full circuit, no plugin around it
        _pairs = [(sn, lev) for sn in sigs for lev in levels]
        ys = oracle_runs(gmk, net, {**opt, '--set': ps}, float(fs) * ORACLE_OS, [amp(lev) * wave(sn, fs * ORACLE_OS, n) for sn, lev in _pairs], levels=[f'{lev:g} dBu' for _, lev in _pairs]); opt.pop('estimate', None)
        for (sn, lev), y8 in zip(_pairs, ys): refs[(ps, sn, lev)] = (amp(lev) * wave(sn, fs, n), resample_poly(y8, 1, ORACLE_OS))
    _gains_db = [20.0 * math.log10(max(float(np.abs(yr).max()), 1e-12) / max(float(np.abs(xr).max()), 1e-12)) for xr, yr in refs.values()]
    if not hot and _gains_db and max(_gains_db) > 20.0:
        print(f'WARN os-pick: high-gain stage detected (peak gain {max(_gains_db):+.1f} dB > +20 dB with --vfs-in {vin:g}); verify preamp input calibration (--vfs-in / --levels).', file=sys.stderr, flush=True)
    if lin: nl += ['--linearize', lin]
    if opt['--table']: nl += ['--table', opt['--table']]; auto = False      # 0.16.28: the product reads a port table (full circuit): nothing to linearise
    if _in_steps > 0: nl += ['--inner-steps', str(_in_steps)]
    if memo is None: _print_cmd(argv0, net)
    else: memo['auto'] = lambda osf_: auto_linearize(gmk, net, opt, posn, osf_, levels, vin, sigs, lim, input_gain_db=input_gain_db)
    if fresh: print(f'os-pick {net}: NMR limit {lim:g} dB, host {fs} Hz, V/FS {vin:g}/{vout:g}, levels {dbfs_levels} dBFS ({levels} dBu' + (f', +{input_gain_db:g} dB input gain' if input_gain_db else '') + f'), signal = 85 dB SPL (assumption), error = product - {ORACLE_OS}x Oracle')
    if fresh: print(f'product: --set {" ; ".join(x_ or "-" for x_ in posn)} | --linearize {lin or "-"} (Oracle: full circuit)')
    best = None; results = []; pareto = []; warned = []; cpu_src = r'''#include "DspCore.h"
#include <chrono>
#include <cmath>
#include <cstdio>
int main(){ vdl_comp::Engine e; e.prepare(48000); float l[64],r[64]; float* ch[]{l,r}; float p[vdl_comp::kParamCount];
 for(int k=0;k<vdl_comp::kParamCount;++k)p[k]=vdl_comp::kDefault[k];
 double best=1e9;for(int q=0;q<10;++q){double ph=0; auto t0=std::chrono::steady_clock::now(); int N=48000/2/64;
 for(int j=0;j<N;++j){for(int i=0;i<64;++i){l[i]=r[i]=0.5f*std::sin(ph);ph+=6.283185307179586*1000/48000;} e.process(ch,2,64,p,false);}
 best=std::min(best,std::chrono::duration<double>(std::chrono::steady_clock::now()-t0).count()/(N*64/48000.)*100);}
 std::printf("%.2f\n",best);}'''
    queue = [(v, []) for v in sorted(int(v) for v in opt['--os-list'].split(','))]; nl0 = list(nl); lin0 = lin
    kept = {}                                             # the products that are over, with their verdict per level: level_limits asks them again
    win = slice(n - fs - 2400, n - 2400)                  # 1 s, ends 50 ms before the array end (resampler tail)
    def render(pr, x):                                    # through the product Engine, latency removed, V
        h = pr.create(float(fs)); L = pr.lib.probeLatency(h)
        y = pr.process(h, (np.concatenate([x, np.zeros(L)]) / vin).astype(np.float32)[:, None])[L:L + n, 0].astype(float) * vout; pr.free(h); return y
    lin_at = {}; quiet = [min(levels), {(ps_, sn): y[win] for (ps_, sn, lev), (_, y) in refs.items() if lev == min(levels)}]      # lowest level measured so far (dBu) and what the full circuit gave there
    def judge(dbfs, oss):                                 # one more input level, for the products `oss`: the knob positions and signals of the first run
        lev = dbfs_to_dbu([dbfs], vin, input_gain_db)[0]; res = dict.fromkeys(oss, True); here = {}
        for ps in posn:
            ys = oracle_runs(gmk, net, {**opt, '--set': ps}, float(fs) * ORACLE_OS, [amp(lev) * wave(sn, fs * ORACLE_OS, n) for sn in sigs], levels=[f'{lev:g} dBu'] * len(sigs))
            for sn, y8 in zip(sigs, ys):
                yref = here[ps, sn] = resample_poly(y8, 1, ORACLE_OS)[win]; x = amp(lev) * wave(sn, fs, n)
                for v in oss:
                    if res[v]: res[v] = _music_nmr(yref, render(kept[v][0][ps], x)[win], fs)[0] <= lim
        if lev < quiet[0]:                                # linear = the output of the next level up is this one, scaled, to the ear: going lower changes nothing any more
            up = amp(quiet[0]) / amp(lev); lin_at[dbfs] = all(_music_nmr(up * y, quiet[1][k_], fs)[0] <= lim for k_, y in here.items()); quiet[:] = lev, here
        return res
    if memo and memo.get('light'): queue = [(queue[0][0], memo['light'])]
    while queue:
        osf, parts = queue.pop(0); nl = nl0 + (['--linearize', ','.join(parts)] if parts else [])
        print(f'os-pick: building and measuring the product at {osf}x' + (f' with the lighter circuit ({",".join(parts)})' if parts else '') + f' (needs ~{len(posn)} bridge build(s) + C++ compile, up to a few min)', file=sys.stderr, flush=True)
        d = tempfile.mkdtemp(prefix='gmk_ospick_'); dsp = os.path.join(d, 'dsp'); worst = (-999.0, 0.0, ''); wv = None; failed = ''; prs, by_lev = {}, {}
        for pi, ps in reversed(list(enumerate(posn))):           # the --set position last: its build is the one the CPU line below measures
            shutil.rmtree(dsp, ignore_errors=True); shutil.copytree(base, dsp)
            rb = _run_step([sys.executable, gmk, 'dk', 'bridge', *nl, *(['--set', ps] if ps else []), '--outdir', dsp, '--name', 'osp', '--os', str(osf), '--knob-report', 'off'], step_timeout, capture_output=True, text=True, encoding='utf-8', errors='replace')
            if rb.returncode: failed = rb.stderr[-300:]; break
            for w_ in [l_ for l_ in rb.stdout.splitlines() if 'VBBE' in l_ and l_ not in warned]: warned.append(w_); print(w_)      # the hottest input of the plugin breaks down a B-E junction the card does not model
            spec = importlib.util.spec_from_file_location('vdl_diag', os.path.join(dsp, 'tools', 'diagnostics.py')); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            pr = mod.Probe(dsp, params if pi == 0 else {k_: v_ for k_, v_ in params.items() if not k_.startswith('pot_')})
            prs[ps] = pr
            try:
                for (ps_, sn, lev), (x, yref) in refs.items():
                    if ps_ != ps: continue
                    y = render(pr, x)
                    if len(y) != n or not np.isfinite(y).all(): failed = f'the product output is cut or holds NaN/inf ({sn} @ {lev:g} dBu, {ps or "-"})'; break
                    v, fc = _music_nmr(yref[win], y[win], fs)
                    by_lev[lev] = max(v, by_lev.get(lev, v))
                    if v > worst[0]: worst = (v, fc, f'{sn} @ {lev:g} dBu' + (f', {ps}' if pi else '')); wv = (sn, lev, y[win].copy(), yref[win].copy())
                # 0.e (4): verify product stability (finite output) at +6 dBFS peak on every knob position (3-tone + 30 Hz bass)
                hot_pk = 2.0 * (10.0 ** (input_gain_db / 20.0))
                n_st = fs // 10
                st_sigs = (wave(MUSIC[0], fs, n_st, fs), np.sin(2.0 * np.pi * 30.0 * np.arange(n_st) / fs))
                for st_x in st_sigs if not failed else ():
                    h_st = pr.create(float(fs))
                    try:
                        if not np.isfinite(pr.process(h_st, (hot_pk * st_x).astype(np.float32)[:, None])).all(): raise ValueError('NaN/inf in the output')
                    except Exception as ex_st:
                        failed = f'unstable at +6 dBFS ({ps or "-"}): {ex_st}'
                    finally:
                        pr.free(h_st)
                    if failed: break
            except BaseException: pr.close(); raise
            if failed: break
        if failed or parts or worst[0] <= lim:
            for pr in prs.values(): pr.close()
        else: kept[osf] = (prs, by_lev)
        if failed: print(f'  {osf}x: bridge FAIL {failed}'); best = osf if parts and memo is None else best; shutil.rmtree(d, ignore_errors=True); continue
        if opt['--wav'] and wv:
            from scipy.io import wavfile
            os.makedirs(opt['--wav'], exist_ok=True); tag = f"{os.path.splitext(os.path.basename(net))[0]}_{wv[0].split()[0]}_{wv[1]:g}dBu".replace(' ', '').replace('+', '')
            wavfile.write(os.path.join(opt['--wav'], f'{tag}_oracle_for_{osf}x.wav'), fs, (wv[3] / max(1.0, np.abs(wv[3]).max() * 1.05)).astype(np.float32))
            wavfile.write(os.path.join(opt['--wav'], f'{tag}_product_{osf}x.wav'), fs, (wv[2] / max(1.0, np.abs(wv[3]).max() * 1.05)).astype(np.float32))
        pathlib.Path(d, 'cpu.cpp').write_text(cpu_src, encoding='utf-8')
        cpu = '-'
        exe = os.path.join(d, 'cpu' + ('.exe' if os.name == 'nt' else ''))
        if build_cpp(os.path.join(d, 'cpu.cpp'), exe, [os.path.join(dsp, 'source')], opt='-O2')[0] == 0:
            rc_ = _run_step([exe], step_timeout, capture_output=True, text=True, encoding='utf-8', errors='replace')
            cpu = rc_.stdout.strip() if rc_.returncode == 0 else f'NOT MEASURED (bench rc={rc_.returncode})'
        ok = worst[0] <= lim
        diag = ''
        if wv is not None:
            la = linear_and_alias(wv[3], wv[2] - wv[3], fs)
            if not ok or abs(la['lin_db']) >= LIN_DB or abs(la['lin_deg']) >= LIN_DEG:
                diag = f" | lin {la['lin_db']:+.2f} dB/{la['lin_deg']:+.1f} deg, alias {la['alias_nmr']:+.1f} dB"
        row = f'  {osf}x{" lighter" if parts else ""}: worst NMR {worst[0]:7.1f} dB @ {worst[1]:6.0f} Hz ({worst[2]}){diag} | +6 dBFS stable | CPU {cpu} % | '
        found = None
        if ok and not parts and auto and not lin0:            # G4: this search solves the full circuit at the product's own rate up to +6 dBFS: no PASS line before it is known to solve
            try: found = auto_linearize(gmk, net, opt, posn, osf, levels, vin, sigs, lim, input_gain_db=input_gain_db)
            except SystemExit: print(row + f'NOT SOLVED: the full circuit at {osf}x, up to +6 dBFS (reason below)', flush=True); raise
        print(row + ('PASS' if ok else 'over'), flush=True)
        results.append((worst[0], osf))
        pareto.append({'osf': osf, 'lin': ','.join(parts) if parts else lin0, 'nmr_db': float(worst[0]), 'cpu': cpu, 'ok': ok})
        if memo is not None and not parts: memo['ok'][osf] = ok
        shutil.rmtree(d, ignore_errors=True)
        if not ok and not parts: continue
        if parts:
            if ok: lin = ','.join(parts); best = osf
            else: print('   the lighter circuit is heard inside the plugin: not used')
            break
        best = osf; queue = []                                                    # ascending list: the first pass is the lightest
        if found:
            parts, txt = found; print('\n'.join(txt), flush=True)
            if parts: queue = [(osf, parts)]
    if best is None and kept and not (memo or {}).get('again'):
        fs_of = dict(zip(levels, dbfs_levels))
        print('os-pick: every OS is over: looking for the highest input level each one still passes (up to 6 more Oracle runs)', file=sys.stderr, flush=True)
        lim_ = level_limits({v: {fs_of[l]: x <= lim for l, x in by.items()} for v, (_, by) in kept.items()}, judge, linear=lambda l_: lin_at.get(l_, False))
        print('highest input level that still passes, per OS (bisection; the levels tested below it pass too):')
        for v, (lo, hi) in sorted(lim_.items()):
            print(f'  {v}x: ' + (f'up to {lo:g} dBFS ({dbfs_to_dbu([lo], vin, input_gain_db)[0]:g} dBu), over at {hi:g} dBFS' if lo is not None else f'over at every level down to {hi:g} dBFS: ' + ('the level is not the cause (the circuit is linear there)' if lin_at.get(hi)
                  else 'the circuit still distorts there, a lower level was not measured (give one in --dbfs/--levels)')))
        print('  to ship with such a limit: give that level as the top of --dbfs/--levels, build with the --os it then prints, and write the limit in the Gap list of DECISIONS.md')
    for prs, _ in kept.values():
        for pr in prs.values(): pr.close()
    if memo is not None: return best
    p_line = _format_pareto(pareto)
    if p_line: print(p_line)
    if best is None:
        near = min(results) if results else None
        if lin: print(f'   --linearize {lin} is measured here against the full circuit: run again without it; if that passes, the linearised part is what is heard (do not ship it)')
        print('=> os-pick: no tested OS reaches the limit' + (f' (closest: --os {near[1]}, {near[0]:+.1f} dB)' if near else '') + '; raise the OS, drop --linearize or fix the circuit model (do not ship above the limit)')
        sys.exit(1)
    if (none := nothing_left(net, opt, posn, lin)): print(none); sys.exit(1)
    if opt['--dsp']: _cpu_product(opt['--dsp'], decisions=opt['--decisions'], step_timeout=step_timeout)
    if lin != lin0: print(f'product: --set {" ; ".join(x_ or "-" for x_ in posn)} | --linearize {lin} (Oracle: full circuit)')      # the gate reads the last `product:` line
    print(f'=> os-pick: use --os {best}' + (f' --linearize {lin}' if lin else '') + ' in dk bridge (lowest OS under the masking threshold on these signals' + (', lone sines included' if strict else '; lone test sines not asked, see --strict') + ')')

CPU_PRODUCT = r'''#include "DspCore.h"
#include <chrono>
#include <ctime>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
// CPU time of this process, not wall time: other programs on the computer must not count (Windows has no such std clock: wall time there)
#ifdef _WIN32
static double now(){ return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
#else
static double now(){ return double(std::clock())/CLOCKS_PER_SEC; }
#endif
// rounds outside, settings inside: a slow second of the computer then hits one round of every setting, not all rounds of one
// argument: number and name of the switch position to measure (none: the default one)
int main(int na, char** av){ const double F[]={48000.,96000.,192000.}; const std::string at = na>2 ? std::string("config ")+av[2]+", " : std::string();
 struct Case { double fhz; float amp; const char* tag; };
 const Case C[]={{1000.,0.05f,"1 kHz at 0.05 FS"},{1000.,0.50f,"1 kHz at 0.50 FS"},{1000.,2.00f,"1 kHz at 2.00 FS (clip)"},{15000.,0.50f,"15 kHz at 0.50 FS"}};
 double best[12]; for(double& b:best)b=1e9;
 for(int q=0;q<12;++q) for(int s=0;s<12;++s){ const double fs=F[s/4]; const Case& c=C[s%4]; static vdl_comp::Engine e; e.prepare(fs); float l[64],r[64]; float* ch[]{l,r}; float p[vdl_comp::kParamCount];
 for(int k=0;k<vdl_comp::kParamCount;++k){ p[k]=vdl_comp::kDefault[k]; if(na>2 && !std::strcmp(vdl_comp::kId[k],"config")) p[k]=float(std::atoi(av[1])); }
 double ph=0; const double t0=now(); int N=int(fs*.2/64);
 for(int j=0;j<N;++j){for(int i=0;i<64;++i){l[i]=r[i]=c.amp*float(std::sin(ph));ph+=6.283185307179586*c.fhz/fs;} e.process(ch,2,64,p,false);}
 best[s]=std::min(best[s],(now()-t0)/(N*64/fs)*100);}
 for(int s=0;s<12;++s) std::printf("stereo product, %s%s: %.2f%% @ %gk\n",at.c_str(),C[s%4].tag,best[s],F[s/4]/1000); }'''

def _cpu_product(dsp, decisions=None, step_timeout=None):
    """CPU of the shipped product Engine, stereo, default knobs, best of 12 runs -> evidence/cpu_product.txt (no C++ to write by hand)."""
    from gmk.core import dsp_stamp_line
    t = _resolve_step_timeout(step_timeout)
    cm = os.path.join(dsp, 'source', 'CompModel.h')
    if not os.path.isfile(cm) or 'GMK_DK_BRIDGE' not in read_text(cm)[:400]:      # 0.16.25: a failed bridge left the demo: "0.5 % CPU"
        sys.exit(f'FAIL os-pick: {cm} is not a `dk bridge` product (the compressor base still holds its demo circuit): run dk bridge first')
    with tempfile.TemporaryDirectory(prefix='gmk_cpu_') as d:
        src, exe = os.path.join(d, 'cpu.cpp'), os.path.join(d, 'cpu' + ('.exe' if os.name == 'nt' else '')); pathlib.Path(src).write_text(CPU_PRODUCT, encoding='utf-8')
        rc, log, label = build_cpp(src, exe, [os.path.join(os.path.abspath(dsp), 'source')])
        if rc != 0:
            print(f'FAIL os-pick: CPU build of {dsp} failed ({log.strip()[-200:]})', file=sys.stderr)
            raise SystemExit(2)
        m_ = re.search(r'kOsCfg\{\{([0-9, ]+)\}\};(?:[ \t]*// (.+))?', read_text(cm)); at = [()]
        if m_:                                             # --os-config: the default position may be a light one, the heaviest is measured as well
            v_ = list(map(int, m_.group(1).split(','))); k_ = v_.index(max(v_)); nm_ = (m_.group(2) or '').split(','); at += [(str(k_), nm_[k_].strip() if len(nm_) == len(v_) else str(k_))] if k_ else []
        def bench(): return ''.join(map(bench_at, at))
        def bench_at(a_):
            r_ = _run_step([exe, *a_], t, capture_output=True, text=True, encoding='utf-8', errors='replace')
            if r_.returncode != 0: sys.exit(f'FAIL os-pick: the CPU bench of {dsp} ended with rc={r_.returncode}: {(r_.stderr or r_.stdout).strip()[-200:]} (no evidence written)')
            return r_.stdout
        out = bench(); runs = 1
        pct = re.compile(r'([0-9.]+)% @')
        while runs < 5 and any(float(x_) > 25.0 for x_ in pct.findall(out)):      # 0.16.24: a busy/throttled computer only adds time, so the minimum is the estimate:
            new = bench()       # repeat only when over the ceiling (same plugin: 23 % or 29 % on a shared cloud CPU)
            out = '\n'.join(min(p_, key=lambda l_: float((pct.findall(l_) or ['1e9'])[0])) for p_ in zip(out.splitlines(), new.splitlines())) + '\n'; runs += 1
    os.makedirs('evidence', exist_ok=True)
    rel_gmk = os.path.relpath(GMK, os.getcwd()).replace('\\', '/')
    dsp_rel = os.path.relpath(os.path.abspath(dsp), os.getcwd()).replace('\\', '/')
    pathlib.Path('evidence', 'cpu_product.txt').write_text(seal(f'# cmd: python3 -I {rel_gmk} os-pick --cpu-only --dsp {dsp_rel}\n{dsp_stamp_line(".", decisions)}\n# gmk {VERSION} os-pick --dsp {dsp} | {label} | stereo, CPU time, best of {12 * runs} x 0.2 s (1 kHz + clip + 15 kHz), default knobs\n{out}'), encoding='utf-8')
    print('\n'.join('  ' + l for l in out.splitlines()) + '\n  (saved evidence/cpu_product.txt)')
