#!/usr/bin/env python3
"""s1_check.py bom-parse|bom-diff|op-compare|read2|lvs ... (S1: parts list -> BOM.csv / netlist vs BOM / điểm DC / hai lần đọc schematic).
Chuyển từ gmk.py ở 0.14.0 (lệnh hiếm). Logic giữ nguyên; helper lấy từ gmk.py."""
import collections, math, os, re, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import audit_netlist, check_sync
from gmk.core import REMOVED
from gmk.dk import dk_setup
from gmk.gate.s1_gate import one_reading
from gmk.spice import fixtures, run_ngspice, spice_deck

def _bom_val_eq(kind, net_val, bom_val):
    if bom_val.upper() == net_val.upper():
        return True
    if kind in ('R', 'C', 'C_BP', 'C_POL', 'L', 'POT', 'RHEOSTAT'):
        try:
            a = check_sync.si(net_val)
            b = check_sync.si(bom_val)
            return a != 0 and abs(a - b) / max(abs(a), abs(b)) < 1e-6
        except (ValueError, KeyError, ZeroDivisionError, TypeError):
            pass
    return False

def _norm_bom_val(board, kind, value):
    v = (value or '').strip()
    if kind == 'C_BP':
        return v.removeprefix('BP').removesuffix('F').lower()
    if kind == 'C_POL' or (kind == 'C' and '-' in v):
        return v.split('-')[0].removesuffix('F').lower()
    if kind == 'C':
        return re.sub(r'^(\d+)\.(\d+)(\w)$', r'\1\3\2', v.removesuffix('F').lower())
    if kind == 'BUSSED_RN':
        return v.split()[-1] if v else v
    if kind == 'XFMR':
        return v.removeprefix('Ratio ')
    if kind in ('SOCKET', 'HEADER'):
        return 'SIL_4' if v == '4 pins' else v
    if kind == 'HEAD_COIL':
        return 'UNMARKED' if not v else v
    if kind == 'LED':
        return {'Green': 'GRN', 'Yellow': 'YEL', 'Red': 'RED'}.get(v, v)
    if kind in ('POT', 'RHEOSTAT'):
        return re.sub(r'^\d+x\s*', '', v, flags=re.I).replace(' ', '')
    if kind == 'SWITCH':
        return re.sub(r'^(\d+)\s*[x\u00d7]\s*(\d+)\s*(?:pos(?:itions?)?|ways?)?\.?$', r'\1x\2', v, flags=re.I)
    if kind == 'TESTPOINT':
        return '-' if not v else v
    return v

def _expand_refs(tok):
    """`R7` / `R10-R14` / `R10-14` / `C20-C22,RLY1` -> [ref, ...]; None if any piece is not a reference designator or the range runs backwards."""
    out = []
    for p in tok.split(','):
        m = re.fullmatch(r'([A-Za-z]{1,5})(\d{1,4})(?:-([A-Za-z]{0,5})(\d{1,4})|([A-Za-z]))?', p)
        if not m or (m.group(4) and (m.group(3) not in ('', m.group(1)) or int(m.group(4)) < int(m.group(2)))): return None
        out += [p] if not m.group(4) else [f'{m.group(1)}{i}' for i in range(int(m.group(2)), int(m.group(4)) + 1)]
    return out

_NO_REASON = {'tbd', 'todo', 'none', 'nil', 'null', 'xxx', 'yes', 'skip', 'ignore', 'ignored', 'reason', 'na', 'later', 'unknown', 'idk'}

def _is_reason(why):
    """At least two letters that are not a reference designator or a placeholder."""
    return sum(len(y) for x in why.split() if not _expand_refs(x.strip(',')) for y in [re.sub(r'[\W\d_]', '', x)] if y.lower() not in _NO_REASON) >= 2

def _part_of(kind, name, ref):
    """`SW1a` is a unit of SW1; `SW4b60` is a contact (pole b, position 60) of the rotary switch SW4."""
    return name[:-1] == ref and name[-1].isalpha() or kind == 'SWITCH' and bool(re.fullmatch(re.escape(ref) + r'[A-Za-z]\d{1,3}', name))
_ADD = '; the drawing shows it and the parts list does not (a split switch, a winding resistance): add a row to BOM.csv: refs={} value_as_printed={} source=<drawing, page>'

def _ignore_file(path, instances):
    """-> ({REF or BOARD.REF}, [FAIL lines]): parts outside the modelled part of the machine, one reason per line; none of them may be in the netlist."""
    if not os.path.isfile(path): sys.exit(f'FAIL ignore file not found: {path}')
    refs, errs, bn = set(), [], os.path.basename(path)
    with open(path, encoding='utf-8-sig') as f:
        lines = f.read().splitlines()
    for ln, l in enumerate(lines, 1):
        if not l.strip() or l.lstrip().startswith('#'): continue
        tok, _, why = l.strip().replace('\t', ' ').partition(' '); why = why.strip()
        b, _, spec = tok.rpartition('.'); got = _expand_refs(spec)
        if got is None: errs.append(f'FAIL {bn} line {ln}: {tok!r} is not REF, REF-REF or a comma list of them (`C20-C28 power supply`)'); continue
        w = why.split(); n = next((i for i, x in enumerate(w) if not _expand_refs(x.strip(',')) or re.match('[A-Za-z]+', x)[0] not in _PFX), 0)
        if n: errs.append(f'FAIL {bn} line {ln}: refs are joined by commas, not blanks: write `{",".join([tok, *(x.strip(",") for x in w[:n])])} {" ".join(w[n:])}`'); continue
        if not _is_reason(why): errs.append(f'FAIL {bn} line {ln}: {tok} has no reason (`{tok} power supply`)'); continue
        for r in got:
            if any((k[1] == r or _part_of(instances[k][0], k[1], r)) and (not b or k[0] in (b, None)) for k in instances):
                errs.append(f'FAIL {bn} line {ln}: {r} is in the netlist, so it is modelled: check it, do not ignore it' + _ADD.format(r, '<value>'))
            refs.add(f'{b}.{r}' if b else r)
    return refs, errs

