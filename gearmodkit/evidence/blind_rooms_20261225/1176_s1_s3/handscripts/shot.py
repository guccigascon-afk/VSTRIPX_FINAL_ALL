# shot.py URL out_prefix : page text + viewport screenshots with the local Chromium, for `sources attach`
import sys
from playwright.sync_api import sync_playwright
u,o=sys.argv[1:]
with sync_playwright() as p:
    b=p.chromium.launch(); g=b.new_page(viewport={'width':1200,'height':1600}); g.goto(u,timeout=90000,wait_until='domcontentloaded'); g.wait_for_timeout(5000)
    open(o+'.txt','w').write(g.inner_text('body')); g.screenshot(path=o+'.png',full_page=True); b.close()
print(len(open(o+'.txt').read()))
