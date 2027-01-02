"""0.16.27: os-pick finds by itself the parts nobody hears as nonlinear and the lighter product is real: less CPU, still clips, still the full circuit's sound.
Negative control: a circuit whose every part is heard (one BJT stage) keeps all of them."""
import os, re, shutil, subprocess, sys, tempfile
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ROOT = os.path.dirname(KIT); GMK = os.path.join(KIT, 'tools', 'gmk.py'); FX = os.path.join(ROOT, 'fixtures', 'bridge_suite'); bad = 0
def say(ok, t):
    global bad
    bad += not ok; print(('PASS ' if ok else 'FAIL ') + t)
def run(*a, cwd=None): return subprocess.run([sys.executable, '-I', GMK, *a], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=1500, cwd=cwd)
def main():
    with tempfile.TemporaryDirectory(prefix='gmk_light_') as td:
        nl = [os.path.join(FX, 'discrete_preamp.net'), '--models', os.path.join(KIT, 'models', 'audio_std.lib'), '--map', os.path.join(FX, 'discrete_preamp_map.tsv'), '--gnd', '0V,GND', '--in', 'IN', '--out', 'OUT']
        r = run('os-pick', *nl, '--levels', '-4', '--os-list', '2', cwd=td); m = re.search(r'^=> os-pick: use --os 2 --linearize (\S+) in dk bridge', r.stdout, re.M); lin = m.group(1) if m else ''
        say(len(lin.split(',')) >= 4 and 'Q3' not in lin.split(','), f'preamp: bias parts and current source leave the solver, the gain stage Q3 stays: {lin or (r.stdout + r.stderr)[-400:]}')
        if lin:
            cpu = {}
            for tag, x in (('full', []), ('light', ['--linearize', lin])):
                d = os.path.join(td, tag); os.makedirs(d); shutil.copytree(os.path.join(ROOT, 'VDL_COMP_DSP_Base_1_0_4'), os.path.join(d, 'dsp'))
                run('dk', 'bridge', *nl, '--outdir', os.path.join(d, 'dsp'), '--name', 'p', '--os', '2', *x); o = run('os-pick', '--cpu-only', '--dsp', 'dsp', cwd=d).stdout
                cpu[tag] = [float(v) for v in re.findall(r'(?:clip\)|0\.50 FS): ([0-9.]+)% @ 48k', o)]
            say(len(cpu['light']) == 3 and all(a < 0.6 * b for a, b in zip(cpu['light'], cpu['full'])), f'CPU at 48k, 0.5 FS / clip / 15 kHz: {cpu["full"]} -> {cpu["light"]} %')
            r = run('audit-4b', *nl, '--dsp', os.path.join(td, 'light', 'dsp'), '--levels', '-20,-4,4', '--f', '1000', '--sec', '0.15'); nulls = [float(v) for v in re.findall(r'^Null .*?(-[\d.]+) dB', r.stdout, re.M)]
            say(r.returncode == 0 and len(nulls) == 3 and max(nulls) < -60, f'lighter product against the full circuit, up to clipping (+4 dBu in, +24 dBu out): null {nulls} dB {"" if r.returncode == 0 else r.stdout[-300:]}')
        r = run('os-pick', os.path.join(FX, 'ce_bjt.net'), '--models', os.path.join(FX, 'models.lib'), '--map', os.path.join(FX, 'sync_map.tsv'), '--gnd', '0V,GND', '--in', 'IN', '--out', 'OUT', '--levels', '-20', cwd=td)
        say(r.returncode == 0 and re.search(r'^=> os-pick: use --os \d+ in dk bridge', r.stdout, re.M) is not None, 'negative control: a single BJT stage keeps its transistor ' + ('' if r.returncode == 0 else (r.stdout + r.stderr)[-300:]))
    print('=> ' + ('FAIL' if bad else 'PASS')); return 1 if bad else 0
if __name__ == '__main__': sys.exit(main())
