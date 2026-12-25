"""The numbers a maker prints for the whole machine (response, distortion, gain, levels) as rows of targets.tsv: `gmk.py anchor specs`, asked for by `stage check S0`."""
import glob, math, os, re, shutil, subprocess, sys, tempfile
from gmk.core import find_ledger, gate_cfg, load_manifest, read_text

_IO = r'(?:max\w*\.?|peak)(?: \w+)? {0}put\b|{0}put (?:level )?(?:headroom|clip)|{0}put level(?: before clip\w*)?$'
_NOISE = r'noise|\bein\b|ratio|reduction|unity|filter|\bcut\b|boost|\w+.?pass\b|shel[fv]|side.?chain|indicat|nominal|impedance'
_KIND = (('in', _IO.format('in'), _NOISE), ('out', _IO.format('out') + r'|clip\w* level', _NOISE), ('fr', r'frequency (?:response|range)|bandwidth', _NOISE),
         ('thd', r'\bt\.?h\.?d\b|distortion', r'intermod|\bimd\b|smpte|ccif|crossover|pedal|knob'), ('gain', r'^(?!with\b|at\b)[^@(]*\bgain\b', _NOISE))
_U = r'(?:[1-9]\d{0,2}(?:,\d{3})+(?!\d)|\d+(?:[.,]\d+)?|\.\d+)'; _NUM = rf'[-+±]?\s*{_U}'                       # 20,000 | 0,5 | 0.5 | .5
_CPS = r'(?:Hz|c\.?p\.?s\b|c/s|cycles|(?<=k)c\b)'; _HZ = re.compile(rf'({_U})\s*(k?)\s*{_CPS}', re.I)
_BAND = re.compile(rf'({_U}|\bDC)\s*(k?)\s*{_CPS}?\s*(?:-|to|\.\.+|~)\s*[<>]?\s*({_U})\s*(k?)\s*{_CPS}', re.I)
_LV = rf'(?<![\d.])({_NUM})\s*[dD][bB]([uUvVmM])(?![A-Za-z/])'; _DB = rf'(?<![\d.±])([-+]?\s*{_U})\s*dB(?![A-Za-z/])'
_CH = r'(?:mic\w*|line|inst\w*|di|hi-?z|main|unbal\w*|direct|headphone)(?: (?:in|out)put)?(?: level)?'               # a channel of the machine: `INST: 14dB` goes on with the label above it
_HEAD = re.compile(r'(?:(?:main|mic\w*|line|overall|total|harmonic|max\w*\.?|peak) )*(?:frequency (?:response|range)|bandwidth|(?:distortion|t\.?h\.?d\b\.?)(?: ?(?:and|&|\+|/) ?n(?:oise)?\b)?|gain(?: range)?|(?:in|out)put level(?: before clip\w*)?|max\w*\.? (?:in|out)put|clip\w* level)(?: ?\([^()]*\)|,? with\w* [\w ]{2,25})*:?', re.I)
_PROSE = r'\b(?:the|is|are|was|were|will|you|your|that|which|when|this|it|should|we|can)\b'
_SUM = rf'{_U}\s*dB\s*(?:\([^()]*\)\s*)?\+\s*{_U}\s*dB\b(?!\s*/)'                                            # `6dB (input) + 35dB (stage 1) = 41dB`: a term is no gain
_FORUM = re.compile(r'\bforums?\b|/threads?/|[?&]topic=|viewtopic|showthread|reddit\.com|\breviews?\b', re.I); _POST = re.compile(r'(?m)^\W*(?:Reply #\d|Posts:\W*\d|Quote from\b)')
LOW = ' (ĐOÁN: printed as `>`, read as at most)'
GUESS = ' (ĐOÁN: the maker prints no THD for this level; 1 % as the start of clipping is the convention of the kit)'
def num(s): s = re.sub(r'[\s±+]', '', s); return float(s.replace(',', '') if re.search(r'[1-9]\d{0,2}(?:,\d{3})+$', s) else s.replace(',', '.'))
g = lambda x: f'{x:g}'; hz = lambda a, k: 0.0 if a.upper() == 'DC' else round(num(a) * (1000 if k else 1), 3); dbu = lambda x, u: round(x + 2.218, 1) if u == 'V' else x      # 0 dBV = 1 V = +2.218 dBu; dBv and dBm (600 ohm) = dBu
paren = lambda s: re.sub(r'\([^()]*\)', ' ', s); pm = lambda s: re.sub(r'\+\s*(?:/|or)?\s*-(?=\s*[\d.])', '±', s)

