#!/usr/bin/env python3
"""pdf_curve.py — read a curve that a PDF datasheet DRAWS (vector lines, not a scan) into the CSV of fit_curve.py. Needs pdfplumber, no browser, no image.

  1. find it:  python3 -I pdf_curve.py list <pdf> --page N [--box x0,y0,x1,y1]     numbered lines (points, width, box), grid positions, axis numbers
               python3 -I pdf_curve.py list <pdf> --page N --line K                the points of line K
  2. read it:  python3 -I pdf_curve.py read <pdf> --page N --line K --x P=V,P=V[,P=V] --y P=V,P=V[,P=V] [--xlog] [--ylog] --src SRC_ID --out FILE|-
      --x, --y    page position = axis value, taken from the grid positions of `list`. Two anchors set the axis, every further one is a check:
                  over 0.3 % of the anchor span -> FAIL. Give reverse voltage and current negative values: --x 124.4=-1,496.6=-16
      --line      K, or K:a-b (points a to b of line K), or K,L (the middle of two lines at equal y: the min and the max curve of a figure)
      --y-in      LO,HI   keep this range of y values           --n 40   points written, spread evenly along the drawn line
      --cols      name=x|y|number per CSV column, default v_v=x,i_a=y; a plate line of a tube: --cols vg_v=-2,va_v=x,ia_a=y
      --append    add to FILE (the next line of a family, the forward half of a zener)

Positions are points (1/72 inch) from the top left corner of the page. Curves made of many pieces that meet end to end are joined to one line."""
import math, os, re, sys
MAX_CHECK = 0.3                                                  # % of the anchor span, the limit of TOOLS.md for every digitizer


def die(msg, rc=1): print('FAIL ' + msg, file=sys.stderr); sys.exit(rc)


def path_points(o):
    """Points of one drawn path; a Bezier piece is sampled on the curve (its control points are not on it)."""
    pts = []
    for op, *p in o.get('path') or [('m', o['pts'][0])] + [('l', q) for q in o['pts'][1:]]:
        if op in 'ml': pts += p
        elif op in 'cvy':                                        # PDF: v = first control point is the current point, y = second control point is the end point
            a = pts[-1]; b, c, d = p if op == 'c' else (a, *p) if op == 'v' else (p[0], p[1], p[1])
            pts += [tuple((1 - u) ** 3 * i + 3 * (1 - u) ** 2 * u * j + 3 * (1 - u) * u * u * k + u ** 3 * l for i, j, k, l in zip(a, b, c, d)) for u in (n / 64 for n in range(1, 65))]
    return pts


def drawn_lines(page):
    """-> [(points, drawn points, width)], numbered from 1 in this order. Pieces of one style that meet end to end, two at a point, are joined."""
    parts = [[path_points(o), len(o['pts']), round(o['linewidth'] or 0, 2), bool((o.get('dash') or ([],))[0]), str(o.get('stroking_color'))]
             for o in page.curves + page.lines if o.get('stroke', True) and len(o['pts']) > 1]
    key = lambda s, end: (round(s[0][end][0], 1), round(s[0][end][1], 1), *s[2:])
    ends = {}
    for i, s in enumerate(parts):
        for e in (0, -1): ends.setdefault(key(s, e), []).append((i, e))
    used, out = set(), []
    for i, s in enumerate(parts):
        if i in used: continue
        used.add(i); pts, n = list(s[0]), s[1]
        for e in (-1, 0):                                        # grow the tail, then the head
            j, je = i, e
            while len(m := ends[key(parts[j], je)]) == 2:
                j, je = m[0] if m[1] == (j, je) else m[1]
                if j in used: break
                used.add(j); q = parts[j][0] if je == 0 else parts[j][0][::-1]; n += parts[j][1] - 1
                pts = pts + q[1:] if e else q[::-1][:-1] + pts
                je = -1 if je == 0 else 0
        out.append((pts, n, s[2]))
    return out


def box(pts): xs, ys = zip(*pts); return min(xs), min(ys), max(xs), max(ys)


def anchors(txt, log, flag):
    """'124.4=1,496.6=16,...' -> (position -> value, value -> position, [(position, value)])."""
    try: a = [tuple(float(v) for v in q.split('=')) for q in txt.split(',')]; ok = all(len(q) == 2 for q in a) and len(a) >= 2 and a[0][0] != a[1][0] and a[0][1] != a[1][1]
    except ValueError: ok = False
    if not ok: die(f'{flag} {txt!r}: expected two or more different POSITION=VALUE anchors, e.g. {flag} 124.4=1,496.6=16')
    (p0, v0), (p1, v1) = a[:2]
    if log and any(v / v0 <= 0 if v0 else True for _, v in a): die(f'{flag} {txt!r}: a log axis cannot pass through zero')
    val = (lambda p: v0 * (v1 / v0) ** ((p - p0) / (p1 - p0))) if log else (lambda p: v0 + (v1 - v0) * (p - p0) / (p1 - p0))
    pos = (lambda v: p0 + (p1 - p0) * math.log(v / v0) / math.log(v1 / v0)) if log else (lambda v: p0 + (p1 - p0) * (v - v0) / (v1 - v0))
    return val, pos, a


