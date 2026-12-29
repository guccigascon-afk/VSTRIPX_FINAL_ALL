#include "nd_dk.h"
#include <cstdio>
int main(){const double fs=48000;for(auto c:nd::configs){static gmkdk::Model m;m.prepare(*c,fs,nullptr);printf("%s",c->name);double pg=0;for(int L=-24;L<=18;L+=6){m.resetToDC();double a=0.7745966692*std::sqrt(2.0)*std::pow(10,L/20.),I=0,Q=0;int N=48000,W=4800;for(int i=0;i<N;i++){double w=2*M_PI*1000*i/fs,y=m.process(a*std::sin(w));if(i>=N-W){I+=y*std::sin(w);Q+=y*std::cos(w);}}double g=20*std::log10(2*std::hypot(I,Q)/W/a);printf(" | %+d %.2f (%.2f)",L,g,L>-24?(pg-g)/6:0.);pg=g;}printf(" fails %ld\n",m.fails);}}