def _statements(text):
    """-> [(label, [value lines])]: `label   value`, `label: value`, a table row of a web page, or a heading of its own above the value; wrapped lines and lines of further channels go with their label. Prose has no label."""
    out = []; cur = None; gap = 0
    for raw in text.splitlines():
        l = re.sub(r'[‐‑‒–—−]', '-', raw).strip().strip('|').strip(); md = l.startswith('#'); b = re.match(r'(?:[•▪·*Ÿ!\uf000-\uf0ff](?=\s)|-(?=\s+[A-Z]))\s*', l); l = l[b.end():] if b else l.lstrip('# ')
        l = re.sub(r'^\*\*(.+?)\*\*:?\s*', r'\1    ', l).replace('*', ''); l = re.sub(r'\s*\|\s*|\s*(?:\.\s?){4,}|\s*…+\s*', '    ', l).strip()
        if re.fullmatch(r'(?:-\s*)?\d{0,3}(?:\s*-)?', l): gap += not l; continue      # an empty line, a page number
        m = _HEAD.match(l); l = f'{m.group(0)}    {l[m.end():].strip()}' if m and re.match(r'\s+[-+±<>≤]*\s*[\d.]+\s*(?:dB|k?Hz|%)', l[m.end():]) else l      # one space between label and value
        m = re.match(r'([A-Za-z][^:\t]{1,80}?)(?:\s{2,}|\t|:\s*|\s*=\s+)(\S.*)$', l); lab = m and m.group(1).strip(); known = lab and any(re.search(rx, lab, re.I) for _, rx, _n in _KIND)
        if m and not re.search(_PROSE, lab, re.I) and (known or not (cur and (not gap and re.fullmatch(_CH, lab, re.I) or (cur[2] or not gap) and '@' in lab))): cur = [lab, [m.group(2)], False]; out.append(cur)
        elif _HEAD.fullmatch(l): cur = [l.rstrip(':'), [], True]; out.append(cur)
        elif not cur or md or b and cur[1] or cur[2] and l.isupper() and '@' not in l and not re.search(r'\d', l): cur = None
        elif gap and not (cur[2] and (not cur[1] and gap < 3 or re.match(r'[-+±<>@.\d]', l) or '@' in l)): cur = None
        elif len(re.findall(_PROSE, l, re.I)) > (0 if cur[2] else 1) or len(cur[1]) > 9: cur = None
        else: cur[1].append(l)
        gap = 0
    return [(lab, [' '.join(x.split()) for x in v]) for lab, v, _ in out if v]

def _pieces(lines, rx):
    """The value lines cut into one piece per number (rx) with its own conditions: `A, 8 dBu, B, 36 dBu` -> `A, 8 dBu` and `B, 36 dBu`; `0.05% @ +4, 0.1% @ +28` -> one piece each."""
    out = []; carry = ''
    for l in lines:
        cl = [c for c in re.split(r'(?<=[;,])\s+|(?<=\.)\s+(?=[A-Z@<>±+\-.\d])', l) if c.strip()]; has = [bool(re.search(rx, paren(c))) or bool(re.search(rx, c)) and not re.search(rx, paren(l)) for c in cl]
        if not any(has):
            if out and not carry and not re.search(r'[\d@]', l): out[-1] += ' ' + l      # the wrapped end of the line above
            else: carry += ' ' + l
            continue
        first = not has[0]; last = len(has) - 1 - has[::-1].index(True); cur = carry; carry = ''; full = False
        for i, (c, h) in enumerate(zip(cl, has)):
            if h and full or first and full and i < last: out.append(cur); cur = ''; full = False
            cur += ' ' + c; full = full or h
        out.append(cur)
    if out: out[-1] += carry
    return [p.strip().rstrip(',;') for p in out]

def _freqs(s):
    """The test frequencies of a line: both ends of a band, else the first one, else 1 kHz. The bandwidth of the meter is none."""
    s = re.sub(rf'\b(?:bandwidth|bw)\s*[=:]?\s*{_BAND.pattern}|(?:{_BAND.pattern}|{_HZ.pattern})\s*(?:bandwidth|bw\b)', ' ', s, flags=re.I); b = _BAND.search(s); h = _HZ.search(s)
    f = [hz(*b.group(1, 2)), hz(*b.group(3, 4))] if b and b.start() <= h.start() else [hz(*h.groups())] if h else []
    return [x for x in f if x > 0] or [1000.0]

def _fr(v):
    """-> [(f, dB against the middle, tolerance or None)]"""
    s = re.sub(rf'gain\s*=?\s*{_NUM}\s*dB', ' ', pm(v), flags=re.I); out = []; b = list(_BAND.finditer(s)); cut = [m.end() for m in b[:-1]] if b and re.search(r'dB|±', s[:b[0].start()], re.I) else [m.start() for m in b[1:]]
    for a, e in zip([0, *cut], [*cut, len(s)]):
        t = s[a:e]; pt = rf'(?<![±/\d.<])([-+]\s*{_U})\s*dB\w?\s*(?:at|@)\s*{_HZ.pattern}(?!\s*(?:-|to)\s)(?:\s*(?:and|&)\s*{_HZ.pattern})?'
        pts = [(hz(*fk), num(m[0]), None) for m in re.findall(pt, t, re.I) for fk in (m[1:3], m[3:5]) if fk[0]]; t = re.sub(pt, ' ', t, flags=re.I); m = _BAND.search(t)
        ends = [hz(*m.group(1, 2)), hz(*m.group(3, 4))] if m else [hz(*x) for x in _HZ.findall(t)][-2:]
        tol = [num(x) for x in re.findall(rf'(?:±|<|≤|deviation|within)\s*[=<≤]*\s*[-±]?\s*({_U})\s*dB', t, re.I)] + [max(num(x or '0'), num(y)) for x, y in re.findall(rf'(?:\+\s*({_U})\s*(?:dB\w?)?|(?<![\d.])0(?:\s*dB)?)\s*(?:[,/]|to)\s*-\s*({_U})(?![\d.])(?!\s*k?\s*{_CPS})', t, re.I)]
        one = None if tol else re.search(rf'(?<![\d.])-\s*({_U})\s*dB', t, re.I)
        out += [(f, -num(one.group(1)) if one else 0.0, max(tol) if tol else None) for f in ends] + pts
    return [x for x in out if x[0] > 0]

