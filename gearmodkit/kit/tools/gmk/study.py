"""gmk.study — Beta Case Study (`CASE_STUDY.md`) check and telemetry digest (`gmk.py study`)."""
import collections, json, os, re, sys
from gmk.core import VERSION, find_ledger, gate_cfg, net_rows

ALL_SECTIONS = ('0', 'S0', 'S1', 'S2', 'S3', 'S4', 'S5', 'Tổng kết')


def _parse_sections(text):
    """Map section key ('0', 'S0'..'S5', 'Tổng kết') -> body text."""
    out = {}
    for m in re.finditer(r'^## ([^\n]+)\n(.*?)(?=^## |\Z)', text, flags=re.M | re.S):
        head, body = m.group(1).strip(), m.group(2)
        if head.startswith('0.'):
            out['0'] = body
        elif re.match(r'^S[0-5]\b', head):
            out[head[:2]] = body
        elif head.startswith('Tổng kết'):
            out['Tổng kết'] = body
    return out


def inspect_case_study(root):
    """Inspect CASE_STUDY.md if present -> dict with exists, sections {key: {present, filled, holes, lines}}."""
    path = os.path.join(root, 'CASE_STUDY.md')
    if not os.path.isfile(path) and os.path.isfile(os.path.join(root, 'docs', 'CASE_STUDY.md')):   # 0.15.3
        path = os.path.join(root, 'docs', 'CASE_STUDY.md')
    if not os.path.isfile(path):
        return {'exists': False, 'path': path, 'sections': {}}
    try:
        with open(path, encoding='utf-8', errors='replace') as _f:
            text = _f.read()
    except OSError:
        return {'exists': False, 'path': path, 'sections': {}}
    secs = _parse_sections(text)
    info = {}
    for k in ALL_SECTIONS:
        body = secs.get(k)
        if body is None:
            info[k] = {'present': False, 'filled': False, 'holes': 0, 'lines': []}
            continue
        holes = re.findall(r'<[^>]*>', body)
        lines = [l.strip() for l in body.splitlines() if l.strip()]
        info[k] = {'present': True, 'filled': (len(holes) == 0 and len(lines) > 0), 'holes': len(holes), 'lines': lines}
    return {'exists': True, 'path': path, 'sections': info}


def _extract_highlights(cs_info):
    """Extract 'Suýt sót / Ma sát kit', 'Tự tin', and 'Tổng kết' bullets from CASE_STUDY.md."""
    out = []
    for k in ('S0', 'S1', 'S2', 'S3', 'S4', 'S5', 'Tổng kết'):
        sec = cs_info.get('sections', {}).get(k)
        if not sec or not sec['present']:
            continue
        for l in sec['lines']:
            if any(tag in l for tag in ('Suýt sót / Ma sát kit:', 'Tự tin (1–5)', 'Top 3 ', 'Phản hồi người test')):
                if '<' not in l and not l.rstrip().endswith('nhất ở bộ kit?'):
                    out.append(f'{k}: {l.lstrip("- ").strip()}')
    return out


def read_telemetry(root, return_bad=False):
    """Read evidence/telemetry.jsonl -> list of event dicts (or (events, corrupt_count) if return_bad)."""
    tp = os.path.join(root, 'evidence', 'telemetry.jsonl')
    if not os.path.isfile(tp):
        return ([], 0) if return_bad else []
    events, bad = [], 0
    try:
        with open(tp, encoding='utf-8', errors='replace') as _f:
            for raw in _f:
                s = raw.strip()
                if not s:
                    continue
                try:
                    obj = json.loads(s)
                except (json.JSONDecodeError, ValueError):
                    bad += 1
                    continue
                if not isinstance(obj, dict):
                    bad += 1
                    continue
                events.append(obj)
    except OSError:
        return ([], 0) if return_bad else []
    return (events, bad) if return_bad else events


