#!/usr/bin/env python3
"""NE5532 / NE5534 / TL072 / LM4562 slew rate: card value = TI typical value, and it is the slope a unity follower shows in ngspice through `gmk.py spice deck`.
NE5532 SLOS075K p.4: 5 V/us typ, unity gain, VCC+- = +-15 V, 25 C (p.6 text still says 9: the revision history p.11 records the change 9 -> 5).
NE5534 SLOS070D p.6: 6 V/us typ with CC = 22 pF (13 V/us with CC = 0). The card's GBW 10 MHz is the sheet's B1 at CC = 22 pF, so the pair belongs together.
TL072 SLOS080W p.16: "SR Slew rate VI = 10 V, CL = 100 pF, RL = 2 kOhm ... TL07xC ... 8 20 V/us" (min, typ). LM4562 SNAS326K p.3: "SR Slew Rate +-20 +-15 V/us (min)" (typ, limit)."""
import os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.dirname(HERE); sys.path.insert(0, os.path.join(KIT, 'tools'))
GMK = os.path.join(KIT, 'tools', 'gmk.py'); LIB = os.path.join(KIT, 'models', 'audio_std.lib'); WANT = {'NE5532': 5e6, 'NE5534': 6e6, 'TL072': 20e6, 'LM4562': 20e6}


def main():
    import numpy as np
    import dk_engine as dk
    from gmk.spice import lib_tags
    bad = 0; cards = dk.parse_models(LIB); tags = lib_tags(LIB)
    def say(ok, t):
        nonlocal bad
        print(f"{'PASS' if ok else 'FAIL'} {t}"); bad += not ok
    for n, sr in WANT.items():
        say(cards[n][1].get('SR') == sr and tags[n]['status'] == 'UNVERIFIED', f'{n} card SR {cards[n][1].get("SR")} V/s, sheet {sr:g}, {tags[n]["status"]}')
        if not shutil.which('ngspice'): print('NOT RUN: ngspice not installed'); continue
        with tempfile.TemporaryDirectory() as td:
            j = lambda f: os.path.join(td, f)
            pins = '1=OUT 2=OUT 3=IN 4=V- 5=0V 6=0V 7=NC 8=V+' if n != 'NE5534' else '2=OUT 3=IN 4=V- 6=OUT 7=V+'
            with open(j('f.net'), 'w') as f:
                f.write(f'.section MAIN 1\nU1 {n} {n} {pins}\nR1 R 100k 1=OUT 2=0V\n')
            with open(j('m.tsv'), 'w') as f:
                f.write('V+\t-\trails\tt\t15\nV-\t-\trails\tt\t-15\n')
            q = subprocess.run([sys.executable, '-I', GMK, 'spice', 'deck', j('f.net'), '--models', LIB, '--map', j('m.tsv')], capture_output=True, text=True, encoding='utf-8')
            deck = re.sub(r'(?im)^\.end\s*$', '', q.stdout)
            with open(j('t.cir'), 'w') as f:
                f.write(f'* slew\n{deck}\nVSTEP IN 0 PULSE(-5 5 1u 10n 10n 1 2)\n.control\ntran 5n 8u 0 5n\nwrdata w.data v(OUT)\n.endc\n.end\n')
            r = subprocess.run(['ngspice', '-b', 't.cir'], capture_output=True, text=True, timeout=120, cwd=td)
            if not os.path.exists(j('w.data')): say(False, f'{n} ngspice: ' + (q.stderr + r.stdout + r.stderr)[-500:]); continue
            w = np.loadtxt(j('w.data')); m = (w[:, 1] > -2) & (w[:, 1] < 2); s = float(np.polyfit(w[m, 0], w[m, 1], 1)[0])
            say(abs(s / sr - 1) < 0.10, f'{n} unity follower -5 -> +5 V, slope between -2 and +2 V: {s / 1e6:.2f} V/us (sheet {sr / 1e6:g}, within 10 %: the output clamp bends the ramp)')
    sys.exit(1 if bad else 0)


if __name__ == '__main__': main()
