import os,sys,subprocess,shutil,tempfile
v=sys.argv[1]; G=f'/home/claude/scratchR/{v}/gearmodkit/kit/tools/gmk.py'; T=tempfile.mkdtemp(); 
def run(P,*a): r=subprocess.run([sys.executable,'-I',G,*a,'--root',P],capture_output=True,text=True,timeout=100); return r.returncode,r.stdout+r.stderr
def case(n,**docs):
    P=T+'/'+n; os.makedirs(P+'/sources'); open(P+'/DECISIONS.md','w').write('# XQ700 | S\n\n## Gate\n\n- sources: sources/manifest.tsv\n- targets: targets.tsv\n')
    for k,t in docs.items(): open(f'{P}/sources/{k}.txt','w').write('XQ700 service manual\n'+t+'\n'); run(P,'sources','add',k,f'sources/{k}.txt','--page','1')
    rc,o=run(P,'anchor','specs'); print('=====',n,docs,'rc',rc); print('\n'.join(l for l in o.splitlines() if l[:1] in 'M#')[:2500])
case('bench_freq',man='Input signal 1 kHz, 0.4 VAC\nTP1 = 1.4 VAC\nNow set the generator to 10 kHz\nTP2 = 3.0 VAC')
case('bench_pp',man='Input signal = 1 kHz, 1 VAC p-p\nTP1 = 1.4 VAC')
case('bench_nosig',man='Input signal 1 kHz, 0.4 VAC\nTP1 = 1.4 VAC\nWith no signal\nTP2 = 0.01 VAC')
case('below',man='THD: 0.1% at 10 dB below maximum output of +24 dBu')
case('conf2',a='Gain: MIC: 68 dB\nLINE: 48 dB',b='Gain: MIC: 60 dB\nLINE: 40 dB')
case('conf3',a='Gain: 45 dB',b='Gain: 40 dB',c='Gain: 45 dB')
case('conf3b',a='Gain: 45 dB',b='Gain: 40 dB',c='Gain: 50 dB')
case('confmax',a='Maximum output level: +24 dBu',b='Maximum output level: +18 dBu')
case('confthd',a='THD: 0.01% at 1 kHz, +4 dBu out',b='THD: 0.5% at 1 kHz, +4 dBu out')
