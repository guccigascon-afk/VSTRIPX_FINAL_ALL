#!/usr/bin/env python3
"""scan_curve.py reads a graph that is a picture: finds the plot, tells a linear axis from a log one, separates the lines, and refuses when the axis is not certain.
The pictures are drawn here from known functions (JPEG noise, tilted page, grid, crossing lines); the axis words come from the test, or from tesseract when it is installed. Usage: test_scan_curve.py [gmk.py]"""
import math, os, shutil, subprocess, sys, tempfile, unittest
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [os.path.join(KIT, 'tools'), os.path.join(KIT, 'tools', 'extra')]
import numpy as np
try:
    from PIL import Image, ImageDraw, ImageFont
    import scan_curve as sc
except ModuleNotFoundError as e:
    if (e.name or '') != 'PIL': raise
    print('NOT RUN: Pillow not installed'); sys.exit(0)
X0, Y0, X1, Y1 = 150, 60, 950, 660


def plot(fns, xr, yr, xlog=False, ylog=False, colors=None, grid=True, noise=0, tilt=0.0, scale=1):
    """-> (RGB picture, axis words [(cx, cy, text)]) of the functions y = f(x)"""
    S = 3; im = Image.new('RGB', (1000 * S, 760 * S), 'white'); d = ImageDraw.Draw(im); font = ImageFont.load_default(26 * S // 2 * 1.4)
    tx = lambda v: X0 + (X1 - X0) * ((math.log10(v / xr[0]) / math.log10(xr[1] / xr[0])) if xlog else (v - xr[0]) / (xr[1] - xr[0]))
    ty = lambda v: Y1 - (Y1 - Y0) * ((math.log10(v / yr[0]) / math.log10(yr[1] / yr[0])) if ylog else (v - yr[0]) / (yr[1] - yr[0]))
    ticks = lambda r, log: [10.0 ** k for k in range(round(math.log10(r[0])), round(math.log10(r[1])) + 1)] if log else [r[0] + (r[1] - r[0]) * k / 4 for k in range(5)]
    minor = lambda r, log: [m * 10.0 ** k for k in range(round(math.log10(r[0])), round(math.log10(r[1]))) for m in range(2, 10)] if log else []
    L = lambda a, b, c, d_, col, w: d.line([a * S, b * S, c * S, d_ * S], fill=col, width=w); words = []
    if grid:
        for v in ticks(xr, xlog) + minor(xr, xlog): L(tx(v), Y0, tx(v), Y1, (170, 170, 170), S)
        for v in ticks(yr, ylog) + minor(yr, ylog): L(X0, ty(v), X1, ty(v), (170, 170, 170), S)
    d.rectangle([X0 * S, Y0 * S, X1 * S, Y1 * S], outline='black', width=2 * S)
    for v in ticks(xr, xlog): words.append((tx(v), Y1 + 24, f'{v:g}'))
    for v in ticks(yr, ylog): words.append((X0 - 40, ty(v), f'{v:g}'))
    for x, y, t in words: d.text((x * S, y * S), t, fill='black', anchor='mm', font=font)
    for k, f in enumerate(fns):
        xs = np.geomspace(*xr, 3000) if xlog else np.linspace(*xr, 3000); pts = [(tx(x) * S, ty(f(x)) * S) for x in xs if yr[0] <= f(x) <= yr[1]]
        d.line(pts, fill=(colors or ['black'] * len(fns))[k], width=3 * S, joint='curve')
    if tilt: im = im.rotate(tilt, Image.BICUBIC, fillcolor='white'); words = [(*rot(x, y, tilt), t) for x, y, t in words]
    a = np.asarray(im.resize((1000, 760), Image.LANCZOS)).astype(int)
    if noise: a = a + np.random.default_rng(1).normal(0, noise, a.shape).astype(int)
    return a.clip(0, 255).astype(np.uint8), words


def rot(x, y, deg): c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg)); return 500 + c * (x - 500) + s * (y - 380), 380 - s * (x - 500) + c * (y - 380)


