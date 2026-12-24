"""BOM của mnats Rev D v2.2 (PDF trang 3-4, cột: QTY VALUE DESCRIPTION DESIGNATION NOTES) -> BOM.csv của kit. bom-parse của kit không đọc được bảng này."""
import csv, re, subprocess, sys
pdf, out = sys.argv[1:3]
t = subprocess.run(['pdftotext','-layout','-f','3','-l','4',pdf,'-'],capture_output=True,text=True).stdout
rows, seen, skip = [], set(), []
for l in t.splitlines():
    c = re.split(r'\s{2,}', l.strip())
    if len(c) < 3 or not re.fullmatch(r'\d+', c[0]): 
        if l.strip(): skip.append(l.strip()[:90])
        continue
    i = next((k for k in range(2, len(c)) if re.fullmatch(r'(?:[A-Z]{1,2}\d+,?)+', c[k])), None)
    if i is None: skip.append(l.strip()[:90]); continue
    refs = [r for r in re.findall(r'[A-Z]+\d+', c[i]) if r not in seen]; seen |= set(refs)
    if refs: rows.append([' '.join(refs), re.sub(r' var$','',c[1]), len(refs), ' '.join(c[2:i]), 'mnats_revd_bom p.3-4'])
hand = [  # đọc bằng mắt từ hai bản vẽ của hãng
 ['T1','UTC O-12',1,'input transformer (UTC)','urei_r10743; mnats lists the copy C-3837-1'],
 ['T2','UA-5002',1,'output transformer (Universal Audio)','urei_r10743; mnats lists the copy EA-5002 / CM96731'],
 ['R1A R1B','600',2,'bridged-T input attenuator, two gangs','ua_manual_2002 Fig.2 (PDF 11)'],
 ['R2 R3','620',2,'bridged-T input attenuator','ua_manual_2002 Fig.2 (PDF 11)']]
rows = [r for r in rows if r[0] not in ('T1','T2')] + hand
with open(out,'w',newline='') as f:
    w = csv.writer(f); w.writerow(['refs','value_as_printed','qty','description','source']); w.writerows(rows)
print(len(rows),'rows'); print('not used:', *skip, sep='\n  ')
