#include HDR
#include <cstdio>
#include <vector>
// static curve at the audio output, then recovery of the control voltage's effect (gain of a -40 dBu 3 kHz pilot is too small; use the output gain itself) after bursts
static double amp(double dbu){return 0.7745966692*std::sqrt(2.0)*std::pow(10,dbu/20);}
int main(){const double fs=48000;const char*n[]={"2:1","4:1","10:1"};
for(int c=0;c<3;c++){static gmkdk::Model m;m.prepare(*nd::configs[c],fs,nullptr);printf("static %s",n[c]);double pg=0;
 for(int L=-24;L<=18;L+=6){m.resetToDC();double a=amp(L),I=0,Q=0;int N=int(fs*SETTLE),W=4800;for(int i=0;i<N;i++){double w=2*M_PI*1000*i/fs,y=m.process(a*std::sin(w));if(i>=N-W){I+=y*std::sin(w);Q+=y*std::cos(w);}}
 double g=20*std::log10(2*std::hypot(I,Q)/W/a);printf(" | %+d %.2f (%.2f)",L,g,L>-24?(pg-g)/6:0.);pg=g;} printf(" fails %ld\n",m.fails);
 for(double T:{0.01,0.1,1.0,5.0}){m.resetToDC();double rest=0;auto seg=[&](double a,double dur,std::vector<double>*g){int N=int(dur*fs);double I=0,Q=0;static long k=0;for(int i=0;i<N;i++,k++){double w=2*M_PI*1000*k/fs,y=m.process(a*std::sin(w));I+=y*std::sin(w);Q+=y*std::cos(w);if((i+1)%480==0){if(g)g->push_back(20*std::log10(2*std::hypot(I,Q)/480/a));I=Q=0;}}};
  std::vector<double> g0,g1,g2;seg(amp(-40),.3,&g0);rest=g0.back();seg(amp(10),T,&g1);seg(amp(-40),8,&g2);double gr=rest-g2[0];auto t=[&](double f){for(size_t i=0;i<g2.size();i++)if(rest-g2[i]<=gr*(1-f))return 10.0*double(i+1);return -1.;};
  printf("  %s burst %g s: GR %.2f dB, recovered 50%% in %.0f ms, 63%% %.0f, 90%% %.0f\n",n[c],T,gr,t(.5),t(.63),t(.9));}}}
