#!/usr/bin/env python3
"""0.14.3 test: beta CASE_STUDY.md template, PostToolUse telemetry.jsonl, and gmk.py study check/digest. Usage: test_study_telemetry.py <gmk.py>"""
import json, os, shutil, subprocess, sys, tempfile
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, 'reconfigure'): _s.reconfigure(encoding='utf-8', errors='replace')

GMK = os.path.abspath(sys.argv[1])
TOOLS = os.path.dirname(GMK)
HOOKS = os.path.join(TOOLS, 'gmk_hooks.py')
fails = []


def chk(name, cond, extra=''):
    if not cond:
        fails.append(f'{name} ({extra})' if extra else name)


def run_gmk(*args, cwd=None):
    r = subprocess.run(
        [sys.executable, '-X', 'utf8', '-I', GMK, *args],
        capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=cwd,
    timeout=180)
    return r.returncode, r.stdout, r.stderr


def run_hook(mode, payload):
    r = subprocess.run(
        [sys.executable, '-X', 'utf8', '-I', HOOKS, mode],
        input=json.dumps(payload),
        capture_output=True, text=True, encoding='utf-8', errors='replace',
    timeout=180)
    return r.returncode, json.loads(r.stdout) if r.stdout.strip() else {}, r.stderr


tmp = tempfile.mkdtemp(prefix='gmk_study_')
try:
    # 1. init creates CASE_STUDY.md by default; --no-study skips it
    proj = os.path.join(tmp, 'BetaGear')
    rc, o, e = run_gmk('init', proj, '--name', 'BetaGear', '--code', 'Bg01')
    chk('init creates CASE_STUDY.md', rc == 0 and os.path.isfile(os.path.join(proj, 'CASE_STUDY.md')), o + e)

    proj_ns = os.path.join(tmp, 'NoStudy')
    rc, o, e = run_gmk('init', proj_ns, '--no-study')
    chk('init --no-study skips CASE_STUDY.md', rc == 0 and not os.path.exists(os.path.join(proj_ns, 'CASE_STUDY.md')), o + e)

    # 2. CASE_STUDY.md does NOT block S0/S1 gates when DECISIONS.md is filled
    dec_p = os.path.join(proj, 'DECISIONS.md')
    dec = open(dec_p, encoding='utf-8').read()
    dec = (
        dec.replace('<capture / spec / plot: file hoặc manual, trang>', 'Manual p.2')
        .replace('<5 dòng, máy phải làm gì với âm nhạc>', 'Clean JFET boost.')
        .replace('<mức vào, núm, mode>', '0 dBu')
        .replace('<tài liệu hiệu chỉnh, test point>', 'TP1 = 1 V')
        .replace('<biến áp ra>', 'JFET stage')
        .replace('<méo LF theo mức>', 'H2 warm')
        .replace('<THD @20 Hz, +4…+20 dBu>', 'THD @1kHz')
        .replace('<Lm, lõi, THD@LF>', 'Idss, Vp')
        .replace('<manual/review, trang>', 'Manual p.2')
    )
    open(dec_p, 'w', encoding='utf-8').write(dec)
    rc, o, e = run_gmk('stage', 'check', 'S0', '--root', proj)
    chk('stage check S0 passes even while CASE_STUDY.md still has placeholders', rc == 0, o + e)

    # 3. study check reports incomplete before fill, then passes on filled S0
    rc, o, _ = run_gmk('study', 'check', '--stage', 'S0', '--root', proj, '--json')
    chk('study check S0 incomplete initially', rc == 1 and not json.loads(o)['pass'], o)

    cs_p = os.path.join(proj, 'CASE_STUDY.md')
    cs = open(cs_p, encoding='utf-8').read()
    cs = (
        cs.replace('<vì sao chọn donor này; phương án khác đã loại>', 'Donor matches single-ended JFET topology.')
        .replace('<mấy nguồn mở được, tường chặn 403/login nào, browser/attach có mượt không>', '2 datasheets opened cleanly.')
        .replace('<bước nào dễ quên, cờ CLI hoặc hướng dẫn nào gây nhầm>', 'Easy to forget --map on ac.')
        .replace('<điểm 1–5; giả định nào chưa chứng minh>', '4/5; Idss spread assumed typical.')
        .replace('<`gmk.py stage check S0` + file/sha chính>', 'gmk.py stage check S0 PASS')
    )
    open(cs_p, 'w', encoding='utf-8').write(cs)
    rc, o, _ = run_gmk('study', 'check', '--stage', 'S0', '--root', proj, '--json')
    chk('study check S0 passes once filled', rc == 0 and json.loads(o)['pass'], o)

    # 4. PostToolUse records telemetry inside Project, ignores outside Project, and returns {}
    for step, cmd, err in (
        (1, f'python -I {GMK} ac netlist/A.net --root {proj}', 'exit status 1: OPEN path'),
        (2, f'python -I {GMK} ac netlist/A.net --root {proj}', 'exit status 1: OPEN path'),
        (3, f'python -I {GMK} ac netlist/A.net --root {proj} --close D1:A-K', ''),
        (4, f'python -I {GMK} stage check S0 --root {proj}', ''),
    ):
        rc, res, _ = run_hook('post-tool-use', {
            'hookEventName': 'PostToolUse',
            'stepIdx': step,
            'cwd': proj,
            'error': err,
            'toolCall': {'name': 'run_command', 'args': {'CommandLine': cmd}},
        })
        chk(f'PostToolUse step {step} silent ok', rc == 0 and res == {}, res)

    unrelated = os.path.join(tmp, 'outside')
    os.makedirs(unrelated, exist_ok=True)
    rc, res, _ = run_hook('post-tool-use', {
        'hookEventName': 'PostToolUse',
        'stepIdx': 5,
        'cwd': unrelated,
        'error': 'exit status 1',
        'toolCall': {'name': 'run_command', 'args': {'CommandLine': 'echo hi'}},
    })
    chk('PostToolUse ignores non-GMK dirs', rc == 0 and res == {} and not os.path.exists(os.path.join(unrelated, 'evidence')), res)

    # 5. study digest summarizes retry loops, friction, and CASE_STUDY highlights
    rc, o, e = run_gmk('study', 'digest', '--root', proj, '--json')
    chk('study digest --json rc 0', rc == 0, o + e)
    dig = json.loads(o)
    chk('digest counts 4 events and 2 fails', dig['telemetry_events'] == 4 and dig['total_fails'] == 2, dig)
    chk('digest detects ac retry loop x2', any(x['subcmd'] == 'ac' and x['consecutive_fails'] == 2 for x in dig['retry_loops']), dig)
    chk('digest extracts S0 friction highlight', any('Easy to forget --map on ac.' in h for h in dig['case_study']['highlights']), dig)

    rc, o, e = run_gmk('study', 'digest', '--root', proj)
    chk('study digest human output prints Friction & Retry loops', rc == 0 and 'Retry loops' in o and 'ac 2/3 fail' in o, o + e)

    # 0.15.2: write_file with a RELATIVE Path resolves against payload cwd (hook process cwd is elsewhere)
    tel = os.path.join(proj, 'evidence', 'telemetry.jsonl')
    n0 = sum(1 for _ in open(tel, encoding='utf-8'))
    rc, res, _ = run_hook('post-tool-use', {'hookEventName': 'PostToolUse', 'stepIdx': 9, 'cwd': proj,
                                            'toolCall': {'name': 'edit_file', 'args': {'Path': 'DECISIONS.md'}}})
    last = open(tel, encoding='utf-8').read().splitlines()[-1]
    chk('PostToolUse relative Path recorded in Project telemetry', rc == 0 and res == {} and sum(1 for _ in open(tel, encoding='utf-8')) == n0 + 1 and '"subcmd": "DECISIONS.md"' in last, last)

    # 6. Error handling regressions (0.15.1): corrupt/non-dict telemetry, --stage Tổng kết, nonexistent --root
    with open(os.path.join(proj, 'evidence', 'telemetry.jsonl'), 'a', encoding='utf-8') as tf:
        tf.write('{bad json\n[]\n')
    rc_d2, o_d2, e_d2 = run_gmk('study', 'digest', '--root', proj, '--json')
    chk('study digest skips corrupt/non-dict JSONL lines and counts them', rc_d2 == 0 and json.loads(o_d2).get('corrupt_events') == 2, o_d2 + e_d2)

    rc_tk, o_tk, e_tk = run_gmk('study', 'check', '--stage', 'Tổng kết', '--root', proj)
    chk('study check --stage Tổng kết recognizes section (not unknown stage)', rc_tk == 1 and 'unknown stage' not in (o_tk + e_tk) and 'TODO' in o_tk, o_tk + e_tk)

    rc_nr, o_nr, e_nr = run_gmk('study', 'digest', '--root', os.path.join(tmp, 'missing_dir'))
    chk('study digest fails on nonexistent --root', rc_nr == 1, o_nr + e_nr)

finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('FAIL: ' + ', '.join(fails) if fails else 'PASS test_study_telemetry (14 checks)')
sys.exit(1 if fails else 0)
