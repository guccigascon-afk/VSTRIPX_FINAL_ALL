#!/usr/bin/env python3
"""cg.py "<runner.cpp> <k> [defs]"... [--cases ..] [--inc dir]: instructions per 48 kHz sample, mono, solver only (no resampler), by callgrind.
Two runs of different length on the same signal, difference divided by the extra samples: prepare() cancels out. Signals: solo high note at 0 dBFS, sawtooth at 0 dBFS, sawtooth at -40 dB."""
import sys,os,re,subprocess,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import score as s
cases=s.arg('--cases','chaos,opclip,diode,mp573p1,mp573').split(','); specs=[a for a in sys.argv[1:] if '.cpp ' in a]; inc=os.path.abspath(s.arg('--inc',s.KIT+'/templates')); W=s.W
def ir(exe,k,pot,x):
    a=f'{W}/cg'; np.asarray(x).tofile(a+'.i'); r=subprocess.run(['valgrind','--tool=callgrind','--callgrind-out-file=/dev/null',exe,repr(float(s.fs*k)),str(pot),'1',a+'.i',a+'.o'],capture_output=True,text=True)
    if r.returncode: sys.exit(r.stderr[-800:])
    return int(re.search(r'Collected : (\d+)',r.stderr).group(1))
n1,n2=2400,4800; print('instructions per 48 kHz sample | solo 0 dBFS | saw 0 dBFS | saw -40 dB',flush=True)
for cn in cases:
    ns,A,pot=s.CASES[cn]
    for sp in specs:
        src,k,*d=sp.split(); k=int(k); exe=s.build(os.path.abspath(src),inc,ns,d); row=[]
        for sig,g in ((s.MUSIC[4],1.),(s.MUSIC[1],1.),(s.MUSIC[1],.01)):
            x=g*A*s.wave(sig,s.fs*k,s.n)[:n2*k]; row.append((ir(exe,k,pot,x)-ir(exe,k,pot,x[:n1*k]))/(n2-n1))
        print(f'{cn:8s} {os.path.basename(src):10s} {k:2d}x {" ".join(d):28s}',' '.join(f'{v:10.0f}' for v in row),flush=True)
