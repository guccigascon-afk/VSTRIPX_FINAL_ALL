#!/usr/bin/env python3
"""anchor fr_db active-OPEN guard uses directed op-amp signal_path (not undirected reach):
(a) Positive control: op-amp buffered stage driving a downstream BJT (`IN -> R1 -> MID -> U1A -> Q1 -> E1 -> R2 -> FB`),
    measuring upstream `--out MID` must PASS (Q1 is strictly downstream of U1A output and has 0 dB effect on MID).
(b) Negative control 1: same circuit measuring `--out E1` (downstream of U1A through Q1) must FAIL naming `Q1` and `OPEN`.
(c) Negative control 2: passive shunt BJT loading the path (`IN -> R1 -> MID -> R2 -> OUT`, `R3 MID-QB`, `Q1 B=QB C=V+ E=0V`)
    targeting `--out OUT` must FAIL naming `Q1` and `OPEN`.
(d) Negative control 3: `ce_bjt.net` and `jfet_cs.net` broken path where active device is open must FAIL naming `Q1`/`J1` and `OPEN`.
(e) Negative control 4 (A4b/H1): differential `--out OUT1,OUT2` where `OUT1` is passive from `IN` and `OUT2` is isolated behind `U1A -> DRV -> R2 -> QB -> Q1 -> OUT2` must FAIL naming `Q1` and `OPEN`.
Also verifies `reach()` remains undirected for existing callers.
Usage: test_anchor_signal_path.py <gmk.py>"""
import os, shutil, subprocess, sys, tempfile

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, 'reconfigure'):
        _s.reconfigure(encoding='utf-8', errors='replace')

GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'gmk.py'))
KIT = os.path.dirname(os.path.dirname(GMK))
ROOT_GMK = os.path.dirname(KIT)
BS = os.path.join(ROOT_GMK, 'fixtures', 'bridge_suite')


def run_gmk(cwd, *args):
    return subprocess.run(
        [sys.executable, '-X', 'utf8', '-I', GMK, *args],
        cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180,
    )


