"""gmk.highway: the 13 headers of google/highway that the stereo tube kernel of gmk_dk_runtime.h needs, pinned to one commit, each checked by sha256.

The kit does not carry them. `gmk.py highway fetch` downloads them once (1.9 MB) into the user cache; from then on everything is offline. dk emit / bridge /
partition copy them, with the licence, next to gmk_dk_runtime.h, so a product folder builds without the kit and without a network. Never fetched: the
kit still works, tube stages then run on the scalar solver (same solution, 4-6 times the CPU on a two-tube stage)."""
import hashlib, os, shutil, sys

VERSION = '1.4.0'
COMMIT = '2607d3b5b0113992fe84d3848859eae13b3b52c1'
URL = f'https://raw.githubusercontent.com/google/highway/{COMMIT}/'
FILES = {
    'hwy/base.h': 'e3f6049a91809d443841ffa7ac29b3b0e88827e429b37f54434cb18d3e1edd64',
    'hwy/detect_compiler_arch.h': '2efa39d49fab0800a0dd5f91821df02a3cd86a008eebd68ac98c5249cd4fa85d',
    'hwy/detect_targets.h': 'b387d11b9f70b65ff9b141ce903ed54595a82ba52f1a83a401a408eaddf8a604',
    'hwy/highway.h': 'de01622abb3e9e85a07d24897daef408a30f7a1967bb0b01a57c1637d3c87f9d',
    'hwy/highway_export.h': '8a883413b083c721f879163780630aa3ec741b386b3db6d05ac042292b904d45',
    'hwy/targets.h': '27301595b3bea53b4580382188b7d997a734ec66212cb4752ee8538893bdf25d',
    'hwy/ops/generic_ops-inl.h': '5be36414ba0d291405c237e946444088dc0d35bbf2a12d951c0e63ef7dc44ca9',
    'hwy/ops/inside-inl.h': 'c22abcaafe741459fc5c9456230af24f198e0bd24c3372540cf0248d62dd554e',
    'hwy/ops/set_macros-inl.h': 'a81df5a112aaff90fc86658f55a9833bb6a3273197debfdbf1880e9266d52cf6',
    'hwy/ops/shared-inl.h': 'c11dc45203d539ccda4037b8f7b3e49f11ff5de0c7a81e0547cceed36927f135',
    'hwy/ops/x86_128-inl.h': '517cd7afd98fd1c4bcae8c23f1368f63e21184857a368b115df28857edce186a',
    'hwy/ops/x86_256-inl.h': 'ba5b5b8b0b74fc282c12f72ed7447418ce3fdd3ff16f43146f83d6118209b789',
    'hwy/ops/arm_neon-inl.h': 'ace812565b0442a20cf897add7b131c276f2bd4ae215fb8579c6b2ec8b183ceb',
    'LICENSE': 'e340270d4f64384569a91d546acb5b094d69ce47f0c015db77abb74dc6f815af',
}
TUBES = (1 << 4) | (1 << 9)          # gmkdk device kinds triode, pentode


def cache_dir():
    """GMK_HIGHWAY_DIR (a highway checkout or an earlier copy), else the user cache."""
    if os.environ.get('GMK_HIGHWAY_DIR'): return os.environ['GMK_HIGHWAY_DIR']
    base = os.environ.get('LOCALAPPDATA') if os.name == 'nt' else os.environ.get('XDG_CACHE_HOME')
    return os.path.join(base or os.path.join(os.path.expanduser('~'), '.cache'), 'gmk', 'highway-' + VERSION)


def problems(d):
    """Files of the pinned set that are missing in `d` or differ from it."""
    bad = []
    for rel, want in FILES.items():
        try:
            with open(os.path.join(d, *rel.split('/')), 'rb') as f: got = hashlib.sha256(f.read()).hexdigest()
        except OSError: bad.append(rel + ' missing'); continue
        if got != want: bad.append(rel + ' differs from the pinned release')
    return bad


