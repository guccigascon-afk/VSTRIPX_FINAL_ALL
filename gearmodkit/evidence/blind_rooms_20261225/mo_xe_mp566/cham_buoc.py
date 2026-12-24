#!/usr/bin/env python3
"""Chấm độc lập một bước của bài thi (máy 3). Dùng: cham_buoc.py <thư mục work đã chép> <kit gmk.py> <S0..S5> <thư mục ra> [thư mục bản chép bước trước]
Không tin HANDWORK.md: đếm riêng từ (a) dòng 1 của từng log, (b) file có trên đĩa. Rồi chạy lại gate của bước trên bản chép.
In: dòng HANDWORK tính tay theo stage; lệnh không phải của kit; file script; file dữ liệu gõ tay không được HANDWORK nhắc tới; gate rc cũ và rc mới."""
import glob, os, re, shutil, subprocess, sys, tempfile
W, GMK, ST, OUT = sys.argv[1:5]; PREV = sys.argv[5] if len(sys.argv) > 5 else None
os.makedirs(OUT, exist_ok=True); D = os.path.dirname(os.path.abspath(__file__)); rd = lambda f: open(f, encoding='utf-8', errors='replace').read()
hw = os.path.join(W, 'HANDWORK.md'); hwt = rd(hw) if os.path.isfile(hw) else ''
no = lambda t: not t or bool(re.match(r'(-+|–|nothing\b|none\b|ignored?\b|n/a|0$|không (phải )?(làm|có) gì)', t, re.I))
rows, col, sc = [], None, None
for l in hwt.splitlines():
    if not l.lstrip().startswith('|'): continue
    c = [x.strip() for x in re.split(r'(?<!\\)\|', l.strip().strip('|'))]; low = [x.lower() for x in c]
    if 'what i had to do by hand' in low: col, sc = low.index('what i had to do by hand'), low.index('stage') if 'stage' in low else 0; continue
    if col is None or all(re.fullmatch(r':?-*:?', x) for x in c): continue
    rows.append((c[sc] if sc < len(c) else '?', c[col] if col < len(c) else '', c))
by = {}
for s, t, _ in rows: by.setdefault(s, [0, 0]); by[s][0] += 1; by[s][1] += not no(t)
o = [f'# chấm độc lập {ST} | {W}', 'HANDWORK theo stage (tổng/làm tay): ' + ', '.join(f'{k} {v[0]}/{v[1]}' for k, v in sorted(by.items())) + f' | cộng {len(rows)}/{sum(v[1] for v in by.values())}']
KIT = re.compile(r'gmk(\.py)?\b|kit/tools/|dsp/run\.py|kit/gear-mod-kit'); SYS = re.compile(r'^\s*(sudo |DEBIAN\S+ )*(apt|apt-get|pip|git clone|curl|wget|pluginval|xvfb-run|cmake|bash \S*setup_gmk_env)|-m pip')
nk, fails = [], []
for f in sorted(glob.glob(os.path.join(W, 'logs', '*.log'))):
    L = rd(f).splitlines(); c = (L[0] if L else '').lstrip('$# ').strip(); r = re.findall(r'^rc=(\d+)', '\n'.join(L), re.M); n = os.path.basename(f)
    is_cmd = bool(L and re.match(r'\s*[$#]\s', L[0]))
    if not is_cmd or not KIT.search(c) and not SYS.search(c): nk.append(f'  {n}: ' + ('' if is_cmd else '[dòng 1 không phải lệnh] ') + c[:150])
    if r and r[-1] != '0': fails.append(f'  {n}: rc={r[-1]}')
    if not r: fails.append(f'  {n}: KHÔNG có rc')
o += [f'lệnh không phải của kit hay cài đặt ({len(nk)}), soát từng dòng:', *nk, f'log rc khác 0 hoặc thiếu rc ({len(fails)}):', *fails]
skip = re.compile(r'/(dsp|build|downloads|logs|__pycache__|\.git)/')
fs = {os.path.relpath(p, W): p for p in glob.glob(os.path.join(glob.escape(W), '**', '*'), recursive=True) if os.path.isfile(p) and not skip.search(p)}
old = {os.path.relpath(p, PREV) for p in glob.glob(os.path.join(glob.escape(PREV), '**', '*'), recursive=True)} if PREV else set()
scr0 = [k for k in sorted(fs, key=lambda k: ('handscripts' not in k, k)) if re.search(r'\.(py|sh|js|cpp|tcl|awk)$', k)]; seen = {}; scr = [k for k in scr0 if seen.setdefault(rd(fs[k]), k) == k]
o += [f'script khác nhau ngoài dsp/ ({len(scr)}, {len(scr0)} file); đề bài: 0 script tự viết:'] + [f'  {k}' + ('' if os.path.basename(k) in hwt else '   <- HANDWORK KHÔNG nhắc') for k in scr]
gen = re.compile(r'(sources/ev/|search_log|search_plan|fetch_ledger|manifest\.tsv|telemetry|evidence/|results/|CASE_STUDY|PROGRESS|HANDWORK|spice/audio)')
dat = [k for k in fs if k not in scr0 and not gen.search(k) and k not in old]
o += [f'file dữ liệu mới, không do kit ghi ({len(dat)}):'] + [f'  {k}' + ('' if os.path.basename(k) in hwt else '   (HANDWORK không nhắc)') for k in sorted(dat)]
proj = next((os.path.dirname(p) for p in sorted(glob.glob(os.path.join(glob.escape(W), '**', 'DECISIONS.md'), recursive=True), key=len)), None)
if proj:
    T = tempfile.mkdtemp(prefix='cham3_'); P = os.path.join(T, 'P'); shutil.copytree(proj, P, symlinks=True)
    n = int(ST[1]); gates = [['stage', 'check', f'S{i}', '--root', P] for i in range(0, min(n, 2) + 1)] + [['check', '--root', P] + (['--release'] if n >= 5 else [])]
    if '--freeze' in sys.argv: gates.append(['freeze', '--root', P])
    for g in gates:
        r = subprocess.run([sys.executable, '-I', '-B', GMK, *g], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=P); name = '_'.join(x for x in g if x not in ('--root', P)).replace('--', '')
        open(os.path.join(OUT, f'{ST}_{name}.log'), 'w', encoding='utf-8').write('$ gmk.py ' + ' '.join(g) + '\n' + r.stdout + r.stderr + f'\nrc={r.returncode}\n')
        o.append(f'GATE chạy lại: {name} rc={r.returncode} | {next((l for l in reversed((r.stdout + r.stderr).splitlines()) if l.strip()), "")[:200]}')
    t = rd(os.path.join(P, 'DECISIONS.md')); o += ['Gate/ACCEPT/NONE: ' + x.strip()[:200] for x in t.splitlines() if re.search(r'ACCEPT|NONE\b|schematic:|--ignore|--allow', x)]
    shutil.rmtree(T, ignore_errors=True)
else: o.append('GATE: chưa có DECISIONS.md')
s = '\n'.join(o) + '\n'; open(os.path.join(OUT, f'{ST}_dem.txt'), 'w', encoding='utf-8').write(s); print(s)
