"""gmk.gate.commands — check, lock, init, and manifest CLI commands."""
"""gmk.gate — check, lock, init, release_verdict_bad. Tách từ gmk.py (0.13.8, Bước 2 / 1B); logic giữ nguyên."""
import os, re, shutil, sys
from gmk.core import read_text, _cap_audit
from gmk.core import (
    json_schema_v1, usage_exit, CURVE_TYPES, ART, EXIT_ACCEPT_PENDING, EXIT_FAIL, EXIT_PASS, curve_evidence_err, block_value_conflicts, lib_cards, HERE, KIT, VERSION, dsp_stamp, find_ledger, gate_cfg, last_block, load_manifest, manifest_scan, net_rows, OPENED, page_ok, parse_dsp_stamp, project_files, REMOVED, resolve_vdl_base, run_cmd, schematic_gate, section, sha,
)
from gmk.anchor import parse_targets
from gmk.spice import lib_tags
from gmk.sources import _sources_audit, src_cover
import audit_netlist


from gmk.gate.approvals import (
    _pfloat, _has_valid_accept, _inside, _load_approvals, _is_externally_approved, _is_partitioned_dsp, _generated_dk_headers, accept_lines, strip_fences,
)
from gmk.gate.validators import (
    CPU_FAIL, cpu_report, _validate_verify_cpp, _validate_audit4b, _validate_cpu, _validate_pluginval, _validate_hph, hph_files, vst3_sha, audit4b_coverage, has_core_curve, release_verdict_bad,
)
from gmk.gate.bridge_gate import _regen_generated, _release_stages, _bridge_gate, _constant_product, superseded_lines
from gmk.gate.wrapper_gate import wrapper_lines

XFMR_FIT = re.compile(r'\w+_(LM|SAT|BS|BR|HC|K|C)')                 # transformer constants that a curve or a measurement decides
BOUND_TXT = re.compile(r"\b(?:at (?:least|most)|min(?:\.|imum)?(?!\w)|max(?:\.|imum)?(?!\w)|or more|no less than|(?:no more than|less than|under|below)\s*[\d.,]+\s*%\s*(?:THD|distortion|méo)|(?:THD|distortion)\s*(?:no more than|less than|under|below)\s*[\d.,]+\s*%|toi (?:thieu|da))|tối (?:thiểu|đa)|ít nhất|(?:(?<![-=<>])[<>]=?|[≤≥])\s*[\d.,]+(?!\s*%(?!\s*(?:THD|distortion|méo))|[\d.,])|(?:\+/-|±)\s*[\d.]+\s*dB", re.I)      # a percentage counts only as distortion: "halves within ≤3 %" is a measurement


def gap_unwritten(report, ledger):
    """What a `MODEL GAP` verdict of audit-diff says that no `MODEL GAP` line of DECISIONS.md does: the largest dB figure of each part (response, each level), rounding allowed. [] = written; ['-'] = no such line and no figure."""
    from decimal import Decimal, ROUND_HALF_UP
    v = re.search(r'^=> MODEL GAP([^\n]*)', report, re.M)
    if not v: return []
    led = [l for l in ledger.splitlines() if 'MODEL GAP' in l]; have = [x for l in led for x in re.findall(r'(?<![\w.])\d+(?:\.\d+)?', l)]
    figs = [max(f, key=Decimal) for f in (re.findall(r'(\d+(?:\.\d+)?) dB(?!u)', p) for p in v.group(1).split(' | ')) if f]
    if not led: return figs or ['-']
    def _matches(f_s, h_s):
        if '.' not in h_s and Decimal(f_s) < 10:
            return False
        nd = len(h_s.partition('.')[2])
        prec = Decimal('1') if nd == 0 else Decimal('1').scaleb(-nd)
        return Decimal(f_s).quantize(prec, rounding=ROUND_HALF_UP) == Decimal(h_s)
    return [f for f in figs if not any(_matches(f, h) for h in have)]


def _plugin_pluginval_errs(root):
    """0.16.32 (G5): a plugin product (root CMakeLists.txt with juce_add_plugin, or a root *.jucer) needs a passing pluginval log on disk even when the last block cites no .vst3
    (deleting evidence/pluginval*.txt used to PASS, X16). Every pluginval*.txt|log outside superseded/ must be strictness 10 SUCCESS with no FAILED line. -> [error]"""
    import glob
    cm = os.path.join(root, 'CMakeLists.txt')
    try:
        if glob.glob(os.path.join(glob.escape(root), '*.jucer')):
            is_plugin = True
        elif os.path.isfile(cm):
            with open(cm, encoding='utf-8', errors='replace') as _fh:
                is_plugin = 'juce_add_plugin' in _fh.read()
        else:
            is_plugin = False
    except OSError: is_plugin = False
    if not is_plugin: return []
    logs = [f for f in project_files(root, 'pluginval*') if os.path.isfile(f) and f.lower().endswith(('.txt', '.log'))]
    if not logs: return ['plugin product (juce_add_plugin / .jucer in the Project root) without a pluginval log: run pluginval --strictness-level 10 and keep evidence/pluginval*.txt']
    errs = []
    for f in logs:
        with open(f, encoding='utf-8', errors='replace') as _fh:
            errs += _validate_pluginval(_fh.read(), os.path.relpath(f, root).replace(os.sep, '/'), root)
    return errs

def _opt_val(a, flag):
    """Value after `flag`; a flag with no value is one `FAIL` line (rc 1), not an IndexError traceback (0.16.32)."""
    i = a.index(flag)
    if i + 1 >= len(a) or not a[i + 1] or a[i + 1].startswith('--'): usage_exit(f'FAIL {flag} needs an argument (gmk.py check --help: gmk.py check [--root P] [--decisions F] [--release] [--allow-accept] [--approvals FILE] [--json])', rc=EXIT_FAIL)
    return a[i + 1]

def split_eq(a):
    """`--flag=value` -> `--flag value`: the = form was dropped without a word"""
    return [y for x in a for y in (x.split('=', 1) if re.match(r'--[a-z][\w-]*=', x) else [x])]

def cmd_check(a):
    a = split_eq(a)
    try:
        return _cmd_check(a)
    except UnicodeDecodeError as e:      # 0.16.32: the named files are checked in _cmd_check; any other input file that is not UTF-8 is one FAIL line, not a traceback
        usage_exit(f'FAIL an input file is not valid UTF-8 ({e.reason} at byte {e.start}): fix the file encoding (netlist, DECISIONS.md, sync_map, models.lib, evidence)', rc=EXIT_FAIL)

