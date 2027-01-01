"""gmk.gate.s1_gate — the five checks of the netlist and the solver that S1 and S3 ask for: bom-diff, netgen (two readings of the drawing), op-compare, audit-mutate, audit-diff.
The gate used to run bom-diff only when the Gate had `bom_args:` and said nothing about the others: a 1k in the netlist for a 10k on the drawing was released.
What takes seconds is run here (bom-diff, op-compare, audit-mutate), so it cannot be old; of the other two the report on disk is read."""
import os, re, sys
import audit_netlist
from gmk.core import HERE, net_rows, project_files, read_text, run_cmd, sha, tool_cmd

def _how(name, root, cfg, net):
    """What to do about a check that is missing: what a person must read from the drawing, and the command, which runs as printed from the folder of the project"""
    s1 = tool_cmd(root, 'extra/s1_check.py'); lib, mp = ((cfg.get(k) or [d])[0] for k, d in (('lib', 'spice/models.lib'), ('map', 'sync_map.tsv')))
    if name == 'bom-diff': return f'by hand: copy the values from the drawing into sources/BOM.csv (two columns `refs,value`; from a parts list file: `{s1} bom-parse <partslist> -o sources/BOM.csv`), then write `- bom_args: sources/BOM.csv` in the Gate'
    if name == 'netgen': return f'by hand: read the drawing a second time, without the first netlist, into sources/read2.net; then `{s1} lvs {net} sources/read2.net --save evidence/netgen.txt`. Not possible: `- netgen: NONE <reason>` in the Gate'
    if name == 'op-compare': return f'by hand: copy the voltages that the maker prints into tp.tsv (columns node, expected_v, tol_v), then write `- op_args: tp.tsv --models {lib} --map {mp}` in the Gate; nobody prints any: `- op_args: NONE <reason>`'
    io = re.search(r'--in\s+(\S+)\s+--out\s+(\S+)', ' '.join(cfg.get('emit') or [])) or next((m for f in project_files(root, '*.txt') for m in [re.search(r'^# cmd:.*\s--in\s+(\S+)\s+--out\s+(\S+)', read_text(f)[:4000], re.M)] if m and os.path.basename(net) in m.group(0)), None)
    return f'the kit makes it: `mkdir -p evidence && {tool_cmd(root, "gmk.py")} audit-diff {net} --models {lib} --map {mp} --in {io.group(1) if io else "<IN>"} --out {io.group(2) if io else "<OUT>"} --levels -10,0,10 > evidence/audit_diff.txt`'

def _tool(root, script, *args):
    r = run_cmd([sys.executable, os.path.join(HERE, 'extra', script), *args], default_timeout=120.0, cwd=root); o = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode, o, ' | '.join(x.replace('FAIL ', '', 1) for x in o if x.startswith('FAIL'))[:300] or f'rc {r.returncode}: {" | ".join(o[-1:])[:200]}'

def one_reading(*nets):
    """why these netlists are not two readings of the drawing, '' = nothing seen"""
    head = [re.search(r'(?m)^\W*second reading by s1_check\.py read2(.*: INCOMPLETE, \d)?', read_text(f)) for f in nets]; rows = [sorted((r, k, v, sorted(p.items())) for (_, r), (k, v, p) in audit_netlist.read(f)[0].items()) for f in nets]
    for f, h in zip(nets, head):
        if h and h[1]: return f'{os.path.basename(f)} is INCOMPLETE: settle its EYE points, `read2 --eye`'
    return '' if len(nets) < 2 else 'both files are the output of read2: read the drawing once without it' if all(head) else 'both files hold the same rows, nets named alike: a copy, no second reading' if rows[0] == rows[1] else ''

def _netgen(root, text):
    """-> (state, message): the newest state of evidence/netgen*.txt; one report that fails is enough"""
    locked = {r['sha'][:8] for r in net_rows(text)}; good = ''
    for f in project_files(root, 'netgen*'):
        if not os.path.isfile(f) or not f.lower().endswith(('.txt', '.log')): continue
        n = os.path.relpath(f, root).replace(os.sep, '/'); b = read_text(f); nets = re.findall(r'^# netlist (.+) sha256 ([0-9a-f]{8})$', b, re.M); res = re.findall(r'^Result: .*$', b, re.M)
        if len(nets) != 2: return 'FAIL', f'{n} does not name its two netlists: make it with `s1_check.py lvs ... --save`'
        if nets[0][1] == nets[1][1]: return 'FAIL', f'{n} compares {nets[0][0]} with itself'
        mine = [x for x in nets if x[1] in locked]
        if not mine: return 'FAIL', f'STALE {n}: {nets[0][0]} {nets[0][1]} is not a locked netlist; run its `# cmd` again'
        fs = []
        for p, s in nets:
            on = next((q for q in (os.path.join(root, p), *project_files(root, os.path.basename(p), ()), *(os.path.join(root, r['file'] or '') for r in net_rows(text))) if os.path.isfile(q) and sha(q, 8) == s), '')
            if on: fs.append(on)
            else: return 'FAIL', f'STALE {n}: {p} is not the file that was compared ({s}); run its `# cmd` again'
        if res[-1:] != ['Result: Circuits match uniquely.'] or not re.search(r'^=> PASS lvs\s*\Z', b, re.M): return 'FAIL', f'{n}: the two readings do not match ({res[-1] if res else "no result"})'
        if why := one_reading(*fs): return 'FAIL', f'{n}: {why}'
        good = f'{n}: {nets[0][0]} = {nets[1][0]}'
    return ('PASS', good) if good else ('', '')

