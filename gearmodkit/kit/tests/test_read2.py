#!/usr/bin/env python3
"""`s1_check.py read2`: second reading of a schematic from the vector lines of its PDF. Usage: test_read2.py <gmk.py>. The PDF is drawn here, byte by byte.
Page 1: R1 zigzag, R2 upright, C1, op-amp U1a with numbered pins, D1, Q1, ground signs, names; page 2: R3 as a box, joined to page 1 by the name OUT only.
Controls that must not pass: a scan; crossings (no dot = not joined, also when drawn in four pieces; dot = joined; no dot on the whole page = FAIL); two pin numbers exchanged; a pin without a number; a line through a capacitor;
a shape the tool does not know; a symbol without a ref; a ref that is not drawn; an eye row that gives a net name in place of a place. With netgen-lvs here, `s1_check.py lvs` says the same."""
import math, os, re, shutil, subprocess, sys, tempfile
T = os.path.dirname(os.path.abspath(sys.argv[1])); TOOL = os.path.join(T, 'extra', 's1_check.py'); fails = []; t = tempfile.mkdtemp(prefix='gmk_sch_')
def chk(n, ok, why=''):
    print(('  ok   ' if ok else '  FAIL ') + n + ('' if ok else f' :: {str(why)[-900:]}'))
    if not ok: fails.append(n)
def run(tool, *a, no_pdf=0):
    first = ['-c', 'import runpy, sys; sys.modules["pdfplumber"] = None; sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name="__main__")'] if no_pdf else []
    r = subprocess.run([sys.executable, '-X', 'utf8', '-I', *first, tool, *a], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=t, timeout=120); return r.returncode, r.stdout + r.stderr
def pdf(name, pages):
    obj = ['<< /Type /Catalog /Pages 2 0 R >>', None, '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>', '<< /Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8 /Length 1 >>\nstream\n0\nendstream']; kids = []
    for c in pages:
        kids.append(len(obj) + 1); obj += [f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 400] /Contents {len(obj) + 2} 0 R /Resources << /Font << /F 3 0 R >> /XObject << /I 4 0 R >> >> >>', f'<< /Length {len(c)} >>\nstream\n{c}\nendstream']
    obj[1] = f'<< /Type /Pages /Count {len(kids)} /Kids [{" ".join(f"{k} 0 R" for k in kids)}] >>'; b, at = b'%PDF-1.4\n', []
    for i, o in enumerate(obj): at.append(len(b)); b += f'{i + 1} 0 obj\n{o}\nendobj\n'.encode('latin-1')
    x = len(b); b += f'xref\n0 {len(obj) + 1}\n0000000000 65535 f \n'.encode() + b''.join(b'%010d 00000 n \n' % a for a in at) + f'trailer\n<< /Size {len(obj) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n'.encode()
    open(os.path.join(t, name), 'wb').write(b)

# drawing: points from the top left corner, 7 pt letters
P = lambda x, y: f'{x:.2f} {400 - y:.2f}'
def path(pts, end): return P(*pts[0]) + ' m ' + ' '.join(P(*p) + ' l' for p in pts[1:]) + f' {end}\n'
wire = lambda *pts: path(pts, 'S')
def ring(x, y, r, end):
    k = .5523 * r; return f'{P(x - r, y)} m {P(x - r, y - k)} {P(x - k, y - r)} {P(x, y - r)} c {P(x + k, y - r)} {P(x + r, y - k)} {P(x + r, y)} c {P(x + r, y + k)} {P(x + k, y + r)} {P(x, y + r)} c {P(x - k, y + r)} {P(x - r, y + k)} {P(x - r, y)} c {end}\n'
