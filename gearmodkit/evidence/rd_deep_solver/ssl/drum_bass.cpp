#include "nd_dk.h"
#include <cstdio>
#include <vector>
// kick bursts (50 Hz, 60 ms, +14 dBu, 2 per second, 4 s) over a held 80 Hz bass at -10 dBu, then bass alone; the gain is read on the bass (100 ms windows, synchronous) after the last kick
int main(){const double fs=48000;const char*n[]={"2:1","4:1","10:1"};auto A=[](double d){return .7745966692*std::sqrt(2.)*std::pow(10,d/20);};
for(int c=0;c<3;c++){static gmkdk::Model m;m.prepare(*nd::configs[c],fs,nullptr);double G[2][40];for(int drums=0;drums<2;drums++){m.resetToDC();double I=0,Q=0;int w=0;for(int i=0;i<int(8*fs);i++){double t=i/fs,x=A(-10)*std::sin(2*M_PI*80*t),b=std::fmod(t,.5);if(drums&&t<4&&b<.06)x+=A(14)*std::sin(2*M_PI*50*b);double y=m.process(x);if(t>=4){I+=y*std::sin(2*M_PI*80*t);Q+=y*std::cos(2*M_PI*80*t);if(++w%4800==0){G[drums][w/4800-1]=20*std::log10(2*std::hypot(I,Q)/4800/A(-10));I=Q=0;}}}}
printf("%-5s bass gain after the drums stop, minus bass alone (dB):",n[c]);for(int k:{0,1,2,4,7,14,29,39})printf(" %.1fs %.3f",(k+1)*.1,G[1][k]-G[0][k]);printf("  fails %ld\n",m.fails);}}
