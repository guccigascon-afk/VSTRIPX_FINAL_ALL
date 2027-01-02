"""gmk.cache — Content-addressed disk cache (~/.gmk_cache/, bypass via GMK_NO_CACHE=1).

Addresses 4 verified traps:
- Trap A/B: Normalize ngspice `.include`/`.inc`/`.lib` paths (spice.py:232-258) to content SHA-256 and normalize netlist basename header (spice.py:259).
- Trap C: Concurrency/Windows-safe create-once directories catching FileExistsError/OSError (never os.replace over non-empty dir), with JSON manifest integrity verification.
- Trap D: Content-hash C++ source + resolved local `#include "..."` headers by relative logical path (never temp file paths) + binary identity (`tool_id`) for build_cpp & tablegen._cc.
"""
import contextlib
import hashlib
import json
import os
import re
import shutil
import threading
import uuid

_READY_FILE = '_READY'
_INCLUDE_SPICE_RE = re.compile(r"""^(\s*\.(?:include|inc)\s+)(?:"([^"]+)"|'([^']+)'|([^\s;]+))(.*)$""", re.I)
_LIB_SPICE_RE = re.compile(r"""^(\s*\.lib\s+)(?:"([^"]+)"|'([^']+)'|(\S+))(\s+\S+.*)$""", re.I)
_NETLIST_HDR_RE = re.compile(r'^(\*\s*gmk\s+\S+\s+spice\s*\|\s*netlist\s+)\S+(\s+sha256\s+[0-9a-f]+\s*\|.*)$', re.I)
_CPP_INC_RE = re.compile(r'^\s*#\s*include\s+"([^"]+)"', re.M)
_CPP_ANGLE_INC_RE = re.compile(r'^\s*#\s*include\s+<([^>]+)>', re.M)
_ENV_KEYS = ('INCLUDE', 'LIB', 'VCToolsVersion', 'CPATH', 'CPLUS_INCLUDE_PATH')
_TOOL_ID_CACHE = {}


def enabled():
    """True unless GMK_NO_CACHE is set to a truthy value (1/true/yes/on)."""
    v = (os.environ.get('GMK_NO_CACHE') or '').strip().lower()
    return v not in ('1', 'true', 'yes', 'on')


def cache_root():
    """Return cache root directory (~/.gmk_cache or GMK_CACHE_DIR)."""
    env_dir = (os.environ.get('GMK_CACHE_DIR') or '').strip()
    return os.path.abspath(env_dir) if env_dir else os.path.join(os.path.expanduser('~'), '.gmk_cache')


def _sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def tool_id(binary, env=None):
    """Stable identity for an external binary (resolved path + size + content hash + optional toolchain env)."""
    if not binary:
        return 'missing'
    resolved = shutil.which(binary) if not os.path.sep in str(binary) and not os.path.isfile(binary) else binary
    target = resolved or binary
    try:
        real = os.path.realpath(target)
        st = os.stat(real)
        if not os.path.isfile(real):
            base_id = f'{real}|missing'
        else:
            cache_k = (real, st.st_size, st.st_mtime_ns)
            digest = _TOOL_ID_CACHE.get(cache_k)
            if digest is None:
                digest = _sha256_file(real)[:16]
                _TOOL_ID_CACHE[cache_k] = digest
            base_id = f'{real}|{st.st_size}|{digest}'
    except OSError:
        base_id = f'{binary}|missing'
    if env:
        env_items = [(k, str(env[k])) for k in _ENV_KEYS if k in env and env[k] is not None]
        if env_items:
            env_sig = _sha256_bytes(json.dumps(env_items, sort_keys=True).encode('utf-8'))[:16]
            return f'{base_id}|env={env_sig}'
    return base_id


