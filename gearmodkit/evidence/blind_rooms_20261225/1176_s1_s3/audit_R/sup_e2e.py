import sys,os,shutil,tempfile,subprocess
v=sys.argv[1]; R=f'/home/claude/scratchR/{v}/gearmodkit'; sys.path.insert(0,R+'/kit/tools'); exec(open('/home/claude/scratchR/hphlib.py').read())
from gmk.gate.validators import vst3_sha
T=tempfile.mkdtemp(); bad=ev(ed((BLK,'across block sizes: 1.04e0')))
def rel(n,files,ship='ships'):
    p=f'{T}/{n}'; shutil.copytree(R+'/fixtures/handwritten_ref',p); b=p+'/build/MP566.vst3'; os.makedirs(b); open(b+'/x.so','wb').write(b'\x7fELF'+ship.encode()); own=f'# vst3 MP566.vst3 sha256 {vst3_sha(b)}\n'
    st=subprocess.run([sys.executable,'-I',R+'/kit/tools/gmk.py','dsp-stamp','--root',p],capture_output=True,text=True).stdout
    for k,x in files.items(): f=f'{p}/{k}'; os.makedirs(os.path.dirname(f),exist_ok=True); open(f,'w').write(st+x.replace('OWN\n',own))
    r=subprocess.run([sys.executable,'-I',R+'/kit/tools/gmk.py','check','--root',p,'--release'],capture_output=True,text=True); o=r.stdout+r.stderr
    print(f'{v} {n:28s} rc={r.returncode}',' || '.join(l[:230] for l in o.splitlines() if 'FAIL' in l or l.startswith(('superseded','=>'))))
good='OWN\n'+ev().split('\n',1)[1]; S='evidence/superseded/'; badb='OWN\n'+bad.split('\n',1)[1]
rel('good only',{'evidence/hph.txt':good}); rel('good + heap-uncounted aside',{'evidence/hph.txt':good,S+'hph_mac.txt':good.replace(HEAP%0,'')})
rel('good + cut aside',{'evidence/hph.txt':good,S+'hph_cut.txt':good.split('  [PASS] Extended')[0]})
W='OWN\n# callback_rt sha256 00000000\n# callback_rt (rc 0)\nPLUGIN = ENGINE to the last bit: 5 settings of 7 control(s), stereo and mono, latency 0\nKNOBS do what their names say: Drive, bypass, 3 settings away from the defaults\n=> PASS\n'
rel('good + wrapper of older kit',{'evidence/hph.txt':good,S+'wrapper_old.txt':W})
rel('good + bad aside hph.txt',{'evidence/hph.txt':good,S+'hph.txt':badb}); rel('good + bad aside MP566_val',{'evidence/hph.txt':good,S+'MP566_val.txt':badb}); rel('bad in evidence MP566_val',{'evidence/hph.txt':good,'evidence/MP566_val.txt':badb})
