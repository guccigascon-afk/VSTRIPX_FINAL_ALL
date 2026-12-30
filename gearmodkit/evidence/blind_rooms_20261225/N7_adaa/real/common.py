"""Real MP566 (examinee's netlist R2, S1 snapshot 21:29Z, read-only copy). Uses the kit at 10f8ed6 only as a library."""
import sys,os,subprocess,tempfile,numpy as np
KIT='/tmp/w/x10/gearmodkit/kit/tools'; sys.path.insert(0,KIT)
from gmk.ospick import nmr,linear_and_alias,wave,MUSIC,oracle_runs
from gmk.dk import dk_setup
H=os.path.dirname(os.path.abspath(__file__)); NET=H+'/MP566_R2.net'
SW={'HIGH':'RLY1=LO,SW2=HI,SW1=HI,RLY2=HI,SW3=HI','MID':'RLY1=LO,SW2=MID,SW1=HI,RLY2=HI,SW3=HI','LOW':'RLY1=HI,SW2=LO,SW1=HI,RLY2=HI,SW3=HI'}
def opt(i='INP,INN',o='OUTP,OUTN',st='HIGH',pots='P1=1,P2=1',load='OUTP,OUTN=10k',lin=''):
    return {'--board':None,'--set':SW[st]+','+pots,'--close':'','--gnd':'GND,0V','--map':H+'/sync_map.tsv','--models':H+'/models.lib','--load':load,'--in':i,'--out':o,'--rs':'0','--core':'on','--fit':'','--linearize':lin,'--ppc':'auto','--f':'1000','--print':'','--at':'','--opamp':''}
FS=48000
def kit(o,xs,fs): return oracle_runs(KIT+'/gmk.py',NET,o,float(fs),xs)
