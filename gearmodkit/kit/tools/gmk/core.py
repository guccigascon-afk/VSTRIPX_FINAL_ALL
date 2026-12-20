"""gmk.core — hằng số, sha, ledger helper dùng chung. Tách từ gmk.py (0.13.8, Bước 2 / 1B); logic giữ nguyên."""
import fnmatch, glob, math, os, re, shutil, subprocess, sys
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

def set_cli_timeout(val):
    global _CLI_TIMEOUT
    try:
        t = float(val)
        if not math.isfinite(t) or t <= 0:
            raise ValueError('timeout must be > 0')
        _CLI_TIMEOUT = t
    except (TypeError, ValueError):
        raise SystemExit(f'FAIL invalid --timeout value: {val!r}')

def effective_timeout(default=120.0):
    if _CLI_TIMEOUT is not None:
        return _CLI_TIMEOUT
    env = os.environ.get('GMK_TIMEOUT', '').strip()
    if env:
        try:
            t = float(env)
            if math.isfinite(t) and t > 0:
                return t
        except ValueError:
            pass
    return float(default)

def run_cmd(cmd, *, timeout=None, default_timeout=120.0, capture_output=True, text=True,
            encoding='utf-8', errors='replace', check=False, exit_on_error=False, **kw):
    """Centralized subprocess runner respecting --timeout / GMK_TIMEOUT with clean TimeoutExpired handling (rc=3)."""
    eff = effective_timeout(timeout if timeout is not None else default_timeout)
    run_kw = dict(kw)
    if text:
        run_kw.setdefault('encoding', encoding)
        run_kw.setdefault('errors', errors)
    try:
        return subprocess.run(cmd, timeout=eff, capture_output=capture_output, text=text, check=check, **run_kw)
    except subprocess.TimeoutExpired as e:
        prog = cmd[0] if isinstance(cmd, (list, tuple)) and cmd else str(cmd)
        msg = f'FAIL timeout after {eff:g}s ({os.path.basename(str(prog))})'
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

KIT = os.path.dirname(HERE)
EXTRA = {'bom-diff': 's1_check.py', 'wire-diff': 's1_check.py', 'op-compare': 's1_check.py', 'audit-mutate': 'audit_mutate.py', 'import-cir': 'import_cir.py'}   # lệnh hiếm: tools/extra/
def _tool(cmd):
    """script that runs `cmd`: tools/extra/<file> for moved commands, else gmk.py"""
    return os.path.join(HERE, 'extra', EXTRA[cmd]) if cmd in EXTRA else GMK
VERSION = open(os.path.join(KIT, 'VERSION')).read().strip()
OPAMP2 = {'OPA2134', 'OPA2604', 'OPA2227', 'OPA1612', 'NE5532', 'TL072', 'TL082', 'LM4562', 'LME49720', 'MC33078',
          'NJM4580', 'RC4558', 'OP275', 'AD712', 'LM358', 'OPA2228', 'NE5532A'}
OPAMP1 = {'OPA134', 'OPA604', 'NE5534', 'NE5534A', 'TL071', 'TL081', 'OP27', 'OPA627', 'AD797', 'LM4562S'}
ART = 'csv|wav|aif|aiff|flac|txt|log|json|xml|png|md|h|hpp|cpp|net|cir|sp|raw|vst3|zip'
HALVES2 = (('1', '3', '2'), ('7', '5', '6'))              # (out, +in, -in) per half, standard dual pinout
HALVES1 = (('6', '3', '2'),)
A0, GBW, RW, GMIN = 1e6, 10e6, 1e-3, 1e-12

def sha(path, n=64): return check_sync.sha_file(path, n)   # text hashed CRLF->LF (see check_sync.sha_file); binary raw
def ngspice_bin(): return shutil.which('ngspice_con') or shutil.which('ngspice')

def setpos(sets, ref, used):
    """--set lookup shared by ac / spice / dk: exact ref, gang (P3 -> P3A, P3B), or glob (SW4?30). None = not set."""
    for k in sets:
        if k == ref or (k == ref[:-1] and ref[-1].isalpha() and len(ref) > 2 and ref[-2].isdigit()) or (any(ch in k for ch in '*?[') and fnmatch.fnmatchcase(ref, k)):
            used.add(k); return sets[k]
    return None

def xfmr_params(ref, val, fx, notes):
    """One transformer model for ac --map, spice and dk: L winding = REF_LM*(turns/a)^2, DCR per side, K every pair."""
    m = re.fullmatch(r'(\d*\.?\d+):(\d*\.?\d+)', val)
    a, b = float(m.group(1)), float(m.group(2))
    lm = fx.get(f'{ref}_LM')
    if lm is None: lm = 10.0; notes.append(f'{ref}_LM missing: 10 H PLACEHOLDER')
    return a, b, lm, fx.get(f'{ref}_K', 0.99999), fx.get(f'{ref}_DCR_P', 1e-3), fx.get(f'{ref}_DCR_S', 1e-3)

