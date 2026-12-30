#!/usr/bin/env python3
"""python3 -I tools/gmk/dk/sensitivity.py <net> --models lib --in A[,B] --out C[,D] [--map m] [--board B] [--set ..] [--close ..] [--gnd GND,0V] [--load ..] [--rs R] [--temp C] [--core on|off]
       [--levels -20,0,10] [--f 1000] [--per auto] [--ana 10] [--ppc auto] [--limit -60] [--json]
Which nonlinear parts does the output need? Each transistor, diode, tube, op-amp .. is replaced by its small-signal model at the DC operating point (`--linearize`), one at a time; the difference
to the full circuit, rms over rms of the signal, is its figure in dB (worst of the levels). Then the parts under --limit are put together, least needed first, and every set is measured as a set.
It also says in which NV bucket of the C++ runtime the circuit lands before and after: 8 ports cost much less than 9.
A quick look (one sine, no oversampling, no plugin): it chooses what to try. `os-pick` decides what ships, with music and the masking threshold. Transformer cores always stay.
A circuit that needs more than 1.5 s to react: give --per. Exit 0 = measured; 1 = no result (the full circuit cannot be set up, solved or does not settle); 2 = bad option."""
import fnmatch, json, math, os, sys

if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))      # -I drops the script dir

from gmk.core import json_schema_v1, sha, usage_exit
from gmk.dk.common import per_auto
from gmk.dk.setup import dk_setup
from gmk.inputs import fail, levels as parse_levels, num, parse_sets, take_opts

EDGES = (0, 8, 16, 20, 32)      # last port count of each class in templates/dk_rt (tests/test_dk_sensitivity.py compares them)
BUCKETS = ('linear, no Newton', '1..8 ports, stride 8', '9..16 ports, stride 16', '17..20 ports, own kernel', 'over 20 ports, generic code', 'over 32 ports, generic code without the active set')
FLOOR_DB = -300.0
PORT_DRIFT = 0.01      # V: the mean voltage on a part may move by this between the middle and the end of the run; a junction triples its current in 0.03 V
DEFAULTS = {'--board': None, '--set': '', '--close': '', '--gnd': 'GND,0V', '--map': '', '--models': None, '--load': '', '--in': None, '--out': None, '--rs': '0', '--temp': '27', '--core': 'on', '--fit': '',
            '--opamp': '', '--linearize': '', '--levels': '-20,0,10', '--f': '1000', '--per': 'auto', '--ana': '10', '--ppc': 'auto', '--limit': '-60'}


def bucket(nv):
    """-> (class number, text) of a model with nv nonlinear ports."""
    if not isinstance(nv, int) or nv < 0: raise ValueError(f'port count {nv!r}')
    k = sum(nv > e for e in EDGES); return k, BUCKETS[k]


def residual_db(full, other, n):
    """20 log10 of rms(other - full) / rms(full without its DC), the worse of the last two windows of n samples. ValueError when there is nothing to compare."""
    import numpy as np
    full, other = np.asarray(full, dtype=float), np.asarray(other, dtype=float)
    if len(full) != len(other) or len(full) < 2 * n or n < 1: raise ValueError('signals of unequal length or shorter than two windows')
    a, b = full[-2 * n:].reshape(2, n), other[-2 * n:].reshape(2, n)
    if not (np.isfinite(full).all() and np.isfinite(other).all()): raise ValueError('NaN or inf in the output')
    ref = a.std(axis=1)
    if not (ref > 1e-9 * max(1.0, float(np.abs(a).max()))).all(): raise ValueError('no signal at --out')
    e = float((np.sqrt(np.mean((b - a) ** 2, axis=1)) / ref).max())
    if not math.isfinite(e): raise ValueError('the difference is not a number')
    return max(20 * math.log10(e), FLOOR_DB) if e > 0 else FLOOR_DB


def _record(M):
    """-> list that gets the port voltages of every sample while M runs."""
    V = []
    def keep(fn):
        def f(*a, **k):
            r = fn(*a, **k); del V[M.stats['samples']:]; V.append(r[0]); return r
        return f
    M.newton, M.source_step = keep(M.newton), keep(M.source_step); return V


def render(net, opt, lin, amps, watch=None):
    """The circuit with the parts `lin` linearised -> ([output per amplitude], ports left, {ref: ports}). ValueError when the solver gives no result.
    watch: a list that gets, per amplitude, ([ref of every port], voltages [sample, port])."""
    import numpy as np, dk_engine as dk
    ys = []
    for A in amps:                                            # a model per run: a core with hysteresis keeps its flux
        S = dk_setup(net, {**opt, '--linearize': ','.join(lin)}); M = S['model']
        if S['unsup']: raise ValueError('not modelled in dk: ' + ', '.join(S['unsup']))
        if watch is not None: watch.append(([d['ref'] for d in S['devs'] for _ in range(dk.n_ports(d))], _record(M)))
        n = int(per_auto(S['f'], opt['--per'] if opt['--per'] == 'auto' else int(opt['--per']))) * S['ppc']
        y = np.asarray(M.run(A * np.sin(2 * math.pi * np.arange(n) / S['ppc'])), dtype=float)
        if not M.dc_ok: raise ValueError('no DC operating point')
        if M.stats['fail']: raise ValueError(f'{M.stats["fail"]} sample(s) not solved')
        ys.append(y)
    ports = {}
    for d in S['devs']: k = ('CORE ' if d['kind'] == 'CORE' else '') + d['ref']; ports[k] = ports.get(k, 0) + dk.n_ports(d)
    return ys, sum(ports.values()), ports


