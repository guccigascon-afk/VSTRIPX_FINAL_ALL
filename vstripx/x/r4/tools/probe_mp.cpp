// probe: Newton stats of the MP573 model under the bench program (gain 10, level L dB) at internal rate fs
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include "preamp/Mp573Line.h"
int main(int argc,char**argv){ double fs=atof(argv[1]), lv=atof(argv[2]), gdb=atof(argv[3]);
 vsx::Mp573Line m; m.prepare(fs,gdb); double kVfs=13.794, lvl=std::pow(10,lv/20); unsigned s=1; double lp=0; long n=(long)(fs*6);
 clock_t t0=clock(); double acc=0;
 for(long i=0;i<n;++i){ s=s*1664525u+1013904223u; double w=((s>>8)/16777216.0-0.5); lp+=0.05*(w-lp); double t=i/fs;
  double x=(0.08*sin(6.283185307*110*t)+0.05*sin(6.283185307*1870*t)+0.6*lp)*lvl; acc+=m.process(x*kVfs,m.xApplied);} 
 double sec=(double)(clock()-t0)/CLOCKS_PER_SEC;
 printf("fs %.0f level %.0f: newton calls %ld iters %ld (%.2f/call) fails %ld maxit %ld  frac newton %.3f  cpu %.1f%% of 1ch realtime (%g)\n",fs,lv,m.model.samples,m.model.iters,(double)m.model.iters/std::max(1L,m.model.samples),m.model.fails,m.model.maxit,(double)m.model.samples/n,100*sec/(n/fs),acc);}
