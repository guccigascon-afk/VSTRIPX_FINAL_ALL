"""gmk.stage — S0–S2 stage gate evaluation and CLI (`gmk.py stage`)."""
import json, os, re, shlex, subprocess, sys
from gmk.core import (
    ART, CURVE_TYPES, HERE, VERSION,
    curve_evidence_err, find_ledger, gate_cfg, last_block,
    lib_cards, load_manifest, net_rows, OPENED, page_ok, project_files, read_text, schematic_gate, sha,
)
from gmk.sources import _sources_audit, src_part_todo
from gmk.specs import set_todo, specs_todo
from gmk.spice import lib_tags
import audit_netlist


def _section_prefix(text, prefix, exact=False):
    pat = rf'^## {re.escape(prefix)}(?:\s*\([^\n]*\))?\s*\n(.*?)(?=^## |\Z)' if exact else rf'^## {re.escape(prefix)}[^\n]*\n(.*?)(?=^## |\Z)'
    m = re.search(pat, text, flags=re.M | re.S)
    return m.group(1) if m else None


def _table_data_rows(sec_text):
    rows = []
    for l in (sec_text or '').splitlines():
        s = l.strip()
        if not s.startswith('|'):
            continue
        cells = [c.strip() for c in s.strip('|').split('|')]
        if all(re.fullmatch(r':?-+:?', c) for c in cells if c):
            continue
        rows.append((s, cells))
    return rows[1:] if len(rows) >= 2 else []


def _strip_holes(txt):
    # 0.16.32 B1: drop only real `<placeholder>` cells; a `<` in a code span (`<0.08 dB`) must not eat text up to a later `>` (e.g. `=>`)
    return re.sub(r'(?<!\w)<(?![\s=]|(?:https?|ftp|mailto):)[^<>`\r\n]*?(?<!\s)>(?!\w)', '', txt or '')


def _holes(txt):
    # 0.15.2: not a hole = markdown autolink `<https://…>` or a comparison glued to a word (`THD<0.1% … Zin>10k`)
    # 0.16.32: ignore `<...>` inside fenced code blocks or inline code spans (e.g. `` `SWITCH MID=<node>` ``),
    # while still flagging bare template placeholders wrapped in backticks (`` `<5 dòng, …>` ``).
    s = re.sub(r'```[\s\S]*?```', '', txt or '')
    s = re.sub(r'`(?!<[^`<>\r\n]+>`)[^`\r\n]+`', '', s)
    return re.findall(r'(?<!\w)<(?![\s=]|(?:https?|ftp|mailto):)[^<>\r\n]*?(?<!\s)>(?!\w)', s)


_EAR_TARGET_RE = re.compile(
    r'(?:^|[/\\_.-])(target|ref|reference|spec|manual|capture|hw|real|bench|meas|measured|truth|golden|oracle)(?:$|[/\\_.-])',
    re.I,
)


def _is_ear_mod_diff(lines):
    """True when an ear*.txt compares pre vs post (or two mod/switch states) in S2 rather than post vs target."""
    for ln_ in lines[:5]:
        m = re.search(r'#\s*gmk\b.*\bear\b.*\|\s*A\s+(.+?)\s*\|\s*B\s+(.+?)\s*$', ln_)
        if not m:
            continue
        a_p, b_p = m.group(1).strip(), m.group(2).strip()
        if not a_p or not b_p or a_p == b_p:
            return False
        if _EAR_TARGET_RE.search(a_p) or _EAR_TARGET_RE.search(b_p):
            return False
        return True
    return False


def _check_models(root, cfg, manifest, kit_ledger):
    issues = []
    for lp in cfg.get('lib') or []:
        lpp = os.path.join(root, lp)
        if not os.path.isfile(lpp):
            issues.append(f'lib {lp} missing')
            continue
        for n_, t_ in sorted(lib_tags(lpp).items()):
            st_ = t_['status'] if t_['status'] and t_['src'] else 'UNTAGGED'
            if st_ == 'UNTAGGED':
                issues.append(f'{lp}: {n_} missing `* gmk: STATUS src=<id>`')
                continue
            sid = t_['src']
            if (manifest or kit_ledger) and sid not in manifest and sid not in kit_ledger:
                issues.append(f'{n_}: src={sid} not in manifest (Project or kit)')
            elif st_ == 'VERIFIED':
                ent = manifest.get(sid) or kit_ledger.get(sid)
                if ent and ent['kind'] not in OPENED:
                    issues.append(f'{n_}: VERIFIED requires kind=file or drawing')
                elif ent and not page_ok(ent['page']):
                    issues.append(f'{n_}: VERIFIED requires page/coord in manifest')
    return issues


