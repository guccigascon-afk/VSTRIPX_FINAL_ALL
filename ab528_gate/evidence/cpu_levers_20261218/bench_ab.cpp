#include "ab528_dk.h"
#include <chrono>
#include <cstdio>
#include <cmath>
#include <cstdlib>
#include <random>
#include <algorithm>
#include <x86intrin.h>
using namespace std;
// program: 41 Hz bass + chords + noise burst + snare-like; scaled to peak dBu
static vector<double> prog(double fs,int N,double peakV,unsigned seed){
  mt19937 g(seed); normal_distribution<double> nd(0,1); vector<double> x(N);
  for(int i=0;i<N;i++){double t=i/fs; double b=sin(2*M_PI*41*t)*(0.5+0.5*sin(2*M_PI*1.5*t));
    double ch=0; for(double f:{220.,277.,330.,660.,1320.,2640.}) ch+=0.15*sin(2*M_PI*f*t+f);
    double env=exp(-fmod(t,0.5)*18); double sn=env*nd(g)*0.5; x[i]=b+ch+sn+0.02*nd(g);}
  double m=0; for(double v:x)m=max(m,fabs(v)); for(double&v:x)v*=peakV/m; return x;}
int main(int argc,char**argv){
  string which=argv[1]; int cfgi=atoi(argv[2]); double fs=atof(argv[3]); string sig=argv[4]; double pk=atof(argv[5]); int N=argc>6?atoi(argv[6]):192000;
  double x=1.0; gmkdk::Model m; const gmkdk::Config* c= which=="c"? ab528::configs[cfgi]:ab528::configs[cfgi]; m.prepare(*c,fs,&x);
  double V=0.7746*pow(10,pk/20)*sqrt(2.0); vector<double> u;
  if(sig=="prog") u=prog(fs,N+20000,V,1); else {double f=atof(sig.c_str()); u.resize(N+20000); for(int i=0;i<N+20000;i++)u[i]=V*sin(2*M_PI*f*i/fs);}
  for(int i=0;i<20000;i++) m.process(u[i]);
  m.iters=0;m.samples=0;m.fails=0;m.maxit=0; vector<double> y(N), dt(N); vector<long> it(N);
  auto t0=chrono::steady_clock::now(); long lastit=0;
  for(int i=0;i<N;i++){ unsigned long long a=__rdtsc(); y[i]=m.process(u[20000+i]); dt[i]=__rdtsc()-a; it[i]=m.iters-lastit; lastit=m.iters;}
  double s=chrono::duration<double>(chrono::steady_clock::now()-t0).count();
  if(getenv("OUT")){FILE*o=fopen(getenv("OUT"),"wb");fwrite(y.data(),8,N,o);fclose(o);}
  double acc=0; for(double v:y)acc+=v; vector<double> d2=dt; sort(d2.begin(),d2.end());
  long h[8]={0}; for(long k:it) h[min(7L,k)]++;
  printf("%s%d fs %.0f %s %+.0fdBu: %.0f ns/smp (%.1f%%/ch) p50 %.0f p99 %.0f max %.0f cyc | it/smp %.3f hist[0..7] %ld %ld %ld %ld %ld %ld %ld %ld | fails %ld | chk %.9g\n",which.c_str(),cfgi,fs,sig.c_str(),pk,s/N*1e9,100*s/N*fs,d2[N/2],d2[N*99/100],d2[N-1],(double)m.iters/N,h[0],h[1],h[2],h[3],h[4],h[5],h[6],h[7],m.fails,acc);
}
