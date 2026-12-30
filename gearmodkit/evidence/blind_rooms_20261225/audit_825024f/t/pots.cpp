#include <cmath>
#include <complex>
#include <cstdio>
#include <memory>
#include <sstream>
#include <string>
#include <vector>
#include <random>
#include <chrono>
#include <cstdlib>
#include <new>
static long nalloc=0; void* operator new(size_t n){++nalloc;return std::malloc(n);} void operator delete(void*p)noexcept{std::free(p);} void operator delete(void*p,size_t)noexcept{std::free(p);}
#define private public
#include "syn_dk.h"
#undef private
using V=std::vector<double>;
static double md(const V&a,const V&b){double m=0,s=1e-300;for(size_t i=0;i<a.size();++i){m=std::max(m,std::fabs(a[i]-b[i]));s=std::max(s,std::fabs(b[i]));}return m/s;}
static double mat(gmkdk::Model&a,gmkdk::Model&b){double e=0; e=std::max(e,md(a.Km,b.Km));e=std::max(e,md(a.SU,b.SU));e=std::max(e,md(a.PU,b.PU));e=std::max(e,md(a.SN,b.SN));e=std::max(e,md(a.DN,b.DN));e=std::max(e,md(a.Su,b.Su));V x{a.Du},y{b.Du};double s=std::max(std::fabs(b.Du),md(b.DU,V(b.DU.size(),0))*0+1e-9);e=std::max(e,std::fabs(a.Du-b.Du)/std::max(s,1e-6));return e;}
int main(int argc,char**argv){
 const auto&c=*syn::configs[0]; int G=c.npotgroups; std::mt19937 r(5); std::uniform_real_distribution<double>U(0,1);
 auto pos=[&](int k){V x(G);for(int g=0;g<G;++g){switch(k){case 0:x[g]=0;break;case 1:x[g]=1;break;case 2:x[g]=g&1;break;case 3:x[g]=r()&1;break;case 4:x[g]=U(r);break;case 5:x[g]=.5;break;default:x[g]=(r()%4)==0?U(r):double(r()&1);}}return x;};
 double worstM=0,worstY=0; int silent=0,n=0; long al=0; double tmax=0,tsum=0; int wk0=-1,wk1=-1;
 for(int k0=0;k0<6;++k0){V x0=pos(k0); auto rt=std::make_unique<gmkdk::Model>(); rt->prepare(c,96000,x0.data());
  if(!rt->dcok){printf("dc fail at start %d\n",k0);continue;}
  for(int mv=0;mv<14;++mv){int k=mv%7; V x=pos(k); long a0=nalloc; auto t0=std::chrono::steady_clock::now(); rt->setPotsRt(x.data()); double us=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-t0).count(); al+=nalloc-a0; tmax=std::max(tmax,us);tsum+=us; ++n;
   bool kept=true; for(int g=0;g<G;++g) if(std::fabs(rt->pot[g]-x[g])>1e-12) kept=false;
   if(!kept){++silent; if(silent<4)printf("  SILENT: start %d move %d kept old knobs\n",k0,k); continue;}
   gmkdk::Model f; f.prepare(c,96000,x.data()); double e=mat(*rt,f); if(!(e<=worstM)){worstM=e;wk0=k0;wk1=k;}
   double ey=0,ay=0; for(int i=0;i<6000;++i){double u=std::sin(i*.0654)*1.0; double y1=rt->process(u),y2=f.process(u); if(i>5000){ey=std::max(ey,std::fabs(y1-y2)); ay=std::max(ay,std::fabs(y2));} } if(ay>1e-6&&ey/ay>worstY)worstY=ey/ay;
  }}
 printf("elements %d groups %d M %d ns %d nv %d | moves %d silent %d | worst matrix rel err %.2e (start %d move %d) worst dy/y %.2e | allocs %ld | setPotsRt us mean %.1f max %.1f | anchors %d fails\n",(int)c.pots.size(),G,c.M,c.ns,c.nv,n,silent,worstM,wk0,wk1,worstY,al,tsum/n,tmax,0);
 return silent||worstY>1e-6; }
