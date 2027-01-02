# 18/12: attack.py signals + bass sines 20..120, 5k/15k, bass burst, 5 MUSIC. Usage in the SAME scratch dir after tab_bass.py: FS=96000 python3 -B attack_ext.py -4,5.2,8.2 512
import sys,os
E=os.path.dirname(os.path.abspath(__file__))+'/../table_engine_20261217/'
sys.path.insert(0,E);sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import attack_fs as AT
from common import MUSIC,wave
tt=AT.tt;n=AT.n
for f in (20,30,41,55,80,120): AT.S[f'sine {f}']=np.sin(2*np.pi*f*tt)
AT.S['sine 20 +hf']=.7*np.sin(2*np.pi*20*tt)+.3*np.sin(2*np.pi*3333*tt)
AT.S['sine 5k']=np.sin(2*np.pi*5000*tt);AT.S['sine 15k']=np.sin(2*np.pi*15000*tt)
AT.S['bass burst 55']=np.sin(2*np.pi*55*tt)*(((tt*6)%1)<.25)
for s in list(MUSIC): AT.S['M '+s]=wave(s,AT.fsr,n)
lv=tuple(float(x) for x in sys.argv[1].split(','))
AT.run('preamp',os.environ.get('EXE','d_preamp/t/a'),[sys.argv[2],'d_preamp/b'],lv)
