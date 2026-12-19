"""gmk.gate — check, lock, init, release_verdict_bad. Tách từ gmk.py (0.13.8, Bước 2 / 1B); logic giữ nguyên."""
import math, os, re, shutil, subprocess, sys
from gmk.core import (
    json_schema_v1, usage_exit,CURVE_TYPES, ART, EXIT_ACCEPT_PENDING, EXIT_FAIL, EXIT_PASS, EXIT_TOOL_ERROR,
                      curve_evidence_err, lib_cards, HERE, KIT, VERSION, dsp_stamp, find_ledger,
                      gate_cfg, last_block, load_manifest, manifest_scan, net_rows, parse_dsp_stamp, run_cmd, section, sha)
from gmk.anchor import parse_targets
from gmk.spice import lib_tags
from gmk.sources import _sources_audit
from gmk.admin import _cap_audit
import audit_netlist

def _pfloat(s):
    try:
        v = float(s)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None

def _has_valid_accept(path, decisions_text):
    bn = os.path.basename(path)
    fsha = sha(path, 8)
    scope = last_block(decisions_text) if '## Block' in decisions_text else decisions_text
    scope_clean = re.sub(r'```.*?```', '', scope, flags=re.S)
    m_acc = re.search(
        r'^\s*[-*]?\s*ACCEPT\s+(?:[\w./\\-]+[/\\])?' + re.escape(bn)
        + r'\s+sha256=([0-9a-f]{8,64})\s*[:\u2014-]\s*\S.{14,}$',
        scope_clean, re.M | re.I,
    )
    return bool(m_acc and m_acc.group(1)[:8].lower() == fsha.lower())

def _inside(root, path):
    r = os.path.realpath(root); p = os.path.realpath(path)
    return p == r or p.startswith(r + os.sep)

def _load_approvals(root, path_arg=None):
    """Load external APPROVALS.tsv -> list of (target_norm, sha_hex_lower)."""
    if not path_arg: return []     # 0.16.2: no implicit <root>/APPROVALS.tsv (the agent writes inside the Project); the human passes --approvals FILE
    ap = path_arg
    if not os.path.isfile(ap): return []
    if _inside(root, ap): return []     # a file inside the Project tree is agent-writable: ignored (check reports it)
    rows = []
    for raw in open(ap, encoding='utf8', errors='replace'):
        l = raw.strip()
        if not l or l.startswith('#'): continue
        c = [x.strip() for x in l.split('\t')]
        if len(c) < 2: continue
        if c[0].lower() in ('file', 'path', 'evidence') and c[1].lower().startswith('sha'): continue
        if re.fullmatch(r'[0-9a-fA-F]{8,64}', c[1]):
            rows.append((c[0].replace('\\', '/'), c[1].lower()))
    return rows

def _norm_rel_path(p):
    if not p:
        return None
    p = p.replace('\\', '/').strip()
    if not p or os.path.isabs(p) or p.startswith('/') or re.match(r'^[A-Za-z]:', p):
        return None
    n = os.path.normpath(p).replace('\\', '/')
    if n in ('', '.', '..') or n.startswith('../') or n.startswith('/'):
        return None
    return n

def _is_externally_approved(root, target_tok, approvals):
    if not approvals or not target_tok: return False
    norm = _norm_rel_path(target_tok)
    if norm is None: return False
    bn = os.path.basename(norm)
    fp = os.path.join(root, norm)
    if not os.path.isfile(fp):
        # try basename in root
        fp2 = os.path.join(root, bn)
        if os.path.isfile(fp2): fp = fp2
        else: return False
    actual64 = sha(fp, 64).lower()
    for a_path, a_sha in approvals:
        a_norm = _norm_rel_path(a_path)
        if a_norm is not None and a_norm == norm:
            if actual64.startswith(a_sha):
                return True
    return False

def _is_partitioned_dsp(root, cfg):
    for d_ in cfg.get('dsp', []):
        p = os.path.join(root, d_.split('@')[0])
        if not os.path.isfile(p): continue
        txt = open(p, encoding='utf-8', errors='replace').read()
        l1 = txt.splitlines()[0] if txt else ''
        if (re.match(r'^//\s*GENERATED\s+by\s+gmk\s+\S+\s+dk\s+partition\s*\|', l1)
                and re.search(r'\|\s*partitioned\s+@\s+\S+', txt)
                and re.search(r'"\w+_S1"', txt) and re.search(r'"\w+_S2"', txt)):
            return True
    return False

def _validate_verify_cpp(body, bn, is_partitioned=False, accepted=False):
    if re.search(r'^#\s*mode:\s*monolithic\b', body, re.M):
        is_partitioned = False
    null_lim = -60.0 if is_partitioned else -120.0
    errs = []
    if not (re.search(r'compile\s*:\s*PASS', body) and re.search(r'\bPASS\b', body)):
        errs.append(f'{bn} missing tool PASS output (compile : PASS)')
        return errs
    null_hits = 0
    for l in body.splitlines():
        s = l.strip()
        if not s or s.startswith('#'): continue
        if re.match(r'oracle\s+wav\b', s, re.I):
            mn = re.search(r'\bnull\s+([^\s]+)\s*dB', s, re.I)
            nv = _pfloat(mn.group(1)) if mn else None
            if nv is None or nv > -60.0:
                errs.append(f'{bn} oracle wav numeric null invalid or > -60.0 dB ({s[:80]!r})')
            mg = re.search(r'\bgain_diff\s+([^\s]+)\s*dB', s, re.I)
            if mg and _pfloat(mg.group(1)) is None:
                errs.append(f'{bn} oracle wav non-finite gain_diff ({s[:80]!r})')
            mg2 = re.search(r'\bgain\s+([^\s]+)(?:\s|$)', s, re.I)
            if mg2:
                gv = _pfloat(mg2.group(1))
                if gv is None or gv <= 0.0:
                    errs.append(f'{bn} oracle wav gain invalid or <= 0 ({s[:80]!r})')
            continue
        if re.match(r'oracle\s+ngspice\b', s, re.I):
            md = re.search(r'\bdiff\s+([^\s]+)\s*dB', s, re.I)
            dv = _pfloat(md.group(1)) if md else None
            if dv is None or abs(dv) > 0.1:
                errs.append(f'{bn} oracle ngspice gain diff invalid or > 0.1 dB ({s[:80]!r})')
            mh = re.search(r'max\s+harm\s+diff[^)]*\)\s*([^\s]+)\s*dB', s, re.I)
            mr = re.search(r'max\s+residual\s+([^\s]+)\s*dBc', s, re.I)
            hv = _pfloat(mh.group(1)) if mh else None
            rv = _pfloat(mr.group(1)) if mr else None
            if hv is None or rv is None or not (hv <= 1.0 or rv <= -70.0):
                errs.append(f'{bn} oracle ngspice harmonic/residual exceeds threshold ({s[:80]!r})')
            continue
        mn = re.search(r'\bnull\s+([^\s]+)\s*dB', s, re.I)
        if mn:
            null_hits += 1
            nv = _pfloat(mn.group(1))
            if nv is None or nv > null_lim:
                errs.append(f'{bn} numeric null {mn.group(1)!r} dB exceeds {null_lim:.1f} dB threshold')
            mt = re.search(r'\((?:PASS|FAIL)\s*<=\s*([^\s)]+)\s*dB\)', s, re.I)
            if mt:
                tv = _pfloat(mt.group(1))
                if tv is None or tv > null_lim:
                    errs.append(f'{bn} tampered null threshold <= {mt.group(1)!r} dB (must be <= {null_lim:g})')
        mdc = re.search(r'\bdc\s+([^\s]+)\s*V\b', s)
        if mdc:
            dcv = _pfloat(mdc.group(1))
            if dcv is None or abs(dcv) > 1e-4:
                errs.append(f'{bn} numeric dc {mdc.group(1)!r} V exceeds 1e-4 V threshold')
            mtd = re.search(r'\bdc\s+[^\s]+\s*V\s*\((?:PASS|FAIL)\s*<=\s*([^\s)]+)\)', s)
            if mtd:
                tdv = _pfloat(mtd.group(1))
                if tdv is None or tdv > 1e-4:
                    errs.append(f'{bn} tampered dc threshold <= {mtd.group(1)!r} V (must be <= 1e-4)')
    if null_hits == 0:
        errs.append(f'{bn} missing numeric null <val> dB measurement')
    # 0.16.22: the independent ngspice cross-check is REQUIRED evidence (a missing line used to pass: C++ DK vs Python DK share one model, so only ngspice is independent)
    if not accepted and not re.search(r'^\s*oracle\s+ngspice\s*:', body, re.M | re.I):
        errs.append(f'{bn} missing `oracle ngspice:` line (run `dk verify-cpp --oracle-spice`; ngspice is the independent check)')
    return errs

