import sys; sys.path.insert(0,'/home/claude/scratchR/'+sys.argv[1]+'/gearmodkit/kit/tools')
from gmk import specs as S
C='''Frequency response: 20 Hz - 20 kHz, 1 dB
Frequency response: 20 Hz - 20 kHz ±0.5 dB, ref 1 kHz
Frequency response: 15.000 Hz ±1 dB
Frequency response: 20 to 20.000 Hz ±1 dB
Frequency response: 10.000 Hz - 20.000 kHz ±1 dB
Frequency response: 20 Hz - 20 kHz up 1 dB at 20 kHz
Frequency response: 1 dB up at 10 kHz
Frequency response: -1 dB down at 20 kHz
Frequency response: down 3 dB at 10 Hz and 50 kHz
Frequency response: 3 dB down points 10 Hz and 50 kHz
Frequency response: 20 Hz - 20 kHz, not more than 2 dB down
Frequency response: -3 dB 10 Hz - 50 kHz, -1 dB 20 Hz - 20 kHz
Frequency response: 20 Hz - 20 kHz (-1 dB), 5 Hz - 100 kHz (-3 dB)
Frequency response: 20 Hz - 20 kHz +0.1/-0.3 dB
Frequency response: 20 Hz - 20 kHz ±1 dB, THD 0.1 % at 2 dB below clip
Bandwidth: 3 dB, 5 Hz - 100 kHz
Gain: 40 dB (±0.5 dB)
Gain: 20 dB to 60 dB in 5 dB steps
Gain: 60 dB max, 20 dB min
Gain: 60 dB / 40 dB
Gain: +10 dB with 20 dB pad
Gain: 0 dB to 60 dB, pad -20 dB
Maximum gain: 60 dB at 1 kHz
Maximum gain: 65 dB, stepped
Maximum gain: more than 60 dB
Product gain: 60 dB
Maximum output level: +26 dBu (balanced, 600 ohms)
Maximum output level: +24 dBm into 600 ohm
Maximum output level: +24 dBm into 150 ohm
Maximum output level: +24 dBm (600Ω)
Maximum output level: +21 dBu / +19 dBV
Maximum output level: better than +24 dBu
Maximum input level: +21 dBu, 1% THD+Noise
Maximum output level: +22 dBu, THD+N 0.1%
Maximum output level: +27 dBu at 1 dB compression
Maximum output level: +24 dBu -0/+1 dB
THD: 0.05 % typical, 0.1 % maximum
THD: less than 0.05% 20 Hz to 20 kHz at +20 dBu output
THD: no more than 0.5%
THD: 0.5 % (3rd harmonic dominant)
THD: < 0.1% at +4 dBu, 30 Hz-15 kHz
THD: 0.1% at 1 kHz with 10 dB of headroom
THD: 0.1 - 0.5 %
THD+N: 0.003% at 1 kHz, 22 Hz - 22 kHz bandwidth, +20 dBu out
Harmonic distortion: 0.2% at 40 Hz, +10 dBm output'''
for l in C.splitlines():
    r=[]; miss=[]
    try:
        for lab,v in S._statements(l): r+=S._read(lab,v,miss) if sys.argv[1]=='new2' else S._read(lab,v)
    except Exception as e: r=[repr(e)]
    print(l,'   [not drafted]' if miss else '   [SILENT]' if not r else ''); [print('     ->',(x[0],*x[3:],'GUESS' if 'ĐOÁN' in x[2] else '') if isinstance(x,tuple) else x) for x in r]
