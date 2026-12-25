"""sc.py: lab/score.py with runner stderr shown (AVFV=1)"""
import sys,os,subprocess
L=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','lab'); sys.path.insert(0,L); import score
_r=subprocess.run
def run(a,**k):
    r=_r(a,**k)
    if os.environ.get('AVFV') and len(a)>4 and getattr(r,'stderr',''): sys.stderr.write(os.path.basename(a[0])[:22]+' '+a[1]+' '+a[4].rsplit('_',1)[-1]+' '+r.stderr)
    return r
subprocess.run=run; score.main()
