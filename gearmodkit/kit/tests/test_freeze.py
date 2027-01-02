"""0.16.22 R1: test `gmk freeze` (positive FROZEN + 4 negative controls: missing # cmd, forged null, forged CPU 10x, flag injection).
cited_reruns(): anchor and curve-check evidence is measured again too (audit attacks Y7, Y8), on a copy of fixtures/handwritten_ref."""
import contextlib, hashlib, io, math, os, re, shutil, subprocess, sys, tempfile, unittest

GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'gmk.py'))
KIT = os.path.dirname(os.path.dirname(GMK))
ROOT_GMK = os.path.dirname(KIT)
BS = os.path.join(ROOT_GMK, 'fixtures', 'bridge_suite')


def run_gmk(cwd, *args):
    return subprocess.run(
        [sys.executable, '-X', 'utf8', '-I', GMK, *args],
        cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=1200,
    )


def _read_text(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def _write_text(path, text):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


def _write_bytes(path, data):
    with open(path, 'wb') as f:
        f.write(data)


def cited_reruns():
    """-> [failure]. check, anchor and curve-check really run; the slow re-runs (audit-4b, verify-cpp, cpu) give back their stored text, they are tested in main()."""
    if not (shutil.which('ngspice') or shutil.which('ngspice_con')): print('NOT RUN: anchor / curve-check re-runs (no ngspice)'); return []
    sys.path.insert(0, os.path.dirname(GMK))
    from gmk import freeze
    from gmk.core import card_sha, dsp_stamp_line, sha
    fails = []; td = tempfile.mkdtemp(prefix='gmk_frz_cite_'); P = os.path.join(td, 'ref')
    rd = lambda f: _read_text(os.path.join(P, f))
    def wr(f, t):
        os.makedirs(os.path.dirname(os.path.join(P, f)), exist_ok=True); _write_text(os.path.join(P, f), t)
    def frz():
        real, buf, code = subprocess.run, io.StringIO(), None; stored = {w: rd(f) for w, f in (('drive=-1.583625', 'tests/audit4b_ref_p05.txt'), ('audit-4b', 'tests/audit4b_ref.txt'), ('verify-cpp', 'tests/verify_cpp_ref.txt'))}; cpu = freeze._rerun_cpu      # the --params of the second pot position
        def run(cmd, **k): return next((subprocess.CompletedProcess(cmd, 0, t, '') for w, t in stored.items() if w in cmd), None) or real(cmd, **k)
        freeze.subprocess.run = run; freeze._rerun_cpu = lambda *a, **_k: (rd('tests/cpu_ref.txt'), None)
        try:
            with contextlib.redirect_stdout(buf): freeze.cmd_freeze(['--root', P])
        except SystemExit as e: code = e.code
        finally: freeze.subprocess.run = real; freeze._rerun_cpu = cpu
        return code, buf.getvalue()
    def case(label, want_rc, *want):
        before = {f: rd(f) for f in ('tests/anchor_ref.txt', CURVE) if os.path.isfile(os.path.join(P, f))}; rc, o = frz()
        ok = rc == want_rc and all(w in o for w in want) and 'does not pass' not in o and before == {f: rd(f) for f in before}
        print(f'{"PASS" if ok else "FAIL"} cited: {label}');
        if not ok: fails.append(f'{label}: rc {rc} (want {want_rc}), want {want}:\n{o}')
    CURVE = 'evidence/curve_1N4148.txt'; A = 'tests/anchor_ref.txt'
    try:
        shutil.copytree(os.path.join(ROOT_GMK, 'fixtures', 'handwritten_ref'), P); a0, t0 = rd(A), rd('targets.tsv')
        case('control: a real anchor file', 0, 'anchor_ref.txt', '=> FROZEN\n')
        # Y7: the target is 14.4 dB off the circuit, the measured number typed to fit it
        wr('targets.tsv', t0.replace('-17.385', '-3.000')); h = sha(os.path.join(P, 'targets.tsv'), 8)
        wr(A, re.sub(r'(targets targets\.tsv sha256 )\w+', r'\g<1>' + h, a0).replace('meas=-17.38 target=-17.39', 'meas=-3 target=-3')); case('Y7 anchor numbers typed to fit a wrong target', 1, 'FAIL anchor_ref.txt', '=> NOT FROZEN'); wr('targets.tsv', t0)
        wr(A, a0.replace('meas=-17.38 target', 'meas=-17.10 target', 1)); case('a typed anchor number that would still pass', 1, 'anchor_ref.txt: DRIFT', 'run its `# cmd` again')
        wr(A, ''.join(l + '\n' for l in a0.splitlines() if not l.startswith('# cmd'))); case('anchor file without `# cmd`: says how to make it', 1, 'gmk.py anchor netlist/REF.net --targets targets.tsv', '--save tests/anchor_ref.txt')
        wr(A, a0.replace('gmk.py anchor netlist', 'gmk.py doctor netlist')); case('anchor file whose `# cmd` is another command', 1, 'refused to re-run'); wr(A, a0)
        # Y8: a VERIFIED card
        lib = 'spice/models.lib'; old = dsp_stamp_line(P); wr(lib, rd(lib).replace('UNVERIFIED src=ref_d1', 'VERIFIED src=ref_d1')); new = dsp_stamp_line(P)
        for f in ('verify_cpp_ref', 'audit4b_ref', 'audit4b_ref_p05', 'cpu_ref', 'anchor_ref'): wr(f'tests/{f}.txt', rd(f'tests/{f}.txt').replace(old, new))
        wr('sources/d1.csv', '# src=ref_d1 page=p.1 method=table\n' + ''.join(f'{2.52e-9 * (math.exp(v / 0.045313) - 1) * 0.568 + v:.6f},{2.52e-9 * (math.exp(v / 0.045313) - 1):.6e}\n' for v in (0.40, 0.50, 0.60, 0.65)))
        r = run_gmk(P, 'curve-check', lib, '1N4148', 'sources/d1.csv', '--kind', 'diode')
        if r.returncode: fails.append('setup curve-check: ' + r.stdout + r.stderr)
        c0 = rd(CURVE); case('control: VERIFIED card with a real curve-check file', 0, 'curve_1N4148.txt', '=> FROZEN\n')
        wr('sources/d1.csv', rd('sources/d1.csv').rsplit('\n', 2)[0] + '\n0.700000,9.9e-01\n'); hc = sha(os.path.join(P, 'sources/d1.csv'), 8)
        typed = f'# curve-check 1N4148 card sha256 {card_sha(os.path.join(P, lib), "1N4148")} csv sources/d1.csv sha256 {hc} method table\n# kind diode | max-err 10 | 1 points\n# max_rel_err = 0.10% | median_rel_err = 0.10%\n=> PASS (max-err 10%: median)\n'
        wr(CURVE, typed); case('Y8 curve file typed by hand, not cited, used by the VERIFIED tag', 1, 'FAIL curve_1N4148.txt', 'gmk.py curve-check spice/models.lib 1N4148 sources/d1.csv --kind diode --out evidence/curve_1N4148.txt')
        cmd = next((l for l in c0.splitlines() if l.startswith('# cmd')), '# cmd: none'); wr(CURVE, cmd + '\n' + typed); case('Y8 with a `# cmd`: the fresh run disagrees', 1, 'FAIL curve_1N4148.txt: re-run rc 1', 'run its `# cmd`')
        wr('DECISIONS.md', rd('DECISIONS.md').replace('`tests/anchor_ref.txt`', '`tests/anchor_ref.txt`, `tests/curve_x.txt`')); wr(lib, rd(lib).replace(' VERIFIED', ' UNVERIFIED'))
        for f in ('verify_cpp_ref', 'audit4b_ref', 'audit4b_ref_p05', 'cpu_ref', 'anchor_ref'): wr(f'tests/{f}.txt', rd(f'tests/{f}.txt').replace(new, old))
        wr('tests/curve_x.txt', typed); case('Y8 cited beside an UNVERIFIED card', 1, 'FAIL curve_x.txt')
    finally: shutil.rmtree(td, ignore_errors=True)
    return fails


def main():
    fails = cited_reruns()
    if '--cited' in sys.argv: print('FAIL:\n' + '\n'.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
    td = tempfile.mkdtemp(prefix='gmk_freeze_test_')
    try:
        P = os.path.join(td, 'proj')
        for sub in ('netlist', 'spice', 'sources/ev', 'tests', 'evidence'):
            os.makedirs(os.path.join(P, sub), exist_ok=True)

        shutil.copyfile(os.path.join(BS, 'ce_bjt.net'), os.path.join(P, 'netlist', 'CE_R1.net'))
        # Minimal clean models.lib with only 2N3904 (no unused placeholder models)
        bs_lib = _read_text(os.path.join(BS, 'models.lib'))
        m_2n = re.search(r'(\*[^\n]*2N3904[^\n]*\n\.model\s+2N3904\b[^\n]*(?:\n\+[^\n]*)*)', bs_lib, re.I)
        if not m_2n:
            m_2n = re.search(r'(\.model\s+2N3904\b[^\n]*(?:\n\+[^\n]*)*)', bs_lib, re.I)
        _write_text(os.path.join(P, 'spice', 'models.lib'), 
            '* gmk: UNVERIFIED src=s_unv\n' + m_2n.group(1) + '\n'
        )
        # Clean sync_map.tsv with only VCC (no PLACEHOLDER transformer entries)
        _write_text(os.path.join(P, 'sync_map.tsv'), 
            '# ref\tkind\tvalue\tsrc\tstatus\n'
            'VCC\trail\t9\tschematic\tVERIFIED\n'
        )
        # Simple real CPU benchmark inside Project
        _write_text(os.path.join(P, 'tests', 'cpu_bench.cpp'), 
            '#include <cstdio>\n'
            '#include <cmath>\n'
            'int main(){\n'
            '  volatile double s = 0.0;\n'
            '  for (int i = 0; i < 200000; ++i) s += std::sin(i * 0.001);\n'
            '  std::printf("CPU stereo 48 kHz: 100.0 ns/stereo_spl | 0.0048 s/s | 0.48%% CPU\\n");\n'
            '  return s == 1e300 ? 1 : 0;\n'
            '}\n'
        )

        # Source ledger (8 classes, valid kit-fetch captures)
        sys.path.insert(0, os.path.dirname(GMK))
        from gmk import core as gm

        _write_text(os.path.join(P, 'sources', 'sch.txt'), 'test drawing, sheet 1: the circuit of this test, drawn by hand\n')   # Gate `schematic:` (required by --release)
        _write_text(os.path.join(P, 'sources', 'manifest.tsv'), 
            f'sch\tdrawing\tsources/sch.txt\t2026-12-24\t{gm.sha(os.path.join(P, "sources", "sch.txt"))}\tp.1\ttest drawing\n'
            's_unv\turl\thttps://example.com/2n3904\t2026-12-16\t-\tp.1\t2N3904 datasheet\n'
        )
        srows = []
        for c_ in ('repo', 'project', 'designer-forum', 'build-thread', 'bench', 'patent', 'datasheet', 'web'):
            if c_ in ('repo', 'project'):
                ev_ = b'$ grep -rn ce docs\nce hit\n'
                tl_ = 'kit-grep' if c_ == 'repo' else 'project_search'
            else:
                bd_ = 'freeze test page text with one quotable verbatim sentence\n'
                bsha = hashlib.sha256(bd_.encode('utf-8')).hexdigest()
                ev_ = (
                    f'# source: https://example.com\n# class: {c_}  fetched: 2026-12-16  plan: -\n'
                    f'# capture: tool=kit-fetch status=200 via=direct text_bytes={len(bd_)} body_sha={bsha}\n'
                    f'# quote: freeze test page text with one quotable verbatim sentence\n# ---\n' + bd_
                ).encode('utf-8')
                tl_ = 'kit-fetch'
                from gmk.sources import _ledger_add; _ledger_add(P, f'S_{c_}', 'ce', hashlib.sha256(bd_.encode('utf-8')).hexdigest())      # as `sources fetch` does
            fp_ = os.path.join(P, 'sources', 'ev', f'{c_}.txt')
            _write_bytes(fp_, ev_)
            srows.append('\t'.join([f'S_{c_}', c_, 'ce', 'OPENED', '2026-12-16', f'sources/ev/{c_}.txt',
                                    hashlib.sha256(ev_).hexdigest(), 'FOUND', f'tool={tl_}']))
        _write_text(os.path.join(P, 'sources', 'search_log.tsv'), '\n'.join(srows) + '\n')

        # Build bridge dsp/ from CE_R1.net so audit-4b --dsp dsp runs fast and passes
        r_init = run_gmk(P, 'init', os.path.join(P, 'dsp_proj'), '--name', 'Frz', '--code', 'Frz1', '--comp-base')
        if r_init.returncode != 0:
            raise RuntimeError(f'setup init failed: {r_init.stdout}\n{r_init.stderr}')
        shutil.copytree(os.path.join(P, 'dsp_proj', 'dsp'), os.path.join(P, 'dsp'))
        shutil.rmtree(os.path.join(P, 'dsp_proj'))
        r_br = run_gmk(P, 'dk', 'bridge', 'netlist/CE_R1.net',
                       '--models', 'spice/models.lib', '--map', 'sync_map.tsv',
                       '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND',
                       '--outdir', 'dsp', '--name', 'ce')
        if r_br.returncode != 0:
            raise RuntimeError(f'setup dk bridge failed: {r_br.stdout}\n{r_br.stderr}')

        # Write DECISIONS.md and lock netlist
        dec_p = os.path.join(P, 'DECISIONS.md')
        _write_text(dec_p, 
            '# FreezeTest — DECISIONS\n\n'
            '## Gate\n'
            '- map: sync_map.tsv\n'
            '- lib: spice/models.lib\n'
            '- sources: sources/manifest.tsv\n'
            '- schematic: sch\n'
            '- dsp: dsp/source/ce_dk.h\n'
            '- dsp_src: dsp/source/*\n'
            '- emit: dsp/source/ce_dk.h --in IN --out OUT\n'
            '- mod: none\n\n'
            '## Đích và cách đo\n'
            '- Tham chiếu: test fixture\n'
            '- Sound brief: test fixture\n\n'
            '## Bản đồ linh hồn\n'
            '| Khối | Linh kiện | Nguồn |\n|---|---|---|\n| Q1 CE | 2N3904 | s_unv |\n\n'
            '## Gap map\n'
            '| Mục | Trạng thái | Ghi chú |\n|---|---|---|\n| 2N3904 | UNVERIFIED | ear checked |\n\n'
            '## Netlist (nguồn duy nhất)\n'
            '| Tên | File | sha256 (8) | Ngày | Từ |\n|---|---|---|---|---|\n\n'
            '## Block\n'
        )
        rlk = run_gmk(P, 'lock', 'netlist/CE_R1.net', '--name', 'R1', '--root', '.')
        if rlk.returncode != 0:
            raise RuntimeError(f'lock failed: {rlk.stdout}\n{rlk.stderr}')
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from s1_ready import s1_ready; s1_ready(P, 'netlist/CE_R1.net')
        nsha = gm.sha(os.path.join(P, 'netlist', 'CE_R1.net'), 8)

        # Append final PASS block citing verify_cpp, audit4b, cpu
        with open(dec_p, 'a', encoding='utf-8') as f:
            f.write(
                '\n### Block 1 — PASS\n'
                '- Đổi gì: golden CE\n'
                '- Số trước/sau: tests/verify_cpp_CE.txt, tests/audit4b_CE.txt, tests/cpu_CE.txt\n'
                '- Kết quả: PASS\n'
            )

        # Generate real verify_cpp evidence (auto # cmd) bound to the shipped DK header
        rv = run_gmk(P, 'dk', 'verify-cpp', 'netlist/CE_R1.net',
                     '--models', 'spice/models.lib', '--map', 'sync_map.tsv',
                     '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND',
                     '--rs', '0', '--outdir', 'dsp/source', '--name', 'ce',
                     '--level', '-6', '--oracle-spice')
        if rv.returncode != 0:
            fails.append(f'setup verify-cpp failed rc={rv.returncode}:\n{rv.stdout}\n{rv.stderr}')
        v_p = os.path.join(P, 'tests', 'verify_cpp_CE.txt')
        _write_text(v_p, rv.stdout)
        if '# cmd: python3 -I ' not in rv.stdout:
            fails.append('setup verify-cpp missing auto-printed `# cmd:` line')

        # Generate real audit-4b evidence at 3 levels (auto # cmd)
        ra = run_gmk(P, 'audit-4b', 'netlist/CE_R1.net',
                     '--models', 'spice/models.lib', '--map', 'sync_map.tsv',
                     '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND',
                     '--dsp', 'dsp', '--levels', '-20,-10,-6', '--f', '1000', '--sec', '0.05', '--allow-quiet')
        if ra.returncode != 0:
            fails.append(f'setup audit-4b failed rc={ra.returncode}:\n{ra.stdout}\n{ra.stderr}')
        a_p = os.path.join(P, 'tests', 'audit4b_CE.txt')
        _write_text(a_p, ra.stdout)
        if '# cmd: python3 -I ' not in ra.stdout:
            fails.append('setup audit-4b missing auto-printed `# cmd:` line')

        # Real cpu evidence with # cmd
        stamp = gm.dsp_stamp_line(P)
        c_p = os.path.join(P, 'tests', 'cpu_CE.txt')
        cpu_txt = (
            f'# netlist netlist/CE_R1.net sha256 {nsha}\n'
            f'{stamp}\n'
            '# cmd: g++ -O2 -std=c++17 tests/cpu_bench.cpp -o cpu_bench && ./cpu_bench\n'
            'CPU stereo 48 kHz: 100.0 ns/stereo_spl | 0.0048 s/s | 0.48% CPU\n'
        )
        _write_text(c_p, cpu_txt)

        # Bridge gate companions in evidence/
        # 0.16.24: these used to be typed by hand here and freeze still said FROZEN (it re-ran cited files only); now they are measured
        nl = ['netlist/CE_R1.net', '--models', 'spice/models.lib', '--map', 'sync_map.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND']
        r5 = run_gmk(P, 'audit-4b', *nl, '--dsp', 'dsp', '--levels', '-6', '--f', '5000', '--sec', '0.05', '--allow-quiet')
        _write_text(os.path.join(P, 'evidence', 'audit4b_5k.txt'), r5.stdout)
        # the os-pick text is typed here (a real run takes 20 s), its `# cmd` is real: F0 below runs it and must confirm 8x
        _write_text(os.path.join(P, 'evidence', 'os_pick_ce.txt'), 
            '# cmd: python3 -I kit/tools/gmk.py os-pick ' + ' '.join(nl) + f' --levels -6 --os-list 8\n# netlist netlist/CE_R1.net sha256 {nsha}\n=> os-pick: use --os 8 in dk bridge\n')
        rc_ = run_gmk(P, 'os-pick', '--cpu-only', '--dsp', 'dsp')
        for nm_, r_ in (('audit-4b 5 kHz', r5), ('os-pick --cpu-only', rc_)):
            if r_.returncode != 0: fails.append(f'setup {nm_} failed rc={r_.returncode}:\n{r_.stdout[-400:]}\n{r_.stderr[-400:]}')
        # no JUCE here (the real build: test_wrapper_gate.py): a stand-in .vst3 and a small callback_rt lie where the build leaves them, wrapper_check.py really runs it
        from gmk.gate.validators import vst3_sha
        bd = os.path.join(P, 'dsp', 'build', 'plugin'); vst = os.path.join(bd, 'T_artefacts', 'Release', 'VST3', 'Frz.vst3'); os.makedirs(os.path.dirname(vst)); _write_bytes(vst, b'\x7fELF stand-in')
        src_ = os.path.join(td, 'cb.cpp'); _write_text(src_, '#include <cstdio>\nint main(){std::puts("PLUGIN = ENGINE to the last bit: 30 settings of 3 control(s), stereo and mono, latency 0\\nKNOBS do what their names say: drive, output, mix, bypass, 13 settings away from the defaults");}\n')
        rcb = gm.build_cpp(src_, os.path.join(bd, 'callback_rt' + ('.exe' if os.name == 'nt' else '')))
        if rcb[0] != 0: raise RuntimeError(f'setup callback_rt failed: {rcb[1]}')
        rw = subprocess.run([sys.executable, '-I', os.path.join(KIT, 'tools', 'extra', 'wrapper_check.py'), 'dsp', '--no-build'], cwd=P, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
        if rw.returncode: fails.append(f'setup wrapper_check rc={rw.returncode}:\n{rw.stdout}\n{rw.stderr}')
        _write_text(os.path.join(P, 'evidence', 'wrapper.txt'), rw.stdout.replace(' --no-build', ' --juce /none/JUCE --save evidence/wrapper.txt'))
        _write_text(os.path.join(P, 'evidence', 'pluginval.txt'), f'{stamp}\n# vst3 Frz.vst3 sha256 {vst3_sha(vst)}\nStarted validating: {vst}\nStrictness level: 10\nSUCCESS\n')

        # Pre-check
        rchk = run_gmk(P, 'check', '--root', '.', '--release')
        if rchk.returncode != 0:
            fails.append(f'pre-freeze check --release failed rc={rchk.returncode}:\n{rchk.stdout}\n{rchk.stderr}')

        # --- Positive test: gmk freeze must PASS => FROZEN ---
        rf = run_gmk(P, 'freeze', '--root', '.')
        if rf.returncode != 0 or '=> FROZEN' not in rf.stdout or not re.search(r'(?m)^wrapper\.txt +MATCH .*not built again', rf.stdout):
            fails.append(f'F0 positive freeze expected rc=0 FROZEN, got rc={rf.returncode}:\n{rf.stdout}\n{rf.stderr}')

        # --- Negative control 1: strip # cmd from audit4b -> FAIL ---
        orig_a = _read_text(a_p)
        _write_text(a_p, '\n'.join(l for l in orig_a.splitlines() if not l.startswith('# cmd')) + '\n')
        rf1 = run_gmk(P, 'freeze', '--root', '.')
        if rf1.returncode == 0 or 'no # cmd' not in rf1.stdout:
            fails.append(f'F1 missing # cmd expected rc=1 + "no # cmd", got rc={rf1.returncode}:\n{rf1.stdout}')
        _write_text(a_p, orig_a)

        # --- Negative control 2: forge a verify_cpp number (while keeping valid stamp) -> FAIL ---
        # 0.16.31 G7: a null <= -120 dB is the arithmetic floor and now MATCHES by design, so the forge goes into the dc row:
        # a stored dc of 5.0e-05 V still passes the 1e-4 gate but is orders of magnitude off the fresh run.
        orig_v = _read_text(v_p)
        forged_v = re.sub(r'(\bdc\s+)[-+]?\d+(?:\.\d+)?e-\d+(\s*V)', r'\g<1>5.0e-05\g<2>', orig_v, count=1)
        if forged_v == orig_v:
            fails.append('F2 setup: no `dc <x>e-NN V` row in verify_cpp to forge')
        _write_text(v_p, forged_v)
        rf2 = run_gmk(P, 'freeze', '--root', '.')
        if rf2.returncode == 0 or '=> NOT FROZEN' not in rf2.stdout:
            fails.append(f'F2 forged verify_cpp dc expected rc=1 NOT FROZEN, got rc={rf2.returncode}:\n{rf2.stdout}')
        _write_text(v_p, orig_v)

        # --- Negative control 3: forge CPU 10x faster (0.04% vs 0.48%) -> FAIL ---
        forged_c = cpu_txt.replace('0.48% CPU', '0.04% CPU')
        _write_text(c_p, forged_c)
        rf3 = run_gmk(P, 'freeze', '--root', '.')
        if rf3.returncode == 0 or 'differ by more than 3x' not in rf3.stdout:
            fails.append(f'F3 forged CPU 10x expected rc=1 + >3x diff, got rc={rf3.returncode}:\n{rf3.stdout}')
        _write_text(c_p, cpu_txt)

        # --- Negative control 4: disallowed flag in cpu # cmd -> FAIL ---
        bad_cmd_c = cpu_txt.replace('-O2', '-O2 -I..')
        _write_text(c_p, bad_cmd_c)
        rf4 = run_gmk(P, 'freeze', '--root', '.')
        if rf4.returncode == 0 or 'outside the Project' not in rf4.stdout:
            fails.append(f'F4 -I.. injection expected rc=1, got rc={rf4.returncode}:\n{rf4.stdout}')
        _write_text(c_p, cpu_txt)

        # --- Negative control 5 (0.16.24): evidence the ledger does not cite, typed by hand -> FAIL ---
        for nm_, body_, want_ in (
                ('audit4b_5k.txt', f'# netlist netlist/CE_R1.net sha256 {nsha}\n{stamp}\n=== 4B vs 4A ORACLE (48000 samples @ 48000 Hz, 5000 Hz @ -6 dBu, Oracle 8x) ===\n'
                 'Null (B-A re A rms)            -80.0 dB  PASS (ngưỡng -60)\nGain tuyệt đối B/A             +0.000 dB  PASS\nH2   -90.0 /   -90.0 dBc  BỎ QUA\nH3   -90.0 /   -90.0 dBc  BỎ QUA\n=> BỎ QUA\n', 'no # cmd'),
                ('os_pick_ce.txt', f'# netlist netlist/CE_R1.net sha256 {nsha}\n=> os-pick: use --os 8 in dk bridge\n', 'no `# cmd`'),
                ('wrapper.txt', ''.join(l_ for l_ in rw.stdout.splitlines(True) if not l_.startswith('# cmd')), 'wrapper.txt: no `# cmd`'),
                ('pluginval.txt', 'Strictness level: 10\nSUCCESS\n', 'check --release does not pass')):
            f_ = os.path.join(P, 'evidence', nm_); keep = _read_text(f_)
            _write_text(f_, body_)
            r_ = run_gmk(P, 'freeze', '--root', '.')
            if r_.returncode == 0 or want_ not in r_.stdout: fails.append(f'F5 hand-typed {nm_} expected rc=1 + {want_!r}, got rc={r_.returncode}:\n{r_.stdout[-600:]}')
            _write_text(f_, keep)

    finally:
        shutil.rmtree(td, ignore_errors=True)

    print('FAIL:\n' + '\n'.join(fails) if fails else 'PASS (freeze: positive FROZEN + 8 negative controls caught)')
    sys.exit(1 if fails else 0)


class TestFreezeEmptyBaseline(unittest.TestCase):
    def test_compare_rejects_comment_only_and_empty_baseline(self):
        sys.path.insert(0, os.path.dirname(GMK))
        from gmk import freeze
        drift_c, n_c = freeze.compare('# only comment\n', 'fresh 1.0\n')
        self.assertEqual(n_c, 0)
        self.assertTrue(drift_c, f'Expected non-empty drift for comment-only baseline, got {drift_c!r}')
        drift_e, n_e = freeze.compare('', 'fresh 1.0\n')
        self.assertEqual(n_e, 0)
        self.assertTrue(drift_e, f'Expected non-empty drift for empty baseline, got {drift_e!r}')

    def test_compare_normal_non_empty_baseline_passes(self):
        sys.path.insert(0, os.path.dirname(GMK))
        from gmk import freeze
        drift, n = freeze.compare('MAIN : null -125.0 dB\n', 'MAIN : null -125.0 dB\n')
        self.assertEqual(drift, [])
        self.assertEqual(n, 1)

    def test_cmd_freeze_fails_on_comment_only_baseline(self):
        sys.path.insert(0, os.path.dirname(GMK))
        from gmk import freeze
        with tempfile.TemporaryDirectory(prefix='gmk_a73_') as td:
            ev_dir = os.path.join(td, 'evidence')
            os.makedirs(ev_dir, exist_ok=True)
            a4_path = os.path.join(ev_dir, 'audit4b_empty.txt')
            with open(a4_path, 'w', encoding='utf-8') as fh:
                fh.write('# cmd: python3 -I kit/tools/gmk.py audit-4b netlist/x.net\n# comment only\n')
            orig_run = freeze.subprocess.run
            orig_val = freeze._validate_audit4b
            orig_verdict = freeze.release_verdict_bad
            orig_cur = freeze.dsp_stamp_line
            orig_part = freeze._is_partitioned_dsp
            orig_gen = freeze._generated_dk_headers
            orig_wraps = freeze.wrapper_files
            orig_uncited = freeze._uncited_bridge
            orig_ledger = freeze.find_ledger
            orig_acc = freeze._has_valid_accept
            dec_path = os.path.join(td, 'DECISIONS.md')
            with open(dec_path, 'w', encoding='utf-8') as fh:
                fh.write('# Dec\n## Gate\n')

            def fake_run(cmd, **kw):
                if 'check' in cmd:
                    return subprocess.CompletedProcess(cmd, 0, 'bằng chứng evidence/audit4b_empty.txt\n=> PASS\n', '')
                return subprocess.CompletedProcess(cmd, 0, 'Null (B-A re A rms) -80.0 dB PASS\n', '')

            buf = io.StringIO()
            rc = None
            try:
                freeze.subprocess.run = fake_run
                freeze._validate_audit4b = lambda *a, **k: []
                freeze.release_verdict_bad = lambda *a, **k: []
                freeze.dsp_stamp_line = lambda *a, **k: ''
                freeze._is_partitioned_dsp = lambda *a, **k: False
                freeze._generated_dk_headers = lambda *a, **k: []
                freeze.wrapper_files = lambda *a, **k: []
                freeze._uncited_bridge = lambda *a, **k: ([], [], [])
                freeze.find_ledger = lambda *a, **k: (dec_path, None)
                freeze._has_valid_accept = lambda *a, **k: False
                with contextlib.redirect_stdout(buf):
                    freeze.cmd_freeze(['--root', td])
            except SystemExit as exc:
                rc = exc.code
            finally:
                freeze.subprocess.run = orig_run
                freeze._validate_audit4b = orig_val
                freeze.release_verdict_bad = orig_verdict
                freeze.dsp_stamp_line = orig_cur
                freeze._is_partitioned_dsp = orig_part
                freeze._generated_dk_headers = orig_gen
                freeze.wrapper_files = orig_wraps
                freeze._uncited_bridge = orig_uncited
                freeze.find_ledger = orig_ledger
                freeze._has_valid_accept = orig_acc
            self.assertNotEqual(rc, 0, f'Expected non-zero exit for comment-only baseline, got rc={rc}\n{buf.getvalue()}')
            self.assertIn('NOT FROZEN', buf.getvalue())


if __name__ == '__main__':
    import unittest
    unittest.main(argv=[sys.argv[0]])

