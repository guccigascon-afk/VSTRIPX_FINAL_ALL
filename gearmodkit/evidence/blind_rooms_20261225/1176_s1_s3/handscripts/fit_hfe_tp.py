# fit_hfe_tp.py: two named parameters on two printed test points: hFE of the 2N3391 card (scale k -> BF*k, ISE/k) on Q4C, BF of 2N3707_LOW on Q5B.
# Every other printed voltage is left out of the fit. Writes the scaled cards into spice/models.lib.
import subprocess,re,sys
P='/home/claude/room1176/work/UA1176LN/'; G='/home/claude/room1176/kit/gear-mod-kit/kit/tools/gmk.py'
base=open(P+'spice/models.lib').read()
def lib(k,b):
    t=re.sub(r'(\.MODEL 2N3391 NPN .*?BF=)([\d.]+)(.*?ISE=)([\d.e-]+)',lambda m:f'{m[1]}{2000*k:.6g}{m[3]}{7.2384227e-14/k:.8g}',base)
    return re.sub(r'(2N3707_LOW NPN.*?BF=)[\d.]+',lambda m:f'{m[1]}{b:.4g}',t)
def op(k,b):
    open('/tmp/fit.lib','w').write(lib(k,b))
    o=subprocess.run([sys.executable,'-B','-I',G,'spice','op',P+'netlist/UA1176LN_R2.net','--models','/tmp/fit.lib','--map',P+'sources/tp_map.tsv','--set','SW9=LO','--in','IN','--out','OUT'],capture_output=True,text=True).stdout
    return {m[0]:float(m[1]) for m in re.findall(r'v\((\w+)\) = (\S+)',o)}
k,b=1.0,200.
for it in range(6):
    v=op(k,b); e=(v['q4c']-4.2,v['q5b']-3.25); print(it,round(k,4),round(b,1),v['q4c'],v['q5b'],flush=True)
    if max(map(abs,e))<0.005: break
    dk=(op(k*1.05,b)['q4c']-v['q4c'])/(.05*k); db=(op(k,b*.95)['q5b']-v['q5b'])/(-.05*b)
    k-=e[0]/dk; b-=e[1]/db; b=max(b,60)
if '--write' in sys.argv: open(P+'spice/models.lib','w').write(lib(k,b))
