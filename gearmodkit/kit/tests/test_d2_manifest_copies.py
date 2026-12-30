"""D2: `gmk.py manifest --check --verify-copies` scope (--root, --exclude) and zero-copy guard (--min-copies).

Run:
  python3 -I gearmodkit/kit/tests/test_d2_manifest_copies.py gearmodkit/kit/tools/gmk.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'gmk.py'))
KIT = os.path.dirname(os.path.dirname(GMK))

fails = []
checks = 0


def chk(name, cond, detail=''):
    global checks
    checks += 1
    if not cond:
        fails.append(f'{name}: {detail}')


def run_gmk(gmk_path, cwd, *args):
    return subprocess.run(
        [sys.executable, '-X', 'utf8', '-I', gmk_path, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        timeout=60,
    )


def make_temp_kit(td):
    """Copy KIT into td/kit and refresh MANIFEST only in the temp copy so positive cases
    verify true rc=0 independently of whether the repo MANIFEST has been regenerated yet."""
    tkit = os.path.join(td, 'kit')
    shutil.copytree(KIT, tkit, ignore=shutil.ignore_patterns('__pycache__', '.pytest_cache'))
    tgmk = os.path.join(tkit, 'tools', 'gmk.py')
    r = run_gmk(tgmk, td, 'manifest', '--update')
    assert r.returncode == 0, f'temp manifest --update failed:\n{r.stdout}\n{r.stderr}'
    return tkit, tgmk


def write_file(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def main():
    td = tempfile.mkdtemp(prefix='gmk_d2_')
    try:
        tkit, tgmk = make_temp_kit(td)
        canon_path = os.path.join(tkit, 'templates', 'gmk_dk_runtime.h')
        with open(canon_path, encoding='utf-8') as _f:
            canon_text = _f.read()
        stale_text = '// stale copy\n' + canon_text

        scan = os.path.join(td, 'scan')
        empty = os.path.join(td, 'empty')
        os.makedirs(empty, exist_ok=True)

        live_copy = os.path.join(scan, 'live', 'gmk_dk_runtime.h')
        parked_copy = os.path.join(scan, 'parked', 'old', 'gmk_dk_runtime.h')
        write_file(live_copy, stale_text)
        write_file(parked_copy, stale_text)

        # (a) stale live + stale parked, excluding parked -> FAIL naming live, NOT parked
        r = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', scan, '--exclude', 'parked')
        out = r.stdout + r.stderr
        chk(
            '(a) exclude parked catches live stale only',
            r.returncode != 0
            and 'FAIL' in out
            and 'live/gmk_dk_runtime.h' in out
            and 'parked/old/gmk_dk_runtime.h' not in out,
            f'rc={r.returncode} out={out.strip()!r}',
        )

        # (a-json) same check with --json
        rj = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', scan, '--exclude', 'parked', '--json')
        try:
            pj = json.loads(rj.stdout)
        except Exception:
            pj = {}
        chk(
            '(a-json) structured JSON reports copies_checked=1 and only live mismatched',
            rj.returncode != 0
            and pj.get('pass') is False
            and pj.get('copies_checked') == 1
            and pj.get('copies_changed') == ['live/gmk_dk_runtime.h'],
            f'rc={rj.returncode} stdout={rj.stdout.strip()!r} stderr={rj.stderr.strip()!r}',
        )

        # (b) sync live copy to canonical -> PASS reporting 1 copy ok, still ignoring parked/
        write_file(live_copy, canon_text)
        r = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', scan, '--exclude', 'parked')
        out = r.stdout + r.stderr
        chk(
            '(b) synced live with exclude parked -> PASS with 1 ok',
            r.returncode == 0
            and 'PASS' in out
            and 'copies: 1 ok' in out
            and 'parked/old/gmk_dk_runtime.h' not in out,
            f'rc={r.returncode} out={out.strip()!r}',
        )

        # (c) empty root with --min-copies 1 -> FAIL (0 < 1)
        r = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', empty, '--min-copies', '1')
        out = r.stdout + r.stderr
        chk(
            '(c) empty root with --min-copies 1 -> FAIL (0 < 1)',
            r.returncode != 0
            and 'FAIL' in out
            and '0' in out
            and '1' in out,
            f'rc={r.returncode} out={out.strip()!r}',
        )
        rj = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', empty, '--min-copies', '1', '--json')
        try:
            pj = json.loads(rj.stdout)
        except Exception:
            pj = {}
        chk(
            '(c-json) empty root with --min-copies 1 -> JSON pass=False, copies_checked=0, min_copies=1',
            rj.returncode != 0
            and pj.get('pass') is False
            and pj.get('copies_checked') == 0
            and pj.get('min_copies') == 1
            and pj.get('copies_below_min') is True,
            f'rc={rj.returncode} stdout={rj.stdout.strip()!r} stderr={rj.stderr.strip()!r}',
        )

        # (d) empty root without --min-copies -> PASS rc=0 with explicit WARN and count 0
        r = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', empty)
        out = r.stdout + r.stderr
        chk(
            '(d) empty root without --min-copies -> PASS rc=0 with WARN and count 0',
            r.returncode == 0
            and 'PASS' in out
            and 'WARN' in out
            and '0' in out,
            f'rc={r.returncode} out={out.strip()!r}',
        )
        rj = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', empty, '--json')
        try:
            pj = json.loads(rj.stdout)
        except Exception:
            pj = {}
        chk(
            '(d-json) empty root without --min-copies -> JSON pass=True, copies_checked=0, warnings non-empty',
            rj.returncode == 0
            and pj.get('pass') is True
            and pj.get('copies_checked') == 0
            and bool(pj.get('warnings')),
            f'rc={rj.returncode} stdout={rj.stdout.strip()!r} stderr={rj.stderr.strip()!r}',
        )

        # (e) bad inputs: single FAIL line, rc != 0, no traceback
        bad_cases = [
            ('--min-copies abc', ['--check', '--verify-copies', '--root', empty, '--min-copies', 'abc'], '--min-copies'),
            ('--min-copies -1', ['--check', '--verify-copies', '--root', empty, '--min-copies', '-1'], '--min-copies'),
            ('--min-copies missing', ['--check', '--verify-copies', '--root', empty, '--min-copies'], '--min-copies'),
            ('--root /no/such/dir', ['--check', '--verify-copies', '--root', os.path.join(td, 'no_such_dir')], '--root'),
            ('--root missing', ['--check', '--verify-copies', '--root'], '--root'),
            ('--exclude missing', ['--check', '--verify-copies', '--root', empty, '--exclude'], '--exclude'),
        ]
        for label, args, want_flag in bad_cases:
            r = run_gmk(tgmk, td, 'manifest', *args)
            out = (r.stdout + r.stderr).strip()
            lines = [ln for ln in out.splitlines() if ln.strip()]
            chk(
                f'(e) bad input {label}',
                r.returncode != 0
                and 'Traceback' not in out
                and len(lines) == 1
                and lines[0].startswith('FAIL')
                and want_flag in lines[0],
                f'rc={r.returncode} lines={lines!r}',
            )

        # (f) --exclude exact top-level name and relative prefix (no sibling prefix bleed)
        scan_f = os.path.join(td, 'scan_f')
        write_file(os.path.join(scan_f, 'live', 'gmk_dk_runtime.h'), canon_text)
        write_file(os.path.join(scan_f, 'parked', 'old', 'gmk_dk_runtime.h'), stale_text)
        write_file(os.path.join(scan_f, 'parked_live', 'gmk_dk_runtime.h'), stale_text)
        write_file(os.path.join(scan_f, 'sub', 'skip', 'gmk_dk_runtime.h'), stale_text)
        write_file(os.path.join(scan_f, 'sub', 'skip_keep', 'gmk_dk_runtime.h'), canon_text)
        r = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', scan_f, '--exclude', 'parked,sub/skip')
        out = r.stdout + r.stderr
        chk(
            '(f) exclude does not bleed into sibling prefixes (parked_live caught, parked & sub/skip ignored)',
            r.returncode != 0
            and 'parked_live/gmk_dk_runtime.h' in out
            and 'parked/old/gmk_dk_runtime.h' not in out
            and 'sub/skip/gmk_dk_runtime.h' not in out,
            f'rc={r.returncode} out={out.strip()!r}',
        )

        # sync parked_live -> all 3 non-excluded copies pass (live, parked_live, sub/skip_keep)
        write_file(os.path.join(scan_f, 'parked_live', 'gmk_dk_runtime.h'), canon_text)
        r = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', scan_f, '--exclude', 'parked,sub/skip')
        out = r.stdout + r.stderr
        chk(
            '(f2) after syncing parked_live -> PASS with 3 ok',
            r.returncode == 0
            and 'PASS' in out
            and 'copies: 3 ok' in out,
            f'rc={r.returncode} out={out.strip()!r}',
        )

        # (g) canonical symlink inside scan root is still skipped via realpath
        scan_g = os.path.join(td, 'scan_g')
        os.makedirs(scan_g, exist_ok=True)
        try:
            os.symlink(canon_path, os.path.join(scan_g, 'gmk_dk_runtime.h'))
            has_symlink = True
        except OSError:
            has_symlink = False
        if has_symlink:
            r = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', scan_g)
            out = r.stdout + r.stderr
            chk(
                '(g) symlink to canonical file skipped via realpath -> 0 copies checked + WARN',
                r.returncode == 0 and 'PASS' in out and 'WARN' in out and '0' in out,
                f'rc={r.returncode} out={out.strip()!r}',
            )
    finally:
        shutil.rmtree(td, ignore_errors=True)

    if fails:
        print(f'FAIL test_d2_manifest_copies: {len(fails)}/{checks} checks\n  ' + '\n  '.join(fails))
        sys.exit(1)
    print(f'PASS test_d2_manifest_copies: {checks}/{checks} checks')


if __name__ == '__main__':
    main()
