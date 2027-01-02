#!/usr/bin/env python3
"""`tools/extra/pdf_curve.py`: the drawn (vector) lines of a PDF graph -> CSV for fit_curve.py, no browser. Usage: test_pdf_curve.py <gmk.py>.
The PDF is written here byte by byte from known formulas: page 1 = two graphs (log y with a straight-segment curve and a Bezier curve; a min and a max line cut into dashed pieces),
page 2 = a scanned page (one image, nothing drawn).
1. `list` names every line (points, width, box), the grid positions and the axis numbers, so no script is needed to find them.
2. `read` gives back the formula within 0.3 % (straight pieces, Bezier, middle of two lines, part of a line), in the CSV that fit_curve.py reads.
3. A third axis anchor prints its error. Control: the same command with the log axis called linear is refused and writes nothing.
4. Scanned page, missing line, missing pdfplumber: one FAIL line, no traceback.
5. Second PDF: the same graphs with nothing stroked (Excel or GDI print to PDF): grid = thin filled bars, curves = filled quads with join triangles, one curve = one closed outline.
   They read back within 0.3 %; a background box, an arrow head and letter outlines are not lines; a page with only those says so."""
import math, os, subprocess, sys, tempfile, unittest
from unittest import mock
G = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'gmk.py'))
T = os.path.dirname(G); TOOL = os.path.join(T, 'extra', 'pdf_curve.py'); fails = []; t = tempfile.mkdtemp()
sys.path.insert(0, T)
sys.path.insert(0, os.path.join(T, 'extra'))
def chk(n, ok, why=''):
    print(('  ok   ' if ok else '  FAIL ') + n + ('' if ok else f' :: {str(why)[-600:]}'))
    if not ok: fails.append(n)
def run(*a, py=('-I',)):
    r = subprocess.run([sys.executable, '-X', 'utf8', *py, TOOL, *a], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=t, timeout=120); return r.returncode, r.stdout + r.stderr
def fail1(rc, o, word): return rc not in (0, None) and word in o and o.count('FAIL') == 1 and 'Traceback' not in o

def pdf(path, pages):
    """pages = [(content stream, scanned?)], 600 x 400 pt, origin bottom left."""
    obj = ['<< /Type /Catalog /Pages 2 0 R >>', None, '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
           '<< /Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8 /Length 1 >>\nstream\n0\nendstream']; kids = []
    for c, _ in pages:
        kids.append(len(obj) + 1)
        obj += [f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 400] /Contents {len(obj) + 2} 0 R /Resources << /Font << /F 3 0 R >> /XObject << /I 4 0 R >> >> >>', f'<< /Length {len(c)} >>\nstream\n{c}\nendstream']
    obj[1] = f'<< /Type /Pages /Count {len(kids)} /Kids [{" ".join(f"{k} 0 R" for k in kids)}] >>'
    b, at = b'%PDF-1.4\n', []
    for i, o in enumerate(obj): at.append(len(b)); b += f'{i + 1} 0 obj\n{o}\nendobj\n'.encode('latin-1')
    x = len(b); b += f'xref\n0 {len(obj) + 1}\n0000000000 65535 f \n'.encode() + b''.join(b'%010d 00000 n \n' % a for a in at) + f'trailer\n<< /Size {len(obj) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n'.encode()
    with open(path, 'wb') as f:
        f.write(b)

