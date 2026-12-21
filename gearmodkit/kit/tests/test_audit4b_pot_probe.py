"""0.16.32 TS-X8: audit-4b --dsp on a VDL SAT product must FAIL when --set gives a POT position the product is NOT rendered at.
TS500 case (21/12): Oracle ran P1=0.5 while the product at drive=0 dB sits at P1=0.525886 (U1a gain 1.0, not 0.9328):
the product was 0.60 dB hotter inside, a hand-fit --vfs-out hid it at small signal, and +6..+12 dBu showed as 'model distortion'.
A product states its pot positions with `const char* vdl::gmkPots(const vdl::Targets&)` (tests/pots_probe.cpp); audit-4b compares
them with --set before rendering anything. Negative control: P1=0.5 -> FAIL naming P1. Positive: P1=0.525886 -> no POT FAIL."""
import os, shutil, subprocess, sys, tempfile

GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'gmk.py'))
TS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(GMK))), 'VDLTS500_0_1_6')


def run(p1, params='mode=1'):
    a = [sys.executable, '-I', GMK, 'audit-4b', 'netlist/TS500.net', '--models', 'spice/models.lib', '--map', 'sync_map.tsv',
         '--board', 'MAIN', '--gnd', '0V', '--in', 'IN_HOT,IN_COLD', '--out', 'OUT_HOT,OUT_COLD', '--load', 'OUT_HOT,OUT_COLD=10k',
         '--dsp', '.', '--vfs-in', '13.790838', '--vfs-out', '62.326', '--sec', '0.05',
         '--set', f'SW2a=HI,SW2b=HI,U6=1001,U7=1100,U8=1100,P1={p1},P2=1', '--params', params, '--levels', '-20']
    r = subprocess.run(a, cwd=TS, capture_output=True, text=True, timeout=600)
    return r.returncode, r.stdout + r.stderr


def main():
    bad = []

    def chk(ok, msg, out=''):
        print(('PASS ' if ok else 'FAIL ') + msg)
        if not ok:
            bad.append(msg); print(out[-1200:])
    rc, out = run('0.5')
    chk(rc != 0 and 'POT P1' in out and '0.525886' in out, 'negative control: --set P1=0.5 vs product P1=0.525886 => FAIL naming P1', out)
    rc, out = run('0.5259')
    chk('POT P1' not in out, 'P1=0.5259 within 1e-3 of the product => no POT FAIL', out)
    rc, out = run('0.525886', '{"mode":1,"drive":-0.603896}')
    chk(rc != 0 and 'POT P1' in out and '0.5' in out, 'product drive -0.6039 dB sits at P1=0.5 => --set P1=0.525886 FAILs', out)
    # release gate: a product with tests/pots_probe.cpp needs the `pots:` line in every audit-4b --dsp evidence (r11 had P1=0.5, no pots check)
    td = tempfile.mkdtemp(prefix='gmk_pots_')
    try:
        cp = os.path.join(td, 'VDLTS500_0_1_6'); shutil.copytree(TS, cp)
        shutil.copy(os.path.join(cp, 'tests', 'superseded', 'audit4b_TS500_mode1_r11_classA.txt'), os.path.join(cp, 'tests', 'audit4b_TS500_mode1_r12_p1fix.txt'))
        r = subprocess.run([sys.executable, '-I', GMK, 'check', '--root', cp, '--release', '--allow-accept'], capture_output=True, text=True, timeout=600)
        chk(r.returncode != 0 and 'pots' in r.stdout, 'check --release: audit-4b evidence without a pots: line (old P1=0.5 run) => FAIL', r.stdout)
    finally:
        shutil.rmtree(td, ignore_errors=True)
    print('=> PASS' if not bad else f'=> FAIL ({len(bad)})')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
