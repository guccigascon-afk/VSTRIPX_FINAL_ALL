#!/usr/bin/env python3
"""D5 (Medium): `audit-4b` `--product` `/tmp` / outside-Project containment gate.

Tests:
  (a)  # cmd: ... --product /tmp/nonexistent/prod.wav -> check --release FAILs.
  (a2) # cmd: ... --product=/tmp/nonexistent/prod.wav -> check --release FAILs.
  (b)  # cmd: ... --product ../outside.wav -> check --release FAILs.
  (c)  # cmd: ... --product evidence/../../tmp/evil.wav -> check --release FAILs.
  (c2) # cmd: ... --product evidence/link_to_tmp.wav (symlink escaping root) -> check --release FAILs.
  (d)  # cmd: ... --product evidence/missing.wav -> check --release FAILs.
  (e)  Positive control: # cmd: ... --product evidence/prod1.wav,evidence/prod2.wav,evidence/prod3.wav
       (existing files inside root) -> check --release PASSes (rc=0).
  (e2) Quoted relative path with spaces inside root -> check --release PASSes (rc=0).
  (f)  the freeze re-run names a missing --product wav.
  (g)  handwritten_ref control (fixtures/handwritten_ref, uses --dsp, no --product) -> stays rc=0 PASS.
  (h)  Windows-style absolute paths (C:\\temp\\prod.wav and C:/temp/prod.wav) -> check --release FAILs.
  (i)  freeze._run_gmk_cmd refuses --product /tmp/<existing>.wav before executing audit-4b.
  (j)  the freeze re-run of an ACCEPTed negative control that exits rc=1 WITH full measurement stdout (=> SỬA) matches; without ACCEPT it is refused.

Usage: python3 -I gearmodkit/kit/tests/test_d5_audit4b_product_path.py gearmodkit/kit/tools/gmk.py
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
from gmk.freeze import TOL, _rows, _run_gmk_cmd, compare

MODELS = (
    "* gmk: UNVERIFIED src=s_unv\n"
    ".model 1N4148 D(IS=2.52e-9 N=1.752 RS=0.568)\n"
)
NET = (
    ".section MAIN 1\n"
    "R0 R 10k 1=IN 2=0V\n"
    "R1 R 10k 1=IN 2=N1\n"
    "D1 D 1N4148 A=N1 K=0V\n"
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
        timeout=180,
    )


def make_temp_kit(td):
    """Copy KIT into td/kit and refresh MANIFEST *only* in the temp copy."""
    tkit = os.path.join(td, 'kit')
    shutil.copytree(KIT, tkit, ignore=shutil.ignore_patterns('__pycache__', '.pytest_cache'))
    tgmk = os.path.join(tkit, 'tools', 'gmk.py')
    r = run_gmk(tgmk, td, 'manifest', '--update')
    assert r.returncode == 0, f'temp manifest --update failed:\n{r.stdout}\n{r.stderr}'
    return tgmk


def write_audit4b(path, nsha, stamp, cmd_line):
    with open(path, 'w', encoding='utf-8') as _f:
        _f.write(
            f'# cmd: {cmd_line}\n'
            f'# netlist netlist/T.net sha256 {nsha}\n'
            f'{stamp}\n'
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


def make_project(p_dir, tgmk):
    for sub in ('netlist', 'spice', 'source', 'evidence', 'sources/ev'):
        os.makedirs(os.path.join(p_dir, sub), exist_ok=True)

    with open(os.path.join(p_dir, 'netlist', 'T.net'), 'w', encoding='utf-8') as _f:
        _f.write(NET)
    with open(os.path.join(p_dir, 'spice', 'models.lib'), 'w', encoding='utf-8') as _f:
        _f.write(MODELS)
    with open(os.path.join(p_dir, 'sync_map.tsv'), 'w', encoding='utf-8') as _f:
        _f.write('# name\texpr\tsource\tstatus\tvalue\n')
    with open(os.path.join(p_dir, 'source', 'dut.h'), 'w', encoding='utf-8') as _f:
        _f.write(
            '// minimal hand-written DSP header for D5 test (board MAIN)\n'
            'constexpr double R0 = 10000.0;\n'
        )
    for fn in ('prod1.wav', 'prod2.wav', 'prod3.wav', 'my prod.wav'):
        with open(os.path.join(p_dir, 'evidence', fn), 'wb') as _f:
            _f.write(b'RIFF\x24\x00\x00\x00WAVE')

    with open(os.path.join(p_dir, 'sources', 'sch.txt'), 'w', encoding='utf-8') as _f:
        _f.write('test drawing, sheet 1: the circuit of this test, drawn by hand\n')   # Gate `schematic:` (required by --release)
    with open(os.path.join(p_dir, 'sources', 'manifest.tsv'), 'w', encoding='utf-8') as _f:
        _f.write(
            f'sch\tdrawing\tsources/sch.txt\t2026-12-24\t{gm.sha(os.path.join(p_dir, "sources", "sch.txt"))}\tp.1\ttest drawing\n'
            's_unv\turl\thttps://example.com/d\t2026-12-07\t-\tp.1\tunverified test\n'
        )
    srows = []
    for c_ in ('repo', 'project', 'designer-forum', 'build-thread', 'bench', 'patent', 'datasheet', 'web'):
        if c_ in ('repo', 'project'):
            ev_ = b'$ grep -rn d5 docs\nd5 hit\n'
            tl_ = 'kit-grep' if c_ == 'repo' else 'project_search'
        else:
            bd_ = 'd5 test page text with one quotable verbatim sentence\n'
            bsha = hashlib.sha256(bd_.encode('utf-8')).hexdigest()
            ev_ = (
                f'# source: https://example.com\n# class: {c_}  fetched: 2026-12-07  plan: -\n'
                f'# capture: tool=kit-fetch status=200 via=direct text_bytes={len(bd_)} body_sha={bsha}\n'
                f'# quote: d5 test page text with one quotable verbatim sentence\n# ---\n' + bd_
            ).encode('utf-8')
            tl_ = 'kit-fetch'
            from gmk.sources import _ledger_add; _ledger_add(p_dir, f'S_{c_}', 'd5', hashlib.sha256(bd_.encode('utf-8')).hexdigest())      # as `sources fetch` does
        fp_ = os.path.join(p_dir, 'sources', 'ev', f'{c_}.txt')
        with open(fp_, 'wb') as _f:
            _f.write(ev_)
        srows.append('\t'.join([
            f'S_{c_}', c_, 'd5', 'OPENED', '2026-12-07',
            f'sources/ev/{c_}.txt', hashlib.sha256(ev_).hexdigest(), 'FOUND', f'tool={tl_}',
        ]))
    with open(os.path.join(p_dir, 'sources', 'search_log.tsv'), 'w', encoding='utf-8') as _f:
        _f.write('\n'.join(srows) + '\n')

    dec_p = os.path.join(p_dir, 'DECISIONS.md')
    with open(dec_p, 'w', encoding='utf-8') as _f:
        _f.write(
            '# D5 Test — DECISIONS\n\n'
            '## Gate\n'
            '- board: MAIN\n'
            '- map: sync_map.tsv\n'
            '- lib: spice/models.lib\n'
            '- sources: sources/manifest.tsv\n'
            '- schematic: sch\n'
            '- dsp: source/dut.h@MAIN\n'
            '- dsp_src: source/*\n\n'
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
    stamp = gm.dsp_stamp_line(p_dir)

    with open(os.path.join(p_dir, 'verify_cpp_t.txt'), 'w', encoding='utf-8') as _f:
        _f.write(
            f'# netlist netlist/T.net sha256 {nsha}\n'
            f'{stamp}\n'
            'compile : PASS (g++ -std=c++17 -O2 -Wall -Wextra -Werror)\n'
            'MAIN : null -180.00 dB (PASS <= -120 dB) | dc 0.0e+00 V (PASS <= 1e-4)\n'
            'oracle ngspice: gain +0.000 vs +0.000 dB (diff 0.0000 dB) | max harm diff (> -90 dBc) 0.00 dB, max residual -120.0 dBc (PASS: gain <= 0.1 dB)\n'
        )
    with open(os.path.join(p_dir, 'cpu_t.txt'), 'w', encoding='utf-8') as _f:
        _f.write(stamp + '\nCPU 120.0 ns/spl PASS\n')
    with open(dec_p, 'a', encoding='utf-8') as f:
        f.write(
            '\n### Block 1 — PASS\n'
            '- 1N4148: UNVERIFIED, `ear` `BỎ QUA`\n'
            'verify_cpp_t.txt audit4b_t.txt cpu_t.txt\n'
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

    with tempfile.TemporaryDirectory(prefix='gmk_d5_') as td:
        tgmk = make_temp_kit(td)
        p_dir = os.path.join(td, 'proj')
        nsha, stamp = make_project(p_dir, tgmk)
        a4b_p = os.path.join(p_dir, 'audit4b_t.txt')
        base_cmd = 'python3 -I ../kit/tools/gmk.py audit-4b netlist/T.net --models spice/models.lib --map sync_map.tsv --gnd 0V --in IN --out OUT'

        # Create real outside WAV files for symlink and freeze tests
        outside_wav = os.path.join(td, 'outside.wav')
        with open(outside_wav, 'wb') as _f:
            _f.write(b'RIFF\x24\x00\x00\x00WAVE')
        tmp_wav_fd, tmp_wav = tempfile.mkstemp(prefix='gmk_d5_tmp_', suffix='.wav', dir='/tmp')
        try:
            os.write(tmp_wav_fd, b'RIFF\x24\x00\x00\x00WAVE')
        finally:
            os.close(tmp_wav_fd)

        try:
            link_path = os.path.join(p_dir, 'evidence', 'link_to_tmp.wav')
            try:
                os.symlink(tmp_wav, link_path)
                has_symlink = True
            except OSError:
                has_symlink = False

            # (e) Positive control: comma-separated list of existing files inside root
            write_audit4b(a4b_p, nsha, stamp, f'{base_cmd} --product evidence/prod1.wav,evidence/prod2.wav,evidence/prod3.wav --levels -10,0,10')
            r_e = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
            chk('(e) positive control comma-separated existing relative --product passes check --release',
                r_e.returncode == 0, f'rc={r_e.returncode}\n{r_e.stdout}')

            # (e2) Positive control: quoted relative path with spaces inside root
            write_audit4b(a4b_p, nsha, stamp, f"{base_cmd} --product 'evidence/my prod.wav' --levels 0")
            r_e2 = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
            chk('(e2) positive control quoted path with spaces inside root passes check --release',
                r_e2.returncode == 0, f'rc={r_e2.returncode}\n{r_e2.stdout}')

            # (a) --product /tmp/nonexistent/prod.wav
            write_audit4b(a4b_p, nsha, stamp, f'{base_cmd} --product /tmp/nonexistent/prod.wav --levels 0')
            r_a = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
            chk('(a) --product /tmp/nonexistent/prod.wav fails check --release',
                r_a.returncode != 0 and bool(re.search(r'--product', r_a.stdout)) and bool(re.search(r'/tmp|absolute|outside', r_a.stdout, re.I)),
                f'rc={r_a.returncode}\n{r_a.stdout}')

            # (a2) --product=/tmp/nonexistent/prod.wav
            write_audit4b(a4b_p, nsha, stamp, f'{base_cmd} --product=/tmp/nonexistent/prod.wav --levels 0')
            r_a2 = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
            chk('(a2) --product=/tmp/nonexistent/prod.wav fails check --release',
                r_a2.returncode != 0 and bool(re.search(r'--product', r_a2.stdout)) and bool(re.search(r'/tmp|absolute|outside', r_a2.stdout, re.I)),
                f'rc={r_a2.returncode}\n{r_a2.stdout}')

            # (b) --product ../outside.wav
            write_audit4b(a4b_p, nsha, stamp, f'{base_cmd} --product ../outside.wav --levels 0')
            r_b = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
            chk('(b) --product ../outside.wav fails check --release',
                r_b.returncode != 0 and bool(re.search(r'--product', r_b.stdout)) and bool(re.search(r'outside|escape', r_b.stdout, re.I)),
                f'rc={r_b.returncode}\n{r_b.stdout}')

            # (c) --product evidence/../../tmp/evil.wav
            write_audit4b(a4b_p, nsha, stamp, f'{base_cmd} --product evidence/../../tmp/evil.wav --levels 0')
            r_c = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
            chk('(c) --product evidence/../../tmp/evil.wav fails check --release',
                r_c.returncode != 0 and bool(re.search(r'--product', r_c.stdout)) and bool(re.search(r'outside|escape', r_c.stdout, re.I)),
                f'rc={r_c.returncode}\n{r_c.stdout}')

            # (c2) symlink escaping root to /tmp
            if has_symlink:
                write_audit4b(a4b_p, nsha, stamp, f'{base_cmd} --product evidence/link_to_tmp.wav --levels 0')
                r_c2 = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
                chk('(c2) --product symlink escaping root to /tmp fails check --release',
                    r_c2.returncode != 0 and bool(re.search(r'--product', r_c2.stdout)) and bool(re.search(r'outside|escape', r_c2.stdout, re.I)),
                    f'rc={r_c2.returncode}\n{r_c2.stdout}')

            # (d) --product evidence/missing.wav
            write_audit4b(a4b_p, nsha, stamp, f'{base_cmd} --product evidence/missing.wav --levels 0')
            r_d = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
            chk('(d) --product evidence/missing.wav fails check --release',
                r_d.returncode != 0 and bool(re.search(r'--product', r_d.stdout)) and bool(re.search(r'missing|not a regular file', r_d.stdout, re.I)),
                f'rc={r_d.returncode}\n{r_d.stdout}')

            # (h) Windows-style absolute paths
            for lbl, wpath in (
                ('(h1) Windows backslash path C:\\temp\\prod.wav', r'C:\temp\prod.wav'),
                ('(h2) Windows slash path C:/temp/prod.wav', 'C:/temp/prod.wav'),
            ):
                write_audit4b(a4b_p, nsha, stamp, f'{base_cmd} --product {wpath} --levels 0')
                r_h = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
                chk(f'{lbl} fails check --release',
                    r_h.returncode != 0 and bool(re.search(r'--product', r_h.stdout)) and bool(re.search(r'windows|absolute|outside', r_h.stdout, re.I)),
                    f'rc={r_h.returncode}\n{r_h.stdout}')

            # (M4) Windows backslash traversal paths must report escape/traversal, not missing
            for lbl, wpath in (
                ('(M4-1) unquoted evidence\\..\\..\\tmp\\evil.wav', r'evidence\..\..\tmp\evil.wav'),
                ('(M4-2) double-quoted "evidence\\..\\..\\tmp\\evil.wav"', r'"evidence\..\..\tmp\evil.wav"'),
                ('(M4-3) single-quoted \'evidence\\..\\..\\tmp\\evil.wav\'', r"'evidence\..\..\tmp\evil.wav'"),
            ):
                write_audit4b(a4b_p, nsha, stamp, f'{base_cmd} --product {wpath} --levels 0')
                r_m4 = run_gmk(tgmk, p_dir, 'check', '--root', '.', '--release')
                chk(f'{lbl} fails with explicit escape/outside message',
                    r_m4.returncode != 0 and bool(re.search(r'--product', r_m4.stdout)) and bool(re.search(r'escape|traversal|outside Project', r_m4.stdout, re.I)) and 'missing (not a regular file' not in r_m4.stdout,
                    f'rc={r_m4.returncode}\n{r_m4.stdout}')

            # (f) the freeze re-run names the cause when --product points to a missing wav
            out_f, err_f = _run_gmk_cmd(f'{base_cmd} --product evidence/missing.wav --levels 0', p_dir, 60.0)
            chk('(f) freeze re-run names the missing --product wav', out_f is None and 'missing.wav' in (err_f or ''), f'out={out_f!r} err={err_f!r}')

            # (i) freeze._run_gmk_cmd refuses --product /tmp/<existing>.wav before executing audit-4b
            out_i, err_i = _run_gmk_cmd(f'{base_cmd} --product {tmp_wav} --levels 0', p_dir, 60.0)
            chk('(i) freeze._run_gmk_cmd refuses existing /tmp WAV before execution',
                out_i is None and err_i is not None and '--product' in err_i and bool(re.search(r'/tmp|absolute|outside', err_i, re.I)),
                f'out={out_i!r} err={err_i!r}')

            # (j) freeze re-run of a legitimate negative control that exits rc=1 WITH measurement stdout (=> SỬA)
            import math as _math, struct as _struct, wave as _wave
            neg_wav = os.path.join(p_dir, 'evidence', 'neg_prod.wav')
            fs_j, n_j = 48000, 2400
            with _wave.open(neg_wav, 'wb') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(fs_j)
                frames = [int(round(0.05 * 32767 * _math.sin(2.0 * _math.pi * 1000.0 * k / fs_j))) for k in range(n_j)]
                wf.writeframes(_struct.pack('<' + 'h' * n_j, *frames))
            r_j_gen = run_gmk(
                tgmk, p_dir, 'audit-4b', 'netlist/T.net',
                '--models', 'spice/models.lib', '--map', 'sync_map.tsv',
                '--gnd', '0V', '--in', 'IN', '--out', 'OUT',
                '--product', 'evidence/neg_prod.wav', '--levels', '0', '--f', '1000', '--band', '0',
            )
            assert r_j_gen.returncode == 1 and '=> SỬA' in r_j_gen.stdout, (
                f'(j) setup audit-4b negative control expected rc=1 with => SỬA, got rc={r_j_gen.returncode}\n'
                f'STDOUT:\n{r_j_gen.stdout}\nSTDERR:\n{r_j_gen.stderr}'
            )
            out_j, err_j = _run_gmk_cmd(f'{base_cmd} --product evidence/neg_prod.wav --levels 0 --f 1000 --band 0', p_dir, 60.0, accepted=True)
            drift_j = compare(_rows(r_j_gen.stdout), _rows(out_j or ''), TOL)[0]
            chk('(j) freeze re-run of an ACCEPTed negative control (rc=1 with => SỬA stdout) matches', err_j is None and not drift_j, f'err={err_j!r} drift={drift_j}')
            chk('(j) the same evidence without ACCEPT is refused', _run_gmk_cmd(f'{base_cmd} --product evidence/neg_prod.wav --levels 0 --f 1000 --band 0', p_dir, 60.0)[0] is None)
        finally:
            if os.path.exists(tmp_wav):
                os.unlink(tmp_wav)

        # (g) handwritten_ref control (uses --dsp, no --product) stays rc=0 PASS
        if os.path.isdir(HANDWRITTEN_REF):
            r_ts = run_gmk(tgmk, HANDWRITTEN_REF, 'check', '--root', HANDWRITTEN_REF, '--release')
            chk('(g) handwritten_ref control (--dsp, no --product) stays rc=0 PASS',
                r_ts.returncode == 0, f'rc={r_ts.returncode}\n{r_ts.stdout}')
        else:
            chk('(g) handwritten_ref directory exists', False, f'missing: {HANDWRITTEN_REF}')

    if fails:
        print(f'FAIL ({len(fails)}):')
        for f in fails:
            print(' -', f)
        sys.exit(1)
    print('ALL D5 AUDIT-4B PRODUCT PATH TESTS PASSED')


if __name__ == '__main__':
    main()
