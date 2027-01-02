"""gmk.gate.validators — Evidence validators for verify-cpp, audit-4b, CPU, and pluginval."""
"""gmk.gate — check, lock, init, release_verdict_bad. Tách từ gmk.py (0.13.8, Bước 2 / 1B); logic giữ nguyên."""
import hashlib, math, os, posixpath, re, shlex, tempfile
from gmk.core import is_linear, last_block, seal_ok, sha
from gmk.core import project_files, read_text


from gmk.gate.approvals import _pfloat, _has_valid_accept, strip_fences


def _split_cmd_tokens(cmd_line):
    """shlex.split preserving Windows backslash path separators outside shell escapes."""
    prepped = re.sub(
        r'\\\\(?=["\'])|\\(?=[^\s"\'])',
        lambda m: m.group(0) if m.group(0) == '\\\\' else '/',
        cmd_line,
    )
    return shlex.split(prepped, posix=True)


def _tmp_roots():
    roots = {os.path.realpath(tempfile.gettempdir())}
    for tp in ('/tmp', '/private/tmp', '/var/tmp'):
        roots.add(os.path.realpath(tp))
    return roots


def _is_in_tmp(entry, tmp_roots):
    norm_entry = entry.replace('\\', '/')
    entry_real = os.path.realpath(entry)
    return (
        norm_entry == '/tmp'
        or norm_entry.startswith('/tmp/')
        or any(entry_real == tr or entry_real.startswith(tr + os.sep) for tr in tmp_roots)
    )


def _check_verify_cpp_outdir(cmd_line, bn, root=None, want='--outdir <dir> --name <name>'):
    """Validate that a verify-cpp `# cmd:` line passes a real in-Project `--outdir`."""
    try:
        tokens = _split_cmd_tokens(cmd_line)
    except ValueError as e:
        return [f'{bn} unparsable `# cmd:` ({e})']
    outdirs = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok == '--outdir':
            if i + 1 >= len(tokens) or tokens[i + 1].startswith('--'):
                return [f'{bn} `# cmd:` `--outdir` missing directory value']
            outdirs.append(tokens[i + 1])
            i += 2
            continue
        if tok.startswith('--outdir='):
            outdirs.append(tok.split('=', 1)[1])
        i += 1
    if not outdirs:
        return [f'{bn} `# cmd:` lacks `--outdir`; re-run `dk verify-cpp {want}`']
    errs = []
    tmp_roots = _tmp_roots()
    root_real = os.path.realpath(root) if root is not None else None
    for od in outdirs:
        if not od or not od.strip() or od.startswith('--'):
            errs.append(f'{bn} `# cmd:` `--outdir` missing directory value')
            continue
        if re.match(r'^[A-Za-z]:', od) or od.startswith('\\'):
            errs.append(f'{bn} `--outdir` path {od!r} is absolute (Windows path, outside Project)')
            continue
        norm_od = od.replace('\\', '/')
        if os.path.isabs(od) or norm_od.startswith('/'):
            if _is_in_tmp(od, tmp_roots):
                errs.append(f'{bn} `--outdir` path {od!r} is absolute / inside /tmp (outside Project)')
            else:
                errs.append(f'{bn} `--outdir` path {od!r} is absolute (outside Project)')
            continue
        pnorm = posixpath.normpath(norm_od)
        if pnorm == '..' or pnorm.startswith('../'):
            errs.append(f'{bn} `--outdir` path {od!r} escapes Project root (outside Project)')
            continue
        if root_real is not None:
            cand_real = os.path.realpath(os.path.join(root_real, norm_od))
            if not (cand_real == root_real or cand_real.startswith(root_real + os.sep)):
                errs.append(f'{bn} `--outdir` path {od!r} escapes Project root (outside Project)')
    return errs


def _verify_cpp_rerun(body, header):
    """-> ('--outdir D --name N' of the shipped header, the command of this file with them)."""
    d, n = posixpath.split(header); want = f'--outdir {shlex.quote(d or ".")} --name {shlex.quote(n[:-5] if n.endswith("_dk.h") else n)}'
    m = re.search(r'^#\s*cmd[^:\n]*:\s*(.*\bverify-cpp\b.*)$', body, re.M); cmd = 'gmk.py dk verify-cpp <net> ...'
    if m:
        try: t = _split_cmd_tokens(m.group(1))
        except ValueError: t = []
        t = [x for i, x in enumerate(t) if x not in ('--outdir', '--name') and not x.startswith(('--outdir=', '--name=')) and not (i and t[i - 1] in ('--outdir', '--name'))]
        if t: cmd = shlex.join(t)
    return want, f'{cmd} {want}'


