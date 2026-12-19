#include "DspCore.h"
#include <cstdio>
#include <vector>
#include <complex>
#include <memory>
#include <cmath>
int main(){const double PI=3.141592653589793;for(double sr:{44100.,48000.,96000.,192000.})for(int m=0;m<3;++m){printf("%.0f m%d",sr,m);
 for(double f:{100.,1000.,10000.,15000.,20000.}){auto e=std::make_unique<vdl::Engine>();e->prepare(sr);vdl::Targets t;t.mode=m;t.eq=2;t.measurement=true;size_t N=(size_t)sr,T=2*N;std::vector<float>x(T);for(size_t n=0;n<T;++n)x[n]=(float)(0.01*std::sin(2*PI*f*n/sr));
 float*p=x.data();e->process(&p,1,(int)T,t);std::complex<double>c;for(size_t n=N;n<T;++n)c+=(double)x[n]*std::polar(1.0,-2*PI*f*n/sr);c*=2.0/N;
 int lat=vdl::latencySamplesFor(sr);auto g=c/std::complex<double>(0,-0.01)*std::polar(1.0,2*PI*f*lat/sr);printf(" | %5.0f %+7.3f dB %+7.2f deg",f,20*log10(std::abs(g)),std::arg(g)*180/PI);}printf("\n");}}
