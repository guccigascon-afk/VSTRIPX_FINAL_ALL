#!/usr/bin/env python3
"""Second reading of the TS500 drawing, by machine, without looking at the first netlist: wires are the vector lines of the PDF (ss_ts500_sch04), a net = lines
that touch end to end or end on a line (dot or T); crossings without an end are not joined. R (zigzag), C (two plates), op-amp (triangle, + and - text, pin numbers) and
DG412 (box, pin numbers) are found from their shapes and the nearest label. MANUAL = the symbols with no fixed shape, given by position on the sheet.
usage: read2.py <schematic.pdf> <values.csv = BOM.csv> <out.net>"""
import sys, re, csv, math, collections
import pdfplumber
DBG = len(sys.argv) > 4
pdf = pdfplumber.open(sys.argv[1]); T = 1.0
val = {}
val_bp = {}
for r in csv.DictReader(open(sys.argv[2])):
    for x in r['refs'].split(): val[x] = (r['value_effective'] or r['value_as_printed']); val_bp[x] = 'Bipolar' in (r['description'] or '')
SKIP = set('R45 R46 R47 R48 R49 C55 U14 U11b U12b D4 D5 R50 R51 D6 D7 C60 C61'.split()) | {f'C{i}' for i in [*range(9,19), *range(42,54), *range(56,60)]}
parent = {}
def find(a):
    parent.setdefault(a, a)
    while parent[a] != a: parent[a] = parent[parent[a]]; a = parent[a]
    return a
def join(a, b): parent[find(a)] = find(b)
near = lambda a, b, t=T: abs(a[0]-b[0]) <= t and abs(a[1]-b[1]) <= t
class Sheet:
    def __init__(s, n):
        p = pdf.pages[n]; s.n = n; s.seg = []; s.rz = []; s.tri = []; s.box = []; s.pl = []
        for l in p.lines:
            a, b = (l['x0'], l['top']), (l['x1'], l['bottom']); pts = l.get('pts') or [a, b]; a, b = pts[0], pts[-1]
            if min(abs(a[0]-b[0]), abs(a[1]-b[1])) < .3 and max(abs(a[0]-b[0]), abs(a[1]-b[1])) > .4: s.seg.append((a, b))
        for c in p.curves:
            q = c['pts']; w, h = c['width'], c['height']; big, small = max(w, h), min(w, h)
            if len(q) == 7 and 14 <= big <= 14.8 and 5 <= small <= 6.2: s.rz.append((q[0], q[-1]))
            elif len(q) == 3 and 28 < w < 29.5 and 28 < h < 29.5 and c['fill']: s.tri.append((c['x0'], c['top'], c['x1'], c['bottom']))
            elif any(k[0] == 'c' for k in c.get('path') or []): continue      # an arc: coil, circle
            elif len(q) == 5 and near(q[0], q[-1], .3):
                if 27 < w < 30 and 20 < h < 23 or 20 < w < 23 and 27 < h < 30: s.box.append((c['x0'], c['top'], c['x1'], c['bottom']))
            elif 3 <= len(q) <= 8 and not c['fill'] and all(min(abs(q[i][0]-q[i+1][0]), abs(q[i][1]-q[i+1][1])) < .3 for i in range(len(q)-1)):
                s.seg += [(q[i], q[i+1]) for i in range(len(q)-1)]
        for r in p.rects:
            w, h = r['width'], r['height']
            if 27 < w < 30 and 20 < h < 23 or 20 < w < 23 and 27 < h < 30: s.box.append((r['x0'], r['top'], r['x1'], r['bottom']))
            elif 6.9 <= max(w, h) <= 7.3 and 1.1 < min(w, h) < 1.4: s.pl.append(((r['x0']+r['x1'])/2, (r['top']+r['bottom'])/2, w > h))
        s.w = [(x['text'], (x['x0']+x['x1'])/2, (x['top']+x['bottom'])/2) for x in p.extract_words(x_tolerance=2, y_tolerance=2)]
        # a line drawn across both plates of a capacitor (C33, C34 in every revision) would short it: cut it at the plates and say so
        for x, y, h in s.pl:
            for x2, y2, h2 in s.pl:
                if h or h2 or abs(y-y2) > .6 or not 2.4 < x2-x < 3.4: continue
                for (a, b) in list(s.seg):
                    if abs(a[1]-b[1]) < .3 and abs(a[1]-y) < .6 and min(a[0], b[0]) < x-1 and max(a[0], b[0]) > x2+1:
                        s.seg.remove((a, b)); s.seg += [((min(a[0], b[0]), a[1]), (x-.6, a[1])), ((x2+.6, a[1]), (max(a[0], b[0]), a[1]))]; print(f'CUT sheet {n+1}: a line runs through the capacitor at {x*170/72:.0f},{y*170/72:.0f}')
        for i, (a, b) in enumerate(s.seg): find((n, i))
        for i, (a, b) in enumerate(s.seg):
            for j, (c, d) in enumerate(s.seg):
                if i != j and any(s.on(e, c, d) for e in (a, b)): join((n, i), (n, j))
    def on(s, p, a, b, t=.6):
        return min(a[0], b[0])-t <= p[0] <= max(a[0], b[0])+t and min(a[1], b[1])-t <= p[1] <= max(a[1], b[1])+t
    def net(s, p, what, t=.6):
        for tt in (t, 1.5, 3.0):
            hit = [i for i, (a, b) in enumerate(s.seg) if s.on(p, a, b, tt)]
            if hit:
                k = {find((s.n, i)) for i in hit}
                if len(k) > 1 and tt > t: print(f'WARN {what}: {len(k)} nets within {tt}')
                return find((s.n, hit[0]))
        k = (s.n, what); find(k); return k            # a pin that ends on another pin
    def label(s, x, y, rx, lim=40):
        c = sorted((math.hypot(tx-x, ty-y), t) for t, tx, ty in s.w if re.fullmatch(rx, t)); return c[0][1] if c and c[0][0] < lim else None
