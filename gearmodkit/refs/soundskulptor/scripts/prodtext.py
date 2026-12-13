import re,html,glob,os,json
out={}
for f in sorted(glob.glob('/tmp/ss_raw/prod/*.html')):
    h=open(f,encoding='utf8',errors='replace').read()
    t=html.unescape(h.replace('\\/','/').replace('\\r\\n','\n').replace('\\n','\n').replace('&quot;','"'))
    t=html.unescape(t)
    t=re.sub(r'<script.*?</script>|<style.*?</style>','',t,flags=re.S)
    t=re.sub(r'<br\s*/?>|</p>|</li>|</tr>|</h\d>','\n',t); t=re.sub(r'<[^>]+>',' ',t)
    t=re.sub(r'[ \t]+',' ',t); t=re.sub(r'\n\s*\n+','\n',t)
    out[os.path.basename(f)]=t
    open('/tmp/ss_raw/prodtxt_'+os.path.basename(f)[:-5]+'.txt','w').write(t)
print(len(out))
