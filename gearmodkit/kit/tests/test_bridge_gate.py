"""0.16.14 gate: a `dk bridge` product needs os-pick evidence with OS <= its kOs, and audit-4b evidence at >= 2 test frequencies.
Negative controls: each missing piece must be reported; the complete set must pass."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
from gmk.gate import _bridge_gate
SHA = 'abcd1234'
N = '# netlist netlist/x.net sha256 {s}\n'
A4 = N + '=== 4B vs 4A ORACLE (48000 samples @ 48000 Hz, {f} Hz @ 0 dBu, Oracle 8x) ===\nNull (B-A re A rms)  {null} dB  PASS\nGain tuyệt đối B/A  +0.000 dB  PASS\nH2   -90.0 /   -90.0 dBc  BỎ QUA\nH3   -90.0 /   -90.0 dBc  BỎ QUA\n{v}\n'


def main():
    bad = 0
    def case(label, k_os, pick, freqs, want_n, want_bad, psha=SHA, asha=SHA, null='-80.0', v='=> BỎ QUA', cpu='stereo product, 1 kHz at 0.50 FS: 18.00% @ 48k\nstereo product, 1 kHz at 2.00 FS (clip): 21.00% @ 48k\nstereo product, 15 kHz at 0.50 FS: 19.00% @ 48k', pv='Strictness level: 10\nSUCCESS\n', prod='', ledger=''):
        nonlocal bad
        with tempfile.TemporaryDirectory() as td:
            os.makedirs(os.path.join(td, 'dsp', 'source')); os.makedirs(os.path.join(td, 'evidence'))
            open(os.path.join(td, 'dsp', 'source', 'CompModel.h'), 'w').write(f'#pragma once\n#define GMK_DK_BRIDGE 1\nstatic constexpr int kOs = {k_os};\n')
            if pick is not None: open(os.path.join(td, 'evidence', 'os_pick_x.txt'), 'w').write(N.format(s=psha) + prod + f'=> os-pick: use --os {pick} in dk bridge\n')
            for i, f in enumerate(freqs): open(os.path.join(td, 'evidence', f'audit4b_{i}.txt'), 'w', encoding='utf-8').write(A4.format(f=f, s=asha, null=null, v=v))
            for nm, tx in (('cpu_product.txt', cpu), ('pluginval.txt', pv)):
                if tx: open(os.path.join(td, 'evidence', nm), 'w', encoding='utf-8').write(tx)
            n, b = _bridge_gate(td, SHA, None, ledger)
            ok = n == want_n and bool(b) == want_bad
            print(f"{'PASS' if ok else 'FAIL'} {label}: n={n} problems={b}"); bad += not ok
    case('complete evidence passes', 8, 8, ['1000', '5000'], 1, False)
    case('no os-pick file fails', 8, None, ['1000', '5000'], 1, True)
    case('product OS lower than os-pick fails', 4, 8, ['1000', '5000'], 1, True)
    case('product heavier than os-pick asks fails', 8, 4, ['1000', '5000'], 1, True)
    case('only 1 kHz evidence fails', 8, 8, ['1000'], 1, True)
    case('no pluginval log fails', 8, 8, ['1000', '5000'], 1, True, pv='')
    case('pluginval at strictness 5 fails', 8, 8, ['1000', '5000'], 1, True, pv='Strictness level: 5\nSUCCESS\n')
    case('mono CPU only fails', 8, 8, ['1000', '5000'], 1, True, cpu='CPU 900 ns/spl (17.5% @ 192k)')
    case('stereo CPU missing clip fails', 8, 8, ['1000', '5000'], 1, True, cpu='stereo product, 1 kHz at 0.50 FS: 18.00% @ 48k\nstereo product, 15 kHz at 0.50 FS: 19.00% @ 48k')
    case('stereo CPU missing 15 kHz fails', 8, 8, ['1000', '5000'], 1, True, cpu='stereo product, 1 kHz at 0.50 FS: 18.00% @ 48k\nstereo product, 1 kHz at 2.00 FS (clip): 21.00% @ 48k')
    case('stereo CPU clip 63 % at 48k, 140 % at 192k: heavy, not a failure', 8, 8, ['1000', '5000'], 1, False, cpu='stereo product, 1 kHz at 0.50 FS: 18.00% @ 48k\nstereo product, 1 kHz at 2.00 FS (clip): 63.00% @ 48k\nstereo product, 15 kHz at 0.50 FS: 140.00% @ 192k')
    case('stereo CPU clip that cannot play in real time fails', 8, 8, ['1000', '5000'], 1, True, cpu='stereo product, 1 kHz at 0.50 FS: 18.00% @ 48k\nstereo product, 1 kHz at 2.00 FS (clip): 97.00% @ 48k\nstereo product, 15 kHz at 0.50 FS: 19.00% @ 48k')
    case('os-pick of another netlist fails', 8, 8, ['1000', '5000'], 1, True, psha='deadbeef')
    case('audit-4b of an older netlist fails', 8, 8, ['1000', '5000'], 1, True, asha='deadbeef')
    case('audit-4b ending in => SỬA is not evidence', 8, 8, ['1000', '5000'], 1, True, v='=> SỬA')
    # 0.16.24: JFET DI with a linearised follower: NMR +20 dB at P1=1, but the os-pick in evidence had measured the product WITHOUT the linearisation
    EM = '- emit: dsp/source/x_dk.h --in IN --out OUT --linearize Q1\n'; PL = 'product: --set P1=0.5 ; P1=1 | --linearize {} (Oracle: full circuit)\n'
    case('linearised product, os-pick says nothing about it: fails', 8, 8, ['1000', '5000'], 1, True, ledger=EM)
    case('linearised product, os-pick of the plain product fails', 8, 8, ['1000', '5000'], 1, True, ledger=EM, prod=PL.format('-'))
    case('linearised product, os-pick of other parts fails', 8, 8, ['1000', '5000'], 1, True, ledger=EM, prod=PL.format('Q2'))
    case('linearised product measured as it ships passes', 8, 8, ['1000', '5000'], 1, False, ledger=EM, prod=PL.format('Q1'))
    case('plain product, os-pick of a linearised one fails', 8, 8, ['1000', '5000'], 1, True, prod=PL.format('Q1'))
    case('audit-4b with a -20 dB null is not evidence', 8, 8, ['1000', '5000'], 1, True, null='-20.0')
    with tempfile.TemporaryDirectory() as td:
        n, b = _bridge_gate(td); ok = n == 0 and not b; print(f"{'PASS' if ok else 'FAIL'} non-bridge project: gate does not apply"); bad += not ok
    # 0.16.20 stage guide: audit-diff FAIL does not move on; MODEL GAP moves on only once DECISIONS.md states it
    from gmk.stage import _next_dsp
    for label, body, dec, want in (('PASS moves on', '=> PASS audit-diff', '', False), ('FAIL stays at audit-diff', '=> FAIL audit-diff (2 row(s) above tolerance)', '', True),
                                   ('old file without a verdict stays', 'model  FAIL', '', True), ('MODEL GAP not recorded stays', '=> MODEL GAP audit-diff: solver PASS', '', True),
                                   ('MODEL GAP recorded moves on', '=> MODEL GAP audit-diff: solver PASS', '- MODEL GAP: 1.86 dB\n', False)):
        with tempfile.TemporaryDirectory() as td:
            open(os.path.join(td, 'audit_diff.txt'), 'w', encoding='utf-8').write(body + '\n'); open(os.path.join(td, 'DECISIONS.md'), 'w', encoding='utf-8').write('# X\n' + dec)
            s = _next_dsp(td, [{'file': 'netlist/x.net', 'sha': SHA}]); ok = ('audit-diff' in s) == want
            print(f"{'PASS' if ok else 'FAIL'} stage next, {label}"); bad += not ok
    from gmk.gate import release_verdict_bad
    with tempfile.TemporaryDirectory() as td:
        for label, body, want in (('diag-only verdict SỬA is not a failing line', '# diag verdict SỬA\n=> BỎ QUA\n', False), ('gated => SỬA still fails', '=> SỬA\n', True)):
            f = os.path.join(td, 'audit4b_x.txt'); open(f, 'w', encoding='utf-8').write(body)
            ok = bool(release_verdict_bad(f, '')) == want; print(f"{'PASS' if ok else 'FAIL'} {label}"); bad += not ok
    sys.exit(1 if bad else 0)


if __name__ == '__main__': main()