def _gain(lines):
    """-> [(text, highest gain, tolerance or None)], one per channel."""
    lines = [l if not re.search(_SUM, l, re.I) else l.rsplit('=', 1)[1] if '=' in l else '' for l in lines]; val = [l for l in lines if re.search(_DB, paren(l), re.I)]; ch = [l for l in val if re.match(_CH + r'\s*:', l, re.I)]
    if not val: return []
    top = next((l for l in val if re.search(r'\bmax', l, re.I)), val[0]) if not ch else val[0]; t = ' '.join([l for l in lines[:lines.index(top)] if l not in val] + [top] + [l for l in ch if l is not top]); out = []
    for p in re.split(rf'(?=\b{_CH}\s*:)|;', t, flags=re.I):
        c = re.sub(rf'(?:in\s+)?{_U}\s*dB\s*(?:steps?|increments?)', ' ', pm(paren(p)), flags=re.I); r = re.search(rf'(?<![\d.±])([-+]?\s*{_U})\s*(?:dB)?\s*(?:-|to|\.\.+|~)\s*([-+]?\s*{_U})\s*dB(?![A-Za-z/])', c, re.I)
        vals = [num(x) for x in re.findall(_DB, c, re.I)]; tol = re.search(rf'±\s*({_U})\s*dB', pm(p), re.I)
        if vals: out.append((p.strip(), max(num(r.group(1)), num(r.group(2))) if r else max(vals) if re.search(r'\bmin', c, re.I) and re.search(r'\bmax', c, re.I) else vals[0], num(tol.group(1)) if tol else None))
    return out

def _read(lab, lines):
    """One statement -> [(kind, value, words, metric, f, in_dbu, target, tol)]."""
    v = ' '.join(lines); out = []; pct = rf'({_NUM})\s*%(?!\s*(?:off|of)\b)'; level = lambda p: re.search(_LV, p)
    def lev(kind, name, ls, must):
        ls = [re.sub(r'(?<![\d.])0\s*dB\w?\s*=\s*[\d.]+\s*V?\w*', ' ', l) for l in ls]; unit = any(level(paren(l)) for l in ls); rx = _LV if unit else rf'{_DB}()'; n0 = len(out)
        for p in _pieces(ls, rx if unit else '(?i)' + rx):
            m = re.search(rx, paren(p), 0 if unit else re.I)
            if not m or not unit and re.search('headroom', name, re.I) or re.search(r'nominal|rated|\bled\b|lamp|meter|indicat', p, re.I) or must and not re.search(r'max|peak|clip', p, re.I): continue
            d = re.search(rf'{pct}\s*(?:t\.?h\.?d|total|dist|\)|$)|(?:t\.?h\.?d\.?|dist\w*)\s*[<=≤]*\s*({_NUM})\s*%', p + (f' {lab}' if '%' in lab else ''), re.I)
            q = f'{name}: {p}' + ('' if d else GUESS) + ('' if unit or '775' in v else ' (ĐOÁN: dB without its reference, read as dBu)'); x = num(m.group(1))
            out.extend((kind, x, q, 'thd_max_pct', f, g(dbu(x, m.group(2))) + '@' * (kind == 'out'), num(d.group(1) or d.group(2)) if d else 1, '-') for f in _freqs(paren(p)))
        return len(out) > n0
    def gain(name, ls): out.extend(('gain', x, f'{name}: {p}', 'out_dbu', (_freqs(p) if len(_freqs(p)) == 1 else [1000.0])[0], g(-x), 0, g(t) if t else 'res=1' if x == int(x) else 'res=0.1') for p, x, t in _gain(ls))
    if re.fullmatch(r'(?:[\w-]+ ){0,2}(?:in|out)puts?', lab, re.I) and not re.match(r'max|peak', lab, re.I):      # `Output:  Maximum output is +26dBu ...`, `Microphone Input:  ... gain +80dB to +20dB`
        for m in re.finditer(rf'max\w*\.? (in|out)put(?: level)?\s*(?:is|of|:|=)?\s*[<>]*\s*(?-i:{_LV})[^.;]*', v, re.I): lev(m.group(1).lower(), lab, [m.group(0)], False)
        m = re.search(r'(?<!at )(?<!@ )(?<!with )\bgain\s*(?:of|range|=|:)?\s*([-+]?\s*[\d.].*)', v, re.I)
        if m: gain(f'{lab} gain', [m.group(1)])
        return out
    for kind, rx, neg in _KIND:
        if not re.search(rx, lab, re.I) or re.search(neg, lab, re.I): continue
        if kind in ('in', 'out'): lev(kind, lab, lines, not re.search(r'max|peak|clip', lab, re.I))
        elif kind == 'fr': out = [('fr', f, f'{lab} at {g(f)} Hz ({v})', 'out_dbu', f, '-60', y, g(t) if t is not None else '-') for f, y, t in _fr(v if re.search(r'dB', v, re.I) else f'{v} {lab}')]
        elif kind == 'gain': gain(lab, lines)
        else:
            for p in _pieces(lines, pct):
                d = re.search(pct, paren(p)) or re.search(pct, p); o = re.search(rf'(?:^|[,.;] )(?:max\w*\.? )?out\w*(?: level)? (?:of|is) (?-i:{_LV}).*?{pct}', p, re.I)
                if o: out.append(('out', num(o.group(1)), f'{lab}: {p}', 'thd_max_pct', _freqs(p)[0], g(dbu(num(o.group(1)), o.group(2))) + '@', num(o.group(3)), '-')); continue
                if not d or re.search(r'intermod|\bimd\b|smpte|ccif', p[:d.start()], re.I): continue
                i = re.search(rf'(?:\binput(?: level)?|\bin)\s*=\s*(?-i:{_LV})|\binput(?: level)?\s*(?:of)?\s*(?-i:{_LV})|(?-i:{_LV})\s*(?:input|in(?=\s*(?:[,;)]|$)))', p, re.I); w = [x for x in i.groups() if x] if i else None
                o = re.search(rf'(?:out\w*(?: level)?|at|@)\s*=?\s*(?-i:{_LV})', p, re.I); gn = re.search(rf'gain\s*=?\s*({_NUM})\s*dB', p, re.I)
                at = re.search(rf'(?:^|\W)out\w*(?: level)?\s*(?:of|is|=|:)?\s*(?-i:{_LV})|(?-i:{_LV})\s*(?:out|o/p)', p, re.I); at = at and [x for x in at.groups() if x]
                l = dbu(num(w[0]), w[1]) if w else dbu(num(o.group(1)), o.group(2)) - num(gn.group(1)) if o and gn else None      # `@ +4 dBu` alone is neither the input nor the output: left open
                low = LOW if re.search(rf'>\s*{re.escape(d.group(1).strip())}\s*%', p) else ''
                out += [('thd', num(d.group(1)), f'{lab}: {p}{low}', 'thd_max_pct', f, g(l) if l is not None else g(dbu(num(at[0]), at[1])) + '@' if at else '-', num(d.group(1)), '-') for f in _freqs(p if _HZ.search(p) else lab)]
            for k, o in enumerate(out):      # `< 0.5% from 50 Hz to 15 kHz ... Output of +22 dBm with no greater than 0.5%`: one cell, one percentage, one level
                at = {x[5] for x in out if x[0] == 'out' and x[6] == o[6]}
                if o[0] == 'thd' and o[5] == '-' and len(at) == 1: out[k] = (*o[:5], *at, *o[6:])
        if out: break
    return out

