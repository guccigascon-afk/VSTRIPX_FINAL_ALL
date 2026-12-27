"""gmk.cache — Content-addressed disk cache (~/.gmk_cache/, bypass via GMK_NO_CACHE=1).

Addresses 4 verified traps:
- Trap A/B: Normalize ngspice `.include "<abs_path>"` (spice.py:255-258) to content SHA-256 and normalize netlist basename header (spice.py:259).
- Trap C: Concurrency/Windows-safe create-once directories catching FileExistsError/OSError (never os.replace over non-empty dir).
- Trap D: Content-hash C++ source + resolved local `#include "..."` headers (never temp file paths) for build_cpp & tablegen._cc.
"""
import hashlib
import os
import re
import shutil
import threading
import uuid

_READY_FILE = '_READY'
_INCLUDE_SPICE_RE = re.compile(r'^(\s*\.include\s+")([^"]+)(".*)$', re.I)
_NETLIST_HDR_RE = re.compile(r'^(\*\s*gmk\s+\S+\s+spice\s*\|\s*netlist\s+)\S+(\s+sha256\s+[0-9a-f]+\s*\|.*)$', re.I)
_CPP_INC_RE = re.compile(r'^\s*#\s*include\s+"([^"]+)"', re.M)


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


def normalize_spice_deck(text):
    """Normalize absolute `.include "..."` paths (spice.py:255-258) and netlist basename header (spice.py:259)."""
    out = []
    for line in text.splitlines():
        m_hdr = _NETLIST_HDR_RE.match(line)
        if m_hdr:
            out.append(f'{m_hdr.group(1)}<net>{m_hdr.group(2)}')
            continue
        m_inc = _INCLUDE_SPICE_RE.match(line)
        if m_inc:
            inc_p = m_inc.group(2)
            if os.path.isfile(inc_p):
                out.append(f'{m_inc.group(1)}sha256:{_sha256_file(inc_p)}{m_inc.group(3)}')
                continue
        out.append(line)
    return '\n'.join(out) + ('\n' if text.endswith('\n') else '')


def spice_cache_key(text, ngspice_id=''):
    """Stable SHA-256 key for a normalized ngspice deck + binary identity."""
    norm = normalize_spice_deck(text)
    payload = f'v1|ngspice={ngspice_id}\n{norm}'.encode('utf-8', errors='replace')
    return _sha256_bytes(payload)


def _collect_local_headers(src_path, include_dirs, visited=None):
    """Recursively hash contents of local `#include "..."` files (not their temp paths)."""
    if visited is None:
        visited = set()
    real = os.path.abspath(src_path)
    if real in visited or not os.path.isfile(real):
        return []
    visited.add(real)
    with open(real, 'rb') as fh:
        raw = fh.read()
    items = [(os.path.basename(real), _sha256_bytes(raw))]
    txt = raw.decode('utf-8', errors='replace')
    search_dirs = [os.path.dirname(real), *[os.path.abspath(str(d)) for d in include_dirs if d]]
    for inc in _CPP_INC_RE.findall(txt):
        for d in search_dirs:
            cand = os.path.join(d, inc)
            if os.path.isfile(cand):
                items.extend(_collect_local_headers(cand, include_dirs, visited))
                break
    return items


def cpp_build_key(compiler_id, flags, defs, src_path, include_dirs=()):
    """Content-addressed SHA-256 key for C++ compilation (Trap D: hashes contents, not temp paths)."""
    h = hashlib.sha256()
    h.update(f'v1|cc={compiler_id}|flags={" ".join(str(x) for x in flags)}|defs={" ".join(str(x) for x in defs)}\n'.encode('utf-8'))
    if os.path.isfile(src_path):
        with open(src_path, 'rb') as fh:
            src_bytes = fh.read()
        h.update(b'SRC:' + _sha256_bytes(src_bytes).encode('ascii') + b'\n')
        visited = {os.path.abspath(src_path)}
        txt = src_bytes.decode('utf-8', errors='replace')
        search_dirs = [os.path.dirname(os.path.abspath(src_path)), *[os.path.abspath(str(d)) for d in include_dirs if d]]
        hdrs = []
        for inc in _CPP_INC_RE.findall(txt):
            for d in search_dirs:
                cand = os.path.join(d, inc)
                if os.path.isfile(cand):
                    hdrs.extend(_collect_local_headers(cand, include_dirs, visited))
                    break
        for name, digest in sorted(hdrs):
            h.update(f'HDR:{name}={digest}\n'.encode('utf-8'))
    else:
        h.update(f'MISSING:{src_path}\n'.encode('utf-8'))
    return h.hexdigest()


def get_dir(namespace, key):
    """Return final cache directory path if ready, else None."""
    if not enabled():
        return None
    final_dir = os.path.join(cache_root(), namespace, key)
    if os.path.isfile(os.path.join(final_dir, _READY_FILE)):
        return final_dir
    return None


def put_dir(namespace, key, files):
    """Create-once content-addressed cache directory (Trap C: never os.replace over non-empty dir).

    `files` is a mapping of relative filename -> bytes (or existing source file path when value is str).
    Returns the final directory path (or None when disabled).
    """
    if not enabled():
        return None
    ns_dir = os.path.join(cache_root(), namespace)
    os.makedirs(ns_dir, exist_ok=True)
    final_dir = os.path.join(ns_dir, key)
    if os.path.isfile(os.path.join(final_dir, _READY_FILE)):
        return final_dir

    tmp_dir = os.path.join(ns_dir, f'.tmp_{os.getpid()}_{threading.get_ident()}_{uuid.uuid4().hex[:8]}')
    try:
        os.makedirs(tmp_dir, exist_ok=False)
        for rel, val in files.items():
            dst = os.path.join(tmp_dir, rel)
            parent = os.path.dirname(dst)
            if parent and parent != tmp_dir:
                os.makedirs(parent, exist_ok=True)
            if isinstance(val, (bytes, bytearray)):
                with open(dst, 'wb') as fh:
                    fh.write(val)
            elif isinstance(val, str) and os.path.isfile(val):
                shutil.copy2(val, dst)
        with open(os.path.join(tmp_dir, _READY_FILE), 'w', encoding='utf-8') as fh:
            fh.write('ok\n')
        try:
            os.rename(tmp_dir, final_dir)
        except (FileExistsError, OSError):
            # Another worker populated final_dir concurrently (Linux FileExistsError / Windows PermissionError)
            shutil.rmtree(tmp_dir, ignore_errors=True)
            if os.path.isfile(os.path.join(final_dir, _READY_FILE)):
                return final_dir
            return None
        return final_dir
    except OSError:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return final_dir if os.path.isfile(os.path.join(final_dir, _READY_FILE)) else None