# graph A: x 50..250 pt = 0..10 V, y 60..360 pt = 1e-5..1e-2 A (log). graph B: x 350..550 = 0.4..1.4 V, same y.
Y = lambda i: 60 + 100 * math.log10(i / 1e-5); XA = lambda v: 50 + 20 * v; XB = lambda v: 350 + 200 * (v - .4)
law = lambda v: 2e-5 * math.exp(v / 1.7)                       # straight in log y; the curve below bends
bent = lambda v: 1e-2 / (1 + math.exp((6 - v) / .9)) ** 1.0
seg = lambda pts: f'{pts[0][0]:.4f} {pts[0][1]:.4f} m ' + ' '.join(f'{x:.4f} {y:.4f} l' for x, y in pts[1:]) + ' S\n'
s = '0.4 w\n' + ''.join(seg([(x0 + 40 * k, 60), (x0 + 40 * k, 360)]) for x0 in (50, 350) for k in range(6)) + ''.join(seg([(x0, 60 + 100 * k), (x0 + 200, 60 + 100 * k)]) for x0 in (50, 350) for k in range(4))
s += 'BT /F 8 Tf ' + ''.join(f'1 0 0 1 {x} {y} Tm ({w}) Tj ' for x, y, w in [(48, 48, '0'), (127, 48, '4'), (245, 48, '10'), (20, 57, '0.01'), (28, 157, '0.1'), (36, 257, '1'), (32, 357, '10'), (344, 48, '0.4'), (544, 48, '1.4')]) + 'ET\n'
v1 = [.5 + .05 * k for k in range(180)]; s += '1.4 w\n' + seg([(XA(v), Y(bent(v))) for v in v1 if bent(v) > 1.2e-5])
P0, P1, P2, P3 = (60, 340), (240, 330), (70, 120), (230, 70); s += f'{P0[0]} {P0[1]} m {P1[0]} {P1[1]} {P2[0]} {P2[1]} {P3[0]} {P3[1]} c S\n'
fwd = lambda v, d: 1e-3 * math.exp((v - .7 - d) / .1)          # min line d = -0.05, max line d = +0.05: their middle is d = 0
for d, dash in ((-.05, '[7.5 2.8] 0 d'), (.05, '[] 0 d')):
    p = [(XB(v), Y(fwd(v, d))) for v in (.5 + d, .62 + d, .7 + d, .9 + d)]
    s += dash + '\n' + (''.join(seg([a, b]) for a, b in zip(p, p[1:])) if d < 0 else seg(p + [(XB(.93), Y(9.9e-3)), (XB(.95), Y(2e-5))]))      # max: one path that runs on into another line
pdf(t + '/g.pdf', [(s + '[] 0 d\n', 0), ('q 600 0 0 400 0 0 cm /I Do Q\n', 1)])

rc, o = run('list', 'g.pdf', '--page', '1', py=('-I', '-S'))
chk('4 without pdfplumber: one FAIL line with the pip command, rc 3', rc == 3 and fail1(rc, o, '-m pip install pdfplumber'), (rc, o))
try: import pdfplumber
except ModuleNotFoundError: print('NOT RUN: pdfplumber not installed (the reading itself)'); sys.exit(1 if fails else 0)

rc, o = run('list', 'g.pdf', '--page', '1'); L = {}
for l in o.splitlines():
    w = l.split()
    if len(w) >= 7 and w[0][:1] == '#' and w[0][1:].isdigit(): L[int(w[0][1:])] = [float(x) for x in w[1:7]]              # number: points width x0 y0 x1 y1
find = lambda n, x0, x1: next((k for k, a in L.items() if a[0] == n and abs(a[1] - 1.4) < .01 and abs(a[2] - x0) < .1 and abs(a[4] - x1) < .1), None)
curve = find(sum(bent(v) > 1.2e-5 for v in v1), XA(next(v for v in v1 if bent(v) > 1.2e-5)), XA(v1[-1])); bez = find(2, 60, 230); lo = find(4, XB(.45), XB(.85)); hi = find(6, XB(.55), XB(.95))
chk('1 list: every curve with its points, width and box; dashed pieces joined to one line', rc == 0 and None not in (curve, bez, lo, hi), (curve, bez, lo, hi, o))
chk('1 list: grid positions and axis numbers', all(x in o for x in ('130.0', '240.0', '0.1@', '1.4@', '10@')), o)
rc, o2 = run('list', 'g.pdf', '--page', '1', '--box', '320,0,600,400'); chk('1 list --box keeps the line numbers', rc == 0 and f'#{lo} ' in o2 and f'#{curve} ' not in o2, o2)
rc, o2 = run('list', 'g.pdf', '--page', '1', '--line', str(hi)); chk('1 list --line prints the points of one line', rc == 0 and sum(l.strip()[:2] in [f'{k} ' for k in range(1, 7)] for l in o2.splitlines()) == 6, o2)

