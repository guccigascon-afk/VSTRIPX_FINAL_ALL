"""gmk.spice — deck ngspice, spice op/ac/thd/gr. Tách từ gmk.py (0.13.8, Bước 2 / 1B); logic giữ nguyên."""
import cmath, math, os, re, shutil, subprocess, sys
from gmk.core import (
    usage_exit, A0, EXIT_TOOL_ERROR, GBW, REG_VREF, VERSION,
    is_windows, ngspice_bin, install_hint, opamp_layout, register_opamps_from_lib, register_opamps_from_spec, run_cmd, setpos, sha, trim_warn, xfmr_params,
)
from gmk.inputs import MAX_FREQ_POINTS, fail, freq_range, num, parse_sets, take_opts
import audit_netlist, check_sync

# ---------------------------------------------------------------- spice (ngspice deck from the netlist + THD sweep)
def fixtures(paths):
    """sync_map rows `NAME  -  source  status  value`: non-netlist constants with a number in column 5."""
    fx, st = {}, {}
    for p in paths:
        if not p or not os.path.exists(p): continue
        with open(p, encoding='utf8') as _f:
            for l in _f:
                c = l.rstrip('\n').split('\t')
                if len(c) >= 5 and c[1].strip() == '-' and not c[0].startswith('#') and c[4].strip():
                    v = check_sync.si(c[4].strip())
                    if v is None: raise SystemExit(f'FAIL {p}: value "{c[4]}" of {c[0]} is not a number')
                    fx[c[0].strip()] = v; st[c[0].strip()] = c[3].strip()
    return fx, st

HEAT_W = 0.1      # W: +20 C at 200 C/W junction to ambient, TO-92 (onsemi 2N3903/D, thermal characteristics); TO-220 without a heatsink 62.5 C/W, +6 C (onsemi TIP31A/D)

def heat_warn(watts):
    """{ref: W} of the transistors and diodes at the operating point -> '' or one WARN line: their cards are curves at 25-27 C."""
    hot = sorted(((w, r) for r, w in watts.items() if w >= HEAT_W), reverse=True)
    return '# WARN hot part on a card of 25-27 C: ' + ', '.join(f'{r} {w:.2f} W' for w, r in hot) + ' (0.1 W is about +20 C in TO-92, 200 C/W; +6 C in TO-220 without a heatsink, 62.5 C/W): fit the card on the curves nearer to that temperature, or write in the Gap list what it moves' if hot else ''

def subckts(models):
    """-> ({.model names}, {subckt name: [ports]}) from a SPICE library file."""
    mods, subs = set(), {}
    if models and os.path.exists(models):
        with open(models, encoding='utf8', errors='replace') as _f:
            for l in _f:
                f = l.split()
                if len(f) >= 2 and f[0].lower() == '.model': mods.add(f[1].upper())
                if len(f) >= 2 and f[0].lower() == '.subckt': subs[f[1].upper()] = [x for x in f[2:] if '=' not in x]
    return mods, subs

TAG = re.compile(r'\*\s*gmk:\s*(VERIFIED|UNVERIFIED|PROXY)\b(.*)', re.I)

def lib_tags(path):
    """-> {MODEL or SUBCKT NAME: dict(status, src, line)} from the `* gmk: STATUS src=<source>` comment right above each
    .model/.subckt (one tag per model). status None = untagged, src None = tag without src=. Provenance of every parameter set:
    a model whose numbers have no named source is never used (AGENTS: no invented parameters)."""
    out, pend = {}, None
    with open(path, encoding='utf8', errors='replace') as _f:
        for raw in _f:
            l = raw.strip()
            if not l: continue
            if l.startswith('*'):
                m = TAG.match(l)
                if m:
                    s = re.search(r'src=(\S+)', m.group(2))
                    pend = dict(status=m.group(1).upper(), src=s.group(1) if s else None, line=l)
                continue
            if l.startswith('+'): continue
            f = l.replace('(', ' ').split()
            if len(f) >= 2 and f[0].lower() in ('.model', '.subckt'):
                out[f[1].upper()] = pend or dict(status=None, src=None, line=None)
            pend = None
    return out

def lib_gate(path, used):
    """Exit with FAIL when a USED model has no tag or no src=. -> note naming used models that are not VERIFIED, or None."""
    tags = lib_tags(path)
    bad = sorted(n for n in used if n in tags and (tags[n]['status'] is None or tags[n]['src'] is None))
    if bad: raise SystemExit(f'FAIL models without a `* gmk: VERIFIED|UNVERIFIED|PROXY src=<source>` tag in {path}: {", ".join(bad)}. '
                             f'Add the tag with the real source (datasheet, measurement, fit); never fill parameters from memory.')
    soft = sorted(f'{n} {tags[n]["status"]}' for n in used if n in tags and tags[n]['status'] != 'VERIFIED')
    return ('models not VERIFIED (source and fit range in the .lib): ' + ', '.join(soft)) if soft else None

_CARD_KIND = {'NPN': {'npn'}, 'PNP': {'pnp'}, 'BJT': {'npn', 'pnp'}, 'NJF': {'njf'}, 'PJF': {'pjf'}, 'JFET': {'njf', 'pjf'}, 'NMOS': {'nmos'}, 'PMOS': {'pmos'},
              'D': {'d'}, 'DIODE': {'d'}, 'ZENER': {'d'}, 'LED': {'d'}, 'TRIODE': {'triode'}, 'V': {'triode'}, 'TUBE': {'triode'},
              'PENTODE': {'pentode'}, 'VCA': {'vca'}, 'OTA': {'ota'}, 'OPTO': {'opto'}}
_TUBE_CORE = {'triode': ('MU', 'EX', 'KG1', 'KP', 'KVB'), 'pentode': ('MU', 'EX', 'KG1', 'KG2', 'KP', 'KVB')}

_SEPARATE_G3 = re.compile(r'(?<![A-Z0-9])(6AS6W?|5725|6187)(?![A-Z0-9])')       # base 7CM: pin 7 = g3 alone (RCA 5725 4-57 p.1; Tung-Sol 5725/6AS6W/6187 p.1)

def g3_gate(ref, val, pins, gnd):
    """FAIL when a PENTODE part has its suppressor grid anywhere but on the cathode: the model has the terminals P G2 G K only, so the voltage of g3 would be ignored in silence."""
    g3, k = next((v for q, v in pins.items() if q.upper() == 'G3'), None), pins.get('K')
    way = 'Tie G3 to the cathode node if the circuit does, else use type X with a .SUBCKT that has a G3 port (spice only, dk has no such model)'
    if g3 is None:
        if _SEPARATE_G3.search(val.upper()): raise SystemExit(f'FAIL {ref}: {val} has a separate suppressor grid on base pin 7 and the part has no G3 pin; PENTODE would take it as tied to the cathode. Write G3=<node>. {way}')
    elif g3 != k and not {g3, k} <= set(gnd):
        raise SystemExit(f'FAIL {ref}: suppressor grid G3 {"not connected" if g3 == "-" else "on node " + g3}, cathode node {k}: PENTODE has no g3 terminal and would ignore it (6AS6/5725: g3 is pin 7). {way}')

def card_gate(ref, typ, val, cards, pins, gnd):
    """N4: FAIL one line when a part's type does not fit the kind of its .model (NPN part on a PNP/TRIODE card ran on the wrong polarity/defaults),
    a ZENER part sits on a card without BV (ran as a plain diode), or a tube card lacks a core key (the built-in 12AX7 / 6V6GT number was used)."""
    c = cards.get(val.upper())
    if not c or typ not in _CARD_KIND: return
    kind, p = c
    if kind not in _CARD_KIND[typ]:
        raise SystemExit(f'FAIL {ref}: part type {typ} but .model {val} is {kind.upper()} (allowed: {"/".join(sorted(k.upper() for k in _CARD_KIND[typ]))})')
    if typ == 'ZENER' and not p.get('BV'): raise SystemExit(f'FAIL {ref}: ZENER part on .model {val} without BV (no breakdown: it would run as a plain diode)')
    miss = [k for k in _TUBE_CORE.get(kind, ()) if k not in p]
    if miss: raise SystemExit(f'FAIL {ref}: .model {val} {kind.upper()} lacks {" ".join(miss)} (the built-in number of another tube would be used)')
    if typ == 'PENTODE': g3_gate(ref, val, pins, gnd)

def _single_sub_on_dip8(typ, val, subs):
    """True when an 8-pin op-amp package (dual or single) maps to a single 5-pin macromodel (1=+in 2=-in 3=V+ 4=V- 5=out)."""
    sc = val.upper() if val.upper() in subs else typ.upper()
    lay = opamp_layout(typ, val)
    return lay is not None and len(lay[0]) in (1, 2) and sc in subs and sorted(subs[sc]) == ['1', '2', '3', '4', '5']


def _vca_gain_expr(alpha, necp, necn, c=30.0, lin=20.0, step_lim=120.0):
    """C1-smooth VCA exponent soft-clamp bounded in (-c, c) with inner step-limiter (-step_lim, step_lim).
    Linear (exact) for |x| <= lin (~+-173.7 dB for lin=20) so audio gain ranges have 0% compression error."""
    tail = c - lin
    u = f'min(max({alpha:.12g}*V({necp},{necn}),-{step_lim:g}),{step_lim:g})'
    soft = f'(({u}>{lin:g})?({lin:g}+{tail:g}*tanh(({u}-{lin:g})/{tail:g})):(({u}<-{lin:g})?(-{lin:g}-{tail:g}*tanh((-{u}-{lin:g})/{tail:g})):({u})))'
    return f'exp({soft})'


ZENER_KNEE_MIN = 0.1                                      # V; ngspice .tran is reliable above this (NBV 2.9 -> +0.08 V ran, 3.0 -> +0.003 V stopped)


def zener_knee(p):
    """BV - NBV*Vt*ln(IBV/IS) of a diode card with BV, IBV and NBV (ngspice's effective breakdown knee); None when the card has no breakdown."""
    import dk_engine as _dk
    if not p or not p.get('BV') or not p.get('IBV') or not p.get('IS'): return None
    return p['BV'] - (p.get('NBV') or p.get('N', 1.0)) * _dk.VT * math.log(max(p['IBV'], 1e-30) / p['IS'])


