// Loi bien ap = cong thuc that (2 buoc Newton 1 chieu co dinh); mang chi thay nhom transistor. args: fs net.bin in out ...   DG=file: ghi p hieu dung cua transistor
#include "orc_dk.h"
#include <cstdio>
#include <cstdlib>
#include <ctime>
using V=std::vector<double>;
static V rd(FILE*f,size_t n){V a(n);if(fread(a.data(),8,n,f)!=n)abort();return a;}
alignas(64) static double w1[8][64],b1[64],w2[64][64],b2[64];
int main(int c,char**v){ gmkdk::Model m; m.prepare(*orc::configs[0],atof(v[1]),nullptr); const int nv=m.nv,ns=m.ns; FILE*f=fopen(v[2],"rb"); V h=rd(f,4); const int nt=h[0],k=h[1],H1=h[2],H2=h[3],nc=nv-nt;
 V p0=rd(f,nt),i0=rd(f,nt),G=rd(f,nt*nt),W=rd(f,k*nt),sR=rd(f,nt),x1=rd(f,H1*k),y1=rd(f,H1),x2=rd(f,H2*H1),y2=rd(f,H2),wo=rd(f,nt*H2); fclose(f);
 for(int a=0;a<k;++a)for(int j=0;j<H1;++j)w1[a][j]=x1[j*k+a]; for(int j=0;j<H1;++j)b1[j]=y1[j]; for(int a=0;a<H1;++a)for(int j=0;j<H2;++j)w2[a][j]=x2[j*H1+a]; for(int j=0;j<H2;++j)b2[j]=y2[j];
 double Ls[4],L[4],Kc[4],A0[4],S0[4],C0[4]; {int e=0;for(auto&d:m.dev)if(d.kind==2){Ls[e]=d.p[0];L[e]=d.p[1];Kc[e]=m.Km[d.k*nv+d.k];A0[e]=d.p[2]/d.p[0];S0[e]=std::sinh(A0[e]);C0[e]=std::cosh(A0[e]);if(d.k!=nt+e||d.p[3]>0)abort();++e;}}
 const int nr=8+nc+ns+1,NR=(nr+7)/8*8,n1=ns+2,OP=8,OX=8+nc; V A((n1+nc)*NR),O(H2*NR);   // cot: x u 1 | i_loi ; hang: q | p_loi | x' y
 auto src=[&](int j,const V&S,const V&u,const V&d,int i,int n){return j<ns?S[i*n+j]:j==ns?u[i]:d[i];};
 for(int j=0;j<n1+nc;++j){ V p(nt),i(nt); for(int a=0;a<nt;++a)p[a]=j<n1?src(j,m.PU,m.Pu,m.Pdc,a,ns)-(j==ns+1?p0[a]:0):-m.Km[a*nv+nt+j-n1]; for(int a=0;a<nt;++a){i[a]=j==ns+1?i0[a]:0;for(int b=0;b<nt;++b)i[a]+=G[a*nt+b]*p[b];}
  double*o=&A[j*NR]; for(int a=0;a<k;++a)for(int b=0;b<nt;++b)o[a]+=W[a*nt+b]*p[b]; if(j<n1)for(int a=0;a<nc;++a)o[OP+a]=src(j,m.PU,m.Pu,m.Pdc,nt+a,ns);
  for(int a=0;a<=ns;++a){const double*sn=a<ns?&m.SN[a*nv]:&m.DN[0];double s=j<n1?(a<ns?src(j,m.SU,m.Su,m.Sdc,a,ns):j<ns?m.DU[j]:j==ns?m.Du:m.Ddc):-sn[nt+j-n1];for(int b=0;b<nt;++b)s-=sn[b]*i[b];o[OX+a]=s;} }
 for(int e=0;e<H2;++e)for(int a=0;a<=ns;++a){const double*sn=a<ns?&m.SN[a*nv]:&m.DN[0];double s=0;for(int b=0;b<nt;++b)s-=sn[b]*sR[b]*wo[b*H2+e];O[e*NR+OX+a]=s;}
 FILE*dg=getenv("DG")?fopen(getenv("DG"),"wb"):nullptr;
 for(int a=3;a+1<c;a+=2){ FILE*g=fopen(v[a],"rb"); V x;double u;while(fread(&u,8,1,g)==1)x.push_back(u);fclose(g); V y(x.size()); double best=1e9;
  for(int rep=0;rep<(dg?1:3);++rep){ m.prepare(*orc::configs[0],atof(v[1]),nullptr); alignas(64) double s[80]={0},o[80],l1[64],l2[64],vc[4]={0}; for(int i=0;i<ns;++i)s[i]=m.sdc.size()?m.sdc[i]:m.s[i]; timespec b0,e1; clock_gettime(CLOCK_MONOTONIC,&b0);
   for(size_t n=0;n<x.size();++n){ s[ns]=x[n];s[ns+1]=1; for(int i=0;i<NR;++i)o[i]=0; for(int j=0;j<n1;++j){const double z=s[j];const double*q=&A[j*NR];for(int i=0;i<NR;++i)o[i]+=z*q[i];}
    double ic[4]; for(int e=0;e<nc;++e){ const double p=o[OP+e]; double w=vc[e]; for(int it=0;it<2;++it){const double t=w/Ls[e],ex=std::exp(std::min(std::max(t+A0[e],-30.),30.)),ei=1/ex,sh=.5*(ex-ei),ch=.5*(ex+ei),i=Ls[e]/L[e]*(sh-S0[e]-C0[e]*t),gk=(ch-C0[e])/L[e];w-=(w+Kc[e]*i-p)/(1+Kc[e]*gk);} vc[e]=w;
      const double t=w/Ls[e]; if(A0[e]==0&&std::fabs(t)<.5)ic[e]=Ls[e]/L[e]*t*t*t*(1./6+t*t*(1./120+t*t/5040)); else{const double ex=std::exp(std::min(std::max(t+A0[e],-30.),30.));ic[e]=Ls[e]/L[e]*(.5*(ex-1/ex)-S0[e]-C0[e]*t);} const double*q=&A[(n1+e)*NR];for(int i=0;i<NR;++i)o[i]+=ic[e]*q[i]; }
    for(int j=0;j<H1;++j)l1[j]=b1[j]; for(int b=0;b<k;++b){const double z=o[b];for(int j=0;j<H1;++j)l1[j]+=z*w1[b][j];} for(int j=0;j<H1;++j)l1[j]=.5*(l1[j]+__builtin_sqrt(l1[j]*l1[j]+1));
    for(int j=0;j<H2;++j)l2[j]=b2[j]; for(int b=0;b<H1;++b){const double z=l1[b];for(int j=0;j<H2;++j)l2[j]+=z*w2[b][j];} for(int j=0;j<H2;++j)l2[j]=.5*(l2[j]+__builtin_sqrt(l2[j]*l2[j]+1));
    for(int b=0;b<H2;++b){const double z=l2[b];const double*q=&O[b*NR];for(int i=0;i<NR;++i)o[i]+=z*q[i];}
    if(dg&&n%13==4){V p(nt);for(int i=0;i<nt;++i){p[i]=m.Pu[i]*s[ns]+m.Pdc[i];for(int j=0;j<ns;++j)p[i]+=m.PU[i*ns+j]*s[j];for(int e=0;e<nc;++e)p[i]-=m.Km[i*nv+nt+e]*ic[e];}fwrite(p.data(),8,nt,dg);}
    y[n]=o[OX+ns];for(int i=0;i<ns;++i)s[i]=o[OX+i]; }
   clock_gettime(CLOCK_MONOTONIC,&e1); best=std::min(best,(e1.tv_sec-b0.tv_sec)*1e9+(e1.tv_nsec-b0.tv_nsec)); }
  if(dg)continue; double nsT=best/x.size(); best=1e9; V yr(x.size()); for(int rep=0;rep<2;++rep){ m.prepare(*orc::configs[0],atof(v[1]),nullptr); timespec b0,e1; clock_gettime(CLOCK_MONOTONIC,&b0); for(size_t n=0;n<x.size();++n)yr[n]=m.process(x[n]); clock_gettime(CLOCK_MONOTONIC,&e1); best=std::min(best,(e1.tv_sec-b0.tv_sec)*1e9+(e1.tv_nsec-b0.tv_nsec)); }
  g=fopen(v[a+1],"wb"); fwrite(yr.data(),8,yr.size(),g); fwrite(y.data(),8,y.size(),g); fclose(g); printf("%g %g\n",nsT,best/x.size()); } if(dg)fclose(dg); }