dot = lambda x, y: ring(x, y, 1.7, 'h f')
text = lambda x, y, s: f'BT /F 7 Tf 1 0 0 1 {P(x, y)} Tm ({s}) Tj ET\n'
def zig(x, y, up=0): q = [(0, 0), (1.2, -3), (3.6, 3), (6, -3), (8.4, 3), (10.8, -3), (13.2, 3), (14.4, 0)]; return wire(*[(x + b, y + a) if up else (x + a, y + b) for a, b in q])      # 14.4 long from x, y
def cap(x, y): return ''.join(path([(x - 3.6, y + d), (x + 3.6, y + d), (x + 3.6, y + d + 1.2), (x - 3.6, y + d + 1.2)], 'h f') for d in (-2, .8))      # upright, faces y - 2 and y + 2
gnd = lambda x, y: path([(x - 5, y), (x + 5, y), (x, y + 5)], 'h S')
def amp(x, y, plus, minus, out): return path([(x, y - 14), (x, y + 14), (x + 28, y)], 'h S') + text(x + 5, y + 3, 'U1a') + text(x - 6, y - 9, plus) + text(x - 6, y + 5, minus) + text(x + 30, y - 2, out)
def diode(x, y): return path([(x - 3, y), (x + 3, y), (x, y + 6)], 'h f') + wire((x - 3, y + 6), (x + 3, y + 6))      # downwards, A at y, K at y + 6
def npn(x, y): return path([(x, y - 8), (x + 1.2, y - 8), (x + 1.2, y + 8), (x, y + 8)], 'h f') + wire((x + 1.2, y - 3), (x + 10, y - 7)) + wire((x + 1.2, y + 3), (x + 7.4, y + 6.2)) + path([(x + 10, y + 7.4), (x + 7, y + 7.4), (x + 8.3, y + 5)], 'h f')

def page1(plus='3', minus='2', cross='', extra='', r1='R1', short='', dots=1):
    s = '0.4 w\n' + wire((42, 100), (100, 100)) + path([(36, 97), (42, 100), (36, 103)], 'h S') + text(20, 102, 'IN') + zig(100, 100) + text(102, 92, r1) + wire((114.4, 100), (200, 100)) + (dot(150, 100) if dots else '')
    s += wire((150, 100), (150, 148)) + cap(150, 150) + text(158, 152, 'C1') + wire((150, 152), (150, 180)) + gnd(150, 180) + short
    s += wire((200, 100), (200, 98)) + wire((200, 98), (220, 98)) + amp(220, 105, plus, minus, '1') + wire((248, 105), (300, 105)) + (dot(270, 105) if dots else '') + wire((270, 105), (270, 140), (205, 140), (205, 112), (220, 112))
    s += wire((300, 105), (300, 110)) + zig(300, 110, 1) + text(306, 120, 'R2') + wire((300, 124.4), (300, 160)) + wire((300, 160), (339.9, 160)) + npn(340, 160) + text(354, 162, 'Q1') + wire((350, 153), (350, 60)) + wire((350, 167.4), (350, 190)) + gnd(350, 190)
    s += wire((350, 60), (420, 60)) + path([(420, 57), (426, 60), (420, 63)], 'h S') + text(428, 62, 'OUT') + (dot(400, 60) if dots else '') + wire((400, 60), (400, 90)) + diode(400, 90) + text(406, 95, 'D1') + wire((400, 96), (400, 120)) + gnd(400, 120)
    return s + cross + extra
