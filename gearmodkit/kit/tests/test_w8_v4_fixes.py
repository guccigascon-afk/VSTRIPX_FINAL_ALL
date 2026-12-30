#!/usr/bin/env python3
"""TDD regression tests for Wave 8 Slot 1 Patch v4 (F1, F3, B5a, B5b, B3a, F4)."""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
KIT_ROOT = os.path.dirname(HERE)
REPO_ROOT = os.path.dirname(KIT_ROOT)
TOOLS = os.path.join(KIT_ROOT, 'tools')
sys.path.insert(0, TOOLS)

S1_CHECK = os.path.join(TOOLS, 'extra', 's1_check.py')
CHECK_SYNC = os.path.join(TOOLS, 'check_sync.py')
HPH_CHECK = os.path.join(TOOLS, 'extra', 'hph_check.py')
WRAPPER_CHECK = os.path.join(TOOLS, 'extra', 'wrapper_check.py')
GMK_PY = os.path.join(TOOLS, 'gmk.py')


def _write(path, content, mode='w'):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if 'b' in mode:
        with open(path, mode) as f:
            f.write(content)
    else:
        with open(path, mode, encoding='utf-8') as f:
            f.write(content)


def test_f1_netgen_tmpdir_paths():
    if not shutil.which('netgen-lvs'):
        return 'SKIP (no netgen-lvs)'
    net_a = (
        '.section MAIN 1\n'
        'R1  R  10k  1=IN 2=OUT\n'
        'C1  C  1u   1=OUT 2=0V\n'
    )
    net_b = (
        '.section MAIN 1\n'
        'R1  R  10k  1=IN 2=MID\n'
        'C1  C  1u   1=MID 2=0V\n'
    )  # different net names, identical topology, different file content
    errs = []
    with tempfile.TemporaryDirectory() as base:
        pa = os.path.join(base, 'a.net')
        pb = os.path.join(base, 'b.net')
        _write(pa, net_a)
        _write(pb, net_b)
        for label in ('ascii_clean', 'dir with spaces', 'Thư mục thử nghiệm'):
            td = os.path.join(base, label)
            os.makedirs(td, exist_ok=True)
            env = dict(os.environ, TMPDIR=td, TEMP=td, TMP=td)
            r = subprocess.run(
                [sys.executable, '-I', S1_CHECK, 'lvs', pa, pb],
                env=env, capture_output=True, text=True, encoding='utf-8', errors='replace',
            )
            if r.returncode != 0 or '=> PASS lvs' not in r.stdout:
                errs.append(f'{label}: rc={r.returncode} out={r.stdout.strip()[-200:]!r} err={r.stderr.strip()[-200:]!r}')
    if errs:
        raise AssertionError('; '.join(errs))
    return 'OK (ascii_clean, dir with spaces, Thư mục thử nghiệm)'


def test_f3_check_sync_corrupted_map():
    fix = os.path.join(REPO_ROOT, 'fixtures', 'handwritten_ref')
    net = os.path.join(fix, 'netlist', 'REF.net')
    hdr = os.path.join(fix, 'source', 'ModelData.h')
    good_map = os.path.join(fix, 'sync_map.tsv')
    r_ok = subprocess.run(
        [sys.executable, '-I', CHECK_SYNC, net, hdr, good_map],
        capture_output=True, text=True, encoding='utf-8', errors='replace',
    )
    if r_ok.returncode != 0:
        raise AssertionError(f'clean baseline failed: rc={r_ok.returncode} out={r_ok.stdout} err={r_ok.stderr}')
    errs = []
    with tempfile.TemporaryDirectory() as td:
        cases = [
            ('nul_and_bad', b'BAD\tMALFORMED\n\x00\t123\n'),
            ('invalid_ident', b'123BAD\t10k\n'),
            ('invalid_at_rail', b'@BAD\t-\trail\th\xc3\xa3ng\t15\n'),
            ('invalid_num_rail', b'12345\t-\trail\th\xc3\xa3ng\t15\n'),
            ('empty_expr', b'R1\t\n'),
        ]
        for name, data in cases:
            mp = os.path.join(td, f'{name}.tsv')
            _write(mp, data, mode='wb')
            r = subprocess.run(
                [sys.executable, '-I', CHECK_SYNC, net, hdr, mp],
                capture_output=True, text=True, encoding='utf-8', errors='replace',
            )
            if r.returncode == 0:
                errs.append(f'{name}: expected rc!=0, got rc=0 out={r.stdout.strip()!r}')
        # High 4: fixture rail names (+24V, +15V, -15V, 48V, VCC.A) must be accepted like `dk op`
        with open(good_map, 'r', encoding='utf-8') as f:
            good_rails = f.read() + ''.join(
                f'{rn}\t-\trail\thãng\t15\n' for rn in ('+24V', '+15V', '-15V', '48V', 'VCC.A')
            )
        rmp = os.path.join(td, 'rails.tsv')
        _write(rmp, good_rails)
        r_rail = subprocess.run(
            [sys.executable, '-I', CHECK_SYNC, net, hdr, rmp],
            capture_output=True, text=True, encoding='utf-8', errors='replace',
        )
        if r_rail.returncode != 0:
            errs.append(f'rails: expected rc=0, got rc={r_rail.returncode} out={r_rail.stdout.strip()!r} err={r_rail.stderr.strip()!r}')
    if errs:
        raise AssertionError('; '.join(errs))
    return 'OK (baseline + rails rc=0; corrupted/NUL/invalid_ident/empty_expr rc!=0)'


