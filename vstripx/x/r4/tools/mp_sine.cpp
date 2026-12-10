// MP573 alone sine: usage mp_sine <fs> <f> <dBu_peak_in> <gaindB> out.f64 ; ~8 s
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <vector>
#include "preamp/Mp573Line.h"
int main(int c,char**v){ double fs=atof(v[1]),f=atof(v[2]),L=atof(v[3]),g=atof(v[4]); vsx::Mp573Line m; m.prepare(fs,g);
 long n=(long)(fs*4); std::vector<double> o(n); double A=0.7746*std::sqrt(2.0)*std::pow(10,L/20);
 for(long i=0;i<n;++i){ double r=std::min(1.0,i/(fs*0.2)); o[i]=m.process(r*A*std::sin(2*M_PI*f*i/fs),m.xApplied);} FILE*fo=fopen(v[5],"wb"); fwrite(o.data(),8,n,fo); fclose(fo);}