page2 = '0.4 w\n' + path([(94, 97), (100, 100), (94, 103)], 'h S') + text(76, 102, 'OUT') + wire((100, 100), (150, 100)) + path([(150, 97), (164, 97), (164, 103), (150, 103)], 'h S') + text(152, 92, 'R3') + wire((164, 100), (200, 100), (200, 130)) + gnd(200, 130)
WANT = [{'R1.1'}, {'R1.2', 'C1.1', 'U1.3'}, {'C1.2', 'Q1.E', 'D1.K', 'R3.2'}, {'U1.1', 'U1.2', 'R2.1'}, {'R2.2', 'Q1.B'}, {'Q1.C', 'D1.A', 'R3.1'}]
FIRST = '.section MAIN 1\nR1 R 10k 1=IN 2=A\nC1 C_BP 10n 1=A 2=0V\nU1 TL072 TL072 3=A 2=B 1=B\nR2 R 4k7 1=B 2=C\nQ1 NPN BC550 B=C C=OUT E=0V\nD1 D 1N4148 A=OUT K=0V\nR3 R 1k 1=OUT 2=0V\n'
BOM = 'refs,value_effective,status\nR1,10k,\nR2,4k7,\nR3,1k,\nC1,10n,\nU1,TL072,\nQ1,BC550,\nD1,1N4148,\n'
def read(name, pages, *a, bom=''):
    pdf(name + '.pdf', pages); open(os.path.join(t, name + '.csv'), 'w').write(BOM + bom)
    for x in ('.net', '.net.eye'):
        if os.path.exists(os.path.join(t, name + x)): os.remove(os.path.join(t, name + x))
    rc, o = run(TOOL, 'read2', name + '.pdf', '--bom', name + '.csv', '-o', name + '.net', *a); nets = {}
    get = lambda x: open(os.path.join(t, name + x), encoding='utf-8').read() if os.path.exists(os.path.join(t, name + x)) else ''
    for l in get('.net').splitlines():
        if l[:1] not in '#.': [nets.setdefault(p.split('=')[1], set()).add(f'{l.split()[0]}.{p.split("=")[0]}') for p in l.split()[3:]]
    return rc, o, sorted(map(sorted, nets.values())), get('.net.eye')
def lvs(name): return run(os.path.join(T, 'extra', 's1_check.py'), 'lvs', 'first.net', name + '.net') if shutil.which('netgen-lvs') else None
open(os.path.join(t, 'first.net'), 'w').write(FIRST); want = sorted(map(sorted, WANT))

pdf('a.pdf', [page1()]); open(os.path.join(t, 'a.csv'), 'w').write(BOM); rc, o = run(TOOL, 'read2', 'a.pdf', '--bom', 'a.csv', '-o', 'a.net', no_pdf=1); chk('without pdfplumber: rc 3 and the pip command', rc == 3 and '-m pip install pdfplumber' in o and 'Traceback' not in o, (rc, o))
try: import pdfplumber
except ModuleNotFoundError: print('NOT RUN: pdfplumber not installed (the reading itself)'); sys.exit(1 if fails else 0)
rc, o, nets, _ = read('a', [page1(), page2]); chk('two pages: every part and net, rc 0', rc == 0 and nets == want and 'PASS' in o, (rc, nets, o)); r = lvs('a'); chk('lvs against the first netlist: match', r is None or r[0] == 0, r)
if r is None: print('NOT RUN: lvs (no netgen-lvs)')
net = open(os.path.join(t, 'a.net')).read() if nets else ''; chk('values from the BOM, kit format, name of the PDF and its sha256', all(w in net for w in ('R2 R 4k7 1=', 'Q1 NPN BC550 ', 'D1 DIODE 1N4148 A=OUT K=0V', 'a.pdf sha256 ')), net)

over = wire((330, 130), (370, 130))
rc, o, nets, _ = read('b', [page1(cross=over), page2]); chk('a crossing without a dot: not joined, counted', nets == want and '1 crossing(s) without a dot' in o, (rc, nets, o))
tail = zig(300, 75) + text(302, 67, 'R4') + wire((290, 75), (300, 75)) + gnd(290, 75) + zig(440, 75) + text(442, 67, 'R5') + wire((454.4, 75), (470, 75)) + gnd(470, 75); bom45 = 'R4,1k,\nR5,1k,\n'
apart = sorted(map(sorted, [s | ({'R4.1', 'R5.2'} if 'C1.2' in s else set()) for s in WANT] + [{'R4.2', 'R5.1'}])); one = sorted(map(sorted, [s | ({'R4.1', 'R5.2'} if 'C1.2' in s else {'R4.2', 'R5.1'} if 'Q1.C' in s else set()) for s in WANT]))
line = lambda *x: ''.join(wire((a, 75), (b, 75)) for a, b in zip(x, x[1:])); cut = lambda s: s.replace(wire((400, 60), (400, 90)), wire((400, 60), (400, 75)) + wire((400, 75), (400, 90)))
for n, c, f, w in (('a line across two wires, no dots', line(314.4, 440), str, apart), ('the same, drawn in pieces that end on the crossing', line(314.4, 350, 400, 440), cut, apart), ('with a dot it is one net', line(314.4, 440) + dot(400, 75), str, one)):
    rc, o, nets, _ = read('c', [f(page1(cross=c + tail)), page2], bom=bom45); chk(f'crossing: {n}', rc == 0 and nets == w, (rc, nets, o))
