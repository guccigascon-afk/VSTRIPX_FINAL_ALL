// rob.cpp mode cfg out : moving pots, mono, reset, NaN, block sizes, allocation. Build once per DSP dir.
#include "DspCore.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <vector>
static volatile bool armed=false; static long na=0,nf=0;
extern "C" void* __real_malloc(size_t); extern "C" void __real_free(void*);
extern "C" void* __wrap_malloc(size_t n){ if(armed)++na; return __real_malloc(n);} extern "C" void __wrap_free(void*p){ if(armed)++nf; __real_free(p);}
void* operator new(size_t n){ if(armed)++na; return __real_malloc(n);} void operator delete(void*p) noexcept { if(armed)++nf; __real_free(p);} void operator delete(void*p,size_t) noexcept { if(armed)++nf; __real_free(p);}
void* operator new(size_t n,std::align_val_t a){ if(armed)++na; return aligned_alloc(size_t(a),(n+size_t(a)-1)/size_t(a)*size_t(a));} void operator delete(void*p,std::align_val_t) noexcept { if(armed)++nf; __real_free(p);} void operator delete(void*p,size_t,std::align_val_t) noexcept { if(armed)++nf; __real_free(p);}
using namespace vdl_comp; static CompRuntime rt[2];
int main(int c,char**v){ (void)c; const char* m=v[1]; const int cfg=atoi(v[2]); const int N=48000; Targets t; t.model.usePots=true; t.model.config=cfg; auto pots=[&](double a,double b,double o){t.model.pot[0]=float(a);t.model.pot[1]=float(b);t.model.pot[2]=float(o);}; pots(.5,.5,.15);
 std::vector<float> L(N),R(N); for(int i=0;i<N;++i){L[i]=float(.5*sin(2*3.14159265358979323846*997*i/48000.));R[i]=float(.3*sin(2*3.14159265358979323846*4001*i/48000.+1));}
 auto run=[&](CompRuntime& r,std::vector<float> a,std::vector<float> b,int blk,int nch,bool mv){ std::vector<float> o; armed=true; for(int i=0;i<N;i+=blk){ if(mv){ double p=i/double(N); pots(.5+.5*sin(12*p),.5+.5*sin(31*p+1),.5+.4*sin(19*p)); } float* io[2]={&a[i],&b[i]}; r.process(io,nch,std::min(blk,N-i),t);} armed=false; o=a; if(nch==2)o.insert(o.end(),b.begin(),b.end()); return o;};
 auto diff=[](const std::vector<float>&a,const std::vector<float>&b,size_t from=0){double w=0;for(size_t i=from;i<a.size();++i)w=std::max(w,double(std::abs(a[i]-b[i])));return w;};
 auto fails=[&](CompRuntime& r){long f=0;for(int s=0;s<2;++s)for(auto&x:r.model.dk_[s])f+=x.fails;return f;};
 rt[0].prepare(48000);
 std::vector<float> o;
 if(!strcmp(m,"pots")) o=run(rt[0],L,R,64,2,true);
 else if(!strcmp(m,"mono")) o=run(rt[0],L,R,64,1,false);
 else if(!strcmp(m,"blocks")){ o=run(rt[0],L,R,512,2,false); for(int b:{1,64,513}){ rt[1].prepare(48000); auto q=run(rt[1],L,R,b,2,false); printf("block %d vs 512: %.3g\n",b,diff(o,q)); } }
 else if(!strcmp(m,"reset")){ o=run(rt[0],L,R,64,2,false); rt[0].reset(); auto q=run(rt[0],L,R,64,2,false); printf("after reset vs fresh: %.3g\n",diff(o,q)); }
 else if(!strcmp(m,"nan")){ auto a=L,b=R; for(int i=5000;i<9000;i+=7){a[i]=NAN;b[i+3]=INFINITY;a[i+1]=1e30f;b[i+2]=-1e30f;} auto q=run(rt[0],a,b,64,2,false); bool ok=true; for(float x:q)ok&=std::isfinite(x); rt[1].prepare(48000); o=run(rt[1],L,R,64,2,false); double w=0; for(int i=N-4800;i<N;++i)w=std::max(w,double(std::abs(q[i]-o[i])));  printf("NaN/Inf/1e30 burst: finite %d, difference 0.8 s later %.3g\n",ok,w); }
 printf("%s cfg %d fails %ld alloc %ld free %ld\n",m,cfg,fails(rt[0]),na,nf);
 if(v[3][0]!='-'){FILE*f=fopen(v[3],"wb");fwrite(o.data(),4,o.size(),f);fclose(f);} }