def measure(net, opt):
    """-> dict: ports and bucket of the full circuit, every part with its figure (least needed first, one that does not solve last), the largest set found under --limit and what is left with it.
    --per auto: short runs, held against one of 1.5 s; when the circuit does something else by then (a detector, an auto-bias) everything is measured on runs of 1.5 s."""
    import numpy as np
    lev = parse_levels(opt['--levels'], '--levels', '-20,0,10'); lim = num(opt['--limit'], '--limit', '-60', hi=0); f = num(opt['--f'], '--f', '1000', positive=True)
    ana = num(opt['--ana'], '--ana', '10', lo=1, integer=True); ppc = max(256, math.ceil(48000 / f)) if opt['--ppc'] == 'auto' else num(opt['--ppc'], '--ppc', '256', lo=16, integer=True)
    auto = opt['--per'] == 'auto'; per = max(per_auto(f, 'auto'), 2 * ana) if auto else num(opt['--per'], '--per', '30', lo=1, integer=True)
    if per < 2 * ana: fail(f'--per {per} is too short: two windows of --ana {ana} periods are compared')
    parse_sets(opt['--set']); num(opt['--rs'], '--rs', '150', lo=0)
    if opt['--core'] not in ('on', 'off'): fail(f'--core {opt["--core"]!r} is neither on nor off')
    gnd = {x.strip() for x in opt['--gnd'].split(',')}; opt = dict(opt)
    for k in ('--in', '--out'):                               # a ground leg is no node of dk
        opt[k] = ','.join(x.strip() for x in opt[k].split(',') if x.strip() and x.strip() not in gnd)
        if not opt[k]: fail(f'{k} names only ground')
    amps = [math.sqrt(2) * 0.7745966692414834 * 10 ** (x / 20) for x in lev]; given = [x.strip() for x in opt['--linearize'].split(',') if x.strip()]

    names = {d['ref'] for d in dk_setup(net, {**opt, '--linearize': '', '--ppc': str(ppc)})['devs'] if d['kind'] != 'CORE'}      # a typo is told before the long runs
    for g in given:
        if not any(fnmatch.fnmatchcase(r, g) for r in names): fail(f'--linearize {g}: no such nonlinear part (there are: {", ".join(sorted(names)) or "none"})')
    if not names: sys.exit('FAIL dk sensitivity: no nonlinear part in the circuit: nothing to measure')

    def full_run(per, ppc, watch=None):
        try:
            ys, nv, ports = render(net, {**opt, '--per': str(per), '--ppc': str(ppc)}, [], amps, *([] if watch is None else [watch]))
            for y in ys: residual_db(y, y, ana * ppc)
            return ys, nv, ports
        except ValueError as e: sys.exit(f'FAIL dk sensitivity: the full circuit: {e}')

    def moved(y, at, ppc):                                    # dB between the signal of the last --ana periods and of those that end at period `at`
        n = ana * ppc; a, b = y[-n:], y[(at - ana) * ppc:at * ppc]; return residual_db([*(a - a.mean())] * 2, [*(b - b.mean())] * 2, n)

    long = (max(per, math.ceil(1.5 * f)), 32 if opt['--ppc'] == 'auto' and per * ppc < 48000 else ppc) if auto else (per, ppc); volts = []; full_l, nv, ports = full_run(*long, volts)
    half = long[0] - long[0] // 2 if long[0] >= 4 * ana else long[0] - ana; hint = f'give a longer --per, e.g. --per {4 * long[0]} --ppc 32'
    drift = max(moved(y, half, long[1]) for y in full_l)
    if drift > lim: sys.exit(f'FAIL dk sensitivity: the full circuit is not settled after {long[0] / f:g} s (it still moves by {drift:.0f} dB): {hint}')
    for names_, V in volts:
        V = np.asarray(V); d = np.abs(V[-ana * long[1]:].mean(axis=0) - V[(half - ana) * long[1]:half * long[1]].mean(axis=0)); k = int(d.argmax())
        if d[k] > PORT_DRIFT: sys.exit(f'FAIL dk sensitivity: {names_[k]} is not settled after {long[0] / f:g} s (its voltage still moves by {d[k] * 1000:.0f} mV), it may switch later: {hint}')
    refs = [k for k in ports if not k.startswith('CORE ')]; core = {k[5:]: v for k, v in ports.items() if k.startswith('CORE ')}
    already = [r for r in refs if any(fnmatch.fnmatchcase(r, g) for g in given)]; todo = [r for r in refs if r not in already]
    if not todo: sys.exit('FAIL dk sensitivity: no nonlinear part beside those in --linearize: nothing to measure')

    def figures(parts, at, full):                             # dB per level against the full circuit and the ports left; None: no result, which is never "not needed"
        try: ys, left, _ = render(net, {**opt, '--per': str(at[0]), '--ppc': str(at[1])}, already + parts, amps); return [residual_db(a, b, ana * at[1]) for a, b in zip(full, ys)], left
        except ValueError: return None, None

    def search(at, full):
        base = figures([], at, full)[0] if already else None; out = []
        for i, r in enumerate(todo):
            print(f'{i + 1}/{len(todo)} {r}', file=sys.stderr, flush=True)
            db, _ = figures([r], at, full); out.append(dict(ref=r, ports=ports[r], db=db, worst_db=max(db) if db else None))
        out.sort(key=lambda p: (p['worst_db'] is None, p['worst_db'] or 0.0)); good = [p['ref'] for p in out if p['worst_db'] is not None and p['worst_db'] <= lim]; best = ([], None, nv)

        def fits(parts):
            nonlocal best
            db, m = figures(parts, at, full)
            if not db or max(db) > lim: return False
            best = (already + parts, max(db), m); return True
        lo, hi = 0, len(good)                                 # longest run of the least needed that fits (all of them is tried first), then the rest one by one
        while lo < hi:
            mid = hi if hi == len(good) else (lo + hi + 1) // 2
            if fits(good[:mid]): lo = mid
            else: hi = mid - 1
        for r in good[lo + 1:]: fits(best[0][len(already):] + [r])
        return base, out, *best

    short = (per, ppc); used = long
    if short[0] < long[0] and max(moved(y, per, long[1]) for y in full_l) <= lim:
        res = search(short, full_run(*short)[0]); used = short
        if res[2]:
            db, _ = figures(res[2][len(already):], long, full_l)      # the set found must still fit after 1.5 s
            if not db or max(db) > lim: used = long
            else: res = (*res[:3], max(res[3], *db), res[4])
    if used == long: res = search(long, full_l)
    base, out, keep, joint, left = res
    return dict(net=net, net_sha=sha(net, 8), models=opt['--models'], levels=lev, f=f, limit_db=lim, seconds=used[0] / f, checked_seconds=long[0] / f, already=already, already_db=max(base) if base else None, nv=nv, bucket=bucket(nv)[1],
                core=sorted(core), core_ports=sum(core.values()), parts=out, linearize=keep, joint_db=joint, nv_after=left, bucket_after=bucket(left)[1])