def test_b5a_b5b_superseded_blocking():
    from gmk.gate.bridge_gate import superseded_lines
    net_sha = 'deadbeef12345678'
    errs = []
    with tempfile.TemporaryDirectory() as root:
        sup = os.path.join(root, 'evidence', 'superseded')
        os.makedirs(sup, exist_ok=True)
        # B5a: failing audit4b moved to superseded/ WITHOUT `# vst3` line
        a4b = os.path.join(sup, 'audit4b_5k.txt')
        _write(
            a4b,
            f'# cmd: gmk.py audit-4b --f 5000\n'
            f'netlist REF.net sha256 {net_sha[:8]}\n'
            f'product: REF, 5000 Hz @ -10 dBu, Oracle\n'
            f'=> SỬA\n',
        )
        # B5b: failing os_pick moved to superseded/ matching current netlist sha
        osp = os.path.join(sup, 'os_pick_hot.txt')
        _write(
            osp,
            f'netlist REF.net sha256 {net_sha[:8]}\n'
            f'product: --set SW1=A | --linearize - (Oracle: full circuit)\n'
            f'=> os-pick: FAIL alias -30 dB\n',
        )
        lines = superseded_lines(root, net_sha, '')
        a4b_hits = [ok for txt, ok in lines if 'audit4b_5k.txt' in txt]
        osp_hits = [ok for txt, ok in lines if 'os_pick_hot.txt' in txt]
        if not a4b_hits or any(a4b_hits):
            errs.append(f'B5a audit4b_5k.txt did not block: hits={a4b_hits} lines={lines}')
        if not osp_hits or any(osp_hits):
            errs.append(f'B5b os_pick_hot.txt did not block: hits={osp_hits} lines={lines}')
    if errs:
        raise AssertionError('; '.join(errs))
    return 'OK (B5a audit4b and B5b os_pick in superseded/ both block with ok=False)'


def test_b3a_all_classes_blocked():
    from gmk import sources as gs
    classes = ('repo', 'designer-forum', 'build-thread', 'bench', 'patent', 'datasheet', 'web')
    def _make_blocked(root, cls, sid, k):
        url = f'https://example.invalid/{cls}/{k}'
        body = f'URL {url}\nall attempts failed: direct:403:0B wayback:403:0B\n'
        bsha = hashlib.sha256(body.encode('utf-8')).hexdigest()
        txt = f'# sid: {sid}\n# status=BLOCKED attempts=direct:403 wayback:403 body_sha={bsha}\n# ---\n{body}'
        fp = os.path.join(root, 'sources', 'ev', f'{sid}.txt')
        _write(fp, txt)
        with open(fp, 'rb') as f:
            fsha = hashlib.sha256(f.read()).hexdigest()
        return f'{sid}\t{cls}\t{url}\tBLOCKED\t2026-12-26\tsources/ev/{sid}.txt\t{fsha}\t-\ttool=kit-fetch'

    with tempfile.TemporaryDirectory() as root:
        rows = []
        idx = 1
        for cls in classes:
            for k in (1, 2):
                rows.append(_make_blocked(root, cls, f'S{idx:03d}', k)); idx += 1
        _write(os.path.join(root, 'sources', 'search_log.tsv'), '\n'.join(rows) + '\n')
        n, bad = gs._sources_audit(root)
        if not bad:
            raise AssertionError(f'B3a: all {len(classes)} classes BLOCKED returned PASS (n={n}, bad={bad})')

    # Medium 2 (X-L1): repo OPENED via grep + all 6 external classes BLOCKED twice must STILL FAIL
    with tempfile.TemporaryDirectory() as root:
        rows = []
        body_r = '$ grep -rniE \'Testgear\' docs\ndocs/a.md:1:Testgear\n[1 match(es) in 1 file(s)]\n'
        fp_r = os.path.join(root, 'sources', 'ev', 'S001.txt')
        _write(fp_r, body_r)
        with open(fp_r, 'rb') as f:
            fsha_r = hashlib.sha256(f.read()).hexdigest()
        rows.append(f'S001\trepo\tgrep:Testgear\tOPENED\t2026-12-26\tsources/ev/S001.txt\t{fsha_r}\tFOUND\ttool=kit-grep')
        idx = 2
        for cls in classes[1:]:
            for k in (1, 2):
                rows.append(_make_blocked(root, cls, f'S{idx:03d}', k)); idx += 1
        _write(os.path.join(root, 'sources', 'search_log.tsv'), '\n'.join(rows) + '\n')
        n2, bad2 = gs._sources_audit(root)
        if not bad2 or not any('BLOCKED' in b for b in bad2):
            raise AssertionError(f'M2: repo OPENED + 6 external BLOCKED returned PASS (n={n2}, bad={bad2})')

        # Positive control: opening 1 external class (web) releases the all-external-BLOCKED rule
        body_w = '# source: https://example.invalid/web/ok\n# capture: tool=kit-fetch status=200 body_sha=' + hashlib.sha256(b'testgear specs').hexdigest() + '\n# ---\ntestgear specs\n'
        fp_w = os.path.join(root, 'sources', 'ev', f'S{idx:03d}.txt')
        _write(fp_w, body_w)
        with open(fp_w, 'rb') as f:
            fsha_w = hashlib.sha256(f.read()).hexdigest()
        rows = [r for r in rows if '\tweb\t' not in r]
        rows.append(f'S{idx:03d}\tweb\thttps://example.invalid/web/ok\tOPENED\t2026-12-26\tsources/ev/S{idx:03d}.txt\t{fsha_w}\tFOUND\ttool=kit-fetch')
        _write(os.path.join(root, 'sources', 'search_log.tsv'), '\n'.join(rows) + '\n')
        _, bad3 = gs._sources_audit(root)
        if any('all external source classes are BLOCKED' in b for b in bad3):
            raise AssertionError(f'M2 control: 1 external class OPENED still triggered all-BLOCKED: {bad3}')
    return f'OK (all-BLOCKED & repo+6-ext-BLOCKED rejected: {bad2[0]})'