A = ['--x', '50=0,250=10,130=4', '--y', '340=1e-5,40=1e-2,140=1e-3', '--ylog']; B = ['--x', '350=0.4,550=1.4,450=0.9', '--y', '340=1e-5,40=1e-2,240=1e-4', '--ylog']
def rows(p):
    with open(os.path.join(t, p), encoding='utf-8') as f:
        return [[float(x) for x in l.split(',')] for l in f if l[0] not in '#vV']
rc, o = run('read', 'g.pdf', '--page', '1', '--line', str(curve), *A, '--src', 'demo', '--out', 'a.csv')
r = rows('a.csv') if rc == 0 else []; e = max((abs(i / bent(v) - 1) for v, i in r), default=9)
chk(f'2 curve within 0.3 % of its formula (worst {e:.2%})', len(r) >= 20 and e < .003, o)
chk('2 the points cover the line from end to end', bool(r) and min(v for v, _ in r) < .9 and max(v for v, _ in r) > 9.4, r)
if rc == 0:
    with open(t + '/a.csv', encoding='utf-8') as f:
        head = f.read().splitlines()[:4]
else:
    head = ['']
chk('2 header names source, page, method, tool', head[0].startswith('# src=demo page=1 method=vector tool=pdf_curve') and 'v_v,i_a' in head, head)
chk('3 the third anchor of each axis prints its error', rc == 0 and o.count('check anchor') == 2 and '0.00 %' in o, o)
rc, o = run('read', 'g.pdf', '--page', '1', '--line', str(curve), *A[:-1], '--src', 'demo', '--out', 'bad.csv')
chk('3 control: log axis called linear -> FAIL, no CSV', fail1(rc, o, 'check anchor') and not os.path.exists(t + '/bad.csv'), (rc, o))
rc, o = run('read', 'g.pdf', '--page', '1', '--line', str(bez), *A, '--src', 'demo', '--out', 'b.csv')
bz = [[(1 - u) ** 3 * a + 3 * (1 - u) ** 2 * u * b + 3 * (1 - u) * u * u * c + u ** 3 * d for a, b, c, d in zip(P0, P1, P2, P3)] for u in [k / 4000 for k in range(4001)]]
e = max((min(math.hypot(XA(v) - x, Y(i) - y) for x, y in bz) for v, i in rows('b.csv')), default=9) if rc == 0 else 9
chord = max(min(math.hypot(P0[0] + (P3[0] - P0[0]) * u - x, P0[1] + (P3[1] - P0[1]) * u - y) for x, y in bz[::40]) for u in (.25, .5, .75))
chk(f'2 Bezier sampled on the curve, not at its control points (worst {e:.3f} pt; a straight line between its ends is {chord:.0f} pt off)', e < .1 and chord > 5, o)
rc, o = run('read', 'g.pdf', '--page', '1', '--line', f'{lo},{hi}:1-4', *B, '--y-in', '1.5e-4,5e-3', '--src', 'demo', '--out', 'c.csv')
r = rows('c.csv') if rc == 0 else []; e = max((abs(i / fwd(v, 0) - 1) for v, i in r), default=9)
chk(f'2 middle of a min and a max line, part of a path, --y-in (worst {e:.2%})', len(r) >= 20 and e < .003 and min(i for _, i in r) >= 1.499e-4 and max(i for _, i in r) <= 5.001e-3, o)
rc, o = run('read', 'g.pdf', '--page', '1', '--line', f'{lo},{hi}', *B, '--src', 'demo', '--out', 'bad.csv'); chk('2 a line that turns back in y has no middle: FAIL says to cut it', fail1(rc, o, ':a-b') and not os.path.exists(t + '/bad.csv'), (rc, o))
rc, o = run('read', 'g.pdf', '--page', '1', '--line', str(curve), '--x', '50=0,250=-10', '--y', '340=-1e-5,40=-1e-2', '--ylog', '--n', '15', '--src', 'demo', '--out', 'z.csv')
rc2, o2 = run('read', 'g.pdf', '--page', '1', '--line', str(lo), *B, '--n', '10', '--src', 'demo', '--out', 'z.csv', '--append')
import fit_curve
try: d = fit_curve._read_csv(t + '/z.csv', 2, kind='zener')
except (SystemExit, OSError) as x: d = []; o2 += str(x)
chk('2 negative axis + --append: one zener CSV that fit_curve.py reads', rc == rc2 == 0 and len(d) == 25 and sum(v < 0 and i < 0 for v, i in d) == 15 and fit_curve._read_csv(t + '/z.csv', 2, kind='zener').shape == (25, 2), o + o2)
chk('3 no third anchor -> says so', 'no check anchor' in o, o)
rc, o = run('read', 'g.pdf', '--page', '1', '--line', str(curve), *A, '--cols', 'vg_v=-2,va_v=x,ia_a=y', '--src', 'demo', '--out', 'k.csv')
with open(t + '/k.csv') as f:
    k_txt = f.read()
