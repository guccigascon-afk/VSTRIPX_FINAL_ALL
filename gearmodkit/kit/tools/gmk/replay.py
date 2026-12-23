"""gmk.replay (0.16.3): re-run the `# cmd` line of an evidence file and compare the numbers.
Evidence is text an agent wrote; replay recomputes it from netlist + source, so a forged or stale number shows as DRIFT.
Only `python3 -I <kit>/gmk.py <audit-4b|audit-diff|dk verify-cpp|ear ...>` is executed (the path is replaced by THIS kit's gmk.py);
anything else in a `# cmd` line is refused, never run."""
import os, re, shlex, subprocess, sys
from gmk.core import GMK, EXIT_TOOL_ERROR, usage_exit

ALLOWED = (('audit-4b',), ('audit-diff',), ('dk', 'verify-cpp'), ('ear',))
NUM = re.compile(r'[-+]?\d+(?:\.\d+)?')
HEXISH = re.compile(r'\b[0-9a-f]{8,}\b')


def _skel(l):
    return NUM.sub('#', HEXISH.sub('H', l.strip().replace('GHI (ABX nếu cần', 'GHI (xem os-pick')))     # evidence before 23/12 has the old label of the same verdict


def compare(old, new, tol=0.2):
    """Every non-# line of `old` must have a line in `new` with the same text skeleton (verdict words included) whose numbers differ <= tol.
    Extra lines in `new` (newer tool diagnostics) are fine. Returns (list of drift messages, n_lines_compared)."""
    olds = [l for l in old.splitlines() if l.strip() and not l.lstrip().startswith('#')]
    news = [l for l in new.splitlines() if l.strip() and not l.lstrip().startswith('#')]
    used, drift, n = set(), [], 0
    for lo in olds:
        so = _skel(lo); hit = None; best = None
        for j, ln in enumerate(news):
            if j in used or _skel(ln) != so: continue
            no, nn = [float(x) for x in NUM.findall(lo)], [float(x) for x in NUM.findall(ln)]
            if len(no) != len(nn): continue
            d = max([abs(a - b) for a, b in zip(no, nn)] or [0.0])
            if best is None or d < best[0]: best = (d, j)
            if d <= tol: hit = j; break
        n += 1
        if hit is None:
            drift.append(f'DRIFT {lo.strip()[:110]}  ' + (f'(closest differs by {best[0]:.3g} > tol {tol:g})' if best else '(no line with this text in the re-run)'))
        else: used.add(hit)
    return drift, n


def cmd_replay(a):
    """gmk.py replay <evidence.txt> [--tol 0.2] [--timeout S]   (run from the Project root; one evidence file per call)
    rc 0 = MATCH, 1 = DRIFT / refused, 2 = usage."""
    tol = 0.2; to = 3600
    for k in ('--tol', '--timeout'):
        if k in a:
            i = a.index(k)
            try: v = float(a[i + 1])
            except (IndexError, ValueError): usage_exit(cmd_replay.__doc__)
            if k == '--tol': tol = v
            else: to = v
            del a[i:i + 2]
    if len(a) != 1: usage_exit(cmd_replay.__doc__)
    old = open(a[0], encoding='utf8', errors='replace').read()
    m = re.search(r'^# cmd[^:\n]*:\s*(.+)$', old, re.M)
    if not m: print(f'FAIL replay {a[0]}: no `# cmd` line (evidence cannot be re-run)'); sys.exit(1)
    try: argv = shlex.split(m.group(1))
    except ValueError as e: print(f'FAIL replay: unparsable # cmd ({e})'); sys.exit(1)
    if len(argv) < 4 or argv[0] != 'python3' or argv[1] != '-I' or os.path.basename(argv[2]) != 'gmk.py' or not any(tuple(argv[3:3 + len(k)]) == k for k in ALLOWED):
        print(f'FAIL replay {a[0]}: refused to run (only python3 -I <kit>/gmk.py {{audit-4b|audit-diff|dk verify-cpp|ear}} is allowed): {m.group(1)[:120]}'); sys.exit(1)
    argv[2] = GMK
    try: r = subprocess.run([sys.executable] + argv[1:], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=to)
    except subprocess.TimeoutExpired: print(f'FAIL replay {a[0]}: timeout {to:g}s'); sys.exit(1)
    if r.returncode != 0 and not (r.stdout or '').strip():
        err_lines = [l.strip() for l in r.stderr.splitlines() if l.strip()]
        last_err = err_lines[-1] if err_lines else '(no output)'
        print(f'FAIL replay {a[0]}: command failed (rc {r.returncode}): {last_err}')
        sys.exit(1)
    drift, n = compare(old, r.stdout, tol)
    for d in drift: print(d)
    if drift: print(f'=> DRIFT ({len(drift)}/{n} lines) {a[0]}  (re-run rc {r.returncode})'); sys.exit(1)
    print(f'=> MATCH ({n} lines, tol {tol:g}) {a[0]}  (re-run rc {r.returncode})')
