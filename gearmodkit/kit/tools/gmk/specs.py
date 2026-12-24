"""The numbers a maker prints for the whole machine (response, distortion, gain, levels) as rows of targets.tsv: `gmk.py anchor specs`, asked for by `stage check S0`."""
import glob, os, re, shutil, subprocess, sys
from gmk.core import find_ledger, gate_cfg, load_manifest, read_text

_KIND = (('fr', r'frequency (?:response|range)|bandwidth'), ('thd', r'\bthd\b|distortion'), ('in', r'(?:max\w*\.?|peak) input (?:level)?|input (?:level )?(?:headroom|clip)'),
         ('out', r'(?:max\w*\.?|peak) output (?:level)?|output (?:level )?(?:headroom|clip)|(?:max\w*\.?) (?:input|output) level|(?:in|out)put level before clip'), ('gain', r'\bgain\b'))
_NUM = r'[-+±]?\s*\d+(?:[.,]\d+)?'
_HZ = re.compile(rf'({_NUM})\s*(k?)\s*Hz', re.I)
num = lambda s: float(re.sub(r'[\s±+]', '', s).replace(',', '.'))
g = lambda x: f'{x:g}'

def _text(path):
    if path.lower().endswith('.pdf'):
        if not shutil.which('pdftotext'): return ''
        r = subprocess.run(['pdftotext', '-layout', path, '-'], capture_output=True, timeout=60); return r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else ''
    return read_text(path) if path.lower().endswith(('.txt', '.md', '.htm', '.html', '.csv')) else ''

def printed_specs(root):
    """-> [(src_id, kind, value, what is missing in words, draft row or None)] of every table line of the sources that name this gear. A line counts when it starts with the label (`label   value` or `label: value`), so prose does not."""
    from gmk.sources import _gap_items
    dec = find_ledger(root, None)[0]; cfg = gate_cfg(read_text(dec)) if dec else {}; gear = _gap_items(root)[0]; out = []
    man = load_manifest(os.path.join(root, (cfg.get('sources') or ['sources/manifest.tsv'])[0]), root)[0] or {}
    seen = {os.path.realpath(os.path.join(root, e.get('target') or '')) for e in man.values()}
    pages = [(os.path.splitext(os.path.basename(f))[0], {'kind': 'page', 'target': os.path.relpath(f, root).replace(os.sep, '/')}) for f in sorted(glob.glob(os.path.join(glob.escape(root), 'sources', 'ev', '*.txt'))) if os.path.realpath(f) not in seen]
    for sid, e in [*sorted(man.items()), *pages]:
        if e['kind'] == 'page' and out: break      # saved pages count only while no source of the project prints a number of the machine
        p = os.path.join(root, e.get('target') or '')
        if e['kind'] not in ('file', 'drawing', 'page') or not os.path.isfile(p): continue
        text = _text(p)
        if gear.lower() not in text.lower(): continue      # the datasheet of a part, not the manual of the machine
        n0 = len(out)
        for l in text.splitlines():
            l = re.sub(r'\s*\|\s*', '    ', l.strip().strip('|'))      # a table row of a web page saved as markdown
            m = re.match(r'\s*([A-Za-z][^:\t]{2,60}?)(?:\s{2,}|\t|:\s*)(\S.*)$', l); kind = m and next((k for k, rx in _KIND if re.search(rx, m.group(1), re.I)), None)
            if not kind or not re.search(r'\d', m.group(2)): continue
            lab, v = m.group(1).strip(), ' '.join(m.group(2).split()); q = f'{lab}: {v}'
            if kind == 'out' and re.search(r'input', lab, re.I): kind = 'in'
            hz = [num(a) * (1000 if k else 1) for a, k in _HZ.findall(v)]; row = lambda metric, cond, i, t, tol, note=q: '\t'.join([metric, 'holdout', cond, i, t, tol, sid, 'service_manual', note])
            if kind == 'fr':
                r2 = re.search(rf'({_NUM})\s*(k?)\s*(?:Hz)?\s*(?:-|–|to|\.\.+|~)\s*({_NUM})\s*(k?)\s*Hz', v, re.I)
                ends = [num(r2.group(1)) * (1000 if r2.group(2) else 1), num(r2.group(3)) * (1000 if r2.group(4) else 1)] if r2 else hz[-2:]
                db = [abs(num(x)) for x in re.findall(rf'(?:±|\+/?-|<|deviation|within|\+\d+(?:\.\d+)?/)\s*=?\s*(?:\+/?-|<|±)?\s*({_NUM})\s*dB', v, re.I)] + [abs(num(x)) for x in re.findall(rf'({_NUM})\s*/\s*[-+]', v)]
                for f in ends: out.append((sid, 'fr', f, f'{lab} at {g(f)} Hz ({v})', row('fr_db', f'f={g(f)};ref_f=1000', '-', '0', g(max(db)) if db else '-')))
            elif kind == 'thd':
                pc = re.search(rf'({_NUM})\s*%', v); f = hz[0] if hz else 1000.0; lv = re.search(rf'(?:out\w*(?: level)?|at|@)\s*=?\s*({_NUM})\s*dBu', v, re.I); gn = re.search(rf'gain\s*=?\s*({_NUM})\s*dB', v, re.I)
                if pc: out.append((sid, 'thd', num(pc.group(1)), q, row('thd_max_pct', f'f={g(f)}', g(num(lv.group(1)) - (num(gn.group(1)) if gn else 0)) if lv else '-', g(num(pc.group(1))), '-')))
            else:
                vals = [num(x) for x in re.findall(rf'({_NUM})\s*dB(?!\w*\s*/)' if kind == 'gain' else rf'({_NUM})\s*dB[uvm]', v, re.I)]; f = g(hz[0]) if hz else '1000'
                if not vals: continue
                x = vals[-1] if kind == 'gain' and re.search(r'\bto\b|\.\.', v) else vals[0]; step = 'res=1' if x == int(x) else 'res=0.1'
                out.append((sid, kind, x, q, row('out_dbu', f'f={f}', g(-x), '0', step) if kind == 'gain' else row('thd_max_pct', f'f={f}', g(x) if kind == 'in' else '-', '1', '-', q + ' (1 % read as the start of clipping)')))
        if e['kind'] == 'page' and len(out) > n0: out[n0:] = [(sid, 'page', 0.0, f'the saved page {e["target"]} prints {len(out) - n0} number(s) of the machine: first `gmk.py sources add <id> {e["target"]} --page 1`', None)]
    once = {}
    for x in out: once.setdefault((x[1], x[2]), x)
    return list(once.values())

