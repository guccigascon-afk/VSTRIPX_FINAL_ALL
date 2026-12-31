#!/usr/bin/env python3
"""fit_curve.py — Fit & ngspice-verify semiconductor/tube .MODEL cards from datasheet/measured CSV (Gear Mod Kit).

usage:
  python3 -I fit_curve.py diode  <data.csv> --name D_NAME --src SRC_ID [--t 27] [--verify-spice]
  python3 -I fit_curve.py zener  <data.csv> --name Z_NAME --src SRC_ID [--sections 1|2] [--t 27] [--verify-spice]      --sections 2: soft + steep breakdown = NAME_A and NAME_B in parallel
  python3 -I fit_curve.py bjt    <data.csv> --name Q_NAME --src SRC_ID [--pol N|P] [--t 27] [--verify-spice]
  python3 -I fit_curve.py jfet   <data.csv> --name J_NAME --src SRC_ID [--pol N|P] [--t 27] [--verify-spice]
  python3 -I fit_curve.py triode <data.csv> --name T_NAME --src SRC_ID [--gm <gm_mu.csv>] [--fit-va LO,HI] [--fit-ia LO,HI] [--sections 1|2|3] [--verify-spice]
      --sections 2: remote-cutoff (vari-mu) tube = NAME_A and NAME_B in parallel, two plain TRIODE cards; verify them as NAME_A+NAME_B
      every fit: [--loss linear|soft_l1]   soft_l1 ignores a few badly digitized points; on clean data it raises the max error, so linear is the default
  python3 -I fit_curve.py opto   <r_i.csv> --name O_NAME --src SRC_ID [--off <t.csv>] [--on <t.csv>] [--led <v_i.csv>] [--verify-spice]      LED + LDR; --off/--on: resistance after the LED goes off/on
  python3 -I fit_curve.py sanitize <tube.sub|.lib|.inc> --out <FILE|->     (public PSpice/LTspice tube .SUBCKT -> plain ngspice syntax)
  python3 -I fit_curve.py verify <models.lib> <MODEL_NAME> <data.csv> --kind diode|zener|bjt|jfet|vca|ota|opto|triode|pentode|opamp [--max-err 50] --out <FILE|-> [--pol N|P] [--t 27]
      every fit and verify: [--ia-min AMP]   points measured below AMP are dropped and counted (a tracer that prints 0.01 mA steps says nothing at 0.01 mA).
      Without it only points printed as 0 are dropped. verify still FAILs when the card is far from a dropped reading, and evidence made with
      readings left out by --ia-min does not give VERIFIED.

CSV columns (header/comments ignored; `,` `;` or tab between columns, `1,5` decimals only with `;` or tab; a uTracer .utd measurement matrix is read as is for tubes):
  diode / zener: v_v, i_a               (zener includes negative V/I points for breakdown)
  bjt          : vbe_v, vce_v, ic_a, ib_a  (3 cols vbe,vce,ic also accepted if ib_a omitted)
  jfet         : vgs_v, vds_v, id_a
  opto         : i_a, r_ohm             (LED current; a row with 0 A = dark)   --off / --on: i_a, t_s, r_ohm
  vca          : vin_v, ec_v, iout_a
  ota          : vid_v, vabc_v, iout_a
  opamp        : vid_v, vsup_v, vout_v
  triode       : vg_v, va_v, ia_a
  triode --gm  : va_v, ia_a, gm_s, mu   (Gm and mu graph vs plate current; fitted together with the plate lines)
  pentode      : vg1_v, vg2_v, vg3_v, va_v, ia_a  OR  named header with quantity, vg2_v, vg1_v, [vg3_v,] va_v, current_ma
"""
import math, os, re, shutil, subprocess, sys, tempfile
_TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)   # -I drops the script dir: `import dk_engine` / `gmk.core` must still resolve
try:
    import numpy as np
    from scipy.optimize import least_squares
except ModuleNotFoundError as e:                                 # run directly there is no gmk.py around it to say this (same line, same rc 3)
    mod_ = (e.name or '').split('.')[0]
    if mod_ not in ('numpy', 'scipy'): raise
    print(f'FAIL {mod_} is not installed for this Python: "{sys.executable}" -m pip install {mod_}', file=sys.stderr); sys.exit(3)


_CSV_SCHEMAS = {
    'diode': 'v_v, i_a',
    'zener': 'v_v, i_a',
    'bjt': 'vbe_v, vce_v, ic_a[, ib_a]',
    'jfet': 'vgs_v, vds_v, id_a',
    'vca': 'vin_v, ec_v, iout_a',
    'ota': 'vid_v, vabc_v, iout_a',
    'opamp': 'vid_v, vsup_v, vout_v',
    'triode': 'vg_v, va_v, ia_a',
    'opto': 'i_a, r_ohm  (times: i_a, t_s, r_ohm)',
    'pentode': 'vg1_v, vg2_v, vg3_v, va_v, ia_a  OR  named header with quantity, vg2_v, vg1_v, [vg3_v,] va_v, current_ma (filters quantity==Ia, converts mA->A)',
}


def _find_ngspice():
    return shutil.which('ngspice_con') or shutil.which('ngspice')


def _gmk_timeout():
    from gmk.core import effective_timeout
    return effective_timeout(60.0)


def _ngspice_failed(r):
    if r.returncode not in (0, 1) or (r.returncode != 0 and re.search('error|abort|fatal', r.stderr or '', re.I)):      # negative: killed by a signal
        print(f'FAIL curve-check: ngspice exited with rc={r.returncode}: {(r.stderr or r.stdout).strip()[:200]}', file=sys.stderr)
        return True
    return False


def _check_temp(temp_c):
    if not (math.isfinite(temp_c) and temp_c > -273.15): sys.exit(f'FAIL temperature {temp_c:g} C: must be a number above -273.15')


def _csv_schema_err(path, kind, min_cols, msg):
    schema = _CSV_SCHEMAS.get(kind, f'{min_cols} numeric columns')
    sys.exit(f'FAIL {path}: {msg} (expected schema for {kind or "csv"}: {schema})')


def _load_model_card(td, model_card, model_name, defaults):
    import dk_engine as _dk
    lib_p = os.path.join(td, f'{model_name.lower()}_tmp.lib')
    with open(lib_p, 'w', encoding='utf-8') as fh:
        fh.write(model_card + '\n')
    cards = _dk.parse_models(lib_p)
    p = dict(defaults)
    p.update(cards[model_name.upper()][1])
    return _dk, p


def _eval_row(pt_lbl, meas, val, hfe_info=None):
    if math.isnan(val):
        return (pt_lbl, meas, float('nan'), float('nan'), float('nan'), None)
    abs_e = val - meas
    rel_e = abs(abs_e) / max(abs(meas), 1e-12) * 100.0
    return (pt_lbl, meas, val, abs_e, rel_e, hfe_info)


def _zener_df_dr_lines(ref, an, kn, card_p, vt):
    """Emit forward diode + reverse-only breakdown branch matching gmk.spice (L31/L43)."""
    isr_ = card_p['IBV'] * math.exp(-card_p['BV'] / (card_p['NBV'] * vt))
    rs_ = card_p.get('RS', 0.0)
    vb_ = card_p['NBV'] * vt
    mid_ = f'{ref}_zr' if rs_ > 0.0 else kn
    cj_ = ''.join(f' {k_}={card_p[k_]:g}' for k_ in ('CJO', 'VJ', 'M', 'TT') if card_p.get(k_))
    out = [
        f'.model {ref}_ZF D (IS={card_p["IS"]:g} N={card_p.get("N", 1.0):g} RS={rs_:g}{cj_ if card_p.get("CJO") else " CJO=10p"})',
        f'D{ref}_F {an} {kn} {ref}_ZF',
    ]
    if rs_ > 0.0:
        out.append(f'R{ref}_ZRS {kn} {mid_} {rs_:g}')
    out.append(f'B{ref}_R {mid_} {an} I=({isr_:.6g})*(exp(min(max(V({mid_},{an}),0),{40 * vb_:.6g})/{vb_:.8g})-1)')
    return out


def _zener_verify_lines(model_name, model_card, td=None, ref='1'):
    """Return (hdr_lines, split_used) for zener verify/fit: 2-branch DF+DR for BV < 3.3 V or low effective knee."""
    import dk_engine as _dk
    from gmk.spice import ZENER_KNEE_MIN, zener_knee
    own_td = td is None
    if own_td:
        td = tempfile.mkdtemp(prefix='gmk_zen_')
    try:
        _, cd_ = _load_model_card(td, model_card, model_name, _dk.DIODE_DEF)
    finally:
        if own_td:
            shutil.rmtree(td, ignore_errors=True)
    bv_ = cd_.get('BV', 0.0)
    xb_ = zener_knee(cd_)
    if bv_ > 0.0 and cd_.get('NBV') and cd_.get('IBV') and cd_.get('IS') and (bv_ < 3.3 or (xb_ is not None and xb_ <= ZENER_KNEE_MIN)):
        return _zener_df_dr_lines(ref, 'a', '0', cd_, _dk.VT), True
    return [next((l for l in model_card.splitlines() if re.match(r'(?i)\s*\.model\s+' + re.escape(model_name) + r'\s', l)), model_card), f'D{ref} a 0 {model_name}'], False


def _decimal_mark(toks, sep):
    """'.' or ',' for a whole tab/semicolon file. `1,250` alone is 1.25 or 1250: a file that never decides is refused, a factor of 1000 is not guessed."""
    dot = comma = group = False
    for t in toks:
        if not re.fullmatch(r'[+-]?[\d.,]+([eE][+-]?\d+)?', t): continue
        if ',' in t and '.' in t: dot |= t.rfind('.') > t.rfind(','); comma |= t.rfind(',') > t.rfind('.')
        elif t.count(',') > 1: dot = True                                                # 1,234,567
        elif re.fullmatch(r'[+-]?[1-9]\d{0,2}[.,]\d{3}', t): group |= ',' in t
        else: dot |= '.' in t; comma |= ',' in t
    if dot and comma: sys.exit('FAIL mixed decimal marks: some numbers use `.` and some use `,` as the decimal mark in one file')
    if group and not dot and not comma and sep != ';':
        sys.exit('FAIL decimal mark cannot be decided: numbers like `1,250` can be 1.25 or 1250. Save the file with `.` decimals and no thousands mark')
    return ',' if comma or (group and not dot) else '.'


def _num(t, mark): return float(t.replace('.', '').replace(',', '.') if mark == ',' else t.replace(',', ''))


def welford_stats(vals):
    """Online Welford mean and population variance -> (n, mean, var)."""
    n = 0
    mean = 0.0
    m2 = 0.0
    for x in vals:
        xf = float(x)
        n += 1
        delta = xf - mean
        mean += delta / n
        m2 += delta * (xf - mean)
    return n, mean, (m2 / n if n > 0 else 0.0)


# uTracer GUI "Save Measurement Matrix" (.utd): uTracer3/3+ (Point Curve Ia Is Vg Va Vs Vf) or uTracer6 (+ optional Ig column)
_UTD_HEAD = re.compile(r'\s*Point\s+Curve\s+Ia \(mA\)\s+Is \(mA\)(?:\s+Ig \(mA\))?\s+Vg \(V\)\s+Va \(V\)\s+Vs \(V\)', re.I)


def _read_utd(path, lines, kind):
    if not lines or not lines[0].strip():
        sys.exit(f'FAIL {path}: empty uTracer .utd table')
    cols = [c.lower() for c in re.sub(r'\(\w+\)', '', lines[0]).split()]
    n_col = len(cols); lines = lines[1:]
    if n_col < 7:
        sys.exit(f'FAIL {path}: uTracer .utd header has {n_col} column(s), expected at least 7')
    if kind not in ('triode', 'pentode', None): sys.exit(f'FAIL {path}: a uTracer .utd file holds tube curves, not --kind {kind}')
    rows = [l.split() for l in lines if l.strip()]
    bad = [r for r in rows if len(r) != n_col]                                          # one empty cell shifts every value after it
    if bad or not rows: sys.exit(f'FAIL {path}: {len(bad)} malformed row(s) of {len(rows)} in the uTracer table')
    mark = _decimal_mark([t for r in rows for t in r], ';')                             # Visual Basic writes the locale's decimal mark; refuse mixed marks
    col_idx = {name: idx for idx, name in enumerate(cols)}
    for req in ('ia', 'vg', 'va', 'vs'):
        if req not in col_idx:
            sys.exit(f'FAIL {path}: missing column {req!r} in uTracer header')
    i_ia, i_vg, i_va, i_vs = col_idx['ia'], col_idx['vg'], col_idx['va'], col_idx['vs']
    i_ig = col_idx.get('ig')
    try: v = np.array([[_num(t, mark) for t in r] for r in rows], dtype=float)
    except ValueError as e: sys.exit(f'FAIL {path}: {e}')
    if not np.isfinite(v).all():
        sys.exit(f'FAIL {path}: non-finite value in uTracer .utd table')
    _read_csv.step = min(_tok_step(r[i_ia], mark, 1e-3) for r in rows)
    ia, vg, va, vs = v[:, i_ia] * 1e-3, v[:, i_vg], v[:, i_va], v[:, i_vs]
    ig = v[:, i_ig] * 1e-3 if i_ig is not None else None
    _read_utd.last_ig = ig
    _read_utd.last_stats = {'ia': welford_stats(ia)}
    if ig is not None:
        _read_utd.last_stats['ig'] = welford_stats(ig)
    return np.c_[vg, vs, 0 * va, va, ia] if kind == 'pentode' else np.c_[vg, va, ia]


