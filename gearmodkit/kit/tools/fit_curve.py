#!/usr/bin/env python3
"""fit_curve.py — Fit & ngspice-verify semiconductor/tube .MODEL cards from datasheet/measured CSV (Gear Mod Kit).

usage:
  python3 -I fit_curve.py diode  <data.csv> --name D_NAME --src SRC_ID [--t 27] [--verify-spice]
  python3 -I fit_curve.py zener  <data.csv> --name Z_NAME --src SRC_ID [--t 27] [--verify-spice]
  python3 -I fit_curve.py bjt    <data.csv> --name Q_NAME --src SRC_ID [--pol N|P] [--t 27] [--verify-spice]
  python3 -I fit_curve.py jfet   <data.csv> --name J_NAME --src SRC_ID [--pol N|P] [--verify-spice]
  python3 -I fit_curve.py triode <data.csv> --name T_NAME --src SRC_ID [--verify-spice]
  python3 -I fit_curve.py pentode <data.csv> --name T_NAME --src SRC_ID [--source TEXT] [--vg2 MIN:MAX] [--verify-spice]
      MU EX KG1 KP KVB from the Ia rows, then KG2 from the Ig2 rows (none = stop). --source: only rows whose source_curve contains TEXT; --vg2: only that screen voltage range
  python3 -I fit_curve.py verify <models.lib> <MODEL_NAME> <data.csv> --kind diode|zener|bjt|jfet|triode|pentode [--max-err 50] --out <FILE|-> [--pol N|P] [--t 27]

CSV columns (header/comments ignored):
  diode / zener: v_v, i_a               (zener includes negative V/I points for breakdown)
  bjt          : vbe_v, vce_v, ic_a, ib_a  (3 cols vbe,vce,ic also accepted if ib_a omitted)
  jfet         : vgs_v, vds_v, id_a
  triode       : vg_v, va_v, ia_a
  pentode      : vg1_v, vg2_v, vg3_v, va_v, ia_a  OR  named header with quantity, vg2_v, vg1_v, [vg3_v,] va_v, current_ma[, source_curve]
                 (the pentode fit needs the named header: quantity = Ia or Ig2)
"""
import math, os, re, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I drops the script dir: `import dk_engine` / `gmk.core` must still resolve
import numpy as np
from scipy.optimize import least_squares

VT_27 = 1.38064852e-23 / 1.6021766208e-19 * 300.15


_CSV_SCHEMAS = {
    'diode': 'v_v, i_a',
    'zener': 'v_v, i_a',
    'bjt': 'vbe_v, vce_v, ic_a[, ib_a]',
    'jfet': 'vgs_v, vds_v, id_a',
    'triode': 'vg_v, va_v, ia_a',
    'pentode': 'vg1_v, vg2_v, vg3_v, va_v, ia_a  OR  named header with quantity, vg2_v, vg1_v, [vg3_v,] va_v, current_ma (filters quantity==Ia, converts mA->A)',
}


def _read_csv(path, min_cols, max_cols=None, kind=None):
    rows = []
    header = None
    bad_rows = 0
    with open(path, encoding='utf8') as fh:
        raw_lines = fh.readlines()
    for l in raw_lines:
        s = l.strip()
        if not s or s.startswith('#'):
            continue
        parts = [x.strip() for x in s.split(',')]
        if header is None and parts and parts[0] and parts[0][0].isalpha():
            header = [p.lower() for p in parts]
            if ('point' in header or 'curve' in header) and 'quantity' not in header:
                if not (kind == 'triode' and 'vg1_v' in header and 'va_v' in header and 'ia_ma' in header):
                    schema = _CSV_SCHEMAS.get(kind, f'{min_cols} numeric columns')
                    sys.exit(f'FAIL {path}: incompatible named CSV columns {header} for --kind {kind or "csv"} (expected: {schema})')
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
                    vg2 = float(row_map['vg2_v'])
                    vg3 = float(row_map.get('vg3_v', '0') or 0.0)
                    rows.append([float(row_map[vg_key]), vg2, vg3, float(row_map['va_v']), float(row_map['current_ma']) * 1e-3])
                else:
                    rows.append([float(row_map[vg_key]), float(row_map['va_v']), float(row_map['current_ma']) * 1e-3])
            except (KeyError, ValueError):
                bad_rows += 1
                continue
            continue
        if header and kind == 'triode' and 'point' in header and 'vg1_v' in header and 'va_v' in header and 'ia_ma' in header:
            row_map = dict(zip(header, parts))
            try:
                rows.append([float(row_map['vg1_v']), float(row_map['va_v']), float(row_map['ia_ma']) * 1e-3])
            except (KeyError, ValueError):
                bad_rows += 1
            continue
        if len(parts) < min_cols:
            bad_rows += 1
            continue
        try:
            c = [float(x) for x in parts[:(max_cols or min_cols)]]
        except ValueError:
            bad_rows += 1
            continue
        rows.append(c)
    if bad_rows > 0:
        schema = _CSV_SCHEMAS.get(kind, f'{min_cols} numeric columns')
        sys.exit(f'FAIL {path}: {bad_rows} malformed/non-numeric row(s) found (expected schema for {kind or "csv"}: {schema})')
    if not rows:
        schema = _CSV_SCHEMAS.get(kind, f'{min_cols} numeric columns')
        sys.exit(f'FAIL {path}: no usable numeric rows found (expected schema for {kind or "csv"}: {schema})')
    nc = min(len(r) for r in rows)
    return np.array([r[:nc] for r in rows], dtype=float)


