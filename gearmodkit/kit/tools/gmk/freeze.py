"""gmk.freeze (0.16.22): the last step before a release is called done.
`check --release` reads TEXT that an agent can write or re-stamp. `freeze` re-runs the evidence itself and judges the FRESH output:
  1. `check --release` must PASS (rc 0). If it does not, freeze prints all it said and stops there: the re-runs take minutes to an hour and could not change the answer. `--all` re-runs them anyway.
     Then it lists the files it re-runs and the seconds each took last time (the `# took` line that audit-4b, dk verify-cpp and os-pick write).
  2. every cited verify_cpp*/audit4b*/cpu*/anchor*/curve_* evidence file, and the curve file of every VERIFIED card in use, must carry a `# cmd` line (no `# cmd` = cannot be re-run = FAIL).
  3. verify_cpp / audit4b: the `# cmd` is re-run in the Project root (only gmk.py audit-4b | dk verify-cpp; anything else is refused, never run);
     the FRESH output must pass the same release validators, carry the same netlist + dsp stamp, and its null/gain/harmonic rows must
     match the stored ones (tol 0.5 dB; CPU/Newton timing lines are not compared).
     anchor / curve-check: the same with gmk.py anchor | curve-check; the fresh run must pass and its numbers match the stored ones (1 %).
  4. cpu: a `g++ ... <file>.cpp -o <bin> && ./<bin>` command is rebuilt in a temp dir from files INSIDE the Project and re-measured;
     the fresh figures must play in real time and stay within 3x of the stored ones (a 10x forged table cannot pass).
  5. `dk bridge` product (0.16.24): the release gate also counts evidence that the ledger does not cite (audit4b at a second frequency, cpu_product, os_pick);
     those files are re-run too: wrapper.txt (plugin = Engine: the callback_rt of the build on disk when its .vst3 still has the recorded sha256, else a fresh build in a copy, which needs JUCE), os_pick (the file with the heaviest OS; the others too when they are quick) at the oversampling it chose. pluginval needs a build: its log must carry the current DSP stamp and name the .vst3 on disk with its sha256 (checked by the gate).
Usage: gmk.py freeze [--root P] [--decisions F] [--approvals FILE] [--allow-accept] [--all] [--timeout S]     rc 0 = FROZEN, 1 = NOT FROZEN, 2 = FROZEN WITH n UNAPPROVED ACCEPT (--allow-accept and no human approval). One re-run may take 900 s, or 3x its last time if that is more; --timeout sets another limit"""
import os, pathlib, re, shlex, subprocess, sys, tempfile, shutil
from gmk.core import CURVE_TYPES, EXIT_ACCEPT_PENDING, EXIT_FAIL, EXIT_PASS, GMK, KIT, build_cpp, cli_timeout, gate_cfg, dsp_stamp_line, lib_cards, net_rows, parse_dsp_stamp, project_files, find_ledger, read_text
from gmk.gate import (_has_valid_accept, check_audit4b_product_paths, _validate_verify_cpp, _validate_audit4b, _validate_cpu, release_verdict_bad, _is_partitioned_dsp, _generated_dk_headers)
from gmk.gate.commands import _opt_val, split_eq
from gmk.gate.bridge_gate import _bridge_models, _ospick_counting
from gmk.gate.wrapper_gate import wrapper_files
from gmk.spice import lib_tags
import audit_netlist

TOL = 0.5
SKIP_LINE = re.compile(r'CPU\s|newton=|ns/spl|ns/stereo|\bs/s\b|alias@|gear_dk\.h:|/tmp/|gmk_vcpp|gmk_4b_', re.I)
NUM = re.compile(r'[-+]?\d+(?:\.\d+)?')
HEXISH = re.compile(r'\b[0-9a-f]{8,}\b')
NULL_FLOOR_DB = -120.0      # 0.16.31 G7: a null at/below this is the arithmetic floor (FMA/compiler noise): -190 and -209 dB are the same verdict
NULL_VAL = re.compile(r'(\bnull\s+)([-+]?\d+(?:\.\d+)?)(\s*dB)')


def _skel(l):
    return NUM.sub('#', HEXISH.sub('H', l.strip().replace('GHI (ABX nếu cần', 'GHI (xem os-pick')))     # evidence before 23/12 has the old label of the same verdict


