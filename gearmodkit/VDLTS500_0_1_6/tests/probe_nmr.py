#!/usr/bin/env python3
"""Audibility of TS500 aliasing: noise-to-mask ratio (NMR, dB) of what a 44.1/96k host adds over a 192k-host render.
NMR > 0 = above the model's masking threshold. APPROXIMATION (simplified Bark/Schroeder masking), not a listening test.
Run from the unit folder: python3 tests/probe_nmr.py > tests/probe_nmr.txt   (about 2 min, needs g++ and numpy)."""
import os, subprocess, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(tempfile.mkdtemp(), 'render')
subprocess.run(['g++', '-O2', '-std=c++17', '-I', os.path.join(HERE, '..', 'source'),
                os.path.join(HERE, 'probe_nmr_render.cpp'), '-o', BIN], check=True)

# Noise-to-mask ratio of the non-harmonic (aliased) products. Simple tonal-masking model, deliberately strict:
# mask(z) = power sum over harmonic maskers of level + Schroeder spreading(dz) - (14.5 + zm) dB, plus threshold in quiet
# (Terhardt). Calibration: 0 dBFS sine = CAL dB SPL. NMR > 0 dB = the model says the alias may be audible.
FS=48000
def bark(f): return 13*np.arctan(0.00076*f)+3.5*np.arctan((f/7500)**2)
def tq(f):
    k=np.maximum(f,20)/1000; return 3.64*k**-0.8-6.5*np.exp(-0.6*(k-3.3)**2)+1e-3*k**4
def spread(dz): return 15.81+7.5*(dz+0.474)-17.5*np.sqrt(1+(dz+0.474)**2)
def run(mode,drive,lvl,f,cal):
    def spec(sr):
        out=subprocess.run([BIN,str(mode),str(drive),str(lvl),*map(str,f)],capture_output=True,check=True,env=dict(os.environ,SR=str(sr))).stdout
        x=np.frombuffer(out,np.float32)[-sr:].astype(float)
        return (np.abs(np.fft.rfft(x))*2/sr)[:24000]
    X=spec(int(os.environ.get('TSR','48000'))); R=spec(192000)                      # reference: 192 kHz host (384 kHz inside); integer Hz => same bins
    L=20*np.log10(X+1e-30)+cal; LR=20*np.log10(R+1e-30)+cal
    fr=np.arange(len(X),dtype=float)
    sig=(LR>-20)&(L<=LR+6)                              # true analog products; alias = what 48 kHz adds on top
    band=(fr>=20)&(fr<=20000)
    m=np.where((LR>-20)&band)[0]; n=np.where(~sig&band&(L>-20))[0]
    zm=bark(m.astype(float))
    worst=(-999.0,0,0)
    for zc in np.arange(0.5,25,0.5):                   # 1-Bark analysis bands
        sel=n[np.abs(bark(n.astype(float))-zc)<=0.5]
        if len(sel)==0: continue
        noise=10*np.log10(np.sum(10**(L[sel]/10)))
        fc=fr[sel][np.argmax(L[sel])]
        thr=10**(tq(fc)/10)+np.sum(10**((LR[m]+spread(zc-zm)-(14.5+zm))/10))
        nmr=noise-10*np.log10(thr)
        if nmr>worst[0]: worst=(nmr,int(fc),noise-cal)
    return worst
NAMES = {1: 'bright tone 1245 Hz', 2: 'high tone 2637 Hz', 3: 'cymbal-like 3-16k'}
def row(label, mt, f, lvl, drive, cal):
    os.environ.pop('MT', None)
    if mt: os.environ['MT'] = str(mt)
    r = [run(m, drive, lvl, f, cal) for m in range(3)]
    print(f'D{drive:+5.1f} {lvl:4d} dBFS {label:22s}', '  '.join(f'{n} {w[0]:6.1f}@{w[1]:<5d}' for n, w in zip(('Lo','Mid','Hi'), r)), flush=True)
for tsr in ('48000', '96000'):
    os.environ['TSR'] = tsr
    for cal in (90, 100):
        print(f'== host {tsr} Hz, 0 dBFS = {cal} dB SPL   (NMR dB @ worst band Hz; -999 = no alias above -20 dB SPL)')
        for drive in (13.8789, -0.6):
            for lvl in (-18, -12, -6):
                for k in (1, 2, 3): row(NAMES[k], k, [1000], lvl, drive, cal)
                for f in ([5003], [10007], [15013], [5003, 6007], [9001, 11003]): row(str(f), 0, f, lvl, drive, cal)
