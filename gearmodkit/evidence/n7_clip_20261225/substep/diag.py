import sys; cn,si,tol=sys.argv[1],int(sys.argv[2]),sys.argv[3]; sys.argv=['x','sub1.cpp','4',cn]; exec(open('sweep.py').read().rsplit('\nmain()',1)[0])
os.environ['SUB_DEFS']='-DMSUB=8'; ns,A,pot=g['CASES'][cn]; e=exe(os.path.abspath('sub1.cpp'),ns,INC); k=4; x=A*g['wave'](sigs[si],fs*k,n)
def r(a): return run1(e,k,pot,x,a[0],{'TOL':a[1],'DUMP':f'/tmp/d_{a[0]}'})
with ThreadPoolExecutor(2) as ex: a,b=ex.map(r,[('ref','-1'),('ad',tol)])
print(run1(e,k,pot,x,'q',{'TOL':tol,'DBG':os.environ.get('DBG','0')})[5]) if 'DBG' in os.environ else None
fl=np.fromfile('/tmp/d_ad'); d=b[0]-a[0]; y=a[0]; pk=abs(y).max(); print('peak',pk,'rms err dB re peak',20*np.log10(d[40000:].std()/pk), b[5])
i0=60000+int(np.argmax(abs(d[60000:100000]))); print('worst at',i0,d[i0]/pk)
# output y[t] is the node between intervals iv[1],iv[2] when newest pushed is t -> node after interval t-2
for t in range(i0-14,i0+14): print(t,f'{x[t-7]:8.3f} y {y[t]/pk:8.4f} err {d[t]/pk*1e4:9.2f}e-4  hard(before,after)',int(fl[t-2]),int(fl[t-1]))
