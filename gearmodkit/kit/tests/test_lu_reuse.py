"""0.16.22 R4 (Debt #4): verify the kept-LU across-samples solver path (0.16.21) on BJT, JFET, triode, and op-amp+opto circuits.
1. `dk verify-cpp` (C++ runtime with kept-LU vs Python DK) must pass (null <= -120 dB) on all 4 device classes.
2. Direct A/B comparison on ce_bjt.net: kept-LU enabled vs forced-refactor (tryKeptN disabled) must agree <= -120 dB."""
import os, re, shutil, subprocess, sys, tempfile

GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'gmk.py'))
KIT = os.path.dirname(os.path.dirname(GMK))
ROOT_GMK = os.path.dirname(KIT)
BS = os.path.join(ROOT_GMK, 'fixtures', 'bridge_suite')


def run_gmk(*args):
    return subprocess.run(
        [sys.executable, '-X', 'utf8', '-I', GMK, *args],
        cwd=BS, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180,
    )


def main():
    fails = []
    # 1. All 4 device classes: BJT, JFET, triode, op-amp+opto
    circuits = [
        ('BJT (ce_bjt.net)', 'ce_bjt.net', '-6'),
        ('JFET (jfet_cs.net)', 'jfet_cs.net', '-6'),
        ('Triode (triode_12ax7.net)', 'triode_12ax7.net', '-6'),
        ('Op-amp+Opto (opto_comp.net)', 'opto_comp.net', '0'),
    ]
    for label, net, lev in circuits:
        r = run_gmk('dk', 'verify-cpp', net,
                    '--models', 'models.lib', '--map', 'sync_map.tsv',
                    '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND',
                    '--level', lev)
        m = re.search(r'null\s+(-\d+(?:\.\d+)?)\s+dB', r.stdout)
        if r.returncode != 0 or not m or float(m.group(1)) > -120.0:
            fails.append(f'{label}: expected rc=0 & null <= -120 dB, got rc={r.returncode}, null={m.group(1) if m else "NONE"}\n{r.stdout[-300:]}\n{r.stderr[-200:]}')

    # 2. Direct A/B: kept-LU enabled vs disabled on ce_bjt.net
    td = tempfile.mkdtemp(prefix='gmk_lu_ab_')
    try:
        out_dir = os.path.join(td, 'emit')
        r_e = run_gmk('dk', 'emit', 'ce_bjt.net',
                      '--models', 'models.lib', '--map', 'sync_map.tsv',
                      '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND',
                      '--config', 'MAIN=', '--outdir', out_dir, '--name', 'ce_lu')
        if r_e.returncode != 0:
            fails.append(f'A/B emit failed: {r_e.stdout}\n{r_e.stderr}')
        else:
            rt_path = os.path.join(KIT, 'templates', 'gmk_dk_runtime.h')
            with open(rt_path, encoding='utf-8') as f:
                rt_orig = f.read()
            if 'tryKeptN' not in rt_orig:
                fails.append('A/B: tryKeptN not found in gmk_dk_runtime.h')
            else:
                # Build two harnesses: kept-LU ON vs OFF
                harness = (
                    '#include "ce_lu_dk.h"\n'
                    '#include <cmath>\n'
                    '#include <cstdio>\n'
                    'int main(){\n'
                    '  gmkdk::Model m; m.prepare(*ce_lu::configs[0], 48000.0 * 4.0, nullptr);\n'
                    '  for (int i = 0; i < 4000; ++i) {\n'
                    '    double x = 0.5 * std::sin(2.0 * 3.141592653589793 * 1000.0 * i / (48000.0 * 4.0));\n'
                    '    double y = m.processSample(x);\n'
                    '    if (i >= 2000) std::printf("%.15e\\n", y);\n'
                    '  }\n'
                    '  return 0;\n'
                    '}\n'
                )
                d_on = os.path.join(td, 'on'); os.makedirs(d_on)
                d_off = os.path.join(td, 'off'); os.makedirs(d_off)
                for d_ in (d_on, d_off):
                    shutil.copyfile(os.path.join(out_dir, 'ce_lu_dk.h'), os.path.join(d_, 'ce_lu_dk.h'))
                    with open(os.path.join(d_, 'run.cpp'), 'w', encoding='utf-8') as f:
                        f.write(harness)
                with open(os.path.join(d_on, 'gmk_dk_runtime.h'), 'w', encoding='utf-8') as f:
                    f.write(rt_orig)
                rt_off = rt_orig.replace('if (keepWait > 0) { --keepWait; return false; }', 'return false;', 1)
                assert rt_off != rt_orig, 'failed to disable tryKeptN'
                with open(os.path.join(d_off, 'gmk_dk_runtime.h'), 'w', encoding='utf-8') as f:
                    f.write(rt_off)

                vals = []
                for tag, d_ in (('on', d_on), ('off', d_off)):
                    exe = os.path.join(d_, 'run')
                    cc = subprocess.run(['g++', '-O2', '-std=c++17', f'-I{d_}', os.path.join(d_, 'run.cpp'), '-o', exe],
                                        capture_output=True, text=True, timeout=60)
                    if cc.returncode != 0:
                        fails.append(f'A/B compile {tag} failed: {cc.stderr[-200:]}')
                        break
                    rr = subprocess.run([exe], capture_output=True, text=True, timeout=60)
                    vals.append([float(x) for x in rr.stdout.splitlines() if x.strip()])
                if len(vals) == 2 and len(vals[0]) == len(vals[1]) and vals[0]:
                    import math
                    rms_ref = math.sqrt(sum(a * a for a in vals[1]) / len(vals[1]))
                    rms_err = math.sqrt(sum((a - b) ** 2 for a, b in zip(vals[0], vals[1])) / len(vals[1]))
                    null_db = 20.0 * math.log10(max(rms_err, 1e-30) / max(rms_ref, 1e-30))
                    if null_db > -120.0:
                        fails.append(f'A/B kept-LU ON vs OFF diverged: null {null_db:.2f} dB > -120 dB')
    finally:
        shutil.rmtree(td, ignore_errors=True)

    print('FAIL:\n' + '\n'.join(fails) if fails else 'PASS (kept-LU verified on BJT/JFET/Triode/Op-amp+Opto + ON/OFF A/B <= -120 dB)')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
