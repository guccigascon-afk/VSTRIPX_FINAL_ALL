"""Tách chữ/links từ file json mà connector TinyFish trả (đường dẫn là đối số)."""
import json,sys
d=json.load(open(sys.argv[1])); r=json.loads(d[0]['text']) if isinstance(d,list) else d
for x in r['results']:
    print('=====',x['url'],len(x.get('text') or '')); print(x.get('text')); print('LINKS',[l for l in x.get('links',[]) if any(k in l.lower() for k in ('1176','pdf','gif','jpg','png'))][:60]); print('IMGS',x.get('image_links',[])[:40])
