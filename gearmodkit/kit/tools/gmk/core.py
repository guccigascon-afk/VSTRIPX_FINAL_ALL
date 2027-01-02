"""gmk.core — hằng số, sha, ledger helper dùng chung. Tách từ gmk.py (0.13.8, Bước 2 / 1B); logic giữ nguyên."""
import fnmatch, glob, math, os, re, shlex, shutil, subprocess, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # kit/tools
sys.path.insert(0, HERE)
GMK = os.path.join(HERE, 'gmk.py')   # dispatcher; subprocess gọi lại gmk.py
import check_sync

EXIT_PASS = 0
EXIT_FAIL = 1
EXIT_ACCEPT_PENDING = 2
EXIT_TOOL_ERROR = 3

def usage_exit(msg=None, rc=2):
    """Exit non-zero (default rc=2) with a usage/error message on stderr (never rc=0 on missing args)."""
    txt = (msg or 'FAIL missing or invalid arguments').strip()
    print(txt, file=sys.stderr)
    sys.exit(rc)

def json_schema_v1(command, passed, *, status=None, exit_code=None, **extra):
    """Build a standardized English JSON schema v1 payload (`pass` first for backward compatibility)."""
    ok = bool(passed)
    out = {
        'pass': ok,
        'schema_version': 1,
        'tool': 'gmk',
        'version': VERSION,
        'command': command,
        'status': status if status is not None else ('PASS' if ok else 'FAIL'),
        'exit_code': int(exit_code) if exit_code is not None else (EXIT_PASS if ok else EXIT_FAIL),
    }
    out.update(extra)
    return out

_CLI_TIMEOUT = None
MAX_TIMEOUT = 86400.0

def set_cli_timeout(val):
    global _CLI_TIMEOUT
    try:
        t = float(val)
        if not math.isfinite(t) or t <= 0 or t > MAX_TIMEOUT:
            raise ValueError(f'timeout must be > 0 and <= {MAX_TIMEOUT:g}')
        _CLI_TIMEOUT = t
    except (TypeError, ValueError):
        raise SystemExit(f'FAIL invalid --timeout value: {val!r}')

def cli_timeout():
    return _CLI_TIMEOUT

def effective_timeout(default=120.0):
    if _CLI_TIMEOUT is not None:
        return _CLI_TIMEOUT
    env = os.environ.get('GMK_TIMEOUT', '').strip()
    if env:
        if env.isascii():
            try:
                t = float(env)
                if math.isfinite(t) and 0 < t <= MAX_TIMEOUT:
                    return t
            except ValueError:
                pass
        raise ValueError(f'FAIL invalid GMK_TIMEOUT value: {env!r} (must be a finite number > 0 and <= {MAX_TIMEOUT:g})')
    return float(default)

def mem_ceiling_mb(default=4096):
    """MB one ngspice process may allocate: GMK_MEM_MB, else 4096."""
    env = os.environ.get('GMK_MEM_MB', '').strip()
    if env and not re.fullmatch(r'[1-9]\d*', env, re.ASCII): usage_exit(f'FAIL GMK_MEM_MB {env!r} must be a whole number of MB >= 1; example: GMK_MEM_MB=8192')
    return int(env or default)

def run_cmd(cmd, *, timeout=None, default_timeout=120.0, capture_output=True, text=True,
            encoding='utf-8', errors='replace', check=False, exit_on_error=False, mem=False, **kw):
    """Centralized subprocess runner respecting --timeout / GMK_TIMEOUT with clean TimeoutExpired handling (rc=3).
    mem=True: the child gets the memory ceiling mem_ceiling_mb(). Linux/macOS: `ulimit -v` in a shell that execs cmd (same pid; a preexec_fn is not safe from
    worker threads), where the system enforces it. Windows: no ceiling, only the timeout."""
    eff = effective_timeout(timeout if timeout is not None else default_timeout)
    run_kw = dict(kw)
    if _CLI_TIMEOUT is not None: run_kw['env'] = {**(kw.get('env') or os.environ), 'GMK_TIMEOUT': f'{_CLI_TIMEOUT:g}'}      # a gmk run started from here keeps the limit asked for
    if text:
        run_kw.setdefault('encoding', encoding)
        run_kw.setdefault('errors', errors)
    mb = mem_ceiling_mb() if mem else 0
    argv = ['/bin/sh', '-c', 'ulimit -v "$0" 2>/dev/null; exec "$@"', str(mb * 1024), *cmd] if mem and os.name != 'nt' else cmd
    try:
        r = subprocess.run(argv, timeout=eff, capture_output=capture_output, text=text, check=check, **run_kw)
        if mem and r.returncode:
            _err_s = r.stderr if isinstance(r.stderr, str) else (r.stderr.decode('utf-8', 'replace') if isinstance(r.stderr, (bytes, bytearray)) else '')
            _out_s = r.stdout if isinstance(r.stdout, str) else (r.stdout.decode('utf-8', 'replace') if isinstance(r.stdout, (bytes, bytearray)) else '')
            if re.search(r"(can|couldn|cannot).{1,3}allocate|out of memory", _err_s[-2000:] + _out_s[-2000:], re.I):
                try:
                    held = os.name != 'nt' and subprocess.run(['/bin/sh', '-c', 'ulimit -v "$0"', str(mb * 1024)], capture_output=True, timeout=10).returncode == 0      # Windows has no ceiling, macOS may refuse it
                except (OSError, subprocess.SubprocessError):
                    held = False
                oom_msg = f'FAIL {os.path.basename(cmd[0])} ran out of memory: ' + (f'ceiling {mb} MB per run (GMK_MEM_MB=<MB> sets another)' if held else 'the machine\'s own limit, no ceiling was set by the kit')
                r.stderr = oom_msg if text else oom_msg.encode('utf-8', 'replace')
                r.returncode = EXIT_TOOL_ERROR
                if exit_on_error:
                    print(oom_msg, file=sys.stderr)
                    sys.exit(EXIT_TOOL_ERROR)
        return r
    except subprocess.TimeoutExpired as e:
        prog = cmd[0] if isinstance(cmd, (list, tuple)) and cmd else str(cmd)
        msg = f'FAIL timeout after {eff:g}s ({os.path.basename(str(prog))}); a heavy circuit needs more: gmk.py ... --timeout <seconds>'
        if exit_on_error:
            print(msg, file=sys.stderr)
            sys.exit(EXIT_TOOL_ERROR)
        out_s = e.stdout if isinstance(e.stdout, str) else (e.stdout.decode('utf-8', 'replace') if e.stdout else '')
        err_s = e.stderr if isinstance(e.stderr, str) else (e.stderr.decode('utf-8', 'replace') if e.stderr else '')
        if not text:
            return subprocess.CompletedProcess(cmd, EXIT_TOOL_ERROR, stdout=out_s.encode('utf-8', 'replace'), stderr=(err_s + '\n' + msg).strip().encode('utf-8', 'replace'))
        return subprocess.CompletedProcess(cmd, EXIT_TOOL_ERROR, stdout=out_s, stderr=(err_s + '\n' + msg).strip())
    except FileNotFoundError as e:
        prog = cmd[0] if isinstance(cmd, (list, tuple)) and cmd else str(cmd)
        msg = f'FAIL tool not found: {prog} ({e})'
        if exit_on_error:
            print(msg, file=sys.stderr)
            sys.exit(EXIT_TOOL_ERROR)
        if not text:
            return subprocess.CompletedProcess(cmd, EXIT_TOOL_ERROR, stdout=b'', stderr=msg.encode('utf-8', 'replace'))
        return subprocess.CompletedProcess(cmd, EXIT_TOOL_ERROR, stdout='', stderr=msg)
    except OSError as e:
        prog = cmd[0] if isinstance(cmd, (list, tuple)) and cmd else str(cmd)
        msg = f'FAIL cannot run tool: {prog} ({e})'
        if exit_on_error:
            print(msg, file=sys.stderr)
            sys.exit(EXIT_TOOL_ERROR)
        if not text:
            return subprocess.CompletedProcess(cmd, EXIT_TOOL_ERROR, stdout=b'', stderr=msg.encode('utf-8', 'replace'))
        return subprocess.CompletedProcess(cmd, EXIT_TOOL_ERROR, stdout='', stderr=msg)