def _validate_verify_cpp(body, bn, is_partitioned=False, accepted=False, shipped_dk_headers=None, root=None):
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
        mh = re.search(r'max\s+harm\s+diff[^)]*\)\s*([^\s]+)\s*dB', s, re.I)
        if mh:      # the same figures on a line that lost its `oracle ngspice:` head
            mr = re.search(r'max\s+residual\s+([^\s]+)\s*dBc', s, re.I); hv, rv = _pfloat(mh.group(1)), _pfloat(mr.group(1)) if mr else None
            if hv is None or rv is None or not (hv <= 1.0 or rv <= -70.0): errs.append(f'{bn} harmonic/residual exceeds threshold ({s[:80]!r})')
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
    # D1: when the Project ships a generated DK header (`dk emit` / `dk partition`), verify-cpp must test that exact header
    if shipped_dk_headers:
        clean_body = strip_fences(body); want_, rerun_ = _verify_cpp_rerun(clean_body, posixpath.normpath(shipped_dk_headers[0][0].replace('\\', '/'))); n_before = len(errs)
        shipped_entries = []
        for h_rel, h_sha in shipped_dk_headers:
            h_norm = posixpath.normpath(h_rel.replace('\\', '/'))
            shipped_entries.append((h_rel, h_norm, os.path.basename(h_norm), h_sha.lower()))
        exp_disp = ', '.join(f'{h_rel}={h_sha[:8]}' for h_rel, _hn, _hb, h_sha in shipped_entries)
        hlines = [h.strip() for h in re.findall(r'^#\s*verify-cpp\s+header:\s*(.*)$', clean_body, re.M)]
        if re.search(r'[/\\]tmp[/\\]gmk_vcpp_|gmk_vcpp_', body):
            prefix = '' if hlines else 'legacy report '
            errs.append(f'{bn} {prefix}references temporary `/tmp/gmk_vcpp_` header instead of shipped DK header; re-run with `{want_}`')
        if hlines:
            seen_valid = set()
            for hline in hlines:
                if re.search(r'\(temp\)', hline, re.I):
                    errs.append(f'{bn} tested a temporary header (`(temp)`) instead of the shipped DK header; re-run `dk verify-cpp {want_}`')
                    continue
                if re.search(r'[/\\]tmp[/\\]gmk_vcpp_|gmk_vcpp_', hline):
                    errs.append(f'{bn} `# verify-cpp header:` references temporary `/tmp/gmk_vcpp_` header ({hline[:80]!r})')
                    continue
                pm = re.match(r'^(\S+)', hline)
                if not pm:
                    errs.append(f'{bn} `# verify-cpp header:` line missing header path ({hline[:80]!r})')
                    continue
                cited_raw = pm.group(1)
                cited_slash = cited_raw.replace('\\', '/')
                if re.match(r'^[A-Za-z]:', cited_raw) or cited_slash.startswith('/'):
                    errs.append(f'{bn} `# verify-cpp header:` path {cited_raw!r} is absolute (outside Project)')
                    continue
                cited_norm = posixpath.normpath(cited_slash)
                if cited_norm == '..' or cited_norm.startswith('../'):
                    errs.append(f'{bn} `# verify-cpp header:` path {cited_raw!r} escapes Project root')
                    continue
                cited_bn = os.path.basename(cited_norm)
                if '/' in cited_norm:
                    matched = [ent for ent in shipped_entries if ent[1] == cited_norm]
                else:
                    matched = [ent for ent in shipped_entries if ent[2] == cited_bn]
                if not matched:
                    errs.append(f'{bn} verify-cpp header {cited_raw!r} does not match any shipped DK header ({exp_disp})')
                    continue
                sm = re.search(r'\bsha256\s+([^\s|;,]+)', hline, re.I)
                if not sm or not re.fullmatch(r'[0-9a-fA-F]+', sm.group(1)):
                    errs.append(f'{bn} `# verify-cpp header:` line missing valid sha256 ({hline[:80]!r})')
                    continue
                got_hex = sm.group(1).lower()
                if not (8 <= len(got_hex) <= 64):
                    errs.append(f'{bn} `# verify-cpp header:` invalid sha256 length ({got_hex!r})')
                    continue
                ok_match = None
                for h_rel, h_norm, _hb, h_sha in matched:
                    if len(got_hex) == 8:
                        if got_hex == h_sha[:8]:
                            ok_match = (h_norm, got_hex)
                            break
                    else:
                        if len(h_sha) >= len(got_hex) and h_sha.startswith(got_hex):
                            ok_match = (h_norm, got_hex)
                            break
                if ok_match is None:
                    m_exp = ', '.join(
                        f'{ent[0]}={ent[3][:8] if len(got_hex) == 8 else ent[3]}'
                        for ent in matched
                    )
                    errs.append(f'{bn} verify-cpp header sha256 mismatch for {cited_raw} (got {got_hex}, shipped {m_exp})')
                else:
                    seen_valid.add((ok_match[0], ok_match[1][:8]))
            if len(seen_valid) > 1:
                errs.append(f'{bn} conflicting `# verify-cpp header:` lines found')
        cmd_lines = re.findall(r'^#\s*cmd[^:\n]*:\s*(.*)$', clean_body, re.M)
        if not cmd_lines:
            if hlines:
                errs.append(f'{bn} missing `# cmd:` line (cannot verify `--outdir`); re-run `dk verify-cpp {want_}`')
            else:
                errs.append(f'{bn} legacy report missing `# verify-cpp header:` and `# cmd:` lines; re-run `dk verify-cpp {want_}`')
        else:
            if not hlines: errs.append(f'{bn} missing `# verify-cpp header:` line (it says which shipped DK header was tested; a line inside a ``` fence does not count); re-run `dk verify-cpp {want_}`')
            for cl in cmd_lines:
                errs.extend(_check_verify_cpp_outdir(cl.strip(), bn, root=root, want=want_))
        if len(errs) > n_before: errs[n_before] += f'. In the Project run: {rerun_} (its output replaces {bn})'
    return errs