_OUTV = re.compile(r'(?:output|measured|expected)[\w /]{0,30}\(\s*(m?)V\s*(?:AC|rms)\s*\)$', re.I); _READ = re.compile(rf'([-+]?\s*{_U})\s*(m?)V\s*(AC|rms|DC)\W*$', re.I); _BAD = re.compile(r'\b(?:bad|fault\w*|defect\w*|broken|malfunction\w*)\b', re.I)
volts = lambda v, m: num(v) / (1000 if m else 1); dbv = lambda v: 20 * math.log10(v / 0.7745966692)
def _sig(s):
    """`input signal = sine 1kHz, 0.4VAC` -> (f, dBu, level as printed): one frequency and one level, else None"""
    f = {hz(*x) for x in _HZ.findall(s)}; lv = [(dbv(volts(*m.group(1, 2))), f'{m.group(1)} {m.group(2)}VAC') for m in re.finditer(rf'({_U})\s*(m?)V\s*(?:AC|rms)\b', s, re.I) if num(m.group(1))] + [(dbu(num(m.group(1)), m.group(2)), m.group(0).strip()) for m in re.finditer(_LV, s)]
    return (*f, *lv[0]) if re.search(r'input|signal|sine|generator', s, re.I) and len(f) == 1 and lv and max(lv)[0] - min(lv)[0] < 0.1 else None