def _cmd_check(a):
    """gmk.py check [--root P] [--decisions F] [--release] [--allow-accept] [--approvals FILE] [--json]
    Machine gate + handoff block. --release adds: no PROXY model in lib:, no PLACEHOLDER fixture, dsp: declared,
    last block fully filled, S5-step-3 evidence files cited (verify_cpp*, audit4b*, cpu*, pluginval* if a .vst3 is cited).
    Unapproved ACCEPT entries in --release exit rc=2 (ACCEPT_PENDING) unless --allow-accept or matching APPROVALS.tsv."""
    global JSON_OUT
    a = list(a)
    rel_gate = '--release' in a; JSON_OUT = '--json' in a; allow_accept = '--allow-accept' in a
    approvals_path = None
    if '--approvals' in a:
        approvals_path = _opt_val(a, '--approvals'); ai = a.index('--approvals'); del a[ai:ai + 2]
    a = [x for x in a if x not in ('--release', '--json', '--allow-accept')]
    root = _opt_val(a, '--root') if '--root' in a else '.'
    out, bad, todo = [], 0, []
    unapproved_acc = 0
    def line(k, v, ok):
        nonlocal bad
        out.append(f'{k:11s} {v}'); bad += ok is False
    man = os.path.join(KIT, 'MANIFEST')
    if os.path.exists(man):
        with open(man, encoding='utf-8') as _fh:
            man_lines = [l for l in _fh if l.strip()]
        diff = [p for p, h in (l.split() for l in man_lines)
                if not os.path.exists(os.path.join(KIT, p)) or sha(os.path.join(KIT, p)) != h]
        listed = {l.split()[0] for l in man_lines}
        diff += sorted(f'{u} (unlisted)' for u in manifest_scan() - listed)
    else:
        diff = ['MANIFEST']
    line('kit', f'{VERSION} ' + ('MANIFEST ok' if not diff else f'FAIL changed: {" ".join(diff)}'), not diff)
    if os.path.exists(os.path.join(root, 'AGENTS.md')):
        out.append(f'{"note":11s} AGENTS.md trong Project là bản sao cũ; luật nằm ở plugin, xoá được')
    dec, err = find_ledger(root, _opt_val(a, '--decisions') if '--decisions' in a else None)
    if err: line('DECISIONS', err, False); return finish(out, bad, todo, release=rel_gate)
    line('DECISIONS', os.path.basename(dec), True)
    try:
        with open(dec, encoding='utf8') as _fh:
            text = _fh.read()
    except UnicodeDecodeError as e: line('DECISIONS', f'FAIL {os.path.basename(dec)} is not valid UTF-8 ({e.reason} at byte {e.start}): it is a text file', False); return finish(out, bad, todo, release=rel_gate)
    approvals = _load_approvals(root, approvals_path)
    if approvals_path and os.path.isfile(approvals_path) and _inside(root, approvals_path):
        line('ACCEPT', f'FAIL --approvals {approvals_path} is inside the Project tree (agent-writable); keep it outside {root}', False)
    for acc_s in accept_lines(text):          # 0.16.32: the same fence rule as the verdict check (approvals.accept_lines)
        m_a = re.match(r'ACCEPT\s+(\S+)\s+sha256=([0-9a-f]{8,64})\b', acc_s, re.I)
        if m_a:
            target_tok, claimed_sha = m_a.group(1), m_a.group(2).lower()
            norm = os.path.normpath(target_tok.replace('\\', '/')).replace('\\', '/')
            fp = None
            if norm not in ('', '.', '..') and not os.path.isabs(target_tok) and not norm.startswith('../'):
                cand = os.path.join(root, norm)
                if os.path.isfile(cand):
                    fp = cand
                else:
                    cand2 = os.path.join(root, os.path.basename(norm))
                    if os.path.isfile(cand2):
                        fp = cand2
            if not fp or not claimed_sha or not sha(fp, 64).lower().startswith(claimed_sha):
                line('ACCEPT', f'FAIL {acc_s} (sha256 mismatch or file missing)', False)
                continue
        approved = bool(m_a and _is_externally_approved(root, m_a.group(1), approvals))
        if approved:
            line('ACCEPT', acc_s + ' [APPROVED via APPROVALS.tsv]', True)
        else:
            unapproved_acc += 1
            line('ACCEPT', acc_s, True)
    cfg = gate_cfg(text)
    maps = sorted({os.path.join(root, m) for m in (cfg.get('map') or [])} | {os.path.join(root, f) for f in os.listdir(root) if re.fullmatch(r'sync_map.*\.tsv', f)}
                  | {os.path.join(root, d.split('+')[1].split('@')[0]) for d in (cfg.get('dsp') or []) if '+' in d})
    tags = {}
    for m in maps:
        if not os.path.exists(m): line('fixture', f'FAIL map {os.path.relpath(m, root)} missing', False); continue
        with open(m, encoding='utf8') as _fh:
            map_lines = _fh.readlines()
        for l in map_lines:
            c = l.rstrip('\n').split('\t')
            if len(c) >= 2 and c[1].strip() == '-' and not c[0].startswith('#'):
                t = next((k for k in ('PLACEHOLDER', 'PROXY', 'BOUND', 'UNVERIFIED') if k in ' '.join(c[2:]).upper()), 'có nguồn')
                if t not in ('BOUND', 'PLACEHOLDER') and len(c) >= 5 and c[4].strip() and XFMR_FIT.fullmatch(c[0].strip()) and (b_ := BOUND_TXT.search(c[2])):      # MP566, 25/12: "at least 2.0 H" and "+/-1.5 dB at 30 Hz" went in as the inductance: 2.65 dB off
                    line('fixture', f'FAIL {c[0].strip()}: the source text gives a bound ("{b_[0].strip()}"), not a value, and the row does not say so. Fit the response graph of the maker (dk fit --xfmr {c[0].rsplit("_", 1)[0]} --fr), or write BOUND in the status column', False)
                tags.setdefault(t, []).append(c[0])
    if tags: out.append(f'{"fixture":11s} ' + ' | '.join(f'{k} {len(v)}' + (f' ({" ".join(v[:6])})' if k != 'có nguồn' else '') for k, v in sorted(tags.items())))
    if rel_gate and 'PLACEHOLDER' in tags: line('release', f'FAIL PLACEHOLDER fixture in --release: {" ".join(tags["PLACEHOLDER"][:8])}', False)
    nb = [n_ for n_ in tags.get('BOUND', []) if not any(re.search(rf'(?<!\w){re.escape(n_)}(?!\w)', l_) for l_ in text.splitlines())] if rel_gate else []
    if nb: line('release', f'FAIL BOUND fixture(s) not named in DECISIONS.md: {" ".join(nb[:8])}. Write what the bound costs (ac --sens from the bound to a likely value) and which sources were opened for a graph', False)
    src_path = os.path.join(root, (cfg.get('sources') or ['sources/manifest.tsv'])[0])
    has_manifest = bool(cfg.get('sources')) or os.path.exists(src_path)
    manifest, m_errs = load_manifest(src_path, root) if has_manifest else ({}, [])
    kit_ledger = load_manifest(os.path.join(HERE, 'sources', 'manifest.tsv'), HERE)[0]   # ids of kit models (audio_std.lib)
    if has_manifest:
        src_rel_disp = os.path.relpath(src_path, root).replace(os.sep, '/')
        line('sources', f'{src_rel_disp}: ' + (f'PASS ({len(manifest)} entries)' if not m_errs else 'FAIL ' + ' | '.join(m_errs)), not m_errs)
    st_s, msg_s = schematic_gate(text, manifest, root)           # a circuit nobody read from a drawing may be worked on, never released
    if st_s == 'guessed': msg_s = f'wiring GUESSED: {msg_s}' + (' (a guessed circuit is never released: open the drawing and name it in `- schematic: <id>`)' if rel_gate else '')
    line('schematic', msg_s if st_s == 'ok' else ('FAIL ' if rel_gate else 'WARN ') + msg_s, st_s == 'ok' or not rel_gate)
    proxy_lib = []
    if rel_gate and not cfg.get('lib'):
        line('release', 'FAIL no lib: in Gate (a release requires spice/models.lib in Gate)', False)
    for lp in cfg.get('lib') or []:                       # Gate `lib:` = SPICE model library(ies): every model needs a sourced tag
        lpp = os.path.join(root, lp)
        if not os.path.exists(lpp): line('models', f'FAIL lib {lp} missing', False); continue
        by, s_errs = {}, []
        for n_, t_ in sorted(lib_tags(lpp).items()):
            st_ = t_['status'] if t_['status'] and t_['src'] else 'UNTAGGED'
            by.setdefault(st_, []).append(n_)
            if has_manifest and st_ != 'UNTAGGED':
                sid = t_['src']
                if sid not in manifest and sid not in kit_ledger:
                    s_errs.append(f'{n_}: src={sid} not in manifest (Project or kit)')
                elif st_ == 'VERIFIED':
                    ent = manifest.get(sid) or kit_ledger[sid]
                    if ent['kind'] not in OPENED: s_errs.append(f'{n_}: VERIFIED requires kind=file or drawing (got {ent["kind"]})')
                    if not page_ok(ent['page']): s_errs.append(f'{n_}: VERIFIED requires page/coord in manifest')
        msg = f'{lp}: ' + ' | '.join(f'{k} {len(v)}' + (f' ({" ".join(v[:6])})' if k != 'VERIFIED' else '') for k, v in sorted(by.items()))
        proxy_lib.extend(by.get('PROXY', []))                # --release: judged below, once the netlist says which board uses them (L39)
        if 'UNTAGGED' in by: msg += '  FAIL: `* gmk: STATUS src=<source>` required'
        if s_errs: msg += '  FAIL: ' + '; '.join(s_errs)
        line('models', msg, 'UNTAGGED' not in by and not s_errs)
    # (gap entries are tracked in DECISIONS.md without arbitrary semicolon-count gating)
    rows = net_rows(text)
    net = (cfg.get('netlist') or [None])[0] or (rows[-1]['file'] if rows else None)
    if not net and rows and os.path.isdir(os.path.join(root, 'netlist')):
        cand = [os.path.join('netlist', f) for f in sorted(os.listdir(os.path.join(root, 'netlist'))) if f.endswith('.net')]
        net = next((c for c in cand if sha(os.path.join(root, c), 8) == rows[-1]['sha']), cand[0] if len(cand) == 1 else None)
    if not net: line('netlist', 'FAIL no netlist: run gmk.py lock <netlist.net>', False); return finish(out, bad, todo, release=rel_gate)
    netp = os.path.join(root, net)
    h = sha(netp, 8) if os.path.exists(netp) else None
    if h:
        try:
            with open(netp, encoding='utf8') as _fh:
                _fh.read()
        except UnicodeDecodeError as e: line('netlist', f'FAIL {net} is not valid UTF-8 ({e.reason} at byte {e.start}): a netlist is a text file', False); return finish(out, bad, todo, release=rel_gate)
    if rel_gate and proxy_lib and os.path.exists(netp):    # L39: a PROXY stand-in blocks a release only where the shipped model uses it (Gate `board:`); other boards (e.g. a VU meter) are listed, not hidden
        rows_n, _e = audit_netlist.read(netp); gb = set(cfg.get('board') or [])
        in_g = {v for (b_, _r), (_t, v, _p) in rows_n.items() if not gb or b_ in gb}; off = {}
        for (b_, r_), (_t, v, _p) in rows_n.items():
            if v in proxy_lib and v not in in_g: off.setdefault(v, set()).add(b_)
        hit = sorted(n_ for n_ in proxy_lib if n_ in in_g)
        if hit: line('release', f'FAIL PROXY model(s) used on the Gate board {"/".join(sorted(gb)) or "(all)"}: {" ".join(hit)}', False)
        if off: out.append(f'{"release":11s} PROXY off the Gate board (not in the shipped signal path): ' + '; '.join(f'{n_} on {"/".join(sorted(b_))}' for n_, b_ in sorted(off.items())))
        unused = sorted(n_ for n_ in proxy_lib if n_ not in in_g and n_ not in off)
        if unused: line('release', f'FAIL PROXY model(s) in the lib but used by no part: {" ".join(unused)} (remove them or use them)', False)
    if os.path.exists(netp):          # 0.14.1: VERIFIED <=> curve-check evidence, for the curve-checkable models the Gate board uses
        rows_v, _e = audit_netlist.read(netp); gb_v = set(cfg.get('board') or [])
        used_v = {v for (b_, _r), (_t, v, _p) in rows_v.items() if not gb_v or b_ in gb_v}
        v_err, v_ok, v_nochan = [], [], []
        for lp_ in cfg.get('lib') or []:
            lpp_ = os.path.join(root, lp_)
            if not os.path.exists(lpp_): continue
            cards_ = lib_cards(lpp_)
            for n_, t_ in sorted(lib_tags(lpp_).items()):
                if t_['status'] == 'VERIFIED' and n_ in used_v and cards_.get(n_, ('',))[0] in CURVE_TYPES:
                    e_ = curve_evidence_err(root, lpp_, n_)
                    (v_err.append(e_) if e_ else v_ok.append(n_))
                elif t_['status'] == 'VERIFIED' and n_ in used_v: v_nochan.append(n_)
        if v_nochan: out.append(f'{"verified":11s} WARN VERIFIED without a curve-check channel (class has none: datasheet point spec only, no curve evidence): {" ".join(v_nochan)}')
        if v_err or v_ok: line('verified', (f'{len(v_ok)} model(s) with curve-check evidence' if not v_err else '') + ('FAIL ' + ' | '.join(v_err) if v_err else ''), not v_err)
    ok = bool(h and rows and rows[-1]['sha'] == h)
    old_row = next((r_ for r_ in rows[:-1] if r_['sha'] == h), None) if (h and rows and not ok) else None
    line('netlist', f'{rows[-1]["name"] if rows else "?"} {net} {h or "MISSING"}'
         + ('' if ok else f'  FAIL Gate `netlist: {net}` is the older locked {old_row["name"]} {h}; the last lock is {rows[-1]["name"]} '
                          f'{rows[-1]["sha"]} `{rows[-1]["file"] or "?"}`: point the Gate line at it (0.15.3)' if old_row
                          else '  FAIL file changed after lock (or not locked): gmk.py lock'), ok)
    def run(tool, *args):
        r = run_cmd([sys.executable, os.path.join(HERE, tool), *args], default_timeout=120.0, cwd=root)
        return r.returncode == 0, (r.stdout + r.stderr).strip().splitlines()
    if h:
        ok, o = run('audit_netlist.py', net)
        fail_txt = ' | '.join(x[5:] for x in o if x.startswith('FAIL '))[:400] or ' | '.join(o[-3:])[:400]
        line('audit', 'PASS' if ok else 'FAIL | ' + fail_txt, ok)
    if cfg.get('wire_args') and h: line('S1 wire-diff', f'FAIL {REMOVED["wire-diff"]}', False)      # an old Gate key
    if h:
        from gmk.gate.s1_gate import s1_evidence      # E1 H6: each check that is missing is named; only --release refuses
        for n_, st_, msg_ in s1_evidence(root, cfg, text, net, ('bom-diff', 'netgen', 'op-compare', 'audit-mutate', 'audit-diff') if rel_gate else ('bom-diff', 'netgen', 'op-compare', 'audit-diff')):
            soft = st_ == 'NONE' or st_ == 'MISSING' and not rel_gate
            line(f'S1 {n_}', ('NOT RUN: ' if soft else 'FAIL missing: ' if st_ == 'MISSING' else f'{st_} ') + msg_, soft or st_ == 'PASS')
    tgt_map = {}
    for tp_ in cfg.get('targets') or []:                   # 0.15.0: optional Layer 5 External Reality Anchor (`targets:` in Gate)
        tpp_ = os.path.join(root, tp_)
        trows_, terrs_ = parse_targets(tpp_, root, manifest if has_manifest else None, kit_ledger)
        if terrs_:
            line('anchor', f'{tp_}: FAIL ' + '; '.join(terrs_[:3]), False)
        else:
            nf_ = sum(1 for x in trows_ if x['role'] == 'fit'); nh_ = sum(1 for x in trows_ if x['role'] == 'holdout')
            tgt_map[os.path.normpath(tp_).replace('\\', '/')] = sha(tpp_, 8)   # 0.15.2: key = path relative to root (basename collided)
            line('anchor', f'{tp_}: {len(trows_)} row(s) (fit={nf_}, holdout={nh_})', True)
    board = (cfg.get('board') or [None])[0]
    for d in cfg.get('dsp') or []:
        d, at, b = d.rpartition('@') if '@' in d else (d, '', board)
        if at and not b: line('check_sync', f'FAIL "{d}@" has no board name', False); continue
        hdr, _, mp = d.partition('+')
        ok, o = run('check_sync.py', net, hdr, *([mp] if mp else []), *(['--board', b] if b else []))
        fails = [x for x in o if x.startswith(('FAIL', 'AMBIGUOUS'))]
        skip = [x for x in o if x.startswith('SKIPPED')]
        line('check_sync', f'{hdr}{"@" + b if b else ""}: {o[-1] if o else "no output"}'
             + ''.join(f'\n{"":12s}{x}' for x in (fails[:-1][:8] + skip[:8])), ok)
    if not cfg.get('dsp'):
        if rel_gate: line('release', 'FAIL no dsp: in Gate (a release ships DSP headers checked against the netlist)', False)
        else: out.append(f'{"check_sync":11s} NOT RUN (no dsp: in Gate, HW phase)')
    known = {r['sha'] for r in rows}
    blk = last_block(text)
    for c_ in block_value_conflicts(text, blk, netp, set(cfg.get('board') or []), os.path.basename(dec)): line('block-table', 'FAIL ' + c_, False)
    head = blk.strip().splitlines()[0][4:] if blk.strip() else None
    from gmk.stage import _holes, _is_ear_mod_diff, _strip_holes
    holes = _holes(blk)
    if holes: todo.append(f'block cuối còn {len(holes)} ô chưa điền: ' + ', '.join(sorted(set(holes)))[:200])
    if holes and rel_gate: line('release', f'FAIL last block has {len(holes)} unfilled <…> cells', False)
    seen = set()
    for tok in re.findall(r'[\w./\\-]+\.(?:' + ART + r')\b', _strip_holes(blk)):
        if tok in seen or tok.endswith('.net') or 'superseded' in tok.replace('\\', '/').split('/'): continue
        seen.add(tok); f = os.path.join(root, tok)
        if not os.path.isfile(f) and not (tok.lower().endswith('.vst3') and os.path.isdir(f)): line('bằng chứng', f'FAIL {tok} cited in the last block, file missing', False); continue
        if f.lower().endswith(('.wav', '.png', '.aif', '.aiff', '.flac', '.vst3', '.zip')): out.append(f'{"bằng chứng":11s} {tok}'); continue
        lines = read_text(f).splitlines()
        latest_sha = rows[-1]['sha'] if rows else None
        m = None
        for ln_ in lines[:5]:
            if 'netlist' in ln_:
                m = re.search(r'sha256\s+([0-9a-f]{8,64})', ln_)
                if m: break
        if m and m.group(1)[:8] not in known:
            line('bằng chứng', f'FAIL {tok} made on netlist {m.group(1)[:8]}, not in the ledger', False); continue
        if m and rel_gate and latest_sha and m.group(1)[:8] != latest_sha:
            line('bằng chứng', f'FAIL {tok} made on netlist {m.group(1)[:8]}, expected latest {latest_sha}', False); continue
        v = [l for l in lines if l.startswith('=>') or 'NGHE RA' in l]
        out.append(f'{"bằng chứng":11s} {tok}' + (f'  {v[-1].strip()}' if v else ''))
    if rel_gate:   # S5 step 3 + C2/H1/H2/H8: verify evidence content, latest netlist sha, UNVERIFIED D2 docs, and last block status
        latest_sha = rows[-1]['sha'] if rows else None
        if head and ('GAP' in head.upper() or not re.search(r'\bPASS\b', head) or ('chờ ABX' in blk and 'ACCEPT' not in blk)):
            line('release', f'FAIL last block status is not PASS ({head[:60]})', False)
        if os.path.exists(netp) and any(u for u in (cfg.get('lib') or [])):
            rows_n, _e = audit_netlist.read(netp); gb = set(cfg.get('board') or [])
            used_gate = {v for (b_, _r), (_t, v, _p) in rows_n.items() if not gb or b_ in gb}
            unver_used = sorted({n_ for lpp_ in (os.path.join(root, lp_) for lp_ in (cfg.get('lib') or [])) if os.path.exists(lpp_)
                                 for n_, t_ in lib_tags(lpp_).items() if t_['status'] == 'UNVERIFIED' and n_ in used_gate})
            d2_lines = [l_ for l_ in text.splitlines()
                        if re.search(r'\b(?:curve-check|ear|VERIFIED|ACCEPT)\b|BỎ QUA|Ngoài đường', l_)]
            missing_d2 = [n_ for n_ in unver_used if not any(n_ in l_ for l_ in d2_lines)]
            if missing_d2:
                line('release', f'FAIL UNVERIFIED model(s) on Gate board missing from DECISIONS.md (ghi tên model kèm curve-check / ear / BỎ QUA): {" ".join(missing_d2)}', False)
        need = [('verify_cpp', 'dk verify-cpp --oracle-spice'), ('audit4b', 'audit-4b'), ('cpu', 'CPU table')]
        cur_dsp, dsp_errs = dsp_stamp(root, cfg)           # 0.14.1: evidence must be made on the DSP source that ships
        if cur_dsp is None: line('release', 'FAIL no dsp_src: in Gate (a release stamps the DSP source files its evidence was made on: `- dsp_src: source/*`)', False)
        elif dsp_errs: line('release', 'FAIL dsp_src/lib: ' + '; '.join(dsp_errs), False)
        if any(t.lower().endswith('.vst3') for t in seen): need.append(('pluginval', 'pluginval'))
        else:
            for em in _plugin_pluginval_errs(root): line('release', f'FAIL {em}', False)
        if tgt_map: need.append(('anchor', 'anchor'))
        matched_targets = set()
        a4b_bodies = []
        cpu_max_pct = CPU_FAIL
        if cfg.get('cpu_max_pct'):
            cm_v = _pfloat(cfg['cpu_max_pct'][0])
            if cm_v is not None and cm_v > 0: cpu_max_pct = min(cm_v, CPU_FAIL)   # Gate may only tighten the ceiling
        for stem, what in need:
            hit = [t for t in seen if re.fullmatch(stem + r'[\w.-]*\.(?:txt|log|csv|json|md)', os.path.basename(t), re.I)
                   and os.path.isfile(os.path.join(root, t)) and os.path.getsize(os.path.join(root, t)) > 0]
            if not hit: line('release', f'FAIL no evidence file for {what}: cite {stem}*.txt|log|csv|json|md (non-empty) in the last block', False)
            else:
                for t_ in hit:
                    fp_ = os.path.join(root, t_)
                    bn_ = os.path.basename(t_)
                    body_ = read_text(fp_)
                    is_acc_ = _has_valid_accept(fp_, text)
                    if stem in ('verify_cpp', 'audit4b', 'anchor') and latest_sha:
                        m_sha = re.search(r'netlist\s+\S+\s+sha256\s+([0-9a-f]{8,64})', '\n'.join(body_.splitlines()[:5]))
                        if not m_sha or m_sha.group(1)[:8] != latest_sha:
                            line('release', f'FAIL {bn_} missing latest netlist sha256 ({latest_sha})', False)
                    if stem == 'anchor':
                        mt_ = re.search(r'targets\s+(\S+)\s+sha256\s+([0-9a-f]{8})', '\n'.join(body_.splitlines()[:5]))
                        if not mt_ or not re.search(r'^=>\s*PASS\b', body_, re.M):
                            line('release', f'FAIL {bn_} missing anchor `=> PASS` or targets sha256', False)
                        elif mt_.group(1) not in tgt_map:
                            line('release', f'FAIL {bn_}: targets file {mt_.group(1)} not declared in Gate targets:', False)
                        elif tgt_map[mt_.group(1)] != mt_.group(2):
                            line('release', f'FAIL STALE {bn_}: targets file {mt_.group(1)} changed ({mt_.group(2)}->{tgt_map[mt_.group(1)]})', False)
                        else:
                            matched_targets.add(mt_.group(1))
                    if stem == 'verify_cpp':
                        _is_part = _is_partitioned_dsp(root, cfg)
                        _gen_hdrs = _generated_dk_headers(root, cfg)
                        for em in _validate_verify_cpp(body_, bn_, is_partitioned=_is_part, accepted=is_acc_, shipped_dk_headers=_gen_hdrs, root=root):
                            line('release', f'FAIL {em}', False)
                    elif stem == 'audit4b':
                        a4b_bodies.append(body_)
                        for em in _validate_audit4b(body_, bn_, accepted=is_acc_, root=root):
                            line('release', f'FAIL {em}', False)
                    elif stem == 'cpu':
                        _cr = cpu_report(body_)
                        if _cr: line('cpu', _cr, True)
                        for em in _validate_cpu(body_, bn_, max_pct=cpu_max_pct):
                            line('release', f'FAIL {em}', False)
                    elif stem == 'pluginval':
                        for em in _validate_pluginval(body_, bn_, root):
                            line('release', f'FAIL {em}', False)
                    for msg in release_verdict_bad(fp_, text): line('release', f'FAIL {msg}', False)
                    if (re.match(r'audit4b', os.path.basename(t_), re.I) and os.path.isfile(os.path.join(root, 'tests', 'pots_probe.cpp'))
                            and '--dsp' in body_ and not re.search(r'^pots: product ', body_, re.M)):   # 0.16.32 TS-X8: old P1=0.5 evidence had no pot check
                        line('release', f'FAIL {os.path.basename(t_)}: no `pots:` line although tests/pots_probe.cpp exists (re-run audit-4b: --set POT must match the product)', False)
                    if cur_dsp is not None and not dsp_errs:
                        st_ = parse_dsp_stamp(body_)
                        if st_ is None: line('release', f'FAIL STALE {os.path.basename(t_)}: no `# dsp sha256` stamp (re-run the tool; cpu: `gmk.py dsp-stamp` prints the line)', False)
                        elif st_ != cur_dsp:
                            d_ = sorted(f_ for f_ in set(st_) | set(cur_dsp) if st_.get(f_) != cur_dsp.get(f_))
                            line('release', f'FAIL STALE {os.path.basename(t_)}: dsp source changed since evidence ({"; ".join(f"{f_} {st_.get(f_, chr(8212))}->{cur_dsp.get(f_, chr(8212))}" for f_ in d_[:6])})', False)
        if any(re.fullmatch(r'audit4b[\w.-]*\.(?:txt|log|csv|json|md)', os.path.basename(t), re.I)
               and os.path.isfile(os.path.join(root, t)) and os.path.getsize(os.path.join(root, t)) > 0 for t in seen):
            rows_a, _e = audit_netlist.read(netp); gb_a = set(cfg.get('board') or []); rows_a = {ref: (typ, val) for (b_, ref), (typ, val, _p) in rows_a.items() if not gb_a or b_ in gb_a}
            core_ = [ref for ref in rows_a if any(has_core_curve(ref, read_text(m)) for m in maps if os.path.isfile(m))]
            for em in audit4b_coverage(a4b_bodies, rows_a, core_, _constant_product(root, cfg, latest_sha, text)): line('release', f'FAIL {em}', False)
        for t_ in sorted(seen):      # 0.16.2: cited negative-control / audit-diff evidence is read, not just checked for existence
            fp_ = os.path.join(root, t_); bn_ = os.path.basename(t_)
            if not os.path.isfile(fp_) or not bn_.lower().endswith(('.txt', '.log', '.md', '.json', '.csv')): continue
            data_ = bn_.lower().endswith(('.json', '.csv'))
            if re.match(r'negctrl', bn_, re.I) and not data_:
                if not re.search(r'^(?:=>\s*(?:S[ỬUƯ]A|FAIL)\b|FAIL\b)', read_text(fp_), re.M):
                    line('release', f'FAIL {bn_}: a negative control must show the gate FAILing (`=> SỬA` / `FAIL ...`); this file has none', False)
            elif re.match(r'audit_diff', bn_, re.I) and not data_:
                b_ = read_text(fp_)
                if not (re.search(r'LAYER 1A', b_) and re.search(r'LAYER 1C', b_) and re.search(r'\bdGain\b', b_)):
                    line('release', f'FAIL {bn_}: no LAYER 1A / LAYER 1C / dGain table (not an audit-diff output)', False)
                if re.search(r'^=>\s+FAIL\s+audit-diff', re.sub(r'[\u00a0\u1680\u2000-\u200b\u202f\u205f\u3000]+', ' ', b_), re.M) and not _has_valid_accept(fp_, text): line('release', f'FAIL {bn_}: => FAIL audit-diff (dk and ngspice disagree)', False)
                if (gw_ := gap_unwritten(re.sub(r'[\u00a0\u1680\u2000-\u200b\u202f\u205f\u3000]+', ' ', b_), text)): line('release', f'FAIL {bn_}: MODEL GAP not written in the Gap list of DECISIONS.md' + (f' with the figures of this report: {", ".join(gw_)} dB' if gw_ != ['-'] else ''), False)
            elif not bn_.lower().startswith(('negctrl', *(stem for stem, _ in need))) and not (bn_.lower().startswith('ear') and _is_ear_mod_diff(read_text(fp_).splitlines())):      # H5: any other cited file (`ear` of two mod states: the difference is the point)
                for msg in release_verdict_bad(fp_, text, cited=True): line('release', f'FAIL {msg}', False)
        # 0.16.22 (R4 Debt #6): scan on-disk audit_diff* files too so an uncited MODEL GAP / FAIL cannot slip past --release
        _cited_ad = {os.path.realpath(os.path.join(root, t_)) for t_ in seen}
        _all_ad = [p for p in project_files(root, 'audit_diff*', ()) if os.path.isfile(p) and p.lower().endswith(('.txt', '.log', '.md'))]
        def _ad_has_layer1b(t_):
            return bool(
                re.search(r'LAYER 1A', t_) and re.search(r'LAYER 1B', t_) and re.search(r'LAYER 1C', t_)
                and re.search(r'\bdGain\b', t_)
                and not re.search(r'=== LAYER 1B[^\n]*\n+SKIPPED', t_)
                and re.search(r'^=>\s+PASS\b', t_, re.M)
                and not re.search(r'^=>\s+(?:FAIL|S[ỬUƯ]A|NOT)\b', t_, re.M | re.I)
            )
        _norm_ws = lambda s_: re.sub(r'[\u00a0\u1680\u2000-\u200b\u202f\u205f\u3000]+', ' ', s_)
        _has_active_layer1b = any(
            _ad_has_layer1b(_norm_ws(read_text(_p)))
            for _p in _all_ad
            if 'superseded' not in os.path.relpath(_p, root).replace(os.sep, '/').split('/')
        )
        for _adp in _all_ad:
            # 0.16.32 (G4): audit-diff carries no netlist stamp, so superseded FAIL / MODEL GAP still blocks.
            # Exempt LAYER 1B SKIPPED in superseded/ only when an active passing audit-diff already compares LAYER 1B (or ACCEPT).
            _ab = read_text(_adp)
            _ab_norm = _norm_ws(_ab)
            _abn = os.path.relpath(_adp, root).replace(os.sep, '/')
            _in_sup = 'superseded' in _abn.split('/')
            if re.search(r'=== LAYER 1B[^\n]*\n+SKIPPED', _ab_norm):
                if not (_in_sup and _has_active_layer1b) and not _has_valid_accept(_adp, text):
                    line('release', f'FAIL {_abn}: FR not compared (LAYER 1B SKIPPED, an older kit): run audit-diff again, it now compares the response through transistors, tubes and diodes', False)
            if os.path.realpath(_adp) in _cited_ad: continue
            if re.search(r'^=>\s+FAIL\s+audit-diff', _ab_norm, re.M) and not _has_valid_accept(_adp, text):
                line('release', f'FAIL {_abn}: => FAIL audit-diff on disk (uncited in DECISIONS.md)', False)
            if (gw_ := gap_unwritten(_ab_norm, text)):
                line('release', f'FAIL {_abn}: MODEL GAP on disk not written in the Gap list of DECISIONS.md' + (f' with the figures of this report: {", ".join(gw_)} dB' if gw_ != ['-'] else ''), False)
        # hph (tools/extra/hph_check.py): optional, but a report on disk is read whether DECISIONS.md names it or not
        hph_, vst_ = hph_files(root)
        if not hph_: line('hph', 'NOT RUN (optional second VST3 check: tools/extra/hph_check.py <plugin.vst3> --save evidence/hph.txt)', True)
        for f_ in hph_:
            n_ = os.path.relpath(f_, root).replace(os.sep, '/'); b_ = read_text(f_); st_ = parse_dsp_stamp(b_)
            for em in _validate_hph(b_, n_): line('release', f'FAIL {em}', False)
            if cur_dsp is not None and not dsp_errs and st_ != cur_dsp:
                line('release', f'FAIL STALE {n_}: {"no `# dsp sha256` stamp" if st_ is None else "dsp source changed since the report"} (re-run hph_check.py)', False)
            v_ = re.search(r'^# vst3 (.+) sha256 ([0-9a-f]{16})$', b_, re.M); same_ = [p_ for p_ in vst_ if v_ and os.path.basename(p_) == v_.group(1)]
            off_ = [os.path.relpath(p_, root).replace(os.sep, '/') for p_ in same_ if vst3_sha(p_) != v_.group(2)] if same_ else [os.path.basename(p_) for p_ in vst_]
            if off_: line('release', f'FAIL STALE {n_}: not made on {", ".join(off_[:4])} (run hph_check.py on the build that ships; old builds: delete them or move them to superseded/)', False)
        if cur_dsp is not None and not dsp_errs:      # #136: one DSP version in evidence/, cited or not, and in every cited report wherever it lies (a negative control is of a changed DSP on purpose)
            cited_ = {os.path.normpath(t_).replace(os.sep, '/') for t_ in seen if t_.lower().endswith(('.txt', '.log', '.md', '.json', '.csv'))}
            mixed_ = [os.path.relpath(p_, root).replace(os.sep, '/') for p_ in sorted({*project_files(root, '*'), *(os.path.join(root, t_) for t_ in cited_)}, key=os.path.normpath) if os.path.isfile(p_)
                      and (os.path.relpath(p_, root).replace(os.sep, '/') in cited_ or p_.lower().endswith(('.txt', '.log')) and os.path.relpath(p_, root).replace(os.sep, '/').startswith('evidence/')) and not os.path.basename(p_).lower().startswith('negctrl')
                      and parse_dsp_stamp(read_text(p_)) not in (None, cur_dsp)]
            mixed_ = list(dict.fromkeys(mixed_))
            if mixed_: line('release', f'FAIL evidence folder or last block holds reports of another DSP version: {", ".join(mixed_[:6])}' + (f' and {len(mixed_) - 6} more' if len(mixed_) > 6 else '') + ' (run them again, or move them to evidence/superseded/)', False)
        ghi = [(os.path.basename(t_), l_.strip()) for t_ in sorted(seen) if re.match(r'(?:audit4b|ear)', os.path.basename(t_), re.I) and os.path.isfile(os.path.join(root, t_))
               for l_ in read_text(os.path.join(root, t_)).splitlines() if not l_.lstrip().startswith(('#', '=>')) and re.search(r'\bGHI \((?:ABX|xem os-pick)', l_)]
        if ghi: out.append(f'{"ngưỡng tai":11s} {len(ghi)} dòng nằm GIỮA "bỏ qua" và "sửa" (không chặn, không phải "không nghe ra"): ' + ' | '.join(f'{a_}: {re.sub(chr(32) + "+", " ", b_)[:60]}' for a_, b_ in ghi[:4]))   # 0.16.24: passed without a word
        for em in _regen_generated(root, cfg, netp): line('release', f'FAIL {em}', False)
        for em in _release_stages(root, dec): line('release', f'FAIL {em}', False)
        if tgt_map:
            uncovered = sorted(set(tgt_map) - matched_targets)
            if uncovered:
                line('release', f'FAIL missing passing anchor evidence for Gate targets: {" ".join(uncovered)}', False)
        else:   # 0.16.4: not a FAIL (Gate `targets:` stays optional), but never silent: no external hardware number gates this release
            out.append(f'{"anchor":11s} UNANCHORED: Gate has no `targets:`; no published/own hardware measurement is checked by this release (see `gmk.py anchor`, kit/templates/targets.tsv)')
    n_b, b_b = _bridge_gate(root, rows[-1]['sha'] if rows else None, cur_dsp if rel_gate and not dsp_errs else None, text) if rel_gate else (0, [])
    if rel_gate and n_b: line('bridge', 'PASS' if not b_b else 'FAIL ' + ' | '.join(x[:700] for x in b_b), not b_b)
    for v_, ok_ in (wrapper_lines(root, cur_dsp if not dsp_errs else None) if rel_gate else []): line('wrapper', v_, ok_)      # C2: the plugin itself, not only Engine
    for v_, ok_ in (superseded_lines(root, rows[-1]['sha'] if rows else None, text, cur_dsp if not dsp_errs else None) if rel_gate else []): line('superseded', v_, ok_)
    n_, b_, w_ = (*_sources_audit(root, dec), '') if rel_gate else src_cover(root, dec)   # K-A.1: anti 'no source' from snippets
    line('search_log', f'{n_} row(s): ' + ('FAIL ' + ' | '.join(b_)[:300] if b_ else w_ or 'PASS'), not b_)
    n_, b_ = _cap_audit(root)   # K-A.3: a claim 'NOT RUN / không thể / không có log' must cite evidence/probe_<date>.txt (`gmk.py doctor`)
    if rel_gate: line('capability', f'{n_} claim line(s): ' + ('PASS' if not b_ else 'FAIL ' + ' | '.join(b_)[:300]), not b_)
    elif b_: out.append(f'{"capability":11s} WARN {len(b_)} claim(s) without probe (blocks --release): ' + ' | '.join(b_)[:300])
    if head: out.insert(0, f'{"block":11s} {head}')
    if rel_gate and not bad:   # 0.16.32 N5: check reads TEXT (a hand-typed file, or a netlist edit with the sha re-written, passes); `freeze` re-runs the `# cmd` = the arbiter
        nocmd = []
        for l_ in out:
            m_ = re.match(r'bằng chứng\s+(\S+)', l_)
            if m_ and re.match(r'(verify_cpp|audit4b|cpu)', os.path.basename(m_.group(1)), re.I) and os.path.isfile(os.path.join(root, m_.group(1))) \
                    and not re.search(r'^# cmd[^:\n]*:\s*\S', read_text(os.path.join(root, m_.group(1))), re.M): nocmd.append(os.path.basename(m_.group(1)))
        out.append(f'{"freeze":11s} CHƯA CHẠY: check --release chỉ đọc chữ; trọng tài phát hành là `gmk.py freeze --root {root}` (chạy lại `# cmd`, so kết quả mới)'
                   + (f'. freeze sẽ từ chối {len(nocmd)} file không có `# cmd`: ' + ', '.join(nocmd) if nocmd else ''))
    return finish(out, bad, todo, accept_pending=(unapproved_acc if (rel_gate and not allow_accept) else 0), release=rel_gate)