chk('2 --cols: a constant column for a tube or transistor line', rc == 0 and 'vg_v,va_v,ia_a' in k_txt and all(q[0] == -2 for q in rows('k.csv')), o)
for n, a, w in (('scanned page', ['list', 'g.pdf', '--page', '2'], 'scan'), ('line that does not exist', ['read', 'g.pdf', '--page', '1', '--line', '999', *A, '--src', 'demo', '--out', '-'], '999'), ('page that does not exist', ['list', 'g.pdf', '--page', '9'], '2 page'),
                ('not a PDF', ['list', 'a.csv', '--page', '1'], 'a.csv'), ('no such file', ['list', 'none.pdf', '--page', '1'], 'none.pdf'), ('bad anchor', ['read', 'g.pdf', '--page', '1', '--line', str(curve), '--x', '50', '--y', '1=1,2=2', '--src', 'demo', '--out', '-'], '--x'),
                ('log axis through zero', ['read', 'g.pdf', '--page', '1', '--line', str(curve), '--x', '50=0,250=10', '--xlog', '--y', '1=1,2=2', '--src', 'demo', '--out', '-'], '--x')):
    rc, o = run(*a); chk('4 ' + n + ': one FAIL line', fail1(rc, o, w), (rc, o))
# 5. nothing stroked: every line is a filled shape. Coordinates rounded to 0.01 pt as print drivers do.
poly = lambda p: ' '.join(f'{x:.2f} {y:.2f} {"l" if k else "m"}' for k, (x, y) in enumerate(p)) + ' h f\n'
def side(a, b, d): l = math.dist(a, b); return -(b[1] - a[1]) / l * d, (b[0] - a[0]) / l * d
def quads(p, w, cap=0):                                               # one quad per piece, a triangle fills the outer side of each join
    o = ''
    for k, (a, b) in enumerate(zip(p, p[1:])):
        dx, dy = side(a, b, w / 2); cx, cy = side(a, b, cap); o += poly([(a[0] + dx - cy, a[1] + dy + cx), (b[0] + dx + cy, b[1] + dy - cx), (b[0] - dx + cy, b[1] - dy - cx), (a[0] - dx - cy, a[1] - dy + cx)])
        if k + 2 < len(p): ex, ey = side(b, p[k + 2], w / 2); s = -1 if dx * ey - dy * ex > 0 else 1; o += poly([(b[0] + s * dx, b[1] + s * dy), (b[0] + s * ex, b[1] + s * ey), b])
    return o
def outline(p, w):                                             # up one side of the line, back down the other
    n = [side(p[max(k - 1, 0)], p[min(k + 1, len(p) - 1)], w / 2) for k in range(len(p))]
    return poly([(x + a, y + b) for (x, y), (a, b) in zip(p, n)] + [(x - a, y - b) for (x, y), (a, b) in zip(p, n)][::-1])
