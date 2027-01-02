"""0.16.16: grid current of triodes (card keys GG, XI, CG). (1) kit 12AU7 card vs the measured ECC82 grid current (curves/12AU7_ig_vg.csv, +5/+10 V);
(2) a 12AX7 stage driven into grid conduction: dk = ngspice = C++ (verify-cpp); (3) negative control: the same card without GG is > 1 dB off and prints the WARN."""
import os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.dirname(HERE); sys.path.insert(0, os.path.join(KIT, 'tools'))
GMK = os.path.join(KIT, 'tools', 'gmk.py'); LIB = os.path.join(KIT, 'models', 'audio_std.lib')
NET = ('.section MAIN 1\nC1 C 22n 1=IN 2=G0\nRG R 1M 1=G0 2=0V\nRGS R 68k 1=G0 2=G\nV1 TRIODE 12AX7 P=P G=G K=K\nRP R 100k 1=BPLUS 2=P\nRK R 1k5 1=K 2=0V\n'
       'CK C 22u 1=K 2=0V\nC2 C 22n 1=P 2=OUT\nRL R 1M 1=OUT 2=0V\n')


def main():
    import dk_engine as dk
    bad = 0
    def say(ok, t):
        nonlocal bad
        print(f"{'PASS' if ok else 'FAIL'} {t}"); bad += not ok
    p = dict(dk.TRIODE_DEF); p.update(dk.parse_models(LIB)['12AU7'][1])
    with open(os.path.join(KIT, 'models', 'curves', '12AU7_ig_vg.csv')) as f:
        rows = [[float(x) for x in l.split(',')] for l in f if l[0].isdigit()]
    e = [abs(dk.grid_current(vg, p['GG'], p['XI'], p['CG'])[0] / ig - 1) * 100 for vg, _va, ig in rows if vg <= 10]
    say(len(e) == 10 and max(e) < 10, f'12AU7 grid current vs measured ECC82 at +5/+10 V: max {max(e):.1f} %')
    fd = max(abs((dk.grid_current(v + 1e-6, 6.177e-4, 1.314, 9.901)[0] - dk.grid_current(v - 1e-6, 6.177e-4, 1.314, 9.901)[0]) / 2e-6 / dk.grid_current(v, 6.177e-4, 1.314, 9.901)[1] - 1) for v in (-1.3, -0.5, 0.0, 0.3, 2.0, 5.0, 12.0))
    say(fd < 1e-5, f'dIg/dVg = finite difference from -1.3 to +12 V: max relative error {fd:.1e}')
    with tempfile.TemporaryDirectory() as td:
        j = lambda f: os.path.join(td, f)
        with open(j('t.net'), 'w') as f:
            f.write(NET)
        with open(j('m.tsv'), 'w') as f:
            f.write('BPLUS\t-\tt\tt\t250\n')
        with open(LIB, encoding='utf8') as f:
            lib_txt = f.read()
        with open(j('bare.lib'), 'w', encoding='utf8') as f:
            f.write(re.sub(r' GG=\S+ XI=\S+ CG=[0-9.]+', '', lib_txt))
        def thd(eng, lib, net_path=None):
            np_ = net_path or j('t.net')
            r = subprocess.run([sys.executable, '-I', GMK, eng, 'thd', np_, '--models', lib, '--map', j('m.tsv'), '--in', 'IN', '--out', 'OUT', '--levels', '0,10,24', '--per', '240', '--ppc', '512'], capture_output=True, text=True, encoding='utf-8')
            return r.stdout, [[float(x) for x in l.split(',')] for l in r.stdout.splitlines() if l[:1].isdigit()]
        o, a = thd('dk', LIB); _, b = thd('spice', LIB); ob, c = thd('dk', j('bare.lib')); _, d = thd('spice', j('bare.lib'))
        diff = lambda x, y: (max(abs(q[2] - r[2]) for q, r in zip(x, y)), max(abs(m - n) for q, r in zip(x, y) for m, n in zip(q[3:], r[3:]) if max(m, n) > -60))
        say(len(a) == len(b) == 3 and diff(a, b)[0] < 0.02 and diff(a, b)[1] < 0.2, f'dk = ngspice at 0/+10/+24 dBu with grid conduction: gain {diff(a, b)[0]:.4f} dB, harmonics {diff(a, b)[1]:.3f} dB')
        say(len(c) == len(d) == 3 and diff(c, d)[0] < 0.02, f'dk = ngspice without it (plate law no longer held at exp(50)): gain {diff(c, d)[0]:.4f} dB')
        say(len(a) == len(c) == 3 and c[1][1] - a[1][1] > 1 and 'WARN tube grid' in ob and 'WARN tube grid' not in o, f'negative control: no GG = {c[1][1] - a[1][1]:+.2f} dB at +10 dBu, and WARN is printed only there')
        r = subprocess.run([sys.executable, '-I', GMK, 'dk', 'verify-cpp', j('t.net'), '--models', LIB, '--map', j('m.tsv'), '--in', 'IN', '--out', 'OUT', '--level', '16', '--bench-sec', '0.05'], capture_output=True, text=True, encoding='utf-8')
        m = re.search(r'null\s+(-?[\d.]+) dB', r.stdout); say(r.returncode == 0 and m is not None, f'C++ = dk at +16 dBu: null {m.group(1) if m else r.stdout[-300:] + r.stderr[-200:]} dB')
        # 1.6b: 12AT7/ECC81 card has datasheet-backed GG/XI/CG and clamps positive Vgk (no +67 V runaway)
        at7 = dict(dk.TRIODE_DEF); at7.update(dk.parse_models(LIB)['12AT7'][1])
        say(at7['GG'] > 0 and at7['XI'] > 0 and at7['CG'] > 0, f"1.6b 12AT7 card has GG/XI/CG: GG={at7['GG']} XI={at7['XI']} CG={at7['CG']}")
        if at7['GG'] > 0:
            ig_pos, _ = dk.grid_current(2.0, at7['GG'], at7['XI'], at7['CG'])
            say(0.1e-3 < ig_pos < 20e-3, f'1.6b 12AT7 Ig(+2 V) = {ig_pos*1e3:.3f} mA (reasonable ECC81 range)')
        else:
            say(False, '1.6b 12AT7 Ig(+2 V) skipped: GG=0')
        with open(j('at7.net'), 'w') as f:
            f.write(NET.replace('12AX7', '12AT7'))
        o_at7, a_at7 = thd('dk', LIB, net_path=j('at7.net'))
        _, b_at7 = thd('spice', LIB, net_path=j('at7.net'))
        say(len(a_at7) == len(b_at7) == 3 and diff(a_at7, b_at7)[0] < 0.02 and diff(a_at7, b_at7)[1] < 0.2 and 'WARN tube grid' not in o_at7,
            f'M1 12AT7 dk = ngspice at 0/+10/+24 dBu: gain {diff(a_at7, b_at7)[0]:.4f} dB, harmonics {diff(a_at7, b_at7)[1]:.3f} dB' if (len(a_at7) == 3 and len(b_at7) == 3) else 'M1 12AT7 dk/spice failed to return 3 rows')
        cards = dk.parse_models(LIB)
        ecc81_ok = 'ECC81' in cards and cards['ECC81'][0] == 'triode' and cards['ECC81'][1] == cards['12AT7'][1]
        say(ecc81_ok, 'M2 ECC81 TRIODE alias in audio_std.lib matches 12AT7')
        r_at7 = subprocess.run([sys.executable, '-I', GMK, 'dk', 'op', j('at7.net'), '--models', LIB, '--map', j('m.tsv'), '--in', 'IN', '--out', 'OUT'], capture_output=True, text=True, encoding='utf-8')
        say(r_at7.returncode == 0 and 'WARN tube grid' not in r_at7.stdout, '1.6b 12AT7 dk op has no missing-grid-current WARN')
        # DC clamp test: drive grid through 68k from +67 V source, check Vgk is clamped cleanly (<< 67 V)
        with open(j('at7_clamp.net'), 'w') as f:
            f.write('.section MAIN 1\nRGS R 68k 1=VDRV 2=G\nV1 TRIODE 12AT7 P=P G=G K=0V\nRP R 47k 1=BPLUS 2=P\n')
        with open(j('m_clamp.tsv'), 'w') as f:
            f.write('BPLUS\t-\tt\tt\t250\nVDRV\t-\tt\tt\t67\n')
        rc_c = subprocess.run([sys.executable, '-I', GMK, 'dk', 'op', j('at7_clamp.net'), '--models', LIB, '--map', j('m_clamp.tsv'), '--print', 'G'], capture_output=True, text=True, encoding='utf-8')
        mg = re.search(r'v\(g\)\s*=\s*(-?[\d.eE+-]+)', rc_c.stdout)
        vgk = float(mg.group(1)) if mg else 999.0
        say(rc_c.returncode == 0 and 0.0 < vgk < 5.0, f'1.6b 12AT7 positive drive +67 V via 68k clamped: Vgk = {vgk:.3f} V (< 5 V)')
    sys.exit(1 if bad else 0)


if __name__ == '__main__': main()
