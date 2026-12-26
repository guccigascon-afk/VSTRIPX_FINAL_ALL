import sys,os,json,tempfile,subprocess,threading,hashlib,re
from http.server import BaseHTTPRequestHandler,HTTPServer
v=sys.argv[1]; G=f'/home/claude/scratchR/{v}/gearmodkit/kit/tools/gmk.py'; T=tempfile.mkdtemp(); os.chdir(T)
class H(BaseHTTPRequestHandler):
    def log_message(s,*a): pass
    def do_GET(s): s.send_response(200); s.send_header('Content-Type','text/html'); s.end_headers(); s.wfile.write(CRLF)
CRLF=b'<html>\r\n<p>MP573 data</p>\r\n</html>\r\n'
srv=HTTPServer(('127.0.0.1',0),H); threading.Thread(target=srv.serve_forever,daemon=True).start(); U=f'http://127.0.0.1:{srv.server_address[1]}/a.html'
env={k:x for k,x in os.environ.items() if 'proxy' not in k.lower()}; env['NO_PROXY']='*'
def run(*a,P='p'): r=subprocess.run([sys.executable,'-I',G,*a,'--root',P],capture_output=True,text=True,env=env,timeout=100); return r.returncode,(r.stdout+r.stderr).strip()[-420:]
def rows(P='p'): return [l.split('\t')[:9] for l in open(P+'/sources/search_log.tsv',encoding='utf8') if re.match(r'S\d',l)]
def put(f,s): 
    os.makedirs(os.path.dirname(f) or '.',exist_ok=True); open(f,'wb').write(s if isinstance(s,bytes) else s.encode()); return f
run('sources','init')
def show(n,r): print('##',n,r)
# 1 refetch of a CRLF text file
put('p/sources/a.html',CRLF); show('add crlf',run('sources','add','a','sources/a.html','--page','1','--url',U)); os.remove('p/sources/a.html'); show('refetch crlf url',run('sources','refetch','a'))
put('sav.html',CRLF); show('refetch crlf file',run('sources','refetch','a','sav.html')); show('refetch id twice',run('sources','refetch'))
# old manifest: 8-hex / uppercase sha
m=open('p/sources/manifest.tsv').read(); h=hashlib.sha256(CRLF.replace(b'\r\n',b'\n')).hexdigest(); put('p/sources/a.html',CRLF); put('p/sources/manifest.tsv',m.replace(h,h[:8].upper())); show('check short upper sha',run('sources','check')); show('re-add short sha',run('sources','add','a','sources/a.html','--page','2'))
put('p/sources/manifest.tsv',m)
# id with ../
put('p/sources/manifest.tsv',m+'../../../esc\tfile\tsources/e.bin\t2026-01-01\t'+'0'*64+'\t1\tx\n'); show('id path trick',run('sources','refetch','../../../esc','sav.html')); print(os.path.exists(T+'/../esc_'+hashlib.sha256(CRLF).hexdigest()[:8]+'.bin'),[f for f in os.listdir(T) if 'esc' in f],[f for f in os.listdir('p') if 'esc' in f])
for tg in ('../out.txt','sources/../../out.txt','/tmp/out_abs.txt'):
    put('p/sources/manifest.tsv',m+f'z\tfile\t{tg}\t2026-01-01\t{hashlib.sha256(CRLF).hexdigest()}\t1\tx\n'); show('target '+tg,run('sources','refetch','z','sav.html')); print(os.path.exists('out.txt'),os.path.exists('/tmp/out_abs.txt'))
put('p/sources/manifest.tsv',m)
TX=lambda w: f'The {w} preamp gives 65 dB of gain, as the maker prints it. '+'Nothing else of interest stands in this paragraph. '*100
W='https://maker.example'; Q=lambda w:['--quote',f'The {w} preamp gives 65 dB of gain']
fire=lambda w,**k:dict(markdown=TX(w),metadata=dict(sourceURL=f'{W}/{w}',url=f'{W}/{w}',statusCode=200)|k)
def at(n,body,*pre,q='MP573',f='c.json',post=()):
    k=len(rows()); put(f,body if isinstance(body,(str,bytes)) else json.dumps(body)); r=run('sources','attach','web',*pre,f,*Q(q),*post); new=[(x[2],x[3],x[7]) for x in rows()[k:]]; print('##',n,'rc',r[0],'LOGGED' if new else 'no row',new,'|',r[1][:260].replace('\n',' / '))
at('base',fire('MP573'))
at('redirect home',fire('MP573',url=W+'/'))
at('redirect other page',fire('MP573',url=W+'/other-product'))
at('soft 404 text',dict(markdown='Page not found. The page you asked for does not exist. '*30+TX('MP573'),metadata=dict(sourceURL=W+'/MP573',statusCode=200)))
at('statusCode "404 Not Found"',fire('MP573',statusCode='404 Not Found'))
at('metadata.error',fire('MP573',error='Not Found'))
at('metadata.pageStatusCode 404',fire('MP573')|{'metadata':dict(sourceURL=W+'/MP573',pageStatusCode=404)})
at('metadata.status 404',fire('MP573')|{'metadata':dict(sourceURL=W+'/MP573',status=404)})
at('top http.status 404',dict(url=W+'/MP573',markdown=TX('MP573'),http=dict(status=404)))
at('response.code 403',dict(url=W+'/MP573',content=TX('MP573'),response=dict(statusCode=403)))
at('blocked:true',dict(url=W+'/MP573',content=TX('MP573'),blocked=True))
at('warning cached',fire('MP573')|dict(warning='This is a cached copy from 2019'))
at('two JSON objects jsonl',json.dumps(fire('MP573'))+'\n'+json.dumps(fire('TS500')))
at('summary field as text',dict(url=W+'/MP573',summary=TX('MP573')))
at('LLM answer content',dict(url=W+'/MP573',content=TX('MP573'),answer='x',model='gpt'))
at('extract w/o url + url named',dict(content=TX('MP573')),W+'/MP573')
at('search result w/ text field',dict(results=[dict(url=W+'/MP573',title='t',text=TX('MP573'),snippet='x',position=1)]))
at('text file with other url named',TX('MP573'),W+'/invented',f='c.txt')
os.makedirs('fold',exist_ok=True); put('fold/readme.txt',TX('MP573')); k=len(rows()); r=run('sources','attach','web',W+'/',"fold",*Q('MP573')); print('## folder invents URL rc',r[0],[x[2] for x in rows()[k:]],r[1][:200])
at('two pages, quote of one',dict(results=[dict(url=W+'/A',text=TX('MP573')),dict(url=W+'/MP573',text=TX('MP574').replace('MP574 ','MP574 '))]))
at('same page twice',dict(results=[dict(url=W+'/MP573',text=TX('MP573')),dict(url=W+'/MP573',text=TX('MP573'))]))
at('query differs',dict(url=W+'/i.php?topic=1',content=TX('MP573')),W+'/i.php?topic=2')
at('path tricks file','x',W+'/MP573',f='../'+os.path.basename(T)+'/c2.txt')
print('AUDIT',run('sources','audit')[1][-600:])
