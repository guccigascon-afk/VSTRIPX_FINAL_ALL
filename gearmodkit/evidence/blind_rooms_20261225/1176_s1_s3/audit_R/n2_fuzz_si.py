import importlib.util,random,itertools,collections
def L(p,n):
    import sys; sys.path.insert(0,p)
    s=importlib.util.spec_from_file_location(n,p+'/check_sync.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); sys.path.pop(0); return m.si
o=L('/home/claude/scratchR/old/gearmodkit/kit/tools','o'); n=L('/home/claude/scratchR/new2/gearmodkit/kit/tools','n')
def r(f,v):
    try: return f(v)
    except Exception as e: return type(e).__name__
pieces=['1','2','4.7','0.5','.5','10','k','K','M','m','meg','MEG','Meg','mEg','R','u','µ','n','p','F','H','V','A','B','C','lin','LOG','ohm','Ω',' ','-','+','e','e3','E-6','g','G','%','/','1M','eg','.',',']
random.seed(3); diff={}; N=0
for k in (1,2,3,4):
    it=itertools.product(pieces,repeat=k) if k<4 else (random.choices(pieces,k=random.randint(4,6)) for _ in range(400000))
    for t in it:
        v=''.join(t); N+=1; a,b=r(o,v),r(n,v)
        if a!=b and not(a!=a and b!=b): diff[v]=(a,b)
nm={v:d for v,d in diff.items() if 'meg' not in v.lower()}
print('N',N,'diff',len(diff),'non-meg diff',len(nm),list(nm.items())[:10])
c=collections.Counter((type(a).__name__,type(b).__name__) for a,b in diff.values()); print(c)
print([ (v,d) for v,d in diff.items() if d[0] is not None][:20]); print(random.sample(sorted(diff.items()),12))
