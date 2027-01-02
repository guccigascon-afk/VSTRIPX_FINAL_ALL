#!/usr/bin/env python3
"""audit_netlist.py — structural audit of any netlist, golden or modded (Gear Mod Kit, version in ../VERSION).

usage: python3 audit_netlist.py <netlist.net> [--golden <base.net> [--report REPORT.md ...]]

FAIL (exit 1): duplicate ref on a board, duplicate pin on a ref, row without pins, pin without net,
floating net (one connected pin), unreadable component value (same parser as check_sync.py).
--golden: lists refs added / removed / changed (value or pins) against the base: the golden netlist, or the
previous approved version. Every other row is identical, so the unmodded part still matches the schematic.
--report (repeatable, one per block since the base): reads the Ref column of the "## Thay đổi" table.
FAIL when a ref differs from the base but is in no report (undocumented mod), or a report lists a ref that
does not differ (stale row). Ref cells: `R3`, `R3, R4`, `R3/R4`, `C26–C28`, `METER.P1`, `TP_VPLUS` (ref without
number, no range); `P3` covers P3A/P3B.
Pin net "-" = open throw, "?..." = unshown in schematic; neither counts as a connection.
"""
import hashlib, os, re, sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_sync

def read(path):
    rows, err, cur = {}, [], None
    try:
        with open(path, encoding='utf8') as fh: text = fh.read()
    except FileNotFoundError: return rows, [f'netlist {path}: file not found']
    except (UnicodeDecodeError, OSError) as e: return rows, [f'netlist {path}: not readable UTF-8 text ({type(e).__name__}); re-save it as UTF-8']
    if '\x00' in text: return rows, [f'netlist {path}: contains NUL bytes (binary or corrupt file); re-export the netlist as text']
    for n, line in enumerate(text.split('\n'), 1):
        line = line.split('#')[0].strip()
        if line.startswith('.section'):
            f = line.split(); cur = f[1] if len(f) > 1 else None; continue
        if not line or line.startswith('.'): continue
        f = line.split()
        key = (cur, f[0])
        if len(f) < 4: err.append(f'line {n}: {key[1]} has no pins'); continue
        if '=' in f[2]: err.append(f'line {n}: {key[1]} has no value (3rd field "{f[2]}" is a pin; write `-` if the part has none)'); continue
        pins = {}
        for t in f[3:]:
            p, _, node = t.partition('=')
            if not p or not node: err.append(f'line {n}: {key[1]} bad pin "{t}"')
            elif p in pins: err.append(f'line {n}: {key[1]} duplicate pin {p}')
            else: pins[p] = node
        if key in rows: err.append(f'line {n}: duplicate ref {key[1]} on board {cur}')
        rows[key] = (f[1], f[2], pins)
    return rows, err

REF = re.compile(r'(?:([A-Z][\w-]*)\.)?([A-Z][A-Z_]*)(\d+)([A-Za-z]?)$')
LIT = re.compile(r'(?:([A-Z][\w-]*)\.)?([A-Z][A-Z0-9_]*)$')   # ref without trailing number, e.g. TP_VPLUS

def report_refs(path):
    """-> set of (board or None, ref) from the Ref column of the '## Thay đổi' table; raises on a bad cell."""
    out, inside = set(), False
    with open(path, encoding='utf8') as _f:
        for line in _f:
            if line.startswith('## '): inside = line.strip() == '## Thay đổi'; continue
            if not inside or not line.startswith('|'): continue
            cell = line.split('|')[1].strip()
            if cell in ('Ref', '') or set(cell) <= set('-: ') or cell.startswith('<'): continue
            for tok in re.split(r'[,/\s]+', cell.replace('`', '')):
                if not tok: continue
                a, b = (tok, '') if (REF.match(tok) or LIT.match(tok)) else (re.split('–|-', tok, maxsplit=1) + [''])[:2]
                m1, m2 = REF.match(a), REF.match(b) if b else None
                if not m1 and not b and LIT.match(a):
                    ml = LIT.match(a); out.add((ml.group(1), ml.group(2))); continue
                if not m1 or (b and (not m2 or m2.group(2) != m1.group(2) or (m2.group(1) and m2.group(1) != m1.group(1)) or m1.group(4) or m2.group(4))):
                    raise ValueError(f'{path}: cannot read ref "{tok}" in "{cell}"')
                if m2 and int(m2.group(3)) < int(m1.group(3)):
                    raise ValueError(f'{path}: reversed ref range "{tok}" in "{cell}"')
                for n in range(int(m1.group(3)), int(m2.group(3) if m2 else m1.group(3)) + 1):
                    out.add((m1.group(1), f'{m1.group(2)}{n}{m1.group(4)}'))
    return out