def compare(old, new, tol=0.2, rel=0.0):
    """Every non-# line of `old` must have a line in `new` with the same text skeleton (verdict words included) whose numbers differ <= tol + rel x the stored number.
    Extra lines in `new` (newer tool diagnostics) are fine. Returns (list of drift messages, n_lines_compared)."""
    # the THD summary repeats the H rows above it, which are compared; before 23/12 its text said 'too small' for loud equal harmonics
    old, new = (re.sub(r'^(THD \S+ dBu: )(?:BỎ QUA|PASS) \(.*', r'\1', b, flags=re.M) for b in (old, new))
    old, new = (re.sub(r'^(check_sync\s*: PASS) \(.*', r'\1', b, flags=re.M) for b in (old, new))      # its words changed on 24/12; a PASS always means 0 shadow, 0 mismatch
    olds = [l for l in old.splitlines() if l.strip() and not l.lstrip().startswith('#')]
    news = [l for l in new.splitlines() if l.strip() and not l.lstrip().startswith('#')]
    used, drift, n = set(), [], 0
    for lo in olds:
        so = _skel(lo); hit = None; best = None
        for j, ln in enumerate(news):
            if j in used or _skel(ln) != so: continue
            no, nn = [float(x) for x in NUM.findall(lo)], [float(x) for x in NUM.findall(ln)]
            if len(no) != len(nn): continue
            d = max([abs(a - b) - rel * abs(a) for a, b in zip(no, nn)] or [0.0])
            if best is None or d < best[0]: best = (d, j)
            if d <= tol: hit = j; break
        n += 1
        if hit is None:
            drift.append(f'DRIFT {lo.strip()[:110]}  ' + (f'(closest differs by {best[0]:.3g} > tol {tol:g})' if best else '(no line with this text in the re-run)'))
        else: used.add(hit)
    if not olds:
        return ['DRIFT empty or comment-only baseline (0 rows to compare)'], 0
    return drift, n


def _floor_null(l):
    def f(m):
        v = float(m.group(2))
        return m.group(1) + (f'{NULL_FLOOR_DB:g}' if v <= NULL_FLOOR_DB else m.group(2)) + m.group(3)
    return NULL_VAL.sub(f, l, count=1)


def _cmd_of(body):
    m = re.search(r'^# cmd[^:\n]*:\s*(.+)$', body, re.M)
    return m.group(1).strip() if m else None


def _kind(rel, root):
    """What a cited file is: 'verify_cpp' | 'audit4b' | 'cpu' | 'anchor' | 'curve' by its name, the last two by their first lines as well; None = not re-run."""
    m = re.match(r'(verify_cpp|audit4b|cpu|anchor)[\w.-]*\.(?:txt|log|csv|json|md)$|(curve)_[\w.-]*\.(?:txt|log|md)$', os.path.basename(rel), re.I)
    fp = os.path.join(root, rel)
    if not os.path.isfile(fp): return None
    if m: return (m.group(1) or m.group(2)).lower()
    if not rel.lower().endswith(('.txt', '.log', '.md')): return None
    h = re.search(r'^# (?:gmk \S+ (anchor) \||(curve)-check \S+ card sha256 )', '\n'.join(read_text(fp).splitlines()[:6]), re.M)
    return (h.group(1) or h.group(2)) if h else None


def _verified_curves(root, cfg, ledger):
    """[evidence/curve_<NAME>.txt] behind the VERIFIED tag of every card that `check` asks one for (used on the Gate board), cited or not"""
    net = (cfg.get('netlist') or [None])[0] or next((r['file'] for r in reversed(net_rows(ledger))), None)
    if not net or not os.path.isfile(os.path.join(root, net)): return []
    board = set(cfg.get('board') or []); used = {v for (b, _), (_t, v, _p) in audit_netlist.read(os.path.join(root, net))[0].items() if not board or b in board}; out = []
    for lib in (os.path.join(root, l) for l in cfg.get('lib') or []):
        if not os.path.isfile(lib): continue
        cards = lib_cards(lib)
        out += [f'evidence/curve_{n}.txt' for n, t in sorted(lib_tags(lib).items()) if t['status'] == 'VERIFIED' and n in used and cards.get(n, ('',))[0] in CURVE_TYPES]
    return [f for f in out if os.path.isfile(os.path.join(root, f))]


def _how_to_make(kind, rel, body, cfg, ledger):
    """The command that writes this anchor / curve-check file with its `# cmd` line"""
    if kind == 'anchor': return f'gmk.py anchor {next((r["file"] for r in reversed(net_rows(ledger))), None) or "<net>"} --targets {(cfg.get("targets") or ["targets.tsv"])[0]} --in <node> --out <node> --save {rel}'
    m = re.search(r'^# curve-check (\S+) .*? csv (\S+) ', body, re.M); k = re.search(r'^# kind (\w+)', body, re.M)
    return f'gmk.py curve-check {(cfg.get("lib") or ["<models.lib>"])[0]} {m.group(1) if m else "<MODEL>"} {m.group(2) if m else "<data.csv>"} --kind {k.group(1) if k else "<kind>"} --out {rel}'


