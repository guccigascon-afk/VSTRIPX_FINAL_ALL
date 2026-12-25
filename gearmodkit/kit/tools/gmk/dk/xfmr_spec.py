"""gmk.dk.xfmr_spec — `dk fit <net> --xfmr T1 --spec "1% 0dBu 30Hz rs=600 rl=10k"`: <REF>_SAT from the distortion line of a transformer datasheet.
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
    m = take(r'(<=?)?\s*(\d*\.?\d+)\s*%', 'THD in %'); d['limit'], d['thd'] = bool(m[1]), float(m[2])
    m = take(r'([-+]?\d*\.?\d+)\s*dB(u|m)\b(?:\s*[@/]\s*(\d*\.?\d+k?)(?:\s*ohms?)?)?', 'level in dBu or dBm'); d['lev'] = float(m[1])
    if m[2].lower() == 'm':
        ohm = check_sync.si(m[3]) if m[3] else None
        if not ohm: fail(f'--spec {txt!r}: dBm needs its ohms, e.g. 0dBm@600')
        d['lev'] += 10 * math.log10(ohm / 600)
    m = take(r'(?<![\w.])(\d*\.?\d+)\s*(k?)Hz\b', 'frequency in Hz'); d['f'] = float(m[1]) * (1000 if m[2] else 1)
    for k in ('rs', 'rl'):
        m = take(rf'\b{k}\s*=\s*(\S+)', 'source resistance rs=<ohm> (it sets how much of the core current is heard)', k == 'rs')
        if m:
            d[k] = check_sync.si(re.sub(r'(?i)ohms?$', '', m[1]))
            if d[k] is None or d[k] < 0 or (k == 'rl' and not d[k]): fail(f'--spec {txt!r}: {k}={m[1]} is not a resistance; example: {EX}')
    for k in ('pri', 'sec'):
        m = take(rf'\b{k}\s*=\s*(\w+)', '', False)
        if m: d[k] = m[1]
    if s.strip(): fail(f'--spec {txt!r}: cannot read {s.strip()!r}; example: {EX}')
    if d['thd'] <= 0 or d['f'] <= 0: fail(f'--spec {txt!r}: THD and frequency must be > 0; example: {EX}')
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


def fit_xfmr(net, opt, ref, specs, src):
    if not specs: fail(f'--xfmr {ref} needs the datasheet line; example: {EX}')
    if not src: fail(f'--xfmr {ref} needs --src <id of the datasheet in sources/manifest.tsv>: the map row must name where the number comes from')
    specs = [parse_spec(s) for s in specs]; check_map(opt['--map'])
    rows, err = audit_netlist.read(net)
    if err: sys.exit('FAIL netlist structure: ' + err[0])
    row = next((v for (b, r), v in rows.items() if r == ref and (not opt['--board'] or b in (opt['--board'], None))), None)
    if not row or row[0] != 'XFMR':
        fail(f'{ref} is not a transformer (type XFMR) of {net}; it has: {", ".join(sorted(r for (_, r), v in rows.items() if v[0] == "XFMR")) or "none"}')
    fx = fixtures([p for p in opt['--map'].split(',') if p])[0]; lm = fx.get(f'{ref}_LM')
    if not lm: fail(f'{ref}_LM is not in the map: the core current is LM and {ref}_SAT together, so there is nothing to fit against. Add {ref}_LM (H of one P winding), {ref}_DCR_P, {ref}_DCR_S from the datasheet')
    w = {}
    for p, n in row[2].items():
        k, _, end = p.rpartition('_'); w.setdefault(k, {})[end] = n
    side = lambda c: {k: (e.get('TOP'), e.get('BOTTOM')) for k, e in w.items() if k.startswith('P') == (c == 'P')}
    td = tempfile.mkdtemp(prefix='gmk_xfspec_'); core = f'{ref}_SAT'
    mp = os.path.join(td, 'map.tsv')
    with open(mp, 'w', encoding='utf-8') as fh: fh.writelines(f'{k}\t-\tmap of the project\t-\t{fx[k]!r}\n' for k in fx if k in {f'{ref}_{x}' for x in ('LM', 'DCR_P', 'DCR_S', 'K', 'HYST')})

    def circuit(q, i):
        """test circuit of spec q -> (thd(LS), text of the circuit)."""
        P, tp = wire(side('P'), q['pri'], 'PT', ref, q['name'], 'pri'); S, ts = wire(side('S'), q['sec'], 'SEC', ref, q['name'], 'sec')
        if not q['rs'] and not fx.get(f'{ref}_DCR_P', 1e-3): fail(f'{core}: with rs=0 and {ref}_DCR_P = 0 the source holds the primary voltage: this circuit cannot reach {q["thd"]:g} %, whatever the core. Give the rs of the datasheet')
        f_ = os.path.join(td, f'spec{i}.net'); inn = 'GEN' if q['rs'] else 'PT'
        with open(f_, 'w', encoding='utf-8') as fh:
            fh.write('.section MAIN 1\n' + (f'RS R {q["rs"]:g} 1=GEN 2=PT\n' if q['rs'] else '') + f'{ref} XFMR {row[1]} ' + ' '.join(f'{k}_TOP={a} {k}_BOTTOM={b}' for k, (a, b) in {**P, **S}.items())
                     + f'\nRLX R {q["rl"] or 1e9:g} 1=SEC 2=0V\n' + ''.join(f'RO{k} R 1e9 1={a} 2=0V\n' for k, (a, _) in {**P, **S}.items() if a == f'{k}a'))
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
        out += ['row for sync_map.tsv:', f'{core}\t-\t{note}\tUNVERIFIED\t{x:.6g}', f'=> dk fit: {core} = {x:.6g} V.s gives {y:.4f} % for {want:g} %' + (f'. The line is a limit: it does not determine {core}, this is only the smallest value it allows (the real core may distort less); a measured THD does' if q['limit'] else '')]
        text = '\n'.join(out) + '\n'
        if opt['--csv']: open(opt['--csv'], 'w', encoding='utf-8').write(text)
        print(text, end='')
    finally: shutil.rmtree(td, ignore_errors=True)