KIT = os.path.dirname(HERE)
VDL_BASE_CANDIDATES = ('VDL_DSP_Base_2_0_0', 'VDL_COMP_DSP_Base_1_0_4')

def resolve_vdl_base(root=None):
    """Resolve the VDL DSP base directory, preferring VDL_DSP_Base_2_0_0 over VDL_COMP_DSP_Base_1_0_4."""
    base_root = os.path.dirname(KIT) if root is None else root
    for name in VDL_BASE_CANDIDATES:
        cand = os.path.join(base_root, name)
        if os.path.isdir(os.path.join(cand, 'source')) and all(os.path.isfile(os.path.join(cand, 'tests', f)) for f in ('callback_rt.cpp', 'rt_guard.h', 'knob_check.h')):   # an incomplete copy must not shadow a good one
            return cand
    return os.path.join(base_root, VDL_BASE_CANDIDATES[0])

EXTRA = {'bom-parse': 's1_check.py', 'bom-diff': 's1_check.py', 'op-compare': 's1_check.py', 'lvs': 's1_check.py', 'audit-mutate': 'audit_mutate.py'}   # lệnh hiếm: tools/extra/
REMOVED = {   # deleted commands -> what to use
    'abx': '`gmk.py os-pick` decides between "ignore" and "fix"',
    'capability-audit': '`gmk.py check` runs the same rule (line `capability`)',
    'replay': '`gmk.py freeze --root <Project>` re-runs the evidence',
    'import-cir': 'write the `.net` netlist from the schematic (S1), one part per line',
    'wire-diff': 'compare two independent readings with netgen-lvs (`s1_check.py lvs`) and drop `wire_args:` from the Gate',
}
def _tool(cmd):
    """script that runs `cmd`: tools/extra/<file> for moved commands, else gmk.py"""
    return os.path.join(HERE, 'extra', EXTRA[cmd]) if cmd in EXTRA else GMK
with open(os.path.join(KIT, 'VERSION'), encoding='utf-8') as _vf:
    VERSION = _vf.read().strip()
OPAMP4 = {'TL074'}
OPAMP2 = {'OPA2134', 'OPA2604', 'OPA2227', 'OPA1612', 'NE5532', 'TL072', 'TL082', 'LM4562', 'LME49720', 'MC33078',
          'NJM4580', 'RC4558', 'OP275', 'AD712', 'LM358', 'OPA2228', 'NE5532A'}
OPAMP1 = {'OPA134', 'OPA604', 'NE5534', 'NE5534A', 'TL071', 'TL081', 'OP27', 'OPA627', 'AD797', 'LM4562S', 'LT1206'}
ART = 'csv|wav|aif|aiff|flac|txt|log|json|xml|png|md|h|hpp|cpp|net|cir|sp|raw|vst3|zip'
NO_PART = ('TESTPOINT', 'EDGE', 'HEADER', 'SOCKET')
_LINEAR = {'RHEOSTAT', 'TRIMMER', 'POT', 'SWITCH', 'BUSSED_RN', 'HEAD_COIL', 'REG_ADJ', 'DG411', 'DG412', 'DG413', *NO_PART}
def rcl(typ):
    """'R', 'C' or 'L' for R, C, L, R_FUSE, C_FILM, L_AIR, ...; '' for any other type"""
    return typ[0] if re.fullmatch(r'[RCL](_\w+)?', typ) else ''
def is_linear(typ):
    """A netlist type that `ac.elaborate` (so dk too) stamps as a linear part. Transformers and op-amps are not in it: a core curve, or the supplies, make them nonlinear."""
    return bool(rcl(typ.upper())) or typ.upper() in _LINEAR
HALVES4 = (('1', '3', '2'), ('7', '5', '6'), ('8', '10', '9'), ('14', '12', '13'))   # (out, +in, -in) per section, standard DIP-14 quad pinout (V+=4, V-=11)
HALVES2 = (('1', '3', '2'), ('7', '5', '6'))              # (out, +in, -in) per half, standard DIP-8 dual pinout (V+=8, V-=4)
HALVES1 = (('6', '3', '2'),)                              # DIP-8 single pinout (V+=7, V-=4)
A0, GBW, RW, GMIN = 1e6, 10e6, 1e-3, 1e-12

def opamp_layout(typ, val):
    """Return (halves, vpp_pin, vnn_pin, labels) for a known op-amp type/value, or None."""
    if typ in OPAMP4 or val in OPAMP4:
        return (HALVES4, '4', '11', 'ABCD')
    if typ in OPAMP2 or val in OPAMP2:
        return (HALVES2, '8', '4', 'AB')
    if typ in OPAMP1 or val in OPAMP1:
        return (HALVES1, '7', '4', 'A')
    return None

def register_opamp(name, dual=False, halves=None):
    """Extend OPAMP1/OPAMP2/OPAMP4 at runtime without editing the built-in sets."""
    key = name.strip().upper()
    if not key: return
    if halves is None:
        halves = 2 if dual else 1
    if halves not in (1, 2, 4):
        raise ValueError(f'expected halves in (1, 2, 4), got {halves!r}')
    OPAMP1.discard(key); OPAMP2.discard(key); OPAMP4.discard(key)
    if halves == 4:
        OPAMP4.add(key)
    elif halves == 2:
        OPAMP2.add(key)
    else:
        OPAMP1.add(key)

def register_opamps_from_lib(path):
    """Register every `.MODEL <NAME> OPAMP (...)` in `path` (default single; DUAL=1/HALVES=2 -> dual; QUAD=1/HALVES=4 -> quad).
    Joins SPICE `+` continuation lines and allows explicit DUAL/QUAD/HALVES to override built-in polarity."""
    if not path or not os.path.isfile(path): return []
    logical = []
    for raw in read_text(path).splitlines():
        s = raw.strip()
        if not s or s.startswith('*'): continue
        if s.startswith('+') and logical:
            logical[-1] += ' ' + s[1:].strip()
        else:
            logical.append(s)
    added = []
    for s in logical:
        m = re.match(r'^\.model\s+(\S+)\s+opamp\b(.*)$', s, re.I)
        if not m: continue
        nm, rest = m.group(1).upper(), m.group(2)
        has_quad = bool(re.search(r'\bQUAD\s*=\s*1\b', rest, re.I)) or bool(re.search(r'\bHALVES\s*=\s*4\b', rest, re.I))
        has_dual1 = bool(re.search(r'\bDUAL\s*=\s*1\b', rest, re.I)) or bool(re.search(r'\bHALVES\s*=\s*2\b', rest, re.I))
        has_single = bool(re.search(r'\bDUAL\s*=\s*0\b', rest, re.I)) or bool(re.search(r'\bQUAD\s*=\s*0\b', rest, re.I)) or bool(re.search(r'\bHALVES\s*=\s*1\b', rest, re.I))
        has_explicit = has_quad or has_dual1 or has_single
        halves = 4 if has_quad else (2 if has_dual1 else 1)
        if has_explicit or (nm not in OPAMP1 and nm not in OPAMP2 and nm not in OPAMP4):
            target = OPAMP4 if halves == 4 else (OPAMP2 if halves == 2 else OPAMP1)
            if nm not in target:
                register_opamp(nm, halves=halves); added.append(nm)
    return added

