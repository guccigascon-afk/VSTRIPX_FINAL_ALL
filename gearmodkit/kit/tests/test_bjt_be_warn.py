#!/usr/bin/env python3
"""BJT card without base-emitter breakdown (VBBE). Usage: test_bjt_be_warn.py [gmk.py]. The kit itself must say so when a simulation drives a B-E junction more than 5 V in
reverse (a V(BR)EBO rating is 5 to 6 V): without the breakdown the coupling capacitor over-charges and the plugin is silent long after a loud pulse (V-STRIP X: 0.6 s).
Where every agent passes: `dk thd`, and `dk emit|bridge|partition` (they drive the circuit at +6 dBFS themselves). Quiet circuits, and cards that have VBBE: no WARN."""
import os, re, subprocess, sys, tempfile
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ROOT = os.path.dirname(KIT)
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(KIT, 'tools', 'gmk.py')
fails = []; td = tempfile.mkdtemp(prefix='gmk_bew_'); P = lambda n: os.path.join(td, n)


def chk(n, ok, extra=''):
    print(('PASS ' if ok else 'FAIL ') + n + ('' if ok else f'\n     {extra[-500:]}'))
    if not ok: fails.append(n)


NET = ('.section MAIN 1\nC1 C 1u 1=IN 2=A\nR0 R 2k2 1=A 2=B\nR1 R 200k 1=VCC 2=B\nR2 R 33k 1=B 2=0V\nR3 R 6k8 1=VCC 2=C\nR4 R 1k 1=E 2=0V\n'
       'C2 C 47u 1=E 2=0V\nR5 R 1k 1=C 2=OUT\nR6 R 100k 1=OUT 2=0V\nQ1 %s QT B=B C=C E=E\n')
for pol, typ, v in (('N', 'NPN', 24), ('P', 'PNP', -24)):
    with open(P(pol + '.net'), 'w') as f:
        f.write(NET % typ)
    with open(P(pol + '.tsv'), 'w') as f:
        f.write(f'VCC\t-\tfixture rail\thãng\t{v}\n')
    for tag, x in (('off', ''), ('bd', ' VBBE=6 NBBE=1.5 IBBE=1e-5')):
        with open(P(pol + tag + '.lib'), 'w') as f:
            f.write(f'* gmk: UNVERIFIED src=KIT1\n.MODEL QT {typ} (IS=1.6e-14 BF=509 VAF=66 IKF=0.086 RB=360 RE=0.64{x})\n')


def warn(mode, pol, tag, *x, net=None):
    args = ['--models', P(pol + tag + '.lib'), '--map', P(pol + '.tsv')] if net is None else ['--models', os.path.join(net[0], 'models.lib'), '--map', os.path.join(net[0], 'sync_map.tsv')]
    r = subprocess.run([sys.executable, '-I', GMK, 'dk', mode, P(pol + '.net') if net is None else os.path.join(*net), *args, '--gnd', '0V,GND', '--in', 'IN', '--out', 'OUT', *x],
                       capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=td, timeout=300)
    o = r.stdout + r.stderr; return r.returncode, [l for l in o.splitlines() if 'VBBE' in l and 'WARN' in l], o


thd = ('--per', '30', '--ana', '4'); emit = ('--config', 'MAIN=', '--outdir', td, '--name', 'x')
for pol in 'NP':
    rc, w, o = warn('thd', pol, 'off', '--levels', '-10,24', *thd)
    chk(f'dk thd +24 dBu, {pol}: one WARN with the part, the card, the reverse voltage, what to add and that V(BR)EBO is a minimum',
        rc == 0 and len(w) == 1 and all(t in w[0] for t in ('Q1', 'QT', 'NBBE', 'IBBE', 'V(BR)EBO', 'minimum')) and float((re.findall(r'(\d+\.\d) V', w[0]) or ['0'])[0]) > 5, o)
rc, w, o = warn('emit', 'N', 'off', *emit, '--vfs-in', '12.28'); chk('dk emit, full scale 12.28 V: one WARN', rc == 0 and len(w) == 1, o)
# --- no false alarm
rc, w, o = warn('thd', 'N', 'off', '--levels', '-40,-20', *thd); chk('small signal: no WARN', rc == 0 and not w, o)
rc, w, o = warn('thd', 'N', 'bd', '--levels', '24', *thd); chk('card with VBBE: no WARN', rc == 0 and not w, o)
rc, w, o = warn('emit', 'N', 'off', *emit, '--vfs-in', '0.1'); chk('dk emit, full scale 0.1 V: no WARN', rc == 0 and not w, o)
fx = os.path.join(ROOT, 'fixtures', 'bridge_suite')
rc, w, o = warn('emit', 'N', 'off', *emit, '--vfs-in', '1', net=(fx, 'ce_bjt.net')); chk('dk emit, kit example ce_bjt at 1 V full scale: no WARN', rc == 0 and not w, o)
rc, w, o = warn('emit', 'N', 'off', *emit); chk('dk emit without --vfs-in: a NOTE that names the assumption, not a WARN', rc == 0 and len(w) == 1 and w[0].startswith('NOTE --vfs-in not given'), o)
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
