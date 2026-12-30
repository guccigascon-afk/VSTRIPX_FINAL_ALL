"""0.16.32 group D: dirty CLI input. A user who types a wrong flag value or hands over a broken file must get ONE line
`FAIL <flag, reason, example>` with rc != 0 -- no Python traceback, no hang, no rc 0 with a silent default.
Each case: command, expected substring of the message (names the flag/file), run in a fresh copy of a small project."""
import os, re, shutil, struct, subprocess, sys, tempfile, time, wave

GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'gmk.py'))
KIT = os.path.dirname(os.path.dirname(GMK))
BS = os.path.join(os.path.dirname(KIT), 'fixtures', 'bridge_suite')
LIMIT = 30

POT_NET = '# pot divider\n.section MAIN 1\nR1 R 1k 1=IN 2=N1\nP1 POT 10k HI=N1 W=OUT LO=0V\nR2 R 10k 1=OUT 2=0V\n'
AC = ['ac', 'pot.net', '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND', '--set', 'P1=0.5', '--f', '1000:1000:1']
XAC = ['ac', 'xfmr_amp.net', '--in', 'IN', '--out', 'SEC', '--gnd', '0V,GND,V+,V-', '--map', 'sync_map.tsv', '--f', '1000:1000:1']
A4B = ['audit-4b', 'pot.net', '--map', 'sync_map.tsv', '--in', 'IN', '--out', 'OUT', '--product', 'x.wav', '--set', 'P1=0.5', '--vfs-in', '1', '--vfs-out', '1']
SPICE = ['spice', 'thd', 'pot.net', '--map', 'sync_map.tsv', '--in', 'IN', '--out', 'OUT', '--set', 'P1=0.5']
DKTHD = ['dk', 'thd', 'pot.net', '--map', 'sync_map.tsv', '--in', 'IN', '--out', 'OUT', '--set', 'P1=0.5']
VCPP = ['dk', 'verify-cpp', 'pot.net', '--map', 'sync_map.tsv', '--in', 'IN', '--out', 'OUT', '--set', 'P1=0.5']


def wr(p, b):
    with open(p, 'wb') as f:
        f.write(b)
def rd(p):
    with open(p, 'rb') as f:
        return f.read()
def mkwav(p, n, ch=1, val=1000, sr=48000):
    w = wave.open(p, 'wb'); w.setnchannels(ch); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes(struct.pack('<h', val) * n * ch); w.close()
def sine(p, n=4800):
    import math
    w = wave.open(p, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000)
    w.writeframes(b''.join(struct.pack('<h', int(8000 * math.sin(2 * math.pi * 1000 * i / 48000))) for i in range(n))); w.close()

xnet = rd(os.path.join(BS, 'xfmr_amp.net'))
CASES = []
def case(name, args, want, setup=None): CASES.append((name, args, want, setup))

# ---- ac: netlist, --set, --f, --in, sync_map
case('ac netlist invalid UTF-8', XAC, 'xfmr_amp.net', lambda d: wr(d + '/xfmr_amp.net', xnet.replace(b'op-amp', b'op\xffamp', 1) if b'op-amp' in xnet else xnet + b'\n# \xff\xfe\n'))
case('ac netlist NUL bytes', XAC, 'xfmr_amp.net', lambda d: wr(d + '/xfmr_amp.net', xnet[:200] + b'\x00\x01' * 20 + xnet[200:]))
case('ac netlist missing', ['ac', 'nope.net', '--in', 'IN', '--out', 'OUT'], 'nope.net', None)
for v in ('abc', 'nan', '-3', '7', 'inf'):
    case(f'ac --set P1={v}', AC[:-4] + ['--set', f'P1={v}', '--f', '1000:1000:1'], 'P1', None)