def _tok_step(tok, mark, scale=1.0):
    """Last printed digit of a number: '0.0500' -> 1e-4, '1.25e-3' -> 1e-5. A bare 0 says nothing. A reading of 0 means "below about one step"."""
    m = re.fullmatch(r'[+-]?([\d.,]+)(?:[eE]([+-]?\d+))?', tok.strip())
    if not m or m.group(1) == '0': return math.inf
    return scale * float(f'1e{int(m.group(2) or 0) - (len(m.group(1)) - 1 - m.group(1).rfind(mark) if mark in m.group(1) else 0)}')


def _floor_note(n_low, n, ia_min):
    if not n_low: return ''
    return f'# dropped {n_low} of {n} points ' + ('with a reading of 0 (no relative error there)' if ia_min is None else f'measured below {ia_min:.3g} A by --ia-min: this evidence does not give VERIFIED')


def _limit(x, lo, hi):
    try: lo, hi = sorted((lo, hi), key=float)                                            # libraries also write LIMIT(x,0,-1E6)
    except ValueError: lo, hi = f'min({lo},{hi})', f'max({lo},{hi})'
    return f'min(max({x},{lo}),{hi})'


def _logic(c): return re.sub(r'(?<![&|])([&|])(?![&|])', r'\1\1', c)       # PSpice writes one & or |, ngspice needs two


# PSpice functions that plain ngspice lacks (PWRS, IF: "no such function") or reads as something else (LIMIT is a random draw, pwr keeps the sign)
_PSPICE_FN = {'URAMP': (1, lambda x: f'max({x},0)'), 'LIMIT': (3, _limit), 'PWR': (2, lambda x, y: f'(abs({x})**({y}))'),
              'PWRS': (2, lambda x, y: f'(sgn({x})*abs({x})**({y}))'), 'IF': (3, lambda c, x, y: f'(({_logic(c)})?({x}):({y}))')}
_PSPICE_CALL = re.compile(r'\b(' + '|'.join(_PSPICE_FN) + r')\s*[({]', re.I)


def _pspice_calls(line, _depth=0):
    """Rewrite the calls named in _PSPICE_FN, nested ones too. `LIMIT{a,b,c}` is the same call as `LIMIT(a,b,c)`."""
    if _depth > 64:
        sys.exit(f'FAIL sanitize: expression nesting too deep: {line.strip()[:120]}')
    m = _PSPICE_CALL.search(line)
    if not m: return line
    n, fn = _PSPICE_FN[m.group(1).upper()]
    depth, args, start = 1, [], m.end()
    for i in range(m.end(), len(line)):
        ch = line[i]
        depth += (ch in '({') - (ch in ')}')
        if depth < 0:
            sys.exit(f'FAIL sanitize: unbalanced parentheses: {line.strip()[:120]}')
        if depth == 0 or (ch == ',' and depth == 1):
            args.append(_pspice_calls(line[start:i].strip(), _depth + 1)); start = i + 1
        if depth == 0:
            if len(args) != n: sys.exit(f'FAIL sanitize: {m.group(1)} with {len(args)} argument(s), expected {n}: {line.strip()[:120]}')
            return line[:m.start()] + fn(*args) + _pspice_calls(line[i + 1:], _depth + 1)
    sys.exit(f'FAIL sanitize: unbalanced parentheses: {line.strip()[:120]}')


_KEEP_CARDS = {'.SUBCKT', '.ENDS', '.MODEL', '.PARAM', '.FUNC', '.IF', '.ELSEIF', '.ELSE', '.ENDIF'}


def sanitize_tube_subckt(text, dropped=None):
    """PSpice/LTspice/Duncan tube .SUBCKT text -> text that plain ngspice reads with the same meaning.

    Joins `+` lines first (calls and dropped cards may span lines), removes `;` comments, keeps only the cards in _KEEP_CARDS (no .LIB, .INC, .OPTIONS,
    analysis, .CONTROL block, .END), `^` -> `**`, and rewrites the functions of _PSPICE_FN. Dropped cards are appended to the list `dropped`."""
    if text is None:
        return ''
    if not isinstance(text, str):
        sys.exit(f'FAIL sanitize: expected text input, got {type(text).__name__}')
    drop = dropped if dropped is not None else []
    cards, in_control = [], False
    for raw in text.replace('\r\n', '\n').replace('\r', '\n').split('\n'):
        s = raw.strip()
        if in_control: in_control = not s.upper().startswith('.ENDC'); continue
        if s.upper().startswith('.CONTROL'): in_control = True; drop.append('.CONTROL block'); continue
        if s[:1] == ';': s = '*' + s[1:]
        if s[:1] != '*': s = s.split(';', 1)[0].rstrip()
        if not s or s == '*$': continue
        if s[0] == '+':
            i = next((k for k in range(len(cards) - 1, -1, -1) if cards[k][0] != '*'), None)
            if i is None: sys.exit(f'FAIL sanitize: `+` line with nothing to continue: {s[:120]}')
            cards[i] += ' ' + s[1:].strip()
        else: cards.append(s)
    if in_control:
        sys.exit('FAIL sanitize: unclosed .CONTROL block (missing .ENDC)')
    out = []
    for c in cards:
        if c[0] == '*': out.append(c); continue
        if c[0] == '.':
            wm = re.match(r'\.\w*', c)
            word = wm.group().upper() if wm else '.'
            f = re.match(r'(?i)\.FUNC\s+(\w+)', c)
            if word == '.END': continue
            if word == '.PARAMS': word, c = '.PARAM', '.PARAM' + c[7:]                       # LTspice accepts both spellings
            if word not in _KEEP_CARDS or (f and f.group(1).upper() in _PSPICE_FN): drop.append(c); continue
            if word in ('.IF', '.ELSEIF'): out.append(c); continue
        out.append(_pspice_calls(c.replace('^', '**')))
    return '\n'.join(out) + ('\n' if out else '')


def _finite(path, d):
    bad = np.flatnonzero(~np.isfinite(d).all(axis=1))
    if len(bad): sys.exit(f'FAIL {path}: {len(bad)} row(s) with nan or inf, first: data row {bad[0] + 1}')
    return d


def _read_csv(path, min_cols, max_cols=None, kind=None):
    """-> rows of the CSV schema of `kind`. `_read_csv.step` = printed step [A] of the current column of the last file read."""
    rows, steps = [], []
    header = None
    bad_rows = 0
    if not os.path.isfile(path): sys.exit(f'FAIL no such file: {path}')
    with open(path, encoding='utf-8-sig', errors='replace') as fh:                       # Excel writes a BOM, old tools a cp1252 comment
        raw_lines = [l for l in fh if l.strip() and l.strip()[0] not in '#*']
    if raw_lines and _UTD_HEAD.match(raw_lines[0]): return _finite(path, _read_utd(path, raw_lines, kind))
    body = '\n'.join(l.strip() for l in raw_lines)
    sep = ';' if ';' in body else '\t' if '\t' in body and not re.search(r',[ ]*\t|\t[ ]*,', body) else ','      # `0.5,<tab>1e-4` is a comma file
    split = lambda l: [x.strip() for x in l.strip().rstrip(sep if sep != ',' else '').split(sep)]
    mark = _decimal_mark([t for l in raw_lines for t in split(l)], sep) if sep != ',' else '.'
    for l in raw_lines:
        parts = split(l)
        if header is None and parts and parts[0] and parts[0][0].isalpha() and parts[0].lower() not in ('nan', 'inf', 'infinity', 'na', 'n/a', 'null', 'none'):      # a lost reading in the first row is not a header
            header = [p.lower() for p in parts]
            if ('point' in header or 'curve' in header) and 'quantity' not in header:
                if not (kind == 'triode' and 'vg1_v' in header and 'va_v' in header and 'ia_ma' in header):
                    _csv_schema_err(path, kind, min_cols, f'incompatible named CSV columns {header}')
            continue
        if header and 'quantity' in header and 'current_ma' in header and 'va_v' in header:
            row_map = dict(zip(header, parts))
            qty = row_map.get('quantity', '').strip().lower()
            if qty != 'ia':
                continue
            vg_key = 'vg1_v' if 'vg1_v' in row_map else ('vg_v' if 'vg_v' in row_map else None)
            if not vg_key:
                continue
            try:
                if kind == 'pentode':
                    vg2 = _num(row_map['vg2_v'], mark)
                    vg3 = _num(row_map.get('vg3_v', '0') or '0.0', mark)
                    steps.append(_tok_step(row_map['current_ma'], mark, 1e-3)); rows.append([_num(row_map[vg_key], mark), vg2, vg3, _num(row_map['va_v'], mark), _num(row_map['current_ma'], mark) * 1e-3])
                else:
                    steps.append(_tok_step(row_map['current_ma'], mark, 1e-3)); rows.append([_num(row_map[vg_key], mark), _num(row_map['va_v'], mark), _num(row_map['current_ma'], mark) * 1e-3])
            except (KeyError, ValueError):
                bad_rows += 1
                continue
            continue
        if header and kind == 'triode' and 'point' in header and 'vg1_v' in header and 'va_v' in header and 'ia_ma' in header:
            row_map = dict(zip(header, parts))
            try:
                steps.append(_tok_step(row_map['ia_ma'], mark, 1e-3)); rows.append([_num(row_map['vg1_v'], mark), _num(row_map['va_v'], mark), _num(row_map['ia_ma'], mark) * 1e-3])
            except (KeyError, ValueError):
                bad_rows += 1
            continue
        if len(parts) < min_cols:
            bad_rows += 1
            continue
        try:
            c = [_num(x, mark) for x in parts[:(max_cols or min_cols)]]
        except ValueError:
            bad_rows += 1
            continue
        if rows and len(c) != len(rows[0]): bad_rows += 1; continue                      # one row without ib_a must not switch the hFE check off
        steps.append(_tok_step(parts[{'diode': 1, 'zener': 1, 'pentode': 4}.get(kind, min(2, len(c) - 1))], mark)); rows.append(c)
    if bad_rows > 0:
        _csv_schema_err(path, kind, min_cols, f'{bad_rows} malformed/non-numeric row(s) found')
    if not rows:
        _csv_schema_err(path, kind, min_cols, 'no usable numeric rows found')
    _read_csv.step = min(steps)
    return _finite(path, np.array(rows, dtype=float))


# ngspice is the device model of diode, zener, BJT and JFET: the fit, `curve-check` and `gmk.py spice` use the same law. (name, start, low, high, log scale)
FIT_SPEC = {
    'diode': (('D', 'D'), 'D1 c 0 M', [('IS', 1e-9, 1e-16, 1e-2, 1), ('N', 1.5, .5, 5, 0), ('RS', .5, 1e-6, 100, 0)]),
    'zener': (('D', 'D'), 'D1 c 0 M', [('IS', 1e-14, 1e-16, 1e-4, 1), ('N', 1, .5, 5, 0), ('RS', 1, 1e-6, 100, 0), ('BV', 5, .8, 200, 0), ('IBV', 3e-3, 1e-9, 1, 1), ('NBV', 1.5, .5, 50, 1)]),
    'bjt': (('NPN', 'PNP'), 'Q1 c b 0 M', [('IS', 1e-14, 1e-18, 1e-9, 1), ('BF', 200, 10, 2000, 0), ('VAF', 100, 20, 1000, 0), ('IKF', .1, 1e-4, 20, 1), ('NF', 1, .98, 2, 0),
                                          ('RB', 10, .05, 500, 0), ('RE', .5, .005, 20, 0), ('ISE', 1e-13, 1e-18, 1e-8, 1), ('NE', 1.5, 1.1, 3, 0)]),
    'jfet': (('NJF', 'PJF'), 'J1 c b 0 M', [('VTO', -2, -12, -.1, 0), ('BETA', 1e-3, 1e-6, .1, 1), ('LAMBDA', .01, 0, .2, 0)])}


def _run_guarded(ng, cir, text, td, timeout):
    """ngspice -b on the deck `cir` (its text is `text`) with the ngbehavior guard of gmk.spice.run_ngspice: a compatibility mode changes the device laws."""
    from gmk.core import run_cmd
    from gmk.spice import check_deck_ngbehavior, guard_ngbehavior
    check_deck_ngbehavior(text)
    r = run_cmd([ng, '-b', cir], timeout=timeout, cwd=td, exit_on_error=True, mem=True)
    guard_ngbehavior(r.stdout + '\n' + r.stderr)
    return r


def _run_wrdata_batch(ng, td, deck_lines, out_name='fit_out.txt', timeout=60.0):
    """Write a deck that appends op rows to `out_name` via wrdata and return parsed float matrix."""
    out_path = os.path.join(td, out_name)
    if os.path.exists(out_path):
        os.remove(out_path)
    cir_path = os.path.join(td, 'fit.cir')
    with open(cir_path, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(deck_lines))
    r = _run_guarded(ng, 'fit.cir', '\n'.join(deck_lines), td, timeout)
    if os.path.isfile(out_path) and os.path.getsize(out_path) > 0:
        rows = []
        with open(out_path, encoding='utf-8', errors='replace') as fh:
            for line in fh:
                toks = line.split()
                if len(toks) >= 2:
                    try:
                        rows.append([float(t) for t in toks[1:]])
                    except ValueError:
                        continue
        if rows:
            return r, np.array(rows, dtype=float)
    return r, np.empty((0, 0), dtype=float)


