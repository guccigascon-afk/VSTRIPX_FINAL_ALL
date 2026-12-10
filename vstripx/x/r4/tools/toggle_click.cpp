// Toggle each bypass / SC position mid-stream (sine 1 kHz -12 dBFS, gain 6): max |dy| in the 50 ms after the toggle vs steady max |dy|
#include "Strip.h"
#include <cstdio>
#include <vector>
#include <cmath>
int main(int argc,char**argv){ double rate=argc>1?atof(argv[1]):44100;
 struct T{const char*n;int id;float v;}; T ts[]={{"byMp573",vtrc::byMp573,1},{"byLa502",vtrc::byLa502,1},{"byMu524",vtrc::byMu524,1},{"byTs500",vtrc::byTs500,1},{"byDriver",vtrc::byDriver,1},{"sc->Off",vtrc::scFilter,3},{"sc->90+6k",vtrc::scFilter,2}};
 for(auto&t:ts){ static vtrc::Engine e; float p[vtrc::parameterCount]; for(int i=0;i<vtrc::parameterCount;++i)p[i]=vtrc::kDefault[i]; p[vtrc::gain]=6; p[vtrc::compression]=0;
  if(t.id==vtrc::scFilter&&t.v==2)p[vtrc::scFilter]=0;
  e.prepare(rate,6); std::vector<float> l(256),r(256); float*ch[2]={l.data(),r.data()}; long n=0; double ph=0; double ymax=0,yprev=0,steady=0,after=0; long toggleAt=(long)(rate*1.0), end=(long)(rate*1.6);
  while(n<end){ if(n>=toggleAt) p[t.id]=t.v; for(int i=0;i<256;++i){ph+=2*M_PI*1000/rate; l[i]=r[i]=(float)(0.25*std::sin(ph));}
   e.process(ch,2,256,p,false);
   for(int i=0;i<256;++i){ double d=std::fabs(l[i]-yprev); yprev=l[i]; long k=n+i; if(k>rate*0.5&&k<toggleAt)steady=std::max(steady,d); if(k>=toggleAt&&k<toggleAt+(long)(rate*0.08))after=std::max(after,d);} n+=256; }
  std::printf("%-10s steady max|dy| %.4f  after toggle %.4f  ratio %.2f\n",t.n,steady,after,after/steady); }
}
