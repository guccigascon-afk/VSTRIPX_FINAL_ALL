// MP573 alone: kick + noise program at hot levels; dumps output doubles (argv[1]); for null between solver variants
#include <cstdio>
#include <cmath>
#include <vector>
#include "preamp/Mp573Line.h"
int main(int argc,char**argv){ const double fs=88200; vsx::Mp573Line m; m.prepare(fs,10); unsigned s=7; double ph=0,lp=0; long n=(long)(fs*6); std::vector<double> o(n);
 for(long i=0;i<n;++i){ double t=i/fs,tb=fmod(t,0.5); ph+=2*M_PI*(45+55*exp(-tb/0.03))/fs; s=s*1664525u+1013904223u; double w=((s>>8)/16777216.0-0.5); lp+=0.05*(w-lp);
  double x=0.7*sin(ph)*exp(-tb/0.15)*std::min(1.0,tb/0.002)+0.3*lp+0.05*sin(2*M_PI*1870*t); o[i]=m.process(x*13.794,m.xApplied);} FILE*f=fopen(argv[1],"wb"); fwrite(o.data(),8,n,f); fclose(f);
 printf("newton calls %ld iters/call %.2f fails %ld\n",m.model.samples,(double)m.model.iters/std::max(1L,m.model.samples),m.model.fails);}