def _bench(text):
    """The readings a maker prints for builders -> ([(node or None, volts, f or None for DC, dBu in, words)], number of readings left out). Two shapes: a table with one column `Output voltage (VAC)` (with | or one cell a line) and test points `TP1 = 1.4 VAC`. A reading without its input level, its unit or a name of its own is left out."""
    out = []; lost = 0; T = None; cond = None; age = 0; named = bad = False
    def flush():
        nonlocal T, lost
        t, T = T, None
        if t and not t['rows']: lost += sum(bool(re.search(r'\dV$', x)) for x in t['pend'])      # cells run together
        if not t or not t['rows']: return
        cells = t['cells'] + t['pend']; al = cells + [w for _, w, _ in t['rows']]; own = [_sig(' '.join(c)) for _, _, c in t['rows']]; one = {x for x in map(_sig, al) if x}
        if not all(own): own = [*one] * len(own) if len(one) == 1 and len({hz(*x) for c in al for x in _HZ.findall(c)}) == 1 else []
        if t['n'] != 1 or not own: lost += len(t['rows']); return
        out.extend((None, v, s[0], s[1], f'{g(v)} VAC out for {s[2]} in: {w} [{"; ".join(c for c in cells if c)}]') for (v, w, _), s in zip(t['rows'], own))
    for raw in text.splitlines():
        l = re.sub(r'[‐‑‒–—−]', '-', raw).replace('*', '').strip(); pipe = l.startswith('|'); c = [x.strip() for x in (l.strip('|').split('|') if pipe else re.split(r'\s{2,}|\t', l))]
        if pipe and all(re.fullmatch(r':?-*:?', x) for x in c): continue
        if not l:
            if T and T['pipe']: flush()
            continue
        if re.match(r'#|«|\W*(?:Logged|Last Edit|Reply #|Posts:)', l): flush(); cond = None; named = bad = False; continue
        hd = [(i, m.group(1)) for i, x in enumerate(c) for m in [_OUTV.match(x)] if m]
        if hd:
            if T and not T['rows'] + T['cells'] + T['pend']: T['n'] += len(hd)
            else: flush(); T = dict(n=len(hd), m=hd[0][1], vi=hd[0][0], pipe=pipe, rows=[], cells=[], pend=[])
            continue
        if T and T['pipe'] and pipe:
            v = c[T['vi']] if len(c) > T['vi'] else ''; m = re.fullmatch(rf'({_U})\s*(m?)V?\s*(?:AC|rms)?', v, re.I); w = c[:T['vi']]
            if m: T['rows'].append((volts(m.group(1), m.group(2) or T['m']), ' '.join(w[1:] if len(w) > 1 else w), w))
            else: lost += bool(v)
            if len(w) > 1: T['cells'].append(w[0])
            continue
        if T and not T['pipe'] and not pipe and len(l) < 90 and len(re.findall(_PROSE, l, re.I)) < 2 and not re.fullmatch(r'conditions?|switch positions?|settings?', l, re.I):
            m = re.fullmatch(rf'({_U})\s*(m?)V\s*(?:AC|rms)?', l, re.I); P = T['pend']
            if m:
                w = [P.pop()] if P else []
                while P and (len(P[-1].split()) == 1 or re.search(r'(?:\band|[,&])$', P[-1])): w.insert(0, P.pop())      # a cell wrapped onto a second line
                T['cells'] += P; T['pend'] = []; T['rows'].append((volts(*m.groups()), ' '.join(w), P + w))
            else: P.append(l)
            continue
        flush()
        if re.fullmatch(r'(?:DC )?test points?|TP', c[0], re.I) and len(c) > 1: named = len(c) * (len(c) == 2 or len(c) == 3 and bool(re.match(r'desc|name|locat', c[1], re.I))); continue      # neighbours in the text of a drawing are no pair: only a table with its header, or `TP1 = `
        m = re.match(r'([^=:]+?)\s*[=:]\s*(.+)$', l); nm, v = (c[0], c[-1]) if named and len(c) == named or pipe and len(c) == 2 else m.groups() if m else ('', ''); m = _READ.fullmatch(v); nm = re.sub(r'\s*\(.*\)$', '', nm).strip('"“” ')
        pts = [f'TP{k}' for k in re.findall(r'\d+', nm)] if re.fullmatch(r'TP ?\d+(?:(?:\.\d+){2,}|(?:\s*(?:,|&|and)\s*(?:TP ?)?\d+)*)', nm) else [nm] if named and re.fullmatch(r'(?!(?:IC|[QUDRCTVJKL])\d)[A-Z][A-Z0-9+]{0,3}', nm) else []
        if pts and m and sum(bool(_READ.fullmatch(x)) for x in c) < 2:
            x = volts(*m.group(1, 2)); dc = m.group(3).upper() == 'DC'
            if bad or not dc and (not cond or x <= 0): lost += len(pts)
            else: out.extend((k, x, None, None, f'{k} {g(x)} VDC') if dc else (k, x, *cond[0][:2], f'{k} = {g(x)} VAC for {cond[0][2]} in: {cond[1]}') for k in pts)
            age = 0; continue
        s = _sig(l); age += 1; bad = bool(_BAD.search(l)); named = named and len(l.split()) < 7
        if s: cond = (s, l); age = 0
        elif age > 6: cond = None
    flush(); seen = {}
    for k, x, f, i, _ in out: seen.setdefault((k, f, i), set()).add(x)
    good = [r for r in dict.fromkeys(out) if r[0] is None or len(seen[(r[0], *r[2:4])]) == 1]; return good, lost + len(set(out)) - len(good)      # one point with two values: two revisions or two circuits

def _staff(text):
    """the posts of a forum's administrator (on the forum of a maker: the maker), without what they quote"""
    out = []; tail = []; keep = quote = False
    for l in text.splitlines():
        s = l.strip()
        if re.match(r'\W*Posts:\W*\d', s): keep = any(re.search(r'\badmin', t, re.I) for t in tail[-4:])
        elif re.match(r'\W*(?:Reply #\d|Logged\b)', s): keep = False
        elif re.match(r'\W*Quote from\b', s): quote = True
        elif quote and s: quote = False; keep = keep and s[0] == '>'
        out.append(l if keep and s[:1] != '>' else '#' if s else ''); tail += [s] if s else []
    return '\n'.join(out)

