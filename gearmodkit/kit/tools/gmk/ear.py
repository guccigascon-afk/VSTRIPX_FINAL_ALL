"""gmk.ear — ear, so FR/THD/WAV theo ngưỡng tai. Tách từ gmk.py (0.13.8, Bước 2 / 1B); logic giữ nguyên."""
import math, os, sys
from gmk.core import json_schema_v1, usage_exit, VERSION
from gmk.inputs import fail, num, take_opts

# ---------------------------------------------------------------- ear
EAR = [  # row, ignore below, fix above (AGENTS.md table; reference values, os-pick decides the middle)
    ('Gain/FR rộng băng (1 oct)', 0.1, 0.5),
    ('Đỉnh hẹp', 0.3, 1.0),
    ('Dip hẹp', 0.6, 2.0),
    ('Pha (20 Hz-20 kHz)', 5.0, None),
]
SPUR_FLOOR = -80.0   # 0.15.3 THEORY: inharmonic, so no n^2/4 masking credit; B must not add a spur > 6 dB above A once either is above it
def verdict(x, lo, hi):
    if not math.isfinite(x) or not math.isfinite(lo) or (hi is not None and not math.isfinite(hi)):
        return 'SỬA'
    if x < lo: return 'BỎ QUA'
    if hi is not None and x > hi: return 'SỬA'
    return 'GHI (xem os-pick)'

def read_frd(p):
    """Parse .frd (freq_hz mag_db [phase_deg]) or .zma (freq_hz z_ohm [phase_deg]) text file."""
    f, d, ph = [], [], []
    try:
        with open(p, encoding='utf-8', errors='replace') as fh:
            text = fh.read()
    except FileNotFoundError:
        fail(f'{p}: file not found')
    except OSError as e:
        fail(f'{p}: not readable ({type(e).__name__})')
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s[0] in ('*', '#', '!', ';') or s[0].isalpha():
            continue
        parts = [x for x in s.replace(',', ' ').replace(';', ' ').split() if x]
        try:
            c = [float(x) for x in parts[:3]]
        except ValueError:
            fail(f'{p} line {n}: {s[:40]!r} is not numeric FRD/ZMA row')
        if len(c) < 2 or not all(math.isfinite(x) for x in c) or c[0] <= 0:
            fail(f'{p} line {n}: {s[:40]!r} needs finite freq > 0 and value')
        f.append(c[0]); d.append(c[1]); ph.append(c[2] if len(c) > 2 else None)
    if len(f) < 2:
        fail(f'{p}: {len(f)} data row(s); FRD/ZMA needs at least 2 rows')
    return f, d, ph


def wav_to_fr(xa, xb, fs, nperseg=8192, fmin=20.0, fmax=20000.0, coh_min=0.95):
    """Estimate frequency response (f_hz, mag_db, phase_deg) of B/A via Welch CSD/coherence."""
    import numpy as np
    from scipy import signal
    xa = np.asarray(xa, dtype=float)
    xb = np.asarray(xb, dtype=float)
    n = min(len(xa), len(xb))
    xa, xb = xa[:n], xb[:n]
    seg = min(int(nperseg), n)
    f, Pab = signal.csd(xa, xb, fs, nperseg=seg)
    _, Paa = signal.welch(xa, fs, nperseg=seg)
    _, coh = signal.coherence(xa, xb, fs, nperseg=seg)
    mask = (coh >= coh_min) & (Paa > Paa.max() * 1e-8) & (f >= fmin) & (f <= min(fmax, 0.5 * fs))
    if not np.any(mask):
        return np.array([]), np.array([]), np.array([])
    Hh = Pab[mask] / Paa[mask]
    return f[mask], 20.0 * np.log10(np.maximum(np.abs(Hh), 1e-15)), np.degrees(np.angle(Hh))