rc, o, _, _ = read('c', [page1(cross=line(314.4, 440) + tail, dots=0), page2], bom=bom45); chk('crossing on a page without any dot: rc 1, place named', rc == 1 and 'no dot on the page' in o and re.search(r'1:(350|400)\.0,75\.0', o), o)

# audit R, H6: a junction drawn as a shape that is no small round dot was read as "not joined", with a NOTE only
sq = lambda x, y, r=1.7: path([(x - r, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r)], 'h f'); poly = lambda x, y: path([(x + 1.7 * math.cos(math.pi * i / 8), y + 1.7 * math.sin(math.pi * i / 8)) for i in range(16)], 'h f')
for n, d in (('square', sq), ('large', lambda x, y: ring(x, y, 3.2, 'h f')), ('polygon', poly), ('hollow', lambda x, y: ring(x, y, 1.7, 'h S')), ('grey', lambda x, y: '.7 g\n' + dot(x, y) + '0 g\n')):
    rc, o, nets, eye = read('c', [page1(cross=line(314.4, 440) + d(400, 75) + tail), page2], bom=bom45); chk(f'crossing with a {n} dot: rc 1, that place and no other', rc == 1 and re.search(r'(?m)^EYE page 1: .*no round dot.* 1:400\.0,75\.0$', o) and '1 crossing(s) without a dot, not joined' in o, (rc, o))
rc, o, nets, _ = read('c', [page1(cross=line(314.4, 440) + sq(375, 75) + dot(400, 75) + tail), page2], bom=bom45); chk('  a square beside the crossing changes nothing', rc == 0 and nets == one, (rc, nets, o))
pg = [page1(cross=line(314.4, 440) + sq(400, 75) + tail), page2]; eye = read('c', pg, bom=bom45)[3]
for n, row, ok, w in (('left as drafted', eye, 1, None), ('dot = joined', 'dot 1:400.0,75.0\n', 0, one), ('skip = not joined', 'skip 1:400.0,75.0 a pad, not joined\n', 0, apart), ('another place', 'dot 1:350.0,75.0\n', 1, None)):
    open(os.path.join(t, 'c.txt'), 'w').write(row); rc, o, nets, _ = read('c', pg, '--eye', 'c.txt', bom=bom45); chk(f'  its eye row, {n}: rc {ok}', rc == ok and '1:400.0,75.0' in eye and (not w or nets == w), (rc, o, eye))