def _with_decisions(argv, decisions):
    """Strip any existing --decisions flags from argv, then append --decisions <decisions> when decisions is set (CLI only; never env vars)."""
    out = []
    it = iter(argv)
    for tok in it:
        if tok == '--decisions':
            next(it, None)
        elif tok.startswith('--decisions='):
            continue
        else:
            out.append(tok)
    if decisions:
        out += ['--decisions', decisions]
    return out


def _run_gmk_cmd(cmdline, root, timeout, accepted=False, kind=None, env=None, decisions=None):
    """-> (output, err). A re-run that returns != 0 is an error; the one exception is an ACCEPTed evidence, whose re-run must end with its failing verdict (rc 1, no crash). Only `python3 -I <kit>/gmk.py {audit-4b|dk verify-cpp}` is executed; the gmk.py path becomes THIS kit's.
    kind 'anchor' / 'curve': only `gmk.py anchor` / `gmk.py curve-check`; the output is read, the stored file is never written over."""
    clean = re.sub(r'\s+\(.*\)\s*$', '', cmdline)
    try: argv = shlex.split(clean)
    except ValueError as e: return None, f'unparsable # cmd ({e})'
    only = {'anchor': 'anchor', 'curve': 'curve-check'}.get(kind)
    if only and argv[:1] == ['gmk.py']: argv = ['python3', '-I'] + argv
    ok = len(argv) >= 4 and argv[0] == 'python3' and argv[1] == '-I' and os.path.basename(argv[2]) == 'gmk.py' \
        and (argv[3] == only if only else argv[3] == 'audit-4b' or argv[3:5] == ['dk', 'verify-cpp'])
    if not ok: return None, f'refused to re-run (only gmk.py {only or "audit-4b | dk verify-cpp"}): {cmdline[:110]}'
    if only and (k := '--save' if kind == 'anchor' else '--out') in argv: i = argv.index(k); del argv[i:i + 2]
    if argv[3] == 'audit-4b':
        perrs = check_audit4b_product_paths(clean, root)
        if perrs: return None, '; '.join(perrs)
    argv[2] = GMK
    argv = _with_decisions(argv, decisions if kind != 'curve' else None)
    with tempfile.TemporaryDirectory(prefix='gmk_freeze_') as td:
        out_f = os.path.join(td, 'curve.txt')
        if kind == 'curve': argv += ['--out', out_f]                 # its numbers go to a file
        try: r = subprocess.run([sys.executable] + argv[1:], cwd=root, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
        except subprocess.TimeoutExpired: return None, f'timeout {timeout:g}s'
        if kind == 'curve' and r.returncode == 0: return read_text(out_f), None
    if r.returncode != 0:
        verdict = re.search(r'\b(?:FAIL|SỬA)\b', r.stdout) and 'Traceback (most recent call last)' not in r.stderr
        if not (accepted and r.returncode == 1 and verdict and kind != 'curve'):
            why = (r.stderr.strip() or r.stdout.strip() or '(no output)').splitlines()[-1]
            return None, f're-run rc {r.returncode}: {why.strip()[-160:]}'
    return r.stdout, None


def _rows(body):
    """numeric verdict rows (null / gain / harmonics / dc) without timing diagnostics, for the stored-vs-fresh comparison"""
    out = []
    for l in body.splitlines():
        if not l.strip() or l.lstrip().startswith('#'): continue
        # 0.16.22 fix: verify-cpp prints `MAIN : null ... | dc ... | CPU ... | newton=... | alias@15k ...` on one line;
        # strip only the timing tail (`| CPU ...`) instead of dropping the whole null/dc row!
        if re.search(r'\bnull\s+[-+]?\d', l) and '| CPU' in l:
            l = l.split('| CPU', 1)[0].rstrip()
        if SKIP_LINE.search(l): continue
        out.append(_floor_null(l))
    return '\n'.join(out)


def _rerun_cpu(cmdline, root, timeout, env=None, decisions=None):
    """`g++ ... && ./<bin>` OR `python3 -I <kit>/gmk.py os-pick --cpu-only --dsp <dsp>` -> fresh stdout. Paths stay inside Project."""
    c = re.sub(r'\s+\(.*\)\s*$', '', cmdline.strip())
    try: av0 = shlex.split(c)
    except ValueError as e: return None, f'unparsable cpu cmd ({e})'
    if (len(av0) == 7 and av0[0] == 'python3' and av0[1] == '-I' and os.path.basename(av0[2]) == 'gmk.py'
            and av0[3:6] == ['os-pick', '--cpu-only', '--dsp']):
        rootr = os.path.realpath(root); dsp_p = os.path.realpath(os.path.join(root, av0[6]))
        if not (dsp_p == rootr or dsp_p.startswith(rootr + os.sep)) or not os.path.isdir(dsp_p):
            return None, f'dsp dir outside Project or missing: {av0[6]}'
        cpu_ev = os.path.join(root, 'evidence', 'cpu_product.txt')
        saved = pathlib.Path(cpu_ev).read_bytes() if os.path.isfile(cpu_ev) else None
        try:
            r = subprocess.run([sys.executable, '-I', GMK, 'os-pick', '--cpu-only', '--dsp', av0[6], *(['--decisions', decisions] if decisions else [])],
                               cwd=root, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
            if r.returncode != 0: return None, 'os-pick --cpu-only failed: ' + (r.stderr or r.stdout)[-200:]
            return r.stdout, None
        except subprocess.TimeoutExpired: return None, f'timeout {timeout:g}s'
        finally:
            if saved is not None: pathlib.Path(cpu_ev).write_bytes(saved)
    parts = [p.strip() for p in c.split('&&')]
    if len(parts) != 2 or not parts[0].startswith('g++ '): return None, 'cpu `# cmd` must be `g++ ... <file>.cpp -o <bin> && ./<bin>` or `python3 -I gmk.py os-pick --cpu-only --dsp <dir>`'
    try: av = shlex.split(parts[0])[1:]
    except ValueError as e: return None, f'unparsable cpu cmd ({e})'
    rootr = os.path.realpath(root); work = tempfile.mkdtemp(prefix='gmk_freeze_cpu_')
    try:
        out_bin = os.path.join(work, 'cpu_bin'); incs = []; opt = '-O2'; src = None; srcs = 0; i = 0
        while i < len(av):
            a = av[i]
            if a in ('-O2', '-O3', '-Os'): opt = a
            elif re.fullmatch(r'-std=c\+\+(?:17|20|2a)', a): pass       # build_cpp always builds C++17
            elif a == '-o' and i + 1 < len(av): i += 1
            elif a.startswith('-I') and len(a) > 2:
                p = os.path.realpath(os.path.join(root, a[2:]))
                if not (p == rootr or p.startswith(rootr + os.sep)): return None, f'-I outside the Project: {a}'
                incs.append(p)
            elif a.endswith('.cpp'):
                p = os.path.realpath(os.path.join(root, a))
                if not (p.startswith(rootr + os.sep) and os.path.isfile(p)): return None, f'source outside the Project or missing: {a}'
                src = p; srcs += 1
            else: return None, f'flag not allowed in a re-run: {a}'
            i += 1
        if srcs != 1: return None, 'cpu `# cmd` needs exactly one .cpp'
        rc, log, _ = build_cpp(src, out_bin, include=incs, opt=opt)       # 0.16.31: g++/clang++, or Visual Studio on Windows
        if rc is None or rc != 0: return None, 'C++ build failed: ' + (log or '')[-200:]
        if not os.path.isfile(out_bin) and os.path.isfile(out_bin + '.exe'): out_bin += '.exe'
        r = subprocess.run([out_bin], cwd=root, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
        if r.returncode != 0: return None, f'cpu bench ended with rc={r.returncode}: ' + (r.stderr or r.stdout)[-200:]
        return r.stdout, None
    except subprocess.TimeoutExpired: return None, f'timeout {timeout:g}s'
    finally: shutil.rmtree(work, ignore_errors=True)


CHEAP_S = 300        # the lighter os-pick files are re-run too when all of them together took no longer last time

def _uncited_bridge(root, cited, stamp, ledger=''):
    """-> ([audit4b/cpu files], [os_pick files to re-run], [os_pick files left out]) which `_bridge_gate` counts although the ledger does not cite them; ([], [], []) if not a bridge product.
    There is one os_pick file per setting: the one with the heaviest OS (the product has it) is always re-run, the others when they are cheap."""
    rd = read_text
    if not _bridge_models(root): return [], [], []
    have = {os.path.realpath(os.path.join(root, c)) for c in cited}; out = []
    for pat in ('audit4b*.txt', 'cpu*.txt'):
        for f in project_files(root, pat):
            if os.path.realpath(f) in have: continue
            if parse_dsp_stamp(rd(f)) == stamp: out.append(os.path.relpath(f, root))          # another stamp = STALE, the gate skips it as well
    os_of = {}; rows = net_rows(ledger)
    for f, _, oss in _ospick_counting(root, rows[-1]['sha'] if rows else None, ledger)[0]: os_of[f] = max([os_of.get(f, 0), *oss])
    op = sorted(os_of, key=lambda f: (-os_of[f], -os.path.getmtime(f))); secs = [_took(f) for f in op[1:]]
    return (out, op, []) if None not in secs and sum(secs) <= CHEAP_S else (out, op[:1], op[1:])


def _rerun_ospick(fp, root, timeout, env=None, decisions=None):
    """-> error text or None. Same command as stored, only the chosen OS, result to a temp file; the product CPU is not touched here."""
    body = read_text(fp); cmdl = _cmd_of(body)
    if not cmdl: return 'no `# cmd` line (cannot be re-run, so it proves nothing)'
    try: av = shlex.split(cmdl)
    except ValueError as e: return f'unparsable # cmd ({e})'
    if len(av) < 5 or av[:2] != ['python3', '-I'] or os.path.basename(av[2]) != 'gmk.py' or av[3] != 'os-pick' or '--cpu-only' in av: return f'refused to re-run (only gmk.py os-pick): {cmdl[:100]}'
    osn = re.findall(r'^=> os-pick: use --os (\d+)', body, re.M)[-1]; av = av[4:]; want = re.findall(r'^(=> os-pick: use --os \d+(?: --linearize \S+)?)', body, re.M)[-1]      # 0.16.27: the lighter circuit too
    per = re.findall(r'^os-pick per config: .*$', body, re.M)[-1:]; os_all = ','.join(map(str, sorted({int(osn), *map(int, re.findall(r'^config .+?\s*: --os (\d+)', body, re.M))}))) if per else osn      # a product may ship these lower ones
    for k in ('--save', '--wav', '--os-list', '--nmr-limit'):
        if k in av: i = av.index(k); del av[i:i + 2]
    if '--dsp' in av:
        from gmk.audit import bridge_vfs
        i = av.index('--dsp'); vi, vo = bridge_vfs(os.path.join(root, av[i + 1])); av[i:i + 2] = ['--vfs-in', repr(vi), '--vfs-out', repr(vo)]
    tf = tempfile.NamedTemporaryFile(suffix='.txt', delete=False); tf.close()
    try:
        cmd_os = _with_decisions([sys.executable, '-I', GMK, 'os-pick', *av, '--os-list', os_all, '--save', tf.name], decisions)
        r = subprocess.run(cmd_os, cwd=root, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
    except subprocess.TimeoutExpired: return f'timeout {timeout:g}s'
    finally: os.unlink(tf.name)
    if r.returncode != 0 or not any(l_ == want or l_.startswith(want + ' in') for l_ in r.stdout.splitlines()): return f'fresh os-pick does not confirm --os {osn}: ' + ' '.join((r.stdout + r.stderr).split())[-160:]
    if per and per[0] not in r.stdout.splitlines(): return f'fresh os-pick does not confirm `{per[0][:120]}`'
    return None


def _rerun_wrapper(fp, root, timeout, build=True, env=None, decisions=None):
    """plugin = Engine, measured again by this kit's wrapper_check.py -> (True, what was run) | (False, 'reason\\nmore lines') | (None, reason) = needs a build and build=False. Nothing in the Project is written."""
    from gmk.admin import find_juce
    from gmk.gate.wrapper_gate import SAME, _validate_wrapper, how_to
    bn = os.path.basename(fp); old = read_text(fp); cmdl = _cmd_of(old); how = f'run `{how_to(root)}` in the Project'; is_juce = lambda p: bool(p) and os.path.isdir(os.path.join(root, p, 'modules', 'juce_core'))
    if not cmdl: return False, f'no `# cmd` line, so it proves nothing: {how}'
    try: av = shlex.split(cmdl)
    except ValueError as e: return False, f'unparsable # cmd ({e})'
    ok = av[:2] == ['python3', '-I'] and len(av) > 3 and os.path.basename(av[2]) == 'wrapper_check.py'; av = av[3:]; given = {'--juce': '', '--root': '.', '--save': ''}
    for k in given:
        if k in av[:-1]: i = av.index(k); given[k] = av[i + 1]; del av[i:i + 2]
    dsp = '..'; at = lambda p: os.path.join(os.path.abspath(root), p)
    if ok and len(av) == 1 and av[0][:1] != '-':
        try: dsp = os.path.relpath(at(av[0]), at(given['--root'])).replace(os.sep, '/')      # the command may have been typed outside the Project, or on another machine
        except ValueError: pass                                                              # Windows: two drives
    if dsp.split('/')[0] == '..' or not os.path.isfile(os.path.join(root, dsp, 'CMakeLists.txt')): return False, f'refused to re-run (only wrapper_check.py <dsp folder of the Project>): {cmdl[:100]}; {how}'
    def run(*a):
        try: return subprocess.run([sys.executable, '-I', os.path.join(KIT, 'tools', 'extra', 'wrapper_check.py'), *a, '--root', '.', *(['--decisions', decisions] if decisions else [])], cwd=root, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=3 * timeout, env={**(env if env is not None else os.environ), 'GMK_TIMEOUT': f'{timeout:g}'})
        except subprocess.TimeoutExpired as e: return subprocess.CompletedProcess(e.cmd, 1, f'FAIL did not finish in {3 * timeout:g} s', '')
    vst = lambda b: re.findall(r'^# vst3 (.+) sha256 ([0-9a-f]{16})$', b, re.M)
    r = run(dsp, '--no-build'); said = 'callback_rt run again, not built again: {} still has the recorded sha256'.format(', '.join(n for n, _ in vst(old)))
    if r.returncode == 3 or r.returncode == 0 and vst(r.stdout) != vst(old):
        if not build: return None, 'the VST3 must be built again: already NOT FROZEN, not started'
        cache = os.path.join(root, dsp, 'build', 'plugin', 'CMakeCache.txt'); last = re.search(r'^VDL_JUCE_DIR:\w+=(.+)$', read_text(cache), re.M) if os.path.isfile(cache) else None
        named = given['--juce'] or (last.group(1).strip() if last else ''); juce = next((p for p in (named, os.environ.get('JUCE_DIR'), os.environ.get('JUCE_PATH'), '' if named else find_juce(root)) if is_juce(p)), None)
        if not juce:
            return False, (f'not measured again: the VST3 must be built again and its JUCE ({named or "none named"}) is not on this machine\n  build it here: `{how_to(root, dsp=dsp)}`, then freeze again\n'
                           '  or name JUCE to freeze: environment variable JUCE_DIR=<folder that holds modules/juce_core> (`gmk.py doctor` prints which JUCE and where to get it)')
        with tempfile.TemporaryDirectory(prefix='gmk_freeze_vst3_') as td:      # a copy: a build in the Project would replace the .vst3 that pluginval tested
            d = os.path.join(td, 'dsp'); shutil.copytree(os.path.join(root, dsp), d, ignore=lambda p, names: ['build'] if os.path.realpath(p) == os.path.realpath(os.path.join(root, dsp)) and 'build' in names else [])
            r = run(d, '--juce', os.path.abspath(os.path.join(root, juce)))
        said = 'VST3 built again in a copy'
    errs = _validate_wrapper(r.stdout, bn)
    if r.returncode or errs: return False, next((e.removeprefix(bn + ' ') for e in errs if 'FAIL' in e and '=> FAIL' not in e), None) or f're-run rc {r.returncode}: ' + ((r.stderr.strip() or r.stdout.strip() or '(no output)').splitlines()[-1])[-160:]
    was, now = (SAME.search(b) for b in (old, r.stdout))
    if not was or was.group(0) != now.group(0): return False, f'DRIFT stored `{was.group(0) if was else "no PLUGIN = ENGINE line"}`, fresh `{now.group(0)}`'
    return True, f'plugin = Engine at {now.group(1)} settings ({said})'


def _took(fp):
    """seconds the stored run took (its last `# took N s` line), None = the file does not say"""
    v = re.findall(r'^# took (\d+) s', read_text(fp), re.M)
    return int(v[-1]) if v else None


def cmd_freeze(a):
    a = split_eq(a); to = 900.0; ct = cli_timeout(); fixed = ('--timeout' in a) or (ct is not None)
    if '--timeout' in a:
        i = a.index('--timeout'); to = float(a[i + 1]); del a[i:i + 2]
    elif ct is not None:
        to = ct
    limit = lambda fp: to if fixed else max(to, 3.0 * (_took(fp) or 0))
    root = a[a.index('--root') + 1] if '--root' in a else '.'
    chk = [sys.executable, '-I', GMK, 'check', '--root', root, '--release'] + [x for x in a if x in ('--allow-accept',)]
    given = _opt_val(a, '--decisions') if '--decisions' in a else None
    if given: chk += ['--decisions', given]
    if '--approvals' in a: chk += ['--approvals', a[a.index('--approvals') + 1]]
    try:
        r = subprocess.run(chk, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=to)
    except subprocess.TimeoutExpired:
        print(f'check --release : TIMEOUT ({to:g}s)\n=> NOT FROZEN'); sys.exit(1)
    bad = []; lines = []
    last = (r.stdout.strip().splitlines() or [''])[-1]
    lines.append(f'check --release : rc {r.returncode}  {last}')
    if r.returncode != 0:
        bad.append('check --release does not pass')
        if '--all' not in a:
            print('\n'.join([lines[0], *('  ' + l for l in (r.stdout + '\n' + r.stderr).splitlines() if l.strip())]))      # all of it: a tool that died, or an AMBIGUOUS part, is a line without FAIL
            print('freeze      FAIL check --release does not pass: nothing was re-run (--all re-runs the evidence anyway)\n=> NOT FROZEN (1)'); sys.exit(1)
    cited = [m.group(1) for m in re.finditer(r'^bằng chứng\s+(\S+)', r.stdout, re.M)]
    dec, _ = find_ledger(root, given)
    dec_arg = os.path.abspath(dec) if (given and dec) else given
    child_env = None
    ledger = read_text(dec) if dec else ''
    cfg = gate_cfg(ledger) if ledger else {}
    part = _is_partitioned_dsp(root, cfg)
    seen = 0
    have = {os.path.normpath(c) for c in cited}; cited += [f for f in _verified_curves(root, cfg, ledger) if os.path.normpath(f) not in have]
    cur_stamp = parse_dsp_stamp(dsp_stamp_line(root, given))
    extra, op_fs, op_no = _uncited_bridge(root, cited, cur_stamp, ledger)
    kinds = {rel: _kind(rel, root) for rel in cited + extra}
    todo = [rel for rel in cited + extra if kinds[rel]] + [os.path.relpath(f, root) for f in op_fs]
    wraps = [os.path.relpath(f, root).replace(os.sep, '/') for f in wrapper_files(root)]; todo += wraps
    if todo:
        secs = [_took(os.path.join(root, rel)) for rel in todo]; n_no = secs.count(None)
        print(f'freeze: re-runs {len(todo)} evidence file(s), {sum(s or 0 for s in secs)} s last time' + (f' + {n_no} with no time in it' if n_no else ''))
        print('\n'.join(f'  {rel:44s} ' + (f'{s} s' if s is not None else '?') for rel, s in zip(todo, secs)), flush=True)
    if op_no: print(f'  not re-run: {", ".join(os.path.basename(f) for f in op_no)} (they chose no heavier OS than {os.path.basename(op_fs[0])})', flush=True)
    for rel in cited + extra:
        if rel in extra and bad: continue                    # already NOT FROZEN: do not spend minutes on the rest
        bn = os.path.basename(rel); fp = os.path.join(root, rel); stem = kinds[rel]
        if not stem: continue
        old = read_text(fp); cmdl = _cmd_of(old); measured = stem in ('anchor', 'curve'); seen += not measured
        if measured and not cmdl:
            bad.append(f'{bn}: no `# cmd` line, so it proves nothing; measure it: {_how_to_make(stem, rel, old, cfg, ledger)}'); lines.append(f'{bn:44s} FAIL no # cmd'); continue
        if not cmdl: bad.append(f'{bn}: no `# cmd` line (cannot be re-run, so it proves nothing)'); lines.append(f'{bn:44s} FAIL no # cmd'); continue
        if stem == 'cpu':
            fresh, err = _rerun_cpu(cmdl, root, limit(fp), env=child_env, decisions=dec_arg)
            if err: bad.append(f'{bn}: {err}'); lines.append(f'{bn:44s} FAIL {err[:70]}'); continue
            es = _validate_cpu(fresh, bn, on_disk=False)
            ov = [float(x) for x in re.findall(r'([0-9.]+)\s*%\s*(?:CPU|@\s*\d+k)', old)]; nv = [float(x) for x in re.findall(r'([0-9.]+)\s*%\s*(?:CPU|@\s*\d+k)', fresh)]
            if not nv or len(nv) != len(ov): es.append(f'{bn} fresh run has {len(nv)} CPU rows, stored {len(ov)}')
            else:
                for o_, n_ in zip(ov, nv):
                    if o_ > 3.0 * max(n_, 0.01) or n_ > 3.0 * max(o_, 0.01): es.append(f'{bn} stored {o_}% vs fresh {n_}% differ by more than 3x')
            cur = dsp_stamp_line(root, given); st_old = parse_dsp_stamp(old)
            if st_old is None: es.append(f'{bn} has no `# dsp sha256` stamp (`gmk.py dsp-stamp` prints the line): the DSP source it measured is unknown')
            elif st_old != parse_dsp_stamp(cur): es.append(f'{bn} stamp differs from the DSP source on disk')
            lines.append(f'{bn:44s} ' + ('MATCH cpu ' + '/'.join(f'{x:g}%' for x in nv) if not es else 'FAIL ' + es[0][:90]))
            bad += es; continue
        accepted = _has_valid_accept(fp, ledger)
        fresh, err = _run_gmk_cmd(cmdl, root, limit(fp), accepted, stem, env=child_env, decisions=dec_arg)
        if err and measured: err += ' (run its `# cmd` in the Project and fix what it says)'
        if err: bad.append(f'{bn}: {err}'); lines.append(f'{bn:44s} FAIL {err[:70]}'); continue
        es = [] if measured else (_validate_verify_cpp(fresh, bn, is_partitioned=part, accepted=accepted, shipped_dk_headers=_generated_dk_headers(root, cfg), root=root) if stem == 'verify_cpp'
              else _validate_audit4b(fresh, bn, accepted=accepted, root=root))
        if not accepted:
            tmp = tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False, encoding='utf8'); tmp.write(fresh); tmp.close()
            try: es += [m_.replace(os.path.basename(tmp.name), bn) for m_ in release_verdict_bad(tmp.name, '')]
            finally: os.unlink(tmp.name)
        for key in (r'netlist\s+\S+\s+sha256\s+([0-9a-f]{8})',):
            o_ = re.search(key, '\n'.join(old.splitlines()[:6])); n_ = re.search(key, '\n'.join(fresh.splitlines()[:8]))
            if o_ and n_ and o_.group(1) != n_.group(1): es.append(f'{bn} netlist sha differs from the fresh run ({o_.group(1)} vs {n_.group(1)})')
        so, sn = parse_dsp_stamp(old), parse_dsp_stamp(fresh)
        if so is not None and sn is not None and so != sn: es.append(f'{bn} dsp stamp differs from the fresh run (evidence made on other source)')
        elif so is not None and cur_stamp is not None and so != cur_stamp: es.append(f'{bn} dsp stamp differs from the DSP source on disk')
        elif sn is not None and cur_stamp is not None and sn != cur_stamp: es.append(f'{bn} fresh run dsp stamp differs from the DSP source on disk')
        if measured:                                          # exact calculations: 1 %; a curve-check file holds its numbers in `#` lines
            plain = lambda b: '\n'.join(l.lstrip('# ') for l in b.splitlines() if not l.startswith('# cmd') and (stem == 'curve' or not l.startswith('#')))
            drift, n = compare(plain(old), plain(fresh), 0.01, 0.01)
        else: drift, n = compare(_rows(old), _rows(fresh), TOL)
        if n == 0 and not drift:
            es.append(f'{bn} compared 0 rows (empty or comment-only baseline)')
        es += drift[:3]
        lines.append(f'{bn:44s} ' + (f'MATCH {n} rows (tol {"1 %" if measured else f"{TOL:g}"})' if not es else 'FAIL ' + es[0][:100]))
        bad += [f'{bn}: {e} (run its `# cmd` again, it saves the measured numbers)' if measured else e for e in es]
    for rel in wraps:
        fp = os.path.join(root, rel); bn = os.path.basename(rel); ok, say = _rerun_wrapper(fp, root, to if fixed else max(3600.0, limit(fp)), build=not bad, env=child_env, decisions=dec_arg); say, *more = say.split('\n')
        lines += [f'{bn:44s} ' + {True: 'MATCH ', False: 'FAIL ', None: 'NOT RUN '}[ok] + say, *more]
        if ok is False: bad.append(f'{bn}: {say}')
    for op_f in op_fs:
        if bad: break
        err = _rerun_ospick(op_f, root, max(3 * to, limit(op_f)), env=child_env, decisions=dec_arg); bn = os.path.basename(op_f)
        lines.append(f'{bn:44s} ' + (f'FAIL {err[:100]}' if err else 'MATCH (fresh NMR under the limit at the same OS)'))
        if err: bad.append(f'{bn}: {err}')
    if seen == 0: bad.append('no verify_cpp / audit4b / cpu evidence cited, nothing to re-run')
    print('\n'.join(lines))
    for b in bad: print('freeze      FAIL ' + b[:240])
    wait = re.search(r'^=> PASS KÈM (\d+) ACCEPT CHƯA DUYỆT', last)       # only --allow-accept lets such a check through: the verdict says so, as `check` does
    if bad: print(f'=> NOT FROZEN ({len(bad)})'); sys.exit(EXIT_FAIL)
    if wait:
        print(f'freeze      {wait.group(1)} ACCEPT line(s) no human approved: a person writes `<file><TAB><sha256>` rows in a file outside the Project, then `freeze --approvals FILE`')
        print(f'=> FROZEN WITH {wait.group(1)} UNAPPROVED ACCEPT'); sys.exit(EXIT_ACCEPT_PENDING)
    print('=> FROZEN'); sys.exit(EXIT_PASS)
