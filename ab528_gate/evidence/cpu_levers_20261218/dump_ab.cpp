#include <cstdio>
#include <cstdlib>
#include <vector>
#include <cmath>
#include <algorithm>
#include <cstring>
#include <limits>
#include <array>

#include "ab528_dk.h"
int main(int c,char**v){ gmkdk::Model m; m.prepare(*ab528::configs[atoi(getenv("CFG"))],atof(v[1]),nullptr); int nv=m.nv; FILE*k=fopen(v[2],"wb");
 double h[2]={double(nv),double(m.ns)}; fwrite(h,8,2,k); fwrite(m.Km.data(),8,nv*nv,k); fwrite(m.vdc.data(),8,nv,k);
 std::vector<double> J(nv*nv),cu(nv); m.eval(m.vdc.data(),cu.data(),J.data()); fwrite(cu.data(),8,nv,k); fwrite(J.data(),8,nv*nv,k); FILE*mf=fopen("mats","wb"); for(auto*a:{&m.SU,&m.SN,&m.DU,&m.DN,&m.PU})fwrite(a->data(),8,a->size(),mf); fclose(mf);
 for(int a=3;a<c;++a){ m.prepare(*ab528::configs[atoi(getenv("CFG"))],atof(v[1]),nullptr); FILE*f=fopen(v[a],"rb"); double u; long t=0; while(fread(&u,8,1,f)==1){ m.process(u); if(++t>20000&&t%11==0){ m.eval(m.v.data(),cu.data(),J.data()); fwrite(m.v.data(),8,nv,k); fwrite(cu.data(),8,nv,k); fwrite(J.data(),8,nv*nv,k);} } fclose(f);} fclose(k); }