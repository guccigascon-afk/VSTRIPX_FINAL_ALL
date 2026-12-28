"""gmk.dk.knobs — what every knob of a bridge product does from one end to the other, so that nobody has to turn it in a DAW to find it is drawn the wrong way round."""
import fnmatch, math

FREQS = ((100.0, '100 Hz', 'bass'), (1000.0, '1 kHz', 'mids'), (10000.0, '10 kHz', 'treble'))
FLOOR_DB, SAME_DB, HEARD_DB = -120.0, 0.1, 0.5        # below SAME_DB: the knob does nothing there; HEARD_DB: a band worth naming


def _db(x): return max(FLOOR_DB, 20.0 * math.log10(max(abs(x), 1e-30)))


def _small(S):
    """Gain in dB at FREQS around the operating point: the transistors, diodes and tubes are replaced by their slopes there, exact, no waveform is run."""
    import numpy as np
    M = S['model']; m = M.m; x, ok = M.dc()
    if not ok: return None
    A = m['G'] + (M.Ni @ M.dev.eval(M.v_dc)[1] @ M.Nv if M.Nv.shape[0] else 0.0)
    return [_db(m['d'] @ np.linalg.solve(A + 2j * math.pi * f * m['Cd'], m['bu'])) for f, _, _ in FREQS]


def _loud(S, vin):
    """1 kHz: 60 ms at 0 dBFS, then 40 ms at -40 dBFS -> gain in dB [2nd and 3rd ms of the loud part, its last 10 ms, 15 to 25 ms after it]. Shows what a small signal cannot: a threshold, a ratio, a clipping level (2nd value), attack (1st), release (3rd)."""
    import numpy as np
    M = S['model']; M.set_fs(48000.0); bad = M.stats['fail']; n = np.arange(4080); a = np.where(n < 2880, vin, 0.01 * vin); w = np.exp(-2j * math.pi * n / 48)
    y = M.run(a * np.sin(2 * math.pi * n / 48))
    if M.stats['fail'] > bad or not M.dc_ok: return None
    return [_db(2 * (y[i:j] @ w[i:j]) / (j - i) / a[i]) for i, j in ((48, 144), (2400, 2880), (3600, 4080))]


def _loud_verdict(a, b):
    d = [q - p for p, q in zip(a, b)]; big = max(map(abs, d))
    if big < SAME_DB: return 'no change either: this knob is not in the signal path of these settings, or slower than 60 ms'
    start, end, after = (x if abs(x) >= max(SAME_DB, 0.2 * big) else 0.0 for x in d)
    if abs(start) > 2 * abs(end): t = [f'lets {"more" if start > 0 else "less"} of a sudden loud note through ({"slower" if start > 0 else "faster"} attack)']
    else: t = [f'is {"louder" if end > 0 else "quieter"} on loud input'] if end else []
    if after: t.append(f'comes back {"faster" if after > 0 else "slower"} after a loud note')
    return 'up ' + ', '.join(t)


def _verdict(g):
    """g = [gains at 0, at 0.5, at 1] -> text, or '' when nothing moves at small level."""
    d = [b - a for a, b in zip(g[0], g[2])]; big = max(map(abs, d)); swing = max(max(c) - min(c) for c in zip(*g))
    if swing < SAME_DB: return ''
    if min(abs(x) for x in d) >= max(0.5 * big, SAME_DB) and (min(d) > 0 or max(d) < 0): t = 'is louder' if d[0] > 0 else 'is quieter'
    else:
        t = 'gives ' + ', '.join(f'{"more" if x > 0 else "less"} {band}' for x, (_, _, band) in zip(d, FREQS) if abs(x) >= max(HEARD_DB, 0.2 * big)) if big >= HEARD_DB else 'changes little from end to end'
    turn = any(g[1][k] > max(g[0][k], g[2][k]) + HEARD_DB or g[1][k] < min(g[0][k], g[2][k]) - HEARD_DB for k in range(len(FREQS)))
    return f'up {t}' + (', but not one way: the middle lies outside both ends' if turn else '')


def knob_lines(net, opt, sets, groups, names):
    """-> one line per knob of the product: gain at 0, 0.5 and 1 (the other knobs where --set puts them) and what turning it up does. Only advice: a position that does not solve is said, never a FAIL."""
    from gmk.dk.setup import dk_setup
    vin = float(opt.get('--vfs-in') or 1); out = []
    def at(g, x):
        rest = [kv for kv in sets.split(',') if kv and not (fnmatch.fnmatchcase(g, k := kv.split('=')[0]) or k[:-1] == g)]
        return dk_setup(net, {**opt, '--set': ','.join([*rest, f'{g}={x:g}']), '--f': '1000', '--ppc': '48'})
    for g in groups:
        head = f'knob {g}' + (f' ({names[g]})' if names.get(g, g) != g else '') + ': '
        try:
            v = [_small(at(g, x)) for x in (0.0, 0.5, 1.0)]
            if None in v: out.append(head + f'no operating point at {", ".join(f"{x:g}" for x, r in zip((0, 0.5, 1), v) if r is None)}: check the bias there'); continue
            txt = ', '.join(f'{nm} ' + ' -> '.join(f'{r[k]:.1f}' for r in v) for k, (_, nm, _) in enumerate(FREQS)) + ' dB'
            say = _verdict(v)
            if not say:
                a, b = (_loud(at(g, x), vin) for x in (0.0, 1.0))
                txt = 'nothing moves at small level'
                if a is None or b is None: say = 'loud input was not solved: listen to it'
                else: txt += ', loud 1 kHz: ' + ', '.join(f'{nm} {p:.1f} -> {q:.1f}' for nm, p, q in zip(('start', 'end', '20 ms after'), a, b)) + ' dB'; say = _loud_verdict(a, b)
            out.append(head + f'{txt} => {say}')
        except (Exception, SystemExit) as e: out.append(head + f'not measured ({str(e).splitlines()[0][:120] if str(e) else type(e).__name__})')
    return out