S = [Sheet(i) for i in range(3)]
parts = collections.OrderedDict(); used = {}
def put(ref, typ, v, **pins): parts.setdefault(ref, [typ, v, {}])[2].update(pins)
def assign(cands, labs):      # label <-> symbol, globally nearest first
    out = {}; pairs = sorted((math.hypot(c[0]-l[1], c[1]-l[2]), i, j) for i, c in enumerate(cands) for j, l in enumerate(labs)); a, b = set(), set()
    for d, i, j in pairs:
        if i in a or j in b or d > 60: continue
        a.add(i); b.add(j); out[i] = labs[j][0]
    return out
PZ = {0: ['P1'], 1: ['P2'], 2: []}
for s in S:
    labs = [x for x in s.w if re.fullmatch(r'R\d+', x[0]) or x[0] in PZ[s.n]]
    nm = assign([((a[0]+b[0])/2, (a[1]+b[1])/2) for a, b in s.rz], labs)
    for i, (a, b) in enumerate(s.rz):
        r = nm.get(i)
        if r is None: print('unnamed zigzag', s.n, a); continue
        used[r] = (s, a, b)
        if r[0] == 'R': put(r, 'R', val[r], **{'1': s.net(a, r+'.1'), '2': s.net(b, r+'.2')})
    P = []; pl = sorted(set((round(x, 0), round(y, 0), h) for x, y, h in s.pl)); done = set()
    pl = []
    for x, y, h in s.pl:
        if not any(abs(x-a) < .5 and abs(y-b) < .5 for a, b, _ in pl): pl.append((x, y, h))
    for i, (x, y, h) in enumerate(pl):
        for x2, y2, h2 in pl[i+1:]:
            if h and h2 and abs(x-x2) < .6 and 2.4 < abs(y-y2) < 3.4: P.append((x, (y+y2)/2, 1))
            if not h and not h2 and abs(y-y2) < .6 and 2.4 < abs(x-x2) < 3.4: P.append(((x+x2)/2, y, 0))
    nm = assign(P, [x for x in s.w if re.fullmatch(r'C\d+', x[0])])
    for i, (x, y, v) in enumerate(P):
        r = nm.get(i)
        if r is None: print('unnamed cap', s.n, x, y); continue
        a, b = ((x, y-2.1), (x, y+2.1)) if v else ((x-2.1, y), (x+2.1, y)); used[r] = (s, a, b)
        put(r, 'C_BP' if val_bp.get(r) else 'C', val[r], **{'1': s.net(a, r+'.1'), '2': s.net(b, r+'.2')})
    for x0, y0, x1, y1 in s.tri:
        r = s.label((x0+x1)/2, (y0+y1)/2, r'U\d+[ab]', 12); ym = (y0+y1)/2; plus = [t for t in s.w if t[0] == '+' and x0-2 < t[1] < x0+10 and y0 < t[2] < y1][0]
        sg = -1 if plus[2] < ym else 1; ip, im = (x0, ym+sg*7.2), (x0, ym-sg*7.2); num = lambda p, dx: next((t for d, t in sorted((math.hypot(tx-p[0]-dx, ty-p[1]+4), t) for t, tx, ty in s.w if re.fullmatch(r'[1-8]', t)) if d < 7), None)
        if r in SKIP: continue
        n = {'+': num(ip, -5), '-': num(im, -5), 'o': num((x1, ym), 5)}; std = {'b': {'+': '5', '-': '6', 'o': '7'}, 'a': {'+': '3', '-': '2', 'o': '1'}}[r[-1]]
        if any(n[k] and n[k] != std[k] for k in n): print('WARN', r, 'pin numbers', n)
        put(r[:-1], 'OPA2134', val[r[:-1]], **{std['+']: s.net(ip, r+'+'), std['-']: s.net(im, r+'-'), std['o']: s.net((x1, ym), r+'o'), '4': 'V-', '8': 'V+'})
    for x0, y0, x1, y1 in s.box:
        r = s.label((x0+x1)/2, (y0+y1)/2, r'U[678][abcd]', 34)
        CH = {'a': (2, 3, 1), 'b': (14, 15, 16), 'c': (10, 11, 9), 'd': (6, 7, 8)}[r[-1]]
        ends = []
        for i, (a, b) in enumerate(s.seg):
            for e in (a, b):
                if (min(abs(e[0]-x0), abs(e[0]-x1)) < .6 and y0-.5 < e[1] < y1+.5) or (min(abs(e[1]-y0), abs(e[1]-y1)) < .6 and x0-.5 < e[0] < x1+.5):
                    o = b if e is a else a
                    if not (x0-.5 < o[0] < x1+.5 and y0-.5 < o[1] < y1+.5): ends.append((e, (s.n, i)))
        got = {}
        for e, k in ends:
            d = sorted((math.hypot(tx-e[0], ty-e[1]), t) for t, tx, ty in s.w if t in {str(c) for c in CH})
            if d: got.setdefault(d[0][1], find(k))
        if set(got) != {str(c) for c in CH}: print('WARN', r, 'pins found', sorted(got), 'of', CH, (x0, y0))
        put(r[:-1], 'DG412', 'DG412', **got)
