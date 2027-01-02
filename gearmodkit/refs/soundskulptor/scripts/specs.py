import re,html,glob,os,json
rows=[]
for f in sorted(glob.glob('/tmp/ss_raw/prod/*.html')):
    with open(f,encoding='utf-8',errors='replace') as inf:
        h=inf.read()
    t=h.replace('\\/','/').replace('\\r\\n','\n').replace('\\n','\n').replace('\\u00a0',' ').replace('\\u03a9','Ω').replace('\\u00b5','µ')
    t=re.sub(r'\\u([0-9a-f]{4})',lambda m:chr(int(m.group(1),16)),t)
    t=html.unescape(t)           # &lt;td&gt; -> <td>, &amp;lt; -> &lt;
    m=re.search(r'"title":"Specs","content":"(.*?)","attr"',t,re.S)
    if not m: rows.append((os.path.basename(f),'NO_SPECS_TAB')); continue
    blk=m.group(1)
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>',blk,re.S):
        cells=[html.unescape(re.sub(r'\s+',' ',re.sub(r'<br\s*/?>','; ',re.sub(r'<[^>]+>','',c))).strip()) for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>',tr,re.S)]
        if cells and any(cells): rows.append((os.path.basename(f),)+tuple(cells))
with open('/tmp/ss_raw/specs.tsv','w',encoding='utf-8') as outf:
    outf.write('\n'.join('\t'.join(r) for r in rows)+'\n')
from collections import Counter
print(Counter(r[0] for r in rows).most_common(40))