def test_f4_timeout_cap_and_extra_checks():
    from gmk import core
    errs = []
    # 1. set_cli_timeout('1e100') must fail with SystemExit
    old_cli = core.cli_timeout()
    try:
        try:
            core.set_cli_timeout('1e100')
            errs.append('core.set_cli_timeout(1e100) did not raise SystemExit')
        except SystemExit:
            pass
    finally:
        core._CLI_TIMEOUT = old_cli

    # 2. effective_timeout with GMK_TIMEOUT=1e100 must raise ValueError
    old_env = os.environ.get('GMK_TIMEOUT')
    os.environ['GMK_TIMEOUT'] = '1e100'
    try:
        try:
            v = core.effective_timeout(120.0)
            errs.append(f'core.effective_timeout() returned {v} for GMK_TIMEOUT=1e100')
        except ValueError:
            pass
    finally:
        if old_env is None:
            os.environ.pop('GMK_TIMEOUT', None)
        else:
            os.environ['GMK_TIMEOUT'] = old_env

    # 3. hph_check.py and wrapper_check.py reject GMK_TIMEOUT=1e100 with rc=2 (no OverflowError)
    with tempfile.TemporaryDirectory() as td:
        plug = os.path.join(td, 'dummy.vst3')
        _write(plug, 'dummy')
        dsp = os.path.join(td, 'dsp')
        _write(os.path.join(dsp, 'CMakeLists.txt'), '# dummy\n')
        env = dict(os.environ, GMK_TIMEOUT='1e100')
        for label, cmd in (
            ('hph_check', [sys.executable, '-I', HPH_CHECK, plug, '--root', td]),
            ('wrapper_check', [sys.executable, '-I', WRAPPER_CHECK, dsp, '--root', td]),
        ):
            r = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
            if r.returncode != 2 or 'OverflowError' in (r.stdout + r.stderr):
                errs.append(f'{label}: rc={r.returncode} out={r.stdout.strip()!r} err={r.stderr.strip()!r}')

    if errs:
        raise AssertionError('; '.join(errs))
    return 'OK (1e100 capped in core, hph_check, wrapper_check)'


def main():
    tests = [
        ('F1_netgen_tmpdir_paths', test_f1_netgen_tmpdir_paths),
        ('F3_check_sync_corrupted_map', test_f3_check_sync_corrupted_map),
        ('B5a_b5b_superseded_blocking', test_b5a_b5b_superseded_blocking),
        ('B3a_all_classes_blocked', test_b3a_all_classes_blocked),
        ('F4_timeout_cap_and_extra_checks', test_f4_timeout_cap_and_extra_checks),
    ]
    failed = 0
    for name, fn in tests:
        try:
            msg = fn()
            print(f'PASS {name}: {msg}')
        except Exception as e:
            failed += 1
            print(f'FAIL {name}: {e}')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
