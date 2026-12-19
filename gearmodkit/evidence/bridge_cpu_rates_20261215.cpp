#include "DspCore.h"
#include <chrono>
#include <cstdio>
int main(){ for(double sr: {48000.0,96000.0,192000.0}) for(float amp: {0.05f,1.0f}){ static vdl_comp::Engine e; e.prepare(sr); float l[64],r[64]; float* ch[]{l,r}; float p[vdl_comp::kParamCount];
 for(int k=0;k<vdl_comp::kParamCount;++k)p[k]=vdl_comp::kDefault[k]; if(vdl_comp::kParamCount>5)p[5]=1;
 double ph=0; auto t0=std::chrono::steady_clock::now(); int N=int(sr*2/64);
 for(int j=0;j<N;++j){for(int i=0;i<64;++i){l[i]=r[i]=amp*std::sin(ph);ph+=2*M_PI*1000/sr;} e.process(ch,2,64,p,false);}
 double t=std::chrono::duration<double>(std::chrono::steady_clock::now()-t0).count()/2*100; auto&m=e.block.runtime.model.dk_[0][e.block.runtime.model.cfg_];
 std::printf("host %.0f amp %.2f: %.1f %% core | it/solve %.2f max %ld fails %ld nv %d ns %d\n",sr,amp,t,double(m.iters)/m.samples,m.maxit,m.fails,m.nv,m.ns);}}
