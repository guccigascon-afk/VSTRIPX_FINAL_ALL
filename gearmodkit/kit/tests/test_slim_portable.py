#!/usr/bin/env python3
"""The slim package is one open-standard Agent Skill folder (agentskills.io) that any LLM agent can install and run,
and curve data read off a graph must name the digitizer that made it.
1. make_slim.py builds; one top folder `gear-mod-kit/` whose SKILL.md follows the spec (name = folder, lengths).
2. No dead weight: no refs/, tests, logs or handoffs, no runtime parts (kit/templates/dk_rt/ are the sources of the shipped gmk_dk_runtime.h) nor their bundler; zip under 5 MB (anti-binary guard; full repo is primary).
3. The unzipped copy works away from the repo: `manifest --check` and `check` on the sample are PASS, `selftest` says where the tests are.
4. No instruction needs a tool that only one vendor has; the tool table is reachable from SKILL.md, AGENTS and S1.
5. curve-check / fit: `method=plot` without `tool=`, or a by-eye tool, is refused; a named digitizer passes."""
import os, re, shutil, subprocess, sys, tempfile, zipfile

HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.dirname(HERE); ROOT = os.path.dirname(KIT)
MAX_ZIP = 5_000_000  # anti-binary-bloat guard (full repo is primary; no artificial 700 kB choke-point)
BANNED_BIN_EXT = ('.wav', '.vst3', '.so', '.dll', '.exe', '.dylib', '.a')
fails = []


def ok(name, cond, info=''):
    print(('  ok   ' if cond else '  FAIL ') + name + ('' if cond else f' :: {str(info)[-500:]}'))
    if not cond: fails.append(name)


def run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)


def frontmatter(p):
    with open(p, encoding='utf-8') as f:
        text = f.read()
    m = re.match(r'---\n(.*?)\n---\n', text, re.S)
    return {k: unquote(v.strip()) for k, v in (l.split(':', 1) for l in m.group(1).splitlines() if re.match(r'[a-z-]+:', l))} if m else {}


def unquote(v):
    if len(v) > 1 and v[0] == v[-1] == '"': return re.sub(r'\\(["\\])', r'\1', v[1:-1])
    if len(v) > 1 and v[0] == v[-1] == "'": return v[1:-1].replace("''", "'")
    return v


def yaml_unsafe(p):
    """Unquoted one-line frontmatter values that a strict YAML loader rejects or cuts (skills CLI then skips the skill)."""
    with open(p, encoding='utf-8') as f:
        text = f.read()
    m = re.match(r'---\n(.*?)\n---\n', text, re.S)
    pairs = [l.split(':', 1) for l in (m.group(1).splitlines() if m else []) if re.match(r'[A-Za-z_-]+:', l)]
    return [k for k, v in pairs if v.strip()[:1] not in ('"', "'", '|', '>') and (': ' in v.strip() or ' #' in v.strip())]


def digitizer_rule(td):
    fit = os.path.join(KIT, 'tools', 'fit_curve.py')
    rows = 'v_v,i_a\n' + ''.join(f'{0.5 + k * 0.02:.2f},{1e-6 * 2.718281828 ** (k * 0.4):.6g}\n' for k in range(16))
    for tag, head, want in (('no tool', '# src=ds_x page=1 method=plot\n', 1), ('by eye', '# src=ds_x page=1 method=plot tool=eye\n', 1),
                            ('named digitizer', '# src=ds_x page=1 method=plot tool=WebPlotDigitizer\n', 0), ('table', '# src=ds_x page=1 method=table\n', 0)):
        p = os.path.join(td, tag.replace(' ', '_') + '.csv')
        with open(p, 'w', encoding='utf-8') as f:
            f.write(head + rows)
        r = run([sys.executable, '-I', fit, 'diode', p, '--name', 'DX', '--src', 'ds_x'], td); t = r.stdout + r.stderr
        ok(f'fit: {tag} -> rc {want}', r.returncode == want and (want == 0 or ('tool=' in t and 'TOOLS.md' in t)), f'rc={r.returncode} {t}')