def register_opamps_from_spec(spec):
    """Parse `--opamp NAME[:1|2|4],...` into OPAMP1/OPAMP2/OPAMP4."""
    added = []
    for tok in (spec or '').split(','):
        tok = tok.strip()
        if not tok: continue
        nm, _, kind = tok.partition(':')
        k = kind.strip()
        if k not in ('', '1', '2', '4'):
            raise SystemExit(f'FAIL --opamp {tok}: expected NAME, NAME:1, NAME:2, or NAME:4')
        register_opamp(nm, halves=(int(k) if k else 1)); added.append(nm.strip().upper())
    return added

JUCE_TAG = '8.0.12'        # the JUCE release the kit builds with; .github/workflows/ci.yml JUCE_VERSION is the same (tests/test_doctor_env.py)
_HINTS = {   # tool -> (Windows, Linux/macOS): cách cài cho nhân viên không biết C++/dòng lệnh
    'python': ('python.org/downloads (tick "Add python.exe to PATH"), rồi `py -m pip install numpy scipy`', 'sudo apt-get install python3 python3-numpy python3-scipy (macOS: brew install python)'),
    'ngspice': ('`choco install ngspice` (hoặc ngspice.sourceforge.io; cần bản console ngspice_con.exe trên PATH)', 'sudo apt-get install ngspice (macOS: brew install ngspice)'),
    'g++': ('Visual Studio Build Tools (visualstudio.microsoft.com/downloads, mục Build Tools), chọn workload "Desktop development with C++"', 'sudo apt-get install g++ (macOS: xcode-select --install)'),
    'cmake': ('`choco install cmake` hoặc cmake.org/download (chọn "Add CMake to PATH")', 'sudo apt-get install cmake (macOS: brew install cmake)'),
    'juce': (f'git clone --depth 1 --branch {JUCE_TAG} https://github.com/juce-framework/JUCE.git C:\\JUCE (hoặc đặt biến JUCE_DIR)', f'git clone --depth 1 --branch {JUCE_TAG} https://github.com/juce-framework/JUCE.git ~/JUCE (hoặc đặt biến JUCE_DIR)'),
    'pluginval': ('tải pluginval_Windows.zip ở github.com/Tracktion/pluginval/releases, giải nén, thêm thư mục vào PATH', 'tải pluginval_Linux.zip (macOS: pluginval_macOS.zip) ở github.com/Tracktion/pluginval/releases, thêm vào PATH'),
    'digitizer': ('cài Node.js (nodejs.org), rồi git clone https://github.com/automeris-io/WebPlotDigitizer.git ~/WebPlotDigitizer, trong đó chạy `npm install` rồi `npx playwright install chromium` (hoặc đặt biến WPD_DIR); cách dùng: kit/TOOLS.md', 'cài Node.js, rồi git clone https://github.com/automeris-io/WebPlotDigitizer.git ~/WebPlotDigitizer, trong đó chạy `npm install` rồi `npx playwright install chromium` (hoặc đặt biến WPD_DIR); cách dùng: kit/TOOLS.md'),
}
def is_windows(): return os.name == 'nt' or bool(os.environ.get('GMK_PROBE_WINDOWS'))     # GMK_PROBE_WINDOWS: test hook (doctor uses it already)
def install_hint(tool): return _HINTS[tool][0 if is_windows() else 1]

def read_text(path):
    """Evidence/ledger text as str. Recognises the BOM of UTF-16 (PowerShell 5.1 `cmd > file`) and UTF-8 (old Notepad) and decodes it, so a UTF-16 `=> FAIL` is not read as garbage (= no verdict);
    BOM-less UTF-16LE (ASCII text: every odd byte NUL) too. Else UTF-8 (errors replaced). CRLF/CR -> LF like open() in text mode."""
    with open(path, 'rb') as fh: b = fh.read()
    if b[:2] in (b'\xff\xfe', b'\xfe\xff'): t = b.decode('utf-16', 'replace')
    elif b[:3] == b'\xef\xbb\xbf': t = b[3:].decode('utf-8', 'replace')
    elif len(b) >= 4 and b[1:2] == b'\x00' and b[0:1] != b'\x00' and b[3:4] == b'\x00': t = b.decode('utf-16-le', 'replace')
    else: t = b.decode('utf-8', 'replace')
    return t.replace('\r\n', '\n').replace('\r', '\n')

def sha(path, n=64): return check_sync.sha_file(path, n)   # text hashed CRLF->LF (see check_sync.sha_file); binary raw
def ngspice_bin(): return shutil.which('ngspice_con') or shutil.which('ngspice')

def setpos(sets, ref, used):
    """--set lookup shared by ac / spice / dk: exact ref, gang (P3 -> P3A, P3B), or glob (SW4?30). None = not set."""
    for k in sets:
        if k == ref or (k == ref[:-1] and ref[-1].isalpha() and len(ref) > 2 and ref[-2].isdigit()) or (any(ch in k for ch in '*?[') and fnmatch.fnmatchcase(ref, k)):
            used.add(k); return sets[k]
    return None

_TRIM_SAID = set()
def trim_warn(rows, sets):
    """stderr, once each: a trimmer that nobody set stands at 0.5, which is no factory setting (1176 R86: 0.60 % distortion at 0.5, 0.09 % where the procedure puts it)."""
    for ref, (typ, val, _) in sorted(rows.items()):
        if typ.upper() == 'TRIMMER' and '@' not in val and setpos(sets, ref, set()) is None and ref not in _TRIM_SAID:
            _TRIM_SAID.add(ref); print(f'WARN trimmer {ref} {val} has no position: 0.5 is used. Set it as the maker does: `dk op --solve {ref}:NODE=V` for a printed voltage, or --set {ref}=x at the least THD, then lock it in the netlist ({val}@<ohm>)', file=sys.stderr)

def xfmr_params(ref, val, fx, notes):
    """One transformer model for ac --map, spice and dk: L winding = REF_LM*(turns/a)^2, DCR per side, K every pair, REF_C across each S winding (0 = none)."""
    m = re.fullmatch(r'(\d*\.?\d+):(\d*\.?\d+)', val)
    if not m:
        raise ValueError(f'{ref}: invalid transformer ratio {val!r} (expected a:b)')
    a, b = float(m.group(1)), float(m.group(2))
    lm = fx.get(f'{ref}_LM')
    if lm is None: lm = 10.0; notes.append(f'{ref}_LM missing: 10 H PLACEHOLDER')
    return a, b, lm, fx.get(f'{ref}_K', 0.99999), fx.get(f'{ref}_DCR_P', 1e-3), fx.get(f'{ref}_DCR_S', 1e-3), fx.get(f'{ref}_C', 0.0)

# ---------------------------------------------------------------- ac (MNA)
REG_VREF = 1.25                                          # LM317/LM1086 reference between OUT and ADJ (datasheet nominal)

# ---------------------------------------------------------------- check (done gate)
_MD_FENCE = re.compile(r'([ \t]*(?:(?:[-*+]|\d{1,9}[.)])[ \t]+)*)(`{3,}(?=[^`]*$)|~{3,})')
_MD_SPAN = re.compile(r'(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)|<!--')      # leftmost of: inline code (a `<!--` in it is text), start of a comment
_MD_BREAK = re.compile(r' {0,3}(?:#{1,6}(?:\s|$)|([-*_])(?:\s*\1){2,}\s*$)')
def _indent(l): return len(re.match(r'[ \t]*', l).group().expandtabs(4))

def md_visible(text, code=False, mark=''): return _md_scan(text, code, mark)[0]
def md_open(text): return _md_scan(text)[1]         # line where a fence or comment starts that hides the rest of the file, else None

