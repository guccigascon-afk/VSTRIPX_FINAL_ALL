#!/usr/bin/env python3
"""scan_curve.py — read the lines of a graph that is a picture (scan, screenshot, picture inside a PDF) into the CSV of fit_curve.py. Nobody types a pixel.
It finds the plot, reads the axis numbers (tesseract), tells a linear axis from a log one, follows every line, and draws what it read over the picture (<out>.overlay.png).

  python3 -I scan_curve.py <picture.png|.jpg> --src SRC_ID --out FILE.csv [options]
  python3 -I scan_curve.py <sheet.pdf> --page N [--image K] --src SRC_ID --out FILE.csv [options]       without --image: lists the pictures of the page, or takes the only one
      --box x0,y0,x1,y1   the part of the picture (pixels) with one graph and its axis numbers
      --cols     name=x|y|line|number per CSV column, default v_v=x,i_a=y; plate lines of a tube: --cols vg_v=line,va_v=x,ia_a=y
      --series   the value of each line, left to right: 0,-1,-2 or first:last:step
      --lines    1,3,4    keep these lines (numbers of the report)
      --x-unit, --y-unit  factor on the axis numbers (an axis in mA: --y-unit 1e-3)
      --words    FILE.tsv `x<TAB>y<TAB>number` (pixels in the box): axis numbers when tesseract is not installed or misread them
      --n 60     points per line

It refuses (rc 1) instead of guessing: fewer than 3 axis numbers that agree, print under 10 pixels high, no plot, a number of lines that --series does not fit. Where two lines run into one, both are cut.
A leaning or sheared scan is made straight first. On squared paper (15 printed lines or more each way) the paper is taken out by a morphological opening: a curve must be drawn thicker than the paper; where it is not, it is left out, so count the lines in the overlay.
A PDF that draws its lines (vector): pdf_curve.py is exact, use that one."""
import math, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import numpy as np
SUFFIX = {'': 1.0, 'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'm': 1e-3, 'k': 1e3, 'K': 1e3, 'M': 1e6, 'G': 1e9}
FIT = 0.006             # an axis number may lie this part of the axis off the scale of the others
os.environ.setdefault('OMP_THREAD_LIMIT', '1')      # tesseract on small words: its threads wait for each other, slower by several times on a busy computer
MIN_HIGH = 12           # pixels of ink: under this height the reader mistakes digits and drops points, and the ink is too coarse to tell (12 drawn graphs that an earlier state read wrong: 9 have print under 12 on one axis)
MIN_SPAN = 0.2          # a line shorter than this part of the plot is an arrow, a letter or a leader


class Refuse(Exception): pass


# ---- axis
def number(text):
    """-> the value of an axis word (10.00m, -500m[V], 1,5, 2µ), or None"""
    t = text.strip().replace('−', '-').replace('–', '-').replace('µ', 'u').replace('μ', 'u')
    if re.match(r'^[-+]?[Oo][.,]\d', t): t = re.sub(r'[Oo]', '0', t, count=1)
    t = re.sub(r'^([-+]?0)(?=\d+$)', r'\1.', t)             # 0002 = 0.002, the point is lost
    m = re.fullmatch(r'([-+]?\d*[.,]?\d+)\.?([pnumkKMG]?)(?:\s*\[?(?:V|A|Hz|W|Ω|ohm)\]?)?', t)
    return float(m.group(1).replace(',', '.')) * SUFFIX[m.group(2)] if m else None


class Axis:
    def __init__(self, a, b, log, used): self.a, self.b, self.log, self.used = a, b, log, used
    def __call__(self, p):
        v = self.a + self.b * np.asarray(p, float); return 10.0 ** v if self.log else v


class Unsure(str):
    """a number whose point the ink neither shows nor rules out: it may support an axis, it cannot fix its power of ten"""


def with_point(ink, text, raw=None):
    """the text of one number, with the decimal point that the reader dropped put back where the ink shows one; '' = the ink and the text do not agree (a digit or a minus is missing, or one too many).
    `.2 .4 .6 .8` read as 2 4 6 8 lies on a perfect axis, ten times too high: no later check can see it. So "no point" needs clean paper at the foot of the digits, else the number is Unsure.
    raw = the same part of the picture with what stands beside the number"""
    if number(text) is None: return text
    from scipy import ndimage
    q = ndimage.find_objects(ndimage.label(ink > 90, np.ones((3, 3)))[0]); high = max((r.stop - r.start for r, _ in q), default=0)
    tall = sorted(((r, c) for r, c in q if r.stop - r.start >= .7 * high), key=lambda t: t[1].start); raw = np.asarray(ink if raw is None else raw, float)
    if high < 6: return Unsure(text)
    if len(tall) > len(re.findall(r'\w', text)): return ''      # 0.008 read as 0.08; characters that touch are one piece of ink, so fewer pieces say nothing
    foot = float(np.median([r.stop for r, _ in tall])); x0, x1 = tall[0][1].start, max(c.stop for _, c in tall)
    minus = any(r.stop - r.start <= .35 * high and c.stop - c.start >= .25 * high and x0 - high <= c.start and c.stop <= x0 + 1 and .25 * high <= foot - (r.start + r.stop) / 2 <= .75 * high for r, c in q)
    if minus != (text.strip()[0] in '-−–'): return ''
    dots = [(c.start + c.stop) / 2 for r, c in q if r.stop - r.start <= .3 * high and c.stop - c.start <= .35 * high and abs(r.stop - foot) <= .15 * high + 1 and x0 - high <= c.start and c.stop <= x1]
    sign, digits = re.match(r'([-+−–]?)(.*)', text.strip()).groups(); left = sum((c.start + c.stop) / 2 < dots[0] for _, c in tall) if dots else 0; whole = len(tall) == len(re.findall(r'[0-9kKMG]', text))      # m, u, n and p are low letters
    beside = np.r_[raw[max(int(foot - high), 0):int(foot), max(int(x0 - .9 * high), 0):max(x0 - 1, 0)].max(0, initial=0) > 90]
    if not minus and not dots and beside.any(): return Unsure(text)      # something stands close by: a digit that was cut off?
    if dots and not left:      # .2: nothing may stand before the point, or it is the tail of 1.2
        a = int(min(c.start for r, c in q if (c.start + c.stop) / 2 == dots[0])) - 1; a -= round(.4 * high) if minus else 0
        if a < .9 * high or raw[max(int(foot - high), 0):int(foot), max(int(a - .9 * high), 0):a].max(initial=0) > 90 and not minus: return Unsure(text)
    if re.search(r'[.,]', digits): return text if len(dots) == 1 and whole and left == re.search(r'[.,]', digits).start() else Unsure(text)
    if dots:
        n = len(re.match(r'\d*', digits).group())
        return '' if len(dots) > 1 or left and len(tall) != len(digits) or left > n or left == len(digits) else f'{sign}{digits[:left]}.{digits[left:]}'
    peak = float(max(raw[r, c].max() for r, c in tall)); f0, f1 = max(int(foot - .22 * high), 0), int(foot) + 1; m0, m1 = max(int(foot - .75 * high), 0), max(int(foot - .4 * high), 1)
    for a, b in [(max(int(x0 - .5 * high), 0), x0 - 1)] + [(c.stop, d.start) for (_, c), (_, d) in zip(tall, tall[1:])]:
        if b > a and raw[f0:f1, a:b].max() - raw[m0:m1, a:b].max() > .12 * peak: return Unsure(text)      # a pale spot where a point would stand
    return text if whole else Unsure(text)


def round_number(v):
    """1.6 or 1.06 times a power of ten is no label of a log scale"""
    m = v / 10.0 ** math.floor(math.log10(v) + 1e-9); return abs(m * 2 - round(m * 2)) < 1e-6


def axis(words, way=0):
    """[(position, text)] -> Axis. At least 3 numbers must lie on one scale; a point that OCR lost (500m for 5.00m) is put back when that makes a third one fit.
    Several texts at one position are several readings of one label. way = +1 / -1: the numbers grow / fall with the position, unless they are negative."""
    sure = {(float(p), number(t)) for p, t in words if not isinstance(t, Unsure) and number(t)}; pts = [(float(p), v, bool(re.search(r'[.,]', t))) for p, t in words for v in [number(t)] if v is not None]
    if len({p for p, _, _ in pts}) < 3: raise Refuse(f'{len(pts)} axis number(s) read, 3 are needed: {[t for _, t in words][:12]}')
    span = max(p for p, _, _ in pts) - min(p for p, _, _ in pts); best = []
    for log in (False, True):
        f = (lambda v: math.log10(v)) if log else (lambda v: v)
        for i, (p, v, _) in enumerate(pts):
            for q, w, _ in pts[i + 1:]:
                if abs(p - q) < 0.1 * span or v == w or log and (v <= 0 or w <= 0): continue
                b = (f(w) - f(v)) / (q - p); a = f(v) - b * p; good, mended = [], 0
                for r, u, dot in pts:
                    for k in (0, 1, 2, 3) if not dot and u else (0,):
                        x = u / 10 ** k
                        if (not log or x > 0) and abs((f(x) - a) / b - r) <= FIT * span: good.append((r, f(x))); mended += k > 0; break
                if len({r for r, _ in good}) >= 3 and len(good) - mended >= 2 and (not log or all(round_number(10.0 ** v) for _, v in good)): best.append((len({r for r, _ in good}) - 1.5 * mended, not log, good, log))
    if not best: raise Refuse(f'the axis numbers do not lie on one linear or log scale: {[(round(p), v) for p, v, _ in pts]}')
    best.sort(key=lambda t: (-t[0], not t[1])); n, _, good, log = best[0]
    b, a = np.polyfit([p for p, _ in good], [v for _, v in good], 1)
    for m, _, other, lg in best[1:]:                    # as many numbers on another scale: the picture does not say which one
        if m == n and (lg != log or np.abs(np.polyval(np.polyfit([p for p, _ in other], [v for _, v in other], 1), [p for p, _ in good]) - [v for _, v in good]).max() > 0.02 * abs(b) * span):
            raise Refuse(f'two scales fit the axis numbers equally well: {[(round(p), v) for p, v, _ in pts]}')
    here, all_ = len({p for p, _ in good}), len({p for p, _, _ in pts})
    if way and b * way < 0 and (log or min(v for _, v in good) >= 0): raise Refuse(f'the axis runs backwards, were minus signs lost? {[(round(p), v) for p, v, _ in pts]} (if it is right, give the numbers with --words)')
    if not log and max(v for _, v in good) - min(v for _, v in good) < .02 * max(abs(v) for _, v in good): raise Refuse(f'the axis numbers differ in their last digits only, was a zero misread? {[(round(p), v) for p, v, _ in pts]}')
    known = [p for p, v in good if log or abs(v) > 1e-9 * abs(b) * span]; held = {(p, round(v, 9)) for p, v in good}; firm = len({p for p, v in sure if (p, round(math.log10(v) if log and v > 0 else v, 9)) in held} & set(known))      # the reading itself is clear, not another one at the same place
    at = lambda v: (((math.log10(v) if v > 0 else math.inf) if log else v) - a) / b; against = sorted({(round(p), v) for p, v in sure if abs(at(v) - p) > 2 * FIT * span})
    if way and against: raise Refuse(f'clear number(s) that do not fit the scale of the others: {against} in {[(round(p), v) for p, v, _ in pts]}: a sharper or larger scan, or give the numbers with --words')      # single characters of 1.0 1.5 2.0 make a scale of their own
    if way and (firm < 2 or firm < .6 * len(set(known))): raise Refuse(f'the print does not show whether the axis numbers have a point ({firm} of {len(set(known))} are clear): {[(round(p), v) for p, v, _ in pts]}: a sharper or larger scan, or give the numbers with --words')
    if here < 0.8 * all_: raise Refuse(f'only {here} of {all_} axis numbers lie on one scale: {[(round(p), v) for p, v, _ in pts]}')
    out = Axis(a, b, log, here); out.at = sorted({p for p, _ in good}); return out


def series(text, n):
    try:
        if ':' in text:
            a, b, s = (float(v) for v in text.split(':'))
            if not all(math.isfinite(v) for v in (a, b, s)): raise ValueError(f'--series {text!r} contains non-finite value(s)')
            k = (b - a) / s; out = [round(a + s * i, 9) for i in range(int(round(k)) + 1)] if abs(k - round(k)) < 1e-6 else []
        else:
            out = [float(v) for v in text.split(',')]
            if any(not math.isfinite(v) for v in out): raise ValueError(f'--series {text!r} contains non-finite value(s)')
    except ZeroDivisionError: raise Refuse(f'--series {text!r} is not a list of numbers or first:last:step')
    except ValueError as e:
        if 'non-finite' in str(e): raise
        raise Refuse(f'--series {text!r} is not a list of numbers or first:last:step')
    if any(not math.isfinite(v) for v in out): raise ValueError(f'--series {text!r} contains non-finite value(s)')
    if len(out) != n: raise Refuse(f'--series gives {len(out)} value(s), the picture has {n} line(s)')
    return out


# ---- picture
def ink_of(img):
    """darkness or colour of every pixel against the paper, 0..255"""
    a = img[..., :3].astype(np.int16); paper = np.median(a.reshape(-1, 3), axis=0); return np.abs(a - paper).max(axis=2).astype(np.uint8)


def tilt_of(ink):
    """degrees the page must be turned: long lines fall into one row only when it is straight"""
    from PIL import Image
    s = max(1, max(ink.shape) // 900); im = Image.fromarray(((ink > 70) * 255).astype(np.uint8)).reduce(s) if s > 1 else Image.fromarray(((ink > 70) * 255).astype(np.uint8))
    def score(d):
        r = np.asarray(im.rotate(d, Image.BILINEAR), float); return (r.sum(1) ** 2).sum() + (r.sum(0) ** 2).sum()
    c = max(np.arange(-2, 2.01, .25), key=score); return float(max(np.arange(c - .25, c + .26, .05), key=score))


def lean_of(ink):
    """slope (pixels per pixel) that is left in the rows after tilt_of: a scan is often sheared, so rows and columns lean by different amounts. 0 = straight, or the ink does not show it"""
    h, w = ink.shape; k = max(w // 24, 1); part = np.add.reduceat((ink > 90).astype(float), np.arange(0, w - k + 1, k), axis=1); x = (np.arange(part.shape[1]) + .5) * k - w / 2; y = np.arange(h)
    sharp = lambda q: float((np.diff(sum(np.interp(y + q * x_, y, part[:, i]) for i, x_ in enumerate(x))) ** 2).sum())
    q = max(np.arange(-.012, .0121, .001), key=sharp); q = float(max(np.arange(q - .001, q + .00101, .00025), key=sharp)); return q if abs(q) * w > 2 and sharp(q) > 1.1 * sharp(0.0) else 0.0


def unlean(img, words, row, col):
    """the picture and its words with the rows and the columns made straight"""
    from PIL import Image
    h, w = img.shape[:2]; paper = tuple(int(v) for v in np.median(img[..., :3].reshape(-1, 3), axis=0)); cx, cy = w / 2, h / 2      # source = (x + col (y - cy), y + row (x - cx))
    out = np.asarray(Image.fromarray(img[..., :3]).transform((w, h), Image.AFFINE, (1, col, -col * cy, row, 1, -row * cx), Image.BICUBIC, fillcolor=paper)); d = 1 - row * col
    return out, [(cx + (q[0] - cx - col * (q[1] - cy)) / d, cy + (q[1] - cy - row * (q[0] - cx)) / d, *q[2:]) for q in words]


def runs(on, gap=0):
    """[(start, end)] of the true stretches of a 1-D mask, end not included"""
    i = np.flatnonzero(on)
    if not len(i): return []
    cut = np.flatnonzero(np.diff(i) > gap + 1); return list(zip(i[np.r_[0, cut + 1]], i[np.r_[cut, len(i) - 1]] + 1))


def long_lines(mask, part):
    """-> [(position, start, end, thickness)] of the horizontal lines longer than `part` of the picture"""
    h, w = mask.shape; out = []
    for y in np.flatnonzero(mask.sum(1) > part * w):
        r = max(runs(mask[y], 3), key=lambda q: q[1] - q[0])
        if r[1] - r[0] > part * w: out.append((y, *r))
    groups = []
    for y, a, b in out:
        if groups and y - groups[-1][-1][0] <= 1: groups[-1].append((y, a, b))
        else: groups.append([(y, a, b)])
    return [(float(np.mean([g[0] for g in q])), min(g[1] for g in q), max(g[2] for g in q), len(q)) for q in groups]


def squared(m):
    """(rows, columns) of the printed lines of squared paper, a mean position each; None = fewer than 15 lines one way"""
    out = []
    for a in (m, m.T):
        q = [(s + e - 1) / 2 for s, e in runs(a.sum(1) > .3 * a.shape[1]) if e - s < 12]
        if len(q) < 15: return None
        lines = [a[max(int(v) - 1, 0):int(v) + 3].any(0) for v in q]; lo, hi = np.median([max(runs(l, .03 * len(l)), key=lambda r: r[1] - r[0]) for l in lines], axis=0).astype(int); n = max((hi - lo) // 10, 1); own = [l[lo:hi].mean() > .5 and l[lo:lo + n].any() and l[hi - n:hi].any() for l in lines]
        while len(q) > 2 and not own[0]: del q[0], own[0]            # a line beside the paper (the frame of a title) covers a part of the width only
        while len(q) > 2 and not own[-1]: del q[-1], own[-1]
        out.append(q)
    return out if min(map(len, out)) >= 15 else None


def frame(ink, words):
    """-> (left, top, right, bottom): the axis lines that have numbers right outside them; on squared paper the outer lines of the paper"""
    m = ink > 90; paper = squared(m)
    if paper: (t, *_, b), (l, *_, r) = paper; return int(round(l)), int(round(t)), int(round(r)), int(round(b))
    H = long_lines(m, .3); V = long_lines(m.T, .3); num = [(x, y) for x, y, t in words if number(t) is not None]
    below = lambda h: len({round(x / 8) for x, y in num if h[0] < y < h[0] + .15 * m.shape[0] + 15 and h[1] - 40 < x < h[2] + 40})
    beside = lambda v: len({round(y / 8) for x, y in num if v[0] - .2 * m.shape[1] - 15 < x < v[0] and v[1] - 25 < y < v[2] + 25})
    H = [h for h in H if below(h) >= 2]; V = [v for v in V if beside(v) >= 2]
    if not H or not V: raise Refuse(f'no plot found: {len(long_lines(m, .3))} long horizontal and {len(long_lines(m.T, .3))} long vertical line(s), {len(num)} number(s) read')
    v = min((v for v in V if beside(v) == max(map(beside, V))), key=lambda q: q[0]); h = max((h for h in H if below(h) == max(map(below, H))), key=lambda q: q[0])
    return int(round(v[0])), int(v[1]), int(h[2]) - 1, int(round(h[0]))


def ticks(ink, at, a, b, side):
    """positions of the tick marks and grid lines that cross the axis line `at`, between a and b (ink given with the axis horizontal); side = +1: the plot lies above"""
    m = ink > 60; t = 4
    found = [r for s in (-1, 1) for r in runs(m[max(at + s * t, 0):at + s * t + 1, a - 3:b + 4].any(0) & m[max(at + s * (t + 2), 0):at + s * (t + 2) + 1, a - 3:b + 4].any(0)) if r[1] - r[0] <= 6]
    return sorted((p + q - 1) / 2 + a - 3 for p, q in found)


def snap(p, tk, reach):
    near = [t for t in tk if abs(t - p) <= reach]; return min(near, key=lambda t: abs(t - p)) if near else p


def without_grid(ink, box, on):
    """the ink inside the plot, grid lines taken out: a straight row or column inked over a third of the plot, kept where a line crosses it"""
    x0, y0, x1, y1 = box; m = ink[y0:y1 + 1, x0:x1 + 1] > on; out = m.copy()
    for a, o in ((m, out), (m.T, out.T)):
        n = a.shape[1]; cover = a.sum(1) / n; local = np.array([np.median(cover[max(0, i - 9):i + 10]) for i in range(len(cover))])
        for s, e in runs((cover > .3) & (cover > local + .2)):
            if e - s > 7: continue
            s, e = max(s - 1, 0), min(e + 1, a.shape[0]); up, dn = a[max(s - 2, 0):s].any(0) if s else np.zeros(n, bool), a[e:e + 2].any(0) if e < a.shape[0] else np.zeros(n, bool)
            grow = lambda q: np.convolve(q, np.ones(5), 'same') > 0
            o[s:e] &= grow(up) & grow(dn)
    return out


def thicker_than_grid(ink, box, on):
    """the ink inside a plot on squared paper, opened with the smallest disc that no printed line of the paper holds: a curve drawn thicker than the paper stays whole, also where the paper crosses it.
    None = not such paper. Refused when the curves are no thicker than the paper: what is left cannot be told apart at a crossing"""
    from scipy import ndimage
    x0, y0, x1, y1 = box; sub = ink[y0:y1 + 1, x0:x1 + 1]; grid = squared(sub > on)
    if not grid: return None
    big = ndimage.zoom(sub.astype(np.float32), 2, order=1) > 128; h, w = big.shape; rows, cols = (np.array([int(round(2 * v)) for v in q[1:-1]]) for q in grid)
    def opened(m, r): core = ndimage.distance_transform_edt(m) > r; return ndimage.distance_transform_edt(~core) <= r if core.any() else core
    def left(o, y=0, x=0): return max(np.mean([o[p - y].mean() for p in rows if y <= p < y + o.shape[0]]), np.mean([o[:, p - x].mean() for p in cols if x <= p < x + o.shape[1]]))      # how much of the paper is still there
    y, x = h // 3, w // 3; mid = big[y:2 * y, x:2 * x]                  # the middle of the plot tells the size of the disc, the whole plot confirms it
    for r in np.arange(1.5, 9.1, .5):
        if left(opened(mid, r), y, x) > .1: continue
        o = opened(big, r)
        if not o.any(): break
        if left(o) > .1: continue
        o = ndimage.binary_closing(o, np.ones((5, 5)), iterations=2)[::2, ::2][:sub.shape[0], :sub.shape[1]]; lab, _ = ndimage.label(o, np.ones((3, 3)))
        part = [max((q[0].stop - q[0].start) / o.shape[0], (q[1].stop - q[1].start) / o.shape[1]) for q in ndimage.find_objects(lab)]
        if max(part, default=0) < MIN_SPAN: break
        return np.isin(lab, [i + 1 for i, v in enumerate(part) if v > .02])
    raise Refuse('squared paper, and the curves are drawn no thicker than its lines: use WebPlotDigitizer (kit/TOOLS.md)')


# ---- lines
def follow(W, rgb, p, d, r=5.0):
    """walk along a line from p in direction d (radians) -> points. W = weight of ink, rgb = picture; colour decides where two lines meet"""
    h, w = W.shape; path = [p]; hist = [d]; col = None; fan = np.radians(np.arange(-58, 58.1, 2.0))
    while len(path) < 6000:
        d = math.atan2(np.mean(np.sin(hist[-5:])), np.mean(np.cos(hist[-5:]))); turn = 0.0
        if len(hist) > 10: a = math.atan2(np.mean(np.sin(hist[-10:-5])), np.mean(np.cos(hist[-10:-5]))); turn = (d - a + math.pi) % (2 * math.pi) - math.pi; turn = max(-.12, min(.12, turn * .5))
        step = None
        for reach in (r, 1.6 * r, 2.4 * r, 3.4 * r):
            th = d + turn + (fan if reach < 2 * r else fan[np.abs(fan) < .35]); xs, ys = p[0] + reach * np.cos(th), p[1] + reach * np.sin(th); xi, yi = np.rint(xs).astype(int), np.rint(ys).astype(int)
            ok = (xi >= 0) & (xi < w) & (yi >= 0) & (yi < h); v = np.zeros(len(th)); v[ok] = W[yi[ok], xi[ok]]
            if col is not None and v.any():
                c = np.zeros(len(th)); c[ok] = np.abs(rgb[yi[ok], xi[ok]].astype(float) - col).max(1); same = (v > 0) & (c < 70)
                if same.sum() >= 2: v = np.where(same, v, 0)
            g = runs(v > 0, 1)
            if not g: continue
            mid = [(float(np.average(th[a:b], weights=v[a:b] + 1e-9)), a, b) for a, b in g]; t, a, b = min(mid, key=lambda q: abs(q[0] - d - turn))
            if (b - a) * math.radians(2) * reach > 14: t = max(th[a], min(th[b - 1], d + turn))      # a wide blob is a crossing: go straight on
            step = (t, reach); break
        if step is None: break
        t, reach = step; p = (p[0] + reach * math.cos(t), p[1] + reach * math.sin(t)); hist.append(t); path.append(p)
        x, y = int(round(p[0])), int(round(p[1]))
        if not (0 <= x < w and 0 <= y < h): break
        if W[y, x] > 120: c = rgb[y, x].astype(float); col = c if col is None else .9 * col + .1 * c
        if len(path) > 40 and math.hypot(p[0] - path[-20][0], p[1] - path[-20][1]) < 5 * r: break       # going round in a circle
    return path


def centre(W, path):
    """move every point to the middle of the ink square to the line"""
    P = np.array(path); T = np.gradient(P, axis=0); T /= np.maximum(np.hypot(*T.T), 1e-9)[:, None]; N = np.c_[-T[:, 1], T[:, 0]]; o = np.arange(-4, 4.01, .5); h, w = W.shape; out = []
    for p, n in zip(P, N):
        q = p + o[:, None] * n; x, y = q.T; xi, yi = np.floor(x).astype(int), np.floor(y).astype(int); ok = (xi >= 0) & (xi < w - 1) & (yi >= 0) & (yi < h - 1); v = np.zeros(len(o))
        fx, fy = x[ok] - xi[ok], y[ok] - yi[ok]; a, b = xi[ok], yi[ok]
        v[ok] = W[b, a] * (1 - fx) * (1 - fy) + W[b, a + 1] * fx * (1 - fy) + W[b + 1, a] * (1 - fx) * fy + W[b + 1, a + 1] * fx * fy
        g = [r for r in runs(v > 40) if r[0] <= 10 and r[1] >= 7]
        if len(g) == 1 and g[0][0] > 0 and g[0][1] < len(o): s, e = g[0]; out.append(p + n * np.average(o[s:e], weights=v[s:e]))
        else: out.append(p)
    return np.array(out)


def trace(ink, rgb, box, words):
    """-> [array of points (x, y) in the picture], left to right by where they leave the plot"""
    from scipy import ndimage
    x0, y0, x1, y1 = box; sub = ink[y0:y1 + 1, x0:x1 + 1]; m = thicker_than_grid(ink, box, 60); piece = MIN_SPAN if m is None else .04; m = without_grid(ink, box, 60) if m is None else m; h, w = m.shape      # squared paper cuts a flat line into pieces: join them first, then ask for the length
    k = 4; m[:k] = m[-k:] = False; m[:, :k] = m[:, -k:] = False
    for wx, wy, ww, wh in words:                        # words inside the plot are no lines
        a, b, c, d = int(wx - x0 - ww / 2 - 2), int(wy - y0 - wh / 2 - 2), int(wx - x0 + ww / 2 + 3), int(wy - y0 + wh / 2 + 3)
        if c > 0 and d > 0 and a < w and b < h: m[max(b, 0):d, max(a, 0):c] = False
    lab, n = ndimage.label(m, np.ones((3, 3))); size = np.bincount(lab.ravel()); m &= size[lab] >= 12
    W = np.where(m, sub, 0).astype(float); RGB = rgb[y0:y1 + 1, x0:x1 + 1, :3]; left = m.copy(); found = []; yy, xx = np.mgrid[:h, :w]
    def seeds():
        e = k + 2
        for line, make, d in ((m[:, w - 1 - e] & left[:, w - 1 - e], lambda q: (w - 1 - e, q), math.pi), (m[e] & left[e], lambda q: (q, e), math.pi / 2),
                              (m[:, e] & left[:, e], lambda q: (e, q), 0.0), (m[h - 1 - e] & left[h - 1 - e], lambda q: (q, h - 1 - e), -math.pi / 2)):
            for a, b in runs(line):
                if b - a < 40: yield make((a + b - 1) / 2), d
        lab, n = ndimage.label(ndimage.binary_closing(left, np.ones((3, 3)), iterations=2), np.ones((3, 3)))
        for i, sl in enumerate(ndimage.find_objects(lab)):
            if sl and max((sl[0].stop - sl[0].start) / h, (sl[1].stop - sl[1].start) / w) > piece:
                ys, xs = np.nonzero((lab[sl] == i + 1) & left[sl]); ys, xs = ys + sl[0].start, xs + sl[1].start
                if len(xs) < 12: continue
                for j in (int(np.argmax(xs)), int(np.argmin(ys)), int(np.argmin(xs))):
                    near = np.hypot(xs - xs[j], ys - ys[j]) < 14; yield (float(xs[j]), float(ys[j])), math.atan2(ys[near].mean() - ys[j], xs[near].mean() - xs[j])
    for _ in range(200):
        for p, d in seeds():
            if not left[int(p[1]), int(p[0])]: continue
            best = None
            for dd in (0, .7, -.7, 1.2, -1.2):          # the first step looks for the direction of the line
                q = follow(W, RGB, p, d + dd); L = sum(math.dist(a, b) for a, b in zip(q, q[1:])); fresh = np.mean([left[min(max(int(round(y)), 0), h - 1), min(max(int(round(x)), 0), w - 1)] for x, y in q])
                if best and best[2] > .8 and best[0] > .4 * min(w, h): break
                if best is None or L * fresh > best[0] * 1.02: best = (L * fresh, q, fresh)
            q = np.array(best[1]); left[max(int(p[1]) - 3, 0):int(p[1]) + 4, max(int(p[0]) - 3, 0):int(p[0]) + 4] = False
            if len(q) < 8 or max(np.ptp(q[:, 0]) / w, np.ptp(q[:, 1]) / h) < piece or best[2] < .35: continue
            q = centre(W, q); ink_ = [m[max(int(y) - 1, 0):int(y) + 3, max(int(x) - 1, 0):int(x) + 3].any() for x, y in q]
            if np.mean(ink_) < .75: continue            # a dotted grid line
            f = np.linspace(0, 1, 4); dense = np.concatenate([a + (b - a) * f[:, None] for a, b in zip(q, q[1:])])
            for x, y in dense: a, b = int(round(x)), int(round(y)); left[max(b - 4, 0):b + 5, max(a - 4, 0):a + 5] = False
            found.append(q); break
        else: break
    return [q + [x0, y0] for q in cut_merged([q for q in joined(found, .06 * max(w, h)) if max(np.ptp(q[:, 0]) / w, np.ptp(q[:, 1]) / h) >= MIN_SPAN])]


def joined(lines, reach):
    """pieces of one line, broken by a grid line or a word: end to end, both pointing at each other"""
    lines = list(lines)
    def way(q, end): a, b = (q[-1], q[max(-9, -len(q))]) if end else (q[0], q[min(8, len(q) - 1)]); return a, (a - b) / max(np.hypot(*(a - b)), 1e-9)
    while True:
        best = None
        for i in range(len(lines)):
            for j in range(i + 1, len(lines)):
                for e in (0, 1):
                    for f in (0, 1):
                        (p, u), (q, v) = way(lines[i], e), way(lines[j], f); g = q - p; L = float(np.hypot(*g))
                        if 0 < L <= reach and u @ g > .97 * L and -(v @ g) > .97 * L and (best is None or L < best[0]): best = (L, i, j, e, f)
        if not best: return lines
        _, i, j, e, f = best; a = lines[i] if e else lines[i][::-1]; b = lines[j][::-1] if f else lines[j]; lines[i] = np.concatenate([a, b]); del lines[j]


def cut_merged(lines, near=3.0, long=12):
    """two lines that lie on each other to the end of one of them: that part belongs to neither"""
    keep = [np.ones(len(q), bool) for q in lines]
    for i, a in enumerate(lines):
        for j, b in enumerate(lines):
            if i == j: continue
            seg0, seg1 = b[:-1], b[1:]; dv = seg1 - seg0; u = np.clip(((a[:, None] - seg0) * dv).sum(2) / np.maximum((dv ** 2).sum(1), 1e-9), 0, 1)
            close = np.hypot(*np.moveaxis(a[:, None] - seg0 - u[..., None] * dv, 2, 0)).min(1) < near
            for s, e in runs(close, 2):
                if e - s >= long: keep[i][s:] = False if e >= len(a) - 3 else keep[i][s:]; keep[i][:e] = False if s <= 3 else keep[i][:e]
    return [q[k] for q, k in zip(lines, keep) if k.sum() >= 8]


class Graph: pass


def labels(img, ink, box, side, look, gap=.35):
    """the axis labels one by one: every group of ink in the strip outside the axis, read alone -> [(position, text)]; without `look`: how high the print is in the ink, [] = none"""
    x0, y0, x1, y1 = box; h, w = ink.shape; m = ink > 90
    if side == 'x': a, b, c, d = max(x0 - 60, 0), y1 + 6, min(x1 + 60, w), min(y1 + int(.12 * h) + 12, h)
    else: a, b, c, d = max(x0 - int(.12 * w) - 12, 0), max(y0 - 20, 0), x0 - 6, min(y1 + 20, h)
    from scipy import ndimage
    far = [i for i in range(a, c) if m[b:d, i].mean() > .8] if side == 'y' else [i for i in range(b, d) if m[i, a:c].mean() > .8]      # a box drawn round the whole graph ends the strip
    if far and side == 'y': a = far[-1] + 2
    elif far: d = far[0] - 1
    lab, _ = ndimage.label(m[b:d, a:c], np.ones((3, 3))); part = lab > 0; tick = np.unique(lab[:2] if side == 'x' else lab[:, -2:]); part &= ~np.isin(lab, tick)      # tick marks start at the axis
    img = img.copy(); img[b:d, a:c][np.isin(lab, tick[tick > 0])] = np.median(img[..., :3].reshape(-1, 3), axis=0)
    part = ndimage.label(part, np.ones((3, 3)))[0]; tall = [q.stop - q.start for q, _ in ndimage.find_objects(part) if q.stop - q.start >= 6]; out = []
    if not tall: return out
    high = float(np.median(tall))
    if look is None: return high
    g = max(1, round(gap * high)); word, _ = ndimage.label(ndimage.binary_dilation(part > 0, np.ones((1, 2 * g + 1))) , np.ones((3, 3)))
    clean = np.where(np.isin(lab, tick[tick > 0]), 0, ink[b:d, a:c])
    for n, (r, q) in enumerate(ndimage.find_objects(word), 1):
        if not .6 * high <= r.stop - r.start <= 1.9 * high: continue
        t = look(img[max(b + r.start - 5, 0):b + r.stop + 5, a + max(q.start - g, 0):a + q.stop + g]); e = round(1.2 * high); u = slice(max(r.start - 2, 0), r.stop + 2), slice(max(q.start - e, 0), q.stop + e); t = with_point(np.where((part > 0) & (word == n), clean, 0)[u], t, clean[u])
        if number(t) is not None: out.append((a + (q.start + q.stop) / 2 if side == 'x' else b + (r.start + r.stop) / 2, t))
    return out


def read(img, words, look=None):
    """look(part of the picture) -> text: asked again, label by label, when the axis numbers of the first look do not fit.
    picture (h, w, 3), axis words [(centre x, centre y, text[, width, height])] -> Graph: x, y (Axis), lines [[(x, y)]] in axis units, pixels, picture (straightened)"""
    from PIL import Image
    img = np.asarray(img)
    if img.ndim == 2: img = np.repeat(img[..., None], 3, 2)
    ink = ink_of(img); deg = tilt_of(ink) if (ink > 70).any() else 0.0; h, w = ink.shape
    if abs(deg) >= .05:
        img = np.asarray(Image.fromarray(img[..., :3]).rotate(deg, Image.BICUBIC, fillcolor=tuple(int(v) for v in np.median(img[..., :3].reshape(-1, 3), axis=0)))); ink = ink_of(img); c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg)); cx, cy = w / 2, h / 2
        words = [(cx + c * (q[0] - cx) + s * (q[1] - cy), cy - s * (q[0] - cx) + c * (q[1] - cy), *q[2:]) for q in words]
    g = Graph(); g.lean = lean_of(ink), lean_of(ink.T)
    if any(g.lean): img, words = unlean(img, words, *g.lean); ink = ink_of(img)
    g.img, g.tilt = img, deg; g.box = x0, y0, x1, y1 = frame(ink, [q[:3] for q in words]); reach = .03 * (x1 - x0); g.paper = squared(ink > 90) is not None
    if look:      # a little more than the box of the word: the reader may have left the first or the last characters out of it
        def seen(q):
            if len(q) < 5: return q
            (cx, cy, t, w_, h_), end = q[:5], x0 - 6 if q[0] + q[3] / 2 < x0 else w
            return cx, cy, with_point(ink[max(int(cy - .8 * h_), 0):int(cy + .8 * h_) + 1, max(int(cx - w_ / 2 - 2.4 * h_), 0):max(min(int(cx + w_ / 2 + .9 * h_), end), int(cx + w_ / 2) + 1)], t), w_, h_
        words = [seen(q) for q in words]
    tx, ty = ticks(ink, y1, x0, x1, 1), ticks(ink.T, x0, y0, y1, 1)
    lab = lambda q, near, far: near < q < far
    wx = [(snap(q[0], tx, reach), q[2]) for q in words if number(q[2]) is not None and lab(q[1], y1, y1 + .15 * h + 15) and x0 - 40 < q[0] < x1 + 40]
    wy = [(snap(q[1], ty, reach * .7), q[2]) for q in words if number(q[2]) is not None and lab(q[0], x0 - .2 * w - 15, x0) and y0 - 25 < q[1] < y1 + 25]
    high = min(labels(img, ink, g.box, n, None) or 0 for n in 'xy') if look else 0      # in the ink, axis by axis: the word boxes of the reader are taller with noise, and a word it cannot read has none
    if look and high < MIN_HIGH: raise Refuse(f'the axis numbers are {high:.4g} pixels high, {MIN_HIGH} are needed to be sure of them: a larger scan, or give the numbers with --words')
    for n, v in (('x', wx), ('y', wy)):
        way = (1 if n == 'x' else -1) if look else 0      # numbers given by hand may run either way
        try: setattr(g, n, axis(v, way))
        except Refuse as first:
            e = first
            if not look: raise Refuse(f'{n} axis: {e}')
            more = []
            for gap in (.35, .22, .12):                  # how far apart the characters of one number stand; a unit may stand close to the number
                more += [(snap(p, tx if n == 'x' else ty, reach), t) for p, t in labels(img, ink, g.box, n, look, gap)]
                try: setattr(g, n, axis(more, way)); break
                except Refuse as e2: e = e2
            else: raise Refuse(f'{n} axis: {e}')
    g.pixels = trace(ink, img, g.box, [(q[0], q[1], q[3], q[4]) for q in words if len(q) >= 5])
    g.pixels = [q if q[0][1] <= q[-1][1] else q[::-1] for q in g.pixels]
    if not g.pixels: raise Refuse('the plot is there, but no line in it' + (' that is thicker than the squared paper: use WebPlotDigitizer (kit/TOOLS.md)' if squared(ink > 90) else ''))
    g.pixels.sort(key=lambda q: (float(np.interp(y0 + .5 * (y1 - y0), q[:, 1], q[:, 0])) if q[:, 1].min() <= y0 + .5 * (y1 - y0) <= q[:, 1].max() else x1 + float(q[np.argmax(q[:, 0]), 1])))
    g.lines = [[(float(a), float(b)) for a, b in zip(g.x(q[:, 0]), g.y(q[:, 1]))] for q in g.pixels]
    return g


# ---- words, files
def ocr(img):
    """-> [(centre x, centre y, text, width, height)] of the words tesseract reads, the picture enlarged"""
    from PIL import Image
    exe = shutil.which('tesseract')
    if not exe: print('NOT RUN: tesseract is not installed (apt-get install tesseract-ocr / brew install tesseract / winget install UB-Mannheim.TesseractOCR), or give the axis numbers with --words', file=sys.stderr); sys.exit(3)
    k = max(1, min(4, round(3400 / max(img.shape[:2])))); im = Image.fromarray(img[..., :3]).convert('L'); im = im.resize((im.width * k, im.height * k), Image.BICUBIC); got = []
    with tempfile.TemporaryDirectory(prefix='gmk_scan_') as td:
        p = os.path.join(td, 'p.png'); im.save(p)
        for psm in ('11', '6'):
            r = subprocess.run([exe, p, '-', '--psm', psm, 'tsv'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180)
            if r.returncode != 0:
                detail = (r.stderr or '').strip()
                raise RuntimeError(f'tesseract failed (rc={r.returncode}, psm={psm})' + (f': {detail}' if detail else ''))
            for l in r.stdout.splitlines()[1:]:
                f = l.split('\t')
                if len(f) == 12 and f[11].strip() and float(f[10]) > 30:
                    x, y, w, h = (float(v) / k for v in f[6:10]); q = (x + w / 2, y + h / 2, f[11].strip(), w, h)
                    if not any(abs(q[0] - o[0]) < max(6, w / 2) and abs(q[1] - o[1]) < max(6, h / 2) for o in got): got.append(q)
    return got


def one_word(img):
    """the text of one label: tesseract is told that it is one line of digits, at several sizes; the number read most often counts"""
    from PIL import Image
    exe = shutil.which('tesseract')
    if not exe: raise FileNotFoundError('tesseract is not installed')
    got = []; im = Image.fromarray(img[..., :3]).convert('L'); paper = int(np.median(np.asarray(im)))
    with tempfile.TemporaryDirectory(prefix='gmk_scan_') as td:
        p = os.path.join(td, 'p.png')
        for high in (96, 64, 140, 48, 180):
            k = high / img.shape[0]; b = im.resize((max(1, round(im.width * k)), high), Image.LANCZOS); pad = Image.new('L', (b.width + 80, b.height + 60), paper); pad.paste(b, (40, 30)); pad.save(p)
            r = subprocess.run([exe, p, '-', '--psm', '7', '-c', 'tessedit_char_whitelist=0123456789.,-+mukMnp'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60); t = r.stdout.strip().replace(' ', '')
            if number(t) is not None: got.append(t)
            if got and max(map(got.count, got)) == 2: break
    return max(got, key=lambda t: (got.count(t), len(t))) if got else ''


def picture(path, page, image):
    from PIL import Image
    if not path.lower().endswith('.pdf'):
        with Image.open(path) as im: return np.asarray(im.convert('RGB'))
    if not shutil.which('pdfimages'): print('NOT RUN: pdfimages (poppler-utils) is not installed', file=sys.stderr); sys.exit(3)
    with tempfile.TemporaryDirectory(prefix='gmk_scan_') as td:
        try: subprocess.run(['pdfimages', '-png', '-f', str(page), '-l', str(page), path, os.path.join(td, 'i')], check=True, capture_output=True, timeout=60)
        except subprocess.TimeoutExpired as e: raise Refuse(f'pdfimages timed out after {e.timeout}s on {path} page {page}')
        except subprocess.CalledProcessError as e:
            detail = (e.stderr.decode('utf-8', 'replace') if isinstance(e.stderr, bytes) else (e.stderr or '')).strip()
            raise Refuse(f'pdfimages failed (rc={e.returncode}) on {path} page {page}' + (f': {detail}' if detail else ''))
        except OSError as e: raise Refuse(f'pdfimages could not run on {path} page {page}: {e}')
        f = sorted(os.listdir(td)); size = []
        for n in f:
            with Image.open(os.path.join(td, n)) as im: size.append(im.size)
        if not f: raise Refuse(f'page {page} holds no picture; a drawn graph: pdf_curve.py list {path} --page {page}')
        if image is None and len(f) > 1: raise Refuse(f'page {page} holds {len(f)} pictures, choose one with --image: ' + ', '.join(f'{i + 1} ({a}x{b})' for i, (a, b) in enumerate(size)))
        i = 1 if image is None else image
        if not 1 <= i <= len(f): raise Refuse(f'--image {i}: page {page} holds {len(f)} picture(s)')
        with Image.open(os.path.join(td, f[i - 1])) as im: return np.asarray(im.convert('RGB'))


def main(a):
    from PIL import Image, ImageDraw
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding='utf-8', errors='replace')
    opt = {k: None for k in ('--page', '--image', '--box', '--src', '--out', '--cols', '--series', '--lines', '--x-unit', '--y-unit', '--words', '--n')}; pos = []; i = 0
    a = [x for v in a for x in (v.split('=', 1) if v.split('=', 1)[0] in opt and '=' in v else [v])]
    while i < len(a):
        if a[i] in opt and i + 1 < len(a): opt[a[i]] = a[i + 1]; i += 2
        else: pos.append(a[i]); i += 1
    if len(pos) != 1 or pos[0].startswith('-') or not opt['--src'] or not opt['--out']: print(__doc__, file=sys.stderr); return 2
    if not os.path.isfile(pos[0]): print(f'FAIL no such file: {pos[0]}', file=sys.stderr); return 2
    try:
        cols = [c.split('=') for c in (opt['--cols'] or 'v_v=x,i_a=y').split(',')]; page = int(opt['--page'] or 1); n = int(opt['--n'] or 60); ux, uy = float(opt['--x-unit'] or 1), float(opt['--y-unit'] or 1)
        if any(len(c) != 2 for c in cols): raise Refuse('--cols: name=x|y|line|number')
        img = picture(pos[0], page, int(opt['--image']) if opt['--image'] else None)
        if opt['--box']: b = [int(float(v)) for v in opt['--box'].split(',')]; img = img[b[1]:b[3], b[0]:b[2]]
        if opt['--words']:
            with open(opt['--words'], encoding='utf-8') as fh: words = [(float(x), float(y), t) for x, y, t in (l.rstrip('\n').split('\t')[:3] for l in fh if l.strip() and l[0] != '#')]
        else: words = ocr(img)
        g = read(img, words, None if opt['--words'] else one_word); keep = [int(v) for v in opt['--lines'].split(',')] if opt['--lines'] else list(range(1, len(g.lines) + 1))
        if any(not 1 <= k <= len(g.lines) for k in keep): raise Refuse(f'--lines: the picture has {len(g.lines)} line(s)')
        ax = lambda v: f'{"log" if v.log else "linear"}, {v.used} numbers agree'; print(f'plot {g.box}, page turned by {g.tilt:.2f} deg, rows and columns leaning {g.lean[0]:.4f}, {g.lean[1]:.4f}; x {ax(g.x)}; y {ax(g.y)}; {len(g.lines)} line(s)')
        if g.paper: print('WARN squared paper: a curve that is hardly thicker than the paper is left out, whole or in part; count the lines in the overlay')
        val = series(opt['--series'], len(keep)) if opt['--series'] else None
        if val is None and any(c[1] == 'line' for c in cols): raise Refuse(f'--cols has a column `line`: give the value of the {len(keep)} line(s) with --series')
        im = Image.fromarray(g.img[..., :3]).convert('L').convert('RGB'); d = ImageDraw.Draw(im); out = []
        for j, k in enumerate(keep):
            q = g.pixels[k - 1]; s = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]; t = np.linspace(0, s[-1], n); px, py = np.interp(t, s, q[:, 0]), np.interp(t, s, q[:, 1]); xs, ys = g.x(px) * ux, g.y(py) * uy
            print(f'  line {k}' + (f' = {val[j]:g}' if val else '') + f': x {xs.min():.4g} .. {xs.max():.4g}, y {ys.min():.4g} .. {ys.max():.4g}')
            d.line([tuple(p) for p in q], fill=('red', 'blue', 'green', 'magenta')[j % 4], width=1); d.text(tuple(q[len(q) // 3]), str(k), fill='red')
            for x, y in sorted(zip(xs, ys)): out.append(','.join(f'{x:.6g}' if c == 'x' else f'{y:.6g}' if c == 'y' else f'{val[j]:g}' if c == 'line' else f'{float(c):g}' for _, c in cols))
        x0_, _, _, y1_ = g.box
        def say(f, q): v = float(f(q)); return f'{0.0 if not f.log and abs(v) < 1e-6 * abs(f.b) * 100 else v:.4g}'
        for q in g.x.at: d.text((q - 10, y1_ - 14), say(g.x, q), fill='red')      # the numbers as they were understood, beside the printed ones
        for q in g.y.at: d.text((x0_ + 4, q - 5), say(g.y, q), fill='red')
        ov = os.path.splitext(opt['--out'])[0] + '.overlay.png'; im.save(ov)
        with open(opt['--out'], 'w', encoding='utf-8', newline='\n') as fh: fh.write(f'# src={opt["--src"]} page={page} method=plot tool=scan_curve\n# {os.path.basename(pos[0])}: x {ax(g.x)}; y {ax(g.y)}\n' + ','.join(c[0] for c in cols) + '\n' + '\n'.join(out) + '\n')
        if not g.y.log: px1 = abs(g.y(1.0) - g.y(0.0)) * uy; print(f'one pixel = {px1:.3g} of y: readings below {20 * px1:.2g} (20 pixels) are uncertain by 5 % or more; fit a tube or diode with --ia-min {20 * px1:.2g}')
        print(f'wrote {opt["--out"]}: {len(out)} points of {len(keep)} line(s); compare {ov} with the picture: the lines, and the red numbers against the printed ones'); return 0
    except (Refuse, ValueError) as e: print(f'FAIL {e}', file=sys.stderr); return 1


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
