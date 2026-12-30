exec(open('/home/claude/scratchV/t/src_attack_f.py').read().split("ok('/other'); ok('/other/')")[0])
X='http://dead.example/amp.html'
ok('/web/20150102030405/'+X); case('ASKED URL IS AN ARCHIVE PAGE (exact time stamp)','/web/20150102030405/'+X)
ok('/m1',page().replace(b'<html>',b'<html><head><meta content="0;url=/other" http-equiv="refresh"></head>')); case('meta refresh, content before http-equiv','/m1')
ok('/m2',page().replace(b'<html>',b'<html><head><noscript><meta http-equiv="refresh" content="0; url=/nojs"></noscript></head>')); case('noscript meta refresh, page has its text','/m2')
ok('/m3',page().replace(b'<html>',b'<html><head><meta http-equiv="refresh" content="900"></head>')); case('meta refresh of itself without url','/m3')
ok('/m4',page().replace(b'<html>',b'<html><head><meta http-equiv="refresh" content="900;URL=\'/m4\'"></head>')); case('meta refresh of itself with url','/m4')
ok('/m5?a=1&b=2',page().replace(b'<html>',b'<html><head><meta http-equiv="refresh" content="900;url=/m5?a=1&amp;b=2"></head>')); case('meta refresh of itself, &amp;','/m5?a=1&b=2')
ok('/m6',page().replace(b'<html>',b'<html><head><!-- <meta http-equiv="refresh" content="0;url=/other"> --></head>')); case('meta refresh in a comment','/m6')
ok('/m7',page()); R['/m7'][1]['Refresh']='0; url=/other'; case('HTTP Refresh header','/m7')
ok('/m8',page().replace(b'<html>',b'<html><head><script>location.replace("/other")</script></head>')); case('JS location, long body','/m8')
ok('/m9',page().replace(b'<html>',b'<html><head><meta http-equiv="refresh" content="0;url=http://[bad"></head>')); case('meta refresh to a malformed URL','/m9')
mv('/n1','/other'); ok('/other'); ok('/web/2/'+B+'/n1'); case('moved, archive holds the asked page','/n1')
mv('/n2','/n2?sid=1'); 
