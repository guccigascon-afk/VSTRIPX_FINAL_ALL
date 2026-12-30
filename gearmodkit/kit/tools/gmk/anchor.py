"""gmk.anchor — Layer 5 External Reality Anchor (`gmk.py anchor`).
Evaluates netlist (ac / dk op / dk thd / dk gr) against sourced public bench targets (`targets.tsv`)
with mandatory `holdout` rows and netlist/targets/DSP sha stamping."""
import shlex, json, math, os, re, sys
import audit_netlist
from decimal import Decimal, InvalidOperation
from gmk.core import (
    json_schema_v1, usage_exit,
    HERE, VERSION, dsp_stamp_line, find_ledger, gate_cfg, load_manifest, register_opamps_from_lib, run_cmd, sha,
)
from gmk.ac import _is_active_nl, elaborate, op_poles, signal_path, solve
from gmk.dk import dk_setup, dk_sweep, per_auto, thd_pct
from gmk.inputs import parse_sets
from gmk.spice import fixtures, gr_measure
import check_sync

METRICS = {'thd_pct', 'thd_max_pct', 'gr_db', 'out_dbu', 'tau_atk_ms', 'tau_rel_ms', 'fr_db', 'tp_v', 'wav_null_db', 'wav_fr_db'}
CEILINGS = {'thd_max_pct', 'wav_null_db', 'wav_fr_db'}   # target = a limit ("< 0.04 %"), not a rounded reading
ROLES = {'fit', 'holdout'}
GRADES = {'capture', 'ap_bench', 'service_manual', 'forum', 'spec_ceiling'}
COND_KEYS = {'board', 'set', 'close', 'in', 'out', 'load', 'rs', 'core', 'f', 'at', 'ref_f', 'ref_node', 'node', 'in_wav', 'out_wav', 'vfs', 'lo', 'pre', 'atk', 'rel'}      # everything evaluate_anchor reads; another key would be ignored without a word


def _parse_cond(cond_str):
    out = {}
    if not cond_str or cond_str.strip() == '-':
        return out
    for tok in cond_str.split(';'):
        t = tok.strip()
        if not t or t == '-':
            continue
        if '=' not in t:
            out[t] = ''
        else:
            k, v = t.split('=', 1)
            out[k.strip().lower()] = v.strip()
    return out


def _res_err(metric, tgt_s, step_s):
    """tol `res=<step>` -> problem or None. A step coarser than the last digit of `target` would widen the gate."""
    try: step, tgt = Decimal(step_s), Decimal(tgt_s)
    except InvalidOperation: return f'invalid tol res={step_s!r} (expected a number, e.g. res=1)'
    if not step.is_finite() or step <= 0: return f'tol res={step_s} must be finite > 0'
    if metric in CEILINGS: return f'tol res= has no meaning for {metric}: the target is a ceiling, not a rounded reading'
    last = Decimal(1).scaleb(min(tgt.as_tuple().exponent, 0)) if tgt.is_finite() else step
    return f'tol res={step_s} is coarser than the last digit of target {tgt_s}: at most res={last:f}' if step > last else None


def parse_targets(path, root='.', manifest=None, kit_ledger=None):
    """-> (rows, errors)"""
    if not os.path.isfile(path):
        return [], [f'targets file missing: {path}']
    rows, errs = [], []
    seen_ids = set()
    with open(path, encoding='utf-8', errors='replace') as _fh:
        raw_lines = _fh.readlines()
    for ln, raw in enumerate(raw_lines, 1):
        l = raw.rstrip('\r\n')
        if not l.strip() or l.lstrip().startswith('#'):
            continue
        c = [x.strip() for x in l.split('\t')]
        if len(c) < 10:
            errs.append(f'line {ln}: expected 10 tab-separated columns (id, metric, role, cond, in_dbu, target, tol, src_id, grade, note)')
            continue
        tid, metric, role, cond_s, in_s, tgt_s, tol_s, src_id, grade, note = c[:10]
        if any(c[10:]): errs.append(f'line {ln}: {len(c)} columns, 10 expected (a tab inside a field moves every column after it)')
        if not tid or tid in seen_ids:
            errs.append(f'line {ln}: missing or duplicate id {tid!r}')
        seen_ids.add(tid)
        if metric not in METRICS:
            errs.append(f'{tid}: unknown metric {metric!r}')
        if role not in ROLES:
            errs.append(f'{tid}: role {role!r} must be fit or holdout')
        if grade not in GRADES:
            errs.append(f'{tid}: grade {grade!r} must be one of {sorted(GRADES)}')
        try:
            tgt = float(tgt_s)
            if not math.isfinite(tgt):
                errs.append(f'{tid}: non-finite target {tgt_s!r}')
        except ValueError:
            errs.append(f'{tid}: non-numeric target {tgt_s!r}')
            tgt = 0.0
        if metric == 'gr_db' and tgt > 0.0:
            errs.append(f'{tid}: gr_db target must be <= 0 (gain reduction is negative dB, e.g. -4.2, got {tgt_s!r})')
        if metric in ('thd_pct', 'thd_max_pct', 'tau_atk_ms', 'tau_rel_ms') and tgt < 0.0:
            errs.append(f'{tid}: {metric} target {tgt_s!r} is negative')
        if not tol_s: errs.append(f'{tid}: empty tol (write - for the kit default)')
        t_chk = (tol_s or '-').strip()
        if t_chk.endswith('%') and metric in ('wav_null_db', 'wav_fr_db'):
            errs.append(f'{tid}: tol {tol_s!r}: {metric} is a limit in dB, a percentage has no meaning (it was added as dB)')
        if t_chk.startswith('res='):
            e_res = _res_err(metric, tgt_s, t_chk[4:])
            if e_res: errs.append(f'{tid}: {e_res}')
        elif t_chk != '-':
            t_body = t_chk[:-1] if t_chk.endswith('%') else t_chk
            try:
                t_val = float(t_body)
                if not math.isfinite(t_val) or t_val < 0.0:
                    errs.append(f'{tid}: tol {tol_s!r} must be finite >= 0')
            except ValueError:
                errs.append(f'{tid}: invalid tol {tol_s!r} (expected number, number%, res=<step>, or -)')
        in_dbu = None
        if in_s != '-':
            try:
                in_dbu = float(in_s)
                if not math.isfinite(in_dbu):
                    errs.append(f'{tid}: non-finite in_dbu {in_s!r}')
            except ValueError:
                errs.append(f'{tid}: non-numeric in_dbu {in_s!r}')
        if metric in ('wav_null_db', 'wav_fr_db') and grade != 'capture':
            errs.append(f'{tid}: metric {metric} requires grade=capture (got {grade!r})')
        if metric in ('thd_pct', 'thd_max_pct', 'gr_db', 'out_dbu', 'tau_atk_ms', 'tau_rel_ms') and in_dbu is None:
            errs.append(f'{tid}: metric {metric} requires numeric in_dbu')
        cond_d = _parse_cond(cond_s)
        keys = [t.partition('=')[0].strip().lower() for t in cond_s.split(';') if t.strip() not in ('', '-')]
        bad_k = sorted(set(keys) - COND_KEYS)
        if bad_k: errs.append(f'{tid}: unknown cond key {", ".join(bad_k)} (known: {", ".join(sorted(COND_KEYS))})')
        if len(set(keys)) != len(keys): errs.append(f'{tid}: cond names {", ".join(sorted({k for k in keys if keys.count(k) > 1}))} twice')
        if cond_d.get('at', 'in').lower() not in ('in', 'out'): errs.append(f'{tid}: cond at={cond_d["at"]!r} must be in or out')
        if cond_d.get('core', 'on') not in ('on', 'off'): errs.append(f'{tid}: cond core={cond_d["core"]!r} must be on or off')
        if 'set' in cond_d:
            try: parse_sets(cond_d['set'])
            except SystemExit as e: errs.append(f'{tid}: cond set={cond_d["set"]!r}: {e.code}')
        if metric == 'out_dbu' and cond_d.get('at', '').lower() == 'out':
            errs.append(f'{tid}: at=out sets the level that out_dbu measures, the row would always pass: give in_dbu at the input')
        for ck in ('f', 'ref_f', 'lo', 'pre', 'atk', 'rel', 'vfs', 'rs'):
            if ck in cond_d:
                try:
                    cv = float(cond_d[ck])
                    if not math.isfinite(cv) or (ck in ('f', 'ref_f', 'pre', 'atk', 'rel', 'vfs') and cv <= 0.0) or (ck == 'rs' and cv < 0.0):
                        errs.append(f'{tid}: cond {ck}={cond_d[ck]!r} out of valid range')
                except ValueError:
                    errs.append(f'{tid}: non-numeric cond {ck}={cond_d[ck]!r}')
        if not src_id or src_id == '-':
            errs.append(f'{tid}: missing src_id')
        elif (manifest is not None or kit_ledger is not None):
            m_ok = (manifest and src_id in manifest) or (kit_ledger and src_id in kit_ledger)
            if not m_ok:
                errs.append(f'{tid}: src_id={src_id!r} not in sources/manifest.tsv (Project or kit)')
            elif ((manifest or {}).get(src_id) or (kit_ledger or {}).get(src_id))['kind'] == 'excerpt':
                errs.append(f'{tid}: src_id={src_id!r} is an excerpt (kind=excerpt), not an opened document: open the source, then `gmk.py sources add {src_id} <file> --page <N>`')
        rows.append({
            'id': tid, 'metric': metric, 'role': role, 'cond': cond_d,
            'cond_raw': cond_s, 'in_dbu': in_dbu, 'target': tgt, 'tol_raw': tol_s,
            'src_id': src_id, 'grade': grade, 'note': note,
        })
    if not rows:
        errs.append('targets.tsv has 0 data rows')
    elif not any(r['role'] == 'holdout' for r in rows):
        errs.append('targets.tsv has 0 holdout rows (at least 1 role=holdout point required)')
    return rows, errs


