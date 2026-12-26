import sys; sys.path.insert(0,'/home/claude/scratchV/wt/gearmodkit/kit/tools')
from gmk.sources import _page_key as k
for a,b in (('http://x.com/a','https://x.com/a'),('https://x.com/a','https://www.x.com/a'),('https://x.com/a','https://x.com/a/'),('https://x.com:443/a','https://x.com/a'),('https://x.com/A','https://x.com/a'),('https://x.com/a','https://x.com/a/en'),('https://x.com/a','https://m.x.com/a'),('https://x.com/a?PHPSESSID=1','https://x.com/a'),('https://x.com/a?b=1&c=2','https://x.com/a?c=2&b=1'),('https://x.com/index.php?topic=5.0','https://x.com/topic/slug-5'),('https://x.com/','https://x.com/index.html'),('https://x.com/a?u=1','https://x.com/a?u=1&jsessionid=2'),('https://x.com/a;jsessionid=2','https://x.com/a')): print('same ' if k(a)==k(b) else 'OTHER',a,'->',b)
for u in ('file:///etc/passwd','ftp://x/a','about:blank','chrome-error://chromewebdata/','data:text/html,x'):
    try: print(u,k(u))
    except Exception as e: print('CRASH',u,type(e).__name__,e)