def read_fr(p):
    if p.lower().endswith(('.frd', '.zma')):
        return read_frd(p)
    f, d, ph = [], [], []
    try:
        with open(p, encoding='utf-8') as _f:
            text = _f.read()
    except FileNotFoundError: fail(f'{p}: file not found; give the csv written by `gmk.py ac --csv` (columns f_hz,db,deg)')
    except (UnicodeDecodeError, OSError) as e: fail(f'{p}: not readable UTF-8 text ({type(e).__name__}); give the csv written by `gmk.py ac --csv`')
    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith('#') or not line.strip() or line[0].isalpha(): continue
        try: c = [float(x) for x in line.replace(';', ',').split(',')[:3]]
        except ValueError: fail(f'{p} line {n}: {line.strip()[:40]!r} is not numbers; expected f_hz,db[,deg] per row, e.g. 1000,-0.35,2.1')
        if len(c) < 2 or not all(math.isfinite(x) for x in c) or c[0] <= 0:
            fail(f'{p} line {n}: {line.strip()[:40]!r} needs finite f_hz > 0 and db; e.g. 1000,-0.35,2.1')
        f.append(c[0]); d.append(c[1]); ph.append(c[2] if len(c) > 2 else None)
    if len(f) < 2: fail(f'{p}: {len(f)} data row(s); an FR csv needs at least 2 rows f_hz,db[,deg] (e.g. the output of `gmk.py ac --csv`)')
    return f, d, ph

def fr_dev(fa, da, fb, db):
    import numpy as np
    fa, da = np.asarray(fa, dtype=float), np.asarray(da, dtype=float)
    fb, db = np.asarray(fb, dtype=float), np.asarray(db, dtype=float)
    if np.any(np.diff(fa) < 0):
        ia = np.argsort(fa); fa, da = fa[ia], da[ia]
    if np.any(np.diff(fb) < 0):
        ib = np.argsort(fb); fb, db = fb[ib], db[ib]
    lo, hi = max(20.0, float(fa[0]), float(fb[0])), min(20000.0, float(fa[-1]), float(fb[-1]))
    if not (lo < hi):
        fail(f'FR curves do not overlap in 20 Hz-20 kHz (overlap [{lo:g}, {hi:g}] Hz)')
    g = np.geomspace(lo, hi, 600); L = np.log2(g)
    A = np.interp(L, np.log2(fa), da); B = np.interp(L, np.log2(fb), db); d = B - A
    broad = np.array([d[np.abs(L - l) <= 0.5].mean() for l in L])   # 1-octave box
    return g, L, broad, d - broad

def worst(vs):
    return 'SỬA' if 'SỬA' in vs else ('GHI (xem os-pick)' if any(v.startswith('GHI') for v in vs) else 'BỎ QUA')

def compare_fr(fa, da, pa, fb, db, pb, out):
    import numpy as np
    g, L, broad, nar = fr_dev(fa, da, fb, db)
    rows = [(EAR[0], np.abs(broad).max(), g[np.abs(broad).argmax()]),
            (EAR[1], max(nar.max(), 0), g[nar.argmax()]),
            (EAR[2], max(-nar.min(), 0), g[nar.argmin()])]
    if pa and pb and all(v is not None for v in pa) and all(v is not None for v in pb):
        fa_arr, pa_arr = np.asarray(fa, dtype=float), np.asarray(pa, dtype=float)
        fb_arr, pb_arr = np.asarray(fb, dtype=float), np.asarray(pb, dtype=float)
        if np.any(np.diff(fa_arr) < 0):
            ia = np.argsort(fa_arr); fa_arr, pa_arr = fa_arr[ia], pa_arr[ia]
        if np.any(np.diff(fb_arr) < 0):
            ib = np.argsort(fb_arr); fb_arr, pb_arr = fb_arr[ib], pb_arr[ib]
        ph = (np.interp(L, np.log2(fa_arr), np.unwrap(np.radians(pa_arr))) - np.interp(L, np.log2(fb_arr), np.unwrap(np.radians(pb_arr))))
        ph = np.degrees((ph + np.pi) % (2 * np.pi) - np.pi)
        rows.append((EAR[3], np.abs(ph).max(), g[np.abs(ph).argmax()]))
    for (name, l, h), x, at in rows:
        v = verdict(x, l, h)
        if name.startswith('Pha') and v != 'BỎ QUA': v = 'SỬA (--sum)' if out.get('sum') else 'GHI (sửa nếu nhánh này cộng Blend)'
        out['rows'].append(f'{name:28s} {x:7.3f} @ {at:7.0f} Hz  {v}')