NOT_MEASURED = 'not judged'


def _tol_check(metric, meas, target, tol_raw):
    """-> (passed, delta, tol, note)"""
    t_str = (tol_raw or '-').strip()
    if not math.isfinite(meas) or meas < 0.0 and metric in ('thd_pct', 'thd_max_pct'): return False, f'{meas:g}', NOT_MEASURED, 'no such value can be measured'
    if t_str.endswith('%') and metric in ('wav_null_db', 'wav_fr_db'): return False, f'{meas:g}', NOT_MEASURED, f'tol {t_str}: a limit in dB takes no percentage'
    if t_str.startswith('res='):      # max(kit default, half a step)
        ok, d_s, t_s, note = _tol_check(metric, meas, target, '-')
        half = float(t_str[4:]) / 2.0; off = abs(meas - target); ok = ok or off <= half
        return ok, d_s, f'{t_s}, or half of {t_str}', note if ok else f'published number rounded to {t_str[4:]}: covers +-{half:g}, outside by {off - half:.2g}'
    is_pct = t_str.endswith('%')
    t_num = None if t_str == '-' else float(t_str[:-1] if is_pct else t_str)

    if metric == 'thd_pct':
        m_dbc = 20.0 * math.log10(max(meas, 1e-9) / 100.0)
        t_dbc = 20.0 * math.log10(max(target, 1e-9) / 100.0)
        if m_dbc <= -72.0 and t_dbc <= -72.0:
            return True, f'{m_dbc - t_dbc:+.2f} dB', 'floor -72 dBc', 'BỎ QUA (< -72 dBc)'
        if is_pct:
            rel = abs(meas - target) / max(abs(target), 1e-9) * 100.0
            return rel <= t_num, f'{rel:.1f}%', f'{t_num:g}%', ''
        tol_db = 1.5 if t_num is None else t_num
        diff = m_dbc - t_dbc
        return abs(diff) <= tol_db, f'{diff:+.2f} dB', f'±{tol_db:g} dB', ''

    if metric == 'thd_max_pct':
        ceil = target * (1.0 + t_num / 100.0) if is_pct else (target + (t_num or 0.0))
        ok = meas <= ceil
        return ok, f'{meas - target:+.4g}%', f'<= {ceil:g}%', ''

    if metric in ('gr_db', 'out_dbu', 'fr_db'):
        tol = (abs(target) * t_num / 100.0) if is_pct else (0.5 if t_num is None else t_num)
        diff = meas - target
        return abs(diff) <= tol, f'{diff:+.3f} dB', f'±{tol:g} dB', ''

    if metric in ('tau_atk_ms', 'tau_rel_ms'):
        if is_pct or t_num is None:
            pct = 20.0 if t_num is None else t_num
            rel = abs(meas - target) / max(abs(target), 1e-9) * 100.0
            return rel <= pct, f'{rel:.1f}%', f'±{pct:g}%', ''
        diff = meas - target
        return abs(diff) <= t_num, f'{diff:+.2f} ms', f'±{t_num:g} ms', ''

    if metric == 'wav_null_db':
        lim = target + (t_num or 0.0)
        ok = meas <= lim
        return ok, f'{meas - target:+.2f} dB', f'<= {lim:g} dB', ''

    if metric == 'wav_fr_db':
        lim = target + (t_num or 0.0)
        ok = meas <= lim
        return ok, f'{meas - target:+.3f} dB', f'<= {lim:g} dB', ''

    tol = (abs(target) * t_num / 100.0) if is_pct else (max(0.1, 0.05 * abs(target)) if t_num is None else t_num)
    diff = meas - target
    return abs(diff) <= tol, f'{diff:+.4f} V', f'±{tol:.3g} V', ''


