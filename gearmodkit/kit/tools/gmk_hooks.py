#!/usr/bin/env python3
"""Gear Mod Kit lifecycle hooks (`SessionStart`, `PreToolUse`, `PostToolUse`) for Antigravity (`hooks.json`) and, since 0.15.3,
Claude Code (`hooks/hooks.json`, payload `tool_name`/`tool_input`, answer `hookSpecificOutput`)."""
import datetime, json, os, re, shlex, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, 'reconfigure'):
        _s.reconfigure(encoding='utf-8', errors='replace')

from gmk.core import find_ledger, net_rows
from gmk.stage import evaluate_stages


def _is_kit_root(d):
    return bool(d and (os.path.isfile(os.path.join(d, 'kit', 'VERSION')) or (os.path.isfile(os.path.join(d, 'VERSION')) and os.path.isfile(os.path.join(d, 'MANIFEST')))))


def _find_project_root(path):
    """Walk upward from `path` (up to 6 levels) for a GMK Project containing a single DECISIONS*.md (never inside kit/)."""
    if not path:
        return None
    cur = os.path.abspath(path)
    if os.path.isfile(cur) or not os.path.exists(cur):
        cur = os.path.dirname(cur)
    while cur and not os.path.isdir(cur):
        parent = os.path.dirname(cur)
        if parent == cur:
            return None
        cur = parent
    norm_cur = cur.replace('\\', '/')
    norm_cmp = norm_cur.lower() if os.name == 'nt' else norm_cur
    if (
        '/kit/templates' in norm_cmp or norm_cmp.endswith('/kit') or '/kit/' in norm_cmp
        or norm_cmp.endswith('/fixtures') or '/fixtures/' in norm_cmp
    ):
        return None
    for _ in range(6):
        if not cur or not os.path.isdir(cur):
            break
        if _is_kit_root(cur):
            return None
        dec, _ = find_ledger(cur, None)
        if dec:
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return None


def _candidate_dirs(payload):
    dirs = []
    cwd = payload.get('cwd') or ''
    if cwd:
        dirs.append(cwd)
    for wp in payload.get('workspacePaths') or []:
        if wp and wp not in dirs:
            dirs.append(wp)
    return dirs


def handle_session_start(payload):
    msgs = []
    for d in _candidate_dirs(payload):
        proj = _find_project_root(d)
        if proj:
            st = evaluate_stages(proj)
            if st['ok']:
                s = st['stages']
                nl = st['netlist']
                nl_txt = f"{nl['name']} ({nl['sha']})" if nl else 'unlocked'
                flags = ' '.join(f"{k}:{'PASS' if s[k]['pass'] else 'FAIL'}" for k in ('S0', 'S1', 'S2'))
                has_cs = os.path.isfile(os.path.join(proj, 'CASE_STUDY.md'))
                msgs.append(
                    f"[gear-mod-kit {st['version']}] Project `{os.path.basename(proj)}` | "
                    f"Stage `{st['current']}` ({flags}) | Netlist: {nl_txt}"
                    + (" | CASE_STUDY.md attached" if has_cs else "")
                    + f"\nNext: {st['next']}"
                )
                break
        elif _is_kit_root(d):
            ver_p = os.path.join(d, 'kit', 'VERSION')
            if not os.path.isfile(ver_p):
                ver_p = os.path.join(d, 'VERSION')
            ver = open(ver_p, encoding='utf-8').read().strip() if os.path.isfile(ver_p) else '?'
            msgs.append(
                f"[gear-mod-kit {ver}] Kit workspace detected. Check `CLAUDE.md` / `docs/NEXT_AGENT_PROMPT.md`; "
                f"run `python -X utf8 -I kit/tools/gmk.py selftest --fast` & `version --write` after tool edits."
            )
            break
    if not msgs:
        return {}
    return {'injectSteps': [{'systemMessage': {'systemMessage': '\n'.join(msgs)}}]}