open(os.path.join(t, 'c.txt'), 'w').write('skip 1:350.0,75.0 not joined\ndot 1:400.0,75.0\n'); rc, o, nets, _ = read('c', [page1(cross=line(314.4, 440) + tail, dots=0), page2], '--eye', 'c.txt', bom=bom45); chk('a page without any dot: a row for each crossing settles it', rc == 0 and nets == one, (rc, nets, o))
open(os.path.join(t, 'c.txt'), 'w').write('dot 1:400.0,75.0\n'); rc, o, _, _ = read('c', [page1(cross=line(314.4, 440) + tail, dots=0), page2], '--eye', 'c.txt', bom=bom45); chk('  one row settles one crossing, the other stays open', rc == 1 and re.search(r'(?m)^EYE .*no dot on the page.* 1:350\.0,75\.0$', o), (rc, o))
# what the audit could break without a test turning red
rc, o, _, _ = read('n', [page1(extra=zig(500, 300) + text(502, 292, 'R1') + wire((490, 300), (500, 300)) + gnd(490, 300) + wire((514.4, 300), (530, 300)) + gnd(530, 300)), page2]); chk('a ref that stands at two symbols: rc 1, one pin number on two nets', rc == 1 and 'EYE R1: one pin number on two nets' in o, (rc, o))
rc, o, _, _ = read('n', [page1(extra=wire((95, 100), (95, 110), (120, 110), (120, 100))), page2]); chk('a wire round R1: rc 1, both pins on one net', rc == 1 and 'EYE R1: both pins on one net' in o, (rc, o))
for w, r_, tag in ((200, 1, 'EYE'), (100, 0, 'NOTE')): rc, o, _, _ = read('n', [page1(extra=f'q {w} 0 0 400 400 0 cm /I Do Q\n'), page2]); chk(f'a picture over {w / 6:.0f} % of the page: {tag}, rc {r_}', rc == r_ and f'{tag} page 1: a picture covers' in o, (rc, o))
rc, o, nets, _ = read('n', [page1(extra='[2 2] 0 d\n' + wire((150, 130), (200, 130), (200, 100)) + wire((300, 105), (350, 105)) + '[] 0 d\n'), page2]); chk('a dashed line is no wire', rc == 0 and nets == want, (rc, nets, o))

rc, o, nets, _ = read('d', [page1(plus='2', minus='3'), page2]); r = lvs('d'); chk('two pin numbers exchanged: the reading shows it', nets != want and any({'U1.2', 'C1.1'} <= set(s) for s in nets), nets); chk('  and lvs FAILs', r is None or r[0] == 1, r)
rc, o, _, eye = read('e', [page1(plus=''), page2]); chk('a pin without a number: rc 1, U1a named, draft row with places', rc == 1 and 'EYE U1a: a pin without a number' in o and re.search(r'^U1a TL072 TL072 .*\?=1:220\.0,98\.0', eye, re.M), (o, eye))
open(os.path.join(t, 'e.txt'), 'w').write(eye.replace('?=', '3=')); rc, o, nets, _ = read('e', [page1(plus=''), page2], '--eye', 'e.txt'); chk('  the completed row settles it', rc == 0 and nets == want and '1 by eye' in o, (rc, nets, o))
rc, o, _, _ = read('f', ['q 600 0 0 400 0 0 cm /I Do Q\n' + text(20, 20, 'R1')]); chk('a scan: rc 1, says so', rc == 1 and 'EYE page 1: no vector lines, a scan' in o, o)
rc, o, _, eye = read('g', [page1(short=wire((150, 140), (150, 160))), page2]); chk('a line through both plates of C1: rc 1, a cut row', rc == 1 and 'EYE C1: a line runs through both plates' in o and re.search(r'^cut 1:150\.0,150\.0', eye, re.M), (o, eye))
open(os.path.join(t, 'g.txt'), 'w').write(eye); rc, o, nets, _ = read('g', [page1(short=wire((150, 140), (150, 160))), page2], '--eye', 'g.txt'); chk('  the cut row settles it', rc == 0 and nets == want, (rc, nets, o))
rc, o, _, _ = read('h', [page1(r1=''), page2]); chk('a symbol without a ref, a ref that is not drawn: rc 1, both named', rc == 1 and 'R symbol at 1:107.2,100.0 has no ref' in o and 'not on these pages: R1' in o, o)

