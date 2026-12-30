#!/usr/bin/env python3
"""0.14.3 test: beta CASE_STUDY.md template, telemetry.jsonl, and gmk.py study check/digest. Usage: test_study_telemetry.py <gmk.py>"""
import json, os, shutil, subprocess, sys, tempfile
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, 'reconfigure'): _s.reconfigure(encoding='utf-8', errors='replace')

GMK = os.path.abspath(sys.argv[1])
TOOLS = os.path.dirname(GMK)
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
    with open(dec_p, encoding='utf-8') as f:
        dec = f.read()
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
    with open(dec_p, 'w', encoding='utf-8') as f:
        f.write(dec)
    rc, o, e = run_gmk('stage', 'check', 'S0', '--root', proj)
    chk('stage check S0 passes even while CASE_STUDY.md still has placeholders', rc == 0, o + e)

    # 3. study check reports incomplete before fill, then passes on filled S0
    rc, o, _ = run_gmk('study', 'check', '--stage', 'S0', '--root', proj, '--json')
    chk('study check S0 incomplete initially', rc == 1 and not json.loads(o)['pass'], o)

    cs_p = os.path.join(proj, 'CASE_STUDY.md')
    with open(cs_p, encoding='utf-8') as f:
        cs = f.read()
    cs = (
        cs.replace('<vì sao chọn donor này; phương án khác đã loại>', 'Donor matches single-ended JFET topology.')
        .replace('<mấy nguồn mở được, tường chặn 403/login nào, browser/attach có mượt không>', '2 datasheets opened cleanly.')
        .replace('<bước nào dễ quên, cờ CLI hoặc hướng dẫn nào gây nhầm>', 'Easy to forget --map on ac.')
        .replace('<điểm 1–5; giả định nào chưa chứng minh>', '4/5; Idss spread assumed typical.')
        .replace('<`gmk.py stage check S0` + file/sha chính>', 'gmk.py stage check S0 PASS')
    )
    with open(cs_p, 'w', encoding='utf-8') as f:
        f.write(cs)
    rc, o, _ = run_gmk('study', 'check', '--stage', 'S0', '--root', proj, '--json')
    chk('study check S0 passes once filled', rc == 0 and json.loads(o)['pass'], o)

    # 4. Seed synthetic telemetry.jsonl inside Project (hookless) for study digest checks
    os.makedirs(os.path.join(proj, 'evidence'), exist_ok=True)
    with open(os.path.join(proj, 'evidence', 'telemetry.jsonl'), 'w', encoding='utf-8') as tf:
        for row in (
            {'stage': 'S0', 'subcmd': 'ac', 'ok': False, 'err': 'exit status 1: OPEN path'},
            {'stage': 'S0', 'subcmd': 'ac', 'ok': False, 'err': 'exit status 1: OPEN path'},
            {'stage': 'S0', 'subcmd': 'ac', 'ok': True, 'err': None},
            {'stage': 'S0', 'subcmd': 'stage', 'ok': True, 'err': None},
        ):
            tf.write(json.dumps(row) + '\n')

    # 5. study digest summarizes retry loops, friction, and CASE_STUDY highlights
    rc, o, e = run_gmk('study', 'digest', '--root', proj, '--json')
    chk('study digest --json rc 0', rc == 0, o + e)
    dig = json.loads(o)
    chk('digest counts 4 events and 2 fails', dig['telemetry_events'] == 4 and dig['total_fails'] == 2, dig)
    chk('digest detects ac retry loop x2', any(x['subcmd'] == 'ac' and x['consecutive_fails'] == 2 for x in dig['retry_loops']), dig)
    chk('digest extracts S0 friction highlight', any('Easy to forget --map on ac.' in h for h in dig['case_study']['highlights']), dig)

    rc, o, e = run_gmk('study', 'digest', '--root', proj)
    chk('study digest human output prints Friction & Retry loops', rc == 0 and 'Retry loops' in o and 'ac 2/3 fail' in o, o + e)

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

print('FAIL: ' + ', '.join(fails) if fails else 'PASS test_study_telemetry (13 checks)')
sys.exit(1 if fails else 0)