def _replace_spice_path(m, base_dir=None):
    inc_p = m.group(2) or m.group(3) or m.group(4)
    q = '"' if m.group(2) is not None else ("'" if m.group(3) is not None else '')
    tail = m.group(5)
    target = inc_p
    if inc_p and not os.path.isabs(inc_p) and base_dir:
        cand = os.path.join(base_dir, inc_p)
        if os.path.isfile(cand):
            target = cand
    if target and os.path.isfile(target):
        try:
            return f'{m.group(1)}{q}sha256:{_sha256_file(target)}{q}{tail}'
        except OSError:
            return None
    return None


def normalize_spice_deck(text, base_dir=None):
    """Normalize absolute `.include`/`.inc`/`.lib` paths (spice.py:232-258) and netlist basename header (spice.py:259)."""
    out = []
    for line in text.splitlines():
        m_hdr = _NETLIST_HDR_RE.match(line)
        if m_hdr:
            out.append(f'{m_hdr.group(1)}<net>{m_hdr.group(2)}')
            continue
        m_inc = _INCLUDE_SPICE_RE.match(line)
        if m_inc:
            rep = _replace_spice_path(m_inc, base_dir=base_dir)
            if rep is not None:
                out.append(rep)
                continue
        m_lib = _LIB_SPICE_RE.match(line)
        if m_lib:
            rep = _replace_spice_path(m_lib, base_dir=base_dir)
            if rep is not None:
                out.append(rep)
                continue
        out.append(line)
    return '\n'.join(out) + ('\n' if text.endswith('\n') else '')


def spice_cache_key(text, ngspice_id='', base_dir=None):
    """Stable SHA-256 key for a normalized ngspice deck + binary identity."""
    norm = normalize_spice_deck(text, base_dir=base_dir)
    payload = f'v2|ngspice={ngspice_id}\n{norm}'.encode('utf-8', errors='replace')
    return _sha256_bytes(payload)


def _resolve_cpp_includes(txt, src_dir, include_dirs, visited):
    """Resolve quoted `"..."` (src_dir + include_dirs) and angle `<...>` (include_dirs only) includes."""
    abs_inc_dirs = [os.path.abspath(str(d)) for d in include_dirs if d]
    quoted_dirs = [src_dir, *abs_inc_dirs]
    items = []
    for inc in _CPP_INC_RE.findall(txt):
        for d in quoted_dirs:
            cand = os.path.join(d, inc)
            if os.path.isfile(cand):
                items.extend(_collect_local_headers(cand, include_dirs, visited, logical_name=inc))
                break
    for inc in _CPP_ANGLE_INC_RE.findall(txt):
        for d in abs_inc_dirs:
            cand = os.path.join(d, inc)
            if os.path.isfile(cand):
                items.extend(_collect_local_headers(cand, include_dirs, visited, logical_name=f'<{inc}>'))
                break
    return items


def _collect_local_headers(src_path, include_dirs, visited=None, logical_name=None):
    """Recursively hash contents of local `"..."` and in-include_dirs `<...>` headers keyed by relative logical path."""
    if visited is None:
        visited = set()
    real = os.path.realpath(src_path)
    if real in visited or not os.path.isfile(real):
        return []
    visited.add(real)
    try:
        with open(real, 'rb') as fh:
            raw = fh.read()
    except OSError:
        return []
    rel_key = (logical_name or os.path.basename(real)).replace('\\', '/')
    items = [(rel_key, _sha256_bytes(raw))]
    txt = raw.decode('utf-8', errors='replace')
    items.extend(_resolve_cpp_includes(txt, os.path.dirname(real), include_dirs, visited))
    return items


