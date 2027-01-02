import re,glob,json,html,os
with open('/tmp/ss_raw/forum/topics.json',encoding='utf-8') as inf:
    topics=json.load(inf)
BN={2:'501',3:'CP4500',4:'CP5176',5:'EQ573',6:'EQP501',7:'LA502',10:'products',11:'MC624',12:'MP512',13:'MP566',14:'MP573',15:'MP599',16:'SK25',17:'TS500',19:'FirstAid',21:'DI503J',22:'CP554',23:'AB528',24:'MU524',25:'TrueGrit',26:'EQ531T',27:'SK49',28:'MP566-II',29:'EQ250',30:'LA502T'}
def clean(s):
    s=re.sub(r'<br\s*/?>','\n',s); s=re.sub(r'</(li|p|div|tr)>','\n',s); s=re.sub(r'<li[^>]*>','- ',s)
    s=re.sub(r'<[^>]+>','',s); return html.unescape(s).strip()
posts=[]
for f in sorted(glob.glob('/tmp/ss_raw/forum/t*.html'),key=lambda x:int(re.findall(r'\d+',os.path.basename(x))[0])):
    t=re.findall(r'\d+',os.path.basename(f))[0]
    with open(f,encoding='utf-8',errors='replace') as inf:
        h=inf.read()
    blocks=re.split(r'(?=<div class="date_post">)',h)[1:]
    for b in blocks:
        m=re.search(r'id="subject_(\d+)">\s*<a[^>]*>(.*?)</a>',b,re.S)
        if not m: continue
        mid,subj=m.group(1),clean(m.group(2))
        au=re.search(r'<h4>(.*?)</h4>',b,re.S); au=clean(au.group(1)) if au else ''
        dt=re.search(r'class="date_post"><div>([^<]+)</div>',b); dt=dt.group(1).strip() if dt else ''
        inner=re.search(r'<div class="inner" id="msg_%s">(.*?)</div>\s*</div>'%mid,b,re.S)
        txt=clean(inner.group(1)) if inner else ''
        imgs=re.findall(r'<img[^>]+src="([^"]+)"[^>]*class="bbc_img[^>]*"|<img[^>]+class="bbc_img[^>]*src="([^"]+)"',b)
        imgs=[a or c for a,c in imgs]
        att=re.findall(r'href="([^"]*action=dlattach[^"]*)"',b)
        att=[re.sub(r'PHPSESSID=[0-9a-f]+(&amp;|&)?','',html.unescape(x)) for x in att]
        posts.append(dict(topic=int(t),board=BN[topics[t]],msg=int(mid),subject=subj,author=au,date=dt,text=txt,images=imgs,attach=att))
with open('/tmp/ss_raw/forum/posts.json','w',encoding='utf-8') as outf:
    json.dump(posts,outf)
print(len(posts),'posts'); 
from collections import Counter
print(Counter(p['board'] for p in posts).most_common())
print(sum(1 for p in posts if p['date']),'with date;',sum(len(p['images']) for p in posts),'imgs;',sum(len(p['attach']) for p in posts),'attach')
