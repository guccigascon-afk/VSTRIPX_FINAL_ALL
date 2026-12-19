import subprocess, numpy as np
R='/tmp/claude-0/s/046953342784/scratchpad/xb/b6/render'; rate=44100
def go(g, lvl, f=1000):
    t=np.arange(rate*2)/rate; x=(10**(lvl/20)*np.sin(2*np.pi*f*t)).astype(np.float32)
    a=[R,str(rate),'channels=1',f'gain={g}','compression=70','timing=2','scFilter=2','drive=0','byLa502=1','byMu524=1','byTs500=1','byDriver=1']
    y=np.frombuffer(subprocess.run(a,input=x.tobytes(),capture_output=True).stdout,dtype=np.float32).astype(float)[rate:]
    S=np.abs(np.fft.rfft(y*np.blackman(len(y)))); fr=np.fft.rfftfreq(len(y),1/rate)
    pk=lambda f0:S[np.argmin(abs(fr-f0))-3:np.argmin(abs(fr-f0))+4].max()
    thd=20*np.log10(np.sqrt(sum(pk(k*f)**2 for k in range(2,6)))/pk(f)+1e-30)
    return 20*np.log10(pk(f)/ (len(y)/4*0+1)) , thd, 20*np.log10(abs(y).max())
for g in (0,5,10):
    for l in (-18,-12,-9,-6):
        o=go(g,l); print(f'gain={g:2d} in {l:4d} dBFS: THD {o[1]:7.1f} dBc  peak {o[2]:6.1f} dBFS')