def cpp_build_key(compiler_id, flags, defs, src_path, include_dirs=()):
    """Content-addressed SHA-256 key for C++ compilation (Trap D: hashes contents, not temp paths)."""
    h = hashlib.sha256()
    h.update(f'v2|cc={compiler_id}|flags={" ".join(str(x) for x in flags)}|defs={" ".join(str(x) for x in defs)}\n'.encode('utf-8'))
    src_bytes = None
    if os.path.isfile(src_path):
        try:
            with open(src_path, 'rb') as fh:
                src_bytes = fh.read()
        except OSError:
            src_bytes = None
    if src_bytes is not None:
        h.update(b'SRC:' + _sha256_bytes(src_bytes).encode('ascii') + b'\n')
        visited = {os.path.realpath(src_path)}
        txt = src_bytes.decode('utf-8', errors='replace')
        hdrs = _resolve_cpp_includes(txt, os.path.dirname(os.path.abspath(src_path)), include_dirs, visited)
        for name, digest in sorted(hdrs):
            h.update(f'HDR:{name}={digest}\n'.encode('utf-8'))
    else:
        h.update(f'MISSING:{src_path}\n'.encode('utf-8'))
    return h.hexdigest()


def _safe_segment(val):
    """True iff val is a non-empty single path segment without separators or NUL."""
    return (
        isinstance(val, str)
        and bool(val)
        and val not in ('.', '..')
        and '/' not in val
        and '\\' not in val
        and '\x00' not in val
    )


def _safe_rel_path(base_dir, rel):
    """True iff rel is a safe relative path strictly inside base_dir and not _READY."""
    if not isinstance(rel, str) or not rel or '\x00' in rel or os.path.isabs(rel):
        return False
    norm = os.path.normpath(rel)
    if norm == _READY_FILE or rel == _READY_FILE or norm in ('.', '..'):
        return False
    try:
        base_real = os.path.realpath(base_dir)
        target_real = os.path.realpath(os.path.join(base_real, rel))
        if target_real == base_real or os.path.commonpath([base_real, target_real]) != base_real:
            return False
    except (OSError, ValueError):
        return False
    return True


def _ready_ok(final_dir, required=()):
    """Verify `_READY` JSON manifest and every recorded file's existence, size, and SHA-256."""
    ready_p = os.path.join(final_dir, _READY_FILE)
    if not os.path.isfile(ready_p):
        return False
    try:
        with open(ready_p, 'r', encoding='utf-8') as fh:
            meta = json.load(fh)
    except (OSError, ValueError, TypeError):
        return False
    if not isinstance(meta, dict) or meta.get('v') != 1 or not isinstance(meta.get('files'), dict):
        return False
    files = meta['files']
    for req in required:
        if req not in files:
            return False
    for rel, rec in files.items():
        if not isinstance(rec, dict) or not _safe_rel_path(final_dir, rel):
            return False
        fp = os.path.join(final_dir, rel)
        try:
            if not os.path.isfile(fp) or os.path.getsize(fp) != rec.get('size'):
                return False
            if _sha256_file(fp) != rec.get('sha256'):
                return False
        except OSError:
            return False
    return True


def get_dir(namespace, key, required=()):
    """Return final cache directory path if ready and integrity-verified, else None."""
    if not enabled() or not _safe_segment(namespace) or not _safe_segment(key):
        return None
    final_dir = os.path.join(cache_root(), namespace, key)
    if _ready_ok(final_dir, required=required):
        return final_dir
    return None


