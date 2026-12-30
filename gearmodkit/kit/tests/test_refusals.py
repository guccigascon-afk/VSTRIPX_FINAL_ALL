"""0.16.22 R4 (Debt #5): automatic negative controls for tool refusals & --cpu-only:
1. `ac --sens` refuses circuits with open active devices (BJT / JFET) on the signal path.
2. `anchor` metric `fr_db` refuses circuits with open active devices on the signal path.
3b. `audit-4b --linearize` is refused (it simplified the Oracle as well, so the null hid the error); os-pick gives --linearize to the product only.
3. `os-pick --cpu-only --dsp` writes ONLY evidence/cpu_product.txt (with clip + 15 kHz rows) and never evidence/os_pick*.txt."""
import glob, os, shutil, subprocess, sys, tempfile

GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'gmk.py'))
KIT = os.path.dirname(os.path.dirname(GMK))
ROOT_GMK = os.path.dirname(KIT)
BS = os.path.join(ROOT_GMK, 'fixtures', 'bridge_suite')


def run_gmk(cwd, *args):
    return subprocess.run(
        [sys.executable, '-X', 'utf8', '-I', GMK, *args],
        cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=600,
    )


def main():
    fails = []

    # 1. ac --sens must refuse open BJT and JFET
    for net in ('ce_bjt.net', 'jfet_cs.net'):
        r = run_gmk(BS, 'ac', net, '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND', '--sens', '5%')
        out = r.stdout + r.stderr
        if r.returncode == 0 or 'OPEN' not in out or 'FAIL' not in out:
            fails.append(f'ac --sens on {net}: expected rc!=0 + FAIL --sens OPEN, got rc={r.returncode}:\n{out[-300:]}')

    # 2. anchor fr_db must refuse open active devices (BJT)
    td = tempfile.mkdtemp(prefix='gmk_refusal_test_')
    try:
        P = os.path.join(td, 'proj')
        os.makedirs(os.path.join(P, 'netlist'))
        os.makedirs(os.path.join(P, 'spice'))
        shutil.copyfile(os.path.join(BS, 'ce_bjt.net'), os.path.join(P, 'netlist', 'CE.net'))
        shutil.copyfile(os.path.join(BS, 'models.lib'), os.path.join(P, 'spice', 'models.lib'))
        shutil.copyfile(os.path.join(BS, 'sync_map.tsv'), os.path.join(P, 'sync_map.tsv'))
        with open(os.path.join(P, 'targets.tsv'), 'w', encoding='utf-8') as f:
            f.write(
                '# id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n'
                'T1\tfr_db\tholdout\tf=1000\t-20\t10.0\t1.0\tds_philips_bc550\tforum\ttest\n'
            )
        r_fr = run_gmk(P, 'anchor', 'netlist/CE.net', '--targets', 'targets.tsv',
                       '--models', 'spice/models.lib', '--map', 'sync_map.tsv',
                       '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND')
        out_fr = r_fr.stdout + r_fr.stderr
        if r_fr.returncode == 0 or 'fr_db runs the linear solver' not in out_fr:
            fails.append(f'anchor fr_db on BJT: expected rc!=0 + refusal message, got rc={r_fr.returncode}:\n{out_fr[-300:]}')

        # 3. os-pick --cpu-only --dsp writes ONLY evidence/cpu_product.txt (including clip + 15 kHz), never os_pick*.txt
        r_init = run_gmk(P, 'init', os.path.join(P, 'p2'), '--name', 'CpuOnly', '--code', 'Cpu1', '--comp-base')
        if r_init.returncode != 0:
            fails.append(f'init for --cpu-only failed: {r_init.stdout}\n{r_init.stderr}')
        else:
            P2 = os.path.join(P, 'p2')
            shutil.copyfile(os.path.join(BS, 'ce_bjt.net'), os.path.join(P2, 'netlist', 'CE.net'))
            shutil.copyfile(os.path.join(BS, 'models.lib'), os.path.join(P2, 'spice', 'models.lib'))
            shutil.copyfile(os.path.join(BS, 'sync_map.tsv'), os.path.join(P2, 'sync_map.tsv'))
            r_dm = run_gmk(P2, 'os-pick', '--cpu-only', '--dsp', 'dsp')          # 0.16.25: no bridge yet = the demo compressor, its CPU says nothing
            if r_dm.returncode == 0 or 'not a `dk bridge` product' not in r_dm.stdout + r_dm.stderr or os.path.isfile(os.path.join(P2, 'evidence', 'cpu_product.txt')):
                fails.append(f'os-pick --cpu-only must refuse the demo DSP, got rc={r_dm.returncode}: {(r_dm.stdout + r_dm.stderr)[-200:]}')
            r_br = run_gmk(P2, 'dk', 'bridge', 'netlist/CE.net',
                           '--models', 'spice/models.lib', '--map', 'sync_map.tsv',
                           '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND',
                           '--outdir', 'dsp', '--name', 'ce')
            if r_br.returncode != 0:
                fails.append(f'dk bridge for --cpu-only failed: {r_br.stdout}\n{r_br.stderr}')
            else:
                r_co = run_gmk(P2, 'os-pick', '--cpu-only', '--dsp', 'dsp')
                if r_co.returncode != 0:
                    fails.append(f'os-pick --cpu-only failed rc={r_co.returncode}:\n{r_co.stdout}\n{r_co.stderr}')
                cpu_f = os.path.join(P2, 'evidence', 'cpu_product.txt')
                os_fs = glob.glob(os.path.join(P2, 'evidence', 'os_pick*.txt'))
                if not os.path.isfile(cpu_f):
                    fails.append('os-pick --cpu-only did not write evidence/cpu_product.txt')
                else:
                    with open(cpu_f, encoding='utf-8') as f:
                        body = f.read()
                    if '2.00 FS (clip)' not in body or '15 kHz' not in body:
                        fails.append(f'cpu_product.txt missing clip or 15 kHz row:\n{body}')
                    if '# cmd:' not in body or 'os-pick --cpu-only --dsp' not in body:
                        fails.append(f'cpu_product.txt missing # cmd for freeze:\n{body[:200]}')
                if os_fs:
                    fails.append(f'os-pick --cpu-only must NOT create os_pick*.txt, found: {os_fs}')
                # 3b. 0.16.24
                nl_ = ['netlist/CE.net', '--models', 'spice/models.lib', '--map', 'sync_map.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND']
                r_l = run_gmk(P2, 'audit-4b', *nl_, '--dsp', 'dsp', '--levels', '0', '--linearize', 'Q*'); o_l = r_l.stdout + r_l.stderr
                if r_l.returncode == 0 or 'would simplify the Oracle' not in o_l:
                    fails.append(f'audit-4b --linearize must be refused, got rc={r_l.returncode}:\n{o_l[-300:]}')
                # os-pick: who gets --linearize? (stubbed Oracle and bridge)
                sys.path.insert(0, os.path.dirname(GMK))
                import numpy as np, gmk.ospick as op, gmk.audit as au
                seen = {'oracle': [], 'bridge': []}
                class NoBridge: returncode = 1; stderr = 'stub'; stdout = ''
                keep = (op.oracle_runs, au.pots_not_set, op.subprocess.run)
                op.oracle_runs = lambda g_, n_, o_, f_, xs_, levels=None: (seen['oracle'].append((o_['--linearize'], o_['--set'])), [np.zeros(len(x_)) for x_ in xs_])[1]
                au.pots_not_set = lambda *a_: ['P1']
                op.subprocess.run = lambda c_, **k_: (seen['bridge'].append(c_), NoBridge())[1]
                try:
                    with open(os.devnull, 'w') as dn_, __import__('contextlib').redirect_stdout(dn_):
                        op._os_pick([os.path.join(P2, 'netlist', 'CE.net'), '--in', 'IN', '--out', 'OUT', '--set', 'P1=0.5', '--levels', '6', '--os-list', '8', '--linearize', 'Q1'])
                except SystemExit: pass
                finally: op.oracle_runs, au.pots_not_set, op.subprocess.run = keep
                if seen['oracle'] != [('', 'P1=0.5'), ('', 'P1=1')]: fails.append(f'os-pick Oracle must be the full circuit at --set and at pot = 1, got {seen["oracle"]}')
                if not seen['bridge'] or any(c_[c_.index('--linearize') + 1] != 'Q1' if '--linearize' in c_ else True for c_ in seen['bridge']): fails.append(f'os-pick must build the product with --linearize, got {seen["bridge"]}')
        # 3c. 0.16.24: a pipe without encoding= is read as cp1252 on Windows (freeze found no evidence there); a bare `--parallel` is `make -j` without a limit (OOM at 8 GB)
        import re as _re
        tdir = os.path.join(os.path.dirname(GMK), 'gmk')
        for fn in sorted(os.listdir(tdir)):
            if not fn.endswith('.py') or fn == 'selftest.py': continue
            with open(os.path.join(tdir, fn), encoding='utf-8') as f:
                src_t = f.read()
            for m_ in _re.finditer(r'subprocess\.run\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)', src_t):
                if 'text=True' in m_.group(0) and 'encoding=' not in m_.group(0) and 'gmk' in m_.group(0).lower():
                    fails.append(f'{fn}: gmk pipe without encoding=: {m_.group(0)[:90]}')
        for b_ in ('VDL_COMP_DSP_Base_1_0_4', 'VDL_SAT_DSP_Base_1_0_0'):
            with open(os.path.join(ROOT_GMK, b_, 'run.py'), encoding='utf-8') as f:
                run_py = f.read()
            if _re.search(r"'--parallel'\s*\]", run_py): fails.append(f'{b_}/run.py: --parallel without a job count')
        # 4. 0.16.23 regressions: utf-8 spice.py write (Windows cp1252) & make_slim excludes SECONDARY_PROJECTS.md
        with open(os.path.join(os.path.dirname(os.path.abspath(GMK)), 'gmk', 'spice.py'), encoding='utf-8') as f:
            sp_py = f.read()
        if "open(p, 'w', encoding='utf-8')" not in sp_py:
            fails.append('spice.py missing utf-8 encoding on x.cir write')
        ms_py = os.path.join(os.path.dirname(os.path.abspath(GMK)), '..', '..', 'make_slim.py')
        if os.path.isfile(ms_py):
            with open(ms_py, encoding='utf-8') as f:
                ms_txt = f.read()
            if 'docs/SECONDARY_PROJECTS.md' not in ms_txt:
                fails.append('make_slim.py must exclude docs/SECONDARY_PROJECTS.md')
    finally:
        shutil.rmtree(td, ignore_errors=True)

    print('FAIL:\n' + '\n'.join(fails) if fails else 'PASS (refusals: ac --sens, anchor fr_db, os-pick --cpu-only + clip/15kHz CPU)')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
