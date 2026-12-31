"""gmk.dk.xfmr_spec — `dk fit <net> --xfmr T1 --spec "1% 0dBu 30Hz rs=600 rl=10k"`: <REF>_SAT from the distortion line of a transformer datasheet;
`dk fit <net> --xfmr T1 --fr curve.csv --spec "rs=600 rl=6k"`: <REF>_LM, _K, _C from its response graph.
The test circuit of the datasheet is built here: source -> rs -> primary of REF (ratio and windings of the netlist, LM, DCR, K of the map) -> secondary -> rl."""
import math, os, re, shlex, shutil, sys, tempfile
from gmk.core import VERSION, sha
from gmk.dk.common import per_auto, thd_pct
from gmk.dk.setup import dk_setup, dk_sweep
from gmk.inputs import check_map, fail
from gmk.spice import fixtures
import audit_netlist, check_sync

EX = '--spec "1% 0dBu 30Hz rs=600 rl=10k"'
PPC = 256                                                 # points per period: the SAT found is within 0.01 % of the one at 2048 points (30, 100 Hz; THD 1 and 5 %)


def parse_spec(txt):
    """-> dict(thd, limit, lev (dBu across the primary), f, rs, rl, pri, sec, name). Anything left over FAILs."""
    s = ' ' + txt.strip() + ' '; d = dict(name=' '.join(txt.split()), rl=None, pri=None, sec=None)
    def take(rx, what, need=True):
        nonlocal s
        m = re.search(rx, s, re.I)
        if m: s = s[:m.start()] + ' ' + s[m.end():]
        elif need: fail(f'--spec {txt!r}: no {what}; example: {EX}')
        return m
    m = take(r'(<=?)?\s*(\d*\.?\d+(?:[eE][-+]?\d+)?)\s*%', 'THD in %'); d['limit'], d['thd'] = bool(m[1]), float(m[2])
    m = take(r'([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*dB(u|m)\b(?:\s*[@/]\s*(\d*\.?\d+(?:[eE][-+]?\d+)?k?)(?:\s*ohms?)?)?', 'level in dBu or dBm'); d['lev'] = float(m[1])
    if m[2].lower() == 'm':
        ohm = check_sync.si(m[3]) if m[3] else None
        if not ohm or not math.isfinite(ohm) or ohm <= 0: fail(f'--spec {txt!r}: dBm needs its ohms, e.g. 0dBm@600')
        d['lev'] += 10 * math.log10(ohm / 600)
    m = take(r'(?<![\w.])(\d*\.?\d+(?:[eE][-+]?\d+)?)\s*(k?)Hz\b', 'frequency in Hz'); d['f'] = float(m[1]) * (1000 if m[2] else 1)
    for k in ('rs', 'rl'):
        m = take(rf'\b{k}\s*=\s*(\S+)', 'source resistance rs=<ohm> (it sets how much of the core current is heard)', k == 'rs')
        if m:
            d[k] = check_sync.si(re.sub(r'(?i)ohms?$', '', m[1]))
            if d[k] is None or not math.isfinite(d[k]) or d[k] < 0 or (k == 'rl' and not d[k]): fail(f'--spec {txt!r}: {k}={m[1]} is not a resistance; example: {EX}')
    for k in ('pri', 'sec'):
        m = take(rf'\b{k}\s*=\s*(\w+)', '', False)
        if m: d[k] = m[1]
    if s.strip(): fail(f'--spec {txt!r}: cannot read {s.strip()!r}; example: {EX}')
    if not all(math.isfinite(d[k]) for k in ('thd', 'lev', 'f')) or d['thd'] <= 0 or d['f'] <= 0: fail(f'--spec {txt!r}: THD and frequency must be > 0 and finite; example: {EX}')
    return d


