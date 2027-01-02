#include "orc_dk.h"
#include <cstdio>
#include <cstdlib>
int main(int,char**v){ gmkdk::Model m; m.prepare(*orc::configs[0],atof(v[1]),nullptr); int nv=m.nv; std::vector<double> a(nv),c(nv),J(nv*nv); FILE*f=fopen(v[2],"rb"),*g=fopen(v[3],"wb"); while(fread(a.data(),8,nv,f)==size_t(nv)){ m.luValid=false; bool ok=m.newton(a.data(),60,1e-10); if(!ok){m.v=m.vdc;m.luValid=false;ok=m.newton(a.data(),300,1e-10,true);} m.eval(m.v.data(),c.data(),J.data()); if(!ok){for(auto&q:c)q=NAN;m.v=m.vdc;} fwrite(c.data(),8,nv,g);} fclose(g); }