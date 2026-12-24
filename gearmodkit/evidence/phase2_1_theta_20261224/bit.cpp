#include GEAR
#include <cstdio>
#include <cmath>
#include <cstring>
#include <cstdint>
static uint64_t h=1469598103934665603ull; static void add(double v){unsigned char b[8];std::memcpy(b,&v,8);for(auto c:b){h^=c;h*=1099511628211ull;}}
int main(){ long f=0; for(double fs:{48000.,96000.,384000.})for(double a:{0.05,1.,13.794})for(double fr:{60.,1000.,15000.}){ gmkdk::Model L,R,M;L.prepare(*NS::configs[0],fs,nullptr);R.prepare(*NS::configs[0],fs,nullptr);M.prepare(*NS::configs[0],fs,nullptr);
 for(auto*m:{&L,&R,&M}){m->setRtMode(true);
#ifdef NOAVX
 m->hasAvx2=false;
#endif
 }
 double p[16];for(double&x:p)x=.5; for(int n=0;n<2400;++n){ if(NS::nPotGroups&&n%480==479){for(double&x:p)x=.1+.15*(n/480);L.setPotsRt(p);R.setPotsRt(p);M.setPots(p);} double w=2*M_PI*fr*n/fs,y0,y1;L.processStereo(R,a*std::sin(w),.6*a*std::sin(w+1),y0,y1);add(y0);add(y1);add(M.process(a*std::sin(w)));} f+=L.fails+R.fails+M.fails;}
 std::printf("%016llx fails %ld\n",(unsigned long long)h,f);}