bar = lambda x0, y0, x1, y1, w=.45: f'{x0 - w / 2 * (x0 == x1):.2f} {y0 - w / 2 * (y0 == y1):.2f} {x1 - x0 or w:.2f} {y1 - y0 or w:.2f} re f\n'
junk = '1 1 .8 rg 50 60 200 300 re f 350 60 200 300 re f\n0 0 .5 rg ' + poly([(150, 200), (180, 206), (180, 194)]) + poly([(400, 300), (428, 308), (420, 300), (428, 292)])      # backgrounds, two arrow heads
S = [(3 * math.sin(.35 * k), 9 - .9 * k) for k in range(19)]; junk += outline([(200 + x, 100 + y) for x, y in S], 1.1) + poly([(210, 92), (211, 92), (211, 107), (210, 107)])      # letters S and l
junk += poly([(100 + 6 * k, 20 + 3 * math.sin(math.pi * k / 10)) for k in range(11)])      # a long thin crescent (hatched area, arrow): no even width
f = junk + '0 g ' + ''.join(bar(x0 + 40 * k, 60, x0 + 40 * k, 360) for x0 in (50, 350) for k in range(6)) + ''.join(bar(x0, 60 + 100 * k, x0 + 200, 60 + 100 * k) for x0 in (50, 350) for k in range(4)) + ''.join(bar(20, 60 + 100 * k, 20, 160 + 100 * k) for k in range(3)) + poly([(60, 19.5), (90, 19.5), (90, 20.5), (93, 23.5), (90, 20.5), (60, 20.5)]) + '0 0 .5 rg '      # a table border in three pieces; a line whose outline has a hair that runs out and back
xs = [XA(.6)]
while xs[-1] < XA(9.6): xs.append(xs[-1] + (1.2, .45, .9, 2, .9, .3)[len(xs) % 6])                                     # pieces shorter than the line is wide, and square ones
f += quads([(x, Y(bent((x - 50) / 20))) for x in xs], .9) + quads([(XA(v), Y(law(v))) for v in (.3, 2, 2.02, 5, 9.9)], .9)      # the second line crosses the first
f += outline([(XB(.45 + .0025 * k), Y(bent(10 * (.05 + .0025 * k)))) for k in range(37, 361)], .9)
pdf(t + '/f.pdf', [(f, 0), (junk, 0), ('0 0 .5 rg ' + quads([(x, Y(bent((x - 50) / 20))) for x in xs], .9, .45), 0),      # page 3: every piece half a width longer at both ends (square line caps)
                    ('0 g ' + ''.join(bar(50 + 40 * k, 60, 50 + 40 * k, 360, .9) for k in range(6)) + ''.join(bar(50, 60 + 100 * k, 250, 60 + 100 * k, .9) for k in range(4)) + quads([(90 + 2 * k, 60 + .03 * k * k) for k in range(80)], .9), 0)])      # page 4: grid and curve in one colour and width, the curve starts at the foot of a grid line
rc, o = run('list', 'f.pdf', '--page', '1'); F = {}
for l in o.splitlines():
    w = l.split()
    if len(w) >= 7 and w[0][:1] == '#' and w[0][1:].isdigit(): F[int(w[0][1:])] = [float(x) for x in w[1:7]]