def wire(w, how, top, ref, txt, flag):
    """w = {winding: (top node, bottom node)} of one side -> ({winding: (top, bottom)} between `top` and 0V, text). how: series | parallel | one winding name | None = as in the netlist."""
    ks = sorted(w)
    if len(ks) == 1: return {ks[0]: (top, '0V')}, ks[0]
    if how in ks: return {k: (top, '0V') if k == how else (f'{k}a', '0V') for k in ks}, f'{how} ({", ".join(k for k in ks if k != how)} open)'
    if how is None:
        if all(w[a][1] == w[b][0] for a, b in zip(ks, ks[1:])): how = 'series'
        elif len(set(w.values())) == 1: how = 'parallel'
        else: fail(f'--spec {txt!r}: {ref} windings {", ".join(ks)} are joined through other parts in the netlist; say how the datasheet measured them: {flag}=series, {flag}=parallel or {flag}={ks[0]}')
    if how == 'parallel': return {k: (top, '0V') for k in ks}, ' | '.join(ks) + ' in parallel'
    if how != 'series': fail(f'--spec {txt!r}: {flag}={how} must be series, parallel or a winding of {ref} ({", ".join(ks)})')
    nd = [top, *(f'{k}b' for k in ks[:-1]), '0V']
    return {k: (nd[i], nd[i + 1]) for i, k in enumerate(ks)}, ' + '.join(ks) + ' in series'


def xfmr_row(net, opt, ref):
    """-> (netlist row of REF, side): side('P'|'S') = {winding: (top, bottom)}."""
    rows, err = audit_netlist.read(net)
    if err: sys.exit('FAIL netlist structure: ' + err[0])
    row = next((v for (b, r), v in rows.items() if r == ref and (not opt['--board'] or b in (opt['--board'], None))), None)
    if not row or row[0] != 'XFMR':
        fail(f'{ref} is not a transformer (type XFMR) of {net}; it has: {", ".join(sorted(r for (_, r), v in rows.items() if v[0] == "XFMR")) or "none"}')
    w = {}
    for p, n in row[2].items():
        k, _, end = p.rpartition('_'); w.setdefault(k, {})[end] = n
    return row, lambda c: {k: (e.get('TOP'), e.get('BOTTOM')) for k, e in w.items() if k.startswith('P') == (c == 'P')}


def test_net(path, ref, ratio, P, S, rs, rl):
    """writes source -> rs -> primary PT of REF -> secondary SEC -> rl; open windings get 1 Gohm to ground."""
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write('.section MAIN 1\n' + (f'RS R {rs:g} 1=GEN 2=PT\n' if rs else '') + f'{ref} XFMR {ratio} ' + ' '.join(f'{k}_TOP={a} {k}_BOTTOM={b}' for k, (a, b) in {**P, **S}.items())
                 + f'\nRLX R {rl or 1e9:g} 1=SEC 2=0V\n' + ''.join(f'RO{k} R 1e9 1={a} 2=0V\n' for k, (a, _) in {**P, **S}.items() if a == f'{k}a'))


