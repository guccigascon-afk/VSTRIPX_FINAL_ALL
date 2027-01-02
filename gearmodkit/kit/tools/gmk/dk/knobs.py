"""gmk.dk.knobs — what every knob of a bridge product does from one end to the other, so that nobody has to turn it in a DAW to find it is drawn the wrong way round."""
import fnmatch, math, re
import audit_netlist

FREQS = ((100.0, '100 Hz', 'bass'), (1000.0, '1 kHz', 'mids'), (10000.0, '10 kHz', 'treble'))
FLOOR_DB, SAME_DB, HEARD_DB = -120.0, 0.1, 0.5        # below SAME_DB: the knob does nothing there; HEARD_DB: a band worth naming


def _db(x):
    mag = abs(x)
    if not math.isfinite(mag): raise ValueError(f'non-finite value in _db: {x!r}')
    return max(FLOOR_DB, 20.0 * math.log10(max(mag, 1e-30)))


def _small(S):
    """Gain in dB at FREQS around the operating point: the transistors, diodes and tubes are replaced by their slopes there, no waveform is run (a hysteresis core stands still). None = no operating point, 'osc' = not stable there."""
    import numpy as np
    M = S['model']; m = M.m; x, ok = M.dc()
    if not ok: return None
    A = m['G'] + (M.Ni @ M.dev.eval(M.v_dc)[1] @ M.Nv if M.Nv.shape[0] else 0.0)
    def grows(leak):                                       # a natural frequency slower than 1.6 MHz that grows = the circuit whistles or runs to a rail by itself
        held = A.copy(); k = range(len(m['nodes'])); held[k, k] += leak
        mu = np.linalg.eigvals(np.linalg.solve(held, m['Cd'])); s = -1.0 / mu[abs(mu) > 1e-7]; return len(s) > 0 and max(s.real) > 0.01 and max(s.real / abs(s)) > 1e-4
    if grows(1e-8) and grows(3e-9): return 'osc'           # 100 and 330 Mohm from every node to ground, for this question only: a node between capacitors has a time constant of 1e9 s, and rounding on that scale looks like a growing root (not twice the same)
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
    way = 'is louder' if d[0] > 0 else 'is quieter'; one = min(d) > 0 or max(d) < 0; low = min(abs(x) for x in d)
    if big < HEARD_DB: t = 'changes little from end to end'
    elif one and low >= 0.5 * big: t = way
    elif one and low >= max(HEARD_DB, 0.2 * big): t = f'{way}, most of all in the {FREQS[max(range(len(d)), key=lambda k: abs(d[k]))][2]}'
    else:
        t = 'gives ' + ', '.join(f'{"more" if x > 0 else "less"} {band}' for x, (_, _, band) in zip(d, FREQS) if abs(x) >= max(HEARD_DB, 0.2 * big))
    turn = any(g[1][k] > max(g[0][k], g[2][k]) + HEARD_DB or g[1][k] < min(g[0][k], g[2][k]) - HEARD_DB for k in range(len(FREQS)))
    return f'up {t}' + (', but not one way: the middle lies outside both ends' if turn else '')


def _is_part(key, g): return key == g or re.fullmatch(re.escape(g) + '[A-Za-z]', key) is not None and g[-1].isdigit()      # P1A, P1B are halves of P1 (as in core.setpos); P10 is another knob


def knob_lines(net, opt, sets, groups, names):
    """Yields one line per knob of the product: gain at 0, 0.5 and 1 (the other knobs where --set puts them) and what turning it up does. Only advice: a position that does not solve is said, never a FAIL."""
    from gmk.dk.setup import dk_setup
    turn = {ref for (_, ref), row in audit_netlist.read(net)[0].items() if row[0].upper() in ('POT', 'TRIMMER', 'RHEOSTAT', 'SWITCH')}
    vin = float(opt.get('--vfs-in') or 1); kvs = [kv for kv in sets.split(',') if kv]
    def at(g, x):
        key = lambda kv: kv.split('=')[0].strip()
        rest = [kv for kv in kvs if not _is_part(key(kv), g) and not (fnmatch.fnmatchcase(g, key(kv)) and not any(fnmatch.fnmatchcase(o, key(kv)) for o in turn if not _is_part(o, g)))]
        return dk_setup(net, {**opt, '--set': ','.join([f'{g}={x:g}', *rest]), '--f': '1000', '--ppc': '48'})      # first = the one that counts where a wildcard names it too
    for g in groups:
        head = f'knob {g}' + (f' ({names[g]})' if names.get(g, g) != g else '') + ': '
        try:
            v = [_small(at(g, x)) for x in (0.0, 0.5, 1.0)]
            bad = lambda what: ', '.join(f'{x:g}' for x, r in zip((0, 0.5, 1), v) if r == what)
            if None in v: yield head + f'no operating point at {bad(None)}: check the bias there'; continue
            if 'osc' in v: yield head + f'not stable at {bad("osc")}, it oscillates or sticks by itself: no gain to state, check the feedback there'; continue
            if any(not math.isfinite(d) for r in v for d in r): raise ValueError('non-finite small-signal gain')
            txt = ', '.join(f'{nm} ' + ' -> '.join(f'{r[k]:.1f}' for r in v) for k, (_, nm, _) in enumerate(FREQS)) + ' dB'
            say = _verdict(v); silent = max(map(max, v)) <= FLOOR_DB
            if not say or max(max(c) - min(c) for c in zip(*v)) < 3.0:      # what a small signal does not show; a knob that moves the level by more than 3 dB is a level knob
                sa, sb = (at(g, x) for x in (0.0, 1.0)); a, b = (_loud(sa, vin), _loud(sb, vin)) if sa['devs'] else (None, None)
                if any(x is not None and any(not math.isfinite(d) for d in x) for x in (a, b)): raise ValueError('non-finite loud-signal gain')
                loud = a and b and ', loud 1 kHz: ' + ', '.join(f'{nm} {p:.1f} -> {q:.1f}' for nm, p, q in zip(('start', 'end', '20 ms after'), a, b)) + ' dB'
                if silent and not (loud and max(a[1], b[1]) > FLOOR_DB): yield head + 'nothing reaches the output in these settings, at any position' + (' and loud input was not solved' if sa['devs'] and not loud else '') + ': put the switches in --set or --config'; continue
                if not say:
                    txt = ('silent' if silent else 'nothing moves') + ' at small level' + (loud or '')
                    say = _loud_verdict(a, b) if loud else 'loud input was not solved: listen to it' if sa['devs'] else 'no change: this knob is not in the signal path of these settings'
                elif loud:                                  # the level moves anyway: only the end of the loud part is compared, attack and release cannot be told from it
                    small, end = v[2][1] - v[0][1], b[1] - a[1]
                    if abs(end - small) >= HEARD_DB: txt += f', loud 1 kHz {a[1]:.1f} -> {b[1]:.1f} dB'; say += f' at small level, {"but " + ("louder" if end > 0 else "quieter") if small * end < 0 and abs(end) >= SAME_DB else f"{end:+.1f} dB"} on loud input'
            yield head + f'{txt} => {say}'
        except (Exception, SystemExit) as e: yield head + f'not measured ({str(e).splitlines()[0][:120] if str(e) else type(e).__name__})'
