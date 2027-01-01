"""gmk.inputs — validate command-line values early: ONE line `FAIL <which flag, why, a correct example>`, rc 2, never a traceback or a silent default.
Shared by ac / ear / audit-4b / spice thd / dk (0.16.32, group D: dirty CLI input)."""
import math, re, sys

MAX_FREQ_POINTS = 5000      # --f f0:f1:N (a 1e8-point sweep ran for minutes)
MAX_LEVELS = 64             # --levels a,b,c

def fail(msg):
    print('FAIL ' + msg, file=sys.stderr)
    sys.exit(2)

def take_opts(a, opt):
    """Move `--flag value` pairs of `opt` out of the list `a` (in place). A flag with no value after it FAILs (was IndexError)."""
    for k in opt:
        if k in a:
            i = a.index(k)
            if i + 1 >= len(a): fail(f'{k} needs a value, e.g. {k} <value> (the command line ends after {k})')
            opt[k] = a[i + 1]; del a[i:i + 2]

def num(txt, flag, example, lo=None, hi=None, positive=False, integer=False):
    """float (or int) of a finite number; flag and example go into the message."""
    ex = example if example.startswith('--') else f'{flag} {example}'
    try:
        v = int(str(txt).strip()) if integer else float(str(txt).strip())
    except (TypeError, ValueError):
        fail(f'{flag} {txt!r} is not a number; example: {ex}')
    if not math.isfinite(v): fail(f'{flag} {txt!r} must be a finite number (no nan/inf); example: {ex}')
    if positive and v <= 0: fail(f'{flag} {txt!r} must be > 0; example: {ex}')
    if lo is not None and v < lo: fail(f'{flag} {txt!r} must be >= {lo:g}; example: {ex}')
    if hi is not None and v > hi: fail(f'{flag} {txt!r} must be <= {hi:g}; example: {ex}')
    return v

def table_vin(spec):
    """--table-vin V | V,S2=A,S4=B | S2=A (P1): (common vin or None, {stage index 1.. : vin}). Stage as S2 or 2. Anything else FAILs with ONE line."""
    ex = '--table-vin 0.8,S2=2.4'
    common = None; per = {}
    for tok in str(spec).split(','):
        tok = tok.strip()
        if not tok: fail(f'--table-vin {spec!r} has an empty item; example: {ex}')
        key, eq, val = tok.partition('=')
        try: v = float(val if eq else key)
        except ValueError: fail(f'--table-vin item {tok!r}: {(val if eq else key)!r} is not a number; example: {ex}')
        if not math.isfinite(v) or v <= 0: fail(f'--table-vin item {tok!r}: the vin must be a finite number > 0 (V); example: {ex}')
        if not eq:
            if common is not None: fail(f'--table-vin {spec!r}: more than one common value (give it once, then S<n>=<vin> items); example: {ex}')
            common = v; continue
        m = re.fullmatch(r'[Ss]?([0-9]+)', key.strip())
        if not m or int(m.group(1)) < 1: fail(f'--table-vin item {tok!r}: stage {key!r} is not a stage name (S1, S2, ... as `dk partition` prints them, or 1, 2, ...); example: {ex}')
        i = int(m.group(1))
        if i in per: fail(f'--table-vin {spec!r}: stage S{i} given twice; example: {ex}')
        per[i] = v
    return common, per

def levels(txt, flag='--levels', example='-20,0,10'):
    """Comma list of finite dBu levels, 1..MAX_LEVELS of them. An empty list FAILs (it used to fall back to a default silently)."""
    parts = [x.strip() for x in str(txt).split(',') if x.strip()]
    if not parts: fail(f'{flag} is empty; give at least one level in dBu, e.g. {flag} {example}')
    if len(parts) > MAX_LEVELS: fail(f'{flag} has {len(parts)} levels; at most {MAX_LEVELS} (each one is a full simulation); e.g. {flag} {example}')
    return [num(x, flag, example, lo=-200, hi=200) for x in parts]

def freq_range(txt, flag='--f', example='10:40000:240'):
    """`f0:f1:N` -> (f0, f1, N). f0, f1 > 0, f1 >= f0, 1 <= N <= MAX_FREQ_POINTS."""
    p = str(txt).split(':')
    if len(p) != 3: fail(f'{flag} {txt!r} must be f0:f1:N (Hz, Hz, points); example: {flag} {example}')
    f0 = num(p[0], flag, example); f1 = num(p[1], flag, example)
    if f0 <= 0: fail(f'{flag} {txt!r}: f0 > 0 required (Hz; a log sweep cannot start at 0); example: {flag} {example}')
    if f1 <= 0: fail(f'{flag} {txt!r}: f1 > 0 required (Hz); example: {flag} {example}')
    if not re.fullmatch(r'[0-9]+', p[2].strip()): fail(f'{flag} {txt!r}: N {p[2]!r} must be a whole number >= 1; example: {flag} {example}')
    n = int(p[2])
    if n < 1: fail(f'{flag} {txt!r}: N must be >= 1; example: {flag} {example}')
    if n > MAX_FREQ_POINTS: fail(f'{flag} {txt!r}: N {n} is more than {MAX_FREQ_POINTS} points; example: {flag} {example}')
    if f1 < f0: fail(f'{flag} {txt!r}: f1 must be >= f0 (sweep goes up); example: {flag} {example}')
    return f0, f1, n

def parse_sets(txt, flag='--set'):
    """`A=1,B=HI` -> dict. A token without `=` or with an empty name FAILs (was ValueError)."""
    out = {}
    for kv in str(txt or '').split(','):
        if not kv.strip(): continue
        k, eq, v = kv.partition('=')
        if not eq or not k.strip() or not v.strip(): fail(f'{flag} entry {kv!r} must be NAME=VALUE; example: {flag} P1=0.5,SW1=HI')
        out[k.strip()] = v.strip()
    return out

def check_map(paths):
    """--map FILE[,FILE]: each file must exist, be UTF-8 text and have >= 1 row; a row needs >= 4 tab-separated columns
    (NAME, netlist ref or `-`, source, status) and a `-` row (a fixture constant) also column 5 = the value.
    `ac`/`spice`/`dk` used to skip a short row without a word and run on defaults (16.6 dB became 19.7 dB)."""
    for p in [x for x in str(paths or '').split(',') if x]:
        try:
            with open(p, encoding='utf-8') as _f:
                text = _f.read()
        except FileNotFoundError: fail(f'--map {p}: file not found; give the sync_map.tsv of the project, e.g. --map sync_map.tsv')
        except (UnicodeDecodeError, OSError) as e: fail(f'--map {p}: not readable UTF-8 text ({type(e).__name__}); save the file as UTF-8 TSV')
        rows = [(n, l.split('\t')) for n, l in enumerate(text.splitlines(), 1) if l.strip() and not l.lstrip().startswith('#')]
        if not rows: fail(f'--map {p}: no data rows (empty file or only comments); each row: NAME<TAB>-<TAB>source<TAB>status<TAB>value')
        for n, c in rows:
            if len(c) < 4 or not c[0].strip() or (c[1].strip() == '-' and (len(c) < 5 or not c[4].strip())):
                fail(f'--map {p} line {n}: {len(c)} tab-separated column(s) for {c[0].strip()!r}; need NAME<TAB>-<TAB>source<TAB>status<TAB>value (TABs, not spaces)')
