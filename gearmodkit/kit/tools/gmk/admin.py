"""gmk.admin — version, doctor, dsp-stamp. Tách từ gmk.py (0.13.8, Bước 2 / 1B); logic giữ nguyên."""
import os, re, sys
from gmk.core import HERE, JUCE_TAG, KIT, VERSION, dsp_stamp_line, install_hint, is_windows, sha
from gmk import highway

def find_juce(root='.'):
    """0.15.3: first JUCE tree (has modules/juce_core) from env JUCE_DIR/JUCE_PATH, then usual places. -> path or None."""
    home = os.path.expanduser('~')
    cands = [os.environ.get(k) for k in ('JUCE_DIR', 'JUCE_PATH')] + [r'C:\JUCE', os.path.join(home, 'JUCE'), os.path.join(os.path.abspath(root), '..', 'JUCE'), '/opt/JUCE', '/usr/local/JUCE']
    for c in [c for c in cands if c]:
        if os.path.isdir(os.path.join(c, 'modules', 'juce_core')): return os.path.abspath(c)
    return None

INCLUDE_DIRS = ('/usr/include', '/usr/local/include')
JUCE_HEADERS = (   # header the VST3 of a bridge product needs on Linux (JUCE docs/Linux Dependencies.md, without curl/webkit/jack/ladspa/GL: off or not linked in the template) -> Debian/Ubuntu package
    ('alsa/asoundlib.h', 'libasound2-dev'), ('freetype2/ft2build.h', 'libfreetype-dev'), ('fontconfig/fontconfig.h', 'libfontconfig1-dev'), ('X11/Xlib.h', 'libx11-dev'),
    ('X11/extensions/Xcomposite.h', 'libxcomposite-dev'), ('X11/Xcursor/Xcursor.h', 'libxcursor-dev'), ('X11/extensions/XShm.h', 'libxext-dev'), ('X11/extensions/Xinerama.h', 'libxinerama-dev'),
    ('X11/extensions/Xrandr.h', 'libxrandr-dev'), ('X11/extensions/Xrender.h', 'libxrender-dev'))

def linux_missing():
    """[(name, apt command)] of what a JUCE build and a headless pluginval need on Linux and this machine lacks: one line for the JUCE packages, one for Xvfb, one for netgen-lvs (S1)."""
    import shutil
    pk = [p for h, p in JUCE_HEADERS if not any(os.path.isfile(os.path.join(d, h)) for d in INCLUDE_DIRS)] + ([] if shutil.which('pkg-config') else ['pkg-config'])
    return ([('juce-headers', 'sudo apt-get install -y ' + ' '.join(pk))] if pk else []) + ([] if shutil.which('Xvfb') else [('xvfb', 'sudo apt-get install -y xvfb (máy không màn hình: `xvfb-run -a pluginval ...`)')]) + ([] if shutil.which('netgen-lvs') else [('netgen-lvs', 'sudo apt-get install -y netgen-lvs (S1: so hai lần đọc bản vẽ, `s1_check.py lvs`)')])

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

def check_glibc_for_hph(ver=None):
    """Check Linux GLIBC >= 2.39 required by prebuilt hph binary. Returns (ok, message)."""
    import platform
    if platform.system() != 'Linux':
        return True, 'non-Linux'
    if ver is None:
        try:
            raw = os.confstr('CS_GNU_LIBC_VERSION')
            ver = raw.split()[-1] if raw else ''
        except (AttributeError, ValueError, OSError):
            ver = platform.libc_ver()[1] or ''
    if not ver:
        return True, 'GLIBC version unknown'
    parts = [int(x) for x in re.findall(r'\d+', ver)[:2]]
    if len(parts) < 2:
        return True, f'GLIBC {ver}'
    ok = tuple(parts) >= (2, 39)
    return ok, (f'GLIBC {ver} OK' if ok else f'GLIBC {ver} < 2.39 required for hph')