def _eval_s0(root, text, cfg, rows, schematic=True):
    issues = []
    if schematic:
        todo_ = specs_todo(root)
        if todo_: issues.append(f'{len(todo_)} number(s) the maker prints have no row in targets.tsv: ' + '; '.join(x[3] for x in todo_) + f' -> `gmk.py anchor specs --root {shlex.quote(root)} >> targets.tsv`, or a line `# skip <src_id> <kind> <value>: <reason>` there')
    goal = _section_prefix(text, 'Đích và cách đo')
    if goal is None:
        issues.append('missing `## Đích và cách đo`')
    else:
        h = _holes(goal)
        if h:
            issues.append(f'`## Đích và cách đo` còn ô chưa điền: {", ".join(sorted(set(h))[:4])}')
        if not re.search(r'^\s*[-*]\s*Tham chiếu:\s*\S+', goal, re.M):
            issues.append('`## Đích và cách đo` thiếu Tham chiếu')
        if not re.search(r'^\s*[-*]\s*Sound brief:\s*\S+', goal, re.M):
            issues.append('`## Đích và cách đo` thiếu Sound brief')

    soul = _section_prefix(text, 'Bản đồ linh hồn')
    if soul is None:
        if not rows and not cfg.get('dsp'):
            issues.append('missing `## Bản đồ linh hồn`')
    else:
        data_rows = _table_data_rows(soul)
        if not data_rows:
            issues.append('`## Bản đồ linh hồn` chưa có dòng dữ liệu')
        else:
            h = _holes('\n'.join(r for r, _ in data_rows))
            if h:
                issues.append(f'`## Bản đồ linh hồn` còn ô chưa điền: {", ".join(sorted(set(h))[:4])}')

    src_rel = (cfg.get('sources') or ['sources/manifest.tsv'])[0]
    src_path = os.path.join(root, src_rel)
    if not os.path.isfile(src_path):
        issues.append(f'{src_rel} missing')
        manifest = {}
    else:
        manifest, m_errs = load_manifest(src_path, root)
        if m_errs:
            issues.append('sources/manifest.tsv: ' + '; '.join(m_errs[:3]))

    kit_ledger = load_manifest(os.path.join(HERE, 'sources', 'manifest.tsv'), HERE)[0]
    issues.extend(_check_models(root, cfg, manifest, kit_ledger))

    log_p = os.path.join(root, 'sources', 'search_log.tsv')
    if os.path.isfile(log_p):
        n_log, log_bad = _sources_audit(root)
        if n_log and log_bad:
            issues.append('search_log: ' + '; '.join(log_bad[:2]))

    return {'pass': not issues, 'issues': issues}


def _resolve_net(root, cfg, rows):
    net = (cfg.get('netlist') or [None])[0] or (rows[-1]['file'] if rows else None)
    if not net and rows and os.path.isdir(os.path.join(root, 'netlist')):
        cand = [os.path.join('netlist', f) for f in sorted(os.listdir(os.path.join(root, 'netlist'))) if f.endswith('.net')]
        net = next((c for c in cand if sha(os.path.join(root, c), 8) == rows[-1]['sha']), cand[0] if len(cand) == 1 else None)
    return net


