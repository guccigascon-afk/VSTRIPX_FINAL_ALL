"""gmk.dk.symfold — Exact emit-time parallel-device symmetry folding (L2_SYM5).

Zero C++ runtime / ABI change: folds strictly identical, symmetrically coupled,
stateless nonlinear devices directly in the emitted MNA matrices (Nv, Ni, devs).
"""
import check_sync

# Only stateless/memoryless device kinds are eligible for folding.
# Explicitly excluded:
#   CORE (kind 2): magnetic hysteresis / flux state
#   OPTO (kind 6): dynamic attack/release envelope state
#   OPAMP (kind 5), OPAMP_O (kind 10): internal feedback/output-stage pair
#   VCA (kind 7), OTA (kind 8): outside the verified stateless set
FOLDABLE_KINDS = frozenset(('D', 'Q', 'J', 'V', 'PENTODE'))

TOL_DRIVE = 1e-11
TOL_KM_REL = 1e-9
TOL_OUT_REL = 1e-11
TOL_SMW_REL = 1e-9


def _dev_bsz(kind):
    if kind == 'PENTODE':
        return 3
    if kind in ('Q', 'J', 'V', 'OPTO', 'VCA', 'OTA'):
        return 2
    return 1


def _dev_sig(dv):
    return (
        dv['kind'],
        int(dv.get('pol', 1)),
        tuple(sorted((k, float(v)) for k, v in dv['p'].items())),
    )


def _extract_G0_and_pots(S, rows, livepots, groups):
    """Build base conductance matrix G0 (with live pots removed) and pot descriptor list."""
    m = S['m']
    G0 = m['G'].copy()
    pots = []
    if not livepots or not groups:
        return G0, pots
    live_set = set(livepots)
    grp_ix = {g: i for i, g in enumerate(groups)}
    for e in S['el']:
        if e[0] != 'R':
            continue
        base = e[1].split('.')[0]
        if base not in live_set:
            continue
        ia, ib = m['ix'](e[2]), m['ix'](e[3])
        if ia < 0 and ib < 0:
            continue
        g = 1.0 / e[4]
        if ia >= 0:
            G0[ia, ia] -= g
        if ib >= 0:
            G0[ib, ib] -= g
        if ia >= 0 and ib >= 0:
            G0[ia, ib] += g
            G0[ib, ia] += g
        grp = base[:-1] if base[-1].isalpha() and len(base) > 2 and base[-2].isdigit() else base
        tot = check_sync.si(rows[base][1].split('@')[0])
        pots.append((ia, ib, tot, 1 if e[1].endswith('.HI') else 0, grp_ix[grp]))
    return G0, pots


def _assemble_G(G0, pots, pot_vals):
    """Assemble G(pot) identically to dk_rt/04_model_newton.h assembleG()."""
    G = G0.copy()
    for ia, ib, tot, hi, grp in pots:
        x = pot_vals[grp]
        R = max(tot * (1.0 - x if hi else x), 1e-3)
        g = 1.0 / R
        if ia >= 0:
            G[ia, ia] += g
        if ib >= 0:
            G[ib, ib] += g
        if ia >= 0 and ib >= 0:
            G[ia, ib] -= g
            G[ib, ia] -= g
    return G


def _eval_dk_mats(A, bu, bdc, U, Q, Nv, Ni, d, K):
    """Compute exact DK matrices (Pu, Pdc, PU, Km, DN, SN) from MNA matrix A."""
    import numpy as np
    ns = U.shape[1]
    nv = Nv.shape[0]
    rhs = np.column_stack([bu, bdc, U, Ni]) if ns > 0 else np.column_stack([bu, bdc, Ni])
    X = np.linalg.solve(A, rhs)
    if not np.all(np.isfinite(X)):
        return None
    X_u = X[:, 0]
    X_dc = X[:, 1]
    X_U = X[:, 2:2 + ns]
    X_N = X[:, 2 + ns:2 + ns + nv]

    Pu = Nv @ X_u
    Pdc = Nv @ X_dc
    PU = (Nv @ X_U) if ns > 0 else np.zeros((nv, 0))
    Km = Nv @ X_N
    DN = d @ X_N
    SN = (2.0 * K * (Q @ X_N)) if ns > 0 else np.zeros((0, nv))
    return (Pu, Pdc, PU, Km, DN, SN, X_N)