def _load_and_source(rows, load, rs, src, gnd, gnd_txt):
    """Elements that --load / cond `load` and --rs / cond `rs` add to a linear circuit: the same ones as dk.setup. (fr_db used to read both and use neither.)"""
    known = gnd | {n for _t, _v, p in rows.values() for n in p.values()}; out = []
    for ld in [x for x in (load or '').split(';') if x]:
        nn, _, r = ld.partition('='); a_, _, b_ = nn.partition(','); ohm = check_sync.si(r) if r else None
        if not a_ or not ohm or ohm <= 0: sys.exit(f'FAIL load {ld!r} must be NODE[,NODE]=OHMS; example: OUT,0V=10k')
        off = [n for n in (a_, b_) if n and n not in known]
        if off: sys.exit(f'FAIL load {ld!r}: no node {", ".join(off)} in the netlist, so nothing would be loaded')
        out.append(('R', 'RLOAD', a_, b_ or gnd_txt.split(',')[0], ohm))
    try: r_s = float(rs or 0)
    except ValueError: r_s = math.nan
    if not (math.isfinite(r_s) and r_s >= 0): sys.exit(f'FAIL rs {rs!r} must be a number of ohms >= 0')
    legs = [n for n in src if n]
    return out + [('R', f'RSRC{q}', f'SRC{q}', n, r_s / len(legs)) for q, n in enumerate(legs) if r_s]


def _load_targets(targets_path, root):
    """-> (rows, errors), checked against both source ledgers"""
    manifest, m_errs = ({}, [])
    src_p = os.path.join(root, 'sources', 'manifest.tsv')
    if os.path.isfile(src_p):
        manifest, m_errs = load_manifest(src_p, root)
    kit_ledger = load_manifest(os.path.join(HERE, 'sources', 'manifest.tsv'), HERE)[0]

    rows, t_errs = parse_targets(targets_path, root, manifest if os.path.isfile(src_p) else None, kit_ledger)
    return rows, list(m_errs) + list(t_errs)


