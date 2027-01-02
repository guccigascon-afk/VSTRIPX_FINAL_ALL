# HD1 as the kit's R + L: |Z| 23.19 ohm at 1 kHz and 4.83 ohm at 100 Hz (hd1_need.py, log 080)
import math
z1,z2=23.19,4.83; a1=(2*math.pi*1000)**2; a2=(2*math.pi*100)**2; L=math.sqrt((z1**2-z2**2)/(a1-a2)); print(f'L {L*1e3:.3f} mH  R {math.sqrt(z2**2-a2*L*L):.2f} ohm')