def fit_device(kind, d, pol='N', temp_c=27.0, loss='linear', f_scale=0.05):
    """d = rows of the CSV schema. -> ('NPN (IS=... )', worst relative error %, notes). Parameters the data cannot determine stay at a fixed value."""
    ng = _find_ngspice()
    if not ng:
        print(f'FAIL fit {kind}: ngspice not installed (it is the device model of the fit)', file=sys.stderr); sys.exit(3)
    _check_temp(temp_c)
    n_pt = len(np.unique(d[:, :1 if kind in ('diode', 'zener') else 2], axis=0))
    if n_pt < 3: sys.exit(f'FAIL {kind}: {n_pt} different point(s), at least 3 are needed (one or two are met by any card)')
    typ, dev, spec = FIT_SPEC[kind]; typ = typ[pol.upper() == 'P']; two = kind in ('diode', 'zener'); fixed, notes = {}, []
    vb, vc, cur = (0 * d[:, 0], d[:, 0], d[:, 1:2]) if two else (d[:, 0], d[:, 1], d[:, 2:])
    cur = np.maximum(np.abs(cur), 1e-18)
    if pol.upper() == 'P' and not two and vc.max() > 0: vb, vc = (-abs(vb) if kind == 'bjt' else abs(vb)), -abs(vc)      # positive-magnitude CSV
    if not two and np.ptp(vc) < .5: fixed = {'VAF': 100, 'LAMBDA': .01}
    if kind == 'bjt' and (cur.shape[1] < 2 or len(vc) < 5): fixed.update(ISE=0, NE=1.5)
    if kind == 'zener':
        rev = np.flatnonzero(vc < 0)
        if len(rev) < 3: sys.exit(f'FAIL zener: {len(rev)} reverse points (v_v < 0), at least 3 are needed to fit the breakdown')
        fixed['BV'] = -vc[rev[np.argmin(abs(np.log(cur[rev, 0] / 5e-3)))]]                 # BV and IBV are one point on the curve: BV = measured voltage nearest 5 mA, IBV is fitted
        if vc.max() < .3: fixed.update(IS=1e-14, N=1); notes.append('* WARN no forward points: IS and N are generic values, the forward drop is not fitted')
    free = [q for q in spec if q[0] not in fixed]
    lin = lambda x, q: math.log10(x) if q[4] else x
    def _vals(x):
        return {**fixed, **{q[0]: 10 ** y if q[4] else y for q, y in zip(free, x)}}
    def card(x):
        val = _vals(x)
        return f'{typ} (' + ' '.join(f'{q[0]}={val[q[0]]:.8g}' for q in spec if q[0] != 'ISE' and q[0] != 'NE' or val['ISE'] > 0) + ')'
    to = _gmk_timeout()
    with tempfile.TemporaryDirectory(prefix='gmk_fit_') as td:
        def sim(x, fatal=True):
            if kind == 'zener' and _vals(x)['BV'] < 3.3:
                import dk_engine as _dk
                z_lines = _zener_df_dr_lines('1', 'c', '0', _vals(x), _dk.VT)
                s = ['* fit (zener DF+DR)', *z_lines, 'VC c 0 0']
            else:
                s = ['* fit', '.model M ' + card(x), dev, 'VC c 0 0', *([] if two else ['VB b 0 0'])]
            s += [f'.options tnom={temp_c:g} temp={temp_c:g} reltol=1e-6 abstol=1e-15',
                  '.control', 'set numdgt=9', 'set wr_singlescale', 'set appendwrite']
            vec = 'i(vc)' if two else 'i(vc) i(vb)'
            for a, b in zip(vb, vc):
                s += [*([] if two else [f'alter VB={a:.9g}']), f'alter VC={b:.9g}', 'op', f'wrdata fit_out.txt {vec}', 'destroy all']
            s += ['quit 0', '.endc', '.end', '']
            r, mat = _run_wrdata_batch(ng, td, s, 'fit_out.txt', timeout=to)
            expected_cols = 1 if two else 2
            if mat.shape != (len(vc), expected_cols) or not np.isfinite(mat).all():
                if fatal:
                    sys.exit(f'FAIL fit {kind}: ngspice gave no value at some points: {(r.stderr or r.stdout).strip()[-200:]}')
                return None
            return np.maximum(np.abs(mat[:, :cur.shape[1]]), 1e-18)
        def res_fn(x):
            y = sim(x, fatal=False)
            if y is None:
                return np.full(cur.size, 1e3)
            return np.log10(y / cur).ravel()
        r = least_squares(
            res_fn,
            [lin(q[1], q) for q in free],
            bounds=([lin(q[2], q) for q in free], [lin(q[3], q) for q in free]),
            x_scale='jac',
            diff_step=1e-3,
            loss=loss,
            f_scale=f_scale,
        )
        return card(r.x), float(abs(sim(r.x, fatal=True) / cur - 1)[:, 0].max() * 100), notes


TRIODE_LO, TRIODE_HI = [5.0, 1.0, 10.0, 50.0, 10.0], [200.0, 2.5, 50000.0, 5000.0, 60000.0]     # MU EX KG1 KP KVB


def koren_ia(p, vg, va):
    """Koren triode plate current (same law as gmk/spice.py and dk_engine.py)."""
    mu, ex, kg1, kp, kvb = p
    return 2.0 / kg1 * (va / kp * np.logaddexp(0.0, kp * (1.0 / mu + vg / np.sqrt(kvb + va * va)))) ** ex


def _koren_small_signal(p, va, ia):
    """(gm, mu) at a plate voltage and plate current (closed form: Ia -> Vg, then the two partial derivatives)."""
    mu, ex, kg1, kp, kvb = p
    e1 = (ia * kg1 / 2.0) ** (1.0 / ex)
    l1p = e1 * kp / va; a = l1p + np.log(-np.expm1(-l1p)); sig = -np.expm1(-l1p)          # l1p = ln(1+e^a), sig = e^a/(1+e^a)
    sv = np.sqrt(kvb + va * va); vg = (a / kp - 1.0 / mu) * sv
    de_g, de_a = va / sv * sig, l1p / kp - va * va * vg / sv ** 3 * sig
    return ex * ia / e1 * de_g, de_g / de_a


DELTA_CHI2_95_1DOF = 3.841   # chi2(1).ppf(0.95): 95% confidence interval threshold (1 degree of freedom)


def _numeric_jac(w_res, x0, lo_b, hi_b):
    """Finite-difference Jacobian of w_res at x0 staying strictly within [lo_b, hi_b]."""
    x0 = np.asarray(x0, dtype=float)
    r0 = np.asarray(w_res(x0), dtype=float).ravel()
    m, n = r0.size, x0.size
    J = np.empty((m, n), dtype=float)
    eps_root = 1.4901161193847656e-8
    for j in range(n):
        if math.isfinite(lo_b[j]) and math.isfinite(hi_b[j]):
            w = float(hi_b[j] - lo_b[j])
            if w <= 0.0:
                J[:, j] = 0.0
                continue
            h = min(max(abs(float(x0[j])), w) * eps_root, 0.25 * w)
        else:
            h = abs(float(x0[j])) * eps_root if abs(float(x0[j])) > 0.0 else eps_root
        if h <= 0.0:
            J[:, j] = 0.0
            continue
        can_plus = (x0[j] + h) <= hi_b[j]
        can_minus = (x0[j] - h) >= lo_b[j]
        if can_plus and can_minus:
            xp = x0.copy(); xp[j] += h
            xm = x0.copy(); xm[j] -= h
            J[:, j] = (np.asarray(w_res(xp), dtype=float).ravel() - np.asarray(w_res(xm), dtype=float).ravel()) / (2.0 * h)
        elif can_plus:
            xp = x0.copy(); xp[j] += h
            J[:, j] = (np.asarray(w_res(xp), dtype=float).ravel() - r0) / h
        elif can_minus:
            xm = x0.copy(); xm[j] -= h
            J[:, j] = (r0 - np.asarray(w_res(xm), dtype=float).ravel()) / h
        else:
            J[:, j] = 0.0
    return J


def _covariance_se(J):
    """Linear Gauss-Newton standard errors sqrt(diag((J^T J)^-1)) via column-equilibrated SVD; returns inf for nullspace/rank-deficient directions."""
    J = np.asarray(J, dtype=float)
    n = J.shape[1] if J.ndim == 2 else 0
    if n == 0 or J.shape[0] == 0 or not np.all(np.isfinite(J)):
        return np.full(n, float('inf'), dtype=float)
    col_max = np.max(np.abs(J), axis=0)
    nz = col_max > 0.0
    se = np.full(n, float('inf'), dtype=float)
    if not np.any(nz):
        return se
    J_scaled = J[:, nz] / col_max[nz]
    s_norms = np.linalg.norm(J_scaled, axis=0)
    col_norms_nz = col_max[nz] * s_norms
    J_eq = J_scaled / s_norms
    _, s, Vt = np.linalg.svd(J_eq, full_matrices=False)
    if s.size == 0 or s[0] <= 0.0:
        return se
    s_tol = max(J_eq.shape) * np.finfo(float).eps * float(s[0])
    active = s > s_tol
    if not np.any(active):
        return se
    Va = Vt[active, :]
    sa = s[active]
    row_norm2 = np.sum(Va ** 2, axis=0)
    nz_idx = np.flatnonzero(nz)
    for k, i in enumerate(nz_idx):
        if 1.0 - float(row_norm2[k]) <= 1e-8:
            se[i] = math.sqrt(float(np.sum((Va[:, k] / sa) ** 2))) / float(col_norms_nz[k])
    return se


def format_profile_ci_table(ci, delta_chi2=DELTA_CHI2_95_1DOF):
    """Format a side-by-side comparison table of linearized covariance CI (J^T J) vs Profile chi2 CI."""
    lines = [
        f'# Confidence intervals (delta_chi2={float(delta_chi2):.3f}, 1 dof): Linear Cov CI (J^T J) vs Profile chi2 CI',
        f'{"Param":10s} {"Value":>12s} {"Cov CI (J^T J)":>27s} {"Profile chi2 CI":>27s} {"Asym":>7s} {"Status":22s} {"Evals":>5s}',
    ]
    def _fmt_side(v, status, is_hi):
        if v is not None:
            return f'{v:.5g}'
        if status == 'at_bound':
            return 'AT_BND'
        if status == 'hit_bound':
            return 'HIT_BND'
        if status == 'domain_error':
            return 'DOM_ERR'
        return '+inf' if is_hi else '-inf'
    for name, r in ci.items():
        cov_lo, cov_hi = r.get('cov_lo', float('-inf')), r.get('cov_hi', float('inf'))
        cov_s = f'[{cov_lo:.5g}, {cov_hi:.5g}]' if (math.isfinite(cov_lo) and math.isfinite(cov_hi)) else '[unidentifiable]'
        lo_st, hi_st = r.get('lo_status', 'crossed' if r['lo'] is not None else 'hit_bound'), r.get('hi_status', 'crossed' if r['hi'] is not None else 'hit_bound')
        prof_s = f'[{_fmt_side(r["lo"], lo_st, False)}, {_fmt_side(r["hi"], hi_st, True)}]'
        asym = r.get('asymmetry')
        asym_s = f'{asym:.2f}' if (asym is not None and math.isfinite(asym)) else '-'
        status_s = f'{lo_st}/{hi_st}'
        evals_s = str(r.get('n_evals', '-'))
        lines.append(f'{name:10s} {r["value"]:12.5g} {cov_s:>27s} {prof_s:>27s} {asym_s:>7s} {status_s:22s} {evals_s:>5s}')
    return '\n'.join(lines)