# ---------------------------------------------------------------- ac (MNA)
REG_VREF = 1.25                                          # LM317/LM1086 reference between OUT and ADJ (datasheet nominal)

# ---------------------------------------------------------------- check (done gate)
def section(text, title):
    m = re.search(rf'^## {re.escape(title)}\s*$(.*?)(?=^## |\Z)', text, flags=re.M | re.S)
    return m.group(1) if m else None

def find_ledger(root, given):
    """-> (path, error). --decisions FILE, else the only DECISIONS*.md in root, else the only one in root/docs."""
    if given:
        for c in (os.path.join(root, given), given):
            if os.path.isfile(c): return c, None
        return None, 'FAIL not found: ' + given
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
    """Parse sources/manifest.tsv -> (entries_dict, errors_list)."""
    entries, errs = {}, []
    if not os.path.exists(path):
        return entries, [f'manifest {os.path.relpath(path, root)} missing']
    for ln, raw in enumerate(open(path, encoding='utf8'), 1):
        l = raw.rstrip('\n')
        if not l.strip() or l.lstrip().startswith('#'): continue
        c = l.split('\t')
        if len(c) < 7:
            errs.append(f'line {ln}: expected 7 tab-separated columns (id, kind, target, date, sha256, page, note)'); continue
        sid, kind, target, dt, h, page, note = [x.strip() for x in c[:7]]
        if kind not in ('file', 'url'):
            errs.append(f'{sid}: kind "{kind}" must be file or url'); continue
        if kind == 'file':
            fp = os.path.join(root, target.replace('\\', '/'))
            if not os.path.isfile(fp):
                errs.append(f'{sid}: file {target} missing')
            elif h == '-' or len(h) < 8 or sha(fp)[:len(h)] != h.lower():
                errs.append(f'{sid}: sha256 mismatch on {target}')
        entries[sid] = dict(kind=kind, target=target, date=dt, sha=h, page=page, note=note)
    return entries, errs

# ---------------------------------------------------------------- Gate config + DSP stamp (0.14.1 / việc 1)
def gate_cfg(text):
    """`## Gate` bullets `- key: v1 v2 ...` -> {key: [v1, v2, ...]} (backticks, <placeholders> and ` (comment)` stripped)."""
    cfg = {}
    for l in (section(text, 'Gate') or '').splitlines():
        m = re.match(r'\s*[-*]?\s*(\w+):\s*(.*)', l)
        # 0.15.2: a repeated key (two `- targets:` lines) extends the list; it used to silently drop all but the last line
        if m: cfg.setdefault(m.group(1), []).extend(p.strip('`') for p in re.sub(r'\s\(.*$', '', re.sub(r'<[^>]*>', '', m.group(2))).split())
    return cfg

def dsp_stamp(root, cfg):
    """sha256 (8) of every file the shipped DSP is built from: Gate `dsp_src:` (globs ok) + `lib:` (models.lib).
    -> ({relpath: sha8} or None, [errors]). None = Gate has no `dsp_src:`."""
    pats = list(cfg.get('dsp_src') or [])
    if not pats: return None, ['no dsp_src: in Gate']
    files, errs = {}, []
    for pat in pats + list(cfg.get('lib') or []):
        hits = []
        for h in sorted(glob.glob(os.path.join(root, pat), recursive=True)):
            if os.path.isfile(h): hits.append(h)
            elif os.path.isdir(h):   # `source/*` also stamps files in sub-folders (a change there must make evidence STALE)
                for dp, dn, fn in os.walk(h):
                    dn[:] = sorted(d for d in dn if d not in ('__pycache__', '.gmk_bak'))
                    hits.extend(os.path.join(dp, f) for f in sorted(fn) if not f.endswith(('.pyc', '.pyo')))
        hits = sorted(set(h for h in hits if '.bak-' not in os.path.basename(h)))     # 0.16.14: dk bridge keeps replaced base files as *.bak-<sha>
        if not hits: errs.append(f'{pat}: matches no file'); continue
        for h in hits: files[os.path.relpath(h, root).replace(os.sep, '/')] = sha(h, 8)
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

def dsp_stamp_line(root='.'):
    """The evidence header line the tools write: `# dsp sha256 <file>=<8hex> ...`, or a `# dsp stamp: none (<why>)` line
    (a release then FAILs on it). Computed from the Gate of the ledger found in `root`."""
    dec, err = find_ledger(root, None)
    if err: return f'# dsp stamp: none ({err})'
    files, errs = dsp_stamp(root, gate_cfg(open(dec, encoding='utf8').read()))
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

