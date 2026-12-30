"""0.16.11 audit-4b: a POT without a position in --set is refused (the Oracle used 0.5 while the product sat at 1);
with the position given the command goes past that check."""
import os, subprocess, sys, tempfile
GMK = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'gmk.py')
NET = 'R1 R 1k 1=IN 2=A\nP1 POT 10kB HI=A W=OUT LO=0V\n'


def main():
    bad = 0
    with tempfile.TemporaryDirectory() as td:
        with open(os.path.join(td, 't.net'), 'w') as fh:
            fh.write(NET)
        for label, extra, want in (('unset POT refused', [], True), ('set POT accepted', ['--set', 'P1=1'], False)):
            r = subprocess.run([sys.executable, '-I', GMK, 'audit-4b', 't.net', '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--product', 'none.wav', *extra], cwd=td, capture_output=True, text=True, timeout=180)
            got = 'POT P1 not in --set' in r.stdout + r.stderr
            print(f"{'PASS' if got == want else 'FAIL'} {label}"); bad += got != want
        for label, params, want in (('k=v params accepted', 'mode=2', False), ('bad params: message, no traceback', 'mode', True)):
            r = subprocess.run([sys.executable, '-I', GMK, 'audit-4b', 't.net', '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--set', 'P1=1', '--product', 'none.wav', '--params', params], cwd=td, capture_output=True, text=True, timeout=180)
            o = r.stdout + r.stderr
            got = 'is neither JSON' in o
            ok = got == want and (not want or 'Traceback' not in o)
            print(f"{'PASS' if ok else 'FAIL'} {label}"); bad += not ok
    return bad


if __name__ == '__main__':
    sys.exit(main())
