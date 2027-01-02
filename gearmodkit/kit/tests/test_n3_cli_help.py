"""0.16.32 N3 (#5, #8): CLI that answers a user who asks for help or for the operating point.
#5 `gmk.py <cmd> --help|-h` must print usage and exit 0 for EVERY command of the dispatcher (list read from the usage text of
   `gmk.py` and from the dispatcher table); wrong use still exits != 0. --help must not run the command (doctor, selftest).
#8 `spice op` without --print prints every user-named node (cap 60 lines + `(n more; --print X to select)`), not only a reminder."""
import os, re, shutil, signal, subprocess, sys, tempfile

GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'gmk.py'))
KIT = os.path.dirname(os.path.dirname(GMK))
BS = os.path.join(os.path.dirname(KIT), 'fixtures', 'bridge_suite')
LIMIT = 25
REMOVED = {'abx': 'os-pick', 'capability-audit': 'check', 'replay': 'freeze', 'import-cir': 'netlist', 'wire-diff': 'netgen'}       # deleted command -> what the message must point to
fails = []


def run(args, cwd):
    p = subprocess.Popen([sys.executable, '-X', 'utf8', '-I', GMK] + args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, encoding='utf-8', errors='replace', start_new_session=True)
    try:
        o, e = p.communicate(timeout=LIMIT)
        return p.returncode, o + e
    except subprocess.TimeoutExpired:
        try: os.killpg(p.pid, signal.SIGKILL)
        except Exception: p.kill()
        p.communicate()
        return 'TIMEOUT', ''


def chk(name, cond, why=''):
    if not cond: fails.append(f'{name}: {" ".join(str(why).split())[-200:]}')


def commands(cwd):
    rc, usage = run([], cwd)                         # no argument: usage text
    cmds = set()
    for l in usage.splitlines():
        if l.startswith('  gmk.py '):
            body, depth, cur, parts = l[len('  gmk.py '):], 0, '', []
            for ch in body:                              # split on " | " outside [...]: `stage [check S0 | next]` is not a command
                depth += (ch == '[') - (ch == ']')
                cur += ch
                if depth == 0 and cur.endswith(' | '): parts.append(cur[:-3]); cur = ''
            for part in parts + [cur]:
                m = re.match(r'([a-z][a-z0-9-]*)\b', part.strip())
                if m: cmds.add(m.group(1))
    with open(GMK, encoding='utf-8') as f:
        src = f.read()
    cmds |= set(re.findall(r"'([a-z][a-z0-9-]*)': cmd_", src))        # dispatcher table: nothing may be forgotten by the usage text
    return sorted(cmds)


def main():
    base = tempfile.mkdtemp(prefix='n3_')
    try:
        cmds = commands(base)
        chk('command list', len(cmds) >= 20 and {'init', 'sources', 'spice', 'doctor', 'selftest', 'dk'} <= set(cmds), cmds)
        for c in cmds:
            for h in ('--help', '-h'):
                rc, o = run([c, h], base)
                bad = []
                if rc != 0: bad.append(f'rc {rc}')
                if 'usage' not in o.lower(): bad.append('no "usage"')
                if 'Traceback' in o: bad.append('Traceback')
                chk(f'{c} {h}', not bad, ', '.join(bad) + ' | ' + o[-120:])
        rc, o = run(['spice', 'op', '--help'], base); chk('spice op --help (help after the mode)', rc == 0 and 'usage' in o.lower(), f'rc {rc} {o}')
        rc, o = run(['--help'], base); chk('gmk.py --help', rc == 0 and 'usage' in o.lower(), f'rc {rc}')
        chk('--help did not run doctor', not os.path.exists(os.path.join(base, 'evidence')), os.listdir(base))
        for args in (['init'], ['spice'], ['spice', 'op'], ['ac'], ['no-such-cmd'], []):
            rc, o = run(args, base); chk(f'misuse {args} stays rc != 0', rc not in (0, 'TIMEOUT'), f'rc {rc}')

        for c, repl in REMOVED.items():          # a deleted command says so in one line and is in no usage text
            rc, o = run([c, 'x'], base)
            chk(f'removed `{c}`', c not in cmds and rc == 2 and o.startswith('FAIL') and 'removed' in o and repl in o and len(o.splitlines()) == 1, f'rc {rc} {o[:200]}')

        # ---- #8 spice op without --print
        common = ['--models', os.path.join(BS, 'models.lib'), '--map', os.path.join(BS, 'sync_map.tsv'), '--in', 'IN', '--gnd', '0V,GND']
        net = os.path.join(BS, 'ce_bjt.net')
        rc, o = run(['spice', 'op', net, *common], base)
        vs = {m.group(1).lower(): m.group(2) for l in o.splitlines() for m in [re.match(r'^\s*v\(([^)]+)\)\s*=\s*([-+0-9.eE]+)', l.strip(), re.I)] if m}
        chk('spice op no --print: rc 0', rc == 0, f'rc {rc} {o}')
        chk('spice op no --print: prints the named nodes (b, col, e, out, vcc)', {'b', 'col', 'e', 'out', 'vcc'} <= set(vs), sorted(vs) or o)
        chk('spice op no --print: no internal node', not any(k.startswith('gmk_') or '#' in k for k in vs), sorted(vs))
        chk('spice op no --print: B biased (0.5..3 V)', 'b' in vs and 0.5 < float(vs['b']) < 3.0, vs)
        rc2, o2 = run(['spice', 'op', net, *common, '--print', 'B,COL'], base)
        chk('spice op --print B,COL: only the two asked', rc2 == 0 and len(re.findall(r'(?im)^\s*v\(', o2)) == 2, o2)
        # more than 60 nodes: 60 lines + the "(n more; --print X to select)" line
        n = 70
        txt = '# chain\n.section MAIN 1\n' + ''.join(f'R{i} R 1k 1=N{i} 2=N{i + 1}\n' for i in range(n)) + f'RT R 1k 1=N{n} 2=0V\n'
        with open(os.path.join(base, 'chain.net'), 'w') as f:
            f.write(txt)
        rc, o = run(['spice', 'op', 'chain.net', '--in', 'N0', '--gnd', '0V,GND'], base)
        nv = len(re.findall(r'(?im)^\s*v\(', o))
        chk('spice op 71 nodes: 60 node lines', rc == 0 and nv == 60, f'rc {rc} nodes {nv} {o[-200:]}')
        chk('spice op 71 nodes: "(11 more; --print X to select)"', re.search(r'\(11 more; --print X to select\)', o) is not None, o[-200:])
    finally:
        shutil.rmtree(base, ignore_errors=True)
    if fails:
        print(f'FAIL test_n3_cli_help: {len(fails)} problem(s)\n  ' + '\n  '.join(fails[:80])); sys.exit(1)
    print(f'PASS test_n3_cli_help: {len(cmds)} commands x (--help, -h) rc 0 + usage, misuse rc != 0, spice op lists named nodes')


if __name__ == '__main__':
    main()
