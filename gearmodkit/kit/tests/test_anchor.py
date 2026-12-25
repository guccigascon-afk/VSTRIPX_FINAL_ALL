#!/usr/bin/env python3
"""0.15.0 test: `gmk.py anchor` (Layer 5 External Reality Anchor):
- held-out validation mandatory (0 holdout -> FAIL; fit passes + holdout fails -> FAIL)
- provenance check (unknown src_id -> FAIL)
- metrics: thd_pct, thd_max_pct, out_dbu, fr_db, tp_v, gr_db, tau_atk_ms
- optional `targets:` in Gate (`check --release` requires valid non-stale anchor*.txt)
Usage: test_anchor.py <gmk.py>"""
import json, math, os, re, shutil, subprocess, sys, tempfile
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, 'reconfigure'): _s.reconfigure(encoding='utf-8', errors='replace')

GMK = os.path.abspath(sys.argv[1])
KIT = os.path.dirname(os.path.dirname(GMK))
LIB = os.path.join(KIT, 'models', 'audio_std.lib')
fails = []


def chk(name, cond, extra=''):
    if not cond:
        fails.append(f'{name} ({extra})' if extra else name)


def run_gmk(*args, cwd=None):
    r = subprocess.run(
        [sys.executable, '-X', 'utf8', '-I', GMK, *args],
        capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=cwd,
    timeout=180)
    return r.returncode, r.stdout, r.stderr