arc = lambda x, y: f'{P(x, y)} m {P(x + 5, y)} {P(x + 5, y + 8)} {P(x, y + 8)} c S\n'
coil = wire((480, 200), (500, 200)) + arc(500, 200) + arc(500, 208) + wire((480, 216), (500, 216)) + gnd(480, 216) + path([(480, 197), (474, 200), (480, 203)], 'h S') + text(452, 202, 'OUT') + text(510, 210, 'L1')
rc, o, _, eye = read('i', [page1(extra=coil), page2], bom='L1,1m,\n'); row = next((l for l in eye.splitlines() if l.startswith('L1 ')), ''); chk('a shape it does not know: rc 1, the ref and its wire ends', rc == 1 and 'EYE L1:' in o and '1:500.0,200.0' in row and '1:500.0,216.0' in row, (o, eye))
open(os.path.join(t, 'i.txt'), 'w').write('L1 L 1m 1=1:500.0,200.0 2=1:500.0,216.0\n'); rc, o, nets, _ = read('i', [page1(extra=coil), page2], '--eye', 'i.txt', bom='L1,1m,\n'); chk('  the completed row settles it', rc == 0 and any({'L1.1', 'Q1.C', 'R3.1'} <= set(s) for s in nets), (rc, nets, o))
for n, bad in (('a net name in place of a place', 'L1 L 1m 1=OUT 2=0V\n'), ('a row left as drafted', row + '\n'), ('a place without its pin', 'L1 L 1m 1:500.0,200.0 2=1:500.0,216.0\n'), ('a place without a wire', 'L1 L 1m 1=1:550,300 2=1:500,216\n'), ('skip without a reason', 'skip L1\n')):
    open(os.path.join(t, 'i.txt'), 'w').write(bad); rc, o, _, _ = read('i', [page1(extra=coil), page2], '--eye', 'i.txt', bom='L1,1m,\n'); chk(f'eye row refused: {n}', rc == 1 and 'FAIL read2' in o and 'Traceback' not in o, (rc, o))