def evaluate_anchor(net, targets_path, opt):
    """-> result dict"""
    root = opt['--root']
    rows, errs = _load_targets(targets_path, root)
    if errs:
        return {'ok': False, 'errors': errs, 'results': [], 'assumptions': []}
    if opt.get('only_role'): rows = [r for r in rows if r['role'] == opt['only_role']]      # the steps of fit-physical

    base_sets = opt['--set']
    base_close = opt['--close']
    base_gnd = opt['--gnd']
    base_board = opt['--board']
    base_in = opt['--in']
    base_out = opt['--out']
    base_models = opt['--models']
    base_map = opt['--map']
    base_load = opt['--load']
    base_rs = opt['--rs']
    base_core = opt['--core']

    assumptions = []
    if not base_load and not any('load' in r['cond'] for r in rows):
        assumptions.append('load: unloaded (no --load or cond load= specified)')

    def merged_set(cond):
        parts = [x for x in (base_sets, cond.get('set', '')) if x]
        return ','.join(parts)

    ac_cache = {}
    op_cache = {}
    gr_cache = {}
    wav_cache = {}
    thd_groups = {}
    row_meta = {}

    for r in rows:
        c = r['cond']
        m = r['metric']
        b = c.get('board', base_board)
        s = merged_set(c)
        cl = c.get('close', base_close)
        ni = c.get('in', base_in)
        no = c.get('out', base_out)
        ld = c.get('load', base_load)
        rs = c.get('rs', base_rs)
        core = c.get('core', base_core)
        f_hz = float(c.get('f', '1000'))
        if 'f' not in c and m in ('thd_pct', 'thd_max_pct', 'gr_db', 'out_dbu', 'tau_atk_ms', 'tau_rel_ms'):
            assumptions.append(f'{r["id"]}: assumed f=1000 Hz')

        if m in ('thd_pct', 'thd_max_pct', 'out_dbu'):
            if not ni or not no:
                errs.append(f'{r["id"]}: {m} needs --in and --out (CLI or cond)')
                continue
            at_mode = c.get('at', 'in').lower()
            key = (b, s, cl, ni, no, ld, rs, core, f_hz, at_mode, '128' if m == 'out_dbu' and 'ref_f' in c else 'auto')
            thd_groups.setdefault(key, []).append(r)
            row_meta[r['id']] = key
            if key[10] != 'auto': thd_groups.setdefault(key[:8] + (float(c['ref_f']), *key[9:]), []).append(r)

    if errs:
        return {'ok': False, 'errors': errs, 'results': [], 'assumptions': sorted(set(assumptions))}

    thd_vals, short = {}, {}
    for key, grp in thd_groups.items():
        b, s, cl, ni, no, ld, rs, core, f_hz, at_mode, ppc = key
        dk_opt = {
            '--board': b, '--set': s, '--close': cl, '--gnd': base_gnd, '--map': base_map,
            '--models': base_models, '--load': ld, '--in': ni, '--out': no,
            '--f': str(f_hz), '--per': 'auto', '--ana': '10', '--ppc': ppc,
            '--rs': str(rs), '--core': core, '--at': no if at_mode == 'out' else '',
            '--linearize': '', '--fit': opt.get('--fit', ''),
        }
        S = dk_setup(net, dk_opt)
        per = per_auto(f_hz, 'auto')
        at = (dk_opt['--at'].split(',') + [None])[:2] if dk_opt['--at'] else None
        levels = sorted({r['in_dbu'] for r in grp})
        if at:      # from the gain at -60 dBu, not while it clips
            sweep = []; g0 = dk_sweep(S, [-60.0], per, 10)[0][2]
            for lv in levels:
                x, slope, last = lv - g0, 1.0, None
                for _ in range(8):
                    row = dk_sweep(S, [lv], per, 10, None, [math.sqrt(2) * 0.7746 * 10 ** (x / 20)])[0]
                    if last: slope = (row[1] - last[1]) / (x - last[0])
                    if abs(row[1] - lv) < 0.05 or slope < 0.03: break
                    last = (x, row[1]); x += max(-20.0, min(20.0, (lv - row[1]) / slope))
                if abs(row[1] - lv) > 0.3: short[(key, lv)] = row[1]
                sweep.append(row)
        else: sweep = dk_sweep(S, levels, per, 10)
        if S['model'].stats['fail'] or not S['model'].dc_ok or S['unsup']:
            errs.append(f'dk sweep failed or non-convergent at f={f_hz:g}, set={s or "-"}')
        for lv, od, _g, h, settled, _amp in sweep:
            thd_vals[(key, lv)] = (thd_pct(h), od, settled)

    if errs:
        return {'ok': False, 'errors': errs, 'results': [], 'assumptions': sorted(set(assumptions))}

    results = []
    gnd_set = set(base_gnd.split(','))
    fx = dict(fixtures([p for p in base_map.split(',') if p])[0]) if base_map else {}
    for kv in [x for x in opt.get('--fit', '').split(',') if x]:
        k_, _, v_ = kv.partition('='); fx[k_] = float(v_)

    for r in rows:
        c = r['cond']
        m = r['metric']
        b = c.get('board', base_board)
        s = merged_set(c)
        cl = c.get('close', base_close)
        ni = c.get('in', base_in)
        no = c.get('out', base_out)
        ld = c.get('load', base_load)
        rs = c.get('rs', base_rs)
        core = c.get('core', base_core)

        if m in ('thd_pct', 'thd_max_pct', 'out_dbu'):
            t_p, o_d, settled = thd_vals[(row_meta[r['id']], r['in_dbu'])]
            meas = o_d if m == 'out_dbu' else t_p
            if m == 'out_dbu' and 'ref_f' in c: meas -= thd_vals[(row_meta[r['id']][:8] + (float(c['ref_f']), *row_meta[r['id']][9:]), r['in_dbu'])][1]
            if not settled:
                assumptions.append(f'{r["id"]}: harmonic window >0.3 dB unsettled')
        elif m == 'fr_db':
            if not ni or not no:
                errs.append(f'{r["id"]}: fr_db needs --in and --out')
                continue
            f_hz = float(c.get('f', '1000'))
            ref_f = float(c['ref_f']) if 'ref_f' in c else None
            ref_node = c.get('ref_node')

            def _ac_gain_db(in_s, out_s, freq_list):
                k_ac = (b, s, cl, in_s, out_s, ld, str(rs), core)
                if k_ac not in ac_cache:
                    sets_d = parse_sets(s)
                    register_opamps_from_lib(base_models)
                    el, open_, _ = elaborate(net, b, sets_d, [x for x in cl.split(',') if x], gnd_set, fx or None)
                    pair = lambda x: (x.split(',') + [None])[:2]
                    src_p, dst_p = pair(in_s), pair(out_s)
                    rows_n = {r_: v_ for (_b, r_), v_ in audit_netlist.read(net)[0].items() if not b or _b in (b, None)}
                    el = el + _load_and_source(rows_n, ld, rs, src_p, gnd_set, base_gnd)
                    if float(rs or 0): src_p = [n and f'SRC{q}' for q, n in enumerate(src_p)]
                    fset, on_path = signal_path(el, src_p, dst_p, gnd_set)
                    non_gnd = [n for n in dst_p if n and n not in gnd_set]
                    reached = any(n in fset for n in non_gnd)
                    all_reached = bool(non_gnd) and all(n in fset for n in non_gnd)
                    scope = on_path if all_reached else fset; off_ = {o_.split()[0] for o_ in open_}
                    act_ = {r_: t_ for r_, (t_, _m, p_) in rows_n.items() if t_ in ('NPN', 'PNP', 'NJF', 'PJF', 'NMOS', 'PMOS', 'TRIODE', 'PENTODE') or _is_active_nl(t_) and r_ in off_}      # off_: an op-amp that ac does solve is not open
                    act_ = {r_: t_ for r_, t_ in act_.items() if set(rows_n[r_][2].values()) & scope}
                    if act_ and set(act_.values()) <= {'D', 'DIODE', 'ZENER', 'LED'} and reached:      # a clipper: open is right at rest only when no DC current flows, so the DK model linearised at its DC point is asked
                        from gmk.audit import small_signal_db
                        live = lambda pair_: ','.join(n_ for n_ in pair_.split(',') if n_ and n_ not in gnd_set)      # a ground leg is no node of dk
                        ac_cache[k_ac] = lambda fl: small_signal_db(net, {'--board': b, '--set': s, '--close': cl, '--gnd': base_gnd, '--map': base_map, '--models': base_models, '--load': ld, '--in': live(in_s), '--out': live(out_s),
                                                                    '--f': '1000', '--rs': str(rs), '--core': core, '--linearize': '', '--fit': opt.get('--fit', '')}, fl, as_given=True)[0]
                        return ac_cache[k_ac](freq_list)
                    if act_:
                        sys.exit(f'FAIL {r["id"]}: fr_db runs the linear solver, which leaves {", ".join(sorted(act_))} OPEN. Use metric `out_dbu` with ref_f=<Hz> (in_dbu -60) or in=<node>;out=<node> at a level below clip.')
                    if not reached:
                        return None
                    ac_cache[k_ac] = (el, src_p, dst_p)
                if callable(ac_cache[k_ac]): return ac_cache[k_ac](freq_list)
                el, src_p, dst_p = ac_cache[k_ac]
                H, _ = solve(el, src_p, dst_p, freq_list, gnd_set, op_poles(net, b, base_models)[0])
                return [20.0 * math.log10(max(abs(h), 1e-30)) for h in H]

            fs = [f_hz, ref_f] if ref_f is not None else [f_hz]
            vals = _ac_gain_db(ni, no, fs)
            if vals is None:
                errs.append(f'{r["id"]}: --out {no} not reached from --in {ni}')
                continue
            g_db = vals[0] - vals[1] if ref_f is not None else vals[0]
            if ref_node:
                rvals = _ac_gain_db(ni, ref_node, [f_hz])
                if rvals is None:
                    errs.append(f'{r["id"]}: ref_node {ref_node} not reached from --in {ni}')
                    continue
                g_db -= rvals[0]
            meas = g_db
        elif m == 'tp_v':
            node = c.get('node', '')
            if not node:
                errs.append(f'{r["id"]}: tp_v requires cond `node=<NODE>`')
                continue
            op_key = (b, s, cl, ld, rs, core, ni, no)      # the --in node is held at 0 V by the source, with rs=0 as well
            if op_key not in op_cache:
                dk_opt = {
                    '--board': b, '--set': s, '--close': cl, '--gnd': base_gnd, '--map': base_map,
                    '--models': base_models, '--load': ld, '--in': ni, '--out': no,
                    '--f': '1000', '--ppc': 'auto', '--rs': str(rs), '--core': core,
                    '--linearize': '', '--fit': opt.get('--fit', ''),
                }
                S = dk_setup(net, dk_opt, prune_dead=False)
                x, ok_dc = S['model'].dc()
                if not ok_dc or S['unsup']:
                    errs.append(f'{r["id"]}: dk op failed to converge')
                    continue
                op_cache[op_key] = (S, x)
            S, x = op_cache[op_key]
            if node in gnd_set:
                meas = 0.0
            elif node not in S['m']['nodes']:
                errs.append(f'{r["id"]}: tp_v node {node!r} not found in circuit')
                continue
            else:
                meas = float(x[S['m']['nodes'][node]])
        elif m in ('wav_null_db', 'wav_fr_db'):
            if not ni or not no:
                errs.append(f'{r["id"]}: {m} needs --in and --out')
                continue
            in_w = c.get('in_wav', '')
            out_w = c.get('out_wav', '')
            if not in_w or not out_w:
                errs.append(f'{r["id"]}: {m} requires cond in_wav=<path>;out_wav=<path>')
                continue
            in_wp = in_w if os.path.isfile(in_w) else os.path.join(root, in_w)
            out_wp = out_w if os.path.isfile(out_w) else os.path.join(root, out_w)
            if not os.path.isfile(in_wp) or not os.path.isfile(out_wp):
                errs.append(f'{r["id"]}: missing capture wav ({in_w} / {out_w})')
                continue
            vfs = float(c.get('vfs', '1.0'))
            wk = (b, s, cl, ni, no, ld, rs, core, os.path.abspath(in_wp), os.path.abspath(out_wp), vfs, opt.get('--fit', ''))
            if wk not in wav_cache:
                import numpy as np
                from gmk.ear import wav as _ear_wav, align as _ear_align, shift as _ear_shift
                fs_in, x_in = _ear_wav(in_wp)
                fs_out, y_ref = _ear_wav(out_wp)
                if fs_in != fs_out:
                    errs.append(f'{r["id"]}: in_wav fs {fs_in} != out_wav fs {fs_out}')
                    continue
                dk_opt = {
                    '--board': b, '--set': s, '--close': cl, '--gnd': base_gnd, '--map': base_map,
                    '--models': base_models, '--load': ld, '--in': ni, '--out': no,
                    '--f': '1000', '--ppc': 'auto', '--rs': str(rs), '--core': core,
                    '--linearize': '', '--fit': opt.get('--fit', ''),
                }
                S = dk_setup(net, dk_opt)
                S['model'].set_fs(float(fs_in))
                y_dut = S['model'].run(np.asarray(x_in, dtype=np.float64) * vfs) / vfs
                if S['model'].stats['fail'] or not S['model'].dc_ok or S['unsup']:
                    errs.append(f'{r["id"]}: dk run failed or non-convergent for {m}')
                    continue
                n_min = min(len(y_dut), len(y_ref))
                a_ref = np.asarray(y_ref[:n_min], dtype=np.float64)
                b_dut = np.asarray(y_dut[:n_min], dtype=np.float64)
                if not n_min or not np.isfinite(a_ref).all() or not np.isfinite(b_dut).all():
                    errs.append(f'{r["id"]}: {m}: the capture or the model output is empty or holds NaN/inf')
                    continue
                if np.std(a_ref) <= 1e-6 * np.abs(a_ref).max():
                    errs.append(f'{r["id"]}: {m}: {out_w} holds silence or DC only, nothing to compare')
                    continue
                if not b_dut.any():                            # was a crash in ear.align
                    errs.append(f'{r["id"]}: {m}: the model gives no output at {no}')
                    continue
                lag, gain = _ear_align(a_ref, b_dut)
                if gain <= 0.0:
                    errs.append(f'{r["id"]}: inverted polarity detected in {m} (gain={gain:.4g})')
                    continue
                a_al, b_al = _ear_shift(a_ref, b_dut, lag, abs(gain))
                a_al = a_al - np.mean(a_al); b_al = b_al - np.mean(b_al)
                rms_a = max(float(np.sqrt(np.mean(a_al ** 2))), 1e-30)
                rms_e = max(float(np.sqrt(np.mean((b_al - a_al) ** 2))), 1e-30)
                null_db = 20.0 * math.log10(rms_e / rms_a)
                win = np.hanning(len(a_al))
                Fa = np.abs(np.fft.rfft(a_al * win))
                Fb = np.abs(np.fft.rfft(b_al * win))
                fb = np.fft.rfftfreq(len(a_al), 1.0 / fs_in)
                pk = max(float(np.max(Fa)), 1e-30)
                msk = (fb >= 20.0) & (fb <= 20000.0) & (Fa >= pk * 1e-3)
                fr_dev = float(np.max(np.abs(20.0 * np.log10(np.maximum(Fb[msk], 1e-30) / np.maximum(Fa[msk], 1e-30))))) if np.any(msk) else None
                wav_cache[wk] = (null_db, fr_dev)
            null_db, fr_dev = wav_cache[wk]
            if m == 'wav_fr_db' and fr_dev is None:
                errs.append(f'{r["id"]}: wav_fr_db: {out_w} has nothing between 20 Hz and 20 kHz within 60 dB of its loudest line, so no response can be compared')
                continue
            meas = null_db if m == 'wav_null_db' else fr_dev
        else:
            if not ni or not no:
                errs.append(f'{r["id"]}: {m} needs --in and --out')
                continue
            f_hz = float(c.get('f', '1000'))
            lo = float(c.get('lo', '-30'))
            hi = float(r['in_dbu'])
            t_pre = float(c.get('pre', '0.05'))
            t_atk = float(c.get('atk', '0.2'))
            t_rel = float(c.get('rel', '0.5'))
            gk = (b, s, cl, ni, no, ld, rs, core, f_hz, lo, hi, t_pre, t_atk, t_rel)
            if gk not in gr_cache:
                import numpy as np
                ppc = max(64, math.ceil(48000 / f_hz))
                dk_opt = {
                    '--board': b, '--set': s, '--close': cl, '--gnd': base_gnd, '--map': base_map,
                    '--models': base_models, '--load': ld, '--in': ni, '--out': no,
                    '--f': str(f_hz), '--ppc': str(ppc), '--rs': str(rs), '--core': core,
                    '--linearize': '', '--fit': opt.get('--fit', ''),
                }
                S = dk_setup(net, dk_opt)
                n_pre, n_atk, n_rel = int(round(t_pre * f_hz)) * ppc, int(round(t_atk * f_hz)) * ppc, int(round(t_rel * f_hz)) * ppc
                A_lo = math.sqrt(2) * 0.7745966692414834 * 10 ** (lo / 20)
                A_hi = math.sqrt(2) * 0.7745966692414834 * 10 ** (hi / 20)
                t_arr = np.arange(n_pre + n_atk + n_rel) / (f_hz * ppc)
                env = np.empty_like(t_arr)
                env[:n_pre] = A_lo
                env[n_pre:n_pre + n_atk] = A_hi
                env[n_pre + n_atk:] = A_lo
                y = S['model'].run(env * np.sin(2.0 * math.pi * f_hz * t_arr))
                if S['model'].stats['fail'] or not S['model'].dc_ok or S['unsup']:
                    errs.append(f'{r["id"]}: dk gr failed')
                    continue
                gr_cache[gk] = gr_measure(y, f_hz, ppc, t_pre, t_atk, t_rel, lo, hi)
            gm = gr_cache[gk]
            meas = gm['gr_ss_db'] if m == 'gr_db' else gm['tau_atk_ms'] if m == 'tau_atk_ms' else gm['tau_rel_ms']

        ok_r, delta_s, tol_s, snote = _tol_check(m, meas, r['target'], r['tol_raw'])
        if m in ('thd_pct', 'thd_max_pct') and (row_meta[r['id']], r['in_dbu']) in short: ok_r, snote = False, f'the output reaches {short[(row_meta[r["id"]], r["in_dbu"])]:.1f} dBu, not the printed {r["in_dbu"]:g}'
        results.append({
            'id': r['id'], 'metric': m, 'role': r['role'], 'in_dbu': r['in_dbu'],
            'cond': r['cond_raw'], 'measured': meas, 'target': r['target'],
            'delta': delta_s, 'tol': tol_s, 'pass': ok_r,
            'src_id': r['src_id'], 'grade': r['grade'], 'note': snote or r['note'],
        })
        if ok_r and m == 'tp_v' and (node in fx or node in gnd_set): results[-1]['fixture'] = True      # as FIXTURE in op-compare

    if errs:
        return {'ok': False, 'errors': errs, 'results': results, 'assumptions': sorted(set(assumptions))}

    n_fit = sum(1 for x in results if x['role'] == 'fit' and not x.get('fixture'))
    n_hold = sum(1 for x in results if x['role'] == 'holdout' and not x.get('fixture'))
    fails = [x for x in results if not x['pass']]
    return {
        'ok': len(fails) == 0 and n_hold >= 1,
        'errors': [],
        'fit_count': n_fit,
        'holdout_count': n_hold,
        'fail_count': len(fails),
        'results': results,
        'assumptions': sorted(set(assumptions)),
    }


