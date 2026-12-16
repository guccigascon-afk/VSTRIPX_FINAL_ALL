"""0.16.22 R4 (Debt #5): automatic negative controls for tool refusals & --cpu-only:
1. `ac --sens` refuses circuits with open active devices (BJT / JFET) on the signal path.
2. `anchor` metric `fr_db` refuses circuits with open active devices on the signal path.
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
        cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180,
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
        open(os.path.join(P, 'targets.tsv'), 'w', encoding='utf-8').write(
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
                    body = open(cpu_f, encoding='utf-8').read()
                    if '2.00 FS (clip)' not in body or '15 kHz' not in body:
                        fails.append(f'cpu_product.txt missing clip or 15 kHz row:\n{body}')
                    if '# cmd:' not in body or 'os-pick --cpu-only --dsp' not in body:
                        fails.append(f'cpu_product.txt missing # cmd for freeze:\n{body[:200]}')
                if os_fs:
                    fails.append(f'os-pick --cpu-only must NOT create os_pick*.txt, found: {os_fs}')
        # 4. 0.16.23 regressions: utf-8 spice.py write (Windows cp1252) & make_slim excludes SECONDARY_PROJECTS.md
        sp_py = open(os.path.join(os.path.dirname(os.path.abspath(GMK)), 'gmk', 'spice.py'), encoding='utf-8').read()
        if "open(p, 'w', encoding='utf-8')" not in sp_py:
            fails.append('spice.py missing utf-8 encoding on x.cir write')
        ms_py = os.path.join(os.path.dirname(os.path.abspath(GMK)), '..', '..', 'make_slim.py')
        if os.path.isfile(ms_py) and 'docs/SECONDARY_PROJECTS.md' not in open(ms_py, encoding='utf-8').read():
            fails.append('make_slim.py must exclude docs/SECONDARY_PROJECTS.md')
    finally:
        shutil.rmtree(td, ignore_errors=True)

    print('FAIL:\n' + '\n'.join(fails) if fails else 'PASS (refusals: ac --sens, anchor fr_db, os-pick --cpu-only + clip/15kHz CPU)')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
