# regen.py OUTDIR : dk bridge of rude_tube R7 with the settings read back from the shipped header
import re,subprocess,sys,os
P='/home/user/gmk-gears/rude_tube_proj_src'; h=open(P+'/dsp/source/rudetube_dk.h',encoding='utf8').read()
cf=';'.join(f'{n}={s}' for n,s in re.findall(r'^// (\w+): --set (\S+) \|',h,re.M))
G='/home/user/kit-solver/gearmodkit/kit/tools/gmk.py'
cmd=[sys.executable,'-I',G,'dk','bridge','netlist/RUDETUBE_R7.net','--models','spice/models.lib','--map','sync_map.tsv','--gnd','GND,0V','--rs','150','--in','XLR_IN_2,XLR_IN_3','--out','XLR_OUT_2,XLR_OUT_3','--load','XLR_OUT_2,XLR_OUT_3=10k','--config',cf,'--name','rudetube','--cut','SWA_2','--os','8','--vfs-in','2.186','--vfs-out','13.79','--outdir',sys.argv[1]]
r=subprocess.run(cmd,cwd=P,capture_output=True,text=True); print(r.returncode,r.stdout[-1500:],r.stderr[-1500:])
