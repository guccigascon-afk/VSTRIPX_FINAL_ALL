import sys,subprocess,os,glob,re,zipfile
sys.path.insert(0,'/home/claude/scratchV/wz/gearmodkit'); import make_slim as M
R='/home/claude/scratchV/wz/gearmodkit/'; bad=0
def toks(b,name='x.h'):
    p='/home/claude/scratchV/tk.cpp'; open(p,'wb').write(b); r=subprocess.run(['clang++','-std=c++17','-fsyntax-only','-Xclang','-dump-raw-tokens',p],capture_output=True,text=True,timeout=60)
    out=[]; 
    for m in re.finditer(r"^(\w+) '((?:.|\n)*?)'\t(.*?)Loc=<",r.stderr,re.M):
        if m[1] in ('unknown','comment','eof'): continue
        sol='StartOfLine' in m[3]; out.append((m[1],re.sub(r'\\\r?\n','',m[2]),))
    return out
fs=[R+'kit/templates/gmk_dk_runtime.h']+[f for d in ('VDL_COMP_DSP_Base_1_0_4','VDL_SAT_DSP_Base_1_0_0') for e in ('h','hpp','cpp') for f in glob.glob(R+d+'/source/**/*.'+e,recursive=True)]
for f in fs:
    raw=open(f,'rb').read(); a,b=toks(raw),toks(M.strip_cpp_comments(raw)); 
    pp=lambda b:(open('/home/claude/scratchV/tk.cpp','wb').write(b),[l.strip() for l in subprocess.run(['clang++','-std=c++17','-fpreprocessed','-dD','-E','-P','/home/claude/scratchV/tk.cpp'],capture_output=True,text=True).stdout.splitlines() if l.strip()])[1]
    same=a==b and len(a)>0; bad+=not same; print('same' if same else 'DIFFERENT',len(a),os.path.relpath(f,R))
print('--- synthetic'); 
for n,s in {'url in string':'const char* a = "http://x/y"; // c\n','digit sep':"int a = 1'000'000; // c\nint b = 0xA'B; int c='/'; /* '\"' */ int d;\n",'raw string blank line and trailing space':'const char* a = R"(x  \n\n// no comment\ny)";\n','macro continued into a comment line':'#define A 1 + \\\n  // the end\nint b = A 2;\nint c;\n','block comment over two lines in a macro':'#define A /* x\n y */ 5\nint b = A;\n','char literal after hex letter':"int f(int x){ switch(x){ case'a': return 1; } return 0; } // it's\nint z;\n",'comment ends with backslash':'int a; // c \\\nint gone;\nint b;\n','line sep U+2028 in a string':'const char* a = "x\u2028y";\n','form feed':'int a;\fint b;\n','__LINE__':'\n\n// c\nint a = __LINE__;\n'}.items():
    def pre(b):
        open('/home/claude/scratchV/tk.cpp','wb').write(b); r=subprocess.run(['clang++','-std=c++17','-E','-P','/home/claude/scratchV/tk.cpp'],capture_output=True,text=True); return re.sub(r'\s+',' ',r.stdout) if 'raw' not in n else r.stdout.strip()
    x,y=pre(s.encode()),pre(M.strip_cpp_comments(s.encode())); print('same     ' if x.split()==y.split() and (x==y or 'raw' not in n) else 'DIFFERENT',n,'' if x==y else (x[-120:],y[-120:]))
sys.exit(bool(bad))
