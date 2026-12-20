#!/usr/bin/env python3
"""import_cir.py import-cir <in.cir> <out.net> [--map m.tsv].
Chuyển từ gmk.py ở 0.14.0 (lệnh hiếm). Logic giữ nguyên; helper lấy từ gmk.py."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def cmd_import_cir(a):
    """python3 kit/tools/extra/import_cir.py import-cir <in.cir> <out.net> [--map out_map.tsv] [--board MAIN]
    Convert a standard SPICE .cir netlist (R/C/L/D/Q/J/V/X triode) into Gear Mod Kit .net + fixture map."""
    a = list(a)
    opt = {'--map': None, '--board': 'MAIN'}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 2: sys.exit(cmd_import_cir.__doc__)
    cir_p, net_p = a
    net_lines = [f'.section {opt["--board"]} 1']
    map_lines = []
    for raw in open(cir_p, encoding='utf8', errors='replace'):
        l = raw.split('*')[0].split(';')[0].strip()
        if not l or l.startswith('.'): continue
        f = l.split(); ref = f[0]
        nd = lambda x: '0V' if x == '0' else x
        if ref[0].upper() == 'V' and len(f) >= 4:
            map_lines.append(f'{nd(f[1])}\t-\tsource\tdc\t{f[-1]}')
        elif ref[0].upper() in ('R', 'C', 'L') and len(f) >= 4:
            val = re.sub(r'meg$', 'M', f[3], flags=re.I)
            net_lines.append(f'{ref} {ref[0].upper()} {val} 1={nd(f[1])} 2={nd(f[2])}')
        elif ref[0].upper() == 'D' and len(f) >= 4:
            net_lines.append(f'{ref} DIODE {f[3]} A={nd(f[1])} K={nd(f[2])}')
        elif ref[0].upper() == 'Q' and len(f) >= 5:
            net_lines.append(f'{ref} NPN {f[4]} C={nd(f[1])} B={nd(f[2])} E={nd(f[3])}')
        elif ref[0].upper() == 'J' and len(f) >= 5:
            net_lines.append(f'{ref} NJF {f[4]} D={nd(f[1])} G={nd(f[2])} S={nd(f[3])}')
        elif ref[0].upper() == 'X':
            if len(f) == 5: net_lines.append(f'{ref} TRIODE {f[4]} P={nd(f[1])} G={nd(f[2])} K={nd(f[3])}')
            elif len(f) == 6: net_lines.append(f'{ref} PENTODE {f[5]} P={nd(f[1])} G2={nd(f[2])} G={nd(f[3])} K={nd(f[4])}')     # order P G2 G1 K (circuit-codex, Koren)
            else: sys.exit(f'FAIL import-cir: {ref} has {len(f) - 2} nodes; only triodes (P G K) and pentodes (P G2 G1 K) are read. Line: {l}')
        else: print(f'WARN import-cir: skipped line not understood: {l}', file=sys.stderr)
    open(net_p, 'w', encoding='utf8').write('\n'.join(net_lines) + '\n')
    if opt['--map'] and map_lines:
        open(opt['--map'], 'w', encoding='utf8').write('\n'.join(map_lines) + '\n')
    print(f'imported {len(net_lines)-1} elements -> {net_p}' + (f' ({len(map_lines)} rails -> {opt["--map"]})' if opt['--map'] and map_lines else ''))

if __name__ == '__main__':
    cmds = {'import-cir': cmd_import_cir}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds: sys.exit(__doc__)
    cmds[sys.argv[1]](sys.argv[2:])
