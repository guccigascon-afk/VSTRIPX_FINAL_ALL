#!/usr/bin/env python3
"""V-STRIP X: what N separate up/down pairs cost against one shared pair. Reads the coefficients out of VDL_COMP_DSP_Base_1_0_4/source/Transport.h. Usage: resample_chain.py <Transport.h>"""
import re, sys
import numpy as np
src = open(sys.argv[1], encoding='utf-8').read()
arr = lambda n: np.array([float(x) for x in re.findall(r'-?\d+\.?\d*(?:e[+-]?\d+)?', re.search(r'\b' + n + r'\[\w*\]\s*=\s*\{(.*?)\}', src, re.S)[1])])
def half(E):  # half-band prototype from its polyphase branch: E on the even taps, 0.5 in the centre
    h = np.zeros(2 * len(E) - 1); h[::2] = E; h[len(E) - 1] = 0.5; return h
def hiir(c):  # both polyphase allpass branches, impulse response at the doubled rate
    n = 4096; b = [np.zeros(n), np.zeros(n)]
    for br in (0, 1):
        x = np.zeros(n); x[0] = 1
        for a in c[br::2]:
            y = np.zeros(n)
            for i in range(n): y[i] = a * (x[i] - (y[i - 1] if i else 0)) + (x[i - 1] if i else 0)
            x = y
        b[br] = x
    h = np.zeros(2 * n); h[::2] = b[0] / 2; h[1::2] = b[1] / 2; return h
FS = 48000
def pair(h): return np.convolve(h, h)[(len(h) - 1) % 2::2] * 2 if len(h) < 1000 else np.convolve(h, h)[:4096][::2] * 2
A = half(arr('kAE')); H = hiir(arr('kHiir12Coefs')); F = np.fft.rfftfreq(1 << 16, 1 / FS)
print(f'host {FS} Hz, one 1x -> 2x -> 1x pass; pre = energy before the main peak, relative to all; dry/wet = ripple 20 Hz-20 kHz of 50 % dry (pure integer delay) + 50 % wet')
for name, h in (('FIR A (linear phase, in use)', A), ('HIIR 12 (allpass, in Transport.h)', H)):
    one = pair(h)
    for n in (1, 2, 4):
        g = np.array([1.0])
        for _ in range(n): g = np.convolve(g, one)
        k = int(np.argmax(abs(g))); X = np.fft.rfft(g, 1 << 16); b = (F >= 20) & (F <= 20000); mag = 20 * np.log10(abs(X)); pre = 10 * np.log10(max((g[:k] ** 2).sum(), 1e-30) / (g ** 2).sum())
        thr = np.nonzero(abs(g[:k]) > 1e-3 * abs(g[k]))[0]; ms = (k - thr[0]) / FS * 1e3 if len(thr) else 0.0
        best = min((np.ptp(20 * np.log10(abs(X + np.exp(-2j * np.pi * F * d / FS))[b] / 2)), d) for d in range(0, k + 12))
        print(f'{name:34s} x{n}: latency {k:3d} samples | {mag[np.argmin(abs(F - 20000))]:+.3f} dB at 20 kHz | pre {pre:6.1f} dB, above -60 dB for {ms:.2f} ms before the peak | dry/wet ripple {best[0]:.3f} dB (delay {best[1]})')