def _deny(reason):
    return {'decision': 'deny', 'reason': reason}


def _allow():
    return {'decision': 'allow'}


def _extract_new_text(args):
    parts = []
    if isinstance(args.get('Content'), str):
        parts.append(args['Content'])
    if isinstance(args.get('Replacement'), str):
        parts.append(args['Replacement'])
    for e in args.get('Edits') or []:
        if isinstance(e, dict) and isinstance(e.get('Replacement'), str):
            parts.append(e['Replacement'])
    return '\n'.join(parts)


def _norm_path(p):
    return os.path.abspath(p).replace('\\', '/')


def _resolve_target_path(target, payload):
    if os.path.isabs(target):
        return os.path.abspath(target)
    base_dir = payload.get('cwd') or (payload.get('workspacePaths') or [''])[0] or os.getcwd()
    return os.path.abspath(os.path.join(base_dir, target))


def _check_file_tool(args, payload):
    target = args.get('Path') or ''
    if not target:
        return _allow()
    abs_target = _resolve_target_path(target, payload)
    norm = _norm_path(abs_target)
    norm_cmp = norm.lower() if os.name == 'nt' else norm
    base = os.path.basename(norm)

    # 1. Never manually edit kit/MANIFEST
    if norm_cmp.endswith('/kit/manifest') if os.name == 'nt' else norm.endswith('/kit/MANIFEST'):
        return _deny('kit/MANIFEST must not be edited manually (S5/CLAUDE.md). Run `gmk.py version --write` instead.')

    proj = _find_project_root(abs_target)
    if not proj:
        return _allow()

    rel = os.path.relpath(abs_target, proj).replace('\\', '/')
    rel_cmp = rel.lower() if os.name == 'nt' else rel

    # 2. Never copy AGENTS.md into a Gear Project
    if rel_cmp == 'agents.md' if os.name == 'nt' else rel == 'AGENTS.md':
        return _deny('Do not copy AGENTS.md into a Gear Project; rules live in the gear-mod-kit plugin (`kit/AGENTS.md`).')

    # 3. No manual `# dsp sha256` stamp edits in evidence files
    new_text = _extract_new_text(args)
    if '# dsp sha256' in new_text and (
        rel_cmp.startswith('evidence/')
        or re.match(r'^tests/(?:audit4b|verify_cpp|cpu)', rel, re.I)
    ):
        return _deny('0.14.1 guard: Do not hand-write `# dsp sha256` stamps into evidence files; re-run `dk verify-cpp`, `audit-4b`, or `gmk.py dsp-stamp`.')

    # 4. S0/S1 DSP guard: no writing DSP C++ source before S1 golden netlist is locked
    if (rel_cmp.startswith('dsp/') or rel_cmp.startswith('source/')) and base.lower().endswith(('.h', '.hpp', '.hh', '.cpp', '.cc', '.cxx', '.c')):
        dec, _ = find_ledger(proj, None)
        if dec:
            rows = net_rows(open(dec, encoding='utf-8', errors='replace').read())
            if not rows:
                return _deny('S0/S1 guard: S1 golden netlist is not locked in DECISIONS.md yet. Run `gmk.py lock` before editing DSP code.')

    return _allow()


def _tokenize_cmd(cmd):
    try:
        tokens = shlex.split(cmd, posix=False)
    except ValueError:
        tokens = cmd.split()
    return [t.strip('"\'') for t in tokens]


def _extract_root_flag(tokens):
    for i, t in enumerate(tokens):
        if t == '--root' and i + 1 < len(tokens):
            return tokens[i + 1]
        if t.startswith('--root='):
            return t.split('=', 1)[1]
    return None