def _text(path):
    if path.lower().endswith('.pdf'):
        if not shutil.which('pdftotext'): return ''
        r = subprocess.run(['pdftotext', '-layout', path, '-'], capture_output=True, timeout=60); return r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else ''
    return read_text(path) if path.lower().endswith(('.txt', '.md', '.htm', '.html', '.csv')) else ''

def _pages(path):
    """pages of a PDF, 0 = unreadable or no PDF"""
    if not path.lower().endswith('.pdf') or not shutil.which('pdfinfo'): return 0
    m = re.search(rb'(?m)^Pages:\s*(\d+)', subprocess.run(['pdfinfo', path], capture_output=True, timeout=60).stdout); return int(m.group(1)) if m else 0

def _ocr(path):
    """the pages of a scan as text in <path>.txt, read by tesseract"""
    miss = [t for t in ('pdftoppm', 'tesseract') if not shutil.which(t)]
    if miss: sys.exit(f'FAIL --ocr needs {" and ".join(miss)}: `sudo apt-get install -y poppler-utils tesseract-ocr`, or read the pages by eye, write the rows by hand and settle the scan with a `# skip` line')
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(['pdftoppm', '-r', '200', '-gray', '-png', path, os.path.join(td, 'p')], check=True, timeout=600); png = sorted(glob.glob(os.path.join(glob.escape(td), '*.png')))
        text = '\f'.join(subprocess.run(['tesseract', f, '-', '--psm', '6'], capture_output=True, timeout=300).stdout.decode('utf-8', 'replace') for f in png)
    with open(path + '.txt', 'w', encoding='utf-8') as fh: fh.write(text)
    print(f'# OCR: {os.path.basename(path)}, {len(png)} page(s) -> {os.path.basename(path)}.txt', flush=True)

