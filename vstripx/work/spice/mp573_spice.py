#!/usr/bin/env python3
"""mp573_spice.py — ngspice deck sinh thẳng từ netlist/MP573_R1.net (không viết tay trị số linh kiện).
Fixture (không thuộc netlist, khai ở sync_map.tsv): rail VP, DCR biến áp (Carnhill), Lm placeholder, tải RL, model BJT.
usage: python3 mp573_spice.py op|ac|tran ... (xem main)."""
import math, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'kit', 'tools'))
import audit_netlist, check_sync
NET = os.path.join(ROOT, 'netlist', 'MP573_R1.net')
FIX = {                      # fixture — sync_map.tsv
    'VP': 24.0,              # V+ so TP2, đã cắm T2: setup guide bước 3 "around 24.0 Volts" (số đo thật)
    'T1_DCR_P': 24.0, 'T1_DCR_S': 130.0,   # Carnhill Design Guide 1e, VTB9045 "24+24:130+130 Ω"
    'T2_DCR_P': 6.0,  'T2_DCR_S': 20.0,    # VTB1847 "6:6:20:20 Ω"
    'T1_LM': 20.0, 'T2_LM': 20.0,          # H, cảm kháng từ hóa tổng sơ cấp nối tiếp: PLACEHOLDER (không công bố), chỉ để chặn DC; góc < 1 Hz
    'K': 0.99999,                          # ghép; leakage không công bố -> gần lý tưởng
    'RL': 24e3,                            # tải vi sai ngõ vào Palette (THAT125x): PROXY
}
MODELS = os.path.join(HERE, 'models.lib')
import hashlib
SHA = hashlib.sha256(open(NET,'rb').read()).hexdigest()[:8]

def rows():
    r, err = audit_netlist.read(NET)
    if err: raise SystemExit('\n'.join(err))
    return {ref: v for (b, ref), v in r.items()}

def gain_sets(pos):
    s = {}
    for pole in 'ABCD':
        for g in (60, 50, 40, 30, 20, 10): s[f'SW4{pole}{g}'] = 'HI' if g == pos else 'MID'
    return s

def deck(cfg, analysis, passive=False, extra=''):
    """cfg: gain 10..60, pad 'LINE'|'MIC', imp '1200'|'300', trim 0..1 (P1, 0,5 = giữa), p2 0..1, vin ac/tran source text."""
    R = rows(); v = lambda s: check_sync.si(s)
    sets = gain_sets(cfg.get('gain', 30))
    sets.update({'RLY1A': 'LO', 'RLY1B': 'LO', 'SW1': 'LO',
                 'RLY2A': 'HI' if cfg.get('pad', 'LINE') == 'LINE' else 'LO', 'RLY2B': 'HI' if cfg.get('pad', 'LINE') == 'LINE' else 'LO',
                 'RLY3A': 'HI' if cfg.get('imp') == '300' else 'LO', 'RLY3B': 'HI' if cfg.get('imp') == '300' else 'LO'})
    L = [f'* MP573_R1 sha256 {SHA}', f'.include {MODELS}', '.options gmin=1e-12 rshunt=1e12 reltol=1e-4 abstol=1e-12 vntol=1e-7']
    n = lambda x: '0' if x == 'GND' else x
    for ref, (typ, val, P) in sorted(R.items()):
        if typ in ('R',): L.append(f'R{ref} {n(P["1"])} {n(P["2"])} {v(val)}')
        elif typ == 'C': L.append(f'C{ref} {n(P["1"])} {n(P["2"])} {v(val)}')
        elif typ == 'C_EL': L.append(f'C{ref} {n(P["p"])} {n(P["n"])} {v(val)}')
        elif typ == 'SWITCH':
            p = sets.get(ref, 'MID')
            if p != 'MID' and P.get(p, '-') != '-' and n(P[p]) != n(P['C']): L.append(f'RSW_{ref} {n(P["C"])} {n(P[p])} 1e-3')
        elif typ == 'POT':
            x = cfg.get('trim', 0.5) if ref.startswith('P1') else 0.5; tot = v(val)
            L += [f'R{ref}_LO {n(P["W"])} {n(P["LO"])} {max(tot*x,1e-3)}', f'R{ref}_HI {n(P["HI"])} {n(P["W"])} {max(tot*(1-x),1e-3)}']
        elif typ == 'TRIMMER':
            x = cfg.get('p2', 0.5); tot = v(val)
            L += [f'R{ref}_LO {n(P["W"])} {n(P["LO"])} {max(tot*x,1e-3)}', f'R{ref}_HI {n(P["HI"])} {n(P["W"])} {max(tot*(1-x),1e-3)}']
        elif typ == 'RHEOSTAT':
            # P1B: gang với P1A. Chiều: trim tăng -> P1A wiper lên (x lớn) và P1B giảm R (tăng gain A2). UNVERIFIED chiều
            x = 1 - cfg.get('trim', 0.5); L.append(f'R{ref} {n(P["1"])} {n(P["2"])} {max(v(val)*x,1e-3)}')
        elif typ == 'NPN':
            if not passive: L.append(f'Q{ref} {n(P["C"])} {n(P["B"])} {n(P["E"])} {val}')
        elif typ == 'XFMR':
            a, b = map(float, val.split(':')); W = {}
            for p, node in P.items():
                k, _, end = p.rpartition('_'); W.setdefault(k, {})[end] = n(node)
            t = 'T1' if ref == 'T1' else 'T2'
            Lp = FIX[f'{t}_LM'] / 4                       # 2 cuộn sơ cấp nối tiếp: L tổng = 4·L mỗi cuộn (ghép chặt)
            names = []
            for k, e in sorted(W.items()):
                turns = a if k.startswith('P') else b
                dcr = FIX[f'{t}_DCR_P'] if k.startswith('P') else FIX[f'{t}_DCR_S']
                mid = f'{ref}_{k}_m'; nm = f'L{ref}_{k}'
                L += [f'R{ref}_{k}dcr {e["TOP"]} {mid} {dcr}', f'{nm} {mid} {e["BOTTOM"]} {Lp*turns**2/a**2}']; names.append(nm)
            for i in range(len(names)):
                for j in range(i + 1, len(names)): L.append(f'K{ref}_{i}{j} {names[i]} {names[j]} {FIX["K"]}')
        else: raise SystemExit(f'unhandled {ref} {typ}')
    L.append(f'VVP VP 0 {FIX["VP"]}')
    L.append(f'RLOAD OUT_P OUT_N {FIX["RL"]}')
    L.append('RREF OUT_N 0 1e9')                       # tham chiếu ngõ ra nổi (biến áp) — chỉ để có DC path
    L.append(cfg.get('src', 'VINP IN_P 0 0\nVINN IN_N 0 0'))
    L.append(extra); L.append(analysis); L.append('.end')
    return '\n'.join(L)

def run(text, tag='x'):
    d = tempfile.mkdtemp(prefix='mp573_'); p = os.path.join(d, tag + '.cir'); open(p, 'w').write(text)
    r = subprocess.run(['ngspice', '-b', p], capture_output=True, text=True, cwd=d, timeout=3000)
    return r.stdout + r.stderr, d
