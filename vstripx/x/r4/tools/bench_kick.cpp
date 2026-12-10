// Per-block worst-case CPU with a kick-drum program. usage: bench_kick <rate> <peak_dBFS> [block=512] [param=value...]
// kick = 100->45 Hz exponential pitch drop, 150 ms decay, 120 bpm, + 8% hat noise. Reports mean / p99 / max block load (% of block time), thread CPU.
#define _USE_MATH_DEFINES
#include "Strip.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <string_view>
#include <vector>
#ifdef _WIN32
#include <windows.h>
static double cpu(){ FILETIME c,e,k,u; GetThreadTimes(GetCurrentThread(),&c,&e,&k,&u); auto t=[](FILETIME f){return (double)(((unsigned long long)f.dwHighDateTime<<32)|f.dwLowDateTime);}; return (t(k)+t(u))*1e-7; }
#else
static double cpu(){ timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t); return t.tv_sec+1e-9*t.tv_nsec; }
#endif
int main(int argc,char**argv){
  const double rate=std::atof(argv[1]); const double peak=std::pow(10.0,std::atof(argv[2])/20); int block=512;
  float p[vtrc::parameterCount]; for(int i=0;i<vtrc::parameterCount;++i)p[i]=vtrc::kDefault[i];
  p[vtrc::gain]=10; p[vtrc::output]=11.5f; p[vtrc::compression]=0.7f; p[vtrc::timing]=2; p[vtrc::scFilter]=2; // Auto, HPF90+6k as in the Ableton screenshot
  for(int a=3;a<argc;++a){ const char*eq=std::strchr(argv[a],'='); if(!eq)return 2; std::string_view k(argv[a],eq-argv[a]);
    if(k=="block"){block=std::atoi(eq+1);continue;} bool f=false; for(int i=0;i<vtrc::parameterCount;++i) if(k==vtrc::kId[i]){p[i]=(float)std::atof(eq+1);f=true;} if(!f)return 2; }
  static vtrc::Engine e; e.prepare(rate);
  const double secs=12; const long total=(long)(rate*secs); std::vector<float> l(block),r(block); float*ch[2]={l.data(),r.data()};
  std::vector<double> load; unsigned s=7; double ph=0; const double beat=0.5;
  for(long n=0;n<total;n+=block){ const int c=(int)std::min<long>(block,total-n);
    for(int i=0;i<c;++i){ double t=(n+i)/rate, tb=std::fmod(t,beat); double f=45+55*std::exp(-tb/0.03); ph+=2*M_PI*f/rate;
      s=s*1664525u+1013904223u; double w=((s>>8)/16777216.0-0.5); double hat=(std::fmod(t+beat/2,beat)<0.03)?w*0.08:0;
      double k=std::sin(ph)*std::exp(-tb/0.15)*std::min(1.0,tb/0.002); l[i]=(float)(peak*k+hat); r[i]=l[i]; }
    double t0=cpu(); e.process(ch,2,c,p,false); double dt=cpu()-t0; load.push_back(100.0*dt/(c/rate)); }
  if(getenv("TIMELINE")){for(size_t i=0;i<load.size()&&i<60;++i)std::printf("%.0f ",load[i]);std::printf("\n");}
  size_t skip=getenv("SKIP")?atoi(getenv("SKIP")):8; load.erase(load.begin(),load.begin()+skip); if(getenv("TOP")){auto c=load;std::sort(c.rbegin(),c.rend());for(int i=0;i<8;++i)std::printf("%.0f@%ld ",c[i],(long)(std::find(load.begin(),load.end(),c[i])-load.begin())+skip);std::printf("\n");}
  std::sort(load.begin(),load.end()); double m=0; for(double x:load)m+=x; m/=load.size();
  std::printf("rate %.0f peak %s dBFS block %d: mean %.1f%% p99 %.1f%% max %.1f%%\n",rate,argv[2],block,m,load[load.size()*99/100],load.back());
}
