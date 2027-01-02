#!/usr/bin/env python3
"""G14: `gmk.py sources -h` and `gmk.py anchor -h` name every flag the command accepts. The accepted flags are read from the code itself (by ast: the keys of the option tables and the `'--flag' in args` tests of the parsing functions),
so a flag added later without a word in the help fails here. Usage: test_help_flags.py <gmk.py>."""
import ast, os, re, subprocess, sys, tempfile
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'gmk.py')
PARSERS = {'sources': ('sources.py', r'cmd_sources|_src_\w+_cmd', {'--root', '--page', '--note', '--excerpt', '--evidence', '--result', '--plan', '--quote', '--text', '--shot'}),
           'anchor': ('anchor.py', r'cmd_anchor|_cmd_anchor_fit_physical', {'--targets', '--root', '--save', '--json', '--bounds', '--maxiter', '--rs', '--core'})}
FLAG = r'--[a-z][a-z0-9-]*'; bad = 0


def say(ok, name, o=''):
    global bad
    bad += not ok; print(f'{"PASS" if ok else "FAIL"} {name}' + ('' if ok else f' | {o}'))


def accepted(src, funcs):
    fs = [f for f in ast.parse(src).body if isinstance(f, ast.FunctionDef) and re.fullmatch(funcs, f.name)]
    cons = [k for f in fs for n in ast.walk(f) for k in (n.keys if isinstance(n, ast.Dict) else [n.left] if isinstance(n, ast.Compare) and isinstance(n.ops[0], (ast.In, ast.NotIn)) else [])]
    return {k.value for k in cons if isinstance(k, ast.Constant) and isinstance(k.value, str) and re.fullmatch(FLAG, k.value)}


def missing(flags, text): return sorted(flags - set(re.findall(FLAG, text)))


with tempfile.TemporaryDirectory() as t:
    for cmd, (f, funcs, known) in PARSERS.items():
        with open(os.path.join(os.path.dirname(GMK), 'gmk', f), encoding='utf-8') as _f:
            src = _f.read()
        acc = accepted(src, funcs)
        say(known <= acc, f'{cmd}: the ast scan sees the flags known today', sorted(known - acc))
        for h in ('-h', '--help'):
            r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, cmd, h], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60, cwd=t)
            say(r.returncode == 0 and r.stdout.startswith('usage') and not missing(acc, r.stdout), f'{cmd} {h}: all {len(acc)} accepted flags are in the help', f'rc {r.returncode} not named: {missing(acc, r.stdout)}')
        more = accepted(src + f"\ndef {'cmd_' + cmd}(a):\n    x = '--brand-new' in a\n", funcs)
        say(missing(more, r.stdout) == ['--brand-new'], f'control: {cmd} with a flag the help does not name is caught', missing(more, r.stdout))
sys.exit(1 if bad else 0)