def check_audit4b_product_paths(cmd_line, root):
    """D5: validate any `--product` WAV paths in an audit-4b `# cmd:` line stay inside `root` and exist."""
    if not cmd_line or '--product' not in cmd_line:
        return []
    try:
        tokens = _split_cmd_tokens(cmd_line)
    except ValueError as e:
        return [f'unparsable `# cmd:` ({e})']
    prod_vals = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok == '--product':
            if i + 1 >= len(tokens) or tokens[i + 1].startswith('--'):
                return ['`--product` missing path value']
            prod_vals.append(tokens[i + 1])
            i += 2
            continue
        if tok.startswith('--product='):
            prod_vals.append(tok.split('=', 1)[1])
        i += 1
    if not prod_vals:
        return []
    root_real = os.path.realpath(root)
    tmp_roots = _tmp_roots()
    errs = []
    for raw_val in prod_vals:
        entries = [e.strip() for e in raw_val.split(',') if e.strip()]
        if not entries:
            errs.append('`--product` has empty path value')
            continue
        for entry in entries:
            if re.match(r'^[A-Za-z]:', entry) or entry.startswith('\\'):
                errs.append(f'--product path {entry!r} is absolute (Windows path, outside Project)')
                continue
            norm_entry = entry.replace('\\', '/')
            if os.path.isabs(entry) or norm_entry.startswith('/'):
                if _is_in_tmp(entry, tmp_roots):
                    errs.append(f'--product path {entry!r} is absolute / inside /tmp (outside Project)')
                else:
                    errs.append(f'--product path {entry!r} is absolute (outside Project)')
                continue
            cand_real = os.path.realpath(os.path.join(root_real, norm_entry))
            if not cand_real.startswith(root_real + os.sep):
                errs.append(f'--product path {entry!r} escapes Project root (outside Project)')
                continue
            if not os.path.isfile(cand_real):
                errs.append(f'--product file {entry!r} missing (not a regular file inside Project)')
    return errs

def _validate_audit4b(body, bn, accepted=False, root=None):
    errs = []
    if not ('=== 4B vs 4A ORACLE' in body or re.search(r'^=>\s*(PASS|BỎ QUA|SỬA)\b', body, re.M)):
        errs.append(f'{bn} missing audit-4b oracle comparison output')
        return errs
    if root is not None:
        for cmd_line in re.findall(r'^#\s*cmd[^:\n]*:\s*(.+)$', body, re.M):
            for perr in check_audit4b_product_paths(cmd_line.strip(), root):
                errs.append(f'{bn} {perr}')
    low = [v for v in [b_ for l_ in re.findall(r'^#\s*cmd.*', body, re.M) for b_ in re.findall(r'\s--band[ =](\S+)', l_)] + re.findall(r'^\s*--- null band-limited to (\S+) Hz', body, re.M) if _pfloat(v) is None or float(v) < 0.0 or 0.0 < float(v) < 20000.0]
    if low: errs.append(f'{bn} judged the null only up to {low[0]} Hz, which hides what is above (alias): run the same audit-4b without --band (default 20000 Hz)')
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
    blocks_ = re.split(r'^[ \t]*===\s*4B\s+vs\s+4A\s+ORACLE\b.*$', body, flags=re.M)[1:]
    if metric_hits and not blocks_: errs.append(f'{bn} holds measurements but no `=== 4B vs 4A ORACLE (.. dBu ..) ===` block, so they belong to no level')
    for bi_, blk_ in enumerate(blocks_, 1):
        body_l_ = [l_.strip() for l_ in blk_.splitlines() if l_.strip() and not l_.lstrip().startswith('#')]
        n_null_ = sum(bool(re.search(r'Null\s*\(B-A re A rms\)\s+\S+\s*dB', l_)) for l_ in body_l_)
        n_gain_ = sum(bool(re.search(r'Gain tuyệt đối B/A\s+\S+\s*dB', l_)) for l_ in body_l_)
        n_h_ = sum(bool(re.match(r'H\d+\s+\S+\s*/\s*\S+\s*dBc', l_)) for l_ in body_l_)
        n_nyq_ = sum(bool(re.match(r'H\d+\s*>\s*fs/2', l_)) for l_ in body_l_)
        n_spur_ = sum(bool(re.search(r'Spur không hài \(alias\)', l_)) for l_ in body_l_)
        if n_null_ < 1 or n_gain_ < 1 or (n_h_ < 2 and not (n_nyq_ >= 2 and n_spur_ >= 1)):
            errs.append(f'{bn} level block {bi_} incomplete: Null {n_null_}, abs Gain {n_gain_}, H rows {n_h_} (need 1, 1, >= 2)')
    return errs

