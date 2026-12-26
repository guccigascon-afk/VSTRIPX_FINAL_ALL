#!/usr/bin/env python3
"""P1 tools read what their child processes and inputs say: os-pick CPU benches that die are not a measurement, bridge_suite.run has a default timeout,
a PDF that pdftotext cannot read is named in the capture log, a malformed hook payload is reported on stderr."""
import contextlib, io, os, subprocess, sys, tempfile

TOOLS = os.path.dirname(os.path.abspath(sys.argv[1])) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools')
sys.path[:0] = [TOOLS, os.path.join(TOOLS, 'extra')]
import bridge_suite                 # noqa: E402
from gmk import ospick, sources     # noqa: E402

BAD = []


def chk(ok, msg, out=''):
    print(('PASS ' if ok else 'FAIL ') + msg + ('' if ok else f'\n{out}'))
    if not ok: BAD.append(msg)


@contextlib.contextmanager
def patched(obj, name, val):
    old = getattr(obj, name); setattr(obj, name, val)
    try: yield
    finally: setattr(obj, name, old)


def cpu_product(rcs):
    """_cpu_product with a bench whose successive runs end with the given return codes. -> (evidence written, output)"""
    seq = list(rcs)

    def fake(cmd, **k):
        rc = seq.pop(0) if seq else 0
        return subprocess.CompletedProcess(cmd, rc, 'stereo product, 1 kHz: 30.00% @ 48k\n', 'boom')
    cwd = os.getcwd(); buf = io.StringIO()
    with tempfile.TemporaryDirectory(prefix='gmk_rcto_') as td:
        os.makedirs(os.path.join(td, 'dsp', 'source'))
        with open(os.path.join(td, 'dsp', 'source', 'CompModel.h'), 'w', encoding='utf-8') as f: f.write('// GMK_DK_BRIDGE\n')
        with open(os.path.join(td, 'DECISIONS.md'), 'w', encoding='utf-8') as f: f.write('## Gate\n- dsp: dsp/source/CompModel.h\n')
        os.chdir(td)
        try:
            with patched(ospick, 'build_cpp', lambda *a, **k: (0, '', 'fake')), patched(ospick.subprocess, 'run', fake), contextlib.redirect_stdout(buf):
                try: ospick._cpu_product('dsp')
                except SystemExit as e: buf.write(str(e))
            return os.path.isfile(os.path.join('evidence', 'cpu_product.txt')), buf.getvalue()
        finally: os.chdir(cwd)


def main():
    wrote, out = cpu_product([0] * 9); chk(wrote, 'control: a healthy bench writes evidence/cpu_product.txt', out)
    wrote, out = cpu_product([3]); chk(not wrote and 'rc=3' in out, 'os-pick: first bench run dies -> no evidence, rc named', out)
    wrote, out = cpu_product([0, 3]); chk(not wrote and 'rc=3' in out, 'os-pick: a repeat run dies -> no evidence, rc named', out)

    seen = {}
    def grab(cmd, **k): seen.update(k); return subprocess.CompletedProcess(cmd, 0, '', '')
    with patched(bridge_suite.subprocess, 'run', grab):
        bridge_suite.run(['x']); chk((seen.get('timeout') or 0) > 0, 'bridge_suite.run has a default timeout', seen)
        bridge_suite.run(['x'], timeout=7); chk(seen.get('timeout') == 7, 'bridge_suite.run keeps an explicit timeout', seen)

    def no_pdftotext(cmd, **k): raise FileNotFoundError('pdftotext')
    buf = io.StringIO()
    with tempfile.TemporaryDirectory(prefix='gmk_rcto_') as td, patched(sources, '_http_get', lambda u, ua, **k: (200, 'application/pdf', b'%PDF-1.4')), \
            patched(sources, '_src_kw', lambda *a: ['kw']), patched(sources.subprocess, 'run', no_pdftotext), contextlib.redirect_stdout(buf):
        sources._src_fetch_cmd(td, ['datasheet', 'https://example.invalid/a.pdf'])
    chk('pdftotext' in buf.getvalue().split('NEXT')[0] and 'FileNotFoundError' in buf.getvalue(), 'sources fetch: the pdftotext failure is in the attempts log', buf.getvalue())

    r = subprocess.run([sys.executable, '-I', os.path.join(TOOLS, 'gmk_hooks.py'), 'pre-tool-use'], input='{not json', capture_output=True, text=True, encoding='utf-8', timeout=60)
    chk(r.returncode == 0 and 'payload' in r.stderr and 'Traceback' not in r.stderr, 'gmk_hooks: a malformed payload is reported on stderr', f'rc={r.returncode} {r.stdout!r} {r.stderr!r}')
    print('=> PASS' if not BAD else f'=> FAIL ({len(BAD)})')
    return 1 if BAD else 0


if __name__ == '__main__':
    raise SystemExit(main())
