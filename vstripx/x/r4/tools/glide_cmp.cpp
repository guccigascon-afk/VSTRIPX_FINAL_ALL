// MP573 alone, gain moves 0 -> +10 -> -8 dB over the run (glide path); writes raw doubles to argv[1]; prints cycles/sample
#include <cstdio>
#include <cmath>
#include <vector>
#include <x86intrin.h>
#include "preamp/Mp573Line.h"
int main(int argc,char**argv){ const double fs=88200; vsx::Mp573Line m; m.prepare(fs,0); unsigned s=7; double ph=0; long n=(long)(fs*6);
 std::vector<double> out(n); unsigned long long cyc=0;
 for(long i=0;i<n;++i){ double t=i/fs, tb=fmod(t,0.5); ph+=2*M_PI*(45+55*exp(-tb/0.03))/fs; double x=0.3*sin(ph)*exp(-tb/0.15)+0.05*sin(2*M_PI*1500*t);
  double want = t<1? mp573trim::fractionForDb(0) : t<3 ? mp573trim::fractionForDb(10) : mp573trim::fractionForDb(-8);
  unsigned long long a=__rdtsc(); out[i]=m.process(x*13.794,want); cyc+=__rdtsc()-a; }
 FILE*f=fopen(argv[1],"wb"); fwrite(out.data(),8,n,f); fclose(f); printf("%.0f cyc/sample mean\n",(double)cyc/n); }
