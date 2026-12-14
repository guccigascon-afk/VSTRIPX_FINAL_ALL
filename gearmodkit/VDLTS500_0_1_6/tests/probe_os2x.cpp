// Host rates >= 176.4 kHz: 2x oversampling (new) vs 4x (previous). Build against each source tree:
//   g++ -O2 -std=c++17 -I<source> tests/probe_os2x.cpp -o probe && ./probe
// Prints per rate/mode: small-signal gain and wet-vs-input delay (us), H3 at -6 dBFS, non-harmonic products of 15 kHz.
#include "DspCore.h"
#include <cmath>
#include <complex>
#include <cstdio>
#include <memory>
#include <vector>
static const double PI=3.141592653589793;
int main(){
    for(double sr:{176400.0,192000.0})for(int m=0;m<3;++m){
        auto run=[&](double f,double amp,std::vector<float>& x){auto e=std::make_unique<vdl::Engine>();e->prepare(sr);vdl::Targets t;t.mode=m;t.speed=1;t.eq=2;t.measurement=true;
            x.resize((size_t)(2*sr));for(size_t n=0;n<x.size();++n)x[n]=(float)(amp*std::sin(2*PI*f*double(n)/sr));
            for(size_t i=0;i<x.size();i+=512){float* p=x.data()+i;e->process(&p,1,(int)std::min<size_t>(512,x.size()-i),t);}};
        auto bin=[&](const std::vector<float>& x,double f){const size_t N=(size_t)sr,s=x.size()-N;std::complex<double> c;
            for(size_t n=0;n<N;++n){const double w=0.5-0.5*std::cos(2*PI*double(n)/N);c+=w*double(x[s+n])*std::polar(1.0,-2*PI*f*double(s+n)/sr);}return 4.0*c/double(N);};
        std::printf("fs %.0f mode %d |",sr,m);
        for(double f:{100.0,1000.0,10000.0,20000.0}){std::vector<float> x;run(f,0.01,x);const auto g=bin(x,f)/std::complex<double>(0,-0.01);
            std::printf(" %5.0f Hz %+7.3f dB %+8.1f deg |",f,20*std::log10(std::abs(g)),std::arg(g)*180/PI);}
        {std::vector<float> x;run(1000,0.5,x);std::printf(" H3 1k -6dBFS %7.1f dB |",20*std::log10(std::abs(bin(x,3000))/std::abs(bin(x,1000))+1e-30));}
        {std::vector<float> x;run(15000,0.5,x);const double f1=std::abs(bin(x,15000));double pk=0;
            for(double f=20;f<=20000;f+=10){if(std::fabs(f-15000)<50)continue;pk=std::max(pk,std::abs(bin(x,f)));}
            std::printf(" 15k alias worst %7.1f dB\n",20*std::log10(pk/f1+1e-30));}
    }
}
