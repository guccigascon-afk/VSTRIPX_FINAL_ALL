import sys,os,subprocess,re,numpy as np; HERE=os.path.dirname(os.path.abspath(__file__))+'/';R=os.path.abspath(HERE+'../..')+'/';sys.path.insert(0,R+'kit/tools')
from gmk.ospick import *
A=R+'kit/models/audio_std.lib';G=R+'kit/tools/gmk.py';J=R+'evidence/b5_jfetdi_20261216/';BS=R+'fixtures/bridge_suite/'
B={'--board':None,'--set':'','--close':'','--gnd':'0V,GND','--map':'','--models':A,'--load':'','--in':'IN','--out':'OUT','--rs':'0','--core':'on','--fit':'','--linearize':'','--ppc':'auto','--f':'1000'}
S='SW4?10=HI,RLY1?=LO,SW1=LO,RLY2?=LO,RLY3?=LO,P2=0.12039'
L='D3,D4,LD1,LD2,Q5,Q7'
C={'preamp':(HERE+'preamp7t.net',{'--map':HERE+'preamp7t_map.tsv'},(-20,-4,5.2)),'preampL':(HERE+'preamp7t.net',{'--map':HERE+'preamp7t_map.tsv','--linearize':L},(-20,-4,5.2)),
'jfetdi':(J+'VDL_JFETDI_R1.net',{'--map':J+'sync_map.tsv','--set':'SW1=LO,P1=0.5'},(-20,-6,6)),
'mp573':(R+'../mp573_gate/netlist/MP573_R2.net',{'--map':HERE+'mp573_map.tsv','--gnd':'GND,0V','--rs':'150','--load':'OUT_P,OUT_N=24k','--in':'IN_P,IN_N','--out':'OUT_P,OUT_N','--set':S},(4,18,24)),
'triode':(BS+'triode_12ax7.net',{'--map':BS+'sync_map.tsv','--models':BS+'models.lib'},(-20,-6,6))}
fs=48000;amp=lambda l:np.sqrt(2)*.7745966692*10**(l/20)
DUMP=r'''#include <cstdio>
#include <cstdlib>
#include <vector>
#include <cmath>
#include <algorithm>
#include <cstring>
#include <limits>
#include <array>

#include "orc_dk.h"
int main(int c,char**v){ gmkdk::Model m; m.prepare(*orc::configs[0],atof(v[1]),nullptr); int nv=m.nv; FILE*k=fopen(v[2],"wb");
 double h[2]={double(nv),double(m.ns)}; fwrite(h,8,2,k); fwrite(m.Km.data(),8,nv*nv,k); fwrite(m.vdc.data(),8,nv,k);
 std::vector<double> J(nv*nv),cu(nv); m.eval(m.vdc.data(),cu.data(),J.data()); fwrite(cu.data(),8,nv,k); fwrite(J.data(),8,nv*nv,k); FILE*mf=fopen("mats","wb"); for(auto*a:{&m.SU,&m.SN,&m.DU,&m.DN,&m.PU})fwrite(a->data(),8,a->size(),mf); fclose(mf);
 for(int a=3;a<c;++a){ m.prepare(*orc::configs[0],atof(v[1]),nullptr); FILE*f=fopen(v[a],"rb"); double u; long t=0; while(fread(&u,8,1,f)==1){ m.process(u); if(++t>20000&&t%11==0){ m.eval(m.v.data(),cu.data(),J.data()); fwrite(m.v.data(),8,nv,k); fwrite(cu.data(),8,nv,k); fwrite(J.data(),8,nv*nv,k);} } fclose(f);} fclose(k); }'''
def build(name,d,src,o='-O2'):
    net,op,lv=C[name];os.makedirs(d,exist_ok=True);r=emit_cmd(G,net,{**B,**op},d);assert r.returncode==0,r.stderr
    open(d+'/a.cpp','w').write(src);q=subprocess.run(['g++',o,'-fno-access-control','-std=c++17','-I'+d,d+'/a.cpp','-o',d+'/a'],capture_output=True,text=True);assert q.returncode==0,q.stderr[-1500:]
