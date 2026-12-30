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
print('--- must BLOCK'); t('base',S+'hph.txt',body); t('pv',S+'pluginval.txt',pv)
t('hph renamed MP566_val.txt',S+'MP566_val.txt',body); t('pluginval renamed pv10.txt',S+'pv10.txt',pv); t('pluginval renamed pluginval1.out',S+'pluginval.out',pv); t('hph no extension',S+'hph',body)
t('dir Superseded',"evidence/Superseded/hph.txt",body); t('dir superseded_old','evidence/superseded_old/hph.txt',body); t('nested superseded/x',S+'x/hph.txt',body); t('hidden file',S+'.hph.txt',body); t('hidden dir',S+'.a/hph.txt',body)
t('utf16le bom',S+'hph.txt',body,enc='utf-16'); t('utf16le nobom',S+'hph.txt',body,enc='utf-16-le'); t('utf16be nobom',S+'hph.txt',body,enc='utf-16-be'); t('utf8sig',S+'hph.txt',body,enc='utf-8-sig'); t('crlf',S+'hph.txt',body,nl='\r\n')
t('vst3 line missing',S+'pluginval.txt',pv.replace(own,'')); t('vst3 line indented',S+'pluginval.txt',' '+pv); t('sha uppercase',S+'pluginval.txt',pv.replace(own,own.upper().replace('VST3','vst3').replace('SHA','sha')))
t('bundle renamed on disk',S+'hph.txt',body,disk='build/MP566_final.vst3'); t('disk name case',S+'hph.txt',body,disk='build/mp566.VST3')
t('pv crash no FAILED',S+'pluginval.txt',own+'Strictness level: 10\nStarted validating: MP566.vst3\nStarting test: pluginval / Open plugin (cold)...\nSegmentation fault (core dumped)\n'); t('pv strictness 5',S+'pluginval.txt',own+'Strictness level: 5\nSUCCESS\n'); t('pv lower failed',S+'pluginval.txt',own+'Strictness level: 10\n*** failed\n')
print('--- honest, must not block')
t('pv SUCCESS, 0 FAILED',S+'pluginval.txt',own+'Strictness level: 10\n12 tests, 0 FAILED\nSUCCESS\n')
t('hph cut file, rerun PASS',S+'hph_cut.txt',body.split('Summary')[0].replace('1.04e0','0.00e0'),more={'evidence/hph.txt':own+ev()})
t('hph on mac: heap not counted',S+'hph_mac.txt',(own+ev(heap='')),more={'evidence/hph.txt':own+ev()})
t('wrapper of older kit harness',S+'wrapper_old.txt',own+'# callback_rt sha256 00000000\n# callback_rt (rc 0)\nPLUGIN = ENGINE to the last bit: 5 settings of 7 control(s), stereo and mono, latency 0\nKNOBS do what their names say: Drive, bypass, 3 settings away from the defaults\n=> PASS\n')
t('hph passing of rebuilt same',S+'hph.txt',own+ev())
