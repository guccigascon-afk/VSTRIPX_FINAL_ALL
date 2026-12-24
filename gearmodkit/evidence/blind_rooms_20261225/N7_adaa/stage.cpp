// One inverting op-amp stage (LT1206 of run_A: R28 1k, R29 2k2, C11 100u, card A0 1e6 GBW 10e6, swing +-12.5 V), one-port nonlinearity y = V tanh(q/V).
// mode 0: trapezoidal DK, as the kit. mode 1: + ADAA (Holters 2019/2020 eq. 16-19: state and output, coefficients at 2/3 fs). mode 2: ADAA on the output only (eq. 15).
#include <cstdio>
#include <cmath>
#include <vector>
#include <cstdlib>
#include <chrono>
using D=double;
static D envd(const char*n,D d){const char*e=getenv(n);return e?atof(e):d;}
static const D V=envd("SV",12.5),A0=1e6,GBW=10e6,Ra=1e3,Rb=envd("SRB",2200),C=envd("SC",100e-6);
struct Sys{ int n; D A[2][2],B[2],E[2],L[2]; };
static int kitlike(int mode,D fs,const std::vector<D>&u,std::vector<D>&o){ // states vc (C11, trapezoid), x (pole): tau x' = -x - A0 vn - aw(x)
 const D T=1/fs,tau=A0/(2*M_PI*GBW),S=Ra+Rb,VSL=900e6*tau,aw=VSL/(.5*V),lim=3*V; D vc=0,ic=0,x=0,dx=0; long bad=0;
 for(size_t i=0;i<u.size();++i){ D un=u[i]; // unknown x; y=g(x); ic=(u-vc-y)/S; vc=vc0+T/2C (ic+ic0) -> ic = (u - vc0 - T/2C ic0 - y)/(S+T/2C)
  auto fx=[&](D X,D&d,D&vco,D&icn,D&y){ D th=tanh(X/V);y=V*th; icn=(un-vc-T/(2*C)*ic-y)/(S+T/(2*C)); vco=vc+T/(2*C)*(icn+ic); D vn=y+icn*Rb; D dr=VSL*tanh(A0*vn/VSL); D e=std::fabs(X)>lim?X-std::copysign(lim,X):0; D dX=(-X-dr-aw*e)/tau;
   d=dX; return mode==4? X-x-T*dX : X-x-T/2*(dX+dx);};
  D lo=-20*V,hi=20*V,d,vco,icn,y; D X=x; if(fx(lo,d,vco,icn,y)>0||fx(hi,d,vco,icn,y)<0)++bad; for(int j=0;j<200;++j){ D r=fx(X,d,vco,icn,y); if(r>0)hi=X;else lo=X; D eps=1e-7*(1+std::fabs(X)),d2,a,b,c2; D s=(fx(X+eps,d2,a,b,c2)-r)/eps,X2=X-r/s; if(!(X2>lo&&X2<hi))X2=.5*(lo+hi); if(std::fabs(X2-X)<1e-10*(1+std::fabs(X))){X=X2;break;} X=X2; }
  fx(X,d,vco,icn,y); vc=vco;ic=icn;x=X;dx=d;o[i]=y; } return bad?1:0; }
int main(int c,char**v){ int mode=atoi(v[1]); D fs=atof(v[2]); int pole=atoi(v[3]); FILE*f=fopen(v[4],"rb"); std::vector<D> u; D t; while(fread(&t,8,1,f)==1)u.push_back(t); fclose(f);
 if(mode>=3){ std::vector<D> o(u.size()); int r=kitlike(mode,fs,u,o); f=fopen(v[5],"wb"); fwrite(o.data(),8,o.size(),f); fclose(f); printf("0\n"); return r; }
 D T=(mode==1?1.5:1.0)/fs, tau=A0/(2*M_PI*GBW), S=Ra+Rb;
 // states: vc (C11), x (op-amp pole).  vn = ((u-vc) Rb + y Ra)/S ; C vc' = (u-vc-y)/S ; tau x' = -x - A0 vn ; y = g(x)
 // pole=0: x = -A0 vn at once (no second state)
 D H00,H10=0,H11=0; D h=2/T; D a00=-1/(C*S),b0=1/(C*S),e0=-1/(C*S); D a10=A0*Rb/S/tau,a11=-1/tau,b1=-A0*Rb/S/tau,e1=-A0*Ra/S/tau;
 H00=1/(h-a00); H11=1/(h-a11); H10=a10*H00*H11; // (hI-A)^-1 lower triangular
 D cp0,cp1,dp,k; if(pole){cp0=H10;cp1=H11;dp=H10*b0+H11*b1;k=H10*e0+H11*e1;} else {D g=A0/S; /* x=-A0((u-vc)Rb+yRa)/S */ cp0=g*Rb*H00;cp1=0;dp=-g*Rb+g*Rb*H00*b0;k=-g*Ra+g*Rb*H00*e0;}
 auto solve=[&](D p,D q){ // q = p + k g(q), k<0: monotone
  D lo=p-std::fabs(k)*V,hi=p+std::fabs(k)*V; if(q<lo||q>hi)q=.5*(lo+hi); for(int i=0;i<200;++i){D th=tanh(q/V),r=q-k*V*th-p; if(r>0)hi=q;else lo=q; D q2=q-r/(1-k*(1-th*th)); if(!(q2>lo&&q2<hi))q2=.5*(lo+hi); if(std::fabs(q2-q)<1e-11*(1+std::fabs(q)))return q2; q=q2;} return q;};
 auto lc=[&](D z){z=std::fabs(z);return z+log1p(exp(-2*z))-M_LN2;};
 auto F=[&](D q){D y=V*tanh(q/V);return V*V*lc(q/V)-.5*k*y*y;};
 D s0=0,s1=0,s0b=0,s1b=0,ub=0,pb=0,qb=0,Fb=F(0),q=0; std::vector<D> o(u.size()); auto t0=std::chrono::steady_clock::now();
 for(size_t i=0;i<u.size();++i){ D un=u[i],p=cp0*s0+cp1*s1+dp*un; q=solve(p,q); D y=V*tanh(q/V),ya=y;
  if(mode){ D Fn=F(q); if(std::fabs(p-pb)>1e-6*(std::fabs(k)*V)) ya=(Fn-Fb)/(p-pb); else {D qm=solve(.5*(p+pb),q); ya=V*tanh(qm/V);} Fb=Fn; pb=p; }
  o[i]=ya; D ys=mode==1?ya:y, us=mode==1?.5*(un+ub):un, z0=mode==1?.5*(s0+s0b):s0, z1=mode==1?.5*(s1+s1b):s1; ub=un;
  D w0=z0+b0*us+e0*ys,w1=z1+b1*us+e1*ys; D X0=H00*w0,X1=H10*w0+H11*w1; s0b=s0;s1b=s1; s0=2*h*X0-z0; s1=pole?2*h*X1-z1:0; }
 D ns=std::chrono::duration<D,std::nano>(std::chrono::steady_clock::now()-t0).count()/u.size(); f=fopen(v[5],"wb"); fwrite(o.data(),8,o.size(),f); fclose(f); printf("%.1f\n",ns); }
