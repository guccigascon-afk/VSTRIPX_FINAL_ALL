// harness: ./h cfg freq lvlL_dBFS N out.f32|- [mode: sine|two|music|sweep] [pD] [reps]
#include "DspCore.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
using namespace vdl_comp;
static CompRuntime rt;
__attribute__((noinline)) void hotrun(float* const* io,int nch,int n,const Targets& t){ rt.process(io,nch,n,t); }
int main(int c,char**v){
  const int cfg=atoi(v[1]); const double f=atof(v[2]), lv=atof(v[3]); const int N=atoi(v[4]); const char* out=v[5];
  const char* mode=c>6?v[6]:"sine"; const double pd=c>7?atof(v[7]):0.5; const int reps=c>8?atoi(v[8]):1; const int nch=c>9?atoi(v[9]):2;
  const double sr=48000; Targets t; t.model.usePots=true; t.model.pot[0]=0.5f;t.model.pot[1]=float(pd);t.model.pot[2]=pd>0.9?1.f:0.15f; t.model.config=cfg;
  rt.prepare(sr);
  const double A=std::pow(10,lv/20); std::vector<float> L(N),R(N);
  uint32_t rng=1; double lp=0;
  for(int i=0;i<N;++i){ double x,y; const double w=2*M_PI*f/sr;
    if(!strcmp(mode,"two")){ x=.5*A*(sin(2*M_PI*60*i/sr)+sin(2*M_PI*7000*i/sr)); y=.7*x; }
    else if(!strcmp(mode,"noise")){ rng=rng*1664525u+1013904223u; double n=(int32_t)rng/2147483648.0; lp+=0.3*(n-lp); double env=(i%9600)/9600.0; x=A*(1-env)*(lp*1.2+.4*sin(w*i)); y=x*.6; }
    else if(!strcmp(mode,"nan")){ x=A*sin(w*i); y=x; if(i%5000==777)x=NAN; if(i%7000==99)y=INFINITY; if(i%9000==50) x=1e9; if(i%11000==60) y=9000; }
    else if(!strcmp(mode,"step")){ x=(i/2000)%2?A:-A; y=-x; }
    else { x=A*sin(w*i); y=0.5*A*sin(w*i+1.0); }
    L[i]=x; R[i]=y; }
  std::vector<float> a,b; double best=1e9;
  for(int r=0;r<reps;++r){ a=L;b=R; if(r)rt.reset();
    auto t0=std::chrono::steady_clock::now();
    for(int i=0;i<N;i+=256){ float* io[2]={&a[i],&b[i]}; hotrun(io,nch,std::min(256,N-i),t);}    
    best=std::min(best,std::chrono::duration<double>(std::chrono::steady_clock::now()-t0).count()); }
  long it=0,fl=0,sm=0; for(int s=0;s<2;++s){auto& m=rt.model.dk_[s][cfg]; it+=m.iters;fl+=m.fails;sm+=m.samples;}
  bool bad=false; for(int i=0;i<N;++i) bad|=!std::isfinite(a[i])||!std::isfinite(b[i]);
  fprintf(stderr,"wall_us/spl %.4f cpu%% %.2f iters/solve %.3f fails %ld bad %d\n",best/N*1e6,best/N*sr*100,double(it)/std::max(sm,1l),fl,bad);
  if(strcmp(out,"-")){FILE*o=fopen(out,"wb");for(int i=0;i<N;++i){fwrite(&a[i],4,1,o);fwrite(&b[i],4,1,o);}fclose(o);} }