def _md_scan(text, code=False, mark=''):
    """-> (visible text, line number or None). The ledger as its reader sees it: HTML comments, ``` and ~~~ fences and 4-space code blocks (after a blank line, heading or hidden line) become empty lines. A comment or fence that is never closed, or whose end
    Markdown readers do not agree on, hides the rest of the file (fail closed). A line that begins inside a comment is hidden whole. code=True keeps the 4-space blocks; mark = text left in place of a comment (then such a line is kept)."""
    out, fence, com, blank, at = [], None, False, True, 0       # fence = (char, length, indent of its text); '' as char: never closes
    for n, l in enumerate((text or '').split('\n'), 1):
        ind = _indent(l)
        if fence:
            m = re.fullmatch(r'[ \t]*(`{3,}|~{3,})[ \t]*', l)
            if l.strip() and ind < fence[2]: fence = ('', 0, 0)    # text left of an indented fence: whether that ended it depends on the list around it, so the rest stays hidden
            elif m and m[1][0] == fence[0] and len(m[1]) >= fence[1] and ind <= fence[2] + 3: fence = None if ind < 4 or fence[2] >= 4 else ('', 0, 0)
            out.append(''); blank = True; continue
        m = _MD_FENCE.match(l)
        if m and not com: at = n; fence = (m[2][0], len(m[2]), len(m[1].expandtabs(4))); out.append(''); blank = True; continue
        lead, buf = com or l.lstrip().startswith('<!--'), mark if com else ''
        while True:
            if com:
                i = l.find('-->')
                if i < 0: break
                l = l[i + 3:]; com = False
            m = next((x for x in _MD_SPAN.finditer(l) if x.group() == '<!--'), None)
            if not m: buf += l; break
            whole = ind < 4 and not (buf + l[:m.start()]).strip(); buf += l[:m.start()] + mark; l = l[m.end():]; at = n; com = True
            if re.match('-?>', l) or not whole and '-->' not in l: fence = ('', 0, 0); com = False; break      # `<!-->`, or opened inside a line and not closed on it: a comment for some readers, plain text for others
        if lead and not mark or not buf.strip() or not code and blank and _indent(buf) >= 4: out.append(''); blank = True; continue
        out.append(buf); blank = bool(_MD_BREAK.match(buf))
    return '\n'.join(out), at if fence or com else None

_NO_PAGE = set('p pp pg page pages trang tr sheet none null nil na nan no not unknown unk known sure see todo tbd tba tbc fixme x xx xxx n không có chưa rõ biết thiếu'.split())
def page_ok(page):
    """A page/coordinate somebody can open. `?`, `-`, none, unknown, N/A, TODO, `<p>`, 0, `p.?` ... are placeholders. One rule for the schematic, VERIFIED models and `sources add --drawing`."""
    s = (page or '').strip().lower()
    if '?' in s or re.search(r'<[^>]*>', s) or re.fullmatch(r'n\W?a\W?', s): return False
    if re.fullmatch(r'(?:p|pp|pg|pages?|trang|tr|sheet)\W*x|sheet\W*n', s): return True       # page ten in roman numbers, sheets named X and N; `x` alone and `p.N` are placeholders
    return any(t not in _NO_PAGE and t.strip('0') for t in re.findall(r'[^\W_]+', s))

def section(text, title):
    m = re.search(rf'^## {re.escape(title)}\s*$(.*?)(?=^## |\Z)', text, flags=re.M | re.S)
    return m.group(1) if m else None

def find_ledger(root, given):
    """-> (path, error). --decisions FILE, else the only DECISIONS*.md in root, else the only one in root/docs."""
    if given:
        for c in (os.path.join(root, given), given):
            if os.path.isfile(c): return c, None
        return None, 'FAIL not found: ' + given
    if not os.path.isdir(root): return None, f'FAIL --root {root}: not a directory (give the project folder that holds DECISIONS.md)'
    found = sorted(os.path.join(root, f) for f in os.listdir(root) if re.fullmatch(r'DECISIONS.*\.md', f))
    dd = os.path.join(root, 'docs')                   # 0.15.3: a Project that keeps its ledger in docs/ (no ledger in root)
    if not found and os.path.isdir(dd):
        found = sorted(os.path.join(dd, f) for f in os.listdir(dd) if re.fullmatch(r'DECISIONS.*\.md', f))
    if len(found) == 1: return found[0], None
    return None, ('FAIL no DECISIONS*.md in ' + root) if not found else \
        'FAIL several ledgers (' + ', '.join(os.path.basename(f) for f in found) + '): pass --decisions FILE'

def net_rows(text):
    """Rows of '## Netlist (nguồn duy nhất)': dicts name, file (cell ending .net), sha (8 hex), line."""
    out = []
    for l in (section(text, 'Netlist (nguồn duy nhất)') or '').splitlines():
        if not l.startswith('|'): continue
        c = [x.strip().strip('`') for x in l.strip().strip('|').split('|')]
        h = next((x for x in c if re.fullmatch(r'[0-9a-f]{8}', x)), None)
        if h: out.append({'name': c[0], 'file': next((x for x in c if x.endswith('.net')), None), 'sha': h, 'line': l})
    return out

def last_block(text):
    b = section(text, 'Block') or ''
    i = b.rfind('\n### ')
    return b[i:] if i >= 0 else ''

def load_manifest(path, root):
    """Parse sources/manifest.tsv -> (entries_dict, errors_list). entry['err'] = what is wrong with that row, else None."""
    entries, errs, shas = {}, [], []
    if not os.path.exists(path):
        return entries, [f'manifest {os.path.relpath(path, root)} missing']
    try:
        with open(path, encoding='utf8') as fh: lines = fh.readlines()
    except (UnicodeDecodeError, OSError) as e:
        return entries, [f'manifest {os.path.relpath(path, root)} not readable UTF-8 text ({type(e).__name__}); re-save it as UTF-8 TSV']
    for ln, raw in enumerate(lines, 1):
        l = raw.rstrip('\n')
        if not l.strip() or l.lstrip().startswith('#'): continue
        c = l.split('\t')
        if len(c) < 7:
            errs.append(f'line {ln}: expected 7 tab-separated columns (id, kind, target, date, sha256, page, note)'); continue
        sid, kind, target, dt, h, page, note = [x.strip() for x in c[:7]]
        if kind not in ('file', 'drawing', 'url', 'excerpt'):   # excerpt = search-engine excerpt / retelling (`sources add --excerpt`): a file on disk, but not an opened document; drawing = an opened file that shows the wiring (`--drawing`)
            errs.append(f'{sid}: kind "{kind}" must be file, drawing, url or excerpt'); continue
        err = f'{sid}: two rows with this id in the manifest, keep one' if sid in entries else None
        if kind != 'url':
            fp = os.path.join(root, target.replace('\\', '/'))
            real = sha(fp) if os.path.isfile(fp) else None
            if not real: err = f'{sid}: file {target} missing'
            elif h == '-' or len(h) < 8 or real[:len(h)] != h.lower(): err = err or f'{sid}: sha256 mismatch on {target}'
            if real: shas.append((real, kind, sid))
        if err: errs.append(err)
        entries[sid] = dict(kind=kind, target=target, date=dt, sha=h, page=page, note=note, err=err)
    exc = {r: i for r, k, i in shas if k == 'excerpt'}
    for r, k, i in shas:
        if k != 'excerpt' and r in exc and exc[r] != i:
            entries[i]['err'] = f'{i}: kind={k}, but {exc[r]} records the same file as an excerpt'; errs.append(entries[i]['err'])
    return entries, errs

# ---------------------------------------------------------------- Gate config + DSP stamp (0.14.1 / việc 1)
OPENED = ('file', 'drawing')     # manifest kinds that are a document somebody opened

def tool_cmd(root, tool):
    """`python3 -I <path of this kit's tool>`, as it runs from the folder of the project"""
    p = os.path.join(HERE, tool); root = os.path.abspath(root)
    p = os.path.relpath(p, root) if os.path.splitdrive(root)[0] == os.path.splitdrive(p)[0] else p
    return 'python3 -I ' + shlex.quote(p.replace(os.sep, '/'))

def project_files(root, pat, skip=('superseded',)):
    """Every file or folder under root whose name fits pat, sorted; what lies in a folder of the project named in skip is left out. Neither `[v2]` in the path of the project nor the name of a parent folder changes the answer."""
    return [f for f in sorted(glob.glob(os.path.join(glob.escape(root), '**', pat), recursive=True)) if not set(skip) & set(os.path.relpath(f, root).replace('\\', '/').split('/'))]

