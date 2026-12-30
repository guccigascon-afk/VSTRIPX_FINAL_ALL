import re,html,glob,os,json
out={}
for f in sorted(glob.glob('/tmp/ss_raw/prod/*.html')):
    with open(f,encoding='utf-8',errors='replace') as inf:
        h=inf.read()
    t=html.unescape(h.replace('\\/','/').replace('\\r\\n','\n').replace('\\n','\n').replace('&quot;','"'))
    t=html.unescape(t)
    t=re.sub(r'<script.*?</script>|<style.*?</style>','',t,flags=re.S)
    t=re.sub(r'<br\s*/?>|</p>|</li>|</tr>|</h\d>','\n',t); t=re.sub(r'<[^>]+>',' ',t)
    t=re.sub(r'[ \t]+',' ',t); t=re.sub(r'\n\s*\n+','\n',t)
    out[os.path.basename(f)]=t
    with open('/tmp/ss_raw/prodtxt_'+os.path.basename(f)[:-5]+'.txt','w',encoding='utf-8') as outf:
        outf.write(t)
print(len(out))
