"""0.16.26: a direct-coupled transistor preamp (nodes that touch devices only) must reach its operating point in Python AND in the C++ core, agree with ngspice, and
`sources` must not demand the impossible. Before: port resistances of 1e11 ohm, C++ `dcok=0`, no plugin for any op-amp style discrete preamp (first outside run, AB528).
Negative controls: the split switched off fails again; one refused page, or a refusal not logged by `sources fetch`, does not cover a class."""
import os, re, shutil, subprocess, sys, tempfile
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ROOT = os.path.dirname(KIT); GMK = os.path.join(KIT, 'tools', 'gmk.py')
FX = os.path.join(ROOT, 'fixtures', 'bridge_suite'); bad = 0
def say(ok, txt):
    global bad
    bad += not ok; print(('PASS ' if ok else 'FAIL ') + txt)
def run(*a, gmk=GMK): return subprocess.run([sys.executable, '-I', gmk, *a], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=600)
def main():
    nl = [os.path.join(FX, 'discrete_preamp.net'), '--models', os.path.join(KIT, 'models', 'audio_std.lib'), '--map', os.path.join(FX, 'discrete_preamp_map.tsv'), '--gnd', '0V,GND', '--in', 'IN', '--out', 'OUT']
    o = run('dk', 'op', *nl).stdout; say('# op converged' in o, 'Python operating point of a direct-coupled preamp')
    r = run('dk', 'verify-cpp', *nl, '--config', 'MAIN=', '--os', '2', '--level', '-10', '--oracle-spice'); t = r.stdout + r.stderr
    m = re.search(r'null (-[\d.]+) dB \(PASS', t); say(r.returncode == 0 and bool(m) and re.search(r'oracle ngspice: .*\(PASS', t) is not None, f'C++ = Python (null {m.group(1) if m else "?"} dB) = ngspice {"" if r.returncode == 0 else t[-300:]}')
    r = run('audit-diff', *nl); say(r.returncode == 0 and re.search(r'^PX .*floating at DC', r.stdout, re.M) is not None, 'audit-diff: every node within 1 mV, a capacitor-only node is named, not compared' + ('' if r.returncode == 0 else r.stdout[-300:]))
    with tempfile.TemporaryDirectory(prefix='gmk_dc_') as td:
        k2 = os.path.join(td, 'kit'); shutil.copytree(KIT, k2, ignore=shutil.ignore_patterns('__pycache__')); p = os.path.join(k2, 'tools', 'dk_engine.py')
        with open(p, encoding='utf8') as f:
            s = f.read()
        assert s.count('KPORT_MAX, GSHIFT = 1e9') == 1
        with open(p, 'w', encoding='utf8') as f:
            f.write(s.replace('KPORT_MAX, GSHIFT = 1e9', 'KPORT_MAX, GSHIFT = 1e99'))
        r = run('dk', 'verify-cpp', *nl, '--config', 'MAIN=', '--os', '2', '--level', '-10', gmk=os.path.join(k2, 'tools', 'gmk.py')); say(r.returncode != 0, 'negative control: without the split the same circuit fails')
        sys.path.insert(0, os.path.join(KIT, 'tools')); from gmk import sources as S
        import contextlib, io
        root = os.path.join(td, 'P'); os.makedirs(os.path.join(root, 'sources'))
        with open(os.path.join(root, 'sources', 'search_log.tsv'), 'w') as f:
            f.write('# id\n')
        miss = lambda: [b for b in S._sources_audit(root)[1] if b.startswith('class patent:')]
        def block(u, tool='kit-fetch'):
            with contextlib.redirect_stdout(io.StringIO()): S._src_store(root, 'patent', u, 'status=BLOCKED attempts=x', f'URL {u}\nall attempts failed: direct:403:0B\n', '-', tool, None, [], act='BLOCKED')
        a = bool(miss()); block('https://patents.example/a'); b = bool(miss()); block('https://patents.example/a'); c = bool(miss()); block('https://patents.example/b', 'manual'); d = bool(miss()); block('https://patents.example/c'); e = not miss()
        say(a and b and c and d and e, f'search_log: none / one / same page twice / hand-logged refusal = FAIL, two different pages refused to `sources fetch` = covered {(a, b, c, d, e)}')
        say(not [x for x in S._sources_audit(root)[1] if x.startswith('class project')], 'search_log: class project is optional')
    print('=> ' + ('FAIL' if bad else 'PASS')); return 1 if bad else 0
if __name__ == '__main__': sys.exit(main())
