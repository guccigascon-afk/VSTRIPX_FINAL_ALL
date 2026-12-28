import json,os,re,hashlib,shutil,glob,datetime,importlib.util
OUT='/home/claude/vstripx_final_all/gearmodkit/refs/soundskulptor'
os.makedirs(OUT+'/images',exist_ok=True)
D='2026-12-14'
s=importlib.util.spec_from_file_location('facts','/tmp/ss_tools/facts.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
# FACTS
H=['id','donor','area','parameter','value','conditions','grade','source_url','locator','note','status']
with open(OUT+'/FACTS.tsv','w',encoding='utf-8') as f:
    f.write('# SoundSkulptor donor facts. Every row = published number with original URL. status=UNVERIFIED until a human compares with netlist/measurement. grade: spec(manufacturer product page) > manual(skdocs PDF) > staff-forum(JPK/TechSupport post) > user-forum(builder post, sanity only). Fetched %s.\n'%D)
    f.write('\t'.join(H)+'\n')
    for i,r in enumerate(m.R,1):
        f.write('\t'.join(['SS%03d'%i]+[x.replace('\t',' ').replace('\n',' ') for x in r]+['UNVERIFIED'])+'\n')
# SPECS
with open('/tmp/ss_raw/specs.tsv',encoding='utf-8') as inf:
    rows=[l.rstrip('\n').split('\t') for l in inf if l.strip()]
def purl(fn):
    a,b=fn[:-5].split('__',1); return 'https://www.soundskulptor.com/en/%s/%s.html'%(a,b)
with open(OUT+'/SPECS.tsv','w',encoding='utf-8') as f:
    f.write('# Manufacturer "Specs" tab of each product page (grade=spec). Fetched %s. Cells copied as published (short numeric table).\n'%D)
    f.write('page_url\tmeasure\tconditions\tvalue\n')
    for r in rows:
        if r[1]=='NO_SPECS_TAB' or r[1]=='Measure': continue
        c=(r[1:]+['','',''])[:3]
        f.write('\t'.join([purl(r[0])]+c)+'\n')
# URLS: products, docs, forum topics
with open(OUT+'/URLS.tsv','w',encoding='utf-8') as f:
    f.write('# kind\tdonor\turl\tsha256_of_fetched_bytes\tbytes\tfetched\n')
    for fn in sorted(glob.glob('/tmp/ss_raw/prod/*.html')):
        with open(fn,'rb') as inf:
            b=inf.read()
        f.write('product\t-\t%s\t%s\t%d\t%s\n'%(purl(os.path.basename(fn)),hashlib.sha256(b).hexdigest(),len(b),D))
    with open('/tmp/ss_raw/docs_index.tsv',encoding='utf-8') as inf:
        for l in inf:
            r=l.rstrip('\n').split('\t'); 
            if r[5]!='True': f.write('doc-MISSING\t%s\t%s\t\t0\t%s\n'%(r[0].split('/')[1].split('-')[0],r[1],D)); continue
            f.write('doc\t%s\t%s\t%s\t%s\t%s\n'%(os.path.basename(r[0]).split('-')[0],r[1],r[4],r[3],D))
    with open('/tmp/ss_raw/forum/topics.json',encoding='utf-8') as inf:
        topics=json.load(inf)
    with open('/tmp/ss_raw/forum/posts.json',encoding='utf-8') as inf:
        P=json.load(inf)
    BN={}; first={}; cnt={}
    for p in P:
        BN[p['topic']]=p['board']; first.setdefault(p['topic'],p); cnt[p['topic']]=cnt.get(p['topic'],0)+1
    for t in sorted(first,key=int):
        with open('/tmp/ss_raw/forum/t%d.html'%t,'rb') as inf:
            h=inf.read()
        f.write('forum-topic\t%s\thttps://www.soundskulptor.com/forum/index.php?topic=%d.0;all\t%s\t%d\t%s\n'%(BN[t],t,hashlib.sha256(h).hexdigest(),len(h),D))
with open(OUT+'/FORUM_TOPICS.tsv','w',encoding='utf-8') as f:
    f.write('# topic_id\tboard\tposts\tfirst_date\tstaff_posts\ttitle\n')
    for t in sorted(first,key=int):
        L=[p for p in P if p['topic']==t]
        f.write('%d\t%s\t%d\t%s\t%d\t%s\n'%(t,BN[t],len(L),L[0]['date'],sum(1 for p in L if p['author']=='JPK'),first[t]['subject'].replace('\t',' ')))
# IMAGES
with open('/tmp/ss_raw/att_index.tsv',encoding='utf-8') as inf:
    atts=[l.rstrip('\n').split('\t') for l in inf]
seen=set(); n=0
with open(OUT+'/IMAGES.tsv','w',encoding='utf-8') as f:
    f.write('# file\tdonor\tsource_post\tsource_url\tsha256\tbytes\tnote\n')
    for r in atts:
        board,t,msg,au,url,code,size,kind,sha=r
        if kind in('other','pdf') or sha in seen: continue
        seen.add(sha); n+=1
        src='/tmp/ss_raw/img/att_t%s_a%s.%s'%(t,re.search(r'attach=(\d+)',url).group(1),kind)
        name='%s_t%s_a%s.%s'%(board.lower(),t,re.search(r'attach=(\d+)',url).group(1),kind)
        shutil.copy(src,OUT+'/images/'+name)
        f.write('images/%s\t%s\tt%s m%s (%s)\t%s\t%s\t%s\tforum attachment (guest download ok)\n'%(name,board,t,msg,au,url,sha,size))
print('facts',len(m.R),'images',n)
