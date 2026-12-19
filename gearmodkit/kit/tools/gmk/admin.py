"""gmk.admin — version, doctor, capability-audit. Tách từ gmk.py (0.13.8, Bước 2 / 1B); logic giữ nguyên."""
import os, sys
from gmk.core import HERE, KIT, VERSION, dsp_stamp_line, sha

def _cap_audit(root, files=None):
    """-> (n_claim_lines, [problems]) K-A.3; used by `capability-audit` and `check`."""
    import re
    explicit = files is not None
    files = files or [os.path.join(root, f) for f in ('STATE.md', os.path.join('docs', 'HANDOFF.md'), 'DECISIONS.md') if os.path.isfile(os.path.join(root, f))]
    if not explicit:     # 0.16.2: also the Gate's own ledger (DECISIONS_X.md, docs/DECISIONS_*.md), not only a file named DECISIONS.md
        from gmk.core import find_ledger
        led = find_ledger(root, None)[0]
        if led and os.path.isfile(led) and led not in files: files = list(files) + [led]
    claim = re.compile(r'NOT RUN|không thể|chưa chạy được|thiếu extension|không có log|no log', re.I)
    probe = re.compile(r'evidence/probe_\d{4}-\d{2}-\d{2}\.txt')
    logs = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in ('.git', 'node_modules')]
        for f in fn:
            fp = os.path.join(dp, f)
            if 'pluginval' in f.lower() and f.lower().endswith(('.txt', '.log')):
                logs.append(os.path.relpath(fp, root))
    bad, n = [], 0
    for f in files:
        fp = f
        for ln, l in enumerate(open(fp, encoding='utf-8', errors='replace').read().splitlines(), 1):
            if not claim.search(l): continue
            n += 1; tag = f'{os.path.basename(fp)}:{ln}'
            cited = probe.findall(l)
            if not cited: bad.append(f'{tag}: claim without probe citation: {l.strip()[:90]}')
            else:
                for c in cited:
                    if not os.path.isfile(os.path.join(root, c)): bad.append(f'{tag}: cited probe missing: {c}')
            if re.search(r'không có log|no log', l, re.I) and re.search(r'pluginval', l, re.I) and logs:
                bad.append(f'{tag}: says no pluginval log but found: {", ".join(logs[:3])}')
    return n, bad

def cmd_capability_audit(a):
    """gmk.py capability-audit [--root DIR] [FILE ...]
    K-A.3: every line in STATE.md / docs/HANDOFF.md / DECISIONS.md (or FILEs) that claims 'NOT RUN', 'không thể', 'chưa chạy được',
    'thiếu extension' or 'không có log' must cite an existing evidence/probe_YYYY-MM-DD.txt. A 'không có log' claim about pluginval
    while a pluginval log exists in the tree is FAIL. Checks the form of the claim, not that the probe is truthful."""
    a = list(a); root = '.'
    if '--root' in a:
        i = a.index('--root'); root = a[i + 1]; del a[i:i + 2]
    n, bad = _cap_audit(root, a or None)
    for b in bad: print('FAIL ' + b)
    print(f'capability-audit {"FAIL" if bad else "PASS"}: {n} claim line(s), {len(bad)} problem(s)')
    sys.exit(1 if bad else 0)

def find_juce(root='.'):
    """0.15.3: first JUCE tree (has modules/juce_core) from env JUCE_DIR/JUCE_PATH, then usual places. -> path or None."""
    home = os.path.expanduser('~')
    cands = [os.environ.get(k) for k in ('JUCE_DIR', 'JUCE_PATH')] + [r'C:\JUCE', os.path.join(home, 'JUCE'), os.path.join(os.path.abspath(root), '..', 'JUCE'), '/opt/JUCE', '/usr/local/JUCE']
    for c in [c for c in cands if c]:
        if os.path.isdir(os.path.join(c, 'modules', 'juce_core')): return os.path.abspath(c)
    return None

def find_msvc():
    """0.15.3: (cl.exe, VS-bundled cmake.exe) by globbing the Visual Studio folders under %ProgramFiles% / %ProgramFiles(x86)%
    (no vswhere needed; a Developer prompt is not required to find them). -> (path or None, path or None)."""
    import glob
    roots = [os.environ.get(k) for k in ('ProgramFiles', 'ProgramFiles(x86)', 'ProgramW6432')] + [r'C:\Program Files', r'C:\Program Files (x86)']
    cl = cm = None
    for r in [r for r in dict.fromkeys(roots) if r]:
        vs = os.path.join(r, 'Microsoft Visual Studio')
        cl = cl or next(iter(sorted(glob.glob(os.path.join(vs, '*', '*', 'VC', 'Tools', 'MSVC', '*', 'bin', 'Hostx64', 'x64', 'cl.exe')), reverse=True)), None)
        cm = cm or next(iter(sorted(glob.glob(os.path.join(vs, '*', '*', 'Common7', 'IDE', 'CommonExtensions', 'Microsoft', 'CMake', 'CMake', 'bin', 'cmake.exe')), reverse=True)), None)
    return cl, cm