def _validate_audit4b(body, bn, accepted=False):
    errs = []
    if not ('=== 4B vs 4A ORACLE' in body or re.search(r'^=>\s*(PASS|BỎ QUA|SỬA)\b', body, re.M)):
        errs.append(f'{bn} missing audit-4b oracle comparison output')
        return errs
    metric_hits = 0
    for l in body.splitlines():
        s = l.strip()
        if not s or s.startswith('#'): continue
        # Check whether this specific row claims PASS / BỎ QUA (a forged passing claim cannot be excused by ACCEPT)
        claims_ok = bool(re.search(r'\bPASS\b|BỎ QUA', s))
        skip_err = accepted and not claims_ok
        # Null line
        mn = re.search(r'Null\s*\(B-A re A rms\)\s+([^\s]+)\s*dB', s)
        if mn:
            metric_hits += 1
            if not skip_err:
                nv = _pfloat(mn.group(1))
                if nv is None:
                    errs.append(f'{bn} non-finite audit4b Null ({s[:80]!r})')
                else:
                    eff = nv
                    mph = re.search(r'lệch pha\s+([-+0-9.eE]+)°.*dư sau bù gain\+pha\s+([^\s]+)\s*dB', s)
                    if mph:
                        phv = _pfloat(mph.group(1)); rv = _pfloat(mph.group(2))
                        if phv is None or rv is None:
                            errs.append(f'{bn} non-finite phase/residual null ({s[:80]!r})')
                        elif abs(phv) < 5.0:
                            eff = rv
                    if eff > -60.0:
                        errs.append(f'{bn} numeric audit4b null {eff:.2f} dB > -60.0 dB threshold')
            continue
        # Gain tuyệt đối B/A
        mg = re.search(r'Gain tuyệt đối B/A\s+([^\s]+)\s*dB', s)
        if mg:
            metric_hits += 1
            if not skip_err:
                gv = _pfloat(mg.group(1))
                if gv is None or abs(gv) > 0.5:
                    errs.append(f'{bn} numeric audit4b abs gain {mg.group(1)!r} dB exceeds +-0.5 dB')
            continue
        # Harmonics H<k> A / B dBc
        mh = re.match(r'H(\d+)\s+([^\s/]+)\s*/\s*([^\s]+)\s*dBc', s)
        if mh:
            metric_hits += 1
            if not skip_err:
                k = int(mh.group(1))
                va, vb = _pfloat(mh.group(2)), _pfloat(mh.group(3))
                if va is None or vb is None:
                    errs.append(f'{bn} non-finite H{k} harmonic ({s[:80]!r})')
                elif k >= 2:
                    floor = -60.0 - 20.0 * math.log10((k * k) / 4.0)
                    if max(va, vb) >= floor:
                        if abs(va - vb) > 6.0:
                            errs.append(f'{bn} numeric H{k} diff {abs(va - vb):.2f} dB > 6.0 dB (floor {floor:.1f} dBc)')
                        if k % 2 == 0 and 'lệch dấu' in s:
                            errs.append(f'{bn} even-order H{k} sign flip above floor')
            continue
        # Spur không hài (alias)
        ms = re.search(r'Spur không hài \(alias\)\s+([^\s]+)\s*@([^\s]+)\s*Hz\s*/\s*([^\s]+)\s*@([^\s]+)\s*Hz\s*dBc', s)
        if ms:
            metric_hits += 1
            if not skip_err:
                sa, fa, sb, fb = (_pfloat(ms.group(i)) for i in (1, 2, 3, 4))
                if None in (sa, fa, sb, fb):
                    errs.append(f'{bn} non-finite spur measurement ({s[:80]!r})')
                elif max(sa, sb) >= -80.0 and (sb - sa) > 6.0 and fb <= 20000.0:
                    errs.append(f'{bn} numeric audible spur {sb:.1f} @{fb:.0f} Hz vs {sa:.1f} dBc exceeds +6 dB / -80 dBc floor')
    if metric_hits == 0:
        errs.append(f'{bn} missing numeric audit4b measurements (Null, Gain, H<k>, or Spur)')
    # 0.16.22: each level block must carry its own Null, abs Gain and >= 2 harmonic rows (deleting the H rows used to pass: only `Null` was required)
    blocks_ = re.split(r'^===\s*4B\s+vs\s+4A\s+ORACLE\b.*$', body, flags=re.M)[1:]
    for bi_, blk_ in enumerate(blocks_, 1):
        body_l_ = [l_.strip() for l_ in blk_.splitlines() if l_.strip() and not l_.lstrip().startswith('#')]
        n_null_ = sum(bool(re.search(r'Null\s*\(B-A re A rms\)\s+\S+\s*dB', l_)) for l_ in body_l_)
        n_gain_ = sum(bool(re.search(r'Gain tuyệt đối B/A\s+\S+\s*dB', l_)) for l_ in body_l_)
        n_h_ = sum(bool(re.match(r'H\d+\s+\S+\s*/\s*\S+\s*dBc', l_)) for l_ in body_l_)
        if n_null_ < 1 or n_gain_ < 1 or n_h_ < 2:
            errs.append(f'{bn} level block {bi_} incomplete: Null {n_null_}, abs Gain {n_gain_}, H rows {n_h_} (need 1, 1, >= 2)')
    return errs

# 0.16.26: V Doan 16/12: "no threshold, as light as possible". 25 % was a FAIL that a busy computer decided (one binary: 25.1 % and 28.4 % an hour apart) and that no
# 7-transistor preamp in clip could meet. A FAIL now means: does not play in real time. Above CPU_WARN the check says so in plain sight. 192 kHz hosts: WARN only.
CPU_WARN, CPU_FAIL = 25.0, 95.0

def cpu_heavy(body):
    v = [(float(p), float(f)) for p, f in re.findall(r'([0-9.]+)\s*%\s*@\s*([0-9.]+)\s*k', '\n'.join(l for l in body.splitlines() if not l.lstrip().startswith('#'))) if float(p) > CPU_WARN]
    return f'{len(v)} point(s) above {CPU_WARN:g} % of one core, worst {max(v)[0]:g} % @ {max(v)[1]:g}k: lighter = lower --os if os-pick allows it, or --linearize a part that barely moves' if v else ''

def _validate_cpu(body, bn, max_pct=CPU_FAIL):
    errs = []
    max_ns = (1e9 / 48000.0) * (max_pct / 100.0)
    data_body = '\n'.join(l for l in body.splitlines() if l.strip() and not l.lstrip().startswith('#'))
    ns_vals = re.findall(r'([^\s(]+)\s*ns/(?:stereo_)?spl\b', data_body)
    pct_vals = re.findall(r'([^\s(]+)%\s*@\s*([0-9.]+)\s*k', data_body)
    ss_vals = re.findall(r'([^\s(]+)\s*s/s\b', data_body)
    cpu_vals = re.findall(r'([0-9.]+)\s*%\s*CPU\b', data_body)      # `5.01% CPU` (cpu_bench output): was never read
    if not (ns_vals or pct_vals or ss_vals or cpu_vals):
        errs.append(f'{bn} missing CPU measurement (ns/spl, % @ fs, or s/s)')
        return errs
    for raw in ns_vals:
        v = _pfloat(raw)
        if v is None or v <= 0.0 or v > max_ns:
            errs.append(f'{bn} CPU {raw} ns/spl invalid or exceeds real-time ceiling {max_ns:.1f} ns/spl ({max_pct:g}% @ 48k)')
    for raw_p, raw_fs in pct_vals:
        vp = _pfloat(raw_p)
        if vp is None or vp < 0.0 or (vp > max_pct and (_pfloat(raw_fs) or 0.0) <= 96.0):
            errs.append(f'{bn} CPU {raw_p}% @ {raw_fs}k invalid or exceeds {max_pct:g}% ceiling')
    for raw_c in cpu_vals:
        vc = _pfloat(raw_c)
        if vc is None or vc < 0.0 or vc > max_pct:
            errs.append(f'{bn} CPU {raw_c}% CPU invalid or exceeds {max_pct:g}% ceiling')
    for raw_s in ss_vals:
        vs = _pfloat(raw_s)
        if vs is None or vs <= 0.0 or vs > (max_pct / 100.0):
            errs.append(f'{bn} CPU {raw_s} s/s invalid or exceeds {max_pct / 100.0:.2f} s/s ({max_pct:g}% ceiling)')
    return errs

def _validate_pluginval(body, bn):
    errs = []
    if not (re.search(r'Strictness level:\s*10\b', body) and re.search(r'^SUCCESS\s*$', body, re.M)):
        errs.append(f'{bn} missing pluginval strictness 10 SUCCESS')
    failed_lines = [l.strip() for l in body.splitlines()
                    if re.search(r'\bFAILED\b', l) and not re.search(r'\b0\s+FAILED\b', l)]
    if failed_lines:
        errs.append(f'{bn} pluginval contains {len(failed_lines)} FAILED line(s) (e.g. {failed_lines[0][:60]!r})')
    return errs

