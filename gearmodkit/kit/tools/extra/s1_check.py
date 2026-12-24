#!/usr/bin/env python3
"""s1_check.py bom-diff|op-compare ... (S1: netlist vs BOM / điểm DC).
Chuyển từ gmk.py ở 0.14.0 (lệnh hiếm). Logic giữ nguyên; helper lấy từ gmk.py."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import audit_netlist, check_sync
from gmk.core import REMOVED
from gmk.dk import dk_setup
from gmk.spice import fixtures, run_ngspice, spice_deck

def _bom_val_eq(kind, net_val, bom_val):
    if bom_val.upper() == net_val.upper():
        return True
    if kind in ('R', 'C', 'C_BP', 'C_POL', 'L', 'POT', 'RHEOSTAT'):
        try:
            a = check_sync.si(net_val)
            b = check_sync.si(bom_val)
            return a != 0 and abs(a - b) / max(abs(a), abs(b)) < 1e-6
        except (ValueError, KeyError, ZeroDivisionError, TypeError):
            pass
    return False

def _norm_bom_val(board, kind, value):
    v = (value or '').strip()
    if kind == 'C_BP':
        return v.removeprefix('BP').removesuffix('F').lower()
    if kind == 'C_POL' or (kind == 'C' and '-' in v):
        return v.split('-')[0].removesuffix('F').lower()
    if kind == 'C':
        return re.sub(r'^(\d+)\.(\d+)(\w)$', r'\1\3\2', v.removesuffix('F').lower())
    if kind == 'BUSSED_RN':
        return v.split()[-1] if v else v
    if kind == 'XFMR':
        return v.removeprefix('Ratio ')
    if kind in ('SOCKET', 'HEADER'):
        return 'SIL_4' if v == '4 pins' else v
    if kind == 'HEAD_COIL':
        return 'UNMARKED' if not v else v
    if kind == 'LED':
        return {'Green': 'GRN', 'Yellow': 'YEL', 'Red': 'RED'}.get(v, v)
    if kind in ('POT', 'RHEOSTAT'):
        return re.sub(r'^\d+x\s*', '', v, flags=re.I).replace(' ', '')
    if kind == 'TESTPOINT':
        return '-' if not v else v
    return v

def _expand_refs(tok):
    """`R7` / `R10-R14` / `R10-14` / `C20-C22,RLY1` -> [ref, ...]; None if any piece is not a reference designator or the range runs backwards."""
    out = []
    for p in tok.split(','):
        m = re.fullmatch(r'([A-Za-z]{1,5})(\d{1,4})(?:-([A-Za-z]{0,5})(\d{1,4})|([A-Za-z]))?', p)
        if not m or (m.group(4) and (m.group(3) not in ('', m.group(1)) or int(m.group(4)) < int(m.group(2)))): return None
        out += [p] if not m.group(4) else [f'{m.group(1)}{i}' for i in range(int(m.group(2)), int(m.group(4)) + 1)]
    return out

def _ignore_file(path, instances):
    """-> ({REF or BOARD.REF}, [FAIL lines]): parts outside the modelled part of the machine, one reason per line; none of them may be in the netlist."""
    if not os.path.isfile(path): sys.exit(f'FAIL ignore file not found: {path}')
    refs, errs, bn = set(), [], os.path.basename(path)
    for ln, l in enumerate(open(path, encoding='utf-8-sig').read().splitlines(), 1):
        if not l.strip() or l.lstrip().startswith('#'): continue
        tok, _, why = l.strip().replace('\t', ' ').partition(' '); why = why.strip()
        b, _, spec = tok.rpartition('.'); got = _expand_refs(spec)
        if got is None: errs.append(f'FAIL {bn} line {ln}: {tok!r} is not REF, REF-REF or a comma list of them (`C20-C28 power supply`)'); continue
        if not why or all(_expand_refs(w.strip(',')) for w in why.split()): errs.append(f'FAIL {bn} line {ln}: {tok} has no reason (`{tok} power supply`)'); continue
        for r in got:
            if any((k[1] == r or (k[1][:-1] == r and k[1][-1].isalpha())) and (not b or k[0] in (b, None)) for k in instances):
                errs.append(f'FAIL {bn} line {ln}: {r} is in the netlist, so it is modelled: check it, do not ignore it')
            refs.add(f'{b}.{r}' if b else r)
    return refs, errs

def cmd_bom_diff(a):
    """python3 kit/tools/extra/s1_check.py bom-diff <net> <bom.csv> [--board B] [--ignore REF,...] [--ignore-file scope.tsv] [--allow SPEC,...]
      --ignore: comma-separated REF or BOARD.REF to skip (e.g. MAIN.J500)
      --ignore-file: parts outside the modelled part of the machine, one line each: `REF[-REF][,REF..] <reason>` (`C20-C28 power supply`);
                a line without a reason, or a ref that is in the netlist, is a FAIL
      --allow:  comma-separated [BOARD.]REF:NETVAL=BOMVAL for documented deltas
      CSV schema (header row, UTF-8/UTF-8-SIG):
        refs (or ref)                       space-separated ref designators (required)
        value_effective | value_as_printed | value   part value (one of these)
        board                               optional board prefix (overrides --board)
        qty                                 optional integer count (checked vs len(refs); 0 for NC/DNP)
        status                              optional: fitted (default), or source_nc/nc/dnp/not_fitted"""
    import csv
    a = list(a)
    if '-h' in a or '--help' in a:
        print(cmd_bom_diff.__doc__)
        return
    opt = {'--board': None, '--ignore': '', '--ignore-file': None, '--allow': ''}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 2: sys.exit(cmd_bom_diff.__doc__)
    net, bom_path = a
    if not os.path.isfile(net): sys.exit(f'FAIL netlist not found: {net}')
    if not os.path.isfile(bom_path): sys.exit(f'FAIL BOM not found: {bom_path}')
    rows, _ = audit_netlist.read(net)
    instances = {k: v for k, v in rows.items() if not opt['--board'] or k[0] in (opt['--board'], None)}
    ignores = {x.strip() for x in opt['--ignore'].split(',') if x.strip()}
    scope, scope_errs = _ignore_file(opt['--ignore-file'], instances) if opt['--ignore-file'] else (set(), [])
    ignores |= scope
    is_ignored = lambda b, r: r in ignores or (f'{b}.{r}' in ignores if b else False)
    allows = {}
    for spec in [x.strip() for x in opt['--allow'].split(',') if x.strip()]:
        if ':' not in spec or '=' not in spec: sys.exit(f'FAIL invalid --allow spec: {spec}')
        target, pair = spec.split(':', 1)
        nv, bv = pair.split('=', 1)
        m_rng = re.match(r'^([A-Za-z0-9_]+\.)?([A-Za-z_]+)(\d+)\.\.(?:\1)?([A-Za-z_]*)(\d+)$', target)
        if m_rng and (not m_rng.group(4) or m_rng.group(4) == m_rng.group(2)):
            pfx, stem, i0, i1 = (m_rng.group(1) or ''), m_rng.group(2), int(m_rng.group(3)), int(m_rng.group(5))
            for idx in range(min(i0, i1), max(i0, i1) + 1):
                allows[f'{pfx}{stem}{idx}'] = (nv.upper(), bv.upper())
        else:
            allows[target] = (nv.upper(), bv.upper())
    is_allowed = lambda b, r, nv, bv: (
        allows.get(f'{b}.{r}') == (nv.upper(), bv.upper()) or allows.get(r) == (nv.upper(), bv.upper())
    )
    parts = {}
    ignored_keys = set()
    errs = scope_errs
    collapsed_used = set()
    with open(bom_path, encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        fields = {h.strip() for h in (reader.fieldnames or []) if h}
        has_ref = bool(fields & {'refs', 'ref'})
        has_val = bool(fields & {'value_effective', 'value_as_printed', 'value'})
        missing_cols = []
        if not has_ref: missing_cols.append('refs (or ref)')
        if not has_val: missing_cols.append('value_effective|value_as_printed|value')
        if missing_cols:
            sys.exit(f'FAIL BOM CSV missing required column(s): {", ".join(missing_cols)}')
        for row in reader:
            b = (row.get('board') or opt['--board'] or '').strip() or None
            if opt['--board'] and b not in (opt['--board'], None):
                continue
            status = (row.get('status') or 'fitted').strip()
            refs_raw = (row.get('refs') or row.get('ref') or '').strip()
            refs = refs_raw.split()
            val_raw = (row.get('value_effective') or row.get('value_as_printed') or row.get('value') or '').strip()
            qty_s = (row.get('qty') or '').strip()
            def _pqty(qs):
                try:
                    fv = float(qs)
                    return int(fv) if fv.is_integer() else None
                except ValueError: return None
            qty_v = _pqty(qty_s) if qty_s else None
            if qty_s and qty_v is None:
                errs.append(f'FAIL {b or ""}.{refs_raw}: invalid qty={qty_s}'); continue
            if status.lower() in ('source_nc', 'nc', 'dnp', 'not_fitted'):
                if qty_s and qty_v != 0:
                    errs.append(f'FAIL {b or ""}.{refs_raw}: {status} has qty={qty_s} != 0')
                for r in refs:
                    if (b, r) in instances or (None, r) in instances:
                        errs.append(f'FAIL {f"{b}." if b else ""}{r}: {status} in BOM but present in netlist')
                continue
            if status.lower() not in ('fitted', '') or not refs:
                continue
            if qty_s and qty_v != len(refs):
                errs.append(f'FAIL {b or ""}.{refs_raw}: qty={qty_s} != {len(refs)} refs')
            row_b = b
            for r in refs:
                b = row_b
                if b is None:
                    cand = {k[0] for k in instances if k[1] == r or (k[1][:-1] == r and k[1][-1:].isalpha())}
                    if len(cand) == 1: b = cand.pop()
                key = (b, r)
                tag = f'{b}.{r}' if b else r
                if key in parts:
                    errs.append(f'FAIL {tag}: duplicate ref in BOM')
                    continue
                parts[key] = row
                if is_ignored(b, r):
                    ign_key = key if key in instances else ((None, r) if (None, r) in instances else key)
                    ignored_keys.add(ign_key)
                    continue
                inst_key = key if key in instances else ((None, r) if (None, r) in instances else None)
                if inst_key is not None:
                    kind, net_val, _ = instances[inst_key]
                    collapsed_used.add(inst_key)
                    bom_val = _norm_bom_val(b, kind, val_raw)
                    if not _bom_val_eq(kind, net_val, bom_val) and not is_allowed(b, r, net_val, bom_val):
                        errs.append(f'FAIL {tag}: value mismatch (netlist={net_val}, bom={bom_val})')
                else:
                    sub_keys = [k for k in instances if k[0] == b and k[1].startswith(r) and len(k[1]) == len(r) + 1 and k[1][-1].isalpha()]
                    if not sub_keys:
                        errs.append(f'FAIL {tag}: in BOM ({val_raw}) but missing in netlist')
                    else:
                        for sk in sorted(sub_keys):
                            collapsed_used.add(sk)
                            kind, net_val, _ = instances[sk]
                            bom_val = _norm_bom_val(b, kind, val_raw)
                            if not _bom_val_eq(kind, net_val, bom_val) and not is_allowed(b, sk[1], net_val, bom_val) and not is_allowed(b, r, net_val, bom_val):
                                errs.append(f'FAIL {b}.{sk[1]}: value mismatch (netlist={net_val}, bom={bom_val})')
    for k in sorted(instances, key=lambda x: (x[0] or '', x[1])):
        if k not in collapsed_used:
            if is_ignored(k[0], k[1]):
                ignored_keys.add(k)
                continue
            tag = f'{k[0]}.{k[1]}' if k[0] else k[1]
            errs.append(f'FAIL {tag}: in netlist ({instances[k][0]} {instances[k][1]}) but missing in BOM')
    if errs:
        print('\n'.join(errs))
        sys.exit(1)
    print(f'PASS | {len(parts)} BOM refs | {len(instances)} netlist instances | 0 mismatches | ignored={len(ignored_keys)}')

def cmd_op_compare(a):
    """python3 kit/tools/extra/s1_check.py op-compare <net> <tp.tsv> [--mode dk|spice] [--board B] [--set ..] [--models lib]
         [--map sync_map.tsv] [--close ..] [--gnd GND,0V] [--tol 0.1] [--rel 0.0]
      A point on a rail typed into --map (or ground) is printed FIXTURE and not counted: it compares the typed number with itself."""
    import csv
    a = list(a)
    opt = {'--mode': 'dk', '--board': None, '--set': '', '--models': None, '--map': '',
           '--close': '', '--gnd': 'GND,0V', '--tol': '0.1', '--rel': '0.0', '--load': '',
           '--in': None, '--out': None, '--rs': '0', '--core': 'on', '--f': '1000', '--ppc': 'auto', '--linearize': ''}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 2 or opt['--mode'] not in ('dk', 'spice'): sys.exit(cmd_op_compare.__doc__)
    net, tp_path = a
    if not os.path.isfile(net): sys.exit(f'FAIL netlist not found: {net}')
    if not os.path.isfile(tp_path): sys.exit(f'FAIL test point file not found: {tp_path}')

    raw_lines = [l for l in open(tp_path, encoding='utf-8-sig').read().splitlines() if l.strip() and not l.lstrip().startswith('#')]
    if not raw_lines: sys.exit(f'FAIL empty test point file: {tp_path}')
    delim = '\t' if '\t' in raw_lines[0] else ','
    rows = list(csv.DictReader(raw_lines, delimiter=delim))
    if not rows: sys.exit(f'FAIL no test point rows in: {tp_path}')

    def pick(row, *keys):
        for k in keys:
            if k in row and row[k] is not None and row[k].strip() != '':
                return row[k].strip()
        return None

    tps = []
    default_tol = float(opt['--tol'])
    rel_tol = float(opt['--rel'])
    for idx, row in enumerate(rows, 1):
        node = pick(row, 'node', 'tp', 'net', 'pin')
        exp_s = pick(row, 'expected_v', 'v_dc', 'dc_v', 'expected', 'v')
        if not node or exp_s is None:
            sys.exit(f'FAIL {tp_path} row {idx}: requires node and expected_v columns')
        tol_s = pick(row, 'tol_v', 'tol')
        tps.append((node, float(exp_s), float(tol_s) if tol_s is not None else default_tol))

    gnd = set(opt['--gnd'].split(','))
    actual_v = {}
    if opt['--mode'] == 'dk':
        S = dk_setup(net, opt)
        if not S['devs']:
            S['model'].set_fs(0); x, ok = S['model'].Xdc, True
        else:
            x, ok = S['model'].dc()
        if not ok:
            sys.exit('FAIL dk op did not converge')
        nodes_map = S['m']['nodes']
        def get_node_v(n):
            if n in gnd: return 0.0
            if n not in nodes_map:
                sys.exit(f'FAIL op-compare {n}: node not found in netlist')
            return float(x[nodes_map[n]])
        for node, _, _ in tps:
            if '-' in node and node not in nodes_map and node not in gnd:
                n1, n2 = node.split('-', 1)
                actual_v[node] = get_node_v(n1) - get_node_v(n2)
            else:
                actual_v[node] = get_node_v(node)
    else:
        sets = dict(kv.split('=', 1) for kv in opt['--set'].split(',') if kv)
        fx, _ = fixtures([p for p in opt['--map'].split(',') if p])
        load = [x for x in opt['--load'].split(';') if x]
        net_rows, _ = audit_netlist.read(net)
        net_nodes = {nd for (b_, _), (_, _, p_) in net_rows.items() if not opt['--board'] or b_ in (opt['--board'], None) for nd in p_.values()}
        flat_nodes = []
        for node, _, _ in tps:
            if '-' in node and node not in net_nodes and node not in gnd:
                flat_nodes.extend(node.split('-', 1))
            else:
                flat_nodes.append(node)
        req_nodes = sorted({n for n in flat_nodes if n not in gnd})
        an = '.control\nop\n' + ''.join(f'print v({n})\n' for n in req_nodes) + '.endc'
        text, _, _ = spice_deck(net, opt['--board'], sets, opt['--models'], fx, gnd, load, '', an)
        out = run_ngspice(text)
        parsed = {}
        for l in out.splitlines():
            m = re.match(r'^\s*v\(([^)]+)\)\s*=\s*([-+0-9.eE]+)', l.strip(), re.I)
            if m:
                parsed[m.group(1).lower()] = float(m.group(2))
        def sp_v(n):
            if n in gnd: return 0.0
            if n.lower() not in parsed:
                sys.exit(f'FAIL op-compare {n}: node missing in ngspice op output')
            return parsed[n.lower()]
        for node, _, _ in tps:
            if '-' in node and node.lower() not in parsed and node not in gnd:
                n1, n2 = node.split('-', 1)
                actual_v[node] = sp_v(n1) - sp_v(n2)
            else:
                actual_v[node] = sp_v(node)

    low = str.lower if opt['--mode'] == 'spice' else str              # ngspice node names have no case
    typed = {low(k) for k in fixtures([p for p in opt['--map'].split(',') if p])[0]} | {low(g) for g in gnd}
    is_typed = lambda nd: low(nd) in typed or ('-' in nd and all(low(q) in typed for q in nd.split('-', 1)))
    bad = n_fx = 0
    for node, exp_v, tol_v in tps:
        act_v = actual_v[node]
        err = abs(act_v - exp_v)
        lim = max(tol_v, rel_tol * abs(exp_v))
        ok = err <= lim
        fx_ = is_typed(node)
        if not ok: bad += 1
        elif fx_: n_fx += 1
        print(f'{"FAIL" if not ok else "FIXTURE" if fx_ else "PASS"} {node} | expected {exp_v:+.4f} V | actual {act_v:+.4f} V | diff {err:.4f} V (tol {lim:.4f} V)'
              + ('' if not fx_ else ' | the rail you typed, not counted' if ok else ' | the rail you typed is not what the test guide says'))
    n = len(tps) - n_fx
    if bad:
        sys.exit(f'FAIL op-compare: {bad}/{n} test points out of tolerance')
    if not n:
        sys.exit('FAIL op-compare: every test point is a rail you typed in, nothing was compared')
    print(f'PASS | op-compare: {n}/{n} test points within tolerance' + (f' ({n_fx} FIXTURE not counted)' if n_fx else ''))

if __name__ == '__main__':
    cmds = {'bom-diff': cmd_bom_diff, 'op-compare': cmd_op_compare}
    if sys.argv[1:2] == ['wire-diff']: sys.exit('FAIL `wire-diff` was removed from the kit: ' + REMOVED['wire-diff'])     # also what `check` prints for an old Gate key `wire_args:`
    if len(sys.argv) < 2 or sys.argv[1] not in cmds: sys.exit(__doc__)
    cmds[sys.argv[1]](sys.argv[2:])
