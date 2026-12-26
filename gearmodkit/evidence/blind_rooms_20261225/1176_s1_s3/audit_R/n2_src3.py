exec(open('/home/claude/scratchR/n2_src1.py').read().split("# 1 refetch")[0])
W='https://maker.example'
d=dict(markdown='Welcome to our site, news and shop. '*200,metadata=dict(sourceURL=W+'/threads/zx98.1',url='https://parked.example/',statusCode=200)); put('c.json',json.dumps(d)); show('patent page sent to another site',run('sources','attach','patent','c.json')); print(rows()); print(run('sources','audit'))