def cmd_lock(a):
    """Lock a netlist version: structural audit, sha row + generated change table in the ledger."""
    import datetime
    opt = {'--name': None, '--root': '.', '--decisions': None, '--note': None}
    a = list(a)
    for k in opt:
        if k in a:
            i = a.index(k)
            if i + 1 >= len(a) or not a[i + 1] or a[i + 1].startswith('--'):
                usage_exit(f'FAIL {k} needs an argument (usage: gmk.py lock <net> [--name R3] [--root DIR] [--decisions FILE] [--note TXT])', rc=EXIT_FAIL)
            opt[k] = a[i + 1]
            del a[i:i + 2]
    if len(a) != 1: usage_exit('usage: gmk.py lock <net> [--name R3] [--root DIR] [--decisions FILE]')
    root = opt['--root']; net = os.path.relpath(os.path.join(root, a[0]), root) if not os.path.isabs(a[0]) else a[0]
    netp = os.path.join(root, net)
    if not os.path.isfile(netp): sys.exit(f'FAIL netlist not found: {netp}')
    dec, err = find_ledger(root, opt['--decisions'])
    if err: sys.exit(err)
    with open(dec, encoding='utf8') as _fh:
        text = _fh.read()
    if section(text, 'Netlist (nguồn duy nhất)') is None: sys.exit(f'FAIL {dec} has no "## Netlist (nguồn duy nhất)" section')
    r = run_cmd([sys.executable, os.path.join(HERE, 'audit_netlist.py'), netp], default_timeout=60.0)
    if r.returncode: sys.exit('FAIL structural audit, not locked:\n' + '\n'.join(x for x in (r.stdout + r.stderr).splitlines() if x.startswith('FAIL')))
    h = sha(netp, 8); rows = net_rows(text); prev = rows[-1] if rows else None
    if prev and prev['sha'] == h: sys.exit(f'already locked: {prev["name"]} {h}')
    stem = os.path.splitext(os.path.basename(net))[0]
    name = opt['--name'] or (re.search(r'(R\d+\w*)$', stem) or re.search(r'(.*)', stem)).group(1)
    if any(x['name'] == name for x in rows): sys.exit(f'FAIL name {name} already in the ledger: pass --name')
    tab = []
    if prev:
        pf = prev['file']
        if not pf:
            gm = re.search(r'^\s*[-*]?\s*netlist:\s*(\S+)', section(text, 'Gate') or '', re.M)
            pf = gm.group(1) if gm else None
        pp = os.path.join(root, pf or '')
        if not pf or not os.path.exists(pp): sys.exit(f'FAIL previous netlist file of {prev["name"]} not found: add its path in the File column')
        g, _ = audit_netlist.read(pp); n_, _ = audit_netlist.read(netp)
        nm = lambda k: f'{k[0]}.{k[1]}' if k[0] and len({b for b, _ in n_}) > 1 else k[1]
        for k in sorted(set(g) | set(n_), key=str):
            if g.get(k) == n_.get(k): continue
            o, n2 = g.get(k), n_.get(k)
            val = f'{o[1] if o else "—"} → {n2[1] if n2 else "—"}'
            pins = '; '.join(f'{p}: {(o or (0, 0, {}))[2].get(p, "—")}→{(n2 or (0, 0, {}))[2].get(p, "—")}'
                             for p in sorted(set((o or (0, 0, {}))[2]) | set((n2 or (0, 0, {}))[2]))
                             if (o or (0, 0, {}))[2].get(p) != (n2 or (0, 0, {}))[2].get(p)) if o and n2 else ('added' if n2 else 'removed')
            note_cell = opt['--note'] if opt['--note'] is not None else '<lý do, nguồn>'
            tab.append(f'| {nm(k)} | {val} | {pins or "—"} | {note_cell} |')
        if not tab: sys.exit('FAIL no component change against ' + prev['name'] + ' (only comments/order?): not locked')
    row = f'| {name} | `{net}` | {h} | {datetime.date.today()} | {prev["name"] if prev else "golden"} |'
    ns = section(text, 'Netlist (nguồn duy nhất)')
    last_tab = [l for l in ns.splitlines() if l.startswith('|')]
    if last_tab:
        anchor = last_tab[-1]; i = text.index(anchor, text.index('## Netlist (nguồn duy nhất)')) + len(anchor)
        text = text[:i] + '\n' + row + text[i:]
    else:
        i = text.index('## Netlist (nguồn duy nhất)'); j = text.index('\n', i)
        text = text[:j + 1] + '\n| Tên | File | sha256 (8) | Ngày | Từ |\n|---|---|---|---|---|\n' + row + '\n' + text[j + 1:]
    stub = (f'\n### {name} · <block> — <PASS / FAIL / GAP / THEORY> (netlist {name} {h}, từ {prev["name"]})\n\n'
            f'| Ref | Cũ → mới | Pin | Lý do / nguồn |\n|---|---|---|---|\n' + '\n'.join(tab) +
            '\n\n- Kết quả: <verdict ear so với Đích + file kết quả>\n- Phương án đã bỏ: <…>\n') if prev else ''
    if stub:
        m = re.search(r'^## Block\s*$', text, flags=re.M)
        if m:
            nx = re.search(r'^## ', text[m.end():], flags=re.M)
            k = m.end() + nx.start() if nx else len(text)
            text = text[:k].rstrip('\n') + '\n' + stub + '\n' + text[k:]
        else: text = text.rstrip('\n') + '\n\n## Block\n' + stub
    gsec = section(text, 'Gate') or ''
    gl = re.search(r'^(\s*[-*]?\s*netlist:\s*)(\S+)', gsec, re.M)
    if gl and gl.group(2).strip('`') != net.replace(os.sep, '/'):    # 0.15.3: lock added the row but left the Gate on the old file
        gi = text.index(gsec, text.index('## Gate')); text = text[:gi] + gsec[:gl.start(2)] + net.replace(os.sep, '/') + gsec[gl.end(2):] + text[gi + len(gsec):]
        print(f'Gate netlist: {gl.group(2)} -> {net}')
    with open(dec, 'w', encoding='utf8') as _fh:
        _fh.write(text)
    print(f'locked {name} {net} {h} in {os.path.basename(dec)}' + (f' | {len(tab)} ref đổi so với {prev["name"]}: điền Lý do + Kết quả' if prev else ' (golden)'))
    print('\n'.join(tab))