def gate_cfg(text):
    """`## Gate` bullets `- key: v1 v2 ...` -> {key: [v1, v2, ...]} (backticks, <placeholders> and ` (comment)` stripped). Text the reader does not see (md_visible) is no Gate line. `schematic:` = schematic_gate."""
    cfg = {}
    for l in (section(md_visible(text), 'Gate') or '').splitlines():
        m = re.match(r'\s*[-*]?\s*(\w+):\s*(.*)', l)
        # 0.15.2: a repeated key (two `- targets:` lines) extends the list; it used to silently drop all but the last line
        if not m: continue
        v = re.sub(r'<[^>]*>', '', m.group(2))
        if m.group(1).endswith('_args') and '"' in v:      # `--allow "RLY1:DPDT=Relay DPDT 24V"`: a value with spaces stands in double quotes
            lex = shlex.shlex(v, posix=True); lex.whitespace_split = True; lex.quotes = '"'; lex.commenters = lex.escape = ''
            try: words = [p.strip('`') for p in lex]
            except ValueError: words = None
            if words is not None: cfg.setdefault(m.group(1), []).extend(words); continue
        cfg.setdefault(m.group(1), []).extend(p.strip('`') for p in re.sub(r'\s\(.*$', '', v).split())
    return cfg

_BULLET = r'(?:[-*+]|\d{1,9}[.)])[ \t]+'
_SCH_LINE = re.compile(rf'[ \t]*(?:{_BULLET}|[-*])?[*_`~]*schematics?(?![A-Za-z0-9]|_[A-Za-z0-9])[\s*_`~]*:?[\s*_`~]*(.*)', re.I)
_NEW_LINE = re.compile(rf'[ \t]*(?:{_BULLET}|#|\||>|(?!NONE\b)\w+[ \t]*:)', re.I)
_COMMENT = ' <!-- --> '

def schematic_values(text):
    """[(value, the line(s) as written)] of every `schematic:` line of the Gate, with the lines that belong to it (wrapped, indented under it). Nothing is dropped: brackets and comments stay, so a guess written there is seen."""
    vals = []; add = lambda v, l: vals.append((v, ' '.join(l.split())))
    for sec in re.findall(r'^## Gate\s*$(.*?)(?=^## |\Z)', md_visible(text, code=True, mark=_COMMENT), re.M | re.S):
        base, gap = None, True
        for l in sec.split('\n'):
            if not l.replace(_COMMENT.strip(), '').strip(): gap = gap or not l.strip(); continue
            ind = _indent(l); m = _SCH_LINE.match(l)
            if base is not None and (ind > base or not gap and not m and not _NEW_LINE.match(l)): vals[-1] = (vals[-1][0] + ' ' + l.strip(), vals[-1][1] + ' / ' + ' '.join(l.split()))
            elif m and ind < 4: add(m.group(1).strip(), l); base = ind
            elif m and (not gap or re.search(r'\bNONE\b', l, re.I)): add('(line indented 4 spaces or more) ' + m.group(1).strip(), l); base = ind
            else: base = None
            gap = False
    return vals

def drawing_err(root, target, text=''):
    """Why this file cannot be the drawing the wiring was read from, else None: it is empty, not under sources/, or a file the project or the kit wrote itself (netlist, ledger, model library ...). text = DECISIONS.md."""
    fp = os.path.join(root, target.replace('\\', '/')); src = os.path.realpath(os.path.join(root, 'sources')); real = os.path.realpath(fp)
    if not real.startswith(src + os.sep): return f'{target} is outside sources/: copy the drawing you opened into sources/'
    if os.path.dirname(real) == src and os.path.basename(real).lower() in ('manifest.tsv', 'search_log.tsv', 'search_plan.tsv', 'fetch_ledger.tsv'): return f'{target} is a ledger of the kit, not a drawing'
    with open(fp, 'rb') as fh: raw = fh.read()
    if not raw.strip(b'\0\xef\xbb\xbf\xff\xfe \t\r\n'): return f'{target} is empty'
    h = sha(fp); rows = net_rows(text)
    if any(h.startswith(r['sha']) for r in rows): return f'{target} is a netlist of this project, not the drawing it was read from'
    own = [f for pat in ('*', 'docs/*.md', 'netlist/*', 'spice/*') for f in glob.glob(os.path.join(glob.escape(root), pat)) if f.lower().endswith(('.md', '.net', '.cir', '.lib', '.tsv', '.map'))]      # text the project writes; a scan kept beside the netlist is no such file
    own += [os.path.join(root, f) for f in [r['file'] for r in rows] + [v for k in ('netlist', 'map', 'lib', 'targets') for v in gate_cfg(text).get(k) or []] if f]
    parts = lambda f: {' '.join(l.split()) for l in read_text(f).splitlines() if l.strip() and l.lstrip()[0] not in '#*;'}
    mine = parts(fp) if len(raw) < 2_000_000 else set()
    for f in sorted({os.path.realpath(f) for f in own if os.path.isfile(f)}):
        if sha(f) == h or f.endswith('.net') and mine and parts(f) and parts(f) <= mine: return f'{target} holds {os.path.relpath(f, os.path.realpath(root)).replace(os.sep, "/")}, which the project wrote itself: not the drawing the netlist was read from'
    man = os.path.join(KIT, 'MANIFEST')
    if os.path.isfile(man) and h in read_text(man): return f'{target} is a file of the kit, not a drawing'
    return None

def schematic_gate(text, manifest, root):
    """Gate `- schematic: <id>[, <id> ...]` = the drawing(s) the wiring was read from (manifest kind=drawing, `sources add --drawing`), or `NONE <reason>` = wiring GUESSED. text = DECISIONS.md.
    Only ids may stand on the line; NONE anywhere on it, brackets included, = guessed. -> ('ok', what was read) | ('guessed', reason) | ('bad', what to fix)."""
    hid = md_open(text)
    if hid: return 'bad', f'DECISIONS line {hid}: a code fence or `<!--` comment starts here and does not clearly end, so everything after it is ignored: close it at the same indent, or delete it'
    said = dict(x for x in schematic_values(text) if x[0]); vals = list(said); filled = [v for v in vals if not re.fullmatch(r'<[^<>]*>', v)]
    for v in filled:
        m = re.search(r'(?<![\w.-])NONE(?![\w-])', v, re.I)
        if not m: continue
        why = re.sub(r'^[\W_]+', '', re.sub(r'<[^<>]*>', '', v[m.end():])).rstrip()
        if not re.search(r'[(\[<]', why): why = why.rstrip(')]>* ')
        return ('guessed', why) if why else ('bad', 'schematic NONE needs a reason after it: `- schematic: NONE <reason>`')
    if not filled:
        return 'bad', ('no drawing named in Gate: add the line `- schematic: <id>[, <id> ...]` under `## Gate`, <id> = the drawing(s) the wiring was read from in sources/manifest.tsv '
                       '(`gmk.py sources add <id> <file> --page <N> --drawing`); no drawing could be opened: `- schematic: NONE <reason>` (work goes on, --release refuses)')
    bad, ok, junk = [], [], []; at = '' if root in ('.', '') else ' --root ' + shlex.quote(root)
    if len(filled) < len(vals): bad.append('a second `schematic:` line is still an unfilled `<...>`: fill it or delete it')
    for t in dict.fromkeys(x.strip('`') for v in filled for x in re.split(r'[,;\s]+', v)):
        e = manifest.get(t)
        if not t: continue
        if not e and not re.fullmatch(r'[\w.-]+', t): junk.append(t)
        elif not e: bad.append(f'{t}: not in sources/manifest.tsv')
        elif e['kind'] not in OPENED: bad.append(f'{t}: kind={e["kind"]} is not an opened drawing: open it, then `gmk.py sources add {shlex.quote(t)} <file> --page <N> --drawing{at}`')
        elif e['err']: bad.append(e['err'])
        elif e['kind'] == 'file':
            pg = shlex.quote(e['page']) if page_ok(e['page']) else '<N>'
            bad.append(f'{t}: kind=file, nobody said that it shows the wiring. If it does: `gmk.py sources add {shlex.quote(t)} {shlex.quote(e["target"])} --page {pg} --drawing{at}`')
        elif not page_ok(e['page']): bad.append(f'{t}: no page in the manifest (page {e["page"]!r})')
        else:
            de = drawing_err(root, e['target'], text)
            bad.append(f'{t}: {de}') if de else ok.append(f'{t} {e["target"]} {e["page"]}')
    if junk: bad.append(f'text that is no id: {" ".join(junk)} (only ids stand on this line; part of the wiring guessed: `- schematic: NONE <reason>`)')
    odd = [said[v] for v in filled if any(x.strip('`') not in manifest for x in re.split(r'[,;\s]+', v) if x.strip('`'))]
    if odd: bad.append('read from the Gate line ' + ', '.join(f'"{l[:160]}"' for l in odd) + ' (a remark goes on a `- note: ...` line of its own)')
    return ('bad', '; '.join(bad)) if bad else ('ok', ' | '.join(ok))

