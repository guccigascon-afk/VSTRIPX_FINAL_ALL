#!/usr/bin/env python3
"""check_deck.py — SPICE deck lint for Gear Mod Kit.

Checks:
  1. SPICE `1M` = milli trap:
     - Resistors (R...) with bare M/m (e.g. 1M, 2.2M, 10M, 4.7m) or uppercase Mohm FAIL
       because SPICE parses `M` as 1e-3 (milli), not 1e6 (megohm).
       Use `1Meg` for megohms or `10mohm` for explicit milliohms.
     - Capacitors/Inductors (C.../L...) with bare uppercase `M` (e.g. 10M) FAIL as ambiguous.
       Lowercase `m` (e.g. 4.7m) or explicit units (`1mH`, `1mF`) PASS.
  2. Pin-order / pin-count mismatch:
     - BJT (`.SUBCKT` or `Q...`): flags `{C, B, E}` permutations that are not `C B E`.
     - JFET (`.SUBCKT` or `J...`): flags `{D, G, S}` permutations that are not `D G S`.
     - Triode (`.SUBCKT` or `X...`): flags `{P, G, K}` or `{A, G, K}` permutations out of order,
       and checks `X...` call node order against the `.SUBCKT` definition (treating `A`==`P`).
     - Subcircuit / Op-amp instances (`X...`): checks pin count against `.SUBCKT` definitions
       in the deck and `--lib` (defaulting to `kit/models/audio_std.lib` if present), and checks
       common op-amp role-order swaps (e.g. `out` placed at pin 1 instead of pin 5).

Usage:
  python3 kit/tools/extra/check_deck.py <deck.cir> [--lib audio_std.lib]
"""
import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_TOOLS = os.path.normpath(os.path.join(_HERE, '..'))
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)
_DEFAULT_LIB = os.path.normpath(os.path.join(_HERE, '..', '..', 'models', 'audio_std.lib'))

# Resistor value patterns
_R_MEG_RE = re.compile(r'^\d+(?:\.\d+)?(?:[eE][+-]?\d+)?[Mm][Ee][Gg](?:[Oo][Hh][Mm]s?)?$')
_R_EXPLICIT_MILLI_RE = re.compile(r'^\d+(?:\.\d+)?(?:[eE][+-]?\d+)?m(?:[Oo][Hh][Mm]s?|\u03a9)$')
_R_M_TRAP_RE = re.compile(r'^\d+(?:\.\d+)?(?:[eE][+-]?\d+)?(?:[Mm]|M[Oo][Hh][Mm]s?)$')
# Cap/Inductor bare uppercase M trap (lowercase 1m, 1mH, 1mF allowed)
_LC_M_TRAP_RE = re.compile(r'^\d+(?:\.\d+)?(?:[eE][+-]?\d+)?M$')

# `1M` in any other place a value can stand: `R=1M`, `.5M`, `1M0`, `{2*1M}`, `.PARAM RG=1M`, `PARAMS: RGI=1M`. Not 1Meg, 1mil, 4mohm, K2M
_M_NUMBER = re.compile(r'(?<![\w.])(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?([mM])(?:\d+|[Oo][Hh][Mm]s?)?(?![A-Za-z\d])')
_ASSIGN = re.compile(r'([A-Za-z_]\w*)=(\{[^}]*\}|.*?)(?=[\s,]+[A-Za-z_]\w*=|\s*$)')
_R_NAME = re.compile(r'R(G\w?|K|P|A|L|\d+)?$', re.I)                       # parameters that are plainly resistances; `rise=1m`, `Rdson=17m` are meant as milli

_PIN_SYNONYMS = {
    'p': 'plate', 'a': 'plate', 'plate': 'plate', 'anode': 'plate',
    'g': 'grid', 'g1': 'grid', 'grid': 'grid',
    'k': 'cath', 'cath': 'cath', 'cathode': 'cath',
    'c': 'col', 'col': 'col', 'collector': 'col',
    'b': 'base', 'base': 'base',
    'e': 'emit', 'emit': 'emit', 'emitter': 'emit',
    'd': 'drain', 'drain': 'drain',
    's': 'src', 'src': 'src', 'source': 'src',
}

_OPAMP_ROLE_SYNONYMS = {
    'in_p': 'inp', 'inp': 'inp', 'in+': 'inp', 'noninv': 'inp', 'vp_in': 'inp', 'plus': 'inp',
    'in_m': 'inm', 'inm': 'inm', 'in-': 'inm', 'inv': 'inm', 'vm_in': 'inm', 'minus': 'inm',
    'vcc': 'vp', 'v+': 'vp', 'vdd': 'vp', 'vp': 'vp', 'pos': 'vp',
    'vee': 'vn', 'v-': 'vn', 'vss': 'vn', 'vn': 'vn', 'neg': 'vn',
    'out': 'out', 'vo': 'out', 'vout': 'out', 'output': 'out',
}