def profile_chi2_ci(res_fn, x_opt, bounds=None, names=None, sigma=None, delta_chi2=DELTA_CHI2_95_1DOF, max_factor=10.0, n_steps=16, tol=1e-3):
    """Profile chi-squared 95% (1-dof) confidence intervals with explicit boundary, asymmetry, and covariance diagnostics.

    For each parameter i, fixes x[i] while re-optimizing all remaining free parameters (true profile likelihood) using
    covariance-scaled adaptive probing, Gauss-Newton tangent / secant warm-starting, and safeguarded sqrt-chi2 secant-bisection.
    Explicitly classifies each side as `crossed`, `at_bound` (boundary-hitting MLE), `hit_bound` (box-truncated profile),
    `unbounded` (flat/unidentifiable up to max_factor), or `domain_error` (non-finite residual wall reached before crossing),
    and reports linearized covariance CI (`cov_se`, `cov_lo`, `cov_hi`) from the SVD of J at the minimum for direct comparison.
    The profile starts at the minimum of this chi2, searched from x_opt: `value` is that minimum. ValueError if a profile step still finds a lower chi2.
    delta_chi2 has its 95 % meaning only for residuals in units of their standard deviation: pass `sigma`, or a res_fn that is already divided by it."""
    if isinstance(delta_chi2, bool):
        raise ValueError('delta_chi2 must not be a bool')
    dchi2 = float(delta_chi2)
    if not math.isfinite(dchi2) or dchi2 <= 0.0:
        raise ValueError('delta_chi2 must be strictly positive and finite')
    if isinstance(max_factor, bool):
        raise ValueError('max_factor must not be a bool')
    max_factor = float(max_factor)
    if not math.isfinite(max_factor) or max_factor <= 0.0:
        raise ValueError('max_factor must be strictly positive and finite')
    if isinstance(tol, bool):
        raise ValueError('tol must not be a bool')
    tol = float(tol)
    if not math.isfinite(tol) or tol <= 0.0:
        raise ValueError('tol must be strictly positive and finite')
    if isinstance(n_steps, bool) or not isinstance(n_steps, int) or n_steps < 1:
        raise ValueError('n_steps must be an int >= 1')
    x0 = np.asarray(x_opt, dtype=float).ravel()
    n = len(x0)
    if names is None:
        names = tuple(f'p{i}' for i in range(n))
    elif len(names) != n:
        raise ValueError('names length must match x_opt')
    if bounds is not None:
        lo_b = np.asarray(bounds[0], dtype=float).ravel()
        hi_b = np.asarray(bounds[1], dtype=float).ravel()
        if lo_b.size != n or hi_b.size != n:
            raise ValueError('bounds length must match x_opt')
        if np.any(np.isnan(lo_b)) or np.any(np.isnan(hi_b)):
            raise ValueError('bounds must not contain NaN')
        if np.any(lo_b > hi_b):
            raise ValueError('lower bounds must be <= upper bounds')
    else:
        lo_b = np.full(n, -np.inf)
        hi_b = np.full(n, np.inf)

    x0 = np.clip(x0, lo_b, hi_b).copy()
    r0_raw = np.asarray(res_fn(x0), dtype=float).ravel()
    if sigma is not None:
        sig = np.asarray(sigma, dtype=float)
        if sig.ndim > 1 or (sig.ndim == 1 and sig.size not in (1, r0_raw.size)):
            raise ValueError('sigma must be a scalar or a 1D array of length 1 or matching residuals')
        sig_v = sig.ravel()
        if np.any(sig_v <= 0) or not np.all(np.isfinite(sig_v)):
            raise ValueError('sigma must be strictly positive and finite')
        def w_res(x):
            return np.asarray(res_fn(x), dtype=float).ravel() / sig_v
        r0 = r0_raw / sig_v
    else:
        def w_res(x):
            return np.asarray(res_fn(x), dtype=float).ravel()
        r0 = r0_raw
    if not np.all(np.isfinite(r0)):
        raise ValueError('non-finite residuals at profile start')
    chi2_0 = float(np.sum(r0 ** 2))
    unpinned = lo_b < hi_b

    # x_opt may be the minimum of another objective (relative error, soft_l1): move to the minimum of this chi2 first.
    # Skip TRF least_squares when chi2_0 is already exact zero to avoid scipy zero-norm RuntimeWarnings.
    if chi2_0 > 1e-24 and np.any(unpinned):
        if np.all(unpinned):
            best = least_squares(w_res, x0, bounds=(lo_b, hi_b), x_scale='jac', ftol=1e-10, xtol=1e-10, gtol=1e-10)
            if 2.0 * float(best.cost) < chi2_0:
                x0, chi2_0 = best.x.copy(), 2.0 * float(best.cost)
                J0 = best.jac
            else:
                J0 = _numeric_jac(w_res, x0, lo_b, hi_b)
        else:
            def _opt_res(xf):
                xp = x0.copy(); xp[unpinned] = xf
                return w_res(xp)
            best = least_squares(_opt_res, x0[unpinned], bounds=(lo_b[unpinned], hi_b[unpinned]), x_scale='jac', ftol=1e-10, xtol=1e-10, gtol=1e-10)
            if 2.0 * float(best.cost) < chi2_0:
                x0[unpinned] = best.x
                chi2_0 = 2.0 * float(best.cost)
            J0 = _numeric_jac(w_res, x0, lo_b, hi_b)
    else:
        J0 = _numeric_jac(w_res, x0, lo_b, hi_b)

    cov_se = _covariance_se(J0)
    z_crit = math.sqrt(dchi2)
    target = chi2_0 + dchi2
    sub_max_nfev = max(80, 25 * max(1, n - 1))

    def _checked(c):
        if math.isfinite(c) and c < chi2_0 - 0.01 * dchi2:
            raise ValueError(f'profile start is not the minimum: a profile step found chi2 {c:.6g} below chi2 {chi2_0:.6g} at the start; no interval is given, start from a better fit')
        return c

    def _eval_profile(idx, val, warm_free, pred_free=None):
        mask = unpinned.copy()
        mask[idx] = False
        if not np.any(mask):
            xp = x0.copy(); xp[idx] = val
            r = w_res(xp)
            c = float(np.sum(r ** 2)) if np.all(np.isfinite(r)) else float('nan')
            return _checked(c), warm_free
        sub_lo = lo_b[mask]
        sub_hi = hi_b[mask]
        init = np.clip(warm_free, sub_lo, sub_hi)
        xp_i = x0.copy(); xp_i[idx] = val; xp_i[mask] = init
        ri = w_res(xp_i)
        ci_ = float(np.sum(ri ** 2)) if np.all(np.isfinite(ri)) else float('nan')
        if pred_free is not None:
            cand = np.clip(pred_free, sub_lo, sub_hi)
            xp_c = x0.copy(); xp_c[idx] = val; xp_c[mask] = cand
            rc = w_res(xp_c)
            cc_ = float(np.sum(rc ** 2)) if np.all(np.isfinite(rc)) else float('nan')
            if math.isfinite(cc_) and ((not math.isfinite(ci_)) or cc_ < ci_):
                init, ci_ = cand, cc_
        if not math.isfinite(ci_):
            return float('nan'), warm_free

        def sub_res(xf):
            xp = x0.copy()
            xp[idx] = val
            xp[mask] = xf
            return w_res(xp)

        try:
            sol = least_squares(
                sub_res,
                init,
                bounds=(sub_lo, sub_hi),
                x_scale='jac',
                max_nfev=sub_max_nfev,
            )
        except ValueError:
            return float('nan'), warm_free
        c = float(np.sum(sol.fun ** 2)) if np.all(np.isfinite(sol.fun)) else float('nan')
        return _checked(c), sol.x

    def _search_side(idx, direction):
        xi = float(x0[idx])
        bnd = float(hi_b[idx] if direction > 0 else lo_b[idx])
        se_i = float(cov_se[idx])
        if math.isfinite(bnd):
            if math.isfinite(lo_b[idx]) and math.isfinite(hi_b[idx]):
                width = float(hi_b[idx] - lo_b[idx])
                bnd_tol = min(1e-9 * width, 0.25 * width) + 1e-12 * abs(bnd) if width > 0.0 else 0.0
            else:
                bnd_tol = 1e-9 * max(abs(bnd), abs(xi), 1e-30)
            if (direction > 0 and bnd - xi <= bnd_tol) or (direction < 0 and xi - bnd <= bnd_tol):
                return None, True, 'at_bound', 0
            limit = bnd
            limit_status = 'hit_bound'
        else:
            span = abs(xi) if abs(xi) > 0.0 else 1.0
            if math.isfinite(se_i) and se_i > 0.0:
                span = max(span, se_i) if abs(xi) > 0.0 else max(se_i, 1.0)
            limit = xi + direction * span * max_factor
            limit_status = 'unbounded'

        dist = abs(limit - xi)
        if dist == 0.0:
            return None, True, limit_status, 0

        steps = max(2, int(n_steps))
        if math.isfinite(se_i) and se_i > 0.0:
            h0 = min(0.5 * z_crit * se_i, dist)
            h0 = max(h0, 1e-12 * max(abs(xi), dist, 1e-30))
            if h0 >= dist:
                grid = np.array([limit], dtype=float)
            else:
                ratio = max(2.0, (dist / h0) ** (1.0 / max(1, steps - 1)))
                pts = []
                h = h0
                while h < dist * (1.0 - 1e-9) and len(pts) < steps - 1:
                    pts.append(xi + direction * h)
                    h *= ratio
                pts.append(limit)
                grid = np.array(pts, dtype=float)
        else:
            fracs = np.geomspace(1e-3, 1.0, steps)
            grid = xi + (limit - xi) * fracs

        mask = unpinned.copy()
        mask[idx] = False
        has_free = bool(np.any(mask))
        warm = x0[mask].copy()
        tangent = None
        if has_free and np.all(np.isfinite(J0)):
            try:
                tangent = np.linalg.lstsq(J0[:, mask], -J0[:, idx], rcond=1e-10)[0]
            except np.linalg.LinAlgError:
                tangent = None

        prev_v, prev_c, prev_warm = xi, chi2_0, warm
        prev2_v, prev2_warm = None, None
        n_evals = 0

        for v in grid:
            v = float(v)
            pred = None
            if has_free:
                if prev2_v is not None and abs(prev_v - prev2_v) > 0.0:
                    pred = prev_warm + ((v - prev_v) / (prev_v - prev2_v)) * (prev_warm - prev2_warm)
                elif tangent is not None:
                    pred = prev_warm + (v - prev_v) * tangent
            c, w_new = _eval_profile(idx, v, prev_warm, pred_free=pred)
            n_evals += 1
            if (not math.isfinite(c)) or c >= target:
                # Bracketed: chi2(a) < target <= chi2(b) (or b is a non-finite domain wall)
                a, ca, wa = prev_v, prev_c, prev_warm
                b, cb, wb = v, c, (w_new if math.isfinite(c) else None)
                bracket_span = abs(b - a)
                nonfinite_iters = 0
                iter_idx = 0
                while iter_idx < 40:
                    if not math.isfinite(cb):
                        if nonfinite_iters >= 8:
                            break
                        x_tol = tol * max(bracket_span, 1e-300) if a == xi else tol * max(abs(b - xi), 1e-300)
                    else:
                        x_tol = tol * max(abs(b - xi), 1e-300)
                    need_x = abs(b - a) > x_tol
                    need_c = (
                        math.isfinite(cb)
                        and min(abs(ca - target), abs(cb - target)) > tol * dchi2
                        and abs(b - a) > 1e-14 * max(abs(a), abs(b), 1e-300)
                    )
                    if not (need_x or need_c):
                        break
                    use_secant = (iter_idx % 3 != 2) and math.isfinite(cb) and cb > ca
                    if use_secant:
                        ga = math.sqrt(max(ca - chi2_0, 0.0))
                        gb = math.sqrt(max(cb - chi2_0, 0.0))
                        if gb > ga + 1e-15:
                            frac = (z_crit - ga) / (gb - ga)
                            frac = min(max(frac, 0.1), 0.9)
                            m = a + frac * (b - a)
                        else:
                            m = 0.5 * (a + b)
                    else:
                        m = 0.5 * (a + b)
                    if m in (a, b):
                        break
                    pred_m = None
                    if has_free and wb is not None and abs(b - a) > 0.0:
                        pred_m = wa + ((m - a) / (b - a)) * (wb - wa)
                    cm, wm = _eval_profile(idx, m, wa, pred_free=pred_m)
                    n_evals += 1
                    iter_idx += 1
                    if not math.isfinite(cm):
                        b, cb, wb = m, cm, None
                        nonfinite_iters += 1
                    elif cm >= target:
                        b, cb, wb = m, cm, wm
                    else:
                        a, ca, wa = m, cm, wm
                    if math.isfinite(cm) and abs(cm - target) <= tol * dchi2 and abs(b - a) <= 5.0 * tol * max(abs(b - xi), 1e-300):
                        if math.isfinite(cb):
                            ga = math.sqrt(max(ca - chi2_0, 0.0))
                            gb = math.sqrt(max(cb - chi2_0, 0.0))
                            if gb > ga + 1e-15 and ga <= z_crit <= gb:
                                frac = (z_crit - ga) / (gb - ga)
                                return a + frac * (b - a), False, 'crossed', n_evals
                        return m, False, 'crossed', n_evals
                if not math.isfinite(cb):
                    return None, True, 'domain_error', n_evals
                ga = math.sqrt(max(ca - chi2_0, 0.0))
                gb = math.sqrt(max(cb - chi2_0, 0.0))
                if gb > ga + 1e-15 and ga <= z_crit <= gb:
                    frac = (z_crit - ga) / (gb - ga)
                    return a + frac * (b - a), False, 'crossed', n_evals
                return 0.5 * (a + b), False, 'crossed', n_evals
            prev2_v, prev2_warm = prev_v, prev_warm
            prev_v, prev_c, prev_warm = v, c, w_new
        return None, True, limit_status, n_evals

    out = {}
    for i in range(n):
        lo_ci, hit_lo, lo_st, evals_lo = _search_side(i, -1)
        hi_ci, hit_hi, hi_st, evals_hi = _search_side(i, +1)
        ident = (not hit_lo) and (not hit_hi) and (lo_ci is not None) and (hi_ci is not None)
        val = float(x0[i])
        denom = abs(val) if abs(val) > 0.0 else 1e-12
        se_i = float(cov_se[i])
        at_lo = (lo_st == 'at_bound')
        at_hi = (hi_st == 'at_bound')
        asym = None
        if ident and (val - lo_ci) > 0.0:
            asym = float((hi_ci - val) / (val - lo_ci))
        out[names[i]] = {
            'value': val,
            'lo': lo_ci,
            'hi': hi_ci,
            'identifiable': ident,
            'hit_lo_bound': hit_lo,
            'hit_hi_bound': hit_hi,
            'lo_status': lo_st,
            'hi_status': hi_st,
            'at_lo_bound': at_lo,
            'at_hi_bound': at_hi,
            'at_bound': at_lo or at_hi,
            'one_sided': (lo_st == 'crossed') != (hi_st == 'crossed'),
            'asymmetry': asym,
            'cov_se': se_i,
            'cov_lo': val - z_crit * se_i if math.isfinite(se_i) else float('-inf'),
            'cov_hi': val + z_crit * se_i if math.isfinite(se_i) else float('inf'),
            'rel_width': float((hi_ci - lo_ci) / denom) if ident else float('inf'),
            'n_evals': evals_lo + evals_hi,
        }
    return out

