#include "orc_dk.h"
#include <cstdio>
#include <cstdlib>
int main(int,char**v){ gmkdk::Model m; m.prepare(*orc::configs[0],atof(v[1]),nullptr); int nv=m.nv; std::vector<double> a(nv),c(nv),J(nv*nv); FILE*f=fopen(v[2],"rb"),*g=fopen(v[3],"wb"); while(fread(a.data(),8,nv,f)==size_t(nv)){m.eval(a.data(),c.data(),J.data());fwrite(c.data(),8,nv,g);} fclose(g); }