def dsp_stamp(root, cfg):
    """sha256 (8) of every file the shipped DSP is built from: Gate `dsp_src:` (globs ok) + `lib:` (models.lib).
    -> ({relpath: sha8} or None, [errors]). None = Gate has no `dsp_src:`."""
    pats = list(cfg.get('dsp_src') or [])
    if not pats: return None, ['no dsp_src: in Gate']
    files, errs = {}, []
    for pat in pats + list(cfg.get('lib') or []):
        hits = []
        for h in sorted(glob.glob(os.path.join(glob.escape(root), pat), recursive=True)):
            if os.path.isfile(h): hits.append(h)
            elif os.path.isdir(h):   # `source/*` also stamps files in sub-folders (a change there must make evidence STALE)
                for dp, dn, fn in os.walk(h):
                    dn[:] = sorted(d for d in dn if d not in ('__pycache__', '.gmk_bak'))
                    hits.extend(os.path.join(dp, f) for f in sorted(fn) if not f.endswith(('.pyc', '.pyo')))
        hits = sorted(set(h for h in hits if '.bak-' not in os.path.basename(h)))     # 0.16.14: dk bridge keeps replaced base files as *.bak-<sha>
        if not hits: errs.append(f'{pat}: matches no file'); continue
        for h in hits:
            rel = os.path.relpath(h, root).replace(os.sep, '/')
            try:
                files[rel] = sha(h, 8)
            except OSError as e:
                errs.append(f'{rel}: unreadable ({e})')
    return files, errs

def manifest_scan():
    """Files that kit/MANIFEST must list: VERSION, models/, templates/, tools/ (same rule as `manifest --update`)."""
    out = set()
    for root_d, dirs, files in os.walk(KIT):
        dirs[:] = sorted(d for d in dirs if d not in ('__pycache__', '.pytest_cache', 'tests'))
        for fn in sorted(files):
            if fn == 'MANIFEST' or fn.endswith(('.pyc', '.pyo')): continue
            rel = os.path.relpath(os.path.join(root_d, fn), KIT).replace(os.sep, '/')
            if rel == 'VERSION' or rel.startswith(('models/', 'templates/', 'tools/')): out.add(rel)
    return out

STAMP_PREFIX = '# dsp sha256 '

def dsp_stamp_line(root='.', decisions=None):
    """The evidence header line the tools write: `# dsp sha256 <file>=<8hex> ...`, or a `# dsp stamp: none (<why>)` line
    (a release then FAILs on it). Computed from the Gate of the ledger found in `root`."""
    dec, err = find_ledger(root, decisions)
    if err: return f'# dsp stamp: none ({err})'
    try:
        with open(dec, encoding='utf8') as fh: files, errs = dsp_stamp(root, gate_cfg(fh.read()))
    except (OSError, UnicodeDecodeError) as e:
        return f'# dsp stamp: none (cannot read {os.path.basename(dec)}: {e})'
    if files is None or errs: return f'# dsp stamp: none ({"; ".join(errs)})'
    if any(' ' in f for f in files): return '# dsp stamp: none (a DSP file name holds a space)'
    return STAMP_PREFIX + ' '.join(f'{f}={h}' for f, h in sorted(files.items()))

def parse_dsp_stamp(body):
    """-> {relpath: sha8} from the `# dsp sha256 ...` line(s) of an evidence file, or None. Several lines (evidence glued from
    several runs) must all agree: a file listed with two different sha = a mix of source versions -> returned as 'MIXED'."""
    out, found = {}, False
    for l in body.splitlines():
        if l.startswith(STAMP_PREFIX):
            found = True
            for t in l[len(STAMP_PREFIX):].split():
                if '=' in t:
                    f, h = t.rsplit('=', 1)
                    out[f] = h if out.get(f, h) == h else 'MIXED'
    return out if found else None

SEAL_PREFIX = '# seal sha256 '

def seal(text):
    """text + a last line with the sha256 of all lines above it. It ties the `# dsp sha256` stamp to the figures (#131: a script changed the stamp and kept the old figures).
    It catches an edit, not a forger who computes the line again: for that, `freeze` measures again."""
    import hashlib
    body = '\n'.join(text.splitlines())
    return f'{body}\n{SEAL_PREFIX}{hashlib.sha256(body.encode()).hexdigest()[:16]}\n'

def seal_ok(text):
    """-> None (no seal line), True, or False (a line was changed, or added after the seal). Line ends do not count."""
    ls = text.rstrip().splitlines()
    if not any(l.startswith(SEAL_PREFIX) for l in ls): return None
    return seal('\n'.join(ls[:-1])).splitlines()[-1] == ls[-1]

# ---------------------------------------------------------------- VERIFIED <=> curve-check evidence (0.14.1 / việc 2)
CURVE_TYPES = {'D', 'NPN', 'PNP', 'NJF', 'PJF', 'TRIODE', 'PENTODE', 'OPTO', 'VCA', 'OTA', 'NMOS', 'PMOS', 'OPAMP'}   # .model types `curve-check` can verify against a datasheet table

def lib_cards(path):
    """-> {NAME: (type, definition text)} for every .model in a SPICE library (continuation lines `+` joined, whitespace folded)."""
    out, cur = {}, None
    with open(path, encoding='utf8', errors='replace') as _f:
        for raw in _f:
            l = raw.strip()
            if l.startswith('+') and cur: out[cur][1] += ' ' + l[1:].strip(); continue
            cur = None
            f = l.replace('(', ' ').replace(')', ' ').split()
            if len(f) >= 3 and f[0].lower() == '.model':
                cur = f[1].upper(); out[cur] = [f[2].upper(), ' '.join(f[1:])]
    return {k: (v[0], ' '.join(v[1].split()).lower()) for k, v in out.items()}

def card_sha(path, name):
    """sha256 (8) of one model's numbers (not its `* gmk:` tag: UNVERIFIED -> VERIFIED must not change it)."""
    import hashlib
    c = lib_cards(path).get(name.upper())
    return hashlib.sha256(c[1].encode()).hexdigest()[:8] if c else None