def release_verdict_bad(path, decisions_text):
    """L45/C1/C3. -> [msg] for an evidence file holding a failing/incomplete verdict line unless ACCEPTed in the last block of DECISIONS.md with matching sha256."""
    body = open(path, encoding='utf8', errors='replace').read()
    hits = []
    for l in body.splitlines():
        s = l.strip()
        if s.startswith('# diag'): continue        # 0.16.14: the full-band null of audit-4b is printed as a diagnostic copy (not gated); only the gated verdict counts
        if (re.match(r'=>\s*(S[ỬUƯ]A|FAIL)\b', s, re.I) or re.match(r'FAIL\b', s)
                or re.search(r'\(FAIL[:)\s]', s) or re.search(r':\s*FAIL\b', s)
                or re.match(r'rc=-?[1-9]', s) or 'verdict SỬA' in s
                or re.match(r'FAILED\b', s) or re.search(r'(?<!\d )\bFAILED:', s) or re.search(r'\bFailed to run\b', s, re.I)
                or re.search(r'\bsegmentation fault\b|\bcore dumped\b|AddressSanitizer|runtime error:', s, re.I)
                or re.search(r'oracle\s+\w+\s*:\s*(?:FAIL|NOT RUN)\b', s, re.I)
                or re.search(r'\bNOT RUN\b', s)):
            hits.append(s)
        else:
            mm = re.search(r'Mutation score:\s*(\d+)\s*/\s*(\d+)', s)
            if mm and mm.group(1) != mm.group(2):
                hits.append(s)
    if not hits: return []
    bn = os.path.basename(path)
    fsha = sha(path, 8)
    scope = last_block(decisions_text) if '## Block' in decisions_text else decisions_text
    scope_clean = re.sub(r'```.*?```', '', scope, flags=re.S)
    m_acc = re.search(
        r'^\s*[-*]?\s*ACCEPT\s+(?:[\w./\\-]+[/\\])?' + re.escape(bn)
        + r'\s+sha256=([0-9a-f]{8,64})\s*[:\u2014-]\s*\S.{14,}$',
        scope_clean, re.M | re.I,
    )
    if m_acc and m_acc.group(1)[:8].lower() == fsha.lower():
        return []
    return [f'{bn} holds {len(hits)} failing verdict line(s) (e.g. {hits[0][:60]!r}); fix it or write `ACCEPT {bn} sha256={fsha}: <reason>` in the last block of DECISIONS.md']


def _emit_cfgs(lines):
    """0.16.30: every `// NAME: --set ... | M ..` config line of a `dk emit` header. It read only the first 60 lines, i.e. the first 4-5 configs of a product
    with a switch matrix (AB528: 18 configs, 11 lines each), so the release re-emit built a 4-config header and always differed."""
    return [f'{n}={s}' for n, s in re.findall(r'^//\s*(\w+):\s*--set\s+(.*?)\s*\|\s*M\s', '\n'.join(lines), re.M)]

def _regen_generated(root, cfg, netp):
    """0.16.2: a DSP header written by `gmk dk emit` is re-emitted from the netlist and compared line by line (line 2 = relative
    paths, and the kit version in line 1, are ignored; the sha of models/map in line 2 are compared with the files on disk).
    Needs Gate `- emit: <header> --in A,B --out C,D [--board B] [--close ..]`. -> [error]."""
    import tempfile
    errs = []
    emit = cfg.get('emit') or []
    for d_ in cfg.get('dsp', []):
        rel = d_.split('+')[0].split('@')[0]; hp = os.path.join(root, rel)
        if not os.path.isfile(hp): continue
        lines = open(hp, encoding='utf-8', errors='replace').read().splitlines()
        if not lines or not re.match(r'^//\s*GENERATED by gmk \S+ dk emit\b', lines[0]): continue
        if rel not in emit:
            errs.append(f'{rel} is generated by dk emit but Gate has no `- emit: {rel} --in A,B --out C,D` (a release re-emits it from the netlist and compares)'); continue
        args = emit[emit.index(rel) + 1:]
        for i, x in enumerate(args):
            if x.endswith('.h') and i: args = args[:i]; break
        m1 = re.search(r'\|\s*models\s+(\S+)\s+([0-9a-f]{8})\s*\|\s*map\s+(\S+)\s*\|', lines[0])
        if not m1: errs.append(f'{rel}: header line 1 has no `models <lib> <sha8> | map <file>` fields'); continue
        lib_p, lib_s, map_p = m1.group(1), m1.group(2), m1.group(3)
        if not os.path.isfile(os.path.join(root, lib_p)) or not os.path.isfile(os.path.join(root, map_p)):
            errs.append(f'{rel}: models/map named in the header are missing ({lib_p}, {map_p})'); continue
        if sha(os.path.join(root, lib_p), 8) != lib_s: errs.append(f'{rel}: STALE models {lib_p} changed since emit ({lib_s}->{sha(os.path.join(root, lib_p), 8)})')
        circ = {k: v for k, v in re.findall(r'\|\s*(rs|load|gnd)\s+([^|]+?)\s*(?=\||$)', lines[2] if len(lines) > 2 else '')}
        cfgs = _emit_cfgs(lines)
        if not cfgs: errs.append(f'{rel}: no `// NAME: --set ...` config line in the header'); continue
        stem = os.path.basename(rel)
        name = stem[:-5] if stem.endswith('_dk.h') else stem[:-2]
        cmd = [sys.executable, '-I', os.path.join(HERE, 'gmk.py'), 'dk', 'emit', os.path.relpath(netp, root), '--models', lib_p, '--map', map_p,
               '--config', ';'.join(cfgs), '--name', name] + args
        for k in ('rs', 'load', 'gnd'):
            if k in circ: cmd += [f'--{k}', circ[k]]
        with tempfile.TemporaryDirectory(prefix='gmk_regen_') as td:
            r = subprocess.run(cmd + ['--outdir', td], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300, cwd=root)
            gp = os.path.join(td, stem)
            if r.returncode != 0 or not os.path.isfile(gp):
                errs.append(f'{rel}: re-emit failed rc={r.returncode}: {(r.stderr or r.stdout).strip()[-160:]}'); continue
            new = open(gp, encoding='utf-8', errors='replace').read().splitlines()
        norm = lambda L: [re.sub(r'gmk \S+ dk emit', 'gmk X dk emit', L[0])] + L[2:]
        if norm(new) != norm(lines):
            n_diff = next((i for i, (x, y) in enumerate(zip(norm(new), norm(lines))) if x != y), min(len(new), len(lines)))
            errs.append(f'{rel}: differs from a fresh `dk emit` of the netlist (first difference at line {n_diff + 2}); the header was edited or is stale')
    return errs

def _release_stages(root, dec):
    """S0-S2 stage gate (gmk stage) as part of --release: -> [error]."""
    from gmk.stage import evaluate_stages
    res = evaluate_stages(root, dec)
    return [f'stage {k} FAIL: {"; ".join(map(str, v.get("issues") or ["not passed"]))[:200]}' for k, v in res['stages'].items() if not v.get('pass')]

def _bridge_gate(root, net_sha=None, cur_dsp=None, ledger=''):
    """0.16.14: a product made with `dk bridge` (CompModel.h has GMK_DK_BRIDGE) needs (1) an os-pick result whose OS <= the product's kOs and
    (2) audit-4b evidence at >= 2 test frequencies (1 kHz alone hides alias: it lands on the harmonics). -> (n, [problems]); n = 0 if not a bridge product.
    0.16.15: a file counts only if it was made on the locked netlist (and, for audit-4b, on the DSP source that ships) and holds no failing verdict:
    before, an os-pick of another circuit or a 5 kHz audit ending in `=> SỬA` satisfied this gate."""
    import glob
    rd = lambda f: open(f, encoding='utf8', errors='replace').read()
    cm = [f for f in glob.glob(os.path.join(root, '**', 'CompModel.h'), recursive=True) if 'GMK_DK_BRIDGE' in rd(f)[:400]]
    if not cm: return 0, []
    m = re.search(r'kOs\s*=\s*(\d+)', rd(cm[0])); k_os = int(m.group(1)) if m else 0
    bad = []; ev = os.path.join(root, 'evidence'); skipped = []
    def on_net(f, body):
        m_ = re.search(r'netlist\s+\S+\s+sha256\s+([0-9a-f]{8})', body)
        if m_ and net_sha and m_.group(1) == net_sha[:8]: return True
        skipped.append(f'{os.path.basename(f)} (netlist {m_.group(1) if m_ else "not stated"}, locked {net_sha})'); return False
    use = []
    m_l = re.search(r'^\s*[-*]?\s*emit:.*?--linearize[ =]+(\S+)', re.sub(r'```.*?```', '', ledger, flags=re.S), re.M)
    lin = ','.join(sorted(m_l.group(1).strip('`').split(','))) if m_l else ''      # 0.16.24: a linearised product must be the product os-pick measured
    for f in sorted(glob.glob(os.path.join(ev, 'os_pick*.txt'))):
        body = rd(f); hits = [int(x) for x in re.findall(r'^=> os-pick: use --os (\d+)', body, re.M)]
        if hits and on_net(f, body):
            mp = re.findall(r'^product: .*\| --linearize (\S+) \(Oracle: full circuit\)', body, re.M)          # the last one is what os-pick ended with
            lin_f = ','.join(sorted(mp[-1].split(','))) if mp and mp[-1] != '-' else ''
            if lin_f != lin: skipped.append(f'{os.path.basename(f)} (measured --linearize {lin_f or "-"}, product has --linearize {lin or "-"}: build with what os-pick printed and write the same --linearize on the `- emit:` line of DECISIONS)'); continue
            use += hits
    if not use: bad.append('bridge product without evidence/os_pick*.txt of the locked netlist holding `=> os-pick: use --os N` (run `gmk.py os-pick`)')
    elif k_os < max(use): bad.append(f'product kOs {k_os} < os-pick result {max(use)}')
    elif k_os > max(use): bad.append(f'product kOs {k_os} > os-pick result {max(use)}: heavier than anyone can hear (dk bridge --os {max(use)})')      # 0.16.27: the product must be the lightest one
    fq = set()
    for f in sorted(glob.glob(os.path.join(root, '**', 'audit4b*.txt'), recursive=True)):
        if 'superseded' in os.path.relpath(f, root).split(os.sep): continue
        body = rd(f); fr = set(re.findall(r', ([0-9.]+) Hz @ -?[0-9.]+ dBu, Oracle', body))
        if not fr or not on_net(f, body): continue
        if cur_dsp is not None and parse_dsp_stamp(body) != cur_dsp: skipped.append(f'{os.path.basename(f)} (STALE dsp source)'); continue
        if release_verdict_bad(f, ledger) or _validate_audit4b(body, os.path.basename(f)): skipped.append(f'{os.path.basename(f)} (failing verdict)'); continue
        fq |= fr
    if len(fq) < 2: bad.append(f'audit-4b evidence covers {len(fq)} test frequency (need >= 2, e.g. --f 1000 and --f 5000)')
    # 0.16.19: plugin facts of a product that a circuit engineer builds without reading C++: whole product in stereo (verify-cpp measures one mono core), and pluginval
    cpu = [f for f in glob.glob(os.path.join(root, '**', 'cpu*.txt'), recursive=True) if 'superseded' not in os.path.relpath(f, root).split(os.sep)]
    cpu_ok = [rd(f) for f in cpu if 'stereo' in rd(f).lower() and (cur_dsp is None or parse_dsp_stamp(rd(f)) == cur_dsp)]
    if not cpu_ok:
        bad.append('no stereo CPU of the current product (run `gmk.py os-pick ... --dsp dsp`: writes evidence/cpu_product.txt)')
    else:
        has_clip = any(re.search(r'(?:clip|2\.00\s*FS)', b, re.I) for b in cpu_ok)
        has_15k = any(re.search(r'15\s*kHz', b, re.I) for b in cpu_ok)
        if not has_clip or not has_15k:
            bad.append('stereo CPU missing clip (2.00 FS) or 15 kHz measurement (re-run `gmk.py os-pick --cpu-only --dsp dsp`)')
        for b in cpu_ok:
            for em in _validate_cpu(b, 'cpu_product.txt'):
                bad.append(em)
    pv = [f for f in glob.glob(os.path.join(root, '**', 'pluginval*'), recursive=True) if os.path.isfile(f) and f.lower().endswith(('.txt', '.log'))]
    pv_ok = [f for f in pv if not _validate_pluginval(rd(f), '')]
    if not pv_ok: bad.append('no pluginval strictness 10 SUCCESS log (evidence/pluginval*.txt)')
    elif cur_dsp is not None and not any(parse_dsp_stamp(rd(f)) == cur_dsp for f in pv_ok):      # 0.16.24: a log of an earlier build used to count
        bad.append('pluginval log is not of the current DSP source (write it as in S4: `gmk.py dsp-stamp > evidence/pluginval.txt`, then pluginval >> it)')
    if bad and skipped: bad.append('not counted: ' + '; '.join(skipped[:4]))
    return 1, bad