case('ac --set without =', AC[:-4] + ['--set', 'P1', '--f', '1000:1000:1'], '--set', None)
case('ac --in at end of line', ['ac', 'pot.net', '--in'], '--in', None)
case('ac --f abc', AC[:-2] + ['--f', 'abc'], '--f', None)
case('ac --f 1000:100:5', AC[:-2] + ['--f', '1000:100:5'], '--f', None)
case('ac --f 1:1e9:1e8 (hang)', AC[:-2] + ['--f', '1:1e9:1e8'], '--f', None)
case('ac --f 1:1e9:100000000 (hang)', AC[:-2] + ['--f', '1:1e9:100000000'], '--f', None)
for v in ('NOPE=10k', 'OUT,NOPE=10k'): case(f'ac --load {v}: no such node', AC + ['--load', v], 'NOPE', None)
case('ac sync_map 2 columns', XAC, 'sync_map', lambda d: wr(d + '/sync_map.tsv', b'V+\t-\nV-\t-\n'))
case('ac sync_map empty', XAC, 'sync_map', lambda d: wr(d + '/sync_map.tsv', b''))
case('ac sync_map value text', XAC, 'sync_map', lambda d: wr(d + '/sync_map.tsv', rd(d + '/sync_map.tsv').replace(b'T1_LM\t-\tselftest value\tPLACEHOLDER\t2', b'T1_LM\t-\tselftest value\tPLACEHOLDER\tabc', 1)))
case('ac sync_map missing file', XAC, 'sync_map', lambda d: os.remove(d + '/sync_map.tsv'))

# ---- ear
def two(fa, fb): return lambda d: (fa(d + '/a'), fb(d + '/b'))
case('ear csv empty', ['ear', 'a.csv', 'b.csv'], 'a.csv', lambda d: (wr(d + '/a.csv', b''), wr(d + '/b.csv', b'')))
case('ear csv text', ['ear', 'a.csv', 'b.csv'], 'a.csv', lambda d: (wr(d + '/a.csv', b'f,db\nx,y\n'), wr(d + '/b.csv', b'f,db\n1,2\n')))
case('ear csv junk value', ['ear', 'a.csv', 'b.csv'], 'a.csv', lambda d: (wr(d + '/a.csv', b'100,1\n200,x\n'), wr(d + '/b.csv', b'100,1\n200,2\n')))
case('ear wav truncated', ['ear', 'a.wav', 'b.wav'], 'a.wav', lambda d: (mkwav(d + '/b.wav', 4800), mkwav(d + '/a.wav', 4800), wr(d + '/a.wav', rd(d + '/a.wav')[:30])))
case('ear wav not a wav', ['ear', 'a.wav', 'b.wav'], 'a.wav', lambda d: (mkwav(d + '/b.wav', 4800), wr(d + '/a.wav', b'hello\n')))
case('ear wav 0 samples', ['ear', 'a.wav', 'b.wav'], 'a.wav', lambda d: (mkwav(d + '/a.wav', 0), mkwav(d + '/b.wav', 0)))
case('ear wav 1 sample', ['ear', 'a.wav', 'b.wav'], 'a.wav', lambda d: (mkwav(d + '/a.wav', 1), mkwav(d + '/b.wav', 1)))
case('ear wav silent --align', ['ear', 'a.wav', 'b.wav', '--align'], 'silent', lambda d: (mkwav(d + '/a.wav', 4800, val=0), mkwav(d + '/b.wav', 4800, val=0)))
case('ear wav missing', ['ear', 'a.wav', 'b.wav'], 'a.wav', lambda d: mkwav(d + '/b.wav', 4800))
case('ear --null abc', ['ear', 'a.wav', 'b.wav', '--null', 'abc'], '--null', lambda d: (sine(d + '/a.wav'), sine(d + '/b.wav')))

# ---- audit-4b / spice / dk levels
for v in ('0', 'abc', 'nan'):
    case(f'audit-4b --vfs-in {v}', [x if x != '1' or A4B[i - 1] != '--vfs-in' else v for i, x in enumerate(A4B)] + ['--levels', '-10'], '--vfs-in', None)
for v in ('', 'abc', 'nan'):
    case(f'audit-4b --levels {v!r}', A4B + ['--levels', v], '--levels', None)
case('audit-4b --levels 100 values', A4B + ['--levels', ','.join(['0'] * 100)], '--levels', None)
case('audit-4b --levels at end', A4B + ['--levels'], '--levels', None)
for v in ('', 'abc'):
    case(f'spice thd --levels {v!r}', SPICE + ['--levels', v], '--levels', None)
    case(f'dk thd --levels {v!r}', DKTHD + ['--levels', v], '--levels', None)
