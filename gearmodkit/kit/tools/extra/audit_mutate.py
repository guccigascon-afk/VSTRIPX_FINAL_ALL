#!/usr/bin/env python3
"""audit_mutate.py audit-mutate <net> [--board B] (Lớp 2: 20 ca đột biến).
Chuyển từ gmk.py ở 0.14.0 (lệnh hiếm). Logic giữ nguyên; helper lấy từ gmk.py."""
import os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import audit_netlist, check_sync
from gmk.core import HERE

def cmd_audit_mutate(a):
    """python3 kit/tools/extra/audit_mutate.py audit-mutate <net> [--board B] [--gnd 0V,GND]
    Layer 2 Mutation Testing: injects 20 targeted faults and verifies Gate tools FAIL and name the faulted ref/node."""
    import tempfile
    a = list(a)
    opt = {'--board': None, '--gnd': '0V,GND'}
    for k in opt:
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1: sys.exit(cmd_audit_mutate.__doc__)
    net = a[0]
    rows, err = audit_netlist.read(net)
    if err: sys.exit('FAIL base netlist has structural errors')
    net_txt = open(net, encoding='utf8').read()
    vals, _, _, _ = check_sync.netlist(net, opt['--board'])
    r_ref = next((r for (b_, r), (t_, v_, _) in rows.items()
                  if (not opt['--board'] or b_ in (opt['--board'], None)) and t_ == 'R' and r in vals), None)
    if not r_ref: sys.exit('FAIL need at least one R in netlist for mutation testing')
    r_val = vals[r_ref]
    td = tempfile.mkdtemp(prefix='gmk_mut_')
    j = lambda f: os.path.join(td, f)
    from gmk.core import run_cmd
    def run_t(*cmd):
        r = run_cmd([sys.executable, '-I', *cmd], default_timeout=60.0)
        return r.returncode, (r.stdout + r.stderr).strip()
    aud = os.path.join(HERE, 'audit_netlist.py')
    cs = os.path.join(HERE, 'check_sync.py')
    # Build clean baseline BOM, wire-groups, op-tp for the board
    b_rows = {r: v for (b_, r), v in rows.items() if not opt['--board'] or b_ in (opt['--board'], None)}
    bom_lines = ['board,status,refs,value_as_printed,qty']
    for r, (t_, v_, _) in sorted(b_rows.items()):
        bom_lines.append(f'{opt["--board"] or ""},fitted,{r},{v_},1')
    open(j('base.csv'), 'w', encoding='utf-8').write('\n'.join(bom_lines) + '\n')
    from collections import defaultdict
    grp_m = defaultdict(list); open_t = []; unsh = []
    for r, (_, _, pins) in sorted(b_rows.items()):
        for pk, pn in pins.items():
            if pn == '-': open_t.append(f'{r}.{pk}')
            elif pn.startswith('?'): unsh.append(f'{r}.{pk}')
            else: grp_m[pn].append(f'{r}.{pk}')
    grp_lines = ([f'[{opt["--board"]} 1]'] if opt['--board'] else []) + [' '.join(v) for v in grp_m.values()]
    if open_t: grp_lines.append('/ ' + ' '.join(open_t))
    if unsh: grp_lines.append('? ' + ' '.join(unsh))
    open(j('base.grp'), 'w', encoding='utf-8').write('\n'.join(grp_lines) + '\n')
    open(j('base.h'), 'w', encoding='utf-8').write(f'constexpr double {r_ref} = {r_val:g};\n')
    b_args = ['--board', opt['--board']] if opt['--board'] else []
    for bl_lbl, (bl_rc, bl_out) in (
        ('check_sync', run_t(cs, net, j('base.h'), *b_args)),
        ('bom-diff', run_t(os.path.join(HERE, 'extra', 's1_check.py'), 'bom-diff', net, j('base.csv'), *b_args)),
        ('wire-diff', run_t(os.path.join(HERE, 'extra', 's1_check.py'), 'wire-diff', net, j('base.grp'), *b_args)),
    ):
        if bl_rc != 0:
            shutil.rmtree(td, ignore_errors=True)
            sys.exit(f'FAIL audit-mutate baseline ({bl_lbl}) failed:\n{bl_out}')

    muts = []
    # 1-5: audit_netlist
    open(j('m01.net'), 'w', encoding='utf-8').write(net_txt + f'\n{r_ref} R 1k 1=A_MUT 2=B_MUT\n')
    muts.append(('M01 dup ref', run_t(aud, j('m01.net')), r_ref))
    open(j('m02.net'), 'w', encoding='utf-8').write(net_txt + '\nRMUT_F R 1k 1=MUT_ORPHAN 2=0V\n')
    muts.append(('M02 floating net', run_t(aud, j('m02.net')), 'MUT_ORPHAN'))
    open(j('m03.net'), 'w', encoding='utf-8').write(net_txt + '\nRMUT_B R BADVAL 1=0V 2=0V\n')
    muts.append(('M03 bad R value', run_t(aud, j('m03.net')), 'RMUT_B'))
    open(j('m04.net'), 'w', encoding='utf-8').write(net_txt + '\nRMUT_P R 1k\n')
    muts.append(('M04 missing pins', run_t(aud, j('m04.net')), 'RMUT_P'))
    open(j('m05.net'), 'w', encoding='utf-8').write(net_txt + '\nRMUT_S R 1k BADPIN 2=0V\n')
    muts.append(('M05 bad pin syntax', run_t(aud, j('m05.net')), 'RMUT_S'))
    # 6-10: check_sync
    open(j('h06.h'), 'w', encoding='utf-8').write(f'constexpr double {r_ref} = {r_val * 1.1:g};\n')
    muts.append(('M06 wrong C++ const', run_t(cs, net, j('h06.h'), *(['--board', opt['--board']] if opt['--board'] else [])), r_ref))
    open(j('h07.h'), 'w', encoding='utf-8').write(f'constexpr double {r_ref} = {r_val:g};\nconstexpr double kShadow = {r_val:g};\n')
    muts.append(('M07 SHADOW literal', run_t(cs, net, j('h07.h'), *(['--board', opt['--board']] if opt['--board'] else [])), 'FAIL SHADOW'))
    open(j('h08.h'), 'w', encoding='utf-8').write(f'#define {r_ref} {r_val:g}\n')
    muts.append(('M08 #define ref', run_t(cs, net, j('h08.h'), *(['--board', opt['--board']] if opt['--board'] else [])), r_ref))
    open(j('h09.h'), 'w', encoding='utf-8').write(f'constexpr double {r_ref} = {r_val:g};\n// gmk:off\n')
    muts.append(('M09 gmk:off no reason', run_t(cs, net, j('h09.h'), *(['--board', opt['--board']] if opt['--board'] else [])), 'gmk marker'))
    open(j('h10.h'), 'w', encoding='utf-8').write(f'// netlist {os.path.basename(net)} sha256 {"0"*64} board {opt["--board"] or "-"} ns net | GENERATED\nconstexpr double {r_ref} = {r_val:g};\n')
    muts.append(('M10 STALE header', run_t(cs, net, j('h10.h'), *(['--board', opt['--board']] if opt['--board'] else [])), 'STALE'))
    # 11-15: bom-diff & wire-diff
    b_mut = '\n'.join(bom_lines).replace(f',{r_ref},{b_rows[r_ref][1]},1', f',{r_ref},999M,1', 1)
    open(j('m11.csv'), 'w', encoding='utf-8').write(b_mut + '\n')
    muts.append(('M11 bom-diff val', run_t(os.path.join(HERE, 'extra', 's1_check.py'), 'bom-diff', net, j('m11.csv'), *(['--board', opt['--board']] if opt['--board'] else [])), r_ref))
    open(j('m12.csv'), 'w', encoding='utf-8').write('\n'.join(bom_lines).replace(',1\n', ',1.5\n', 1) + '\n')
    muts.append(('M12 bom-diff bad qty', run_t(os.path.join(HERE, 'extra', 's1_check.py'), 'bom-diff', net, j('m12.csv'), *(['--board', opt['--board']] if opt['--board'] else [])), 'invalid qty'))
    open(j('m13.csv'), 'w', encoding='utf-8').write('\n'.join(bom_lines[:-1]) + '\n')
    muts.append(('M13 bom-diff missing', run_t(os.path.join(HERE, 'extra', 's1_check.py'), 'bom-diff', net, j('m13.csv'), *(['--board', opt['--board']] if opt['--board'] else [])), 'missing in BOM'))
    open(j('m14.grp'), 'w', encoding='utf-8').write('\n'.join(grp_lines).replace(f'{r_ref}.1', f'{r_ref}.1 MUT_EXTRA.1', 1) + '\n')
    muts.append(('M14 wire-diff extra pin', run_t(os.path.join(HERE, 'extra', 's1_check.py'), 'wire-diff', net, j('m14.grp'), *(['--board', opt['--board']] if opt['--board'] else [])), 'MUT_EXTRA'))
    open(j('m15.grp'), 'w', encoding='utf-8').write('\n'.join(grp_lines) + f'\n/ {r_ref}.99\n')
    muts.append(('M15 wire-diff open throw', run_t(os.path.join(HERE, 'extra', 's1_check.py'), 'wire-diff', net, j('m15.grp'), *(['--board', opt['--board']] if opt['--board'] else [])), r_ref))
    # 16-20: ac / dk / op-compare CLI & netlist guards
    open(j('m16.net'), 'w', encoding='utf-8').write('.section T 1\nR1 R 10k 1=VCC 2=TP1\nR2 R 10k 1=TP1 2=0V\n')
    open(j('m16.tsv'), 'w', encoding='utf-8').write('VCC\t-\tsource\tdc\t10\n')
    open(j('tp16.tsv'), 'w', encoding='utf-8').write('node\texpected_v\ttol_v\nTP1\t5.15\t0.05\n')
    muts.append(('M16 op-compare +0.15V', run_t(os.path.join(HERE, 'extra', 's1_check.py'), 'op-compare', j('m16.net'), j('tp16.tsv'), '--map', j('m16.tsv'), '--gnd', '0V'), 'TP1'))
    muts.append(('M17 ac bad --set', run_t(os.path.join(HERE, 'gmk.py'), 'ac', net, *(['--board', opt['--board']] if opt['--board'] else []), '--in', 'A', '--out', 'B', '--set', 'NO_SUCH_REF=1'), 'NO_SUCH_REF'))
    muts.append(('M18 ac bad --close', run_t(os.path.join(HERE, 'gmk.py'), 'ac', net, *(['--board', opt['--board']] if opt['--board'] else []), '--in', 'A', '--out', 'B', '--close', f'{r_ref}:BADPIN-1'), r_ref))
    muts.append(('M19 ac --f 0:1k:5', run_t(os.path.join(HERE, 'gmk.py'), 'ac', j('m16.net'), '--in', 'VCC', '--out', 'TP1', '--f', '0:1000:5'), 'f0 > 0'))
    open(j('m20.net'), 'w', encoding='utf-8').write('.section T 1\nD1 D MISSING_MOD A=IN K=0V\nR1 R 1k 1=IN 2=0V\n')
    open(j('m20.lib'), 'w', encoding='utf-8').write('')
    muts.append(('M20 dk missing model', run_t(os.path.join(HERE, 'gmk.py'), 'dk', 'op', j('m20.net'), '--models', j('m20.lib')), 'MISSING_MOD'))

    caught = 0
    print(f'{"Mutation":24s} {"RC":>3s} {"Crash?":>7s} {"Target":14s} {"Result"}')
    for lbl, (rc, out), tgt in muts:
        tb = 'Traceback' in out
        hit = (rc != 0) and (not tb) and (tgt.lower() in out.lower())
        caught += hit
        print(f'{lbl:24s} {rc:3d} {str(tb):>7s} {tgt:14s} {"CAUGHT" if hit else "ESCAPE!"}')
    print(f'Mutation score: {caught}/{len(muts)}')
    shutil.rmtree(td, ignore_errors=True)
    if caught != len(muts): sys.exit(1)

if __name__ == '__main__':
    cmds = {'audit-mutate': cmd_audit_mutate}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds: sys.exit(__doc__)
    cmds[sys.argv[1]](sys.argv[2:])