px = lambda x, y: (x*72/170, y*72/170)       # positions below are read on a 170 dpi print of the sheet
def M(n, x, y, what=''): return S[n].net(px(x, y), what or f'{n}:{x},{y}', 1.5)
# --- MANUAL: symbols with no fixed shape, position of each pin on the sheet
put('T1', 'XFMR', '1:1', P1_TOP=M(0,480,289), P1_BOTTOM=M(0,480,408), S1_TOP=M(0,545,289), S1_BOTTOM=M(0,544,425))
s, a, b = used['P1']; l, r_ = sorted((a, b)); put('P1', 'POT', '10kB', HI=s.net(l, 'P1.HI'), LO=s.net(r_, 'P1.LO'), W=M(0,1054,200))     # "+" is printed at the left end
s, a, b = used['P2']; t_, b_ = sorted((a, b), key=lambda p: p[1]); put('P2', 'POT', '10kA', HI=s.net(t_, 'P2.HI'), LO=s.net(b_, 'P2.LO'), W=M(1,700,1104))
put('SW2a', 'SWITCH', 'DPDT', C=M(0,1490,255), HI=M(0,1410,238)); put('SW1a', 'SWITCH', 'DPDT', C=M(0,405,713), LO=M(0,310,730)); put('SW1b', 'SWITCH', 'DPDT', C=M(0,357,940), HI=M(0,265,883))
put('SW2b', 'SWITCH', 'DPDT', C=M(2,290,204), HI=M(2,190,187), LO=M(2,190,221))
put('D1', 'ZENER', 'Z2V4', A=M(0,154,810), K=M(0,154,855)); put('D2', 'ZENER', 'Z2V4', K=M(0,154,862), A=M(0,154,900)); put('D3', 'D', '1N914', K=M(0,154,930), A=M(0,154,990))
put('HD1', 'HEAD_COIL', 'UNMARKED', **{'1': M(0,1223,740), '2': M(0,1223,825)})
put('Q1', 'NPN', '2N6488', B=M(2,600,221), C=M(2,646,175), E=M(2,646,252)); put('U13', 'REG_ADJ', 'LM1086', IN=M(2,655,408), OUT=M(2,750,408), ADJ=M(2,697,480))
put('T2', 'XFMR', '1:1', P1_TOP=M(2,900,255), P1_BOTTOM=M(2,900,306), P2_TOP=M(2,900,323), P2_BOTTOM=M(2,900,374), S1_TOP=M(2,1010,255), S1_BOTTOM=M(2,1000,306), S2_TOP=M(2,1000,323), S2_BOTTOM=M(2,1010,374))
put('SW3b', 'SWITCH', 'DPDT', C=M(2,1270,713), HI=M(2,1180,696)); put('SW3a', 'SWITCH', 'DPDT', C=M(2,1300,883), LO=M(2,1180,900))
put('SW4a', 'SWITCH', 'DPDT', C=M(2,1590,696), HI=M(2,1480,679)); put('SW4b', 'SWITCH', 'DPDT', C=M(2,1590,900), LO=M(2,1480,917))
put('D8', 'D', '1N914', K=M(2,1766,740), A=M(2,1766,795)); put('D9', 'D', '1N914', K=M(2,1817,940), A=M(2,1817,1030))
# --- ports and grounds: name of the arrow at that place
NAMED = collections.defaultdict(list)
for n, x, y, name in [(0,240,289,'IN_P'),(0,240,408,'IN_N'),(0,392,560,'GND'),(0,670,408,'BYP'),(0,1820,272,'A'),(0,135,696,'A'),(0,1360,713,'B'),(0,1392,205,'TP1'),(0,1020,800,'TP2'),(0,816,535,'VU2'),
 (1,110,272,'B'),(1,392,130,'TP3'),(1,1359,130,'TP4'),(1,1868,136,'TP5'),(1,1890,204,'C'),(1,170,1087,'C'),(1,740,1104,'D'),(1,720,289,'HBE'),(1,480,425,'HB2'),(1,480,510,'HB1'),(1,480,832,'HB1'),(1,480,917,'HB2'),(1,1040,425,'HB2'),(1,1040,510,'HB1'),(1,1040,832,'HB1'),(1,1040,917,'HB2'),(1,1500,425,'LP1'),(1,1640,425,'LP2'),
 (2,175,187,'D'),(2,180,221,'BYP'),(2,358,165,'TP6'),(2,816,320,'TP7'),(2,1070,255,'OUT_P'),(2,1070,374,'OUT_N'),(2,1060,459,'BUS'),(2,1310,713,'HBE'),(2,1840,696,'HB1'),(2,1840,815,'LP1'),(2,1840,900,'HB2'),(2,1860,1070,'LP2')]:
    NAMED[name].append(M(n, x, y))
