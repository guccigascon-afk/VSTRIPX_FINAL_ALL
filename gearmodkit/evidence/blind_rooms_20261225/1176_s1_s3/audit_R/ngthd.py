import subprocess,re,math,sys
def run(A):
    d=f'''clip
.include audio_std.lib
V1 IN 0 SIN(0 {A} 1000)
R9 IN 0 47k
R3 IN OUT 1k
D1 OUT 0 1N4148
D2 0 OUT 1N4148
C2 OUT 0 10n
.options reltol=1e-6 abstol=1e-13 vntol=1e-9
.tran 0.5u 12m 10m 0.5u
.control
run
meas tran r rms v(OUT) from=10m to=12m
set fourgridsize=2000
fourier 1000 v(OUT)
.endc
.end
'''
    open('an/ng.sp','w').write(d)
    o=subprocess.run(['ngspice','-b','ng.sp'],cwd='an',capture_output=True,text=True,timeout=100).stdout
    thd=float(re.search(r'THD: (\S+) %',o)[1]); f1=float(re.search(r'(?m)^\s*1\s+1000\s+(\S+)',o)[1]); rms=float(re.search(r'(?m)^r\s*=\s*(\S+)',o)[1])
    return 20*math.log10(f1/math.sqrt(2)/.7745967),20*math.log10(rms/.7745967),thd
for tgt in (-10,10):
    lo,hi=0.1,20000
    for _ in range(18):
        m=math.sqrt(lo*hi); r=run(m)
        if r[0]<tgt: lo=m
        else: hi=m
    print('target',tgt,'dBu: Vin pk %.4f fund %.3f dBu rms %.3f dBu THD %.4f%%'%(m,*r))