def fit_xfmr(net, opt, ref, specs, src):
    if not specs: fail(f'--xfmr {ref} needs the datasheet line; example: {EX}')
    if not src: fail(f'--xfmr {ref} needs --src <id of the datasheet in sources/manifest.tsv>: the map row must name where the number comes from')
    specs = [parse_spec(s) for s in specs]; check_map(opt['--map'])
    row, side = xfmr_row(net, opt, ref)
    fx = fixtures([p for p in opt['--map'].split(',') if p])[0]; lm = fx.get(f'{ref}_LM')
    if not lm or not math.isfinite(lm) or lm <= 0: fail(f'{ref}_LM is not in the map or is not a positive finite number: the core current is LM and {ref}_SAT together, so there is nothing to fit against. Add {ref}_LM (H of one P winding), {ref}_DCR_P, {ref}_DCR_S from the datasheet')
    bad_fx = [k for k in (f'{ref}_{x}' for x in ('DCR_P', 'DCR_S', 'K', 'C', 'HYST')) if k in fx and not math.isfinite(fx[k])]
    if bad_fx: fail(f'{" ".join(bad_fx)} is not a finite number in the map')
    td = tempfile.mkdtemp(prefix='gmk_xfspec_'); core = f'{ref}_SAT'
    mp = os.path.join(td, 'map.tsv')
    with open(mp, 'w', encoding='utf-8') as fh: fh.writelines(f'{k}\t-\tmap of the project\t-\t{fx[k]!r}\n' for k in fx if k in {f'{ref}_{x}' for x in ('LM', 'DCR_P', 'DCR_S', 'K', 'C', 'HYST')})

    def circuit(q, i):
        """test circuit of spec q -> (thd(LS), text of the circuit)."""
        P, tp = wire(side('P'), q['pri'], 'PT', ref, q['name'], 'pri'); S, ts = wire(side('S'), q['sec'], 'SEC', ref, q['name'], 'sec')
        if not q['rs'] and not fx.get(f'{ref}_DCR_P', 1e-3): fail(f'{core}: with rs=0 and {ref}_DCR_P = 0 the source holds the primary voltage: this circuit cannot reach {q["thd"]:g} %, whatever the core. Give the rs of the datasheet')
        f_ = os.path.join(td, f'spec{i}.net'); inn = 'GEN' if q['rs'] else 'PT'
        test_net(f_, ref, row[1], P, S, q['rs'], q['rl'])
        o = {'--board': None, '--set': '', '--close': '', '--gnd': '0V', '--map': mp, '--models': None, '--load': '', '--in': inn, '--out': 'SEC', '--f': repr(q['f']), '--ppc': str(PPC), '--rs': '0', '--core': 'on',
             '--at': 'PT', '--linearize': '', '--print': '', '--fit': ''}
        per = per_auto(q['f'], 'auto')
        from gmk.ac import elaborate, solve
        k_ = fx.get(f'{ref}_K', 0.99999); fm = fixtures([mp])[0]; free = {**fm, f'{ref}_LM': 1e6 * lm, f'{ref}_K': math.sqrt(max(0.0, 1 - 1e-6 * (1 - k_ * k_)))}      # the same transformer without magnetising current: LM a million times larger, leakage (1 - K^2) LM kept
        g = [abs(solve(elaborate(f_, None, {}, [], {'0V'}, m_)[0], (inn, None), ('SEC', None), [q['f']], {'0V'})[0][0]) for m_ in (fm, free)]; loss = 20 * math.log10(g[1] / g[0])
        if loss > 3: fail(f'{core}: {ref}_LM = {lm:g} H is too small for {q["name"]!r}: without any saturation its magnetising current already takes {loss:.1f} dB of the output at {q["f"]:g} Hz: this transformer does not pass that frequency from that source, so the figure cannot be about it. Check {ref}_LM (H of ONE P winding) and rs')
        for _ in range(5):                                 # above 200 Hz the 30 periods are shorter than LM / rs: double until the magnetising current has settled
            cal = dk_sweep(dk_setup(f_, dict(o, **{'--core': 'off'})), [q['lev']], per, 10, ('PT', None))[0]
            if cal[4]: break
            per *= 2
        if not cal[4]: fail(f'{core}: {q["name"]!r} does not settle in {per} periods without the core; check {ref}_LM and rs')
        def thd(ls, final=False):
            try: S = dk_setup(f_, dict(o, **{'--fit': f'{core}={ls!r}'})); r = dk_sweep(S, [q['lev']], per, 10, ('PT', None), [cal[5]])[0]
            except (OverflowError, ValueError): return math.inf                      # sinh of the core ran away: far past the spec
            if final and (S['model'].stats['fail'] or not r[4]): sys.exit(f'FAIL {core} = {ls:.6g}: {q["name"]!r}: ' + (f'solver: {S["model"].stuck}' if S['model'].stats['fail'] else 'the harmonics have not settled'))
            return thd_pct(r[3]) if math.isfinite(r[1]) else math.inf
        load = f'{q["rl"]:g} ohm' if q['rl'] else 'no load'
        return thd, f'{q["rs"]:g} ohm -> {tp}; {ts} -> {load}; level across the primary, set without the core'

    try:
        thd, txt = circuit(specs[0], 0); want = specs[0]['thd']
        x = math.sqrt(2) * 0.7746 * 10 ** (specs[0]['lev'] / 20) / (2 * math.pi * specs[0]['f']); y = thd(x)      # start: SAT = flux swing of the primary; THD falls as SAT grows
        lo = hi = (x, y); up = y > want
        for _ in range(12):
            if (hi[1] <= want) if up else (lo[1] >= want): break
            if up: lo = hi; hi = (hi[0] * 2, thd(hi[0] * 2))
            elif lo[0] < x / 20: break
            else: hi = lo; lo = (lo[0] / 1.5, thd(lo[0] / 1.5))
        if lo[1] < want or hi[1] > want:
            sys.exit(f'FAIL {core}: this circuit cannot reach {want:g} % ({specs[0]["name"]!r}): even with the core at a twentieth of the flux swing it gives {lo[1]:.3g} %. A core distorts through the resistance that feeds it: '
                     f'check rs, {ref}_DCR_P and {ref}_LM = {lm:g} H')
        for _ in range(25):                                # false position on log THD over log SAT (close to a line), bisection when a side is not finite or the step is one-sided
            a, b = (math.log(q_[0]) for q_ in (lo, hi)); m_ = 0.5 * (a + b)
            if math.isfinite(lo[1]) and _ % 3 < 2: m_ = a + (b - a) * min(max(math.log(lo[1] / want) / math.log(lo[1] / hi[1]), 0.02), 0.98)
            x = math.exp(m_); y = thd(x)
            if y >= want: lo = (x, y)
            else: hi = (x, y)
            if abs(y / want - 1) < 2e-3: break
        else: sys.exit(f'FAIL {core}: no value gives {want:g} % (last {y:.4g} % at {x:.6g})')
        thd(x, final=True)
        out = [f'# gmk {VERSION} dk fit --xfmr {ref} | netlist {net} sha256 {sha(net, 8)} | map {opt["--map"]} | {ref} {row[1]}, LM {lm:g} H per P winding, DCR {fx.get(ref + "_DCR_P", 1e-3):g}/{fx.get(ref + "_DCR_S", 1e-3):g} ohm' + (f', HYST {fx[ref + "_HYST"]:g} A' if fx.get(f'{ref}_HYST') else ''),
               f'# test circuit: {txt}', f'fit  : {specs[0]["name"]} -> {y:.4f} % at {core} = {x:.6g}']
        for i, q in enumerate(specs[1:], 1):
            t2, tx2 = circuit(q, i); v = t2(x, final=True); out.append(f'check: {q["thd"]:g} % {q["lev"]:.4g} dBu {q["f"]:g} Hz (rs {q["rs"]:g}) -> {v:.4f} %, {100 * (v / q["thd"] - 1):+.1f} %' + (f' | circuit: {tx2}' if tx2 != txt else ''))
        q = specs[0]; ld_ = f'rl {q["rl"]:g}' if q['rl'] else 'no load'
        note = f'{src}: {q["thd"]:g} % THD {"limit (the real part may saturate later)" if q["limit"] else "point"} at {q["lev"]:.4g} dBu {q["f"]:g} Hz, rs {q["rs"]:g} {ld_}; dk fit --xfmr {ref} --spec {shlex.quote(q["name"])}'
        out += ['row for sync_map.tsv:', f'{core}\t-\t{note}\t{"BOUND" if q["limit"] else "UNVERIFIED"}\t{x:.6g}', f'=> dk fit: {core} = {x:.6g} V.s gives {y:.4f} % for {want:g} %' + (f'. The line is a limit: it does not determine {core}, this is only the smallest value it allows (the real core may distort less); a measured THD does' if q['limit'] else '')]
        text = '\n'.join(out) + '\n'
        if opt['--csv']:
            with open(opt['--csv'], 'w', encoding='utf-8') as fh: fh.write(text)
        print(text, end='')
    finally: shutil.rmtree(td, ignore_errors=True)