def cmd_check(a):
    """gmk.py check [--root P] [--decisions F] [--release] [--allow-accept] [--approvals FILE] [--json]
    Machine gate + handoff block. --release adds: no PROXY model in lib:, no PLACEHOLDER fixture, dsp: declared,
    last block fully filled, S5-step-3 evidence files cited (verify_cpp*, audit4b*, cpu*, pluginval* if a .vst3 is cited).
    Unapproved ACCEPT entries in --release exit rc=2 (ACCEPT_PENDING) unless --allow-accept or matching APPROVALS.tsv."""
    global JSON_OUT
    a = list(a)
    rel_gate = '--release' in a; JSON_OUT = '--json' in a; allow_accept = '--allow-accept' in a
    approvals_path = None
    if '--approvals' in a:
        ai = a.index('--approvals'); approvals_path = a[ai + 1]; del a[ai:ai + 2]
    a = [x for x in a if x not in ('--release', '--json', '--allow-accept')]
    root = a[a.index('--root') + 1] if '--root' in a else '.'
    out, bad, todo = [], 0, []
    unapproved_acc = 0
    def line(k, v, ok):
        nonlocal bad
        out.append(f'{k:11s} {v}'); bad += ok is False
    man = os.path.join(KIT, 'MANIFEST')
    diff = [p for p, h in (l.split() for l in open(man) if l.strip())
            if not os.path.exists(os.path.join(KIT, p)) or sha(os.path.join(KIT, p)) != h] if os.path.exists(man) else ['MANIFEST']
    if os.path.exists(man):
        listed = {l.split()[0] for l in open(man) if l.strip()}
        diff += sorted(f'{u} (unlisted)' for u in manifest_scan() - listed)
    line('kit', f'{VERSION} ' + ('MANIFEST ok' if not diff else f'FAIL changed: {" ".join(diff)}'), not diff)
    if os.path.exists(os.path.join(root, 'AGENTS.md')):
        out.append(f'{"note":11s} AGENTS.md trong Project là bản sao cũ; luật nằm ở plugin, xoá được')
    dec, err = find_ledger(root, a[a.index('--decisions') + 1] if '--decisions' in a else None)
    if err: line('DECISIONS', err, False); return finish(out, bad, todo)
    line('DECISIONS', os.path.basename(dec), True)
    text = open(dec, encoding='utf8').read()
    text_no_fence = re.sub(r'```.*?```', '', text, flags=re.S)
    approvals = _load_approvals(root, approvals_path)
    if approvals_path and os.path.isfile(approvals_path) and _inside(root, approvals_path):
        line('ACCEPT', f'FAIL --approvals {approvals_path} is inside the Project tree (agent-writable); keep it outside {root}', False)
    for acc_l in re.findall(r'^\s*[-*]?\s*(ACCEPT(?:_SRC)?\b.*)$', text_no_fence, re.M | re.I):
        acc_s = acc_l.strip()
        m_a = re.match(r'ACCEPT\s+(\S+)\s+sha256=([0-9a-f]{8,64})\b', acc_s, re.I)
        approved = bool(m_a and _is_externally_approved(root, m_a.group(1), approvals))
        if approved:
            line('ACCEPT', acc_s + ' [APPROVED via APPROVALS.tsv]', True)
        else:
            unapproved_acc += 1
            line('ACCEPT', acc_s, True)
    cfg = gate_cfg(text)
    maps = sorted({os.path.join(root, m) for m in (cfg.get('map') or [])} | {os.path.join(root, f) for f in os.listdir(root) if re.fullmatch(r'sync_map.*\.tsv', f)}
                  | {os.path.join(root, d.split('+')[1].split('@')[0]) for d in (cfg.get('dsp') or []) if '+' in d})
    tags = {}
    for m in maps:
        if not os.path.exists(m): line('fixture', f'FAIL map {os.path.relpath(m, root)} missing', False); continue
        for l in open(m, encoding='utf8'):
            c = l.rstrip('\n').split('\t')
            if len(c) >= 2 and c[1].strip() == '-' and not c[0].startswith('#'):
                t = next((k for k in ('PLACEHOLDER', 'PROXY', 'UNVERIFIED') if k in ' '.join(c[2:]).upper()), 'có nguồn')
                tags.setdefault(t, []).append(c[0])
    if tags: out.append(f'{"fixture":11s} ' + ' | '.join(f'{k} {len(v)}' + (f' ({" ".join(v[:6])})' if k != 'có nguồn' else '') for k, v in sorted(tags.items())))
    if rel_gate and 'PLACEHOLDER' in tags: line('release', f'FAIL PLACEHOLDER fixture in --release: {" ".join(tags["PLACEHOLDER"][:8])}', False)
    src_path = os.path.join(root, (cfg.get('sources') or ['sources/manifest.tsv'])[0])
    has_manifest = bool(cfg.get('sources')) or os.path.exists(src_path)
    manifest, m_errs = load_manifest(src_path, root) if has_manifest else ({}, [])
    kit_ledger = load_manifest(os.path.join(HERE, 'sources', 'manifest.tsv'), HERE)[0]   # ids of kit models (audio_std.lib)
    if has_manifest:
        src_rel_disp = os.path.relpath(src_path, root).replace(os.sep, '/')
        line('sources', f'{src_rel_disp}: ' + (f'PASS ({len(manifest)} entries)' if not m_errs else 'FAIL ' + ' | '.join(m_errs)), not m_errs)
    proxy_lib = []
    if rel_gate and not cfg.get('lib'):
        line('release', 'FAIL no lib: in Gate (a release requires spice/models.lib in Gate)', False)
    for lp in cfg.get('lib') or []:                       # Gate `lib:` = SPICE model library(ies): every model needs a sourced tag
        lpp = os.path.join(root, lp)
        if not os.path.exists(lpp): line('models', f'FAIL lib {lp} missing', False); continue
        by, s_errs = {}, []
        for n_, t_ in sorted(lib_tags(lpp).items()):
            st_ = t_['status'] if t_['status'] and t_['src'] else 'UNTAGGED'
            by.setdefault(st_, []).append(n_)
            if has_manifest and st_ != 'UNTAGGED':
                sid = t_['src']
                if sid not in manifest and sid not in kit_ledger:
                    s_errs.append(f'{n_}: src={sid} not in manifest (Project or kit)')
                elif st_ == 'VERIFIED':
                    ent = manifest.get(sid) or kit_ledger[sid]
                    if ent['kind'] != 'file': s_errs.append(f'{n_}: VERIFIED requires kind=file (got {ent["kind"]})')
                    if not ent['page'] or ent['page'] == '-': s_errs.append(f'{n_}: VERIFIED requires page/coord in manifest')
        msg = f'{lp}: ' + ' | '.join(f'{k} {len(v)}' + (f' ({" ".join(v[:6])})' if k != 'VERIFIED' else '') for k, v in sorted(by.items()))
        proxy_lib.extend(by.get('PROXY', []))                # --release: judged below, once the netlist says which board uses them (L39)
        if 'UNTAGGED' in by: msg += '  FAIL: `* gmk: STATUS src=<source>` required'
        if s_errs: msg += '  FAIL: ' + '; '.join(s_errs)
        line('models', msg, 'UNTAGGED' not in by and not s_errs)
    # (gap entries are tracked in DECISIONS.md without arbitrary semicolon-count gating)
    rows = net_rows(text)
    net = (cfg.get('netlist') or [None])[0] or (rows[-1]['file'] if rows else None)
    if not net and rows and os.path.isdir(os.path.join(root, 'netlist')):
        cand = [os.path.join('netlist', f) for f in sorted(os.listdir(os.path.join(root, 'netlist'))) if f.endswith('.net')]
        net = next((c for c in cand if sha(os.path.join(root, c), 8) == rows[-1]['sha']), cand[0] if len(cand) == 1 else None)
    if not net: line('netlist', 'FAIL no netlist: run gmk.py lock <netlist.net>', False); return finish(out, bad, todo)
    netp = os.path.join(root, net)
    h = sha(netp, 8) if os.path.exists(netp) else None
    if rel_gate and proxy_lib and os.path.exists(netp):    # L39: a PROXY stand-in blocks a release only where the shipped model uses it (Gate `board:`); other boards (e.g. a VU meter) are listed, not hidden
        rows_n, _e = audit_netlist.read(netp); gb = set(cfg.get('board') or [])
        in_g = {v for (b_, _r), (_t, v, _p) in rows_n.items() if not gb or b_ in gb}; off = {}
        for (b_, r_), (_t, v, _p) in rows_n.items():
            if v in proxy_lib and v not in in_g: off.setdefault(v, set()).add(b_)
        hit = sorted(n_ for n_ in proxy_lib if n_ in in_g)
        if hit: line('release', f'FAIL PROXY model(s) used on the Gate board {"/".join(sorted(gb)) or "(all)"}: {" ".join(hit)}', False)
        if off: out.append(f'{"release":11s} PROXY off the Gate board (not in the shipped signal path): ' + '; '.join(f'{n_} on {"/".join(sorted(b_))}' for n_, b_ in sorted(off.items())))
        unused = sorted(n_ for n_ in proxy_lib if n_ not in in_g and n_ not in off)
        if unused: line('release', f'FAIL PROXY model(s) in the lib but used by no part: {" ".join(unused)} (remove them or use them)', False)
    if os.path.exists(netp):          # 0.14.1: VERIFIED <=> curve-check evidence, for the curve-checkable models the Gate board uses
        rows_v, _e = audit_netlist.read(netp); gb_v = set(cfg.get('board') or [])
        used_v = {v for (b_, _r), (_t, v, _p) in rows_v.items() if not gb_v or b_ in gb_v}
        v_err, v_ok = [], []
        for lp_ in cfg.get('lib') or []:
            lpp_ = os.path.join(root, lp_)
            if not os.path.exists(lpp_): continue
            cards_ = lib_cards(lpp_)
            for n_, t_ in sorted(lib_tags(lpp_).items()):
                if t_['status'] == 'VERIFIED' and n_ in used_v and cards_.get(n_, ('',))[0] in CURVE_TYPES:
                    e_ = curve_evidence_err(root, lpp_, n_)
                    (v_err.append(e_) if e_ else v_ok.append(n_))
        if v_err or v_ok: line('verified', (f'{len(v_ok)} model(s) with curve-check evidence' if not v_err else '') + ('FAIL ' + ' | '.join(v_err) if v_err else ''), not v_err)
    ok = bool(h and rows and rows[-1]['sha'] == h)
    old_row = next((r_ for r_ in rows[:-1] if r_['sha'] == h), None) if (h and rows and not ok) else None
    line('netlist', f'{rows[-1]["name"] if rows else "?"} {net} {h or "MISSING"}'
         + ('' if ok else f'  FAIL Gate `netlist: {net}` is the older locked {old_row["name"]} {h}; the last lock is {rows[-1]["name"]} '
                          f'{rows[-1]["sha"]} `{rows[-1]["file"] or "?"}`: point the Gate line at it (0.15.3)' if old_row
                          else '  FAIL file changed after lock (or not locked): gmk.py lock'), ok)
    def run(tool, *args):
        r = run_cmd([sys.executable, os.path.join(HERE, tool), *args], default_timeout=120.0, cwd=root)
        return r.returncode == 0, (r.stdout + r.stderr).strip().splitlines()
    if h:
        ok, o = run('audit_netlist.py', net)
        fail_txt = ' | '.join(x[5:] for x in o if x.startswith('FAIL '))[:400] or ' | '.join(o[-3:])[:400]
        line('audit', 'PASS' if ok else 'FAIL | ' + fail_txt, ok)
    for key_, sub_ in (('bom_args', 'bom-diff'), ('wire_args', 'wire-diff')):   # 0.14.1: S1 (netlist = schematic) re-run with the flags saved in the Gate
        if cfg.get(key_) and h:
            r_ = run_cmd([sys.executable, os.path.join(HERE, 'extra', 's1_check.py'), sub_, net, *cfg[key_]], default_timeout=120.0, cwd=root)
            o_ = (r_.stdout + r_.stderr).strip().splitlines()
            fail_s1 = ' | '.join(x for x in o_ if x.startswith('FAIL'))[:300] or f'rc {r_.returncode}'
            line('S1 ' + sub_.split('-')[0], f'{sub_} {" ".join(cfg[key_])}: ' + ('PASS' if r_.returncode == 0 else 'FAIL | ' + fail_s1), r_.returncode == 0)
    tgt_map = {}
    for tp_ in cfg.get('targets') or []:                   # 0.15.0: optional Layer 5 External Reality Anchor (`targets:` in Gate)
        tpp_ = os.path.join(root, tp_)
        trows_, terrs_ = parse_targets(tpp_, root, manifest if has_manifest else None, kit_ledger)
        if terrs_:
            line('anchor', f'{tp_}: FAIL ' + '; '.join(terrs_[:3]), False)
        else:
            nf_ = sum(1 for x in trows_ if x['role'] == 'fit'); nh_ = sum(1 for x in trows_ if x['role'] == 'holdout')
            tgt_map[os.path.normpath(tp_).replace('\\', '/')] = sha(tpp_, 8)   # 0.15.2: key = path relative to root (basename collided)
            line('anchor', f'{tp_}: {len(trows_)} row(s) (fit={nf_}, holdout={nh_})', True)
    board = (cfg.get('board') or [None])[0]
    for d in cfg.get('dsp') or []:
        d, at, b = d.rpartition('@') if '@' in d else (d, '', board)
        if at and not b: line('check_sync', f'FAIL "{d}@" has no board name', False); continue
        hdr, _, mp = d.partition('+')
        ok, o = run('check_sync.py', net, hdr, *([mp] if mp else []), *(['--board', b] if b else []))
        fails = [x for x in o if x.startswith(('FAIL', 'AMBIGUOUS'))]
        skip = [x for x in o if x.startswith('SKIPPED')]
        line('check_sync', f'{hdr}{"@" + b if b else ""}: {o[-1] if o else "no output"}'
             + ''.join(f'\n{"":12s}{x}' for x in (fails[:-1][:8] + skip[:8])), ok)
    if not cfg.get('dsp'):
        if rel_gate: line('release', 'FAIL no dsp: in Gate (a release ships DSP headers checked against the netlist)', False)
        else: out.append(f'{"check_sync":11s} NOT RUN (no dsp: in Gate, HW phase)')
    known = {r['sha'] for r in rows}
    blk = last_block(text)
    head = blk.strip().splitlines()[0][4:] if blk.strip() else None
    from gmk.stage import _holes
    holes = _holes(blk)
    if holes: todo.append(f'block cuối còn {len(holes)} ô chưa điền: ' + ', '.join(sorted(set(holes)))[:200])
    if holes and rel_gate: line('release', f'FAIL last block has {len(holes)} unfilled <…> cells', False)
    seen = set()
    for tok in re.findall(r'[\w./\\-]+\.(?:' + ART + r')\b', re.sub(r'<[^>]*>', '', blk)):
        if tok in seen or tok.endswith('.net'): continue
        seen.add(tok); f = os.path.join(root, tok)
        if not os.path.isfile(f) and not (tok.lower().endswith('.vst3') and os.path.isdir(f)): line('bằng chứng', f'FAIL {tok} cited in the last block, file missing', False); continue
        if f.lower().endswith(('.wav', '.png', '.aif', '.aiff', '.flac', '.vst3', '.zip')): out.append(f'{"bằng chứng":11s} {tok}'); continue
        lines = open(f, encoding='utf8', errors='replace').read().splitlines()
        latest_sha = rows[-1]['sha'] if rows else None
        m = None
        for ln_ in lines[:5]:
            if 'netlist' in ln_:
                m = re.search(r'sha256\s+([0-9a-f]{8,64})', ln_)
                if m: break
        if m and m.group(1)[:8] not in known:
            line('bằng chứng', f'FAIL {tok} made on netlist {m.group(1)[:8]}, not in the ledger', False); continue
        if m and rel_gate and latest_sha and m.group(1)[:8] != latest_sha:
            line('bằng chứng', f'FAIL {tok} made on netlist {m.group(1)[:8]}, expected latest {latest_sha}', False); continue
        v = [l for l in lines if l.startswith('=>') or 'NGHE RA' in l]
        out.append(f'{"bằng chứng":11s} {tok}' + (f'  {v[-1].strip()}' if v else ''))
    if rel_gate:   # S5 step 3 + C2/H1/H2/H8: verify evidence content, latest netlist sha, UNVERIFIED D2 docs, and last block status
        latest_sha = rows[-1]['sha'] if rows else None
        if head and ('GAP' in head.upper() or not re.search(r'\bPASS\b', head) or ('chờ ABX' in blk and 'ACCEPT' not in blk)):
            line('release', f'FAIL last block status is not PASS ({head[:60]})', False)
        if os.path.exists(netp) and any(u for u in (cfg.get('lib') or [])):
            rows_n, _e = audit_netlist.read(netp); gb = set(cfg.get('board') or [])
            used_gate = {v for (b_, _r), (_t, v, _p) in rows_n.items() if not gb or b_ in gb}
            unver_used = sorted({n_ for lpp_ in (os.path.join(root, lp_) for lp_ in (cfg.get('lib') or [])) if os.path.exists(lpp_)
                                 for n_, t_ in lib_tags(lpp_).items() if t_['status'] == 'UNVERIFIED' and n_ in used_gate})
            d2_lines = [l_ for l_ in text.splitlines()
                        if re.search(r'\b(?:curve-check|ear|VERIFIED|ACCEPT)\b|BỎ QUA|Ngoài đường', l_)]
            missing_d2 = [n_ for n_ in unver_used if not any(n_ in l_ for l_ in d2_lines)]
            if missing_d2:
                line('release', f'FAIL UNVERIFIED model(s) on Gate board missing from DECISIONS.md (ghi tên model kèm curve-check / ear / BỎ QUA): {" ".join(missing_d2)}', False)
        need = [('verify_cpp', 'dk verify-cpp --oracle-spice'), ('audit4b', 'audit-4b'), ('cpu', 'CPU table')]
        cur_dsp, dsp_errs = dsp_stamp(root, cfg)           # 0.14.1: evidence must be made on the DSP source that ships
        if cur_dsp is None: line('release', 'FAIL no dsp_src: in Gate (a release stamps the DSP source files its evidence was made on: `- dsp_src: source/*`)', False)
        elif dsp_errs: line('release', 'FAIL dsp_src/lib: ' + '; '.join(dsp_errs), False)
        if any(t.lower().endswith('.vst3') for t in seen): need.append(('pluginval', 'pluginval'))
        if tgt_map: need.append(('anchor', 'anchor'))
        matched_targets = set()
        audit4b_blocks = 0
        cpu_max_pct = CPU_FAIL
        if cfg.get('cpu_max_pct'):
            cm_v = _pfloat(cfg['cpu_max_pct'][0])
            if cm_v is not None and cm_v > 0: cpu_max_pct = min(cm_v, CPU_FAIL)   # Gate may only tighten the ceiling
        for stem, what in need:
            hit = [t for t in seen if re.fullmatch(stem + r'[\w.-]*\.(?:txt|log|csv|json|md)', os.path.basename(t), re.I)
                   and os.path.isfile(os.path.join(root, t)) and os.path.getsize(os.path.join(root, t)) > 0]
            if not hit: line('release', f'FAIL no evidence file for {what}: cite {stem}*.txt|log|csv|json|md (non-empty) in the last block', False)
            else:
                for t_ in hit:
                    fp_ = os.path.join(root, t_)
                    bn_ = os.path.basename(t_)
                    body_ = open(fp_, encoding='utf8', errors='replace').read()
                    is_acc_ = _has_valid_accept(fp_, text)
                    if stem in ('verify_cpp', 'audit4b', 'anchor') and latest_sha:
                        m_sha = re.search(r'netlist\s+\S+\s+sha256\s+([0-9a-f]{8,64})', '\n'.join(body_.splitlines()[:5]))
                        if not m_sha or m_sha.group(1)[:8] != latest_sha:
                            line('release', f'FAIL {bn_} missing latest netlist sha256 ({latest_sha})', False)
                    if stem == 'anchor':
                        mt_ = re.search(r'targets\s+(\S+)\s+sha256\s+([0-9a-f]{8})', '\n'.join(body_.splitlines()[:5]))
                        if not mt_ or not re.search(r'^=>\s*PASS\b', body_, re.M):
                            line('release', f'FAIL {bn_} missing anchor `=> PASS` or targets sha256', False)
                        elif mt_.group(1) not in tgt_map:
                            line('release', f'FAIL {bn_}: targets file {mt_.group(1)} not declared in Gate targets:', False)
                        elif tgt_map[mt_.group(1)] != mt_.group(2):
                            line('release', f'FAIL STALE {bn_}: targets file {mt_.group(1)} changed ({mt_.group(2)}->{tgt_map[mt_.group(1)]})', False)
                        else:
                            matched_targets.add(mt_.group(1))
                    if stem == 'verify_cpp':
                        _is_part = _is_partitioned_dsp(root, cfg)
                        for em in _validate_verify_cpp(body_, bn_, is_partitioned=_is_part, accepted=is_acc_):
                            line('release', f'FAIL {em}', False)
                    elif stem == 'audit4b':
                        audit4b_blocks += len(re.findall(r'^===\s*4B\s+vs\s+4A\s+ORACLE\b', body_, re.M))
                        for em in _validate_audit4b(body_, bn_, accepted=is_acc_):
                            line('release', f'FAIL {em}', False)
                    elif stem == 'cpu':
                        if cpu_heavy(body_): line('cpu', 'WARN ' + cpu_heavy(body_), True)
                        for em in _validate_cpu(body_, bn_, max_pct=cpu_max_pct):
                            line('release', f'FAIL {em}', False)
                    elif stem == 'pluginval':
                        for em in _validate_pluginval(body_, bn_):
                            line('release', f'FAIL {em}', False)
                    for msg in release_verdict_bad(fp_, text): line('release', f'FAIL {msg}', False)
                    if cur_dsp is not None and not dsp_errs:
                        st_ = parse_dsp_stamp(body_)
                        if st_ is None: line('release', f'FAIL STALE {os.path.basename(t_)}: no `# dsp sha256` stamp (re-run the tool; cpu: `gmk.py dsp-stamp` prints the line)', False)
                        elif st_ != cur_dsp:
                            d_ = sorted(f_ for f_ in set(st_) | set(cur_dsp) if st_.get(f_) != cur_dsp.get(f_))
                            line('release', f'FAIL STALE {os.path.basename(t_)}: dsp source changed since evidence ({"; ".join(f"{f_} {st_.get(f_, chr(8212))}->{cur_dsp.get(f_, chr(8212))}" for f_ in d_[:6])})', False)
        if any(re.fullmatch(r'audit4b[\w.-]*\.(?:txt|log|csv|json|md)', os.path.basename(t), re.I)
               and os.path.isfile(os.path.join(root, t)) and os.path.getsize(os.path.join(root, t)) > 0 for t in seen):
            if audit4b_blocks < 3:
                line('release', f'FAIL audit4b: only {audit4b_blocks} level block(s) across audit4b evidence (minimum 3 operating levels required, e.g. clean / nominal / hot)', False)
        for t_ in sorted(seen):      # 0.16.2: cited negative-control / audit-diff evidence is read, not just checked for existence
            fp_ = os.path.join(root, t_); bn_ = os.path.basename(t_)
            if not os.path.isfile(fp_) or not bn_.lower().endswith(('.txt', '.log', '.md')): continue
            if re.match(r'negctrl', bn_, re.I):
                if not re.search(r'^(?:=>\s*(?:S[ỬUƯ]A|FAIL)\b|FAIL\b)', open(fp_, encoding='utf8', errors='replace').read(), re.M):
                    line('release', f'FAIL {bn_}: a negative control must show the gate FAILing (`=> SỬA` / `FAIL ...`); this file has none', False)
            elif re.match(r'audit_diff', bn_, re.I):
                b_ = open(fp_, encoding='utf8', errors='replace').read()
                if not (re.search(r'LAYER 1A', b_) and re.search(r'LAYER 1C', b_) and re.search(r'\bdGain\b', b_)):
                    line('release', f'FAIL {bn_}: no LAYER 1A / LAYER 1C / dGain table (not an audit-diff output)', False)
                if re.search(r'^=> FAIL audit-diff', b_, re.M): line('release', f'FAIL {bn_}: => FAIL audit-diff (dk and ngspice disagree)', False)
                if re.search(r'^=> MODEL GAP', b_, re.M) and 'MODEL GAP' not in text: line('release', f'FAIL {bn_}: MODEL GAP not written in the Gap list of DECISIONS.md', False)
        # 0.16.22 (R4 Debt #6): scan on-disk audit_diff* files too so an uncited MODEL GAP / FAIL cannot slip past --release
        import glob as _glob
        _cited_ad = {os.path.realpath(os.path.join(root, t_)) for t_ in seen}
        for _adp in sorted(_glob.glob(os.path.join(root, '**', 'audit_diff*'), recursive=True)):
            if not os.path.isfile(_adp) or not _adp.lower().endswith(('.txt', '.log', '.md')): continue
            if 'superseded' in os.path.relpath(_adp, root).split(os.sep): continue
            if os.path.realpath(_adp) in _cited_ad: continue
            _ab = open(_adp, encoding='utf8', errors='replace').read()
            _abn = os.path.relpath(_adp, root).replace('\\', '/')
            if re.search(r'^=> FAIL audit-diff', _ab, re.M):
                line('release', f'FAIL {_abn}: => FAIL audit-diff on disk (uncited in DECISIONS.md)', False)
            if re.search(r'^=> MODEL GAP', _ab, re.M) and 'MODEL GAP' not in text:
                line('release', f'FAIL {_abn}: MODEL GAP on disk not written in the Gap list of DECISIONS.md', False)
        ghi = [(os.path.basename(t_), l_.strip()) for t_ in sorted(seen) if re.match(r'(?:audit4b|ear)', os.path.basename(t_), re.I) and os.path.isfile(os.path.join(root, t_))
               for l_ in open(os.path.join(root, t_), encoding='utf8', errors='replace').read().splitlines() if not l_.lstrip().startswith(('#', '=>')) and re.search(r'\bGHI \(ABX', l_)]
        if ghi: out.append(f'{"ngưỡng tai":11s} {len(ghi)} dòng nằm GIỮA "bỏ qua" và "sửa" (không chặn, không phải "không nghe ra"): ' + ' | '.join(f'{a_}: {re.sub(chr(32) + "+", " ", b_)[:60]}' for a_, b_ in ghi[:4]))   # 0.16.24: passed without a word
        for em in _regen_generated(root, cfg, netp): line('release', f'FAIL {em}', False)
        for em in _release_stages(root, dec): line('release', f'FAIL {em}', False)
        if tgt_map:
            uncovered = sorted(set(tgt_map) - matched_targets)
            if uncovered:
                line('release', f'FAIL missing passing anchor evidence for Gate targets: {" ".join(uncovered)}', False)
        else:   # 0.16.4: not a FAIL (Gate `targets:` stays optional), but never silent: no external hardware number gates this release
            out.append(f'{"anchor":11s} UNANCHORED: Gate has no `targets:`; no published/own hardware measurement is checked by this release (see `gmk.py anchor`, kit/templates/targets.tsv)')
    n_b, b_b = _bridge_gate(root, rows[-1]['sha'] if rows else None, cur_dsp if rel_gate and not dsp_errs else None, text) if rel_gate else (0, [])
    if rel_gate and n_b: line('bridge', 'PASS' if not b_b else 'FAIL ' + ' | '.join(b_b)[:900], not b_b)
    lp = os.path.join(root, 'sources', 'search_log.tsv')   # K-A.1: anti 'no source' from snippets
    n_, b_ = _sources_audit(root, dec) if (os.path.isfile(lp) or rel_gate) else (0, ['absent'])
    if rel_gate or (n_ and os.path.isfile(lp)):
        line('search_log', f'{n_} row(s): ' + ('PASS' if not b_ else 'FAIL ' + ' | '.join(b_)[:300]), not b_)
    else: out.append(f'{"search_log":11s} empty or absent (required by --release; `sources init` creates it; `sources plan` lists what to open)')
    n_, b_ = _cap_audit(root)   # K-A.3: a claim 'NOT RUN / không thể / không có log' must cite evidence/probe_<date>.txt (`gmk.py doctor`)
    if rel_gate: line('capability', f'{n_} claim line(s): ' + ('PASS' if not b_ else 'FAIL ' + ' | '.join(b_)[:300]), not b_)
    elif b_: out.append(f'{"capability":11s} WARN {len(b_)} claim(s) without probe (blocks --release): run `gmk.py capability-audit --root {root}`')
    if head: out.insert(0, f'{"block":11s} {head}')
    return finish(out, bad, todo, accept_pending=(unapproved_acc if (rel_gate and not allow_accept) else 0))