def _tube_grid(ref, g, k, p):
    """deck lines of the grid current of a TRIODE/PENTODE card (dk_engine.tube_grid): GG/XI/CG when GG > 0, else the ISG/NG diode, else none."""
    if p['GG'] > 0:
        c_ = f'{p["CG"]:g}*V({g},{k})'
        return [f'B{ref}_G {g} {k} I={{ {p["GG"]:g}*pwr(max((ln(1+exp(min({c_},40)))+max({c_}-40,0))/{p["CG"]:g},1e-30),{p["XI"]:g}) }}']
    if p['ISG'] > 0: return [f'.MODEL {ref}_GMOD D (IS={p["ISG"]:g} N={p["NG"]:g})', f'D{ref}_G {g} {k} {ref}_GMOD']
    return []


_CONTROL_PATH_BAD = ("'", '"', '$', '`', '\\', '{', '}')


def control_path(path):
    """Validate a path before embedding it inside an ngspice .include / .control line.

    Rejects shell/SPICE metacharacters (', ", $, `, \\, {, }), ASCII control characters,
    leading `~` (home-dir expansion), empty paths, and non-ASCII characters when
    `is_windows()` is True. Spaces are allowed on all OSes; UTF-8 paths are allowed on POSIX."""
    if path is None:
        raise SystemExit('FAIL spice control_path: path is empty')
    if not isinstance(path, (str, os.PathLike)):
        raise SystemExit(f'FAIL spice control_path: path must be a str or PathLike, got {type(path).__name__}')
    try:
        s = os.fspath(path)
    except TypeError as e:
        raise SystemExit(f'FAIL spice control_path: invalid path ({e})')
    if not isinstance(s, str) or not s:
        raise SystemExit('FAIL spice control_path: path must be a non-empty string')
    for ch in _CONTROL_PATH_BAD:
        if ch in s:
            raise SystemExit(f'FAIL spice control_path: forbidden character {ch!r} in {s!r}')
    if any(ord(c) < 32 or ord(c) == 127 for c in s):
        raise SystemExit(f'FAIL spice control_path: ASCII control character in {s!r}')
    if s.lstrip().startswith('~'):
        raise SystemExit(f'FAIL spice control_path: leading ~ is not allowed in {s!r}')
    if is_windows() and not s.isascii():
        raise SystemExit(f'FAIL spice control_path: non-ASCII path is not allowed on Windows: {s!r}')
    return s


_OVERRIDE_VALUED = re.compile(r'^(?:[RCL](?:_\w+)?|BUSSED_RN|POT|TRIMMER|RHEOSTAT)$')


def parse_overrides(spec):
    """Parse `--override REF=VAL[,REF2=VAL2]` (str, iterable of str, or dict) -> {REF: VAL}."""
    if spec is None:
        return {}
    if isinstance(spec, dict):
        items = list(spec.items())
    else:
        raw_list = [spec] if isinstance(spec, str) else list(spec)
        items = []
        for raw in raw_list:
            if not isinstance(raw, str) or not raw.strip():
                raise SystemExit('FAIL --override: empty value; example: --override R1=2k,C1=10n')
            for tok in raw.split(','):
                tok = tok.strip()
                if not tok:
                    raise SystemExit(f'FAIL --override {raw!r}: empty entry; example: --override R1=2k,C1=10n')
                k, eq, v = tok.partition('=')
                if not eq:
                    raise SystemExit(f'FAIL --override {tok!r} must be REF=VAL; example: --override R1=2k')
                items.append((k, v))
    out, seen = {}, set()
    for k, v in items:
        ref = str(k).strip()
        val = str(v).strip()
        if not ref or not val:
            raise SystemExit(f'FAIL --override {k!r}={v!r}: REF and VAL must both be non-empty; example: --override R1=2k')
        if ref.upper() in seen:
            raise SystemExit(f'FAIL --override: duplicate reference {ref}')
        if '@' in val:
            parts = val.split('@')
            if len(parts) != 2:
                raise SystemExit(f'FAIL --override {ref}={val}: invalid value')
            num_vals = [check_sync.si(p) for p in parts]
        else:
            num_vals = [check_sync.si(val)]
        if any(x is None or not math.isfinite(x) or x <= 0 for x in num_vals):
            raise SystemExit(f'FAIL --override {ref}={val}: value must be a positive finite SPICE number')
        seen.add(ref.upper())
        out[ref] = val
    return out