def _diode_iv(v, is_, n, rs, bv=0.0, ibv=1e-3, vt=VT_27):
    out = np.empty_like(v, dtype=float)
    for idx, vv in enumerate(v):
        x = max(min(vv, 1.0), -bv if bv > 0 else -10.0)
        for _ in range(60):
            ef = math.exp(min(x / (n * vt), 200.0))
            ik = is_ * (ef - 1.0)
            gk = is_ * ef / (n * vt)
            if bv > 0.0:
                er = math.exp(min(-(x + bv) / (n * vt), 200.0))
                er0 = math.exp(max(-bv / (n * vt), -200.0))
                ik -= ibv * (er - er0)
                gk += ibv * er / (n * vt)
            f = ik * rs + x - vv
            df = gk * rs + 1.0
            dx = -f / df
            if abs(dx) > 0.2:
                dx = math.copysign(0.2, dx)
            x += dx
            if abs(dx) < 1e-12:
                break
        ef = math.exp(min(x / (n * vt), 200.0))
        ik = is_ * (ef - 1.0)
        if bv > 0.0:
            ik -= ibv * (math.exp(min(-(x + bv) / (n * vt), 200.0)) - math.exp(max(-bv / (n * vt), -200.0)))
        out[idx] = ik
    return out


def fit_diode(v, i_meas, vt=VT_27):
    def res(p):
        is_, n, rs = 10.0 ** p[0], p[1], p[2]
        i_pred = _diode_iv(v, is_, n, rs, 0.0, 1e-3, vt)
        return np.log10(np.maximum(i_pred, 1e-18)) - np.log10(np.maximum(i_meas, 1e-18))

    r = least_squares(res, [-9.0, 1.5, 0.5], bounds=([-16.0, 0.5, 0.0], [-2.0, 5.0, 100.0]))
    is_, n, rs = 10.0 ** r.x[0], r.x[1], r.x[2]
    i_pred = _diode_iv(v, is_, n, rs, 0.0, 1e-3, vt)
    rel = np.max(np.abs(i_pred - i_meas) / np.maximum(np.abs(i_meas), 1e-12)) * 100.0
    return dict(IS=is_, N=n, RS=rs, max_rel_pct=rel)


def fit_zener(v, i_meas, vt=VT_27):
    neg_v = v[v < 0]
    bv0 = float(-np.median(neg_v)) if len(neg_v) else 5.0
    bv0 = max(1.0, min(bv0, 100.0))

    def res(p):
        is_, n, rs, bv, ibv = 10.0 ** p[0], p[1], p[2], p[3], 10.0 ** p[4]
        i_pred = _diode_iv(v, is_, n, rs, bv, ibv, vt)
        s_pred = np.sign(i_pred) * np.log1p(np.abs(i_pred) * 1e12)
        s_meas = np.sign(i_meas) * np.log1p(np.abs(i_meas) * 1e12)
        return s_pred - s_meas

    r = least_squares(res, [-11.0, 1.5, 1.0, bv0, -2.5],
                      bounds=([-16.0, 0.5, 0.0, 0.8, -6.0], [-4.0, 5.0, 100.0, 200.0, 0.0]))
    is_, n, rs, bv, ibv = 10.0 ** r.x[0], r.x[1], r.x[2], r.x[3], 10.0 ** r.x[4]
    i_pred = _diode_iv(v, is_, n, rs, bv, ibv, vt)
    rel = np.max(np.abs(i_pred - i_meas) / np.maximum(np.abs(i_meas), 1e-9)) * 100.0
    return dict(IS=is_, N=n, RS=rs, BV=bv, IBV=ibv, max_rel_pct=rel)