def printed_specs(root, unread=None, ocr=False):
    """-> [(src_id, kind, value, what is missing in words, draft row or None)] of every specification line of the sources that name this gear. `unread` (a list) takes the sources that were not read, with the reason."""
    from gmk.sources import _gap_items
    dec = find_ledger(root, None)[0]; cfg = gate_cfg(read_text(dec)) if dec else {}; gear = _gap_items(root)[0]; out = []; unread = [] if unread is None else unread
    man = load_manifest(os.path.join(root, (cfg.get('sources') or ['sources/manifest.tsv'])[0]), root)[0] or {}
    seen = {os.path.realpath(os.path.join(root, e.get('target') or '')) for e in man.values()}
    pages = [(os.path.splitext(os.path.basename(f))[0], {'kind': 'page', 'note': '', 'target': os.path.relpath(f, root).replace(os.sep, '/')}) for f in sorted(glob.glob(os.path.join(glob.escape(root), 'sources', 'ev', '*.txt'))) if os.path.realpath(f) not in seen]
    lp = os.path.join(root, 'sources', 'search_log.tsv'); urls = {c[5]: c[2] for c in (l.split('\t') for l in (read_text(lp).splitlines() if os.path.isfile(lp) else [])) if len(c) > 5}
    for sid, e in [*sorted(man.items()), *pages]:
        if e['kind'] == 'page' and any(x[1] != 'scan' for x in out): break      # saved pages count only while no source of the project prints a number of the machine
        p = os.path.join(root, e.get('target') or '')
        if e['kind'] not in ('file', 'drawing', 'page') or not os.path.isfile(p): continue
        text = _text(p); n = _pages(p) if len(text.strip()) < 40 else 0      # a scan: no text layer
        if n and ocr and not os.path.isfile(p + '.txt'): _ocr(p)
        scan = n and os.path.isfile(p + '.txt')
        if scan: text = read_text(p + '.txt')
        elif n and e['kind'] == 'file': out.append((sid, 'scan', n, f'{sid} ({os.path.basename(p)}): {n} page(s) without text, a scan, NOT READ: `gmk.py anchor specs --ocr --root {root}` reads it with tesseract; read by eye instead: write the rows, then `# skip {sid} scan {n}: <what the pages hold>`', None)); continue
        new = [(sid, kind, x, q, '\t'.join([metric, 'holdout', f'f={g(f)}' + (';ref_f=1000' if kind == 'fr' else ';at=out' if i[-1] == '@' else ''), i.rstrip('@'), g(t), tol, sid, 'service_manual', f'{lab}: {" ".join(v)}' if kind == 'fr' else q]))
               for lab, v in _statements(text) for kind, x, q, metric, f, i, t, tol in _read(lab, v)]
        flat = lambda t: re.sub(r'[\W_]', '', t.lower()).translate(str.maketrans('oil', '011') if scan else {})
        if flat(gear) not in flat(text):      # the datasheet of a part, not the manual of the machine
            why = f'does not name {gear}' + (f', yet holds {len(new)} number(s)' if new else '') if text.strip() else f'{n} page(s) without text, a scan: `--ocr`, or read it by eye' if n else 'no text, a picture or a damaged file: read it by eye'
            if scan and new: out.append((sid, 'scan', n, f'{sid} {why}: if it is this machine, write its name into {e["target"]}.txt, else `# skip {sid} scan {n}: <what it is>`', None)); continue
            unread.append(f'{sid} ({why})'); continue
        forum = _POST.search(text) or not p.lower().endswith('.pdf') and _FORUM.search(f'{urls.get(e["target"], "")} {e["note"]}'); why = []; bn, lost = _bench(text)
        if forum:
            if new: why.append(f'a forum post or a review, not a document of the maker: {len(new)} number(s) left to you: ' + ', '.join(f'{x[1]} {g(x[2])}' for x in new[:8]))
            k = lost + len(bn); new = []; bn = _bench(_staff(text))[0]; lost = k - len(bn)
        if lost: why.append(f'{lost} bench reading(s) left out: no input level, an unclear point or unit, the post of a reader, or cells run together (save the page with `|` between the cells)')
        new += [(sid, 'bench', x, w, '\t'.join(['tp_v' if f is None else 'out_dbu', 'holdout', f'node={k}' if f is None else f'f={g(f)}' + (f';out={k}' if k else ''), '-' if f is None else f'{i:.3f}', g(x) if f is None else f'{dbv(x):.2f}', '-', sid, 'forum' if forum else 'service_manual', w])) for k, x, f, i, w in bn]
        if scan: new = [(*x[:3], f'{x[3]} (read by OCR: compare with the page)', '# OCR ' + x[4]) for x in new]
        k = len(re.findall(r'\d\s*m?V\s?(?:AC|DC)\b', text))
        if not new and not why: why = [f'names {gear}, no number found' + (f'; {k} voltage(s) in V AC / V DC for you to read' if k else '')]
        if why: unread.append(f'{sid} ({"; ".join(why)})')
        if e['kind'] == 'page' and new: new = [(sid, 'page', 0.0, f'the saved page {e["target"]} prints {len(new)} number(s) of the machine: first `gmk.py sources add <id> {e["target"]} --page 1`', None)]
        out += new
    once = {}; by = {}; alt = {}; quote = lambda x: f'"{x[0]}" prints `{(x[4] or x[3]).split(chr(9))[-1].replace(LOW, "")}`'
    for x in sorted(out, key=lambda x: (x[4] or '')[:5] == '# OCR'):      # a number with a text layer before the same one read by OCR
        c = (x[4] or '\t' * 8).split('\t'); k = (x[1], x[2], c[2], *([c[3]] if x[1] == 'thd' else c[4:6] if x[1] == 'fr' else [x[0]] if x[1] == 'scan' else c[3:] if x[1] == 'bench' else [])); y = once.get(k)
        if x[4] and x[1] != 'bench': by.setdefault((x[1], *k[2:4 if x[1] == 'thd' else 3]), {}).setdefault(x[0], set()).add(k)
        if y and y[0] != x[0] and (LOW in x[3]) != (LOW in y[3]):      # `>` in one document, `less than` in the other
            x, y = (y, x) if LOW in x[3] else (x, y); t = f' (CONFLICT: {quote(y)}, {quote(x)}; taken from "{x[0]}")'; once[k] = (*x[:3], x[3] + t, x[4] + t)
        elif not y: once[k] = x
    for src in by.values():
        for k in {k for v in src.values() for k in v if k[0] == 'fr' and k[4] == '-' and any(q[3] == k[3] and q[4] != '-' for w in src.values() for q in w)}:      # the same number twice: the print with a tolerance
            once.pop(k); [v.discard(k) for v in src.values()]
        for i, j in ((i, j) for i in src for j in src if i < j):
            if len(src[i] - src[j]) == len(src[j] - src[i]) == 1: p, q = *(src[i] - src[j]), *(src[j] - src[i]); t = f'CONFLICT: {quote(once[p])}, {quote(once[q])}: choose one'; alt[p], alt[q] = (t, once[q]), (t, once[p])
    return [(*x[:3], alt[k][0], x[4], alt[k][1]) if k in alt else x for k, x in once.items()]