def build_digest(root, decisions=None):
    """Combine telemetry.jsonl, CASE_STUDY.md, DECISIONS.md, and probe_*.txt into a 1-page beta triage digest."""
    events, corrupt_events = read_telemetry(root, return_bad=True)
    cs = inspect_case_study(root)
    dec, _ = find_ledger(root, decisions)
    dec_meta = {'present': bool(dec), 'netlist': None, 'dsp': False}
    if dec:
        try:
            with open(dec, encoding='utf-8', errors='replace') as _f:
                txt = _f.read()
        except OSError:
            dec_meta['present'] = False
        else:
            rows = net_rows(txt)
            cfg = gate_cfg(txt)
            dec_meta['netlist'] = rows[-1] if rows else None
            dec_meta['dsp'] = bool(cfg.get('dsp'))

    ev_dir = os.path.join(root, 'evidence')
    try:
        probes = sorted(f for f in os.listdir(ev_dir) if re.match(r'^probe_\d{4}-\d{2}-\d{2}\.txt$', f)) if os.path.isdir(ev_dir) else []
    except OSError:
        probes = []

    by_stage = collections.OrderedDict()
    by_subcmd = collections.Counter()
    fails_by_subcmd = collections.Counter()
    errors = collections.Counter()
    retry_loops = []
    streak_cmd = None
    streak_n = 0

    for ev in events:
        st = ev.get('stage') or '?'
        if not isinstance(st, str):
            st = str(st)
        sub = ev.get('subcmd') or ev.get('tool') or '?'
        if not isinstance(sub, str):
            sub = str(sub)
        ok = bool(ev.get('ok', True))
        if st not in by_stage:
            by_stage[st] = {'total': 0, 'fail': 0}
        by_stage[st]['total'] += 1
        by_subcmd[sub] += 1
        if not ok:
            by_stage[st]['fail'] += 1
            fails_by_subcmd[sub] += 1
            raw_err = ev.get('err')
            err_msg = (str(raw_err) if raw_err is not None else 'failed').strip()[:120] or 'failed'
            errors[(sub, err_msg)] += 1
            if sub == streak_cmd:
                streak_n += 1
            else:
                if streak_n >= 2:
                    retry_loops.append({'subcmd': streak_cmd, 'consecutive_fails': streak_n})
                streak_cmd, streak_n = sub, 1
        else:
            if streak_n >= 2:
                retry_loops.append({'subcmd': streak_cmd, 'consecutive_fails': streak_n})
            streak_cmd, streak_n = None, 0
    if streak_n >= 2:
        retry_loops.append({'subcmd': streak_cmd, 'consecutive_fails': streak_n})

    top_friction = [
        {'subcmd': sub, 'fails': cnt, 'total': by_subcmd[sub]}
        for sub, cnt in fails_by_subcmd.most_common(5)
    ]
    top_errors = [
        {'subcmd': sub, 'err': err, 'count': cnt}
        for (sub, err), cnt in errors.most_common(5)
    ]

    return {
        'version': VERSION,
        'root': os.path.abspath(root),
        'decisions': dec_meta,
        'probes': probes,
        'telemetry_events': len(events),
        'corrupt_events': corrupt_events,
        'total_fails': sum(v['fail'] for v in by_stage.values()),
        'by_stage': by_stage,
        'top_friction': top_friction,
        'retry_loops': retry_loops,
        'top_errors': top_errors,
        'case_study': {
            'exists': cs['exists'],
            'sections': {k: {'present': v['present'], 'filled': v['filled'], 'holes': v['holes']} for k, v in cs['sections'].items()},
            'highlights': _extract_highlights(cs),
        },
    }