def fit_bjt(vbe, vce, ic_meas, ib_meas=None, pol='N', vt=VT_27):
    sgn = 1.0 if (pol.upper() == 'N' or np.all(vce > 0)) else -1.0
    vb, vc, icm = sgn * vbe, sgn * vce, np.abs(ic_meas)
    ibm = np.abs(ib_meas) if ib_meas is not None else None

    has_multi_vce = float(np.ptp(vc)) >= 0.5
    use_ise = ibm is not None and len(vb) >= 5
    def pred(p):
        is_, bf = 10.0 ** p[0], p[1]
        vaf = p[2] if has_multi_vce else 100.0
        ikf, nf = 10.0 ** p[3], p[4]
        rb, re = p[5], p[6]
        ise = (10.0 ** p[7]) if use_ise else 0.0
        ne = p[8] if use_ise else 1.5
        ic_out = np.empty_like(vb)
        ib_out = np.empty_like(vb)
        for idx, (vbe_t, vce_t) in enumerate(zip(vb, vc)):
            v_int = min(max(vbe_t, 0.1), 1.1)
            for _ in range(40):
                ef = math.exp(min(v_int / (nf * vt), 200.0))
                cbe = is_ * (ef - 1.0)
                gbe = is_ * ef / (nf * vt)
                if ise > 0.0:
                    en = math.exp(min(v_int / (ne * vt), 200.0))
                    cben = ise * (en - 1.0)
                    gben = ise * en / (ne * vt)
                else:
                    cben = gben = 0.0
                vbc_t = v_int - vce_t
                q1 = 1.0 / max(1.0 - vbc_t / vaf, 0.05)
                q2 = cbe / ikf
                sq = math.sqrt(max(1.0 + 4.0 * q2, 1e-30))
                qb = q1 * (1.0 + sq) * 0.5
                ic_i = cbe / qb
                ib_i = cbe / bf + cben
                f = v_int + ib_i * rb + (ic_i + ib_i) * re - vbe_t
                dic = gbe / qb
                dib = gbe / bf + gben
                df = 1.0 + dib * rb + (dic + dib) * re
                dx = -f / df
                if abs(dx) > 0.1:
                    dx = math.copysign(0.1, dx)
                v_int += dx
                if abs(dx) < 1e-11:
                    break
            ef = math.exp(min(v_int / (nf * vt), 200.0))
            cbe = is_ * (ef - 1.0)
            cben = ise * (math.exp(min(v_int / (ne * vt), 200.0)) - 1.0) if ise > 0.0 else 0.0
            q1 = 1.0 / max(1.0 - (v_int - vce_t) / vaf, 0.05)
            qb = q1 * (1.0 + math.sqrt(max(1.0 + 4.0 * cbe / ikf, 1e-30))) * 0.5
            ic_out[idx] = cbe / qb
            ib_out[idx] = cbe / bf + cben
        return ic_out, ib_out

    def res(p):
        icp, ibp = pred(p)
        err = list((np.log10(np.maximum(icp, 1e-15)) - np.log10(np.maximum(icm, 1e-15))))
        if ibm is not None:
            err += list((np.log10(np.maximum(ibp, 1e-15)) - np.log10(np.maximum(ibm, 1e-15))))
        return np.array(err)

    vaf_lo, vaf_hi = (20.0, 1000.0) if has_multi_vce else (99.99, 100.01)
    p0 = [-14.0, 200.0, 100.0, -1.0, 1.0, 10.0, 0.5] + ([-13.0, 1.5] if use_ise else [])
    blo = [-18.0, 10.0, vaf_lo, -4.0, 0.98, 0.05, 0.005] + ([-18.0, 1.1] if use_ise else [])
    bhi = [-9.0, 2000.0, vaf_hi, 1.301, 2.0, 500.0, 20.0] + ([-8.0, 3.0] if use_ise else [])
    r = least_squares(res, p0, bounds=(blo, bhi), x_scale='jac')
    is_, bf = 10.0 ** r.x[0], r.x[1]
    vaf = r.x[2] if has_multi_vce else 100.0
    ikf, nf, rb, re = 10.0 ** r.x[3], r.x[4], r.x[5], r.x[6]
    ise, ne = (10.0 ** r.x[7], r.x[8]) if use_ise else (0.0, 1.5)
    icp, _ = pred(r.x)
    rel = np.max(np.abs(icp - icm) / np.maximum(icm, 1e-12)) * 100.0
    return dict(IS=is_, BF=bf, VAF=vaf, IKF=ikf, NF=nf, RB=rb, RE=re, ISE=ise, NE=ne, max_rel_pct=rel)


def fit_jfet(vgs, vds, id_meas, pol='N'):
    if pol.upper() == 'P':                                             # N-equivalent frame; accepts signed or positive-magnitude CSV
        vg, vd = np.where(vds > 0, -np.abs(vgs), -vgs), np.abs(vds)
    else:
        vg, vd = vgs, vds
    im = np.abs(id_meas)

    has_multi_vds = float(np.ptp(vd)) >= 0.5
    def pred(p):
        vto, beta = p[0], 10.0 ** p[1]
        lam = p[2] if has_multi_vds else 0.01
        vgt = vg - vto
        out = np.zeros_like(vd)
        for idx, (u, d) in enumerate(zip(vgt, vd)):
            if u <= 0:
                out[idx] = 0.0
            elif d < u:
                out[idx] = beta * (2 * u - d) * d * (1 + lam * d)
            else:
                out[idx] = beta * u * u * (1 + lam * d)
        return out

    lam0, lam_lo, lam_hi = (0.002, 0.0, 0.2) if has_multi_vds else (0.01, 0.00999, 0.01001)
    r = least_squares(lambda p: (pred(p) - im) / np.maximum(im, 1e-6),
                      [-2.0, -3.0, lam0], bounds=([-12.0, -6.0, lam_lo], [-0.1, -1.0, lam_hi]))
    vto, beta = r.x[0], 10.0 ** r.x[1]
    lam = r.x[2] if has_multi_vds else 0.01
    rel = np.max(np.abs(pred(r.x) - im) / np.maximum(im, 1e-9)) * 100.0
    return dict(VTO=vto, BETA=beta, LAMBDA=lam, max_rel_pct=rel)


