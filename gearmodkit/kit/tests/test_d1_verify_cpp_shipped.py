#!/usr/bin/env python3
"""D1 (High): `dk verify-cpp` shipped-header binding and no-overwrite gate.

Tests:
  (a)  dk verify-cpp WITHOUT --outdir saved to verify_cpp.txt -> check --release FAILs
       for a Project whose Gate ships a `dk emit` / `dk partition` header.
  (a2) Legacy verify_cpp.txt (no `# verify-cpp header:` line, /tmp/gmk_vcpp_, no --outdir)
       -> check --release FAILs for a generated DK Project.
  (b)  dk verify-cpp --outdir <dir> --name <name> with mismatched --rs against an
       existing shipped `dk emit` header -> rc != 0 (clear mismatch error).
  (c)  dk verify-cpp --outdir <dir> --name <name> against an existing shipped `dk emit`
       header (different kit version tag / trailing comment) -> shipped header bytes
       are unchanged on disk (no overwrite).
  (d)  Forged `# verify-cpp header: ... sha256 <wrong8>` in verify_cpp.txt ->
       check --release FAILs.
  (e)  Positive control: dk verify-cpp --outdir <dir> --name <name> with matching
       --rs/--load/--gnd -> rc=0, emits `# verify-cpp header:` with matching sha8,
       and check --release PASSes (rc=0).
  (f)  handwritten_ref control (hand-written DSP, no `dk emit` header): check --release stays rc=0.

Usage: python3 -I gearmodkit/kit/tests/test_d1_verify_cpp_shipped.py gearmodkit/kit/tools/gmk.py
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'gmk.py'
)
KIT = os.path.dirname(os.path.dirname(GMK))
REPO = os.path.dirname(KIT)
HANDWRITTEN_REF = os.path.join(REPO, 'fixtures', 'handwritten_ref')

sys.path.insert(0, os.path.dirname(GMK))
from gmk import core as gm

MODELS = (
    "* gmk: UNVERIFIED src=s_unv\n"
    ".model 1N4148 D(IS=2.52e-9 N=1.752 RS=0.568)\n"
)
NET = (
    ".section MAIN 1\n"
    "R0 R 10k 1=IN 2=0V\n"
    "R1 R 10k 1=IN 2=N1\n"
    "D1 D 1N4148 A=N1 K=0V\n"
    "D2 D 1N4148 A=0V K=N1\n"
    "R2 R 10k 1=N1 2=OUT\n"
    "RL R 10k 1=OUT 2=0V\n"
)


def run_gmk(gmk_path, cwd, *args):
    return subprocess.run(
        [sys.executable, '-I', gmk_path, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        timeout=300,
    )


def raw_sha256(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def make_temp_kit(td):
    """Copy KIT into td/kit and refresh MANIFEST *only* in the temp copy so tests
    assert true rc=0 on positive/TS500 controls without touching the repo MANIFEST."""
    tkit = os.path.join(td, 'kit')
    shutil.copytree(KIT, tkit, ignore=shutil.ignore_patterns('__pycache__', '.pytest_cache'))
    tgmk = os.path.join(tkit, 'tools', 'gmk.py')
    r = run_gmk(tgmk, td, 'manifest', '--update')
    assert r.returncode == 0, f'temp manifest --update failed:\n{r.stdout}\n{r.stderr}'
    return tgmk


def make_project(p_dir, tgmk, name='dut'):
    os.makedirs(os.path.join(p_dir, 'netlist'), exist_ok=True)
    os.makedirs(os.path.join(p_dir, 'spice'), exist_ok=True)
    os.makedirs(os.path.join(p_dir, 'source'), exist_ok=True)
    os.makedirs(os.path.join(p_dir, 'sources', 'ev'), exist_ok=True)

    with open(os.path.join(p_dir, 'netlist', 'T.net'), 'w', encoding='utf-8') as f:
        f.write(NET)
    with open(os.path.join(p_dir, 'spice', 'models.lib'), 'w', encoding='utf-8') as f:
        f.write(MODELS)
    with open(os.path.join(p_dir, 'sync_map.tsv'), 'w', encoding='utf-8') as f:
        f.write('# name\texpr\tsource\tstatus\tvalue\n')

    with open(os.path.join(p_dir, 'sources', 'sch.txt'), 'w', encoding='utf-8') as f:
        f.write('test drawing, sheet 1: the circuit of this test, drawn by hand\n')   # Gate `schematic:` (required by --release)
    with open(os.path.join(p_dir, 'sources', 'manifest.tsv'), 'w', encoding='utf-8') as f:
        f.write(
            f'sch\tdrawing\tsources/sch.txt\t2026-12-24\t{gm.sha(os.path.join(p_dir, "sources", "sch.txt"))}\tp.1\ttest drawing\n'
            's_unv\turl\thttps://example.com/d\t2026-12-07\t-\tp.1\tunverified test\n'
        )
    srows = []
    for c_ in ('repo', 'project', 'designer-forum', 'build-thread', 'bench', 'patent', 'datasheet', 'web'):
        if c_ in ('repo', 'project'):
            ev_ = b'$ grep -rn d1 docs\nd1 hit\n'
            tl_ = 'kit-grep' if c_ == 'repo' else 'project_search'
        else:
            bd_ = 'd1 test page text with one quotable verbatim sentence\n'
            bsha = hashlib.sha256(bd_.encode('utf-8')).hexdigest()
            ev_ = (
                f'# source: https://example.com\n# class: {c_}  fetched: 2026-12-07  plan: -\n'
                f'# capture: tool=kit-fetch status=200 via=direct text_bytes={len(bd_)} body_sha={bsha}\n'
                f'# quote: d1 test page text with one quotable verbatim sentence\n# ---\n' + bd_
            ).encode('utf-8')
            tl_ = 'kit-fetch'
            from gmk.sources import _ledger_add; _ledger_add(p_dir, f'S_{c_}', 'd1', hashlib.sha256(bd_.encode('utf-8')).hexdigest())      # as `sources fetch` does
        fp_ = os.path.join(p_dir, 'sources', 'ev', f'{c_}.txt')
        with open(fp_, 'wb') as f:
            f.write(ev_)
        srows.append('\t'.join([
            f'S_{c_}', c_, 'd1', 'OPENED', '2026-12-07',
            f'sources/ev/{c_}.txt', hashlib.sha256(ev_).hexdigest(), 'FOUND', f'tool={tl_}',
        ]))
    with open(os.path.join(p_dir, 'sources', 'search_log.tsv'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(srows) + '\n')

    dec_p = os.path.join(p_dir, 'DECISIONS.md')
    with open(dec_p, 'w', encoding='utf-8') as f:
        f.write(
            '# D1 Test — DECISIONS\n\n'
            '## Gate\n'
            '- board: MAIN\n'
            '- map: sync_map.tsv\n'
            '- lib: spice/models.lib\n'
            '- sources: sources/manifest.tsv\n'
            '- schematic: sch\n'
            f'- dsp: source/{name}_dk.h@MAIN\n'
            '- dsp_src: source/*\n'
            f'- emit: source/{name}_dk.h --in IN --out OUT --board MAIN\n\n'
            '## Đích và cách đo\n'
            '- Tham chiếu: test fixture\n'
            '- Sound brief: test fixture\n\n'
            '## Netlist (nguồn duy nhất)\n'
            '| Tên | File | sha256 (8) | Ngày | Từ |\n|---|---|---|---|---|\n\n'
            '## Block\n'
        )
    rlk = run_gmk(tgmk, p_dir, 'lock', 'netlist/T.net', '--name', 'R1', '--root', '.')
    assert rlk.returncode == 0, f'lock failed:\n{rlk.stdout}\n{rlk.stderr}'
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from s1_ready import s1_ready; s1_ready(p_dir, 'netlist/T.net')
    nsha = gm.sha(os.path.join(p_dir, 'netlist', 'T.net'), 8)

    re_ = run_gmk(
        tgmk, p_dir, 'dk', 'emit', 'netlist/T.net',
        '--board', 'MAIN', '--models', 'spice/models.lib', '--map', 'sync_map.tsv',
        '--gnd', '0V', '--rs', '150', '--load', 'OUT=24k',
        '--in', 'IN', '--out', 'OUT', '--config', 'MAIN=',
        '--name', name, '--outdir', 'source',
    )
    assert re_.returncode == 0, f'dk emit failed:\n{re_.stdout}\n{re_.stderr}'

    stamp = gm.dsp_stamp_line(p_dir)
    assert stamp.startswith('# dsp sha256 '), stamp

    with open(os.path.join(p_dir, 'audit4b_t.txt'), 'w', encoding='utf-8') as f:
        f.write(
            f'# netlist netlist/T.net sha256 {nsha}\n{stamp}\n'
            '=== 4B vs 4A ORACLE (-10 dBu)\n'
            'Null (B-A re A rms)            -90.0 dB  PASS (ngưỡng -60)\n'
            'Gain tuyệt đối B/A             +0.000 dB  PASS\n'
            'H2   -90.0 /   -90.0 dBc  (bỏ qua < -60.0)  BỎ QUA\n'
            'H3   -90.0 /   -90.0 dBc  (bỏ qua < -67.0)  BỎ QUA\n'
            '=> PASS\n'
            '=== 4B vs 4A ORACLE (0 dBu)\n'
            'Null (B-A re A rms)            -90.0 dB  PASS (ngưỡng -60)\n'
            'Gain tuyệt đối B/A             +0.000 dB  PASS\n'
            'H2   -90.0 /   -90.0 dBc  (bỏ qua < -60.0)  BỎ QUA\n'
            'H3   -90.0 /   -90.0 dBc  (bỏ qua < -67.0)  BỎ QUA\n'
            '=> PASS\n'
            '=== 4B vs 4A ORACLE (+10 dBu)\n'
            'Null (B-A re A rms)            -85.0 dB  PASS (ngưỡng -60)\n'
            'Gain tuyệt đối B/A             +0.000 dB  PASS\n'
            'H2   -50.0 /   -50.0 dBc  (bỏ qua < -60.0)  BỎ QUA\n'
            'H3   -90.0 /   -90.0 dBc  (bỏ qua < -67.0)  BỎ QUA\n'
            '=> PASS\n'
        )
    with open(os.path.join(p_dir, 'cpu_t.txt'), 'w', encoding='utf-8') as f:
        f.write(stamp + '\nCPU 120.0 ns/spl PASS\n')
    with open(dec_p, 'a', encoding='utf-8') as f:
        f.write(
            '\n### Block 1 — PASS\n'
            '- 1N4148: UNVERIFIED, `ear` `BỎ QUA`\n'
            'verify_cpp.txt audit4b_t.txt cpu_t.txt\n'
        )
    return nsha, stamp


def main():
    fails = []

    def chk(label, cond, detail=''):
        if cond:
            print(f'PASS {label}')
        else:
            print(f'FAIL {label}: {detail}')
            fails.append(f'{label}: {detail}')

    with tempfile.TemporaryDirectory(prefix='gmk_d1_') as td:
        tgmk = make_temp_kit(td)
        p_dir = os.path.join(td, 'proj')
        nsha, stamp = make_project(p_dir, tgmk, name='dut')
        hdr = os.path.join(p_dir, 'source', 'dut_dk.h')
        hdr_sha8 = gm.sha(hdr, 8)
        vc_path = os.path.join(p_dir, 'verify_cpp.txt')

        # (a) verify-cpp WITHOUT --outdir saved to verify_cpp.txt -> check --release must FAIL
        r_tmp = run_gmk(
            tgmk, p_dir, 'dk', 'verify-cpp', 'netlist/T.net',
            '--board', 'MAIN', '--models', 'spice/models.lib', '--map', 'sync_map.tsv',
            '--gnd', '0V', '--rs', '150', '--load', 'OUT=24k',
            '--in', 'IN', '--out', 'OUT', '--config', 'MAIN=',
            '--fs', '48000', '--os', '2', '--dur', '0.02', '--bench-sec', '0.05',
            '--oracle-spice',
        )
        assert r_tmp.returncode == 0, f'(a) setup verify-cpp without --outdir failed:\n{r_tmp.stdout}\n{r_tmp.stderr}'
        with open(vc_path, 'w', encoding='utf-8') as f:
            f.write(r_tmp.stdout)
        r_ca = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
        chk(
            '(a) verify-cpp without --outdir fails check --release',
            r_ca.returncode != 0 and bool(re.search(r'temp|outdir|gmk_vcpp_|shipped|header', r_ca.stdout, re.I)),
            f'rc={r_ca.returncode}\n{r_ca.stdout}',
        )

        # (a2) legacy report (no # verify-cpp header: line, line 1 references /tmp/gmk_vcpp_, no --outdir)
        with open(vc_path, 'w', encoding='utf-8') as f:
            f.write(
                'gear_dk.h: 1 configs, pot groups [] -> /tmp/gmk_vcpp_deadbeef\n'
                '# cmd: python3 -I ../kit/tools/gmk.py dk verify-cpp netlist/T.net --in IN --out OUT\n'
                f'# netlist netlist/T.net sha256 {nsha}\n'
                '# mode: monolithic\n'
                f'{stamp}\n'
                'compile     : PASS (g++ -std=c++17 -O2 -Wall -Wextra -Werror)\n'
                'MAIN        : null -180.00 dB (PASS <= -120 dB) | dc 0.0e+00 V (PASS <= 1e-4)\n'
                'oracle ngspice: gain +0.000 vs +0.000 dB (diff 0.0000 dB) | max harm diff (> -90 dBc) 0.00 dB, max residual -120.0 dBc (PASS: gain <= 0.1 dB)\n'
            )
        r_ca2 = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
        chk(
            '(a2) legacy verify_cpp with /tmp/gmk_vcpp_ and no --outdir fails check --release',
            r_ca2.returncode != 0 and bool(re.search(r'outdir|gmk_vcpp_|legacy|temp|header', r_ca2.stdout, re.I)),
            f'rc={r_ca2.returncode}\n{r_ca2.stdout}',
        )

        # (b) verify-cpp --outdir with mismatched --rs (header has rs 150, cmd passes --rs 0)
        r_mis = run_gmk(
            tgmk, p_dir, 'dk', 'verify-cpp', 'netlist/T.net',
            '--board', 'MAIN', '--models', 'spice/models.lib', '--map', 'sync_map.tsv',
            '--gnd', '0V', '--rs', '0', '--load', 'OUT=24k',
            '--in', 'IN', '--out', 'OUT', '--config', 'MAIN=',
            '--name', 'dut', '--outdir', 'source',
            '--fs', '48000', '--os', '2', '--dur', '0.02', '--bench-sec', '0.05',
        )
        chk(
            '(b) verify-cpp --outdir rejects mismatched --rs',
            r_mis.returncode != 0 and bool(re.search(r'mismatch|rs', r_mis.stdout + r_mis.stderr, re.I)),
            f'rc={r_mis.returncode}\nSTDOUT:\n{r_mis.stdout}\nSTDERR:\n{r_mis.stderr}',
        )

        # (c) no-overwrite check on an existing shipped header (different kit version + comment)
        with open(hdr, 'r', encoding='utf-8') as f:
            orig_bytes = f.read()
        patched_hdr = re.sub(r'gmk \S+ dk emit', 'gmk 0.16.20 dk emit', orig_bytes, count=1) + '\n// preserve-me\n'
        with open(hdr, 'w', encoding='utf-8') as f:
            f.write(patched_hdr)
        sha_before = raw_sha256(hdr)
        r_no_ow = run_gmk(
            tgmk, p_dir, 'dk', 'verify-cpp', 'netlist/T.net',
            '--board', 'MAIN', '--models', 'spice/models.lib', '--map', 'sync_map.tsv',
            '--gnd', '0V', '--rs', '150', '--load', 'OUT=24k',
            '--in', 'IN', '--out', 'OUT', '--config', 'MAIN=',
            '--name', 'dut', '--outdir', 'source',
            '--fs', '48000', '--os', '2', '--dur', '0.02', '--bench-sec', '0.05',
        )
        sha_after = raw_sha256(hdr)
        chk(
            '(c) verify-cpp --outdir does not overwrite existing shipped header',
            r_no_ow.returncode == 0 and sha_before == sha_after,
            f'rc={r_no_ow.returncode} before={sha_before[:12]} after={sha_after[:12]}\n{r_no_ow.stdout}\n{r_no_ow.stderr}',
        )
        # Restore original header bytes for (d) and (e)
        with open(hdr, 'w', encoding='utf-8') as f:
            f.write(orig_bytes)

        # (e) positive control: matching --rs/--load/--gnd -> rc=0, # verify-cpp header: matches sha8, check --release PASS
        r_ok = run_gmk(
            tgmk, p_dir, 'dk', 'verify-cpp', 'netlist/T.net',
            '--board', 'MAIN', '--models', 'spice/models.lib', '--map', 'sync_map.tsv',
            '--gnd', '0V', '--rs', '150', '--load', 'OUT=24k',
            '--in', 'IN', '--out', 'OUT', '--config', 'MAIN=',
            '--name', 'dut', '--outdir', 'source',
            '--fs', '48000', '--os', '2', '--dur', '0.02', '--bench-sec', '0.05',
            '--oracle-spice',
        )
        hdr_line_m = re.search(r'^#\s*verify-cpp\s+header:\s*(.+)$', r_ok.stdout, re.M)
        has_matching_sha = bool(hdr_line_m and hdr_sha8 in hdr_line_m.group(1) and '(temp)' not in hdr_line_m.group(1))
        with open(vc_path, 'w', encoding='utf-8') as f:
            f.write(r_ok.stdout)
        r_ce = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
        chk(
            '(e) matching verify-cpp --outdir emits header sha8 and check --release PASSes',
            r_ok.returncode == 0 and has_matching_sha and r_ce.returncode == 0,
            f'vc_rc={r_ok.returncode} hdr_line={hdr_line_m.group(0) if hdr_line_m else None!r} expected_sha8={hdr_sha8} '
            f'check_rc={r_ce.returncode}\n{r_ce.stdout}',
        )

        # (d) forged metadata / wrong header sha -> check --release FAILs
        if hdr_line_m:
            wrong8 = '00000000' if hdr_sha8 != '00000000' else 'ffffffff'
            forged = re.sub(
                r'(^#\s*verify-cpp\s+header:.*\bsha256\s+)[0-9a-f]{8,64}',
                r'\g<1>' + wrong8,
                r_ok.stdout,
                count=1,
                flags=re.M | re.I,
            )
            assert forged != r_ok.stdout, 'failed to forge header sha256'
            with open(vc_path, 'w', encoding='utf-8') as f:
                f.write(forged)
            r_cd = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
            chk(
                '(d) forged # verify-cpp header sha256 fails check --release',
                r_cd.returncode != 0 and bool(re.search(r'header|sha256|mismatch', r_cd.stdout, re.I)),
                f'rc={r_cd.returncode}\n{r_cd.stdout}',
            )
        else:
            chk('(d) forged # verify-cpp header sha256 fails check --release', False, 'no # verify-cpp header: line produced in (e)')

        # --- Task 5c adversarial regression tests (H1, H2, M1, M2) ---
        hdr_sha64 = gm.sha(hdr, 64)
        base_vc_tail = (
            f'# netlist netlist/T.net sha256 {nsha}\n'
            '# mode: monolithic\n'
            f'{stamp}\n'
            'compile     : PASS (g++ -std=c++17 -O2 -Wall -Wextra -Werror)\n'
            'MAIN        : null -180.00 dB (PASS <= -120 dB) | dc 0.0e+00 V (PASS <= 1e-4)\n'
            'oracle ngspice: gain +0.000 vs +0.000 dB (diff 0.0000 dB) | max harm diff (> -90 dBc) 0.00 dB, max residual -120.0 dBc (PASS: gain <= 0.1 dB)\n'
        )
        base_vc_cmd = 'python3 -I ../kit/tools/gmk.py dk verify-cpp netlist/T.net --in IN --out OUT'

        # H1-1: forged valid # verify-cpp header: over /tmp/gmk_vcpp_ on line 1 + no --outdir
        with open(vc_path, 'w', encoding='utf-8') as f:
            f.write(
                'dut_dk.h: 1 configs, pot groups [] -> /tmp/gmk_vcpp_deadbeef\n'
                f'# cmd: {base_vc_cmd}\n'
                f'# verify-cpp header: source/dut_dk.h sha256 {hdr_sha8} | rs 150 | load OUT=24k | gnd 0V\n'
                + base_vc_tail
            )
        r_h1_1 = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
        chk(
            '(H1-1) forged header line over /tmp/gmk_vcpp_ + no --outdir fails check --release',
            r_h1_1.returncode != 0 and bool(re.search(r'gmk_vcpp_|outdir|temp', r_h1_1.stdout, re.I)),
            f'rc={r_h1_1.returncode}\n{r_h1_1.stdout}',
        )

        # H1-2: duplicate # verify-cpp header: valid first, (temp) deadbeef second
        with open(vc_path, 'w', encoding='utf-8') as f:
            f.write(
                f'# cmd: {base_vc_cmd} --outdir source --name dut\n'
                f'# verify-cpp header: source/dut_dk.h sha256 {hdr_sha8} | rs 150 | load OUT=24k | gnd 0V\n'
                '# verify-cpp header: /tmp/gmk_vcpp_evil/dut_dk.h (temp) sha256 deadbeef | rs 150 | load OUT=24k | gnd 0V\n'
                + base_vc_tail
            )
        r_h1_2 = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
        chk(
            '(H1-2) duplicate header line (valid + temp/deadbeef) fails check --release',
            r_h1_2.returncode != 0 and bool(re.search(r'temp|mismatch|gmk_vcpp_|header', r_h1_2.stdout, re.I)),
            f'rc={r_h1_2.returncode}\n{r_h1_2.stdout}',
        )

        # H1-3: # verify-cpp header: inside markdown fence with no --outdir
        with open(vc_path, 'w', encoding='utf-8') as f:
            f.write(
                '```\n'
                f'# verify-cpp header: source/dut_dk.h sha256 {hdr_sha8} | rs 150 | load OUT=24k | gnd 0V\n'
                '```\n'
                f'# cmd: {base_vc_cmd}\n'
                + base_vc_tail
            )
        r_h1_3 = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
        chk(
            '(H1-3) fenced # verify-cpp header: with no --outdir fails check --release',
            r_h1_3.returncode != 0 and bool(re.search(r'outdir|header|legacy|missing', r_h1_3.stdout, re.I)),
            f'rc={r_h1_3.returncode}\n{r_h1_3.stdout}',
        )

        # H1-4: uppercase (TEMP) marker with matching sha8
        with open(vc_path, 'w', encoding='utf-8') as f:
            f.write(
                f'# cmd: {base_vc_cmd} --outdir source --name dut\n'
                f'# verify-cpp header: source/dut_dk.h (TEMP) sha256 {hdr_sha8} | rs 150 | load OUT=24k | gnd 0V\n'
                + base_vc_tail
            )
        r_h1_4 = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
        chk(
            '(H1-4) uppercase (TEMP) header marker fails check --release',
            r_h1_4.returncode != 0 and bool(re.search(r'temp|temporary', r_h1_4.stdout, re.I)),
            f'rc={r_h1_4.returncode}\n{r_h1_4.stdout}',
        )

        # H2-1: legacy report + --outdir /tmp/evil
        with open(vc_path, 'w', encoding='utf-8') as f:
            f.write(
                f'# cmd: {base_vc_cmd} --outdir /tmp/evil --name dut\n'
                + base_vc_tail
            )
        r_h2_1 = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
        chk(
            '(H2-1) legacy report with --outdir /tmp/evil fails check --release',
            r_h2_1.returncode != 0 and bool(re.search(r'outdir|/tmp|absolute|outside', r_h2_1.stdout, re.I)),
            f'rc={r_h2_1.returncode}\n{r_h2_1.stdout}',
        )

        # H2-2: legacy report + --note "forgot --outdir x"
        with open(vc_path, 'w', encoding='utf-8') as f:
            f.write(
                f'# cmd: {base_vc_cmd} --note "forgot --outdir x"\n'
                + base_vc_tail
            )
        r_h2_2 = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
        chk(
            '(H2-2) legacy report with quoted --outdir inside --note fails check --release',
            r_h2_2.returncode != 0 and bool(re.search(r'outdir', r_h2_2.stdout, re.I)),
            f'rc={r_h2_2.returncode}\n{r_h2_2.stdout}',
        )

        # H2-3: legacy report + duplicate # cmd: (first valid, second without --outdir)
        with open(vc_path, 'w', encoding='utf-8') as f:
            f.write(
                f'# cmd: {base_vc_cmd} --outdir source --name dut\n'
                f'# cmd: {base_vc_cmd} --name dut\n'
                + base_vc_tail
            )
        r_h2_3 = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
        chk(
            '(H2-3) legacy report with duplicate # cmd: (second lacks --outdir) fails check --release',
            r_h2_3.returncode != 0 and bool(re.search(r'outdir', r_h2_3.stdout, re.I)),
            f'rc={r_h2_3.returncode}\n{r_h2_3.stdout}',
        )

        # H2-4: legacy report with /tmp/gmk_vcpp_ on line 4+ (past line 3) + --outdir source
        with open(vc_path, 'w', encoding='utf-8') as f:
            f.write(
                f'# netlist netlist/T.net sha256 {nsha}\n'
                '# mode: monolithic\n'
                f'{stamp}\n'
                f'# cmd: {base_vc_cmd} --outdir source --name dut\n'
                'dut_dk.h: 1 configs, pot groups [] -> /tmp/gmk_vcpp_later\n'
                'compile     : PASS (g++ -std=c++17 -O2 -Wall -Wextra -Werror)\n'
                'MAIN        : null -180.00 dB (PASS <= -120 dB) | dc 0.0e+00 V (PASS <= 1e-4)\n'
                'oracle ngspice: gain +0.000 vs +0.000 dB (diff 0.0000 dB) | max harm diff (> -90 dBc) 0.00 dB, max residual -120.0 dBc (PASS: gain <= 0.1 dB)\n'
            )
        r_h2_4 = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
        chk(
            '(H2-4) legacy report with /tmp/gmk_vcpp_ on line 5 fails check --release',
            r_h2_4.returncode != 0 and bool(re.search(r'gmk_vcpp_|temp', r_h2_4.stdout, re.I)),
            f'rc={r_h2_4.returncode}\n{r_h2_4.stdout}',
        )

        # H2-5: legacy report with --outdir ../outside (escapes root)
        with open(vc_path, 'w', encoding='utf-8') as f:
            f.write(
                f'# cmd: {base_vc_cmd} --outdir ../outside --name dut\n'
                + base_vc_tail
            )
        r_h2_5 = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
        chk(
            '(H2-5) legacy report with --outdir ../outside fails check --release',
            r_h2_5.returncode != 0 and bool(re.search(r'outdir|escape|outside', r_h2_5.stdout, re.I)),
            f'rc={r_h2_5.returncode}\n{r_h2_5.stdout}',
        )

        # M1-1: wrong filename source/wrong_dk.h with matching sha8 (single shipped header)
        with open(vc_path, 'w', encoding='utf-8') as f:
            f.write(
                f'# cmd: {base_vc_cmd} --outdir source --name dut\n'
                f'# verify-cpp header: source/wrong_dk.h sha256 {hdr_sha8} | rs 150 | load OUT=24k | gnd 0V\n'
                + base_vc_tail
            )
        r_m1_1 = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
        chk(
            '(M1-1) wrong filename source/wrong_dk.h with matching sha8 fails check --release',
            r_m1_1.returncode != 0 and bool(re.search(r'wrong_dk\.h|does not match|mismatch|header', r_m1_1.stdout, re.I)),
            f'rc={r_m1_1.returncode}\n{r_m1_1.stdout}',
        )

        # M1-2: unit test with 2 shipped headers; report cites c_dk.h with b_dk.h's sha64
        from gmk.gate.validators import _validate_verify_cpp
        sha_a = 'a' * 64
        sha_b = 'b' * 64
        m1_body = (
            f'# cmd: {base_vc_cmd} --outdir source --name c\n'
            f'# verify-cpp header: source/c_dk.h sha256 {sha_b[:8]} | rs 150 | load OUT=24k | gnd 0V\n'
            + base_vc_tail
        )
        m1_errs = _validate_verify_cpp(
            m1_body, 'verify_cpp.txt', is_partitioned=False, accepted=False,
            shipped_dk_headers=[('source/a_dk.h', sha_a), ('source/b_dk.h', sha_b)],
            root=p_dir,
        ) if 'root' in _validate_verify_cpp.__code__.co_varnames else _validate_verify_cpp(
            m1_body, 'verify_cpp.txt', is_partitioned=False, accepted=False,
            shipped_dk_headers=[('source/a_dk.h', sha_a), ('source/b_dk.h', sha_b)],
        )
        chk(
            '(M1-2) 2 shipped headers (a_dk.h, b_dk.h): citing c_dk.h with b_dk.h sha8 fails',
            bool(m1_errs) and any(re.search(r'c_dk\.h|does not match|mismatch|header', e, re.I) for e in m1_errs),
            f'errs={m1_errs!r}',
        )

        # M2-1: bogus trailing hex <sha8>deadbeef
        with open(vc_path, 'w', encoding='utf-8') as f:
            f.write(
                f'# cmd: {base_vc_cmd} --outdir source --name dut\n'
                f'# verify-cpp header: source/dut_dk.h sha256 {hdr_sha8}deadbeef | rs 150 | load OUT=24k | gnd 0V\n'
                + base_vc_tail
            )
        r_m2_1 = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
        chk(
            '(M2-1) sha256 <sha8>deadbeef fails check --release',
            r_m2_1.returncode != 0 and bool(re.search(r'sha256|mismatch|deadbeef', r_m2_1.stdout, re.I)),
            f'rc={r_m2_1.returncode}\n{r_m2_1.stdout}',
        )

        # M2-2: positive control with full 64-char sha256 passes
        with open(vc_path, 'w', encoding='utf-8') as f:
            f.write(
                f'# cmd: {base_vc_cmd} --outdir source --name dut\n'
                f'# verify-cpp header: source/dut_dk.h sha256 {hdr_sha64} | rs 150 | load OUT=24k | gnd 0V\n'
                + base_vc_tail
            )
        r_m2_2 = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
        chk(
            '(M2-2) positive control full 64-char sha256 passes check --release',
            r_m2_2.returncode == 0,
            f'rc={r_m2_2.returncode}\n{r_m2_2.stdout}',
        )

        # --- Task 6a: freeze.py defense-in-depth D1 validation ---
        import ast
        import contextlib
        import io
        from unittest import mock

        freeze_path = os.path.join(os.path.dirname(GMK), 'gmk', 'freeze.py')
        with open(freeze_path, encoding='utf-8') as f:
            freeze_tree = ast.parse(f.read(), filename=freeze_path)
        vc_calls = [
            node for node in ast.walk(freeze_tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == '_validate_verify_cpp'
        ]
        vc_kw_ok = bool(vc_calls) and all(
            {'shipped_dk_headers', 'root'}.issubset({kw.arg for kw in call.keywords})
            for call in vc_calls
        )
        chk(
            '(6a-1) freeze.py _validate_verify_cpp call passes shipped_dk_headers and root',
            vc_kw_ok,
            f'calls={len(vc_calls)} kwargs={[sorted(kw.arg for kw in c.keywords if kw.arg) for c in vc_calls]!r}',
        )

        # (6a-2) behavioral: fresh verify-cpp output with (temp) header must be rejected by freeze.py
        from gmk import freeze as gmk_freeze
        with open(vc_path, 'w', encoding='utf-8') as f:
            f.write(r_ok.stdout)
        temp_fresh = re.sub(
            r'^#\s*verify-cpp\s+header:.*$',
            '# verify-cpp header: dut_dk.h (temp) sha256 deadbeef | rs 150 | load OUT=24k | gnd 0V',
            r_ok.stdout,
            count=1,
            flags=re.M,
        )
        assert temp_fresh != r_ok.stdout, 'failed to synthesize (temp) fresh output'
        buf = io.StringIO()
        freeze_rc = 0
        with mock.patch.object(gmk_freeze, 'GMK', tgmk), \
             mock.patch.object(gmk_freeze, '_run_gmk_cmd', return_value=(temp_fresh, None)), \
             contextlib.redirect_stdout(buf):
            try:
                gmk_freeze.cmd_freeze(['--root', p_dir])
            except SystemExit as ex:
                freeze_rc = ex.code if isinstance(ex.code, int) else 1
        freeze_out = buf.getvalue()
        vc_line = next((l for l in freeze_out.splitlines() if l.startswith('verify_cpp.txt')), '')
        chk(
            '(6a-2) freeze.py rejects (temp) fresh verify-cpp output for generated DK project',
            freeze_rc != 0 and 'FAIL' in vc_line and bool(re.search(r'\(temp\)|temporary header', vc_line + '\n' + freeze_out, re.I)),
            f'rc={freeze_rc} vc_line={vc_line!r}\n{freeze_out}',
        )

        # (f) handwritten_ref control (hand-written DSP, no dk emit header) stays rc=0 PASS
        if os.path.isdir(HANDWRITTEN_REF):
            r_ts = run_gmk(tgmk, HANDWRITTEN_REF, 'check', '--root', HANDWRITTEN_REF, '--release')
            chk(
                '(f) handwritten_ref hand-written DSP control stays rc=0 PASS',
                r_ts.returncode == 0,
                f'rc={r_ts.returncode}\n{r_ts.stdout}',
            )
        else:
            chk('(f) handwritten_ref directory exists', False, f'missing: {HANDWRITTEN_REF}')

    if fails:
        print(f'FAIL ({len(fails)}):')
        for f in fails:
            print(' -', f)
        sys.exit(1)
    print('ALL D1 VERIFY-CPP SHIPPED HEADER TESTS PASSED')


if __name__ == '__main__':
    main()