def cmd_lock(a):
    """Lock a netlist version: structural audit, sha row + generated change table in the ledger."""
    import datetime
    opt = {'--name': None, '--root': '.', '--decisions': None, '--note': None}
    a = list(a)
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1: usage_exit('usage: gmk.py lock <net> [--name R3] [--root DIR] [--decisions FILE]')
    root = opt['--root']; net = os.path.relpath(os.path.join(root, a[0]), root) if not os.path.isabs(a[0]) else a[0]
    netp = os.path.join(root, net)
    dec, err = find_ledger(root, opt['--decisions'])
    if err: sys.exit(err)
    text = open(dec, encoding='utf8').read()
    if section(text, 'Netlist (nguồn duy nhất)') is None: sys.exit(f'FAIL {dec} has no "## Netlist (nguồn duy nhất)" section')
    r = run_cmd([sys.executable, os.path.join(HERE, 'audit_netlist.py'), netp], default_timeout=60.0)
    if r.returncode: sys.exit('FAIL structural audit, not locked:\n' + '\n'.join(x for x in (r.stdout + r.stderr).splitlines() if x.startswith('FAIL')))
    h = sha(netp, 8); rows = net_rows(text); prev = rows[-1] if rows else None
    if prev and prev['sha'] == h: sys.exit(f'already locked: {prev["name"]} {h}')
    stem = os.path.splitext(os.path.basename(net))[0]
    name = opt['--name'] or (re.search(r'(R\d+\w*)$', stem) or re.search(r'(.*)', stem)).group(1)
    if any(x['name'] == name for x in rows): sys.exit(f'FAIL name {name} already in the ledger: pass --name')
    tab = []
    if prev:
        pf = prev['file']
        if not pf:
            gm = re.search(r'^\s*[-*]?\s*netlist:\s*(\S+)', section(text, 'Gate') or '', re.M)
            pf = gm.group(1) if gm else None
        pp = os.path.join(root, pf or '')
        if not pf or not os.path.exists(pp): sys.exit(f'FAIL previous netlist file of {prev["name"]} not found: add its path in the File column')
        g, _ = audit_netlist.read(pp); n_, _ = audit_netlist.read(netp)
        nm = lambda k: f'{k[0]}.{k[1]}' if k[0] and len({b for b, _ in n_}) > 1 else k[1]
        for k in sorted(set(g) | set(n_), key=str):
            if g.get(k) == n_.get(k): continue
            o, n2 = g.get(k), n_.get(k)
            val = f'{o[1] if o else "—"} → {n2[1] if n2 else "—"}'
            pins = '; '.join(f'{p}: {(o or (0, 0, {}))[2].get(p, "—")}→{(n2 or (0, 0, {}))[2].get(p, "—")}'
                             for p in sorted(set((o or (0, 0, {}))[2]) | set((n2 or (0, 0, {}))[2]))
                             if (o or (0, 0, {}))[2].get(p) != (n2 or (0, 0, {}))[2].get(p)) if o and n2 else ('added' if n2 else 'removed')
            note_cell = opt['--note'] if opt['--note'] is not None else '<lý do, nguồn>'
            tab.append(f'| {nm(k)} | {val} | {pins or "—"} | {note_cell} |')
        if not tab: sys.exit('FAIL no component change against ' + prev['name'] + ' (only comments/order?): not locked')
    row = f'| {name} | `{net}` | {h} | {datetime.date.today()} | {prev["name"] if prev else "golden"} |'
    ns = section(text, 'Netlist (nguồn duy nhất)')
    last_tab = [l for l in ns.splitlines() if l.startswith('|')]
    if last_tab:
        anchor = last_tab[-1]; i = text.index(anchor, text.index('## Netlist (nguồn duy nhất)')) + len(anchor)
        text = text[:i] + '\n' + row + text[i:]
    else:
        i = text.index('## Netlist (nguồn duy nhất)'); j = text.index('\n', i)
        text = text[:j + 1] + '\n| Tên | File | sha256 (8) | Ngày | Từ |\n|---|---|---|---|---|\n' + row + '\n' + text[j + 1:]
    stub = (f'\n### {name} · <block> — <PASS / FAIL / GAP / THEORY> (netlist {name} {h}, từ {prev["name"]})\n\n'
            f'| Ref | Cũ → mới | Pin | Lý do / nguồn |\n|---|---|---|---|\n' + '\n'.join(tab) +
            '\n\n- Kết quả: <verdict ear so với Đích + file kết quả>\n- Phương án đã bỏ: <…>\n') if prev else ''
    if stub:
        m = re.search(r'^## Block\s*$', text, flags=re.M)
        if m:
            nx = re.search(r'^## ', text[m.end():], flags=re.M)
            k = m.end() + nx.start() if nx else len(text)
            text = text[:k].rstrip('\n') + '\n' + stub + '\n' + text[k:]
        else: text = text.rstrip('\n') + '\n\n## Block\n' + stub
    gsec = section(text, 'Gate') or ''
    gl = re.search(r'^(\s*[-*]?\s*netlist:\s*)(\S+)', gsec, re.M)
    if gl and gl.group(2).strip('`') != net.replace(os.sep, '/'):    # 0.15.3: lock added the row but left the Gate on the old file
        gi = text.index(gsec, text.index('## Gate')); text = text[:gi] + gsec[:gl.start(2)] + net.replace(os.sep, '/') + gsec[gl.end(2):] + text[gi + len(gsec):]
        print(f'Gate netlist: {gl.group(2)} -> {net}')
    open(dec, 'w', encoding='utf8').write(text)
    print(f'locked {name} {net} {h} in {os.path.basename(dec)}' + (f' | {len(tab)} ref đổi so với {prev["name"]}: điền Lý do + Kết quả' if prev else ' (golden)'))
    print('\n'.join(tab))

