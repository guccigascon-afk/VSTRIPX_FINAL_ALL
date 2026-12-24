"""gmk.gate.s1_gate — the five checks of the netlist and the solver that S1 and S3 ask for: bom-diff, netgen (two readings of the drawing), op-compare, audit-mutate, audit-diff.
The gate used to run bom-diff only when the Gate had `bom_args:` and said nothing about the others: a 1k in the netlist for a 10k on the drawing was released.
What takes seconds is run here (bom-diff, op-compare, audit-mutate), so it cannot be old; of the other two the report on disk is read."""
import os, re, sys
import audit_netlist
from gmk.core import HERE, net_rows, project_files, read_text, run_cmd, sha

S1 = 'python3 -I kit/tools/extra/s1_check.py'
HOW = {
    'bom-diff': f'type the parts list of the drawing (or `{S1} bom-parse <partslist> -o sources/BOM.csv`), then in the Gate `- bom_args: sources/BOM.csv` (+ `--board`, `--allow`, `--ignore-file` when needed)',
    'netgen': f'read the drawing a second time without looking at the netlist, then `{S1} lvs {{net}} sources/read2.net --save evidence/netgen.txt`; not possible: in the Gate `- netgen: NONE <reason>`',
    'op-compare': 'type the voltages that the maker prints into tp.tsv (node, expected_v, tol_v), then in the Gate `- op_args: tp.tsv --models spice/models.lib --map sync_map.tsv`; nobody prints any: `- op_args: NONE <reason>`',
    'audit-diff': '`gmk.py audit-diff {net} --models spice/models.lib --map sync_map.tsv --in <IN> --out <OUT> --levels -10,0,10 > evidence/audit_diff.txt`',
}

def _tool(root, script, *args):
    r = run_cmd([sys.executable, os.path.join(HERE, 'extra', script), *args], default_timeout=120.0, cwd=root); o = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode, o, ' | '.join(x.replace('FAIL ', '', 1) for x in o if x.startswith('FAIL'))[:300] or f'rc {r.returncode}: {" | ".join(o[-1:])[:200]}'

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
        for p, s in nets:
            on = [q for q in (os.path.join(root, p), *project_files(root, os.path.basename(p), ())) if os.path.isfile(q)]
            if (p, s) not in mine and not any(sha(q, 8) == s for q in on): return 'FAIL', f'STALE {n}: {p} is not the file that was compared ({s}); run its `# cmd` again'
        if res[-1:] != ['Result: Circuits match uniquely.'] or not re.search(r'^=> PASS lvs\s*\Z', b, re.M): return 'FAIL', f'{n}: the two readings do not match ({res[-1] if res else "no result"})'
        good = f'{n}: {nets[0][0]} = {nets[1][0]}'
    return ('PASS', good) if good else ('', '')

def _audit_diff(root, text):
    """-> (state, message). Its verdict (FAIL, MODEL GAP, ACCEPT) is judged with the cited evidence; here: is there one of this circuit at all."""
    now = [r['sha'][:8] for r in net_rows(text)][-1:]; old = ''
    for f in project_files(root, 'audit_diff*'):
        if not os.path.isfile(f) or not f.lower().endswith(('.txt', '.log')): continue
        n = os.path.relpath(f, root).replace(os.sep, '/'); b = read_text(f); v = re.findall(r'^=> (PASS|FAIL|MODEL GAP) audit-diff', b, re.M); on = re.findall(r'^# netlist \S+ sha256 ([0-9a-f]{8})', b, re.M)
        if not v or 'LAYER 1A' not in b: old = old or f'{n} holds no whole audit-diff run'; continue
        if on and now and now[0] not in on: old = f'STALE {n}: made on another netlist ({on[0]})'; continue
        return 'PASS', f'{n} (=> {v[-1]}' + ('' if on else ', it names no netlist') + ')'
    return ('FAIL', old) if old else ('', '')

def s1_evidence(root, cfg, text, net, which=('bom-diff', 'netgen', 'op-compare', 'audit-mutate', 'audit-diff')):
    """-> [(name, 'PASS' | 'FAIL' | 'NONE' | 'MISSING', message)]. NONE = the Gate says why it cannot be had (netgen, op-compare)."""
    board = ['--board', cfg['board'][0]] if len(cfg.get('board') or []) == 1 else []; out = []
    for name in which:
        key = {'bom-diff': 'bom_args', 'op-compare': 'op_args', 'netgen': 'netgen'}.get(name); v = cfg.get(key) or []
        if v and v[0].upper() == 'NONE':
            if name == 'bom-diff': out.append((name, 'FAIL', '`bom_args: NONE` is no answer: the values stand on the drawing; ' + HOW[name]))
            elif len(v) < 3: out.append((name, 'FAIL', f'`- {key}: NONE` without a reason'))
            else: out.append((name, 'NONE', ' '.join(v)))
            continue
        if name in ('bom-diff', 'op-compare') and v:
            brd = board if name == 'op-compare' and '--board' not in v else []
            rc, _, why = _tool(root, 's1_check.py', name, net, *v, *brd); via = ''
            for r in net_rows(text)[:-1] if rc and name == 'bom-diff' else []:      # a mod is no longer the drawing: the netlist it started from is; the change table of `lock` holds the rest
                f = r['file'] or ''
                if f and f != net and os.path.isfile(os.path.join(root, f)) and sha(os.path.join(root, f), 8) == r['sha'][:8] and not _tool(root, 's1_check.py', name, f, *v)[0]: rc, via = 0, f' ({r["name"]} {f}, the drawing before the changes that `lock` lists)'; break
            out.append((name, 'FAIL' if rc else 'PASS', f'{name} {" ".join(v)}' + (f': {why}' if rc else via))); continue
        if name == 'audit-mutate':
            brds = cfg.get('board') or sorted({b for b, _ in audit_netlist.read(os.path.join(root, net))[0] if b}); brds = brds if len(brds) > 1 else brds[:1] or [None]; said, st = [], 'NONE'
            for b in brds:      # it changes one part of one board at a time
                rc, o, why = _tool(root, 'audit_mutate.py', name, net, *(['--board', b] if b else [])); tag = f'{b}: ' if len(brds) > 1 else ''
                if rc and 'at least one R' in why: said.append(tag + 'no resistor to change'); continue
                esc = [l.split('  ')[0] for l in o if l.endswith('ESCAPE!')]; score = next((l for l in o if l.startswith('Mutation score')), '')
                said.append(tag + (score or why) + (': not caught: ' + ', '.join(esc) if esc else '')); st = 'FAIL' if rc or st == 'FAIL' else 'PASS'
            out.append((name, st, ' | '.join(said))); continue
        st, msg = _netgen(root, text) if name == 'netgen' else _audit_diff(root, text) if name == 'audit-diff' else ('', '')
        out.append((name, st or 'MISSING', msg or HOW[name].replace('{net}', net)))
    return out
