"""For the tests that type a small project and expect `check --release` or `stage check S1` to pass: the five checks of S1/S3 (tests/test_s1_evidence.py tests them) are made available. The parts list is copied from the netlist: only a test may do that."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import audit_netlist
from gmk.core import sha


def s1_ready(P, net, decisions='DECISIONS.md'):
    """P = the project, net = its netlist (path in the project). Call it after the netlist is written and before the freeze of any sha of DECISIONS.md."""
    def w(f, t):
        os.makedirs(os.path.dirname(os.path.join(P, f)), exist_ok=True)
        with open(os.path.join(P, f), 'w', encoding='utf-8') as fh:
            fh.write(t)
    rows = audit_netlist.read(os.path.join(P, net))[0]
    w('sources/BOM.csv', 'board,refs,value,qty\n' + ''.join(f'{b or ""},{ref},"{val}",1\n' for (b, ref), (_, val, _p) in rows.items()))
    w('evidence/audit_diff_s1.txt', f'# netlist {net} sha256 {sha(os.path.join(P, net), 8)}\n=== LAYER 1A: DC OP ===\n=== LAYER 1C: THD ===\n  Level   Gain DK   Gain SP    dGain   Max dH\n=> PASS audit-diff\n')
    with open(os.path.join(P, decisions), encoding='utf-8') as f: t = f.read()
    if '- bom_args: sources/BOM.csv' not in t: w(decisions, t.replace('## Gate\n', '## Gate\n- bom_args: sources/BOM.csv\n- op_args: NONE typed test project\n- netgen: NONE typed test project\n', 1))