def spice_deck(net, board, sets, models, fx, gnd, load, src, analysis, overrides=None):
    rows, err = audit_netlist.read(net)
    if err: raise SystemExit('FAIL netlist structure:\n' + '\n'.join(err))
    rows = {r: v for (b, r), v in rows.items() if not board or b in (board, None)}
    ovr = parse_overrides(overrides) if overrides is not None else {}
    ovr_map = {k.upper(): (k, v) for k, v in ovr.items()}
    ovr_used = set()
    import dk_engine as _dk
    mods, subs = subckts(models)
    if models and os.path.exists(models): register_opamps_from_lib(models)
    cards = _dk.parse_models(models) if models and os.path.exists(models) else {}
    used, notes, open_, missing, no_pole = set(), [], [], [], []; trim_warn(rows, sets)
    def pos(ref, default):
        v = setpos(sets, ref, used)
        return default if v is None else v
    n = lambda x: '0' if x in gnd else x
    si = check_sync.si
    inc_lines = []
    if models:
        if any(k_ in ('triode', 'opamp', 'opto', 'vca', 'ota', 'pentode') for k_, _ in cards.values()):
            skip_cont = False
            with open(models, encoding='utf8', errors='replace') as _f:
                for raw_l in _f:
                    st_l = raw_l.strip()
                    if st_l.startswith('+') and skip_cont:
                        inc_lines.append('* ' + raw_l.rstrip())
                        continue
                    skip_cont = False
                    toks = st_l.replace('(', ' ').split()
                    if len(toks) >= 3 and toks[0].lower() == '.model' and toks[2].lower() in ('triode', 'opamp', 'opto', 'vca', 'ota', 'pentode'):
                        inc_lines.append('* ' + raw_l.rstrip())
                        skip_cont = True
                    elif re.match(r'^\.(?:include|inc)(?:\s|$)', st_l, re.I):
                        rest = re.sub(r'^\.(?:include|inc)\s*', '', st_l, count=1, flags=re.I)
                        if rest[:1] in ('"', "'"):
                            m_q = re.match(r'^([\'"])(.*?)\1(?:\s*(?:;.*)?$)', rest)
                            inc_path = m_q.group(2) if m_q else rest
                        else:
                            inc_path = rest.split(';', 1)[0].strip()
                        if is_windows():
                            inc_path = inc_path.replace('\\', '/')
                        control_path(inc_path)
                        inc_lines.append(raw_l.rstrip())
                    elif re.match(r'^\.lib(?:\s|$)', st_l, re.I):
                        rest = re.sub(r'^\.lib\s*', '', st_l, count=1, flags=re.I)
                        inc_path = None
                        if rest[:1] in ('"', "'"):
                            m_q = re.match(r'^([\'"])(.*?)\1(?:\s+(\S+.*))?$', rest)
                            if not m_q:
                                inc_path = rest
                            elif m_q.group(3) and m_q.group(3).strip():
                                inc_path = m_q.group(2)
                        else:
                            parts = rest.strip().split(None, 1)
                            if len(parts) >= 2:
                                inc_path = parts[0]
                        if inc_path is not None:
                            if is_windows():
                                inc_path = inc_path.replace('\\', '/')
                            control_path(inc_path)
                        inc_lines.append(raw_l.rstrip())
                    else:
                        inc_lines.append(raw_l.rstrip())
        else:
            # On Windows, normalize directory separators to '/' before control_path() so real Windows paths pass while literal '\' stays rejected.
            inc_path = os.path.abspath(models)
            if is_windows():
                inc_path = inc_path.replace('\\', '/')
            inc_lines.append(f'.include "{control_path(inc_path)}"')
    L = [f'* gmk {VERSION} spice | netlist {os.path.basename(net)} sha256 {sha(net, 8)} | board {board or "-"}',
         *inc_lines,
         '.options gmin=1e-12 rshunt=1e12 reltol=1e-4 abstol=1e-12 vntol=1e-7']
    for ref, (typ, val, pins) in sorted(rows.items()):
        P = {p: v for p, v in pins.items() if v != '-'}
        if typ in ('TESTPOINT', 'EDGE', 'HEADER', 'SOCKET'): continue
        if ref.upper() in ovr_map:
            orig_k, new_val = ovr_map[ref.upper()]
            if not _OVERRIDE_VALUED.match(typ):
                raise SystemExit(f'FAIL --override {orig_k}={new_val}: component {ref} of type {typ} does not accept a numeric value override')
            val = new_val
            ovr_used.add(ref.upper())
        card_gate(ref, typ, val, cards, pins, gnd)
        if typ == 'BUSSED_RN' and 'COM' in P:
            if si(val) is None: raise SystemExit(f'FAIL {ref}: unreadable value {val}')
            for pk, pn in sorted(P.items()):
                if pk != 'COM': L.append(f'R{ref}_{pk} {n(P["COM"])} {n(pn)} {si(val)}')
        elif re.fullmatch(r'R(_\w+)?', typ) and len(P) == 2:
            if si(val) is None: raise SystemExit(f'FAIL {ref}: unreadable value {val}')
            L.append(f'R{ref} {" ".join(n(x) for x in P.values())} {si(val)}')
        elif re.fullmatch(r'C(_\w+)?', typ) and len(P) == 2:
            if si(val) is None: raise SystemExit(f'FAIL {ref}: unreadable value {val}')
            a, b = (P['p'], P['n']) if {'p', 'n'} <= set(P) else list(P.values()); L.append(f'C{ref} {n(a)} {n(b)} {si(val)}')
        elif re.fullmatch(r'L(_\w+)?', typ) and len(P) == 2:
            if si(val) is None: raise SystemExit(f'FAIL {ref}: unreadable value {val}')
            L.append(f'L{ref} {" ".join(n(x) for x in P.values())} {si(val)}')
        elif typ == 'SWITCH':
            p = pos(ref, 'MID')
            if p not in ('HI', 'MID', 'LO'): raise SystemExit(f'FAIL {ref}: position {p} is not HI/MID/LO')
            if p in P and 'C' in P and n(P[p]) != n(P['C']): L.append(f'RSW_{ref} {n(P["C"])} {n(P[p])} 1e-3')
        elif typ in ('POT', 'TRIMMER') and {'HI', 'W', 'LO'} <= set(P):
            tot = si(val.split('@')[0]); x = si(val.split('@')[1]) / tot if '@' in val else float(pos(ref, 0.5))
            L += [f'R{ref}_LO {n(P["W"])} {n(P["LO"])} {max(tot * x, 1e-3)}', f'R{ref}_HI {n(P["HI"])} {n(P["W"])} {max(tot * (1 - x), 1e-3)}']
        elif typ in ('RHEOSTAT', 'TRIMMER') and len(P) == 2:
            x = 1.0 if '@' in val else float(pos(ref, 0.5)); L.append(f'R{ref} {" ".join(n(v) for v in P.values())} {max(si(val.split("@")[-1]) * x, 1e-3)}')
        elif typ in ('NPN', 'PNP', 'BJT') and {'C', 'B', 'E'} <= set(P):
            if val.upper() not in mods: missing.append(f'{ref} .model {val}')
            L.append(f'Q{ref} {n(P["C"])} {n(P["B"])} {n(P["E"])} {val}')
            kd_, bp_ = cards.get(val.upper(), ('', {})); vb_ = bp_.get('VBBE', 0.0)
            if vb_ > 0:                                                # ngspice's Gummel-Poon ignores VBBE: a diode B-E carries the breakdown (same exponential). It sits outside RB and RE (RS = RB + RE): exact unless the B-C junction conducts at the same time (MP573 +24 dBFS burst: 175 ms, inner junction 160 ms)
                L += [f'.model {ref}_BE D (IS=1e-30 N={bp_.get("NBBE", 1.0):g} BV={vb_:g} IBV={bp_.get("IBBE", _dk.BJT_DEF["IBBE"]):g} RS={bp_.get("RB", 0.0) + bp_.get("RE", 0.0):g})',
                      f'D{ref}_BE {n(P["B"])} {n(P["E"])} {ref}_BE' if kd_ == 'npn' else f'D{ref}_BE {n(P["E"])} {n(P["B"])} {ref}_BE']
        elif typ in ('NJF', 'PJF', 'JFET', 'NMOS', 'PMOS') and {'D', 'G', 'S'} <= set(P):
            if val.upper() not in mods: missing.append(f'{ref} .model {val}')
            c_ = cards.get(val.upper(), ('', {}))[1] if 'J' not in typ else {}
            if c_.get('IS_BD', c_.get('IS', 1e-14)) != c_.get('IS', 1e-14) or c_.get('N_BD', 1.0) != 1.0: notes.append(f'WARN {ref} {val}: IS_BD, N_BD are names of the kit; ngspice runs the body diode with IS={c_.get("IS", 1e-14):g}, N=1. Write IS instead')
            L.append(f'{"J" if "J" in typ else "M"}{ref} {n(P["D"])} {n(P["G"])} {n(P["S"])}' + ('' if 'J' in typ else f' {n(P.get("B") or P["S"])}') + f' {val}' + ''.join(f' {q}={c_[q]:g}' for q in ('W', 'L') if q in c_))
        elif typ in ('D', 'DIODE', 'ZENER', 'LED') and {'A', 'K'} <= set(P):
            if val.upper() not in mods: missing.append(f'{ref} .model {val}')
            cd_ = cards.get(val.upper(), (None, {}))[1]
            xb_ = zener_knee(cd_)
            if xb_ is not None and xb_ <= ZENER_KNEE_MIN and os.environ.get('GMK_ZENER_SPLIT') != '0':   # '0' = test hook: reproduce the raw single-card abort (K6/L11)
                # L31: BV - NBV*Vt*ln(IBV/IS) <= 0 means the breakdown current already exceeds IS at 0 V; ngspice's single-diode breakdown branch then makes
                # .tran stop with 'Timestep too small' (Z2V4 IS 1e-14 NBV 8.6: knee -4.1 V). The reverse current is IBV*exp(-(V+BV)/(NBV*Vt)) whatever IS is, so the
                # same I-V is a forward diode (IS,N,RS) plus an anti-parallel diode with IS_r = IBV*exp(-BV/(NBV*Vt)), N = NBV, RS.
                isr_ = cd_['IBV'] * math.exp(-cd_['BV'] / (cd_['NBV'] * _dk.VT))
                rs_ = cd_.get("RS", 0.0); vb_ = cd_["NBV"] * _dk.VT
                # L43: the reverse branch is a behavioural source that conducts only for V(K,A) > 0 (a diode D_R would also leak IS_r*(1-exp(-V/vb)) ~ 1 uA at +0.2 V forward, which
                # neither the datasheet nor ngspice's own breakdown has; dk.py applies the breakdown term only for v < 0 too). RS stays in series (internal node {ref}_zr).
                kn_, an_ = n(P["K"]), n(P["A"]); mid_ = f'{ref}_zr' if rs_ > 0.0 else kn_
                cj_ = ''.join(f' {k_}={cd_[k_]:g}' for k_ in ('CJO', 'VJ', 'M', 'TT') if cd_.get(k_))      # the junction capacitance of the card; without one 10 pF, or .tran stops at the node between two back-to-back zeners (MP566: H3 the same to 0.01 dB for 1 to 165 pF)
                L += [f'.model {ref}_ZF D (IS={cd_["IS"]:g} N={cd_.get("N", 1.0):g} RS={cd_.get("RS", 0.0):g}{cj_ if cd_.get("CJO") else " CJO=10p"})',
                      f'D{ref}_F {an_} {kn_} {ref}_ZF']
                if rs_ > 0.0: L.append(f'R{ref}_ZRS {kn_} {mid_} {rs_:g}')
                L.append(f'B{ref}_R {mid_} {an_} I=({isr_:.6g})*(exp(min(max(V({mid_},{an_}),0),{40 * vb_:.6g})/{vb_:.8g})-1)')
                notes.append(f'{ref} {val}: ngspice breakdown knee {xb_:+.2f} V <= {ZENER_KNEE_MIN:g} -> emitted as forward diode + reverse-only breakdown source (L43)')
            else:
                L.append(f'D{ref} {n(P["A"])} {n(P["K"])} {val}')
        elif typ == 'HEAD_COIL' and len(P) == 2:
            ns_h = list(P.values()); hv_l = fx.get(f'{ref}_L', 0.1); hv_r = fx.get(f'{ref}_R', 100.0)
            L += [f'R{ref}_H {n(ns_h[0])} {ref}_hm {hv_r:g}', f'L{ref}_H {ref}_hm {n(ns_h[1])} {hv_l:g}']
        elif typ == 'REG_ADJ' and {'IN', 'OUT', 'ADJ'} <= set(P):
            L += [f'V{ref}_REF {n(P["OUT"])} {n(P["ADJ"])} {REG_VREF:g}', f'F{ref}_PASS {n(P["IN"])} {n(P["ADJ"])} V{ref}_REF -1']
        elif typ in ('DG411', 'DG412', 'DG413'):
            mask = pos(ref, '0000')
            if not re.fullmatch(r'[01]{4}', str(mask)): raise SystemExit(f'FAIL {ref}: DG412 mask {mask} must be 4 bits e.g. 1010')
            for ch_i, (pa, pb) in enumerate((('2', '3'), ('6', '7'), ('10', '11'), ('14', '15'))):
                if mask[ch_i] == '1' and pa in P and pb in P and n(P[pa]) != n(P[pb]): L.append(f'RDG_{ref}_{ch_i+1} {n(P[pa])} {n(P[pb])} 25.0')
        elif typ == 'VCA' and {'IN', 'OUT'} <= set(P) and ('ECP' in P or 'EC' in P):
            if val.upper() not in cards: missing.append(f'{ref} .model {val}')
            else:
                vp = dict(_dk.VCA_DEF); vp.update(cards[val.upper()][1])
                nin, nout = n(P['IN']), n(P['OUT'])
                necp, necn = n(P.get('ECP') or P['EC']), n(P.get('ECN', '0V'))
                ngnd = n(P.get('GND', '0V'))
                alpha = math.log(10.0) / (20.0 * vp['EC_MV'])
                L.append(f'R{ref}_IN {nin} {ngnd} {vp["R_IN"]:g}')
                gain_e = _vca_gain_expr(alpha, necp, necn)
                if vp['I_MAX'] > 0:
                    L.append(f'B{ref}_OUT {nout} {ngnd} I={{ {vp["I_MAX"]:g}*tanh(-(V({nin},{ngnd})/{vp["R_IN"]:g})*{gain_e}/{vp["I_MAX"]:g}) }}')
                else:
                    L.append(f'B{ref}_OUT {nout} {ngnd} I={{ -(V({nin},{ngnd})/{vp["R_IN"]:g})*{gain_e} }}')
        elif typ == 'OTA' and {'IP', 'IM', 'IABC', 'OUT'} <= set(P):
            if val.upper() not in cards: missing.append(f'{ref} .model {val}')
            else:
                op = dict(_dk.OTA_DEF); op.update(cards[val.upper()][1])
                nip, nim, niabc, nout = n(P['IP']), n(P['IM']), n(P['IABC']), n(P['OUT'])
                nvee, ngnd = n(P.get('VEE', '0V')), n(P.get('GND', '0V'))
                vt_a = op['N_ABC'] * _dk.VT
                L.append(f'B{ref}_ABC {niabc} {nvee} I={{ {op["IS_ABC"]:g}*(exp(min(V({niabc},{nvee})/{vt_a:.12g},200))-1) }}')
                L.append(f'B{ref}_OUT {nout} {ngnd} I={{ -({op["IS_ABC"]:g}*(exp(min(V({niabc},{nvee})/{vt_a:.12g},200))-1))*tanh(V({nip},{nim})/{2*op["VT_OTA"]:.12g}) }}')
        elif typ == 'OPTO' and {'CP', 'CN', 'A', 'B'} <= set(P):
            if val.upper() not in cards: missing.append(f'{ref} .model {val}')
            else:
                op = dict(_dk.OPTO_DEF); op.update(cards[val.upper()][1])
                cp, cn, pa, pb = n(P['CP']), n(P['CN']), n(P['A']), n(P['B'])
                cp_i = f'{ref}_CP' if op['R_LED'] > 0 else cp
                if op['R_LED'] > 0: L.append(f'R{ref}_LED {cp} {cp_i} {op["R_LED"]:g}')
                two = op.get('W2', 0.0) > 0.0 and op.get('TAU_A2', 0.0) > 0.0 and op.get('TAU_R2', 0.0) > 0.0      # slow part of the cell, as in dk_engine.py
                cell = f'({1.0 - op["W2"]:g}*V({ref}_CELL)+{op["W2"]:g}*V({ref}_CELL2))' if two else f'V({ref}_CELL)'
                L += [f'V{ref}_S {cp_i} {ref}_DA 0', f'.MODEL {ref}_DMOD D (IS={op["IS_LED"]:g} N={op["N_LED"]:g})',
                      f'D{ref}_LED {ref}_DA {cn} {ref}_DMOD',
                      f'C{ref}_CELL {ref}_CELL 0 1',
                      f'B{ref}_TAU 0 {ref}_CELL I={{(I(V{ref}_S) - V({ref}_CELL)) / ((I(V{ref}_S) > V({ref}_CELL)) ? {op["TAU_A"]:g} : {op["TAU_R"]:g})}}',
                      *([f'C{ref}_CELL2 {ref}_CELL2 0 1', f'B{ref}_TAU2 0 {ref}_CELL2 I={{(I(V{ref}_S) - V({ref}_CELL2)) / ((I(V{ref}_S) > V({ref}_CELL2)) ? {op["TAU_A2"]:g} : {op["TAU_R2"]:g})}}'] if two else []),
                      f'B{ref}_LDR {pa} {pb} I={{V({pa},{pb}) * (1/{op["R_DARK"]:g} + pwr(max({cell}, 0) / {op["I_REF"]:g}, {op["GAMMA"]:g}) / ({op["R_ON"]:g} + {op.get("R_MIN", 0.0):g} * pwr(max({cell}, 0) / {op["I_REF"]:g}, {op["GAMMA"]:g})))}}']
        elif typ == 'PENTODE' and {'P', 'G2', 'G', 'K'} <= set(P):
            if val.upper() not in cards: missing.append(f'{ref} .model {val}')
            else:
                pp = dict(_dk.PENTODE_DEF); pp.update(cards[val.upper()][1])
                vp, vg2, vg1, vk = n(P['P']), n(P['G2']), n(P['G']), n(P['K'])
                a_ = f'{pp["KP"]:g}*(1/{pp["MU"]:g}+V({vg1},{vk})/V({vg2},{vk}))'
                sp_ = f'ln(1+exp(min({a_},50)))'
                if pp['GG'] > 0: sp_ = f'({sp_}+max({a_}-50,0))'      # same as the triode below; a card without GG keeps its deck text
                L.append(f'B{ref}_P {vp} {vk} I={{ (V({vp},{vk}) > 0 && V({vg2},{vk}) > 1e-6) ? (1/{pp["KG1"]:g})*pwr(max((V({vg2},{vk})/{pp["KP"]:g})*{sp_},0),{pp["EX"]:g})*atan(V({vp},{vk})/{pp["KVB"]:g}) : 0 }}')
                L.append(f'B{ref}_G2 {vg2} {vk} I={{ (V({vg2},{vk}) > 0) ? pwr(max(V({vg2},{vk})/{pp["MU"]:g}+V({vg1},{vk}),0),{pp["EX"]:g})/{pp["KG2"]:g} : 0 }}')
                L += _tube_grid(ref, vg1, vk, pp)
        elif typ in ('TRIODE', 'V', 'TUBE') and ('P' in P or 'A' in P) and {'G', 'K'} <= set(P):
            if val.upper() not in cards: missing.append(f'{ref} .model {val}')
            else:
                tp = dict(_dk.TRIODE_DEF); tp.update(cards[val.upper()][1])
                vp, vg, vk = n(P.get('P') or P['A']), n(P['G']), n(P['K'])
                a_ = f'{tp["KP"]:g}*(1/{tp["MU"]:g}+V({vg},{vk})/sqrt({tp["KVB"]:g}+V({vp},{vk})*V({vp},{vk})))'
                # 0.16.15: ln(1+exp(a)) -> a above 50 (it was held at 50: the plate current stopped rising under heavy positive grid drive, dk did not)
                L.append(f'B{ref}_P {vp} {vk} I={{ (V({vp},{vk}) > 0) ? (2/{tp["KG1"]:g})*pwr(max((V({vp},{vk})/{tp["KP"]:g})*(ln(1+exp(min({a_},50)))+max({a_}-50,0)),0),{tp["EX"]:g}) : 0 }}')
                L += _tube_grid(ref, vg, vk, tp)
        elif typ == 'XFMR':
            m = re.fullmatch(r'(\d*\.?\d+):(\d*\.?\d+)', val)
            w = {}
            for p, node in pins.items():
                k, _, end = p.rpartition('_')
                if end in ('TOP', 'BOTTOM'): w.setdefault(k, {})[end] = n(node)
            if not m or any(len(e) != 2 for e in w.values()): raise SystemExit(f'FAIL {ref}: cannot read transformer {val} {pins}')
            a, b, lm, k_, dcp, dcs, cw = xfmr_params(ref, val, fx, notes)
            names = []
            for kk, e in sorted(w.items()):
                t = a if kk.startswith('P') else b
                dcr = dcp if kk.startswith('P') else dcs
                L += [f'R{ref}_{kk} {e["TOP"]} {ref}_{kk}_m {dcr}', f'L{ref}_{kk} {ref}_{kk}_m {e["BOTTOM"]} {lm * (t / a) ** 2}']
                names.append(f'L{ref}_{kk}')
            L += [f'K{ref}_{i}{j} {names[i]} {names[j]} {k_}' for i in range(len(names)) for j in range(i + 1, len(names))]
            if cw > 0: L += [f'C{ref}_{kk} {e["TOP"]} {e["BOTTOM"]} {cw}' for kk, e in sorted(w.items()) if not kk.startswith('P')]
        elif (val.upper() in subs or typ.upper() in subs) and not _single_sub_on_dip8(typ, val, subs):
            sc = val.upper() if val.upper() in subs else typ.upper(); ports = subs[sc]
            miss = [q for q in ports if q not in pins]
            if miss: raise SystemExit(f'FAIL {ref}: subckt {sc} ports {ports}, netlist pins lack {miss}')
            L.append(f'X{ref} {" ".join(n(pins[q]) if pins[q] != "-" else f"{ref}_nc_{q}" for q in ports)} {sc}')
        elif (lay := opamp_layout(typ, val)) is not None:
            halves, vpp_pin, vnn_pin, labels = lay
            op_p = dict(_dk.OPAMP_DEF); op_p['A0'] = A0; op_p['GBW'] = GBW
            if val.upper() in cards and cards[val.upper()][0] == 'opamp':
                card = cards[val.upper()][1]; op_p.update(card); lack = [f'{q} {op_p[q]:g}' for q in ('A0', 'GBW') if q not in card]
                if lack and not _single_sub_on_dip8(typ, val, subs): no_pole.append(f'{ref} {val} {" ".join(lack)}')
            elif models and val.upper() not in subs and typ.upper() not in subs:
                notes.append(f'WARN {ref} {val}: no .model OPAMP and no .subckt in the lib: generic op-amp A0 {op_p["A0"]:g} GBW {op_p["GBW"]:g} (no source)')
            a0_, gbw_, vhr_ = op_p['A0'], op_p['GBW'], op_p['VHR']
            has_rails = P.get(vpp_pin) in fx and P.get(vnn_pin) in fx and fx[P[vpp_pin]] > fx[P[vnn_pin]] + 2 * vhr_
            sc = val.upper() if val.upper() in subs else typ.upper()
            if _single_sub_on_dip8(typ, val, subs):
                for i, (o, pp, nn) in enumerate(halves):
                    if all(P.get(k) for k in (o, pp, nn)):
                        h = f'{ref}{labels[i]}'
                        port = {'1': P[pp], '2': P[nn], '3': P.get(vpp_pin), '4': P.get(vnn_pin), '5': P[o]}
                        if not port['3'] or not port['4']: raise SystemExit(f'FAIL {ref}: subckt {sc} needs supply pins {vpp_pin} and {vnn_pin}')
                        L.append(f'X{h} {" ".join(n(port[q]) for q in subs[sc])} {sc}')
                continue
            for i, (o, pp, nn) in enumerate(halves):
                if all(P.get(k) for k in (o, pp, nn)):
                    h = f'{ref}{labels[i]}'
                    if has_rails:
                        vhi, vlo = fx[P[vpp_pin]] - vhr_, fx[P[vnn_pin]] + vhr_
                        vmid, vhalf = 0.5 * (vhi + vlo), 0.5 * (vhi - vlo)
                        vsl_ = op_p['SR'] * a0_ / (2 * math.pi * gbw_)          # stage 1 current limit: slew rate SR into the pole (tau = A0 / 2 pi GBW)
                        aw_, lim_ = vsl_ / (_dk.AW_OVER * vhalf), _dk.AW_SPAN * vhalf                        # anti-windup, same as dk.py
                        L += [f'B{h} 0 {h}_i I={{({vsl_:g} * tanh({a0_:g} * V({n(P[pp])},{n(P[nn])}) / {vsl_:g}) - {aw_:g} * (uramp(V({h}_i) - {vmid + lim_:g}) - uramp({vmid - lim_:g} - V({h}_i)))) / {a0_:g}}}',
                              f'R{h}_i {h}_i 0 {a0_:g}', f'C{h}_i {h}_i 0 {1 / (2 * math.pi * gbw_):.6e}',
                              f'E{h} {n(P[o])} 0 vol={{{vmid:g} + {vhalf:g} * tanh((V({h}_i) - {vmid:g}) / {vhalf:g})}}']
                    else:
                        L += [f'G{h} 0 {h}_i {n(P[pp])} {n(P[nn])} 1', f'R{h}_i {h}_i 0 {a0_:g}', f'C{h}_i {h}_i 0 {1 / (2 * math.pi * gbw_):.6e}',
                              f'E{h} {n(P[o])} 0 {h}_i 0 1']
            if not has_rails:
                notes.append(f'{ref} op-amp linear (A0 {a0_:g}, GBW {gbw_:g}, no rails): add .subckt {val} to models or rails in map for clipping')
        else: open_.append(f'{ref} {typ}')
    if no_pole: notes.append(f'WARN op-amp card without A0 or GBW, the value of the kit is used (no source): {", ".join(no_pole)}')
    if missing: raise SystemExit('FAIL models missing in ' + str(models) + ': ' + ', '.join(missing))
    if models and os.path.exists(models):
        w = lib_gate(models, {x.upper() for t_, v_, _ in rows.values() for x in (t_, v_)} & (mods | set(subs)))
        if w: notes.append(w)
    nodes = {v for _, (_, _, p) in rows.items() for v in p.values()}
    for k, v in fx.items():
        if k in nodes and k not in gnd: L.append(f'V_{k} {k} 0 {v}')
    for ld in load:
        nn_, _, r = ld.partition('='); a, _, b = nn_.partition(','); ohm = check_sync.si(r) if r else None      # same checks and words as dk (gmk.dk.setup)
        if not a or not ohm or ohm <= 0: raise SystemExit(f'FAIL --load {ld!r} must be NODE[,NODE]=OHMS; example: --load OUT,0V=10k')
        off = [x for x in (a, b) if x and x not in nodes | gnd | {'0'}]
        if off: raise SystemExit(f'FAIL --load {ld!r}: no node {", ".join(off)} in the netlist, so nothing would be loaded; use a node name of {net}')
        L.append(f'RLOAD_{a} {n(a)} {n(b or "0")} {ohm}')
    L += [src, analysis, '.end']
    unk = set(sets) - used
    if unk: raise SystemExit(f'FAIL --set names not found: {", ".join(sorted(unk))}')
    unk_ovr = sorted(orig_k for uk, (orig_k, _) in ovr_map.items() if uk not in ovr_used)
    if unk_ovr: raise SystemExit(f'FAIL --override ref not found in netlist: {", ".join(unk_ovr)}')
    return '\n'.join(L), open_, notes