def pots_to_move(bodies, rows):
    """{pot: (positions these audit-4b files have, another one)} of the pots that stood at one position only"""
    from gmk.core import setpos
    pots = {}
    for body in bodies:
        at = [kv.split('=', 1) for l in re.findall(r'^pots: product (\S+) = --set', body, re.M) for kv in l.split(',') if '=' in kv]
        at += [x for l in re.findall(r'^product: (.*)', body, re.M) for x in re.findall(r"'pot_(\w+)': ?([-+0-9.eE]+)", l)]
        if not at:                                            # the product does not state its pots: those of the netlist, where --set put them
            for l in re.findall(r'^Oracle config: .*?--set (\S+)', body, re.M):
                sets = dict(kv.split('=', 1) for kv in l.split(',') if '=' in kv)
                at += [(ref, setpos(sets, ref, set())) for ref, (typ, val) in rows.items() if typ.upper() == 'POT' and '@' not in val]
        for p, v in at:
            if _pfloat(v) is not None: pots.setdefault(p, set()).add(float(v))
    return {p: (sorted(v), 1 if max(v) <= 0.9 else 0.5) for p, v in sorted(pots.items()) if max(v) - min(v) < 0.0999}

def has_core_curve(ref, map_text):
    """True when the map gives transformer `ref` a saturating core: <REF>_SAT (sinh) or <REF>_BS (Chan)."""
    return bool(re.search(rf'^{re.escape(ref)}_(?:SAT|BS)\t', map_text, re.M))


def audit4b_coverage(bodies, rows, saturating=(), constant=False):
    """What the cited audit-4b files leave out, taken together: -> [error]. rows = {ref: (type, value)} of the Gate board, saturating = refs of transformers with a core curve in the map,
    constant = nothing nonlinear is left in the product and os-pick confirms that nobody hears it (bridge_gate._constant_product): it has no harmonic to show at any level.
    (1) 3 different input levels; (2) one of them with a harmonic above the ear floor, else a product without its diodes passes (a circuit of linear parts only has none);
    (3) every pot of the product at two positions: a product can be right at its default position only."""
    errs = []; levs, loud = set(), False
    for body in bodies:
        blocks = re.split(r'^(?=[ \t]*===\s*4B\s+vs\s+4A\s+ORACLE\b)', body, flags=re.M)[1:]
        for b in blocks:
            m = re.search(r'([-+]?[0-9.]+)\s*dBu', b.splitlines()[0]); v_ = _pfloat(m.group(1)) if m else None
            if v_ is not None: levs.add(round(v_, 1))      # a block that does not state its level is no operating level
            loud = loud or 'KHÔNG phải PASS' not in b and any(max(_pfloat(x) or -999.0, _pfloat(y) or -999.0) >= -60.0 - 20.0 * math.log10(int(k) ** 2 / 4.0)
                                                              for k, x, y in re.findall(r'^\s*H(\d+)\s+([^\s/]+)\s*/\s*(\S+)\s*dBc', b, re.M) if int(k) > 1)
    if len(levs) < 3: errs.append(f'audit4b: only {len(levs)} different level(s) across audit4b evidence (minimum 3 operating levels required, e.g. clean / nominal / hot)')
    if not loud and not constant and (saturating or any(not is_linear(typ) and typ.upper() != 'XFMR' for typ, _ in rows.values())):
        errs.append('audit4b: no level with a harmonic above the ear floor (the tool says `KHÔNG phải PASS`): the nonlinear parts were not compared; raise the highest of --levels until one `THD .. dBu: PASS` line appears; if the product differs from the Oracle up there because --linearize made its parts constant: '
                    '`gmk.py os-pick <the same arguments> --no-auto`, then `dk bridge` without --linearize')
    one = pots_to_move(bodies, rows)
    if one:
        old = ', '.join(f'{p}=..' for p in one); new = lambda pre='': ', '.join(f'{pre}{p}={x}' for p, (_, x) in one.items()); bridge = any("'pot_" in b for b in bodies)
        errs.append('audit4b: ' + ', '.join(f'{p} only at {", ".join(f"{x:g}" for x in v)}' for p, (v, _) in one.items()) + ': a product may be right at that position only. Run the same audit-4b command once more, each pot at least 0.1 away: '
                    f'{new()} in place of {old} in --set / --config' + (f' and {new("pot_")} in --params (with --config: leave --params out)' if bridge
                    else ', and in --params the control that turns it (a pot that the user cannot turn is a TRIMMER in the netlist)') + '; ONE level is enough (`--levels -10`). Save it as evidence/audit4b_pots.txt and cite it')
    return errs

