#!/usr/bin/env python3
"""0.14.2 test: `gmk.py stage` (S0-S2) gates + `gmk_hooks.py` SessionStart/PreToolUse. Usage: test_stage_hooks.py <gmk.py>"""
import json, os, re, shutil, subprocess, sys, tempfile
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, 'reconfigure'): _s.reconfigure(encoding='utf-8', errors='replace')

GMK = os.path.abspath(sys.argv[1])
TOOLS = os.path.dirname(GMK)
KIT = os.path.dirname(TOOLS)
HOOKS = os.path.join(TOOLS, 'gmk_hooks.py')
sys.path.insert(0, TOOLS)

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


tmp = tempfile.mkdtemp(prefix='gmk_stage_hooks_')
try:
    proj = os.path.join(tmp, 'DemoGear')
    rc, o, e = run_gmk('init', proj, '--name', 'DemoGear', '--code', 'Dm01')
    chk('init project', rc == 0, o + e)

    # 1. Freshly initialized project: S0/S1/S2 must FAIL, current == S0
    rc, o, e = run_gmk('stage', '--root', proj, '--json')
    chk('stage --json rc 0 on initialized project', rc == 0, o + e)
    st0 = json.loads(o)
    chk('initial current == S0', st0['current'] == 'S0', st0)
    chk('initial S0 fail', not st0['stages']['S0']['pass'])
    rc, _, _ = run_gmk('stage', 'check', 'S0', '--root', proj)
    chk('stage check S0 fails on template placeholders', rc == 1)

    # 2. Fill S0 fields (Đích và cách đo + Bản đồ linh hồn) -> S0 PASS, S1 FAIL
    dec_p = os.path.join(proj, 'DECISIONS.md')
    dec = open(dec_p, encoding='utf-8').read()
    dec = (
        dec.replace('<capture / spec / plot: file hoặc manual, trang>', 'Manual p.4: 1 kHz THD 0.1%')
        .replace('<5 dòng, máy phải làm gì với âm nhạc>', 'Warm clean buffer with subtle 2nd harmonic saturation.')
        .replace('<mức vào, núm, mode>', '0 dBu @ 1 kHz')
        .replace('<tài liệu hiệu chỉnh, test point>', 'TP1 = 1.0 Vrms')
        .replace('<biến áp ra>', 'Diode clipper')
        .replace('<méo LF theo mức>', '2nd/3rd harmonics')
        .replace('<THD @20 Hz, +4…+20 dBu>', 'THD @1kHz 0..+10 dBu')
        .replace('<Lm, lõi, THD@LF>', '1N4148 Vf')
        .replace('<manual/review, trang>', 'Bench p.4')
    )
    open(dec_p, 'w', encoding='utf-8').write(dec)

    rc, o, e = run_gmk('stage', 'check', 'S0', '--root', proj, '--json')
    chk('stage check S0 passes once Sound brief + Soul map filled', rc == 0, o + e)
    rc, _, _ = run_gmk('stage', 'check', 'S1', '--root', proj)
    chk('stage check S1 still fails before lock and Gap map', rc == 1)

    # 3. PreToolUse guards BEFORE S1 lock
    rc, res, _ = run_hook('pre-tool-use', {
        'hookEventName': 'PreToolUse',
        'cwd': proj,
        'toolCall': {'name': 'write_file', 'args': {'Path': os.path.join(proj, 'AGENTS.md'), 'Content': '# copy'}},
    })
    chk('PreToolUse denies copying AGENTS.md into Project', rc == 0 and res.get('decision') == 'deny', res)

    rc, res, _ = run_hook('pre-tool-use', {
        'hookEventName': 'PreToolUse',
        'cwd': proj,
        'toolCall': {'name': 'write_file', 'args': {'Path': os.path.join(proj, 'dsp', 'source', 'gear_dk.h'), 'Content': '// dsp'}},
    })
    chk('PreToolUse denies writing DSP header before S1 lock', rc == 0 and res.get('decision') == 'deny', res)

    rc, res, _ = run_hook('pre-tool-use', {
        'hookEventName': 'PreToolUse',
        'cwd': proj,
        'toolCall': {'name': 'run_command', 'args': {'CommandLine': f'python -I {GMK} dk bridge netlist/R1.net --root {proj}'}},
    })
    chk('PreToolUse denies dk bridge before S1 lock', rc == 0 and res.get('decision') == 'deny', res)

    rc, res, _ = run_hook('pre-tool-use', {
        'hookEventName': 'PreToolUse',
        'cwd': proj,
        'toolCall': {'name': 'edit_file', 'args': {'Path': os.path.join(os.path.dirname(TOOLS), 'MANIFEST'), 'Replacement': 'fake'}},
    })
    chk('PreToolUse denies manual kit/MANIFEST edit', rc == 0 and res.get('decision') == 'deny', res)

    rc, res, _ = run_hook('pre-tool-use', {
        'hookEventName': 'PreToolUse',
        'cwd': proj,
        'toolCall': {'name': 'write_file', 'args': {'Path': os.path.join(proj, 'evidence', 'cpu_test.txt'), 'Content': '# dsp sha256 a.h=12345678\n'}},
    })
    chk('PreToolUse denies hand-written # dsp sha256 in evidence/', rc == 0 and res.get('decision') == 'deny', res)

    # 4. Lock golden netlist R1 + fill Gap map & Gap -> S1 PASS, PreToolUse allows DSP
    net1 = os.path.join(proj, 'netlist', 'DEMO_R1.net')
    open(net1, 'w', encoding='utf-8').write(
        '.section MAIN 1\nJ1 JACK - TIP=IN SLEEVE=0V\nR1 R 1k 1=IN 2=OUT\nR2 R 10k 1=OUT 2=0V\nJ2 JACK - TIP=OUT SLEEVE=0V\n'
    )
    rc, o, e = run_gmk('lock', 'netlist/DEMO_R1.net', '--root', proj)
    chk('lock R1 golden netlist', rc == 0, o + e)
    open(os.path.join(proj, 'sources', 'sch.txt'), 'w', encoding='utf-8').write('test drawing, sheet 1: the circuit of this test, drawn by hand\n')
    rc, o, e = run_gmk('sources', 'add', 'sch', 'sources/sch.txt', '--page', 'p.1', '--drawing', '--root', proj)      # Gate `schematic:` (required by S1)
    chk('sources add the drawing', rc == 0, o + e)

    dec = open(dec_p, encoding='utf-8').read()
    dec = re.sub(r'^- schematic: <.*>$', '- schematic: sch', dec, flags=re.M)
    dec = (
        dec.replace('<khối>', 'Buffer')
        .replace('<ref, tầng>', 'R1/R2')
        .replace('<có / thiếu / khác trị số>', 'có')
        .replace('<ref, node, op-amp rảnh; `ac --sens` top ref>', 'R1, R2')
        .replace('<không / gap>', 'không')
        .replace('<manual, service manual, kho schematic, thread build, patent, datasheet, số đo công bố: nguồn nào, có gì>', 'Schematic checked')
        .replace('<block>', 'Output pad')
        .replace('<lý do>', 'Match target level')
        .replace('<linh kiện/thông số>', 'None')
        .replace('<`ac --sens 5%` / `spice thd` swap + `ear`: BỎ QUA / GHI / SỬA>', 'BỎ QUA')
        .replace('<1: datasheet → không có; 3: … → …>', '1: schematic -> complete')
        .replace('<số, bậc>', 'nominal, 1')
        .replace('<đóng / mở / NOT AVAILABLE>', 'đóng')
        .replace('<ngày>', '2026-12-09')
        .replace('<hành vi nghe hoặc sai lệch truy về mạch>', 'none')
    )
    open(dec_p, 'w', encoding='utf-8').write(dec)

    rc, o, _ = run_gmk('stage', 'check', 'S1', '--root', proj)
    chk('stage check S1 names bom-diff, netgen and op-compare while they are missing', rc == 1 and all(f'{k} missing' in o for k in ('bom-diff', 'netgen', 'op-compare')), o)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from s1_ready import s1_ready; s1_ready(proj, 'netlist/DEMO_R1.net')
    rc, o, e = run_gmk('stage', 'check', 'S1', '--root', proj, '--json')
    chk('stage check S1 passes after lock + Gap map', rc == 0, o + e)
    rc, _, _ = run_gmk('stage', 'check', 'S2', '--root', proj)
    chk('stage check S2 still fails before block mod', rc == 1)

    # PreToolUse now ALLOWS DSP write and dk bridge after S1 lock
    rc, res, _ = run_hook('pre-tool-use', {
        'hookEventName': 'PreToolUse',
        'cwd': proj,
        'toolCall': {'name': 'write_file', 'args': {'Path': os.path.join(proj, 'dsp', 'source', 'gear_dk.h'), 'Content': '// dsp'}},
    })
    chk('PreToolUse allows DSP header after S1 lock', rc == 0 and res.get('decision') == 'allow', res)

    rc, res, _ = run_hook('pre-tool-use', {
        'hookEventName': 'PreToolUse',
        'cwd': proj,
        'toolCall': {'name': 'run_command', 'args': {'CommandLine': f'python -I {GMK} dk bridge netlist/DEMO_R1.net --root {proj}'}},
    })
    chk('PreToolUse allows dk bridge after S1 lock', rc == 0 and res.get('decision') == 'allow', res)

    # 5. Lock R2 mod block, fill block cells + cite ear_pad.txt -> S2 PASS
    net2 = os.path.join(proj, 'netlist', 'DEMO_R2.net')
    open(net2, 'w', encoding='utf-8').write(
        '.section MAIN 1\nJ1 JACK - TIP=IN SLEEVE=0V\nR1 R 1k 1=IN 2=OUT\nR2 R 4k7 1=OUT 2=0V\nJ2 JACK - TIP=OUT SLEEVE=0V\n'
    )
    rc, o, e = run_gmk('lock', 'netlist/DEMO_R2.net', '--root', proj)
    chk('lock R2 mod netlist', rc == 0, o + e)

    nl2 = json.loads(run_gmk('stage', '--root', proj, '--json')[1]).get('netlist')
    sha2 = nl2['sha'] if nl2 else '00000000'
    open(os.path.join(proj, 'results', 'ear_pad.txt'), 'w', encoding='utf-8').write(
        '# netlist DEMO_R2.net sha256 ' + sha2 + '\n=> GHI: pad -6 dB\n'
    )
    dec = open(dec_p, encoding='utf-8').read()
    dec = (
        dec.replace('<block>', 'Output pad')
        .replace('<PASS / FAIL / GAP / THEORY>', 'PASS')
        .replace('<lý do, nguồn>', 'Target pad -6 dB, Bench p.4')
        .replace('<verdict ear so với Đích + file kết quả>', 'PASS results/ear_pad.txt')
        .replace('<…>', 'none')
    )
    open(dec_p, 'w', encoding='utf-8').write(dec)

    rc, o, e = run_gmk('stage', 'check', 'S2', '--root', proj, '--json')
    chk('stage check S2 passes after block mod + ear file', rc == 0, o + e)
    st_final = json.loads(o)
    chk('final current == S3+', st_final['current'] == 'S3+', st_final)

    # 6. SessionStart injects stage summary inside Project, and {} outside GMK
    rc, ss_in, _ = run_hook('session-start', {'hookEventName': 'SessionStart', 'cwd': proj, 'workspacePaths': [proj]})
    steps = ss_in.get('injectSteps') or []
    chk('SessionStart injects systemMessage for GMK Project', len(steps) == 1 and 'Stage `S3+`' in steps[0]['systemMessage']['systemMessage'], ss_in)

    empty_dir = os.path.join(tmp, 'unrelated')
    os.makedirs(empty_dir, exist_ok=True)
    rc, ss_out, _ = run_hook('session-start', {'hookEventName': 'SessionStart', 'cwd': empty_dir, 'workspacePaths': [empty_dir]})
    chk('SessionStart returns {} outside GMK', ss_out == {}, ss_out)

    rc, pre_out, _ = run_hook('pre-tool-use', {
        'hookEventName': 'PreToolUse',
        'cwd': empty_dir,
        'toolCall': {'name': 'write_file', 'args': {'Path': os.path.join(empty_dir, 'AGENTS.md'), 'Content': 'x'}},
    })
    chk('PreToolUse allows non-GMK files outside GMK', rc == 0 and pre_out.get('decision') == 'allow', pre_out)

    # 7. Adversarial regressions (0.15.1):
    # 7a. PreToolUse relative Path when cwd=proj -> still blocked before S1 lock
    p_rel = os.path.join(tmp, 'RelProj')
    run_gmk('init', p_rel, '--name', 'RelGear', '--code', 'Rl01', '--no-study')
    rc, res, _ = run_hook('pre-tool-use', {
        'hookEventName': 'PreToolUse',
        'cwd': p_rel,
        'toolCall': {'name': 'write_file', 'args': {'Path': 'dsp/Model.h', 'Content': 'int x = 1;'}},
    })
    chk('PreToolUse blocks relative Path=dsp/Model.h when cwd=proj', rc == 0 and res.get('decision') == 'deny', res)

    # 7b. PreToolUse cd + chained gmk.py without --root -> still blocked before S1 lock
    rc, res, _ = run_hook('pre-tool-use', {
        'hookEventName': 'PreToolUse',
        'cwd': tmp,
        'toolCall': {'name': 'run_command', 'args': {'CommandLine': f'cd {p_rel}; python3 {GMK} stage; python3 {GMK} dk emit netlist/a.net'}},
    })
    chk('PreToolUse blocks chained cd + second gmk.py dk emit before S1 lock', rc == 0 and res.get('decision') == 'deny', res)

    # 7c. PreToolUse Windows case-insensitive kit/manifest
    if os.name == 'nt':
        rc, res, _ = run_hook('pre-tool-use', {
            'hookEventName': 'PreToolUse',
            'cwd': KIT,
            'toolCall': {'name': 'write_file', 'args': {'Path': os.path.join(KIT, 'manifest'), 'Content': 'bad'}},
        })
        chk('PreToolUse blocks lowercase kit/manifest on Windows', rc == 0 and res.get('decision') == 'deny', res)

    # 7d. PostToolUse ignores fixtures/ directory
    fx_proj = os.path.join(tmp, 'fixtures', 'demo')
    os.makedirs(fx_proj, exist_ok=True)
    open(os.path.join(fx_proj, 'DECISIONS.md'), 'w', encoding='utf-8').write('# demo\n')
    rc, res, _ = run_hook('post-tool-use', {
        'hookEventName': 'PostToolUse',
        'cwd': fx_proj,
        'toolCall': {'name': 'write_file', 'args': {'Path': os.path.join(fx_proj, 'DECISIONS.md')}},
    })
    chk('PostToolUse ignores fixtures/ directories', rc == 0 and not os.path.exists(os.path.join(fx_proj, 'evidence')), res)

    # 7e. SessionStart with cwd=kit/ does not crash
    rc, ss_kit, ss_err = run_hook('session-start', {'hookEventName': 'SessionStart', 'cwd': KIT, 'workspacePaths': [KIT]})
    chk('SessionStart handles cwd=kit/ without crashing', rc == 0 and 'injectSteps' in ss_kit, ss_err or ss_kit)

    # 7f. stage: '< -60 dB ... > +20 dBu' not false-positive hole, and ## Gap holes caught even after ## Gap map
    p_gap = os.path.join(tmp, 'GapProj')
    run_gmk('init', p_gap, '--name', 'GapGear', '--code', 'Gp01', '--no-study')
    open(os.path.join(p_gap, 'netlist', 'GP_R1.net'), 'w', encoding='utf-8').write(
        '.section MAIN 1\nR1 R 10k 1=IN 2=OUT\nR2 R 10k 1=OUT 2=0V\n'
    )
    run_gmk('lock', 'netlist/GP_R1.net', '--root', p_gap)
    d_gap = open(os.path.join(p_gap, 'DECISIONS.md'), encoding='utf-8').read()
    d_gap = d_gap.replace('<5 dòng, máy phải làm gì với âm nhạc>', 'noise floor < -60 dB, headroom > +20 dBu, THD<0.1% @1k, Zin>10k, ref <https://example.com/manual.pdf>')
    d_gap = (
        d_gap.replace('<capture / spec / plot: file hoặc manual, trang>', 'Manual p.1')
        .replace('<mức vào, núm, mode>', '0 dBu')
        .replace('<tài liệu hiệu chỉnh, test point>', 'TP1 5V')
        .replace('<biến áp ra>', 'Out').replace('<méo LF theo mức>', 'THD').replace('<THD @20 Hz, +4…+20 dBu>', '0.1%')
        .replace('<Lm, lõi, THD@LF>', 'Lm').replace('<manual/review, trang>', 'p.1')
        .replace('<khối>', 'Core').replace('<ref, tầng>', 'R1').replace('<có / thiếu / khác trị số>', 'có')
        .replace('<ref, node, op-amp rảnh; `ac --sens` top ref>', 'R1').replace('<không / gap>', 'không')
        .replace('<manual, service manual, kho schematic, thread build, patent, datasheet, số đo công bố: nguồn nào, có gì>', 'ok')
        .replace('<block>', 'Core').replace('<lý do>', 'first')
    )
    # Leave ## Gap table still holding <...> placeholders!
    open(os.path.join(p_gap, 'DECISIONS.md'), 'w', encoding='utf-8').write(d_gap)
    rc_s0, o_s0, _ = run_gmk('stage', 'check', 'S0', '--root', p_gap)
    chk('stage S0 allows < -60 dB and > +20 dBu in prose', rc_s0 == 0, o_s0)
    # 0.15.2: autolink + glued comparisons are not holes; template placeholders (incl. digit-first `<5 dòng, …>`) still are
    from gmk.stage import _holes
    chk('_holes ignores <https://…> autolink and THD<0.1% … Zin>10k', _holes('ref <https://x.org/a.pdf>; THD<0.1% @1k, Zin>10k') == [])
    chk('_holes still flags template placeholders', _holes('`<5 dòng, máy phải làm gì>` | <block> | <manual/review, trang>') == ['<5 dòng, máy phải làm gì>', '<block>', '<manual/review, trang>'])
    rc_s1, o_s1, _ = run_gmk('stage', 'check', 'S1', '--root', p_gap)
    chk('stage S1 catches unfilled <...> inside ## Gap after ## Gap map', rc_s1 == 1 and '## Gap' in o_s1, o_s1)
    # 0.15.2: doctor reports numpy/scipy of the interpreter that runs gmk (-I)
    rc_d, o_d, e_d = run_gmk('doctor', '--root', p_gap)
    chk('doctor reports numpy= and scipy= in toolchain line', rc_d == 0 and 'numpy=' in o_d and 'scipy=' in o_d, o_d + e_d)

    # 8. 0.16.32 regressions (S2 kit fixes):
    # 8a. _holes ignores <...> inside inline code spans & fenced code blocks, but keeps bare `<placeholder>`
    chk('_holes ignores <node> inside inline backtick code', _holes('dùng `SWITCH MID=<node>` và `gmk.py lock netlist/<MÁY>_R1.net`') == [])
    chk('_holes ignores <...> inside fenced code block', _holes('```\n<node> <id>\n```\nok') == [])
    # 8b. gate check ignores `SWITCH MID=<node>` in last block
    dec2 = open(dec_p, encoding='utf-8').read()
    dec2 = dec2.replace('Target pad -6 dB, Bench p.4', 'Target pad -6 dB using `SWITCH MID=<node>`, Bench p.4')
    open(dec_p, 'w', encoding='utf-8').write(dec2)
    rc_chk, o_chk, _ = run_gmk('check', '--root', proj)
    chk('gmk check ignores <node> inside backtick code in last block', 'ô chưa điền' not in o_chk, o_chk)
    # 8c. stage check S2 PASSes on ear(pre, post) => SỬA (mod audible), but FAILs on ear(post, target) => SỬA and headerless ear => SỬA
    open(os.path.join(proj, 'results', 'ear_pad.txt'), 'w', encoding='utf-8').write(
        '# gmk 0.16.31 ear | A results/pre_ac.csv | B results/post_ac.csv\nGain/FR rộng băng 6.0 @ 1000 Hz SỬA\n=> SỬA\n'
    )
    rc_s2_mod, o_s2_mod, _ = run_gmk('stage', 'check', 'S2', '--root', proj)
    chk('stage check S2 allows ear(pre, post) => SỬA', rc_s2_mod == 0, o_s2_mod)
    open(os.path.join(proj, 'results', 'ear_pad.txt'), 'w', encoding='utf-8').write(
        '# gmk 0.16.31 ear | A results/post_ac.csv | B sources/target_ac.csv\nGain/FR rộng băng 6.0 @ 1000 Hz SỬA\n=> SỬA\n'
    )
    rc_s2_tgt, o_s2_tgt, _ = run_gmk('stage', 'check', 'S2', '--root', proj)
    chk('stage check S2 still FAILs on ear(post, target) => SỬA', rc_s2_tgt == 1 and 'chưa xử lý' in o_s2_tgt, o_s2_tgt)
    open(os.path.join(proj, 'results', 'ear_pad.txt'), 'w', encoding='utf-8').write(
        '# netlist DEMO_R2.net sha256 ' + sha2 + '\n=> SỬA\n'
    )
    rc_s2_raw, o_s2_raw, _ = run_gmk('stage', 'check', 'S2', '--root', proj)
    chk('stage check S2 still FAILs on headerless ear => SỬA', rc_s2_raw == 1 and 'chưa xử lý' in o_s2_raw, o_s2_raw)
    # 8d. audit-diff surfaces ngspice/dk stderr on failure instead of swallowing it
    bad_net = os.path.join(tmp, 'bad.net')
    open(bad_net, 'w', encoding='utf-8').write('.section MAIN 1\nV1 TRIODE MISSING_MODEL P=OUT G=IN K=0V\n')
    rc_ad, o_ad, e_ad = run_gmk('audit-diff', bad_net, '--in', 'IN', '--out', 'OUT')
    chk('audit-diff surfaces stderr when dk/spice fails', rc_ad != 0 and ('[dk op]' in o_ad or '[spice op]' in o_ad or '[dk thd]' in o_ad or '[spice thd]' in o_ad), o_ad + e_ad)

finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('FAIL: ' + ', '.join(fails) if fails else 'PASS test_stage_hooks (34 checks)')
sys.exit(1 if fails else 0)
