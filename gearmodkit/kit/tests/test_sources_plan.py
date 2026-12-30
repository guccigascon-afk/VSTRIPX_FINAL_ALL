#!/usr/bin/env python3
"""K-A.9 test (rebuilt 07/12 after the original was lost, #102). Usage: test_sources_plan.py <gmk.py>. Throwaway Project (DECISIONS '## Gap' table with part IDs MX400 / LM3886, a doc naming 'topic 83'
next to a forum index.php URL, sync_map UNVERIFIED row). Checks, in order: (1) `sources plan` writes search_plan.tsv with an OPEN row for index.php?topic=83.0 (class designer-forum) and a GREP row;
(2) `sources log` with --plan REFUSES evidence holding none of the gap keywords; (3) refuses class=repo evidence without a '$ grep' line; (4) accepts evidence with a keyword, writes sha + ev file, and the plan row
turns DONE; (5) `sources grep` logs a repo row whose evidence has the '$ grep' line; (6) `sources audit` FAILs on a tampered evidence file (sha mismatch) and on missing classes. FAIL on a gmk.py without
plan/log/grep or without the keyword/grep gates; PASS on the current one."""
import os, re, subprocess, sys, tempfile
G = os.path.abspath(sys.argv[1]); fails = []
def chk(n, ok):
    if not ok: fails.append(n)
t = tempfile.mkdtemp(); P = os.path.join(t, 'proj'); os.makedirs(P + '/docs')
with open(P + '/DECISIONS.md', 'w') as fh: fh.write('# Testgear 0.1\n\n## Gap\n\n| Gap | Cần | Nguồn |\n|---|---|---|\n| Output stage | MX400 bias, LM3886 limit | forum |\n')
with open(P + '/docs/leads.md', 'w') as fh: fh.write('# Leads\n\nThe MX400 thread: https://forum.example.com/index.php?topic=17.0 and see topic 83 for the LM3886 bias notes.\n')
with open(P + '/sync_map.tsv', 'w') as fh: fh.write('MX400_BIAS\t-\tbias\tUNVERIFIED\t12\n')
def run(*a, cwd=None):
    r = subprocess.run([sys.executable, '-I', G, *a, '--root', P], capture_output=True, text=True, cwd=cwd or t, timeout=180); return r.returncode, r.stdout + r.stderr
rc, o = run('sources', 'plan')
chk('plan rc 0 and writes sources/search_plan.tsv', rc == 0 and os.path.isfile(P + '/sources/search_plan.tsv'))
m = re.search(r'^OPEN (P[0-9A-F]+) \[designer-forum\] (\S*topic=83\.0)', o, re.M)
chk('plan has an OPEN row for index.php?topic=83.0 (designer-forum)', bool(m))
g = re.search(r'^GREP (P[0-9A-F]+) \[repo\]', o, re.M)
chk('plan has a GREP row for the repo class', bool(g))
if m:
    pid, url = m.group(1), m.group(2)
    with open(t + '/blank.txt', 'w') as fh: fh.write('Access denied. Please log in to continue. ' * 3)
    rc, o = run('sources', 'log', 'designer-forum', url, '--evidence', t + '/blank.txt', '--result', 'FOUND', '--plan', pid)
    chk('log --plan refuses evidence with no gap keyword (rc != 0)', rc != 0 and 'none of the gap keywords' in o)
    with open(t + '/page.txt', 'w') as fh: fh.write('Thread 83: LM3886 bias notes, MX400 stage idles at 20 mA per the builder.\n')
    rc, o = run('sources', 'log', 'repo', 'grep:MX400', '--evidence', t + '/page.txt', '--result', 'FOUND')
    chk('class=repo evidence without "$ grep" line refused', rc != 0 and 'grep' in o)
    rc, o = run('sources', 'log', 'designer-forum', url, '--evidence', t + '/page.txt', '--result', 'FOUND', '--plan', pid)
    chk('log --plan accepts evidence with a gap keyword (rc 0)', rc == 0 and 'logged S001' in o)
    chk('evidence copied to sources/ev/S001.txt', os.path.isfile(P + '/sources/ev/S001.txt'))
    rc, o = run('sources', 'plan'); chk('plan row %s is DONE after logging' % pid, re.search(r'^OPEN %s ' % pid, o, re.M) is None)
if g:
    rc, o = run('sources', 'grep', '--plan', g.group(1))
    chk('sources grep logs a repo row (rc 0)', rc == 0 and re.search(r'logged S\d+ \[repo\]', o) is not None)
    ev = [f for f in os.listdir(P + '/sources/ev') if f.startswith('S')]
    def _rd_ev(f):
        with open(P + '/sources/ev/' + f) as fh: return fh.read()
    chk('repo evidence has the "$ grep" line', any(_rd_ev(f).find('$ grep') >= 0 for f in ev))
