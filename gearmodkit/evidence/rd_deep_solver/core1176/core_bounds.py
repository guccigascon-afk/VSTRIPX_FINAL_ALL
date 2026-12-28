#!/usr/bin/env python3
"""T1/T2 of the 1176LN: what the printed figures ALLOW (interval, falsify only; nothing is fitted). A value outside its interval is refused, a value inside is not proven.
Inputs, as quoted in sync_map.tsv and DECISIONS.md of the 1176 exam project (branch wip/exam-1176):
  O-12 catalogue 1962-3 p.19: +-1 dB 30-20000 Hz, 500/600 side, 12 ohm; UTC list: 45 ohm. Sowter 1260 plot: Lp 9 H, leakage 1.1170 mH.  5002-A copies: Lp 2.3 H @100 Hz (Kraftwerk) and 0.5 H (UTM3502), DCR 35 and 54 ohm."""
import math
pi2 = 2 * math.pi


def shunt_db(L, f, r):  # source r in parallel with the magnetizing inductance
    x = pi2 * f * L; return 20 * math.log10(x / math.hypot(x, r))


def series_db(lk, f, r): return -20 * math.log10(math.hypot(1, pi2 * f * lk / r))


def solve(g, lo, hi):
    for _ in range(200):
        m = math.sqrt(lo * hi)
        if g(m): hi = m
        else: lo = m
    return hi


print('T1 (O-12), 600 ohm source and load on the 600 ohm side')
for dcr in (12, 45):
    r = (600 + dcr) * 600 / (1200 + dcr); L = solve(lambda x: shunt_db(x, 30, r) >= -1, 1e-3, 1e3); lk = solve(lambda x: series_db(x, 20000, 1200 + dcr) <= -1, 1e-6, 1); print(f'  DCR {dcr:2d} ohm: LM >= {L:.2f} H (-1 dB at 30 Hz), leakage <= {lk * 1e3:.2f} mH (-1 dB at 20 kHz)')
print('  upper bound of LM: none printed')
k = 0.99993794
for L in (3.1, 9.0): print(f'  T1_K {k} on LM {L} H means leakage {L * (1 - k * k) * 1e3:.3f} mH, {series_db(L * (1 - k * k), 20000, 1200):+.3f} dB at 20 kHz')
print(f'  T1_K that keeps the 1.1170 mH of the plot on LM 3.1 H: {math.sqrt(1 - 1.117e-3 / 3.1):.8f}')
print('T2 (UA-5002), 600 ohm plate winding load, copies disagree')
for L in (0.5, 2.3): print(f'  LM {L} H: {shunt_db(L, 20, 300):+.2f} dB at 20 Hz open loop (600 // 600 ohm); loop gain divides this in the unit')
print('  so LM 0.5..2.3 H, DCR 35..54 ohm: a spread between copies, not a tolerance of the UA part')
print('Core size (saturation flux): no printed figure gives distortion against level and frequency for either part; the interval is [0, inf) = NOT IDENTIFIABLE from these sources.')