def fit_triode(vg, va, ia_meas, small=None, loss='linear', f_scale=None, check_profile=False, sigma=None):
    """Plate lines only: relative error of Ia. With `small` = rows (va, ia, gm, mu) of a Gm/mu graph: plate lines, gm and mu together, each divided by the
    spread of 12AX7 datasheet data (Ia 3.3 % + 25 uA, GE vs RCA lines; gm 4 %, mu 5 %) and by its number of points. Plate lines alone leave gm free: on the
    GE 12AX7 family (50-250 V, 0.1-2 mA) they give gm +20 % at 0.2 mA and -18 % at 1.5 mA (100 V)."""
    if check_profile and sigma is None:
        raise ValueError('check_profile needs sigma (standard deviation of ia_meas in A, one value or one per point): without it the chi2 limit 3.841 means nothing')
    if small is not None and sigma is not None:
        raise ValueError('small and sigma cannot be used together: sigma is for ia_meas only, so the profile would leave out the gm and mu rows of small')
    if f_scale is None:
        f_scale = 0.1 if small is None else 2.0
    if small is None:
        def res(p): return (koren_ia(p, vg, va) - ia_meas) / np.maximum(ia_meas, 1e-5)
        starts = [[90.0, 1.4, 1000.0, 600.0, 300.0]]
    else:
        sva, sia, sgm, smu = small.T
        w = (0.033 ** 2 + (2.5e-5 / ia_meas) ** 2) ** -0.5 / math.sqrt(len(ia_meas)); n = math.sqrt(len(sia))
        def res(p):
            gm, mu = _koren_small_signal(p, sva, sia)
            return np.concatenate([(koren_ia(p, vg, va) / ia_meas - 1.0) * w, (gm / sgm - 1.0) / 0.04 / n, (mu / smu - 1.0) / 0.05 / n])
        starts = [[100.0, ex, 1000.0, 500.0, kvb] for ex in (1.1, 1.4) for kvb in (300.0, 5000.0, 20000.0)]
    r = min(
        (
            least_squares(
                res,
                x0,
                bounds=(TRIODE_LO, TRIODE_HI),
                x_scale=[10.0, 0.2, 300.0, 300.0, 1000.0] if small is not None else 1.0,
                loss=loss,
                f_scale=f_scale,
            )
            for x0 in starts
        ),
        key=lambda q: q.cost,
    )
    mu, ex, kg1, kp, kvb = r.x
    rel = np.max(np.abs(koren_ia(r.x, vg, va) - ia_meas) / np.maximum(ia_meas, 1e-9)) * 100.0
    out = dict(MU=mu, EX=ex, KG1=kg1, KP=kp, KVB=kvb, max_rel_pct=rel)
    out['at_bound'] = [k for k, x, lo, hi in zip(('MU', 'EX', 'KG1', 'KP', 'KVB'), r.x, TRIODE_LO, TRIODE_HI) if min(x / lo - 1.0, 1.0 - x / hi) < 1e-3]
    if small is not None:
        gm, m_ = _koren_small_signal(r.x, *small.T[:2]); out['gm_err'], out['mu_err'] = (gm / small[:, 2] - 1.0) * 100.0, (m_ / small[:, 3] - 1.0) * 100.0
    if check_profile:
        ci = profile_chi2_ci(
            lambda p: koren_ia(p, vg, va) - ia_meas,
            r.x,
            bounds=(TRIODE_LO, TRIODE_HI),
            names=('MU', 'EX', 'KG1', 'KP', 'KVB'),
            sigma=sigma,
        )
        out['profile_ci'] = ci
        out['unidentifiable'] = [k for k, v in ci.items() if not v['identifiable']]
    return out


SECTION_LO, SECTION_HI = [2.0, 1.0, 10.0, 5.0, 1.0], [200.0, 3.0, 1e7, 5000.0, 60000.0]      # wider than one tube: a section is a part of a grid, not a tube


def fit_triode_sections(vg, va, ia_meas, n=2):
    """A remote-cutoff (vari-mu) grid is wound with uneven pitch: the tube is n Koren triodes in parallel, each a plain TRIODE card.
    First the squared relative error, then its fourth power, which brings the largest error down."""
    lo, hi = np.log(np.tile(SECTION_LO, n)), np.log(np.tile(SECTION_HI, n)); im = np.maximum(ia_meas, 1e-5)
    def err(q): return sum(koren_ia(p, vg, va) for p in np.exp(q).reshape(n, 5)) / im - ia_meas / im
    best = None
    for mus in ((40.0, 10.0, 20.0), (25.0, 6.0, 12.0), (60.0, 20.0, 35.0), (90.0, 45.0, 20.0)):
        for ex in (1.2, 1.6):
            x0 = np.log([v for i, m in enumerate(mus[:n]) for v in (m, ex + 0.4 * i, 300.0 * 20.0 ** i, 130.0 / (1 + i), 300.0)])
            q = least_squares(err, np.clip(x0, lo + 1e-6, hi - 1e-6), bounds=(lo, hi), max_nfev=200)
            if best is None or q.cost < best.cost: best = q
    s = max(float(np.sqrt(np.mean(best.fun ** 2))), 1e-9)
    best = least_squares(lambda q: (err(q) / s) ** 2, best.x, bounds=(lo, hi), max_nfev=300)
    p = np.exp(best.x).reshape(n, 5); p = p[np.argsort([-koren_ia(x, vg, va).sum() for x in p])]
    return p, float(np.max(np.abs(err(best.x)))) * 100.0


OPTO_IREF = 0.01


def opto_r(i_led, r_dark, r_on, r_min, gamma):
    """Cell resistance at a settled LED current (same law as dk_engine.py and gmk/spice.py)."""
    x = (np.maximum(i_led, 0.0) / OPTO_IREF) ** gamma
    return 1.0 / (1.0 / r_dark + x / (r_on + r_min * x))


ZSEC_LO, ZSEC_HI = [1e-13, .5], [7.0, 200.0]      # IBV NBV


def fit_zener_sections(d, temp_c=27.0):
    """Soft (tunnel) and steep (avalanche) breakdown at once: two zener cards in parallel. A = forward diode + steep part, B = soft part alone (its forward current is nil).
    -> ([(IS, N, RS, BV, IBV, NBV)] * 2, worst error %, notes)"""
    import dk_engine as _dk
    _check_temp(temp_c)
    rev, fwd = d[d[:, 0] < 0], d[d[:, 0] > 0]; notes = []
    if len(rev) < 6: sys.exit(f'FAIL zener --sections 2: {len(rev)} reverse points (v_v < 0), at least 6 are needed')
    if len(fwd) >= 3 and fwd[:, 0].max() >= .3: body, mx, _ = fit_device('diode', fwd, 'N', temp_c); q = {k: float(v) for k, v in re.findall(r'(IS|N|RS)=(\S+?)[ )]', body)}
    else: q, mx = dict(IS=1e-14, N=1.0, RS=0.0), 0.0; notes.append('* WARN no forward points: IS and N are generic values, the forward drop is not fitted')
    v, i = -rev[:, 0], np.abs(rev[:, 1]); bv = float(v[np.argmin(np.abs(np.log(i / 5e-3)))]); vt = _dk.VT * (temp_c + 273.15) / 300.15; x = v - bv; xa = x - i * q['RS']
    def cur(p): return np.exp(p[0] + xa / (np.exp(p[1]) * vt)) + np.exp(p[2] + x / (np.exp(p[3]) * vt))
    l0 = math.log(5e-3); lo, hi = [math.log(x) for _ in range(2) for x in ZSEC_LO], [math.log(x) for _ in range(2) for x in ZSEC_HI]
    best = min((least_squares(lambda p: cur(p) / i - 1.0, [l0, math.log(a), l0 - k, math.log(b)], bounds=(lo, hi)) for a in (2.0, 5.0) for b in (10.0, 25.0) for k in (1.0, 3.0)), key=lambda r_: r_.cost)
    s = max(float(np.sqrt(np.mean(best.fun ** 2))), 1e-9); best = least_squares(lambda p: ((cur(p) / i - 1.0) / s) ** 2, best.x, bounds=(lo, hi), max_nfev=300); p = best.x      # brings the largest error down
    mr = float(np.max(np.abs(cur(p) / i - 1.0))) * 100.0
    if not (math.isfinite(mx) and math.isfinite(mr)): sys.exit('FAIL zener --sections 2: the error of the fit is not a number')      # max(0.0, nan) is 0.0
    return [(q['IS'], q['N'], q['RS'], bv, math.exp(p[0]), math.exp(p[1])), (1e-20, 1.0, 0.0, bv, math.exp(p[2]), math.exp(p[3]))], max(mx, mr), notes


def fit_opto(ri, off=None, on=None):
    """ri = rows (LED A, ohm), LED 0 A = dark; off / on = rows (LED A, s after the LED goes off / on, ohm). -> (card values, worst R(I) error %, notes).
    The cell remembers: one time constant when it follows the curves within 10 %, else a fast and a slow part (TAU_*2, W2)."""
    notes = []; dark = ri[ri[:, 0] == 0, 1]; lit = ri[ri[:, 0] > 0]; c = dict(I_REF=OPTO_IREF)
    if not len(lit): sys.exit('FAIL opto: no row with LED current > 0')
    n_i = len(np.unique(lit[:, 0])); full = n_i >= 4 and np.ptp(np.log(lit[:, 0])) > 1.5; top = float(lit[:, 1].max())
    if len(dark): r_dark = float(np.exp(np.mean(np.log(dark))))
    else: r_dark = max(1e6, 100.0 * top); notes.append(f'* WARN no dark row (i_a = 0): R_DARK={r_dark:g} is a placeholder, read it from the sheet')
    i_ = lit[np.argmax(lit[:, 0])]
    if not i_[1] < r_dark * (1 - 1e-9): sys.exit(f'FAIL opto: {i_[1]:g} ohm at {i_[0] * 1e3:g} mA is not below the dark resistance {r_dark:g} ohm: light lowers the resistance of the cell, check the columns')
    if full:
        def law(q): return opto_r(lit[:, 0], r_dark, *np.exp(q[:2]), q[2])
        q = min((least_squares(lambda q: np.log(law(q) / lit[:, 1]), [math.log(a), math.log(b), g], bounds=([-3, -9, .3], [16, 14, 4])) for a in (300.0, 3e3, 3e4) for b in (1.0, 200.0) for g in (.9, 1.4)), key=lambda q: q.cost)
        r_on, r_min, gamma = math.exp(q.x[0]), math.exp(q.x[1]), float(q.x[2])
    else:                                                       # a table of one to three points: the slope cannot be read from it
        gamma, r_min = 1.0, 0.0; r_on = (i_[0] / OPTO_IREF) / (1.0 / i_[1] - 1.0 / r_dark)
        notes.append(f'* WARN {n_i} LED current(s) only: GAMMA=1 and R_MIN=0 are assumed, R(I) is right at {i_[0] * 1e3:g} mA and a guess elsewhere')
    err = float(np.max(np.abs(lit[:, 1] / opto_r(lit[:, 0], r_dark, r_on, r_min, gamma) - 1.0))) * 100.0
    c.update(R_DARK=r_dark, R_ON=r_on, GAMMA=gamma, R_MIN=r_min)
    sides = [(k, d) for k, d in (('R', off), ('A', on)) if d is not None]
    if not sides: notes.append('* WARN no --off / --on table: TAU_A and TAU_R are generic values'); return c, err, notes
    def cell(d, falling, a, b, w):
        u = (1.0 - w) * np.exp(-d[:, 1] / a) + w * np.exp(-d[:, 1] / b)
        return opto_r(d[:, 0] * (u if falling else 1.0 - u), r_dark, r_on, r_min, gamma)
    def solve(two):
        def par(q): v = np.exp(q[:2 * len(sides)] if two else np.repeat(q, 2)); return v, (float(q[-1]) if two else 0.0)
        def res(q):
            v, w = par(q); return np.concatenate([np.log(cell(d, k == 'R', v[2 * i], v[2 * i] + v[2 * i + 1] if two else v[2 * i], w) / d[:, 2]) / math.sqrt(len(d)) for i, (k, d) in enumerate(sides)])
        t0 = [math.log(max(float(np.median(d[:, 1])) / 2, 1e-5)) for _, d in sides]; best = None
        starts = [[x for t in t0 for x in (t + s, t + s + g)] + [w] for s in (-1.0, 0.0) for g in (1.0, 2.5) for w in (.05, .3)] if two else [[t + s for t in t0] for s in (-1.5, 0.0, 1.5)]
        n = len(starts[0]) - two; lo, hi = [math.log(1e-6)] * n + [0.0] * two, [math.log(100.0)] * n + [.95] * two
        for x0 in starts:
            q = least_squares(res, x0, bounds=(lo, hi), max_nfev=200)
            if best is None or q.cost < best.cost: best = q
        v, w = par(best.x); return v, w, best.cost
    v, w, cost = solve(False); rms = math.sqrt(2 * cost / len(sides)); names = []
    if rms > .10 and min(len(d) for _, d in sides) >= 8:
        v2, w2, cost2 = solve(True)
        if cost2 < .5 * cost and w2 > 0: v, w, cost = v2, w2, cost2
    for i, (k, _) in enumerate(sides): c['TAU_' + k] = float(v[2 * i])
    if w > 0:
        for i, (k, _) in enumerate(sides): c[f'TAU_{k}2'] = float(v[2 * i] + v[2 * i + 1])
        c['W2'] = w
    for k in ('A', 'R'):
        if 'TAU_' + k not in c:
            names.append('TAU_' + k)
            if w > 0: o = 'R' if k == 'A' else 'A'; c['TAU_' + k], c[f'TAU_{k}2'] = c['TAU_' + o], c[f'TAU_{o}2']
    if names: notes.append(f'* WARN no table for {names[0]}: ' + ('set to the other side' if w > 0 else 'generic value'))
    rms = (math.exp(math.sqrt(2 * cost / len(sides))) - 1) * 100
    notes.append(f'* {"WARN " if rms > 25 else ""}time curves: rms error {rms:.0f} % of R over {sum(len(d) for _, d in sides)} points, {"two" if w > 0 else "one"} time constant(s) each way')
    return c, err, notes