# ---------------------------------------------------------------- VERIFIED <=> curve-check evidence (0.14.1 / việc 2)
CURVE_TYPES = {'D', 'NPN', 'PNP', 'NJF', 'PJF', 'TRIODE'}   # .model types `curve-check` can verify against a datasheet table

def lib_cards(path):
    """-> {NAME: (type, definition text)} for every .model in a SPICE library (continuation lines `+` joined, whitespace folded)."""
    out, cur = {}, None
    for raw in open(path, encoding='utf8', errors='replace'):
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
    body = open(ep, encoding='utf8').read()
    m = re.search(r'^# curve-check (\S+) card sha256 ([0-9a-f]{8}) csv (\S+) sha256 ([0-9a-f]{8}) method (\S+)', body, re.M)
    if not m or m.group(1).upper() != name.upper() or not re.search(r'^=> PASS\s*$', body, re.M): return f'{name}: curve evidence unreadable or not PASS'
    if m.group(2) != card_sha(libp, name): return f'{name}: STALE curve evidence (model card changed since curve-check)'
    cp = os.path.join(root, m.group(3))
    if not os.path.isfile(cp) or sha(cp, 8) != m.group(4): return f'{name}: STALE curve evidence (CSV {m.group(3)} missing or changed)'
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

def csv_method(path):
    """`method=` of the CSV's `# src=<id> page=<p> method=table|plot` header; 'missing' when absent."""
    for l in open(path, encoding='utf8', errors='replace'):
        if not l.startswith('#'): break
        m = re.search(r'\bmethod=(\w+)', l)
        if m: return m.group(1).lower()
    return 'missing'


def rel_or_abs(path, start):
    """os.path.relpath, but a path on another Windows drive stays absolute (relpath raises ValueError: project on D:, temp folder on C:)."""
    try: return os.path.relpath(os.path.abspath(path), os.path.abspath(start))
    except ValueError: return os.path.abspath(path)


def build_cpp(src, out, include=(), warn=False, opt='-O2'):
    """0.16.18: compile one C++17 file with the compiler this computer has. Linux/macOS: g++, then clang++. Windows: Visual Studio first (found without a
    Developer prompt, same code as dsp/tools/compiler.py), then clang++/g++. -> (rc or None when no compiler, log, label)."""
    cc, env = shutil.which('g++') or shutil.which('clang++'), None
    if os.name == 'nt':
        import importlib.util
        cp = os.path.join(os.path.dirname(KIT), 'VDL_COMP_DSP_Base_1_0_4', 'tools', 'compiler.py')
        if os.path.isfile(cp):
            spec = importlib.util.spec_from_file_location('vdl_cc_kit', cp); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            try: cc, env = mod.toolchain()
            except (RuntimeError, subprocess.CalledProcessError): pass
    if not cc: return None, 'no C++ compiler (Windows: Visual Studio with the C++ workload; Linux: g++)', '-'
    if os.path.splitext(os.path.basename(cc))[0].lower() == 'cl':
        fl = ['/nologo', '/O2', '/std:c++17', '/EHsc', '/utf-8', '/DNOMINMAX', '/D_CRT_SECURE_NO_WARNINGS'] + (['/W3', '/WX'] if warn else [])
        cmd = [cc, *fl, *['/I' + str(p) for p in include], src, '/Fo:' + out + '.obj', '/Fe:' + out]
    else:
        fl = ['-std=c++17', opt] + (['-Wall', '-Wextra', '-Werror'] if warn else [])
        cmd = [cc, *fl, *[f'-I{p}' for p in include], src, '-o', out]
    r = run_cmd(cmd, default_timeout=180.0, **({'env': env} if env else {}))
    return r.returncode, (r.stdout or '') + (r.stderr or ''), f'{os.path.basename(cc)} {" ".join(fl)}'


def is_partitioned_header(path):
    """True when `path` is a generated partitioned DK header (`gmk dk partition`)."""
    if not path or not os.path.isfile(path):
        return False
    with open(path, encoding='utf8', errors='replace') as fh:
        txt = fh.read()
    first = txt.splitlines()[0] if txt else ''
    return bool(re.match(r'^//\s*GENERATED\s+by\s+gmk\s+\S+\s+dk\s+partition\s*\|', first)
                and re.search(r'\|\s*partitioned\s+@\s+\S+', txt)
                and re.search(r'"[^"]+_S1"', txt) and re.search(r'"[^"]+_S2"', txt))