def fit_triode(vg, va, ia_meas):
    def pred(p):
        mu, ex, kg1, kp, kvb = p
        e1 = (va / kp) * np.log1p(np.exp(np.clip(kp * (1.0 / mu + vg / np.sqrt(kvb + va * va)), -50.0, 50.0)))
        return np.where(e1 > 0, (np.maximum(e1, 0.0) ** ex) / kg1 * 2.0, 0.0)

    r = least_squares(lambda p: (pred(p) - ia_meas) / np.maximum(ia_meas, 1e-5),
                      [90.0, 1.4, 1000.0, 600.0, 300.0],
                      bounds=([5.0, 1.0, 10.0, 50.0, 10.0], [200.0, 2.5, 50000.0, 5000.0, 5000.0]))
    mu, ex, kg1, kp, kvb = r.x
    rel = np.max(np.abs(pred(r.x) - ia_meas) / np.maximum(ia_meas, 1e-9)) * 100.0
    return dict(MU=mu, EX=ex, KG1=kg1, KP=kp, KVB=kvb, max_rel_pct=rel)


def _pentode_ia(p, vg1, vg2, va):
    """Plate current (A) of the kit's PENTODE card (dk_engine, Vg2 > 0)."""
    mu, ex, kg1, kp, kvb = p
    return (vg2 / kp * np.logaddexp(0.0, kp * (1.0 / mu + vg1 / vg2))) ** ex / kg1 * np.arctan(np.maximum(va, 0.0) / kvb)


def _read_pentode(path):
    """-> [(quantity 'ia'|'ig2', vg1, vg2, vg3, va, A, source_curve)] of a CSV with the named header; one FAIL line otherwise."""
    header, out, broken = None, [], 0
    with open(path, encoding='utf8') as fh: lines = [l.strip() for l in fh]
    for l in lines:
        if not l or l.startswith('#'): continue
        c = [x.strip() for x in l.split(',')]
        if header is None:
            header = [x.lower() for x in c]
            miss = [k for k in ('quantity', 'vg2_v', 'vg1_v', 'va_v', 'current_ma') if k not in header]
            if miss: sys.exit(f'FAIL {path}: the pentode fit needs the header quantity,vg2_v,vg1_v,[vg3_v,]va_v,current_ma[,source_curve]; missing {", ".join(miss)}')
            continue
        m = dict(zip(header, c)); q = m.get('quantity', '').lower()
        if q not in ('ia', 'ig2'): continue
        try:
            v = [float(m['vg1_v']), float(m['vg2_v']), float(m.get('vg3_v') or 0.0), float(m['va_v']), float(m['current_ma']) * 1e-3]
            if not all(map(math.isfinite, v)): raise ValueError
            out.append((q, *v, m.get('source_curve', '')))
        except (KeyError, ValueError): broken += 1
    if broken: sys.exit(f'FAIL {path}: {broken} malformed/non-numeric Ia/Ig2 row(s)')
    return out


def _source_conflicts(rows):
    """-> [(source a, source b, median a/b, pairs)] for sources that differ by more than 10 % at the same points
    (same quantity and Vg2, Vg1 within 0.03 V, Va within 3 V, at least 10 pairs)."""
    by = {}
    for r in rows: by.setdefault(r[6], []).append(r)
    out = []; names = sorted(by)
    for k, a in enumerate(names):
        for b in names[k + 1:]:
            q = []
            for x in by[a]:
                near = [y for y in by[b] if y[0] == x[0] and abs(y[2] - x[2]) < 1e-6 and abs(y[1] - x[1]) <= 0.03 + 1e-9 and abs(y[4] - x[4]) <= 3.0 + 1e-9]
                if near: q.append(x[5] / min(near, key=lambda y: (abs(y[1] - x[1]), abs(y[4] - x[4])))[5])
            m = float(np.median(q)) if q else 1.0
            if len(q) >= 10 and max(m, 1.0 / m) > 1.10: out.append((a, b, m, len(q)))
    return out


def fit_pentode(ia, ig2):
    """ia, ig2: arrays of (vg1, vg2, va, A). Least squares on log(model/data): plate parameters on Ia, then KG2 on Ig2 with them fixed."""
    vg1, vg2, va, i = ia.T
    lo, hi = np.log([3.0, 0.8, 1.0, 5.0, 0.05]), np.log([300.0, 3.0, 1e6, 5000.0, 1000.0])
    res = lambda z: np.log(np.maximum(_pentode_ia(np.exp(z), vg1, vg2, va), 1e-15) / i)
    best = None
    for mu in (10.0, 20.0, 40.0):                              # the grid spacing (MU) decides which valley the search ends in
        for kp in (50.0, 200.0):
            z = np.log([mu, 1.3, 1000.0, kp, 15.0]); z[2] += float(np.median(res(z)))
            r = least_squares(res, np.clip(z, lo + 1e-6, hi - 1e-6), bounds=(lo, hi), x_scale='jac', ftol=1e-12, xtol=1e-12, gtol=1e-12, max_nfev=500)
            if best is None or r.cost < best.cost: best = r
    p = np.exp(best.x); mu, ex, kg1, kp, kvb = p
    u = np.maximum(ig2[:, 1] / mu + ig2[:, 0], 0.0) ** ex; on = u > 0      # below cutoff the screen equation is 0 whatever KG2 is
    kg2 = float(np.exp(np.mean(np.log(u[on] / ig2[on, 3])))) if on.any() else None
    at = [k for k, z, a, b in zip(('MU', 'EX', 'KG1', 'KP', 'KVB'), best.x, lo, hi) if min(z - a, b - z) < 1e-3]
    return dict(MU=mu, EX=ex, KG1=kg1, KG2=kg2, KP=kp, KVB=kvb), at


