#include "DspCore.h"
#include <cstdio>
#include <cstdlib>
using namespace vdl_comp; static CompRuntime rt;
int main(){ rt.prepare(48000); long tot[64]{};
 for(int cfg=0;cfg<13;++cfg) for(int pd=0;pd<2;++pd) for(int bias=0;bias<3;++bias) for(double f:{60.,1000.,5000.,15000.}) for(double l:{-6.,0.,6.}){
  if(f<1000&&l<0) continue;
  Targets t; t.model.usePots=true;t.model.pot[0]=bias*.5f;t.model.pot[1]=pd?1.f:.5f;t.model.pot[2]=pd?1.f:.15f;t.model.config=cfg; t.driveDb=0;
  rt.reset(); const int N=4800; std::vector<float>a(N),b(N); for(int i=0;i<N;++i){double A=pow(10,l/20);a[i]=A*sin(2*M_PI*f*i/48000);b[i]=.5*A*sin(2*M_PI*f*i/48000+1);}
  for(auto&m:rt.model.dk_[0][cfg].subStages){m.tkp.mx=0;m.tkp.fb=0;}
  for(int i=0;i<N;i+=480){float*io[2]={&a[i],&b[i]};rt.process(io,2,480,t);}
  int k=0; for(auto&m:rt.model.dk_[0][cfg].subStages){ if(m.tkp.mx>16||m.tkp.fb) printf("cfg%d drv%d bias%d f%g l%g stage%d max%d fallback%ld\n",cfg,pd,bias,f,l,k,m.tkp.mx,m.tkp.fb); ++k;}
 }
 for(int c=0;c<13;++c)for(auto&m:rt.model.dk_[0][c].subStages)for(int i=0;i<64;++i)tot[i]+=m.tkp.hh[i];
 for(int i=1;i<64;++i)if(tot[i])printf("%d:%ld ",i,tot[i]); puts(""); }