def covered(key, listed):
    """Board-qualified entry wins over a bare one, so `C3` cannot silently absorb a listed `METER.C3`."""
    b, r = key
    hit = lambda lr: r == lr or (r[:-1] == lr and r[-1].isalpha() and lr[-1].isdigit())
    for want in (b, None):
        for lb, lr in sorted(listed, key=str):
            if lb == want and hit(lr): return (lb, lr)
    return None

def main():
    args = sys.argv[1:]; golden = None; reports = []
    if '--golden' in args:
        i = args.index('--golden')
        if i + 1 >= len(args) or not args[i + 1]:
            print('FAIL missing value for --golden', file=sys.stderr); sys.exit(2)
        golden = args[i + 1]; del args[i:i + 2]
    while '--report' in args:
        i = args.index('--report')
        if i + 1 >= len(args) or not args[i + 1]:
            print('FAIL missing value for --report', file=sys.stderr); sys.exit(2)
        reports.append(args[i + 1]); del args[i:i + 2]
    if len(args) != 1 or (reports and not golden): sys.exit(__doc__)
    net = args[0]
    try:
        sha = check_sync.sha_file(net, 8)
        net_ok = True
    except OSError:
        sha = 'unavailable'
        net_ok = False
    print(f'netlist {net} sha256 {sha}')
    rows, err = read(net)
    nets = defaultdict(list)
    for (b, r), (_, _, pins) in rows.items():
        for p, node in pins.items():
            if node != '-' and not node.startswith('?'): nets[node].append(f'{b}.{r}.{p}' if b else f'{r}.{p}')
    if not rows and not err: err.append(f'empty netlist {net}: 0 components/rows')
    elif rows and not nets: err.append(f'empty netlist {net}: 0 nets')
    err += [f'floating net {n}: only {e[0]}' for n, e in sorted(nets.items()) if len(e) < 2]
    if net_ok and not any(e.startswith(f'netlist {net}:') for e in err):
        try:
            err += [f'unreadable value: {u}' for u in check_sync.netlist(net)[2]]
        except (OSError, UnicodeDecodeError) as e:
            err.append(f'netlist {net}: cannot read ({e})')
    for e in err: print('FAIL', e)
    print(f'{len(rows)} rows, {len(nets)} nets, {len(err)} structural error(s)')
    if golden:
        g, gerr = read(golden)
        gnets = {node for (_, _, pins) in g.values() for node in pins.values() if node != '-' and not node.startswith('?')}
        if not g and not gerr: gerr.append(f'empty golden netlist {golden}: 0 components/rows')
        elif g and not gnets: gerr.append(f'empty golden netlist {golden}: 0 nets')
        if gerr:
            for ge in gerr:
                if ge.startswith('empty golden netlist'): print('FAIL', ge)
            print(f'FAIL golden {golden} has {len(gerr)} structural error(s)'); err += gerr
        try:
            gsha = check_sync.sha_file(golden, 8)
        except OSError:
            gsha = 'unavailable'
        name = lambda k: f'{k[0]}.{k[1]}' if k[0] else k[1]
        added = sorted(k for k in rows if k not in g); removed = sorted(k for k in g if k not in rows)
        changed = sorted(k for k in rows if k in g and rows[k] != g[k])
        print(f'vs golden {golden} sha256 {gsha}: {len(rows) - len(added) - len(changed)} rows identical')
        for k in added: print(f'  ADDED   {name(k)} {rows[k][0]} {rows[k][1]}')
        for k in removed: print(f'  REMOVED {name(k)} {g[k][0]} {g[k][1]}')
        for k in changed:
            (t0, v0, p0), (t1, v1, p1) = g[k], rows[k]
            d = [f'{t0} {v0} -> {t1} {v1}'] if (t0, v0) != (t1, v1) else []
            d += [f'{p}: {p0.get(p, "none")} -> {p1.get(p, "none")}' for p in sorted(set(p0) | set(p1)) if p0.get(p) != p1.get(p)]
            print(f'  CHANGED {name(k)} ' + '; '.join(d))
        if reports:
            listed = set()
            for rp in reports:
                try: listed |= report_refs(rp)
                except (ValueError, OSError, UnicodeDecodeError) as e: print('FAIL', e); err.append(str(e))
            diff = added + removed + changed
            for k in diff:
                if not covered(k, listed): print(f'FAIL undocumented mod {name(k)}: not in any --report'); err.append(k)
            used = {covered(k, listed) for k in diff}
            for lb, lr in sorted(listed - used, key=str):
                print(f'FAIL stale report row {lb + "." if lb else ""}{lr}: no change against the base'); err.append(lr)
            print(f'reports {", ".join(reports)}: {len(listed)} refs listed, {len(diff)} differences')
    print('PASS' if not err else 'FAIL')
    sys.exit(1 if err else 0)

if __name__ == '__main__': main()
