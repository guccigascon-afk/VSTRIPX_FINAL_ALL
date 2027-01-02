"""0.16.32 TS-X8: audit-4b --dsp on a VDL SAT product must FAIL when --set gives a POT position the product is NOT rendered at.
Runs against the synthetic fixture `fixtures/handwritten_ref` (drive=0 dB -> P1=0.600000, drive=-1.583625 dB -> P1=0.500000).
A product states its pot positions with `const char* vdl::gmkPots(const vdl::Targets&)` (tests/pots_probe.cpp); audit-4b compares
them with --set before rendering anything. Negative controls: P1=0.5 -> FAIL naming P1 & 0.600000; drive=-1.583625 with P1=0.6 -> FAIL naming P1 & 0.500000;
audit4b evidence without a `pots:` line -> check --release FAILs naming pots. Positive: P1=0.6001 -> no POT FAIL."""
import os, re, shutil, subprocess, sys, tempfile

GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'gmk.py'))
TS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(GMK))), 'fixtures', 'handwritten_ref')


def run(p1, params='mode=1'):
    a = [sys.executable, '-I', GMK, 'audit-4b', 'netlist/REF.net', '--models', 'spice/models.lib', '--map', 'sync_map.tsv',
         '--board', 'MAIN', '--gnd', '0V', '--in', 'IN', '--out', 'OUT',
         '--dsp', '.', '--vfs-in', '1', '--vfs-out', '1', '--sec', '0.05',
         '--set', f'P1={p1}', '--params', params, '--levels', '-20']
    r = subprocess.run(a, cwd=TS, capture_output=True, text=True, timeout=600)
    return r.returncode, r.stdout + r.stderr


def main():
    bad = []

    def chk(ok, msg, out=''):
        print(('PASS ' if ok else 'FAIL ') + msg)
        if not ok:
            bad.append(msg); print(out[-1200:])
    rc, out = run('0.5')
    chk(rc != 0 and 'POT P1' in out and '0.600000' in out, 'negative control: --set P1=0.5 vs product P1=0.600000 => FAIL naming P1', out)
    rc, out = run('0.6001')
    chk('POT P1' not in out, 'P1=0.6001 within 1e-3 of the product => no POT FAIL', out)
    rc, out = run('0.6', '{"drive":-1.583625}')
    chk(rc != 0 and 'POT P1' in out and '0.500000' in out, 'product drive -1.583625 dB sits at P1=0.500000 => --set P1=0.6 FAILs', out)
    # release gate: a product with tests/pots_probe.cpp needs the `pots:` line in every audit-4b --dsp evidence
    td = tempfile.mkdtemp(prefix='gmk_pots_')
    try:
        cp = os.path.join(td, 'handwritten_ref'); shutil.copytree(TS, cp)
        ev_p = os.path.join(cp, 'tests', 'audit4b_ref.txt')
        with open(ev_p, encoding='utf-8') as f:
            ev_txt = f.read()
        ev_stripped = re.sub(r'^pots: .*\n', '', ev_txt, flags=re.M)
        assert ev_stripped != ev_txt, 'failed to strip pots: line from tests/audit4b_ref.txt'
        with open(ev_p, 'w', encoding='utf-8') as f:
            f.write(ev_stripped)
        r = subprocess.run([sys.executable, '-I', GMK, 'check', '--root', cp, '--release', '--allow-accept'], capture_output=True, text=True, timeout=600)
        chk(r.returncode != 0 and 'pots' in r.stdout, 'check --release: audit-4b evidence without a pots: line => FAIL', r.stdout)
    finally:
        shutil.rmtree(td, ignore_errors=True)
    print('=> PASS' if not bad else f'=> FAIL ({len(bad)})')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()

