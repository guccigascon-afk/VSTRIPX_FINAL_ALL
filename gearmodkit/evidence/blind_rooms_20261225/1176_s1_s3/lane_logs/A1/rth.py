import json
for n in ('2n3903','tip31'):
    d=json.load(open(f'/home/claude/lanes/log_A1/real/onsemi_{n}.json')); print(d['metadata']['sourceURL'],d['metadata']['statusCode'])
    for l in d['markdown'].splitlines():
        if 'Ambient' in l or 'Rev' in l[:60] or 'TO-92' in l and 'CASE' in l or 'TO-220' in l[:80]: print('  ',l[:260])
