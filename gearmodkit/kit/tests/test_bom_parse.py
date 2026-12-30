"""Row 12a: `s1_check.py bom-parse <partslist.pdf|.txt|.csv> -o BOM.csv`: a maker's parts list -> the CSV `bom-diff` reads.
Invented parts lists in the layouts makers use; negative controls: a ref with two values, a ref with no value, a line with refs that cannot be read, a part left unread, a value taken from the wrong column -> rc 1; every line not read is listed."""
import csv, os, re, shutil, subprocess, sys, tempfile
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
        with open(src, 'w', encoding='utf-8', newline='') as f:
            f.write(text)
        rc, o = run('bom-parse', src, '-o', out, *a)
        if os.path.isfile(out):
            with open(out, encoding='utf-8-sig', newline='') as f:
                rows = list(csv.DictReader(f))
        else:
            rows = []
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
    # wave 3 D: a part is never dropped, a wrong value never written, with rc 0
    def refused(name, text, wrong=(), ext='.txt', say=(), line=1):
        """rc 1, a FAIL line with the line number and what to look at; `wrong`: refs that may not stand in the CSV with a value."""
        rc, o, got, _ = parse(text + ('' if ext == '.csv' else 'R90        91k\n'), ext); f = '\n'.join(l for l in o.splitlines() if l.startswith(f'FAIL line {line}'))
        chk(name, rc == 1 and bool(f) and all(w in f for w in say) and not set(wrong) & set(got), f'rc={rc} got={got} out={o!r}')
    for t, say in (('R1 10k R2 22k R3 47k', 'R2 R3'), ('R1 10k, R2 22k, R3 47k', 'R2 R3'), ('R1=10k R2=22k', 'R2'), ('C1 100n; C2 10n', 'C2'), ('R1 thru R5    10k', 'R5'), ('R6 ~ R8    22k', 'R8'), ('R9:R11    4k7', 'R11'), ('R15 bis R17  2k2', 'R17'),
                   ('D1 ~ D4    1N4148', 'D4'), ('R1    10k    1    R2', 'R2'), ('Q1 BC550 Q2 BC560', 'Q2'), ('C1 100n R5', 'R5'), ('R1 10k r2 22k', 'r2'), ('R1    R2', 'R2')):
        refused(f'D1 dropped part: {t!r}', t + '\n', re.findall(r'[A-Z]+\d+', t), say=say.split())
    refused('D1 dropped part under a header', 'Ref   Value   Qty\nR1    10k     1    R2    22k\n', ('R1', 'R2'), line=2, say=['R2'])
    refused('D1 two parts on a line, value first: R1 is no lead spacing', '2   47u   C1/C2   Electro   1   3   R1   Resistor 1%\n', ('C1', 'C2'), say=['R1'])
    refused('D1 two parts on a line, value first, ref last', '2   47u   C1/C2   1   47   R1\n', ('C1', 'C2'), say=['R1'])
    refused('D1 a ref read elsewhere, here with another value', 'Q1 BC550 Q2 BC560\nQ2 BC550\n', ('Q1',), say=['Q2'])
    o, _ = same('D1 control: refs in a remark, part markings, sizes and series are no dropped parts', 'Reference  Value   Qty  Description             Marking\nC1         100n    1    Film, close to U1 pin 8   R5\nU1         TL072   1    Op-amp\nQ1         2SK170  1    FET                     K170\nR1         10k     1    RN60D                   R1206\nR5         1k      1\nC2         1u      1    Film                    R2.5/R15\n',
                {'C1': '100n', 'U1': 'TL072', 'Q1': '2SK170', 'R1': '10k', 'R5': '1k', 'C2': '1u'}); chk('  a lead spacing that is no known ref is said', 'R15' in o and 'lead spacing' in o and 'R5' not in o.replace('R2.5', '').replace('/R15', ''), o)

    same('D1 control: endings of order codes are no refs', 'QTY,PART,VALUE,ORDER CODE\n2,D6 / D7,1N4007,625-1N4007E-E3/54\n1,IC2,TL783,588-RA-T220-25E\n1,Transformer,50 mm,tt-t30\n', {'D6': '1N4007', 'D7': '1N4007', 'IC2': 'TL783'}, '.csv')
    same('D2 the cell under the value header, words one space apart', 'Ref Footprint Value\nR1 0805 10k\nR2, R3 1206 22k\n', {'R1': '10k', 'R2': '22k', 'R3': '22k'})
    same('D2 the cell under the value header, columns', 'Ref   Mfr      Part       Value\nR1    Vishay   CRCW0805   10k\nU1    TI       DIP8       TL072\n', {'R1': '10k', 'U1': 'TL072'})
    same('D2 the cell under the value header, one space', 'Ref Mfr Part Value\nR1 Vishay CRCW0805 10k\n', {'R1': '10k'})
    same('D2 the value column wins over the comment column', 'Ref,Comment,Value\nR1,metal film,10k\nU1,low noise,TL072\n', {'R1': '10k', 'U1': 'TL072'}, '.csv')
    refused('D2 more words than the header has columns', 'Ref Description Value\nC1 Film 100V 22n\n', ('C1',), line=2)
    refused('D2 fewer cells than the header has columns', 'Ref   Mfr   Package   Value\nU1    TI    TL072\n', ('U1',), line=2)
    refused('D2 no header: a size before the value', 'R1,0805,10k\nR2,0805,22k\n', ('R1', 'R2'), '.csv', say=['10k'])
    refused('D2 no header: a package before the type', 'U1   DIP8   TL072\n', ('U1',), say=['DIP8'])
    refused('D2 no header: value, refs, qty', '10k   R1 R2 R3   3\n', ('R1', 'R2', 'R3'), say=['10k'])
    refused('D2 two values beside one ref', 'R1   10k   22k\n', ('R1',), say=['22k'])
    for sep in ('   ', ' '): same(f'D2 a type or value that is a bare number, header without qty ({sep!r})', '\n'.join(sep.join(r) for r in (('Reference', 'Value', 'Footprint'), ('U1,U2', '555', 'DIP8'), ('R1', '1', '0603'), ('C1', '10n', '0805'))) + '\n', {'U1': '555', 'U2': '555', 'R1': '1', 'C1': '10n'})
    same('D2 a unit one space off is no extra column', 'Ref Value Description\nC1 10 nF\nC2 22n Film\n', {'C1': '10n', 'C2': '22n'})
    refused('D2 a header, but a row of other word count: 1 or 2?', 'Value Reference Qty\n1 R1, R2 2\n', ('R1',), line=2)
    refused('D2 no header: 555, a qty or the type?', 'U1,555,Op-amp\n', ('U1',), '.csv', say=['555'])
    refused('D2 no header: 555 behind a qty', 'U1,1,555\n', ('U1',), '.csv', say=['555'])
    refused('D2 no header: a value of 1 beside a chip size', 'R1,1,0603\n', ('R1',), '.csv', say=['0603'])
    for t, r_ in (('R1   1   47', 'R1'), ('47   R3   1', 'R3'), ('3   R1-R2   2', 'R1'), ('R1   Resistor 1%   47   1', 'R1'), ('1M   R1   1', 'R1'), ('47 R1 R2 R3 3', 'R1'), ('Q1   NPN transistor   2N3904   1', 'Q1'), ('U1   Op-amp   TL072   1', 'U1')): refused(f'D2 no header: which cell is the value? {t!r}', t + '\n', (r_,))
    same('D2 control: no header, a plain number that can only be the value', '5   100   R10-R14   Resistor 1%\nR1   47   1   Resistor   0805\nLD1   Red   1   3mm LED\nSW1   SPDT   1   Toggle switch\n', {**{f'R{i}': '100' for i in range(10, 15)}, 'R1': '47', 'LD1': 'Red', 'SW1': 'SPDT'})
    same('D2 no header: item and qty before the ref are no value', '1,1,C1,47u\n2,1,U1,LM317\n3,2,"Q1,Q2",BC560C\n', {'C1': '47u', 'U1': 'LM317', 'Q1': 'BC560C', 'Q2': 'BC560C'}, '.csv')
    same('D2 control: the same value written twice', 'Ref   Value   Qty   Marking\nC1    100nF   1     0.1u\nR1    4K7     1     4.7k\nC2    22      1     220\n', {'C1': '100n', 'R1': '4K7', 'C2': '22'})
    for v in ('10-100k', '10 - 100k', '10\u2013100k', '10..100k', '10 to 100k', '1,000uF', '4,700', '10,000 \u00b5F'): refused(f'D2 a range or a thousands mark: {v}', f'Reference   Value   Qty\nC1   {v}   1\n', ('C1',), line=2, say=[v])
    same('D2 control: a decimal comma, a voltage behind a dash', 'Reference   Value   Qty\nC1   0,047uF   1\nC2   4,7uF   1\nC3   10n-100V   1\nC4   1,25n   1\n', {'C1': '0.047u', 'C2': '4.7u', 'C3': '10n', 'C4': '1.25n'})

    for t in ('R1 10k 1 DNP\nR2 22k 1 not fitted\nR3 4k7 DNP\nR4 10k\n', 'R1 10k 1 DNP\nR2 22k 1 Resistor 1% not fitted\nR3 4k7 DNP on rev B\nR4 10k\n', 'Ref   Value   Qty   Remark\nR1    10k     1     DNP\nR2    22k     1     Resistor 1%, not fitted\nR3    4k7 (DNP)   1\nR4    10k     1     pin 5 not connected\n'):
        rc, o, got, rows = parse(t); nc = {r for x in rows if x['status'] == 'nc' and x['qty'] == '0' for r in x['refs'].split()}; chk('D3 `not fitted` in a remark = nc', rc == 0 and got == {'R4': '10k'} and nc == {'R1', 'R2', 'R3'}, f'rc={rc} {rows} {o}')

    for t in ('10k = R1, R2, R3', 'r1 10k', 'R001 10k', 'RTERM 100k', 'RLOW / RHIGH   68K', 'TL072 = U1, U2', 'XF1 A262A3C', '100nF   7   Capacitor Ceramic'): refused(f'D4 a line that holds a part is no mere note: {t!r}', t + '\n')
    same('D4 less usual prefixes are read', 'RES1 10k\nMOV1 275V\nLDR1 VTL5C3\nE1 47u\n', {'RES1': '10k', 'MOV1': '275V', 'LDR1': 'VTL5C3', 'E1': '47u'})
    o, _ = same('D4 control: titles, screws and sockets stay notes', 'XY100 V2 Parts list\nSchematic V1 - PCB V2\nR1 10k\nPCB assembly   M3x6   2   Screw\nM3 lock washer\n2 TO220 Heatsink\n1 XY100 front panel\n', {'R1': '10k'}); chk('  all six listed', o.count(': not read: ') == 6, o)

    same('D5 an item number is no qty', 'Item   Qty   Reference   Part\n1      2     R1,R2       10k\n2      1     U1          TL072\n7      4     C1,C2,C3,   100n\n             C4\n', {'R1': '10k', 'R2': '10k', 'U1': 'TL072', **{f'C{i}': '100n' for i in range(1, 5)}})
    same('D5 item, qty, value, refs', 'Item   Qty   Value   Reference\n1      2     TL072   U1, U2\n2      1     10k     R1\n', {'U1': 'TL072', 'U2': 'TL072', 'R1': '10k'})
    for n_, t in (('header', 'Item   Qty   Reference   Part\n3      2     R1,R2       10k\n'), ('header without a qty column', 'Item   Reference   Value\n3      R1,R2       10k\n'), ('no header', '3      2     R1,R2       10k\n')):
        rc, o, got, rows = parse(t); chk(f'D5 qty written and no false qty note ({n_})', rc == 0 and [x['qty'] for x in rows] == ['2'] and 'printed qty' not in o, f'rc={rc} {rows} {o}')

    # wave 5 B: a unit one space off is read or refused; ordinary lists with package names and remarks are read
    for v, w in (('10 k\u03a9', '10k'), ('2.2 M\u2126', '2.2M'), ('10 kohm', '10k'), ('10 kOhm 1%', '10k'), ('10 K Ohms', '10K'), ('2.2 Mohm', '2.2M'), ('2.2 Meg', '2.2M'), ('1 meg 5%', '1M'), ('4,7 kilohm', '4.7k'), ('1 megohm', '1M'), ('470 \u03a9', '470'), ('100 ohms 1W', '100'),
                 ('47kohm', '47k'), ('2.2Meg', '2.2M'), ('5 m\u03a9', '5m'), ('10 k\ufffd', '10k')):
        for sep in (' ', '   '): same(f'unit R1{sep}{v}', f'R1{sep}{v}\n', {'R1': w})
    for v, w in (('4.7 uf', '4.7u'), ('100 pf 50V', '100p'), ('100 n film', '100n'), ('10 uF/25V', '10u')): same(f'unit C1 {v}', f'C1 {v}\n', {'C1': w})
    same('unit words under a header', 'Ref,Value,Qty\nR1,10 kohm,1\nR2,2.2 Meg,1\n', {'R1': '10k', 'R2': '2.2M'}, '.csv')
    for t in ('C1 10 microfarad', 'C1   10 microfarad', 'C1 10 mfd', 'C1 100 mmf', 'C1 10 MF', 'C1   10MF', 'C1 10 mf', 'C1 100 N', 'C1 4.7 \ufffdF', 'L1 10 henries', 'R1 10 kW', 'R1 5 m', 'R1 5 mohm', 'R1 4 k7', 'R1 10 - 100 k\u03a9', 'R1 10-100 kohm', 'R1   10-100kohm'): refused(f'a unit that is not read: {t!r}', t + '\n', ('C1', 'R1', 'L1'))
    refused('a unit in a column of its own', 'Ref,Value,Unit\nR1,10,k\n', ('R1',), '.csv', line=2, say=['k'])
    same('control: a plain number before an ordinary word', 'R1 10 metal film\nR2 100 MF 1%\nR3 47 Resistor\nC1 22 ceramic\n', {'R1': '10', 'R2': '100', 'R3': '47', 'C1': '22'})

    eagle = 'Part     Value          Device          Package         Library    Sheet\n\nC1       100n           C-EU050-025X075 C050-025X075    rcl        1\nC2       10u            CPOL-EUE2.5-6   E2,5-6          rcl        1\nIC1      TL072P         TL072P          DIL08           linear     1\nR1       10k            R-EU_0207/10    0207/10         rcl        1\n'
    want = {'C1': '100n', 'C2': '10u', 'IC1': 'TL072P', 'R1': '10k'}
    o, _ = same('EAGLE export', eagle, want); chk('  nothing to settle, no note', 'line' not in o.replace('line(s)', ''), o)
    same('EAGLE export without its header', no_head(eagle), want)
    same('EAGLE lines, words one space apart', 'C1 100n C-EU050-025X075 C050-025X075 rcl 1\nC2 10u CPOL-EUE2.5-6 E2,5-6 rcl 1\n', {'C1': '100n', 'C2': '10u'})
    for name, t, r_, v in (('R3 4k7 use 5k6', 'R3 4k7 use 5k6 for more gain\n', 'R3', '4k7'), ('columns', 'R1    10k\nR3    4k7   use 5k6 for more gain\n', 'R3', '4k7'), ('+4dBu', 'R3    22k   for +4dBu, 10k for -10dBV\n', 'R3', '22k'), ('+4dBu, one space', 'R3 22k for +4dBu, 10k for -10dBV\n', 'R3', '22k')):
        o, rows = same(f'a second value in a remark: {name}', t, {**({'R1': '10k'} if 'R1' in t else {}), r_: v}); chk('  and it is said', re.search(rf'(?m)^line \d: {r_}: .*(5k6|10k).*', o), o)
    o, _ = same('a second value in a notes column', 'Refs,Value,Notes\nR1,10k,Brown Black Black Red\nR2,47k,change to 100k for less gain\nC1,100n,104\nR3,100,was 5k6\nR4,10k,12k\nC6,470nF,u47\n', {'R1': '10k', 'R2': '47k', 'C1': '100n', 'R3': '100', 'R4': '10k', 'C6': '470n'}, '.csv'); chk('  and it is said', '\nline 3: R2: ' in '\n' + o and '100k' in o and 'line 5: R3: ' in o and 'line 6: R4: ' in o and 'line 2' not in o and 'line 7' not in o, o)
    for sep in (' ', '   '): o, _ = same(f'`5mm R5` is a lead spacing ({sep!r})', f'C1{sep}470uF 35V\nC2{sep}0.1uF 50V 5mm R5\nC3{sep}10uF/63V\n', {'C1': '470u', 'C2': '0.1u', 'C3': '10u'}); chk('  and it is said', 'R5 taken as a lead spacing' in o, o)
    o, _ = same('a remark in its own column names a part that is not in the list', 'Ref   Value   Qty   Notes\nR1    10k     1     in parallel with R99\n', {'R1': '10k'}); chk('  said', 'line 2: R99 ' in o, o)
    o, _ = same('a ref alone in another column is no part, but said', 'Ref,Value,Qty,Mates\nJ1,XLR,1,P7\nR1,10k,1,\n', {'J1': 'XLR', 'R1': '10k'}, '.csv'); chk('  said', 'line 2: ' in o and 'P7' in o, o)
    same('a cell that holds the column mark itself', 'Ref,Value,Notes\nR1,10k,a | b | c | near R99\n', {'R1': '10k'}, '.csv')
    for t in ('Value  Reference\n47     R1\n10k    R2\n', '1 47 R1\n1 10k R2\n', 'Qty Value Reference\n1 47 R1\n1 10k R2\n'): same(f'a plain number before its ref: R1 is no unit {t[:9]!r}', t, {'R1': '47', 'R2': '10k'})
    for t, w_ in (('R1 10k or 22k', '22k'), ('C1 220nF or 4,7 nf', '4,7nf'), ('R1 10k 22 kohm', '22kohm'), ('R1    1    change to 330 k for less gain', '1 or'), ('R1    1    for +4dBu, 1k5 for -10dBV', '1 or'), ('R1    1    - 330k', '1 or'), ('R1    220 M    or 4.7 kohm', '4.7kohm'), ('R1    15 ohm    - 100 kohm', '100kohm'), ('R1 10k and 22k', '22k'), ('R1 10k 1% 22k', '22k'), ('R1   10k   22k', '22k'), ('R1   Resistor 1k   10k', '10k'), ('C1 100n E2 47u', 'E2'), ('C1 100n E2-5 47u', 'E2'), ('C1 100n 5mm R5 47', 'R5'), ('C1 100n film R5', 'R5'), ('R1 10k use R2 22k', 'R2')): refused(f'control: {t!r}', t + '\n', ('R1', 'C1'), say=[w_])
    for t, w_ in (('Ref,Value,Qty\nR1,10k,R2\n', 'R2'), ('Ref,Value,Notes,Price\nR1,10k,R2,22k\n', 'R2'), ('Ref,Value,Notes,Price\nR1,10k,R2,22k\nR2,47k,,\n', 'R2'), ('Ref,Value,Notes\nQ1,BC550,Q2 BC560\n', 'Q2'), ('Ref,Value,Notes\nR1,0805,10k\n', '10k'), ('refs,value_effective,value_as_printed\nR1,4K22,10K\n', '4K22'), ('Ref,Value,Alternative\nR1,10k,22k\n', '22k'), ('Ref,Value,Notes\nR1,1%,10k\n', '10k'), ('Ref,Value\nR1,10k,R2,22k\n', 'R2'), ('Ref,Value,Notes\nC1,100u,C43 100 uF\n', 'C43'), ('Ref,Value,Notes\nR1,100,and R42 10 k\n', 'R42')): refused(f'control under a header: {t!r}', t, ('R1', 'C1', 'Q1'), '.csv', line=2, say=[w_])
    rc, o, got, _ = parse('Id;Designator;Footprint;Quantity;Designation\n1;"R1,R2";R_Axial_DIN0207;2;10k\n', '.csv'); chk('no value column in the header: rc 1, a readable message', rc == 1 and not got and 'R1 R2: no value under the header; is it 10k?' in o and ':  or' not in o, o)

    # a second row for the heatsink, socket or screws of a part is no second value; a real second value still is
    HEAT = 'Reference     Value     Qty   Description\nQ6            2N6488    1     NPN power transistor\nU1            TL072     1     Dual op-amp\n'
    for n_, row in (('ref and word in one cell', 'Q6 heatsink   13 K/W    1     Heatsink TO220\n'), ('word in the value cell', 'Q6            Heat sink TO220   1   Clip-on\n'), ('socket', 'U1            8 pins socket     1     DIL\n'), ('without header', None)):
        t = HEAT + row if row else 'Q6   2N6488   1   NPN\nU1   TL072   1   Dual op-amp\nQ6 heatsink   13 K/W   1\n'
        rc, o, got, rows = parse(t); chk(f'mechanical second row: {n_}', rc == 0 and got == {'Q6': '2N6488', 'U1': 'TL072'} and 'mechanical' in o, f'rc={rc} got={got} out={o!r}')
    rc, o, got, _ = parse(HEAT.split('Q6')[0] + 'Q6 heatsink   13 K/W    1     Heatsink TO220\nQ6            2N6488    1     NPN\n'); chk('mechanical row first', rc == 0 and got == {'Q6': '2N6488'}, f'rc={rc} got={got} out={o!r}')
    rc, o, got, _ = parse(HEAT + 'Q6            BD139 with heatsink   1\n'); chk('mechanical: another type with a heatsink is a second value: rc 1', rc == 1 and 'FAIL Q6: two values' in o, o)
    rc, o, got, _ = parse('Reference     Value     Qty\nCN2           DIL socket 2x8   1\n'); chk('mechanical: a part that is a socket stays a part', rc == 0 and got == {'CN2': 'DIL socket 2x8'}, f'{got} {o}')
    # test pins: the printed count is that of the bag; the CSV counts the refs, or `bom-diff` FAILs on a qty nobody can mend. Any other part: the printed count stays and bom-diff shows it
    rc, o, got, rows = parse('Reference     Value     Qty   Description\nTP1, TP2                7     Test pin\nR1, R2        10k       3     Resistor\n'); q = {x['refs']: x['qty'] for x in rows}
    chk('test pins: qty = the refs, the printed 7 is said', rc == 0 and q == {'TP1 TP2': '2', 'R1 R2': '3'} and 'printed qty 7' in o and 'printed qty 3' in o, f'{q} {o}')

    src = os.path.join(td, 'same.csv')
    with open(src, 'w') as f:
        f.write('Ref,Value\nR1,10k\n')
    rc, o = run('bom-parse', src, '-o', src)
    with open(src) as f:
        same_content = f.read()
    chk('the output may not overwrite the parts list', rc == 1 and 'FAIL' in o and same_content == 'Ref,Value\nR1,10k\n', o)
    rc, o, got, _ = parse('nothing here\n'); chk('no part at all: rc 1', rc == 1 and 'FAIL' in o, o)
    rc, o = run('bom-parse', os.path.join(td, 'none.txt'), '-o', os.path.join(td, 'x.csv')); chk('missing input file: rc 1, no traceback', rc == 1 and 'FAIL' in o and 'Traceback' not in o, o)

    parse(REF_FIRST, '.txt', '--board', 'MAIN'); net = os.path.join(td, 'n.net'); bom = os.path.join(td, 'BOM.csv')
    with open(net, 'w', encoding='utf-8') as f:
        f.write('.section MAIN 1\nR1 R 10k 1=A 2=B\nR2 R 10k 1=A 2=B\nR5 R 10k 1=A 2=B\nR6 R 6k8 1=A 2=B\nR7 R 6k8 1=A 2=B\nC1 C 10n 1=A 2=B\nC2 C 2n2 1=A 2=B\nC3 C_BP 47u 1=A 2=B\n')
    ign = os.path.join(td, 'scope.tsv')
    with open(ign, 'w', encoding='utf-8') as f:
        f.write('R10-R50 supply\nC40-C46 supply\nD1-D4 supply\nU1-U3 supply\nT1 not modelled\n')
    rc, o = run('bom-diff', net, bom, '--board', 'MAIN', '--ignore-file', ign); chk('bom-diff reads the CSV and PASSes', rc == 0 and 'PASS' in o and 'ignored=27' in o, o)
    with open(net, 'a', encoding='utf-8') as f:
        f.write('R51 R 1k 1=A 2=B\n')
    rc, o = run('bom-diff', net, bom, '--board', 'MAIN', '--ignore-file', ign); chk('bom-diff still FAILs on a netlist part the list does not hold', rc == 1 and 'R51' in o, o)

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
