#include <cmath>
#include <complex>
#include <cstdio>
#include <memory>
#include <sstream>
#include <string>
#include <vector>
#include <cstdlib>
#include <new>
#include <algorithm>
#include <cstring>
static long nalloc=0; void* operator new(size_t n){++nalloc;return std::malloc(n);} void operator delete(void*p)noexcept{std::free(p);} void operator delete(void*p,size_t)noexcept{std::free(p);}
#define private public
#include "syn_dk.h"
#undef private
using V=std::vector<double>;
static unsigned long long h=1469598103934665603ull; static void H(double y){unsigned long long b;std::memcpy(&b,&y,8);h=(h^b)*1099511628211ull;}
int main(){ const auto&c=*syn::configs[0]; int G=c.npotgroups;
 for(int m=0;m<4;++m){ V x(G); for(int g=0;g<G;++g)x[g]=.1+.8*((g*7+m*3)%10)/9.; auto a=std::make_unique<gmkdk::Model>(); a->prepare(c,96000,x.data()); for(int i=0;i<3000;++i)H(a->process(std::sin(i*.07)*(1+m))); V z(G,.3); a->setPotsRt(z.data()); for(int i=0;i<3000;++i)H(a->process(std::sin(i*.07)*(1+m)));
  auto l=std::make_unique<gmkdk::Model>(),r=std::make_unique<gmkdk::Model>(); l->prepare(c,96000,x.data()); r->tblShare=l.get(); r->prepare(c,96000,x.data()); for(int i=0;i<2000;++i){double p,q; l->processStereo(*r,std::sin(i*.07),std::cos(i*.05),p,q);H(p);H(q);} }
 printf("mid-range hash %016llx\n",h);
 double w=0,wd=0,wi=0; for(int k=0;k<6;++k){ V x(G); for(int g=0;g<G;++g)x[g]=k==0?0:k==1?1:k==2?(g&1):k==3?!(g&1):k==4?(g%3==0?0:.5):(g%3==1?1:.01);
  auto a=std::make_unique<gmkdk::Model>(),b=std::make_unique<gmkdk::Model>(); a->prepare(c,96000,x.data()); b->prepare(c,96000,x.data()); if(!a->dcok){printf("dc fail %d\n",k);continue;} b->rebuild(2*96000.0); b->buildLinear(); b->luValid=false; b->resetStatesToDC(); 
  double ey=0,ay=1e-9,id=0; for(int i=0;i<4000;++i){double p=a->process(0),q=b->process(0); id=std::max(id,std::fabs(p-a->ydc)); (void)q;} for(int i=0;i<6000;++i){double u=2*std::sin(i*.0654),p=a->process(u),q=b->process(u); ey=std::max(ey,std::fabs(p-q));ay=std::max(ay,std::fabs(q));} w=std::max(w,ey); wd=std::max(wd,std::fabs(a->ydc-b->ydc)); wi=std::max(wi,id); if(a->fails||b->fails)printf("fails %d: %ld %ld\n",k,a->fails,b->fails);}
 printf("pots at ends, against an exact rebuild: worst |dy| %.2e worst |d op point| %.2e worst idle drift %.2e\n",w,wd,wi);
#ifdef INNER
 { V x(G,.4); long bad=0; gmkdk::Model a; gmkdk::InnerSteps b; a.prepare(c,96000,x.data()); b.prepare(c,96000,x.data()); for(int i=0;i<4000;++i){double u=3*std::sin(i*.09); if(i==2000){V z(G,.7);a.setPotsRt(z.data());b.setPotsRt(z.data());} double p=a.process(u),q=b.process(u); bad+=std::memcmp(&p,&q,8)!=0;}
  gmkdk::InnerSteps s,t; s.steps=t.steps=5; s.prepare(c,96000,x.data()); t.model.tblShare=&s.model; t.prepare(c,96000,x.data()); long n0=nalloc; double mx=0; for(int i=0;i<4000;++i){ if(i%500==0){V*z=nullptr;(void)z; x[0]=.2+.1*(i/500); s.setPotsRt(x.data()); t.setPotsRt(x.data());} if(i==3000){s.resetStatesToDC();t.resetStatesToDC();} double p,q; s.processStereo(t,3*std::sin(i*.09),1e9*(i%997==0),p,q); s.process(.1); mx=std::max(mx,std::fabs(p)); if(!std::isfinite(p)||!std::isfinite(q))++bad;}
  printf("InnerSteps off: %ld samples differ from Model or not finite; on: allocations %ld, max |y| %.3g, fails %ld %ld\n",bad,nalloc-n0,mx,s.model.fails,t.model.fails);}
#endif
}
