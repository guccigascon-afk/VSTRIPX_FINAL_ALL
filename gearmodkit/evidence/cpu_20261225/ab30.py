# ab.py CPU REPS circuit base var... : interleaved A/B wall time (thread CPU ns per host sample), min of REPS; mean and worst block (per-block min inside the run)
import statistics as st, subprocess, sys
cpu, reps, circ, vs = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4:]
S = [('idle', '-999', '1000'), ('-18dB', '-18', '1000'), ('loud', '20', '1000'), ('loud5k', '6', '5000')]
if circ in ('op','tk'): S = [('idle', '-999', '1000'), ('-18dB', '-18', '1000'), ('loud', '6', '1000'), ('loud5k', '0', '5000')]
for n, l, f in S:
    r = {v: [] for v in vs}; it = {}
    for k in range(reps):
        for v in (vs if k % 2 == 0 else vs[::-1]):
            o = subprocess.run(['taskset', '-c', cpu, f'/tmp/n8/v/{v}/{circ}', l, f, '-', '30', '1920'], capture_output=True, text=True).stdout.split()
            r[v].append((float(o[0]), float(o[1]))); it[v] = (o[3], o[5], o[7], o[9])
    b = (min(x[0] for x in r[vs[0]]), min(x[1] for x in r[vs[0]]))
    for v in vs:
        m, w = min(x[0] for x in r[v]), min(x[1] for x in r[v])
        print(f'{circ:3} {n:6} {v:9} mean {m:8.1f} ns ({100*(m/b[0]-1):+6.1f} %)  worst block {w:8.1f} ns ({100*(w/b[1]-1):+6.1f} %)  it/solve {it[v][0]} worst-block it {it[v][1]} maxit {it[v][2]} fails {it[v][3]}  | median of paired ratios: mean {100*(st.median(x[0]/y[0] for x,y in zip(r[v],r[vs[0]]))-1):+.1f} % worst {100*(st.median(x[1]/y[1] for x,y in zip(r[v],r[vs[0]]))-1):+.1f} %', flush=True)