def _resolve_root_defaults(opt):
    """fill --models/--map/--board from ## Gate"""
    root = opt['--root']
    dec, _ = find_ledger(root, opt.get('--decisions'))
    if not dec:
        return
    with open(dec, encoding='utf-8', errors='replace') as _fh:
        cfg = gate_cfg(_fh.read())
    if not opt['--board'] and cfg.get('board'):
        opt['--board'] = cfg['board'][0]
    if not opt['--models'] and cfg.get('lib'):
        opt['--models'] = os.path.join(root, cfg['lib'][0])
    if not opt['--map'] and cfg.get('map'):
        opt['--map'] = os.path.join(root, cfg['map'][0])



def _cmd_anchor_fit_physical(a):
    """gmk.py anchor fit-physical <net> --targets targets.tsv --bounds K=lo:hi[,K2=lo2:hi2] [--root DIR]
                 [--board B] [--models L] [--map M] [--set S] [--gnd 0V,GND] [--in A[,B]] [--out C[,D]]
                 [--load L] [--rs 0] [--core on|off] [--maxiter 30] [--json]
    Bounded physical parameter fit strictly on role=fit rows (one line per step on stderr), then one measurement of every row with the mandatory role=holdout ones."""
    import numpy as np
    from scipy.optimize import minimize
    a = list(a)
    json_out = '--json' in a
    a = [x for x in a if x != '--json']
    opt = {
        '--targets': None, '--bounds': None, '--root': '.', '--board': None, '--models': None, '--map': '',
        '--set': '', '--close': '', '--gnd': '0V,GND', '--in': None, '--out': None,
        '--load': '', '--rs': '0', '--core': 'on', '--maxiter': '30',
    }
    for k in opt:
        if k in a:
            i = a.index(k)
            if i + 1 >= len(a): usage_exit(_cmd_anchor_fit_physical.__doc__)
            opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1 or not opt['--targets'] or not opt['--bounds']:
        usage_exit(_cmd_anchor_fit_physical.__doc__)
    net = a[0]
    if not os.path.isfile(net):
        cand = os.path.join(opt['--root'], net)
        if os.path.isfile(cand): net = cand
        else: sys.exit(f'FAIL netlist not found: {net}')
    tpath = opt['--targets']
    if not os.path.isfile(tpath):
        cand = os.path.join(opt['--root'], tpath)
        if os.path.isfile(cand): tpath = cand
    _resolve_root_defaults(opt)
    bounds = []
    for tok in opt['--bounds'].split(','):
        tok = tok.strip()
        if not tok: continue
        if '=' not in tok or ':' not in tok:
            usage_exit(_cmd_anchor_fit_physical.__doc__)
        k_, rng = tok.split('=', 1)
        lo_s, hi_s = rng.split(':', 1)
        lo_v, hi_v = float(lo_s), float(hi_s)
        if not (math.isfinite(lo_v) and math.isfinite(hi_v) and lo_v < hi_v):
            sys.exit(f'FAIL invalid bound for {k_}: {lo_v}..{hi_v}')
        bounds.append((k_.strip(), lo_v, hi_v))
    if not bounds:
        usage_exit(_cmd_anchor_fit_physical.__doc__)

    import time
    n_, t0_ = [0], time.time()
    def _score(vec):
        clamped = [min(max(float(v), lo), hi) for v, (_, lo, hi) in zip(vec, bounds)]
        o2 = dict(opt, only_role='fit')
        o2['--fit'] = ','.join(f'{k}={v:.8g}' for (k, _, _), v in zip(bounds, clamped))
        res = evaluate_anchor(net, tpath, o2)
        if res['errors']:
            return 1e9
        fit_rows = [r for r in res['results'] if r['role'] == 'fit']
        if not fit_rows:
            return 1e9
        loss = 0.0
        for r in fit_rows:
            if not math.isfinite(r['measured']): return 1e9    # max(0.0, nan) is 0.0: a perfect fit
            if r['metric'] in ('wav_null_db', 'wav_fr_db', 'thd_max_pct'):
                err = max(0.0, r['measured'] - r['target'])
            else:
                err = r['measured'] - r['target']
            scale = max(abs(r['target']), 1.0)
            loss += (err / scale) ** 2
        n_[0] += 1; print(f'# step {n_[0]}: {o2["--fit"]} loss {loss:.4g} ({time.time() - t0_:.0f} s)', file=sys.stderr, flush=True)
        return float(loss)

    x0 = np.array([0.5 * (lo + hi) for _, lo, hi in bounds], dtype=np.float64)
    res_opt = minimize(_score, x0, method='Nelder-Mead',
                       options={'maxiter': int(opt['--maxiter']), 'xatol': 1e-4, 'fatol': 1e-6})
    best_vals = [min(max(float(v), lo), hi) for v, (_, lo, hi) in zip(res_opt.x, bounds)]
    opt['--fit'] = ','.join(f'{k}={v:.8g}' for (k, _, _), v in zip(bounds, best_vals))
    final = evaluate_anchor(net, tpath, opt)
    fitted = {k: round(v, 8) for (k, _, _), v in zip(bounds, best_vals)}
    at_bound = [k for (k, lo, hi), v in zip(bounds, best_vals) if abs(v - lo) <= 1e-6 * (hi - lo) or abs(v - hi) <= 1e-6 * (hi - lo)]
    ok_all = bool(final.get('ok'))
    if json_out:
        print(json.dumps(json_schema_v1('anchor fit-physical', ok_all, exit_code=(0 if ok_all else 1),
                                        fitted=fitted, at_bound=at_bound, **final), ensure_ascii=False))
        sys.exit(0 if ok_all else 1)
    print(f'anchor fit-physical: fitted={fitted}' + (f' (at_bound={at_bound})' if at_bound else ''))
    for x in final.get('results', []):
        print(f'  {"FIXTURE" if x.get("fixture") else "PASS" if x["pass"] else "FAIL"} [{x["role"]:7s}] {x["id"]} {x["metric"]} meas={x["measured"]:.4g} target={x["target"]:.4g} ({x["delta"]})')
    print(f'=> {"PASS" if ok_all else "FAIL"} (fit={final.get("fit_count",0)}, holdout={final.get("holdout_count",0)})')
    sys.exit(0 if ok_all else 1)

