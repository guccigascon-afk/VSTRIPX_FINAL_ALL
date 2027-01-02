#!/usr/bin/env python3
"""P1: `--table-vin` per stage for `dk partition` / `dk bridge --cut`.
Old syntax (`--table-vin 0.6`) keeps the exact emit; `--table-vin 0.6,S2=1.5` (or `S2=1.5`, `2=1.5`) changes the port-table vin only at the listed stage
(unlisted stages keep the common value and its propagated vin); a bad stage name / vin <= 0 / not a number = ONE `FAIL` line, no traceback, before any simulation.
Usage: python3 -I kit/tests/test_table_vin_per_stage.py <path/to/gmk.py>"""
import hashlib, os, re, subprocess, sys, tempfile

GMK = os.path.abspath(sys.argv[1])
KIT = os.path.dirname(os.path.dirname(GMK))
TESTS = os.path.join(KIT, 'tests')
with open(os.path.join(TESTS, 'test_dk_partition_table_pots.py'), encoding='utf-8') as f:
    NET = re.search(r'NET = """(.*?)"""', f.read(), re.S).group(1)
# `--cut-load off` (0.16.32): this golden locks the --table-vin syntax on the open-circuit cut, not the cut loading (test_partition_loaded_cut).
# sha256 of the emitted header without `//` comment lines, numbers rounded to 6 significant digits with a 3e-10 zero-floor for SVD/FMA cancellation noise (norm()),
# pinned across 0f4f52f and 253b00c (both produce this exact sha; raw unfloored hashes differed only in 7 <=5e-11 residuals while real >=7e-10 off-diagonals stay intact), --table-vin 0.6.
GOLDEN_OLD = '67910d8a2551f1c01475aa27e13fa1bd7aa6474b85db73f3c2f40ef180c4a49a'
# 28/12/2026: the refinement step of 5b7fbd9 moved two residuals from 5e-11 to 1.1e-10, over the old floor of 1e-10; with 3e-10 the headers of d6d80e2 (before) and 5b7fbd9 (after) give this one sha.
fails = []

NORM = {}
def norm(txt):
    # header without `//` comment lines, numbers rounded to 6 significant digits with |v| < 3e-10 floored to 0 (including -0.0):
    # SVD/lstsq matrices R (~1e-20) and RT (~1e-11..1e-12) vary across CPU/BLAS/FMA paths, while real coefficients (>=7e-10) do not
    t = '\n'.join(l for l in txt.split('\n') if not l.startswith('//'))
    def _fmt(m):
        v = float(m.group(0))
        return '0' if abs(v) < 3e-10 else '%.6g' % v
    return re.sub(r'[-+]?(?:\d+\.\d+(?:[eE][-+]?\d+)?|\d+[eE][-+]?\d+)', _fmt, t)

# Self-check / negative control for norm()
assert norm('1e-20 -1e-20 -4.4e-11 9.9e-11 -0.0 1.07e-10 7.72e-10 1e-6 0.5075 -0.1738') == '0 0 0 0 0 0 7.72e-10 1e-06 0.5075 -0.1738'
assert hashlib.sha256(norm('x = 1e-5;').encode()).hexdigest() != hashlib.sha256(norm('x = 2e-5;').encode()).hexdigest()
assert hashlib.sha256(norm('x = 1e-5;').encode()).hexdigest() != hashlib.sha256(norm('x = 0.0;').encode()).hexdigest()

def part(td, tag, vin, table='2,3,64'):
    net = os.path.join(td, 't.net'); out = os.path.join(td, 'o_' + tag)
    with open(net, 'w', encoding='utf-8') as f:
        f.write(NET)
    cmd = [sys.executable, '-I', GMK, 'dk', 'partition', net, '--cut', 'N1,N3', '--cut-check', 'warn', '--cut-load', 'off', '--in', 'IN', '--out', 'OUT', '--gnd', '0', '--set', 'P_DRV=0.5,P_OUT=0.5',
           '--models', os.path.join(KIT, 'models', 'audio_std.lib'), '--name', 'pt3', '--outdir', out, '--table', table, '--table-fs', '96000', '--table-vin', vin]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    sha = None
    h = os.path.join(out, 'pt3_dk.h')
    if os.path.isfile(h):
        with open(h, encoding='utf-8') as f:
            h_txt = f.read()
        sha = hashlib.sha256(norm(h_txt).encode()).hexdigest()
        NORM[tag] = norm(h_txt)
    vins = dict(re.findall(r'--table CFG_(S\d) \(vin=([0-9.eE+-]+) V\)', r.stdout))
    return r, sha, vins