for n in range(3):       # supply arrows and ground triangles: found from their text / shape
    for t, x, y in S[n].w:
        if t in ('V+', 'V-'):
            for i, (a, b) in enumerate(S[n].seg):
                pass
    diag = [(l['x0'], l['top'], l['x1'], l['bottom']) for l in pdf.pages[n].lines if 4.5 < l['width'] < 6.2 and 4.5 < l['height'] < 6.2]
    for i, (a, b) in enumerate(S[n].seg):
        if abs(a[1]-b[1]) < .3 and 10 < abs(a[0]-b[0]) < 11.6:
            x0, x1, y = min(a[0], b[0]), max(a[0], b[0]), a[1]; mid = (x0+x1)/2
            if any(abs(d[1]-y) < .6 and abs(d[0]-x0) < .8 for d in diag) and any(abs(d[1]-y) < .6 and abs(d[2]-x1) < .8 for d in diag): NAMED['0V'].append(find((n, i)))
for n, x, y, name in [(2,1156,740,'V-'),(2,1156,860,'V+'),(2,1461,720,'V-'),(2,1461,890,'V+'),(2,1291,600,'V+'),(2,1766,560,'V+'),(2,1716,770,'V-'),(2,1766,1020,'V-'),(2,1342,1190,'V-'),(2,646,150,'V+'),(2,765,530,'V-')]:
    NAMED[name].append(M(n, x, y))