def say_bound(names, ps, lo, hi, keys):
    hit = [f'{n} {k}={x:.4g}' for n, p in zip(names, ps) for k, x, a, b in zip(keys, p, lo, hi) if min(x / a - 1.0, 1.0 - x / b) < 1e-3]
    if hit: print(f'* WARN parameter at bound: {", ".join(hit)} (the data do not determine it, or the law does not fit)')


DEFAULT_MAX_ERR = 10.0     # = the VERIFIED bar of core.curve_evidence_err (max and median <= 10 %)

def _build_verify_deck(td, kind, model_card, model_name, data, pol):
    """Build (hdr_lines, ctrl_lines, eval_meta, exp_cols) for batched wrdata verification."""
    ctrl_lines = ['set numdgt=9', 'set wr_singlescale', 'set appendwrite']
    eval_meta = []
    if kind in ('diode', 'zener'):
        if kind == 'zener':
            hdr_lines = [l for i, n in enumerate(model_name.split('+'), 1) for l in _zener_verify_lines(n, model_card, td, str(i))[0]] + ['V1 a 0 0']      # A+B: in parallel
        else:
            hdr_lines = [model_card, 'V1 a 0 0', f'D1 a 0 {model_name}']
        for row in data:
            vv, im = row[0], row[1]
            ctrl_lines += [f'alter V1 = {vv:g}', 'op', 'wrdata ver_out.txt i(V1)', 'destroy all']
            eval_meta.append((f'V={vv:g}V', im, None))
        return hdr_lines, ctrl_lines, eval_meta, 1
    if kind == 'bjt':
        hdr_lines = [model_card, 'VB b 0 0', 'VC c 0 0', f'Q1 c b 0 {model_name}']
        for row in data:
            vbe, vce, icm = row[0], row[1], row[2]
            ibm = row[3] if len(row) >= 4 else None
            if pol.upper() == 'P' and vce > 0:
                vbe, vce, icm = -abs(vbe), -abs(vce), -abs(icm)
                if ibm is not None:
                    ibm = -abs(ibm)
            ctrl_lines += [f'alter VB = {vbe:g}', f'alter VC = {vce:g}', 'op', 'wrdata ver_out.txt i(VC) i(VB)', 'destroy all']
            eval_meta.append((f'Vbe={vbe:g},Vce={vce:g}', icm, ibm))
        return hdr_lines, ctrl_lines, eval_meta, 2
    if kind == 'jfet':
        hdr_lines = [model_card, 'VG g 0 0', 'VD d 0 0', f'J1 d g 0 {model_name}']
        for row in data:
            vgs, vds, idm = row[0], row[1], row[2]
            if pol.upper() == 'P' and vds > 0:
                vgs, vds, idm = abs(vgs), -abs(vds), -abs(idm)
            ctrl_lines += [f'alter VG = {vgs:g}', f'alter VD = {vds:g}', 'op', 'wrdata ver_out.txt i(VD)', 'destroy all']
            eval_meta.append((f'Vgs={vgs:g},Vds={vds:g}', idm, None))
        return hdr_lines, ctrl_lines, eval_meta, 1
    if kind == 'vca':
        import dk_engine as _dk
        from gmk.spice import _vca_gain_expr
        _, vp = _load_model_card(td, model_card, model_name, _dk.VCA_DEF)
        alpha = math.log(10.0) / (20.0 * vp['EC_MV'])
        gain_e = _vca_gain_expr(alpha, 'ec', '0')
        if vp['I_MAX'] > 0:
            b_expr = f'{vp["I_MAX"]:g}*tanh(-(V(in,0)/{vp["R_IN"]:g})*{gain_e}/{vp["I_MAX"]:g})'
        else:
            b_expr = f'-(V(in,0)/{vp["R_IN"]:g})*{gain_e}'
        hdr_lines = ['VIN in 0 0', 'VEC ec 0 0', 'VOUT out 0 0', f'R1_IN in 0 {vp["R_IN"]:g}', f'B1_OUT out 0 I={{{b_expr}}}']
        for row in data:
            vin, ec, im = row[0], row[1], row[2]
            ctrl_lines += [f'alter VIN = {vin:g}', f'alter VEC = {ec:g}', 'op', 'wrdata ver_out.txt i(VOUT)', 'destroy all']
            eval_meta.append((f'Vin={vin:g},Ec={ec:g}', im, None))
        return hdr_lines, ctrl_lines, eval_meta, 1
    if kind == 'opto':                      # settled cell with 1 V across it: the current is 1/R
        import dk_engine as _dk
        _, op = _load_model_card(td, model_card, model_name, _dk.OPTO_DEF); x_ = f'pwr(max(V(i,0),0)/{op["I_REF"]:g},{op["GAMMA"]:g})'
        hdr_lines = ['VI i 0 0', 'VC c 0 1', f'B1 c 0 I={{V(c,0)*(1/{op["R_DARK"]:g}+{x_}/({op["R_ON"]:g}+{op["R_MIN"]:g}*{x_}))}}']
        for row in data:
            ctrl_lines += [f'alter VI = {row[0]:g}', 'op', 'wrdata ver_out.txt i(VC)', 'destroy all']
            eval_meta.append((f'LED={row[0] * 1e3:g}mA 1/R', 1.0 / row[1], None))
        return hdr_lines, ctrl_lines, eval_meta, 1
    if kind == 'ota':
        import dk_engine as _dk
        _, op = _load_model_card(td, model_card, model_name, _dk.OTA_DEF)
        vt_a = op['N_ABC'] * _dk.VT
        hdr_lines = [
            'VIP ip 0 0', 'VABC iabc 0 0', 'VOUT out 0 0',
            f'B1_ABC iabc 0 I={{ {op["IS_ABC"]:g}*(exp(min(V(iabc,0)/{vt_a:.12g},200))-1) }}',
            f'B1_OUT out 0 I={{ -({op["IS_ABC"]:g}*(exp(min(V(iabc,0)/{vt_a:.12g},200))-1))*tanh(V(ip,0)/{2 * op["VT_OTA"]:.12g}) }}',
        ]
        for row in data:
            vid, vabc, im = row[0], row[1], row[2]
            ctrl_lines += [f'alter VIP = {vid:g}', f'alter VABC = {vabc:g}', 'op', 'wrdata ver_out.txt i(VOUT)', 'destroy all']
            eval_meta.append((f'Vid={vid:g},Vabc={vabc:g}', im, None))
        return hdr_lines, ctrl_lines, eval_meta, 1
    if kind == 'opamp':
        import dk_engine as _dk
        _, op = _load_model_card(td, model_card, model_name, _dk.OPAMP_DEF)
        a0, gbw, vhr, sr = op['A0'], op['GBW'], op['VHR'], op['SR']
        vsl = sr * a0 / (2.0 * math.pi * gbw)
        for row in data:
            vsup = row[1]
            if not (math.isfinite(vsup) and vsup > vhr):
                sys.exit(f'FAIL curve-check: opamp Vsup={vsup:g} V must be finite and exceed VHR={vhr:g} V')
        hdr_lines = [
            'VIP ip 0 0',
            'VSUP vsup 0 15',
            f'B1 0 op_i I={{({vsl:g} * tanh({a0:g} * V(ip,0) / {vsl:g}) - ({vsl:g} / ({_dk.AW_OVER:g} * (V(vsup,0) - {vhr:g}))) * (uramp(V(op_i) - {_dk.AW_SPAN:g} * (V(vsup,0) - {vhr:g})) - uramp(-{_dk.AW_SPAN:g} * (V(vsup,0) - {vhr:g}) - V(op_i)))) / {a0:g}}}',
            f'R1_i op_i 0 {a0:g}',
            f'B1_out out 0 V={{(V(vsup,0) - {vhr:g}) * tanh(V(op_i) / (V(vsup,0) - {vhr:g}))}}',
            'R1_out out 0 1e6',
        ]
        for row in data:
            vid, vsup, vout_m = row[0], row[1], row[2]
            ctrl_lines += [f'alter VIP = {vid:g}', f'alter VSUP = {vsup:g}', 'op', 'wrdata ver_out.txt v(out)', 'destroy all']
            eval_meta.append((f'Vid={vid:g},Vsup={vsup:g}', vout_m, None))
        return hdr_lines, ctrl_lines, eval_meta, 1
    import dk_engine as _dk
    def ia_expr(name):
        _, tp = _load_model_card(td, model_card, name, _dk.TRIODE_DEF)
        return f'(V(p,0) > 0) ? (2/{tp["KG1"]:g})*pwr(max((V(p,0)/{tp["KP"]:g})*ln(1+exp(min({tp["KP"]:g}*(1/{tp["MU"]:g}+V(g,0)/sqrt({tp["KVB"]:g}+V(p,0)*V(p,0))),50))),0),{tp["EX"]:g}) : 0'
    hdr_lines = ['VG g 0 0', 'VP p 0 0', *(f'B{i} p 0 I={{{ia_expr(n)}}}' for i, n in enumerate(model_name.split('+'), 1))]      # A+B: sections in parallel
    for row in data:
        vg, va, iam = row[0], row[1], row[2]
        ctrl_lines += [f'alter VG = {vg:g}', f'alter VP = {va:g}', 'op', 'wrdata ver_out.txt i(VP)', 'destroy all']
        eval_meta.append((f'Vg={vg:g},Va={va:g}', iam, None))
    return hdr_lines, ctrl_lines, eval_meta, 1


