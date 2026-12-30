import sys; sys.path.insert(0,'/home/claude/scratchR/new2/gearmodkit/kit/tools')
from gmk import specs as S
def show(t):
    print('-----'); print(t); 
    try: b=S._bench(t)
    except Exception as e: print('EXC',repr(e)); return
    for r in b[0]: print('   =>',r)
    print('   lost',b[1])
show("Input=1kHz-0.4VAC, SPEED on 30\nTP1 = 1.4 VAC\nNow set the generator to 10 kHz\nTP2 = 3.0 VAC")
show("Input=1kHz-0.4VAC, SPEED on 30\nTP1 = 1.4 VAC\nSPEED on 7.5, BIAS off\nTP2 = 3.0 VAC")
show("Input = 1kHz 1VAC p-p\nTP1 = 1.4 VAC")
show("Input signal 1 kHz, 0.4 VAC\nTP1 = 1.4 VAC at 10 kHz")
show("Input signal 1 kHz, 0.4 VAC\nTP1 = 1400 mVAC\nTP3-5 = 2 VAC\nTP 7 = 2,5 VAC\nTP8 = 1,234 VDC\nTP9 = 1.5 VRMS")
show("Input signal 1 kHz, 0.4 VAC\n\nWith no signal\nTP1 = 0.01 VAC")
show("Generator off. Input shorted, 1 kHz filter in, 0 dBu ref\nTP1 = 1.4 VAC")
show("Test Point  Voltage\nA   -15 VDC\nB   +48 VDC\nR1   3 VDC\nAC   120 VAC\nTP1  5 V DC\nCT  0 VDC")
show("| Conditions | Output voltage (VAC) |\n| input 1 kHz, 0.4 VAC, pot 10 | 9.2V |\n| pot 5 | 4.6V |\n| pot 0, input 1kHz 0.1VAC | 1V |")
show("| Conditions | Output voltage (VAC) | Gain |\n| input 1 kHz, 0.4 VAC | 9.2V | 27 dB |\n| level 1 VAC | 4.6V | 1 |")
def sp(t):
    r=[]
    for l,v in S._statements(t): r+=S._read(l,v)
    print('-----');print(t); [print('   =>',x) for x in r]
sp("THD: 0.05% at 1 kHz, +4 dBu, output impedance 50 ohm")
sp("THD: 0.05% at +20 dBu output, input at +4 dBu")
sp("Distortion: 0.3% at 1 kHz, 30 dB gain, output +10 dBm\n  Output of +18 dBm with no greater than 0.3% T.H.D.")
sp("THD: 0.1% at +10 dBV output")
sp("THD: 0.1% at 1.2 V output")
sp("THD: 0.1% at -10 dBu out, 1% at +20 dBu in")
sp("THD: 0.1% 10 dB below maximum output of +24 dBu")
sp("THD: 0.1% at 3 dB below +24 dBu output")
sp("Output: Maximum output is +26dBu, noise -90 dBu out 0.1% THD")
sp("Maximum output level: -10 dBu to +4 dBu switchable")
sp("Maximum output level: +24 dBu, 1 dB below clip +25 dBu")