def spread(pts, n):
    """n points at equal distances along the polyline, both ends included."""
    s = [0.0]
    for a, b in zip(pts, pts[1:]): s.append(s[-1] + math.dist(a, b))
    out, j = [], 0
    for k in range(n):
        d = s[-1] * k / (n - 1)
        while j < len(pts) - 2 and s[j + 1] < d: j += 1
        u = (d - s[j]) / (s[j + 1] - s[j]) if s[j + 1] > s[j] else 0
        out.append(tuple(a + (b - a) * u for a, b in zip(pts[j], pts[j + 1])))
    return out


def x_at(pts, y):
    for a, b in zip(pts, pts[1:]):
        if min(a[1], b[1]) <= y <= max(a[1], b[1]) and a[1] != b[1]: return a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1])


def do_list(page, lines, opt):
    if opt['--line']:
        for k, (x, y) in enumerate(pick(lines, opt['--line'])[0], 1): print(f'{k} {x:.1f} {y:.1f}')
        return
    try: x0, y0, x1, y1 = (float(v) for v in opt['--box'].split(',')) if opt['--box'] else (-1e9, -1e9, 1e9, 1e9)
    except ValueError: die(f'--box {opt["--box"]!r}: expected x0,y0,x1,y1')
    near = lambda b: b[0] <= x1 and b[2] >= x0 and b[1] <= y1 and b[3] >= y0
    grid = {'vertical x': set(), 'horizontal y': set()}
    print('line points width x0 y0 x1 y1 (from the top left corner)')
    for k, (pts, n, w) in enumerate(lines, 1):
        b = box(pts)
        if not near(b): continue
        for p, q in zip(pts, pts[1:]):
            if math.dist(p, q) > 20:
                if abs(p[0] - q[0]) < .05: grid['vertical x'].add(f'{p[0]:.1f}')
                if abs(p[1] - q[1]) < .05: grid['horizontal y'].add(f'{p[1]:.1f}')
        if n > 2 or min(b[2] - b[0], b[3] - b[1]) > .5: print(f'#{k} {n} {w:.2f} ' + ' '.join(f'{v:.1f}' for v in b))
    for k, v in grid.items(): print(f'{k}: ' + ' '.join(sorted(v, key=float)))
    for m in page.images: print(f'image {m["x0"]:.0f} {m["top"]:.0f} {m["x1"]:.0f} {m["bottom"]:.0f}: a graph inside it is a scan, `read` cannot see it (WebPlotDigitizer)')
    lab = [(w['text'], (w['x0'] + w['x1']) / 2, (w['top'] + w['bottom']) / 2) for w in page.extract_words() if re.fullmatch(r'[-+−–]?\d[\d.,]*', w['text'])]
    print('numbers text@x,y: ' + '  '.join(f'{t}@{x:.1f},{y:.1f}' for t, x, y in lab if near((x, y, x, y))))


def pick(lines, spec):
    out = []
    for s in spec.split(','):
        m = re.fullmatch(r'#?(\d+)(?::(\d+)-(\d+))?', s.strip())
        if not m or not 1 <= int(m[1]) <= len(lines): die(f'--line {s!r}: expected K or K:a-b with K from 1 to {len(lines)} (see `list`)')
        pts = lines[int(m[1]) - 1][0]
        if m[2]: pts = pts[int(m[2]) - 1:int(m[3])]
        if len(pts) < 2: die(f'--line {s!r}: fewer than 2 points left')
        out.append(pts)
    if len(out) > 2: die(f'--line {spec!r}: at most two lines (their middle)')
    return out