def curve_evidence_err(root, libp, name):
    """None when evidence/curve_<NAME>.txt (written by `gmk.py curve-check`) matches the current card + CSV, method=table,
    and numeric max/median error % is finite and <= 10.0%; else why not."""
    ep = os.path.join(root, 'evidence', f'curve_{name.upper()}.txt')
    if not os.path.isfile(ep): return f'{name}: VERIFIED but no evidence/curve_{name.upper()}.txt (run gmk.py curve-check; plot-read data stays UNVERIFIED)'
    body = read_text(ep)
    m = re.search(r'^# curve-check (\S+) card sha256 ([0-9a-f]{8}) csv (\S+) sha256 ([0-9a-f]{8}) method (\S+)', body, re.M)
    if not m or m.group(1).upper() != name.upper() or not re.search(r'^=> PASS(?: \(.*\))?\s*$', body, re.M): return f'{name}: curve evidence unreadable or not PASS'
    if m.group(2) != card_sha(libp, name): return f'{name}: STALE curve evidence (model card changed since curve-check)'
    if re.search(r'^# dropped .*--ia-min', body, re.M): return f'{name}: readings were left out with --ia-min (fine for a fit, not for VERIFIED: run curve-check on the whole table)'
    if re.search(r'^# covers R\(I\) at rest only', body, re.M): return f'{name}: curve-check of an OPTO covers R(I) at rest only, not its times and LED: the card stays UNVERIFIED'
    cp = os.path.join(root, m.group(3))
    if not os.path.isfile(cp) or sha(cp, 8) != m.group(4): return f'{name}: STALE curve evidence (CSV {m.group(3)} missing or changed)'
    km_ = re.search(r'^# kind (\w+)', body, re.M); ty_ = lib_cards(libp).get(name.upper(), ('',))[0]
    want_ = {
        'TRIODE': {'triode'}, 'PENTODE': {'pentode'}, 'D': {'diode', 'zener'},
        'NPN': {'bjt'}, 'PNP': {'bjt'}, 'NJF': {'jfet'}, 'PJF': {'jfet'},
        'OPTO': {'opto'}, 'VCA': {'vca'}, 'OTA': {'ota'},
        'NMOS': {'mosfet', 'nmos'}, 'PMOS': {'mosfet', 'pmos'}, 'OPAMP': {'opamp'},
    }.get(ty_)
    if km_ and want_ and km_.group(1) not in want_: return f'{name}: curve evidence kind={km_.group(1)} does not fit a {ty_} model (expected {"/".join(sorted(want_))})'
    if m.group(5) != 'table': return f'{name}: curve data method={m.group(5)} (only `# ... method=table` data may give VERIFIED)'
    # F3 numeric re-validation: parse max_rel_err / median_rel_err and verify finite and <= 10.0%
    err_matches = re.findall(r'\b(max_rel_err|median_rel_err)\s*=\s*([^\s%|]+)%?', body, re.I)
    if not err_matches:
        return f'{name}: curve evidence missing numeric max_rel_err/median_rel_err %'
    for lbl, raw_v in err_matches:
        try:
            v = float(raw_v)
        except ValueError:
            return f'{name}: curve evidence non-numeric {lbl}={raw_v!r}'
        if not math.isfinite(v) or v < 0.0 or v > 10.0:
            return f'{name}: curve evidence {lbl}={v:g}% exceeds 10.0% threshold'
    return None

