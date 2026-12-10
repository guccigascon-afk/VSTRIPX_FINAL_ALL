// MP573 alone, kick program, per-call cycle histogram. usage: probe_kick <fs> <peak_dBFS> <gain_dB>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <vector>
#include <algorithm>
#include <x86intrin.h>
#include "preamp/Mp573Line.h"
int main(int argc,char**argv){ double fs=atof(argv[1]), pk=pow(10,atof(argv[2])/20), g=atof(argv[3]);
 vsx::Mp573Line m; m.prepare(fs,g); const double kVfs=13.794; unsigned s=7; double ph=0; const double beat=0.5; long n=(long)(fs*8);
 std::vector<unsigned> cy(n); long failsBefore=0;
 for(long i=0;i<n;++i){ double t=i/fs, tb=fmod(t,beat); ph+=2*M_PI*(45+55*exp(-tb/0.03))/fs; double x=pk*sin(ph)*exp(-tb/0.15)*std::min(1.0,tb/0.002);
  unsigned long long a=__rdtsc(); m.process(x*kVfs,m.xApplied); cy[i]=(unsigned)(__rdtsc()-a);} 
 std::vector<unsigned> c=cy; std::sort(c.begin(),c.end()); double mean=0; for(auto v:cy)mean+=v; mean/=n;
 printf("fs %.0f pk %s g %s: newton %ld iters/call %.2f fails %ld maxit %ld | cycles/sample mean %.0f p50 %u p99 %u p99.9 %u max %u\n",fs,argv[2],argv[3],m.model.samples,(double)m.model.iters/std::max(1L,m.model.samples),m.model.fails,m.model.maxit,mean,c[n/2],c[n*99/100],c[n*999/1000],c.back());}
