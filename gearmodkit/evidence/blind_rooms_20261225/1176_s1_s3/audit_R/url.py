exec(open('/home/claude/scratchR/n2_src1.py').read().split("# 1 refetch")[0])
TX='The MP573 preamp gives 65 dB of gain, as the maker prints it. '+'Nothing else of interest stands in this paragraph. '*100
def f(n,a,b,want,lang=None,u=None,**x):
    n0=open('p/sources/search_log.tsv').read(); md=dict(sourceURL=a,url=b,statusCode=200)|({'language':lang} if lang else {}); put('c.json',json.dumps(dict(markdown=TX,metadata=md)|x)); r=run('sources','attach','web',*([u] if u else []),'c.json','--quote','The MP573 preamp gives 65 dB of gain'); got='LOG' if r[0]==0 else 'REFUSE'
    print('ok  ' if got==want else 'BAD ',f'{n:34s}',got,r[1][:230].replace('\n',' / '))
M='https://maker.example'
f('http->https','http://maker.example/a',M+'/a','LOG'); f('www',M+'/a','https://www.maker.example/a','LOG'); f('slash',M+'/a',M+'/a/','LOG'); f('host case','https://Maker.Example/a',M+'/a','LOG'); f('fragment',M+'/a#x',M+'/a','LOG')
f('lang prefix declared',M+'/a',M+'/en/a','LOG','en'); f('lang prefix en-US',M+'/a',M+'/en-us/a','LOG','en-US'); f('lang prefix, no language field',M+'/a',M+'/en/a','LOG'); f('lang declared other (fr page)',M+'/a',M+'/fr/a','LOG','fr'); f('en -> de page',M+'/en/a',M+'/de/a','REFUSE','de')
f('query order',M+'/i.php?a=1&b=2',M+'/i.php?b=2&a=1','LOG'); f('PHPSESSID',M+'/i.php?topic=1',M+'/i.php?PHPSESSID=ab&topic=1','LOG'); f('encoded',M+'/a%20b',M+'/a b','LOG'); f('port',M+':443/a',M+'/a','LOG'); f('utm added',M+'/a',M+'/a?utm_source=x','LOG'); f('index.html',M+'/',M+'/index.html','LOG'); f('.html dropped',M+'/a.html',M+'/a','LOG'); f('path case',M+'/A',M+'/a','LOG')
f('forum slug',M+'/index.php?topic=40529.0',M+'/threads/mp573.40529/','REFUSE'); f('.. with its own URL',M+'/index.php?topic=40529.0',M+'/threads/mp573.40529/','LOG',u=M+'/threads/mp573.40529/'); f('.. with the first URL',M+'/index.php?topic=40529.0',M+'/threads/mp573.40529/','REFUSE',u=M+'/index.php?topic=40529.0')
f('home by language',M+'/a',M+'/en','REFUSE','en'); f('home /',M+'/a',M+'/','REFUSE'); f('other topic',M+'/i.php?topic=1',M+'/i.php?topic=2','REFUSE'); f('subdomain m.',M+'/a','https://m.maker.example/a','LOG'); f('odd url field',M+'/a','http:/bad','REFUSE'); f('final_url at top',M+'/a',M+'/a','REFUSE',final_url='https://parked.example/')
f('final_url same; md.url other',M+'/a',M+'/z','REFUSE',final_url=M+'/a',url=M+'/a'); f('dict loadedUrl other',M+'/a',M+'/a','REFUSE',crawl=dict(loadedUrl='https://parked.example/')); f('a -> login -> a?',M+'/a',M+'/a','LOG',url=M+'/a')
f('it section, page in Italian',M+'/a',M+'/it/a','LOG','it'); f('status Active',M+'/a',M+'/a','LOG',status='completed')
# sources fetch following a redirect
class R(H):
    def do_GET(s):
        if s.path.startswith('/patent'): s.send_response(302); s.send_header('Location','/home'); s.end_headers(); return
        s.send_response(200); s.send_header('Content-Type','text/html'); s.end_headers(); s.wfile.write(('<html><body>'+'<p>Welcome to our site, news and shop.</p>\n'*300+'</body></html>').encode())
s2=HTTPServer(('127.0.0.1',0),R); threading.Thread(target=s2.serve_forever,daemon=True).start(); v=f'http://127.0.0.1:{s2.server_address[1]}/patent/US123zx'
r=run('sources','fetch','patent',v); print('FETCH 302 ->/home:',re.sub(r':\d{5}',':PORT',str(r))[:400]); print([ (re.sub(r':\d{5}',':PORT',x[2]),x[3],x[7]) for x in rows()][-1]); print('home' in open('p/'+rows()[-1][5]).read().split('# ---')[0], re.sub(r':\d{5}',':PORT',open('p/'+rows()[-1][5]).read()[:420]))