ALLOWED_NGBEHAVIOR = frozenset()


def _extract_ngbehavior_tokens(raw_val):
    cleaned = raw_val.replace('"', ' ').replace("'", ' ').replace(',', ' ').replace(';', ' ')
    return {tok.lower() for tok in cleaned.split() if tok and tok.lower() not in ('none', 'off')}


def parse_ngbehavior(log_text):
    """Parse active ngspice compatibility modes from stdout/stderr log text.

    Matches `Compatibility modes selected: ...`, `compatibility mode: ...`, and `ngbehavior = ...` lines
    while ignoring SPICE comment lines starting with `*` and neutral values (`none`, `off`)."""
    modes = set()
    if not log_text:
        return frozenset()
    for raw in log_text.splitlines():
        line = raw.strip()
        if not line or line.startswith('*'):
            continue
        m = re.search(r'(?i)\bcompatibility\s+modes?(?:\s+selected)?\s*[:=]\s*([^\r\n]+)', line)
        if m:
            modes.update(_extract_ngbehavior_tokens(m.group(1)))
            continue
        m = re.search(r'(?i)\bngbehavior\s*=\s*([^\r\n]+)', line)
        if m:
            modes.update(_extract_ngbehavior_tokens(m.group(1)))
    return frozenset(modes)