near = lambda x0, x1: next((k for k, a in F.items() if abs(a[1] - .9) < .1 and abs(a[2] - x0) < .5 and abs(a[4] - x1) < .5), None)
fc, fl, fo = near(xs[0], xs[-1]), near(XA(.3), XA(9.9)), near(XB(.5425), XB(1.35))
chk('5 list: three filled curves, one line each; no box, arrow head or letter among them', rc == 0 and len(F) == 3 and None not in (fc, fl, fo), (fc, fl, fo, o))
chk('5 list: thin filled bars are the grid, also one drawn in pieces', all(x in o for x in ('vertical x: 20.0 50.0 90.0 130.0', 'horizontal y: 40.0 140.0 240.0 340.0 380.0')), o)
for n, k, a, g, lo5, hi5 in (('quads with join triangles', fc, A, bent, .6, 9.6), ('a line that crosses it', fl, A, law, .3, 9.9), ('one closed outline', fo, B, lambda v: bent(10 * (v - .4)), .5425, 1.35)):
    rc, o = run('read', 'f.pdf', '--page', '1', '--line', str(k), *a, '--n', '60', '--src', 'demo', '--out', 'f.csv')
    r = rows('f.csv') if rc == 0 else []; e = max((abs(i / g(v) - 1) for v, i in r), default=9)
    chk(f'5 {n} within 0.3 % of its formula (worst {e:.2%}), end to end', len(r) == 60 and e < .003 and min(v for v, _ in r) < lo5 + .03 and max(v for v, _ in r) > hi5 - .03, (r[:3], o))
rc, o = run('read', 'f.pdf', '--page', '3', '--line', '1', *A, '--n', '60', '--src', 'demo', '--out', 'f.csv'); r = rows('f.csv') if rc == 0 else []; e = max((abs(i / bent(v) - 1) for v, i in r), default=9)
chk(f'5 pieces with square caps: one line within 0.3 % (worst {e:.2%}), end to end', len(r) == 60 and e < .003 and min(v for v, _ in r) < .63 and max(v for v, _ in r) > 9.57, (r[:3], o))
rc, o = run('list', 'f.pdf', '--page', '4'); r = [l.split()[1:7] for l in o.splitlines() if l[:1] == '#']
chk('5 a curve that starts at the end of a grid line of its own colour and width stays one line of its own', r == [['80', '0.90', '90.0', '152.8', '248.0', '340.0']] and 'vertical x: 50.0 90.0' in o, o)
rc, o = run('list', 'f.pdf', '--page', '2'); chk('5 control: only a background, arrow heads and letters -> FAIL says what was seen', fail1(rc, o, 'filled') and '#' not in o, (rc, o))
class TestPdfCurveLegacy(unittest.TestCase):
    def test_legacy_checks_pass(self):
        self.assertEqual(fails, [], f'legacy checks failed: {fails}')