def _pair_symmetric_on_mats(ra, rb, ext_ports, mats):
    """Verify drive, coupling, and output/state symmetry between port slices ra and rb."""
    import numpy as np
    Pu, Pdc, PU, Km, DN, SN, _ = mats
    # 1. Drive symmetry
    if np.max(np.abs(Pu[ra] - Pu[rb])) > TOL_DRIVE:
        return False
    if np.max(np.abs(Pdc[ra] - Pdc[rb])) > TOL_DRIVE:
        return False
    if PU.shape[1] > 0 and np.max(np.abs(PU[ra, :] - PU[rb, :])) > TOL_DRIVE:
        return False
    # 2. Coupling symmetry (self, cross, and all external ports)
    scale_k = max(1.0, float(np.max(np.abs(Km))))
    tol_k = TOL_KM_REL * scale_k
    if np.max(np.abs(Km[np.ix_(ra, ra)] - Km[np.ix_(rb, rb)])) > tol_k:
        return False
    if np.max(np.abs(Km[np.ix_(ra, rb)] - Km[np.ix_(rb, ra)])) > tol_k:
        return False
    if ext_ports:
        if np.max(np.abs(Km[np.ix_(ra, ext_ports)] - Km[np.ix_(rb, ext_ports)])) > tol_k:
            return False
        if np.max(np.abs(Km[np.ix_(ext_ports, ra)] - Km[np.ix_(ext_ports, rb)])) > tol_k:
            return False
    # 3. Output & state symmetry
    scale_d = max(1.0, float(np.max(np.abs(DN))))
    if np.max(np.abs(DN[ra] - DN[rb])) > TOL_OUT_REL * scale_d:
        return False
    if SN.shape[0] > 0:
        scale_s = max(1.0, float(np.max(np.abs(SN))))
        if np.max(np.abs(SN[:, ra] - SN[:, rb])) > TOL_OUT_REL * scale_s:
            return False
    return True


def _smw_pot_vec_symmetric(A, Nv, X_N, pots, ra, rb):
    """Direct Woodbury/SMW factor symmetry check for unpaired (non-ganged) pot elements.

    If a pot element p is the sole element with its (group, hi, tot) signature, then
    folding ra and rb is invariant under arbitrary delta_g_p iff:
        Nv[ra] @ A^-1 @ w_p == Nv[rb] @ A^-1 @ w_p
        (w_p^T @ A^-1 @ Ni)[ra] == (w_p^T @ A^-1 @ Ni)[rb]
    Dual/multi-gang elements sharing (group, hi, tot) move together and are verified
    exactly by the full group pot-sweep matrix checks in _build_eval_states().
    """
    import numpy as np
    if not pots:
        return True
    sig_counts = {}
    for _, _, tot, hi, grp in pots:
        key = (grp, hi, float(tot))
        sig_counts[key] = sig_counts.get(key, 0) + 1
    M = A.shape[0]
    for ia, ib, tot, hi, grp in pots:
        key = (grp, hi, float(tot))
        if sig_counts[key] > 1:
            continue
        w = np.zeros(M)
        if ia >= 0:
            w[ia] += 1.0
        if ib >= 0:
            w[ib] -= 1.0
        z = np.linalg.solve(A, w)
        if not np.all(np.isfinite(z)):
            return False
        nvz = Nv @ z
        scale_z = max(1.0, float(np.max(np.abs(nvz))))
        if np.max(np.abs(nvz[ra] - nvz[rb])) > TOL_SMW_REL * scale_z:
            return False
        wx = w @ X_N
        scale_w = max(1.0, float(np.max(np.abs(wx))))
        if np.max(np.abs(wx[ra] - wx[rb])) > TOL_SMW_REL * scale_w:
            return False
    return True