CH = 0
def wav(p):
    from scipy.io import wavfile
    import numpy as np
    try: r, x = wavfile.read(p)
    except FileNotFoundError: fail(f'{p}: file not found; give two WAV files, e.g. ear a.wav b.wav')
    except Exception as e: fail(f'{p}: not a readable WAV file ({str(e)[:60]}); re-export it as PCM/float WAV')
    if len(x) < 2: fail(f'{p}: only {len(x)} sample(s); a recording to compare has thousands of samples; re-export the file')
    if x.dtype.kind == 'u':
        half = (np.iinfo(x.dtype).max + 1) / 2.0
        x = (x.astype(float) - half) / half
    else:
        x = x.astype(float) / (np.iinfo(x.dtype).max + 1 if x.dtype.kind == 'i' else 1)
    if x.ndim > 1: print(f'# {p}: kênh {CH} của {x.shape[1]} (--ch N để kiểm kênh khác)')
    if x.ndim > 1 and not 0 <= CH < x.shape[1]: fail(f'{p}: --ch {CH} but the file has {x.shape[1]} channel(s) (0..{x.shape[1] - 1})')
    x = x if x.ndim == 1 else x[:, CH]
    if not np.isfinite(x).all(): fail(f'{p}: contains NaN/inf samples; re-render the file')
    return r, x