class TestPdfCurveA8FiniteGuards(unittest.TestCase):
    """A8.8 [CRITICAL]: nan/inf in anchors, check errors, or outputs must fail closed."""

    @classmethod
    def setUpClass(cls):
        import pdf_curve
        cls.pdf_curve = pdf_curve

    def _base_opt(self, out_path, **overrides):
        opt = {
            '--page': '1',
            '--box': None,
            '--line': '1',
            '--x': '50=0,250=10,130=4',
            '--y': '340=1,40=10,240=4.333333',
            '--y-in': None,
            '--n': '5',
            '--cols': 'v_v=x,i_a=y',
            '--src': 'demo',
            '--out': out_path,
            '--xlog': False,
            '--ylog': False,
            '--append': False,
        }
        opt.update(overrides)
        return opt

    def test_anchors_reject_non_finite_values(self):
        bad_specs = [
            ('nan=0,10=1', False),
            ('0=nan,10=1', False),
            ('0=0,inf=1', False),
            ('0=0,10=-inf', False),
            ('0=0,10=1,nan=0.5', False),
            ('0=0,10=1,5=nan', False),
            ('0=0,10=1,inf=0.5', False),
            ('0=0,10=1,5=-inf', False),
            ('0=1,10=10,nan=3', True),
            ('0=1,10=10,5=inf', True),
        ]
        for spec, is_log in bad_specs:
            with self.subTest(spec=spec, log=is_log):
                with self.assertRaises(SystemExit) as ctx:
                    self.pdf_curve.anchors(spec, is_log, '--x')
                self.assertNotEqual(ctx.exception.code, 0)

    def test_cli_read_rejects_nan_and_inf_check_anchor_without_writing_csv(self):
        cases = [
            ('nan_check_x', ['--x', '50=0,250=10,nan=4', '--y', '340=1e-5,40=1e-2,140=1e-3', '--ylog']),
            ('inf_check_x', ['--x', '50=0,250=10,inf=4', '--y', '340=1e-5,40=1e-2,140=1e-3', '--ylog']),
            ('nan_val_check_y', ['--x', '50=0,250=10,130=4', '--y', '340=1e-5,40=1e-2,140=nan', '--ylog']),
            ('neg_inf_primary_x', ['--x', '-inf=0,250=10', '--y', '340=1e-5,40=1e-2', '--ylog']),
            ('nan_cols_const', ['--x', '50=0,250=10,130=4', '--y', '340=1e-5,40=1e-2,140=1e-3', '--ylog', '--cols', 'vg_v=nan,va_v=x,ia_a=y']),
            ('inf_y_in', ['--x', '50=0,250=10,130=4', '--y', '340=1e-5,40=1e-2,140=1e-3', '--ylog', '--y-in', '1e-4,inf']),
        ]
        for label, extra in cases:
            with self.subTest(case=label):
                out_csv = os.path.join(t, f'a8_{label}.csv')
                if os.path.exists(out_csv):
                    os.remove(out_csv)
                rc, o = run('read', 'g.pdf', '--page', '1', '--line', str(curve), *extra, '--src', 'demo', '--out', out_csv)
                self.assertNotEqual(rc, 0, f'{label} unexpectedly succeeded: {o}')
                self.assertFalse(os.path.exists(out_csv), f'{label} wrote corrupted CSV: {out_csv}')
                self.assertNotIn('Traceback', o)

    def test_do_read_rejects_nan_or_inf_computed_check_error(self):
        lines = [([(50.0, 340.0), (250.0, 40.0)], 2, 1.0)]
        for bad_val in (float('nan'), float('inf'), float('-inf')):
            with self.subTest(pos_return=bad_val):
                out_csv = os.path.join(t, 'a8_mock_err.csv')
                if os.path.exists(out_csv):
                    os.remove(out_csv)
                opt = self._base_opt(out_csv)
                fx = lambda p: p
                fy = lambda p: p
                bad_pos = lambda v: bad_val
                fake_anchors = (fx, bad_pos, [(50.0, 0.0), (250.0, 10.0), (130.0, 4.0)])
                good_anchors = (fy, lambda v: 340.0 - 30.0 * v, [(340.0, 0.0), (40.0, 10.0)])
                with mock.patch.object(self.pdf_curve, 'anchors', side_effect=[fake_anchors, good_anchors]):
                    with self.assertRaises(SystemExit) as ctx:
                        self.pdf_curve.do_read(lines, opt, 'g.pdf', 1)
                self.assertNotEqual(ctx.exception.code, 0)
                self.assertFalse(os.path.exists(out_csv), f'CSV written despite non-finite check error {bad_val}')

    def test_do_read_rejects_non_finite_output_coordinate(self):
        lines = [([(50.0, 340.0), (250.0, 40.0)], 2, 1.0)]
        for bad_out in (float('nan'), float('inf'), float('-inf')):
            with self.subTest(fx_return=bad_out):
                out_csv = os.path.join(t, 'a8_mock_out.csv')
                if os.path.exists(out_csv):
                    os.remove(out_csv)
                opt = self._base_opt(out_csv, **{'--x': '50=0,250=10', '--y': '340=0,40=10'})
                bad_fx = lambda p: bad_out
                good_fy = lambda p: p
                ax = (bad_fx, lambda v: v, [(50.0, 0.0), (250.0, 10.0)])
                ay = (good_fy, lambda v: v, [(340.0, 0.0), (40.0, 10.0)])
                with mock.patch.object(self.pdf_curve, 'anchors', side_effect=[ax, ay]):
                    with self.assertRaises(SystemExit) as ctx:
                        self.pdf_curve.do_read(lines, opt, 'g.pdf', 1)
                self.assertNotEqual(ctx.exception.code, 0)
                self.assertFalse(os.path.exists(out_csv), f'CSV written despite non-finite output {bad_out}')


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