BANNED_ARSENAL_TOOLS = (
    'pedalboard', 'Eigen', 'lmfit', 'optuna', 'auraloss',
    'visqol', 'Browserbase MCP', 'aliasingMeasurement',
    'apify--rag-web-browser', 'pcbparts-mcp',
    'SymPy', 'jafit', 'lcapy', 'PHSI',
)

# Scoped bans (e.g. pcbparts-mcp banned for vintage tubes): allowed at OPTION
# ONLY when the note explicitly carries the mandatory ban caveat; USE or missing caveat fails.
SCOPED_BANNED_TOOLS = {
    'pcbparts-mcp': 'cấm dùng cho bóng cổ',
}


def detect_dawdreamer():
    """Detect optional dawdreamer package without importing it (no heavy side effects)."""
    import importlib.util
    return importlib.util.find_spec('dawdreamer') is not None


_NODE_UNSET = object()


def detect_vtspicer(node_exe=_NODE_UNSET):
    """Detect vtspicer checkout + Node.js executable cleanly. Returns (ok, path_or_none)."""
    import shutil
    if node_exe is _NODE_UNSET:
        node_exe = shutil.which('node')
    vt_dir = next(
        (d for d in (os.environ.get('VTSPICER_DIR'), os.path.expanduser('~/vtspicer'))
         if d and os.path.isfile(os.path.join(d, 'lib', 'tube.js'))),
        None,
    )
    return bool(vt_dir and node_exe), vt_dir


def audit_arsenal_tables(tools_tsv=None, licenses_tsv=None):
    """Cross-check tools.tsv and LICENSES.tsv for banned tools and missing GPL/AGPL (oop) tags."""
    tools_tsv = tools_tsv or os.path.join(KIT, 'tools.tsv')
    licenses_tsv = licenses_tsv or os.path.join(KIT, 'LICENSES.tsv')
    banned_hits = []
    missing_oop_tags = []
    tools_count = 0
    license_count = 0
    banned_lower = tuple(b.lower() for b in BANNED_ARSENAL_TOOLS)

    if os.path.isfile(tools_tsv):
        try:
            with open(tools_tsv, encoding='utf-8') as f:
                lines = [l for l in f.read().splitlines() if l and not l.startswith('#')]
        except OSError as e:
            lines = []
            banned_hits.append(f'tools.tsv unreadable: {e}')
        if lines:
            hdr = lines[0].split('\t')
            for raw in lines[1:]:
                row = dict(zip(hdr, raw.split('\t')))
                tools_count += 1
                name = row.get('name', '')
                state = row.get('state', '')
                note = ' '.join(v for k, v in row.items() if k not in ('name', 'state')).lower()
                nl = name.lower()
                matched_banned = [b for b in banned_lower if b in nl]
                if state != 'NO' and matched_banned:
                    scoped_ok = (
                        state == 'OPTION'
                        and all(
                            b in SCOPED_BANNED_TOOLS and SCOPED_BANNED_TOOLS[b] in note
                            for b in matched_banned
                        )
                    )
                    if not scoped_ok:
                        banned_hits.append(f'{name} (state={state})')

    if os.path.isfile(licenses_tsv):
        try:
            with open(licenses_tsv, encoding='utf-8') as f:
                lines = [l for l in f.read().splitlines() if l and not l.startswith('#')]
        except OSError as e:
            lines = []
            missing_oop_tags.append(f'LICENSES.tsv unreadable: {e}')
        if lines:
            hdr = lines[0].split('\t')
            for raw in lines[1:]:
                row = dict(zip(hdr, raw.split('\t')))
                license_count += 1
                name = row.get('name', '')
                spdx = row.get('spdx_license', '').upper()
                iso = row.get('isolation', '').lower()
                if ('GPL' in spdx or 'AGPL' in spdx) and 'oop' not in iso:
                    missing_oop_tags.append(f'{name} ({spdx}, isolation={iso!r})')

    ok = not banned_hits and not missing_oop_tags
    return {
        'ok': ok,
        'tools_count': tools_count,
        'license_count': license_count,
        'banned_hits': banned_hits,
        'missing_oop_tags': missing_oop_tags,
    }