def _eval_s1(root, text, cfg, rows, s0, schematic=True):
    issues, notes = [], []
    if not s0['pass']:
        issues.append('S0 chưa đạt')
    st_s, msg_s = schematic_gate(text, load_manifest(os.path.join(root, (cfg.get('sources') or ['sources/manifest.tsv'])[0]), root)[0], root)
    if st_s == 'guessed':
        notes.append(f'wiring GUESSED: {msg_s} (--release refuses)')
    elif st_s == 'bad' and schematic:
        issues.append(msg_s)

    if not rows:
        issues.append('chưa lock golden netlist (`gmk.py lock netlist/<MÁY>_R1.net`)')
        net = None
        netp = None
    else:
        net = _resolve_net(root, cfg, rows)
        netp = os.path.join(root, net) if net else None
        if not netp or not os.path.isfile(netp):
            issues.append(f'netlist file missing ({net or "?"})')
        else:
            cur_sha = sha(netp, 8)
            if cur_sha != rows[-1]['sha']:
                issues.append(f'netlist sha {cur_sha} != locked {rows[-1]["sha"]} (run `gmk.py lock`)')
            r = subprocess.run([sys.executable, os.path.join(HERE, 'audit_netlist.py'), netp], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
            if r.returncode != 0:
                fails = [x[5:] for x in r.stdout.splitlines() if x.startswith('FAIL ')]
                if not fails:
                    fails = [x for x in (r.stdout + r.stderr).strip().splitlines()[-2:] if x] or [f'rc {r.returncode}']
                issues.append('audit_netlist FAIL: ' + '; '.join(fails[:2]))

            rows_v, _ = audit_netlist.read(netp)
            gb_v = set(cfg.get('board') or [])
            used_v = {v for (b_, _r), (_t, v, _p) in rows_v.items() if not gb_v or b_ in gb_v}
            for lp_ in cfg.get('lib') or []:
                lpp_ = os.path.join(root, lp_)
                if not os.path.isfile(lpp_):
                    continue
                cards_ = lib_cards(lpp_)
                for n_, t_ in sorted(lib_tags(lpp_).items()):
                    if t_['status'] == 'VERIFIED' and n_ in used_v and cards_.get(n_, ('',))[0] in CURVE_TYPES:
                        e_ = curve_evidence_err(root, lpp_, n_)
                        if e_:
                            issues.append(e_)

            if schematic:      # `check` prints a line for each of these
                from gmk.gate.s1_gate import s1_evidence
                for n_, st_, msg_ in s1_evidence(root, cfg, text, net, ('bom-diff', 'netgen', 'op-compare')):
                    if st_ == 'NONE': notes.append(f'{n_} NOT RUN: {msg_}')
                    elif st_ != 'PASS': issues.append(f'{n_} ' + ('missing: ' if st_ == 'MISSING' else 'FAIL: ') + msg_)

    if schematic:
        ask = set_todo(root)
        if ask and not ask.startswith('each new row'): notes.append('targets.tsv ' + ask)
        for refs_, codes_, ids_ in src_part_todo(root):
            issues.append(f'{refs_} {"/".join(codes_)}: nobody looked for its datasheet curves yet: search the row(s) {" ".join(ids_)} of `gmk.py sources plan`, then `gmk.py sources fetch datasheet <url> --plan {ids_[0]}` for each page opened (nothing there: it logs NOT_FOUND)')
    gmap = _section_prefix(text, 'Gap map')
    if gmap is None:
        if len(rows) < 2 and not cfg.get('dsp'):
            issues.append('missing `## Gap map`')
    else:
        gm_rows = _table_data_rows(gmap)
        if not gm_rows:
            issues.append('`## Gap map` chưa có dòng dữ liệu')
        h = _holes(gmap)
        if h:
            issues.append(f'`## Gap map` còn ô chưa điền: {", ".join(sorted(set(h))[:4])}')

    gap = _section_prefix(text, 'Gap', exact=True)
    if gap is not None:
        h = _holes('\n'.join(r for r, _ in _table_data_rows(gap)))
        if h:
            issues.append(f'`## Gap` còn ô chưa điền: {", ".join(sorted(set(h))[:4])}')

    return {'pass': not issues, 'issues': issues, 'notes': notes}


def _eval_s2(root, text, cfg, rows, s1):
    issues = []
    if not s1['pass']:
        issues.append('S1 chưa đạt')

    blk_sec = _section_prefix(text, 'Block')
    has_blocks = bool(blk_sec and re.search(r'^### ', blk_sec, re.M))
    mod_none = any(x.lower() in ('none', 'golden', 'no-mod') for x in (cfg.get('mod') or []))

    if not has_blocks and not mod_none:
        issues.append('chưa có block mod trong `## Block` (lock block mới bằng `gmk.py lock`, hoặc khai `- mod: none` ở Gate nếu giữ nguyên golden)')
    elif has_blocks:
        blk = last_block(text)
        h = _holes(blk)
        if h:
            issues.append(f'block cuối còn ô chưa điền: {", ".join(sorted(set(h))[:4])}')
        known = {r['sha'] for r in rows}
        seen = set()
        for tok in re.findall(r'[\w./\\-]+\.(?:' + ART + r')\b', _strip_holes(blk)):
            if tok in seen or tok.endswith('.net'):
                continue
            seen.add(tok)
            fp = os.path.join(root, tok)
            if not os.path.isfile(fp) and not (tok.lower().endswith('.vst3') and os.path.isdir(fp)):
                issues.append(f'file bằng chứng thiếu: {tok}')
                continue
            if fp.lower().endswith(('.wav', '.png', '.aif', '.aiff', '.flac', '.vst3', '.zip')):
                continue
            lines = read_text(fp).splitlines()
            for ln_ in lines[:5]:
                if 'netlist' in ln_:
                    m = re.search(r'sha256\s+([0-9a-f]{8,64})', ln_)
                    if m and m.group(1)[:8] not in known:
                        issues.append(f'{tok}: netlist sha {m.group(1)[:8]} không nằm trong bảng Netlist')
                    break
            head = blk.strip().splitlines()[0]
            if os.path.basename(tok).startswith('ear') and any(l.strip().startswith('=> SỬA') for l in lines):
                if not _is_ear_mod_diff(lines) and not any(k in head.upper() for k in ('GAP', 'FAIL', 'ACCEPT')) and 'ACCEPT ' not in blk:
                    issues.append(f'{tok}: có verdict `=> SỬA` chưa xử lý')

    return {'pass': not issues, 'issues': issues}


def _next_dsp(root, rows):
    """First S3–S5 artefact that is missing on the locked netlist, with the command that makes it (guidance only; `check --release` is the judge)."""
    import glob
    net = rows[-1] if rows else {'file': '<net>', 'sha': ''}
    rd = read_text
    files = project_files(root, '*.txt')
    on = lambda stem: [t for f in files if os.path.basename(f).lower().startswith(stem) for t in [rd(f)] if net['sha'][:8] in t]
    has = lambda stem: any(os.path.basename(f).lower().startswith(stem) for f in files)
    io_ = None                                           # F1b: take --in/--out from a `# cmd:` line the project's own evidence already holds (same netlist first), instead of making the reader guess
    for f_ in sorted(files, key=lambda f: os.path.basename(net['file']) not in rd(f)[:600]):
        m_ = re.search(r'^# cmd:.*?\s--in\s+(\S+)\s+--out\s+(\S+)', rd(f_), re.M)
        if m_ and os.path.basename(net['file']) in m_.group(0): io_ = (m_.group(1), m_.group(2)); break
    NL = f'{net["file"]} --models spice/models.lib --map sync_map.tsv --in {io_[0] if io_ else "<IN>"} --out {io_[1] if io_ else "<OUT>"}'
    hdr = [f for f in glob.glob(os.path.join(glob.escape(root), 'dsp', 'source', '*_dk.h')) if net['sha'][:8] in rd(f)[:400]]
    dp, _ = find_ledger(root, None); led_ = rd(dp) if dp else ''
    fq = {x for t in on('audit4b') for x in re.findall(r', ([0-9.]+) Hz @ -?[0-9.]+ dBu, Oracle', t)}
    from gmk.gate.commands import gap_unwritten
    from gmk.gate.wrapper_gate import how_to
    from gmk.gate.validators import pots_to_move      # the second pot position `check --release` will ask for
    netp = os.path.join(root, net['file']); board = gate_cfg(rd(dp)).get('board') if dp else None
    parts = {r: (v[0], str(v[1])) for (b, r), v in audit_netlist.read(netp)[0].items() if not board or b in board} if os.path.isfile(netp) else {}
    one = pots_to_move(on('audit4b'), parts); to = lambda pre='': ','.join(f'{pre}{p}={x}' for p, (_, x) in one.items()); bridge = any("'pot_" in t for t in on('audit4b'))
    pots = f'--set {to()} --params ' + (to('pot_') if bridge else '<the control that turns it>') if one else ''
    steps = [
        (any('=> PASS audit-diff' in t or ('=> MODEL GAP' in t and not gap_unwritten(t, led_)) for f in files if os.path.basename(f).lower().startswith('audit_diff') for t in [rd(f)]), 'S3', f'so Oracle với ngspice (cần `=> PASS audit-diff`; nếu ra `=> MODEL GAP` thì ghi `MODEL GAP` + số vào Gap của DECISIONS.md): `gmk.py audit-diff {NL} --levels -10,0,10 > evidence/audit_diff.txt`'),
        (any('oracle ngspice' in t for t in on('verify_cpp')), 'S3', f'kiểm C++: `gmk.py dk verify-cpp {NL} --oracle-spice > evidence/verify_cpp.txt`'),
        (any('=> os-pick: use' in t for t in on('os_pick')), 'S3', f'chọn oversampling nhẹ nhất chưa nghe ra: `gmk.py os-pick {NL} --set <pot> --levels <mức làm việc>,<mức ép mạnh nhất>` (nhiều nấc: `--config` như bridge)'),
        (bool(hdr), 'S3', f'sinh plugin: `gmk.py dk bridge {NL} --outdir dsp --name <ten> --os <N> [--linearize ...] (chép dòng `=> os-pick`, ghi vào `- emit:` của DECISIONS) --names "P1=Volume" [--vfs-out <V>]`, rồi `python3 dsp/run.py check`'),
        (any('oracle ngspice' in t and '(temp)' not in t for t in on('verify_cpp')), 'S3', f'kiểm C++ trên đúng header đang giao (Gate đã có `- dsp: dsp/source/<ten>_dk.h` thì tool tự lấy): `gmk.py dk verify-cpp {NL} --oracle-spice > evidence/verify_cpp.txt`'),
        (has('cpu'), 'S4', 'đo CPU stereo của plugin: `gmk.py os-pick --cpu-only --dsp dsp`'),
        (len(fq) >= 2, 'S4', f'sản phẩm vs Oracle: `gmk.py audit-4b {NL} --set <pot> --dsp dsp --params <pot> --levels -20,-10,0 --f 1000,5000 --neg > evidence/audit4b.txt` (nhiều nấc: `--config` như bridge, bỏ `--params`)'),
        (not pots, 'S4', f'sản phẩm vs Oracle ở vị trí núm thứ hai (`check --release` cần hai vị trí cho mỗi núm): `gmk.py audit-4b {NL} --dsp dsp {pots} --levels -10 > evidence/audit4b_pots.txt` (một mức là đủ; lần đầu có `--set` khác hoặc `--config`: chạy lại đúng `# cmd` của nó, thay {", ".join(f"{p}=.." for p in one)} trong --set / --config; có `--config` thì bỏ `--params`)'),
        (has('wrapper'), 'S4', f'build VST3 và so plugin với Engine: `{how_to(root)}`'),
        (has('pluginval'), 'S4', '`gmk.py dsp-stamp --vst3 <.vst3> > evidence/pluginval.txt` rồi pluginval `--strictness-level 10 --validate <.vst3> >> evidence/pluginval.txt`'),
    ]
    for ok, st, msg in steps:
        if not ok: return f'{st}: {msg}'
    return 'S5: trích các file evidence vào block cuối của DECISIONS.md, rồi `gmk.py check --root . --release`'


def evaluate_stages(root='.', decisions=None, schematic=True):
    dec, err = find_ledger(root, decisions)
    if err:
        return {
            'ok': False, 'error': err, 'version': VERSION,
            'decisions': None, 'netlist': None,
            'stages': {'S0': {'pass': False, 'issues': [err]}, 'S1': {'pass': False, 'issues': [err]}, 'S2': {'pass': False, 'issues': [err]}},
            'current': 'S0', 'next': 'Run `gmk.py init <Project>` to initialize DECISIONS.md',
        }
    with open(dec, encoding='utf-8') as fh: text = fh.read()
    cfg = gate_cfg(text)
    rows = net_rows(text)
    s0 = _eval_s0(root, text, cfg, rows, schematic)
    s1 = _eval_s1(root, text, cfg, rows, s0, schematic)
    s2 = _eval_s2(root, text, cfg, rows, s1)
    if not s0['pass']:
        cur, nxt = 'S0', 'Hoàn tất S0: điền Đích và cách đo, Bản đồ linh hồn, sources/manifest.tsv (`kit/stages/S0_init.md`)'
    elif not s1['pass']:
        cur, nxt = 'S1', 'Hoàn tất S1: khai `- schematic:` ở Gate, lock golden netlist (`gmk.py lock`), điền Gap map / Gap (`kit/stages/S1_golden_netlist.md`)'
    elif not s2['pass']:
        cur, nxt = 'S2', 'Hoàn tất S2: vòng block mod (`ac --sens` -> `ac`/`spice` -> `ear` -> `gmk.py lock`, `kit/stages/S2_mod_block.md`)'
    else:
        cur, nxt = 'S3+', _next_dsp(root, rows)
    return {
        'ok': True,
        'version': VERSION,
        'decisions': os.path.basename(dec),
        'netlist': rows[-1] if rows else None,
        'stages': {'S0': s0, 'S1': s1, 'S2': s2},
        'current': cur,
        'next': nxt,
    }


def cmd_stage(a):
    """gmk.py stage [check <S0|S1|S2> | next] [--root DIR] [--decisions FILE] [--json]
    Evaluate HW stage gates S0 (init & soul map), S1 (golden netlist & gap triage), S2 (block mod loop)."""
    a = list(a)
    json_out = '--json' in a
    a = [x for x in a if x != '--json']
    opt = {'--root': '.', '--decisions': None}
    for k in opt:
        if k in a:
            i = a.index(k)
            if i + 1 >= len(a):
                sys.exit(cmd_stage.__doc__)
            opt[k] = a[i + 1]
            del a[i:i + 2]

    mode = 'status'
    target = None
    if a:
        if a[0] == 'next' and len(a) == 1:
            mode = 'next'
        elif a[0] == 'check' and len(a) == 2 and a[1].upper() in ('S0', 'S1', 'S2'):
            mode = 'check'
            target = a[1].upper()
        else:
            sys.exit(cmd_stage.__doc__)

    res = evaluate_stages(opt['--root'], opt['--decisions'])
    if mode == 'check':
        st = res['stages'][target]
        exit_rc = 0 if (res['ok'] and st['pass']) else 1
    else:
        exit_rc = 0 if res['ok'] else 1

    if json_out:
        out_obj = dict(res)
        if target:
            out_obj['checked'] = target
            out_obj['pass'] = (exit_rc == 0)
        print(json.dumps(out_obj, ensure_ascii=False))
        sys.exit(exit_rc)

    print(f'== gmk {VERSION} stage' + (f' check {target}' if target else ''))
    if not res['ok']:
        print(f'DECISIONS   {res["error"]}')
        print('=> FAIL')
        sys.exit(1)
    nl = res['netlist']
    print(f'DECISIONS   {res["decisions"]}' + (f' | netlist {nl["name"]} {nl["sha"]}' if nl else ' | netlist (unlocked)'))
    if mode == 'next':
        print(f'current     {res["current"]}')
        print(f'next        {res["next"]}')
        sys.exit(0)
    show = [target] if target else ['S0', 'S1', 'S2']
    for k in show:
        st = res['stages'][k]
        msg = ' | '.join(['PASS' if st['pass'] else 'FAIL: ' + ' | '.join(st['issues']), *st.get('notes', [])])
        print(f'{k:11s} {msg}')
    print(f'current     {res["current"]}')
    if mode == 'check':
        print('=> ' + ('PASS' if exit_rc == 0 else 'FAIL'))
    else:
        print(f'next        {res["next"]}')
    sys.exit(exit_rc)