def package(td):
    z = os.path.join(td, 'slim.zip'); r = run([sys.executable, '-I', os.path.join(ROOT, 'make_slim.py'), '--out', z], td)
    ok('make_slim.py builds', r.returncode == 0 and os.path.isfile(z), r.stdout + r.stderr)
    if not os.path.isfile(z): return
    names = zipfile.ZipFile(z).namelist(); zipfile.ZipFile(z).extractall(td)
    ok('one top folder gear-mod-kit/', {n.split('/')[0] for n in names} == {'gear-mod-kit'}, sorted({n.split('/')[0] for n in names}))
    sk = os.path.join(td, 'gear-mod-kit')
    if not os.path.isdir(sk): return
    skills = [n for n in names if n.endswith('/SKILL.md')]
    unsafe = {n: k for n in skills for k in [yaml_unsafe(os.path.join(td, n))] if k}
    ok('every SKILL.md frontmatter is loadable YAML (quote values holding ": " or " #")', skills and not unsafe, unsafe)
    fm = frontmatter(os.path.join(sk, 'SKILL.md')); name = fm.get('name', '').strip()
    ok('SKILL.md follows the open spec', name == 'gear-mod-kit' and 0 < len(fm.get('description', '').strip()) <= 1024 and 0 < len(fm.get('compatibility', '').strip()) <= 500, fm)
    dead = [n for n in names if re.search(r'/(refs|tests/spec|evidence_archive|docs)/|gear-mod-kit/kit/tests/|STATE\.md|USER_PROMPTS|AGENT_ERRORS|/HANDOFF\.md|NEXT_AGENT', n)]
    ok('no refs, kit tests, logs or handoffs', not dead, dead[:5])
    parts = [n for n in names if re.search(r'/templates/dk_rt/|/bundle_runtime\.py$', n)]
    ok('the runtime ships once: gmk_dk_runtime.h, not its parts', not parts and 'gear-mod-kit/kit/templates/gmk_dk_runtime.h' in names, parts[:3])
    ok(f'zip <= {MAX_ZIP}', os.path.getsize(z) <= MAX_ZIP, os.path.getsize(z))
    bins = [n for n in names if n.lower().endswith(BANNED_BIN_EXT)]
    ok('no stray audio/plugin/compiled binaries in slim zip', not bins, bins[:5])
    gmk = os.path.join(sk, 'kit', 'tools', 'gmk.py')
    r = run([sys.executable, '-I', gmk, 'manifest', '--check'], td)
    ok('unzipped copy: manifest --check is PASS', r.returncode == 0, r.stdout + r.stderr)
    r = run([sys.executable, '-I', gmk, 'check', '--root', os.path.join(sk, 'fixtures', 'handwritten_ref'), '--release'], td)
    ok('unzipped copy: check on the sample is PASS', r.returncode == 0 and '=> PASS' in r.stdout, r.stdout + r.stderr)
    r = run([sys.executable, '-I', gmk, 'selftest', '--fast'], td)
    ok('unzipped copy: selftest says the tests are in the full kit', r.returncode != 0 and 'kit/tests' in r.stdout + r.stderr and 'Traceback' not in r.stdout + r.stderr, r.stdout + r.stderr)
    r = run([sys.executable, '-I', gmk, 'doctor'], td)
    ok('doctor reports the digitizer', re.search(r'digitizer=(OK|MISSING)', r.stdout), r.stdout)
    md = {}
    for n in names:
        if n.endswith('.md'):
            with open(os.path.join(td, n), encoding='utf-8') as f:
                md[n] = f.read()
    ok('no vendor-only tool in the instructions', not [n for n, t in md.items() if re.search(r'pdf-reading|mcp__|WebFetch', t)], [n for n, t in md.items() if re.search(r'pdf-reading|mcp__|WebFetch', t)])
    for n in ('SKILL.md', 'kit/AGENTS.md', 'kit/stages/S1_golden_netlist.md'):
        ok(f'{n} points to kit/TOOLS.md', 'TOOLS.md' in md.get('gear-mod-kit/' + n, ''))
    vdl_req = ('callback_rt.cpp', 'rt_guard.h', 'knob_check.h')
    miss_vdl = [f for f in vdl_req if f'gear-mod-kit/VDL_COMP_DSP_Base_1_0_4/tests/{f}' not in names]
    ok('VDL_COMP_DSP_Base_1_0_4/tests required by resolve_vdl_base are shipped', not miss_vdl, miss_vdl)
    proj = os.path.join(td, 'slim_proj')
    r = run([sys.executable, '-I', gmk, 'init', proj, '--comp-base'], td)
    ok('unzipped copy: init --comp-base succeeds', r.returncode == 0
       and all(os.path.isfile(os.path.join(proj, 'dsp', rel)) for rel in ('source/Params.h', 'source/Transport.h', 'source/gmk_dk_runtime.h', 'tests/callback_rt.cpp')),
       r.stdout + r.stderr)
    if r.returncode == 0:
        with open(os.path.join(proj, 'c.net'), 'w', encoding='utf-8') as f:
            f.write(
                '.section MAIN 1\nR0 R 10k 1=IN 2=A\nP1 POT 10k HI=A W=OUT LO=0V\n'
                'R1 R 100k 1=OUT 2=0V\nC1 C 1n 1=OUT 2=0V\n'
                'D1 DIODE 1N4148 A=OUT K=0V\nD2 DIODE 1N4148 A=0V K=OUT\n'
            )
        with open(os.path.join(proj, 'map.tsv'), 'w', encoding='utf-8') as f:
            f.write('# name\texpr\tsource\tstatus\tvalue\n')
        r_br = run([sys.executable, '-I', gmk, 'dk', 'bridge', 'c.net',
                    '--models', os.path.join(sk, 'kit', 'models', 'audio_std.lib'),
                    '--map', 'map.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V',
                    '--config', 'MAIN=P1=0.5', '--name', 'syn', '--os', '2', '--outdir', 'dsp'], proj)
        cm = os.path.join(proj, 'dsp', 'source', 'CompModel.h')
        cm_txt = ''
        if os.path.isfile(cm):
            with open(cm, encoding='utf-8') as f:
                cm_txt = f.read()
        ok('unzipped copy: dk bridge succeeds', r_br.returncode == 0 and os.path.isfile(cm) and 'GMK_DK_BRIDGE' in cm_txt, r_br.stdout + r_br.stderr)
    ok('README tells how to install in other agents', all(w in md.get('gear-mod-kit/README.md', '') for w in ('.agents/skills', 'Codex', 'Gemini')))


td = tempfile.mkdtemp(prefix='gmk_slim_')
try:
    digitizer_rule(td); package(td)
finally:
    shutil.rmtree(td, ignore_errors=True)
print('FAIL: ' + ', '.join(fails) if fails else 'PASS (slim package installs as an open Agent Skill; graph data must name its digitizer)')
sys.exit(1 if fails else 0)
