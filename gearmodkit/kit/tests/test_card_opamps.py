#!/usr/bin/env python3
"""G14 / row 16: every op-amp the kit knows by name has a model in audio_std.lib, with A0, GBW, SR and VHR of the maker's sheet (values below typed from the sheets, page in the tag of the card).
OPA2134 has the maker's .SUBCKT. No sheet: OPA2604 (ti.com serves none under that name, 2026-12-24) and LM4562S (the LM4562 sheet SNAS326K has only the dual part): no card, the kit then warns `generic op-amp`.
VHR = 15 V minus the typical output swing at +-15 V (mean of both rails). LT1206 is a current-feedback part on a voltage-feedback macro: its GBW must give the sheet's 60 MHz at gain 2.
dk = ngspice is checked on the corners of the set: highest A0, highest GBW, slowest, lowest A0. Usage: test_card_opamps.py <gmk.py>."""
import csv, math, os, re, shutil, subprocess, sys, tempfile
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'gmk.py')
KIT = os.path.dirname(os.path.dirname(GMK)); sys.path.insert(0, os.path.dirname(GMK)); LIB = os.path.join(KIT, 'models', 'audio_std.lib')
NO_SHEET = {'OPA2604', 'LM4562S'}
db = lambda x: 10 ** (x / 20)
SHEET = {   # A0, GBW Hz, SR V/s, output swing + and - at +-15 V
    'OPA134': (db(120), 8e6, 20e6, 13.5, 13.8), 'OPA604': (db(100), 20e6, 25e6, 12, 12), 'OPA2227': (db(160), 8e6, 2.3e6, 13, 13), 'OPA2228': (db(160), 33e6, 11e6, 13, 13), 'OPA1612': (db(114), 80e6, 27e6, 14.4, 14.4),
    'TL071': (200e3, 3e6, 20e6, 13.5, 13.5), 'TL074': (200e3, 3e6, 20e6, 13.5, 13.5), 'TL081': (200e3, 3e6, 20e6, 13.5, 13.5), 'TL082': (200e3, 3e6, 20e6, 13.5, 13.5), 'LME49720': (db(140), 55e6, 20e6, 14, 14), 'MC33078': (db(110), 16e6, 7e6, 13.8, 13.7),
    'NJM4580': (db(110), 15e6, 5e6, 13.5, 13.5), 'RC4558': (830e3, 4e6, 2.2e6, 13.8, 13.8), 'OP275': (250e3, 9e6, 22e6, 13.9, 13.9), 'AD712': (400e3, 4e6, 20e6, 13.9, 13.3), 'LM358': (100e3, 0.7e6, 0.3e6, 13, 13),
    'NE5532A': (100e3, 12e6, 5e6, 13, 13), 'NE5534A': (100e3, 10e6, 6e6, 13, 13), 'OP27': (1.5e6, 8e6, 2.8e6, 13.5, 13.5), 'OPA627': (db(116), 45e6, 150e6, 12.3, 12.3), 'AD797': (6e6, 110e6, 20e6, 13, 13),
    'LT1206': (db(71), 120e6, 900e6, 12.5, 12.5)}
bad = 0


def say(ok, t, o=''):
    global bad
    bad += not ok; print(f'{"PASS" if ok else "FAIL"} {t}' + ('' if ok or not o else ' | ' + ' '.join(o.split())[-300:]))