def specs_todo(root):
    """-> the printed_specs() that no row of targets.tsv covers and no line `# skip <src_id> <kind> <value>: <reason>` settles."""
    sp = printed_specs(root)
    if not sp: return []
    dec = find_ledger(root, None)[0]; cfg = gate_cfg(read_text(dec)) if dec else {}; tp = os.path.join(root, (cfg.get('targets') or ['targets.tsv'])[0]); lines = read_text(tp).splitlines() if os.path.isfile(tp) else []
    rows = [c for c in ([x.strip() for x in l.split('\t')] for l in lines if not l.startswith('#')) if len(c) >= 10]; skip = [m.groups() for m in (re.match(r'#\s*skip\s+(\S+)\s+(\w+)\s+([-+.\d]+)\s*:\s*(\S.{9,})', l) for l in lines) if m]
    fl = lambda s: float(s) if re.fullmatch(r'[-+]?\d+(\.\d+)?', s) else None; eq = lambda a, b: a is not None and b is not None and abs(a - b) < 0.011
    def covered(sid, kind, x, _q, _r):
        if any(k == kind and eq(fl(v), x) for _s, k, v, _ in skip): return True
        for c in rows:
            f = re.search(r'(?:^|;)\s*f=([\d.]+)', c[3])
            if kind == 'fr' and c[1] == 'fr_db' and f and eq(fl(f.group(1)), x) or kind == 'thd' and c[1] in ('thd_pct', 'thd_max_pct') and eq(fl(c[5]), x): return True
            if kind == 'gain' and c[1] == 'out_dbu' and fl(c[4]) is not None and eq(fl(c[5]) - fl(c[4]), x): return True
            if kind in ('in', 'out') and (eq(fl(c[4]), x) or eq(fl(c[5]), x) or re.search(rf'(?<![\d.]){re.escape(g(x))}(?![\d.])\s*dB', c[9])): return True
        return False
    return [s for s in sp if not covered(*s)]

def cmd_specs(a):
    """gmk.py anchor specs [--root DIR]   the numbers the maker prints for this machine that targets.tsv does not hold yet, as rows ready to append:
         gmk.py anchor specs --root <P> >> <P>/targets.tsv
       Read from the files in sources/manifest.tsv whose text names the gear. Then add to `cond` the switch and pot positions the maker means (`;set=SW1=HI,P1=1`), and give in_dbu where the row holds `-` for a level.
       A number that cannot be a target: `# skip <src_id> <fr|thd|gain|in|out> <value>: <reason>` in targets.tsv."""
    a = list(a); root = '.'
    if '--root' in a and a.index('--root') + 1 < len(a): i = a.index('--root'); root = a[i + 1]; del a[i:i + 2]
    if a: print(cmd_specs.__doc__); sys.exit(0 if a[0] in ('-h', '--help') else 2)
    todo = specs_todo(root); tp = os.path.join(root, 'targets.tsv'); used = len(re.findall(r'(?m)^M\d+\t', read_text(tp))) if os.path.isfile(tp) else 0
    if not shutil.which('pdftotext'): print('# WARN no `pdftotext` on this computer (poppler-utils): PDF manuals were not read')
    for t in todo:
        if t[4] is None: print('# ' + t[3])
    todo = [t for t in todo if t[4]]
    print(f'# {len(todo)} number(s) printed by the maker without a row; add `;set=<switch and pot positions>` to cond')
    for k, (_, _, _, _, r) in enumerate(todo, used + 1): print(f'M{k}\t{r}')
