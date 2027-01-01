"""gmk.model_swap — S5 UNVERIFIED model-swap A/B comparator (dk or spice + ear verdict)."""
import math
import os
import re
import shlex
import shutil
import sys
import tempfile

from gmk.core import VERSION, ngspice_bin, sha, usage_exit
from gmk.dk.common import per_auto, thd_pct
from gmk.dk.setup import dk_setup, dk_sweep
from gmk.ear import EAR, compare_sweep, verdict as ear_verdict, worst as ear_worst
from gmk.inputs import levels as parse_levels, num as parse_num, take_opts
from gmk.spice import fixtures, ng_tran, run_ngspice, spice_deck


def _swap_netlist_text(net_path, target, alt, board=None):
    """Replace model token of parts matching ref or model `target` with `alt`.
    Returns (new_text, matched_descriptions)."""
    with open(net_path, encoding='utf-8', errors='replace') as f:
        lines = f.read().splitlines(keepends=True)
    out = []
    matched = []
    cur_board = None
    tgt_u = target.upper()
    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith('.section'):
            parts = stripped.split('#', 1)[0].split()
            cur_board = parts[1] if len(parts) > 1 else None
            out.append(line)
            continue
        if not stripped or stripped.startswith('#') or stripped.startswith('.'):
            out.append(line)
            continue
        if board and cur_board not in (board, None):
            out.append(line)
            continue
        code, hash_sep, comment = line.partition('#')
        toks = code.split()
        if len(toks) >= 3 and (toks[0].upper() == tgt_u or toks[2].upper() == tgt_u):
            old_val = toks[2]
            m = re.match(r'^(\s*\S+\s+\S+\s+)(\S+)(.*)$', code, re.S)
            if m:
                code = f'{m.group(1)}{alt}{m.group(3)}'
                matched.append(f'{toks[0]}({old_val}->{alt})')
                out.append(f'{code}{hash_sep}{comment}')
                continue
        out.append(line)
    return ''.join(out), matched


def _run_dk_case(net_path, opt, levels, f_hz, per, ana):
    """Run dk transient sweep and collect both sweep dicts and steady-state waveforms."""
    import numpy as np
    S = dk_setup(net_path, opt)
    rows = dk_sweep(S, levels, per, ana)
    model, ppc = S['model'], S['ppc']
    n_ana = ana * ppc
    sweep = {}
    wavs = {}
    for row in rows:
        lev, od, g, hs, settled, amp = row
        d = {'in_dbu': lev, 'out_dbu': od, 'gain_db': g, 'thd_pct': thd_pct(hs)}
        for k, hdb in enumerate(hs, 2):
            d[f'h{k}'] = hdb
        sweep[round(lev, 2)] = d
        t = np.arange(per * ppc)
        y = model.run(amp * np.sin(2.0 * math.pi * t / ppc))
        wavs[round(lev, 2)] = np.asarray(y[-n_ana:], dtype=float)
    return sweep, wavs, model.dc_ok, model.stats, int(round(f_hz * ppc))


def _run_spice_case(net_path, opt, levels, f_hz, per, ana, ppc):
    """Run ngspice transient sweep and collect sweep dicts and steady-state waveforms."""
    import numpy as np
    if not ngspice_bin():
        sys.exit('FAIL model-swap --engine spice: ngspice not found on PATH')
    gnd = set(opt['--gnd'].split(','))
    sets = dict(kv.split('=', 1) for kv in opt['--set'].split(',') if kv)
    fx = fixtures([p for p in opt['--map'].split(',') if p])[0] if opt['--map'] else {}
    load = [x for x in opt['--load'].split(';') if x]
    ng = lambda x: ('0' if x in gnd else x) if x else None
    pin = [ng(x) for x in ((opt['--in'] or '').split(',') + [None])[:2]]
    po = [ng(x) for x in ((opt['--out'] or '').split(',') + [None])[:2]]
    rs = float(opt['--rs'] or 0)
    rs_txt = ''
    if rs and pin[0]:
        legs = [x for x in pin[:2] if x and x != '0']
        rs_txt = ''.join(f'R_GMKSRC{q} gmk_src{q} {x} {rs / len(legs):g}\n' for q, x in enumerate(legs))
        pin = [f'gmk_src{q}' for q in range(len(legs))] + [None]
    expr = f'v({po[0]})-v({po[1]})' if (po[1] and po[1] != '0') else f'v({po[0]})'
    lin_vecs = f'v({po[0]}) v({po[1]})' if (po[1] and po[1] != '0') else f'v({po[0]})'
    sweep = {}
    wavs = {}
    for lev in levels:
        amp = math.sqrt(2.0) * 0.7746 * 10.0 ** (lev / 20.0)
        src = (f'V_IN0 {pin[0]} 0 sin(0 {amp / 2:g} {f_hz:g})\nV_IN1 {pin[1]} 0 sin(0 {-amp / 2:g} {f_hz:g})'
               if (pin[1] and pin[1] != '0') else f'V_IN0 {pin[0]} 0 sin(0 {amp:g} {f_hz:g})')
        dt = 1.0 / (f_hz * ppc)
        t_tot = per / f_hz
        td = tempfile.mkdtemp(prefix='gmk_mswap_sp_')
        try:
            an = f'.tran {dt} {t_tot} 0 {dt}\n.control\nrun\nlinearize {lin_vecs}\nwrdata y.txt {expr}\n.endc'
            text, _, _ = spice_deck(net_path, opt['--board'], sets, opt['--models'], fx, gnd, load, rs_txt + src, an)
            o = run_ngspice(text, td)
            y = ng_tran(o, os.path.join(td, 'y.txt'), t_tot)
        finally:
            shutil.rmtree(td, ignore_errors=True)
        n_ana = min(len(y), ana * ppc)
        seg = np.asarray(y[-n_ana:], dtype=float)
        Y = np.abs(np.fft.rfft(seg)) / n_ana * 2.0
        h = [float(Y[ana * q]) if ana * q < len(Y) else 0.0 for q in range(1, 8)]
        hs = [20.0 * math.log10(max(x, 1e-15) / max(h[0], 1e-30)) for x in h[1:]]
        d = {
            'in_dbu': lev,
            'out_dbu': 20.0 * math.log10(max(h[0], 1e-30) / (math.sqrt(2.0) * 0.7746)),
            'gain_db': 20.0 * math.log10(max(h[0], 1e-30) / amp),
            'thd_pct': thd_pct(hs),
        }
        for k, hdb in enumerate(hs, 2):
            d[f'h{k}'] = hdb
        sweep[round(lev, 2)] = d
        wavs[round(lev, 2)] = seg
    return sweep, wavs, True, {}, int(round(f_hz * ppc))


