# wall.py binA binB .. : interleaved wall time us/sample, best and median of 7
import subprocess,sys,re,statistics as st,os
B=sys.argv[1:]; print('load',os.getloadavg())
for p in ("0 1000 -18","0 15000 0","5 1000 -18","5 1000 0","5 15000 0"):
    T={b:[] for b in B}
    for _ in range(7):
        for b in B:
            e=subprocess.run([f'./{b}',*p.split(),'9600','-'],capture_output=True,text=True).stderr; T[b].append(float(re.search(r'spl ([\d.]+)',e)[1])); last=e
            T.setdefault(b+'#',[]).append(re.search(r'fails (\d+)',e)[1]) if 0 else None
    print(p,' | '.join(f'{b} {min(T[b]):.2f}/{st.median(T[b]):.2f}' for b in B),flush=True)