def _check_run_command(args, payload):
    cmd = args.get('CommandLine') or ''
    if not cmd or 'gmk.py' not in cmd.lower():
        return _allow()
    tokens = _tokenize_cmd(cmd)
    gmk_indices = [i for i, t in enumerate(tokens) if t.lower().endswith('gmk.py')]
    if not gmk_indices:
        return _allow()

    for gmk_idx in gmk_indices:
        sub = tokens[gmk_idx + 1:]
        if not sub:
            continue
        dsp_blocked = (
            (sub[0] == 'audit-4b')
            or (sub[0] == 'dk' and len(sub) > 1 and sub[1] in ('emit', 'bridge', 'verify-cpp'))
        )
        if not dsp_blocked:
            continue
        root_arg = _extract_root_flag(sub)
        if root_arg:
            base_dir = payload.get('cwd') or (payload.get('workspacePaths') or [''])[0] or os.getcwd()
            cand = os.path.join(base_dir, root_arg) if not os.path.isabs(root_arg) else root_arg
            proj = _find_project_root(cand)
        else:
            proj = _resolve_command_project(cmd, payload)
        if not proj:
            continue
        dec, _ = find_ledger(proj, None)
        if dec and not net_rows(open(dec, encoding='utf-8', errors='replace').read()):
            return _deny('S0/S1 guard: cannot run DSP emit/bridge/verify-cpp/audit-4b before S1 golden netlist is locked (`gmk.py lock`).')
    return _allow()


def handle_pre_tool_use(payload):
    tc = payload.get('toolCall') or {}
    name = tc.get('name') or ''
    args = tc.get('args') or {}
    if name in ('write_file', 'edit_file'):
        return _check_file_tool(args, payload)
    if name == 'run_command':
        return _check_run_command(args, payload)
    return _allow()


def _infer_stage_fast(proj):
    dec, _ = find_ledger(proj, None)
    if not dec:
        return 'S0'
    txt = open(dec, encoding='utf-8', errors='replace').read()
    rows = net_rows(txt)
    if not rows:
        return 'S0/S1'
    if re.search(r'^\s*[-*]?\s*dsp:\s*[^<\s]', txt, re.M):
        return 'S3+'
    return 'S2'


def _resolve_command_project(cmd, payload):
    tokens = _tokenize_cmd(cmd)
    root_arg = _extract_root_flag(tokens)
    base_dir = payload.get('cwd') or (payload.get('workspacePaths') or [''])[0] or os.getcwd()
    if not root_arg:
        m_cd = re.search(r'(?:Set-Location|cd)\s+(?:/d\s+)?["\']?([^"\';&\r\n]+)', cmd, re.I)
        if m_cd:
            cd_raw = m_cd.group(1).strip()
            cd_path = cd_raw if os.path.isabs(cd_raw) else os.path.abspath(os.path.join(base_dir, cd_raw))
            if os.path.isdir(cd_path):
                base_dir = cd_path
    cand = os.path.join(base_dir, root_arg) if (root_arg and not os.path.isabs(root_arg)) else (root_arg or base_dir)
    return _find_project_root(cand)


def _extract_subcmd(cmd):
    if 'gmk.py' in cmd:
        try:
            tokens = [t.strip('"\'') for t in shlex.split(cmd, posix=False)]
        except ValueError:
            tokens = cmd.split()
        gi = next((i for i, t in enumerate(tokens) if t.endswith('gmk.py')), None)
        if gi is not None and gi + 1 < len(tokens):
            sub = tokens[gi + 1]
            if sub in ('dk', 'spice', 'sources', 'stage', 'study') and gi + 2 < len(tokens) and not tokens[gi + 2].startswith('-'):
                return f'{sub} {tokens[gi + 2]}'
            return sub
    for tool in ('s1_check.py', 'fit_curve.py', 'audit_mutate.py', 'check_sync.py', 'cmake', 'pluginval', 'ctest'):
        if tool in cmd:
            return tool
    return 'shell'