def align(xa, xb):
    """Lag of B behind A in samples (parabolic sub-sample peak of the cross-correlation) and LS gain B = g*A."""
    import numpy as np
    n = len(xa); N = 1 << (2 * n - 1).bit_length()
    c = np.fft.irfft(np.fft.rfft(xb, N) * np.conj(np.fft.rfft(xa, N)), N)
    k = int(np.argmax(np.abs(c))); y0, y1, y2 = abs(c[k - 1]), abs(c[k]), abs(c[(k + 1) % N])
    den = y0 - 2 * y1 + y2; frac = 0.5 * (y0 - y2) / den if den else 0.0
    lag = (k if k < N // 2 else k - N) + frac
    for _ in range(3):                                     # refine: weighted phase slope of the residual cross-spectrum
        ya, yb = shift(xa, xb, lag, 1.0)
        S = np.sign(c[k]) * np.fft.rfft(yb) * np.conj(np.fft.rfft(ya)); f = np.fft.rfftfreq(len(ya))
        w = np.abs(S) * (f < 0.45); w[w < w.max() * 1e-4] = 0
        lag += float(-(w * f * np.angle(S)).sum() / (2 * np.pi * (w * f * f).sum()))
    xs = shift(xa, xb, lag, 1.0)
    return lag, float(xs[0] @ xs[1] / max(xs[0] @ xs[0], 1e-30))

def shift(xa, xb, lag, gain):
    """Advance B by lag samples (FFT fractional delay), divide by gain, trim both to the overlap."""
    import numpy as np
    if gain == 0 or not math.isfinite(gain):
        fail(f'shift: invalid gain {gain!r}; cannot divide by zero or non-finite gain')
    n = len(xb); N = 1 << (n + int(abs(lag)) + 2).bit_length()
    f = np.fft.rfftfreq(N); t = np.arange(n)
    R = max(1, min(2048, n // 8))                          # raised-cosine ends: no sinc tails from the fractional delay
    w = np.minimum(1, np.minimum(t, n - 1 - t) / R); w = 0.5 - 0.5 * np.cos(np.pi * w)
    yb = np.fft.irfft(np.fft.rfft(xb * w, N) * np.exp(2j * np.pi * f * lag), N)[:n] / gain
    ya = xa * np.interp(t + lag, t, w, left=0, right=0)    # same window, moved with B
    m = int(math.ceil(abs(lag))) + 1
    return (ya[:n - m], yb[:n - m]) if lag >= 0 else (ya[m:], yb[m:])

def harmonics(x, r, n=9):
    """Least-squares fit of orders 1..n. 0.15.3: an order with h*f0 >= fs/2 is not fitted (its alias lands on another bin, so a fit of it
    measures some other order's fold, e.g. H7/H9 of 15 kHz @48k both at 9 kHz) and is returned as None; folds are judged by spur()."""
    import numpy as np
    seg = x[len(x) // 4: len(x) // 4 + min(len(x) // 2, r)]
    w = np.hanning(len(seg)); X = np.abs(np.fft.rfft(seg * w))
    k = int(np.argmax(X[5:])) + 5
    if 0 < k < len(X) - 1:
        a, b, c = X[k - 1], X[k], X[k + 1]
        den = a - 2 * b + c
        frac = 0.5 * (a - c) / den if den else 0.0
    else:
        frac = 0.0
    f0 = (k + frac) * r / len(seg)
    hs = [h for h in range(1, n + 1) if h == 1 or h * f0 < 0.5 * r]
    t = np.arange(len(seg)) / r
    M = np.column_stack([fn(2 * np.pi * h * f0 * t) for h in hs for fn in (np.cos, np.sin)] + [np.ones_like(t)])
    co = np.linalg.lstsq(M, seg, rcond=None)[0]
    amp = {h: math.hypot(co[2 * i], co[2 * i + 1]) for i, h in enumerate(hs)}
    ph = {h: math.atan2(-co[2 * i + 1], co[2 * i]) for i, h in enumerate(hs)}
    return (f0, [20 * math.log10(max(amp[h] / amp[1], 1e-12)) if h in amp else None for h in range(2, n + 1)],
            [ph[h] - h * ph[1] if h in ph else None for h in range(2, n + 1)])

def loudest(ha, hb):
    """-> (order, A dBc, B dBc) of the harmonic furthest above the ear floor in A or B; None when every one is under it."""
    c = [(max(x, y) + 60 + 20 * math.log10(h * h / 4), h, x, y) for h, (x, y) in enumerate(zip(ha, hb), 2) if x is not None and y is not None]
    m = max(c, default=(-1,)); return m[1:] if m[0] >= 0 else None

def spur(x, r, f0, n=9, band=20000.0):
    """0.15.3+/0.16.0: largest non-harmonic component (dBc re the fundamental) = aliasing / folded harmonics / tones. 4-term Blackman-Harris
    (sidelobes < -92 dB); bins within +-6 of DC (< 20 Hz) and of every in-band order h*f0 < fs/2 are masked.
    When band > 0, gates in [max(20, 6*df), min(band, fs/2)]; band <= 0 gates to full Nyquist. -> (dBc, Hz)."""
    import numpy as np
    seg = x[len(x) // 4: len(x) // 4 + min(len(x) // 2, r)]; L = len(seg)
    i = np.arange(L); w = 0.35875 - 0.48829 * np.cos(2 * np.pi * i / L) + 0.14128 * np.cos(4 * np.pi * i / L) - 0.01168 * np.cos(6 * np.pi * i / L)
    X = np.abs(np.fft.rfft(seg * w)); fb = np.arange(len(X)) * r / L; db = r / L
    p0 = X[np.abs(fb - f0) <= 6 * db].max()
    m = fb >= max(20.0, 6 * db)
    h = 1
    while h * f0 < 0.5 * r:
        m &= np.abs(fb - h * f0) > 6 * db; h += 1
    if band is not None and band > 0:
        m &= fb <= min(float(band), 0.5 * r)
    if not m.any(): return -300.0, 0.0
    j = int(np.argmax(np.where(m, X, 0)))
    return 20 * math.log10(max(X[j] / max(p0, 1e-30), 1e-15)), float(fb[j])

def spur_ultrasonic(x, r, f0, band=20000.0):
    """Peak non-harmonic spur strictly above `band` (up to fs/2) for diagnostic logging. -> (dBc, Hz) or None."""
    if band is None or band <= 0 or 0.5 * r <= band:
        return None
    import numpy as np
    seg = x[len(x) // 4: len(x) // 4 + min(len(x) // 2, r)]; L = len(seg)
    i = np.arange(L); w = 0.35875 - 0.48829 * np.cos(2 * np.pi * i / L) + 0.14128 * np.cos(4 * np.pi * i / L) - 0.01168 * np.cos(6 * np.pi * i / L)
    X = np.abs(np.fft.rfft(seg * w)); fb = np.arange(len(X)) * r / L; db = r / L
    p0 = X[np.abs(fb - f0) <= 6 * db].max()
    m = fb > float(band)
    h = 1
    while h * f0 < 0.5 * r:
        m &= np.abs(fb - h * f0) > 6 * db; h += 1
    if not m.any(): return -300.0, 0.0
    j = int(np.argmax(np.where(m, X, 0)))
    return 20 * math.log10(max(X[j] / max(p0, 1e-30), 1e-15)), float(fb[j])

def lin_split(xa, xb, r, g0=1.0):
    """Single tone, B already aligned and divided by its LS gain g0 (so g0 restores the raw level): complex ratio B/A at f0 and the null left
    after removing it (L38b). -> (gain dB, phase deg (B leads +), null depth dB after the best a*A + b*quadrature(A) fit, f0).
    The raw null of two sines with a phase error p is 20 log10|sin p|: 1 deg = -35 dB, 5 deg = -21 dB, so a -60 dB gate alone cannot tell a phase offset from distortion."""
    import numpy as np
    from scipy.signal import hilbert
    n = len(xa); lo, hi = n // 4, n - n // 4
    f0 = harmonics(xa, r)[0]
    xq = np.imag(hilbert(xa))                                # A delayed by 90 degrees (cos -> sin)
    Q = np.column_stack([xa, xq])[lo:hi]; co = np.linalg.lstsq(Q, xb[lo:hi], rcond=None)[0]
    res = xb[lo:hi] - Q @ co
    depth = 10 * math.log10(max((res ** 2).mean(), 1e-30) / max((xa[lo:hi] ** 2).mean(), 1e-30))
    return 20 * math.log10(max(math.hypot(co[0], co[1]) * g0, 1e-30)), math.degrees(math.atan2(-co[1], co[0])), depth, f0

def read_sweep(p):
    """THD-vs-level csv: header with in_dbu + h2..h7 (dBc) and/or thd_pct / thd_max_pct (target typed from a manual)."""
    rows, head = {}, None
    with open(p, encoding='utf8') as _f:
        for l in _f:
            if l.startswith('#') or not l.strip(): continue
            c = [x.strip() for x in l.strip().split(',')]
            if head is None: head = c; continue
            d = {k: float(v) for k, v in zip(head, c) if v not in ('', '-')}
            if 'in_dbu' not in d or not all(math.isfinite(v) for v in d.values()):
                fail(f'{p}: non-finite value (NaN/inf) or missing in_dbu in sweep row {l.strip()[:60]!r}')
            rows[round(d['in_dbu'], 2)] = d
    return rows

def compare_sweep(A, B, out):
    if not A or not B:
        out['data_error'] = True
        out['rows'].append('Sweep CSV trống (0 dòng dữ liệu)  SỬA')
        return
    for lev in sorted(A):
        a = A[lev]; b = B.get(lev)
        if b is None: out['rows'].append(f'{lev:+.1f} dBu  không có trong B  GHI'); continue
        if 'gain_db' in a and 'gain_db' in b:
            g = abs(b['gain_db'] - a['gain_db'])
            out['rows'].append(f'{lev:+6.1f} dBu gain {a["gain_db"]:+.3f} / {b["gain_db"]:+.3f} dB  {verdict(g, EAR[0][1], EAR[0][2])}')
        for k in range(2, 8):
            x, y = a.get(f'h{k}'), b.get(f'h{k}')
            if x is None or y is None: continue
            if not (math.isfinite(x) and math.isfinite(y)):
                out['data_error'] = True
                out['rows'].append(f'{lev:+6.1f} dBu H{k}  {x:7.1f} / {y:7.1f} dBc  (non-finite)  SỬA')
                continue
            floor = -60 - 20 * math.log10(k * k / 4)
            v = 'BỎ QUA' if max(x, y) < floor or abs(x - y) < 1 else 'SỬA' if abs(x - y) > 6 else 'GHI (xem os-pick)'
            out['rows'].append(f'{lev:+6.1f} dBu H{k}  {x:7.1f} / {y:7.1f} dBc  (bỏ qua < {floor:5.1f})  {v}')
        ev = lambda d: (sum(10 ** (d[f'h{k}'] / 10) for k in (2, 4, 6) if f'h{k}' in d), sum(10 ** (d[f'h{k}'] / 10) for k in (3, 5, 7) if f'h{k}' in d))
        audible = any(d.get(f'h{k}', -999) > -60 - 20 * math.log10(k * k / 4) for d in (a, b) for k in range(2, 8))
        if audible and all(f'h{k}' in a and f'h{k}' in b for k in (2, 3)):
            (ea, oa), (eb, ob) = ev(a), ev(b)
            if max(ea, oa) > 1e-6 and (ea > oa) != (eb > ob): out['rows'].append(f'{lev:+6.1f} dBu chẵn/lẻ trội đổi chiều  SỬA')
        tb = 100 * math.sqrt(sum(10 ** (b[f'h{k}'] / 10) for k in range(2, 8) if f'h{k}' in b)) if any(f'h{k}' in b for k in range(2, 8)) else b.get('thd_pct')
        if tb is None: continue
        if 'thd_max_pct' in a:
            if not (math.isfinite(tb) and math.isfinite(a['thd_max_pct'])):
                out['data_error'] = True
                out['rows'].append(f'{lev:+6.1f} dBu THD {tb} vs spec ≤ {a["thd_max_pct"]}  SỬA (non-finite)')
            else:
                out['rows'].append(f'{lev:+6.1f} dBu THD {tb:.4f}% vs spec ≤ {a["thd_max_pct"]:g}%  ' + ('BỎ QUA (trong spec; spec là trần, không phải trị số)' if tb <= a['thd_max_pct'] else 'SỬA (vượt spec)'))
        if 'thd_pct' in a:
            if not (math.isfinite(tb) and math.isfinite(a['thd_pct'])):
                out['data_error'] = True
                out['rows'].append(f'{lev:+6.1f} dBu THD {a["thd_pct"]} / {tb}  SỬA (non-finite)')
            elif a['thd_pct'] <= 0:
                out['rows'].append(f'{lev:+6.1f} dBu THD {a["thd_pct"]:g}% / {tb:.4f}%  '
                                   + ('BỎ QUA' if tb <= 0 else 'SỬA (target THD <= 0)'))
            else:
                dd = 20 * math.log10(max(tb, 1e-9) / a['thd_pct'])
                out['rows'].append(f'{lev:+6.1f} dBu THD {a["thd_pct"]:g}% / {tb:.4f}% ({dd:+.1f} dB, quy tắc bậc hài)  '
                                   + ('SỬA' if abs(dd) > 6 else 'BỎ QUA' if abs(dd) < 1 else 'GHI (xem os-pick)'))

def cmd_ear(a):
    o = {'rows': [], 'sum': '--sum' in a, 'data_error': False}
    thd = '--thd' in a; null = None; al = '--align' in a; absg = '--abs-gain' in a; lag_fix = None; no_fr = '--no-fr' in a; band = 20000.0; want_json = '--json' in a; strict = '--strict' in a
    a = [x for x in a if x not in ('--sum', '--thd', '--align', '--abs-gain', '--no-fr', '--json', '--strict')]
    ov = {'--null': None, '--lag': None, '--band': None, '--ch': None}; take_opts(a, ov)
    if ov['--null'] is not None: null = num(ov['--null'], '--null', '-60')
    if ov['--lag'] is not None: lag_fix = num(ov['--lag'], '--lag', '0', lo=-1e7, hi=1e7); al = True   # known latency: no search (a sine is ambiguous by T/2)
    if ov['--band'] is not None: band = num(ov['--band'], '--band', '20000', lo=0)
    global CH
    if ov['--ch'] is not None: CH = num(ov['--ch'], '--ch', '0', lo=0, integer=True)
    if len(a) != 2: usage_exit('usage: gmk.py ear A B [--sum] [--null DB] [--align | --lag N] [--abs-gain] [--no-fr] [--thd] [--ch N] [--json] [--strict]')
    print(f'# gmk {VERSION} ear | A {a[0]} | B {a[1]}')
    _is_sweep = False
    if a[0].lower().endswith('.csv'):
        with open(a[0], encoding='utf8') as _f:
            _is_sweep = 'in_dbu' in _f.read()
    unmeasured_fr = False
    if _is_sweep:
        compare_sweep(read_sweep(a[0]), read_sweep(a[1]), o)
    elif a[0].lower().endswith(('.csv', '.frd', '.zma')):
        compare_fr(*read_fr(a[0]), *read_fr(a[1]), o)
    else:
        import numpy as np
        ra, xa = wav(a[0]); rb, xb = wav(a[1])
        if ra != rb: sys.exit('FAIL sample rates differ')
        n = min(len(xa), len(xb)); xa, xb = xa[:n], xb[:n]
        for nm_, x_ in ((a[0], xa), (a[1], xb)):
            if not np.any(x_): fail(f'{nm_}: the signal is silent (all samples 0); render a file with the test tone before comparing')
        if not thd:
            if lag_fix is None: lag, gain = align(xa, xb)
            else: lag = lag_fix; xs = shift(xa, xb, lag, 1.0); gain = float(xs[0] @ xs[1] / max(xs[0] @ xs[0], 1e-30))
            flip = gain < 0
            o['rows'].append(f'Align: B trễ {lag:+.2f} mẫu ({1000 * lag / ra:+.3f} ms), gain B/A {20 * math.log10(max(abs(gain), 1e-30)):+.3f} dB'
                             + (' (đã bù)' if al else ' (chưa bù; --align để bù)'))
            if absg:                                       # same stimulus, same units (4b vs 4a): gain is part of the verdict
                gd = 20 * math.log10(max(abs(gain), 1e-30))
                o['rows'].append(f'Gain tuyệt đối B/A {gd:+.3f} dB  {verdict(abs(gd), EAR[0][1], EAR[0][2])}')
            if flip: o['rows'].append('Cực tính B đảo  ' + ('SỬA (--sum)' if o['sum'] else 'GHI (sửa nếu nhánh này cộng Blend)'))
            if al: xa, xb = shift(xa, xb, lag, abs(gain))
        if thd:
            f0, ha, pa = harmonics(xa, ra); _, hb, pb = harmonics(xb, rb)
            print(f'f0 {f0:.2f} Hz | order: A dBc / B dBc')
            for i, (x, y) in enumerate(zip(ha, hb)):
                h = i + 2; floor = -60 - 20 * math.log10(h * h / 4)      # Shorter n^2/4 order weighting, H2/H3 ~ -60
                if x is None or y is None:                                 # 0.16.3: either side above Nyquist (f0 on the fs/2 boundary) -> skip, never crash
                    x = y = None
                if x is None:                                              # 0.15.3: above Nyquist, folds are judged by the spur row
                    o['rows'].append(f'H{h:<2d}  > fs/2 ({h * f0 / 1000:.1f} kHz), không đo bậc này; xem dòng Spur'); continue
                sign = h % 2 == 0 and max(x, y) > floor and math.cos(pa[i] - pb[i]) < 0
                v = ('BỎ QUA' if max(x, y) < floor or abs(x - y) < 1 else 'SỬA' if abs(x - y) > 6 or sign
                     else 'GHI (xem os-pick)')                                       # below the floor = inaudible, first
                o['rows'].append(f'H{h:<2d} {x:7.1f} / {y:7.1f} dBc  (bỏ qua < {floor:5.1f}){"  lệch dấu" if sign else ""}  {v}')
            (sa, fa_), (sb, fb_) = spur(xa, ra, f0, band=band), spur(xb, rb, f0, band=band)
            v = 'BỎ QUA' if max(sa, sb) < SPUR_FLOOR or sb - sa < 1 else 'SỬA' if sb - sa > 6 else 'GHI (xem os-pick)'
            o['rows'].append(f'Spur không hài (alias) {sa:7.1f} @{fa_:.0f} Hz / {sb:7.1f} @{fb_:.0f} Hz dBc  (bỏ qua < {SPUR_FLOOR:g})  {v}')
            ua_res = spur_ultrasonic(xa, ra, f0, band=band)
            ub_res = spur_ultrasonic(xb, rb, f0, band=band)
            if ua_res is not None and ub_res is not None:
                o['rows'].append(f'# diag ultrasonic spur (> {band:g} Hz): {ua_res[0]:7.1f} @{ua_res[1]:.0f} Hz / {ub_res[0]:7.1f} @{ub_res[1]:.0f} Hz dBc')
            loud = loudest(ha, hb)
            ha = [x for x in ha if x is not None]; hb = [x for x in hb if x is not None]
            ea = sum(10 ** (x / 10) for x in ha[::2]); oa = sum(10 ** (x / 10) for x in ha[1::2])
            eb = sum(10 ** (x / 10) for x in hb[::2]); ob = sum(10 ** (x / 10) for x in hb[1::2])
            if loud and (ea > oa) != (eb > ob): o['rows'].append('Chẵn/lẻ trội đổi chiều  SỬA')
        else:
            from scipy import signal
            res = xb - xa
            depth = 10 * math.log10(max((res ** 2).mean(), 1e-30) / max((xa ** 2).mean(), 1e-30))
            split = lin_split(xa, xb, ra, abs(gain) if not thd else 1.0) if (no_fr and al) else None     # L38b: sine stimulus, aligned: judge phase by the ear table, distortion by the null
            ph_ok = split is not None and abs(split[1]) < 5.0
            if null is not None and depth > null and ph_ok and split[2] <= null:
                o['rows'].append(f'Null (B-A re A rms)          {depth:7.1f} dB  PASS (ngưỡng {null:g}; lệch pha {split[1]:+.2f}° < 5° = BỎ QUA, dư sau bù gain+pha {split[2]:.1f} dB)')
            else:
                o['rows'].append(f'Null (B-A re A rms)          {depth:7.1f} dB' + (f'  {"PASS" if depth <= null else "FAIL"} (ngưỡng {null:g})' if null is not None else ''))
            if split is not None:
                o['rows'].append(f'Tỉ số phức B/A @{split[3]:.0f} Hz {split[0]:+.3f} dB, pha {split[1]:+.2f}°  pha ' + ('BỎ QUA (< 5°)' if ph_ok else ('SỬA (--sum)' if o['sum'] else 'GHI (xem os-pick; ≥ 5°)')) + f'; null sau bù gain+pha {split[2]:.1f} dB')
            if no_fr: f, Pab, Paa = np.zeros(1), np.zeros(1), np.zeros(1)   # sine stimulus: harmonics are judged by --thd
            else: f, Pab = signal.csd(xa, xb, ra, nperseg=8192); _, Paa = signal.welch(xa, ra, nperseg=8192)
            coh = np.zeros(1) if no_fr else signal.coherence(xa, xb, ra, nperseg=8192)[1]
            ok = (coh > 0.99) & (Paa > Paa.max() * 1e-8) & (f >= 20)
            if no_fr: pass
            elif ok.sum() < 20:
                unmeasured_fr = (null is None)
                o['rows'].append('FR: không đủ băng có coherence > 0.99 (cần tín hiệu băng rộng)' + ('  SỬA (FAIL: không đo được FR)' if unmeasured_fr else ''))
            else:
                Hh = Pab[ok] / Paa[ok]
                compare_fr(list(f[ok]), [0.0] * ok.sum(), [0.0] * ok.sum(), list(f[ok]),
                           list(20 * np.log10(np.abs(Hh))), list(np.degrees(np.angle(Hh))), o)
    print('\n'.join(o['rows']))
    worst = 'SỬA' if any('SỬA' in r or 'FAIL' in r for r in o['rows']) else ('GHI' if any('GHI' in r for r in o['rows']) else 'BỎ QUA')
    passed = (worst != 'SỬA')
    print(f'=> {worst}')
    if want_json:
        import json
        v_en = {'BỎ QUA': 'IGNORE', 'GHI': 'LOG', 'SỬA': 'FIX'}.get(worst, worst)
        print(json.dumps(json_schema_v1('ear', passed, status=('PASS' if passed else 'FAIL'), verdict=v_en, worst=worst, a=a[0], b=a[1], rows=o['rows']), ensure_ascii=False))
    if unmeasured_fr or o.get('data_error') or (strict and not passed):
        sys.exit(1)
    return worst