def verify_with_ngspice(kind, model_card, model_name, data, pol='N', temp_c=27.0, max_err=None, max_cap=None, ia_min=None, step=0.0):
    """Run ngspice at every row of data and print raw comparison table against datasheet CSV."""
    ng = _find_ngspice()
    if not ng:
        print('# NOT RUN: ngspice not installed')
        return
    _to = _gmk_timeout()
    td = tempfile.mkdtemp(prefix='gmk_curve_')
    try:
        rows_out = []
        if kind == 'pentode':
            # Support both .MODEL <NAME> PENTODE (...) (4-pin Koren B-source matching gmk/spice.py)
            # and .SUBCKT <NAME> (4-pin P G2 G1 K or 5-pin P G2 G1 G3 K).
            sub_m = re.search(r'(?im)^\s*\.subckt\s+' + re.escape(model_name) + r'\s+([^\r\n]+)', model_card)
            is_subckt = sub_m is not None
            n_pins = 0
            if is_subckt:
                toks = [t for t in sub_m.group(1).split() if '=' not in t and not t.lower().startswith('params:')]
                n_pins = len(toks)
                if n_pins not in (4, 5):
                    print(f'FAIL curve-check: unsupported pentode .subckt pin count {n_pins} for {model_name} (expected 4 or 5)')
                    return False
                inst_line = f'X1 p g2 g1 g3 0 {model_name}' if n_pins == 5 else f'X1 p g2 g1 0 {model_name}'
                body_lines = [model_card, inst_line]
            else:
                import dk_engine as _dk
                _, pp = _load_model_card(td, model_card, model_name, _dk.PENTODE_DEF)
                b_expr = (
                    f'(V(p,0) > 0 && V(g2,0) > 1e-6) ? '
                    f'(1/{pp["KG1"]:g})*pwr(max((V(g2,0)/{pp["KP"]:g})*ln(1+exp(min({pp["KP"]:g}*(1/{pp["MU"]:g}+V(g1,0)/V(g2,0)),50))),0),{pp["EX"]:g})*atan(V(p,0)/{pp["KVB"]:g}) : 0'
                )
                body_lines = [f'B1 p 0 I={{{b_expr}}}']
                n_pins = 4
            skipped_vg3 = 0
            eval_rows = []
            for row in data:
                if len(row) >= 5:
                    vg1, vg2, vg3, va, iam = row[0], row[1], row[2], row[3], row[4]
                elif len(row) == 4:
                    vg1, vg2, vg3, va, iam = row[0], row[1], 0.0, row[2], row[3]
                else:
                    print(f'FAIL curve-check: pentode CSV row has {len(row)} columns (expected 5: vg1_v, vg2_v, vg3_v, va_v, ia_a)')
                    return False
                if n_pins == 4 and abs(vg3) > 1e-6:
                    skipped_vg3 += 1
                    continue
                eval_rows.append((vg1, vg2, vg3, va, iam))
            if not eval_rows:
                print('FAIL curve-check: no usable pentode rows after filtering Vg3!=0')
                return False
            if skipped_vg3:
                print(f'# note: 4-pin pentode model; skipped {skipped_vg3} rows with Vg3 != 0')
            vg3_src = ['VG3 g3 0 0'] if n_pins == 5 else []
            ctrl_lines = []
            for vg1, vg2, vg3, va, iam in eval_rows:
                ctrl_lines.append(f'alter vg1 = {vg1:g}')
                ctrl_lines.append(f'alter vg2 = {vg2:g}')
                if n_pins == 5:
                    ctrl_lines.append(f'alter vg3 = {vg3:g}')
                ctrl_lines.append(f'alter vp = {va:g}')
                ctrl_lines.append('op')
                ctrl_lines.append('print -i(vp)')
            deck = '\n'.join([
                '* verify pentode (batched)',
                f'.option tnom={temp_c:g}',
                f'.temp {temp_c:g}',
                'VG1 g1 0 0',
                'VG2 g2 0 100',
                *vg3_src,
                'VP p 0 100',
                *body_lines,
                '.control',
                'set wr_vecnames',
                *ctrl_lines,
                '.endc',
                '.end',
                '',
            ])
            cir = os.path.join(td, 'pentode_batch.cir')
            with open(cir, 'w', encoding='utf-8') as fh:
                fh.write(deck)
            r = _run_guarded(ng, cir, deck, td, _to)
            if _ngspice_failed(r):
                return False
            vals = []
            for l in r.stdout.splitlines():
                m_ = re.match(r'\s*-i\(vp\)\s*=\s*(\S+)', l, re.I)      # the line `print -i(vp)` writes, not every line with vp in it
                if m_:
                    try: vals.append(float(m_.group(1)))
                    except ValueError: vals.append(float('nan'))
            if len(vals) != len(eval_rows):                          # as below: the values left cannot be tied to their points
                print(f'# ngspice printed {len(vals)} of {len(eval_rows)} points: {(r.stderr or r.stdout).strip()[-200:]}'); vals = []
            for idx, (vg1, vg2, vg3, va, iam) in enumerate(eval_rows):
                pt_lbl = f'Vg1={vg1:g},Vg2={vg2:g},Va={va:g}' if n_pins == 4 else f'Vg1={vg1:g},Vg2={vg2:g},Vg3={vg3:g},Va={va:g}'
                val = vals[idx] if idx < len(vals) else float('nan')
                rows_out.append(_eval_row(pt_lbl, iam, val))
        else:
            hdr_lines, ctrl_lines, eval_meta, exp_cols = _build_verify_deck(td, kind, model_card, model_name, data, pol)
            deck_lines = [
                '* verify (batched wrdata)',
                f'.option tnom={temp_c:g}',
                f'.temp {temp_c:g}',
                *hdr_lines,
                '.control',
                *ctrl_lines,
                'quit 0',
                '.endc',
                '.end',
                '',
            ]
            try:
                r, mat = _run_wrdata_batch(ng, td, deck_lines, 'ver_out.txt', timeout=_to)
            except subprocess.TimeoutExpired:
                print(f'FAIL timeout after {_to:g}s (ngspice)', file=sys.stderr)
                sys.exit(3)
            if _ngspice_failed(r):
                return False
            if mat.shape != (len(eval_meta), exp_cols):              # a point that does not converge writes no row: the rows left cannot be tied to their points
                print(f'# ngspice wrote {mat.shape[0]} of {len(eval_meta)} points: {(r.stderr or r.stdout).strip()[-200:]}')
                mat = np.full((len(eval_meta), exp_cols), np.nan)
            eval_mat = mat if kind == 'opamp' else -mat
            for (pt_lbl, meas, ibm), i_row in zip(eval_meta, eval_mat):       # i(V) flows into the + terminal: device current = -i(V); opamp reads v(out) directly
                has_hfe = (kind == 'bjt' and ibm is not None and abs(ibm) > 0)
                val, ib_val = float(i_row[0]), float(i_row[-1])
                hfe_info = None
                if has_hfe and not math.isnan(val):
                    hfe_ds = abs(meas / ibm)
                    hfe_sp = abs(val / ib_val) if abs(ib_val) > 1e-18 else float('nan')
                    hfe_re = abs(hfe_sp - hfe_ds) / max(hfe_ds, 1e-12) * 100.0 if not math.isnan(hfe_sp) else float('nan')
                    hfe_info = (hfe_ds, hfe_sp, hfe_re)
                rows_out.append(_eval_row(pt_lbl, meas, val, hfe_info))
        n_all = len(rows_out)
        if any(math.isnan(r[2]) for r in rows_out):                  # before any point is dropped: a point without a value is never "too small to matter"
            print(f'FAIL curve-check: ngspice returned no value at {sum(math.isnan(r[2]) for r in rows_out)}/{n_all} points')
            for r in rows_out: print(f'{r[0]:22s} {r[1]:12.4e} {r[2]:12.4e}')
            return False
        low = [r for r in rows_out if r[1] == 0 or (ia_min is not None and abs(r[1]) < ia_min)]; rows_out = [r for r in rows_out if r not in low]
        small = min((abs(r[1]) for r in rows_out + low if r[1]), default=0.0)
        has_any_hfe = any(r[5] is not None for r in rows_out)
        print(f'\n# ngspice verification: {model_name} ({kind}, {len(rows_out)} points)')
        hdr = f'{"Point":22s} {"Datasheet":>12s} {"ngspice":>12s} {"Delta":>12s} {"Rel%":>8s}'
        if has_any_hfe:
            hdr += f' {"hFE_ds":>8s} {"hFE_sp":>8s} {"hFE_Rel%":>9s}'
        print(hdr)
        for pt_lbl, meas, val, ae, re_, hi in rows_out:
            line = f'{pt_lbl:22s} {meas:12.4e} {val:12.4e} {ae:+12.4e} {re_:7.2f}%'
            if hi is not None:
                line += f' {hi[0]:8.1f} {hi[1]:8.1f} {hi[2]:8.2f}%'
            print(line)
        note = _floor_note(len(low), n_all, ia_min)
        if note: print(note)
        tol = lambda r: max(2 * step if math.isfinite(step) else 0.0, 0.01 * small, ia_min if ia_min is not None and r[1] else 0.0)      # what a left-out reading can be off by
        wrong = [r for r in low if abs(r[2] - r[1]) > tol(r)]
        if wrong:
            unit = 'V' if kind == 'opamp' else 'A'
            print(f'FAIL curve-check: {len(wrong)} dropped point(s) far from the card, e.g. {wrong[0][0]}: measured {wrong[0][1]:.3g} {unit}, card {wrong[0][2]:.3g} {unit}, allowed difference {tol(wrong[0]):.3g} {unit}')
            return False
        need = 5 if kind == 'opto' else min(5, n_all) if not low else 5 if any(r[1] for r in low) else 4             # `0,0` beside 4 real points is no reason to refuse a table
        if len(rows_out) < need:
            print(f'FAIL curve-check: only {len(rows_out)} of {n_all} points left')
            return False
        finite_rels = [r[4] for r in rows_out]
        max_rel = float(max(finite_rels))
        med = float(np.median(finite_rels))
        print(f'# max_rel_err = {max_rel:.2f}% | median_rel_err = {med:.2f}%')
        hfe_med = None; hfe_max = None
        if has_any_hfe:
            hfe_rels = [r[5][2] for r in rows_out if r[5] is not None and not math.isnan(r[5][2])]
            if len(hfe_rels) != len(rows_out):
                print(f'FAIL curve-check: ngspice returned no hFE at {len(rows_out) - len(hfe_rels)}/{len(rows_out)} points')
                return False
            hfe_max = float(max(hfe_rels))
            hfe_med = float(np.median(hfe_rels))
            print(f'# hFE: max_rel_err = {hfe_max:.2f}% | median_rel_err = {hfe_med:.2f}%')
        if not (math.isfinite(max_rel) and math.isfinite(med)):
            print('FAIL curve-check: the error is not a number'); return False
        verify_with_ngspice.last_stats = {'max_rel_err': max_rel, 'median_rel_err': med, 'hfe_max_rel_err': hfe_max, 'hfe_median_rel_err': hfe_med, 'points': len(rows_out), 'dropped_points': len(low), 'floor_note': note}
        if max_cap is not None and max_rel > max_cap:       # no --max-err: the kit's own VERIFIED bar (core.curve_evidence_err: max AND median <= 10 %)
            print(f'FAIL curve-check: max_rel_err {max_rel:.2f}% > default threshold {max_cap:g}% (no --max-err; pass --max-err PCT to choose one, the VERIFIED gate still needs <= 10%)')
            return False
        if max_err is not None and (med > max_err or (hfe_med is not None and hfe_med > max_err)):
            if med > max_err:
                print(f'FAIL curve-check: median_rel_err {med:.2f}% > --max-err {max_err:g}%')
            if hfe_med is not None and hfe_med > max_err:
                print(f'FAIL curve-check: hFE median_rel_err {hfe_med:.2f}% > --max-err {max_err:g}%')
            return False
        return True
    finally:
        shutil.rmtree(td, ignore_errors=True)


def _refuse_by_eye(csv_p):
    if not os.path.isfile(csv_p): return                     # the reader reports a missing file
    from gmk.core import digitizer_error
    e = digitizer_error(csv_p)
    if e: print('FAIL ' + e, file=sys.stderr); sys.exit(1)


