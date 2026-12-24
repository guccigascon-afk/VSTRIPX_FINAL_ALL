"""Row 12a: `s1_check.py bom-parse <partslist.pdf|.txt|.csv> -o BOM.csv`: a maker's parts list -> the CSV `bom-diff` reads.
Invented parts lists in the layouts makers use; negative controls: a ref with two values, a ref with no value, a line with refs that cannot be read -> rc 1; every line not read is listed."""
import csv, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
S1 = os.path.join(os.path.dirname(HERE), 'tools', 'extra', 's1_check.py')
fails = []
def chk(name, ok, extra=''):
    print(f"{'PASS' if ok else 'FAIL'} {name}" + ('' if ok else f': {extra}'))
    if not ok: fails.append(name)
def run(*a): r = subprocess.run([sys.executable, '-X', 'utf8', '-I', S1, *a], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60); return r.returncode, r.stdout + r.stderr

REF_FIRST = '''                         XY100 Parts list (1)
Reference                    Value         Qty   Description                      Marking
R50                          4R7           1     Resistor 1%, 1/4W                YEL-VIO-BLK
R1, R2 R5                    10K           3     Resistor 1%, 1/4W                BRN-BLK
R6 , R7                      6K8- 0.1%     2     Resistor 0.1%
R10-R14                      100           5     Resistor 1%
R20, R21, R22, R23, R24, R25 1M            6     Resistor 1%
R30, C30                     NC            1     Not connected
C1                           10n-100V      1     Capacitor Film                   0.01               R5
C2                           2.2nF         1     Capacitor Film                   2200               R15
C3                           BP47uF-16V    1     Capacitor Electro, Bipolar
C40, C41, C42, C43,
C44,
                             100nF         7     Capacitor Ceramic                104
C45, C46
 Page 1/2                                                       Copyright
\fD1…D4                                    1N4148        4   Signal diode                     914 or 4148
U1                                       L4949 or X1   1     Regulator                                 L4949
U2                                       TL072CN 1           Dual op-amp                      TL072CN
U3                                                     1     225V supply
                                         8 pins        2     IC socket
PCB assembly                             M3            4     Lock-washer
T1                                       A1B2C3        1     Transformer
Last modified : 02/04/2021
'''
WANT = {'R50': '4R7', 'R1': '10K', 'R2': '10K', 'R5': '10K', 'R6': '6K8', 'R7': '6K8', **{f'R{i}': '100' for i in range(10, 15)}, **{f'R{i}': '1M' for i in range(20, 26)}, 'C1': '10n', 'C2': '2.2n', 'C3': '47u',
        **{f'C{i}': '100n' for i in range(40, 47)}, **{f'D{i}': '1N4148' for i in range(1, 5)}, 'U1': 'L4949 or X1', 'U2': 'TL072CN', 'U3': '225V supply', 'T1': 'A1B2C3'}