FR_EX = '--fr curve.csv --spec "rs=600 rl=6k pri=series sec=parallel"'
FLAT = 0.05                                               # dB: a part that moves the curve less than this is not determined by it


def parse_fr(txt):
    """-> dict(rs, rl, pri, sec, ref, tol): the test circuit of a response graph; ref = 0 dB of the graph, tol = largest error that still counts as this transformer."""
    d = dict(rs=None, rl=None, pri=None, sec=None, ref=1000.0, tol=0.5)
    for t in txt.split():
        k, _, v = t.partition('='); k = k.lower()
        if k not in d or not v: fail(f'--spec {txt!r}: cannot read {t!r}; example: {FR_EX}')
        d[k] = v if k in ('pri', 'sec') else check_sync.si(re.sub(r'(?i)(ohms?|hz|db)$', '', v))
        if d[k] is None or (k not in ('pri', 'sec') and (not math.isfinite(d[k]) or (d[k] < 0 if k == 'rs' else d[k] <= 0))): fail(f'--spec {txt!r}: {k}={v} is not a finite number above 0 (rs may be 0); example: {FR_EX}')
    if d['rs'] is None: fail(f'--spec {txt!r}: no source resistance rs=<ohm>: it sets both ends of the curve; example: {FR_EX}')
    return d


