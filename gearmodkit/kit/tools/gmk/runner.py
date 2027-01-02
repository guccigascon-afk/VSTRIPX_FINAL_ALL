"""gmk.runner — S3->S5 fail-fast pipeline runner (`gmk.py run`)."""
import json
import os
import re
import signal
import subprocess
import sys

from gmk.core import EXIT_TOOL_ERROR, GMK, MAX_TIMEOUT, json_schema_v1, usage_exit

STAGES = ('S3', 'S4', 'S5')
DEFAULT_STAGE_TIMEOUT = 1800


def _stage_timeout(default=DEFAULT_STAGE_TIMEOUT):
    """Parse GMK_RUN_STAGE_TIMEOUT: unset/blank -> default (1800s); else fail-closed whole number in 1..MAX_TIMEOUT."""
    env = os.environ.get('GMK_RUN_STAGE_TIMEOUT', '').strip()
    if not env:
        return int(default)
    if re.fullmatch(r'[1-9]\d*', env, re.ASCII):
        val = int(env)
        if 0 < val <= MAX_TIMEOUT:
            return val
    raise ValueError(
        f'invalid GMK_RUN_STAGE_TIMEOUT value: {env!r} '
        f'(must be a whole number > 0 and <= {int(MAX_TIMEOUT)})'
    )


def _stage_commands(root, decisions=None):
    base = [sys.executable, '-X', 'utf8', '-I', GMK]
    root_args = ['--root', root]
    dec_args = ['--decisions', decisions] if decisions else []
    return {
        'S3': base + ['check'] + root_args + dec_args,
        'S4': base + ['check', '--release'] + root_args + dec_args,
        'S5': base + ['freeze'] + root_args + dec_args,
    }


def _kill_tree(p):
    """Kill the stage and everything it started (ngspice, g++, a nested gmk.py)."""
    try:
        if os.name == 'nt':
            subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True, timeout=15)
        else:
            os.killpg(p.pid, signal.SIGKILL)
    except (OSError, subprocess.TimeoutExpired):
        pass
    try:
        p.kill()
    except OSError:
        pass


def _default_executor(stage, cmd, cwd):
    timeout = _stage_timeout()
    try:
        p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             encoding='utf-8', errors='replace', start_new_session=True)   # its own group on POSIX; ignored on Windows
    except OSError as e:
        return EXIT_TOOL_ERROR, '', f'FAIL {stage} launch error: {e}'
    try:
        out, err = p.communicate(timeout=timeout)
        return p.returncode, out, err
    except subprocess.TimeoutExpired:
        _kill_tree(p)
        try:
            out, err = p.communicate(timeout=10)
        except subprocess.TimeoutExpired as e:   # a process that left the group still holds the pipe
            out, err = (b.decode('utf-8', 'replace') if isinstance(b, bytes) else b or '' for b in (e.stdout, e.stderr))
        return EXIT_TOOL_ERROR, out, f'{err}\nFAIL {stage} timeout after {timeout}s'.strip()
    except BaseException:   # Ctrl-C does not reach the new group by itself
        _kill_tree(p)
        try:
            p.wait(timeout=10)
        except Exception:
            pass
        for stream in (p.stdin, p.stdout, p.stderr):
            if stream is not None:
                stream.close()
        raise