for v in ('NOPE=10k', 'OUT,NOPE=10k'): case(f'dk thd --load {v}: no such node', DKTHD + ['--load', v], 'NOPE', None)
for v in ('OUT', 'OUT=abc', 'OUT=0'): case(f'dk thd --load {v}: no resistance', DKTHD + ['--load', v], '--load', None)
for m in ('ac', 'op', 'thd'):
    for v in ('NOPE=10k', 'OUT,NOPE=10k', 'OUT=10k;NOPE=1k'): case(f'spice {m} --load {v}: no such node', ['spice', m] + SPICE[2:] + ['--load', v], 'NOPE', None)
    for v in ('OUT', 'OUT=abc', 'OUT=0'): case(f'spice {m} --load {v}: no resistance', ['spice', m] + SPICE[2:] + ['--load', v], '--load', None)
case('dk verify-cpp --level abc', VCPP + ['--level', 'abc'], '--level', None)
case('dk verify-cpp --os abc', VCPP + ['--os', 'abc'], '--os', None)

# ---- fit_curve / check / sources
case('curve-check --max-err abc', ['curve-check', 'm.lib', 'D1', 'e.csv', '--kind', 'diode', '--max-err', 'abc', '--out', '-'], '--max-err',
     lambda d: (wr(d + '/m.lib', b'.model D1 D(IS=1e-14)\n'), wr(d + '/e.csv', b'# src=x page=1 method=table\nIF,VF\n0.001,0.6\n0.01,0.7\n')))
case('fit_curve verify --max-err abc', ['__fit__', 'verify', 'm.lib', 'D1', 'e.csv', '--kind', 'diode', '--max-err', 'abc', '--out', '-'], '--max-err',
     lambda d: (wr(d + '/m.lib', b'.model D1 D(IS=1e-14)\n'), wr(d + '/e.csv', b'# src=x page=1 method=table\nIF,VF\n0.001,0.6\n0.01,0.7\n')))
case('check --root is a file', ['check', '--root', 'f.txt'], '--root', lambda d: wr(d + '/f.txt', b'x'))
case('sources check manifest not UTF-8', ['sources', 'check', '--root', '.'], 'manifest', lambda d: (os.makedirs(d + '/sources'), wr(d + '/sources/manifest.tsv', b'\xff\xfe\x00\x01\n')))
case('sources audit search_log binary', ['sources', 'audit', '--root', '.'], 'search_log', lambda d: (os.makedirs(d + '/sources'), wr(d + '/sources/search_log.tsv', b'\xff\xfe\x00\x01\n')))


def main():
    fails = []
    base = tempfile.mkdtemp(prefix='gmk_badin_')
    try:
        for n in ('xfmr_amp.net', 'sync_map.tsv'): shutil.copy(os.path.join(BS, n), base)
        wr(base + '/pot.net', POT_NET.encode()); mkwav(base + '/x.wav', 4800)
        for name, args, want, setup in CASES:
            d = tempfile.mkdtemp(prefix='c_', dir=base)
            for n in os.listdir(base):
                if os.path.isfile(base + '/' + n): shutil.copy(base + '/' + n, d)
            if setup: setup(d)
            cmd = [sys.executable, '-X', 'utf8', '-I', GMK] + args if args[0] != '__fit__' else \
                  [sys.executable, '-X', 'utf8', '-I', os.path.join(os.path.dirname(GMK), 'fit_curve.py')] + args[1:]
            t0 = time.time()
            try:
                r = subprocess.run(cmd, cwd=d, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=LIMIT)
                rc, out = r.returncode, r.stdout + r.stderr
            except subprocess.TimeoutExpired:
                rc, out = 'TIMEOUT', ''
            why = []
            if rc == 'TIMEOUT': why.append(f'hang > {LIMIT}s')
            else:
                if rc == 0: why.append('rc 0 (silent)')
                if 'Traceback' in out: why.append('Traceback')
                if 'FAIL' not in out: why.append('no FAIL line')
                if want.lower() not in out.lower(): why.append(f'message lacks {want!r}')
            if why: fails.append(f'{name}: {", ".join(why)} | {" ".join(out.split())[-160:]}')
    finally:
        shutil.rmtree(base, ignore_errors=True)
    if fails:
        print(f'FAIL test_cli_bad_input: {len(fails)}/{len(CASES)} cases\n  ' + '\n  '.join(fails)); sys.exit(1)
    print(f'PASS test_cli_bad_input: {len(CASES)} cases (one FAIL line, rc != 0, no traceback, no hang)')

if __name__ == '__main__':
    main()