# CPU_FAIL = 95.0% (<= 96 kHz) is strictly a real-time dropout/xrun safety fuse, NOT a CPU quality benchmark.
# The sole Gate CPU optimality yardstick is the lightest os-pick config at the psychoacoustic boundary (NMR <= 0 dB).
CPU_FAIL = 95.0

def cpu_report(body):
    pts, by_fs = [], {}
    for line in body.splitlines():
        if line.lstrip().startswith('#'): continue
        is_1k = bool(re.search(r'\b1(?:\.0+)?\s*kHz\b', line, re.I))
        for raw_p, raw_fs in re.findall(r'([0-9.]+)\s*%\s*@\s*([0-9.]+)\s*k', line):
            p, fs = float(raw_p), float(raw_fs)
            pts.append((p, fs))
            by_fs.setdefault(fs, []).append((p, is_1k))
    if not pts: return ''
    lo = min(pts, key=lambda x: x[0]); hi = max(pts, key=lambda x: x[0])
    rng = f'{lo[0]:.2f}%' if lo[0] == hi[0] else f'{lo[0]:.2f}%..{hi[0]:.2f}%'
    msg = f'{rng} (worst {hi[0]:.2f}% @ {hi[1]:g}k)'
    flat = []
    for fs in sorted(by_fs):
        base = [p for p, is_1k in by_fs[fs] if is_1k and p > 0]
        if base:
            flat.append(f'{max(p for p, _ in by_fs[fs]) / min(base):.2f}x @ {fs:g}k')
    if flat:
        msg += f', flatness worst/1kHz={", ".join(flat)}'
    return msg

def _validate_cpu(body, bn, max_pct=CPU_FAIL, on_disk=True):
    """on_disk=False: what the tool has just printed (`freeze` runs the command again); only a file carries the seal"""
    errs = []
    ok = seal_ok(body)
    if ok is False: errs.append(f'{bn} was edited after it was measured (its `# seal sha256` line does not fit the lines above it): run `gmk.py os-pick --cpu-only --dsp dsp` again')
    elif ok is None and on_disk and re.search(r'^# (?:gmk|cmd:).* os-pick .*(?:--dsp|--cpu-only)\b|^\s*stereo product\b', body, re.M): errs.append(f'{bn} has no `# seal sha256` line (it ties the figures to the DSP stamp): run `gmk.py os-pick --cpu-only --dsp dsp` again')
    max_ns = (1e9 / 48000.0) * (max_pct / 100.0)
    data_body = '\n'.join(l for l in body.splitlines() if l.strip() and not l.lstrip().startswith('#'))
    ns_vals = re.findall(r'([^\s(]+)\s*ns/(?:stereo_)?spl\b', data_body)
    pct_vals = re.findall(r'([^\s(]+)%\s*@\s*([0-9.]+)\s*k', data_body)
    ss_vals = re.findall(r'([^\s(]+)\s*s/s\b', data_body)
    cpu_vals = re.findall(r'([-+]?(?:nan|inf(?:inity)?|[0-9.]+(?:e[-+]?[0-9]+)?))\s*%\s*CPU\b', data_body, re.I)      # `5.01% CPU` (cpu_bench output): was never read
    if not (ns_vals or pct_vals or ss_vals or cpu_vals):
        errs.append(f'{bn} missing CPU measurement (ns/spl, % @ fs, or s/s)')
        return errs
    for raw in ns_vals:
        v = _pfloat(raw)
        if v is None or v <= 0.0 or v > max_ns:
            errs.append(f'{bn} CPU {raw} ns/spl invalid or exceeds real-time ceiling {max_ns:.1f} ns/spl ({max_pct:g}% @ 48k)')
    for raw_p, raw_fs in pct_vals:
        vp = _pfloat(raw_p)
        if vp is None or vp <= 0.0 or (vp > max_pct and (_pfloat(raw_fs) or 0.0) <= 96.0):
            errs.append(f'{bn} CPU {raw_p}% @ {raw_fs}k invalid or exceeds {max_pct:g}% ceiling')
    for raw_c in cpu_vals:
        vc = _pfloat(raw_c)
        if vc is None or vc <= 0.0 or vc > max_pct:
            errs.append(f'{bn} CPU {raw_c}% CPU invalid or exceeds {max_pct:g}% ceiling')
    for raw_s in ss_vals:
        vs = _pfloat(raw_s)
        if vs is None or vs <= 0.0 or vs > (max_pct / 100.0):
            errs.append(f'{bn} CPU {raw_s} s/s invalid or exceeds {max_pct / 100.0:.2f} s/s ({max_pct:g}% ceiling)')
    return errs