def cmd_doctor(a):
    """gmk.py doctor [--root DIR] [--tools a,b,..] [--missing x,y,..] [--arsenal]
    K-A.2: writes DIR/evidence/probe_YYYY-MM-DD.txt = what this machine/session really has: for each tool the command, rc and first lines
    (or NOT FOUND), plus every file in the tree whose name or text mentions pluginval / .vst3. --tools = names of the session's own tools
    the agent can see; --missing = tools it needs but does not have, recorded as 'KHÔNG CÓ CÔNG CỤ <tên>' (never 'không thể').
    `check` accepts only claims that cite such a file. Records what was probed; does not judge it."""
    import datetime, platform, re, shutil, subprocess
    a = list(a); root = '.'; tools = []; missing = []; explicit_root = '--root' in a; arsenal = '--arsenal' in a
    a = [x for x in a if x != '--arsenal']
    for flag, lst in (('--root', None), ('--tools', tools), ('--missing', missing)):
        if flag in a:
            i = a.index(flag)
            if i + 1 >= len(a):
                sys.exit(f'FAIL doctor: {flag} requires a value')
            v = a[i + 1]; del a[i:i + 2]
            if flag == '--root':
                if not v.strip():
                    sys.exit('FAIL doctor: --root requires a non-empty path')
                root = v
            else:
                lst.extend(x for x in v.split(',') if x)
    day = datetime.date.today().isoformat()
    out = [f'# probe {day} | {platform.system()} {platform.release()} | python {platform.python_version()}', f'root: {os.path.abspath(root)}']
    out.append('## session tools (as reported by the agent): ' + (', '.join(tools) if tools else '(none reported)'))
    out += [f'KHÔNG CÓ CÔNG CỤ {m}' for m in missing]
    out.append('## command probes')
    probe_summary = []
    ng_exe = shutil.which('ngspice_con') or shutil.which('ngspice') or 'ngspice'
    for name, cmd in (('python3', ['python3', '--version']), ('python', ['python', '--version']), ('ngspice', [ng_exe, '--version']), ('g++', ['g++', '--version']),
                      ('clang++', ['clang++', '--version']), ('cmake', ['cmake', '--version']), ('ninja', ['ninja', '--version']), ('pluginval', ['pluginval', '--version']), ('netgen-lvs', ['netgen-lvs', '-batch', 'quit']), ('git', ['git', '--version'])):
        exe = shutil.which(cmd[0])
        if not exe:
            out.append(f'{name}: NOT FOUND (shutil.which -> None)')
            if name in ('ngspice', 'g++', 'cmake', 'pluginval', 'netgen-lvs'): probe_summary.append(f'{name}=MISSING')
            continue
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=10); txt = ((r.stdout or '') + (r.stderr or '')).strip().splitlines()[:2]
            out.append(f'{name}: {exe} | rc={r.returncode} | ' + ' / '.join(txt))
            if name in ('python', 'python3', 'ngspice', 'g++', 'cmake', 'pluginval', 'netgen-lvs'):
                probe_summary.append(f'{name}=' + ('OK' if r.returncode == 0 else f'ERR({r.returncode})'))
        except Exception as e:
            out.append(f'{name}: {exe} | ERROR {type(e).__name__}')
            if name in ('python', 'python3', 'ngspice', 'g++', 'cmake', 'pluginval', 'netgen-lvs'):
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
    jf = find_juce(root); out.append('JUCE: ' + (jf or 'NOT FOUND (env JUCE_DIR/JUCE_PATH, C:\\JUCE, ~/JUCE, <root>/../JUCE, /opt/JUCE)') + f' | tag of the kit: {JUCE_TAG}')
    probe_summary.append('juce=' + ('OK' if jf else 'MISSING'))
    if platform.system() == 'Windows' or os.environ.get('GMK_PROBE_WINDOWS'):
        cl, vs_cmake = find_msvc()
        out.append('MSVC cl.exe: ' + (cl or 'NOT FOUND (Visual Studio */VC/Tools/MSVC/*/bin/Hostx64/x64)'))
        out.append('cmake (Visual Studio): ' + (vs_cmake or 'NOT FOUND'))
        probe_summary.append('msvc=' + ('OK' if cl else 'MISSING'))
        if vs_cmake and 'cmake=MISSING' in probe_summary: probe_summary[probe_summary.index('cmake=MISSING')] = 'cmake=OK(Visual Studio, not on PATH)'
        if shutil.which('ngspice') and not shutil.which('ngspice_con'):
            out.append('ngspice note: Windows ngspice.exe is the GUI build; gmk needs the console build (ngspice_con.exe, on PATH)')
    wpd = next((d for d in (os.environ.get('WPD_DIR'), os.path.expanduser('~/WebPlotDigitizer')) if d and os.path.isfile(os.path.join(d, 'scripts', 'digitize', 'cli.js'))), None)
    node = shutil.which('node'); out.append(f'digitizer (WebPlotDigitizer): {wpd or "NOT FOUND (env WPD_DIR, ~/WebPlotDigitizer)"} | node: {node or "NOT FOUND"}')
    probe_summary.append('digitizer=' + ('OK' if wpd and node else 'MISSING'))
    vst3val_ok = bool(shutil.which('vst3validator'))
    pdftotext_ok = bool(shutil.which('pdftotext'))
    opt_line = (
        f'optional: dawdreamer={"OK" if detect_dawdreamer() else "MISSING (optional)"} '
        f'universal-netlist={"OK" if (shutil.which("universal-netlist") or importlib.util.find_spec("universal_netlist")) else "MISSING (optional)"} '
        f'vst3validator={"OK" if vst3val_ok else "MISSING (optional)"} '
        f'pdftotext={"OK" if pdftotext_ok else "MISSING (optional)"}'
    )
    out.append(opt_line)
    extra = linux_missing() if platform.system() == 'Linux' and not is_windows() else []
    if highway.problems(highway.cache_dir()): extra.append(('highway', '`gmk.py highway fetch` (một lần, cần mạng; chỉ gear có đèn cần: tầng đèn nhẹ CPU 4-6 lần)'))
    out += [f'{m}: MISSING -> {h}' for m, h in extra]; probe_summary += [f'{m}=MISSING' for m, _ in extra]
    arsenal_lines = []
    if arsenal:
        vt_ok, vt_dir = detect_vtspicer(node)
        nam_dir = next((d for d in (os.environ.get('NAM_DIR'), os.path.expanduser('~/NeuralAmpModelerCore')) if d and os.path.isdir(d)), None)
        dd_ok = detect_dawdreamer()
        hph_exe = shutil.which('hph')
        glibc_ok, glibc_msg = check_glibc_for_hph()
        hph_status = (f'OK {hph_exe} ({glibc_msg})' if glibc_ok else f'WARN {hph_exe} ({glibc_msg})') if hph_exe else (f'MISSING ({glibc_msg})' if platform.system() == 'Linux' and not glibc_ok else 'MISSING')
        netgen_exe = shutil.which('netgen-lvs')
        audit = audit_arsenal_tables()
        audit_line = (
            f'  arsenal audit: OK (tools={audit["tools_count"]}, licenses={audit["license_count"]}, banned=0, missing_oop=0)'
            if audit['ok'] else
            f'  arsenal audit: FAIL (banned={audit["banned_hits"]}, missing_oop={audit["missing_oop_tags"]})'
        )
        arsenal_lines = [
            f'  vtspicer (Node.js, MIT): {"OK " + vt_dir if vt_ok else "MISSING (Node.js + git clone 4109code/vtspicer ~/vtspicer)"}',
            f'  WebPlotDigitizer (Node.js, AGPLv3) (oop): {"OK " + wpd if (wpd and node) else "MISSING (env WPD_DIR or ~/WebPlotDigitizer)"}',
            f'  dawdreamer (Python, GPLv3) (oop): {"OK" if dd_ok else "MISSING (pip install dawdreamer)"}',
            f'  netgen-lvs (GPL) (oop): {"OK " + netgen_exe if netgen_exe else "MISSING"}',
            f'  hph (MIT) (oop): {hph_status}',
            f'  NeuralAmpModelerCore (MIT, falsify-only): {"OK " + nam_dir if nam_dir else "MISSING (optional S5 falsify-only)"}',
            audit_line,
        ]
        out.append('## arsenal probes (out-of-process)')
        out.extend(arsenal_lines)
    out.append('## tree grep: pluginval / .vst3 (names, then text)')
    names, texts = [], []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in ('.git', 'node_modules', 'evidence')]
        for f in fn:
            fp = os.path.join(dp, f); rel = os.path.relpath(fp, root)
            if re.search(r'pluginval|\.vst3', f, re.I): names.append(rel)
            try:
                if os.path.getsize(fp) < 2_000_000 and f.lower().endswith(('.txt', '.log', '.md', '.tsv', '.json', '.cmake', '.py', '.cpp', '.h')):
                    with open(fp, encoding='utf-8', errors='replace') as _f:
                        n = sum(1 for l in _f if re.search(r'pluginval', l, re.I))
                    if n: texts.append(f'{rel} ({n} lines)')
            except OSError: pass
    out += ['name: ' + x for x in names] or ['name: (no file name matches)']
    out += ['text: ' + x for x in texts] or ['text: (no file mentions pluginval)']
    import tempfile
    d = os.path.join(root, 'evidence') if explicit_root else os.path.join(tempfile.gettempdir(), 'gmk_doctor')    # no --root: not a Project, so no evidence/ in the cwd
    pth = os.path.join(d, f'probe_{day}.txt')
    try:
        os.makedirs(d, exist_ok=True)
        with open(pth, 'w', encoding='utf-8') as _f:
            _f.write('\n'.join(out) + '\n')
    except OSError as e:
        sys.exit(f'FAIL doctor: cannot write {pth}: {e}')
    print(f'doctor: wrote {os.path.relpath(pth, root) if explicit_root else pth} ({len(out)} lines; tool versions + a search of this folder for pluginval logs: {len(names)} file name(s) and {len(texts)} file text(s) mention pluginval)'
          + ('' if explicit_root else ' | no --root: nothing written to ./evidence; pass --root <Project> to record evidence there'))
    if probe_summary:
        print('toolchain: ' + ', '.join(probe_summary))
    print(opt_line)
    if arsenal_lines:
        print('arsenal (out-of-process):')
        for _al in arsenal_lines: print(_al)
    miss = [m for m in ('ngspice', 'cmake', 'pluginval', 'juce', 'digitizer') if f'{m}=MISSING' in probe_summary]
    if 'g++=MISSING' in probe_summary and (('msvc=MISSING' in probe_summary) if is_windows() else 'clang++: NOT FOUND (shutil.which -> None)' in out): miss.insert(1, 'g++')
    if 'python3: NOT FOUND (shutil.which -> None)' in out and 'python: NOT FOUND (shutil.which -> None)' in out: miss.insert(0, 'python')
    if miss or extra:
        print(f'Cách cài ({"Windows" if is_windows() else "Linux/macOS"}):')
        for m, h in [(m, install_hint(m)) for m in miss] + extra: print(f'  - {m}: {h}')
    if py_missing:
        print(f'tip: thiếu {" ".join(py_missing)} cho đúng Python đang chạy gmk -> `"{sys.executable}" -m pip install {" ".join(py_missing)}` '
              '(không dùng `pip install --user`: gmk chạy với -I nên không thấy user site-packages).')
    if os.path.abspath(root) == os.path.dirname(KIT) or os.path.abspath(root) == os.path.abspath(KIT):
        print('tip: đang chạy trong thư mục kit; hãy truyền `--root <Project>` khi kiểm cho một Project cụ thể.')