def _build_eval_states(active_groups, n_groups):
    """Build (K, pot_vals) sample points covering DC, AC, and full live-pot sweeps."""
    k_nom = 2.0 * 96000.0
    k_list = (0.0, 2.0 * 48000.0, 2.0 * 192000.0)
    pot_nom = [0.5] * n_groups
    states = [(K, pot_nom) for K in k_list]
    if not active_groups:
        return states

    sweep_pts = (0.0, 0.25, 0.5, 0.75, 1.0)
    seen = {(K, tuple(pot_nom)) for K, _ in states}

    def add_state(K, pv):
        key = (K, tuple(pv))
        if key not in seen:
            seen.add(key)
            states.append((K, pv))

    # Per-group sweep at both DC (K=0) and AC (K=k_nom)
    for g in active_groups:
        for val in sweep_pts:
            pv = list(pot_nom)
            pv[g] = val
            add_state(k_nom, pv)
            add_state(0.0, pv)

    # Off-center combined points catch cross-pot cancellation if 2+ active groups exist
    if len(active_groups) >= 2:
        for bg in (0.13, 0.25, 0.75, 0.89):
            pv = list(pot_nom)
            for g in active_groups:
                pv[g] = bg
            add_state(k_nom, pv)
            add_state(0.0, pv)
        # Corners (up to 16) for up to 4 active groups
        if len(active_groups) <= 4:
            n_c = 1 << len(active_groups)
            for mask in range(n_c):
                pv = list(pot_nom)
                for bit, g in enumerate(active_groups):
                    pv[g] = 1.0 if (mask & (1 << bit)) else 0.0
                add_state(k_nom, pv)
    return states


def _group_exact_on_mats(group_ports, ext_ports, mats):
    """Verify full group closure: every member g in G matches rep=G[0] on every term."""
    import numpy as np
    if len(group_ports) < 2:
        return True
    ra = group_ports[0]
    Km = mats[3]
    scale_k = max(1.0, float(np.max(np.abs(Km))))
    tol_k = TOL_KM_REL * scale_k
    for m_idx in range(1, len(group_ports)):
        rb = group_ports[m_idx]
        other_in_grp = [p for j, gp in enumerate(group_ports) if j not in (0, m_idx) for p in gp]
        if not _pair_symmetric_on_mats(ra, rb, ext_ports + other_in_grp, mats):
            return False
    # Sum-closure check: sum_{h in G} Km[rg, rh] must equal sum_{h in G} Km[ra, rh] for all g in G
    row_sum_a = sum(Km[np.ix_(ra, rh)] for rh in group_ports)
    for rg in group_ports[1:]:
        row_sum_g = sum(Km[np.ix_(rg, rh)] for rh in group_ports)
        if np.max(np.abs(row_sum_g - row_sum_a)) > tol_k * len(group_ports):
            return False
    return True