def worst(line, fns, span, log=False):
    """a read line against the nearest true function: largest vertical miss in % of the axis, measured square to the line where it is steep"""
    out = []
    for f in fns:
        e = []
        for x, y in line:
            h = 1e-4 * (abs(x) or 1); g = lambda q: math.log10(max(f(q), 1e-30)) if log else f(q)
            slope = (g(x + h) - g(x - h)) / (2 * h) * span[0] / span[1]; e.append(abs((math.log10(y) if log else y) - g(x)) / span[1] / math.hypot(1, slope) * 100)
        out.append(max(e))
    return min(out), int(np.argmin(out))


class Scan(unittest.TestCase):
    def test_number(self):
        for t, v in (('10.00m', .01), ('-7.50', -7.5), ('500m', .5), ('1,5', 1.5), ('10k', 1e4), ('2µ', 2e-6), ('-500m[V]', -.5), ('0', 0), ('1M', 1e6), ('O.1', .1), ('−3', -3), ('mA', None), ('1N4148', None), ('', None), ('10-3', None)):
            with self.subTest(t): self.assertEqual(sc.number(t), v)

    def test_axis_kind_is_found(self):
        a = sc.axis([(100, '1'), (300, '10'), (500, '100')]); self.assertTrue(a.log); self.assertAlmostEqual(a(400), 10 ** 1.5, places=3)
        b = sc.axis([(100, '0'), (300, '10'), (500, '20')]); self.assertFalse(b.log); self.assertAlmostEqual(b(400), 15)

    def test_axis_repairs_a_lost_point_and_drops_one_wrong_word(self):
        a = sc.axis([(15, '10.00m'), (177, '500m'), (342, '0.00')]); self.assertAlmostEqual(a(178.5), .005, places=4)
        a = sc.axis([(0, '0'), (100, '1'), (200, '7'), (300, '3'), (400, '4')]); self.assertAlmostEqual(a(200), 2)

    def test_misread_numbers_do_not_make_an_axis(self):
        for words, way in (([(0, '10'), (100, '160'), (200, '1600'), (300, '100600'), (400, '160080')], 1),          # 10 ... 100000, zeros read as sixes: three agree
                           ([(0, '2'), (100, '1.5'), (200, '1'), (300, '0.5'), (400, '0')], 1),                       # -2 ... 0, every minus lost
                           ([(0, '0'), (100, '1'), (200, '8'), (300, '3'), (400, '4.5')], 1),
                           ([(0, '1000'), (100, '100'), (200, '10')], 1),
                           ([(0, '8.000'), (100, '8.001'), (200, '8.002'), (300, '8.003')], 1),                       # a dotted zero read as 8
                           ([(0, '16'), (100, '160'), (200, '1600')], 1)):
            with self.subTest(words): self.assertRaises(sc.Refuse, sc.axis, words, way)
        self.assertAlmostEqual(float(sc.axis([(0, '0'), (100, '-5'), (200, '-10')], 1)(200)), -10, places=6)        # P-channel sheets run this way
        self.assertAlmostEqual(float(sc.axis([(0, '0000'), (100, '0002'), (200, '0004'), (300, '0.006')], 1)(300)), .006, places=6)      # a lost point after a leading zero

    def test_two_readings_of_one_label(self):
        a = sc.axis([(27, '25.'), (27, '00m'), (27, '25.00m'), (278, '44250m'), (278, '12.50m'), (530, '0.00')]); self.assertEqual(a.used, 3); self.assertAlmostEqual(float(a(27)), .025, places=4)

    def test_uncertain_axis_is_refused(self):
        for w in ([(0, '0'), (100, '1')], [(0, '0'), (100, '1'), (200, '7')], [(0, 'x')], []):
            with self.subTest(w), self.assertRaises(sc.Refuse): sc.axis(w)

    def read(self, fns, xr, yr, n=None, limit=0.6, **k):
        img, words = plot(fns, xr, yr, **k); g = sc.read(img, words); self.assertEqual(len(g.lines), n or len(fns)); seen = set()
        span = (xr[1] - xr[0], math.log10(yr[1] / yr[0]) if k.get('ylog') else yr[1] - yr[0])
        if k.get('xlog'): fl = [lambda u, f=f: f(10 ** u) for f in fns]; span = (math.log10(xr[1] / xr[0]), span[1]); lines = [[(math.log10(x), y) for x, y in l] for l in g.lines]
        else: fl, lines = fns, g.lines
        for l in lines:
            self.assertGreater(len(l), 30); e, i = worst(l, fl, span, k.get('ylog')); self.assertLess(e, limit, f'line {i}'); seen.add(i)
        self.assertEqual(len(seen), len(fns)); return g

    def test_plate_family_black_with_grid(self): self.read([lambda x, g=g: .01 * (max(x - 20 * g, 0) / 100) ** 1.5 for g in range(5)], (0, 200), (0, .02), noise=6)

    def test_log_log_with_grid(self):
        g = self.read([lambda x: 1e5 * x ** -1.2 / 10, lambda x: 100 * x ** 0.3], (.1, 100), (10, 1e6), xlog=True, ylog=True); self.assertTrue(g.x.log and g.y.log)

    def test_half_log_diode(self): self.read([lambda x: 1e-5 * math.exp(x * 11.5)], (0, 1), (1e-5, 1), ylog=True)

    def test_tilted_scan(self): self.read([lambda x: .3 * x, lambda x: 8 - .5 * x], (0, 10), (0, 10), tilt=0.7, noise=8, limit=0.8)

    def test_coloured_lines_that_cross(self): self.read([lambda x: x, lambda x: 10 - x, lambda x: 5 + 3 * math.sin(x)], (0, 10), (0, 10), colors=['red', 'blue', (200, 200, 0)])

    def test_two_lines_that_become_one_are_cut_there(self):
        img, words = plot([lambda x: max(0, x - 4), lambda x: max(0, x - 6)], (0, 10), (0, 8)); g = sc.read(img, words); self.assertEqual(len(g.lines), 2)
        self.assertGreater(max(min(p[0] for p in l) for l in g.lines), 5.5)

    def test_line_broken_by_a_gap_is_one_line(self):
        a = np.c_[np.arange(0, 100, 5.0), np.arange(0, 100, 5.0)]; b = a + 110; c = a + [130, 0]; self.assertEqual(sorted(len(q) for q in sc.joined([b, c, a], 30)), [20, 40]); self.assertEqual(len(sc.joined([a, b], 10)), 2)

    def test_labels_are_read_again_one_by_one(self):
        img, words = plot([lambda x: x], (0, 10), (0, 10)); asked = []
        def look(part): asked.append(part.shape); return {0: '0', 1: '2.5', 2: '5', 3: '7.5', 4: '10'}[(len(asked) - 1) % 5]
        g = sc.read(img, [w if w[1] < 670 else (w[0], w[1], '7') for w in words], look); self.assertEqual(len(asked), 5); self.assertAlmostEqual(float(g.x(550)), 5, delta=.05)

    def test_a_point_that_the_reader_lost_is_seen_in_the_ink(self):
        # `.2 .4 .6 .8` read as 2 4 6 8 is a perfect linear axis, ten times too high: only the ink can tell
        for text, read, want in (('.2', '2', .2), ('.75', '75', .75), ('0.4', '04', .4), ('1.5', '15', 1.5), ('-.5', '-5', -.5), ('20', '20', 20), ('4', '4', 4), ('1.5', '1.5', 1.5),
                                 ('0.008', '0.08', None), ('100', '10', None), ('0.02', '0.02', .02)):
            for size in (14, 18, 26):
                with self.subTest(text, size=size):
                    S = 4; im = Image.new('RGB', (100 * S, 40 * S), 'white'); ImageDraw.Draw(im).text((50 * S, 20 * S), text, fill='black', anchor='mm', font=ImageFont.load_default(size * S))
                    if (text, size) == ('100', 14): continue             # its two zeros touch: one piece of ink
                    got = sc.number(sc.with_point(sc.ink_of(np.asarray(im.resize((100, 40), Image.LANCZOS))), read)); self.assertEqual(got, want)

    def test_no_point_seen_is_not_no_point(self):
        def ink(text, pale=0, cut=None, size=26):
            S = 4; im = Image.new('RGB', (100 * S, 40 * S), 'white'); d = ImageDraw.Draw(im); f = ImageFont.load_default(size * S); d.text((50 * S, 20 * S), text, fill='black', anchor='mm', font=f); a = np.asarray(im.resize((100, 40), Image.LANCZOS)).copy(); k = sc.ink_of(a).copy()
            x = np.flatnonzero((k > 90).any(0)); y = np.flatnonzero((k > 90).any(1))
            if pale: k[y[-1] - 2:y[-1] + 1, x[0] - 5:x[0] - 2] = pale      # a point that blur has washed out
            return k if cut is None else k[:, cut:]
        firm = lambda t: t != '' and not isinstance(t, sc.Unsure)
        self.assertTrue(firm(sc.with_point(ink('2'), '2'))); self.assertTrue(firm(sc.with_point(ink('0.4'), '0.4')))
        self.assertFalse(firm(sc.with_point(ink('2', pale=60), '2')), 'a pale spot where the point stands')
        k = ink('1.2'); one = np.flatnonzero((k > 90).any(0)); gap = next(i for i in range(one[0], one[-1]) if not (k[:, i] > 90).any()); self.assertFalse(firm(sc.with_point(ink('1.2', cut=gap), '2')), 'the 1 of 1.2 was cut off')
        self.assertEqual(sc.with_point(ink('5'), '-5'), '', 'a minus that is not printed'); self.assertEqual(sc.with_point(ink('-5'), '5'), '', 'a minus that was lost')
        U = sc.Unsure
        with self.assertRaisesRegex(sc.Refuse, 'have a point'): sc.axis([(0, '0'), (100, U('2')), (200, U('4')), (300, U('6')), (400, '8')], 1)
        with self.assertRaises(sc.Refuse): sc.axis([(0, U('5')), (100, U('10')), (200, U('15')), (300, U('20')), (400, U('25')), (100, '.13'), (200, '.19'), (300, '.20')], 1)      # clear readings that the axis does not use
        with self.assertRaises(sc.Refuse): sc.axis([(0, U('0')), (100, '1'), (200, '2'), (300, U('3')), (100, '1.5'), (200, '2.0'), (400, '3.0')], 1)      # characters of 1.0 1.5 2.0 2.5 3.0, one by one
        self.assertAlmostEqual(sc.axis([(0, '0'), (100, '.2'), (200, U('4')), (300, '.6'), (400, '.8')], 1)(400), .8)

    @unittest.skipUnless(shutil.which('tesseract'), 'NOT RUN: tesseract not installed')
    def test_small_print_on_one_axis_is_refused(self):
        S = 3; im = Image.new('RGB', (1000 * S, 760 * S), 'white'); d = ImageDraw.Draw(im)
        for i in range(5): d.text(((150 + 200 * i) * S, 680 * S), str(i * 10), fill='black', anchor='mm', font=ImageFont.load_default(10 * S)); d.text((105 * S, (660 - 150 * i) * S), str(i * 10), fill='black', anchor='mm', font=ImageFont.load_default(26 * S))
        d.rectangle([150 * S, 60 * S, 950 * S, 660 * S], outline='black', width=2 * S); d.line([(150 * S, 650 * S), (850 * S, 110 * S)], fill='black', width=3 * S); img = np.asarray(im.resize((1000, 760), Image.LANCZOS))
        with self.assertRaisesRegex(sc.Refuse, 'pixels high'): sc.read(img, sc.ocr(img), sc.one_word)

    @unittest.skipUnless(shutil.which('tesseract'), 'NOT RUN: tesseract not installed')
    def test_labels_without_the_zero_before_the_point(self):
        S = 2; right = 0
        for size in (14, 18, 24):
            for lab in (['0', '.2', '.4', '.6', '.8'], ['0', '.1', '.2', '.3', '.4']):
                im = Image.new('RGB', (1000 * S, 760 * S), 'white'); d = ImageDraw.Draw(im); font = ImageFont.load_default(size * S); top = float(lab[4]) * .875
                for i, t in enumerate(lab):
                    x, y = 150 + 200 * i, 660 - 150 * i; d.line([x * S, 60 * S, x * S, 660 * S], fill=(170,) * 3, width=S); d.line([150 * S, y * S, 950 * S, y * S], fill=(170,) * 3, width=S)
                    d.text((x * S, 684 * S), t, fill='black', anchor='mm', font=font); d.text((105 * S, y * S), str(i * 10), fill='black', anchor='mm', font=font)
                d.rectangle([150 * S, 60 * S, 950 * S, 660 * S], outline='black', width=2 * S); d.line([(150 * S, 650 * S), (850 * S, 110 * S)], fill='black', width=3 * S)
                img = np.asarray(im.resize((1000, 760), Image.LANCZOS))
                with self.subTest(size=size, labels=lab):
                    try: g = sc.read(img, sc.ocr(img), sc.one_word)
                    except sc.Refuse: continue
                    self.assertAlmostEqual(max(x for l in g.lines for x, _ in l), top, delta=.03 * top); right += 1
        self.assertGreaterEqual(right, 4, 'graphs read, of 6')

    @unittest.skipUnless(shutil.which('tesseract'), 'NOT RUN: tesseract not installed')
    def test_print_too_small_to_be_sure_is_refused(self):
        img, words = plot([lambda x: x], (0, 8), (0, 8)); small = np.asarray(Image.fromarray(img).resize((420, 319), Image.LANCZOS))
        with self.assertRaisesRegex(sc.Refuse, 'pixels high'): sc.read(small, sc.ocr(small), sc.one_word)
        k = .42; g = sc.read(small, [(x * k, y * k, t) for x, y, t in words]); self.assertAlmostEqual(float(g.x(550 * k)), 4, delta=.05)      # numbers given by hand: the size does not matter

    def test_no_plot(self):
        with self.assertRaises(sc.Refuse): sc.read(np.full((300, 300, 3), 255, np.uint8), [])

    def test_series(self):
        self.assertEqual(sc.series('-0.5:-2:-0.5', 4), [-.5, -1, -1.5, -2]); self.assertEqual(sc.series('0,-1,-3', 3), [0, -1, -3])
        for t, n in (('0,-1', 3), ('0:-2:-1', 4), ('a', 1)):
            with self.subTest(t), self.assertRaises(sc.Refuse): sc.series(t, n)

    @unittest.skipUnless(shutil.which('tesseract'), 'NOT RUN: tesseract not installed')
    def test_whole_way_from_the_picture_alone(self):
        img, _ = plot([lambda x, g=g: .02 * (max(x - 40 * g, 0) / 200) ** 1.5 for g in range(3)], (0, 200), (0, .02)); td = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, td, True)
        Image.fromarray(img).save(os.path.join(td, 'p.png'))
        r = subprocess.run([sys.executable, '-I', os.path.join(KIT, 'tools', 'extra', 'scan_curve.py'), 'p.png', '--src', 's1', '--cols', 'vg_v=line,va_v=x,ia_a=y', '--series', '0,-1,-2', '--out', 'o.csv'], cwd=td, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); 
        with open(os.path.join(td, 'o.csv'), encoding='utf-8') as fh: t = fh.read()
        self.assertTrue(t.startswith('# src=s1 page=1 method=plot tool=scan_curve'), t[:90]); self.assertIn('\nvg_v,va_v,ia_a\n', t)
        rows = np.array([[float(v) for v in l.split(',')] for l in t.splitlines() if l[:1] in '-0123456789']); self.assertEqual(sorted(set(rows[:, 0])), [-2, -1, 0]); self.assertTrue(os.path.isfile(os.path.join(td, 'o.overlay.png')))
        self.assertLess(np.abs(rows[:, 2] - .02 * (np.maximum(rows[:, 1] + 40 * rows[:, 0], 0) / 200) ** 1.5).max(), 2e-4)


if __name__ == '__main__': unittest.main(argv=sys.argv[:1])
