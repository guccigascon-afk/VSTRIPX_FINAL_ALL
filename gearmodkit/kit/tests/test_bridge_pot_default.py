"""0.16.30: a bridge product's pot default is the pot position of the calibrated config, also for a config with a GMIN shift (direct-coupled gear).
AB528 (18/12): `dk emit` ends such a Config with `{pot0}, {}, 0.0, gshift};`; the reader of the last initialiser only knew `{pot0}};`,
so every pot silently defaulted to 0.5 whatever --set P1=1 said (a -6 dB offset out of the box)."""
import os, re, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.dirname(HERE); ROOT = os.path.dirname(KIT)
sys.path.insert(0, os.path.join(KIT, 'tools'))
BASE = os.path.join(ROOT, 'VDL_COMP_DSP_Base_1_0_4')


def main():
    from gmk.dk import bridge_controls, _merge_cfgs_set
    bad = 0
    def say(ok, t):
        nonlocal bad
        print(f"{'PASS' if ok else 'FAIL'} {t}"); bad += not ok
    cases = (
        ('no gshift', '{0.8}};', '0.8f'),
        ('gshift', '{0.8}, {}, 0.0, 1e-06};', '0.8f'),
        ('two pots, gshift', '{0.25,0.75}, {}, 0.0, 1e-06};', '0.25f'),
        ('port table', '{0.8}, {}, 0.0, 0.0, {{96000.0,512,2,3,{0},{0},{0},{0},{0},{0},{0},{0},{0}}}};', '0.8f'),
        ('partitioned', '{0.8},\n  {{"A_S1", 1, 1, 1, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, 1, {0.8}, {}, 0.0}}, 0.0};', '0.8f'),
    )
    for tag, tail, want in cases:
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, 'source'); shutil.copytree(os.path.join(BASE, 'source'), src)
            ng = 2 if 'two' in tag else 1
            groups = ', '.join(f'"P{i + 1}"' for i in range(ng))
            with open(os.path.join(src, 'zz_dk.h'), 'w') as f:
                f.write(f'inline const char* potGroups[] = {{{groups}}};\ninline const char* configNames[] = {{"A"}};\n'
                        f'inline const gmkdk::Config cfg_A = {{"A", 1, 1, 1,\n  {{}}, {ng},\n  {tail}\n')
            bridge_controls(src, 'zz')
            with open(os.path.join(src, 'Params.h')) as f:
                p = f.read()
            d = re.search(r'kDefault\[\]=\{([^}]*)\}', p).group(1).split(',')
            say(d[3] == want, f'{tag}: pot default {d[3]} (want {want})')
    m = _merge_cfgs_set('A=SW1=HI;B=SW1=LO,P1=0.2', 'P1=1,P2=0.5')
    say(m == 'A=SW1=HI,P1=1,P2=0.5;B=SW1=LO,P1=0.2,P2=0.5', f'_merge_cfgs_set: {m}')
    print('=> ' + ('PASS' if not bad else f'FAIL ({bad})')); return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