def main():
    a = sys.argv[1:]
    if len(a) < 2 or a[0] not in ('diode', 'zener', 'bjt', 'jfet', 'triode', 'opto', 'verify', 'sanitize'):
        sys.exit(__doc__)
    mode = a[0]
    verify_sp = '--verify-spice' in a
    want_json = '--json' in a
    a = [x for x in a if x not in ('--verify-spice', '--json')]
    opt = {'--name': 'PART', '--src': 'MISSING_SRC', '--t': '27', '--pol': 'N', '--kind': 'diode', '--max-err': None, '--out': None, '--gm': None, '--fit-va': None, '--fit-ia': None, '--loss': 'linear', '--ia-min': None, '--sections': '1', '--off': None, '--on': None, '--led': None}
    pos = []
    i = 1
    while i < len(a):
        if a[i] in opt and i + 1 < len(a):
            opt[a[i]] = a[i + 1]; i += 2
        else:
            pos.append(a[i]); i += 1
    if opt['--loss'] not in ('linear', 'soft_l1'):
        print(f'FAIL --loss {opt["--loss"]!r}: expected linear or soft_l1', file=sys.stderr); sys.exit(2)
    if opt['--sections'] not in ('1', '2', '3') or (opt['--sections'] != '1' and not (mode == 'triode' and not opt['--gm'] or mode == 'zener' and opt['--sections'] == '2')):
        print(f'FAIL --sections {opt["--sections"]!r}: 1, 2 or 3 for triode plate lines (no --gm), 1 or 2 for zener', file=sys.stderr); sys.exit(2)
    if opt['--pol'].upper() not in ('N', 'P'): print(f'FAIL --pol {opt["--pol"]!r}: expected N or P', file=sys.stderr); sys.exit(2)
    try: temp = float(opt['--t'])
    except ValueError: temp = float('nan')
    if not (math.isfinite(temp) and temp > -273.15): print(f'FAIL --t {opt["--t"]!r}: expected a temperature in C above -273.15, e.g. 27', file=sys.stderr); sys.exit(2)
    ia_min = None
    if opt['--ia-min'] is not None:
        try: ia_min = float(opt['--ia-min'])
        except ValueError: ia_min = float('nan')
        if not (math.isfinite(ia_min) and ia_min >= 0): print(f'FAIL --ia-min {opt["--ia-min"]!r}: expected a current in A, e.g. 3e-4', file=sys.stderr); sys.exit(2)
    if mode == 'sanitize':
        if len(pos) != 1 or not opt['--out']: print('usage: fit_curve.py sanitize <in.sub|.lib|.inc> --out <file|->', file=sys.stderr); sys.exit(2)
        dropped = []
        if not os.path.isfile(pos[0]): sys.exit(f'FAIL no such file: {pos[0]}')
        with open(pos[0], encoding='utf-8-sig', errors='replace') as fh: txt = sanitize_tube_subckt(fh.read(), dropped)
        for c in dropped: print('dropped: ' + c[:160], file=sys.stderr if opt['--out'] == '-' else sys.stdout)
        if opt['--out'] == '-': print(txt, end=''); return
        with open(opt['--out'], 'w', encoding='utf-8') as fh: fh.write(txt)
        print(f'wrote {opt["--out"]}: {txt.upper().count(".SUBCKT ")} subckt. Next: `* gmk: UNVERIFIED src=<id>` above each one, then tools/extra/check_deck.py')
        return
    if mode == 'verify':
        if len(pos) != 3:
            print(__doc__, file=sys.stderr)
            sys.exit(2)
        if not opt['--out']:
            print('FAIL fit_curve.py verify requires --out <path> (or --out - to skip writing evidence)', file=sys.stderr)
            sys.exit(2)
        lib_p, mname, csv_p = pos
        import dk_engine as _dk
        from gmk.core import card_sha, csv_method, json_schema_v1, sha as _sha
        _refuse_by_eye(csv_p)
        cards = _dk.parse_models(lib_p)
        k_arg = opt['--kind']; parts = mname.upper().split('+')
        _verify_kinds = ('diode', 'zener', 'bjt', 'jfet', 'vca', 'ota', 'opto', 'triode', 'pentode', 'opamp')
        if k_arg not in _verify_kinds:
            sys.exit(f'FAIL unsupported --kind {k_arg!r} (expected {"|".join(_verify_kinds)})')
        if len(parts) > 1 and k_arg not in ('triode', 'zener'): sys.exit(f'FAIL {mname}: only triode and zener sections can be added up, not --kind {k_arg}')
        for n in parts:
            if n not in cards: sys.exit(f'FAIL {n} not found in {lib_p}')
        card_str = '\n'.join(_dk.matched_card(n, *cards[n])[0] for n in parts)
        d = _read_csv(csv_p, 2 if k_arg in ('diode', 'zener', 'opto') else (5 if k_arg == 'pentode' else 3), 4 if k_arg == 'bjt' else (5 if k_arg == 'pentode' else None), kind=k_arg)
        if k_arg == 'opto' and ((d[:, -1] <= 0).any() or (d[:, 0] < 0).any()): sys.exit(f'FAIL {csv_p}: resistance must be > 0, LED current >= 0 (A, ohm)')
        try: me = None if (opt['--max-err'] is not None and opt['--max-err'].lower() == 'none') else (float(opt['--max-err']) if opt['--max-err'] is not None else DEFAULT_MAX_ERR)
        except ValueError: me = 'bad'
        if me == 'bad' or (me is not None and not math.isfinite(me)):
            print(f'FAIL --max-err {opt["--max-err"]!r} is not a number (percent); example: --max-err 10  (or --max-err none)', file=sys.stderr); sys.exit(2)
        verify_with_ngspice.last_stats = {}
        res = verify_with_ngspice(k_arg, card_str, mname.upper(), d, opt['--pol'], temp, me, DEFAULT_MAX_ERR if opt['--max-err'] is None else None, ia_min, _read_csv.step)
        stats = getattr(verify_with_ngspice, 'last_stats', {}) or {}
        if res is None:
            if want_json:
                import json
                print(json.dumps(json_schema_v1('curve-check', False, status='TOOL_ERROR', exit_code=3, error='ngspice not installed', model=mname.upper())))
            sys.exit(3)                          # NOT RUN / TOOL_ERROR is not a pass
        if res is False:
            if want_json:
                import json
                print(json.dumps(json_schema_v1('curve-check', False, model=mname.upper(), **stats)))
            sys.exit(1)
        # 0.14.1+: the evidence `check` ties VERIFIED to (card sha + CSV sha + method=table + numeric error %); only this tool writes it
        ep = opt['--out']
        if ep != '-':
            ep_dir = os.path.dirname(os.path.abspath(ep))
            if ep_dir:
                os.makedirs(ep_dir, exist_ok=True)
            err_line = ''
            if me is None: thr_txt, concl = 'none', '=> NO THRESHOLD (no --max-err: nothing was checked, not a PASS)'
            elif opt['--max-err'] is None: thr_txt, concl = f'{me:g} (default, max and median)', f'=> PASS (default max-err {me:g}%: max and median)'
            else: thr_txt, concl = f'{me:g} (median)', f'=> PASS (max-err {me:g}%: median)'
            if 'max_rel_err' in stats and 'median_rel_err' in stats:
                err_line = f'# max_rel_err = {stats["max_rel_err"]:.2f}% | median_rel_err = {stats["median_rel_err"]:.2f}%\n'
            hfe_line = ''
            if stats.get('hfe_max_rel_err') is not None and stats.get('hfe_median_rel_err') is not None:
                hfe_line = f'# hFE: max_rel_err = {stats["hfe_max_rel_err"]:.2f}% | median_rel_err = {stats["hfe_median_rel_err"]:.2f}%\n'
            with open(ep, 'w', encoding='utf8') as _f:
                _f.write(f'# curve-check {mname.upper()} card sha256 {"+".join(card_sha(lib_p, n) for n in parts)} csv {csv_p.replace(os.sep, "/")} sha256 {_sha(csv_p, 8)} method {csv_method(csv_p)}\n'
                         f'# kind {k_arg} | max-err {thr_txt} | {len(d)} points | models {lib_p}\n'
                         f'{stats["floor_note"] + chr(10) if stats.get("floor_note") else ""}{err_line}{hfe_line}{"# covers R(I) at rest only: TAU_*, W2 and the LED are not checked" + chr(10) if k_arg == "opto" else ""}{concl}\n')
            print(f'# evidence written: {ep}')
        if want_json:
            import json
            none = dict(status='NO_THRESHOLD', exit_code=0, error='--max-err none: the errors were printed, nothing was checked') if me is None else {}
            print(json.dumps(json_schema_v1('curve-check', me is not None, **none, model=mname.upper(), evidence=(None if ep == '-' else ep), **stats)))
        return

    if not pos:
        sys.exit(__doc__)
    csv_p = pos[0]
    _refuse_by_eye(csv_p)
    def drop_low(d, col):
        keep = (d[:, col] != 0) & (np.abs(d[:, col]) >= (ia_min or 0.0))
        note = _floor_note(int((~keep).sum()), len(d), ia_min)
        if note: print(note.replace('# ', '* ', 1))
        if not keep.any(): sys.exit('FAIL no point left to fit')
        return d[keep]
    if mode == 'opto':
        def tab(p, n):
            if p is None: return None
            _refuse_by_eye(p); d_ = _read_csv(p, n, kind='opto')
            if (d_[:, -1] <= 0).any() or (d_[:, :-1] < 0).any(): sys.exit(f'FAIL {p}: resistance must be > 0, LED current and time >= 0 (A, s, ohm)')
            return d_
        d = tab(csv_p, 2); c, mx, notes = fit_opto(d, tab(opt['--off'], 3), tab(opt['--on'], 3))
        if opt['--led']:
            _refuse_by_eye(opt['--led']); body, mled, _ = fit_device('diode', drop_low(_read_csv(opt['--led'], 2), 1), 'N', temp); q = {k: float(v) for k, v in re.findall(r'(IS|N|RS)=(\S+?)[ )]', body)}
            c.update(IS_LED=q['IS'], N_LED=q['N'], R_LED=q['RS']); notes.append(f'* LED curve: max error {mled:.1f} %')
        else: notes.append('* WARN no --led table: the LED forward voltage is generic')
        import dk_engine as _dk
        card = f".MODEL {opt['--name']} OPTO (" + ' '.join(f'{k}={c[k]:.5g}' for k in _dk.OPTO_KEYS if k in c) + ')'
        print(f"* gmk: UNVERIFIED src={opt['--src']} fit_range=LED[{d[:, 0].min() * 1e3:g},{d[:, 0].max() * 1e3:g}]mA max_err={mx:.2f}%", card, *notes, sep='\n')
    elif mode in FIT_SPEC:
        d = drop_low(_read_csv(csv_p, *{'bjt': (3, 4), 'jfet': (3,)}.get(mode, (2,))), 1 if mode in ('diode', 'zener') else 2)
        rng = f'{d[:,0].min():g}..{d[:,0].max():g}V' if mode in ('diode', 'zener') else f'{"Vbe" if mode == "bjt" else "Vgs"}[{d[:,0].min():g},{d[:,0].max():g}]V'
        if opt['--sections'] == '2':
            zs, mx, notes = fit_zener_sections(d, temp); names = [f"{opt['--name']}_{c}" for c in 'AB']
            cards_ = [f'.MODEL {n} D (IS={z[0]:.6g} N={z[1]:.6g} RS={z[2]:.6g} BV={z[3]:.6g} IBV={z[4]:.6g} NBV={z[5]:.6g})' for n, z in zip(names, zs)]
            print(f"* {opt['--name']} = {names[0]} + {names[1]} in parallel, same direction; put CJO on {names[0]} only")
            for c in cards_: print(f"* gmk: UNVERIFIED src={opt['--src']} fit_range={rng} max_err={mx:.2f}%", c, sep='\n')
            say_bound(names, [z[4:] for z in zs], ZSEC_LO, ZSEC_HI, ('IBV', 'NBV'))
            print(*notes, sep='\n', end='\n' if notes else ''); card = '\n'.join(cards_); opt['--name'] = '+'.join(names)
        else:
            body, mx, notes = fit_device(mode, d, opt['--pol'], temp, loss=opt['--loss'])
            if mode == 'zener' and mx > DEFAULT_MAX_ERR: notes.append('* one card does not follow this curve within 10 %: soft and steep breakdown together (about 4 to 7 V) need --sections 2')
            card = f".MODEL {opt['--name']} {body}"
            print(f"* gmk: UNVERIFIED src={opt['--src']} fit_range={rng} max_err={mx:.2f}%", card, *notes, sep='\n')
    else:
        d = drop_low(_read_csv(csv_p, 3), 2)
        small = None
        if opt['--gm']:
            _refuse_by_eye(opt['--gm']); small = _read_csv(opt['--gm'], 4)
        for key, col in (('--fit-va', 1), ('--fit-ia', 2)):
            if opt[key]:
                try: lo, hi = (float(x) for x in opt[key].split(','))
                except ValueError: sys.exit(f'FAIL {key} {opt[key]!r}: expected LO,HI')
                d = d[(d[:, col] >= lo) & (d[:, col] <= hi)]
        if len(d) < 5: sys.exit(f'FAIL only {len(d)} plate points left to fit 5 parameters')
        n_sec = int(opt['--sections'])
        def card_line(name, v): return f'.MODEL {name} TRIODE (MU={v[0]:.5g} EX={v[1]:.5g} KG1={v[2]:.5g} KP={v[3]:.5g} KVB={v[4]:.5g})'
        def tag(err): return f"* gmk: UNVERIFIED src={opt['--src']} fit_range=Va[{d[:,1].min():g},{d[:,1].max():g}]V max_err={err:.2f}%"
        if n_sec > 1:
            if len(d) < 10 * n_sec: sys.exit(f'FAIL only {len(d)} plate points left to fit {5 * n_sec} parameters')
            ps, mx = fit_triode_sections(d[:, 0], d[:, 1], d[:, 2], n_sec); names = [f"{opt['--name']}_{c}" for c in 'ABC'[:n_sec]]; cards_ = [card_line(n, v) for n, v in zip(names, ps)]
            print(f"* {opt['--name']} = {' + '.join(names)} in parallel (same plate, grid, cathode); put grid current and capacitances on one of them")
            for c in cards_: print(tag(mx), c, sep='\n')
            say_bound(names, ps, SECTION_LO, SECTION_HI, ('MU', 'EX', 'KG1', 'KP', 'KVB'))
            card = '\n'.join(cards_); opt['--name'] = '+'.join(names)
        else:
            res = fit_triode(d[:, 0], d[:, 1], d[:, 2], small, loss=opt['--loss'])
            print(f"* gmk: UNVERIFIED src={opt['--src']} fit_range=Va[{d[:,1].min():g},{d[:,1].max():g}]V max_err={res['max_rel_pct']:.2f}%")
            card = f".MODEL {opt['--name']} TRIODE (MU={res['MU']:.4g} EX={res['EX']:.4g} KG1={res['KG1']:.4g} KP={res['KP']:.4g} KVB={res['KVB']:.4g})"
            print(card)
            if small is not None: print(f"* gm error {res['gm_err'].min():+.1f}..{res['gm_err'].max():+.1f} %, mu error {res['mu_err'].min():+.1f}..{res['mu_err'].max():+.1f} % over {len(small)} points")
            if small is None and res['max_rel_pct'] > DEFAULT_MAX_ERR: print('* one section does not follow these lines within 10 %: a remote-cutoff (vari-mu) tube needs --sections 2')
            if res['at_bound']: print(f"* WARN parameter at bound: {', '.join(res['at_bound'])} (the data do not determine it, or the law does not fit)")
    if verify_sp:
        try: me = None if (opt['--max-err'] is not None and opt['--max-err'].lower() == 'none') else (float(opt['--max-err']) if opt['--max-err'] is not None else DEFAULT_MAX_ERR)
        except ValueError: me = 'bad'
        if me == 'bad' or (me is not None and not math.isfinite(me)):
            print(f'FAIL --max-err {opt["--max-err"]!r} is not a number (percent); example: --max-err 10  (or --max-err none)', file=sys.stderr); sys.exit(2)
        res = verify_with_ngspice(mode, card, opt['--name'], d, opt['--pol'], temp, me, DEFAULT_MAX_ERR if opt['--max-err'] is None else None, ia_min, _read_csv.step)
        if res is None: sys.exit(3)                   # NOT RUN is not a pass
        if res is not True: sys.exit(1)


if __name__ == '__main__':
    main()
