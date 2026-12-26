#include "orc_dk.h"
#include <cstdio>
#include <cstdlib>
#include <ctime>
using V=std::vector<double>;
static V rd(FILE*f,size_t n){V a(n);if(fread(a.data(),8,n,f)!=n)abort();return a;}
// net.bin: nv m L | p0 i0' G' Wz(m*nv) Ro(nv*m2) | per layer: in out W b ; out layer
static int HN; alignas(64) static double Wi[16][64],Bi[64],W2[64][64],B2[64],Wo[16][64];
int main(int c,char**v){ gmkdk::Model m; m.prepare(*orc::configs[0],atof(v[1]),nullptr); const int nv=m.nv,ns=m.ns; FILE*f=fopen(v[2],"rb"); V h=rd(f,5); const int k=h[1],H1=h[2],H2=h[3],r=h[4];
 V p0=rd(f,nv),i0=rd(f,nv),G=rd(f,nv*nv),W=rd(f,k*nv),R=rd(f,nv*r),w1=rd(f,H1*k),b1=rd(f,H1),w2=rd(f,H2*H1),b2=rd(f,H2),wo=rd(f,r*(H2?H2:H1)); fclose(f);
 const int P1=(H1+7)/8*8,P2=(H2+7)/8*8;
 int n1=ns+2; V P(nv*n1),Z(nv*n1),Q(k*n1),A(ns*n1),Y(n1),AR(ns*r),YR(r);
 for(int i=0;i<nv;++i){for(int j=0;j<ns;++j)P[i*n1+j]=m.PU[i*ns+j];P[i*n1+ns]=m.Pu[i];P[i*n1+ns+1]=m.Pdc[i]-p0[i];}
 for(int i=0;i<nv;++i)for(int j=0;j<n1;++j){double s=j==ns+1?i0[i]:0;for(int l=0;l<nv;++l)s+=G[i*nv+l]*P[l*n1+j];Z[i*n1+j]=s;}
 for(int a=0;a<k;++a)for(int j=0;j<n1;++j){double s=0;for(int l=0;l<nv;++l)s+=W[a*nv+l]*P[l*n1+j];Q[a*n1+j]=s;}
 for(int i=0;i<ns;++i){for(int j=0;j<n1;++j){double s=j<ns?m.SU[i*ns+j]:j==ns?m.Su[i]:m.Sdc[i];for(int l=0;l<nv;++l)s-=m.SN[i*nv+l]*Z[l*n1+j];A[i*n1+j]=s;}for(int q=0;q<r;++q){double s=0;for(int l=0;l<nv;++l)s-=m.SN[i*nv+l]*R[l*r+q];AR[i*r+q]=s;}}
 for(int j=0;j<n1;++j){double s=j<ns?m.DU[j]:j==ns?m.Du:m.Ddc;for(int l=0;l<nv;++l)s-=m.DN[l]*Z[l*n1+j];Y[j]=s;} for(int q=0;q<r;++q){double s=0;for(int l=0;l<nv;++l)s-=m.DN[l]*R[l*r+q];YR[q]=s;}
 // gop: [x' ; y ; z] = M [x u 1 t], xep theo cot de SIMD
 for(int a=0;a<k;++a)for(int j=0;j<H1;++j)Wi[a][j]=w1[j*k+a]; for(int j=0;j<H1;++j)Bi[j]=b1[j]; for(int a=0;a<H1;++a)for(int j=0;j<H2;++j)W2[a][j]=w2[j*H1+a]; for(int j=0;j<H2;++j)B2[j]=b2[j];
 const int HO=H2?H2:H1; int nr=ns+1,NR=(nr+7)/8*8,KR=(k+7)/8*8; V MC((n1+r)*NR),QC(n1*KR),WO(HO*8*((r+7)/8)); int RR=(r+7)/8*8;
 for(int j=0;j<n1;++j){for(int i=0;i<ns;++i)MC[j*NR+i]=A[i*n1+j];MC[j*NR+ns]=Y[j];for(int a=0;a<k;++a)QC[j*KR+a]=Q[a*n1+j];} for(int q=0;q<r;++q){for(int i=0;i<ns;++i)MC[(n1+q)*NR+i]=AR[i*r+q];MC[(n1+q)*NR+ns]=YR[q];}
 for(int a=0;a<HO;++a)for(int q=0;q<r;++q)WO[a*RR+q]=wo[q*HO+a];
 FILE*dg=getenv("DG")?fopen(getenv("DG"),"wb"):nullptr; for(int a=3;a+1<c;a+=2){ FILE*g=fopen(v[a],"rb"); V x;double u;while(fread(&u,8,1,g)==1)x.push_back(u);fclose(g); V y(x.size()); m.prepare(*orc::configs[0],atof(v[1]),nullptr); double best=1e9;
  for(int rep=0;rep<3;++rep){ alignas(64) double s[72]={0},o[72],q[16],l1[64],l2[64],t[16]; for(int i=0;i<ns;++i)s[i]=m.sdc.size()?m.sdc[i]:m.s[i]; timespec b0,b1; clock_gettime(CLOCK_MONOTONIC,&b0);
   for(size_t n=0;n<x.size();++n){ s[ns]=x[n]; s[ns+1]=1; for(int i=0;i<KR;++i)q[i]=0; for(int i=0;i<NR;++i)o[i]=0;
    for(int j=0;j<n1;++j){const double z=s[j];const double*a1=&QC[j*KR],*a2=&MC[j*NR];for(int i=0;i<KR;++i)q[i]+=z*a1[i];for(int i=0;i<NR;++i)o[i]+=z*a2[i];}
    for(int j=0;j<P1;++j)l1[j]=Bi[j]; for(int b=0;b<k;++b){const double z=q[b];for(int j=0;j<P1;++j)l1[j]+=z*Wi[b][j];} for(int j=0;j<P1;++j)l1[j]=.5*(l1[j]+__builtin_sqrt(l1[j]*l1[j]+1));
    const double*lo=l1; if(H2){ for(int j=0;j<P2;++j)l2[j]=B2[j]; for(int b=0;b<H1;++b){const double z=l1[b];for(int j=0;j<P2;++j)l2[j]+=z*W2[b][j];} for(int j=0;j<P2;++j)l2[j]=.5*(l2[j]+__builtin_sqrt(l2[j]*l2[j]+1)); lo=l2; }
    for(int i=0;i<RR;++i)t[i]=0; for(int b=0;b<HO;++b){const double z=lo[b];for(int i=0;i<RR;++i)t[i]+=z*WO[b*RR+i];}
    for(int b=0;b<r;++b){const double z=t[b];const double*a2=&MC[(n1+b)*NR];for(int i=0;i<NR;++i)o[i]+=z*a2[i];}
    if(dg&&rep==0&&n%9==4){for(int i=0;i<nv;++i){double p=p0[i];for(int j=0;j<n1;++j)p+=P[i*n1+j]*s[j];fwrite(&p,8,1,dg);}} y[n]=o[ns]; for(int i=0;i<ns;++i)s[i]=o[i]; }
   clock_gettime(CLOCK_MONOTONIC,&b1); best=std::min(best,(b1.tv_sec-b0.tv_sec)*1e9+(b1.tv_nsec-b0.tv_nsec)); }
  double nsT=best/x.size(); best=1e9; V yr(x.size()); for(int rep=0;rep<2;++rep){ m.prepare(*orc::configs[0],atof(v[1]),nullptr); timespec b0,b1; clock_gettime(CLOCK_MONOTONIC,&b0); for(size_t n=0;n<x.size();++n){yr[n]=m.process(x[n]);} clock_gettime(CLOCK_MONOTONIC,&b1); best=std::min(best,(b1.tv_sec-b0.tv_sec)*1e9+(b1.tv_nsec-b0.tv_nsec)); }
  g=fopen(v[a+1],"wb"); fwrite(yr.data(),8,yr.size(),g); fwrite(y.data(),8,y.size(),g); fclose(g); printf("%g %g\n",nsT,best/x.size()); } if(dg)fclose(dg); }