def cmd_version(_):
    if '--write' in _:      # 0.16.2: one writer (`manifest --update`); the old list here omitted tools/sources/manifest.tsv, which `check` now requires
        import io, contextlib
        from gmk.gate import cmd_manifest
        with contextlib.redirect_stdout(io.StringIO()): cmd_manifest(['--update'])
    print(f'Gear Mod Kit {VERSION}' + (' | MANIFEST written' if '--write' in _ else ''))

def cmd_dsp_stamp(a):
    """gmk.py dsp-stamp [--root DIR] [--vst3 P.vst3]   print the `# dsp sha256 <file>=<8hex> ...` line for the Gate `dsp_src:` + `lib:` files.
    audit-4b and dk verify-cpp write it themselves; use this for hand-run evidence (cpu*.txt): run the benchmark, then put this line on top.
    --vst3: a second line, `# vst3 <name> sha256 <16 hex>`: which plugin the pluginval log below it is about (the gate compares it with the .vst3 on disk)."""
    from gmk.gate.validators import vst3_binary, vst3_sha
    from gmk.inputs import fail, take_opts
    a = list(a); o = {'--root': '.', '--vst3': None}; take_opts(a, o); root, vst3 = o['--root'], o['--vst3']
    if vst3 and not (os.path.exists(vst3) and vst3_binary(vst3)): fail(f'dsp-stamp: {vst3}: ' + ('no plugin binary inside, build it again' if os.path.exists(vst3) else 'no such plugin'))
    line = dsp_stamp_line(root); print(line)
    if vst3: print(f'# vst3 {os.path.basename(os.path.abspath(vst3))} sha256 {vst3_sha(vst3)}')
    sys.exit(1 if line.startswith('# dsp stamp: none') else 0)

