#include "DspCore.h"
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <vector>
#include <cmath>
// Render helper for tests/probe_nmr.py. argv: mode driveDb dBFS f0 [f1] -> 2 s float32 mono on stdout; env SR, MT (1..3 = program-like).
int main(int c,char** v){const double sr=getenv("SR")?atof(getenv("SR")):48000,PI=3.141592653589793;auto e=std::make_unique<vdl::Engine>();e->prepare(sr);vdl::Targets t;t.mode=atoi(v[1]);t.driveDb=(float)atof(v[2]);t.eq=1;t.speed=1;
 double a=std::pow(10,atof(v[3])/20),f0=atof(v[4]),f1=c>5?atof(v[5]):0;std::vector<float>x((size_t)(2*sr));for(size_t n=0;n<x.size();++n)x[n]=(float)(f1>0?0.5*a*(std::sin(2*PI*f0*n/sr)+std::sin(2*PI*f1*n/sr)):a*std::sin(2*PI*f0*n/sr));
 if(const char*m=getenv("MT")){ // program-like: peak normalised to dBFS
  int k=atoi(m);std::vector<double>y(x.size(),0);unsigned s=12345;auto rnd=[&]{s=s*1103515245u+12345u;return (s>>16)/65536.0;};
  std::vector<double>fq,am,ph;double base=k==1?1245:k==2?2637:110;
  if(k==3)for(int i=0;i<40;++i){fq.push_back(std::floor(3000+13000*rnd()));am.push_back(0.3+rnd());ph.push_back(2*PI*rnd());}
  else for(int h=1;h*base<16000;++h){fq.push_back(h*base);am.push_back(1.0/h);ph.push_back(2*PI*rnd());}
  double pk=0;for(size_t n=0;n<y.size();++n){for(size_t i=0;i<fq.size();++i)y[n]+=am[i]*std::sin(2*PI*fq[i]*n/sr+ph[i]);pk=std::max(pk,std::fabs(y[n]));}
  for(size_t n=0;n<y.size();++n)x[n]=(float)(a*y[n]/pk);}
 for(size_t i=0;i<x.size();i+=512){float*p=x.data()+i;e->process(&p,1,(int)std::min<size_t>(512,x.size()-i),t);}std::fwrite(x.data(),4,x.size(),stdout);}