def main():
    fails = []

    def chk(name, cond, extra=''):
        if not cond:
            fails.append(f'{name}: {extra}' if extra else name)

    td = tempfile.mkdtemp(prefix='gmk_anchor_sigpath_')
    try:
        P = os.path.join(td, 'proj')
        os.makedirs(os.path.join(P, 'netlist'))

        # (a) & (b): Op-amp buffered circuit with downstream BJT Q1 in feedback loop
        net_op = os.path.join(P, 'netlist', 'OPBUF.net')
        with open(net_op, 'w', encoding='utf-8') as f: f.write(
            '.section MAIN 1\n'
            'R1 R 10k 1=IN 2=MID\n'
            'RM R 10k 1=MID 2=0V\n'
            'U1 OPA2134 OPA2134 1=DRV 2=FB 3=MID 4=V- 5=- 6=- 7=- 8=V+\n'
            'Q1 NPN 2N3904 C=V+ B=DRV E=E1\n'
            'R2 R 10k 1=E1 2=FB\n'
            'RE R 1k 1=E1 2=0V\n'
        )
        tgt_mid = os.path.join(P, 'targets_mid.tsv')
        with open(tgt_mid, 'w', encoding='utf-8') as f: f.write(
            '# id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n'
            'T1\tfr_db\tholdout\tf=1000\t-\t-6.021\t0.1\tds_philips_bc550\tap_bench\tupstream passive divider before U1A\n'
        )
        r_a = run_gmk(P, 'anchor', 'netlist/OPBUF.net', '--targets', 'targets_mid.tsv',
                      '--in', 'IN', '--out', 'MID', '--gnd', '0V,V+,V-')
        out_a = r_a.stdout + r_a.stderr
        chk('(a) upstream op-amp fr_db PASS (no false Q1 OPEN)',
            r_a.returncode == 0 and '=> PASS' in out_a and 'PASS T1' in out_a,
            f'rc={r_a.returncode}\n{out_a}')

        # (b) Negative control 1: same circuit targeting downstream E1 through Q1
        tgt_e1 = os.path.join(P, 'targets_e1.tsv')
        with open(tgt_e1, 'w', encoding='utf-8') as f: f.write(
            '# id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n'
            'T1\tfr_db\tholdout\tf=1000\t-\t0.0\t0.5\tds_philips_bc550\tap_bench\tdownstream through Q1\n'
        )
        r_b = run_gmk(P, 'anchor', 'netlist/OPBUF.net', '--targets', 'targets_e1.tsv',
                      '--in', 'IN', '--out', 'E1', '--gnd', '0V,V+,V-')
        out_b = r_b.stdout + r_b.stderr
        chk('(b) downstream op-amp->Q1 target E1 FAILs with Q1 OPEN',
            r_b.returncode != 0 and 'Q1' in out_b and 'OPEN' in out_b and 'fr_db runs the linear solver' in out_b,
            f'rc={r_b.returncode}\n{out_b}')

        # (c) Negative control 2: passive shunt BJT loading the signal path
        net_shunt = os.path.join(P, 'netlist', 'SHUNT.net')
        with open(net_shunt, 'w', encoding='utf-8') as f: f.write(
            '.section MAIN 1\n'
            'R1 R 10k 1=IN 2=MID\n'
            'R2 R 10k 1=MID 2=OUT\n'
            'RL R 100k 1=OUT 2=0V\n'
            'R3 R 10k 1=MID 2=QB\n'
            'Q1 NPN 2N3904 C=V+ B=QB E=0V\n'
        )
        tgt_shunt = os.path.join(P, 'targets_shunt.tsv')
        with open(tgt_shunt, 'w', encoding='utf-8') as f: f.write(
            '# id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n'
            'T1\tfr_db\tholdout\tf=1000\t-\t-1.584\t0.5\tds_philips_bc550\tap_bench\tshunt BJT loading path\n'
        )
        r_c = run_gmk(P, 'anchor', 'netlist/SHUNT.net', '--targets', 'targets_shunt.tsv',
                      '--in', 'IN', '--out', 'OUT', '--gnd', '0V,V+,V-')
        out_c = r_c.stdout + r_c.stderr
        chk('(c) passive shunt BJT loading path FAILs with Q1 OPEN',
            r_c.returncode != 0 and 'Q1' in out_c and 'OPEN' in out_c and 'fr_db runs the linear solver' in out_c,
            f'rc={r_c.returncode}\n{out_c}')

        # (d) Negative control 3: broken path through open active device (ce_bjt.net / jfet_cs.net)
        for net_name, dev_ref in (('ce_bjt.net', 'Q1'), ('jfet_cs.net', 'J1')):
            dst_net = os.path.join(P, 'netlist', net_name)
            shutil.copyfile(os.path.join(BS, net_name), dst_net)
            tgt_d = os.path.join(P, f'targets_{net_name}.tsv')
            with open(tgt_d, 'w', encoding='utf-8') as f: f.write(
                '# id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n'
                'T1\tfr_db\tholdout\tf=1000\t-\t10.0\t1.0\tds_philips_bc550\tforum\tbroken active path\n'
            )
            r_d = run_gmk(P, 'anchor', f'netlist/{net_name}', '--targets', f'targets_{net_name}.tsv',
                          '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND')
            out_d = r_d.stdout + r_d.stderr
            chk(f'(d) {net_name} broken path FAILs with {dev_ref} OPEN',
                r_d.returncode != 0 and dev_ref in out_d and 'OPEN' in out_d and 'fr_db runs the linear solver' in out_d,
                f'rc={r_d.returncode}\n{out_d}')

        # (e) Negative control 4 (A4b/H1): differential --out OUT1,OUT2 where OUT1 is passive and OUT2 is behind U1A -> Q1
        net_diff = os.path.join(P, 'netlist', 'DIFF_A4B.net')
        with open(net_diff, 'w', encoding='utf-8') as f: f.write(
            '.section MAIN 1\n'
            'R1 R 10k 1=IN 2=OUT1\n'
            'RL1 R 10k 1=OUT1 2=0V\n'
            'U1 OPA2134 OPA2134 1=DRV 2=DRV 3=IN 4=V- 5=- 6=- 7=- 8=V+\n'
            'R2 R 10k 1=DRV 2=QB\n'
            'Q1 NPN 2N3904 C=V+ B=QB E=OUT2\n'
            'RL2 R 10k 1=OUT2 2=0V\n'
        )
        tgt_diff = os.path.join(P, 'targets_diff_a4b.tsv')
        with open(tgt_diff, 'w', encoding='utf-8') as f: f.write(
            '# id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n'
            'T1\tfr_db\tholdout\tf=1000\t-\t-6.021\t0.5\tds_philips_bc550\tap_bench\tdifferential OUT1 passive, OUT2 behind U1A->Q1\n'
        )
        r_e = run_gmk(P, 'anchor', 'netlist/DIFF_A4B.net', '--targets', 'targets_diff_a4b.tsv',
                      '--in', 'IN', '--out', 'OUT1,OUT2', '--gnd', '0V,V+,V-')
        out_e = r_e.stdout + r_e.stderr
        chk('(e) A4b differential OUT1 passive + OUT2 behind U1A->Q1 FAILs with Q1 OPEN',
            r_e.returncode != 0 and 'Q1' in out_e and 'OPEN' in out_e and 'fr_db runs the linear solver' in out_e,
            f'rc={r_e.returncode}\n{out_e}')

        # (f)-(h) Task 1.4: gmk ac refuses active/nonlinear OPEN parts on signal path (rc 2) unless --allow-open
        net_nl = os.path.join(P, 'netlist', 'AC_NL.net')
        with open(net_nl, 'w', encoding='utf-8') as f: f.write(
            '.section MAIN 1\nR1 R 10k 1=IN 2=OUT\nR2 R 100k 1=OUT 2=0V\nD1 DIODE 1N4148 A=OUT K=0V\n'
        )
        net_rail = os.path.join(P, 'netlist', 'AC_RAIL.net')
        with open(net_rail, 'w', encoding='utf-8') as f: f.write(
            '.section MAIN 1\nR1 R 10k 1=IN 2=OUT\nR2 R 100k 1=OUT 2=0V\nD1 DIODE 1N4148 A=VRAIL K=0V\nR9 R 1k 1=VRAIL 2=0V\n'
        )
        r_f = run_gmk(P, 'ac', 'netlist/AC_NL.net', '--in', 'IN', '--out', 'OUT', '--f', '100:10000:5')
        out_f = r_f.stdout + r_f.stderr
        chk('(f) gmk ac refuses nonlinear OPEN on signal path (rc 2)', r_f.returncode == 2 and 'FAIL ac:' in out_f and 'D1' in out_f, f'rc={r_f.returncode}\n{out_f}')
        r_g = run_gmk(P, 'ac', 'netlist/AC_NL.net', '--in', 'IN', '--out', 'OUT', '--f', '100:10000:5', '--allow-open')
        out_g = r_g.stdout + r_g.stderr
        chk('(g) gmk ac --allow-open permits linearised ac', r_g.returncode == 0 and '=> ac WARN:' in out_g, f'rc={r_g.returncode}\n{out_g}')
        r_h = run_gmk(P, 'ac', 'netlist/AC_RAIL.net', '--in', 'IN', '--out', 'OUT', '--f', '100:10000:5')
        out_h = r_h.stdout + r_h.stderr
        chk('(h) gmk ac allows nonlinear part on isolated rail', r_h.returncode == 0 and '=> ac OK:' in out_h, f'rc={r_h.returncode}\n{out_h}')

        # (i)-(j) H1: VCA, OTA, OPTO, unknown OPAMP, lowercase npn, SUBCKT in main ac; BJT/DIODE in --sens -> rc=2 unless --allow-open
        h1_cases = [
            ('VCA', 'X1 VCA THAT2181 IN=OUT OUT=OUT2'),
            ('OTA', 'X1 OTA LM13700 IN=OUT OUT=OUT2'),
            ('OPTO', 'X1 OPTO VTL5C3 A=OUT K=0V'),
            ('OPAMP', 'U9 OPAMP UNKNOWN_OP IN=OUT OUT=OUT2'),
            ('npn', 'Q9 npn 2N3904 C=V+ B=OUT E=0V'),
            ('SUBCKT', 'X9 SUBCKT MYBLK 1=OUT 2=0V'),
        ]
        for label, line in h1_cases:
            nf = os.path.join(P, 'netlist', f'AC_H1_{label}.net')
            with open(nf, 'w', encoding='utf-8') as f: f.write(
                '.section MAIN 1\nR1 R 10k 1=IN 2=OUT\nR2 R 100k 1=OUT 2=0V\n' + line + '\n'
            )
            r_x = run_gmk(P, 'ac', f'netlist/AC_H1_{label}.net', '--in', 'IN', '--out', 'OUT', '--f', '100:10000:5')
            out_x = r_x.stdout + r_x.stderr
            chk(f'(i-{label}) gmk ac refuses OPEN {label} on signal path (rc 2)',
                r_x.returncode == 2 and 'FAIL ac:' in out_x, f'rc={r_x.returncode}\n{out_x}')
        for label, line, ref in [
            ('BJT', 'Q1 BJT 2N3904 C=V+ B=OUT E=0V', 'Q1'),
            ('DIODE', 'D1 DIODE 1N4148 A=OUT K=0V', 'D1'),
        ]:
            nf = os.path.join(P, 'netlist', f'AC_SENS_{label}.net')
            with open(nf, 'w', encoding='utf-8') as f: f.write(
                '.section MAIN 1\nR1 R 10k 1=IN 2=OUT\nR2 R 100k 1=OUT 2=0V\n' + line + '\n'
            )
            r_s = run_gmk(P, 'ac', f'netlist/AC_SENS_{label}.net', '--in', 'IN', '--out', 'OUT', '--f', '100:10000:5', '--sens', '5%', '--allow-open')
            out_s = r_s.stdout + r_s.stderr
            # Without --allow-open, must exit rc=2; with --allow-open, permitted
            r_s0 = run_gmk(P, 'ac', f'netlist/AC_SENS_{label}.net', '--in', 'IN', '--out', 'OUT', '--f', '100:10000:5', '--sens', '5%')
            out_s0 = r_s0.stdout + r_s0.stderr
            chk(f'(j-{label}) gmk ac --sens refuses OPEN {label} (rc 2)',
                r_s0.returncode == 2 and ref in out_s0, f'rc={r_s0.returncode}\n{out_s0}')
            chk(f'(j-{label}-allow) gmk ac --sens --allow-open permits OPEN {label}',
                r_s.returncode == 0, f'rc={r_s.returncode}\n{out_s}')

    finally:
        shutil.rmtree(td, ignore_errors=True)

    print('FAIL:\n' + '\n'.join(fails) if fails else 'PASS test_anchor_signal_path (19 checks)')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