JSON_OUT = False   # set by cmd_check --json

NOT_RELEASE_NOTE = '(không --release: KHÔNG phải phán quyết phát hành)'

def finish(out, bad, todo, accept_pending=0, release=True):
    """0.16.32 (G2/G3): the verdict line never says a bare `=> PASS` when (a) an ACCEPT still has no human approval (`--allow-accept` lets CI go on, the line says so) or
    (b) the run was not `--release` (a plain `check` is a progress report, not a release verdict). rc is unchanged."""
    rc = EXIT_FAIL if bad else (EXIT_ACCEPT_PENDING if accept_pending > 0 else EXIT_PASS)
    n_acc = sum(1 for l in out if l.startswith('ACCEPT'))
    n_wait = sum(1 for l in out if l.startswith('ACCEPT') and '[APPROVED' not in l)
    status = 'FAIL' if bad else ('ACCEPT_PENDING' if accept_pending > 0 else ('PASS_WITH_UNAPPROVED_ACCEPT' if n_wait else 'PASS'))
    if JSON_OUT:
        import json
        print(json.dumps(json_schema_v1('check', rc == EXIT_PASS, status=status, exit_code=rc,
                                        fails=bad, accept_total=n_acc, accept_pending=accept_pending, accept_unapproved=n_wait,
                                        release=bool(release), verdict_note=('' if release else NOT_RELEASE_NOTE),
                                        todo=todo, lines=out), ensure_ascii=False))
        sys.exit(rc)
    print(f'== gmk {VERSION} check')
    if todo: print('CHƯA LÀM / KHÁC YÊU CẦU:\n  ' + '\n  '.join(todo))
    print('\n'.join(out))
    note = '' if release else ' ' + NOT_RELEASE_NOTE
    if bad:
        print(f'=> FAIL ({bad})' + (f' ({accept_pending} ACCEPT chờ người duyệt)' if accept_pending else f' ({n_wait} ACCEPT CHƯA duyệt)' if n_wait else f' ({n_acc} ACCEPT đã duyệt)' if n_acc else ''))
    elif accept_pending > 0:
        print(f'=> ACCEPT_PENDING ({accept_pending} ACCEPT chờ người duyệt)')
    elif n_wait:
        print(f'=> PASS KÈM {n_wait} ACCEPT CHƯA DUYỆT (agent không tự ký: người duyệt bằng `--approvals FILE` ngoài Project){note}')
    else:
        print('=> PASS' + (f' ({n_acc} ACCEPT đã duyệt)' if n_acc else '') + note)
    sys.exit(rc)

