exec(open('/home/claude/scratchR/src1.py').read().split("# 1 refetch")[0])
# sources fetch following a redirect
class R(H):
    def do_GET(s):
        if s.path.startswith('/patent'): s.send_response(302); s.send_header('Location','/home'); s.end_headers(); return
        s.send_response(200); s.send_header('Content-Type','text/html'); s.end_headers(); s.wfile.write(('<html><body>'+'<p>Welcome to our site, news and shop.</p>\n'*300+'</body></html>').encode())
s2=HTTPServer(('127.0.0.1',0),R); threading.Thread(target=s2.serve_forever,daemon=True).start(); v=f'http://127.0.0.1:{s2.server_address[1]}/patent/US123zx'
r=run('sources','fetch','patent',v); print('FETCH 302 ->/home:',re.sub(r':\d{5}',':PORT',str(r))[:400]); print([ (re.sub(r':\d{5}',':PORT',x[2]),x[3],x[7]) for x in rows()][-1]); print('home' in open('p/'+rows()[-1][5]).read().split('# ---')[0], re.sub(r':\d{5}',':PORT',open('p/'+rows()[-1][5]).read()[:420]))

