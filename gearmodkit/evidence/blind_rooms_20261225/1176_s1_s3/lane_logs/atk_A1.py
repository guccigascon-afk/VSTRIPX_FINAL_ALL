import subprocess,sys,os,json,tempfile
G='/home/claude/lanes/A1/gearmodkit/kit/tools/gmk.py'; bad=0
long='Input transformer saturates at 30 Hz, measured with an AP analyser on the bench. '*80
def run(d,*a): r=subprocess.run([sys.executable,'-I',G,*a],cwd=d,capture_output=True,text=True,timeout=60); return r.returncode,(r.stdout+r.stderr).strip()
def case(name,content,want_rc0,extra=(),url='https://x.org/a'):
    global bad
    with tempfile.TemporaryDirectory() as t:
        p=t+'/P'; run(t,'init',p,'--name','Q'); f=t+'/f.json'; open(f,'wb').write(content if isinstance(content,bytes) else content.encode())
        rc,o=run(p,'sources','attach','web',*([url] if url else []),f,*extra,'--root',p); log=open(p+'/sources/search_log.tsv').read() if os.path.exists(p+'/sources/search_log.tsv') else ''
        opened='OPENED' in log; ok=(rc==0 and opened) if want_rc0 else (rc!=0 and not opened); bad+=not ok
        print(('ok  ' if ok else 'BAD ')+name,'rc',rc,'|',o[-170:].replace('\n',' / '))
q=('--quote',long[:60])
J=lambda **k:json.dumps(k)
case('good firecrawl',J(markdown=long,metadata=dict(sourceURL='https://x.org/a',statusCode=200)),True,q)
case('other page',J(markdown=long,metadata=dict(sourceURL='https://y.org/b',statusCode=200)),False,q)
case('404',J(markdown=long,metadata=dict(sourceURL='https://x.org/a',statusCode=404)),False,q)
case('login redirect',J(markdown=long,url='https://x.org/login?next=a',metadata=dict(sourceURL='https://x.org/a',statusCode=200)),False,q)
case('search excerpt',J(results=[dict(url='https://x.org/a',excerpts=[long],title='t')]),False,q)
case('cut json',J(markdown=long,metadata=dict(sourceURL='https://x.org/a'))[:-40],False,q)
case('false quote',J(markdown=long+' ',metadata=dict(sourceURL='https://x.org/a',statusCode=200)).replace('zzz',''),True,('--quote','this sentence is not on the page at all'))
case('empty pdf',b'%PDF-1.4\n%%EOF',False,q)
case('no url plain text',long,False,q,None)
case('string status 403',J(markdown=long,metadata=dict(sourceURL='https://x.org/a',statusCode='403')),False,q)
case('success false',J(success=False,markdown=long,metadata=dict(sourceURL='https://x.org/a')),False,q)
case('captcha',J(markdown='Verify you are human captcha '*40,metadata=dict(sourceURL='https://x.org/a',statusCode=200)),False,('--quote','Verify you are human captcha'))
print('BAD',bad)
