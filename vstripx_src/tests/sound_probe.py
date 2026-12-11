#!/usr/bin/env python3 -I
# usage: sound_probe.py <render_binary> ; harmonic/alias/clip measurements at 44.1k, Ableton settings
import sys, subprocess, numpy as np

if len(sys.argv) < 2:
    print("usage: sound_probe.py <render_binary>", file=sys.stderr)
    sys.exit(2)

render_bin = sys.argv[1]
rate = 44100
BASE = ["gain=10", "compression=70", "timing=2", "scFilter=2", "drive=0"]

MODES = [
    ("PREONLY", ["byLa502=1", "byMu524=1", "byTs500=1", "byDriver=1"]),
    ("NODRV",   ["byDriver=1"]),
    ("NOPRE",   ["byMp573=1"]),
    ("FULL",    []),
]

def run(extra_flags, x, args):
    cmd = [render_bin, str(rate), "channels=1"] + args + extra_flags
    p = subprocess.run(cmd, input=x.astype(np.float32).tobytes(), capture_output=True)
    if p.returncode != 0:
        err = p.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"render failed (rc={p.returncode}): {' '.join(cmd)}\n{err}")
    y = np.frombuffer(p.stdout, dtype=np.float32).astype(float)
    if len(y) == 0:
        raise RuntimeError(f"render produced empty stdout: {' '.join(cmd)}")
    return y

def tone(f, db, sec=2.0):
    t = np.arange(int(rate * sec)) / rate
    return 10 ** (db / 20) * np.sin(2 * np.pi * f * t)

def analyze(y, f0):
    y = y[len(y) // 2:]
    n = len(y)
    w = np.blackman(n)
    S = np.abs(np.fft.rfft(y * w))
    fr = np.fft.rfftfreq(n, 1 / rate)
    def pk(f):
        i = np.argmin(np.abs(fr - f))
        return S[max(0, i - 3):i + 4].max()
    p1 = pk(f0)
    h = [20 * np.log10(pk(k * f0) / p1 + 1e-30) for k in range(2, 6) if k * f0 < rate / 2]
    m = np.ones(len(S), bool)
    for k in range(1, int(rate / 2 / f0) + 1):
        m &= np.abs(fr - k * f0) > 40
    spur = 20 * np.log10(S[m].max() / p1 + 1e-30) if np.any(m) else -999.0
    thd = 20 * np.log10(np.sqrt(sum(10 ** (x / 10) for x in h)) + 1e-30) if h else -999.0
    return thd, h, spur, 20 * np.log10(np.max(np.abs(y)) + 1e-30)

print("Params:", BASE, "(+output as stated)")
for outdb in (0, 11.5):
    print(f"\n=== output={outdb} dB")
    for f0, lvl in [(60, -18), (60, -6), (100, -6), (1000, -18), (1000, -6), (5000, -6), (10000, -6)]:
        row = []
        sig = tone(f0, lvl)
        for label, flags in MODES:
            y = run(flags, sig, BASE + [f"output={outdb}"])
            thd, h, spur, pkdb = analyze(y, f0)
            row.append(f"{label:8s} THD {thd:6.1f} H2 {h[0] if h else 0:6.1f} spur {spur:6.1f} pk {pkdb:5.1f}")
        print(f"{f0:5d} Hz {lvl:4d} dBFS | " + " | ".join(row))