# ---------------------------------------------------------------- last-block value table vs locked netlist (0.16.31 / M2 P3)
_SI = {'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'm': 1e-3, 'k': 1e3, 'M': 1e6, 'G': 1e9, 'R': 1.0}

def si_value(tok):
    """'680p' '2k8' '1M6' '4R7' '15' -> float; None when not a plain component value (10kA, SPDT, TL072 ...: never compared)."""
    m = re.fullmatch(r'(\d+(?:\.\d+)?)([pnumkMGR])?(\d+)?', (tok or '').strip().strip('`'), re.ASCII)
    if not m or (m.group(3) and not m.group(2)): return None
    return float(m.group(1) + ('.' + m.group(3) if m.group(3) else '')) * _SI.get(m.group(2), 1.0)

def block_value_conflicts(text, blk, netp, boards, dec_name='DECISIONS.md'):
    """Value tables of the last Block (header `| Ref | ... |` with a `Cũ → mới` column, or `Giá trị`/`Value`) vs the locked netlist:
    a ref in both with different numeric values -> 'REF: block X (DECISIONS:line) != netlist Y (net:line)'. A table that is not
    recognised, a ref/value that does not parse: not compared (never a FAIL)."""
    import audit_netlist
    if not blk or not os.path.isfile(netp): return []
    rows, _e = audit_netlist.read(netp)
    vals = {}
    for (b_, r_), (_t, v_, _p) in rows.items():
        if boards and b_ not in boards: continue
        x = si_value(str(v_))
        if x is not None: vals.setdefault(r_, []).append((str(v_), x))
    nlines = read_text(netp).splitlines()
    def nline(ref): return next((i for i, l in enumerate(nlines, 1) if re.match(re.escape(ref) + r'\s', l)), 0)
    base = text[:text.find(blk)].count('\n') + 1 if blk in text else 1
    out, col = [], None
    for i, l in enumerate(blk.splitlines()):
        if not l.startswith('|'): col = None; continue
        c = [x.strip() for x in l.strip().strip('|').split('|')]
        if col is None:
            lc = [x.strip('` ').lower() for x in c]
            if lc and lc[0] in ('ref', 'refs', 'ref.', 'linh kiện', 'part'):
                k = next((j for j, x in enumerate(lc) if '→' in x or x in ('giá trị', 'value', 'val')), None)
                col = (k, '→' in lc[k]) if k is not None else False
            else: col = False
            continue
        if col is False or set(l) <= set('|-: '): continue
        ref = c[0].strip('` ')
        if col[0] >= len(c) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', ref) or ref not in vals: continue
        cell = c[col[0]]
        new = cell.rsplit('→', 1)[1] if col[1] and '→' in cell else (None if col[1] else cell)
        x = si_value((new or '').strip().strip('`'))
        if x is None: continue
        if not any(abs(x - y) <= 1e-6 * max(abs(x), abs(y), 1e-30) for _s, y in vals[ref]):
            out.append(f'{ref}: block says {new.strip().strip(chr(96))} ({dec_name}:{base + i}) but locked netlist has {"/".join(s for s, _y in vals[ref])} ({os.path.basename(netp)}:{nline(ref)})')
    return out

def csv_method(path):
    """`method=` of the CSV's `# src=<id> page=<p> method=table|plot` header; 'missing' when absent."""
    with open(path, encoding='utf-8-sig', errors='replace') as _f:
        for l in _f:
            if not l.startswith('#'): break
            m = re.search(r'\bmethod=(\w+)', l)
            if m: return m.group(1).lower()
    return 'missing'


BY_EYE = {'eye', 'hand', 'manual', 'visual', 'mat', 'llm', 'vision', 'unknown'}

def digitizer_error(path):
    """None, or why a CSV read off a graph is refused: `method=plot` must name the digitizer (`tool=`), and reading by eye is not one.
    Measured on JJ E88CC p.2: by eye up to 18.8 % off the PDF's own vector lines, WebPlotDigitizer 1.34 %."""
    m_ = csv_method(path)
    if m_ not in ('plot', 'eye'): return None
    head = ' '.join(l for l in read_text(path).splitlines()[:20] if l.startswith('#'))
    m = re.search(r'\btool=([\w.+-]+)', head); tool = m.group(1) if m else ''
    if m_ == 'plot' and tool and tool.lower() not in BY_EYE: return None
    curves = os.path.join(KIT, 'models', 'curves')            # the kit's own library predates the rule and stays UNVERIFIED (method=plot)
    if os.path.dirname(os.path.abspath(path)) == os.path.abspath(curves): return None
    return (f'{path}: method={m_} ' + (f'tool={tool}' if tool else 'without tool=') + ': points from a graph need a digitizer, not the eye. '
            'Run one (kit/TOOLS.md), then write `# src=<id> page=<p> method=plot tool=<name>`')


def rel_or_abs(path, start):
    """os.path.relpath, but a path on another Windows drive stays absolute (relpath raises ValueError: project on D:, temp folder on C:)."""
    try: return os.path.relpath(os.path.abspath(path), os.path.abspath(start))
    except ValueError: return os.path.abspath(path)


def build_cpp(src, out, include=(), warn=False, opt='-O2', defs=()):
    """0.16.18: compile one C++17 file with the compiler this computer has. Linux/macOS: g++, then clang++. Windows: Visual Studio first (found without a
    Developer prompt, same code as dsp/tools/compiler.py), then clang++/g++. -> (rc or None when no compiler, log, label)."""
    cc, env = shutil.which('g++') or shutil.which('clang++'), None
    if os.name == 'nt':
        import importlib.util
        cp = os.path.join(resolve_vdl_base(), 'tools', 'compiler.py')
        if os.path.isfile(cp):
            spec = importlib.util.spec_from_file_location('vdl_cc_kit', cp); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            try: cc, env = mod.toolchain()
            except (RuntimeError, subprocess.CalledProcessError): pass
    if not cc: return None, 'no C++ compiler (Windows: Visual Studio with the C++ workload; Linux: g++)', '-'
    if os.path.splitext(os.path.basename(cc))[0].lower() == 'cl':
        msvc_opt = {'-O0': '/Od', '-O1': '/O1', '-O2': '/O2', '-O3': '/O2', '-Os': '/O2'}.get(opt, '/O2')
        fl = ['/nologo', msvc_opt, '/std:c++17', '/EHsc', '/utf-8', '/DNOMINMAX', '/D_CRT_SECURE_NO_WARNINGS'] + (['/W3', '/WX'] if warn else [])
        cmd = [cc, *fl, *['/D' + x for x in defs], *['/I' + str(p) for p in include], src, '/Fo:' + out + '.obj', '/Fe:' + out]
    else:
        fl = ['-std=c++17', opt] + (['-Wall', '-Wextra', '-Werror'] if warn else [])
        cmd = [cc, *fl, *['-D' + x for x in defs], *[f'-I{p}' for p in include], src, '-o', out]
    label = f'{os.path.basename(cc)} {" ".join(fl)}'
    from gmk import cache as _gmk_cache
    cc_id = f'{_gmk_cache.tool_id(cc, env=env)}|{" ".join(fl)}' if _gmk_cache.enabled() else ''
    ckey = _gmk_cache.cpp_build_key(cc_id, fl, defs, src, include) if _gmk_cache.enabled() else None
    out_exe = out + ('.exe' if os.name == 'nt' and not out.lower().endswith('.exe') else '')
    if ckey:
        hit = _gmk_cache.get_dir('cpp', ckey, required=('bin', 'log.txt'))
        if hit:
            bin_p = os.path.join(hit, 'bin')
            log_p = os.path.join(hit, 'log.txt')
            if os.path.isfile(bin_p) and os.path.isfile(log_p):
                try:
                    shutil.copyfile(bin_p, out_exe)
                    os.utime(out_exe, None)
                    if os.name != 'nt':
                        os.chmod(out_exe, 0o755)
                    with open(log_p, 'r', encoding='utf-8', errors='replace') as _fh:
                        return 0, _fh.read(), label
                except OSError:
                    pass
    r = run_cmd(cmd, default_timeout=180.0, **({'env': env} if env else {}))
    log = (r.stdout or '') + (r.stderr or '')
    if ckey and r.returncode == 0 and os.path.isfile(out_exe):
        _gmk_cache.put_dir('cpp', ckey, {'bin': out_exe, 'log.txt': log.encode('utf-8', errors='replace')})
    return r.returncode, log, label


def is_partitioned_header(path):
    """True when `path` is a generated partitioned DK header (`gmk dk partition`)."""
    if not path or not os.path.isfile(path):
        return False
    try:
        with open(path, encoding='utf8', errors='replace') as fh:
            txt = fh.read()
    except OSError:
        return False
    first = txt.splitlines()[0] if txt else ''
    return bool(re.match(r'^//\s*GENERATED\s+by\s+gmk\s+\S+\s+dk\s+partition\s*\|', first)
                and re.search(r'\|\s*partitioned\s+@\s+\S+', txt)
                and re.search(r'"[^"]+_S1"', txt) and re.search(r'"[^"]+_S2"', txt))


def is_generated_dk_header(path):
    """True when `path` is a generated DK header (`gmk dk emit` or `gmk dk partition`)."""
    if not path or not os.path.isfile(path):
        return False
    try:
        with open(path, encoding='utf8', errors='replace') as fh:
            first = fh.readline()
    except OSError:
        return False
    return bool(re.match(r'^//\s*GENERATED\s+by\s+gmk\s+\S+\s+dk\s+(?:emit|partition)\s*\|', first))


def parse_dk_circuit_line(path):
    """Parse `// gmk dk circuit | rs <R> | load <L> | gnd <G>` from a generated DK header."""
    if not path or not os.path.isfile(path):
        return None
    try:
        with open(path, encoding='utf8', errors='replace') as fh:
            for _ in range(10):
                line = fh.readline()
                if not line:
                    break
                if re.match(r'^//\s*gmk\s+dk\s+circuit\b', line):
                    vals = {k: v.strip() for k, v in re.findall(r'\|\s*(rs|load|gnd)\s+([^|]+?)\s*(?=\||$)', line)}
                    return vals or None
    except OSError:
        return None
    return None


def _cap_audit(root):
    """-> (n_claim_lines, [problems]) K-A.3; used by `check`."""
    import re, unicodedata
    files = [os.path.join(root, f) for f in ('STATE.md', os.path.join('docs', 'HANDOFF.md'), 'DECISIONS.md') if os.path.isfile(os.path.join(root, f))]
    led = find_ledger(root, None)[0]     # 0.16.2: also the Gate's own ledger (DECISIONS_X.md, docs/DECISIONS_*.md), not only a file named DECISIONS.md
    if led and os.path.isfile(led) and led not in files: files.append(led)
    claim = re.compile(r'NOT\s+RUN|không\s+thể|chưa\s+chạy\s+được|chưa\s+chạy\s+ear|thiếu\s+extension|không\s+có\s+log|no\s+log', re.I)
    probe = re.compile(r'(?:[A-Za-z]:)?(?:[^\s()`"\']*[/\\])?evidence[/\\]probe_\d{4}-\d{2}-\d{2}\.txt')
    valid_probe = re.compile(r'evidence/probe_\d{4}-\d{2}-\d{2}\.txt')
    logs = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in ('.git', 'node_modules')]
        for f in fn:
            fp = os.path.join(dp, f)
            if 'pluginval' in f.lower() and f.lower().endswith(('.txt', '.log')):
                logs.append(os.path.relpath(fp, root))
    from gmk.gate.approvals import _inside
    bad, n = [], 0
    for f in files:
        fp = f
        for ln, l in enumerate(read_text(fp).splitlines(), 1):
            l_norm = unicodedata.normalize('NFC', l)
            if not claim.search(l_norm): continue
            n += 1; tag = f'{os.path.basename(fp)}:{ln}'
            cited = probe.findall(l_norm)
            if not cited: bad.append(f'{tag}: claim without probe citation: {l_norm.strip()[:90]}')
            else:
                for c in cited:
                    c_norm = re.sub(r'^(?:\./)+', '', c.replace('\\', '/'))
                    if '../' in c_norm or c_norm.startswith('/') or os.path.isabs(c) or not valid_probe.fullmatch(c_norm):
                        bad.append(f'{tag}: invalid probe path: {c}')
                        continue
                    p = os.path.join(root, c_norm)
                    if not _inside(root, os.path.realpath(p)):
                        bad.append(f'{tag}: cited probe escapes root: {c}')
                    elif not os.path.isfile(p):
                        bad.append(f'{tag}: cited probe missing: {c}')
                    elif os.path.getsize(p) <= 0:
                        bad.append(f'{tag}: cited probe empty: {c}')
            if re.search(r'không\s+có\s+log|no\s+log', l_norm, re.I) and re.search(r'pluginval', l_norm, re.I) and logs:
                bad.append(f'{tag}: says no pluginval log but found: {", ".join(logs[:3])}')
    return n, bad
