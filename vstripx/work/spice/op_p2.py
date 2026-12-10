import sys, re; sys.path.insert(0,'.'); import mp573_spice as M
def op(p2, model=None):
    d = M.deck({'gain':30,'p2':p2}, '.op\n.control\nrun\nprint v(a2_e6) v(vpm) v(vpn) v(a2_out) v(a1_e3) v(a1_c1) v(a1_c2) v(a1_fb) v(a1_b1) v(a2_c4) v(a2_fb) v(a2_e5) v(a1_out)\n.endc')
    if model: d = d.replace(' 2N6488\n', f' {model}\n')
    out,_ = M.run(d,'op'); vals = dict(re.findall(r'(v\(\w+\)) = ([-\d.e+]+)', out))
    if not vals: print(out[-2000:]); raise SystemExit
    return {k: float(v) for k, v in vals.items()}
for x in ():
    v = op(x); print(x, ' '.join(f'{k}={v[k]:.3f}' for k in v))
lo,hi=0.0,0.25
for _ in range(25):
    m=(lo+hi)/2; v=op(m)['v(a2_e6)']
    if v>3.0: lo=m
    else: hi=m
x=(lo+hi)/2; v=op(x); print('P2 x=%.5f'%x, 'V(R47)=%.4f I=%.2f mA'%(v['v(a2_e6)'], v['v(a2_e6)']/47*1e3))
va=op(x,'2N6488_ALT'); print('ALT model at same x: V(R47)=%.4f'%va['v(a2_e6)'])
