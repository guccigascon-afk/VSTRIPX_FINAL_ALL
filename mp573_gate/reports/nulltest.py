import sys; _a = sys.argv[:]
import sys, numpy as np, math, subprocess; sys.path.insert(0,'/home/claude/gmk/kit/tools')
import gmk
MAP = _a[1] if len(_a) > 1 else 'map_t2.tsv'; NET = _a[3] if len(_a) > 3 else 'MP573_R1.net'; MOD = _a[4] if len(_a) > 4 else 'matched.lib'; BIN = _a[2] if len(_a) > 2 else '/tmp/p4/h_mp'; sys.argv = ['x']
fs=96000.0; t=np.arange(int(0.5*fs))
cases=((8,'LINE30','SW4?30=HI,RLY1?=LO,SW1=LO,RLY2?=HI,RLY3?=LO,P2=0.11162',22,0.5),(8,'LINE30','SW4?30=HI,RLY1?=LO,SW1=LO,RLY2?=HI,RLY3?=LO,P2=0.11162',26,0.3),
       (5,'MIC60','SW4?60=HI,RLY1?=LO,SW1=LO,RLY2?=LO,RLY3?=LO,P2=0.11162',-36,0.5),(0,'MIC10','SW4?10=HI,RLY1?=LO,SW1=LO,RLY2?=LO,RLY3?=LO,P2=0.11162',12,0.7))
worst=-999
for ci,name,st,lev,pot in cases:
    A=math.sqrt(2)*0.7746*10**(lev/20); u=A*(0.7*np.sin(2*math.pi*1000*t/fs)+0.3*np.sin(2*math.pi*50*t/fs))*np.minimum(1,t/4800)
    opt={'--board':None,'--set':st+f',P1={pot}','--close':'','--gnd':'GND,0V','--map':MAP,'--models':MOD,'--load':'OUT_P,OUT_N=24k','--in':'IN_P,IN_N','--out':'OUT_P,OUT_N','--f':'1000','--ppc':'96','--rs':'150','--core':'on','--fit':''}
    S=gmk.dk_setup(NET,opt); S['model'].set_fs(fs); y=S['model'].run(u); u.astype('<f8').tofile('/tmp/p4/u.bin')
    r=subprocess.run([BIN,str(ci),str(fs),str(pot),'/tmp/p4/u.bin','/tmp/p4/y.bin'],capture_output=True,text=True)
    yc=np.fromfile('/tmp/p4/y.bin','<f8'); e=np.max(np.abs(yc-y)); nd=20*np.log10(e/np.max(np.abs(y))); worst=max(worst,nd)
    print(f'{name} in {lev:+} dBu trim {pot}: peak {np.max(np.abs(y)):.2f} V | null {nd:.1f} dB | {r.stderr.strip()}')
print(f'WORST null {worst:.1f} dB -> {"PASS" if worst <= -120 else "FAIL"} (gate <= -120 dB)')
