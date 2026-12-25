import sys; sys.argv=['x','plain','4','mp573p1']; src=open('sweep.py').read().rsplit('\nmain()',1)[0]; exec(src)
ns,A,pot=g['CASES']['mp573p1']; px=exe(L+'/plain.cpp',ns,g['KIT']+'/templates')
def one(a):
    k,eps=a; q=2*np.pi*15000*np.arange(n*k)/(fs*k); u=[run1(px,k,pot,A*np.sin(q)*z,f'n{eps}{i}',{})[0] for i,z in enumerate((1,1+eps))]; h=len(u[0])//2; d=u[0]-u[1]
    seg=[10*np.log10(np.sum(d[j*len(d)//6:(j+1)*len(d)//6]**2)/np.sum(u[0][h:]**2)*6+1e-40) for j in range(6)]; return f'plain {k}x eps {eps:g}: null '+' '.join(f'{x:6.0f}' for x in seg)
with ThreadPoolExecutor(2) as ex:
    for r in ex.map(one,[(4,1e-9),(8,1e-9),(16,1e-9),(32,1e-9),(64,1e-9)]): print(r,flush=True)
