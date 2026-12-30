# old validator finds errors => new one must too (evidence/ not weakened)
import sys,importlib.util,random,re,types
sys.path.insert(0,'/home/claude/scratchV/wn/gearmodkit/kit/tools')
import gmk.gate.validators as N
src=open('/home/claude/scratchV/base/gearmodkit/kit/tools/gmk/gate/validators.py').read()
O=types.ModuleType('old'); O.__file__='old'; exec(compile(src,'old','exec'),O.__dict__)
t=open('/home/claude/verR3/gearmodkit/kit/tests/test_hph_validator.py').read(); ns={}; exec(t[t.index("REAL = '''"):t.index("def ed(")],ns)
base='# vst3 M sha256 0\n# hph validate M (rc 0)\n# heap calls inside process(): same thread 0, other threads 1\n'+ns['REAL']+'=> PASS\n'
assert N._validate_hph(base,'h')==[]==O._validate_hph(base,'h')
r=random.Random(1); weak=0; diff=0; ok=0; n=60000
for _ in range(n):
    L=base.splitlines(True)
    for _ in range(r.randint(1,4)):
        if not L: break
        i=r.randrange(len(L)); k=r.randrange(6)
        if k==0: del L[i]
        elif k==1: L.insert(i,r.choice(L))
        elif k==2: L=L[:i]
        elif k==3: L[i]=re.sub(r'\d',lambda m:r.choice('0123456789'),L[i],count=1)
        elif k==4: L[i]=L[i].replace('PASS','FAIL')
        else: L[i]=L[i][:r.randrange(len(L[i]) or 1)]
    b=''.join(L); o,w=O._validate_hph(b,'h'),N._validate_hph(b,'h'); ok+=not w
    if o and not w: weak+=1; print('WEAKER',repr(b[-300:]),o)
    if bool(o)!=bool(w): diff+=1
print('cases',n,'accepted by new',ok,'old rejects and new accepts',weak,'verdict differs',diff); sys.exit(bool(weak))