def cmd_bom_diff(a):
    """python3 kit/tools/extra/s1_check.py bom-diff <net> <bom.csv> [--board B] [--ignore REF,...] [--ignore-file scope.tsv] [--allow SPEC,...]
      --ignore: comma-separated REF or BOARD.REF to skip (e.g. MAIN.J500)
      --ignore-file: parts outside the modelled part of the machine, one line each: `REF[-REF][,REF..] <reason>` (`C20-C28 power supply`);
                a line without a reason, or a ref that is in the netlist, is a FAIL
      --allow:  comma-separated [BOARD.]REF:NETVAL=BOMVAL for documented deltas
      CSV schema (header row, UTF-8/UTF-8-SIG):
        refs (or ref)                       space-separated ref designators (required)
        value_effective | value_as_printed | value   part value (one of these)
        board                               optional board prefix (overrides --board)
        qty                                 optional integer count (checked vs len(refs); 0 for NC/DNP)
        status                              optional: fitted (default), or source_nc/nc/dnp/not_fitted"""
    import csv
    a = list(a)
    if '-h' in a or '--help' in a:
        print(cmd_bom_diff.__doc__)
        return
    opt = {'--board': None, '--ignore': '', '--ignore-file': None, '--allow': ''}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 2: sys.exit(cmd_bom_diff.__doc__)
    net, bom_path = a
    if not os.path.isfile(net): sys.exit(f'FAIL netlist not found: {net}')
    if not os.path.isfile(bom_path): sys.exit(f'FAIL BOM not found: {bom_path}')
    rows, _ = audit_netlist.read(net)
    instances = {k: v for k, v in rows.items() if not opt['--board'] or k[0] in (opt['--board'], None)}
    ignores = {x.strip() for x in opt['--ignore'].split(',') if x.strip()}
    scope, scope_errs = _ignore_file(opt['--ignore-file'], instances) if opt['--ignore-file'] else (set(), [])
    ignores |= scope
    is_ignored = lambda b, r: r in ignores or (f'{b}.{r}' in ignores if b else False)
    allows = {}
    for spec in [x.strip() for x in opt['--allow'].split(',') if x.strip()]:
        if ':' not in spec or '=' not in spec: sys.exit(f'FAIL invalid --allow spec: {spec}')
        target, pair = spec.split(':', 1)
        nv, bv = pair.split('=', 1)
        m_rng = re.match(r'^([A-Za-z0-9_]+\.)?([A-Za-z_]+)(\d+)\.\.(?:\1)?([A-Za-z_]*)(\d+)$', target)
        if m_rng and (not m_rng.group(4) or m_rng.group(4) == m_rng.group(2)):
            pfx, stem, i0, i1 = (m_rng.group(1) or ''), m_rng.group(2), int(m_rng.group(3)), int(m_rng.group(5))
            for idx in range(min(i0, i1), max(i0, i1) + 1):
                allows[f'{pfx}{stem}{idx}'] = (nv.upper(), bv.upper())
        else:
            allows[target] = (nv.upper(), bv.upper())
    is_allowed = lambda b, r, nv, bv: (
        allows.get(f'{b}.{r}') == (nv.upper(), bv.upper()) or allows.get(r) == (nv.upper(), bv.upper())
    )
    parts = {}
    ignored_keys = set()
    errs = scope_errs
    collapsed_used = set()
    with open(bom_path, encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        fields = {h.strip() for h in (reader.fieldnames or []) if h}
        has_ref = bool(fields & {'refs', 'ref'})
        has_val = bool(fields & {'value_effective', 'value_as_printed', 'value'})
        missing_cols = []
        if not has_ref: missing_cols.append('refs (or ref)')
        if not has_val: missing_cols.append('value_effective|value_as_printed|value')
        if missing_cols:
            sys.exit(f'FAIL BOM CSV missing required column(s): {", ".join(missing_cols)}')
        for row in reader:
            b = (row.get('board') or opt['--board'] or '').strip() or None
            if opt['--board'] and b not in (opt['--board'], None):
                continue
            status = (row.get('status') or 'fitted').strip()
            refs_raw = (row.get('refs') or row.get('ref') or '').strip()
            refs = refs_raw.split()
            val_raw = (row.get('value_effective') or row.get('value_as_printed') or row.get('value') or '').strip()
            qty_s = (row.get('qty') or '').strip()
            def _pqty(qs):
                try:
                    fv = float(qs)
                    return int(fv) if fv.is_integer() else None
                except ValueError: return None
            qty_v = _pqty(qty_s) if qty_s else None
            if qty_s and qty_v is None:
                errs.append(f'FAIL {b or ""}.{refs_raw}: invalid qty={qty_s}'); continue
            if status.lower() in ('source_nc', 'nc', 'dnp', 'not_fitted'):
                if qty_s and qty_v != 0:
                    errs.append(f'FAIL {b or ""}.{refs_raw}: {status} has qty={qty_s} != 0')
                for r in refs:
                    if any(k[1] == r and (b is None or k[0] in (b, None)) for k in instances):
                        errs.append(f'FAIL {f"{b}." if b else ""}{r}: {status} in BOM but present in netlist')
                continue
            if status.lower() not in ('fitted', '') or not refs:
                continue
            if qty_s and qty_v != len(refs):
                errs.append(f'FAIL {b or ""}.{refs_raw}: qty={qty_s} != {len(refs)} refs')
            row_b = b
            for r in refs:
                b = row_b
                if b is None:
                    cand = {k[0] for k in instances if k[1] == r or _part_of(instances[k][0], k[1], r)}
                    if len(cand) == 1: b = cand.pop()
                key = (b, r)
                tag = f'{b}.{r}' if b else r
                if key in parts:
                    errs.append(f'FAIL {tag}: duplicate ref in BOM')
                    continue
                parts[key] = row
                if is_ignored(b, r):
                    ign_key = key if key in instances else ((None, r) if (None, r) in instances else key)
                    ignored_keys.add(ign_key)
                    continue
                inst_key = key if key in instances else ((None, r) if (None, r) in instances else None)
                if inst_key is not None:
                    kind, net_val, _ = instances[inst_key]
                    collapsed_used.add(inst_key)
                    bom_val = _norm_bom_val(b, kind, val_raw)
                    if not _bom_val_eq(kind, net_val, bom_val) and not is_allowed(b, r, net_val, bom_val):
                        errs.append(f'FAIL {tag}: value mismatch (netlist={net_val}, bom={bom_val})')
                else:
                    sub_keys = [k for k in instances if k[0] == b and _part_of(instances[k][0], k[1], r)]
                    if not sub_keys:
                        errs.append(f'FAIL {tag}: in BOM ({val_raw}) but missing in netlist')
                    else:
                        rot = [k[1][len(r):].lower() for k in sub_keys if len(k[1]) > len(r) + 1]; pos = max((sum(x[0] == y[0] for y in rot) for x in rot), default=0); mm = re.match(r'(\d+)x(\d+)$', _norm_bom_val(b, 'SWITCH', val_raw))
                        if rot and mm and (len({x[0] for x in rot}) > int(mm[1]) or pos > int(mm[2])): errs.append(f'FAIL {tag}: {len({x[0] for x in rot})} poles, {pos} positions in the netlist, the BOM says {val_raw}')
                        for sk in sorted(sub_keys):
                            collapsed_used.add(sk)
                            kind, net_val, _ = instances[sk]
                            bom_val = _norm_bom_val(b, kind, val_raw)
                            if not _bom_val_eq(kind, net_val, bom_val) and not is_allowed(b, sk[1], net_val, bom_val) and not is_allowed(b, r, net_val, bom_val):
                                errs.append(f'FAIL {b}.{sk[1]}: value mismatch (netlist={net_val}, bom={bom_val})')
    for k in sorted(instances, key=lambda x: (x[0] or '', x[1])):
        if k not in collapsed_used:
            if is_ignored(k[0], k[1]) or instances[k][0] == 'EDGE':      # `J1 EDGE` is where the model ends, no part to buy
                ignored_keys.add(k)
                continue
            tag = f'{k[0]}.{k[1]}' if k[0] else k[1]
            errs.append(f'FAIL {tag}: in netlist ({instances[k][0]} {instances[k][1]}) but missing in BOM' + _ADD.format(k[1], instances[k][1]))
    if errs:
        print('\n'.join(errs))
        sys.exit(1)
    print(f'PASS | {len(parts)} BOM refs | {len(instances)} netlist instances | 0 mismatches | ignored={len(ignored_keys)}')

_PFX = set('R RN RV VR RT PTC NTC C CV VC L FB D LED ZD DZ Z BR Q TR U IC V VT T TX K RL RLY RLA RY J JP CN CON P POT SW S F X XTAL Y TP LP HD OC OPTO RES CAP IND MOV VDR LDR E JMP LD'.split())      # designators read where no column header says which cell holds refs
_REF = r'[A-Za-z]{1,5}[1-9]\d{0,3}[A-Ha-h]?(?![A-Za-z0-9]|\.\d)'      # not `X7R`, `R5K`; under a header that names the ref column any letter may follow (`C2M`)
_SEP = r'(?:\s*(?:[-,;&+/\u2013\u2014\u2026]|\.{2,3})\s*|\s+(?:to\s+)?)'
_BARE = re.compile(r'(?:[BN]P\s*)?(\d+(?:[.,]\d+)?)\s*(?:([pnu\u00b5\u03bcm])[FH]?|([kKMGRr])|([FH])|(?:\u2126|\u03a9|ohms?))?(\d*)((?:[\s/,-]+\d+(?:[.,/]\d+)?\s*(?:k?V|W|%|\u2030))*)', re.I)
_NC = re.compile(r'(?:n\.?/?c\.?|dn[pfi]|not (?:connected|fitted|used|populated)|do not (?:fit|populate)|omit(?:ted)?|unused)\s*$', re.I)
_DNP = re.compile(r'\b(?:DN[PFI]|(?:do )?not (?:fit|fitted|populated?|install|installed|stuff|stuffed))\b', re.I)      # the same inside a longer remark
_ODD = re.compile(r'\d\s*[pnu\u00b5\u03bckKMR]?F?\s*(?:[-~\u2013\u2014\u2026]|\.{2,3}|\bto\b)\s*\d+(?:[.,]\d+)?\s*[pnu\u00b5\u03bckKMR](?![a-z])|(?<![\d.,])[1-9]\d{0,2}(?:,\d{3})+(?!\d)')      # a range (`10-100k`); `1,000uF`: a thousand or one?
_ANY = re.compile(r'(?<![A-Za-z0-9.])(?<![A-Za-z0-9]-)([A-Za-z]{1,5})0*[1-9]\d{0,3}[A-Ha-h]?(?![A-Za-z0-9]|\.\d)')
_SIZE = re.compile(r'[RCL](?:0402|0603|0805|1206|1210|1812|2010|2512)|RN[5-7][05][A-Z]?')      # chip sizes and resistor series that read like refs
_PKG = re.compile(r'(?:DIP|SOIC|SO|SOT|SOD|TO|DO)-?\d+\w*', re.I)
_PACK = re.compile(r'[A-Z]{1,3}\d+(?:_\d+)?-\d+X\d+\S*|E\d+(?:[.,]\d+)?-\d+(?:[.,]\d+)?(?=[\s|]|$)')      # EAGLE packages: `C050-025X075`, `E2,5-6`
_OHM = re.compile(r'(?<=\d)(\s*)(?:(kilo?|mega?|[km])\s?-?(ohms?|\u03a9|\u2126)|meg)(?![A-Za-z])', re.I)      # `10 kohm`, `2.2 Meg`: the unit words after a number
_LOOSE = re.compile(r'(?:[kmgr]|kilo?|mega?|milli|micro)?[\s-]*(?:ohms?|\u03a9|\u2126)|kilo|mega?|[km](?:\d{1,2}|W)?|r|\S*\ufffd\S*', re.I)      # a word that may be the unit of the plain number before it: R; next: C and L
_LOOSE_CL = re.compile(r'(?:[pnu\u00b5\u03bcmk]|mm|uu|\ufffd)?(?:fd?|hy?)s?|[pnu\u00b5\u03bcm]\d{0,2}|(?:pico|nano|micro|milli)?[\s-]*(?:farads?|henr(?:y|ys|ies))|pico|nano|micro|milli|\S*\ufffd\S*', re.I)
_MECH = re.compile(r'heat[\s-]*sink|socket|washer|screw|bolt|\bnuts?\b|insulat|mica\b|spacer|stand-?off|bracket|\bclips?\b|cooler', re.I)
_JOIN = {'or', 'and', 'to', 'alt', 'bis', 'oder', 'und', 'thru'}      # `10k or 22k`: two values, no remark
_TITLE = re.compile(r'\b(?:parts? ?list|bom|schematic|pcb|rev|version|page)\b', re.I)
_HEAD = {'ref': ('ref refs reference references designator designators refdes', 'part parts position component components'),
         'val': ('value values val comment value_as_printed', 'part type component device'), 'qty': ('qty quantity qnty pcs count amount', ''), 'desc': ('description desc', '')}

def _ohm(v): return _OHM.sub(lambda m: m.group(0) if m.group(2) == 'm' and m.group(3)[0] in 'oO' else m.group(1) + ('M' if not m.group(2) or len(m.group(2)) > 1 and m.group(2)[0] in 'mM' else m.group(2)[0]), v)      # `10 kohm` -> `10 k`; not `5 mohm`: milli or mega?

def _bare(v):
    """`6K8- 0.1%` -> 6K8, `BP47uF-16V` -> 47u, `4,7 k` -> 4.7k, `10 kohm` -> 10k; '' if `v` is more than one R/C/L value with ratings."""
    v = _ohm(v)
    if _ODD.search(v): return ''
    m = _BARE.fullmatch(v.strip()) if not re.match(r'1/\d+\s*W', v) else None
    if not m and not re.search(r'\d\s*[x\u00d7*]\s*\d|\bor\b', v):                # `Elko 47uF/400V (7,5mm)`: the one value between the words
        one = re.findall(r'(?<![\w.,])\d+(?:[.,]\d+)?\s*(?:[pnu\u00b5\u03bc]F?|[nu\u00b5\u03bcm]H|[kKMR])\d{0,2}(?![A-Za-z0-9])', v); m = _BARE.fullmatch(one[0]) if len(one) == 1 else None
    if not m or (m.group(5) and ('.' in m.group(1) or ',' in m.group(1) or not (m.group(2) or m.group(3)))): return ''
    return m.group(1).replace(',', '.') + (m.group(2) or m.group(3) or '').replace('\u00b5', 'u').replace('\u03bc', 'u') + m.group(5)

def _ref_list(s, known=True):
    """-> (refs, rest of the cell) for a cell that starts with designators, else ([], s). `known`: only the usual prefixes.
    A list that goes on with something unreadable (`R1, Rx`), or `Q1 J201` (a list, or a part and its type?), is refused: ([], s)."""
    ref1 = _REF if known else _REF.replace('A-Ha-h', 'A-Za-z'); m = re.match(rf'{ref1}(?:{_SEP}{ref1})*', s)
    if not m: return [], s
    refs = []; prev = None
    for sep, ref in re.findall(rf'(^|{_SEP})({ref1})', m.group(0)):
        pfx = re.match('[A-Za-z]+', ref).group(0); sep = sep.strip()
        if known and pfx not in _PFX: return ([], s) if sep or not refs else (refs, s[s.index(ref, len(refs[0])):])
        if refs and not sep and pfx != prev: return [], s
        if sep and sep not in ',;&+/':
            rng = _expand_refs(f'{refs[-1]}-{ref}')
            if not rng: return [], s
            refs += rng[1:]
        else: refs.append(ref)
        prev = pfx
    rest = s[m.end():]
    if re.match(r'\s*[,;&+/-]\s*\S', rest): return [], s
    return refs, rest.strip(' ,;:=')

def _unit(v):
    """_bare(v) if it carries a unit letter (`10k`, not `0805`, `1N4148`, `1U`), else ''."""
    e = _bare(v); return e if re.fullmatch(r'[\d.]+[pnukKMRr]\d{0,2}', e) or re.fullmatch(r'[\d.]+[PNU]', e) and re.search('[PNU]F', v) else ''

def _glue(s, at='^'): return re.sub(at + r'(\d+(?:[.,]\d+)?)\s+(m[FHh]|(?i:[pnu\u00b5\u03bc]?[FH]|[kR]|meg|(?:kilo?|mega?|[km])?\s?-?(?:ohms?|\u03a9|\u2126))|[pnu\u00b5\u03bcM])(?![A-Za-z0-9])', lambda m: m.group(1) + re.sub(r'\s', '', m.group(2)), s)      # `10 nF ..` -> `10nF ..`, `10 k Ohm` -> `10kOhm`
_glue_all = lambda s: _glue(s, r'(?<![\w.,])')

def _words(s): return [w for w in re.split(r'[\s|;()=:]+|,(?!\d)', s) if w]

def _refs_in(s): return [m for m in _ANY.finditer(s) if m.group(1).upper() in _PFX and not _SIZE.fullmatch(m.group(0))]

def _left_over(refs, v, own, known, lead_ok, named=None):
    """Refs that stand in the cells of a row read as `refs` = v -> ([parts nobody read], [lead spacings], [unknown refs in the other columns]). `known`: every ref read anywhere in the list; `lead_ok`: the cells in which `R5` may be a lead spacing;
    `named`: a row with one cell per header column: (the columns of ref, value and qty, the only ones that hold parts; the columns of remarks)."""
    text = ' | '.join(own); pfx = re.match('[A-Za-z]+', refs[0]).group(0); left, lead, other = [], [], []
    for m in _refs_in(text):
        r = m.group(0); nxt = (_words(_glue_all(text[m.end():]).lstrip(' |,')) or [''])[0]; pack = _PACK.match(text, m.start())
        if r in refs: continue
        far = pack and (_words(text[pack.end():].lstrip(' |,')) or [''])[0]
        if pack and ('X' in pack.group(0) or pfx == 'C' and not _unit(far) and not re.match(r'\d\d', far)): continue
        if pfx == 'C' and re.match(r'R\d', r) and not _unit(nxt) and (re.search(r'(?:spacing|pitch)\W*$', text[:m.start()], re.I) or re.search(r'\d\s*mm\W*$', text[:m.start()], re.I) and not re.search(r'\d', nxt) or any(r in c.split('/') and re.fullmatch(r'R\d+(?:\.\d+)?(?:/R\d+(?:\.\d+)?)*', c) for c in lead_ok)):
            lead += [r] if r not in known else []; continue
        if m.group(1) != pfx and pfx not in ('R', 'C', 'L', 'RN') and (re.search(rf'{r}(?!\d)', (v.split() or [''])[0]) or re.search(rf'\bor {r}\b', v)): continue      # `U1 L4949`, `Q1 2SK170 .. K170`: a type, not a ref
        col = next(i for i in range(len(own)) if m.start() < len(' | '.join(own[:i + 1])))
        if named and col not in named[0]:
            whole = r in _ref_list(own[col])[0] and not _ref_list(own[col])[1]      # `R1,10k,R2,22k` under four other names?
            if _unit(nxt) and (whole and col + 1 not in named[0] or not whole and r not in known) or own[col].startswith(r) and m.group(1) == pfx and r not in known: left.append(r)
            elif r not in known and not r.islower(): other.append(r)      # `u47`: a marking
            continue
        valued = _unit(nxt) or re.search(r'\d.*\d', nxt) and not re.fullmatch(r'[\d.,]+k?V', nxt)
        if not valued and (m.group(1).islower() or r in known and r not in v): continue      # named in a remark, read on its own line
        left.append(r)
    return left, lead, other

def _wrong_value(refs, v, q, own, header, named, sep):
    """-> (why `v` cannot be trusted as the value of `refs`, or '', [other values that stand in a remark])."""
    pfx = re.match('[A-Za-z]+', refs[0]).group(0)
    if re.fullmatch(r'\d{3}', q) and int(q) != len(refs): return f'{q}: the qty or the value?', []
    if pfx not in ('R', 'C', 'L', 'RN'):
        other = [c for c in own if c != v and re.fullmatch(r'\S*\d\S*\d\S*', c) and not re.fullmatch(r'\d{1,2}|[\d.,]+k?V', c) and not _PKG.fullmatch(c) and not _ref_list(c)[0]]
        return (f'{v} or {" or ".join(other)}?' if not header and other and (_PKG.fullmatch(v) or not re.search(r'\d.*\d', v)) else ''), []
    if _ODD.search(_ohm(v)): return f'{v} is a range, or its comma may be a thousands mark', []
    w = [x for c in own for x in _words(_glue(c))]; m = re.fullmatch(r'([\d.,/-]*\d)(\S*)', (_words(_glue(v)) or [''])[0])      # `10 microfarad`, `10 | k`, `5mohm`
    for unit in [m.group(2) if not _bare(m.group(0)) or m.group(2) in ('MF', 'Mf', 'mf') else ''] if m and m.group(2) else [b.strip('.,-') for a, b in zip(w, w[1:]) if m and a == m.group(0)]:
        if (_LOOSE if pfx[0] == 'R' else _LOOSE_CL).fullmatch(unit): return f'{m.group(1)} {unit}: the unit was not read', []
    rest = _ref_list(re.sub(r'^\d{1,3}\W+', '', sep.join(own)))[1].lstrip(' |')      # what stands behind the refs
    if not header and q and rest.startswith(q + sep) and re.match(r'(?![BN]P)[^\d.]', v) and _unit(v): return f'{q} or {v}?', []      # `R1 | 1 | change to 330k`
    if not header and not _unit(v):                               # `R1 | 1 | 47`, `47 | R1 | 1`: more plain numbers than a value and a qty
        num = [c for c in own if c.isdigit() and not _SIZE.fullmatch('R' + c)]
        for x in (v, str(len(refs))):
            if x in num: num.remove(x)
        if num: return f'{v} or {" or ".join(num)}?', []
    if not header and _SIZE.fullmatch('R' + v): return f'{v} is a chip size', []
    u = _unit(v); same_kind = lambda w: bool(re.search('[kKMRr]' if pfx[0] == 'R' else '[pnuPNU]', _unit(w)))
    twice = lambda t: same_kind(t) and (not _bom_val_eq('R', _unit(t), u) if u else t not in _words(_glue_all(v)))
    other = [t for t in _words(_glue_all(sep.join(own))) if twice(t)]
    if not other: return '', []
    if not v: return f'no value{" under the header" if header else ""}; is it {" or ".join(other)}?', []
    free = named and (u or _bare(v) and not _SIZE.fullmatch('R' + v)); said = []      # `R3 4k7 use 5k6 for more gain`: the value stands right behind the ref, the other one behind a word
    cells = [(c, i in named[1]) for i, c in enumerate(own) if i not in named[0]] if free else [(c, False) for c in rest[len(v):].split('|')] if u and rest.startswith(v) else []
    for cell, word in cells:
        for t in _words(_glue_all(cell)):
            if twice(t): said.append(t if word else '')
            elif re.fullmatch(r'[A-Za-z]{2,}', t.strip('.,')) and t.lower() not in _JOIN: word = True
    if said and all(said): return '', said
    return f'{v} or {" or ".join(dict.fromkeys(other))}?', []

def _holds_part(raw, cells, n):
    """Does a line that was not read plainly hold a part? n: the first cells, where a ref counts even beside a title word."""
    if any(_unit(w) for w in [*cells, *_words(raw)]) or any(m.start() == 0 for c in cells[:n] for m in _refs_in(c)): return True
    return not _TITLE.search(raw) and bool(_refs_in(raw) or re.match(r'(?!M\d)[A-Z]{1,5}0*[1-9]\d?[A-Za-z]?[\s:=,;/-]', raw))      # an unknown prefix, but not `M3 washer`, `TO220`

def _bom_header(cells):
    """-> {'ref': column, 'val': .., 'qty': .., 'desc': .., 'n': number of ref columns} or None."""
    low = [re.sub(r'[\s.:]*(\(s\))?[\s.:]*$', '', c.lower()).replace('reference designators', 'refs').replace('reference designator', 'ref') for c in cells]; h = {}; n = 0
    for tier in (0, 1):
        for k, names in _HEAD.items():
            nm = names[tier].split(); hit = [i for i, c in enumerate(low) if c in nm and i not in h.values()]
            if k == 'val': hit.sort(key=lambda i: nm.index(low[i]))      # `Value` before `Comment`
            if hit and k not in h: h[k] = hit[0]; n = len(hit) if k == 'ref' else n
    if 'ref' not in h or not ('val' in h or 'qty' in h): return None
    lo, hi = sorted((h['ref'], h.get('val', h['ref'])))
    return {**h, 'n': n, 'cols': len(cells), 'note': {i for i, c in enumerate(low) if re.match('note|remark|comment|desc|info|marking', c)}, 'gap': any(i != h.get('qty') for i in range(lo + 1, hi))}      # gap: another column stands between ref and value

def _bom_fields(seq, n, rcl, vq=None):
    """Cells beside a ref list of n parts -> (value, qty, rest). vq: True = the header says value then qty, False = qty then value, None = no header."""
    is_n = lambda c: bool(re.fullmatch(r'\d{1,3}', c)); seq = list(seq); q = ''
    if not seq: return '', '', []
    if len(seq) > 1:
        m = re.fullmatch(r'(\d{1,4})\s+(\D.*)', seq[1])                       # qty and description one space apart
        if m and (int(m.group(1)) == n or vq) and not is_n(seq[0]): seq[1:2] = [m.group(1), m.group(2)]
    if is_n(seq[0]) and (vq is False or len(seq) > 1 and not is_n(seq[1]) and (not rcl or int(seq[0]) == n and _bare(seq[1])) or len(seq) == 1 and not rcl):      # a number: qty, or the type of a part (555) or an R/C/L value that has its qty beside it?
        q = seq.pop(0)
        if vq: return '', q, seq
        return (seq[0], q, seq[1:]) if seq else ('', q, [])
    if len(seq) > 1 and is_n(seq[1]): q = seq.pop(1)
    else:
        m = re.fullmatch(r'(.*\S)\s+(\d{1,4})', seq[0])                       # value and qty one space apart
        if m and int(m.group(2)) == n: seq[0], q = m.groups()
    return seq[0], q, seq[1:]

def _bom_lines(path):
    """-> [(line number, printed line, [cells], has empty cells kept)]"""
    import csv, io, shutil, subprocess
    if path.lower().endswith('.pdf'):
        if not shutil.which('pdftotext'): sys.exit('FAIL bom-parse: no `pdftotext` on this computer (poppler-utils); save the PDF text to a .txt and pass that')
        r = subprocess.run(['pdftotext', '-layout', path, '-'], capture_output=True, timeout=60)
        if r.returncode: sys.exit(f'FAIL bom-parse: pdftotext {path}: {r.stderr.decode(errors="replace").strip()[-200:]}')
        text = r.stdout.decode('utf-8', 'replace')
        if not text.strip(): sys.exit(f'FAIL bom-parse: no text in {path} (a scan?): type the list into a .csv (`bom-diff -h` has the columns)')
    else:
        with open(path, encoding='utf-8-sig', errors='replace', newline='') as f: text = f.read()
    if path.lower().endswith(('.csv', '.tsv')):
        first = '\n'.join(text.splitlines()[:20]); rd = csv.reader(io.StringIO(text), delimiter=max('\t;,', key=first.count))
        return [(rd.line_num, ' | '.join(c for c in row if c.strip()), [' '.join(c.split()) for c in row], True) for row in rd if any(c.strip() for c in row)]
    L = text.replace('\r', '').replace('\f', '').split('\n')
    return [(i, ' '.join(l.split()), [c for c in re.split(r'\t+|\s{2,}', re.sub(rf',\s{{2,}}(?={_REF})', ', ', l).strip()) if c], False) for i, l in enumerate(L, 1) if l.strip()]

def cmd_bom_parse(a):
    """python3 kit/tools/extra/s1_check.py bom-parse <partslist.pdf|.txt|.csv> -o BOM.csv [--board B]
      Reads the maker's parts list and writes the CSV that `bom-diff` reads. Lines hold refs (`R1`, `R1, R2 R5`, `R10-R14`) and a value, in either order, one or more parts per line;
      PDF through `pdftotext -layout`; .csv = a spreadsheet export. value_effective = the bare R/C/L value (`6K8- 0.1%` -> 6K8).
      Every line that was not read is listed: look at them. rc 1: a ref with two values, a ref without a value, a line that holds a part but could not be read whole,
      a value that may come from the wrong column, a range, `1,000uF`. To settle one, write it as `R1 10k` in a .txt copy of the list and parse that.
      A list of several boards that number their parts alike: save each board's lines to its own .txt and use --board."""
    import csv
    a = list(a); opt = {'-o': None, '--board': ''}
    for k in opt:
        if k in a and a.index(k) + 1 < len(a): i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if '-h' in a or '--help' in a: print(cmd_bom_parse.__doc__); return
    if len(a) != 1 or not opt['-o']: sys.exit(cmd_bom_parse.__doc__)
    if not os.path.isfile(a[0]): sys.exit(f'FAIL bom-parse: file not found: {a[0]}')
    if os.path.exists(opt['-o']) and os.path.samefile(a[0], opt['-o']): sys.exit(f'FAIL bom-parse: -o would overwrite the parts list {a[0]}')
    lines = _bom_lines(a[0]); is_n = lambda c: bool(re.fullmatch(r'\d{1,3}', c))
    rcl = lambda refs: re.match('[A-Za-z]+', refs[0]).group(0) in ('R', 'C', 'L', 'RN')
    if not any(_bom_header(c) for _, _, c, _ in lines): lines = [(ln, raw, [c for c in cells if c], False) for ln, raw, cells, _ in lines]
    # headerless lists: are there several parts on a line, and does the value stand before or after the refs?
    pos = [[i for i, c in enumerate(cells) if _ref_list(c)[0]] for _, _, cells, _ in lines]
    side = lambda c, i: 0 <= i < len(c) and bool(_bare(c[i])) and not is_n(c[i])
    vote = sum(side(c, p_[0] + 1) - side(c, p_[0] - 1) for p_, (_, _, c, _) in zip(pos, lines) if p_)
    pos = [[i for i in p_ if not (i + 1 in p_ if vote < 0 else i - 1 in p_ and not _ref_list(c[i - 1])[1])] for p_, (_, _, c, _) in zip(pos, lines)]      # `U1 | L4949`: the neighbour of a ref is its value, even when it reads like a ref
    several = lambda p_, cells: len(p_) > 1 and p_[0] == 0 and (p_[-1] < len(cells) - 1 or _ref_list(cells[p_[-1]])[1])
    multi_doc = 2 * sum(bool(several(p_, c)) for p_, (_, _, c, _) in zip(pos, lines)) >= sum(1 for p_ in pos if p_)
    H = None; recs = []; unread = []      # recs: [line number, refs, value, qty, description, refs cell ended in a comma, printed line, own cells, cells (not words)?, (the columns of ref, value and qty, those of remarks) if there is one cell per header column]
    by_col = lambda: ({H[k] for k in ('ref', 'val', 'qty') if k in H}, H['note'])
    for (ln, raw, cells, keep), p_ in zip(lines, pos):
        h = _bom_header(cells) or (_bom_header(raw.split()) if len(cells) == 1 else None)
        if h: H = h; continue
        if H and not keep:                                        # as many cells as the header: by column; a header with a column between ref and value: by column or not at all
            refs, rest = _ref_list(raw, known=False) if len(cells) == 1 and H['ref'] == 0 else ([], '')
            w = [raw[:len(raw) - len(rest)].strip(' :=;'), *_glue(rest).split()] if refs else raw.split() if len(cells) == 1 else cells
            refs, rest = _ref_list(w[H['ref']], known=False) if H['n'] == 1 and len(w) == H['cols'] else ([], '')
            if refs and not rest and 'val' in H and ('qty' not in H or is_n(w[H['qty']])): recs.append([ln, refs, w[H['val']], w[H['qty']] if 'qty' in H else '', w[H['desc']] if 'desc' in H else '', w[H['ref']].endswith(','), raw, w, True, by_col()]); continue
            if H['gap']: unread.append((ln, raw)); continue
        one = H and H['n'] == 1 and (keep or len(cells) > 1)      # a table whose header names one ref column
        if one:
            vq = 'val' not in H or 'qty' not in H or H['val'] < H['qty']
            if keep:
                get = lambda k: cells[H[k]] if k in H and H[k] < len(cells) else ''
                refs, rest = _ref_list(get('ref'), known=False)
                if refs and not rest: recs.append([ln, refs, get('val'), get('qty'), get('desc'), False, raw, cells, True, by_col() if len(cells) == H['cols'] else None]); continue
            else:
                hit = [(i, *_ref_list(c, known=False)) for i, c in enumerate(cells[:H['ref'] + 1])]
                hit = [x for x in hit if x[1] and (not x[2] or _ref_list(cells[x[0]])[0])]
                if hit:
                    qb = lambda: next((c for c in [before[H['qty']] if len(before) == H['ref'] else before[0] if before and H['qty'] == 0 else ''] if is_n(c)), '') if H.get('qty', H['ref']) < H['ref'] else ''      # qty before the refs; `Item` is none
                    i, refs, rest = hit[-1]; after = ([rest] if rest else []) + cells[i + 1:]; before = cells[:i]; comma = cells[i].endswith(',')
                    if H.get('val', H['ref'] + 1) > H['ref']:
                        v, q, d = _bom_fields(after, len(refs), rcl(refs), vq)
                        q = q or qb()
                    else:
                        if len(before) == H['ref']: v, q, d = before[H['val']], qb(), after
                        else: v, q, d = _bom_fields(before, len(refs), rcl(refs), vq); d = d + after
                        if not q and d and is_n(d[0]): q = d.pop(0)
                    recs.append([ln, refs, v, q, d[0] if d else '', comma, raw, cells, True, None]); continue
        elif (H and H['n'] > 1 or multi_doc) and p_ and p_[0] == 0:
            for i, j in zip(p_, p_[1:] + [len(cells)]):
                refs, rest = _ref_list(cells[i]); v, q, d = _bom_fields(([rest] if rest else []) + cells[i + 1:j], len(refs), rcl(refs))
                recs.append([ln, refs, v, q, d[0] if d else '', cells[i].endswith(','), raw, cells[i:j], True, None])
            continue
        elif p_ and (len(cells) > 1 or not _ref_list(cells[0])[1]):
            b_first = [i for i in p_ if i]; i = p_[0] if vote >= 0 or not b_first else b_first[0]
            refs, rest = _ref_list(cells[i]); before = cells[:i]; after = ([rest] if rest else []) + cells[i + 1:]; q = ''
            while before and is_n(before[0]) and (int(before[0]) == len(refs) and not q or len(before) > 1): q = before.pop(0)      # the last number is the qty, one before it an item number
            va, qa, da = _bom_fields(after, len(refs), rcl(refs))
            use_b = bool(before) and (not after or (bool(_bare(before[-1])) != bool(_bare(va)) and bool(_bare(before[-1])) if rcl(refs) else vote < 0))
            v, d = (before[-1], after) if use_b else (va, da)
            if q and not use_b and before and is_n(before[0]): q = before[0]
            extra = [c for k, c in enumerate(cells) if k in p_ and k > i and (_bare(_ref_list(c)[1]) or k + 1 < len(cells) and _bare(cells[k + 1]))]
            if not extra: recs.append([ln, refs, v, q or qa, d[0] if d else '', cells[i].endswith(','), raw, cells, True, None]); continue
        if len(cells) == 1 or (H and not one):                     # words one space apart: `[qty] refs value ...` or `[qty] value refs`
            s, q = raw, ''; m = re.match(r'(\d{1,3})\s*x?\s+(?=\S+\s)', s)
            if m and not _ref_list(s)[0] and (_ref_list(s[m.end():])[0] or len(s[m.end():].split()) > 1): q, s = m.group(1), s[m.end():]
            refs, rest = _ref_list(s)
            if refs and rest and not re.fullmatch('[a-z]+', rest.split()[0]):
                w = _glue(rest).split()
                v, qa, d = _bom_fields(w, len(refs), rcl(refs))
                if not re.search(r'\d', v): v, d = ' '.join([v, *d]), []
                recs.append([ln, refs, v, q or qa, ' '.join(d), False, raw, [*raw[:len(raw) - len(rest)].split(), *w], False, None]); continue
            m = re.match(r'(\S+)\s+(?=[A-Za-z])', s); refs, rest = _ref_list(s[m.end():]) if m and re.search(r'\d', m.group(1)) and not re.match(_REF, s) else ([], '')
            if refs and not rest: recs.append([ln, refs, m.group(1), q, '', False, raw, raw.split(), False, None]); continue
        if len(cells) > 1 and not re.match(_REF, cells[0]) and is_n(cells[1]): recs.append([ln, [], cells[0], cells[1], cells[2] if len(cells) > 2 else '', False, raw, cells, True, None]); continue      # a value row whose refs may stand on the lines around it
        unread.append((ln, raw))
    # a ref list wrapped over several lines: join only what adds up to the printed qty, or a list that ends in a comma and is followed by its own row
    lone = lambda x: bool(x[1]) and not (x[2] or x[3] or x[4]); num = {ln: k for k, (ln, *_x) in enumerate(lines)}; next_to = lambda x, y: abs(num[x[0]] - num[y[0]]) == 1
    for x in [x for x in recs if x[3] and is_n(x[3]) and x[2] and int(x[3]) > len(x[1])]:
        k = recs.index(x); lo = hi = k
        while lo and lone(recs[lo - 1]) and next_to(recs[lo - 1], recs[lo]): lo -= 1
        while hi + 1 < len(recs) and lone(recs[hi + 1]) and next_to(recs[hi], recs[hi + 1]): hi += 1
        fit = [(i, j) for i in range(lo, k + 1) for j in range(k, hi + 1) if sum(len(y[1]) for y in recs[i:j + 1]) == int(x[3])]
        if len(fit) == 1: i, j = fit[0]; x[1] = [r for y in recs[i:j + 1] for r in y[1]]; recs[i:j + 1] = [x]
    for x in [x for x in recs if x[1] and x[5] and not x[3]]:
        k = recs.index(x); y = recs[k + 1] if k + 1 < len(recs) else None
        if y and y[1] and not y[3] and next_to(x, y) and (lone(x) or lone(y)): y[:] = [x[0] if lone(y) else y[0], x[1] + y[1], *(x[2:5] if lone(y) else y[2:5]), y[5], f'{x[6]} {y[6]}', x[7] + y[7], True, None]; del recs[k]
    unread += [(x[0], x[6]) for x in recs if not x[1]]; recs = [x for x in recs if x[1]]
    fails, notes, seen, out = [], [], {}, []; known = {r for x in recs for r in x[1]}
    mech = lambda v: _MECH.search(v) and not _bare(v) and not any(re.search(r'\d{3}', w) and not _PKG.fullmatch(w) for w in v.split())      # `Heatsink TO220`, not `BD139 with heatsink`
    electric = {r for x in recs if not mech(x[2] or x[4]) for r in x[1]}
    for ln, refs, v, q, d, _c, raw, own, columns, named in recs:
        nc = any(_NC.match(c) for c in [v, d, *(own if columns else [])]) or bool(_DNP.search((' | ' if columns else ' ').join(own)))
        if nc and v and not _NC.match(v): notes.append(f'line {ln}: {" ".join(refs)} not fitted, says the remark: {raw}')
        if not v and d and not nc: v = d; notes.append(f'line {ln}: no value for {" ".join(refs)}, description used: {d}')
        one = columns and H and H['n'] == 1                       # else no header vouches for the value
        left, lead, alone = _left_over(refs, v, own, known, own if one else own[-1:] if columns and vote >= 0 else [], named)
        wrong, said = (f'{" ".join(left)} on the same line not read', []) if left else ('', []) if nc else _wrong_value(refs, v, q, own, one, named, ' | ' if columns else ' ')
        if wrong: fails.append(f'FAIL line {ln}: {" ".join(refs)}: {wrong} (in a .txt copy write one part per line, `R1 10k`): {raw}'); continue
        if mech(v) and set(refs) <= electric: notes.append(f'line {ln}: a mechanical part of {" ".join(refs)}, not its value: {raw}'); continue
        if lead: notes.append(f'line {ln}: {" ".join(lead)} taken as a lead spacing, not as a part: {raw}')
        if alone: notes.append(f'line {ln}: {" ".join(alone)} stands in another column, not taken as a part: {raw}')
        if said: notes.append(f'line {ln}: {" ".join(refs)}: {v} used, not {" or ".join(said)} from the remark: {raw}')
        if not v and not nc: fails.append(f'FAIL line {ln}: {" ".join(refs)}: no value: {raw}')
        eff = _bare(v) if rcl(refs) else ''; key = 'NC' if nc else (eff or re.sub(r'\s', '', v)).upper(); mine = []
        for r in refs:
            if r not in seen: seen[r] = (key, v or ('NC' if nc else '-'), ln); mine.append(r)
            elif seen[r][0] != key: fails.append(f'FAIL {r}: two values: {seen[r][1]} (line {seen[r][2]}) and {v or "NC"} (line {ln})'); mine.append(r)
            else: notes.append(f'line {ln}: {r} again, same value as line {seen[r][2]}: written once')
        if not nc and is_n(q) and int(q) != len(refs): notes.append(f'line {ln}: printed qty {q}, but {len(refs)} ref(s): {" ".join(refs)}')
        if mine: out.append([opt['--board'], 'nc' if nc else 'fitted', ' '.join(mine), v or ('NC' if nc else ''), eff if eff != v else '', 0 if nc else q if is_n(q) and len(mine) == len(refs) and not refs[0].startswith('TP') else len(mine), d if d != v else '', f'{os.path.basename(a[0])} line {ln}'])
    for ln, raw in sorted(unread):
        cells = next(c for l_, _r, c, _k in lines if l_ == ln)
        if _holds_part(raw, cells, (H['ref'] if H else 0) + 1): fails.append(f'FAIL line {ln}: holds a part but was not understood (one part per line, as many cells as the header): {raw}')
        else: notes.append(f'line {ln}: not read: {raw}')
    if not out: sys.exit('\n'.join([*notes, *fails, f'FAIL bom-parse: no ref with a value found in {a[0]}']))
    with open(opt['-o'], 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['board', 'status', 'refs', 'value_as_printed', 'value_effective', 'qty', 'description', 'source']); w.writerows(out)
    if notes or fails: print('\n'.join([*notes, *fails]))
    msg = f'{len(seen)} refs in {len(out)} rows -> {opt["-o"]} | {sum(x[1] == "nc" for x in out)} row(s) not fitted | {sum(": not read: " in n_ for n_ in notes)} line(s) not read (listed above: check that none is a part)'
    if fails: sys.exit(f'FAIL bom-parse: {len(fails)} line(s) to settle by hand | {msg}')
    print(f'PASS bom-parse | {msg}\nNEXT `gmk.py sources plan --root <Project>` (the list saved as sources/BOM.csv): it now searches by part')

def cmd_op_compare(a):
    """python3 kit/tools/extra/s1_check.py op-compare <net> <tp.tsv> [--mode dk|spice] [--board B] [--set ..] [--models lib]
         [--map sync_map.tsv] [--close ..] [--gnd GND,0V] [--tol V] [--rel 0.05]
      Tolerance: tol_v of the row, else --tol / --rel, else the tp_v rule of `gmk.py anchor`: max(0.1 V, 5 %).
      A point on a rail typed into --map (or ground) is printed FIXTURE and not counted: it compares the typed number with itself."""
    import csv
    a = list(a)
    opt = {'--mode': 'dk', '--board': None, '--set': '', '--models': None, '--map': '',
           '--close': '', '--gnd': 'GND,0V', '--tol': None, '--rel': None, '--load': '',
           '--in': None, '--out': None, '--rs': '0', '--core': 'on', '--f': '1000', '--ppc': 'auto', '--linearize': ''}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 2 or opt['--mode'] not in ('dk', 'spice'): sys.exit(cmd_op_compare.__doc__)
    net, tp_path = a
    if not os.path.isfile(net): sys.exit(f'FAIL netlist not found: {net}')
    if not os.path.isfile(tp_path): sys.exit(f'FAIL test point file not found: {tp_path}')

    with open(tp_path, encoding='utf-8-sig') as f:
        raw_lines = [l for l in f.read().splitlines() if l.strip() and not l.lstrip().startswith('#')]
    if not raw_lines: sys.exit(f'FAIL empty test point file: {tp_path}')
    delim = '\t' if '\t' in raw_lines[0] else ','
    rows = list(csv.DictReader(raw_lines, delimiter=delim))
    if not rows: sys.exit(f'FAIL no test point rows in: {tp_path}')

    def pick(row, *keys):
        for k in keys:
            if k in row and row[k] is not None and row[k].strip() != '':
                return row[k].strip()
        return None

    tps = []; free = False
    rule = opt['--tol'] is None and opt['--rel'] is None; default_tol = float(opt['--tol'] or 0.1); rel_tol = float(opt['--rel'] or 0)
    for idx, row in enumerate(rows, 1):
        node = pick(row, 'node', 'tp', 'net', 'pin')
        exp_s = pick(row, 'expected_v', 'v_dc', 'dc_v', 'expected', 'v')
        if not node or exp_s is None:
            sys.exit(f'FAIL {tp_path} row {idx}: requires node and expected_v columns')
        tol_s = pick(row, 'tol_v', 'tol')
        a_, _, b_ = node.partition('-')
        if a_ and (a_ == b_ or opt['--mode'] == 'spice' and a_.lower() == b_.lower()): sys.exit(f'FAIL {tp_path} row {idx}: {node} is one node against itself, always 0 V: it compares nothing')
        tps.append((node, float(exp_s), float(tol_s) if tol_s is not None else max(0.1, 0.05 * abs(float(exp_s))) if rule else default_tol)); free = free or rule and tol_s is None
    if free: print('# no tol_v, --tol or --rel: a printed voltage is typical, tolerance max(0.1 V, 5 %)')

    gnd = set(opt['--gnd'].split(','))
    actual_v = {}
    if opt['--mode'] == 'dk':
        S = dk_setup(net, opt)
        if not S['devs']:
            S['model'].set_fs(0); x, ok = S['model'].Xdc, True
        else:
            x, ok = S['model'].dc()
        if not ok:
            sys.exit('FAIL dk op did not converge')
        nodes_map = S['m']['nodes']
        def get_node_v(n):
            if n in gnd: return 0.0
            if n not in nodes_map:
                sys.exit(f'FAIL op-compare {n}: node not found in netlist')
            return float(x[nodes_map[n]])
        for node, _, _ in tps:
            if '-' in node and node not in nodes_map and node not in gnd:
                n1, n2 = node.split('-', 1)
                actual_v[node] = get_node_v(n1) - get_node_v(n2)
            else:
                actual_v[node] = get_node_v(node)
    else:
        sets = dict(kv.split('=', 1) for kv in opt['--set'].split(',') if kv)
        fx, _ = fixtures([p for p in opt['--map'].split(',') if p])
        load = [x for x in opt['--load'].split(';') if x]
        net_rows, _ = audit_netlist.read(net)
        net_nodes = {nd for (b_, _), (_, _, p_) in net_rows.items() if not opt['--board'] or b_ in (opt['--board'], None) for nd in p_.values()}
        flat_nodes = []
        for node, _, _ in tps:
            if '-' in node and node not in net_nodes and node not in gnd:
                flat_nodes.extend(node.split('-', 1))
            else:
                flat_nodes.append(node)
        req_nodes = sorted({n for n in flat_nodes if n not in gnd})
        an = '.control\nop\n' + ''.join(f'print v({n})\n' for n in req_nodes) + '.endc'
        text, _, _ = spice_deck(net, opt['--board'], sets, opt['--models'], fx, gnd, load, '', an)
        out = run_ngspice(text)
        parsed = {}
        for l in out.splitlines():
            m = re.match(r'^\s*v\(([^)]+)\)\s*=\s*([-+0-9.eE]+)', l.strip(), re.I)
            if m:
                parsed[m.group(1).lower()] = float(m.group(2))
        def sp_v(n):
            if n in gnd: return 0.0
            if n.lower() not in parsed:
                sys.exit(f'FAIL op-compare {n}: node missing in ngspice op output')
            return parsed[n.lower()]
        for node, _, _ in tps:
            if '-' in node and node.lower() not in parsed and node not in gnd:
                n1, n2 = node.split('-', 1)
                actual_v[node] = sp_v(n1) - sp_v(n2)
            else:
                actual_v[node] = sp_v(node)

    low = str.lower if opt['--mode'] == 'spice' else str              # ngspice node names have no case
    typed = {low(k) for k in fixtures([p for p in opt['--map'].split(',') if p])[0]} | {low(g) for g in gnd}
    is_typed = lambda nd: low(nd) in typed or ('-' in nd and all(low(q) in typed for q in nd.split('-', 1)))
    bad = n_fx = 0
    for node, exp_v, tol_v in tps:
        act_v = actual_v[node]
        err = abs(act_v - exp_v)
        lim = max(tol_v, rel_tol * abs(exp_v))
        ok = err <= lim
        fx_ = is_typed(node)
        if not ok: bad += 1
        elif fx_: n_fx += 1
        print(f'{"FAIL" if not ok else "FIXTURE" if fx_ else "PASS"} {node} | expected {exp_v:+.4f} V | actual {act_v:+.4f} V | diff {err:.4f} V (tol {lim:.4f} V)'
              + ('' if not fx_ else ' | the rail you typed, not counted' if ok else ' | the rail you typed is not what the test guide says'))
    n = len(tps) - n_fx
    if bad:
        sys.exit(f'FAIL op-compare: {bad}/{n} test points out of tolerance')
    if not n:
        sys.exit('FAIL op-compare: every test point is a rail you typed in, nothing was compared')
    print(f'PASS | op-compare: {n}/{n} test points within tolerance' + (f' ({n_fx} FIXTURE not counted)' if n_fx else ''))

CLASS = {'R': 'R P RV VR RT TR', 'C': 'C CV', 'D': 'D CR LD LED ZD DZ Z', 'Q': 'Q T TR V', 'U': 'U IC VR OP A X'}
TYPE = {'T': 'XFMR', 'SW': 'SWITCH', 'RLY': 'SWITCH', 'J': 'EDGE'}
near = lambda a, b, t: abs(a[0] - b[0]) <= t and abs(a[1] - b[1]) <= t
mid = lambda b: ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
size = lambda b: (b[2] - b[0], b[3] - b[1])
gap = lambda a, b: math.hypot(max(0, a[0] - b[2], b[0] - a[2]), max(0, a[1] - b[3], b[1] - a[3]))      # between two boxes
on = lambda p, b, t: b[0] - t <= p[0] <= b[2] + t and b[1] - t <= p[1] <= b[3] + t
ends = lambda s: (s[:2], s[2:])
prefix = lambda ref: re.match('[A-Za-z]*', ref)[0]
spot = lambda no, p: f'{no}:{p[0]:.1f},{p[1]:.1f}'
once = lambda pts, t: [p for i, p in enumerate(pts) if not any(near(p, q, t) for q in pts[:i])]
def box(q): x, y = zip(*q); return min(x), min(y), max(x), max(y)
def dark(c): c = c if isinstance(c, (list, tuple)) and c else [c or 0]; return (sum(c) / len(c) < .5) != (len(c) == 4)
def depth(p, q):                                                 # of a place in a convex shape, < 0 outside
    c = [((v[0] - u[0]) * (p[1] - u[1]) - (v[1] - u[1]) * (p[0] - u[0])) / math.dist(u, v) for u, v in zip(q, q[1:] + q[:1])]; return max(min(c), -max(c))
def tip(q):                                                      # of a triangle, between its equal sides, and the middle of its base
    i = min(range(3), key=lambda i: abs(math.dist(q[i], q[i - 1]) - math.dist(q[i - 1], q[i - 2]))); return q[i - 1], mid(q[i] + q[i - 2])


class Page:
    def __init__(s, page, no):
        s.segs, s.diag, s.dots, s.odd, s.shapes, s.arcs = [], [], [], [], [], []      # segs: level and upright; shapes: [corners, dark?, box]
        s.pic = sum(m['width'] * m['height'] for m in page.images) / page.width / page.height
        s.th = th = statistics.median([c['size'] for c in page.chars] or [6]); s.eps = max(.3, .1 * th)      # letter height sets the scale
        for o in page.lines + page.curves + page.rects:
            q = [tuple(p) for p in o['pts']]; b = box(q); w, h = size(b); ops = ''.join(k[0] for k in o.get('path') or 'm'); blk = bool(o.get('fill') and dark(o.get('non_stroking_color'))); arc = re.search('[cvy]', ops)
            if (o.get('dash') or ([],))[0]: continue
            if arc and len(q) > 4 and abs(w - h) < .15 * w and blk and w < .8 * th: s.dots.append(mid(b)); continue
            if max(w, h) < 1.5 * th and min(w, h) > .5 * max(w, h) and (arc or 'h' in ops or o.get('fill') or o in page.rects or near(q[0], q[-1], .05)): s.odd.append(b)      # maybe a dot too
            if arc and (len(q) < 5 or abs(w - h) >= .15 * w) or len(q) > 12: s.arcs.append(b)
            elif 'h' in ops or o.get('fill') or o in page.rects or len(q) > 3 and near(q[0], q[-1], .05):
                old = next((z for z in s.shapes if near(z[2], b, .3) and near(z[2][2:], b[2:], .3)), None)
                if old: old[1] |= blk
                else: s.shapes.append([[] if arc else [a for i, a in enumerate(q) if not near(a, q[i - 1], .05)], blk, b])
            else:
                for a, c in zip(q, q[1:]):
                    w, h = sorted((abs(a[0] - c[0]), abs(a[1] - c[1])))
                    if h > .4 * s.eps: s.segs.append(box((a, c))) if w < .1 else s.diag.append(a + c)
        s.words = [(w['text'], (w['x0'], w['top'], w['x1'], w['bottom'])) for w in page.extract_words(x_tolerance_ratio=.3, y_tolerance=.25 * th)]; s.lines = [('', (0, 0, -99, -99))]
        for t, b in sorted(s.words, key=lambda w: (round(w[1][3]), w[1][0])):      # the words of one line
            l, c = s.lines[-1]
            if abs(c[3] - b[3]) < .2 * th and -.3 * th < b[0] - c[2] < .7 * th: s.lines[-1] = l + t, c[:2] + b[2:]
            else: s.lines.append((t, b))

    def symbols(s):
        """-> [(class, {pin: place}, box, what to look at)], bodies, ground signs. Shapes are looked for lying along x, then the page is turned; their strokes leave s.segs."""
        th, eps, out, gone, ground = s.th, s.eps, [], set(), []
        for T in (0, 1):
            pt = (lambda p: p[::-1]) if T else tuple; fl = lambda b: pt(b[:2]) + pt(b[2:]); n0 = len(out)
            segs, diag, shapes = [fl(b) for b in s.segs], [fl(b) for b in s.diag], [([pt(p) for p in q], k, fl(b)) for q, k, b in s.shapes]
            level = [i for i, b in enumerate(segs) if size(b)[1] < .1]; tri = [(*tip(q), b) for q, k, b in shapes if k and len(q) == 3 and .3 * th < max(size(b)) < 2 * th]
            put = lambda k, b, why='', **pins: out.append((k, {n.strip('_'): pt(p) for n, p in pins.items()}, fl(b), why))
            lead = lambda p, g, t=eps: {i for i in level if on(p, segs[i], t) and abs(segs[i][1] - p[1]) < eps and max(segs[i][0] * g, segs[i][2] * g) > p[0] * g + .1}      # wires that leave p to the right (g = 1) or left (-1)
            at = collections.defaultdict(list); seen = set(); key = lambda e: (round(e[0], 1), round(e[1], 1))
            for i, d in enumerate(diag): [at[key(e)].append(i) for e in ends(d)]
            for i in range(len(diag)):                           # zigzag: slanted strokes end to end
                g, todo = [], [i]
                while todo:
                    if (j := todo.pop()) not in seen: seen.add(j); g += ends(diag[j]); todo += [k for e in ends(diag[j]) for k in at[key(e)]]
                e = sorted(p for p in g if len(at[key(p)]) == 1)
                if len(g) > 7 and len(e) == 2 and abs(e[0][1] - e[1][1]) < eps and (b := box(g))[1] + .3 < e[0][1] < b[3] - .3:
                    w = [c for a, c, _ in tri if abs(a[0] - c[0]) < .1 and on(a, b, .6 * th)]; put('R', b, 'which end is HI?' if w else '', _1=e[0], _2=e[1], **({'W': w[0]} if w else {}))
            bars = [(fl(b), None) for b in s.arcs] + [(b, i) for i, b in enumerate(segs)]
            for q, k, b in shapes:
                bars.append((b, None)); (w, h), y = size(b), mid(b)[1]
                if len(q) == 4 and not k and 1.8 * h < w < 4 * th and h > .5 * th and lead((b[0], y), -1) and lead((b[2], y), 1): put('R', b, _1=(b[0], y), _2=(b[2], y))
            bars = sorted(((b, i) for b, i in bars for w, h in [size(b)] if .6 * th < h < 3.2 * th and w < .34 * h), key=lambda z: z[0][0])      # short upright bars
            for n, (a, i) in enumerate(bars):
                w, h = size(a); x, y = c = mid(a)
                for b, j in bars[n + 1:]:                        # capacitor: two equal bars, a wire at the outer face of each
                    X, Y = mid(b); t = max(eps, w, size(b)[0])
                    if abs(size(b)[1] - h) < .3 * h and .12 * h < X - x < .8 * h and abs(Y - y) < .08 * h and (l := lead((a[0], y), -1, t)) and (r := lead((b[2], Y), 1, t)): put('C', box((a[:2], b[2:])), 'a line runs through both plates' if l & r else '', _1=(a[0], y), _2=(b[2], Y)); gone |= {i, j} - {None}
                for p, f, b in tri:                              # diode: a dark triangle with a bar at its tip
                    g = 1 if p[0] > f[0] else -1
                    if abs(p[1] - f[1]) < .1 and size(b)[0] > .5 * th and near(c, p, .3 * th) and h > .4 * size(b)[0] and lead(f, -g, .35 * th) and lead(p, g, .35 * th): gone |= {i} - {None}; put('Z' if any(near(e, f, .15 * th) for d in diag for e in ends(d) for f in ends(a)) else 'D', b, A=f, K=p)
                leg = [(e, f) for d in diag for e, f in (ends(d), ends(d)[::-1]) if on(e, a, eps) and not on(f, a, .25 * th)]; ar = [z for l in leg for z in tri if on(mid(z[2]), box(l), .25 * th)]
                if len(leg) == 2 and len(ar) == 1 and (leg[0][1][0] > x) == (leg[1][1][0] > x):      # transistor: two slanted legs on one side, the arrow is the emitter
                    p, f, b = ar[0]; g = 1 if leg[0][1][0] > x else -1; (r, e), (_, k) = sorted(leg, key=lambda l: not on(mid(b), box(l), .25 * th)); base = [e for i in level for e in ends(segs[i]) if on(e, a, 2 * eps) and (x - e[0]) * g > -eps]
                    if base: gone |= {i} - {None}; put('NPN' if math.dist(p, r) > math.dist(f, r) else 'PNP', box([r, e, k]), B=base[0], C=k, E=max(p, f, e, key=lambda z: math.dist(z, r)))
                if len(lead(c, 1, w / 2 + eps) | lead(c, -1, w / 2 + eps)) == 1 and i not in gone and not any(on(c, fl(z[2]), eps + w) for z in out[n0:]) and (i is None or not any(j != i and on(e, b, eps) for j, b in enumerate(segs) for e in ends(a))):      # ground: a wire ends on the middle of a loose bar
                    more = {j for b, j in bars if b != a and abs(mid(b)[0] - x) < 1.2 * th and abs(mid(b)[1] - y) < eps and size(b)[1] < h}; gone |= {i, *more} - {None}
                    ground.append((pt(c), 'GND_BARS' if more else '0V' if any(near(e, a, eps) for d in diag for e in ends(d)) else 'GND_BAR', w / 2 + eps))
        body = [(q, b) for q, _, b in s.shapes if len(q) in (3, 4) and 1.9 * th < min(size(b)) and b[2] - b[0] < 60 * th]
        s.segs = [b for i, b in enumerate(s.segs) if i not in gone and not any(depth(mid(b), q) > .15 * th for q, _ in body)]; return out, body, ground


def match(items, words, lim):
    """{item number: word number}: nearest first, then swaps while the sum gets shorter; a free item may push a neighbour on to another word."""
    ok = {(i, j): gap(b, w) + .1 * math.dist(mid(b), mid(w)) for i, b in enumerate(items) for j, (_, w) in enumerate(words) if gap(b, w) <= lim}; out = {}; go = True
    for i, j in sorted(ok, key=ok.get):
        if i not in out and j not in out.values(): out[i] = j
    while go:
        go = False
        for i in range(len(items)):
            for k in list(out):
                j = out.get(i, min((j for j in range(len(words)) if (k, j) in ok and j not in out.values()), key=lambda j: ok[k, j], default=None))
                if i != k and (i, out[k]) in ok and (k, j) in ok and (i not in out or ok[i, out[k]] + ok[k, j] < ok[i, j] + ok[k, out[k]] - 1e-6): out[i], out[k] = out[k], j; go = True
    return out


def read_eye(path):
    """-> [(word, fields, [(pin, page, place)])]: a pin is given by its place, by nothing else."""
    rows = []
    if path:
        with open(path, encoding='utf-8-sig') as f:
            lines = f.read().splitlines()
    else:
        lines = []
    for l in lines:
        f = l.split('#')[0].split()
        if not f: continue
        w = f[0] if f[0] in ('net', 'cut', 'skip', 'dot') else 'part'; k = {'net': 2, 'part': 3}.get(w, 1); at = [re.fullmatch(r'(?:([^=?]+)=)?(\d+):([\d.]+),([\d.]+)', t) for t in (f[1:2] if w == 'skip' else f[k:])]
        if w == 'skip' and len(f) > 2: at = [m for m in at if m]
        elif '?' in f or not at or not all(at) or w == 'part' and not all(m[1] for m in at): sys.exit(f'FAIL read2: {path}: not completed, or a pin without a place P:X,Y: {l.strip()[:99]}')
        rows.append((w, f[:k] if w == 'part' else f[1:2], [(m[1], int(m[2]), (float(m[3]), float(m[4]))) for m in at]))
    return rows

def cmd_read2(a):
    """python3 kit/tools/extra/s1_check.py read2 <schematic.pdf> --bom BOM.csv -o sources/read2.net [--pages 1-3] [--ignore-file scope.tsv] [--eye rows.txt]
      The second reading for `lvs`, from the vector lines of the PDF (needs pdfplumber), never from the first netlist: wires, dots, R, C, diodes, NPN/PNP, op-amps and boxes with numbered or named pins,
      test points, ground signs, net names (equal name = one net on all pages); refs and values from the BOM. Lines that cross without a dot are not joined.
      What it cannot read is an EYE line, rc 1, and <out>.eye holds draft rows with the place of every wire end: complete them from the drawing, run again with --eye. P:X,Y = page, points from the top left corner:
        REF TYPE VALUE PIN=P:X,Y ..  a part     net NAME P:X,Y ..  one net     cut P:X,Y  the line is broken here     dot P:X,Y  the crossing is joined     skip REF|P:X,Y why  no part of the circuit, or a crossing not joined"""
    import csv
    a = list(a); opt = {'--bom': None, '-o': None, '--pages': '', '--ignore-file': None, '--eye': None}
    for k in opt:
        if k in a[:-1]: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1 or not opt['--bom'] or not opt['-o']: sys.exit(cmd_read2.__doc__)
    try: import pdfplumber
    except ModuleNotFoundError as e: print(f'NOT RUN: "{sys.executable}" -m pip install {e.name}', file=sys.stderr); sys.exit(3)
    try:
        doc = pdfplumber.open(a[0]).pages
        with open(opt['--bom'], encoding='utf-8-sig', newline='') as f:
            bom = list(csv.DictReader(f))
        eye = read_eye(opt['--eye'])
    except Exception as e: sys.exit(f'FAIL read2: {type(e).__name__}: {e}')
    m = re.fullmatch(r'(\d+)(?:-(\d+))?', opt['--pages'] or f'1-{len(doc)}')
    if not m or not 1 <= int(m[1]) <= int(m[2] or m[1]) <= len(doc): sys.exit(f'FAIL read2: --pages {opt["--pages"]}: the PDF has {len(doc)} page(s)')
    val, off = {}, set()                                         # ref -> value; refs that are not wanted
    for r in bom:
        for x in (r.get('refs') or r.get('ref') or '').split():
            val[x] = re.sub(r'\s', '', r.get('value_effective') or r.get('value_as_printed') or r.get('value') or '') or '-'
            if (r.get('status') or 'fitted').lower() != 'fitted': off.add(x)
    if not val: sys.exit(f'FAIL read2: no refs in {opt["--bom"]}')
    if opt['--ignore-file']:
        refs, errs = _ignore_file(opt['--ignore-file'], {}); off |= refs
        if errs: sys.exit('\n'.join(errs))
    unit = lambda t: t if t in val else t[:-1] if t[-1:].isalpha() and t[:-1] in val else None      # U1a -> U1
    up = {}                                                      # union of wire pieces (page, number) and places
    def find(k):
        while up.setdefault(k, k) != k: k = up[k]
        return k
    def join(*ks): up.update({find(k): find(ks[0]) for k in ks})
    parts, names, pages = {}, collections.defaultdict(list), {}; bad, draft, note, todo, lost, blocks, free = [], [], [], [], [], [], []
    by_eye = {f[0] for w, f, _ in eye if w in ('part', 'skip')}; done = set(by_eye); halves = set()
    def add(ref, typ, v, pins): parts.setdefault(ref, (typ, v, []))[2].extend(pins.items())
    for no in range(int(m[1]), int(m[2] or m[1]) + 1):
        P = Page(doc[no - 1], no); th, eps = P.th, P.eps
        if not P.segs: bad.append(f'page {no}: no vector lines' + ', a scan' * (P.pic > 0) + ': read it by eye'); continue
        if P.pic: (bad if P.pic > .25 else note).append(f'page {no}: a picture covers {P.pic:.0%}, it was not read')
        for c in [c for w, _, pl in eye if w == 'cut' for _, pg, c in pl if pg == no]:
            P.segs = [s for b in P.segs for s in ([b] if not on(c, b, eps) else [b[:2] + (c[0] - eps, b[3]), (c[0] + eps,) + b[1:]] if size(b)[0] > size(b)[1] else [b[:3] + (c[1] - eps,), (b[0], c[1] + eps) + b[2:]]) if min(size(s)) >= 0]
        syms, body, ground = P.symbols(); S = P.segs; pages[no] = P; flat = [size(b)[0] > size(b)[1] for b in S]; used = set(); cross = []; dots = [*P.dots]; said = [(w, c) for w, _, pl in eye if w in ('dot', 'skip') for _, pg, c in pl if pg == no]; P.dots += [c for w, c in said if w == 'dot']
        dot = lambda p: any(near(p, d, eps) for d in P.dots); goes_on = lambda p, i: any(j != i and flat[j] == flat[i] and on(p, b, eps) for j, b in enumerate(S))
        for i, b in enumerate(S):
            find((no, i))
            for j, c in enumerate(S[:i]):
                hit = [(e, x, y) for x, y in ((i, j), (j, i)) for e in ends(S[x]) if on(e, S[y], eps)]; p = max(b[0], c[0]), max(b[1], c[1]); e, x, y = hit[0] if hit else (p, 0, 0)
                if not hit and on(p, b, 0) and on(p, c, 0) and not dot(p) or hit and flat[i] != flat[j] and not dot(e) and goes_on(e, x) and (len(hit) == 1 or goes_on(e, y)): cross.append(e)      # a crossing, maybe drawn in pieces
                elif hit: join((no, i), (no, j))
        for d in P.dots: join((no, d), *[(no, i) for i, b in enumerate(S) if on(d, b, eps)])
        cross = once(cross, eps); ask = [p for p in cross if not any(near(p, c, eps) for _, c in said) and (not dots or any(on(p, b, 0) for b in P.odd))]
        if len(cross) > len(ask): note.append(f'page {no}: {len(cross) - len(ask)} crossing(s) without a dot, not joined')
        if ask: bad.append(f'page {no}: {len(ask)} crossing(s) ' + ('with a shape that is no round dot' if dots else 'without a dot, and no dot on the page') + ': joined? ' + ' '.join(spot(no, p) for p in ask)); draft += [f'? {spot(no, p)}  # joined: dot P:X,Y; not: skip P:X,Y why' for p in ask]
        def at(p, t=0):                                          # the net at a place
            t = max(t, eps); used.update(e for b in S for e in ends(b) if near(e, p, 1.5 * t)); join((no, p), *[(no, i) for i, b in enumerate(S) if on(p, b, t)]); return no, p
        refs = [w for w in P.words if unit(w[0])]; taken = set()
        def name_it(boxes, cls, lim):                            # the ref of each symbol, or None
            lab = [w for w in refs if w[1] not in taken and prefix(w[0]) in CLASS[cls].split()]; got = match(boxes, lab, lim * th); taken.update(lab[j][1] for j in got.values()); return [lab[got[i]][0] if i in got else None for i in range(len(boxes))]
        for cls, kinds in (('R', 'R'), ('C', 'C'), ('D', 'DZ'), ('Q', ('NPN', 'PNP'))):
            sy = [x for x in syms if x[0] in kinds]
            for (k, pins, b, why), r in zip(sy, name_it([x[2] for x in sy], cls, 3.5)):
                ks = {n: at(p, .3 * th * (cls in 'CD')) for n, p in pins.items()}; done.add(r)
                if not r: lost.append((no, k, b, ks.values()))
                elif {r, unit(r)} & (by_eye | off): pass
                elif why: bad.append(f'{r}: {why}'); draft.append(f'cut {spot(no, mid(b))}  # {r}: {why}' if k == 'C' else f'{r} POT {val[unit(r)]} ?={spot(*ks["1"])} W={spot(*ks["W"])} ?={spot(*ks["2"])}  # HI, LO')
                else: add(r, {'D': 'DIODE', 'Z': 'ZENER'}.get(k, k), val[unit(r)], ks)
        own = [next((w for w in refs if on(mid(w[1]), b, 0)), None) for _, b in body]; taken.update(w[1] for w in own if w); rest = [b for (_, b), w in zip(body, own) if not w]; out = dict(zip(rest, name_it(rest, 'U', 2.5)))
        for (q, b), w in zip(body, own):                         # box, op-amp: the pin of a wire end is the number beside it; in a box else the name inside
            edge = lambda p: -.3 * th < depth(p, q) < .2 * th; e = once([p for s in S for p, f in (ends(s), ends(s)[::-1]) if edge(p) and not edge(f)], eps); r = w[0] if w else out[b]; done.add(r); halves.add(r); ks = [at(p) for p in e]
            for lab, lim in ([w for w in P.words if r and re.fullmatch(r'\d{1,2}', w[0])], 1.6), ([l for l in P.lines if len(q) == 4 and on(mid(l[1]), b, 0)], 2):
                if got := {i: lab[j][0].upper() for i, j in match([p + p for p in e], lab, lim * th).items()}: break
            if not e or r and {r, unit(r)} & (by_eye | off): continue
            pins = {got.get(i, i): k for i, k in enumerate(ks)}
            if not r: (blocks if len(got) == len(e) else lost).append((no, 'box', b, pins if len(got) == len(e) else ks))
            elif len(got) < len(e): bad.append(f'{r}: a pin without a number'); draft.append(f'{r} {val[unit(r)]} {val[unit(r)]} ' + ' '.join(f'{got.get(i, "?")}={spot(*k)}' for i, k in enumerate(ks)))
            else: add(unit(r), 'REG_ADJ' if {*pins} == {'IN', 'OUT', 'ADJ'} else val[unit(r)], val[unit(r)], pins)
        for p, n, t in ground: names[n].append(at(p, t))
        loose = lambda: [e for i, b in enumerate(S) for e in ends(b) if e not in used and not any(j != i and on(e, c, eps) for j, c in enumerate(S))]
        # an outline at the end of a wire is a sign: test point, supply, net name; pointing down without a text: ground
        solid = [b for _, b in body] + [x[2] for x in syms]; small = [(q, b) for q, k, b in P.shapes if not k and max(size(b)) < 7 * th and .3 * th < min(size(b)) < 3 * th and not any(on(b, c, eps) and on(b[2:], c, eps) for c in solid)]
        text = [l for l in P.lines if re.match(r'(?!\d+[^V\d]).*[A-Za-z]', l[0]) and (l[0][:2] == 'TP' or not any(on(mid(c), l[1], 0) for _, c in refs))]; port = [(e, *h[0]) for e in loose() if (h := [x for x in small if gap(e + e, x[1]) < .3 * th])]; got = match([x[2] for x in port], text, 2.2 * th)
        for i, (e, q, b) in enumerate(port):
            t, c = text[got[i]] if i in got else ('', b)
            if len(q) == 3 and tip(q)[0][1] > tip(q)[1][1] + .2 * th and (not t or gap(b, c) > 1.3 * th): names['0V'].append(at(e))
            elif not t: continue
            elif unit(t): taken.add(c); done.add(t); add(t, 'TESTPOINT', '-', {'1': at(e)}) if t not in off | by_eye else 0
            else: names[t.upper()].append(at(e))
        free += [(no, e) for e in loose()]; todo += [(no, t, b) for t, b in refs if b not in taken and not {t, unit(t)} & (by_eye | off)]
    for no, k, b, g in blocks:                                   # a block drawn on another page: its pins carry the names that stand there
        if all(n in names for n in g): [names[n].append(k) for n, k in g.items()]
        else: lost.append((no, k, b, g.values()))
    for w, f, pl in eye:
        ks = {}
        for n, pg, p in pl if w in ('part', 'net') else []:
            t = pages[pg].th if pg in pages else 0; c = [(math.dist([max(b[i], min(p[i], b[i + 2])) for i in (0, 1)], p), (pg, i)) for i, b in enumerate(pages[pg].segs if t else [])] + [(math.dist(k[1], p), k) for k in list(up) if k[0] == pg and isinstance(k[1], tuple)]; d, ks[n or len(ks)] = min(c, key=lambda z: z[0], default=(9, 0))
            if d > t: sys.exit(f'FAIL read2: {opt["--eye"]}: {" ".join(f)} {n or ""}: no wire at {spot(pg, p)}')
            free = [x for x in free if x[0] != pg or math.dist(x[1], p) > t]
        if w == 'part': add(unit(f[0]) if f[0] in halves else f[0], *f[1:], ks)      # U1a: one half of U1
        if w == 'net': names[f[0]] += ks.values()
    for ks in names.values(): join(*ks)
    for r, (_, _, p) in parts.items():
        if any(n == o and find(k) != find(l) for i, (n, k) in enumerate(p) for o, l in p[:i]): bad.append(f'{r}: one pin number on two nets')
        if len(p) == 2 and r not in by_eye and find(p[0][1]) == find(p[1][1]): bad.append(f'{r}: both pins on one net')
    for no, k, b, ks in lost:
        if not any(pg == no and on(p, b, pages[no].th) for w, _, pl in eye if w != 'cut' for _, pg, p in pl): bad.append(f'{k} symbol at {spot(no, mid(b))} has no ref beside it'); free += ks
    todo = [x for x in todo if x[1] not in done]; rows = [[] for _ in todo]
    for no, e in dict.fromkeys(free):
        d, i = min(((gap(e + e, b), i) for i, (pg, _, b) in enumerate(todo) if pg == no), default=(9e9, 0)); far = d > 7 * pages[no].th; (draft if far else rows[i]).append(('# loose wire end ' if far else '?=') + spot(no, e))
    for (no, t, _), r in zip(todo, rows): bad.append(f'{t}: page {no}, unknown shape'); draft.insert(0, f'{t} {TYPE.get(prefix(t), "?")} {val[unit(t)]} ' + ' '.join(r))
    if miss := [r for r in val if r not in off | {unit(t) for t in done | {x[1] for x in todo} if t}]: bad.append('in the BOM, not on these pages: ' + ' '.join(miss))
    g = [n for n in ('0V', 'GND_BAR', 'GND_BARS') if n in names]
    if len({find(names[n][0]) for n in g}) > 1: note.append(f'ground signs kept apart: {" ".join(g)}')
    label = {find(names[n][0]): n for n in sorted(names, key='0V'.__eq__)}; nets = {k: label.get(k, f'N{i}') for i, k in enumerate(dict.fromkeys(find(k) for _, _, p in parts.values() for _, k in p), 1)}
    with open(opt['-o'], 'w', encoding='utf-8') as fh:
        fh.write(f'# second reading by s1_check.py read2, {os.path.basename(a[0])} sha256 {check_sync.sha_file(a[0], 8)}' + f': INCOMPLETE, {len(bad)} EYE point(s)' * bool(bad) + '\n.section MAIN 1\n' + ''.join(f'{r} {t} {v} ' + ' '.join(f'{n}={nets[find(k)]}' for n, k in dict(p).items()) + '\n' for r, (t, v, p) in parts.items()))
    print('\n'.join(['NOTE ' + x for x in note] + ['EYE ' + x for x in bad]))
    rows = opt['-o'] + '.eye' + '2' * (opt['--eye'] == opt['-o'] + '.eye')
    if bad:
        with open(rows, 'w', encoding='utf-8') as f: f.write('\n'.join(draft) + '\n')
    print(f'{"FAIL" if bad else "PASS"} read2 | {len(parts)} parts ({sum(w == "part" for w, _, _ in eye)} by eye), {len(nets)} nets -> {opt["-o"]}' + f' | {len(bad)} EYE point(s), draft rows in {rows}' * bool(bad)); sys.exit(1 if bad else 0)

_SETUP = 'foreach s {1 2} { foreach c [cells list -all -circuit$s] { if {[string match -nocase np_* $c]} { permute "-circuit$s $c" p0 p1 } } }\n'      # R, C, L have no direction

def _lvs_spice(net, board):
    """The netlist as SPICE for netgen: every part is a black box named after its type, value and pins. 4k7 = 4.7K."""
    rows, errs = audit_netlist.read(net); cells, body = {}, []
    rows = {k: v for k, v in rows.items() if not board or k[0] in (board, None)}
    if errs or not rows: sys.exit(f'FAIL lvs: {net} ' + ('is no clean netlist: ' + '; '.join(map(str, errs[:3])) if errs else 'holds no part' + (f' on board {board}' if board else '')))
    for (b, ref), (kind, val, pins) in rows.items():
        if len(pins) < 1: sys.exit(f'FAIL lvs: {net}: {ref} has no pin')
        kind = {'C_BP': 'C', 'D': 'DIODE'}.get(kind, kind)      # two names of one symbol
        if kind in ('R', 'C', 'C_POL', 'L'):
            try: val = f'{check_sync.si(val):.6g}'
            except (ValueError, KeyError, TypeError): pass
        ps = sorted(pins.items()); cell = re.sub(r'\W', '_', ('NP_' if kind in ('R', 'C', 'L') else 'PP_') + f'{kind}_{val}_' + '_'.join(p for p, _ in ps)); cells[cell] = len(ps)
        body.append(f'X{b or ""}_{ref} ' + ' '.join(f'NC_{b or ""}_{ref}_{p}' if n == '-' else n for p, n in ps) + ' ' + cell)
    return ''.join(f'.subckt {c} ' + ' '.join(f'p{i}' for i in range(n)) + '\n.ends\n' for c, n in cells.items()) + '.subckt top\n' + '\n'.join(body) + '\n.ends\n'

def cmd_lvs(a):
    """python3 kit/tools/extra/s1_check.py lvs <net> <second reading.net> [--board B] [--save evidence/netgen.txt]
      The drawing read twice, without looking at the first netlist: netgen-lvs says whether both are the same circuit. Net names are free, pin names (B/C/E, A/K, 1/2) are not.
      rc 0 `Circuits match uniquely.`, 1 they differ, 3 no netgen-lvs here (sudo apt-get install netgen-lvs; Windows: WSL). A part read wrong both times is not seen: bom-diff and op-compare."""
    import shlex, shutil, subprocess, tempfile
    cmd = '# cmd: python3 -I ' + ' '.join(shlex.quote(x) for x in [os.path.relpath(os.path.abspath(__file__)).replace('\\', '/'), 'lvs', *a]); a = list(a); opt = {'--board': None, '--save': None}
    for k in opt:
        if k in a[:-1]: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 2 or a[0].startswith('-'): sys.exit(cmd_lvs.__doc__)
    for f in a:
        if not os.path.isfile(f): sys.exit(f'FAIL netlist not found: {f}')
    shas = [check_sync.sha_file(f, 8) for f in a]
    if shas[0] == shas[1]: sys.exit(f'FAIL lvs: {a[1]} is {a[0]} itself: read the drawing a second time')
    exe = shutil.which('netgen-lvs')
    texts = [_lvs_spice(f, opt['--board']) for f in a]
    if why := one_reading(*a): sys.exit(f'FAIL lvs: {why}')
    if not exe: print('NOT RUN: no netgen-lvs on PATH (sudo apt-get install netgen-lvs; Windows: in WSL). Not possible here: `- netgen: NONE <reason>` in the Gate', file=sys.stderr); sys.exit(3)
    with tempfile.TemporaryDirectory(prefix='gmk_lvs_') as td:      # netgen reads .spice only, and returns 0 whatever it finds
        for n, t in (('a.spice', texts[0]), ('b.spice', texts[1]), ('setup.tcl', _SETUP)):
            with open(os.path.join(td, n), 'w', encoding='utf-8') as f: f.write(t)
        out = os.path.join(td, 'out.txt')
        tp = lambda n: os.path.join(td, n).replace('\\', '/')
        r = subprocess.run([exe, '-batch', 'lvs', f'{{{tp("a.spice")}}} top', f'{{{tp("b.spice")}}} top', tp("setup.tcl"), tp("out.txt"), '-blackbox'], cwd=td, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=600)
        if os.path.isfile(out):
            with open(out, encoding='utf-8', errors='replace') as f: rep = f.read()
        else:
            rep = ''
    res = re.findall(r'^Result: .*$', r.stdout, re.M); ok = res[-1:] == ['Result: Circuits match uniquely.']
    rl = [l.rstrip() for l in rep.splitlines() if l.strip(' -')]; at = next((i for i, l in enumerate(rl) if 'ismatch' in l or '(no matching' in l), None)
    diff = [] if ok else rl[at:at + 40] if at is not None else (r.stdout + r.stderr).splitlines()[-15:]
    body = '\n'.join([cmd, *(f'# netlist {f} sha256 {s}'.replace('\\', '/') for f, s in zip(a, shas)), *diff, res[-1] if res else 'Result: none (netgen stopped)', f'=> {"PASS" if ok else "FAIL"} lvs']) + '\n'; print(body, end='')
    if opt['--save']:
        os.makedirs(os.path.dirname(os.path.abspath(opt['--save'])), exist_ok=True)
        with open(opt['--save'], 'w', encoding='utf-8') as f: f.write(body)
    sys.exit(0 if ok else 1)

if __name__ == '__main__':
    cmds = {'bom-parse': cmd_bom_parse, 'bom-diff': cmd_bom_diff, 'op-compare': cmd_op_compare, 'read2': cmd_read2, 'lvs': cmd_lvs}
    if sys.argv[1:2] == ['wire-diff']: sys.exit('FAIL `wire-diff` was removed from the kit: ' + REMOVED['wire-diff'])     # also what `check` prints for an old Gate key `wire_args:`
    if len(sys.argv) < 2 or sys.argv[1] not in cmds: sys.exit(__doc__)
    cmds[sys.argv[1]](sys.argv[2:])