# ---------------------------------------------------------------- version / selftest

# ---------------------------------------------------------------- v0.11: init, audit-diff, audit-mutate, curve-check
def cmd_init(a):
    """gmk.py init <proj_dir> [--name MyPlugin] [--gear "1176LN"] [--code Mg01] [--comp-base] [--no-study]
    --gear: the name printed on the machine and in its manual (`sources plan`, `anchor specs` search it); default = --name.
    Bootstrap a new project with DECISIONS.md, CASE_STUDY.md, sync_map.tsv, sources/manifest.tsv, spice/models.lib (= kit audio_std.lib),
    netlist/, results/.
    With --comp-base: also scaffolds dsp/ from VDL_COMP_DSP_Base_1_0_4 and copies gmk_dk_runtime.h."""
    a = list(a)
    comp = '--comp-base' in a
    no_study = '--no-study' in a
    a = [x for x in a if x not in ('--comp-base', '--no-study')]
    opt = {'--name': None, '--code': None, '--gear': None}
    for k in opt:
        if k in a:
            i = a.index(k)
            if not (a[i + 1:i + 2] or [''])[0].strip() or a[i + 1].startswith('--'): usage_exit(f'FAIL {k} needs an argument')
            opt[k] = a[i + 1]; del a[i:i + 2]
    title = opt['--gear'] or opt['--name']
    if len(a) != 1 or a[0].startswith('-'): usage_exit(cmd_init.__doc__)   # `init --help` used to create a directory named --help
    dest = os.path.abspath(a[0])
    for sub in ('netlist', 'sources', 'spice', 'results', 'evidence'):
        os.makedirs(os.path.join(dest, sub), exist_ok=True)
    copies = [('DECISIONS.md', 'DECISIONS.md'), ('sync_map.tsv', 'sync_map.tsv'), ('sources_manifest.tsv', os.path.join('sources', 'manifest.tsv')), ('search_log.tsv', os.path.join('sources', 'search_log.tsv'))]
    if not no_study:
        copies.append(('CASE_STUDY.md', 'CASE_STUDY.md'))
    for src_name, dst_rel in copies:
        dst_p = os.path.join(dest, dst_rel)
        if not os.path.exists(dst_p):
            shutil.copy2(os.path.join(KIT, 'templates', src_name), dst_p)
            if src_name == 'DECISIONS.md' and title:
                with open(dst_p, encoding='utf8') as _fh:
                    txt = _fh.read().replace('<Gear đích>', title, 1)
                with open(dst_p, 'w', encoding='utf8') as _fh:
                    _fh.write(txt)
        elif src_name == 'DECISIONS.md' and opt['--gear']: print(f'WARN DECISIONS.md is already there: --gear not written, put the name in its title line `# <donor> → {title}`')
    lib_p = os.path.join(dest, 'spice', 'models.lib')                # Gate `lib:`; `src=` ids resolve in the kit ledger
    if not os.path.exists(lib_p): shutil.copy2(os.path.join(KIT, 'models', 'audio_std.lib'), lib_p)
    if comp:
        base_dir = resolve_vdl_base()
        if not os.path.isdir(base_dir):
            sys.exit(f'FAIL VDL DSP base not found at {base_dir}')
        dsp_dir = os.path.join(dest, 'dsp')
        if os.path.exists(dsp_dir):
            sys.exit(f'FAIL {dsp_dir} already exists')
        os.makedirs(dsp_dir)
        for sub in ('source', 'tests', 'tools'):
            shutil.copytree(os.path.join(base_dir, sub), os.path.join(dsp_dir, sub), ignore=shutil.ignore_patterns('__pycache__'))
        for fn in ('run.py', 'COMP_BASE.bat', 'CMakeLists.txt', 'README.md', 'start_here.md', 'VERSION', 'UPSTREAM_SOURCE.json'):
            fp = os.path.join(base_dir, fn)
            if os.path.exists(fp): shutil.copy2(fp, os.path.join(dsp_dir, fn))
        shutil.copy2(os.path.join(KIT, 'templates', 'gmk_dk_runtime.h'), os.path.join(dsp_dir, 'source', 'gmk_dk_runtime.h'))
        if opt['--name'] or opt['--code']:
            cm = os.path.join(dsp_dir, 'CMakeLists.txt')
            with open(cm, encoding='utf8') as _fh:
                txt = _fh.read()
            if opt['--name']:
                txt = re.sub(r'project\([^ ]+ VERSION', f'project({opt["--name"]} VERSION', txt)
                txt = re.sub(r'set\(VDL_PRODUCT_NAME "[^"]+"', f'set(VDL_PRODUCT_NAME "{opt["--name"]}"', txt)
                txt = re.sub(r'set\(VDL_BUNDLE_ID "[^"]+"', f'set(VDL_BUNDLE_ID "audio.vdoan.{opt["--name"].lower()}"', txt)
            if opt['--code']:
                txt = re.sub(r'set\(VDL_PLUGIN_CODE "[^"]+"', f'set(VDL_PLUGIN_CODE "{opt["--code"]}"', txt)
            with open(cm, 'w', encoding='utf8') as _fh:
                _fh.write(txt)
    print(f'initialized project -> {dest}' + (' (with VDL_COMP_DSP_Base -> dsp/)' if comp else ''))


