#!/usr/bin/env python3
"""compare_nets.py <first netlist> <reading>: run only AFTER the reading is finished. Nets compared as sets of (ref, pin), limited to the parts present in both.
R/C pins have no direction (the better orientation is taken, by local search); pin names of other parts must agree or the part is listed as `not comparable`.
right = the same set; wrong = the reading's set is no net of the first netlist; missing = net of the first netlist none of whose pins the tool read."""
import sys, collections
sys.path.insert(0, '/home/claude/lanes/A3/gearmodkit/kit/tools'); import audit_netlist
A, B = ({r: (k, v, p) for (b, r), (k, v, p) in audit_netlist.read(f)[0].items()} for f in sys.argv[1:3])
ND = {'R', 'C', 'C_BP', 'L'}
both, skip = [], []
for r in A:
    if r in B: (both if set(A[r][2]) == set(B[r][2]) else skip).append(r)
flip = {r: 0 for r in both if A[r][0] in ND}
def nets(X, fl):
    d = collections.defaultdict(set)
    for r in both:
        ps = sorted(X[r][2].items())
        if fl and flip.get(r): ps = [(ps[0][0], ps[1][1]), (ps[1][0], ps[0][1])]
        for p, n in ps:
            if n != '-': d[n].add((r, p))
    return d
a = nets(A, 0); SA = {frozenset(s) for s in a.values()}; own = {(r, p): n for n, s in a.items() for r, p in s}
def score():
    s = 0
    for v in nets(B, 1).values():
        c = collections.Counter(own.get(x) for x in v); s += sum(k * k for k in c.values())
    return s
best = score(); go = True
while go:
    go = False
    for r in flip:
        flip[r] ^= 1; s = score()
        if s > best: best = s; go = True
        else: flip[r] ^= 1
b = {n: s for n, s in nets(B, 1).items() if not (len(s) == 1 and next(iter(s)) not in own)}      # an open throw: `-` in one, a net of its own in the other
right = [s for s in b.values() if frozenset(s) in SA]; wrong = {n: s for n, s in b.items() if frozenset(s) not in SA}
full = collections.defaultdict(set)
for r in A:
    for p, n in A[r][2].items():
        if n != '-': full[n].add((r, p))
missing = [n for n in full if n not in a]
print(f'first netlist: {len(A)} parts, {len(full)} nets | reading: {len(B)} parts | compared: {len(both)} parts')
print(f'nets right {len(right)} | wrong {len(wrong)} | missing {len(missing)}')
val = [f'{r}: {A[r][1]} / {B[r][1]}' for r in both if A[r][1].lower() != B[r][1].lower()]
print('parts only in the first netlist:', ' '.join(r for r in A if r not in B)); print('parts only in the reading:', ' '.join(r for r in B if r not in A)); print('not comparable (other pin names):', ' '.join(f'{r}{sorted(A[r][2])}/{sorted(B[r][2])}' for r in skip))
print('missing nets:', ' '.join(missing)); print('value text differs:', '; '.join(val))
for n, s in wrong.items():
    c = collections.defaultdict(list)
    for x in sorted(s): c[own.get(x)].append('.'.join(x))
    print(f'WRONG {n}: ' + ' | '.join(f'{k}: {" ".join(v)}' + (f' (lacks {" ".join(".".join(q) for q in sorted(a[k] - s))[:200]})' if k in a and a[k] - s else '') for k, v in c.items()))
