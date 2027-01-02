exec(open('/home/claude/scratchR/n2_src1.py').read().split("# 1 refetch")[0])
sys.path.insert(0,'/home/claude/scratchR')
src=open('/home/claude/scratchR/new2/gearmodkit/kit/tests/test_sources_connector.py').read(); i=src.index('def mkpdf'); exec(src[i:src.index('def pdf()')])
W='https://maker.example'; line=lambda s,y:f'BT /F1 10 Tf 20 {y} Td ({s}) Tj ET'
pg=lambda head:'\n'.join([line(head,780)]+[line(f'Row {i} nothing else of interest stands in this line of text here',760-12*i) for i in range(20)])
pdfb=mkpdf(pg('The MP573 preamp cover page of the manual rev A'),pg('Table of contents'),pg('The MP573 preamp gives 65 dB of gain as printed'))
put('x/doc.pdf',pdfb); r=run('sources','attach','datasheet',W+'/MP573.pdf','x/doc.pdf','--quote','The MP573 preamp gives 65 dB of gain as printed'); show('pdf p3',r); print(open('p/sources/manifest.tsv').read().splitlines()[-1]); print(rows())
# short sha old manifest
m=open('p/sources/manifest.tsv').read(); h=hashlib.sha256(pdfb).hexdigest(); assert h in m
put('p/sources/manifest.tsv',m.replace(h,h[:12])); r=run('sources','attach','datasheet',W+'/MP573.pdf','x/doc.pdf','--quote','The MP573 preamp gives 65 dB of gain as printed'); show('same pdf, manifest with a 12-hex sha',r)
r=run('sources','attach','datasheet',W+'/other/copy-MP573.pdf','x/doc.pdf','--quote','The MP573 preamp gives 65 dB of gain as printed'); show('.. other url',r); print(open('p/sources/manifest.tsv').read().splitlines()[-2:])
# excerpt with short sha
put('p/sources/manifest.tsv',m.replace(h,h[:12]).replace('\tfile\t','\texcerpt\t')); r=run('sources','attach','datasheet',W+'/third/new-MP573.pdf','x/doc.pdf','--quote','The MP573 preamp gives 65 dB of gain as printed'); show('excerpt short sha',r); print([x[2:4] for x in rows()]); print('CHECK',run('sources','check'))
put('p/sources/manifest.tsv',m)
# redirect home, large, no keyword -> NOT_FOUND
d=dict(markdown='Welcome to our site, news and shop. '*200,metadata=dict(sourceURL=W+'/threads/zx99.1',url=W+'/',statusCode=200)); put('c.json',json.dumps(d)); show('dead thread sent to home page',run('sources','attach','web','c.json')); print(rows()[-1])
d['metadata']['url']='https://parked.example/'; d['metadata']['sourceURL']=W+'/threads/zx98.1'; put('c.json',json.dumps(d)); show('sent to another site',run('sources','attach','web','c.json')); print(rows()[-1])
# id path trick outside the project
m2=m+'../../../../esc\tfile\tsources/e.bin\t2026-01-01\t'+'0'*64+'\t1\tx\n'; put('p/sources/manifest.tsv',m2); show('id ../../../../esc',run('sources','refetch','../../../../esc','x/doc.pdf')); print('written outside project:',[f for f in os.listdir(T) if f.startswith('esc')])
