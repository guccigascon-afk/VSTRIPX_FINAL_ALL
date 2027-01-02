import re,subprocess,os,json,html
from concurrent.futures import ThreadPoolExecutor
B='https://www.soundskulptor.com/forum/index.php'
OUT='/tmp/ss_raw/forum'; os.makedirs(OUT,exist_ok=True)
def get(u):
    for _ in range(3):
        p=subprocess.run(['curl','-s','-m','60','-A','Mozilla/5.0',u],capture_output=True)
        if p.stdout: return p.stdout.decode('utf8','replace')
    return ''
boards=[2,3,4,5,6,7,10,11,12,13,14,15,16,17,19,21,22,23,24,25,26,27,28,29,30]
topics={}
def board(b):
    n=0; res={}
    while n<2000:
        h=get(f'{B}?board={b}.{n}')
        t=set(re.findall(r'topic=(\d+)\.0"',h))
        new=t-set(res)
        for x in t: res[x]=b
        if not new or n>=1000: break
        n+=50
    return res
with ThreadPoolExecutor(4) as ex:
    for r in ex.map(board,boards): topics.update(r)
print(len(topics),'topics')
def top(t):
    h=get(f'{B}?topic={t}.0;all')
    with open(f'{OUT}/t{t}.html','w',encoding='utf-8') as f:
        f.write(h)
    return t,len(h)
with ThreadPoolExecutor(4) as ex: sz=list(ex.map(top,sorted(topics,key=int)))
with open(OUT+'/topics.json','w',encoding='utf-8') as f:
    json.dump(topics,f)
print('done',sum(1 for _,l in sz if l<2000),'tiny')