def main():
    import dk_engine as dk
    from gmk.core import OPAMP1, OPAMP2, OPAMP4
    from gmk.spice import lib_tags, subckts
    cards = {k: v[1] for k, v in dk.parse_models(LIB).items() if v[0] == 'opamp'}; tags = lib_tags(LIB); subs = subckts(LIB)[1]
    none = {n for n in OPAMP1 | OPAMP2 | OPAMP4 if n not in cards and n not in subs}
    say(none == NO_SHEET, f'every known op-amp has a card or a .SUBCKT, except the ones without a sheet: {sorted(none)}')
    with open(os.path.join(KIT, 'tools', 'sources', 'manifest.tsv'), encoding='utf-8') as f:
        src = {r[0]: r for r in csv.reader(f, delimiter='\t') if r and r[0][:1] != '#'}
    with open(LIB, encoding='utf-8') as f:
        lib_t = f.read()
    for n, (a0, gbw, sr, hi, lo) in SHEET.items():
        p = cards.get(n, {}); want = dict(A0=a0, GBW=gbw, SR=sr, VHR=15 - (hi + lo) / 2); t = tags.get(n, {})
        off = [f'{k} {p.get(k)} not {w:g}' for k, w in want.items() if not p.get(k) or abs(p[k] / w - 1) > 0.02]
        rg = re.search(rf'(?m)^\* gmk: [^\n]*range="([^"]*)"\n(?:\*[^\n]*\n)*\.MODEL {n} OPAMP', lib_t)
        s = src.get(t.get('src'), [])
        say(not off and t.get('status') == 'UNVERIFIED' and len(s) > 5 and len(s[4]) == 64 and bool(rg) and '(p.' in rg.group(1), f'{n}: values of the sheet, tag with page, src {t.get("src")} in manifest.tsv', ' '.join(off))
    m = re.search(r'(?s)\* gmk: [^\n]*src=lt_lt1206_fb.*?\.MODEL LT1206', lib_t); c = m.group(0) if m else ''
    say('CURRENT-FEEDBACK' in c and 'voltage-feedback' in c and '60 MHz' in c and 'OUT 7' in c, 'LT1206 comment: current feedback on a voltage-feedback macro, the bandwidth it reproduces, the pin order')

    if not shutil.which('ngspice'): print('NOT RUN: ngspice not installed (closed-loop bandwidth, dk = ngspice)'); sys.exit(1 if bad else 0)
    with tempfile.TemporaryDirectory() as td:
        j = lambda f: os.path.join(td, f)
        def run(*a):
            r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, *a], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=100, cwd=td); return r.returncode, r.stdout + r.stderr
        with open(j('m.tsv'), 'w') as f:
            f.write('V+\t-\trails\tt\t15\nV-\t-\trails\tt\t-15\n')
        def net(n, rf, rg):
            if n in OPAMP4:
                pins = '1=OUT 2=M 3=IN 4=V+ 5=0V 6=NC6 7=NC7 8=NC8 9=NC9 10=0V 11=V- 12=0V 13=NC13 14=NC14'
            elif n in OPAMP2:
                pins = '1=OUT 2=M 3=IN 4=V- 5=0V 6=NC6 7=NC7 8=V+'
            else:
                pins = '2=M 3=IN 4=V- 6=OUT 7=V+'
            with open(j(n + '.net'), 'w') as f:
                f.write(f'.section MAIN 1\nU1 {n} {n} {pins}\nRF R {rf} 1=OUT 2=M\nRG R {rg} 1=M 2=0V\nRL R 2k 1=OUT 2=0V\n')
            return n + '.net'
        io = ['--models', LIB, '--map', 'm.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V']
        rc, o = run('spice', 'ac', net('LT1206', 620, 620), *io, '--f', '1e4:1e9:60')
        r = [(float(x[0]), float(x[1])) for x in (l.split(',') for l in o.splitlines()) if len(x) == 3 and x[0][:1].isdigit()]
        f3 = next((f for f, g in r if g < r[0][1] - 3.01), 0.0)
        say(rc == 0 and abs(f3 / 60e6 - 1) < 0.06, f'LT1206 gain 2, RF = RG = 620: -3 dB at {f3 / 1e6:.1f} MHz in ngspice (sheet p.3: 60 MHz)', o)
        for n, rf, rg in (('OPA2228', '4k', '1k'), ('LT1206', 620, 620), ('LM358', '1k', '1k'), ('AD797', '1k', '1k')):
            f = net(n, rf, rg); q = []
            for cmd in ('dk', 'spice'):
                rc, o = run(cmd, 'thd', f, *io, '--f', '1000', '--levels', '10')
                x = [l.split(',') for l in o.splitlines() if l.startswith('10,')]; q.append([float(v) for v in x[0]] if rc == 0 and x else None)
            say(all(q) and abs(q[0][2] - q[1][2]) < 0.01 and all(abs(a - b) < 1.0 or max(a, b) < -110 for a, b in zip(q[0][3:6], q[1][3:6])), f'{n}: dk = ngspice at +10 dBu, gain {q[0] and q[0][2]} / {q[1] and q[1][2]} dB, H2..H4 {q[0] and q[0][3:6]} / {q[1] and q[1][3:6]}', o)
        with open(j('no.lib'), 'w', encoding='utf-8') as f:
            f.write(re.sub(r'(?m)^\.MODEL (OPA134|LT1206) OPAMP.*\n', '', lib_t))
        rc, o = run('dk', 'op', net('OPA134', '1k', '1k'), *io[2:], '--models', 'no.lib'); say('generic' in o, 'control: without its card OPA134 is reported as generic', o)
    sys.exit(1 if bad else 0)


if __name__ == '__main__': main()