tmp = tempfile.mkdtemp(prefix='gmk_anchor_')
try:
    # --- Part A: Nonlinear Diode Clipper + Bias + RC Filter ---
    proj = os.path.join(tmp, 'ClipperProj')
    rc, o, e = run_gmk('init', proj, '--name', 'Clipper', '--code', 'Cl01', '--no-study')
    chk('init ClipperProj', rc == 0, o + e)

    os.makedirs(os.path.join(proj, 'spice'), exist_ok=True)
    shutil.copy2(LIB, os.path.join(proj, 'spice', 'models.lib'))
    open(os.path.join(proj, 'sync_map.tsv'), 'w', encoding='utf-8').write(
        'V+\t-\tbench\tVERIFIED\t10\n'
    )
    net1 = os.path.join(proj, 'netlist', 'CLIP_R1.net')
    open(net1, 'w', encoding='utf-8').write(
        '.section MAIN 1\n'
        'R0 R 100k 1=IN 2=0V\n'
        'R1 R 10k 1=IN 2=OUT\n'
        'D1 DIODE 1N4148 A=OUT K=0V\n'
        'D2 DIODE 1N4148 A=0V K=OUT\n'
        'C1 C 1n 1=OUT 2=0V\n'
        'C2 C 100n 1=V+ 2=0V\n'
        'R2 R 10k 1=V+ 2=BIAS\n'
        'R3 R 10k 1=BIAS 2=0V\n'
    )
    rc, o, e = run_gmk('lock', 'netlist/CLIP_R1.net', '--root', proj)
    chk('lock CLIP_R1.net', rc == 0, o + e)

    # Measure true reference values on CLIP_R1 to populate a realistic sourced targets.tsv
    rc, thd_o, thd_e = run_gmk(
        'dk', 'thd', net1, '--models', os.path.join(proj, 'spice', 'models.lib'),
        '--map', os.path.join(proj, 'sync_map.tsv'),
        '--in', 'IN', '--out', 'OUT', '--f', '1000', '--levels', '-10,0,10', '--at', 'IN',
    )
    chk('baseline dk thd runs', rc == 0, thd_o + thd_e)
    pts = {}
    for l in thd_o.splitlines():
        if l and (l[0].isdigit() or l[0] == '-'):
            c = l.split(',')
            pts[float(c[0])] = (float(c[1]), float(c[9]))  # (out_dbu, thd_pct)

    # Build targets.tsv with fit (+10 dBu) and holdout (-10, 0 dBu, fr_db @16kHz, tp_v BIAS)
    tgt_p = os.path.join(proj, 'targets.tsv')
    rows_tsv = [
        '# id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote',
        f'T1\tthd_pct\tfit\tf=1000\t10\t{pts[10.0][1]:.5f}\t1.0\tds_vishay_1n4148\tap_bench\tfit point +10 dBu',
        f'T2\tthd_pct\tholdout\tf=1000\t0\t{pts[0.0][1]:.5f}\t1.0\tds_vishay_1n4148\tap_bench\theld-out 0 dBu',
        f'T3\tthd_max_pct\tholdout\tf=1000\t-10\t{max(pts[-10.0][1] * 1.5, 0.05):.5f}\t-\tds_vishay_1n4148\tspec_ceiling\tclean ceiling at -10 dBu',
        f'T4\tout_dbu\tholdout\tf=1000\t0\t{pts[0.0][0]:.3f}\t0.3\tds_vishay_1n4148\tap_bench\theld-out output level',
        'T5\tfr_db\tholdout\tf=15915;ref_f=1000\t-\t-3.01\t0.5\tds_vishay_1n4148\tap_bench\tRC pole -3 dB',
        'T6\ttp_v\tholdout\tnode=BIAS\t-\t5.0\t0.05\tds_vishay_1n4148\tservice_manual\tDC divider 5V',
    ]
    open(tgt_p, 'w', encoding='utf-8').write('\n'.join(rows_tsv) + '\n')

    ev_anchor = os.path.join(proj, 'evidence', 'anchor_main.txt')
    rc, o, e = run_gmk(
        'anchor', 'netlist/CLIP_R1.net', '--targets', 'targets.tsv',
        '--root', proj, '--in', 'IN', '--out', 'OUT', '--save', ev_anchor,
    )
    chk('anchor PASS on clean circuit (all 6 fit+holdout)', rc == 0 and '=> PASS' in o, o + e)

    # Negative control 1: 0 holdout rows -> FAIL
    tgt_no_hold = os.path.join(proj, 'targets_no_hold.tsv')
    open(tgt_no_hold, 'w', encoding='utf-8').write('\n'.join(rows_tsv[:2]) + '\n')
    rc, o, e = run_gmk('anchor', 'netlist/CLIP_R1.net', '--targets', tgt_no_hold, '--root', proj, '--in', 'IN', '--out', 'OUT')
    chk('0 holdout rows -> FAIL', rc == 1 and '0 holdout' in (o + e), o + e)

    # Negative control 2: unknown src_id -> FAIL
    tgt_bad_src = os.path.join(proj, 'targets_bad_src.tsv')
    open(tgt_bad_src, 'w', encoding='utf-8').write('\n'.join(rows_tsv).replace('ds_vishay_1n4148', 'invented_src_99', 1) + '\n')
    rc, o, e = run_gmk('anchor', 'netlist/CLIP_R1.net', '--targets', tgt_bad_src, '--root', proj, '--in', 'IN', '--out', 'OUT')
    chk('unknown src_id -> FAIL', rc == 1 and 'invented_src_99' in (o + e), o + e)

    # Negative control 3: overfit / wrong holdout behavior (swap R1 10k->22k and tweak T1 tol or holdout fails!)
    net_bad = os.path.join(proj, 'netlist', 'CLIP_BAD.net')
    open(net_bad, 'w', encoding='utf-8').write(
        '.section MAIN 1\nR0 R 100k 1=IN 2=0V\nR1 R 22k 1=IN 2=OUT\nD1 DIODE 1N4148 A=OUT K=0V\nD2 DIODE 1N4148 A=0V K=OUT\n'
        'C1 C 1n 1=OUT 2=0V\nC2 C 100n 1=V+ 2=0V\nR2 R 10k 1=V+ 2=BIAS\nR3 R 10k 1=BIAS 2=0V\n'
    )
    rc, o, e = run_gmk('anchor', net_bad, '--targets', 'targets.tsv', '--root', proj, '--in', 'IN', '--out', 'OUT')
    chk('wrong resistor passes fit T1 yet fails holdout T4/T5', rc == 1 and 'PASS T1' in o and 'FAIL T4' in o and 'FAIL T5' in o, o + e)

    # --- Part B: Gate --release integration (`targets:` in DECISIONS.md) ---
    dec_p = os.path.join(proj, 'DECISIONS.md')
    os.makedirs(os.path.join(proj, 'source'), exist_ok=True)
    open(os.path.join(proj, 'source', 'Clip.h'), 'w', encoding='utf-8').write(
        '// gmk\n#pragma once\nnamespace net { constexpr double R1 = 10000.0; }\n'
    )
    open(os.path.join(proj, 'sources', 'search_log.tsv'), 'w', encoding='utf-8').write(
        open(os.path.join(KIT, 'templates', 'search_log.tsv'), encoding='utf-8').read()
    )
    # Create minimal release artifacts stamped cleanly
    dec_old = open(dec_p, encoding='utf-8').read()
    net_sec = dec_old.split('## Netlist (nguồn duy nhất)')[1].split('## Đích')[0].strip()
    open(dec_p, 'w', encoding='utf-8').write(
        '# Clipper | Sổ\n\n## Gate\n\n'
        '- board: MAIN\n- map: sync_map.tsv\n- lib: spice/models.lib\n- sources: sources/manifest.tsv\n'
        '- targets: targets.tsv\n- dsp: source/Clip.h\n- dsp_src: source/*\n\n'
        '## Netlist (nguồn duy nhất)\n\n'
        + net_sec
        + '\n\n## Block\n\n### CLIP_R1 · Core — PASS\n- Kết quả: evidence/anchor_main.txt\n'
    )
    # Re-run anchor so evidence/anchor_main.txt has the dsp sha256 stamp too
    rc, o, e = run_gmk(
        'anchor', 'netlist/CLIP_R1.net', '--targets', 'targets.tsv',
        '--root', proj, '--in', 'IN', '--out', 'OUT', '--save', ev_anchor,
    )
    chk('anchor with Gate dsp_src writes stamp', rc == 0 and '# dsp sha256' in open(ev_anchor, encoding='utf-8').read(), o + e)

    # 0.16.4: with `targets:` declared there is no UNANCHORED notice (the notice must not print unconditionally)
    _rc_a, o_a, _ = run_gmk('check', '--root', proj, '--release')
    chk('check --release: no UNANCHORED notice when Gate declares targets:', 'UNANCHORED' not in o_a, o_a)
    # Tamper targets.tsv -> check must detect STALE anchor evidence
    open(tgt_p, 'a', encoding='utf-8').write(f'T7\ttp_v\tholdout\tnode=BIAS\t-\t5.0\t0.1\tds_vishay_1n4148\tservice_manual\textra\n')
    rc_stale, o_stale, _ = run_gmk('check', '--root', proj, '--release')
    chk('check --release catches STALE anchor when targets.tsv edited', rc_stale == 1 and 'FAIL STALE anchor_main.txt' in o_stale, o_stale)

    # Spoof targets filename in anchor_main.txt ('targets fake.tsv') -> check --release MUST FAIL
    ev_txt = open(ev_anchor, encoding='utf-8').read()
    open(ev_anchor, 'w', encoding='utf-8').write(ev_txt.replace('targets targets.tsv', 'targets fake.tsv'))
    rc_spoof, o_spoof, _ = run_gmk('check', '--root', proj, '--release')
    chk('check --release rejects spoofed targets filename in anchor_main.txt', rc_spoof == 1 and 'not declared in Gate' in o_spoof, o_spoof)

    # 0.15.2 P0: two Gate targets with the same basename in different folders. Anchor run only on blkB must NOT
    # cover blkA (gate keyed targets by basename -> false PASS). Positive control: anchor on both -> no missing line.
    clean_tgt = ''.join(l for l in open(tgt_p, encoding='utf-8') if not l.startswith('T7\t'))
    for sub in ('blkA', 'blkB'):
        os.makedirs(os.path.join(proj, sub), exist_ok=True)
        open(os.path.join(proj, sub, 'targets.tsv'), 'w', encoding='utf-8').write(clean_tgt)
    dec_cur = open(dec_p, encoding='utf-8').read()
    open(dec_p, 'w', encoding='utf-8').write(
        dec_cur.replace('- targets: targets.tsv\n', '- targets: blkA/targets.tsv blkB/targets.tsv\n')
        .replace('- Kết quả: evidence/anchor_main.txt\n', '- Kết quả: evidence/anchor_main.txt evidence/anchor_a.txt\n'))
    rc_b1, o_b1, e_b1 = run_gmk('anchor', 'netlist/CLIP_R1.net', '--targets', 'blkB/targets.tsv',
                                '--root', proj, '--in', 'IN', '--out', 'OUT', '--save', ev_anchor)
    chk('anchor header writes targets path relative to --root', rc_b1 == 0 and 'targets blkB/targets.tsv sha256' in open(ev_anchor, encoding='utf-8').read(), o_b1 + e_b1)
    chk('anchor evidence records `# cmd: gmk.py anchor`', '# cmd: gmk.py anchor netlist/CLIP_R1.net' in open(ev_anchor, encoding='utf-8').read())
    r_up = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, 'anchor', os.path.basename(proj) + '/netlist/CLIP_R1.net', '--targets', 'blkB/targets.tsv', '--root', os.path.basename(proj), '--map', os.path.join(proj, 'sync_map.tsv'),
                           '--in', 'IN', '--out', 'OUT', '--save', os.path.basename(proj) + '/evidence/anchor_up.txt'], cwd=os.path.dirname(proj), capture_output=True, text=True, encoding='utf-8', errors='replace')
    chk('anchor called from another folder: the `# cmd` is the one for the Project folder (freeze runs it there)',
        '\n# cmd: gmk.py anchor netlist/CLIP_R1.net --targets blkB/targets.tsv --root . --map sync_map.tsv --in IN --out OUT --save evidence/anchor_up.txt\n' in r_up.stdout, r_up.stdout[:600] + r_up.stderr)
    if os.path.exists(os.path.join(proj, 'evidence', 'anchor_a.txt')):
        os.remove(os.path.join(proj, 'evidence', 'anchor_a.txt'))
    rc_col, o_col, _ = run_gmk('check', '--root', proj, '--release')
    chk('check --release: anchor for blkB/targets.tsv does not cover blkA/targets.tsv (same basename)',
        rc_col == 1 and 'missing passing anchor evidence for Gate targets: blkA/targets.tsv' in o_col, o_col)
    rc_a1, o_a1, e_a1 = run_gmk('anchor', 'netlist/CLIP_R1.net', '--targets', 'blkA/targets.tsv', '--root', proj,
                                '--in', 'IN', '--out', 'OUT', '--save', os.path.join(proj, 'evidence', 'anchor_a.txt'))
    _, o_both, _ = run_gmk('check', '--root', proj, '--release')
    chk('check --release: anchor on both same-basename targets -> no missing-anchor line (positive control)',
        rc_a1 == 0 and 'missing passing anchor evidence' not in o_both and 'not declared in Gate' not in o_both, o_a1 + e_a1 + o_both)
    # Same Gate written as two `- targets:` lines: both must be required (gate_cfg used to keep only the last line)
    os.remove(os.path.join(proj, 'evidence', 'anchor_a.txt'))
    d_ = open(dec_p, encoding='utf-8').read()
    open(dec_p, 'w', encoding='utf-8').write(d_.replace('- targets: blkA/targets.tsv blkB/targets.tsv\n', '- targets: blkA/targets.tsv\n- targets: blkB/targets.tsv\n'))
    _, o_dup, _ = run_gmk('check', '--root', proj, '--release')
    chk('check --release: repeated `- targets:` lines are all required (no silent drop)',
        'anchor      blkA/targets.tsv' in o_dup and 'missing passing anchor evidence for Gate targets: blkA/targets.tsv' in o_dup, o_dup)

    # Negative controls for 0.15.1 anchor validation: positive gr_db, missing tp_v node, bad tol, missing in_dbu for tau_atk_ms
    for tag, row in (
        ('positive gr_db', 'X1\tgr_db\tholdout\tf=1000;lo=-30\t0\t4.2\t0.5\tds_vishay_1n4148\tap_bench\tpos gr\n'),
        ('missing tp_v node', 'X2\ttp_v\tholdout\tnode=DOES_NOT_EXIST\t-\t0.0\t0.1\tds_vishay_1n4148\tservice_manual\tghost\n'),
        ('bad tol inf', 'X3\tfr_db\tholdout\tf=1000\t-\t0.0\tinf\tds_vishay_1n4148\tap_bench\tinf tol\n'),
        ('tau_atk_ms missing in_dbu', 'X4\ttau_atk_ms\tholdout\tf=1000\t-\t10.0\t20%\tds_vishay_1n4148\tap_bench\tno level\n'),
    ):
        tp_bad = os.path.join(proj, f'bad_{tag.replace(" ", "_")}.tsv')
        open(tp_bad, 'w', encoding='utf-8').write('# id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n' + row)
        rc_b, o_b, e_b = run_gmk('anchor', 'netlist/CLIP_R1.net', '--targets', tp_bad, '--root', proj, '--in', 'IN', '--out', 'OUT')
        chk(f'anchor rejects {tag}', rc_b == 1, o_b + e_b)

    # --- Part C: Compressor GR Anchor (arXiv:2606.18573 principle) ---
    comp = os.path.join(tmp, 'OptoComp')
    run_gmk('init', comp, '--name', 'OptoComp', '--code', 'Oc01', '--no-study')
    os.makedirs(os.path.join(comp, 'spice'), exist_ok=True)
    shutil.copy2(LIB, os.path.join(comp, 'spice', 'models.lib'))
    open(os.path.join(comp, 'sync_map.tsv'), 'w', encoding='utf-8').write('')
    cnet = os.path.join(comp, 'netlist', 'OPTO_R1.net')
    # Simple opto shunt attenuator: signal R_SERIES -> OUT, VTL5C3 cell OUT-0V, sidechain LED driven by OUT via R_SC + diode
    open(cnet, 'w', encoding='utf-8').write(
        '.section MAIN 1\n'
        'R1 R 4k7 1=IN 2=OUT\n'
        'R2 R 100k 1=OUT 2=0V\n'
        'D1 DIODE 1N4148 A=OUT K=SC\n'
        'R3 R 220R 1=SC 2=LED_P\n'
        'U1 OPTO VTL5C3 CP=LED_P CN=0V A=OUT B=0V\n'
    )
    rc, gr_o, gr_e = run_gmk(
        'dk', 'gr', cnet, '--models', os.path.join(comp, 'spice', 'models.lib'),
        '--map', os.path.join(comp, 'sync_map.tsv'),
        '--in', 'IN', '--out', 'OUT', '--f', '1000', '--lo', '-30', '--hi', '10',
        '--pre', '0.03', '--atk', '0.1', '--rel', '0.1',
    )
    chk('opto dk gr runs', rc == 0 and 'gr_ss' in gr_o, gr_o + gr_e)
    m_gr = re.search(r'gr_ss\s+([-0-9.]+)\s+dB\s+\|\s+tau63_atk\s+([-0-9.]+)\s+ms', gr_o)
    chk('parsed gr_ss & tau63_atk', m_gr is not None, gr_o)
    if m_gr:
        gr10, tau10 = float(m_gr.group(1)), float(m_gr.group(2))
        chk('opto compressor actually compresses at +10 dBu', gr10 < -1.0, gr_o)
        ctgt = os.path.join(comp, 'targets.tsv')
        open(ctgt, 'w', encoding='utf-8').write(
            '# id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n'
            f'G1\tgr_db\tfit\tf=1000;lo=-30;pre=0.03;atk=0.1;rel=0.1\t10\t{gr10:.3f}\t0.5\tds_pe_vtl5c3\tap_bench\tGR at +10 dBu\n'
            f'G2\ttau_atk_ms\tholdout\tf=1000;lo=-30;pre=0.03;atk=0.1;rel=0.1\t10\t{tau10:.2f}\t25%\tds_pe_vtl5c3\tap_bench\tattack tau63\n'
            f'G3\tgr_db\tholdout\tf=1000;lo=-30;pre=0.03;atk=0.1;rel=0.1\t-20\t0.0\t0.5\tds_pe_vtl5c3\tap_bench\tbelow threshold no GR\n'
        )
        rc, ao, ae = run_gmk('anchor', cnet, '--targets', ctgt, '--root', comp, '--in', 'IN', '--out', 'OUT')
        chk('compressor GR + tau_atk anchor PASS', rc == 0 and '=> PASS' in ao, ao + ae)

        # Mutate R3 (220R -> 22k) -> GR collapses -> anchor MUST catch GR error!
        cnet_bad = os.path.join(comp, 'netlist', 'OPTO_BAD.net')
        open(cnet_bad, 'w', encoding='utf-8').write(open(cnet).read().replace('220R', '22k'))
        rc, ao2, ae2 = run_gmk('anchor', cnet_bad, '--targets', ctgt, '--root', comp, '--in', 'IN', '--out', 'OUT')
        chk('wrong compressor threshold/drive caught by GR anchor', rc == 1 and 'FAIL G1' in ao2, ao2 + ae2)

    # --- Part D: tol `res=<step>` = the maker prints the number with that step -> tolerance max(kit default, step/2), nothing else is widened
    rp = os.path.join(tmp, 'ResProj'); run_gmk('init', rp, '--name', 'Res', '--code', 'Rs01', '--no-study')
    open(os.path.join(rp, 'sources', 'ds.txt'), 'w', encoding='utf-8').write('maximum gain -6 dB\n')
    run_gmk('sources', 'add', 'ds', 'sources/ds.txt', '--page', 'p.1', '--root', rp)
    r_top = lambda db: 1e4 * (10 ** (-db / 20) - 1)                                   # divider R_top over 10k (no load) with that gain in dB
    def res_run(gain_db, metric, in_dbu, target, tol):
        rnet_ = os.path.join(rp, 'netlist', 'D.net')
        open(rnet_, 'w', encoding='utf-8').write(f'.section MAIN 1\nR1 R {r_top(gain_db):.6g} 1=IN 2=OUT\nR2 R 10k 1=OUT 2=0V\n')
        open(os.path.join(rp, 't.tsv'), 'w', encoding='utf-8').write('\t'.join(['A01', metric, 'holdout', 'f=1000', in_dbu, target, tol, 'ds', 'spec_ceiling', 'maker']) + '\n')
        rc_, o_, e_ = run_gmk('anchor', rnet_, '--targets', 't.tsv', '--root', rp, '--gnd', '0V', '--in', 'IN', '--out', 'OUT'); return rc_, o_ + e_
    why = 'published number rounded to 1: covers +-0.5, outside by 0.022'
    for metric_, in_ in (('out_dbu', '0'), ('fr_db', '-')):                          # negative control = the MP566 exam row A01: +0.522 dB against an integer
        rc_n, o_n = res_run(-5.478, metric_, in_, '-6', 'res=1'); chk(f'{metric_}: +0.522 dB against an integer still FAILs with res=1 and says why', rc_n == 1 and 'FAIL A01' in o_n and '+0.522 dB' in o_n and why in o_n, o_n)
        rc_n, o_n = res_run(-5.522, metric_, in_, '-6', 'res=1'); chk(f'{metric_}: +0.478 dB PASSes with res=1', rc_n == 0 and 'PASS A01' in o_n and 'published number' not in o_n, o_n)
    rc_n, o_n = res_run(-5.478, 'out_dbu', '0', '-6', '-'); chk('the same row without res= keeps its old output', rc_n == 1 and 'published number' not in o_n, o_n)
    rc_n, o_n = res_run(-5.6, 'fr_db', '-', '-6.0', 'res=0.1'); chk('a fine step never narrows the kit default (0.4 dB off, default 0.5)', rc_n == 0, o_n)
    for tgt_, tol_, good_ in (('48', 'res=1', 1), ('48', 'res=0.5', 1), ('48.0', 'res=0.1', 1), ('48', 'res=2', 0), ('48', 'res=10', 0), ('48.0', 'res=1', 0), ('48.0', 'res=0.5', 0), ('5e1', 'res=10', 0),
                              ('48', 'res=0', 0), ('48', 'res=-1', 0), ('48', 'res=nan', 0), ('48', 'res=inf', 0), ('48', 'res=x', 0), ('48', 'res=', 0)):
        rc_n, o_n = res_run(-6, 'fr_db', '-', tgt_, tol_)                            # -6 dB vs 48: always out of tolerance, so rc is 1 either way; the reason tells
        chk(f'target {tgt_} tol {tol_}: {"accepted" if good_ else "refused"}', rc_n == 1 and ('FAIL A01:' not in o_n) == bool(good_) and (good_ or 'res=' in o_n), o_n)
    sys.path.insert(0, os.path.dirname(GMK)); from gmk.anchor import _tol_check
    def tol_ok(*q):
        try: return _tol_check(*q)
        except ValueError as ex: return None, str(ex)
    for m_, meas_, tgt_, tol_, want_ in (('thd_pct', 1.4, 1.0, 'res=1', True), ('thd_pct', 1.6, 1.0, 'res=1', False), ('thd_pct', 0.59, 0.5, 'res=0.1', True), ('tp_v', 5.4, 5.0, 'res=1', True), ('tp_v', 5.6, 5.0, 'res=1', False),
                                         ('tau_atk_ms', 1.4, 1.0, 'res=1', True), ('tau_atk_ms', 1.6, 1.0, 'res=1', False), ('tau_rel_ms', 119.0, 100.0, 'res=1', True), ('gr_db', -4.5, -4.0, 'res=1', True)):
        chk(f'{m_} {meas_:g} vs {tgt_:g} {tol_}: {want_} (half step in the unit of the target, or the kit default)', tol_ok(m_, meas_, tgt_, tol_)[0] is want_, tol_ok(m_, meas_, tgt_, tol_))
    rc_n, o_n = res_run(-6, 'thd_max_pct', '0', '0.04', 'res=0.01'); chk('a ceiling ("< 0.04 %") is a limit, not a rounded number: res= refused', rc_n == 1 and 'FAIL A01:' in o_n and 'ceiling' in o_n, o_n)

    # --- Part E: tp_v on a rail typed into sync_map.tsv (or on ground) compares the typed number with itself -> FIXTURE, not counted, as in op-compare
    def tp_run(*rows_, args=()):
        open(os.path.join(rp, 't.tsv'), 'w', encoding='utf-8').write('\n'.join('\t'.join([i_, 'tp_v', role_, f'node={n_}', '-', v_, '0.1', 'ds', 'service_manual', 'TP']) for i_, role_, n_, v_ in rows_) + '\n')
        rc_, o_, e_ = run_gmk('anchor', 'netlist/E.net', '--targets', 't.tsv', '--root', rp, '--map', os.path.join(rp, 'sync_map.tsv'), *args); return rc_, o_ + e_
    open(os.path.join(rp, 'sync_map.tsv'), 'w', encoding='utf-8').write('VCC\t-\ttyped\tVERIFIED\t30\n')
    open(os.path.join(rp, 'netlist', 'E.net'), 'w', encoding='utf-8').write('.section MAIN 1\nR1 R 10k 1=VCC 2=BIAS\nR2 R 10k 1=BIAS 2=0V\n')
    rc_n, o_n = tp_run(('P1', 'holdout', 'VCC', '30')); chk('tp_v: only the typed rail -> FAIL, nothing compared', rc_n == 1 and 'FIXTURE P1' in o_n and 'PASS P1' not in o_n and 'holdout=0' in o_n and 'nothing was compared' in o_n, o_n)
    rc_n, o_n = tp_run(('P1', 'holdout', '0V', '0')); chk('tp_v: ground is typed too', rc_n == 1 and 'FIXTURE P1' in o_n, o_n)
    rc_n, o_n = tp_run(('P1', 'holdout', 'VCC', '30'), ('P2', 'holdout', 'BIAS', '15')); chk('tp_v: a real point counts, the rail does not', rc_n == 0 and 'FIXTURE P1' in o_n and 'PASS P2' in o_n and 'holdout=1' in o_n, o_n)
    rc_n, o_n = tp_run(('P1', 'holdout', 'VCC', '24'), ('P2', 'holdout', 'BIAS', '15')); chk('tp_v: a typed rail that contradicts the source still FAILs', rc_n == 1 and 'FAIL P1' in o_n and 'PASS P2' in o_n, o_n)
    rc_n, o_n = tp_run(('P1', 'holdout', 'VCC', '30'), ('P2', 'holdout', 'BIAS', '12')); chk('tp_v: a good rail does not hide a wrong point', rc_n == 1 and 'FAIL P2' in o_n, o_n)
    rc_n, o_n = tp_run(('P1', 'fit', 'BIAS', '15'), ('P2', 'holdout', 'VCC', '30')); chk('tp_v: the only holdout row is a typed rail -> FAIL', rc_n == 1 and 'holdout=0' in o_n, o_n)
    rc_n, o_n = tp_run(('P1', 'holdout', 'VCC', '30'), args=('--json',)); chk('tp_v: --json says ok=false and fixture=true', rc_n == 1 and '"fixture": true' in o_n and '"ok": false' in o_n, o_n)

    # --- Part F: several netlists = one table, ranked by failed targets then RMS error; a netlist that errors is a row, not a crash
    def div(name, top): open(os.path.join(rp, 'netlist', name), 'w', encoding='utf-8').write(f'.section MAIN 1\nR1 R {top} 1=VCC 2=BIAS\nR2 R 10k 1=BIAS 2=TAP\nR3 R 10k 1=TAP 2=0V\n')
    for name, top in (('good.net', '10k'), ('near.net', '10.1k'), ('far.net', '12k')): div(name, top)
    open(os.path.join(rp, 'netlist', 'one.net'), 'w', encoding='utf-8').write('.section MAIN 1\nR1 R 10k 1=VCC 2=BIAS\nR2 R 18k 1=BIAS 2=TAP\nR3 R 2k 1=TAP 2=0V\n')      # one target wrong by a lot; far.net: two wrong by a little
    open(os.path.join(rp, 'netlist', 'broken.net'), 'w', encoding='utf-8').write('.section MAIN 1\nR1 R 10k 1=VCC 2=NOWHERE\nR2 R 10k 1=NOWHERE 2=0V\n')
    open(os.path.join(rp, 't.tsv'), 'w', encoding='utf-8').write('\n'.join('\t'.join([i_, 'tp_v', role_, f'node={n_}', '-', v_, '0.5', 'ds', 'service_manual', 'TP']) for i_, role_, n_, v_ in (('P1', 'fit', 'BIAS', '20'), ('P2', 'holdout', 'TAP', '10'), ('P3', 'holdout', 'VCC', '30'))) + '\n')
    def rank(*nets, args=()):
        rc_, o_, e_ = run_gmk('anchor', *[f'netlist/{n_}' for n_ in nets], '--targets', 't.tsv', '--root', rp, '--map', os.path.join(rp, 'sync_map.tsv'), *args)
        return rc_, o_ + e_, [os.path.basename(l.split()[1]) for l in o_.splitlines() if re.match(r'\s*\d+\s+\S+\.net\b', l)]
    rc_n, o_n, order = rank('far.net', 'broken.net', 'near.net', 'one.net', 'good.net')
    chk('rank: failed targets first, then RMS error, errors last', order == ['good.net', 'near.net', 'one.net', 'far.net', 'broken.net'], o_n)
    chk('rank: rc 0 when the best passes all', rc_n == 0 and 'good.net passes' in o_n and '2 netlists pass all' in o_n, o_n)
    chk('rank: the netlist that errors is a row with its reason', any('broken.net' in l and 'ERROR' in l and 'BIAS' in l for l in o_n.splitlines()) and 'Traceback' not in o_n, o_n)
    chk('rank: columns name every compared target, the typed rail is no evidence', all(k in o_n for k in ('P1', 'P2')) and any('good.net' in l and ' 0/2 ' in l for l in o_n.splitlines()), o_n)
    rc_n, o_n, order = rank('far.net', 'one.net'); chk('rank: rc 1 when no netlist passes all', rc_n == 1 and len(order) == 2 and '=> FAIL' in o_n, o_n)
    rc_n, o_n, order = rank('broken.net', 'none.net'); chk('rank: only errors, or a missing file: rows and rc 1, no crash', rc_n == 1 and sorted(order) == ['broken.net', 'none.net'] and 'Traceback' not in o_n, o_n)
    rc_n, o_n, order = rank('near.net', 'good.net', args=('--json',)); chk('rank: --json holds the ranked rows', rc_n == 0 and [os.path.basename(x['netlist']) for x in json.loads(o_n)['ranking']] == ['good.net', 'near.net'], o_n)
    ev_r = os.path.join(rp, 'evidence', 'anchor_rank.txt'); rc_n, o_n, order = rank('near.net', 'good.net', args=('--save', ev_r)); sv = open(ev_r, encoding='utf-8').read() if os.path.isfile(ev_r) else ''
    chk('rank: --save writes the table; it is no release evidence (no `=> PASS`)', rc_n == 0 and 'good.net' in sv and '=> PASS' not in sv and '# cmd: gmk.py anchor' in sv, o_n + sv)
    rc_n, o_n, _ = rank('good.net'); chk('one netlist: the old report', rc_n == 0 and '=== FIT: 1 row(s) ===' in o_n and '=> PASS (fit=1, holdout=1, fails=0)' in o_n and 'rank' not in o_n, o_n)
    open(os.path.join(rp, 't.tsv'), 'a', encoding='utf-8').write('bad line\n'); rc_n, o_n, _ = rank('near.net', 'good.net'); chk('rank: a bad targets file fails once, not once per netlist', rc_n == 1 and o_n.count('expected 10 tab-separated') == 1, o_n)

    # --- Part G: the rows that `anchor specs` drafts run on a circuit with transistors: response as out_dbu against ref_f, and a level the maker prints at the output (at=out)
    open(os.path.join(rp, 'netlist', 'Q.net'), 'w', encoding='utf-8').write('.section MAIN 1\nC1 C 100n 1=IN 2=B\nR1 R 100k 1=VCC 2=B\nR2 R 100k 1=B 2=0V\nQ1 NPN 2N3904 C=VCC B=B E=E1\nR3 R 1k 1=E1 2=0V\nR4 R 1k 1=E1 2=OUT\nC2 C 4.7n 1=OUT 2=0V\n')
    open(os.path.join(rp, 'netlist', 'P.net'), 'w', encoding='utf-8').write('.section MAIN 1\nC1 C 100n 1=IN 2=B\nR1 R 47k 1=B 2=0V\nR4 R 1k 1=B 2=OUT\nC2 C 4.7n 1=OUT 2=0V\n')
    open(os.path.join(rp, 'netlist', 'A.net'), 'w', encoding='utf-8').write('.section MAIN 1\nR9 R 47k 1=IN 2=0V\nU1 NE5532 NE5532 1=O1 2=FB 3=IN 4=VEE 5=- 6=- 7=- 8=VCC\nR1 R 10k 1=O1 2=FB\nR2 R 100 1=FB 2=0V\nR3 R 1k 1=O1 2=OUT\nD1 DIODE 1N4148 A=OUT K=0V\nD2 DIODE 1N4148 A=0V K=OUT\n')
    open(os.path.join(rp, 'sync_map.tsv'), 'w', encoding='utf-8').write('VCC\t-\ttyped\tVERIFIED\t15\nVEE\t-\ttyped\tVERIFIED\t-15\n')
    def grow(net_, *rows_):
        open(os.path.join(rp, 't.tsv'), 'w', encoding='utf-8').write('\n'.join('\t'.join([f'G{k_}', m_, 'holdout', c_, i_, t_, tol_, 'ds', 'service_manual', 'x']) for k_, (m_, c_, i_, t_, tol_) in enumerate(rows_, 1)) + '\n')
        rc_, o_, e_ = run_gmk('anchor', f'netlist/{net_}.net', '--targets', 't.tsv', '--root', rp, '--models', LIB, '--map', os.path.join(rp, 'sync_map.tsv'), '--in', 'IN', '--out', 'OUT'); return rc_, o_ + e_
    rc_n, o_n, e_n = run_gmk('spice', 'ac', os.path.join(rp, 'netlist', 'Q.net'), '--models', LIB, '--map', os.path.join(rp, 'sync_map.tsv'), '--in', 'IN', '--out', 'OUT')
    spc = [(math.log(float(l.split(',')[0])), float(l.split(',')[1])) for l in o_n.splitlines() if re.match(r'[\d.]+,-?[\d.]+', l)]
    def at_f(f_): (a_, y_), (b_, z_) = next(((p_, q_) for p_, q_ in zip(spc, spc[1:]) if p_[0] <= math.log(f_) <= q_[0]), ((0, 0), (1, 0))); return y_ + (z_ - y_) * (math.log(f_) - a_) / (b_ - a_)
    want = {f_: at_f(f_) - at_f(1000.0) for f_ in (20.0, 30000.0)}; chk('ngspice gives the reference of the follower', want[20.0] < -3 and want[30000.0] < -1, (want, o_n[-300:] + e_n))
    rc_n, o_n = grow('Q', *[('out_dbu', f'f={f_:g};ref_f=1000', '-60', f'{w_:.3f}', '0.1') for f_, w_ in want.items()]); chk('out_dbu with ref_f = response against 1 kHz through a transistor, as ngspice', rc_n == 0 and o_n.count('PASS G') == 2, (want, o_n))
    rc_n, o_n = grow('Q', ('out_dbu', 'f=20;ref_f=1000', '-60', '0', '1')); chk('NEG the follower that loses the bass FAILs +-1 dB', rc_n == 1 and 'FAIL G1' in o_n, o_n)
    rc_n, o_n = grow('P', ('fr_db', 'f=50000;ref_f=1000', '-', '0', '9')); m_n = re.search(r'meas=(\S+)', o_n); rc_n, o_n = grow('P', ('out_dbu', 'f=50000;ref_f=1000', '-60', m_n.group(1) if m_n else '99', '0.05')); chk('the same number as fr_db on a passive circuit', rc_n == 0, (m_n and m_n.group(1), o_n))
    for c_ in ('f=50000;ref_f=1000;at=out', 'f=50000;at=out', 'f=50000;ref_f=1000;AT=Out'):
        rc_n, o_n = grow('P', ('out_dbu', c_, '-20', '0', '1')); chk(f'NEG out_dbu with {c_}: every frequency would get the same output level, a target compared with itself: refused with the reason', rc_n == 1 and 'PASS G1' not in o_n and re.search(r'G1: at=out.*out_dbu', o_n), o_n)
    rc_n, o_n = grow('A', ('thd_max_pct', 'f=1000;at=out', '-20', '0.1', '-')); chk('at=out: the level is reached at the output of a stage of 40 dB, not through clipping', rc_n == 0 and 'PASS G1' in o_n, o_n)
    rc_n, o_n = grow('A', ('thd_max_pct', 'f=1000;at=out', '10', '99', '-')); chk('NEG at=out: a level the circuit cannot reach is a FAIL, whatever the ceiling', rc_n == 1 and 'reaches' in o_n, o_n)

finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('FAIL: ' + '; '.join(fails) if fails else 'PASS test_anchor')
sys.exit(1 if fails else 0)