def _manifest_opt_val(a, idx, flag):
    if idx + 1 >= len(a) or a[idx + 1].startswith('--'):
        usage_exit(f'FAIL {flag} requires a value', rc=EXIT_FAIL)
    return a[idx + 1]


def _parse_manifest_excludes(raw):
    out = []
    for item in raw.split(','):
        pat = item.strip().replace('\\', '/')
        pat = re.sub(r'^(?:\./)+', '', pat).rstrip('/')
        if pat:
            out.append(pat)
    return out


def _is_manifest_excluded(dname, rel_d, excludes):
    for ex in excludes:
        if '/' in ex:
            if rel_d == ex or rel_d.startswith(ex + '/'):
                return True
        elif dname == ex:
            return True
    return False


def cmd_manifest(a):
    """gmk.py manifest [--check | --update] [--verify-copies] [--root DIR] [--exclude d1,d2,...] [--min-copies N] [--json]
    Check or deterministically regenerate kit/MANIFEST SHA-256 entries.
    --verify-copies: verify vendored gmk_dk_runtime.h copies match templates/gmk_dk_runtime.h.
    --root DIR: directory tree to scan for --verify-copies (default: repo root above kit/).
    --exclude d1,d2,...: comma-separated dir names or relative path prefixes to skip in --verify-copies
      (bare names match at any depth, not sibling prefixes; os.walk uses followlinks=False, so external symlinked dirs are not traversed).
    --min-copies N: require at least N non-canonical copies to be checked in --verify-copies."""
    want_json = False
    do_update = False
    verify_copies = False
    scan_root = None
    excludes = []
    min_copies = None
    i = 0
    while i < len(a):
        tok = a[i]
        if tok == '--json':
            want_json = True
        elif tok == '--update':
            do_update = True
        elif tok == '--check':
            pass
        elif tok == '--verify-copies':
            verify_copies = True
        elif tok == '--root':
            scan_root = _manifest_opt_val(a, i, '--root')
            i += 1
        elif tok == '--exclude':
            excludes.extend(_parse_manifest_excludes(_manifest_opt_val(a, i, '--exclude')))
            i += 1
        elif tok == '--min-copies':
            raw_min = _manifest_opt_val(a, i, '--min-copies')
            i += 1
            if not re.fullmatch(r'[0-9]+', raw_min):
                usage_exit(f'FAIL --min-copies must be a non-negative integer, got {raw_min!r}', rc=EXIT_FAIL)
            min_copies = int(raw_min)
        else:
            usage_exit(cmd_manifest.__doc__)
        i += 1
    if scan_root is not None and not os.path.isdir(scan_root):
        usage_exit(f'FAIL --root is not a directory: {scan_root}', rc=EXIT_FAIL)
    man_p = os.path.join(KIT, 'MANIFEST')
    if do_update:
        entries = []
        for root_d, dirs, files in os.walk(KIT):
            dirs[:] = sorted(d for d in dirs if d not in ('__pycache__', '.pytest_cache', 'tests'))
            for fn in sorted(files):
                if fn in ('MANIFEST',) or fn.endswith(('.pyc', '.pyo')):
                    continue
                fp = os.path.join(root_d, fn)
                rel = os.path.relpath(fp, KIT).replace(os.sep, '/')
                if rel in ('VERSION',) or rel.startswith(('models/', 'templates/', 'tools/')):
                    entries.append((rel, sha(fp)))
        entries.sort(key=lambda kv: kv[0])
        with open(man_p, 'w', encoding='utf-8', newline='\n') as f:
            for rel, h in entries:
                f.write(f'{rel} {h}\n')
        if want_json:
            import json
            print(json.dumps(json_schema_v1('manifest', True, action='update', count=len(entries), path=man_p)))
        else:
            print(f'manifest updated: {len(entries)} entries -> {man_p}')
        return
    if not os.path.isfile(man_p):
        if want_json:
            import json
            print(json.dumps(json_schema_v1('manifest', False, action='check', missing=['MANIFEST'])))
        else:
            print('FAIL kit/MANIFEST missing', file=sys.stderr)
        sys.exit(EXIT_FAIL)
    diff = []
    count = 0
    with open(man_p, encoding='utf-8') as _fh:
        man_lines = _fh.readlines()
    for l in man_lines:
        if not l.strip():
            continue
        p, h = l.split()
        count += 1
        fp = os.path.join(KIT, p)
        if not os.path.exists(fp) or sha(fp) != h:
            diff.append(p)
    copy_diff = []
    copy_count = 0
    warnings = []
    below_min = False
    repo_root = None
    if verify_copies:
        canon = os.path.join(KIT, 'templates', 'gmk_dk_runtime.h')
        canon_h = sha(canon) if os.path.isfile(canon) else None
        canon_real = os.path.realpath(canon)
        repo_root = os.path.abspath(scan_root) if scan_root is not None else os.path.dirname(os.path.dirname(KIT))
        skip_default = ('.git', '__pycache__', '.gmk_bak', 'node_modules', 'build', 'evidence')
        for dp, dn, fn in os.walk(repo_root):
            kept = []
            for d in sorted(dn):
                if d in skip_default:
                    continue
                rel_d = os.path.relpath(os.path.join(dp, d), repo_root).replace(os.sep, '/')
                if _is_manifest_excluded(d, rel_d, excludes):
                    continue
                kept.append(d)
            dn[:] = kept
            if 'gmk_dk_runtime.h' in fn:
                fp = os.path.join(dp, 'gmk_dk_runtime.h')
                if os.path.realpath(fp) == canon_real:
                    continue
                copy_count += 1
                if canon_h is None or sha(fp) != canon_h:
                    copy_diff.append(os.path.relpath(fp, repo_root).replace(os.sep, '/'))
        if min_copies is not None and copy_count < min_copies:
            below_min = True
        elif copy_count == 0:
            warnings.append('WARN: 0 gmk_dk_runtime.h copies found (use --min-copies N to fail on empty scans)')
    ok = not diff and not copy_diff and not below_min
    if want_json:
        import json
        extra_json = dict(action='check', count=count, changed=diff,
                          copies_checked=copy_count, copies_changed=copy_diff)
        if verify_copies:
            extra_json['copies_root'] = repo_root
            extra_json['copies_exclude'] = excludes
            extra_json['min_copies'] = min_copies
            extra_json['copies_below_min'] = below_min
            extra_json['warnings'] = warnings
        print(json.dumps(json_schema_v1('manifest', ok, **extra_json)))
    else:
        parts = []
        if verify_copies:
            if copy_diff:
                parts.append(f'copies mismatched: {", ".join(copy_diff)} ({copy_count} checked)')
            if below_min:
                parts.append(f'copies: {copy_count} < min-copies {min_copies}')
            elif not copy_diff:
                if copy_count == 0:
                    parts.append('copies: 0 ok (WARN: 0 copies found)')
                else:
                    parts.append(f'copies: {copy_count} ok')
        extra = (', ' + ', '.join(parts)) if parts else ''
        print(f'manifest check: {"PASS" if ok else "FAIL"} ({count} entries' + (f', changed: {", ".join(diff)}' if diff else '') + extra + ')')
    sys.exit(EXIT_PASS if ok else EXIT_FAIL)