def pentode_errors(p, ia, ig2):
    """-> relative error (%) of every Ia row and every Ig2 row"""
    a = _pentode_ia([p[k] for k in ('MU', 'EX', 'KG1', 'KP', 'KVB')], ia[:, 0], ia[:, 1], ia[:, 2])
    s = np.maximum(ig2[:, 1] / p['MU'] + ig2[:, 0], 0.0) ** p['EX'] / p['KG2']
    return np.abs(a / ia[:, 3] - 1) * 100, np.abs(s / ig2[:, 3] - 1) * 100


def pentode_command(csv_p, opt):
    """-> (card, Ia rows for the ngspice check); prints the card with its tag."""
    lim = None
    if opt['--vg2'] is not None:
        try:
            lim = [float(x) for x in opt['--vg2'].split(':')]
            if len(lim) != 2 or not lim[0] <= lim[1]: raise ValueError
        except ValueError:
            print(f'FAIL --vg2 {opt["--vg2"]!r}: write MIN:MAX in volts, for example --vg2 20:100', file=sys.stderr); sys.exit(2)
    rows = _read_pentode(csv_p); names = sorted({r[6] for r in rows})
    if opt['--source'] is not None: rows = [r for r in rows if opt['--source'] in r[6]]
    if not rows: sys.exit(f'FAIL {csv_p}: no Ia/Ig2 rows' + (f' whose source_curve contains {opt["--source"]!r}; sources in the file: {"; ".join(names) or "none"}' if opt['--source'] is not None else ''))
    if lim: rows = [r for r in rows if lim[0] <= r[2] <= lim[1]]
    n3 = sum(abs(r[3]) > 1e-6 for r in rows); rows = [r for r in rows if abs(r[3]) <= 1e-6]
    n0 = sum(not (r[5] > 0 and r[2] > 0) for r in rows); rows = [r for r in rows if r[5] > 0 and r[2] > 0]
    pick = lambda q: np.array([(r[1], r[2], r[4], r[5]) for r in rows if r[0] == q], dtype=float).reshape(-1, 4) + 0.0     # + 0.0: -0 prints as 0
    ia, ig2 = pick('ia'), pick('ig2'); flt = ' after --source/--vg2' if lim or opt['--source'] is not None else ''
    if len(ia) < 6: sys.exit(f'FAIL {csv_p}: {len(ia)} usable Ia rows{flt}; five parameters need at least 6')
    if not len(ig2): sys.exit(f'FAIL {csv_p}: no Ig2 rows{flt}: KG2 cannot be fitted and is not guessed. Digitize the screen current curve (quantity Ig2) too')
    for a, b, m, n in _source_conflicts(rows):
        print(f'WARN {csv_p}: sources disagree, {a!r} / {b!r} median ratio {m:.2f} on {n} common points: fit one of them with --source', file=sys.stderr)
    p, at = fit_pentode(ia, ig2)
    if p['KG2'] is None: sys.exit(f'FAIL {csv_p}: every Ig2 row is below the cutoff of the fitted plate curve: KG2 cannot be fitted')
    if at: print(f'WARN {csv_p}: {", ".join(at)} stopped at the limit of the search: these rows do not determine it', file=sys.stderr)
    p = {k: float(f'{v:.6g}') for k, v in p.items()}            # the errors below are those of the printed card
    ea, es = pentode_errors(p, ia, ig2); span = lambda x: f'{x.min():g}..{x.max():g} V' if np.ptp(x) else f'{x[0]:g} V'
    if n3: print(f'* skipped {n3} row{"s" * (n3 > 1)} with Vg3 != 0 (the card has no suppressor grid)')
    if n0: print(f'* skipped {n0} row{"s" * (n0 > 1)} with current or Vg2 <= 0')
    print(f"* gmk: UNVERIFIED src={opt['--src']} range=\"Vg3=0; {len(ia)} Ia points Va={span(ia[:, 2])}, Vg2={span(ia[:, 1])}, Vg1={span(ia[:, 0])}: median {np.median(ea):.2f} %, max {ea.max():.2f} %; "
          f"{len(ig2)} Ig2 points Va={span(ig2[:, 2])}, Vg2={span(ig2[:, 1])}, Vg1={span(ig2[:, 0])}: median {np.median(es):.2f} %, max {es.max():.2f} %; no grid current\"")
    card = f".MODEL {opt['--name']} PENTODE ({' '.join(f'{k}={v:g}' for k, v in p.items())})"
    print(card)
    return card, np.column_stack([ia[:, 0], ia[:, 1], np.zeros(len(ia)), ia[:, 2], ia[:, 3]])


DEFAULT_MAX_ERR = 10.0     # = the VERIFIED bar of core.curve_evidence_err (max and median <= 10 %)