def must_fail(name, r, reason):
    out = r.stdout + r.stderr
    nfail = len([l for l in out.splitlines() if l.startswith('FAIL')])
    if r.returncode == 0: fails.append(f'{name}: expected FAIL, got rc=0\n{out[-300:]}')
    elif not re.search(reason, out): fails.append(f'{name}: failed (rc={r.returncode}) but not for /{reason}/\n{out[-300:]}')
    elif nfail != 1 or 'Traceback' in out: fails.append(f'{name}: want ONE FAIL line and no traceback, got {nfail}\n{out[-300:]}')

with tempfile.TemporaryDirectory(prefix='gmk_tvin_') as td:
    rA, shaA, vA = part(td, 'old', '0.6')
    if rA.returncode != 0: fails.append(f'(i) old syntax rc={rA.returncode}\n{(rA.stdout + rA.stderr)[-400:]}')
    if shaA != GOLDEN_OLD: fails.append(f'(i) old syntax `--table-vin 0.6`: emit changed vs 0.16.32 (sha {shaA}); first 25 normalized lines follow\n' + '\n'.join(NORM['old'].split('\n')[:25]) + f'\n(end)')
    if set(vA) != {'S2', 'S3'} or abs(float(vA.get('S2', 0)) - 0.5075) > 1e-3 or abs(float(vA.get('S3', 0)) - 0.1738) > 1e-3: fails.append(f'(i) propagated vins changed: {vA}')

    rB, shaB, vB = part(td, 'st', '0.6,S2=1.5')
    if rB.returncode != 0: fails.append(f'(ii) per-stage rc={rB.returncode}\n{(rB.stdout + rB.stderr)[-400:]}')
    else:
        if abs(float(vB.get('S2', 0)) - 1.5) > 1e-9: fails.append(f'(ii) S2 vin should be 1.5, got {vB}')
        if vB.get('S3') != vA.get('S3'): fails.append(f'(ii) S3 (unlisted) vin changed: {vA.get("S3")} -> {vB.get("S3")}')
        if shaB == shaA: fails.append('(ii) the S2 table did not change (same header sha)')

    for i, (spec, why) in enumerate([('S9=1', r'--table-vin.*S9.*(stage|S1\.\.S3)'), ('Sx=1', r'--table-vin.*Sx'), ('S2=0', r'--table-vin.*S2.*> 0'),
                                     ('S2=-1', r'--table-vin.*S2.*> 0'), ('S2=abc', r'--table-vin.*S2.*not a number'), ('abc', r'--table-vin.*not a number'),
                                     ('0.6,0.7', r'--table-vin.*(twice|one common)')]):
        r, _, _ = part(td, f'bad{i}', spec)
        must_fail(f'(iii) --table-vin {spec}', r, why)
    net = os.path.join(td, 't.net')
    r = subprocess.run([sys.executable, '-I', GMK, 'dk', 'emit', net, '--in', 'IN', '--out', 'OUT', '--gnd', '0', '--config', 'M=P_DRV=0.5,P_OUT=0.5', '--models', os.path.join(KIT, 'models', 'audio_std.lib'),
                        '--name', 'pt3', '--outdir', os.path.join(td, 'o_emit'), '--table', '2,3,64', '--table-vin', 'S2=1'], capture_output=True, text=True, timeout=300)
    must_fail('(iii) per-stage vin in dk emit (no stages)', r, r'--table-vin.*(partition|--cut)')

if fails:
    print('\n'.join('FAIL ' + f for f in fails)); sys.exit(1)
print('PASS table-vin per stage: old syntax emit identical, S2=1.5 changes only S2, bad spec = one FAIL line')