@contextlib.contextmanager
def _key_lock(ns_dir, key):
    """Cross-platform per-key advisory lock (stdlib fcntl.flock on POSIX, msvcrt.locking on Windows)."""
    lock_name = f'.lock_{_sha256_bytes(str(key).encode("utf-8"))[:16]}'
    lock_path = os.path.join(ns_dir, lock_name)
    with open(lock_path, 'a+b') as lfh:
        if os.name == 'nt':
            import msvcrt
            lfh.seek(0, os.SEEK_END)
            if lfh.tell() == 0:
                lfh.write(b'\0')
                lfh.flush()
            lfh.seek(0)
            msvcrt.locking(lfh.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                try:
                    lfh.seek(0)
                    msvcrt.locking(lfh.fileno(), msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
        else:
            import fcntl
            fcntl.flock(lfh.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lfh.fileno(), fcntl.LOCK_UN)


def _quarantine_corrupt_dir(ns_dir, final_dir):
    """Move a corrupt/incomplete final_dir aside and remove it (never os.replace over non-empty dir)."""
    corrupt_tmp = os.path.join(ns_dir, f'.corrupt_{os.getpid()}_{threading.get_ident()}_{uuid.uuid4().hex[:8]}')
    try:
        os.rename(final_dir, corrupt_tmp)
    except (FileNotFoundError, OSError):
        return
    if _ready_ok(corrupt_tmp):
        try:
            os.rename(corrupt_tmp, final_dir)
            return
        except (FileExistsError, OSError):
            pass
    if os.path.isdir(corrupt_tmp) and not os.path.islink(corrupt_tmp):
        shutil.rmtree(corrupt_tmp, ignore_errors=True)
    else:
        try:
            os.remove(corrupt_tmp)
        except OSError:
            pass


def put_dir(namespace, key, files):
    """Create-once content-addressed cache directory (Trap C: never os.replace over non-empty dir).

    Self-heals stale/corrupt `final_dir` entries by quarantining them before atomic rename.
    `files` is a mapping of relative filename -> bytes (or existing source file path when value is str).
    Returns the final directory path (or None when disabled or incomplete).
    """
    if not enabled() or not _safe_segment(namespace) or not _safe_segment(key):
        return None
    final_dir = None
    tmp_dir = None
    try:
        ns_dir = os.path.join(cache_root(), namespace)
        os.makedirs(ns_dir, exist_ok=True)
        final_dir = os.path.join(ns_dir, key)
        if _ready_ok(final_dir):
            return final_dir

        tmp_dir = os.path.join(ns_dir, f'.tmp_{os.getpid()}_{threading.get_ident()}_{uuid.uuid4().hex[:8]}')
        os.makedirs(tmp_dir, exist_ok=False)
        manifest = {}
        for rel, val in files.items():
            if not _safe_rel_path(tmp_dir, rel):
                shutil.rmtree(tmp_dir, ignore_errors=True)
                return None
            dst = os.path.join(tmp_dir, rel)
            parent = os.path.dirname(dst)
            if parent and parent != tmp_dir:
                os.makedirs(parent, exist_ok=True)
            if isinstance(val, (bytes, bytearray)):
                data = bytes(val)
                with open(dst, 'wb') as fh:
                    fh.write(data)
                manifest[rel] = {'size': len(data), 'sha256': _sha256_bytes(data)}
            elif isinstance(val, str) and os.path.isfile(val):
                shutil.copy2(val, dst)
                manifest[rel] = {'size': os.path.getsize(dst), 'sha256': _sha256_file(dst)}
            else:
                shutil.rmtree(tmp_dir, ignore_errors=True)
                return None
        with open(os.path.join(tmp_dir, _READY_FILE), 'w', encoding='utf-8') as fh:
            json.dump({'v': 1, 'files': manifest}, fh, sort_keys=True)
        with _key_lock(ns_dir, key):
            if _ready_ok(final_dir):
                shutil.rmtree(tmp_dir, ignore_errors=True)
                return final_dir
            for _attempt in range(3):
                if os.path.lexists(final_dir) and not _ready_ok(final_dir):
                    _quarantine_corrupt_dir(ns_dir, final_dir)
                try:
                    os.rename(tmp_dir, final_dir)
                    return final_dir
                except (FileExistsError, OSError):
                    if _ready_ok(final_dir):
                        shutil.rmtree(tmp_dir, ignore_errors=True)
                        return final_dir
            shutil.rmtree(tmp_dir, ignore_errors=True)
            return final_dir if _ready_ok(final_dir) else None
    except OSError:
        if tmp_dir is not None:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        return final_dir if (final_dir is not None and _ready_ok(final_dir)) else None