def handle_post_tool_use(payload):
    """Silent flight recorder -> <proj>/evidence/telemetry.jsonl (returns {})."""
    tc = payload.get('toolCall') or {}
    name = tc.get('name') or ''
    args = tc.get('args') or {}
    proj = None
    subcmd = name

    if name in ('write_file', 'edit_file'):
        target = args.get('Path') or ''
        if target:
            target = _resolve_target_path(target, payload)   # 0.15.2: relative Path resolves against payload cwd, as in PreToolUse
        proj = _find_project_root(target)
        if proj:
            subcmd = os.path.relpath(target, proj).replace('\\', '/')
    elif name == 'run_command':
        cmd = args.get('CommandLine') or ''
        proj = _resolve_command_project(cmd, payload)
        subcmd = _extract_subcmd(cmd)

    if not proj:
        return {}

    err = (payload.get('error') or '').strip()
    rec = {
        'ts': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'step': payload.get('stepIdx'),
        'stage': _infer_stage_fast(proj),
        'tool': name,
        'subcmd': subcmd,
        'ok': not bool(err),
    }
    if err:
        rec['err'] = err[:200]
    try:
        evd = os.path.join(proj, 'evidence')
        os.makedirs(evd, exist_ok=True)
        with open(os.path.join(evd, 'telemetry.jsonl'), 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    except OSError:
        pass
    return {}


_CC_FILE = {'Write': 'write_file', 'Edit': 'edit_file', 'MultiEdit': 'edit_file'}
_CC_SHELL = {'Bash', 'PowerShell'}


def from_claude_code(payload):
    """0.15.3: Claude Code payload (tool_name / tool_input / tool_response) -> the toolCall shape the handlers read. Other payloads unchanged."""
    if 'tool_name' not in payload and payload.get('hook_event_name') != 'SessionStart':
        return payload
    out = dict(payload); name = payload.get('tool_name') or ''; ti = payload.get('tool_input') or {}
    if name in _CC_FILE:
        args = {'Path': ti.get('file_path') or ''}
        if isinstance(ti.get('content'), str): args['Content'] = ti['content']
        if isinstance(ti.get('new_string'), str): args['Replacement'] = ti['new_string']
        args['Edits'] = [{'Replacement': e.get('new_string')} for e in ti.get('edits') or [] if isinstance(e, dict)]
        out['toolCall'] = {'name': _CC_FILE[name], 'args': args}
    elif name in _CC_SHELL:
        out['toolCall'] = {'name': 'run_command', 'args': {'CommandLine': ti.get('command') or ''}}
    tr = payload.get('tool_response')
    if isinstance(tr, dict) and tr.get('error'): out['error'] = str(tr['error'])
    return out


def to_claude_code(mode, res):
    """0.15.3: handler answer -> Claude Code hook output (`{}` = no decision)."""
    if res.get('decision') == 'deny':
        return {'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'deny', 'permissionDecisionReason': res.get('reason', '')}}
    if mode == 'session-start' and res.get('injectSteps'):
        txt = '\n'.join(st.get('systemMessage', {}).get('systemMessage', '') for st in res['injectSteps'])
        return {'hookSpecificOutput': {'hookEventName': 'SessionStart', 'additionalContext': txt}}
    return {}


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ''
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except Exception as e:
        print(f'gmk_hooks: unreadable hook payload ({type(e).__name__}: {e}); no gate rule was applied to this call', file=sys.stderr)
        payload = {}
    cc = 'tool_name' in payload or 'hook_event_name' in payload
    payload = from_claude_code(payload)
    if mode == 'session-start':
        res = handle_session_start(payload)
    elif mode == 'pre-tool-use':
        res = handle_pre_tool_use(payload)
    elif mode == 'post-tool-use':
        res = handle_post_tool_use(payload)
    else:
        sys.exit('usage: gmk_hooks.py session-start|pre-tool-use|post-tool-use')
    print(json.dumps(to_claude_code(mode, res) if cc else res, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
