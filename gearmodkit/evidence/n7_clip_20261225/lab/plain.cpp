// Reference runner: today's runtime, one solve per sample. Interface for every runner:
//   runner <fs_outer> <pot 0..1> <reps> {in.f64 out.f64}...   -> one line per pair: "<failed solves> <best thread CPU % of real time> <latency in outer samples> <B-spline kernel order>"
// The input is given at fs_outer only. Build: g++ -std=c++17 -O2 -mavx2 -mfma -DGMK_TK_OFF -DNS=<ns> -DGEAR='"<ns>_dk.h"' -I<dir of gmk_dk_runtime.h> -Ihdr
#include GEAR
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <vector>
static double cpu(){timespec t;clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t);return t.tv_sec+1e-9*t.tv_nsec;}
int main(int c,char**v){ const double fs=std::atof(v[1]); double P[16]; for(double&q:P)q=std::atof(v[2]); const int reps=std::atoi(v[3]);
 for(int a=4;a+1<c;a+=2){ std::FILE*f=std::fopen(v[a],"rb"); if(!f)return 2; std::fseek(f,0,SEEK_END); size_t n=size_t(std::ftell(f))/8; std::rewind(f); std::vector<double>x(n),y(n); if(std::fread(x.data(),8,n,f)!=n)return 2; std::fclose(f);
  double best=1e9; long bad=0; for(int r=0;r<reps;++r){ static gmkdk::Model m; m.prepare(*NS::configs[0],fs,P); m.setRtMode(true); if(!m.dcok)return 3; double t=cpu(); for(size_t i=0;i<n;++i)y[i]=m.process(x[i]); best=std::min(best,cpu()-t); bad=m.fails; }
  f=std::fopen(v[a+1],"wb"); std::fwrite(y.data(),8,n,f); std::fclose(f); std::printf("%ld %.3f 0 0\n",bad,100*best/(double(n)/fs)); } }