def guard_ngbehavior(log_text, allowed=None):
    """Fail closed if ngspice ran with any compatibility mode not in `allowed` (default: ALLOWED_NGBEHAVIOR)."""
    allowed_set = ALLOWED_NGBEHAVIOR if allowed is None else frozenset(m.lower() for m in allowed)
    modes = parse_ngbehavior(log_text)
    disallowed = sorted(modes - allowed_set)
    if disallowed:
        raise SystemExit(
            f'FAIL ngspice compatibility mode disallowed (ngbehavior): {", ".join(disallowed)} '
            f'(allowed: {", ".join(sorted(allowed_set)) or "none"})'
        )
    return modes


def _strip_inline_comment(line):
    """Line without its `; ...` or ` $ ...` comment. Inside quotes neither starts a comment (ngspice 42: `set x="a;b" ngbehavior=ps` sets the mode);
    a quote that is never closed keeps the rest of the line, so the guard still sees it."""
    return re.sub(r'''("(?:\\.|[^"\\])*(?:"|$)|'[^']*(?:'|$))|(?:;|(?<=\s)\$\s).*''', lambda m: m.group(1) or '', line)


def check_deck_ngbehavior(text, allowed=None):
    """Fail closed if a SPICE deck sets any ngbehavior compatibility mode not in `allowed`."""
    allowed_set = ALLOWED_NGBEHAVIOR if allowed is None else frozenset(m.lower() for m in allowed)
    modes = set()
    if text:
        for raw in text.splitlines():
            line = raw.strip()
            if not line or line.startswith('*'):
                continue
            m = re.search(r'(?i)\bngbehavior\s*=\s*([^\r\n]+)', _strip_inline_comment(line))
            if m:
                modes.update(_extract_ngbehavior_tokens(m.group(1)))
    found = frozenset(modes)
    disallowed = sorted(found - allowed_set)
    if disallowed:
        raise SystemExit(
            f'FAIL deck sets disallowed ngbehavior compatibility mode: {", ".join(disallowed)} '
            f'(allowed: {", ".join(sorted(allowed_set)) or "none"})'
        )
    return found


_REVIEW_FATAL_RE = re.compile(
    r'(?i)(?:'
    r'timestep too small'
    r'|run simulation(?:\(s\)|s)? aborted'
    r'|failed to converge'
    r'|no convergence'
    r'|singular matrix'
    r'|simulation aborted'
    r'|analysis aborted'
    r'|internal error'
    r'|doAnalyses:\s*.*failed'
    r')'
)


def review_job(log_text):
    """Post-run ngspice log reviewer. Fail closed on fatal solver/analysis messages."""
    if not log_text:
        return []
    bad = []
    for raw in log_text.splitlines():
        line = raw.strip()
        if not line or line.startswith('*') or line.lower().startswith(('circuit:', 'note:')):
            continue
        if _REVIEW_FATAL_RE.search(line):
            bad.append(line)
    if bad:
        raise SystemExit('FAIL ngspice review_job: ' + ' | '.join(bad[:10]))
    return []


def run_ngspice(text, workdir=None, allow_ngbehavior=None):
    """workdir: ngspice runs with cwd = workdir and a relative deck name, so `wrdata h.txt` has no path (an absolute path with a space, e.g. C:\\Users\\Nguyen Van A\\AppData\\Local\\Temp, breaks wrdata)."""
    import tempfile
    from gmk import cache as _gmk_cache
    check_deck_ngbehavior(text, allowed=allow_ngbehavior)
    ng = ngspice_bin()
    if not ng:
        print('NOT RUN: ngspice not installed (' + install_hint('ngspice') + ')', file=sys.stderr)
        sys.exit(EXIT_TOOL_ERROR)
    can_cache = _gmk_cache.enabled() and (workdir is None or not os.listdir(workdir))
    ckey = _gmk_cache.spice_cache_key(text, ngspice_id=_gmk_cache.tool_id(ng), base_dir=workdir) if can_cache else None
    if ckey:
        hit = _gmk_cache.get_dir('ngspice', ckey, required=('stdout.txt',))
        if hit:
            out_p = os.path.join(hit, 'stdout.txt')
            if os.path.isfile(out_p):
                with open(out_p, 'r', encoding='utf-8', errors='replace') as _fh:
                    cached_out = _fh.read()
                guard_ngbehavior(cached_out, allowed=allow_ngbehavior)
                review_job(cached_out)
                if workdir is not None:
                    for fn in os.listdir(hit):
                        if fn in ('_READY', 'stdout.txt'):
                            continue
                        src_f = os.path.join(hit, fn)
                        if os.path.isfile(src_f):
                            shutil.copy2(src_f, os.path.join(workdir, fn))
                return cached_out
    d = workdir or tempfile.mkdtemp(prefix='gmk_')
    try:
        p = os.path.join(d, 'x.cir')
        with open(p, 'w', encoding='utf-8') as _fh:
            _fh.write(text)
        r = run_cmd([ng, '-b', 'x.cir'], default_timeout=600.0, cwd=d, exit_on_error=True, mem=True)
        out = r.stdout + r.stderr
        guard_ngbehavior(out, allowed=allow_ngbehavior)
        review_job(out)
        if ckey:
            payload = {'stdout.txt': out.encode('utf-8', errors='replace')}
            for fn in os.listdir(d):
                if fn == 'x.cir':
                    continue
                fp = os.path.join(d, fn)
                if os.path.isfile(fp):
                    payload[fn] = fp
            _gmk_cache.put_dir('ngspice', ckey, payload)
        return out
    finally:
        if not workdir: shutil.rmtree(d, ignore_errors=True)


def tight(text):
    """the deck with a converged operating point: reltol 1e-4 leaves 1.6 mV on a 16 V rail, and 0.08 dB in an OTA stage."""
    return text.replace('reltol=1e-4', 'reltol=1e-7', 1).replace('vntol=1e-7', 'vntol=1e-9', 1)


def ac_run(text):
    """ngspice run of an `ac` deck whose last lines are `wrdata h.txt h` -> (f, complex h)."""
    import numpy as np, tempfile
    td = tempfile.mkdtemp(prefix='gmk_ac_')
    try:
        out = os.path.join(td, 'h.txt'); o = run_ngspice(tight(text), td)
        if not os.path.exists(out): raise SystemExit('FAIL ngspice:\n' + '\n'.join(l for l in o.splitlines() if 'rror' in l)[:800])
        d = np.loadtxt(out, ndmin=2)
    finally:
        shutil.rmtree(td, ignore_errors=True)
    return d[:, 0], d[:, 1] + 1j * d[:, 2]


SENS_PARAMS = {**_TUBE_CORE, **dict.fromkeys(('npn', 'pnp'), ('IS', 'BF', 'VAF')), **dict.fromkeys(('njf', 'pjf'), ('VTO', 'BETA', 'LAMBDA')),
               **dict.fromkeys(('nmos', 'pmos'), ('VTO', 'KP'))}      # --sens: the parameters that set gm, gain and output resistance


