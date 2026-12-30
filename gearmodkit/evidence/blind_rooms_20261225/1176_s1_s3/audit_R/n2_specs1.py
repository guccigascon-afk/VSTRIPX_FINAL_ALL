import sys; sys.path.insert(0,'/home/claude/scratchR/new2/gearmodkit/kit/tools')
from gmk import specs as S
C='''Maximum gain: 40 dB at 100 Hz, 60 dB at 1 kHz
Maximum output level: +24 dBu at 0.1% THD
Maximum output level: +18 dBu balanced, +12 dBu unbalanced
Maximum output level: 10 V RMS
Maximum input level: -10 dBV
Maximum input level: +20 dBu with pad, 0 dBu without pad
Maximum input level: +4 dBu to +24 dBu
Maximum input level: >= +20 dBu
Input level range: -20 to +10 dBu maximum
Maximum output level: 22 dBm (600 ohm), 24 dBu (10k)
Gain: -20 dB pad, +60 dB
Gain: 0 to -20 dB
Gain: ±15 dB
Gain: 40 dB ± 15 dB
Gain: variable from 20 dB
Gain: less than 60 dB
Gain: up to 60 dB
Gain: 50 dB (output pot at 7)
Gain at 10 kHz: 30 dB
Makeup gain: 20 dB
EQ gain: 12 dB
Input gain: -oo to +10 dB
Sidechain gain: 12 dB
Gain accuracy: 0.5 dB
Gain matching: 0.2 dB
Gain error: 0.1 dB
Channel gain difference: 1 dB
Voltage gain: 100
Gain: 26 dB unbalanced, 20 dB balanced
Gain: 60dB (66dB into high impedance)
Loss: 20 dB
Insertion gain: -6 dB
Frequency response: 20 Hz - 20 kHz, ±1 dB (EQ flat)
Frequency response: 20 Hz - 20 kHz, -3 dB at 100 kHz
Frequency response: 5 Hz - 100 kHz +0, -3 dB
Frequency response: 20 Hz - 20 kHz +1/-3 dB
Frequency response: +0.5 dB at 20 Hz, -1 dB at 20 kHz
Frequency response: 20-20k ±1 dB
Frequency response: 20 Hz ... 20 kHz (-1 dB)
Frequency response: flat to 20 kHz
Frequency response: DC to 100 kHz -3 dB
Frequency response: 10 Hz to 1 MHz -3 dB
Frequency response: 3 dB down at 15 Hz and 40 kHz
Frequency response: 20 Hz - 20 kHz, less than 1 dB down
Frequency response: 20 Hz - 20 kHz better than 0.5 dB
Bandwidth: 0.5 MHz
Bandwidth: 22 Hz - 22 kHz
Frequency response: ±1 dB 20 Hz - 20 kHz at 60 dB gain
THD: 0.01% at +4 dBu, 0.1% at +20 dBu
THD: 0.05% (1 kHz, 0 dBu in)
THD: -80 dB
THD: 0.5% at 10 dB gain reduction
THD: 0.3% @ 100 Hz, 0.1% @ 1 kHz
THD: < 1% up to +10 dBu
THD: 3% at onset of clipping +26 dBu
Distortion: 2nd harmonic 0.3%, 3rd harmonic 0.1%
Distortion: more than 1%
THD at -10 dBV: 0.1%
THD: 0.02% at 1.23 V
THD+N: 0.001% to 0.1% variable
Maximum output: +10 dBm at 1% THD into 600 ohms
Maximum input level: 2.5 V
Maximum input level: +12 dBu @ 3% THD
Maximum input level: 21 dBu minimum
Max output level @ 1 kHz: 26.5 dBu
Maximum input level: 0 dBFS = +18 dBu
Maximum output level: +24 dBu (THD < 0.5%) 20 Hz - 20 kHz'''
for l in C.splitlines():
    r=[]
    try:
        for lab,v in S._statements(l): r+=S._read(lab,v)
    except Exception as e: r=[repr(e)]
    print(l); [print('     ->',(x[0],*x[3:],'GUESS' if 'ĐOÁN' in x[2] else '') if isinstance(x,tuple) else x) for x in r]