open(os.path.join(t, 'scope.tsv'), 'w').write('L1 supply choke\n'); rc, o, nets, _ = read('i', [page1(extra=coil), page2], '--ignore-file', 'scope.tsv', bom='L1,1m,\n'); chk('a ref of the scope file is not asked for', rc == 0 and nets == want, (rc, nets, o))
# page 3: PNP, zener, a box with named pins, a test point, two refs that both stand nearest to the same capacitor, ground signs of two shapes; page 4: a block whose pins carry the names of page 3
pnp = path([(100, 92), (101.2, 92), (101.2, 108), (100, 108)], 'h f') + wire((90, 100), (99.9, 100)) + wire((101.2, 97), (110, 93)) + wire((101.2, 103), (110, 107)) + path([(101.4, 97), (105.4, 97.2), (103.8, 93.8)], 'h f') + text(114, 102, 'Q2') + wire((110, 93), (110, 80), (150, 80)) + wire((110, 107), (110, 130)) + gnd(110, 130)
zen = wire((150, 80), (150, 90)) + path([(147, 90), (153, 90), (150, 96)], 'h f') + wire((146, 98), (147, 96), (153, 96), (154, 94)) + text(158, 95, 'D2') + wire((150, 96), (150, 110)) + ''.join(wire((150 - w, 110 + d), (150 + w, 110 + d)) for w, d in ((6, 0), (4, 2), (2, 4)))
reg = path([(200, 80), (230, 80), (230, 100), (200, 100)], 'h S') + text(202, 87, 'In') + text(217, 87, 'Out') + text(209, 98, 'Adj') + text(208, 76, 'U2') + wire((150, 85), (200, 85)) + wire((230, 85), (300, 85)) + wire((215, 100), (215, 120)) + gnd(215, 120) + dot(150, 85)
caps = wire((250, 85), (250, 98)) + cap(250, 100) + wire((250, 102), (250, 120)) + gnd(250, 120) + wire((278, 85), (278, 98)) + cap(278, 100) + wire((278, 102), (278, 120)) + gnd(278, 120) + dot(250, 85) + dot(278, 85) + text(236, 97, 'C2') + text(257, 97, 'C3')
tp = path([(320, 82), (326, 82), (326, 88), (320, 88)], 'h S') + text(318, 79, 'TP1') + wire((300, 85), (320, 85)) + dot(300, 85) + wire((90, 100), (60, 100)) + path([(60, 97), (54, 100), (60, 103)], 'h S') + text(36, 102, 'DRV') + wire((300, 85), (300, 140)) + path([(297, 140), (303, 140), (300, 145)], 'h S') + text(305, 145, 'VREG')
block = '0.4 w\n' + path([(100, 80), (160, 80), (160, 120), (100, 120)], 'h S') + text(103, 102, 'DRV') + text(135, 102, 'VREG') + wire((80, 100), (100, 100)) + zig(65.6, 100) + text(68, 92, 'R4') + wire((65.6, 100), (65.6, 120)) + gnd(65.6, 120) + wire((160, 100), (180, 100)) + zig(180, 100) + text(182, 92, 'R5') + wire((194.4, 100), (210, 100), (210, 120)) + gnd(210, 120)
MORE = 'refs,value\nQ2,BC560\nD2,5V1\nU2,LM317\nTP1,-\nC2 C3,1u\nR4 R5,1k\n'; BOM0, BOM = BOM, MORE
rc, o, nets, _ = read('m', ['0.4 w\n' + pnp + zen + reg + caps + tp, block]); net = open(os.path.join(t, 'm.net')).read()
chk('PNP, zener, box with names, test point, shifted refs, block of another page', rc == 0 and nets == sorted(map(sorted, [{'Q2.B', 'R4.2'}, {'Q2.E', 'D2.A', 'U2.IN'}, {'U2.OUT', 'C2.1', 'C3.1', 'TP1.1', 'R5.1'}, {'Q2.C', 'U2.ADJ', 'C2.2', 'C3.2', 'R4.1', 'R5.2'}, {'D2.K'}])) and all(w in net for w in ('Q2 PNP', 'D2 ZENER', 'TP1 TESTPOINT', 'U2 REG_ADJ LM317 ')), (rc, nets, o))
chk('ground signs of two shapes are kept apart, and said', 'ground signs kept apart: 0V GND_BARS' in o and 'D2 ZENER 5V1 A=N' in net and 'K=GND_BARS' in net, (o, net)); BOM = BOM0
open(os.path.join(t, 'no.csv'), 'w').write('R1 R 10k 1=A 2=B\n'); rc, o = run(TOOL, 'read2', 'a.pdf', '--bom', 'no.csv', '-o', 'x.net'); chk('a --bom without refs (a netlist, say) is refused', rc == 1 and 'FAIL read2' in o and 'no refs' in o, (rc, o))
shutil.copy(os.path.join(t, 'e.csv'), os.path.join(t, 'k.csv')); two = [page1(plus='', short=wire((150, 140), (150, 160))), page2]; _, _, _, eye = read('k', two); mine = eye.replace('?=', '3='); mine = '\n'.join(l for l in mine.splitlines() if l[:3] != 'cut') + '\n'; open(os.path.join(t, 'k.net.eye'), 'w').write(mine)
rc, o = run(TOOL, 'read2', 'k.pdf', '--bom', 'k.csv', '-o', 'k.net', '--eye', 'k.net.eye'); chk('rows completed in <out>.eye itself are not overwritten while a point is open', rc == 1 and 'EYE C1' in o and open(os.path.join(t, 'k.net.eye')).read() == mine, (rc, o))
for a in (('a.pdf',), ('none.pdf', '--bom', 'a.csv', '-o', 'x.net'), ('a.csv', '--bom', 'a.csv', '-o', 'x.net'), ('a.pdf', '--bom', 'a.csv', '-o', 'x.net', '--pages', '9')): rc, o = run(TOOL, 'read2', *a); chk(f'bad call {a[:1]}: no traceback, rc not 0', rc and 'Traceback' not in o, (rc, o))
print('FAIL: ' + '; '.join(fails) if fails else 'PASS test_read2'); sys.exit(1 if fails else 0)