def _lib_scaled(text, model, par, k):
    """Library text with parameter `par` of the card .model `model` (and its + lines) times k."""
    import dk_engine as _dk
    out, on = [], False
    for l in text.splitlines():
        s = l.strip()
        if s and not s.startswith('*'):
            if not s.startswith('+'): f = s.replace('(', ' ').split(); on = len(f) > 1 and f[0].lower() == '.model' and f[1].upper() == model
            if on: l = re.sub(rf'(?i)\b({par}\s*=\s*)([^\s=(),;]+)', lambda m: f'{m.group(1)}{_dk._spice_num(m.group(2)) * k:.9g}', l)
        out.append(l)
    return '\n'.join(out) + '\n'


def _spice_sens(tol, freqs, base, net, board, sets, models, fx, gnd, load, src, an, overrides=None):
    """`spice ac --sens TOL`: the table of `gmk ac --sens` with every device at its .op point. Each part R/C/L, map fixture and main tube/transistor parameter
    is moved by +-TOL, one ngspice run each, at most os.cpu_count() at a time."""
    import tempfile
    from concurrent.futures import ThreadPoolExecutor
    import numpy as np, dk_engine as _dk
    from gmk.ac import sens_row, sens_table, sens_tol
    ks = (1 + sens_tol(tol), 1 - sens_tol(tol))
    deck = lambda lib=models, f=fx: spice_deck(net, board, sets, lib, f, gnd, load, src, an, overrides=overrides)[0]
    rows = {r: v for (b, r), v in audit_netlist.read(net)[0].items() if not board or b in (board, None)}
    text0 = deck(); lines = text0.split('\n'); jobs, idle = [], []        # jobs: (name, value, [deck at +tol, deck at -tol])
    for ref, (typ, _, _) in sorted(rows.items()):
        if not re.fullmatch(r'[RCL](_\w+)?|RHEOSTAT|TRIMMER', typ): continue
        i = next((i for i, l in enumerate(lines) if l.startswith(f'{typ[0].replace("T", "R")}{ref} ')), None)
        if i is None: continue
        head, _, v = lines[i].rpartition(' ')
        jobs.append((ref, float(v), ['\n'.join(lines[:i] + [f'{head} {float(v) * k!r}'] + lines[i + 1:]) for k in ks]))
    kc = [n for n in fx if n.endswith('_K') and rows.get(n[:-2], ('',))[0] == 'XFMR']      # coupling: K + 20 % is above 1, so the leakage 1 - K moves
    for name, v in fx.items():
        decks = [deck(f={**fx, name: 1 - (1 - v) * k if name in kc else v * k}) for k in ks]
        if decks[0] == text0: idle.append(name)
        else: jobs.append((name, v, decks))
    td = tempfile.mkdtemp(prefix='gmk_sens_')
    try:
        cards = _dk.parse_models(models) if models and os.path.exists(models) else {}
        for card in sorted({v.upper() for _, v, _ in rows.values()} & set(cards)):
            kind, p = cards[card]
            for par in SENS_PARAMS.get(kind, ()):
                if par not in p: continue
                libs = [os.path.join(td, f'{len(jobs)}{s}.lib') for s in 'pm']
                for path, k in zip(libs, ks):
                    with open(path, 'w', encoding='utf-8') as fh, open(models, encoding='utf-8', errors='replace') as src_: fh.write(_lib_scaled(src_.read(), card, par, k))
                jobs.append((f'{card}.{par}', p[par], [deck(lib=x) for x in libs]))
        def one(text):
            try: h = ac_run(text)[1]
            except SystemExit as e:
                if isinstance(e.code, int): raise                                     # tool missing, timeout, memory ceiling: said once, stop
                return None
            return [20 * math.log10(max(abs(x), 1e-30)) for x in h] if len(h) == len(freqs) and np.isfinite(h).all() else None
        ex = ThreadPoolExecutor(max_workers=os.cpu_count() or 1)
        try: got = list(ex.map(one, [t for j in jobs for t in j[2]]))
        finally: ex.shutdown(cancel_futures=True)
    finally:
        shutil.rmtree(td, ignore_errors=True)
    pairs = [(j, got[2 * i:2 * i + 2]) for i, j in enumerate(jobs)]
    sens_table([sens_row(name, v, freqs, base, dbs) for (name, v, _), dbs in pairs if None not in dbs], tol)
    if set(kc) - set(idle): print(f'# {" ".join(n for n in kc if n not in idle)}: the leakage 1 - K is moved, not K')
    fixed = [n for n in idle if fx[n] == (1 if n in kc else 0)]
    if fixed: print(f'# map rows at 0 or K = 1, a percentage does not move them: {" ".join(fixed)}')
    idle = [n for n in idle if n not in fixed]
    if idle: print(f'# map rows without effect on this deck, not moved: {" ".join(idle)}')
    names = [j[0] for j in jobs]; seen = {n.split('.')[0] for n in names}                # ref, map row REF_LM, card.PARAM
    rest = [r for r, (typ, val, _) in sorted(rows.items()) if typ not in ('SWITCH', 'TESTPOINT', 'EDGE', 'HEADER', 'SOCKET') and not {r, val.upper()} & seen and not any(n.startswith(r + '_') for n in names)]
    if rest: print(f'# parts not in the table: {" ".join(rest)} (open, a pot, or a part --sens has no parameter for: change its card or its map row by hand)')
    lost = [j[0] for j, dbs in pairs if None in dbs]
    if lost: raise SystemExit(f'FAIL --sens: ngspice gave no result with {", ".join(lost)} moved by {tol}; not in the table')


def _ac_configs(opt):
    """--config "A=SET;B=SET" (as `dk bridge`: --set gives the defaults) -> [(name, {REF: position}, set text)]; without --config one row, MAIN."""
    from gmk.dk.common import _merge_cfgs_set
    raw = [c.strip() for c in opt['--config'].split(';') if c.strip()]; names = [c.split('=', 1)[0] for c in raw]
    ex = 'example: --config "LOW=SW1=LO;HIGH=SW1=HI,P1=0.5"'
    for c in raw:
        if not re.fullmatch(r'[\w.+-]+=.*', c): fail(f'--config {c!r} must be NAME=SET, the name of letters, digits and _ . + -; {ex}')
    for n in names:
        if names.count(n) > 1: fail(f'--config: {n} is given twice; {ex}')
    return [(n, parse_sets(st, '--config'), st) for n, st in (c.split('=', 1) for c in _merge_cfgs_set(';'.join(raw), opt['--set']).split(';'))]


def _ac_table(opt, run, curve, sweep, head):
    """`spice ac --config .. --at ..`: one row per config, one column per frequency (each solved, not interpolated), gain in dB; --csv X.csv writes the --f curve of each config to X_<name>.csv."""
    if opt['--sens']: fail('--sens ranks the parts at one --set: run it without --config / --at')
    at = [num(x, '--at', '15,1000,30000', positive=True) for x in (opt['--at'] or '20,1000,20000').split(',')]
    lines, files = [], []
    for name, sets, st in _ac_configs(opt):
        opt['--set'] = st                                 # the csv header names the set of its own curve
        try:
            fr, h, open_, info = run(sets, [f'lin 1 {f:.12g} {f:.12g}' for f in at])
            if len(h) != len(at): raise SystemExit(f'FAIL ngspice gave {len(h)} of {len(at)} frequencies')
            if opt['--csv']:
                p, ext = os.path.splitext(opt['--csv']); files.append(f'{p}_{name}{ext}' if opt['--config'] else opt['--csv'])
                fc, hc, _, _ = run(sets, sweep)
                with open(files[-1], 'w', encoding='utf-8') as fh: fh.write('\n'.join(curve(info, fc, hc)) + '\n')
        except SystemExit as e:
            if opt['--config'] and isinstance(e.code, str): raise SystemExit(f'FAIL --config {name}: {e.code.removeprefix("FAIL ")}')
            raise
        lines.append(f'{name:10s} ' + ' '.join(f'{20 * math.log10(max(abs(x), 1e-30)):+11.3f}' for x in h))
    print('\n'.join([head, info, f'{"config":10s} ' + ' '.join(f'{f"{f:g} Hz":>11s}' for f in at), *lines]))
    print(f'=> spice ac {"WARN" if open_ else "OK"}: {opt["--in"]} -> {opt["--out"]}, gain in dB, {len(lines)} config(s) x {len(at)} frequencies' + (f' -> {" ".join(files)}' if files else '')
          + (f'; {len(open_)} part(s) NOT modelled, the figures ignore them: {", ".join(open_)}' if open_ else ''))


def _harm_res_dbc(a, b):
    """Residual |a - b| of two harmonic levels (dBc re fundamental), in dBc."""
    return 20.0 * math.log10(max(abs(10 ** (a / 20) - 10 ** (b / 20)), 1e-15))


def _harm_ok(a, b):
    """verify-cpp --oracle-spice harmonic gate: within 1.0 dB (ear table), or residual <= -70 dBc (10 dB under the H2 ear floor)."""
    return abs(a - b) <= 1.0 or _harm_res_dbc(a, b) <= -70.0


def ng_tran(o, path, t_tot):
    """Column 1 of a .tran wrdata file; FAIL if ngspice aborted or the data stop short of t_tot
    (ngspice writes the partial run after 'Timestep too small', which would otherwise be analysed as a result)."""
    import numpy as np
    bad = [l.strip() for l in o.splitlines() if 'aborted' in l or 'imestep too small' in l]
    if not os.path.exists(path) or bad: raise SystemExit('FAIL ngspice tran:\n' + '\n'.join(bad)[:800])
    d = np.loadtxt(path, ndmin=2)
    if len(d) < 2 or d[-1, 0] < t_tot * (1 - 1e-6): raise SystemExit(f'FAIL ngspice tran stopped at {d[-1, 0] if len(d) else 0:.6g} s of {t_tot:.6g} s')
    return d[:, 1]


