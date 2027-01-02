# probe_gain.py : level of the plugin Engine over time after start, at given knob values (diagnosis of audit-4b gain -13 dB)
import sys,importlib.util,numpy as np
s=importlib.util.spec_from_file_location('d','dsp/tools/diagnostics.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
for st in ({},{'pot_R1':0,'pot_R23':1},{'pot_R1':0,'pot_R23':1,'config':5},{'pot_R1':0,'pot_R23':1,'pot_R55':1,'pot_R56':1,'config':4}):
    p=m.Probe('dsp',st); h=p.create(48000.); n=96000; a=0.7746*2**.5*10**(-30/20)/.123
    y=p.process(h,(a*np.sin(2*np.pi*1000*np.arange(n)/48000)).astype('f4')[:,None])[:,0]*20
    print(st,[(t,round(20*np.log10(np.sqrt(np.mean(y[int(t*48):int(t*48)+480]**2))/.7746)+30,2)) for t in (20,100,200,400,800,1500,1980)]); p.free(h); p.close()