def _copy(src, dst):
    for rel in FILES:
        p = os.path.join(dst, *(('hwy', 'LICENSE') if rel == 'LICENSE' else rel.split('/')))
        os.makedirs(os.path.dirname(p), exist_ok=True); shutil.copyfile(os.path.join(src, *rel.split('/')), p)


def _outdir_problems(outdir):
    """Files of the pinned set that are missing or altered in `outdir` (mapping LICENSE to hwy/LICENSE)."""
    bad = []
    for rel, want in FILES.items():
        p = os.path.join(outdir, *(('hwy', 'LICENSE') if rel == 'LICENSE' else rel.split('/')))
        try:
            with open(p, 'rb') as f: got = hashlib.sha256(f.read()).hexdigest()
        except OSError: bad.append(rel + ' missing'); continue
        if got != want: bad.append(rel + ' differs from the pinned release')
    return bad


def place(outdir, dev_mask):
    """After dk emit / partition: put the headers next to gmk_dk_runtime.h when the circuit has tubes. -> True when they are there."""
    if not dev_mask & TUBES: return False
    if not problems(cache_dir()): _copy(cache_dir(), outdir)
    if not _outdir_problems(outdir): return True
    print('WARN tube kernel off: Highway headers not in the cache, tube stages use the scalar solver (same solution, more CPU). Once, with a network: `gmk.py highway fetch`, then emit again')
    return False


def fetch():
    import tempfile, time, urllib.request
    d = cache_dir()
    if not problems(d): return d
    if os.environ.get('GMK_HIGHWAY_DIR'): sys.exit(f'FAIL highway: GMK_HIGHWAY_DIR={d}: {problems(d)[0]} (need {VERSION}, commit {COMMIT})')
    os.makedirs(os.path.dirname(d), exist_ok=True)
    with tempfile.TemporaryDirectory(dir=os.path.dirname(d)) as td:
        t = os.path.join(td, 'h')
        for rel, want in FILES.items():
            req = urllib.request.Request(URL + rel, headers={'User-Agent': f'gmk-highway-fetch/{VERSION}'})
            last_err = None
            for attempt in range(3):
                try:
                    with urllib.request.urlopen(req, timeout=60) as r: data = r.read()
                    last_err = None; break
                except OSError as e:
                    last_err = e
                    if attempt < 2: time.sleep(1.0 * (attempt + 1))
            if last_err is not None: sys.exit(f'FAIL highway fetch {URL + rel}: {last_err}\n=> without it tube stages use the scalar solver; or copy a {VERSION} checkout here and set GMK_HIGHWAY_DIR')
            if hashlib.sha256(data).hexdigest() != want: sys.exit(f'FAIL highway fetch: {rel} does not match the pinned sha256')
            p = os.path.join(t, *rel.split('/')); os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'wb') as f: f.write(data)
        backup = os.path.join(td, 'old')
        had_old = os.path.exists(d)
        if had_old:
            shutil.move(d, backup)
        try:
            shutil.move(t, d)
        except OSError:
            if had_old and os.path.exists(backup) and not os.path.exists(d):
                shutil.move(backup, d)
            raise
    return d


def cmd_highway(a):
    """gmk.py highway [fetch | status]
    fetch: download the pinned google/highway headers (Apache-2.0 or BSD-3-Clause) once into the user cache; dk emit / bridge copy them into the product.
    status: say whether they are there."""
    act = a[0] if a else 'status'
    if act not in ('fetch', 'status') or len(a) > 1: sys.exit('usage: gmk.py highway fetch|status')
    d = fetch() if act == 'fetch' else cache_dir(); bad = problems(d)
    print(f'highway {VERSION}: ' + (f'{"PASS" if act == "fetch" else "present"} {len(FILES)} files in {d}' if not bad else f'not present ({bad[0]}) in {d} -> `gmk.py highway fetch`; until then tube stages use the scalar solver'))