def gr_measure(y, f, ppc, t_pre, t_atk, t_rel, lo_dbu, hi_dbu):
    """Measure steady-state GR (dB) and tau63 attack/release (ms) from modulated carrier y."""
    import numpy as np
    fs = f * ppc
    n_pre = int(round(t_pre * f))
    n_atk = int(round(t_atk * f))
    n_rel = int(round(t_rel * f))
    n_tot = min(len(y) // ppc, n_pre + n_atk + n_rel)
    blk = y[:n_tot * ppc].reshape(n_tot, ppc)
    rms = np.sqrt(np.mean(blk ** 2, axis=1))
    amp_lo = 0.7745966692414834 * (10.0 ** (lo_dbu / 20.0))
    amp_hi = 0.7745966692414834 * (10.0 ** (hi_dbu / 20.0))
    in_rms = np.empty(n_tot)
    in_rms[:min(n_pre, n_tot)] = amp_lo
    if n_tot > n_pre:
        in_rms[n_pre:min(n_pre + n_atk, n_tot)] = amp_hi
    if n_tot > n_pre + n_atk:
        in_rms[n_pre + n_atk:] = amp_lo
    gain_db = 20.0 * np.log10(np.maximum(rms, 1e-30) / in_rms)
    g0 = float(np.median(gain_db[max(0, n_pre // 2):n_pre]))
    gr_db = gain_db - g0
    a0, a1 = n_pre, min(n_pre + n_atk, n_tot)
    gr_ss = float(np.median(gr_db[a0 + max(1, (a1 - a0) * 3 // 4):a1]))
    # Attack tau63: 63.2% of gr_ss (gr_ss is negative for compression)
    tgt_atk = 0.6321205588 * gr_ss
    atk_seg = gr_db[a0:a1]
    idx_a = np.where(atk_seg <= tgt_atk if gr_ss < 0 else atk_seg >= tgt_atk)[0]
    tau_atk_ms = (float(idx_a[0]) + 0.5) / f * 1000.0 if len(idx_a) else float('nan')
    # Release tau63: recover 63.2% from gr_ss back toward 0 (i.e. remaining <= 0.367879 * gr_ss)
    r0 = a1
    rel_seg = gr_db[r0:n_tot]
    tgt_rel = 0.3678794412 * gr_ss
    idx_r = np.where(rel_seg >= tgt_rel if gr_ss < 0 else rel_seg <= tgt_rel)[0]
    tau_rel_ms = (float(idx_r[0]) + 0.5) / f * 1000.0 if len(idx_r) else float('nan')
    t_ms = (np.arange(n_tot) + 0.5) / f * 1000.0
    in_dbu = np.where(np.arange(n_tot) < n_pre, lo_dbu, np.where(np.arange(n_tot) < n_pre + n_atk, hi_dbu, lo_dbu))
    return dict(gr_ss_db=gr_ss, tau_atk_ms=tau_atk_ms, tau_rel_ms=tau_rel_ms, t_ms=t_ms, in_dbu=in_dbu, gain_db=gain_db, gr_db=gr_db)

def cmd_spice(a):
    """gmk.py spice deck|op|thd <net> [--board B] [--set K=V,..] [--override REF=VAL[,..]] [--models F] [--map sync_map.tsv[,..]] [--gnd 0V,GND]
         [--load A,B=24k] [--rs 150] [--in A[,B]] [--out C[,D]] [--f 1000] [--levels -10,0,10] [--per 30] [--ana 10] [--ppc 256] [--csv F] [--print N1,N2]
         ac: [--sens 20%] | [--config "A=SET;B=SET"] [--at 15,1000,30000]
         --ppc: max time step = 1/(f ppc). Solver-vs-solver tests use a step where both are converged (hard clipping: >= 2048)."""
    import numpy as np
    if len(a) < 2 or a[0] not in ('deck', 'op', 'thd', 'ac', 'gr'): usage_exit(cmd_spice.__doc__)
    mode, a = a[0], list(a[1:])
    opt = {'--board': None, '--set': '', '--models': None, '--map': '', '--gnd': '0V,GND', '--load': '', '--in': None, '--out': None,
           '--rs': '0', '--f': '1000', '--levels': '0', '--per': '30', '--ana': '10', '--csv': None, '--print': '', '--ppc': '256', '--opamp': '',
           '--override': None,
           '--lo': '-30', '--hi': '0', '--pre': '0.05', '--atk': '0.2', '--rel': '0.5', '--fs': '48000', '--os': '4', '--level': '0', '--dur': '0.05', '--bench-sec': '0.5'}
    if mode == 'ac': opt.update({'--sens': None, '--config': '', '--at': ''})
    raw_overrides = []
    i = 0
    while i < len(a):
        if a[i] == '--override' and (i == 0 or a[i - 1] not in opt):
            if i + 1 >= len(a): fail('--override needs a value, e.g. --override R1=2k (the command line ends after --override)')
            raw_overrides.append(a[i + 1]); del a[i:i + 2]; continue
        i += 1
    take_opts(a, opt)
    if raw_overrides: opt['--override'] = raw_overrides
    if opt['--override'] is not None: parse_overrides(opt['--override'])
    if len(a) != 1: usage_exit(cmd_spice.__doc__)
    if opt['--opamp']: register_opamps_from_spec(opt['--opamp'])
    net = a[0]; gnd = set(opt['--gnd'].split(','))
    sets = dict(kv.split('=', 1) for kv in opt['--set'].split(',') if kv)
    fx, st = fixtures([p for p in opt['--map'].split(',') if p])
    load = [x for x in opt['--load'].split(';') if x]
    ng = lambda x: ('0' if x in gnd else x) if x else None
    pin = [ng(x) for x in ((opt['--in'] or '').split(',') + [None])[:2]]
    rs = float(opt['--rs'] or 0); rs_txt = ''
    if rs and pin[0]:                                   # 0.15.3: source impedance split over the legs, same as dk (gmk.dk dk_setup RSRC)
        legs = [x for x in pin[:2] if x and x != '0']
        rs_txt = ''.join(f'R_GMKSRC{q} gmk_src{q} {x} {rs / len(legs):g}\n' for q, x in enumerate(legs))
        pin = [f'gmk_src{q}' for q in range(len(legs))] + [None]
    head = lambda: (f'# gmk {VERSION} spice {mode} | netlist {net} sha256 {sha(net, 8)} | set {opt["--set"] or "-"} | models '
                    f'{opt["--models"] or "-"} {sha(opt["--models"], 8) if opt["--models"] else ""} | map {opt["--map"] or "-"} | load {opt["--load"] or "-"} | rs {opt["--rs"]}')
    quiet = '\n'.join(f'V_IN{i} {x} 0 0' for i, x in enumerate(pin[:2]) if x and x != '0')
    if mode in ('deck', 'op'):
        an = '.op'
        all_nodes = []
        if mode == 'op' and not opt['--print']:           # N3 #8: no --print = every node the user named (netlist pin names, not gmk_src*), 60 at most
            rows_, err_ = audit_netlist.read(net)
            if err_: raise SystemExit('FAIL netlist structure:\n' + '\n'.join(err_))
            all_nodes = sorted({nd for (b_, _), (t_, _, p_) in rows_.items() if (not opt['--board'] or b_ in (opt['--board'], None)) and t_ not in ('TESTPOINT', 'EDGE', 'HEADER', 'SOCKET')
                                for nd in p_.values() if nd != '-' and not nd.startswith('?') and nd not in gnd and nd != '0'}, key=lambda x: (x.lower(), x))
        shown = ','.join(all_nodes[:60]) if all_nodes else opt['--print']
        if mode == 'op' and shown:
            an = '.control\nset numdgt=10\nop\n' + ''.join(f'print v({x})\n' for x in shown.split(',')) + '.endc'
        text, open_, notes = spice_deck(net, opt['--board'], sets, opt['--models'], fx, gnd, load, rs_txt + quiet, an, overrides=opt['--override'])
        if mode == 'deck': print(text); return
        semi = re.findall(r'(?m)^([QJMDB])(\S+?)((?:_BE|_F|_R)?) ', re.sub(r'(?ims)^\.subckt.*?^\.ends', '', text.split('.control')[0])) if '.control' in text else []
        text = text.replace('.endc', ''.join(f'print @{k}{r}{x}[{q}]\n' for k, r, x in semi if k != 'B' or x == '_R' for q in dict(D=('id', 'vd'), B=('i', 'v')).get(k, 'p')) + '.endc', 1)
        o = run_ngspice(tight(text))      # 0.16.26: 1e-4 x a 16 V rail = 1.6 mV, more than the 1 mV audit-diff asks
        print(head()); print(f'# OPEN (not modelled): {", ".join(open_) or "-"}'); [print('# ' + x) for x in notes]
        if not opt['--print'] and not all_nodes: print('# no named node in the netlist: nothing to print')
        for l in o.splitlines():
            if re.match(r'\s*v\(', l.lower()) or 'error' in l.lower(): print(l.strip())
        heat = {}; got_ = {k_.lower(): float(w) for k_, w in re.findall(r'(?mi)^@(\S+\]) = (\S+)', o)}      # [p] of an ngspice diode reads inf: id x vd
        for k, r, x in semi:
            g_ = lambda q: got_.get(f'{k}{r}{x}[{q}]'.lower(), 0.0); heat[r] = heat.get(r, 0.0) + abs(g_('id') * g_('vd') + g_('i') * g_('v') + g_('p'))
        if heat_warn(heat): print(heat_warn(heat))
        if len(all_nodes) > 60: print(f'({len(all_nodes) - 60} more; --print X to select)')
        got = set(re.findall(r'(?m)^\s*v\(([^)]*)\)\s*=', o.lower())); deck_ = set(re.sub(r'(?m)^\*.*$', '', text.split('.control')[0]).lower().replace('(', ' ').replace(')', ' ').replace(',', ' ').split()); lost = [x for x in shown.split(',') if x.strip() and x.strip().lower() not in got and x.strip() not in gnd | {'0'}]
        if lost and opt['--print'] and got:      # a node that only an open contact or a connector touches is in no line of the deck: nothing to read there, and nothing lost
            tch_ = {}
            for (b_, r_), (t_, _, p_) in audit_netlist.read(net)[0].items():
                if not opt['--board'] or b_ in (opt['--board'], None):
                    for nd in p_.values(): tch_.setdefault(nd.lower(), []).append(t_)
            idle = [x for x in lost if x.strip().lower() in tch_ and x.strip().lower() not in deck_ and all(t_ in ('SWITCH', 'DG411', 'DG412', 'DG413', 'TESTPOINT', 'EDGE', 'HEADER', 'SOCKET') for t_ in tch_[x.strip().lower()])]
            if idle: print(f'# not in the circuit at this --set (only open contacts and connectors): {" ".join(x.strip() for x in idle)}')
            lost = [x for x in lost if x not in idle]
        if lost and opt['--print']: raise SystemExit(f'FAIL spice op: no voltage for {", ".join(lost)}: not a node of this deck, or ngspice stopped (its own lines are above)')
        if shown and not got or re.search(r'(?mi)^\s*error\b|interrupted due to error', o): raise SystemExit('FAIL spice op: ngspice stopped with an error (its own lines are above)')
        if lost: print(f'# no voltage (part not modelled, so the node is not in the deck): {", ".join(lost)}')
        return
    if not opt['--in'] or not opt['--out']: sys.exit(f'FAIL {mode} needs --in and --out')
    po = [ng(x) for x in (opt['--out'].split(',') + [None])[:2]]
    expr = f'v({po[0]})-v({po[1]})' if (po[1] and po[1] != '0') else f'v({po[0]})'
    lin_vecs = f'v({po[0]}) v({po[1]})' if (po[1] and po[1] != '0') else f'v({po[0]})'
    if mode == 'ac':                                      # small-signal FR at the .op point: same csv as gmk ac
        f0, f1, nd = freq_range(opt['--f'] if ':' in opt['--f'] else '10:40000:48', example='10:40000:48')      # nd = points per decade
        dec = math.log10(f1 / f0)
        if nd * dec > MAX_FREQ_POINTS: fail(f'--f {opt["--f"]}: {nd} per decade over {dec:.1f} decades is more than {MAX_FREQ_POINTS} points; example: --f 10:40000:48')
        # ngspice steps by exp(ln(f1/f0) / floor(nd*decades)) of the printed ends: under one step that is a division by 0 and a sweep that never ends (--f 1000:1100:2, 13 GB; 1.2:12:1 is a hair under).
        # So the count is made on the printed ends, and up to one step (+1e-6 for the floating point) the ends are solved as two points.
        p0, p1 = f'{f0:.12g}', f'{f1:.12g}'
        sweep = [f'dec {nd} {p0} {p1}'] if nd * math.log10(float(p1) / float(p0)) >= 1 + 1e-6 else [f'lin 1 {x} {x}' for x in dict.fromkeys((p0, p1))]
        src = (f'V_IN0 {pin[0]} 0 dc 0 ac 0.5\nV_IN1 {pin[1]} 0 dc 0 ac 0.5 180' if (pin[1] and pin[1] != '0') else f'V_IN0 {pin[0]} 0 dc 0 ac 1')
        an = lambda sweeps: '.control\nset appendwrite\n' + ''.join(f'ac {x}\nlet h = {expr}\nwrdata h.txt h\n' for x in sweeps) + '.endc'
        def run(sets_, sweeps):
            text, open_, notes = spice_deck(net, opt['--board'], sets_, opt['--models'], fx, gnd, load, rs_txt + src, an(sweeps), overrides=opt['--override'])
            fr, h = ac_run(text)
            return fr, h, open_, f'# in {opt["--in"]} out {opt["--out"]} | .ac at the .op point | OPEN: {", ".join(open_) or "-"}' + (f' | {"; ".join(notes)}' if notes else '')
        def curve(info, fr, h):
            return [head(), info, 'f_hz,db,deg'] + [f'{f:.6g},{20 * math.log10(max(abs(x), 1e-30)):.5f},{math.degrees(cmath.phase(x)):.3f}' for f, x in zip(fr, h)]
        if opt['--config'] or opt['--at']: return _ac_table(opt, run, curve, sweep, head())
        fr, h, open_, info = run(sets, sweep)
        rows = curve(info, fr, h)
        txt = '\n'.join(rows) + '\n'
        if opt['--csv']:
            with open(opt['--csv'], 'w', encoding='utf-8') as _f:
                _f.write(txt)
        k = int(np.argmin(np.abs(fr - 1000)))
        print('\n'.join(rows[:2]) + f'\n1 kHz {20 * math.log10(max(abs(h[k]), 1e-30)):+.3f} dB' + (f' -> {opt["--csv"]}' if opt['--csv'] else ''))
        dbs_ = [20 * math.log10(max(abs(x), 1e-30)) for x in h]      # F1a: conclusion line before the CSV (same shape as `gmk ac`)
        print(f'=> spice ac {"WARN" if open_ else "OK"}: {opt["--in"]} -> {opt["--out"]} at 1 kHz {20 * math.log10(max(abs(h[k]), 1e-30)):+.3f} dB, {min(dbs_):+.3f}..{max(dbs_):+.3f} dB over {fr[0]:g}-{fr[-1]:g} Hz'
              + (f'; {len(open_)} part(s) NOT modelled, the figure ignores them: {", ".join(open_)}' if open_ else ''))
        if opt['--sens']: return _spice_sens(opt['--sens'], fr, dbs_, net, opt['--board'], sets, opt['--models'], fx, gnd, load, rs_txt + src, an(sweep), overrides=opt['--override'])
        if not opt['--csv']: print(txt[txt.index('f_hz'):], end='')
        return
    if mode == 'gr':
        import tempfile
        f = float(opt['--f']); ppc = int(opt['--ppc']) if opt['--ppc'] != 'auto' else max(64, math.ceil(48000 / f))
        lo, hi = float(opt['--lo']), float(opt['--hi'])
        t_pre, t_atk, t_rel = float(opt['--pre']), float(opt['--atk']), float(opt['--rel'])
        A_lo = math.sqrt(2) * 0.7745966692414834 * 10 ** (lo / 20)
        A_hi = math.sqrt(2) * 0.7745966692414834 * 10 ** (hi / 20)
        env_e = f'(time < {t_pre:g} ? {A_lo:g} : (time < {t_pre + t_atk:g} ? {A_hi:g} : {A_lo:g})) * sin(2 * {math.pi:.15g} * {f:g} * time)'
        src = (f'B_IN0 {pin[0]} 0 V={{0.5 * ({env_e})}}\nB_IN1 {pin[1]} 0 V={{-0.5 * ({env_e})}}' if (pin[1] and pin[1] != '0')
               else f'B_IN0 {pin[0]} 0 V={{{env_e}}}')
        td = tempfile.mkdtemp(prefix='gmk_gr_')
        try:
            out = os.path.join(td, 'y.txt'); dt = 1 / (f * ppc); t_tot = t_pre + t_atk + t_rel
            an = f'.tran {dt} {t_tot} 0 {dt}\n.control\nrun\nlinearize {lin_vecs}\nwrdata y.txt {expr}\n.endc'
            text, open_, notes = spice_deck(net, opt['--board'], sets, opt['--models'], fx, gnd, load, rs_txt + src, an, overrides=opt['--override'])
            o = run_ngspice(text, td)
            y = ng_tran(o, out, t_tot)
        finally:
            shutil.rmtree(td, ignore_errors=True)
        res = gr_measure(y, f, ppc, t_pre, t_atk, t_rel, lo, hi)
        out_l = [head(), f'# f {f:g} Hz | lo {lo:g} hi {hi:g} dBu | pre {t_pre:g} atk {t_atk:g} rel {t_rel:g} s | ppc {ppc}',
                 f'# gr_ss {res["gr_ss_db"]:.3f} dB | tau63_atk {res["tau_atk_ms"]:.2f} ms | tau63_rel {res["tau_rel_ms"]:.2f} ms',
                 't_ms,in_dbu,gain_db,gr_db']
        out_l += [f'{t:.3f},{idb:.2f},{gdb:.3f},{gr:.3f}' for t, idb, gdb, gr in zip(res['t_ms'], res['in_dbu'], res['gain_db'], res['gr_db'])]
        txt = '\n'.join(out_l) + '\n'
        if opt['--csv']:
            with open(opt['--csv'], 'w', encoding='utf-8') as _f:
                _f.write(txt)
        print('\n'.join(out_l[:3]) + (f' -> {opt["--csv"]}' if opt['--csv'] else ''))
        return
    f = float(opt['--f']); per, ana, ppc = int(opt['--per']), int(opt['--ana']), int(opt['--ppc'])
    rows = [head(), f'# f {f:g} Hz | in {opt["--in"]} out {opt["--out"]} | {per} periods, last {ana} analysed', 'in_dbu,out_dbu,gain_db,h2,h3,h4,h5,h6,h7']
    open_ = []; notes = []
    from gmk.inputs import levels as _levels
    for lev in _levels(opt['--levels']):
        A = math.sqrt(2) * 0.7746 * 10 ** (lev / 20)
        src = (f'V_IN0 {pin[0]} 0 dc 0 sin(0 {A / 2} {f})\nV_IN1 {pin[1]} 0 dc 0 sin(0 {-A / 2} {f})' if (pin[1] and pin[1] != '0')
               else f'V_IN0 {pin[0]} 0 dc 0 sin(0 {A} {f})')
        import tempfile
        td = tempfile.mkdtemp(prefix='gmk_thd_')
        try:
            out = os.path.join(td, 'y.txt'); dt = 1 / (f * ppc)
            an = f'.tran {dt} {per / f} 0 {dt}\n.control\nrun\nlinearize {lin_vecs}\nwrdata y.txt {expr}\n.endc'
            text, open_, notes = spice_deck(net, opt['--board'], sets, opt['--models'], fx, gnd, load, rs_txt + src, an, overrides=opt['--override'])
            o = run_ngspice(text, td)
            y = ng_tran(o, out, per / f); N = ana * ppc; y = y[-N:]; Y = np.abs(np.fft.rfft(y)) / N * 2
        finally:
            shutil.rmtree(td, ignore_errors=True)
        h = [Y[ana * k] for k in range(1, 8)]
        h0 = max(abs(h[0]), 1e-30)
        rows.append(f'{lev:g},{20 * math.log10(h0 / (math.sqrt(2) * 0.7746)):.3f},{20 * math.log10(h0 / A):.3f},'
                    + ','.join(f'{20 * math.log10(max(x, 1e-15) / h0):.2f}' for x in h[1:]))
    rows[1] += f' | OPEN: {", ".join(open_) or "-"}' + (f' | {"; ".join(notes)}' if notes else '')
    txt = '\n'.join(rows) + '\n'
    if opt['--csv']:
        with open(opt['--csv'], 'w', encoding='utf-8') as _f:
            _f.write(txt)
    print(txt, end='')