def verify_with_ngspice(kind, model_card, model_name, data, pol='N', temp_c=27.0, max_err=None, max_cap=None):
    """Run ngspice at every row of data and print raw comparison table against datasheet CSV."""
    if not shutil.which('ngspice'):
        print('# NOT RUN: ngspice not installed')
        return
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
                lib_p = os.path.join(td, 'p.lib')
                open(lib_p, 'w', encoding='utf-8').write(model_card + '\n')
                cards = _dk.parse_models(lib_p)
                pp = dict(_dk.PENTODE_DEF); pp.update(cards[model_name.upper()][1])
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
            open(cir, 'w', encoding='utf-8').write(deck)
            ng = shutil.which('ngspice_con') or shutil.which('ngspice')
            _to = float(os.environ.get('GMK_TIMEOUT', '60') or '60')
            try:
                r = subprocess.run([ng, '-b', cir], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=td, timeout=_to)
            except subprocess.TimeoutExpired:
                print(f'FAIL timeout after {_to:g}s (ngspice)', file=sys.stderr)
                sys.exit(3)
            if r.returncode > 1 or (r.returncode != 0 and 'error' in (r.stderr or '').lower()):
                print(f'FAIL curve-check: ngspice exited with rc={r.returncode}: {(r.stderr or r.stdout).strip()[:200]}', file=sys.stderr)
                return False
            vals = []
            for l in r.stdout.splitlines():
                ll = l.lower()
                if '=' in l and ('i(vp)' in ll or 'vp' in ll):
                    try:
                        vals.append(float(l.split('=')[-1].strip()))
                    except ValueError:
                        continue
            for idx, (vg1, vg2, vg3, va, iam) in enumerate(eval_rows):
                pt_lbl = f'Vg1={vg1:g},Vg2={vg2:g},Va={va:g}' if n_pins == 4 else f'Vg1={vg1:g},Vg2={vg2:g},Vg3={vg3:g},Va={va:g}'
                val = vals[idx] if idx < len(vals) else float('nan')
                if math.isnan(val):
                    rows_out.append((pt_lbl, iam, float('nan'), float('nan'), float('nan'), None))
                else:
                    abs_e = val - iam
                    rel_e = abs(abs_e) / max(abs(iam), 1e-12) * 100.0
                    rows_out.append((pt_lbl, iam, val, abs_e, rel_e, None))
        else:
          for idx, row in enumerate(data):
            cir = os.path.join(td, f'p{idx}.cir')
            if kind in ('diode', 'zener'):
                vv, im = row[0], row[1]
                deck = f"* verify\n.option tnom={temp_c:g}\n.temp {temp_c:g}\n{model_card}\nV1 a 0 {vv:g}\nD1 a 0 {model_name}\n.control\nop\nprint -i(V1)\n.endc\n.end\n"
                pt_lbl = f'V={vv:g}V'
                meas = im
            elif kind == 'bjt':
                vbe, vce, icm = row[0], row[1], row[2]
                ibm = row[3] if len(row) >= 4 else None
                if pol.upper() == 'P' and vce > 0:
                    vbe, vce, icm = -abs(vbe), -abs(vce), -abs(icm)
                    if ibm is not None:
                        ibm = -abs(ibm)
                pr_cmd = "print -i(VC)\nprint -i(VB)" if ibm is not None else "print -i(VC)"
                deck = f"* verify\n.option tnom={temp_c:g}\n.temp {temp_c:g}\n{model_card}\nVB b 0 {vbe:g}\nVC c 0 {vce:g}\nQ1 c b 0 {model_name}\n.control\nop\n{pr_cmd}\n.endc\n.end\n"
                pt_lbl = f'Vbe={vbe:g},Vce={vce:g}'
                meas = icm
            elif kind == 'jfet':
                vgs, vds, idm = row[0], row[1], row[2]
                if pol.upper() == 'P' and vds > 0:
                    vgs, vds, idm = abs(vgs), -abs(vds), -abs(idm)
                deck = f"* verify\n.option tnom={temp_c:g}\n.temp {temp_c:g}\n{model_card}\nVG g 0 {vgs:g}\nVD d 0 {vds:g}\nJ1 d g 0 {model_name}\n.control\nop\nprint -i(VD)\n.endc\n.end\n"
                pt_lbl = f'Vgs={vgs:g},Vds={vds:g}'
                meas = idm
            else:
                vg, va, iam = row[0], row[1], row[2]
                # Koren triode evaluated via B-source matching spice_deck
                import dk_engine as _dk
                lib_p = os.path.join(td, 't.lib')
                open(lib_p, 'w', encoding='utf-8').write(model_card + '\n')
                cards = _dk.parse_models(lib_p)
                tp = dict(_dk.TRIODE_DEF); tp.update(cards[model_name.upper()][1])
                b_expr = f'(V(p,0) > 0) ? (2/{tp["KG1"]:g})*pwr(max((V(p,0)/{tp["KP"]:g})*ln(1+exp(min({tp["KP"]:g}*(1/{tp["MU"]:g}+V(g,0)/sqrt({tp["KVB"]:g}+V(p,0)*V(p,0))),50))),0),{tp["EX"]:g}) : 0'
                deck = f"* verify\nVG g 0 {vg:g}\nVP p 0 {va:g}\nB1 p 0 I={{{b_expr}}}\n.control\nop\nprint -i(VP)\n.endc\n.end\n"
                pt_lbl = f'Vg={vg:g},Va={va:g}'
                meas = iam
            open(cir, 'w', encoding='utf-8').write(deck)
            ng = shutil.which('ngspice_con') or shutil.which('ngspice')
            _to = float(os.environ.get('GMK_TIMEOUT', '60') or '60')
            try:
                r = subprocess.run([ng, '-b', cir], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=td, timeout=_to)
            except subprocess.TimeoutExpired:
                print(f'FAIL timeout after {_to:g}s (ngspice)', file=sys.stderr)
                sys.exit(3)
            if r.returncode > 1 or (r.returncode != 0 and 'error' in (r.stderr or '').lower()):
                print(f'FAIL curve-check: ngspice exited with rc={r.returncode}: {(r.stderr or r.stdout).strip()[:200]}', file=sys.stderr)
                return False
            val, ib_val = None, None
            for l in r.stdout.splitlines():
                ll = l.lower()
                if '=' in l and ('i(' in ll or 'v1' in ll or 'vc' in ll or 'vd' in ll or 'vp' in ll or 'vb' in ll):
                    try:
                        num = float(l.split('=')[-1].strip())
                    except ValueError:
                        continue
                    if 'vb' in ll and ib_val is None:
                        ib_val = num
                    elif val is None:
                        val = num
            has_hfe = (kind == 'bjt' and len(row) >= 4 and abs(row[3]) > 0)
            if val is None or (has_hfe and ib_val is None):
                rows_out.append((pt_lbl, meas, float('nan'), float('nan'), float('nan'), None))
            else:
                abs_e = val - meas
                rel_e = abs(abs_e) / max(abs(meas), 1e-12) * 100.0
                hfe_info = None
                if has_hfe:
                    hfe_ds = abs(meas / row[3])
                    hfe_sp = abs(val / ib_val) if abs(ib_val) > 1e-18 else float('nan')
                    hfe_re = abs(hfe_sp - hfe_ds) / max(hfe_ds, 1e-12) * 100.0 if not math.isnan(hfe_sp) else float('nan')
                    hfe_info = (hfe_ds, hfe_sp, hfe_re)
                rows_out.append((pt_lbl, meas, val, abs_e, rel_e, hfe_info))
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
        finite_rels = [r[4] for r in rows_out if not math.isnan(r[4])]
        if len(finite_rels) != len(rows_out) or not rows_out:
            print(f'FAIL curve-check: ngspice returned no value at {len(rows_out) - len(finite_rels)}/{len(rows_out)} points')
            return False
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
        verify_with_ngspice.last_stats = {'max_rel_err': max_rel, 'median_rel_err': med, 'hfe_max_rel_err': hfe_max, 'hfe_median_rel_err': hfe_med, 'points': len(rows_out)}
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
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from gmk.core import digitizer_error
    e = digitizer_error(csv_p)
    if e: print('FAIL ' + e, file=sys.stderr); sys.exit(1)