for name, ks in NAMED.items():
    for k in ks[1:]: join(k, ks[0])
nm = {}
for name, ks in NAMED.items():
    k = find(ks[0])
    if k in nm: print(f'NOTE {name} is the same net as {nm[k]}')
    nm.setdefault(k, name)
cnt = itertools = 0; auto = {}
def name(k):
    if isinstance(k, str): return k
    k = find(k)
    if k in nm: return nm[k]
    return auto.setdefault(k, f'W{len(auto)+1}')
# RN1, RN2: their resistors are plain zigzags on the drawing
rnz = {1: [], 2: []}
out = ['# second reading of ss_ts500_sch04, made by handscripts/read2.py from the vector lines of the PDF', '.section MAIN 1']
LOGIC = {'SW3a','SW3b','SW4a','SW4b','R52','R53','R54','R55','R56','R57','R58','R59','C62','C63','D8','D9'}
Sx = S[1]
for i, (a, b) in enumerate(Sx.rz):
    if used and any(u[0] is Sx and u[1] == a for u in used.values()): continue
    l, r = sorted((a, b)); rnz[1 if l[0] < 400 else 2].append((l[1], name(Sx.net(l, 'rn')), name(Sx.net(r, 'rnc'))))
rn_rows = {}
for k, z in rnz.items():
    z.sort(); com = {c for _, _, c in z}; print(f'RN{k}: {len(z)} resistors, common {com}')
    rn_rows[f'RN{k}'] = f'RN{k} BUSSED_RN 10M COM={com.pop()} ' + ' '.join(f'{j}={n_}' for j, (_, n_, _) in enumerate(z, 2))
rows = {'MAIN': [], 'LOGIC': []}
for ref, (typ, v, pins) in parts.items():
    if ref in SKIP: continue
    rows['LOGIC' if ref in LOGIC else 'MAIN'].append(f'{ref} {typ} {v} ' + ' '.join(f'{p}={name(k)}' for p, k in pins.items()) + ''.join(f' {p}=-' for p in ('HI', 'LO') if typ == 'SWITCH' and p not in pins))
ports = ' '.join(f'{p}={n_}' for p, n_ in (('1','GND'),('10','IN_P'),('8','IN_N'),('2','OUT_P'),('4','OUT_N'),('11','BUS'),('5','0V'),('13','0V'),('12','V+'),('14','V-')))
out += [f'J1 EDGE IO {ports}'] + rows['MAIN'] + list(rn_rows.values()) + [f'TP{i} TESTPOINT - 1={n_}' for i, n_ in enumerate(['TP1','TP2','TP3','TP4','TP5','TP6','TP7','V+','V-','0V'], 1)] + ['.section LOGIC 1'] + rows['LOGIC']
open(sys.argv[3], 'w').write('\n'.join(out) + '\n'); print(len(parts), 'parts;', {k: len(v) for k, v in rows.items()})