def run_pipeline(root='.', from_stage='S3', to_stage='S5', decisions=None, dry_run=False, executor=None):
    """Run S3->S5 stages fail-fast, stopping at the first non-zero return code and preserving exact rc."""
    f_stage = (from_stage or 'S3').upper()
    t_stage = (to_stage or 'S5').upper()
    if f_stage not in STAGES:
        raise ValueError(f'invalid --from stage {from_stage!r}; expected one of {", ".join(STAGES)}')
    if t_stage not in STAGES:
        raise ValueError(f'invalid --to stage {to_stage!r}; expected one of {", ".join(STAGES)}')
    i0, i1 = STAGES.index(f_stage), STAGES.index(t_stage)
    if i0 > i1:
        raise ValueError(f'invalid stage range: --from {f_stage} is after --to {t_stage}')

    abs_root = os.path.abspath(root or '.')
    cmds = _stage_commands(abs_root, decisions=decisions)
    exec_fn = executor or _default_executor
    results = []
    exit_code = 0
    failed_stage = None

    for stage in STAGES[i0:i1 + 1]:
        cmd = cmds[stage]
        if dry_run:
            results.append({'stage': stage, 'cmd': cmd, 'rc': 0, 'status': 'DRY_RUN', 'stdout': '', 'stderr': ''})
            continue
        rc, out, err = exec_fn(stage, cmd, abs_root)
        status = 'PASS' if rc == 0 else 'FAIL'
        results.append({'stage': stage, 'cmd': cmd, 'rc': rc, 'status': status, 'stdout': out, 'stderr': err})
        if rc != 0:
            exit_code = rc
            failed_stage = stage
            break

    payload = json_schema_v1(
        'run',
        exit_code == 0,
        status=('DRY_RUN' if dry_run else ('PASS' if exit_code == 0 else 'FAIL')),
        exit_code=exit_code,
        root=abs_root,
        from_stage=f_stage,
        to_stage=t_stage,
        decisions=decisions,
        dry_run=bool(dry_run),
        failed_stage=failed_stage,
        stages=results,
    )
    if dry_run:
        payload['pass'] = None   # nothing ran
    return payload


def cmd_run(a, executor=None):
    """gmk.py run [--root DIR] [--from S3|S4|S5] [--to S3|S4|S5] [--decisions FILE] [--dry-run] [--json]
    Run S3->S5 sequentially in fail-fast mode: stop at the first failing stage and return its exact exit code."""
    a = list(a)
    if '--help' in a or '-h' in a:
        print(f'usage: {cmd_run.__doc__}')
        sys.exit(0)

    opt = {'--root': '.', '--from': 'S3', '--to': 'S5', '--decisions': None}
    dry_run = False
    as_json = False
    i = 0
    while i < len(a):
        tok = a[i]
        if tok == '--dry-run':
            dry_run = True
            i += 1
        elif tok == '--json':
            as_json = True
            i += 1
        elif tok in opt:
            if i + 1 >= len(a) or not a[i + 1]:
                usage_exit(f'FAIL {tok} requires a value', rc=2)
            opt[tok] = a[i + 1]
            i += 2
        elif any(tok.startswith(k + '=') for k in opt):
            k, v = tok.split('=', 1)
            if not v:
                usage_exit(f'FAIL {k} requires a value', rc=2)
            opt[k] = v
            i += 1
        else:
            usage_exit(f'FAIL unknown argument for run: {tok}\nusage: {cmd_run.__doc__}', rc=2)

    try:
        payload = run_pipeline(
            root=opt['--root'],
            from_stage=opt['--from'],
            to_stage=opt['--to'],
            decisions=opt['--decisions'],
            dry_run=dry_run,
            executor=executor,
        )
    except ValueError as e:
        usage_exit(f'FAIL {e}', rc=2)

    if as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        for s in payload['stages']:
            print(f"[{s['stage']}] {s['status']} (rc={s['rc']}) {' '.join(s['cmd'])}")
            if s['stdout']:
                print(s['stdout'].rstrip())
            if s['stderr']:
                print(s['stderr'].rstrip(), file=sys.stderr)
        if payload['dry_run']:
            print(f"DRY_RUN S3->S5 plan ({payload['from_stage']}..{payload['to_stage']})")
        elif payload['pass']:
            print(f"PASS run {payload['from_stage']}..{payload['to_stage']}")
        else:
            print(f"FAIL run stopped at {payload['failed_stage']} (rc={payload['exit_code']})", file=sys.stderr)

    sys.exit(payload['exit_code'])