def main():
    a = sys.argv[1:]
    if len(a) < 2 or a[0] not in ('diode', 'zener', 'bjt', 'jfet', 'triode', 'pentode', 'verify'):
        sys.exit(__doc__)
    mode = a[0]
    verify_sp = '--verify-spice' in a
    want_json = '--json' in a
    a = [x for x in a if x not in ('--verify-spice', '--json')]
    opt = {'--name': 'PART', '--src': 'MISSING_SRC', '--t': '27', '--pol': 'N', '--kind': 'diode', '--max-err': None, '--out': None, '--source': None, '--vg2': None}
    pos = []
    i = 1
    while i < len(a):
        if a[i] in opt and i + 1 < len(a):
            opt[a[i]] = a[i + 1]; i += 2
        else:
            pos.append(a[i]); i += 1
    if mode != 'pentode' and (opt['--source'] is not None or opt['--vg2'] is not None):
        print('FAIL --source and --vg2 belong to the pentode fit', file=sys.stderr); sys.exit(2)
    if mode == 'verify':
        if len(pos) != 3:
            print(__doc__, file=sys.stderr)
            sys.exit(2)
        if not opt['--out']:
            print('FAIL fit_curve.py verify requires --out <path> (or --out - to skip writing evidence)', file=sys.stderr)
            sys.exit(2)
        lib_p, mname, csv_p = pos
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import dk_engine as _dk
        from gmk.core import card_sha, csv_method, json_schema_v1, sha as _sha
        _refuse_by_eye(csv_p)
        cards = _dk.parse_models(lib_p)
        if mname.upper() not in cards:
            sys.exit(f'FAIL {mname} not found in {lib_p}')
        kind_m, p_m = cards[mname.upper()]
        card_str, _ = _dk.matched_card(mname.upper(), kind_m, p_m)
        k_arg = opt['--kind']
        d = _read_csv(csv_p, 2 if k_arg in ('diode', 'zener') else (5 if k_arg == 'pentode' else 3), 4 if k_arg == 'bjt' else (5 if k_arg == 'pentode' else None), kind=k_arg)
        try: me = None if (opt['--max-err'] is not None and opt['--max-err'].lower() == 'none') else (float(opt['--max-err']) if opt['--max-err'] is not None else DEFAULT_MAX_ERR)
        except ValueError: me = 'bad'
        if me == 'bad' or (me is not None and not math.isfinite(me)):
            print(f'FAIL --max-err {opt["--max-err"]!r} is not a number (percent); example: --max-err 10  (or --max-err none)', file=sys.stderr); sys.exit(2)
        verify_with_ngspice.last_stats = {}
        res = verify_with_ngspice(k_arg, card_str, mname.upper(), d, opt['--pol'], float(opt['--t']), me, DEFAULT_MAX_ERR if opt['--max-err'] is None else None)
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
            open(ep, 'w', encoding='utf8').write(f'# curve-check {mname.upper()} card sha256 {card_sha(lib_p, mname)} csv {csv_p.replace(os.sep, "/")} sha256 {_sha(csv_p, 8)} method {csv_method(csv_p)}\n'
                                                 f'# kind {k_arg} | max-err {thr_txt} | {len(d)} points | models {lib_p}\n'
                                                 f'{err_line}{hfe_line}{concl}\n')
            print(f'# evidence written: {ep}')
        if want_json:
            import json
            print(json.dumps(json_schema_v1('curve-check', True, model=mname.upper(), evidence=(None if ep == '-' else ep), **stats)))
        return

    if not pos:
        sys.exit(__doc__)
    if mode == 'pentode' and len(pos) > 1:
        print(f'FAIL pentode takes one CSV; not understood: {" ".join(pos[1:])}', file=sys.stderr); sys.exit(2)
    csv_p = pos[0]
    _refuse_by_eye(csv_p)
    vt = 1.38064852e-23 / 1.6021766208e-19 * (float(opt['--t']) + 273.15)
    if mode == 'diode':
        d = _read_csv(csv_p, 2)
        res = fit_diode(d[:, 0], d[:, 1], vt)
        print(f"* gmk: UNVERIFIED src={opt['--src']} fit_range={d[:,0].min():g}-{d[:,0].max():g}V max_err={res['max_rel_pct']:.2f}%")
        card = f".MODEL {opt['--name']} D (IS={res['IS']:.4e} N={res['N']:.4f} RS={res['RS']:.4g})"
        print(card)
    elif mode == 'zener':
        d = _read_csv(csv_p, 2)
        res = fit_zener(d[:, 0], d[:, 1], vt)
        print(f"* gmk: UNVERIFIED src={opt['--src']} fit_range={d[:,0].min():g}..{d[:,0].max():g}V max_err={res['max_rel_pct']:.2f}%")
        card = f".MODEL {opt['--name']} D (IS={res['IS']:.4e} N={res['N']:.4f} RS={res['RS']:.4g} BV={res['BV']:.4g} IBV={res['IBV']:.4e})"
        print(card)
    elif mode == 'bjt':
        d = _read_csv(csv_p, 3, 4)
        ib = d[:, 3] if d.shape[1] >= 4 else None
        res = fit_bjt(d[:, 0], d[:, 1], d[:, 2], ib, opt['--pol'], vt)
        typ = 'NPN' if opt['--pol'].upper() == 'N' else 'PNP'
        print(f"* gmk: UNVERIFIED src={opt['--src']} fit_range=Vbe[{d[:,0].min():g},{d[:,0].max():g}]V max_err={res['max_rel_pct']:.2f}%")
        ise_s = f" ISE={res['ISE']:.4e} NE={res['NE']:.4f}" if res.get('ISE', 0.0) > 0.0 else ""
        card = (f".MODEL {opt['--name']} {typ} (IS={res['IS']:.4e} BF={res['BF']:.4g} VAF={res['VAF']:.4g} "
                f"IKF={res['IKF']:.4e} NF={res['NF']:.4f} RB={res['RB']:.4g} RE={res['RE']:.4g}{ise_s})")
        print(card)
    elif mode == 'jfet':
        d = _read_csv(csv_p, 3)
        res = fit_jfet(d[:, 0], d[:, 1], d[:, 2], opt['--pol'])
        typ = 'NJF' if opt['--pol'].upper() == 'N' else 'PJF'
        print(f"* gmk: UNVERIFIED src={opt['--src']} fit_range=Vgs[{d[:,0].min():g},{d[:,0].max():g}]V max_err={res['max_rel_pct']:.2f}%")
        card = f".MODEL {opt['--name']} {typ} (VTO={res['VTO']:.4g} BETA={res['BETA']:.4e} LAMBDA={res['LAMBDA']:.4g})"
        print(card)
    elif mode == 'pentode':
        card, d = pentode_command(csv_p, opt)
    else:
        d = _read_csv(csv_p, 3)
        res = fit_triode(d[:, 0], d[:, 1], d[:, 2])
        print(f"* gmk: UNVERIFIED src={opt['--src']} fit_range=Va[{d[:,1].min():g},{d[:,1].max():g}]V max_err={res['max_rel_pct']:.2f}%")
        card = f".MODEL {opt['--name']} TRIODE (MU={res['MU']:.4g} EX={res['EX']:.4g} KG1={res['KG1']:.4g} KP={res['KP']:.4g} KVB={res['KVB']:.4g})"
        print(card)
    if verify_sp:
        verify_with_ngspice(mode, card, opt['--name'], d, opt['--pol'], float(opt['--t']))


if __name__ == '__main__':
    main()
