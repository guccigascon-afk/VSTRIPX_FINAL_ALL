#pragma once
#include "DspCore.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <memory>
#include <string>
#include <vector>
// Drive, Output, Mix and Bypass away from their defaults. Every other measurement of the kit leaves them there, where a wrong sign or scale in Block.h does not show.
// What each name says, against the same Engine: Drive d = the input d dB louder; Output o = the output o dB louder (the runtime stops at 16.0 FS); Mix m = (1-m) of the
// input, in time, plus m of the effect; Bypass = the input, in time. Pots are not here: audit-4b compares their positions with the Oracle.
inline int knobs_as_named(){
 using namespace vdl_comp; static constexpr int N=6000,NC=2; using Buf=std::vector<float>;
 auto find=[](const char* id){for(int k=0;k<kParamCount;++k)if(sameId(kId[k],id))return k;return -1;};
 const int D=find("drive"),O=find("output"),M=find("mix"); int latency=0,settings=0; std::string said;
 auto input=[](double gain){Buf x(2*N);for(int i=0;i<N;++i){x[i]=float(gain*(.03*std::sin(.071*i)+.02*std::sin(.313*i)));x[N+i]=float(gain*(.04*std::sin(.047*i)-.01*std::sin(.9*i)));}return x;};
 auto run=[&](double gain,int k,float value,bool bypass=false){
  Buf y=input(gain);float* ch[]={y.data(),y.data()+N};float p[kParamCount];for(int i=0;i<kParamCount;++i)p[i]=kDefault[i];
  if(D>=0)p[D]=0;if(O>=0)p[O]=0;if(M>=0)p[M]=1;if(k>=0)p[k]=value;
  auto e=std::make_unique<Engine>();e->prepare(48000.);latency=e->latencySamples();e->process(ch,NC,N,p,bypass);return y;};
 auto level=[](const Buf& a){double s=0;for(float v:a)s+=double(v)*v;return std::sqrt(s/double(a.size()));};
 auto differ=[&](const char* knob,double at,const Buf& got,const Buf& want){
  double e=0;for(size_t i=0;i<got.size();++i)e+=std::pow(double(got[i])-want[i],2);e=std::sqrt(e/double(got.size()));const double w=level(want),g=level(got);++settings;
  if(std::isfinite(e)&&e<=2e-3*std::max(w,1e-9))return false;
  std::printf("FAIL the knob %s does not do what its name says: at %g the output is %+.2f dB from what it should be, error %.1f dB below it (Block.h: targets)\n",knob,at,20*std::log10(std::max(g,1e-12)/std::max(w,1e-12)),20*std::log10(std::max(w,1e-12)/std::max(e,1e-12)));return true;};
 double g=1; Buf wet=run(g,-1,0);
 while(std::abs(*std::max_element(wet.begin(),wet.end(),[](float a,float b){return std::abs(a)<std::abs(b);}))>.5f&&g>1e-6){g*=.25;wet=run(g,-1,0);}      // a tube stage puts out 100 V: below the 16 FS stop
 Buf dry(2*N,0.f),x=input(g); for(int c=0;c<2;++c)for(int i=latency;i<N;++i)dry[size_t(c*N+i)]=x[size_t(c*N+i-latency)];
 const float db[]={-1e9f,-6.f,6.f,1e9f};
 // loud enough to bend: through a clean circuit a Drive that works on the output would look the same
 if(D>=0){for(float v:db){v=std::clamp(v,kMin[D],kMax[D]);if(differ("drive",v,run(8*g,D,v),run(8*g*std::pow(10.,v/20.),-1,0)))return 6;}said+="drive, ";}
 if(O>=0){for(float v:db){v=std::clamp(v,kMin[O],kMax[O]);Buf w=wet;for(float& s:w)s=std::clamp(s*float(std::pow(10.,v/20.)),-16.f,16.f);if(differ("output",v,run(g,O,v),w))return 6;}said+="output, ";}
 if(M>=0){for(float v:{0.f,.3f,.5f,1.f}){v=std::clamp(v,kMin[M],kMax[M]);Buf w=dry;for(size_t i=0;i<w.size();++i)w[i]+=v*(wet[i]-w[i]);if(differ("mix",v,run(g,M,v),w))return 6;}said+="mix, ";}
 if(differ("bypass",1,run(g,-1,0,true),dry))return 6;
 std::printf("KNOBS do what their names say: %sbypass, %d settings away from the defaults\n",said.c_str(),settings);return 0;
}