def _err_ratio(x):
    """Error of one result in units of its tolerance (1 = on the edge)."""
    num = lambda t: abs(float(re.search(r'[-+]?\d+(?:\.\d*)?(?:[eE][-+]?\d+)?', t).group(0)))
    if x['tol'] == NOT_MEASURED: return 1e3
    if x['tol'].startswith('<='): return 0.0 if x['pass'] else 1.0 + num(x['delta']) / max(num(x['tol']), 1e-9)
    return 0.0 if x['tol'].startswith('floor') else num(x['delta']) / max(num(x['tol']), 1e-9)


def _anchor_rank(nets, tpath, opt, json_out, argv_cmd):
    """One `anchor --json` process per netlist, one table; exits."""
    from concurrent.futures import ThreadPoolExecutor
    errs = _load_targets(tpath, opt['--root'])[1]
    if errs: sys.exit('\n'.join(f'FAIL {e}' for e in errs))
    flags = [t for k, v in opt.items() if v and k not in ('--save', '--targets') for t in (k, v)]
    def one(net):
        r = run_cmd([sys.executable, '-X', 'utf8', '-I', os.path.join(HERE, 'gmk.py'), 'anchor', net, '--targets', tpath, *flags, '--json'], default_timeout=1800.0)
        try: d = json.loads(r.stdout)
        except ValueError: d = {'errors': [(r.stderr.strip().splitlines() or [f'rc {r.returncode}'])[-1]]}
        res = [x for x in d.get('results') or [] if not x.get('fixture')]; e = [_err_ratio(x) for x in res]
        return {'netlist': net, 'netlist_sha': d.get('netlist_sha', '-'), 'ok': bool(d.get('ok')), 'errors': d['errors'], 'fails': sum(not x['pass'] for x in res), 'compared': len(res),
                'rms_err_tol': math.sqrt(sum(v * v for v in e) / len(e)) if e else 0.0, 'results': res}
    with ThreadPoolExecutor(min(len(nets), os.cpu_count() or 1)) as ex: rank = list(ex.map(one, nets))
    rank.sort(key=lambda x: (bool(x['errors']), not x['compared'], x['fails'], x['rms_err_tol'])); best = rank[0]; ok = best['ok'] and not best['errors']
    if json_out: body = json.dumps(json_schema_v1('anchor', ok, exit_code=(0 if ok else 1), ranking=rank, targets=tpath, targets_sha=sha(tpath, 8)), ensure_ascii=False) + '\n'
    else:
        w = max(len(n) for n in nets); ids = [x['id'] for x in next((x['results'] for x in rank if x['results'] and not x['errors']), [])]
        lines = [f'# gmk {VERSION} anchor | {len(nets)} netlists ranked | targets {tpath} sha256 {sha(tpath, 8)}', f'# cmd: {argv_cmd}',
                 f'{"rank":>4s} {"netlist":{w}s} {"sha256":8s} {"failed":>6s} {"RMS err/tol":>11s} | ' + ' '.join(f'{i:>10s}' for i in ids) + '   (measured; * = outside its tolerance)']
        for i, x in enumerate(rank, 1):
            head = f'{i:4d} {x["netlist"]:{w}s} {x["netlist_sha"]:8s} '
            lines.append(head + 'ERROR ' + '; '.join(x['errors'])[:200] if x['errors'] else
                         head + f'{x["fails"]}/{x["compared"]}'.rjust(6) + f' {x["rms_err_tol"]:11.3f} | ' + ' '.join(f'{v["measured"]:.4g}{"" if v["pass"] else "*"}'.rjust(10) for v in x['results']))
        n_ok = sum(x['ok'] for x in rank)
        if n_ok > 1: lines.append(f'{n_ok} netlists pass all targets: these targets cannot tell them apart.')
        lines.append('The targets chose the netlist, so they no longer prove it: read the wiring off the schematic (Gate `- schematic:`).')
        lines.append(f'=> best: {best["netlist"]} passes all {best["compared"]} targets; evidence for the release = `gmk.py anchor` on that netlist alone' if ok else
                     f'=> FAIL no netlist passes all targets (best: {best["netlist"]}, ' + (f'{best["fails"]}/{best["compared"]} failed)' if not best['errors'] else 'error)'))
        body = '\n'.join(lines) + '\n'
    if opt['--save']:
        os.makedirs(os.path.dirname(os.path.abspath(opt['--save'])), exist_ok=True)
        with open(opt['--save'], 'w', encoding='utf-8') as _fh:
            _fh.write(body)
    print(body, end='')
    sys.exit(0 if ok else 1)