_SPICE_DIRECTIVE_RE = re.compile(
    r'^\.(?:subckt|ends|end|model|param|params|include|lib|control|endc|'
    r'tran|ac|dc|op|options?|global|save|print|plot|four|meas(?:ure)?|'
    r'step|temp|ic|nodeset|func|csparam|title|alter|tf|noise|sens|'
    r'disto|pz|probe|data|enddata|if|elseif|else|endif|foreach|while|repeat)\b',
    re.I,
)
_SPICE_ELEMENT_PREFIXES = frozenset('RCLVIQJMZDKSWTEFGHBNOUPAYX')
_SPICE_REF_RE = re.compile(r'^[A-Za-z][A-Za-z0-9_]*$')


def _is_spice_element_line(toks, subckts):
    if len(toks) < 3 or not _SPICE_REF_RE.match(toks[0]):
        return False
    ref = toks[0]
    head = ref[0].upper()
    if head not in _SPICE_ELEMENT_PREFIXES:
        return False
    if any(ch.isdigit() for ch in ref[1:]):
        return True
    if head in ('R', 'C', 'L') and len(toks) >= 4:
        val = toks[3]
        if val[:1].isdigit() or val[:1] in ('.', '{') or '=' in val:
            return True
    if head == 'X':
        if toks[-1].upper() in subckts or any('=' in t or t.lower().startswith('params:') for t in toks[2:]):
            return True
    return False


def _strip_inline_comment(line):
    return re.split(r';|\s\$', line, maxsplit=1)[0].strip()


def _joined_lines(text):
    """[(number of the first physical line, card)]: `+` lines joined to the card they continue, comments between them skipped."""
    out = []
    for i, raw in enumerate(text.replace('\r\n', '\n').splitlines(), start=1):
        s = raw.strip()
        if s[:1] == '+':
            k = next((k for k in range(len(out) - 1, -1, -1) if out[k][1].strip()[:1] not in ('', '*', ';')), None)
            if k is not None: out[k] = (out[k][0], _strip_inline_comment(out[k][1]) + ' ' + _strip_inline_comment(s[1:])); continue
        out.append((i, raw))
    return out


def _parse_subckts(text):
    """Return dict UPPER_NAME -> {'pins': [str, ...], 'roles': [str|None, ...], 'line': int}."""
    subckts = {}
    lines = text.replace('\r\n', '\n').splitlines()
    for lineno, raw in _joined_lines(text):
        idx = lineno - 1
        s = raw.strip()
        m = re.match(r'(?i)^\.subckt\s+(\S+)\s+(.*)$', s)
        if not m:
            continue
        name = m.group(1).upper()
        rest = _strip_inline_comment(m.group(2))
        pins = []
        for tok in rest.split():
            if tok.lower().startswith('params:') or '=' in tok:
                break
            pins.append(tok)
        # Inspect preceding comment block for TI-style op-amp CONNECTIONS header
        roles = [None] * len(pins)
        if len(pins) == 5:
            header = '\n'.join(lines[max(0, idx - 12):idx]).upper()
            if 'NON-INVERTING' in header and 'INVERTING' in header and 'POSITIVE POWER' in header and 'NEGATIVE POWER' in header and 'OUTPUT' in header:
                roles = ['inp', 'inm', 'vp', 'vn', 'out']
        subckts[name] = {'pins': pins, 'roles': roles, 'line': idx + 1}
    return subckts


def _check_val_m_trap(ref, val, lineno):
    kind = ref[0].upper()
    if kind == 'R':
        if _R_MEG_RE.match(val) or _R_EXPLICIT_MILLI_RE.match(val):
            return None
        if _R_M_TRAP_RE.match(val):
            return (
                f'line {lineno}: M_TRAP {ref} has value {val!r} '
                f'(SPICE parses M/m as 1e-3 ohm, not Megohm; use Meg for 1e6 or explicit mohm for 1e-3)'
            )
    elif kind in ('C', 'L'):
        if _LC_M_TRAP_RE.match(val):
            return (
                f'line {lineno}: M_TRAP {ref} has ambiguous value {val!r} '
                f'(SPICE parses uppercase M as milli 1e-3; use lowercase m with unit like 1mH/1mF or Meg for 1e6)'
            )
    return None


