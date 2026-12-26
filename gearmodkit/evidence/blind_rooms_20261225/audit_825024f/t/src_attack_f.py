import sys,os,subprocess,tempfile,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
G=os.path.abspath(sys.argv[1]); FILL='generic text about nothing in particular that goes on. '*200
page=lambda x='':f'<html><body><p>{x}{FILL}</p></body></html>'.encode()
R={} # path->(code,headers,body)
def ok(p,b=None,ct='text/html'): R[p]=(200,{'Content-Type':ct} if ct else {},b if b is not None else page())
def mv(p,to): R[p]=(302,{'Location':to},b'')
class H(BaseHTTPRequestHandler):
    def log_message(s,*a):pass
    def do_GET(s):
        r=R.get(s.path) or R.get(s.path.split('?')[0])
        if not r: s.send_response(404); s.end_headers(); return
        s.send_response(r[0]); [s.send_header(k,v) for k,v in r[1].items()]; s.end_headers(); s.wfile.write(r[2])
srv=ThreadingHTTPServer(('127.0.0.1',18431),H); port=srv.server_address[1]; threading.Thread(target=srv.serve_forever,daemon=True).start()
B=f'http://127.0.0.1:{port}'
env=dict(os.environ,GMK_WAYBACK=B+'/web/2/',NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost')
for k in ('HTTP_PROXY','HTTPS_PROXY','http_proxy','https_proxy'): env.pop(k,None)
def case(name,path,*extra):
    t='/home/claude/scratchV/fix_t'; subprocess.run(['rm','-rf',t]); os.makedirs(t); P=t+'/p'; os.makedirs(P+'/sources'); open(P+'/DECISIONS.md','w').write('# Testgear 0.1\n')
    r=subprocess.run([sys.executable,'-I',G,'sources','fetch','web',(path if path.startswith('http') else B+path),*extra,'--root',P],capture_output=True,text=True,env=env,timeout=120)
    f=P+'/sources/search_log.tsv'; rows=[l.split('\t') for l in open(f) if l.strip() and l[0]!='#'] if os.path.isfile(f) else []
    print(f'## {name}: rc={r.returncode} log={[(x[3],x[7],x[2].replace(B,"B")) for x in rows]}\n   ', ' / '.join((r.stdout+r.stderr).replace(B,'B').strip().splitlines()[-3:])[:420])
    subprocess.run(['rm','-rf',t])
ok('/other'); ok('/other/'); ok('/plain')
case('control plain','/plain')
mv('/zxa1','/other'); case('direct redirect, no archive','/zxa1')
mv('/zxa2','/other'); u=B+'/zxa2'; mv('/web/2/'+u,'/web/20200101/'+u); mv('/web/20200101/'+u,'/web/20200102/'+B+'/other'); ok('/web/20200102/'+B+'/other'); case('ARCHIVED REDIRECT (wayback replays the 302)','/zxa2')
mv('/zxa3','/other'); u=B+'/zxa3'; mv('/web/2/'+u,'/web/20200101/'+u); ok('/web/20200101/'+u); case('wayback holds the asked page','/zxa3')
u=B+'/zxa4'; mv('/web/2/'+u,'/web/20200101/'+u); mv('/web/20200101/'+u,'/web/20200102/'+B+'/other'); case('page dead (404), archived redirect','/zxa4')
mv('/zxb','/other.txt'); ok('/other.txt',(FILL).encode(),'text/plain'); case('redirect to text/plain page','/zxb')
mv('/zxc','/noct'); ok('/noct',page(),None); case('redirect to html without Content-Type','/zxc')
pdf=open('/home/claude/scratchV/t/o.pdf','rb').read() if os.path.isfile('/home/claude/scratchV/t/o.pdf') else b'%PDF-1.4'
mv('/zxd.pdf','/new/zxd.pdf'); ok('/new/zxd.pdf',pdf,'application/pdf'); case('PDF moved, same name','/zxd.pdf')
mv('/zxe.pdf','/catalog.pdf'); ok('/catalog.pdf',pdf,'application/pdf'); case('PDF redirect to ANOTHER pdf','/zxe.pdf')
mv('/big2','/big2/'); ok('/big2/'); case('trailing slash','/big2')
mv('/Topic','/topic'); ok('/topic'); case('path case','/Topic')
mv('/zxf','/en/zxf'); ok('/en/zxf'); case('language prefix added','/zxf')
mv('/en/zxg','/zxg'); ok('/zxg'); case('language prefix removed','/en/zxg')
R['/zxh']=(302,{'Location':'/zxh?PHPSESSID=abc'},b''); R['/zxh?PHPSESSID=abc']=(200,{'Content-Type':'text/html'},page()); case('session id PHPSESSID','/zxh')
for sid in ('sid=abc123','s=0f3a','utm_source=x'):
    q='/zxi'+sid[:2]; R[q]=(302,{'Location':q+'?'+sid},b''); R[q+'?'+sid]=(200,{'Content-Type':'text/html'},page()); case('session id '+sid,q)
mv('/zxj',f'http://localhost:{port}/zxj'); 
R['/zxk']=(200,{'Content-Type':'text/html'},b'<html><head><meta http-equiv="refresh" content="0;url=/other"></head><body>moved</body></html>'); case('meta refresh short','/zxk')
R['/zxl']=(200,{'Content-Type':'text/html'},page('moved').replace(b'<html>',b'<html><head><meta http-equiv="refresh" content="0;url=/other"></head>')); case('meta refresh long body','/zxl')
mv('/zxm','http://[bad'); case('malformed Location','/zxm')
mv('/zxn','ftp://x/y'); case('ftp Location','/zxn')
mv('/zxo','/a%ZZ%FF b'); ok('/a%ZZ%FF%20b'); case('odd percent Location','/zxo')
mv('/zxp','/zxp?x=1#frag'); 
R['/zxp']=(302,{'Location':'/zxp?x=1'},b''); R['/zxp?x=1']=(200,{'Content-Type':'text/html'},page()); case('query added','/zxp')
case('uppercase scheme','HTTP://127.0.0.1:%d/plain'%port)
case('no scheme','127.0.0.1/plain') if False else None
mv('/zxq','/index.php/zxq/'); mv('/index.php/zxq/','/zxq2'); 
mv('/loop','/loop'); case('redirect loop','/loop')
case('ask new URL named in message','/other')