def cmd_model_swap(a):
    """gmk.py model-swap <net> --models <lib> --ref <REF|MODEL> --alt <ALT_MODEL> --in A[,B] --out C[,D]
         [--map m] [--set S] [--load L] [--rs R] [--gnd 0V,GND] [--board B]
         [--f 1000] [--levels -20,0] [--engine dk|spice] [--per auto] [--ana 10] [--ppc auto] [--save FILE]
    Swap one part ref or all parts using a model to <ALT_MODEL> in a temporary netlist, compare baseline vs swapped
    with dk (or ngspice) and ear rules, print delta gain/THD/null and verdict (`BỎ QUA` / `NGHE RA`)."""
    import dk_engine as dk
    import numpy as np

    cmd_line = '# cmd: python3 -I gmk.py model-swap ' + ' '.join(shlex.quote(x) for x in a)
    a = list(a)
    opt = {
        '--models': None, '--ref': None, '--alt': None, '--in': None, '--out': None,
        '--map': '', '--set': '', '--close': '', '--load': '', '--rs': '0', '--gnd': '0V,GND',
        '--board': None, '--f': '1000', '--levels': '-20,0', '--engine': 'dk',
        '--per': 'auto', '--ana': '10', '--ppc': 'auto', '--core': 'on', '--save': None,
        '--opamp': '', '--linearize': '', '--fit': '',
    }
    take_opts(a, opt)
    if len(a) != 1 or not opt['--models'] or not opt['--ref'] or not opt['--alt'] or not opt['--in'] or not opt['--out']:
        usage_exit(cmd_model_swap.__doc__)
    net = a[0]
    models_path = opt['--models']
    if not os.path.isfile(net):
        sys.exit(f'FAIL model-swap: netlist not found: {net}')
    if not os.path.isfile(models_path):
        sys.exit(f'FAIL model-swap: models library not found: {models_path}')
    engine = opt['--engine'].lower()
    if engine not in ('dk', 'spice'):
        sys.exit(f'FAIL model-swap: --engine must be dk or spice (got {opt["--engine"]!r})')

    cards = dk.parse_models(models_path)
    alt = opt['--alt']
    if alt.upper() not in cards:
        sys.exit(f'FAIL model-swap: alt model {alt} not found in {models_path}')

    swapped_txt, matched = _swap_netlist_text(net, opt['--ref'], alt, opt['--board'])
    if not matched:
        scope = f' on board {opt["--board"]}' if opt['--board'] else ''
        sys.exit(f'FAIL model-swap: no part or model matching {opt["--ref"]!r} found in {net}{scope}')

    f_hz = parse_num(opt['--f'], '--f', '1000', positive=True)
    levs = parse_levels(opt['--levels'])
    per = per_auto(f_hz, opt['--per'] if opt['--per'] == 'auto' else int(opt['--per']))
    ana = int(opt['--ana'])
    if ana >= per:
        per = ana + 10

    with tempfile.TemporaryDirectory(prefix='gmk_mswap_') as td:
        swap_net = os.path.join(td, 'swapped.net')
        with open(swap_net, 'w', encoding='utf-8') as f:
            f.write(swapped_txt)
        if engine == 'dk':
            sw_base, w_base, ok_base, _, _ = _run_dk_case(net, opt, levs, f_hz, per, ana)
            sw_alt, w_alt, ok_alt, _, _ = _run_dk_case(swap_net, opt, levs, f_hz, per, ana)
        else:
            ppc = int(opt['--ppc']) if opt['--ppc'] != 'auto' else 256
            sw_base, w_base, ok_base, _, _ = _run_spice_case(net, opt, levs, f_hz, per, ana, ppc)
            sw_alt, w_alt, ok_alt, _, _ = _run_spice_case(swap_net, opt, levs, f_hz, per, ana, ppc)

    if not (ok_base and ok_alt):
        sys.exit(f'FAIL model-swap: DC op did not converge (base={ok_base}, alt={ok_alt})')

    ear_out = {'rows': [], 'sum': False}
    compare_sweep(sw_base, sw_alt, ear_out)

    detail_lines = []
    worst_null = -300.0
    max_dgain = 0.0
    max_dthd_pct = 0.0
    verdicts = []
    for lev in levs:
        k = round(lev, 2)
        a_row, b_row = sw_base[k], sw_alt[k]
        if not (
            math.isfinite(a_row['gain_db'])
            and math.isfinite(b_row['gain_db'])
            and math.isfinite(a_row['thd_pct'])
            and math.isfinite(b_row['thd_pct'])
        ):
            sys.exit(f'FAIL model-swap: non-finite gain/THD at {lev:+.1f} dBu')
        dg = b_row['gain_db'] - a_row['gain_db']
        dt = b_row['thd_pct'] - a_row['thd_pct']
        ya, yb = w_base[k], w_alt[k]
        n = min(len(ya), len(yb))
        if n <= 0 or not (all(math.isfinite(float(x)) for x in ya[:n]) and all(math.isfinite(float(x)) for x in yb[:n])):
            sys.exit(f'FAIL model-swap: non-finite or empty waveform at {lev:+.1f} dBu')
        diff_rms = float(np.sqrt(np.mean((yb[:n] - ya[:n]) ** 2)))
        ref_rms = max(float(np.sqrt(np.mean(ya[:n] ** 2))), 1e-30)
        null_db = 20.0 * math.log10(max(diff_rms / ref_rms, 1e-15))
        if not all(math.isfinite(v) for v in (dg, dt, diff_rms, ref_rms, null_db)):
            sys.exit(f'FAIL model-swap: non-finite comparison metric at {lev:+.1f} dBu')
        worst_null = max(worst_null, null_db)
        max_dgain = max(max_dgain, abs(dg))
        max_dthd_pct = max(max_dthd_pct, abs(dt))
        v_gain = ear_verdict(abs(dg), EAR[0][1], EAR[0][2])
        verdicts.append(v_gain)
        detail_lines.append(
            f'{lev:+6.1f} dBu | gain {a_row["gain_db"]:+.3f} -> {b_row["gain_db"]:+.3f} dB (d {dg:+.3f})'
            f' | THD {a_row["thd_pct"]:.4f}% -> {b_row["thd_pct"]:.4f}% (d {dt:+.4f}%)'
            f' | null {null_db:+.2f} dB | {v_gain}'
        )

    if not all(math.isfinite(v) for v in (worst_null, max_dgain, max_dthd_pct)):
        sys.exit('FAIL model-swap: non-finite summary metric')

    for rline in ear_out['rows']:
        for tag in ('SỬA', 'GHI (xem os-pick)', 'BỎ QUA'):
            if tag in rline:
                verdicts.append(tag)
                break

    w_v = ear_worst(verdicts)
    is_audible = (w_v != 'BỎ QUA') or (worst_null >= -60.0)
    final_tag = 'NGHE RA' if is_audible else 'BỎ QUA'
    op_note = ''

    lines = [
        cmd_line,
        f'# gmk {VERSION} model-swap | engine {engine} | f {f_hz:g} Hz | levels {opt["--levels"]}{op_note}',
        f'# netlist {net} sha256 {sha(net, 8)}',
        f'# models {models_path} sha256 {sha(models_path, 8)}',
        f'# swap {opt["--ref"]} -> {alt}: {", ".join(matched)}',
        *detail_lines,
        *ear_out['rows'],
        f'# summary: max |dGain| {max_dgain:.3f} dB | max |dTHD| {max_dthd_pct:.4f}% | worst null {worst_null:+.2f} dB | ear {w_v}',
        f'=> {final_tag} (model-swap {opt["--ref"]} -> {alt})',
    ]
    body = '\n'.join(lines) + '\n'
    print(body, end='')
    if opt['--save']:
        os.makedirs(os.path.dirname(os.path.abspath(opt['--save'])), exist_ok=True)
        with open(opt['--save'], 'w', encoding='utf-8') as f:
            f.write(body)
    sys.exit(0)