JSON_OUT = False   # set by cmd_check --json

def finish(out, bad, todo, accept_pending=0):
    rc = EXIT_FAIL if bad else (EXIT_ACCEPT_PENDING if accept_pending > 0 else EXIT_PASS)
    status = 'FAIL' if bad else ('ACCEPT_PENDING' if accept_pending > 0 else 'PASS')
    n_acc = sum(1 for l in out if l.startswith('ACCEPT'))
    if JSON_OUT:
        import json
        print(json.dumps(json_schema_v1('check', rc == EXIT_PASS, status=status, exit_code=rc,
                                        fails=bad, accept_total=n_acc, accept_pending=accept_pending,
                                        todo=todo, lines=out), ensure_ascii=False))
        sys.exit(rc)
    print(f'== gmk {VERSION} check')
    if todo: print('CHƯA LÀM / KHÁC YÊU CẦU:\n  ' + '\n  '.join(todo))
    n_wait = sum(1 for l in out if l.startswith('ACCEPT') and '[APPROVED' not in l)
    acc = (f' ({accept_pending} ACCEPT chờ người duyệt)' if accept_pending else
           f' ({n_wait} ACCEPT CHƯA duyệt)' if n_wait else f' ({n_acc} ACCEPT đã duyệt)' if n_acc else '')
    print('\n'.join(out))
    if bad:
        print(f'=> FAIL ({bad}){acc}')
    elif accept_pending > 0:
        print(f'=> ACCEPT_PENDING{acc}')
    else:
        print(f'=> PASS{acc}')
    sys.exit(rc)

