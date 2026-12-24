#include GEAR
#include <cstdio>
#include <cmath>
#include <ctime>
#include <vector>
#include <immintrin.h>
static double cpu(){timespec t;clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t);return t.tv_sec+1e-9*t.tv_nsec;}
int main(){ const double fs=96000; const int B=96000; const unsigned base=_mm_getcsr();
 for(int sig=0;sig<2;++sig){ static gmkdk::Model m[2]; double best[2][8]; for(auto&r:best)for(double&x:r)x=1e9; long sub[8]={}; double dmax=0;
  std::vector<double> y[2]; for(auto&q:y)q.resize(8*B);
  for(int rep=0;rep<5;++rep)for(int z=0;z<2;++z){ _mm_setcsr(z?base|0x8040u:base); m[z].prepare(*NS::configs[0],fs,nullptr); m[z].setRtMode(true);
   for(int s=0;s<8;++s){double t=cpu(); for(int i=0;i<B;++i){ double x=s==0?0.3*std::sin(2*M_PI*1000*i/fs): (sig? 1e-310:0.0); y[z][size_t(s)*B+i]=m[z].process(x);} t=cpu()-t; if(t<best[z][s])best[z][s]=t;
    if(!z&&!rep){ for(double v:m[z].s)sub[s]+=std::fpclassify(v)==FP_SUBNORMAL; for(auto&st:m[z].subStages)for(double v:st.s)sub[s]+=std::fpclassify(v)==FP_SUBNORMAL; } } _mm_setcsr(base);}
  for(size_t i=0;i<y[0].size();++i)dmax=std::max(dmax,std::fabs(y[0][i]-y[1][i]));
  std::printf("%s tail: CPU%% per second (1 s sine, then 7 s) no-FTZ:",sig?"1e-310":"silence");for(double v:best[0])std::printf(" %.2f",v*100);std::printf(" | FTZ:");for(double v:best[1])std::printf(" %.2f",v*100);std::printf(" | subnormal states:");for(long v:sub)std::printf(" %ld",v);std::printf(" | max|dy| %.1e V\n",dmax);} }