def cmd_doctor(a):
    """gmk.py doctor [--root DIR] [--tools a,b,..] [--missing x,y,..]
    K-A.2: writes DIR/evidence/probe_YYYY-MM-DD.txt = what this machine/session really has: for each tool the command, rc and first lines
    (or NOT FOUND), plus every file in the tree whose name or text mentions pluginval / .vst3. --tools = names of the session's own tools
    the agent can see; --missing = tools it needs but does not have, recorded as 'KHÔNG CÓ CÔNG CỤ <tên>' (never 'không thể').
    capability-audit accepts only claims that cite such a file. Records what was probed; does not judge it."""
    import datetime, platform, re, shutil, subprocess
    a = list(a); root = '.'; tools = []; missing = []
    for flag, lst in (('--root', None), ('--tools', tools), ('--missing', missing)):
        if flag in a:
            i = a.index(flag); v = a[i + 1]; del a[i:i + 2]
            if flag == '--root': root = v
            else: lst.extend(x for x in v.split(',') if x)
    day = datetime.date.today().isoformat()
    out = [f'# probe {day} | {platform.system()} {platform.release()} | python {platform.python_version()}', f'root: {os.path.abspath(root)}']
    out.append('## session tools (as reported by the agent): ' + (', '.join(tools) if tools else '(none reported)'))
    out += [f'KHÔNG CÓ CÔNG CỤ {m}' for m in missing]
    out.append('## command probes')
    probe_summary = []
    ng_exe = shutil.which('ngspice_con') or shutil.which('ngspice') or 'ngspice'
    for name, cmd in (('python3', ['python3', '--version']), ('python', ['python', '--version']), ('ngspice', [ng_exe, '--version']), ('g++', ['g++', '--version']),
                      ('clang++', ['clang++', '--version']), ('cmake', ['cmake', '--version']), ('ninja', ['ninja', '--version']), ('pluginval', ['pluginval', '--version']), ('git', ['git', '--version'])):
        exe = shutil.which(cmd[0])
        if not exe:
            out.append(f'{name}: NOT FOUND (shutil.which -> None)')
            if name in ('ngspice', 'g++', 'cmake', 'pluginval'): probe_summary.append(f'{name}=MISSING')
            continue
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=10); txt = ((r.stdout or '') + (r.stderr or '')).strip().splitlines()[:2]
            out.append(f'{name}: {exe} | rc={r.returncode} | ' + ' / '.join(txt))
            if name in ('python', 'python3', 'ngspice', 'g++', 'cmake', 'pluginval'):
                probe_summary.append(f'{name}=' + ('OK' if r.returncode == 0 else f'ERR({r.returncode})'))
        except Exception as e:
            out.append(f'{name}: {exe} | ERROR {type(e).__name__}')
            if name in ('python', 'python3', 'ngspice', 'g++', 'cmake', 'pluginval'):
                probe_summary.append(f'{name}=ERR')
    # 0.15.2: numpy/scipy in THIS interpreter (gmk runs with -I: user site-packages are not on sys.path)
    import importlib.util
    py_missing = []
    for mod in ('numpy', 'scipy'):
        ok_ = importlib.util.find_spec(mod) is not None
        out.append(f'{mod} ({sys.executable} -I): ' + ('OK' if ok_ else 'NOT FOUND'))
        probe_summary.append(f'{mod}=' + ('OK' if ok_ else 'MISSING'))
        if not ok_: py_missing.append(mod)
    juce = [os.environ[k] for k in ('JUCE_DIR', 'JUCE_PATH') if os.environ.get(k)]
    out.append('JUCE env: ' + (', '.join(juce) if juce else 'not set (JUCE_DIR/JUCE_PATH)'))
    # 0.15.3: toolchains off PATH (V-STRIP X beta: MSVC 18 + VS cmake + C:\JUCE present, doctor said MISSING)
    jf = find_juce(root); out.append('JUCE: ' + (jf or 'NOT FOUND (env JUCE_DIR/JUCE_PATH, C:\\JUCE, ~/JUCE, <root>/../JUCE, /opt/JUCE)'))
    probe_summary.append('juce=' + ('OK' if jf else 'MISSING'))
    if platform.system() == 'Windows' or os.environ.get('GMK_PROBE_WINDOWS'):
        cl, vs_cmake = find_msvc()
        out.append('MSVC cl.exe: ' + (cl or 'NOT FOUND (Visual Studio */VC/Tools/MSVC/*/bin/Hostx64/x64)'))
        out.append('cmake (Visual Studio): ' + (vs_cmake or 'NOT FOUND'))
        probe_summary.append('msvc=' + ('OK' if cl else 'MISSING'))
        if vs_cmake and 'cmake=MISSING' in probe_summary: probe_summary[probe_summary.index('cmake=MISSING')] = 'cmake=OK(Visual Studio, not on PATH)'
        if shutil.which('ngspice') and not shutil.which('ngspice_con'):
            out.append('ngspice note: Windows ngspice.exe is the GUI build; gmk needs the console build (ngspice_con.exe, on PATH)')
    out.append('## tree grep: pluginval / .vst3 (names, then text)')
    names, texts = [], []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in ('.git', 'node_modules', 'evidence')]
        for f in fn:
            fp = os.path.join(dp, f); rel = os.path.relpath(fp, root)
            if re.search(r'pluginval|\.vst3', f, re.I): names.append(rel)
            try:
                if os.path.getsize(fp) < 2_000_000 and f.lower().endswith(('.txt', '.log', '.md', '.tsv', '.json', '.cmake', '.py', '.cpp', '.h')):
                    n = sum(1 for l in open(fp, encoding='utf-8', errors='replace') if re.search(r'pluginval', l, re.I))
                    if n: texts.append(f'{rel} ({n} lines)')
            except OSError: pass
    out += ['name: ' + x for x in names] or ['name: (no file name matches)']
    out += ['text: ' + x for x in texts] or ['text: (no file mentions pluginval)']
    d = os.path.join(root, 'evidence'); os.makedirs(d, exist_ok=True)
    pth = os.path.join(d, f'probe_{day}.txt'); open(pth, 'w', encoding='utf-8').write('\n'.join(out) + '\n')
    print(f'doctor: wrote {os.path.relpath(pth, root)} ({len(out)} lines; {len(names)} name hit(s), {len(texts)} text hit(s))')
    if probe_summary:
        print('toolchain: ' + ', '.join(probe_summary))
    if py_missing:
        print(f'tip: thiếu {" ".join(py_missing)} cho đúng Python đang chạy gmk -> `"{sys.executable}" -m pip install {" ".join(py_missing)}` '
              '(không dùng `pip install --user`: gmk chạy với -I nên không thấy user site-packages).')
    if os.path.abspath(root) == os.path.dirname(KIT) or os.path.abspath(root) == os.path.abspath(KIT):
        print('tip: đang chạy trong thư mục kit; hãy truyền `--root <Project>` khi kiểm cho một Project cụ thể.')