def _validate_pluginval(body, bn, root=None):
    """root: the Project; the plugin on disk must be the one the log names (`# vst3 <name> sha256 <16 hex>`, the line of hph_check.py, here from `gmk.py dsp-stamp --vst3`)."""
    errs = []
    if set(re.findall(r'Strictness level:\s*(\d+)', body)) != {'10'} or not re.search(r'^SUCCESS\s*$', body, re.M):
        errs.append(f'{bn} missing pluginval strictness 10 SUCCESS')
    if re.search(r'Skipping vst3 validator', body, re.I):
        errs.append(f'{bn} pluginval skipped vst3 validator: re-run with --vst3validator <path>')
    failed_lines = [l.strip() for l in body.splitlines()
                    if re.search(r'\bFAILED\b', re.sub(r'\b0\s+FAILED\b', '', l))]      # `FAILED: crash (0 FAILED so far)` is a failure
    if failed_lines:
        errs.append(f'{bn} pluginval contains {len(failed_lines)} FAILED line(s) (e.g. {failed_lines[0][:60]!r})')
    again = f'`gmk.py dsp-stamp --vst3 <.vst3> > {bn or "evidence/pluginval.txt"}`, then `pluginval --strictness-level 10 --validate <.vst3>` >> it'
    named = re.findall(r'^# vst3 (.+) sha256 ([0-9a-f]{16})$', body, re.M)
    if not named: return errs + [f'{bn} does not say which plugin was tested: {again}']
    parts = re.split(r'^Started validating: *(.+)$', body, flags=re.M | re.I); runs = [(re.split(r'[/\\]', x.strip().rstrip('/\\'))[-1], t) for x, t in zip(parts[1::2], parts[2::2])]      # what each run printed, up to the next one
    ran = [n for n, _ in runs if n.lower().endswith('.vst3')]
    other = sorted(set(ran) - {n for n, _ in named})
    if other: errs.append(f'{bn} pluginval ran on {", ".join(other)}, the `# vst3` line names {", ".join(n for n, _ in named)}: {again}')
    if not ran: errs.append(f'{bn} no `Started validating:` line: keep what pluginval prints on the screen (its own --output-dir file does not have that line), from the first line: {again}')
    preamble_strict = set(re.findall(r'Strictness level:\s*(\d+)', parts[0]))
    if preamble_strict != {'10'} or any(re.search(r'Strictness level:\s*\d+', t) for _, t in runs):
        bad_strict = [n for n, t in runs if set(re.findall(r'Strictness level:\s*(\d+)', t)) != {'10'}]
        if bad_strict: errs.append(f'{bn} missing strictness 10 in `Started validating: {"`, `".join(dict.fromkeys(bad_strict))}`: {again}')
    cut = [n for n, t in runs if not re.search(r'^SUCCESS\s*$', t, re.M)]      # pluginval prints SUCCESS or FAILURE at the end of each run (its Source/Validator.cpp)
    if cut: errs.append(f'{bn} no SUCCESS after `Started validating: {"`, `".join(dict.fromkeys(cut))}`: that run is cut or failed: {again}')
    idle = sorted({n for n, _ in named} - set(ran)) if ran else []
    if idle: errs.append(f'{bn} the `# vst3` line names {", ".join(idle)}, pluginval ran on {", ".join(sorted(set(ran)))} only: {again}')
    disk = hph_files(root)[1] if root is not None else []; rel = lambda p: os.path.relpath(p, root).replace(os.sep, '/')
    same = [(p, h) for p in disk for n, h in named if os.path.basename(p) == n]
    empty = [rel(p) for p, _ in same if not vst3_binary(p)]; old = [rel(p) for p, h in same if vst3_sha(p) != h] if same else [rel(p) for p in disk]
    left = [p for p in disk if os.path.basename(p) not in {n for n, _ in named}] if same else []
    if left:                                                  # one log per plugin: tested = named, with the sha of the build on disk, by a log that passes
        good = [t for f in project_files(root, 'pluginval*') if os.path.isfile(f) and f.lower().endswith(('.txt', '.log')) for t in [read_text(f)] if not _validate_pluginval(t, os.path.basename(f))]
        tested = {x for t in good for x in re.findall(r'^# vst3 (.+) sha256 ([0-9a-f]{16})$', t, re.M)}
        left = [rel(p) for p in left if (os.path.basename(p), vst3_sha(p)) not in tested]
    if left: errs.append(f'{bn} {", ".join(left[:4])}: in the Project, never tested: {again} (old builds: delete them or move them to superseded/)')
    if empty: errs.append(f'{bn} {", ".join(empty)}: no plugin binary inside, build it again')
    if old: errs.append(f'STALE {bn}: not made on {", ".join(old[:4])}: {again} (old builds: delete them or move them to superseded/)')
    return errs

HPH_BLOCK_MAX, HPH_RESET_MAX = 1e-4, 1e-5      # hph 0.2.0 warns above these and still prints [PASS]
HPH_CHECKS = ['ABI & Extensions', 'Bypass & Smoothing', 'DSP Invariance', 'Extended Contracts', 'Numerical Health', 'Parameters', 'Ports', 'Real-Time Safety', 'State & Determinism']

def vst3_sha(path):
    """sha256 (16) over the names and bytes of every file of a .vst3 (a folder on Linux/Windows/macOS, or one file)."""
    h = hashlib.sha256()
    for f in sorted(os.path.join(dp, x) for dp, _, fn in os.walk(path) for x in fn) if os.path.isdir(path) else [path]:
        h.update(os.path.relpath(f, path).replace(os.sep, '/').encode() + b'\0')
        if os.path.islink(f) and not os.path.isfile(f): h.update(os.readlink(f).encode()); continue
        with open(f, 'rb') as fh: h.update(hashlib.sha256(fh.read()).digest())
    return h.hexdigest()[:16]

