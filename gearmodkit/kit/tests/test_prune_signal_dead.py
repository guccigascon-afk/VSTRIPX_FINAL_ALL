#!/usr/bin/env python3
"""Unit test for dk.prune_signal_dead: a bypassed transistor stage connected only to ideal VP and GND
must be pruned cleanly with null < -170 dB vs the unpruned circuit."""
import os, sys, tempfile, shutil, math
import numpy as np

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KIT, "tools"))
import gmk.dkcmd as dkcmd

NET = """# Test netlist with live stage (Q2) and bypassed stage (Q1) sharing ideal 24V rail VP
R_IN   R       1k          1=IN  2=N1
C_IN   C       10u         1=N1  2=B2
R_B1   R       100k        1=VP  2=B2
R_B2   R       22k         1=B2  2=GND
Q2     NPN     2N3904      C=C2 B=B2 E=E2
R_C2   R       4.7k        1=VP  2=C2
R_E2   R       1k          1=E2  2=GND
C_OUT  C       10u         1=C2  2=OUT
R_LD   R       100k        1=OUT 2=GND

# Bypassed stage Q1: connected ONLY to VP and GND (disconnected from IN and OUT)
R_DB1  R       100k        1=VP  2=B1
R_DB2  R       22k         1=B1  2=GND
Q1     NPN     2N3904      C=C1 B=B1 E=E1
R_DC1  R       4.7k        1=VP  2=C1
R_DE1  R       1k          1=E1  2=GND
C_DE1  C       47u         1=E1  2=GND
"""

LIB = """* gmk: UNVERIFIED src=unit-test
.MODEL 2N3904 NPN(IS=6.734f BF=200 NF=1 VAF=74.03 IKF=0.06678 RB=10 RC=1 RE=0.5)
"""

def main():
    td = tempfile.mkdtemp(prefix="gmk_prune_dead_")
    try:
        netp = os.path.join(td, "test.net")
        libp = os.path.join(td, "models.lib")
        open(netp, "w", encoding="utf-8").write(NET)
        mapp = os.path.join(td, "map.tsv")
        open(mapp, "w", encoding="utf-8").write("# name\texpr\tsource\tstatus\tvalue\nVP\t-\tunit-test\tfixed\t24\n")
        open(libp, "w", encoding="utf-8").write(LIB)
        opt = {
            '--board': None, '--set': '', '--close': '', '--gnd': 'GND,0V', '--map': mapp,
            '--models': libp, '--load': '', '--in': 'IN', '--out': 'OUT', '--f': '1000',
            '--ppc': '96', '--rs': '0', '--core': 'on', '--at': '', '--linearize': '', '--print': ''
        }
        S_full = dkcmd.dk_setup(netp, opt, prune_dead=False)
        S_pruned = dkcmd.dk_setup(netp, opt, prune_dead=True)
        assert S_pruned['m']['M'] < S_full['m']['M'], f"Expected M reduction: {S_pruned['m']['M']} vs {S_full['m']['M']}"
        assert len(S_pruned['devs']) == 1 and S_pruned['devs'][0]['ref'] == 'Q2', f"Expected only Q2, got {[d['ref'] for d in S_pruned['devs']]}"
        assert len(S_full['devs']) == 2
        fs = 96000.0
        t = np.arange(960) / fs
        u = 0.05 * np.sin(2.0 * math.pi * 1000.0 * t)
        y_full = S_full['model'].run(u)
        y_pruned = S_pruned['model'].run(u)
        diff_rms = float(np.sqrt(np.mean((y_pruned[480:] - y_full[480:]) ** 2)))
        ref_rms = float(np.sqrt(np.mean(y_full[480:] ** 2)))
        null_db = 20.0 * math.log10(max(diff_rms, 1e-30) / max(ref_rms, 1e-30))
        assert null_db < -170.0, f"Pruned vs unpruned null too high: {null_db:.2f} dB"
        print(f"PASS test_prune_signal_dead (M {S_full['m']['M']}->{S_pruned['m']['M']}, devs 2->1, null {null_db:.1f} dB)")
    finally:
        shutil.rmtree(td, ignore_errors=True)

if __name__ == "__main__":
    main()