def cmd_version(_):
    # everything that decides a gate verdict or is copied into a Project: tools, runtime, templates, model library, curves
    files = (['VERSION', 'models/audio_std.lib'] + sorted('models/curves/' + f for f in os.listdir(os.path.join(KIT, 'models', 'curves')) if f.endswith('.csv'))
             + sorted('templates/' + f for f in os.listdir(os.path.join(KIT, 'templates')))
             + sorted('tools/' + f for f in os.listdir(HERE) if f.endswith('.py'))
             + sorted('tools/gmk/' + f for f in os.listdir(os.path.join(HERE, 'gmk')) if f.endswith('.py'))
             + sorted('tools/extra/' + f for f in os.listdir(os.path.join(HERE, 'extra')) if f.endswith('.py')))
    if '--write' in _:      # 0.16.2: one writer (`manifest --update`); the old list here omitted tools/sources/manifest.tsv, which `check` now requires
        import io, contextlib
        from gmk.gate import cmd_manifest
        with contextlib.redirect_stdout(io.StringIO()): cmd_manifest(['--update'])
    print(f'Gear Mod Kit {VERSION}' + (' | MANIFEST written' if '--write' in _ else ''))

def cmd_dsp_stamp(a):
    """gmk.py dsp-stamp [--root DIR]   print the `# dsp sha256 <file>=<8hex> ...` line for the Gate `dsp_src:` + `lib:` files.
    audit-4b and dk verify-cpp write it themselves; use this for hand-run evidence (cpu*.txt): run the benchmark, then put this line on top."""
    root = a[a.index('--root') + 1] if '--root' in a else '.'
    line = dsp_stamp_line(root); print(line)
    sys.exit(1 if line.startswith('# dsp stamp: none') else 0)
