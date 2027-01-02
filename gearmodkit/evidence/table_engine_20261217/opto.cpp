// Opto co tri nho, thoi gian khong doi: quang tro la dan dien g(trang thai) -> rut gon tuyen tinh; diode LED con lai 1 bien, nghiem la ham omega Wright (doan dau + 2 buoc Fritsch co dinh)
#include "orc_dk.h"
#include <cstdio>
#include <cstdlib>
#include <ctime>
using V=std::vector<double>;
static inline double omega(double x){ const double e=std::exp(std::min(x,40.)); const double Lg=x>40?x:std::log1p(e); double w=Lg*(1-std::log1p(Lg)/(2+Lg)); if(w<1e-300)w=1e-300; for(int i=0;i<2;++i){const double r=x-w-std::log(w),q=2*(1+w)*(1+w+2./3*r);w*=1+r/(1+w)*(q-r)/(q-2*r);} return w; }
int main(int c,char**v){ const double fs=atof(v[1]); gmkdk::Model m; for(int a=2;a+1<c;a+=2){ FILE*g=fopen(v[a],"rb"); V x;double u;while(fread(&u,8,1,g)==1)x.push_back(u);fclose(g); V y(x.size()),yr(x.size()); timespec b0,b1; double best=1e9;
 for(int rep=0;rep<3;++rep){ m.prepare(*orc::configs[0],fs,nullptr); const auto&d=m.dev[0]; const double*P=d.p; const double K0=m.Km[0],K1=m.Km[1],K2=m.Km[2],K3=m.Km[3],nvt=P[1]*gmkdk::VT,Is=P[0],aa=1-std::exp(-1/(fs*std::max(P[7],1e-9))),ar=1-std::exp(-1/(fs*std::max(P[8],1e-9))); double uc=0;
  clock_gettime(CLOCK_MONOTONIC,&b0); for(size_t n=0;n<x.size();++n){ const double xc=P[6]==1?uc/P[3]:std::exp(P[6]*std::log(uc/P[3]+1e-300)),gl=1/P[4]+xc/(P[5]+P[9]*xc),den=1/(1+gl*K3),p0=m.Pu[0]*x[n]+m.Pdc[0],p1=m.Pu[1]*x[n]+m.Pdc[1],kf=K0-K1*K2*gl*den,pe=p0-K1*gl*den*p1; const double i0=nvt/kf*omega(std::log(kf*Is/nvt)+(pe+kf*Is)/nvt)-Is,i1=gl*(p1-K2*i0)*den; y[n]=m.Du*x[n]+m.Ddc-m.DN[0]*i0-m.DN[1]*i1; const double ic=i0>0?i0:0; uc+=(ic>uc?aa:ar)*(ic-uc); }
  clock_gettime(CLOCK_MONOTONIC,&b1); best=std::min(best,(b1.tv_sec-b0.tv_sec)*1e9+(b1.tv_nsec-b0.tv_nsec)); } double t=best/x.size(); best=1e9;
 for(int rep=0;rep<2;++rep){ m.prepare(*orc::configs[0],fs,nullptr); clock_gettime(CLOCK_MONOTONIC,&b0); for(size_t n=0;n<x.size();++n)yr[n]=m.process(x[n]); clock_gettime(CLOCK_MONOTONIC,&b1); best=std::min(best,(b1.tv_sec-b0.tv_sec)*1e9+(b1.tv_nsec-b0.tv_nsec)); }
 g=fopen(v[a+1],"wb");fwrite(yr.data(),8,yr.size(),g);fwrite(y.data(),8,y.size(),g);fclose(g);printf("%g %g\n",t,best/x.size()); } }