def vst3_binary(path):
    """True when a .vst3 (folder or file) holds a program: ELF (Linux), PE (Windows) or Mach-O (macOS)."""
    for f in [os.path.join(dp, x) for dp, _, fn in os.walk(path) for x in fn] if os.path.isdir(path) else [path]:
        if not os.path.isfile(f): continue
        with open(f, 'rb') as fh: b = fh.read(4)
        if b[:2] == b'MZ' or b in (b'\x7fELF', b'\xcf\xfa\xed\xfe', b'\xce\xfa\xed\xfe', b'\xca\xfe\xba\xbe'): return True
    return False

def hph_files(root):
    """-> ([hph reports], [.vst3]) in a project, superseded/ left out, folder links not followed. A report is known by its name (hph*.txt|log|json) or by the
    line hph_check.py writes, so `MP566_hph.txt` or a .md copy is read too and notes about hph are not."""
    reps, vst = [], []
    for dp, dn, fn in os.walk(root):
        vst += [os.path.join(dp, x) for x in sorted(dn + fn) if x.lower().endswith('.vst3')]
        dn[:] = sorted(d for d in dn if d not in ('superseded', '.git') and not d.lower().endswith('.vst3'))
        for f in sorted(fn):
            p = os.path.join(dp, f)
            if not f.lower().endswith(('.txt', '.log', '.json', '.md')) or not os.path.isfile(p): continue
            if re.match(r'hph.*(txt|log|json)$', f, re.I): reps.append(p); continue
            if re.search(r'^# hph validate ', read_text(p), re.M): reps.append(p)      # the whole file, UTF-16 of a Windows `>` too
    return reps, vst

def _validate_hph(body, bn):
    """Report written by tools/extra/hph_check.py around `hph validate` (hph 0.2.0). The numbers decide: hph prints [PASS] at any block-size or reset
    difference. Its own heap count covers every thread and misses malloc + free in one call, so the per-thread line of hph_check.py replaces it. -> [error]"""
    head = re.findall(r'^# hph validate .*\(rc (-?\d+)\)\s*$', body, re.M); reports = re.findall(r'^=== Validation Report: ', body, re.M)
    m = re.search(r'^Summary: (\d+)/(\d+) checks passed \((\d+) failed\)', body, re.M)
    if len(head) != 1: return [f'{bn} was not written by tools/extra/hph_check.py']
    errs = [f'{bn} {l}' for l in re.findall(r'^(?:FAIL |=> FAIL).*', body, re.M)]
    if head[0] not in ('0', '1'): errs.append(f'{bn} hph ended with rc {head[0]}')
    if len(reports) != 1 or not m: errs.append(f'{bn} holds {len(reports) if m else 0} whole hph report(s), expected 1')
    if len(reports) != 1: return errs      # a cut report still holds the numbers above the cut
    if not re.search(r'^=> PASS\s*\Z', body, re.M) and not errs: errs.append(f'{bn} does not end with => PASS (cut file?)')
    rows = [(c.strip(), b == 'PASS', t) for b, c, t in re.findall(r'^\s*\[(PASS|FAIL)\] ([^|\n]*)\|[^\n]*\n\s*-> ([^\n]*)', body, re.M)]
    n_bad = sum(not ok for _, ok, _ in rows)
    if m and (sorted(c for c, _, _ in rows) != HPH_CHECKS or m.groups() != (str(len(rows) - n_bad), str(len(rows)), str(n_bad))):
        errs.append(f'{bn} the {len(rows)} check(s) and `{m.group(0)}` do not match the 9 checks of hph 0.2.0')
    det = ' | '.join(t for _, _, t in rows)
    for label, rx, cap in (('block-size', r'Max delta across block sizes: ([^\s|]+)', HPH_BLOCK_MAX), ('post-reset', r'post-reset max sample delta: ([^\s|]+)', HPH_RESET_MAX)):
        got = re.findall(rx, det) or ['missing']; over = [x for x in got if (v := _pfloat(x)) is None or not 0.0 <= v <= cap]      # every one that is printed
        if over: errs.append(f'{bn} {label} difference {over[0]} (limit {cap:g}; the [PASS] of hph does not judge it)')
    ms = list(re.finditer(r'NaNs: (\d+), Infs: (\d+), Subnormals: (\d+)', det)); m = next((x for x in ms if any(map(int, x.groups()))), ms[0] if ms else None)
    if not m or any(int(x) for x in m.groups()): errs.append(f'{bn} {m.group(0) if m else "NaN/Inf line missing"}')
    ms = list(re.finditer(r'RT allocs: \d+, RT frees: \d+, bytes: \d+, thread violations: (\d+)', det)); m = next((x for x in ms if int(x.group(1))), ms[0] if ms else None)
    if not m or int(m.group(1)): errs.append(f'{bn} {m.group(1) + " thread violation(s)" if m else "real-time line missing"}')
    heap = [int(x) for x in re.findall(r'^# heap calls inside process\(\): same thread (\d+)', body, re.M)]
    if not heap: errs.append(f'{bn} heap calls inside process() were not counted (Linux and gcc needed)')
    elif any(heap): errs.append(f'{bn} {max(heap)} heap call(s) on the audio thread inside process()')
    bad = [c for c, ok, t in rows if not ok and not (heap and not any(heap) and c == 'Real-Time Safety')]
    if bad: errs.append(f'{bn} hph [FAIL]: {", ".join(bad)}')
    return errs