def cmd_study(a):
    """gmk.py study check [--stage S0..S5] [--root DIR] [--json]
    gmk.py study digest [--root DIR] [--decisions FILE] [--json]   (ledger and CASE_STUDY.md: root, else root/docs)
    Inspect accompanying CASE_STUDY.md and summarize telemetry.jsonl into a 1-page beta triage digest."""
    a = list(a)
    json_out = '--json' in a
    a = [x for x in a if x != '--json']
    opt = {'--root': '.', '--stage': None, '--decisions': None}
    for k in opt:
        if k in a:
            i = a.index(k)
            if i + 1 >= len(a) or not a[i + 1].strip():
                sys.exit(f'FAIL {k} requires a non-empty value')
            opt[k] = a[i + 1]
            del a[i:i + 2]

    mode = a[0] if a else 'digest'
    if mode not in ('check', 'digest') or len(a) > 1:
        sys.exit(cmd_study.__doc__)

    root = opt['--root']
    if not os.path.isdir(root):
        msg = f'FAIL root directory not found: {root}'
        if json_out:
            print(json.dumps({'version': VERSION, 'ok': False, 'error': msg}, ensure_ascii=False))
            sys.exit(1)
        sys.exit(msg)
    if mode == 'check':
        cs = inspect_case_study(root)
        raw_st = opt['--stage']
        if raw_st:
            norm_map = {k.lower(): k for k in ALL_SECTIONS}
            target = norm_map.get(raw_st.strip().lower(), raw_st.strip().upper())
        else:
            target = None
        if target and target not in ALL_SECTIONS:
            msg = f'FAIL unknown stage {target}; expected 0, S0..S5, or Tổng kết'
            if json_out:
                print(json.dumps({'version': VERSION, 'exists': cs['exists'], 'pass': False, 'issues': [msg]}, ensure_ascii=False))
                sys.exit(1)
            sys.exit(msg)
        keys = [target] if target else list(ALL_SECTIONS)
        missing = []
        if not cs['exists']:
            missing.append('CASE_STUDY.md missing')
        else:
            for k in keys:
                s = cs['sections'].get(k) or {'present': False, 'filled': False, 'holes': 0}
                if not s['present']:
                    missing.append(f'{k}: missing section')
                elif not s['filled']:
                    missing.append(f'{k}: {s["holes"]} unfilled <...> placeholder(s)')
        ok = cs['exists'] and not missing
        if json_out:
            print(json.dumps({'version': VERSION, 'exists': cs['exists'], 'pass': ok, 'issues': missing, 'sections': {k: {x: y for x, y in v.items() if x != 'lines'} for k, v in cs['sections'].items()}}, ensure_ascii=False))
            sys.exit(0 if ok else 1)
        print(f'== gmk {VERSION} study check')
        if not cs['exists']:
            print('CASE_STUDY  missing (run `gmk.py init` or copy `kit/templates/CASE_STUDY.md`)')
            print('=> FAIL')
            sys.exit(1)
        for k in keys:
            s = cs['sections'][k]
            st = 'FILLED' if s['filled'] else (f'TODO ({s["holes"]} <...>)' if s['present'] else 'MISSING')
            print(f'{k:11s} {st}')
        print('=> ' + ('PASS' if ok else f'INCOMPLETE ({len(missing)})'))
        sys.exit(0 if ok else 1)

    dig = build_digest(root, opt['--decisions'])
    if json_out:
        print(json.dumps(dig, ensure_ascii=False))
        sys.exit(0)

    print(f'== gmk {VERSION} study digest ({os.path.basename(dig["root"])})')
    nl = dig['decisions']['netlist']
    print(f'Project     DECISIONS={dig["decisions"]["present"]} | netlist={nl["name"] + " " + nl["sha"] if nl else "unlocked"} | probes={", ".join(dig["probes"]) or "none"}')
    print(f'Telemetry   {dig["telemetry_events"]} event(s), {dig["total_fails"]} fail(s)' + (f' ({dig["corrupt_events"]} corrupt line(s) skipped)' if dig.get('corrupt_events') else ''))
    if dig['by_stage']:
        print('By stage    ' + ' | '.join(f'{k}: {v["total"]} ({v["fail"]} fail)' for k, v in dig['by_stage'].items()))
    if dig['top_friction']:
        print('Friction    ' + ' | '.join(f'{x["subcmd"]} {x["fails"]}/{x["total"]} fail' for x in dig['top_friction']))
    if dig['retry_loops']:
        print('Retry loops ' + ' | '.join(f'{x["subcmd"]} x{x["consecutive_fails"]}' for x in dig['retry_loops']))
    if dig['top_errors']:
        for e in dig['top_errors']:
            print(f'  err [{e["subcmd"]} x{e["count"]}]: {e["err"]}')
    cs_s = dig['case_study']
    if cs_s['exists']:
        summary = ' '.join(f'{k}:{"OK" if v["filled"] else "TODO"}' for k, v in cs_s['sections'].items())
        print(f'CASE_STUDY  {summary}')
        for h in cs_s['highlights']:
            print(f'  note: {h}')
    else:
        print('CASE_STUDY  absent')
    sys.exit(0)
