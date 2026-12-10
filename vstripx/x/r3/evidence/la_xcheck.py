# LA502 Sch Rev 2.1 (s-1..3, transcribed by eye 2026-12-10) vs VtrcLa502Constants.h
import re,sys
sch={'C1':470e-12,'C2':470e-12,'C3':47e-12,'T1':1,'R1':12e3,'R2':22e3,'R3':1e3,'R4':1e3,'R5':100e3,'C4':47e-12,'R6':100e3,'P1':4.7e3,'R7':47,'C5':1000e-6,
'R8':12,'R9':12,'R10':12,'R11':12,'R12':12,'R13':12,'R14':12,'R16':4.7e3,'T2':2,'R17':1e3,'C6':1e-6,'R18':1e3,
'P2':100e3,'R19':2.2e6,'R21':47e3,'C14':470e-12,'R20':470,'C13':100e-6,'R22':2.2e3,'C15':10e-6,'C16':22e-9,'R23':2.2e6,'R24':68e3,'R25':68e3,
'R26':10e3,'R27':10e3,'R28':4.7e3,'R29':100e3,'C17':100e-9,'R31':100e3,'R30':100e3,'C18':220e-9,'R32':2.2e6,'P3':2.2e3,'R33':1e3,
'R36':4.7e3,'P5':10e3,'R38':4.7e3,'C27':1e-6,'R37':10e3,'P4':2.2e3,'C28':1e-6,'R39':130,'R40':82,'R41':39,'R42':27,'R43':22,'R44':470,
'R34':1,'R35':1,'C23':330e-6,'C24':330e-6}
for c in ['C7','C8','C9','C10','C11','C12','C19','C20','C21','C22','C25','C26']: sch[c]=100e-9
h={m[0]:float(m[1]) for m in re.findall(r'constexpr double (\w+)\s*=\s*([-\d.e+]+);',open(sys.argv[1]).read())}
bad=[k for k in sch if k not in h or abs(h[k]-sch[k])>1e-9*max(1,abs(sch[k]))]
extra=[k for k in h if k not in sch]
print(f'schematic parts {len(sch)} | header consts {len(h)} | mismatch {bad} | header-only {extra} | schematic-only {[k for k in sch if k not in h]}')
