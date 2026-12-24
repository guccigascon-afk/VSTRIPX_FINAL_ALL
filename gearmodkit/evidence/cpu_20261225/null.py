# null.py circuit ref var... : null (dB, whole run) of the renders of var against ref
import subprocess, sys, numpy as np
c, ref, vs = sys.argv[1], sys.argv[2], sys.argv[3:]
P = [(l, f) for f in ('60', '1000', '5000', '15000') for l in (('-18', '0', '20') if c != 'op' else ('-40', '-18', '0'))]
def run(v, l, f):
    o = f'/tmp/n8/n_{v}_{c}.bin'; r = subprocess.run([f'/tmp/n8/v/{v}/{c}', l, f, o, '1', '9600'], capture_output=True, text=True).stdout.split(); return np.fromfile(o), r[3], r[9]
for l, f in P:
    a, _, fa = run(ref, l, f); s = [f'{c} {f:>5} Hz {l:>4} dBFS ref {ref} fails {fa}']
    for v in vs:
        b, it, fb = run(v, l, f); d = np.sqrt(np.mean((a - b) ** 2)); n = -400.0 if d == 0 else 20 * np.log10(d / np.sqrt(np.mean((a - a.mean()) ** 2)))
        s.append(f'{v} {n:7.1f} dB it {it} fails {fb}')
    print(' | '.join(s), flush=True)