def do_read(lines, opt, pdf, page_no):
    for k in ('--line', '--x', '--y', '--src', '--out'):
        if not opt[k]: die(f'read needs {k}', 2)
    (fx, px, ax), (fy, py, ay) = anchors(opt['--x'], opt['--xlog'], '--x'), anchors(opt['--y'], opt['--ylog'], '--y')
    say, bad = [], ''
    for n, pos, a in (('x', px, ax), ('y', py, ay)):
        if len(a) == 2: say.append(f'WARN no check anchor on the {n} axis: a third POSITION=VALUE shows a wrong anchor or a log axis read as linear')
        for p, v in a[2:]:
            e = abs(pos(v) - p) / abs(a[1][0] - a[0][0]) * 100; say.append(f'check anchor {n} {p:g}={v:g}: off by {e:.2f} % of the anchor span')
            if e > MAX_CHECK: bad = bad or f'check anchor {n} {p:g}={v:g} is off by {e:.2f} % of the anchor span (limit {MAX_CHECK} %): wrong anchor, or --{n}log missing or not wanted'
    if bad: die(bad)
    try:
        n = int(opt['--n']); lo, hi = sorted(py(float(v)) for v in opt['--y-in'].split(',')) if opt['--y-in'] else (-1e9, 1e9)
        cols = [c.split('=') for c in opt['--cols'].split(',')]; [None if v in ('x', 'y') else float(v) for _, v in cols]
        if n < 2: raise ValueError('--n below 2')
    except (ValueError, ZeroDivisionError) as e: die(f'--n, --y-in or --cols: {e}')
    ls = pick(lines, opt['--line'])
    if len(ls) == 2:
        for pts in ls:
            d = [b[1] - a[1] for a, b in zip(pts, pts[1:]) if a[1] != b[1]]
            if min(d) < 0 < max(d): die(f'--line {opt["--line"]}: a line that turns back in y has no single middle; cut it with K:a-b (points: `list --line K`)')
        lo, hi = max(lo, *(box(p)[1] for p in ls)), min(hi, *(box(p)[3] for p in ls))
        if lo >= hi: die(f'--line {opt["--line"]}: the two lines share no y range' + (' inside --y-in' if opt['--y-in'] else ''))
        pts = [(sum(x_at(p, y) for p in ls) / 2, y) for y in (lo + (hi - lo) * k / (n - 1) for k in range(n))]
    else:
        pts = [q for q in spread(ls[0], 4000) if lo - 1e-6 <= q[1] <= hi + 1e-6]
        if len(pts) < 2: die(f'--y-in {opt["--y-in"]}: the line has no point there')
        pts = [pts[round(k * (len(pts) - 1) / (n - 1))] for k in range(n)]
    txt = f'# src={opt["--src"]} page={page_no} method=vector tool=pdf_curve\n# {os.path.basename(pdf)}: line {opt["--line"]}, x {opt["--x"]}{" log" if opt["--xlog"] else ""}, y {opt["--y"]}{" log" if opt["--ylog"] else ""}\n'
    if not opt['--append']: txt += ','.join(c for c, _ in cols) + '\n'
    for x, y in pts: txt += ','.join(f'{({"x": fx(x), "y": fy(y)}[v] if v in ("x", "y") else float(v)):.5g}' for _, v in cols) + '\n'
    if opt['--out'] == '-': print(txt, end='')
    else:
        with open(opt['--out'], 'a' if opt['--append'] else 'w', encoding='utf-8') as fh: fh.write(txt)
    for s in say: print(s, file=sys.stderr)
    print(f'{n} points, x {fx(pts[0][0]):.4g} to {fx(pts[-1][0]):.4g}, y {fy(pts[0][1]):.4g} to {fy(pts[-1][1]):.4g} -> {opt["--out"]}', file=sys.stderr)


def main():
    a = sys.argv[1:]
    if len(a) < 2 or a[0] not in ('list', 'read'): print(__doc__, file=sys.stderr); sys.exit(2)
    opt = {'--page': None, '--box': None, '--line': None, '--x': None, '--y': None, '--y-in': None, '--n': '40', '--cols': 'v_v=x,i_a=y', '--src': None, '--out': None, '--xlog': False, '--ylog': False, '--append': False}
    pdf, i = a[1], 2
    while i < len(a):
        if a[i] not in opt: die(f'unknown option {a[i]}', 2)
        if opt[a[i]] is False: opt[a[i]] = True; i += 1
        elif i + 1 < len(a): opt[a[i]] = a[i + 1]; i += 2
        else: die(f'{a[i]} needs a value', 2)
    try: import pdfplumber
    except ModuleNotFoundError as e:
        if (e.name or '').split('.')[0] != 'pdfplumber': raise
        die(f'pdfplumber is not installed for this Python: "{sys.executable}" -m pip install pdfplumber', 3)
    if not os.path.isfile(pdf): die(f'no such file: {pdf}')
    if not (opt['--page'] or '').isdigit(): die('--page N is needed (first page = 1)', 2)
    try: doc = pdfplumber.open(pdf); pages = doc.pages
    except Exception as e: die(f'{pdf}: not a readable PDF ({type(e).__name__})')
    no = int(opt['--page'])
    if not 1 <= no <= len(pages): die(f'--page {no}: {pdf} has {len(pages)} page(s)')
    page = pages[no - 1]; lines = drawn_lines(page)
    if not lines: die(f'page {no} of {pdf} draws no line ({len(page.images)} image(s)): the graph is a scan or a picture; read it with WebPlotDigitizer (kit/TOOLS.md)')
    do_list(page, lines, opt) if a[0] == 'list' else do_read(lines, opt, pdf, no)


if __name__ == '__main__': main()