# (7) 17/12/2026: queries by part (soul map), none for ledger ids, test points, designators, other gear or build tools
P0 = P; P = os.path.join(t, 'proj2'); os.makedirs(P + '/netlist')
with open(P + '/DECISIONS.md', 'w', encoding='utf8') as fh: fh.write('# Testgear 0.1\n\n## Bản đồ linh hồn\n\n| Khối | Tai nghe gì |\n|---|---|\n| T1 Carnhill VTB9045 (= Marinair 10468) | méo LF |\n\n## Gap\n\n| Gap | Cần |\n|---|---|\n| T1 core | S009, TP2, HD1, MU524 parts list, BC550C card, DCR measured on a VTB1148 |\n')
with open(P + '/CMakeLists.txt', 'w') as fh: fh.write('# https://github.com/juce-framework/JUCE/archive/9.zip\n')
with open(P + '/netlist/X.net', 'w') as fh: fh.write('.section X\nQ1 NPN 2N6488 C=A B=B E=C\n')
rc, o2 = run('sources', 'plan')
for q in ('Carnhill VTB1148 audio transformer distortion % at 20Hz', 'Carnhill VTB9045 audio transformer distortion % at 20Hz', 'Marinair 10468 audio transformer distortion % at 20Hz', '2N6488 datasheet', 'BC550C datasheet'): chk('part query: ' + q, q in o2)
for q in ('S009', 'TP2', 'HD1', 'MU524', 'github'): chk('no junk: ' + q, q not in o2)
# (8) 25/12/2026: MP566 trial: `sources plan` ran before the parts were known, so 0 rows by part; MP573: every row named the machine. The parts come from the BOM, the family from the Gate or the title.
def proj(name, title, gate, bom):
    global P
    P = os.path.join(t, name); os.makedirs(P + '/sources')
    with open(P + '/DECISIONS.md', 'w', encoding='utf8') as fh: fh.write(f'# {title} | Sổ\n\n## Gate\n\n- board: MAIN\n{gate}\n')
    if bom:
        with open(P + '/sources/BOM.csv', 'w', encoding='utf8') as fh: fh.write('board,status,refs,value_as_printed,value_effective,qty,description,source\n' + bom)
    return run('sources', 'plan')[1]
MP = 'MAIN,fitted,R1,150R,,1,"Resistor 1%",l7\nMAIN,fitted,V1,12AT7/ECC81,,1,Dual triode,l47\nMAIN,fitted,D1 D2,1N4004,,2,Rectifier diode,l49\nMAIN,fitted,Q1,2N7000,,1,N channel FET transistor,l53\nMAIN,fitted,U1,OPA134,,1,Op-Amp,l54\nMAIN,fitted,U7,LM1086CT-ADJ,,1,Variable voltage regulator,l60\nMAIN,fitted,T1,A262A3C,,1,Mic input transformer (Carnhill/OEP),l82\nMAIN,fitted,T2,PCW150/150/150,,1,Line output Transformer (EDCOR),l83\n'
o3 = proj('mp', 'MP566', '', MP)
for q in ('Carnhill/OEP A262A3 audio transformer datasheet frequency response distortion graph', 'A262A3 audio transformer datasheet pdf RS components OR Farnell issue', 'EDCOR PCW150 audio transformer datasheet frequency response distortion graph', '12AT7 ECC81 tube datasheet plate characteristics curves', 'OPA134 datasheet curves'): chk('BOM part is searched by its own name: ' + q, q in o3)
for q in ('1N4004', 'LM1086', '150R'): chk('no search for a part that does not make the sound: ' + q, q not in o3)
chk('no family declared: the plan says so and how', re.search(r'(?m)^WARN .*- family:', o3) is not None)
chk('NEG without a BOM no part rows', 'A262A3' not in proj('nobom', 'MP566', '', ''))
o4 = proj('fam', 'MP573', '- family: Neve 1073, BA283', ''); o5 = proj('fam2', 'Neve 1073 → MP573', '', '')
for q in ('Neve 1073 measured THD frequency response', 'BA283 measured THD frequency response', 'Neve 1073 clone transformer substitute groupdiy', 'Neve 1073 schematic service manual'): chk('family of the circuit is searched: ' + q, q in o4)
chk('family taken from the title `<donor> → <gear>`', 'Neve 1073 measured THD frequency response' in o5 and 'WARN' not in o5)
chk('NEG a title that only repeats the gear is no family', re.search(r'(?m)^WARN .*- family:', proj('fam3', 'Sound Skulptor MP566 → MP566', '', '')) is not None)
# S1 is not done while the maker's page of a transformer or a tube was not looked for
o6 = proj('s1', 'MP566', '', MP); st = lambda: run('stage', 'check', 'S1')[1]; b4 = st()
chk('stage check S1 names each transformer and tube with an unopened datasheet search', all(re.search(r'T1 A262A3.*sources fetch', b4) and x in b4 for x in ('T2 PCW150', 'V1 12AT7')) and 'U1 OPA134' not in b4)
ids = re.findall(r'^SEARCH (P[0-9A-F]+) \[datasheet\] [^\n]*(?:A262A3|PCW150|12AT7)', o6, re.M)
with open(t + '/ds.txt', 'w') as fh: fh.write('A262A3 PCW150 12AT7 datasheet page\n')
chk('five datasheet rows for the three parts', len(ids) == 5)
for k, i_ in enumerate(ids): run('sources', 'log', 'datasheet', f'https://maker.example/{k}.pdf', '--evidence', t + '/ds.txt', '--result', 'NOT_FOUND', '--plan', i_)
af = st(); chk('NEG after every search was opened and logged (found or not) S1 no longer asks', not re.search(r'A262A3|PCW150|12AT7', af))
P = P0
rc, o = run('sources', 'audit'); chk('audit FAIL while classes are missing (rc 1)', rc == 1 and 'no row in search_log.tsv' in o)
if m and os.path.isfile(P + '/sources/ev/S001.txt'):
    with open(P + '/sources/ev/S001.txt', 'a') as fh: fh.write('tampered\n')
    rc, o = run('sources', 'audit'); chk('audit FAIL on a tampered evidence file (sha mismatch)', rc == 1 and re.search(r'sha', o, re.I) is not None)
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