def fold_parallel_symmetry(S, rows, livepots, groups):
    """Return (S_out, notes) with exact parallel-device symmetry groups folded.

    Never mutates S in place. If no group qualifies or any numerical check fails,
    returns (S, []) unchanged.
    """
    import numpy as np
    import dk_engine as dk

    devs = S['devs']
    if len(devs) < 2:
        return S, []

    # Group eligible devices by exact (kind, polarity, parameter-values) signature.
    buckets = {}
    for idx, dv in enumerate(devs):
        if dv['kind'] not in FOLDABLE_KINDS:
            continue
        sig = _dev_sig(dv)
        buckets.setdefault(sig, []).append(idx)
    cand_buckets = [idxs for idxs in buckets.values() if len(idxs) >= 2]
    if not cand_buckets:
        return S, []

    m = S['m']
    model = S['model']
    Nv = model.Nv
    Ni = model.Ni
    U, Q = m['U'], m['Q']
    Cd = U @ Q
    bu, bdc, d = m['bu'], m['bdc'], m['d']

    G0, pots = _extract_G0_and_pots(S, rows, livepots, groups)
    active_groups = sorted({p[4] for p in pots})
    eval_states = _build_eval_states(active_groups, len(groups))

    # Precompute DK matrices at every (K, pot) test state.
    mats_list = []
    nom_entry = None
    k_nom = 2.0 * 96000.0
    pot_nom = [0.5] * len(groups)
    try:
        for K, pv in eval_states:
            G = _assemble_G(G0, pots, pv)
            A = G + K * Cd
            mats = _eval_dk_mats(A, bu, bdc, U, Q, Nv, Ni, d, K)
            if mats is None:
                return S, []
            mats_list.append(mats)
            if K == k_nom and list(pv) == pot_nom:
                nom_entry = (A, mats)
        if nom_entry is None:
            G = _assemble_G(G0, pots, pot_nom)
            A_nom = G + k_nom * Cd
            m_nom = _eval_dk_mats(A_nom, bu, bdc, U, Q, Nv, Ni, d, k_nom)
            if m_nom is None:
                return S, []
            nom_entry = (A_nom, m_nom)
    except np.linalg.LinAlgError:
        return S, []

    A_nom, mats_nom = nom_entry
    X_N_nom = mats_nom[6]

    dev_ports = [list(range(dv['k'], dv['k'] + _dev_bsz(dv['kind']))) for dv in devs]
    nv_orig = Nv.shape[0]
    all_ports = set(range(nv_orig))

    # Partition each signature bucket into verified exact symmetry groups.
    fold_groups = []
    for idxs in cand_buckets:
        remaining = list(idxs)
        while len(remaining) >= 2:
            rep = remaining.pop(0)
            grp = [rep]
            still_rem = []
            for cand in remaining:
                ra, rb = dev_ports[rep], dev_ports[cand]
                pair_ports = set(ra) | set(rb)
                ext = sorted(all_ports - pair_ports)
                ok = True
                try:
                    if pots and not _smw_pot_vec_symmetric(A_nom, Nv, X_N_nom, pots, ra, rb):
                        ok = False
                    if ok:
                        for mats in mats_list:
                            if not _pair_symmetric_on_mats(ra, rb, ext, mats):
                                ok = False
                                break
                except np.linalg.LinAlgError:
                    ok = False
                if ok:
                    grp.append(cand)
                else:
                    still_rem.append(cand)
            remaining = still_rem
            if len(grp) >= 2:
                # Final full-group closure check across all (K, pot) states
                g_ports = [dev_ports[i] for i in grp]
                g_port_set = {p for gp in g_ports for p in gp}
                g_ext = sorted(all_ports - g_port_set)
                if all(_group_exact_on_mats(g_ports, g_ext, mats) for mats in mats_list):
                    fold_groups.append(grp)

    if not fold_groups:
        return S, []

    # Apply exact algebraic fold:
    #   Ni_red[:, C_rep] = sum_{g in G} Ni[:, C_g]
    #   Keep Nv[R_rep, :] unchanged; drop rows/cols & dev entries of duplicates.
    drop_devs = set()
    drop_ports = set()
    Ni_new = Ni.copy()
    group_descs = []
    for grp in fold_groups:
        rep = grp[0]
        ra = dev_ports[rep]
        for dup in grp[1:]:
            rd = dev_ports[dup]
            Ni_new[:, ra] += Ni[:, rd]
            drop_devs.add(dup)
            drop_ports.update(rd)
        refs = '+'.join(devs[i]['ref'] for i in grp)
        group_descs.append(f'{refs} -> {devs[rep]["ref"]}')

    keep_ports = [p for p in range(nv_orig) if p not in drop_ports]
    Nv_red = Nv[keep_ports, :].copy()
    Ni_red = Ni_new[:, keep_ports].copy()

    devs_red = []
    nk = 0
    for idx, dv in enumerate(devs):
        if idx in drop_devs:
            continue
        nd = dict(dv)
        nd['k'] = nk
        nk += _dev_bsz(nd['kind'])
        devs_red.append(nd)

    model_red = dk.NLModel(m, Nv_red, Ni_red, devs_red, S['f'] * S['ppc'], S['model'].temp_c)
    S_out = dict(S)
    S_out['devs'] = devs_red
    S_out['model'] = model_red

    nv_red = Nv_red.shape[0]
    note = f'{", ".join(group_descs)} (nv {nv_orig}->{nv_red})'
    return S_out, [note]