def hph_measured(body):
    """Failures that this report of hph_check.py measured: a number over its limit, a [FAIL] row, a crash. A run that never started, was stopped or cut has none -> [error]"""
    if '=== Validation Report: ' in body and not re.search(r'^Summary: ', body, re.M):
        body = re.sub(
            r'^(?!#)[^\n]*(?:across block sizes|sample delta):\s*[-+]?(?:\d+\.\d*[eE][-+]?|\d+[eE][-+]?|\d+\.)\s*\n*((?:^(?:FAIL |=> ).*\n?)*)\Z',
            r'\1', body, count=1, flags=re.M,
        )      # only drop the last line when cut mid-number (e.g. 0.00e, 9.0e-, 1.); keep complete numbers (1.04, 2, 1.5, 1.04e0, NaN, inf, NaNs: 3)
    heap = re.search(r'^# heap calls inside', body, re.M); num = r'[-+]?(?:nan|inf(?:inity)?|\d+\.?\d*(?:e[-+]?\d+)?)'
    rx = rf'ended with rc (?:-(?:4|6|7|8|10|11)|\d{{9,}})$|difference {num} \(limit|NaNs: |thread violation|heap call\(s\)|hph \[FAIL\]: ' + ('' if heap else '(?!Real-Time Safety$)')
    return [e.strip() for e in _validate_hph(re.sub(r'^(?:FAIL |=> ).*\n?', '', body, flags=re.M), '') if re.search(rx, e, re.I)]

def release_verdict_bad(path, decisions_text, cited=False):
    """L45/C1/C3. -> [msg] for an evidence file holding a failing/incomplete verdict line unless ACCEPTed in the last block of DECISIONS.md with matching sha256.
    cited=True: a cited file of any other kind (curve-check, freeze, a mutation run, notes): only a verdict `=> FAIL | NOT .. | SỬA` or the mutation score counts, its text may talk about failures."""
    body = read_text(path)
    hits = []
    for l in body.splitlines():
        s = l.strip()
        if s.startswith('# diag'):
            d = s[6:].strip(); mm = re.search(r'Mutation score:\s*(\d+)\s*/\s*(\d+)', d)      # audit-4b writes `verdict` for `=>` and `over` for FAIL in its copy, so these forms are somebody hiding a verdict
            if re.match(r'=>\s*(S[ỬUƯ]A|FAIL|NOT)\b', d, re.I) or re.match(r'rc=-?[1-9]', d) or mm and (mm.group(1) != mm.group(2) or int(mm.group(2)) < 20): hits.append(s)
            continue        # 0.16.14: the full-band null of audit-4b is printed as a diagnostic copy (not gated); only the gated verdict counts
        if re.match(r'=>\s*(S[ỬUƯ]A|FAIL|NOT)\b', s, re.I) or not cited and (re.match(r'FAIL\b', s)
                or re.search(r'\(FAIL[:)\s]', s) or re.search(r':\s*FAIL\b', s)
                or re.match(r'rc=-?[1-9]', s) or 'verdict SỬA' in s
                or re.match(r'FAILED\b', s) or re.search(r'(?<!\b0 )\bFAILED:', s) or re.search(r'\bFailed to run\b', s, re.I)
                or re.search(r'\bsegmentation fault\b|\bcore dumped\b|AddressSanitizer|runtime error:', s, re.I)
                or re.search(r'oracle\s+\w+\s*:\s*(?:FAIL|NOT RUN)\b', s, re.I)
                or re.search(r'\bNOT RUN\b', s) or re.search(r'\bnot run:', s, re.I)):
            hits.append(s)
        else:
            mm = re.search(r'Mutation score:\s*(\d+)\s*/\s*(\d+)', s)
            if mm and (mm.group(1) != mm.group(2) or int(mm.group(2)) < 20):      # audit-mutate runs 20 mutations and all must be caught
                hits.append(s)
    if not hits: return []
    bn = os.path.basename(path)
    fsha = sha(path, 8)
    if _has_valid_accept(path, decisions_text): return []     # 0.16.32: the one ACCEPT parser (approvals.py)
    return [f'{bn} holds {len(hits)} failing verdict line(s) (e.g. {hits[0][:60]!r}); fix it or write `ACCEPT {bn} sha256={fsha}: <reason>` in the last block of DECISIONS.md']