# ---------------------------------------------------------------- version / selftest

# ---------------------------------------------------------------- v0.11: init, audit-diff, audit-mutate, curve-check
def cmd_init(a):
    """gmk.py init <proj_dir> [--name MyGear] [--code Mg01] [--comp-base] [--no-study]
    Bootstrap a new project with DECISIONS.md, CASE_STUDY.md, sync_map.tsv, sources/manifest.tsv, spice/models.lib (= kit audio_std.lib),
    netlist/, results/.
    With --comp-base: also scaffolds dsp/ from VDL_COMP_DSP_Base_1_0_4 and copies gmk_dk_runtime.h."""
    a = list(a)
    comp = '--comp-base' in a
    no_study = '--no-study' in a
    a = [x for x in a if x not in ('--comp-base', '--no-study')]
    opt = {'--name': None, '--code': None}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1 or a[0].startswith('-'): usage_exit(cmd_init.__doc__)   # `init --help` used to create a directory named --help
    dest = os.path.abspath(a[0])
    for sub in ('netlist', 'sources', 'spice', 'results'):
        os.makedirs(os.path.join(dest, sub), exist_ok=True)
    copies = [('DECISIONS.md', 'DECISIONS.md'), ('sync_map.tsv', 'sync_map.tsv'), ('sources_manifest.tsv', os.path.join('sources', 'manifest.tsv')), ('search_log.tsv', os.path.join('sources', 'search_log.tsv'))]
    if not no_study:
        copies.append(('CASE_STUDY.md', 'CASE_STUDY.md'))
    for src_name, dst_rel in copies:
        dst_p = os.path.join(dest, dst_rel)
        if not os.path.exists(dst_p):
            shutil.copy2(os.path.join(KIT, 'templates', src_name), dst_p)
            if src_name == 'DECISIONS.md' and opt['--name']:
                txt = open(dst_p, encoding='utf8').read().replace('<Gear đích>', opt['--name'], 1)
                open(dst_p, 'w', encoding='utf8').write(txt)
    lib_p = os.path.join(dest, 'spice', 'models.lib')                # Gate `lib:`; `src=` ids resolve in the kit ledger
    if not os.path.exists(lib_p): shutil.copy2(os.path.join(KIT, 'models', 'audio_std.lib'), lib_p)
    if comp:
        base_dir = os.path.join(os.path.dirname(KIT), 'VDL_COMP_DSP_Base_1_0_4')
        if not os.path.isdir(base_dir):
            sys.exit(f'FAIL VDL_COMP_DSP_Base_1_0_4 not found at {base_dir}')
        dsp_dir = os.path.join(dest, 'dsp')
        if os.path.exists(dsp_dir):
            sys.exit(f'FAIL {dsp_dir} already exists')
        os.makedirs(dsp_dir)
        for sub in ('source', 'tests', 'tools'):
            shutil.copytree(os.path.join(base_dir, sub), os.path.join(dsp_dir, sub), ignore=shutil.ignore_patterns('__pycache__'))
        for fn in ('run.py', 'COMP_BASE.bat', 'CMakeLists.txt', 'README.md', 'start_here.md', 'VERSION', 'UPSTREAM_SOURCE.json'):
            fp = os.path.join(base_dir, fn)
            if os.path.exists(fp): shutil.copy2(fp, os.path.join(dsp_dir, fn))
        shutil.copy2(os.path.join(KIT, 'templates', 'gmk_dk_runtime.h'), os.path.join(dsp_dir, 'source', 'gmk_dk_runtime.h'))
        if opt['--name'] or opt['--code']:
            cm = os.path.join(dsp_dir, 'CMakeLists.txt')
            txt = open(cm, encoding='utf8').read()
            if opt['--name']:
                txt = re.sub(r'project\([^ ]+ VERSION', f'project({opt["--name"]} VERSION', txt)
                txt = re.sub(r'set\(VDL_PRODUCT_NAME "[^"]+"', f'set(VDL_PRODUCT_NAME "{opt["--name"]}"', txt)
                txt = re.sub(r'set\(VDL_BUNDLE_ID "[^"]+"', f'set(VDL_BUNDLE_ID "audio.vdoan.{opt["--name"].lower()}"', txt)
            if opt['--code']:
                txt = re.sub(r'set\(VDL_PLUGIN_CODE "[^"]+"', f'set(VDL_PLUGIN_CODE "{opt["--code"]}"', txt)
            open(cm, 'w', encoding='utf8').write(txt)
    print(f'initialized project -> {dest}' + (' (with VDL_COMP_DSP_Base -> dsp/)' if comp else ''))