def _cmd_in_root(argv, root):
    """The command line as typed in the Project folder: `freeze` runs it there."""
    def rel(p, new=False):
        if not (new or os.path.exists(p)): return p
        try: return os.path.relpath(p, root).replace('\\', '/')
        except ValueError: return os.path.abspath(p)
    out, prev = [], ''
    for x in argv:
        if prev == '--root': y = '.'
        elif prev in ('--targets', '--models', '--map', '--save') or (not prev and not x.startswith('--')): y = ','.join(rel(p, prev == '--save') for p in x.split(','))
        else: y = x
        out.append(y); prev = x if x.startswith('--') and x != '--json' and not prev else ''
    return 'gmk.py anchor ' + ' '.join(shlex.quote(x) for x in out)


def cmd_anchor(a):
    """gmk.py anchor <net> [<net2> ...] --targets targets.tsv [--root DIR] [--board B] [--models L] [--map M]
                 [--set S] [--close C] [--gnd 0V,GND] [--in A[,B]] [--out C[,D]] [--load L] [--rs 0] [--core on|off]
                 [--save evidence/anchor_main.txt] [--decisions FILE] [--json]
    gmk.py anchor fit-physical <net> --targets targets.tsv --bounds K=lo:hi[,K2=lo2:hi2] [--maxiter 30] [the options above except --save]
    gmk.py anchor specs [--ocr] [--root DIR]   the numbers the maker prints (response, distortion, gain, levels) as rows of targets.tsv, before the netlist
    Layer 5 External Reality Anchor: check netlist (ac / dk op / dk thd / dk gr) against sourced public bench targets
    with mandatory `holdout` rows and netlist/targets/DSP sha256 stamps.
    targets.tsv column tol: `-` = kit default, a number, number%, or `res=<step>` = the maker prints the number with that step ("+48 dB" -> res=1):
    tolerance = max(kit default, step/2); a step coarser than the last digit of target is refused.
    Several netlists (guessed wirings, value variants): all are run in parallel and printed as one table, fewest failed targets first, then the smallest RMS error
    (each error in units of its tolerance); rc 0 only if the best one passes all.
    cond `at=out` (THD rows): in_dbu is the level at --out; `ref_f=<Hz>` in an out_dbu row: the response against ref_f, through transistors too.
    A tp_v row on a rail typed into --map (or ground) is printed FIXTURE and not counted: it compares the typed number with itself."""
    if a and a[0] == 'specs':
        from gmk.specs import cmd_specs
        return cmd_specs(a[1:])
    if a and a[0] == 'fit-physical':
        return _cmd_anchor_fit_physical(a[1:])
    a = list(a)
    argv, json_out = a, '--json' in a
    a = [x for x in a if x != '--json']
    opt = {
        '--targets': None, '--root': '.', '--board': None, '--models': None, '--map': '',
        '--set': '', '--close': '', '--gnd': '0V,GND', '--in': None, '--out': None,
        '--load': '', '--rs': '0', '--core': 'on', '--save': None, '--decisions': None,
    }
    for k in opt:
        if k in a:
            i = a.index(k)
            if i + 1 >= len(a):
                usage_exit(cmd_anchor.__doc__)
            opt[k] = a[i + 1]
            del a[i:i + 2]
    if not a or not opt['--targets'] or any(x.startswith('--') for x in a):
        usage_exit(cmd_anchor.__doc__)
    argv_cmd = _cmd_in_root(argv, opt['--root'])
    if len(a) > 1:
        tpath = opt['--targets'] if os.path.isfile(opt['--targets']) else os.path.join(opt['--root'], opt['--targets'])
        _anchor_rank(a, tpath, opt, json_out, argv_cmd)
    net = a[0]
    if not os.path.isfile(net):
        cand = os.path.join(opt['--root'], net)
        if os.path.isfile(cand):
            net = cand
        else:
            sys.exit(f'FAIL netlist not found: {net}')
    tpath = opt['--targets']
    if not os.path.isfile(tpath):
        cand = os.path.join(opt['--root'], tpath)
        if os.path.isfile(cand):
            tpath = cand
    _resolve_root_defaults(opt)
    res = evaluate_anchor(net, tpath, opt)

    net_sha = sha(net, 8)
    tgt_sha = sha(tpath, 8) if os.path.isfile(tpath) else 'missing'
    stamp = dsp_stamp_line(opt['--root'], opt['--decisions'])
    # relative to --root, not basename: one name in two folders is two targets
    tgt_rel = os.path.relpath(os.path.abspath(tpath), os.path.abspath(opt['--root'])).replace('\\', '/')
    hdr = [
        f'# gmk {VERSION} anchor | netlist {os.path.basename(net)} sha256 {net_sha} | targets {tgt_rel} sha256 {tgt_sha}',
        stamp,
        f'# cmd: {argv_cmd}',
    ]

    if json_out:
        out_obj = json_schema_v1('anchor', bool(res.get('ok')), exit_code=(0 if res.get('ok') else 1), **dict(res, netlist=net, netlist_sha=net_sha, targets=tpath, targets_sha=tgt_sha))
        txt_j = json.dumps(out_obj, ensure_ascii=False)
        if opt['--save']:
            os.makedirs(os.path.dirname(os.path.abspath(opt['--save'])), exist_ok=True)
            with open(opt['--save'], 'w', encoding='utf-8') as _fh:
                _fh.write(txt_j + '\n')
        print(txt_j)
        sys.exit(0 if res['ok'] else 1)

    lines = list(hdr)
    if res['errors']:
        for e in res['errors']:
            lines.append(f'FAIL {e}')
        lines.append('=> FAIL')
    else:
        for role_lbl, role_key in (('FIT', 'fit'), ('HOLDOUT (never used for fit)', 'holdout')):
            sub = [x for x in res['results'] if x['role'] == role_key]
            lines.append(f'=== {role_lbl}: {len(sub)} row(s) ===')
            for x in sub:
                st = 'FIXTURE' if x.get('fixture') else 'PASS' if x['pass'] else 'FAIL'
                lv_s = f'@{x["in_dbu"]:g}dBu' if x['in_dbu'] is not None else ''
                lines.append(
                    f'{st:4s} {x["id"]:4s} {x["metric"]:11s} {lv_s:8s} meas={x["measured"]:.4g} target={x["target"]:.4g} '
                    f'({x["delta"]}, tol {x["tol"]}) [{x["grade"]}:{x["src_id"]}]'
                    + (f' {x["note"]}' if x['note'] else '') + (' | the rail you typed, not counted' if x.get('fixture') else '')
                )
        if res['assumptions']:
            lines.append('Assumptions: ' + '; '.join(res['assumptions'][:6]))
        if not res['holdout_count']: lines.append('FAIL every holdout row is a rail you typed in, nothing was compared')
        verdict = 'PASS' if res['ok'] else f'FAIL ({res["fail_count"]})'
        lines.append(
            f'=> {verdict} '
            f'(fit={res["fit_count"]}, holdout={res["holdout_count"]}, fails={res["fail_count"]})'
        )
    body = '\n'.join(lines) + '\n'
    if opt['--save']:
        os.makedirs(os.path.dirname(os.path.abspath(opt['--save'])), exist_ok=True)
        with open(opt['--save'], 'w', encoding='utf-8') as _fh:
            _fh.write(body)
    print(body, end='')
    sys.exit(0 if res['ok'] else 1)