def read_fr(path):
    """`f_hz,db` lines -> sorted [(f, dB)]."""
    if not os.path.isfile(path): fail(f'--fr {path}: no such file')
    pts = []
    with open(path, encoding='utf-8-sig') as fh: lines = fh.readlines()
    for i, l in enumerate(lines, 1):
        c = re.split(r'[,;\t ]+', l.strip())
        if not c[0] or c[0].startswith('#') or (not pts and re.match(r'[A-Za-z]', c[0])): continue
        try: f, d = float(c[0]), float(c[1])
        except (ValueError, IndexError): fail(f'--fr {path} line {i}: expected `f_hz,db`, got {l.strip()!r}')
        if not (math.isfinite(d) and 0 < f < 1e7): fail(f'--fr {path} line {i}: {l.strip()!r} is outside 0-10 MHz or not finite')
        pts.append((f, d))
    pts = sorted(dict(pts).items())
    if len(pts) < 5 or pts[-1][0] < 10 * pts[0][0]: fail(f'--fr {path}: {len(pts)} points; the fit needs 5 or more over at least one decade, with both ends of the graph')
    return pts


def fit_xfmr_fr(net, opt, ref, csvs, specs, src):
    """LM, K and the winding capacitance of REF from the response graphs of its maker, each in the circuit it was measured in; several graphs (other loads) are met by one transformer."""
    import numpy as np
    from scipy.optimize import least_squares
    from gmk.ac import elaborate, solve
    if len(specs) != len(csvs): fail(f'--xfmr {ref}: {len(csvs)} --fr and {len(specs)} --spec; every graph needs the text of its test circuit; example: {FR_EX}')
    if not src: fail(f'--xfmr {ref} needs --src <id of the datasheet in sources/manifest.tsv>: the map row must name where the number comes from')
    qs = [parse_fr(t) for t in specs]; data = [read_fr(c) for c in csvs]; check_map(opt['--map']); row, side = xfmr_row(net, opt, ref)
    for q, pts, csv in zip(qs, data, csvs):
        if not pts[0][0] <= q['ref'] <= pts[-1][0]: fail(f'--fr {csv}: the reference {q["ref"]:g} Hz is outside the curve ({pts[0][0]:g}-{pts[-1][0]:g} Hz); give ref=<Hz>')
    fx = fixtures([p for p in opt['--map'].split(',') if p])[0]; lack = [f'{ref}_{x}' for x in ('DCR_P', 'DCR_S') if f'{ref}_{x}' not in fx]
    if lack: fail(f'{" ".join(lack)} not in the map: the winding resistance is part of the source that LM and the leakage see. Add it from the datasheet or an ohmmeter')
    bad_fx = [k for k in (f'{ref}_{x}' for x in ('DCR_P', 'DCR_S', 'K', 'C', 'HYST')) if k in fx and not math.isfinite(fx[k])]
    if bad_fx: fail(f'{" ".join(bad_fx)} is not a finite number in the map')
    dcr = {f'{ref}_{x}': fx[f'{ref}_{x}'] for x in ('DCR_P', 'DCR_S')}; a, b = (float(v) for v in row[1].split(':')); names = ('LM', 'K', 'C')
    td = tempfile.mkdtemp(prefix='gmk_xffr_')
    try:
        cs = []
        for j, (q, pts, txt) in enumerate(zip(qs, data, specs)):
            P, tp = wire(side('P'), q['pri'], 'PT', ref, txt, 'pri'); S, ts = wire(side('S'), q['sec'], 'SEC', ref, txt, 'sec')
            f_ = os.path.join(td, f'fr{j}.net'); test_net(f_, ref, row[1], P, S, q['rs'], q['rl'])
            lf = np.log([f for f, _ in pts]); d0 = np.array([d for _, d in pts]); y0 = d0 - np.interp(math.log(q['ref']), lf, d0)
            fs = np.unique(np.concatenate([np.geomspace(pts[0][0], pts[-1][0], 60), [f for f, _ in pts] if len(pts) <= 60 else []]))
            cs.append(dict(net=f_, src='GEN' if q['rs'] else 'PT', q=q, fs=fs, y=np.interp(np.log(fs), lf, y0), pts=dict(pts), nP=len(P) if tp.endswith('in series') else 1, nS=len(S) if ts.endswith('in series') else 1,
                           cir=f'{q["rs"]:g} ohm -> {tp}; {ts} -> {q["rl"] and format(q["rl"], "g") + " ohm" or "no load"}'))
        y = np.concatenate([c['y'] for c in cs]); at = np.concatenate([c['fs'] for c in cs])

        def fr(lm, leak, cap):
            out = []
            for c in cs:
                el = elaborate(c['net'], None, {}, [], {'0V'}, {**dcr, f'{ref}_LM': lm, f'{ref}_K': 1 - leak, f'{ref}_C': cap})[0]
                h = 20 * np.log10(np.abs(solve(el, (c['src'], None), ('SEC', None), [*c['fs'], c['q']['ref']], {'0V'})[0]) + 1e-30); out.append(h[:-1] - h[-1])
            return np.concatenate(out)
        c = cs[0]; f1, f2 = at.min(), at.max(); zp = c['q']['rs'] + dcr[f'{ref}_DCR_P'] * c['nP']; t = (b * c['nS'] / (a * c['nP'])) ** 2; zs = min(c['q']['rl'] or math.inf, zp * t)      # start: the curve turns where L and C meet the resistances
        lm0 = zp / (math.pi * f1 * c['nP'] ** 2); x0 = [math.log(lm0), math.log(min(0.1, max(1e-7, zs / (6 * math.pi * f2 * (b * c['nS'] / a) ** 2 * lm0)))), -math.log(6 * math.pi * f2 * zs)]
        null = (1e5, 1e-9, 1e-15); lo = np.log([1e-6, 1e-9, 1e-15]); hi = np.log([1e5, 0.5, 1e-3])

        def best(free):
            """best curve with only the parts `free` (0 LM, 1 leakage, 2 C) in the transformer -> (values, dB)."""
            full = lambda x: [math.exp(x[free.index(i)]) if i in free else null[i] for i in range(3)]
            r = min((least_squares(lambda x: fr(*full(x)) - y, np.clip([x0[i] + (u if i == 1 else v if i == 2 else 0) for i in free], lo[free] + 0.1, hi[free] - 0.1), jac='3-point', diff_step=1e-3, x_scale='jac', ftol=1e-13, xtol=1e-10, gtol=1e-13,
                                   bounds=(lo[free], hi[free])) for u in ((0, -3) if 1 in free else (0,)) for v in ((0, -3) if 2 in free else (0,))), key=lambda r_: r_.cost)
            v = full(r.x); return v, fr(*v)
        big = lambda d: float(np.max(np.abs(d)))
        free = [0, 1, 2]; val, m = best(free); i = int(np.argmax(np.abs(m - y))); worst = big(m - y); tol = max(q['tol'] for q in qs)
        if worst > tol:
            sys.exit(f'FAIL {ref}: no LM, leakage and winding capacitance give {"this curve" if len(cs) == 1 else "these curves"}: the best one is {worst:.2f} dB off at {at[i]:.4g} Hz (limit {tol:g} dB, tol=<dB> in --spec). Check rs, rl, pri=, sec=, ref= against the text above the graph, the points of {", ".join(csvs)}, and the DCR rows')
        off = [i for i in range(3) if big(best([j for j in range(3) if j != i])[1] - m) < FLAT]                        # the curve looks the same without part i
        swap = off[-2:] == [1, 2] and big(best([0])[1] - m) >= FLAT                                                    # either one makes the top end: it is one of them, not both
        if swap: off.remove(1); free = [0, 1]; val, m = best(free); i = int(np.argmax(np.abs(m - y))); worst = big(m - y)

        def edge(k):
            """value of part k (the others absent or ideal) that starts to show: FLAT dB on this curve."""
            base = [val[0], 1e-9, 1e-15]; ref_ = fr(null[0], *base[1:]) if k == 0 else fr(*base); l_, h_ = lo[k], hi[k]
            for _ in range(40):
                x = 0.5 * (l_ + h_); t_ = list(base); t_[k] = math.exp(x)
                if (big(fr(*t_) - ref_) > FLAT) == (k == 0): l_ = x
                else: h_ = x
            return math.exp(h_ if k == 0 else l_)

        def span(k):
            """[low, high] of part k that fit as well: held there, the other parts still bring the curve within FLAT dB of the best one (search up to 100 times each way)."""
            rest = [j for j in free if j != k]; ends = []
            for sg in (-1, 1):
                l_, h_ = 0.0, math.log(100); x = [math.log(val[j]) for j in rest]
                for _ in range(7):
                    s_ = 0.5 * (l_ + h_); full = lambda x_: [math.exp(x_[rest.index(j)]) if j in rest else val[k] * math.exp(sg * s_) if j == k else null[j] for j in range(3)]
                    r = least_squares(lambda x_: fr(*full(x_)) - m, x, diff_step=1e-3, x_scale='jac', bounds=(lo[rest], hi[rest]))
                    if big(r.fun) < FLAT: l_, x = s_, list(r.x)
                    else: h_ = s_
                ends.append(val[k] * math.exp(sg * l_))
            return ends
        rng = {k: span(k) for k in free if k not in off}
        for k in off:
            if not (swap and k == 2): val[k] = edge(k)
    except np.linalg.LinAlgError as e_: sys.exit(f'FAIL {ref}: the test circuit cannot be solved ({e_}); check --spec and the DCR rows')
    finally: shutil.rmtree(td, ignore_errors=True)
    how = f'{src}: response graph{"s" if len(cs) > 1 else ""} ' + ' and '.join(f'{min(c["pts"]):g}-{max(c["pts"]):g} Hz, {c["cir"]}' for c in cs) + f'; dk fit --xfmr {ref} ' + ' '.join(f'--fr {os.path.basename(c_)} --spec {shlex.quote(t_)}' for c_, t_ in zip(csvs, specs)) + f': largest error {worst:.2f} dB'
    show = lambda k, v: f'{1 - v:.9f}' if k == 1 else f'{v:.6g}'; rows = []
    for k, n in enumerate(names):
        if swap and k == 2: continue
        extra = f'the curve only says {("at least", "at least", "at most")[k]} {show(k, val[k])}' if k in off else '{} to {} fit as well'.format(*(f'{v:.3g}' if k != 1 else f'{1 - v:.6f}' for v in (rng[k][::-1] if k == 1 else rng[k])))
        rows.append(f'{ref}_{n}\t-\t{how}; {extra}\t{"BOUND" if k in off else "UNVERIFIED"}\t{show(k, val[k])}')
    out = [f'# gmk {VERSION} dk fit --xfmr {ref} --fr | netlist {net} sha256 {sha(net, 8)} | {ref} {row[1]}, DCR {dcr[ref + "_DCR_P"]:g}/{dcr[ref + "_DCR_S"]:g} ohm']; n0 = 0
    for c, csv in zip(cs, csvs):
        e = slice(n0, n0 + len(c['fs'])); n0 = e.stop
        out += [f'# curve {csv} sha256 {sha(csv, 8)} ({len(c["pts"])} points): {c["cir"]}, 0 dB at {c["q"]["ref"]:g} Hz, largest error {big(m[e] - c["y"]):.2f} dB', 'f_hz,graph_db,model_db,error_db']
        out += [f'{f:.5g},{g:+.3f},{h:+.3f},{h - g:+.3f}' for f, g, h in zip(c['fs'], c['y'], m[e]) if len(c['pts']) > 60 or f in c['pts']]
    out += ['rows for sync_map.tsv (LM: H of ONE P winding; C: F across EACH S winding):'] + rows
    if swap: out.append(f'# {ref}_C: leakage or winding capacitance alone gives this top end within {FLAT} dB; it is put in the leakage. A second --fr/--spec with another load tells them apart')
    weak = [f'{ref}_{names[k]}' for k, (l_, h_) in rng.items() if h_ / l_ > 3]
    if weak: out.append(f'WARN {" and ".join(weak)}: this graph fixes the product better than each value (see the rows), so another source or load can give another top end. Add a graph with another load (--fr/--spec again) or the self-resonance the maker or a builder measured')
    if off and not (swap and off == [2]): out.append(f'# BOUND: the curve stays within {FLAT} dB for every value on that side; `check` wants the bound named in DECISIONS.md at --release')
    out.append(f'=> dk fit: {ref} follows the graph{"s" if len(cs) > 1 else ""} within {worst:.2f} dB, {at.min():.4g}-{at.max():.4g} Hz (largest error at {at[i]:.4g} Hz)')
    text = '\n'.join(out) + '\n'
    if opt['--csv']:
        with open(opt['--csv'], 'w', encoding='utf-8') as fh: fh.write(text)
    print(text, end='')