def _m_traps(ref, text, lineno, small_m):
    """small_m: a lowercase m is a trap too (a resistance); elsewhere only a bare uppercase M is, `C=1mF` and `LK=1m` are meant as milli."""
    return [f'line {lineno}: M_TRAP {ref} has value {m.group(0)!r} (SPICE reads M and m as 1e-3; write Meg for 1e6)'
            for m in _M_NUMBER.finditer(text) if m.group(1) == 'M' or (small_m and not re.search(r'm[Oo][Hh][Mm]s?$', m.group(0)))]


def _param_traps(where, text, lineno):
    if '=' not in text: return _m_traps(where, text, lineno, False)
    return [e for n, v in _ASSIGN.findall(re.sub(r'\s*=\s*', '=', text)) for e in _m_traps(f'{where} {n}', v, lineno, bool(_R_NAME.match(n)))]


def _check_three_pin_order(label, pins, lineno):
    low = [p.lower() for p in pins]
    if len(low) < 3:
        return None
    tri = low[:3]
    tri_set = set(tri)
    if tri_set == {'c', 'b', 'e'} and tri != ['c', 'b', 'e']:
        return f'line {lineno}: PIN_ORDER {label} uses {" ".join(pins[:3])} (expected SPICE BJT order: C B E)'
    if tri_set == {'d', 'g', 's'} and tri != ['d', 'g', 's']:
        return f'line {lineno}: PIN_ORDER {label} uses {" ".join(pins[:3])} (expected SPICE JFET order: D G S)'
    if tri_set == {'p', 'g', 'k'} and tri != ['p', 'g', 'k']:
        return f'line {lineno}: PIN_ORDER {label} uses {" ".join(pins[:3])} (expected triode order: P G K)'
    if tri_set == {'a', 'g', 'k'} and tri != ['a', 'g', 'k']:
        return f'line {lineno}: PIN_ORDER {label} uses {" ".join(pins[:3])} (expected triode order: A G K)'
    return None


