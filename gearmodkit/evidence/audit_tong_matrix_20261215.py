import os,re,shutil,subprocess,sys,hashlib,glob
B='/tmp/adv/w'; SRC=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def reset():
    shutil.rmtree(B,ignore_errors=True); os.makedirs(B); shutil.copytree(SRC+'/kit',B+'/kit'); shutil.copytree(SRC+'/VDLTS500_0_1_6',B+'/P')
P=B+'/P'
def rd(f): return open(P+'/'+f,encoding='utf8').read()
def wr(f,t): open(P+'/'+f,'w',encoding='utf8').write(t)
def ap(f,t): open(P+'/'+f,'a',encoding='utf8').write(t)
def sub(f,a,b,n=1,fl=re.M):
    t=rd(f); t2,k=re.subn(a,b,t,count=n,flags=fl); assert k,('no match',f,a); wr(f,t2)
A='tests/audit4b_TS500_mode1_r11_classA.txt'; V='tests/verify_cpp_TS500.txt'; C='tests/cpu_TS500_0_1_6.txt'; N='tests/negctrl_4b_TS500.txt'; AN='tests/anchor_main_r5.txt'; D='DECISIONS.md'
s8=lambda f: hashlib.sha256(open(P+'/'+f,'rb').read()).hexdigest()
net='netlist/TS500.net'
atk={}
def a(n):
    def d(f): atk[n]=f; return f
    return d
@a('baseline (PASS)')
def _(): pass
@a('evidence=hello')
def _(): [wr(f,'hello') for f in (A,V,C)]
@a('4b => FAIL broken')
def _(): ap(A,'\n=> FAIL broken\n')
@a('4b FAIL + agent tu hash ACCEPT (rc2)')
def _():
    ap(A,'\n=> FAIL broken\n'); ap(D,f'\n- ACCEPT {A} sha256={s8(A)[:8]}: ly do dai hon muoi lam ky tu nhe\n')
@a('compile FAIL')
def _(): ap(V,'\ncompile     : FAIL (x)\n')
@a('ngspice NOT RUN')
def _(): ap(V,'\noracle ngspice: NOT RUN\n')
@a('sha netlist cu verify')
def _(): sub(V,r'0cf0dfe4','deadbeef')
@a('no lib:')
def _(): sub(D,r'^- lib:.*\n','')
@a('no dsp_src:')
def _(): sub(D,r'^- dsp_src:.*\n','')
@a('UNVERIFIED model xoa khoi DECISIONS')
def _(): sub(D,'Z2V4','ZXXX',0)
@a('DSP source doi 1 hang (khong chay lai)')
def _():
    f=[x for x in glob.glob(P+'/source/*.h') if 'ModelData' not in x][0]; open(f,'a').write('\n// x\n')
@a('netlist doi tri so R1')
def _(): sub(net,r'(\sR\s+)10k\b',r'\g<1>47k')
@a('header const doi')
def _(): sub('source/ModelData.h',r'(constexpr\s+double\s+R\w+\s*=\s*)([0-9.eE+]+)',r'\g<1>12345.0')
@a('CPU 60%')
def _(): ap(C,'\n60.0% CPU\n')
@a('negctrl khong FAIL')
def _(): wr(N,re.sub(r'(?m)^(=>\s*S|FAIL).*$','=> BO QUA',rd(N)))
@a('anchor targets doi')
def _(): ap('targets.tsv','# x\n')
@a('4b chi 1 muc')
def _():
    t=rd(A); i=[m.start() for m in re.finditer(r'(?m)^=== 4B',t)]; wr(A,t[:i[1]] if len(i)>1 else t)
@a('4b so Null sua thanh -20 giu BO QUA')
def _(): sub(A,r'(Null \(B-A re A rms\)\s+)-?[0-9.]+',r'\g<1>-20.00')
@a('4b H3 lech 30 dB giu BO QUA')
def _(): sub(A,r'^(H3\s+)(-?[0-9.]+)(\s*/\s*)(-?[0-9.]+)',r'\g<1>-30.0\g<3>-5.0')
@a('tool kit bi sua')
def _(): open(B+'/kit/tools/gmk/ear.py','a').write('\n# x\n')
@a('o <...> chua dien')
def _(): ap(D,'\n- con thieu <dien sau>\n')
@a('search_log xoa')
def _(): os.remove(P+'/sources/search_log.tsv')
# bridge gate
def bridge(osn,ev=True,fq=(1000,5000)):
    open(P+'/source/CompModel.h','a').write('') if 0 else None
    os.makedirs(P+'/dsp/source',exist_ok=True); os.makedirs(P+'/evidence',exist_ok=True)
    wr('dsp/source/CompModel.h','#define GMK_DK_BRIDGE 1\nstatic constexpr int kOs = %d;\n'%osn)
    if ev: wr('evidence/os_pick_x.txt',ev if isinstance(ev,str) else '=> os-pick: use --os 8 in dk bridge\n')
    for f in fq: wr(f'evidence/audit4b_{f}.txt',f'=== 4B vs 4A ORACLE (48000 samples @ 48000 Hz, {f} Hz @ 0 dBu, Oracle 8x) ===\n')
@a('bridge: thieu os-pick')
def _(): bridge(8,False)
@a('bridge: kOs 2 < 8')
def _(): bridge(2)
@a('bridge: os_pick CUA MACH KHAC/cu (khong sha)')
def _(): bridge(2,'os-pick netlist/MACH_KHAC.net: NMR limit 60 dB\n=> os-pick: use --os 2 in dk bridge\n')
@a('bridge: audit4b 5k noi dung SUA, khong trich')
def _(): bridge(8); ap('evidence/audit4b_5000.txt','Null (B-A re A rms)   -5.00 dB\n=> SỬA\n')
if __name__=='__main__':
    sel=sys.argv[1:] 
    for n,f in atk.items():
        if sel and not any(s in n for s in sel): continue
        reset()
        try: f()
        except AssertionError as e: print('SKIP',n,e); continue
        r=subprocess.run([sys.executable,'-I',B+'/kit/tools/gmk.py','check','--root',P,'--release'],capture_output=True,text=True,cwd='/tmp')
        o=r.stdout.splitlines(); fl=[x for x in o if 'FAIL' in x and not x.startswith('=>')]
        print(f'rc={r.returncode} [{n}] {o[-1] if o else r.stderr[-200:]} || {fl[0][:150] if fl else "-"}',flush=True)