def _audit_diff(root, text):
    """-> (state, message). Fails closed on => FAIL audit-diff (unless valid ACCEPT) and unwritten => MODEL GAP."""
    from gmk.gate.approvals import _has_valid_accept
    from gmk.gate.commands import gap_unwritten
    now = [r['sha'][:8] for r in net_rows(text)][-1:]; old = ''
    for f in project_files(root, 'audit_diff*'):
        if not os.path.isfile(f) or not f.lower().endswith(('.txt', '.log')): continue
        n = os.path.relpath(f, root).replace(os.sep, '/'); b = read_text(f)
        b_norm = re.sub(r'[\u00a0\u1680\u2000-\u200b\u202f\u205f\u3000]+', ' ', b)
        v = re.findall(r'^=> (PASS|FAIL|MODEL GAP) audit-diff', b_norm, re.M); on = re.findall(r'^# netlist \S+ sha256 ([0-9a-f]{8})', b, re.M)
        if not v or 'LAYER 1A' not in b_norm: old = old or f'{n} holds no whole audit-diff run'; continue
        if on and now and now[0] not in on: old = f'STALE {n}: made on another netlist ({on[0]})'; continue
        verdict = v[-1]
        note = '' if on else ', it names no netlist'
        if verdict == 'FAIL':
            if _has_valid_accept(f, text):
                return 'PASS', f'{n} (=> FAIL, ACCEPT{note})'
            return 'FAIL', f'{n} (=> FAIL audit-diff{note})'
        if verdict == 'MODEL GAP':
            if not gap_unwritten(b_norm, text):
                return 'PASS', f'{n} (=> MODEL GAP{note})'
            return 'FAIL', f'{n} (=> MODEL GAP not written in DECISIONS.md{note})'
        return 'PASS', f'{n} (=> {verdict}{note})'
    return ('FAIL', old) if old else ('', '')

def s1_evidence(root, cfg, text, net, which=('bom-diff', 'netgen', 'op-compare', 'audit-mutate', 'audit-diff')):
    """-> [(name, 'PASS' | 'FAIL' | 'NONE' | 'MISSING', message)]. NONE = the Gate says why it cannot be had (netgen, op-compare)."""
    board = ['--board', cfg['board'][0]] if len(cfg.get('board') or []) == 1 else []; out = []
    for name in which:
        key = {'bom-diff': 'bom_args', 'op-compare': 'op_args', 'netgen': 'netgen'}.get(name); v = cfg.get(key) or []
        if v and v[0].upper() == 'NONE':
            if name == 'bom-diff': out.append((name, 'FAIL', '`bom_args: NONE` is no answer, the values stand on the drawing; ' + _how(name, root, cfg, net)))
            elif len(v) < 3: out.append((name, 'FAIL', f'`- {key}: NONE` without a reason'))
            else: out.append((name, 'NONE', ' '.join(v)))
            continue
        if name in ('bom-diff', 'op-compare') and v:
            extra = []
            if name == 'op-compare':
                if '--board' not in v:
                    extra += board
                if '--models' not in v and cfg.get('lib'):
                    extra += ['--models', cfg['lib'][0]]
                if '--map' not in v and cfg.get('map'):
                    extra += ['--map', ','.join(cfg['map'])]
            rc, _, why = _tool(root, 's1_check.py', name, net, *v, *extra); via = ''
            for r in net_rows(text)[:-1] if rc and name == 'bom-diff' else []:      # a mod is no longer the drawing: the netlist it started from is; the change table of `lock` holds the rest
                f = r['file'] or ''
                if f and f != net and os.path.isfile(os.path.join(root, f)) and sha(os.path.join(root, f), 8) == r['sha'][:8] and not _tool(root, 's1_check.py', name, f, *v)[0]: rc, via = 0, f' ({r["name"]} {f}, the drawing before the changes that `lock` lists)'; break
            out.append((name, 'FAIL' if rc else 'PASS', f'{name} {" ".join(v)}' + (f': {why}' if rc else via))); continue
        if name == 'audit-mutate':
            if cfg.get('board'):
                brds = cfg['board']
            else:
                try:
                    brds = sorted({b for b, _ in audit_netlist.read(os.path.join(root, net))[0] if b})
                except OSError as e:
                    out.append((name, 'FAIL', f'cannot read {net}: {e}'))
                    continue
            brds = brds if len(brds) > 1 else brds[:1] or [None]; said, st = [], 'NONE'
            for b in brds:      # it changes one part of one board at a time
                rc, o, why = _tool(root, 'audit_mutate.py', name, net, *(['--board', b] if b else [])); tag = f'{b}: ' if len(brds) > 1 else ''
                if rc and 'at least one R' in why: said.append(tag + 'no resistor to change'); continue
                esc = [l.split('  ')[0] for l in o if l.endswith('ESCAPE!')]; score = next((l for l in o if l.startswith('Mutation score')), '')
                said.append(tag + (score or why) + (': not caught: ' + ', '.join(esc) if esc else '')); st = 'FAIL' if rc or st == 'FAIL' else 'PASS'
            out.append((name, st, ' | '.join(said))); continue
        st, msg = _netgen(root, text) if name == 'netgen' else _audit_diff(root, text) if name == 'audit-diff' else ('', '')
        out.append((name, st or 'MISSING', msg or _how(name, root, cfg, net)))
    return out