def cmd_tools(a):
    """gmk.py tools [word ... | S0..S5 | USE|OPTION|UNTRIED|NO]   ready-made tools from kit/tools.tsv, best state first"""
    import unicodedata
    plain = lambda s: ''.join(c for c in unicodedata.normalize('NFD', s.lower().replace('\u0111', 'd')) if not unicodedata.combining(c))
    states = ('USE', 'OPTION', 'UNTRIED', 'NO'); tsv = os.path.join(KIT, 'tools.tsv')
    try:
        with open(tsv, encoding='utf8') as _f:
            raw_rows = [l.split('\t') for l in _f.read().splitlines() if l and l[0] != '#'][1:]
    except OSError as e:
        sys.exit(f'FAIL tools: cannot read {tsv}: {e}')
    rows = [r for r in raw_rows if len(r) >= 11 and r[8] in states]
    if not a:
        print(f'{len(rows)} tool: ' + ', '.join(f'{s} {sum(r[8] == s for r in rows)}' for s in states) + '\nTra: gmk.py tools <từ khóa> | S0..S5 | USE|OPTION|UNTRIED|NO (ghép được, vd `tools S4 cpu`)'); return
    for w in a:
        if re.fullmatch(r'[sS][0-5]', w): rows = [r for r in rows if r[2] in (w.upper(), 'all')]
        elif w in states: rows = [r for r in rows if r[8] == w]
        else: rows = [r for r in rows if plain(w) in plain(' '.join(r))]
    if not rows: sys.exit(f'Không có tool nào khớp {" ".join(a)!r}. Thử từ khác (tiếng Việt hoặc Anh); vẫn không có thì tìm trên mạng theo kit/TOOLS.md, chạy thử, rồi thêm một dòng vào kit/tools.tsv.')
    for r in sorted(rows, key=lambda r: states.index(r[8])):
        print(f'{r[8]} {r[2]} {r[0]}: {r[1]}\n    {r[9]} [{r[10]}]\n    {r[3]} | {r[4]} | {r[5]} | Linux: {r[6]} | Windows: {r[7]}')