def check_deck_text(text, lib_text=''):
    """Lint SPICE deck text and return list of error strings (empty = PASS)."""
    errors = []
    from gmk.spice import check_deck_ngbehavior
    try:
        check_deck_ngbehavior(text)
    except SystemExit as e:
        msg = str(e.code).strip()
        errors.append(msg[5:].strip() if msg.startswith('FAIL ') else (msg or 'disallowed ngbehavior'))
    subckts = {}
    if lib_text:
        subckts.update(_parse_subckts(lib_text))
    subckts.update(_parse_subckts(text))

    in_control = False
    has_non_comment = False
    has_spice_stmt = False
    for lineno, raw in _joined_lines(text):
        s = raw.strip()
        if not s or s.startswith('*') or s.startswith(';'):
            continue
        has_non_comment = True
        up = s.upper()
        if in_control:
            if up.startswith('.ENDC'):
                in_control = False
            continue
        if up.startswith('.CONTROL'):
            has_spice_stmt = True
            in_control = True
            continue
        if up.startswith('.SUBCKT '):
            has_spice_stmt = True
            m = re.match(r'(?i)^\.subckt\s+(\S+)\s+(.*)$', s)
            if m:
                name = m.group(1)
                pins = [t for t in _strip_inline_comment(m.group(2)).split() if '=' not in t and not t.lower().startswith('params:')]
                err = _check_three_pin_order(f'.SUBCKT {name}', pins, lineno)
                if err:
                    errors.append(err)
                errors += _param_traps(f'.SUBCKT {name}', _strip_inline_comment(m.group(2)), lineno)
            continue
        if up.startswith('.PARAM'):
            has_spice_stmt = True
            errors += _param_traps('.PARAM', _strip_inline_comment(s), lineno)
            continue
        if s.startswith('.'):
            if _SPICE_DIRECTIVE_RE.match(s):
                has_spice_stmt = True
            continue

        body = _strip_inline_comment(s)
        toks = body.split()
        if not toks:
            continue
        if _is_spice_element_line(toks, subckts):
            has_spice_stmt = True
        ref = toks[0]
        head = ref[0].upper()

        # 1. SPICE 1M = milli trap on passive components
        if head in ('R', 'C', 'L') and len(toks) >= 4:
            rest = re.sub(r'\s*=\s*', '=', body.split(None, 3)[3])
            err = _check_val_m_trap(ref, toks[3], lineno)
            if err:
                errors.append(err)
            else:                                                            # `R1 a b [model] value [key=value ...]`: the value, and `R=` / `C=` / `L=`
                own = [t for t in re.findall(r'(?:\w+=)?\{[^}]*\}|\S+', rest) if '=' not in t or t[:2].upper() == head + '=']
                errors += [e for t in own for e in _m_traps(ref, t.split('=', 1)[-1], lineno, head == 'R')][:1]
            continue

        # 2. BJT / JFET pin-order check on instance node names
        if head == 'Q' and len(toks) >= 5:
            err = _check_three_pin_order(ref, toks[1:4], lineno)
            if err:
                errors.append(err)
            continue
        if head == 'J' and len(toks) >= 5:
            err = _check_three_pin_order(ref, toks[1:4], lineno)
            if err:
                errors.append(err)
            continue

        # 3. Subcircuit instance pin count & pin order check
        if head == 'X' and len(toks) >= 3:
            errors += _param_traps(ref, body, lineno)
            # Strip trailing key=val parameters
            core = []
            for t in toks[1:]:
                if '=' in t or t.lower().startswith('params:'):
                    break
                core.append(t)
            if len(core) < 2:
                continue
            nodes, model_name = core[:-1], core[-1].upper()
            info = subckts.get(model_name)
            if info:
                exp_pins = info['pins']
                if len(nodes) != len(exp_pins):
                    errors.append(
                        f'line {lineno}: PIN_COUNT {ref} ({model_name}) has {len(nodes)} pins '
                        f'({", ".join(nodes)}), .SUBCKT expects {len(exp_pins)} ({", ".join(exp_pins)})'
                    )
                    continue
                # Check 3-pin tube/device role permutation vs .SUBCKT formal pins
                if len(nodes) == 3:
                    exp_roles = [_PIN_SYNONYMS.get(p.lower()) for p in exp_pins]
                    got_roles = [_PIN_SYNONYMS.get(n.lower()) for n in nodes]
                    if all(exp_roles) and all(got_roles) and set(exp_roles) == set(got_roles) and got_roles != exp_roles:
                        errors.append(
                            f'line {lineno}: PIN_ORDER {ref} ({model_name}) has {" ".join(nodes)}, '
                            f'expected {" ".join(exp_pins)}'
                        )
                        continue
                # Check op-amp role-order mismatch when header documented roles
                exp_op_roles = info.get('roles') or []
                if len(nodes) == 5 and all(exp_op_roles):
                    got_op_roles = [_OPAMP_ROLE_SYNONYMS.get(n.lower()) for n in nodes]
                    if all(got_op_roles) and set(got_op_roles) == set(exp_op_roles) and got_op_roles != exp_op_roles:
                        errors.append(
                            f'line {lineno}: PIN_ORDER {ref} ({model_name}) has {" ".join(nodes)} '
                            f'({got_op_roles}), expected {exp_op_roles}'
                        )
                        continue
            # Also catch standalone 3-pin swapped order even without .SUBCKT
            if len(nodes) == 3:
                err = _check_three_pin_order(f'{ref} ({model_name})', nodes, lineno)
                if err:
                    errors.append(err)

    if not has_non_comment:
        errors.append('EMPTY_DECK: deck contains no SPICE statements (empty or comments only)')
    elif not has_spice_stmt:
        errors.append('NON_SPICE: no recognizable SPICE elements or directives found')

    return errors


def check_deck_file(deck_path, lib_path=None):
    with open(deck_path, encoding='utf-8', errors='replace') as f:
        deck_text = f.read()
    lib_text = ''
    lp = lib_path if lib_path is not None else (_DEFAULT_LIB if os.path.isfile(_DEFAULT_LIB) else None)
    if lp:
        with open(lp, encoding='utf-8', errors='replace') as f:
            lib_text = f.read()
    return check_deck_text(deck_text, lib_text)


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if not a or '-h' in a or '--help' in a:
        print(__doc__.strip())
        return 0 if a else 2
    lib_path = None
    if '--lib' in a:
        i = a.index('--lib')
        if i + 1 >= len(a) or not a[i + 1].strip() or a[i + 1].startswith('-'):
            print('FAIL --lib requires a file path', file=sys.stderr)
            return 2
        lib_path = a[i + 1]
        del a[i:i + 2]
    if len(a) != 1:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    deck_path = a[0]
    if not os.path.isfile(deck_path):
        print(f'FAIL deck not found: {deck_path}', file=sys.stderr)
        return 2
    if lib_path and not os.path.isfile(lib_path):
        print(f'FAIL lib not found: {lib_path}', file=sys.stderr)
        return 2
    try:
        errors = check_deck_file(deck_path, lib_path)
    except OSError as e:
        print(f'FAIL cannot read input file: {e}', file=sys.stderr)
        return 1
    if errors:
        for e in errors:
            print(f'FAIL {e}', file=sys.stderr)
        print(f'FAIL check_deck: {len(errors)} issue(s) in {deck_path}', file=sys.stderr)
        return 1
    print(f'PASS check_deck: {deck_path}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