def report(r):
    """-> text lines of a measure() result."""
    w = max(6, *(len(p['ref']) for p in r['parts']))
    L = [f'# dk sensitivity {r["net"]} sha256 {r["net_sha"]} | {r["f"]:g} Hz | runs of {r["seconds"]:g} s | difference to the full circuit in dB, limit {r["limit_db"]:g}',
         f'full circuit: {r["nv"]} ports ({r["bucket"]})' + (f', of them {r["core_ports"]} in transformer cores ({", ".join(r["core"])}), which stay' if r['core'] else ''),
         f'{"part":{w}s} ports ' + ' '.join(f'{x:+8g}' for x in r['levels']) + '  dBu']
    if r['already']: L.insert(2, f'{",".join(r["already"])} alone (from --linearize, in every line below): ' + ('NOT SOLVED' if r['already_db'] is None else f'{r["already_db"]:.1f} dB'))
    L += [f'{p["ref"]:{w}s} {p["ports"]:5d} ' + (' '.join(f'{x:8.1f}' for x in p['db']) if p['db'] else 'NOT SOLVED without its curve: keep it') for p in r['parts']]
    L += [f'a part that wakes up later than {r["checked_seconds"]:g} s (detector, auto-bias) is not seen: --per']
    if not r['linearize']: return L + ['=> ' + ('nothing more fits under this limit' if r['already'] else 'every part is needed at this limit')]
    a, b = bucket(r['nv'])[0], bucket(r['nv_after'])[0]
    return L + [f'=> try --linearize {",".join(r["linearize"])}: together {r["joint_db"]:.1f} dB, {r["nv"]} -> {r["nv_after"]} ports, ' + (f'{r["bucket"]} -> {r["bucket_after"]}' if a != b else f'same stride class ({r["bucket"]})'),
                '   one sine only: give it to `gmk.py os-pick --linearize ..`, which decides with music. `dk emit` may fold equal parts and end with fewer ports.']


def main(a):
    a = list(a); js = '--json' in a; a = [x for x in a if x != '--json']; opt = dict(DEFAULTS)
    if '--help' in a or '-h' in a: print(__doc__); return
    take_opts(a, opt)
    if len(a) != 1 or a[0].startswith('--') or not opt['--in'] or not opt['--out'] or not opt['--models']: usage_exit(__doc__)
    for p in (a[0], opt['--models']):
        if not os.path.isfile(p): fail(f'no such file: {p}')
    r = measure(a[0], opt)
    print(json.dumps(json_schema_v1('dk-sensitivity', True, status='MEASURED', **r), allow_nan=False) if js else '\n'.join(report(r)))


if __name__ == '__main__': main(sys.argv[1:])