QTY_FIRST = '''Qty  Value     Parts              Description
1    4R7       R50                Resistor
3    10K       R1, R2 R5          Resistor
5    100       R10-R14            Resistor
2    TL072     U1, U2             Dual op-amp
1    L4949     U3                 Regulator
2    100nF     C1, C2             Ceramic, lead spacing R5
'''
QTY_W = {'R50': '4R7', 'R1': '10K', 'R2': '10K', 'R5': '10K', **{f'R{i}': '100' for i in range(10, 15)}, 'U1': 'TL072', 'U2': 'TL072', 'U3': 'L4949', 'C1': '100n', 'C2': '100n'}
no_head = lambda t: '\n'.join(t.splitlines()[1:]) + '\n'
MULTI = '''RESISTORS                CAPACITORS              SEMICONDUCTORS
R1   10k                 C1   100n               Q1, Q2   BC550
R2   4k7                 C2   47u/63V            U1       L4949
R3 R4   100              C3   22p                D1-D2    1N4148
R5   1M
'''
MULTI_W = {'R1': '10k', 'R2': '4k7', 'R3': '100', 'R4': '100', 'R5': '1M', 'C1': '100n', 'C2': '47u', 'C3': '22p', 'Q1': 'BC550', 'Q2': 'BC550', 'U1': 'L4949', 'D1': '1N4148', 'D2': '1N4148'}
MULTI_GLUED = 'R1 10k      C1 100n     Q1, Q2 BC550\nR2 4k7      C2 47u/63V  U1 LM4949\nR3 R4 100   C3 22p      D1-D2 1N4148\nR5 1M\n'
PLAIN = 'R1, R2 10k\nR3: 4k7 1% metal film\n2 R4, R5 100\n3 22n C1-C3\nU1 TL072 dual op-amp\n'
PLAIN_W = {'R1': '10k', 'R2': '10k', 'R3': '4k7', 'R4': '100', 'R5': '100', 'C1': '22n', 'C2': '22n', 'C3': '22n', 'U1': 'TL072'}
CSV1 = '\ufeffQTY,PART ,VALUE,SIZE\n,RESISTORS,,\n1,R10,1M,1/2W\n2,R11 / R14,100K,3W\n2,"C1,C2",100nF/400V,\n1,U1,TL072,DIP8\n1,"C9, C?",10n,\n2,RLOW / RHIGH,68K,\n'
CSV1_W = {'R10': '1M', 'R11': '100K', 'R14': '100K', 'C1': '100n', 'C2': '100n', 'U1': 'TL072'}
CSV2 = 'Comment;Description;Designator;Footprint;Quantity\n4,7k;Resistor;R1, R2;R1206;2\nLM317;Regulator;U1;TO220;1\n'

