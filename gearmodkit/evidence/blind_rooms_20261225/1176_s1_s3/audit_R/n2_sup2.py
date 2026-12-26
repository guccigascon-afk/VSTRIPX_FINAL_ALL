import sys,os,shutil,tempfile,subprocess
sys.path.insert(0,'/home/claude/scratchR/new2/gearmodkit/kit/tools'); 
exec(open('/home/claude/scratchR/hphlib.py').read())
from gmk.gate.bridge_gate import superseded_lines as SL
from gmk.gate.validators import vst3_sha
bad=ev(ed((BLK,'across block sizes: 1.04e0'))); T=tempfile.mkdtemp()
def P(n,fn,body,enc='utf-8',disk='build/MP566.vst3',nl='\n',ship='ships',more={}):
    p=f'{T}/{n}'; os.makedirs(f'{p}/{disk}'); open(f'{p}/{disk}/x.so','w').write(ship)
    for k,v in {fn:body,**more}.items():
        f=f'{p}/{k}'; os.makedirs(os.path.dirname(f),exist_ok=True); open(f,'wb').write(v.replace('\n',nl).encode(enc))
    return p
q=T+'/q/MP566.vst3'; os.makedirs(q); open(q+'/x.so','w').write('ships'); own=f'# vst3 MP566.vst3 sha256 {vst3_sha(q)}\n'
def t(n,*a,**k):
    r=SL(P(n,*a,**k),None,''); print(f'{n:34s}', 'BLOCK '+r[0][0][:170] if r and not r[0][1] else r or 'silent')
body=(own+bad).replace('# vst3 MP566.vst3 sha256 '+'0'*16+'\n',''); S='evidence/superseded/'
pv=own+'Strictness level: 10\nStarted validating: MP566.vst3\n!!! Test 1 failed\nFAILED\n'

print('--- honest')
G={'evidence/hph.txt':own+ev()}
def e2(end,**k): return own+ev(end=end,**k).split('\n',1)[1]
t('hph timed out, rerun ok',S+'hph1.txt',own+'# hph validate MP566.vst3 (rc 124)\nFAIL hph did not finish in 30 s\n=> FAIL (1)\n',more=G)
t('heap not counted, real tool text',S+'hph2.txt',e2('FAIL heap calls inside process() were not counted (Linux and gcc needed)\n=> FAIL (1)\n',heap=''),more=G)
t('cut, real tool text',S+'hph3.txt',own+'# hph validate MP566.vst3 (rc 0)\n'+(HEAP%0)+REAL.split('Summary')[0]+'FAIL holds 1 whole hph report(s), expected 1\n=> FAIL (1)\n',more=G)
t('older than source',S+'hph4.txt',e2('FAIL MP566.vst3 is older than the DSP source: build it again\n=> FAIL (1)\n'),more=G)
t('wrapper harness mismatch => FAIL',S+'w.txt',own+'# callback_rt sha256 00000000\n# callback_rt (rc 0)\nPLUGIN = ENGINE to the last bit: 5 settings of 7 control(s), stereo and mono, latency 0\n=> FAIL\n',more=G)
t('release check log saved',S+'check.log','# vst3 MP566.vst3 sha256 %s\n'%vst3_sha(q)+'FAIL evidence/cpu.txt missing CPU measurement\n',more=G)
t('hph rc 3 NOT RUN',S+'h5.txt',own+'# hph validate MP566.vst3 (rc 1)\nNOT RUN: gcc missing\n',more=G)
print('--- real failures')
t('[FAIL] Ports only',S+'a.txt',own+ev(ed(('[PASS] Ports','[FAIL] Ports'),('9/9 checks passed (0 failed)','8/9 checks passed (1 failed)')),rc=1).split('\n',1)[1])
t('heap 2',S+'b.txt',own+ev(heap=HEAP%2).split('\n',1)[1]); t('NaN',S+'c.txt',own+ev(ed(('NaNs: 0','NaNs: 3'))).split('\n',1)[1]); t('crash rc -11, cut',S+'d.txt',own+'# hph validate MP566.vst3 (rc -11)\n'+REAL[:300]); t('block + cut',S+'e.txt',body.split('  [PASS] Extended')[0])
t('pv + hph in one file',S+'f.txt',own+ev().split('\n',1)[1]+pv)
t('wrapper FAIL',S+'g.txt',own+'# callback_rt (rc 1)\nFAIL the plugin is not the engine: gain +0.5 dB\n=> FAIL\n'); t('"2 tests FAILED, 0 FAILED retry"',S+'h.txt',own+'2 tests FAILED; retry 0 FAILED\n'); t('10 FAILED',S+'i.txt',own+'10 FAILED\n')
