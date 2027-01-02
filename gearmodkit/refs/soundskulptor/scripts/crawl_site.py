# Re-fetch Sound Skulptor product pages + skdocs PDFs into an EMPTY directory (untrusted data). Run: python3 -I crawl_site.py OUTDIR
import re,sys,os,subprocess
out=sys.argv[1]; os.makedirs(out+'/prod',exist_ok=True); os.makedirs(out+'/skdocs',exist_ok=True)
def curl(u,fn=None):
    a=['curl','-s','-m','90','-A','Mozilla/5.0']+(['-o',fn] if fn else [])+[u]
    p=subprocess.run(a,capture_output=True); return p.stdout.decode('utf8','replace') if not fn else ''
cats=['3-products','4-mic-preamps-di','5-dynamics','6-eq-s','7-other-studio-devices','8-accessories','10-microphones','12-other-effects']
prods=set()
for c in cats:
    h=curl('https://www.soundskulptor.com/en/'+c)
    prods|=set(re.findall(r'href="(https://www\.soundskulptor\.com/en/[a-z0-9-]+/\d+-[^"#?]+\.html)',h))
docs=set()
for u in sorted(prods):
    fn=out+'/prod/'+u.split('/en/')[1].replace('/','__'); curl(u,fn)
    with open(fn,encoding='utf-8',errors='replace') as f:
        docs|=set(re.findall(r'skdocs/[A-Za-z0-9_.-]*\.pdf',f.read()))
for d in sorted(docs): curl('https://www.soundskulptor.com/'+d,out+'/skdocs/'+os.path.basename(d))
print(len(prods),'products',len(docs),'docs')