with tempfile.TemporaryDirectory(prefix='gmk_bomp_') as td:
    def parse(text, ext='.txt', *a):
        src, out = os.path.join(td, 'list' + ext), os.path.join(td, 'BOM.csv')
        if os.path.exists(out): os.remove(out)
        open(src, 'w', encoding='utf-8', newline='').write(text); rc, o = run('bom-parse', src, '-o', out, *a)
        rows = list(csv.DictReader(open(out, encoding='utf-8-sig', newline=''))) if os.path.isfile(out) else []
        got = {r: (x.get('value_effective') or x['value_as_printed']) for x in rows if x['status'] == 'fitted' for r in x['refs'].split()}
        return rc, o, got, rows
    def same(name, text, want, ext='.txt', rc_=0):
        rc, o, got, rows = parse(text, ext); d = {k: (want.get(k), got.get(k)) for k in set(want) | set(got) if want.get(k) != got.get(k)}
        chk(name, rc == rc_ and not d, f'rc={rc} want/got {d} out={o!r}'); return o, rows
    o, rows = same('ref-first table with a header, wrapped refs, second page shifted', REF_FIRST, WANT)
    chk('  not-fitted refs: status nc, qty 0', [(x['refs'], x['status'], x['qty']) for x in rows if x['status'] != 'fitted'] == [('R30 C30', 'nc', '0')], rows)
    chk('  every line not read is listed with its number', all(w in o for w in ('not read', 'XY100 Parts list', 'Page 1/2', '8 pins', 'PCB assembly', 'Last modified', 'line 1:')) and 'Signal diode' not in o, o)
    chk('  a value taken from the description is said', 'U3' in o and 'description' in o, o)
    chk('  printed value kept next to the cleaned one', any(x['value_as_printed'] == '6K8- 0.1%' and x['value_effective'] == '6K8' for x in rows), rows)
    same('qty-first table with a header', QTY_FIRST, QTY_W)
    same('ref-first table without a header', no_head(no_head(REF_FIRST)), WANT)
    same('qty-first table without a header', no_head(QTY_FIRST), QTY_W)
    o, _ = same('multi-column list', MULTI, MULTI_W); chk('  its title line is listed', 'RESISTORS' in o, o)
    same('multi-column, ref and value one space apart', MULTI_GLUED, {**MULTI_W, 'U1': 'LM4949'})
    same('one part per line, single spaces', PLAIN, PLAIN_W)
    o, _ = same('spreadsheet export (comma)', CSV1, CSV1_W, '.csv', 1); chk('  its unreadable ref row is a FAIL line', 'FAIL line 7' in o and 'C?' in o and 'line 8: ' in o and 'RLOW' in o, o)
    same('spreadsheet export (semicolon, value first)', CSV2, {'R1': '4.7k', 'R2': '4.7k', 'U1': 'LM317'}, '.csv')

    rc, o, got, _ = parse('Reference   Value   Qty\nR1, R2      10k     2\nR2          22k     1\n'); chk('a ref with two values: rc 1, both values and lines named', rc == 1 and 'FAIL R2' in o and '10k' in o and '22k' in o and 'line 2' in o and 'line 3' in o, o)
    rc, o, got, rows = parse('Reference   Value   Qty\nR1, R2      10k     2\nR2          10K     1\n'); chk('a ref twice with the same value is one part', rc == 0 and got == {'R1': '10k', 'R2': '10k'} and sum(x['refs'].split().count('R2') for x in rows) == 1 and 'R2' in o, o)
    rc, o, got, _ = parse('Reference   Value   Qty\nR1          10k     1\nR3, R4\nR5          22k     1\n'); chk('refs with no value: rc 1, named, not guessed', rc == 1 and 'R3' in o and 'R4' in o and 'no value' in o and not got.get('R3'), o)
    rc, o, got, _ = parse('Reference   Value   Qty\nC1, C2,\n            100n    5\nC3\nC4          1u      1\n'); chk('wrapped refs that do not add up to the qty: rc 1, not joined', rc == 1 and got.get('C1') != '100n' and 'C1' in o, o)
    rc, o, got, _ = parse('R1, R2, Rx 10k\nR3 4k7\n'); chk('a list with an unreadable ref: rc 1, line shown', rc == 1 and 'FAIL line 1' in o and 'Rx' in o and 'R1' not in got, o)
    rc, o, got, _ = parse('Q1 J201 fet\nR3 4k7\n'); chk('`Q1 J201`: list or part number? rc 1, line shown', rc == 1 and 'FAIL line 1' in o, o)
    rc, o, got, _ = parse('Reference   Value   Qty\nR1, R2      10k     3\n'); chk('printed qty != number of refs is said', '3' in o and 'line 2' in o and 'qty' in o, o)
    same('a type that is a bare number, qty beside it', 'Reference  Value  Qty  Description\nU1         7909   1    Regulator\nU2         555    1    Timer\nU3         4017        Counter\nTP1, TP2          4    Test pin\nR1         1      1    Resistor\n', {'U1': '7909', 'U2': '555', 'U3': '4017', 'TP1': 'Test pin', 'TP2': 'Test pin', 'R1': '1'})
    same('value between words; two values are never picked from', 'Reference  Value                      Qty\nC1         Elko 47uF/400V (7,5mm)     1\nC2         Film 0.1 \u00b5F MKP            1\nR1         32K (33K)                  1\nC3         100n or 47nF               1\nR2         2 x 47k                    1\n',
         {'C1': '47u', 'C2': '0.1u', 'R1': '32K (33K)', 'C3': '100n or 47nF', 'R2': '2 x 47k'})
    same('a list whose last ref stands on the next line', 'Reference       Value    Qty\nD1, D2, D3,     1N4007   4\nD4\nD5              1N4148   1\n', {**{f'D{i}': '1N4007' for i in range(1, 5)}, 'D5': '1N4148'})
    same('no qty column: only a comma joins', 'Reference       Value\nD1, D2,\nD4              1N4007\nD5, D6,         1N4148\nD7\n', {**{f'D{i}': '1N4007' for i in (1, 2, 4)}, **{f'D{i}': '1N4148' for i in (5, 6, 7)}})
    same('letters behind the number are read where the header names the ref column', 'QTY,PART,VALUE\n2,C2M / C9M,4.7uF / 25V\n', {'C2M': '4.7u', 'C9M': '4.7u'}, '.csv')
    same('a rating alone is not turned into a value', 'Reference  Value     Qty\nC1         100V      1\nR1         1/4W      1\nR2         100 1%    1\n', {'C1': '100V', 'R1': '1/4W', 'R2': '100'})
    same('spreadsheet export without a header, empty cells', '1,,R1,10k,,Resistor\n2,,"C1, C2",100n,,Film\n,,,,,\n1,,U1,TL072,,\n', {'R1': '10k', 'C1': '100n', 'C2': '100n', 'U1': 'TL072'}, '.csv')
    src = os.path.join(td, 'same.csv'); open(src, 'w').write('Ref,Value\nR1,10k\n'); rc, o = run('bom-parse', src, '-o', src); chk('the output may not overwrite the parts list', rc == 1 and 'FAIL' in o and open(src).read() == 'Ref,Value\nR1,10k\n', o)
    rc, o, got, _ = parse('nothing here\n'); chk('no part at all: rc 1', rc == 1 and 'FAIL' in o, o)
    rc, o = run('bom-parse', os.path.join(td, 'none.txt'), '-o', os.path.join(td, 'x.csv')); chk('missing input file: rc 1, no traceback', rc == 1 and 'FAIL' in o and 'Traceback' not in o, o)

    parse(REF_FIRST, '.txt', '--board', 'MAIN'); net = os.path.join(td, 'n.net'); bom = os.path.join(td, 'BOM.csv')
    open(net, 'w', encoding='utf-8').write('.section MAIN 1\nR1 R 10k 1=A 2=B\nR2 R 10k 1=A 2=B\nR5 R 10k 1=A 2=B\nR6 R 6k8 1=A 2=B\nR7 R 6k8 1=A 2=B\nC1 C 10n 1=A 2=B\nC2 C 2n2 1=A 2=B\nC3 C_BP 47u 1=A 2=B\n')
    ign = os.path.join(td, 'scope.tsv'); open(ign, 'w', encoding='utf-8').write('R10-R50 supply\nC40-C46 supply\nD1-D4 supply\nU1-U3 supply\nT1 not modelled\n')
    rc, o = run('bom-diff', net, bom, '--board', 'MAIN', '--ignore-file', ign); chk('bom-diff reads the CSV and PASSes', rc == 0 and 'PASS' in o and 'ignored=27' in o, o)
    open(net, 'a', encoding='utf-8').write('R51 R 1k 1=A 2=B\n'); rc, o = run('bom-diff', net, bom, '--board', 'MAIN', '--ignore-file', ign); chk('bom-diff still FAILs on a netlist part the list does not hold', rc == 1 and 'R51' in o, o)

    if shutil.which('pdftotext'):
        def pdf(lines):                                             # smallest one-page PDF: Courier, one text line per row
            s = 'BT /F1 8 Tf 10 TL 20 780 Td ' + ' '.join(f'({l}) Tj T*' for l in lines) + ' ET'
            objs = ['<< /Type /Catalog /Pages 2 0 R >>', '<< /Type /Pages /Kids [3 0 R] /Count 1 >>', '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 5 0 R /Resources << /Font << /F1 4 0 R >> >> >>',
                    '<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>', f'<< /Length {len(s)} >>\nstream\n{s}\nendstream']
            b, off = '%PDF-1.4\n', []
            for i, x in enumerate(objs, 1): off.append(len(b)); b += f'{i} 0 obj\n{x}\nendobj\n'
            return b + f'xref\n0 {len(objs) + 1}\n0000000000 65535 f \n' + ''.join(f'{p:010d} 00000 n \n' for p in off) + f'trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{len(b)}\n%%EOF\n'
        same('PDF', pdf(QTY_FIRST.splitlines()), QTY_W, '.pdf')
        rc, o, _, _ = parse(pdf([]), '.pdf'); chk('PDF without text (scan): rc 1, says so', rc == 1 and 'no text' in o, o)
    else: print('PDF: NOT RUN (no pdftotext)')
sys.exit(1 if fails else 0)