def specs_todo(root):
    """-> the printed_specs() that no row of targets.tsv covers and no line `# skip <src_id> <kind> <value>: <reason>` settles."""
    sp = printed_specs(root)
    if not sp: return []
    dec = find_ledger(root, None)[0]; cfg = gate_cfg(read_text(dec)) if dec else {}; tp = os.path.join(root, (cfg.get('targets') or ['targets.tsv'])[0]); lines = read_text(tp).splitlines() if os.path.isfile(tp) else []
    rows = [c for c in ([x.strip() for x in l.split('\t')] for l in lines if not l.startswith('#')) if len(c) >= 10]; skip = [m.groups() for m in (re.match(r'#\s*skip\s+(\S+)\s+(\w+)\s+([-+.\d]+)\s*:\s*(\S.{9,})', l) for l in lines) if m]
    fl = lambda s: float(s) if re.fullmatch(r'[-+]?\d+(\.\d+)?', s) else None; eq = lambda a, b: a is not None and b is not None and abs(a - b) < 0.011
    def covered(sid, kind, x, _q, row, other=None):
        if other and covered(*other): return True
        if any(k == kind and eq(fl(v), x) and (s == sid or k != 'scan') for s, k, v, _ in skip): return True
        r = (row or '').split('\t')
        for c in rows:
            if kind == 'bench' and [c[1], *c[4:6]] == [r[0], *r[3:5]] and {*r[2].split(';')} <= {*c[3].split(';')}: return True
            f = re.search(r'(?:^|;)\s*f=([\d.]+)', c[3])
            if kind == 'fr' and (c[1] == 'fr_db' or c[1] == 'out_dbu' and 'ref_f=' in c[3]) and f and eq(fl(f.group(1)), x) or kind == 'thd' and c[1] in ('thd_pct', 'thd_max_pct') and eq(fl(c[5]), x): return True
            if kind == 'gain' and c[1] == 'out_dbu' and 'ref_f=' not in c[3] and fl(c[4]) is not None and eq(fl(c[5]) - fl(c[4]), x): return True
            if kind in ('in', 'out') and (eq(fl(c[4]), x) or eq(fl(c[5]), x) or re.search(rf'(?<![\d.]){re.escape(g(x))}(?![\d.])\s*dB', c[9])): return True
        return False
    return [s for s in sp if not covered(*s)]

def set_todo(root):
    """-> what S1 asks of targets.tsv, or '': the rows with a signal that do not say where the switches and pots of the netlist stand. No netlist yet (S0): nothing to name, nothing asked."""
    import audit_netlist
    dec = find_ledger(root, None)[0]; cfg = gate_cfg(read_text(dec)) if dec else {}; tp = os.path.join(root, (cfg.get('targets') or ['targets.tsv'])[0]); refs = set()
    for f in [os.path.join(root, x) for x in cfg.get('netlist') or []] or glob.glob(os.path.join(glob.escape(root), 'netlist', '*.net')):
        if os.path.isfile(f): refs |= {k[1] for k, v in audit_netlist.read(f)[0].items() if v[0] in ('SWITCH', 'POT')}
    ids = [c[0] for c in (l.split('\t') for l in (read_text(tp).splitlines() if os.path.isfile(tp) else []) if not l.startswith('#')) if len(c) >= 10 and c[1] != 'tp_v' and 'set=' not in c[3]]
    refs = sorted(refs); return f'{", ".join(ids) or "each new row"}: add to cond the positions the maker means, `;set=<ref>=<position>,..` ({", ".join(refs[:12])}{", .." if len(refs) > 12 else ""})' if refs else ''

def cmd_specs(a):
    """gmk.py anchor specs [--ocr] [--root DIR]   the numbers the maker prints for this machine that targets.tsv does not hold yet, as rows ready to append:
         gmk.py anchor specs --root <P> >> <P>/targets.tsv
       Read from the files in sources/manifest.tsv whose text names the gear; the others are listed as `not read`. Give in_dbu where the row holds `-` for a level. The switch and pot positions the maker means (`;set=SW1=HI,P1=1` in `cond`) come at S1, when the netlist names them: `stage check S1` lists the rows. The response is `out_dbu` with `ref_f` at -60 dBu (it runs through transistors, `fr_db` does not); `at=out` = the maker prints the level at the output.
       --ocr: a scan (a PDF without text) is read with tesseract into <file>.pdf.txt; its rows are `# OCR M..`: compare each number with the page, then remove `# OCR `.
       Two documents that disagree: `# CONFLICT` names both, their rows are `# CHOOSE M..`: remove `# CHOOSE ` from the one that holds.
       A number that cannot be a target: `# skip <src_id> <fr|thd|gain|in|out> <value>: <reason>` in targets.tsv."""
    a = list(a); root = '.'; ocr = '--ocr' in a; a = [x for x in a if x != '--ocr']
    if '--root' in a and a.index('--root') + 1 < len(a): i = a.index('--root'); root = a[i + 1]; del a[i:i + 2]
    if a: print(cmd_specs.__doc__); sys.exit(0 if a[0] in ('-h', '--help') else 2)
    unread = []; printed_specs(root, unread, ocr); todo = specs_todo(root); tp = os.path.join(root, 'targets.tsv'); used = len(re.findall(r'(?m)^M\d+\t', read_text(tp))) if os.path.isfile(tp) else 0
    if not shutil.which('pdftotext'): print('# WARN no `pdftotext` on this computer (poppler-utils): PDF manuals were not read')
    for t in todo:
        if t[4] is None: print('# ' + t[3])
    if unread: print('# not read: ' + ', '.join(unread))
    scans = sum(t[1] == 'scan' for t in todo); todo = [t for t in todo if t[4]]
    print(f'# {len(todo)} number(s) printed by the maker without a row' + (f'; NOT A RESULT yet: {scans} scan(s) not read, see above' if scans else '') + (f'; {t}' if (t := set_todo(root)) else ''))
    for k, (_, _, _, q, r, *alt) in enumerate(todo, used + 1): print((f'# {q}\n# CHOOSE ' if alt else '') + ('# OCR ' if r[:6] == '# OCR ' else '') + f'M{k}\t' + r.removeprefix('# OCR '))
    if scans and not todo: sys.exit(1)
