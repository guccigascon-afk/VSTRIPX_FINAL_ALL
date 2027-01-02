"""gmk.dk.partition — Multi-stage partitioned DK emission & verification."""
import fnmatch, hashlib, math, os, re, shutil, subprocess, sys, tempfile
from gmk.core import (
    json_schema_v1, usage_exit, KIT, VERSION, rel_or_abs, setpos, sha,
)
from gmk import highway
import audit_netlist

from gmk.dk.common import _config_cpp_literal, full_scale_warn, grid_bias_warn
from gmk.dk.regen import args_line
from gmk.dk.setup import dk_setup
from gmk.dk.symfold import fold_parallel_symmetry


def _ac_node(S, f_hz, node):
    """small-signal node voltage per unit source at f_hz, linearised at the DC operating point of S's model (same Y as the Thevenin step)."""
    import numpy as np
    M_ = S['model']; _, ok = M_.dc()
    if not ok: raise ValueError('DC failed')
    _, J = M_.dev.eval(M_.v_dc)
    Y = S['m']['G'] + 1j * 2 * math.pi * f_hz * (S['m']['U'] @ S['m']['Q']) + M_.Ni @ J @ M_.Nv
    return complex(np.linalg.solve(Y, S['m']['b'].astype(complex))[S['ix'](node)])


def _ac_out(S, f_hz):
    """small-signal stage output d.x per unit source at f_hz (= node voltage for an open cut, Thevenin voltage for a loaded cut)."""
    import numpy as np
    M_ = S['model']; _, ok = M_.dc()
    if not ok: raise ValueError('DC failed')
    _, J = M_.dev.eval(M_.v_dc)
    Y = S['m']['G'] + 1j * 2 * math.pi * f_hz * (S['m']['U'] @ S['m']['Q']) + M_.Ni @ J @ M_.Nv
    return complex(S['m']['d'] @ np.linalg.solve(Y, S['m']['b'].astype(complex)))


def cut_loading_error(S_mono, stage_S, cut_nodes, out_node, freqs):
    """Linear (small-signal) coupling error of a sequential cut. The kit drives stage k+1 with the OPEN-circuit output of stage k behind a series
    resistance Re(Z_out(1 kHz)) (partition.py dk_partition, `rs_next`): exact for a purely resistive source impedance, wrong when Z_out is
    reactive / frequency dependent (error ~ (Z_out - Re Z_out(1k)) / (Z_out + Z_load)). Returns ({cut: worst dB}, end-to-end dB), dB = 20 log10 |H_kit - H_mono| / |H_mono|."""
    import numpy as np
    per = {c: -300.0 for c in cut_nodes}; e2e = -300.0
    for f in freqs:
        Hm = lambda n: _ac_node(S_mono, f, n)
        cum = 1.0 + 0j
        for i, c in enumerate(cut_nodes):
            st_out = _ac_out(stage_S[i], f)                          # output of stage i (open voltage, or Thevenin voltage of a loaded cut)
            st_in = _ac_node(stage_S[i + 1], f, c)                   # same node as seen by stage i+1: divider Rs/Z_load
            cum *= st_out
            v_kit = cum * st_in
            h = Hm(c)
            if not (np.isfinite(st_out) and np.isfinite(st_in) and np.isfinite(cum) and np.isfinite(v_kit) and np.isfinite(h)):
                raise ValueError('non-finite cut-loading response')
            db_c = 20.0 * math.log10(max(abs(v_kit - h), 1e-30) / max(abs(h), 1e-30))
            if not math.isfinite(db_c):
                raise ValueError('non-finite cut-loading response')
            per[c] = max(per[c], db_c)
        h_o = Hm(out_node)
        st_last = _ac_node(stage_S[-1], f, out_node)
        k_o = cum * st_last
        if not (np.isfinite(h_o) and np.isfinite(st_last) and np.isfinite(k_o)):
            raise ValueError('non-finite cut-loading response')
        db_o = 20.0 * math.log10(max(abs(k_o - h_o), 1e-30) / max(abs(h_o), 1e-30))
        if not math.isfinite(db_o):
            raise ValueError('non-finite cut-loading response')
        e2e = max(e2e, db_o)
    return per, e2e

_LOADCUT = {}   # subnet path -> (cut node, dummy-load mid node, alpha = rs/Rin): output = v_cut + alpha*(v_cut - v_mid) = Thevenin-equivalent open voltage


def _st_setup(path, o):
    from gmk.dk.setup import dk_setup as _ds
    S = _ds(path, o)
    lc = _LOADCUT.get(path)
    if lc:
        c, mid, a = lc; d = S['m']['d'].copy(); d[S['ix'](c)] += a; d[S['ix'](mid)] -= a; S['m']['d'] = d
    return S


def _replica_lines(dn_path, cnode, common, devs, mid):
    """passive elements of the downstream subnet reachable from cnode without crossing a nonlinear device terminal or a rail;
    returned only when they hold a live POT/RHEOSTAT (downstream input impedance moves with a knob). cnode -> LDCUT* in the copies."""
    dev_nodes = {n for dv in devs for n in dv['n'].values()}
    with open(dn_path, encoding='utf-8') as f:
        lines = [l for l in f.read().splitlines() if l.strip() and not l.strip().startswith(('#', '.'))]
    pas = []
    for l in lines:
        t = l.split()
        if len(t) < 4 or t[1].upper() not in ('R', 'C', 'L', 'POT', 'RHEOSTAT', 'SWITCH'): continue
        pas.append((t, {kv.split('=', 1)[1] for kv in t[3:] if '=' in kv}))
    seen = {cnode}; front = [cnode]; take = []
    while front:
        n = front.pop()
        for i, (t, ns) in enumerate(pas):
            if i in take or n not in ns: continue
            take.append(i)
            for m in ns:
                if m not in seen and m not in common and m != '-':
                    seen.add(m)
                    if m not in dev_nodes: front.append(m)
    if not any(pas[i][0][1].upper() in ('POT', 'RHEOSTAT') for i in take): return []
    return [' '.join(w if '=' not in w or w.split('=', 1)[1] != cnode else w.split('=', 1)[0] + '=' + mid for w in pas[i][0]) for i in sorted(take)]


