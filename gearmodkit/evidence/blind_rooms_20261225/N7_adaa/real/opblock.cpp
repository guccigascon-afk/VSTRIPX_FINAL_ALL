// MP566 op-amp block as drawn: U1 OPA134 (+ = TP3) drives U2 LT1206 (x2 by R31/R32, no current in R30); R29 2k2 from TP4 and R28 1k + C11 100u at INV, C12 47p U1O-INV.
// Dropped against the kit: the two op-amp poles and the slew. U1 = ideal with hard rails +-V1; U2 = A2, soft rail V2 tanh. Rails from the examinee's map and cards (15.2 V - VHR).
// One scalar argument P = u - hist = a T + b U + w (w != 0 only when U sits on its rail). x = atanh(T/V2) is the only unknown. mode 0 trapezoid; 1 = + ADAA (Holters 2020 eq. 16-19, coefficients at 2/3 fs)
#include <cstdio>
#include <cmath>
#include <vector>
#include <cstdlib>
#include <chrono>
using D=double; static const D V1=15.2-1.35,V2=15.2-2.5,A2=3548,E=V2/A2,G29=1/2200.,G28=1/1000.,C12=47e-12,C11=100e-6;
int main(int c,char**v){ int mode=atoi(v[1]); D fs=atof(v[2]); FILE*f=fopen(v[3],"rb"); if(!f)return 2; std::vector<D> u; D t; while(fread(&t,8,1,f)==1)u.push_back(t); fclose(f);
 const D T=(mode?1.5:1.)/fs, g12=2*C12/T, g11=1/(1/G28+T/(2*C11)), S=G29+g12+g11, a=G29/S, b=g12/S;
 auto lc=[](D q){q=std::fabs(q);return q+log1p(exp(-2*q))-M_LN2;};
 D xm=0; { D L=0,H=1e5; for(int i=0;i<200;++i){D m=.5*(L+H); (.5*V2*tanh(m)+E*m>V1?H:L)=m;} xm=.5*(L+H);} const D Tm=V2*tanh(xm),Pm=a*Tm+b*V1;
 D x=0; long it=0;
 auto solve=[&](D P,D&U_,D&T_,D&w_){ if(std::fabs(P)>=Pm){ x=std::copysign(xm,P); U_=std::copysign(V1,P);T_=std::copysign(Tm,P);w_=P-std::copysign(Pm,P);return;}
  D L=-xm,H=xm; const D k1=(a+.5*b)*V2,k2=b*E; for(int i=0;i<100;++i){++it; D th=tanh(x),r=k1*th+k2*x-P; if(r>0)H=x;else L=x; D x2=x-r/(k1*(1-th*th)+k2); if(!(x2>L&&x2<H))x2=.5*(L+H); D dx=std::fabs(x2-x); x=x2; if(dx<1e-12*(1+std::fabs(x)))break;} T_=V2*tanh(x);U_=.5*T_+E*x;w_=0; };
 auto anti=[&](D U_,D T_,D w_,D&FU,D&FT){ D I=.25*T_*T_+E*(T_*x-V2*lc(x)); FU=a*I+.5*b*U_*U_+U_*w_; FT=.5*a*T_*T_+b*(U_*T_-I)+T_*w_; };
 D s11=0,s12=0,s11b=0,s12b=0,Pb=0,Fu=0,Ft=0; { D q=0; anti(0,0,q,Fu,Ft);} std::vector<D> o(u.size()); auto t0=std::chrono::steady_clock::now();
 for(size_t i=0;i<u.size();++i){ D P=u[i]-(g11*s11-g12*s12)/S,U,Tt,w; solve(P,U,Tt,w); D Ua=U,Ta=Tt;
  if(mode){ D FU,FT; anti(U,Tt,w,FU,FT); D dP=P-Pb; if(std::fabs(dP)>1e-6){Ua=(FU-Fu)/dP;Ta=(FT-Ft)/dP;} Fu=FU;Ft=FT;Pb=P; }
  o[i]=Ta; D z11=mode?.5*(s11+s11b):s11, z12=mode?.5*(s12+s12b):s12;
  D I=a*Ta+b*Ua+(g11*z11-g12*z12)/S, i11=g11*(I-z11), w12=Ua-I; s11b=s11;s12b=s12; s11=z11+T/C11*i11; s12=2*w12-z12; }
 D ns=std::chrono::duration<D,std::nano>(std::chrono::steady_clock::now()-t0).count()/u.size(); f=fopen(v[4],"wb"); fwrite(o.data(),8,o.size(),f); fclose(f); printf("%.1f %.2f\n",ns,D(it)/u.size()); }