def cmd_manifest(a):
    """gmk.py manifest [--check | --update] [--json]
    Check or deterministically regenerate kit/MANIFEST SHA-256 entries."""
    want_json = '--json' in a
    do_update = '--update' in a
    rest = [x for x in a if x not in ('--check', '--update', '--json')]
    if rest:
        usage_exit(cmd_manifest.__doc__)
    man_p = os.path.join(KIT, 'MANIFEST')
    if do_update:
        entries = []
        for root_d, dirs, files in os.walk(KIT):
            dirs[:] = sorted(d for d in dirs if d not in ('__pycache__', '.pytest_cache', 'tests'))
            for fn in sorted(files):
                if fn in ('MANIFEST',) or fn.endswith(('.pyc', '.pyo')):
                    continue
                fp = os.path.join(root_d, fn)
                rel = os.path.relpath(fp, KIT).replace(os.sep, '/')
                if rel in ('VERSION',) or rel.startswith(('models/', 'templates/', 'tools/')):
                    entries.append((rel, sha(fp)))
        entries.sort(key=lambda kv: kv[0])
        with open(man_p, 'w', encoding='utf-8', newline='\n') as f:
            for rel, h in entries:
                f.write(f'{rel} {h}\n')
        if want_json:
            import json
            print(json.dumps(json_schema_v1('manifest', True, action='update', count=len(entries), path=man_p)))
        else:
            print(f'manifest updated: {len(entries)} entries -> {man_p}')
        return
    if not os.path.isfile(man_p):
        if want_json:
            import json
            print(json.dumps(json_schema_v1('manifest', False, action='check', missing=['MANIFEST'])))
        else:
            print('FAIL kit/MANIFEST missing', file=sys.stderr)
        sys.exit(EXIT_FAIL)
    diff = []
    count = 0
    for l in open(man_p, encoding='utf-8'):
        if not l.strip():
            continue
        p, h = l.split()
        count += 1
        fp = os.path.join(KIT, p)
        if not os.path.exists(fp) or sha(fp) != h:
            diff.append(p)
    ok = not diff
    if want_json:
        import json
        print(json.dumps(json_schema_v1('manifest', ok, action='check', count=count, changed=diff)))
    else:
        print(f'manifest check: {"PASS" if ok else "FAIL"} ({count} entries' + (f', changed: {", ".join(diff)}' if diff else '') + ')')
    sys.exit(EXIT_PASS if ok else EXIT_FAIL)
