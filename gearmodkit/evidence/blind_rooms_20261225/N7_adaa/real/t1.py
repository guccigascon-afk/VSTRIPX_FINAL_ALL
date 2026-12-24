from common import *
import time
# 1) small/large sine through my block against the kit's op-amp block alone (TP3 -> TP4)
for os_ in (4,64):
  fs=FS*os_; t=np.arange(fs//5)/fs
  for A in (.1,5.5):
    x=A*np.sin(2*np.pi*1000*t); x.tofile('/tmp/w/u')
    for mode in (0,1):
        r=subprocess.run(['/tmp/w/opblock',str(mode),str(fs),'/tmp/w/u','/tmp/w/o'],capture_output=True,text=True); y=np.fromfile('/tmp/w/o')
        if mode==0: k=kit(opt('TP3','TP4',load=''),[x],fs)[0]
        e=y-k; n=len(y)//2; print(os_,A,'mode',mode,r.stdout.strip(),'peak',np.abs(y[n:]).max(),np.abs(k[n:]).max(),'rms err dB',20*np.log10(e[n:].std()/k[n:].std()))