def _filter_linearize(lin_str, refs):
    """Filter comma-separated --linearize ref/glob tokens to those matching at least one part in `refs`."""
    out = []
    seen = set()
    ref_list = tuple(refs or ())
    for tok in str(lin_str or '').split(','):
        t = tok.strip()
        if not t or t in seen:
            continue
        if any(fnmatch.fnmatchcase(r, t) for r in ref_list):
            out.append(t)
            seen.add(t)
    return ','.join(out)


def dk_partition(net, opt):
    """dk partition <net> --cut NODE[,NODE2,...] --models lib --map m --in A[,B] --out C[,D] [--board B]
       --config NAME=SET[;...] --name ns [--outdir DIR] [--table auto|K,R,N] [--table-fs 96000,...] [--table-vin V|V,S2=A,S4=B|S2=A] [--vfs-in V] [--os 2|4|6|8]
       [--linearize-stage1 Q1,Q2,Q3] [--cut-check fail|warn|off] [--cut-load on|off] [--no-sym-fold] [--oracle-monolithic] [--fs 96000] [--level 20] [--null -60] [--test-pots 0.0,0.5,1.0] [--json]
       --cut-load on (default, 0.16.32): each upstream stage is loaded at its cut by the downstream input impedance (a copy of the downstream passive
       input network when it holds a knob, else Re Zin(1 kHz) behind a 0.01 Hz DC block) and outputs v_cut + Rs*i_load, the Thevenin voltage the next
       stage expects. Off = open-circuit upstream (pre-0.16.32): its nonlinear stages then swing as if unloaded (rude_tube OD null -39 dB vs -75 dB on)."""
    import fnmatch, json, tempfile
    import numpy as np, dk_engine as dk
    cut_nodes = [c.strip() for c in opt.get('--cut', '').split(',') if c.strip()]
    if not cut_nodes or not opt.get('--in') or not opt.get('--out'):
        usage_exit(dk_partition.__doc__)
    cut_label = ','.join(cut_nodes)
    cut_load = (opt.get('--cut-load') or 'on').lower()
    if cut_load not in ('on', 'off'): usage_exit(dk_partition.__doc__)
    _LOADCUT.clear()
    from gmk.inputs import table_vin, fail
    tv_common, tv_per = table_vin(opt['--table-vin']) if opt.get('--table-vin') else (None, {})
    bad_st = [i for i in tv_per if i > len(cut_nodes) + 1]
    if bad_st: fail(f'--table-vin {opt["--table-vin"]!r}: stage S{bad_st[0]} does not exist, --cut {cut_label} makes S1..S{len(cut_nodes) + 1}')
    want_json = bool(opt.get('--json'))
    do_oracle = bool(opt.get('--oracle-monolithic'))
    fs_test = float(opt.get('--fs') or 96000.0)
    level_dbu = float(opt.get('--level') or 20.0)
    null_lim = float(opt.get('--null') or -60.0)
    test_freqs = [float(x) for x in opt.get('--test-freqs', '50,1000,15000').split(',') if x.strip()]
    cfgs = [c.split('=', 1) for c in opt['--config'].split(';') if c] if opt.get('--config') else [('CFG', opt.get('--set', ''))]
    rows = {r: v for (b, r), v in audit_netlist.read(net)[0].items() if not opt['--board'] or b in (opt['--board'], None)}
    livepots = sorted({r for r, (t, v, p) in rows.items() if t in ('POT', 'RHEOSTAT') and '@' not in v})
    groups = sorted({r[:-1] if r[-1].isalpha() and len(r) > 2 and r[-2].isdigit() else r for r in livepots})
    gnd = set(opt['--gnd'].split(','))
    src_nodes = [x for x in opt['--in'].split(',') if x]
    dst_nodes = [x for x in opt['--out'].split(',') if x]

    def write_subnet(orig_path, keep_refs, out_path):
        out_l = []; refs_p = set()
        with open(orig_path, encoding='utf-8') as f:
            orig_lines = f.read().splitlines()
        for l in orig_lines:
            s = l.strip()
            if not s or s.startswith('#') or s.startswith('.'):
                out_l.append(l)
            elif s.split()[0] in keep_refs:
                out_l.append(l); refs_p.add(s.split()[0])
        with open(out_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(out_l) + '\n')
        return refs_p

    def filter_set(set_str, refs_p):
        kept = []
        for tok in set_str.split(','):
            if '=' not in tok: continue
            k, v = tok.split('=', 1)
            if any(r == k or (r[:-1] == k and r[-1].isalpha() and len(r) > 2 and r[-2].isdigit()) or fnmatch.fnmatchcase(r, k) for r in refs_p):
                kept.append(f'{k}={v}')
        return ','.join(kept)

    _LIVE_SRC = (
        '#include <cstdio>\n#include <cstdlib>\n#include "lv_dk.h"\n'
        'int main(int c,char**v){ for(int a=1;a<c;++a){ gmkdk::Model m; m.prepare(lv::cfg_0,atof(v[a]),nullptr); std::printf("%d\\n",(int)m.tableOn()); } return 0; }\n')

    def _tables_live(stage_label, e_lit_live, tabs, td_root):
        """M-B: tables are fitted/gated with the knobs fixed; the runtime may still keep Newton for the stage with its LIVE pots
        (Model::tblSetup: 2+ pot groups that change the nonlinear part). Prepare the emitted stage in the real runtime and keep only
        the rates whose table switches on; report the rest instead of embedding a table that never runs."""
        from gmk import tablegen
        cxx = tablegen.compiler()
        if not tabs:
            return tabs
        if not cxx:
            print(f'WARN --table {stage_label}: live-pot check failed (no C++ compiler): table dropped (Newton)')
            return {}
        d = tempfile.mkdtemp(prefix='gmk_plive_', dir=td_root)
        assert e_lit_live.endswith('}')
        with open(os.path.join(d, 'lv_dk.h'), 'w', encoding='utf-8') as f:
            f.write('\n'.join([
                '#pragma once', '#include "gmk_dk_runtime.h"', 'namespace lv {',
                f'inline const gmkdk::Config cfg_0 = {e_lit_live};', '}']))
        shutil.copy(os.path.join(KIT, 'templates', 'gmk_dk_runtime.h'), d)
        src = os.path.join(d, 'live.cpp')
        with open(src, 'w', encoding='utf-8') as f:
            f.write(_LIVE_SRC)
        exe = os.path.join(d, 'live')
        try:
            tablegen._cc(cxx, src, exe, d)
            rates = list(tabs)
            r = subprocess.run([exe] + [repr(float(x)) for x in rates], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180)
            on = r.stdout.split()
            if r.returncode or len(on) != len(rates):
                print(f'WARN --table {stage_label}: live-pot check failed (rc {r.returncode}): table dropped (Newton; it may never switch on)')
                return {}
        except Exception as e:
            print(f'WARN --table {stage_label}: live-pot check failed ({e}): table dropped (Newton; it may never switch on)')
            return {}
        finally:
            shutil.rmtree(d, ignore_errors=True)
        off = [rt for rt, f in zip(rates, on) if f != '1']
        if off:
            print(f'--table {stage_label}: runtime keeps Newton at {",".join(f"{float(x):g}" for x in off)} Hz with the live pots '
                  f'(table fitted with knobs fixed; 2+ pot groups change the nonlinear part of this stage) -> table dropped')
        return {rt: t for rt, t in tabs.items() if rt not in off}

    def _fit_stage_tables(stage_label, e_lit_fixed, has_gs, nv_st, vin_st, td_root):
        from gmk import tablegen
        spec = opt.get('--table') or ''
        if not spec or nv_st <= 0:
            return {}
        rates = [float(x) for x in opt.get('--table-fs', '').split(',') if x] or tablegen.solve_rates(int(opt.get('--os') or 8))
        kit_rt = os.path.join(KIT, 'templates', 'gmk_dk_runtime.h')
        tmps = []
        def build_h(tabs):
            d = tempfile.mkdtemp(prefix='gmk_ptbl_', dir=td_root); tmps.append(d)
            c_lit = e_lit_fixed
            if tabs:
                assert c_lit.endswith('}')
                c_lit = c_lit[:-1] + ('' if has_gs else ', 0.0') + ', {' + ','.join(tabs.values()) + '}}'
            hdr = '\n'.join([
                '#pragma once', '#include "gmk_dk_runtime.h"',
                'namespace st {',
                f'inline const gmkdk::Config cfg_0 = {c_lit};',
                'inline const gmkdk::Config* configs[] = { &cfg_0 };',
                'constexpr int nConfigs = 1;',
                '}'
            ])
            with open(os.path.join(d, 'st_dk.h'), 'w', encoding='utf-8') as f:
                f.write(hdr)
            shutil.copy(kit_rt, d)
            return d
        got = {}
        try:
            if spec == 'auto':
                r_def = min(3, nv_st)
                tries = [(2, r_def, 64), (2, r_def, 128), (2, r_def, 256), (2, r_def, 512)]
                if nv_st >= 3:
                    tries += [(3, r_def, 48), (3, r_def, 64)]
                rem_rates = list(rates)
                for v_scale in (1.0, 0.55):
                    if not rem_rates: break
                    vs = vin_st * v_scale
                    prev_nmr_k2 = None
                    skip_k2 = False
                    for k_, r_, N_ in tries:
                        if not rem_rates: break
                        if k_ == 2 and skip_k2: continue
                        print(f'  --table {stage_label} (vin={vs:.4g} V): trying k={k_} r={r_} N={N_} on {rem_rates}', flush=True)
                        logs = []
                        res = tablegen.make(build_h, 'st', 0, rem_rates, k_, r_, N_, vs, log=lambda m: (logs.append(m), print('   ', m, flush=True)))
                        got.update(res)
                        rem_rates = [rt for rt in rem_rates if rt not in got]
                        if rem_rates and any('not active' in ln for ln in logs):
                            break
                        if rem_rates and k_ == 2:
                            nmrs = [float(m.group(1)) for ln in logs for m in [re.search(r'worst NMR\s+([+-]?\d+(?:\.\d+)?)', ln)] if m]
                            if nmrs:
                                cur_nmr = max(nmrs)
                                if prev_nmr_k2 is not None and cur_nmr > prev_nmr_k2 - 2.0:
                                    skip_k2 = True
                                prev_nmr_k2 = cur_nmr
            else:
                k_, r_, N_ = (int(x) for x in spec.split(','))
                print(f'  --table {stage_label} (vin={vin_st:.4g} V): k={k_} r={r_} N={N_} on {rates}')
                got = tablegen.make(build_h, 'st', 0, rates, k_, min(r_, nv_st), N_, vin_st, log=lambda m: print('   ', m))
        except Exception as e:
            print(f'WARN --table {stage_label}: {e}: Newton')
        finally:
            for d in tmps: shutil.rmtree(d, ignore_errors=True)
        return got

    outdir = opt.get('--outdir')
    ns_ = opt.get('--name') or 'gear'
    lines = []
    if outdir:
        os.makedirs(outdir, exist_ok=True)
        lines = [
            f'// GENERATED by gmk {VERSION} dk partition | netlist {os.path.basename(net)} sha256 {sha(net)} | cut {cut_label} | models {opt["--models"]} '
            f'{sha(opt["--models"], 8) if opt.get("--models") else "-"} | map {opt.get("--map") or "-"} | do not edit',
            '// gmk dk inputs' + ''.join(f' | {k} {rel_or_abs(f, outdir)} sha256 {sha(f)}'
                                         for k, fl in (('models', opt.get('--models')), ('map', opt.get('--map'))) for f in (fl or '').split(',') if f),
            f'// gmk dk circuit | rs {float(opt.get("--rs") or 0):g} | load {opt.get("--load") or "-"} | gnd {opt.get("--gnd") or "-"}',
            *args_line(net, opt, outdir),
            '#pragma once', '#include "gmk_dk_runtime.h"',
            '// gmk:off generated by gmk dk partition',
            f'namespace {ns_} {{',
            f'inline const char* potGroups[] = {{{", ".join(chr(34) + g + chr(34) for g in groups) or "nullptr"}}};',
            f'constexpr int nPotGroups = {len(groups)};',
        ]

    names = []; dev_mask = 0; max_M = 0; max_NS = 0; max_NV = 0; tbl_cache = {}; bias_seen = {}; be_seen = set()
    oracle_rows = []; all_ok = True; stage_summary = []
    td = tempfile.mkdtemp(prefix='gmk_part_')
    try:
        for name, st in cfgs:
            set_keys = {kv.split('=', 1)[0].strip() for kv in st.split(',') if '=' in kv}
            full_set = st + (',' if st else '') + ','.join(f'{g}=0.5' for g in groups if g not in set_keys)
            o_mono = dict(opt, **{'--set': full_set, '--f': '1000', '--ppc': str(max(16, int(round(fs_test / 1000.0))))})
            S_mono = dk_setup(net, o_mono)
            if S_mono['unsup']:
                sys.exit(f'FAIL {name}: not modelled in dk: {S_mono["unsup"]}')
            for w_ in filter(None, (grid_bias_warn(S_mono, bias_seen), *full_scale_warn(lambda s_: dk_setup(net, dict(o_mono, **{'--set': s_})), full_set, groups, opt, be_seen))): print(w_)

            # Sequential multi-cut split into len(cut_nodes) + 1 stages
            cur_net = net; cur_in = opt['--in']; cur_rs = str(opt.get('--rs') or '0')
            stages_data = []
            for ci, cnode in enumerate(cut_nodes):
                cur_refs = {r for (b, r) in audit_netlist.read(cur_net)[0] if not opt['--board'] or b in (opt['--board'], None)}
                o_cur = dict(o_mono, **{'--in': cur_in, '--rs': cur_rs, '--set': filter_set(full_set, cur_refs)})
                S_cur = dk_setup(cur_net, dict(o_cur, **{'--linearize': ''}))
                rails = {v[1] for v in S_cur['vs']} - set(cur_in.split(',')) - set(dst_nodes)
                try:
                    up_refs, dn_refs, _, _ = dk.partition_graph(S_cur['el'], S_cur['devs'], cur_in.split(','), dst_nodes, [cnode], gnd, rails)
                except ValueError as e:
                    if want_json:
                        print(json.dumps(json_schema_v1('dk partition', False, error=str(e), cut=cnode)))
                    sys.exit(f'FAIL dk partition @ {cnode}: {e}')
                n_up = os.path.join(td, f'{name}_s{ci}.net')
                n_dn = os.path.join(td, f'{name}_rem{ci}.net')
                r_up = write_subnet(cur_net, up_refs, n_up)
                write_subnet(cur_net, dn_refs, n_dn)
                r_open = set(r_up); r_sense = None
                if cut_load == 'on':                                       # loaded cut: the upstream stage sees the downstream input impedance
                    shutil.copy(n_up, n_up + '.open.net')
                    r_dn = {r for (b, r) in audit_netlist.read(n_dn)[0]}
                    S_dn0 = dk_setup(n_dn, dict(o_cur, **{'--in': cnode, '--rs': '1000', '--set': filter_set(full_set, r_dn)}))
                    hv = _ac_node(S_dn0, 1000.0, cnode); zin = 1000.0 * hv / (1.0 - hv)
                    mid = f'LDCUT{ci}'; g0 = sorted(gnd)[0]
                    rep = _replica_lines(n_dn, cnode, gnd | rails, S_cur['devs'], mid)
                    z_rep = None
                    if rep:                                                # knob in the downstream input network: copy that passive network (knob tracks at run time)
                        n_rep = n_up + '.rep.net'
                        with open(n_rep, 'w', encoding='utf-8') as f:
                            f.write('\n'.join(rep) + '\n')
                        r_rep = {l.split()[0] for l in rep}
                        try:
                            S_rep = dk_setup(n_rep, dict(o_cur, **{'--in': mid, '--out': mid, '--rs': '1000', '--load': '', '--set': filter_set(full_set, r_rep)}))
                            hr = _ac_node(S_rep, 1000.0, mid); z_rep = 1000.0 * hr / (1.0 - hr)
                        except (SystemExit, ValueError, KeyError, np.linalg.LinAlgError):
                            z_rep = None
                    if z_rep is not None and abs(z_rep - zin) <= 0.01 * abs(zin):
                        r_sense = 1.0
                        with open(n_up, 'a', encoding='utf-8') as fh:
                            fh.write('\n'.join(rep) + f'\nRLDCUT{ci} R 1 1={cnode} 2={mid}\n')
                        r_up = r_up | {l.split()[0] for l in rep} | {f'RLDCUT{ci}'}
                        print(f'  cut {cnode}: loaded by a copy of its downstream input network ({" ".join(l.split()[0] for l in rep)}; |Zin 1k| {abs(zin):.6g} ohm, copy within 1 %)')
                    else:
                        r_sense = max(1.0, float(zin.real))
                        z_lo = _ac_node(S_dn0, 1e-3, cnode); z_lo = 1000.0 * z_lo / (1.0 - z_lo)
                        S_op = dk_setup(n_up + '.open.net', dict(o_cur, **{'--out': cnode, '--load': '', '--set': filter_set(full_set, r_open)}))
                        x_op, _ = S_op['model'].dc(); v_cut_dc = float(x_op[S_op['ix'](cnode)])      # DC of the OPEN upstream: R_b to ground must not move it
                        if np.isfinite(z_lo.real) and 1.05 * r_sense < z_lo.real < 1e3 * r_sense and abs(v_cut_dc) < 1e-3:   # DC-free cut node, finite DC input resistance:   # finite DC input resistance: R_a + (R_b || C_b), C_b at the half-way frequency
                            r_b = float(z_lo.real) - r_sense; f_mid = 1.0
                            for f_ in np.logspace(-2, 3, 101):
                                h_ = _ac_node(S_dn0, float(f_), cnode); zf = 1000.0 * h_ / (1.0 - h_)
                                if zf.real <= r_sense + 0.5 * r_b: f_mid = float(f_); break
                            c_blk = 1.0 / (2.0 * math.pi * f_mid * r_b)
                            ld_txt = (f'RLDCUT{ci} R {r_sense:.10g} 1={cnode} 2={mid}\nRLDCUTB{ci} R {r_b:.10g} 1={mid} 2={g0}\n'
                                      f'CLDCUT{ci} C {c_blk:.10g} 1={mid} 2={g0}\n')
                            lname = f'Re Zin(1k) {r_sense:.6g} ohm + ({r_b:.6g} ohm || {c_blk:.4g} F) (Re Zin DC {z_lo.real:.6g} ohm)'
                        else:
                            c_blk = 1.0 / (2.0 * math.pi * 0.01 * r_sense)
                            ld_txt = f'RLDCUT{ci} R {r_sense:.10g} 1={cnode} 2={mid}\nCLDCUT{ci} C {c_blk:.10g} 1={mid} 2={g0}\n'
                            lname = f'Re Zin(1k) = {r_sense:.6g} ohm behind a 0.01 Hz DC block'
                        with open(n_up, 'a', encoding='utf-8') as fh:
                            fh.write(ld_txt)
                        r_up = r_up | {l.split()[0] for l in ld_txt.splitlines()}
                        why = '' if not rep else (f'; knob-dependent input network NOT copied (copy |Zin| {abs(z_rep):.6g} ohm off by > 1 %): '
                                                  'loading is exact only at the emitted knob position' if z_rep is not None else '; knob-dependent input network could not be copied')
                        print(f'  cut {cnode}: loaded by {lname}{why}')
                set_up = filter_set(full_set, r_up)
                lin_up = _filter_linearize(opt.get('--linearize', ''), r_up)
                if ci == 0 and opt.get('--linearize-stage1'):
                    lin_up = ','.join(dict.fromkeys(x.strip() for x in (lin_up + ',' + opt['--linearize-stage1']).split(',') if x.strip()))
                o_up = dict(o_cur, **{'--set': set_up, '--out': cnode, '--load': '', '--linearize': lin_up})
                S_up = _st_setup(n_up, o_up); M_up = S_up['model']; x_dc, ok_up = M_up.dc()
                if not ok_up:
                    sys.exit(f'FAIL dk partition Stage {ci + 1} DC failed for {name}')
                _, J_up = M_up.dev.eval(M_up.v_dc)
                Y_up = S_up['m']['G'] + 1j * 2 * math.pi * 1000.0 * (S_up['m']['U'] @ S_up['m']['Q']) + M_up.Ni @ J_up @ M_up.Nv
                e_cut = np.zeros(S_up['m']['M'], dtype=complex); e_cut[S_up['ix'](cnode)] = 1.0
                z_out = np.linalg.solve(Y_up, e_cut)[S_up['ix'](cnode)]
                if r_sense is not None:                    # Thevenin impedance of the OPEN upstream (no dummy load)
                    S_o = dk_setup(n_up + '.open.net', dict(o_up, **{'--set': filter_set(full_set, r_open)})); M_o = S_o['model']; M_o.dc()
                    _, J_o = M_o.dev.eval(M_o.v_dc)
                    Y_o = S_o['m']['G'] + 1j * 2 * math.pi * 1000.0 * (S_o['m']['U'] @ S_o['m']['Q']) + M_o.Ni @ J_o @ M_o.Nv
                    e_o = np.zeros(S_o['m']['M'], dtype=complex); e_o[S_o['ix'](cnode)] = 1.0
                    z_out = np.linalg.solve(Y_o, e_o)[S_o['ix'](cnode)]
                rs_next = max(1e-3, float(z_out.real))
                if r_sense is not None:                    # stage output = v_cut + rs * i_load = Thevenin open voltage seen by the next stage (exact for a linear load)
                    _LOADCUT[n_up] = (cnode, f'LDCUT{ci}', rs_next / r_sense)
                    S_up = _st_setup(n_up, o_up); M_up = S_up['model']; x_dc, _ = M_up.dc()
                v_dc = float(S_up['m']['d'] @ x_dc)
                stages_data.append({'net': n_up, 'refs': r_up, 'opt': o_up, 'S': S_up, 'cut': cnode, 'z_out': z_out, 'rs_next': rs_next, 'v_dc': v_dc})
                cur_net, cur_in, cur_rs = n_dn, cnode, f'{rs_next:.8g}'

            r_last = {r for (b, r) in audit_netlist.read(cur_net)[0] if not opt['--board'] or b in (opt['--board'], None)}
            lin_last = _filter_linearize(opt.get('--linearize', ''), r_last)
            o_last = dict(o_mono, **{'--in': cur_in, '--rs': cur_rs, '--set': filter_set(full_set, r_last), '--linearize': lin_last})
            S_last = dk_setup(cur_net, o_last); M_last = S_last['model']; _, ok_last = M_last.dc()
            if not ok_last:
                sys.exit(f'FAIL dk partition final stage DC failed for {name}')
            stages_data.append({'net': cur_net, 'refs': r_last, 'opt': o_last, 'S': S_last, 'cut': None, 'z_out': 0j, 'rs_next': 0.0, 'v_dc': 0.0})

            st_dims = [{'M': int(sd['S']['m']['M']), 'ns': int(sd['S']['m']['U'].shape[1]), 'nv': int(sd['S']['model'].Nv.shape[0])} for sd in stages_data]
            st_info = {'config': name, 'cut': cut_label, 'stages': st_dims}
            if len(stages_data) == 2:
                st_info.update({'z_out_ohm': round(float(stages_data[0]['z_out'].real), 4), 'v1_dc': round(stages_data[0]['v_dc'], 6),
                                'stage1': st_dims[0], 'stage2': st_dims[1]})
            stage_summary.append(st_info)
            desc = ' -> '.join(f'S{i+1}(M={d["M"]},ns={d["ns"]},nv={d["nv"]})' for i, d in enumerate(st_dims))
            print(f'partition {name} @ {cut_label}: {desc}')

            cc_mode = (opt.get('--cut-check') or 'fail').lower()
            if cc_mode not in ('off', 'warn', 'fail'): sys.exit('FAIL dk partition --cut-check must be off|warn|fail')
            if cc_mode != 'off':
                worst = {c_: -300.0 for c_ in cut_nodes}; worst_e2e = -300.0; where = {}
                checked = 0; nonfinite = False
                cc_pots = [None] + ([0.25, 0.75] if groups else [])   # config as given + two interior knob points (0/1 make the output ~0: relative error meaningless)
                for pv in cc_pots:
                    s_p = full_set if pv is None else st + (',' if st else '') + ','.join(f'{g}={pv:g}' for g in groups if g not in set_keys)
                    try:
                        Sm_c = dk_setup(net, dict(o_mono, **{'--set': s_p})) if pv is not None else S_mono
                        stS = [_st_setup(sd['net'], dict(sd['opt'], **{'--set': filter_set(s_p, sd['refs'])})) if pv is not None else sd['S'] for sd in stages_data]
                        per_c, e2e_c = cut_loading_error(Sm_c, stS, cut_nodes, dst_nodes[0], test_freqs)         # same band as the --oracle-monolithic null (--test-freqs, default 50,1000,15000)
                    except (ValueError, np.linalg.LinAlgError, KeyError) as e:
                        if isinstance(e, ValueError) and 'non-finite' in str(e).lower():
                            nonfinite = True
                        print(f'  cut-check {name} pot={pv}: skipped ({e})'); continue
                    if (not math.isfinite(e2e_c)) or any(not math.isfinite(v_) for v_ in per_c.values()):
                        nonfinite = True
                        print(f'  cut-check {name} pot={pv}: non-finite/NaN response (per={per_c}, e2e={e2e_c})')
                        continue
                    checked += 1
                    for c_, v_ in per_c.items():
                        if v_ > worst[c_]: worst[c_] = v_; where[c_] = pv
                    worst_e2e = max(worst_e2e, e2e_c)
                bad_per = any(not math.isfinite(v_) for v_ in worst.values())
                bad_e2e = not math.isfinite(worst_e2e)
                if checked == 0:
                    cause = 'non-finite/NaN response' if nonfinite else '0 pots checked (all pots skipped)'
                    if cc_mode == 'fail':
                        sys.exit(f'FAIL dk partition: cut-check {cut_label} inconclusive ({cause}) at {name}')
                    for c_ in cut_nodes:
                        print(f'  cut {c_}: loading error inconclusive WARN ({cause}; limit {null_lim:g} dB)')
                    print(f'  cut end-to-end linear coupling error inconclusive WARN ({cause}; limit {null_lim:g} dB)')
                elif nonfinite or bad_per or bad_e2e:
                    cause = 'non-finite/NaN response'
                    for c_ in cut_nodes:
                        lvl = 'FAIL' if (nonfinite or not math.isfinite(worst[c_]) or worst[c_] > null_lim) else ('WARN' if worst[c_] > null_lim - 6.0 else 'ok')
                        print(f'  cut {c_}: loading error {worst[c_]:.1f} dB {lvl} (limit {null_lim:g} dB; Thevenin source Re Z_out(1k) vs reactive/loaded node)')
                    lvl = 'FAIL' if cc_mode == 'fail' else 'WARN'
                    print(f'  cut end-to-end linear coupling error {worst_e2e:.1f} dB {lvl} ({cause}; limit {null_lim:g} dB)')
                    if cc_mode == 'fail':
                        sys.exit(f'FAIL dk partition: cut {cut_label} failed ({cause}) at {name}')
                else:
                    for c_ in cut_nodes:
                        lvl = 'FAIL' if worst[c_] > null_lim else ('WARN' if worst[c_] > null_lim - 6.0 else 'ok')
                        print(f'  cut {c_}: loading error {worst[c_]:.1f} dB {lvl} (limit {null_lim:g} dB; Thevenin source Re Z_out(1k) vs reactive/loaded node)')
                    lvl = 'FAIL' if worst_e2e > null_lim else ('WARN' if worst_e2e > null_lim - 6.0 else 'ok')
                    print(f'  cut end-to-end linear coupling error {worst_e2e:.1f} dB {lvl} (limit {null_lim:g} dB)')
                    if worst_e2e > null_lim and cc_mode == 'fail':
                        sys.exit(f'FAIL dk partition: cut {cut_label} is not transparent (linear coupling error {worst_e2e:.1f} dB > {null_lim:g} dB at {name}); '
                                 'cut a node with light reverse load / resistive source impedance, merge the stages, or pass --cut-check warn|off to emit anyway')

            if do_oracle:
                pot_vals = [float(x) for x in opt['--test-pots'].split(',') if x.strip()] if opt.get('--test-pots') else ([0.0, 0.5, 1.0] if groups else [0.5])
                vpk = 0.7746 * (10.0 ** (level_dbu / 20.0)) * math.sqrt(2.0)
                for pv in pot_vals:
                    s_p = st + (',' if st else '') + ','.join(f'{g}={pv:g}' for g in groups if g not in set_keys)
                    Sm = dk_setup(net, dict(o_mono, **{'--set': s_p}))
                    st_models = []
                    for sd in stages_data:
                        Sp = _st_setup(sd['net'], dict(sd['opt'], **{'--set': filter_set(s_p, sd['refs'])}))
                        x_dc_p, _ = Sp['model'].dc()
                        vdc_p = float(Sp['m']['d'] @ x_dc_p) if sd['cut'] else 0.0
                        st_models.append((Sp['model'], vdc_p))
                    for f0 in test_freqs:
                        dur = max(0.01, min(0.12, 6.0 / f0))
                        N = int(round(fs_test * dur))
                        t = np.arange(N) / fs_test
                        u = vpk * np.sin(2.0 * np.pi * f0 * t)
                        ym = Sm['model'].run(u)
                        sig = u
                        for mdl, vdc_p in st_models:
                            sig = mdl.run(sig) - vdc_p
                        sl = slice(N // 2, N)
                        ndb = float(10.0 * np.log10(max(np.mean((sig[sl] - ym[sl]) ** 2), 1e-30) / max(np.mean(ym[sl] ** 2), 1e-30)))
                        ok_case = ndb <= null_lim
                        all_ok &= ok_case
                        oracle_rows.append({'config': name, 'pot': pv, 'freq_hz': f0, 'level_dbu': level_dbu, 'null_db': round(ndb, 2), 'pass': ok_case})
                        print(f'  oracle {name} pot={pv:g} f={f0:7.1f} Hz {level_dbu:+g} dBu -> null {ndb:7.2f} dB {"PASS" if ok_case else "FAIL"} (lim {null_lim:g} dB)')

            if outdir:
                sets_c = dict(kv.split('=', 1) for kv in full_set.split(',') if '=' in kv)
                pot0 = []
                for g_ in groups:
                    v_ = next((setpos(sets_c, r_, set()) for r_ in livepots if (r_[:-1] if r_[-1].isalpha() and len(r_) > 2 and r_[-2].isdigit() else r_) == g_), None)
                    pot0.append(min(max(float(v_ if v_ is not None else 0.5), 0.0), 1.0))

                # Propagate nominal --vfs-in through stages to size each stage's tablegen vin accurately
                stage_vins = [float(tv_common or opt.get('--vfs-in') or 1.0)]
                if opt.get('--table'):
                    fs_prop = float(opt.get('--fs') or 96000.0)
                    t_p = np.arange(2400) / fs_prop
                    sig_p = stage_vins[0] * np.sin(2.0 * np.pi * 1000.0 * t_p)
                    hi_pots = {r for r, (t, v, p) in rows.items() if t in ('POT', 'RHEOSTAT') and '@' not in v}
                    hi_grps = {r[:-1] if r[-1].isalpha() and len(r) > 2 and r[-2].isdigit() else r for r in hi_pots}
                    hi_set = ','.join(f'{k}=1.0' if k in hi_grps else f'{k}={v}' for kv in full_set.split(',') if '=' in kv for k, v in [kv.split('=', 1)])
                    lo_set = ','.join(f'{k}=0.0' if k in hi_grps else f'{k}={v}' for kv in full_set.split(',') if '=' in kv for k, v in [kv.split('=', 1)])
                    sig_nom = sig_p.copy()
                    for sd in stages_data[:-1]:
                        x_n, _ = sd['S']['model'].dc()
                        vdc_n = float(sd['S']['m']['d'] @ x_n) if sd['cut'] else 0.0
                        y_n = sd['S']['model'].run(sig_nom) - vdc_n
                        pk_n = float(np.max(np.abs(y_n[1200:]))) if np.all(np.isfinite(y_n)) else stage_vins[-1]
                        Sp_hi = _st_setup(sd['net'], dict(sd['opt'], **{'--set': filter_set(hi_set, sd['refs'])})) if hi_grps else sd['S']
                        x_hi, _ = Sp_hi['model'].dc()
                        vdc_hi = float(Sp_hi['m']['d'] @ x_hi) if sd['cut'] else 0.0
                        y_p = Sp_hi['model'].run(sig_p) - vdc_hi
                        pk_hi = float(np.max(np.abs(y_p[1200:]))) if np.all(np.isfinite(y_p)) else pk_n
                        if hi_grps:
                            Sp_lo = _st_setup(sd['net'], dict(sd['opt'], **{'--set': filter_set(lo_set, sd['refs'])}))
                            x_lo, _ = Sp_lo['model'].dc()
                            vdc_lo = float(Sp_lo['m']['d'] @ x_lo) if sd['cut'] else 0.0
                            y_lo = Sp_lo['model'].run(sig_p) - vdc_lo
                            pk_lo = float(np.max(np.abs(y_lo[1200:]))) if np.all(np.isfinite(y_lo)) else pk_n
                            if pk_lo > pk_hi:
                                pk_hi, y_p = pk_lo, y_lo
                        pk = max(pk_n, min(pk_hi, max(10.0 * pk_n, stage_vins[0] * 15.0), 50.0))
                        stage_vins.append(max(1e-3, pk))
                        sig_nom = y_n
                        sig_p = y_p * (pk / pk_hi) if pk_hi > pk and pk_hi > 1e-12 else y_p

                fit_vins = [tv_per.get(i + 1, v) for i, v in enumerate(stage_vins)]       # P1: per-stage override changes the fit only, not the propagation to the next stage
                stage_exprs = []
                emit_dims = []
                sym_lines = []
                sum_ns = 0; sum_nv = 0; cfg_max_M = 0
                for si, sd in enumerate(stages_data):
                    S_emit = sd['S']
                    if not opt.get('--no-sym-fold'):
                        S_emit, sym_notes = fold_parallel_symmetry(S_emit, rows, livepots, groups)
                        for _sn in sym_notes:
                            print(f'  sym-fold {name}_S{si+1}: {_sn}')
                            sym_lines.append(f'// sym-fold: S{si+1}: {_sn}')
                    e_i, dm_i, m_i, ns_i, nv_i = _config_cpp_literal(f'{name}_S{si+1}', S_emit, rows, livepots, groups, pot0, dc_out_sub=sd['v_dc'])
                    if opt.get('--table') and nv_i > 0:
                        # Fit table basis at nominal pot0 (with empty livepots for tablegen's fixed-circuit dump/run)
                        e_fix, _, _, _, _ = _config_cpp_literal(f'S{si+1}', S_emit, rows, [], [], [], dc_out_sub=sd['v_dc'])
                        has_gs = bool(S_emit['m'].get('gshift'))
                        ckey = hashlib.sha256(f'{e_fix}|{fit_vins[si]:.6g}'.encode()).hexdigest()[:16]
                        if ckey in tbl_cache:
                            tabs = tbl_cache[ckey]
                            print(f'  --table {name}_S{si+1} (vin={fit_vins[si]:.4g} V): reused cached table ({len(tabs)} rates)')
                        else:
                            tabs = _fit_stage_tables(f'{name}_S{si+1}', e_fix, has_gs, nv_i, fit_vins[si], td)
                            tbl_cache[ckey] = tabs
                        if tabs:
                            assert e_i.endswith('}')
                            lkey = hashlib.sha256(f'{ckey}|{e_i}'.encode()).hexdigest()[:16]
                            if lkey not in tbl_cache:
                                tbl_cache[lkey] = _tables_live(f'{name}_S{si+1}', e_i[:-1] + ('' if has_gs else ', 0.0') + ', {' + ','.join(tabs.values()) + '}}', tabs, td)
                            tabs = tbl_cache[lkey]
                        if tabs:
                            e_i = e_i[:-1] + ('' if has_gs else ', 0.0') + ', {' + ','.join(tabs.values()) + '}}'
                    stage_exprs.append(e_i)
                    emit_dims.append({'M': m_i, 'ns': ns_i, 'nv': nv_i})
                    dev_mask |= dm_i
                    max_M = max(max_M, m_i); max_NS = max(max_NS, ns_i); max_NV = max(max_NV, nv_i)
                    cfg_max_M = max(cfg_max_M, m_i); sum_ns += ns_i; sum_nv += nv_i

                emit_desc = ' -> '.join(f'S{i+1}(M={d["M"]},ns={d["ns"]},nv={d["nv"]})' for i, d in enumerate(emit_dims))
                cid = 'cfg_' + re.sub(r'\W', '_', name)
                p0_str = ','.join(repr(x) for x in pot0)
                lines += sym_lines + [
                    f'// {name}: --set {st} | partitioned @ {cut_label} | {emit_desc}',
                    f'inline const gmkdk::Config {cid} = {{"{name}", {cfg_max_M}, {sum_ns}, {sum_nv},',
                    f'  {{}}, {{}}, {{}}, {{}}, {{}}, {{}}, {{}}, {{}}, {{}}, {{}}, {len(groups)}, {{{p0_str}}},',
                    f'  {{{", ".join(stage_exprs)}}}, 0.0}};',
                ]
                names.append((name, cid))

        if outdir and all_ok:
            lines += [
                f'constexpr int M = {max_M};',
                f'constexpr int NS = {max_NS};',
                f'constexpr int NV = {max_NV};',
                f'constexpr unsigned kDevMask = 0x{dev_mask:x}u;',
                f'inline const gmkdk::Config* configs[] = {{{", ".join("&" + c for _, c in names)}}};',
                f'constexpr int nConfigs = {len(names)};',
                f'inline const char* configNames[] = {{{", ".join(chr(34) + n + chr(34) for n, _ in names)}}};',
                '}', '// gmk:on', '',
            ]
            with open(os.path.join(outdir, f'{ns_}_dk.h'), 'w', encoding='utf-8') as f:
                f.write('\n'.join(lines))
            rt_src = os.path.join(KIT, 'templates', 'gmk_dk_runtime.h')
            rt_dst = os.path.join(outdir, 'gmk_dk_runtime.h')
            if os.path.isfile(rt_dst) and sha(rt_dst) != sha(rt_src):
                bak_dir = os.path.join(outdir, '.gmk_bak'); os.makedirs(bak_dir, exist_ok=True)
                bak = os.path.join(bak_dir, 'gmk_dk_runtime.h.bak-' + sha(rt_dst))
                shutil.copy(rt_dst, bak)
                print(f'WARN: {rt_dst} differed from kit template; backed up to {bak}')
            shutil.copy(rt_src, outdir); highway.place(outdir, dev_mask)
            print(f'{ns_}_dk.h (partitioned @ {cut_label}): {len(names)} configs -> {outdir}')
    finally:
        shutil.rmtree(td, ignore_errors=True)

    if want_json:
        print(json.dumps(json_schema_v1('dk partition', all_ok, cut=cut_label, stages=stage_summary, oracle=oracle_rows)))
    if not all_ok:
        sys.exit(1)

