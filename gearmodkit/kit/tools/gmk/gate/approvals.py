"""gmk.gate.approvals — External approval, ACCEPT, and path helpers."""
"""gmk.gate — check, lock, init, release_verdict_bad. Tách từ gmk.py (0.13.8, Bước 2 / 1B); logic giữ nguyên."""
import math, os, re
from gmk.core import is_generated_dk_header, is_partitioned_header, last_block, md_visible, sha


def _pfloat(s):
    try:
        v = float(s)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None

# 0.16.32 (G1): ONE place decides what a code fence hides and what an ACCEPT is. commands.py counted ACCEPT after stripping ``` over the WHOLE text, validators.py/approvals.py stripped
# only inside the last block: one stray ``` line before the heading and one after the ACCEPT hid it from the count yet left it valid (a failing evidence passed, X13).
# Now: strip over the whole text first, then cut the last block. A fence that is never closed hides the rest of the file (fail closed: a hidden ACCEPT is no ACCEPT).
# Comments, ~~~ fences and 4-space blocks: the one rule in core.md_visible, the same that the Gate is read with.
def strip_fences(text):
    out, fence = [], None
    for line in md_visible(text).split('\n'):
        if fence:
            m_close = re.fullmatch(r' {0,3}(`{3,}|~{3,})[ \t]*', line)
            if m_close and m_close.group(1)[0] == fence[0] and len(m_close.group(1)) >= fence[1]:
                fence = None
            out.append('')
            continue
        m_open = re.match(r' {0,3}(`{3,}|~{3,})(.*)$', line)
        if m_open:
            ch, info = m_open.group(1)[0], m_open.group(2)
            # CommonMark: backtick fence info string cannot contain backticks
            if ch != '`' or '`' not in info:
                fence = (ch, len(m_open.group(1)))
                out.append('')
                continue
        out.append(line)
    return '\n'.join(out)

def accept_lines(text):
    """Every ACCEPT / ACCEPT_SRC line outside code fences (the count `check` prints)."""
    return [m.strip() for m in re.findall(r'^\s*[-*]?\s*(ACCEPT(?:_SRC)?\b.*)$', strip_fences(text), re.M | re.I)]

def accept_scope(decisions_text):
    clean = strip_fences(decisions_text)
    return last_block(clean) if '## Block' in clean else clean

def _has_valid_accept(path, decisions_text):
    """`ACCEPT <file> sha256=<hash>: <reason >= 15 chars>` in the last block, outside code fences, whose hash is this file's."""
    bn = os.path.basename(path)
    p_norm = os.path.normpath(path.replace('\\', '/')).replace('\\', '/')
    fsha = sha(path, 8).lower()
    scope = accept_scope(decisions_text)
    for m_acc in re.finditer(
        r'^\s*[-*]?\s*ACCEPT\s+(\S+)\s+sha256=([0-9a-f]{8,64})\s*[:\u2014-]\s*\S.{14,}$',
        scope, re.M | re.I,
    ):
        tok_norm = _norm_rel_path(m_acc.group(1))
        if tok_norm is None:
            continue
        if '/' in tok_norm:
            if not (p_norm == tok_norm or p_norm.endswith('/' + tok_norm)):
                continue
        elif tok_norm != bn:
            continue
        if m_acc.group(2)[:8].lower() == fsha:
            return True
    return False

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
    with open(ap, encoding='utf8', errors='replace') as _f:
        for raw in _f:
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
    fp = os.path.join(root, norm)
    if not os.path.isfile(fp):
        return False
    actual64 = sha(fp, 64).lower()
    for a_path, a_sha in approvals:
        a_norm = _norm_rel_path(a_path)
        if a_norm is not None and a_norm == norm:
            if actual64.startswith(a_sha):
                return True
    return False

def _is_partitioned_dsp(root, cfg):
    return any(is_partitioned_header(os.path.join(root, d_.split('@')[0])) for d_ in cfg.get('dsp', []))


def _generated_dk_headers(root, cfg):
    """Return [(rel_posix, sha64), ...] for generated DK headers (`dk emit` / `dk partition`)
    referenced by Gate `dsp:` or `emit:`."""
    seen = []
    out = []
    candidates = [d_.split('+')[0].split('@')[0] for d_ in cfg.get('dsp', [])]
    candidates += [tok for tok in cfg.get('emit', []) if tok.endswith('.h')]
    for rel in candidates:
        norm = rel.replace('\\', '/')
        if norm in seen:
            continue
        seen.append(norm)
        hp = os.path.join(root, norm)
        if os.path.isfile(hp) and is_generated_dk_header(hp):
            out.append((norm, sha(hp, 64)))
    return out

