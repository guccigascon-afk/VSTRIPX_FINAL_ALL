#!/usr/bin/env python3
"""dk regen: rebuild a generated DSP from the command stored in its own header. Nothing changed = IDENTICAL and no file touched; one resistor changed in the map =
before/after numbers (level, harmonics) and the files are updated; an old header without the stored command = one FAIL that names the options; a hand edit is never overwritten.
emit, partition and bridge. Usage: python3 -I kit/tests/test_dk_regen.py <path/to/gmk.py>"""
import os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
GMK = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'tools', 'gmk.py'))
KIT = os.path.abspath(os.path.join(HERE, '..', '..')); FX = os.path.join(KIT, 'fixtures', 'bridge_suite'); td = tempfile.mkdtemp(prefix='gmk_regen_t_'); fails = []
def chk(name, ok, info=''):
    print(('PASS ' if ok else 'FAIL ') + name)
    if not ok: fails.append(name); print(str(info)[-1800:])
def gmk(*a, cwd=td):
    r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, 'dk', *a], cwd=cwd, capture_output=True, text=True, encoding='utf-8', timeout=300); return r.returncode, r.stdout + r.stderr
def snap(d):
    out = {}
    for f in sorted(os.listdir(d)):
        p = os.path.join(d, f)
        if os.path.isfile(p):
            with open(p, 'rb') as fh:
                out[f] = fh.read()
    return out
def body(s): return re.sub(rb'// gmk dk args.*', b'', s['gx_dk.h'])
def edit(p, a, b):
    with open(p, encoding='utf8') as fh:
        s = fh.read()
    assert re.search(a, s, re.M), (p, a)
    with open(p, 'w', encoding='utf8') as fh:
        fh.write(re.sub(a, b, s, count=1, flags=re.M))
if not (shutil.which('g++') or shutil.which('clang++') or os.name == 'nt'): print('NOT RUN: no C++ compiler'); sys.exit(0)
NET = """# two common-emitter stages
.section MAIN 1
C1 C 10u 1=IN 2=B
R1 R 47k 1=VCC 2=B
R2 R 10k 1=B 2=0V
Q1 NPN 2N3904 C=COL B=B E=E
RC R 4k7 1=VCC 2=COL
RE R 1k 1=E 2=0V
C2 C 10u 1=COL 2=MID
R3 R 470k 1=VCC 2=MID
R4 R 100k 1=MID 2=0V
Q2 NPN 2N3904 C=C2N B=MID E=E2
R5 R 4k7 1=VCC 2=C2N
R6 R 2k2 1=E2 2=0V
C3 C 10u 1=C2N 2=OUT
RL R 100k 1=OUT 2=0V
"""
try:
    for kind in ('emit', 'partition', 'bridge'):
        P = os.path.join(td, kind); out = os.path.join(P, 'dsp'); mp = os.path.join(P, 'sync_map.tsv')
        for d in ('netlist', 'spice'): os.makedirs(os.path.join(P, d))
        with open(os.path.join(P, 'netlist', 'x.net'), 'w') as fh:
            fh.write(NET)
        shutil.copy(os.path.join(FX, 'models.lib'), os.path.join(P, 'spice')); shutil.copy(os.path.join(FX, 'sync_map.tsv'), P)
        if kind == 'bridge': shutil.copytree(os.path.join(KIT, 'VDL_COMP_DSP_Base_1_0_4'), out)
        src = os.path.join(out, 'source') if kind == 'bridge' else out; hdr = os.path.join(src, 'gx_dk.h'); io = ['--in', 'IN', '--out', 'OUT']
        opts = ['--gnd', '0V,GND', '--rs', '150', '--name', 'gx', '--os', '4', '--config', 'MAIN='] + ['--cut', 'COL', '--cut-check', 'warn'] * (kind == 'partition') + ['--vfs-in', '0.2', '--vfs-out', '3'] * (kind == 'bridge')
        rc, o = gmk(kind, os.path.join('netlist', 'x.net'), '--models', 'spice/models.lib', '--map', 'sync_map.tsv', '--outdir', 'dsp', *io, *opts, cwd=P); chk(f'{kind}: setup', rc == 0 and os.path.isfile(hdr), o)
        a = snap(src); rc, o = gmk('regen', out if kind == 'bridge' else hdr)                 # run from another folder, no option given
        chk(f'{kind}: nothing changed = IDENTICAL, no file touched', rc == 0 and '=> IDENTICAL' in o and snap(src) == a, o)
        edit(mp, r'^VCC\t(.*)\t15$', r'VCC\t\1\t12')
        rc, o = gmk('regen', out if kind == 'bridge' else hdr); b = snap(src)
        chk(f'{kind}: supply 15 -> 12 V in the map: before/after gain and harmonics, files updated', rc == 0 and '=> CHANGED' in o and 'level B/A dB: 20 Hz' in o and re.search(r'^\s*H2 ', o, re.M) and b['gx_dk.h'] != a['gx_dk.h'], o)
        chk(f'{kind}: only the header changed, and no temporary folder stays', {f for f in b if a.get(f) != b[f]} == {'gx_dk.h'} and not [x for x in os.listdir(P) + os.listdir(out) if 'regen' in x], sorted(b))
        rc, o = gmk('regen', hdr); chk(f'{kind}: second run = IDENTICAL (the new header can rebuild itself)', rc == 0 and '=> IDENTICAL' in o and snap(src) == b, o)
        edit(hdr, r'^// gmk dk args.*\n', '')                                                        # a header made before this command existed
        rc, o = gmk('regen', hdr); chk(f'{kind}: old header: one FAIL that names --in and --out', rc != 0 and '--in' in o and '--out' in o and 'Traceback' not in o, o)
        c = snap(src); rc, o = gmk('regen', hdr, *io, *(['--cut-check', 'warn'] if kind == 'partition' else []))
        with open(hdr, encoding='utf8') as fh:
            hdr_text = fh.read()
        chk(f'{kind}: old header with --in/--out given: same numbers, and the header now stores its command', rc == 0 and '=> IDENTICAL' in o and '// gmk dk args' in hdr_text, o)
        edit(hdr, r'\{0,0,', '{0,0,1'); c = snap(src)
        rc, o = gmk('regen', hdr); chk(f'{kind}: hand edit in the header: FAIL, nothing overwritten; --force rebuilds it', rc != 0 and 'hand edit' in o and snap(src) == c and gmk('regen', hdr, '--force')[0] == 0 and body(snap(src)) == body(b), o)
        if kind == 'bridge':
            edit(os.path.join(src, 'CompModel.h'), r'0\.012', '0.013'); c = snap(src); edit(mp, r'^VCC\t(.*)\t12$', r'VCC\t\1\t10')
            rc, o = gmk('regen', out); chk('bridge: hand-edited CompModel.h is named and kept', rc != 0 and 'CompModel.h' in o and snap(src) == c, o)
finally:
    shutil.rmtree(td, ignore_errors=True)
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
