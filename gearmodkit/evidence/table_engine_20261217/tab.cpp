#include "orc_dk.h"
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <immintrin.h>
using V=std::vector<double>;
static V rd(FILE*f,size_t n){V a(n);if(fread(a.data(),8,n,f)!=n)abort();return a;}
// args: fs N basis.bin in out ...   basis: nv k r | p0 i0 B(nv*k) W(k*nv) G(nv*nv) R(nv*r) RT(r*nv) lo hi
int main(int c,char**v){ gmkdk::Model m; m.prepare(*orc::configs[0],atof(v[1]),nullptr); const int N=atoi(v[2]),nv=m.nv,ns=m.ns; FILE*f=fopen(v[3],"rb"); V h=rd(f,3); const int k=h[1],r=h[2];
 V p0=rd(f,nv),i0=rd(f,nv),B=rd(f,nv*k),W=rd(f,k*nv),G=rd(f,nv*nv),R=rd(f,nv*r),RT=rd(f,r*nv),lo=rd(f,k),hi=rd(f,k); fclose(f);
 long M=1;for(int a=0;a<k;++a)M*=N; V T(M*r); long bad=0; V p(nv),cu(nv),J(nv*nv); V vs=m.vdc; timespec a0,a1; clock_gettime(CLOCK_MONOTONIC,&a0);
 for(long g=0;g<M;++g){ long gg=g; std::vector<int> ix(k); for(int a=k-1;a>=0;--a){ix[a]=gg%N;gg/=N;} int row=(g/N)&1; if(row)ix[k-1]=N-1-ix[k-1];  // di zigzag de co diem dau tot
  long id=0;for(int a=0;a<k;++a)id=id*N+ix[a];
  V dp(nv,0.0); for(int i=0;i<nv;++i){for(int a=0;a<k;++a)dp[i]+=B[i*k+a]*(lo[a]+(hi[a]-lo[a])*ix[a]/(N-1)); p[i]=p0[i]+dp[i];}
  m.luValid=false; if(!m.newton(p.data(),100,1e-9)){ m.v=m.vdc; m.luValid=false; if(!m.newton(p.data(),400,1e-9,true))++bad; }
  m.eval(m.v.data(),cu.data(),J.data()); for(int q=0;q<r;++q){double s=0;for(int i=0;i<nv;++i){double e=cu[i]-i0[i];for(int j=0;j<nv;++j)e-=G[i*nv+j]*dp[j];s+=RT[q*nv+i]*e;}T[id*r+q]=s;} }
 clock_gettime(CLOCK_MONOTONIC,&a1); fprintf(stderr,"build %.2fs bad %ld/%ld ",a1.tv_sec-a0.tv_sec+(a1.tv_nsec-a0.tv_nsec)*1e-9,bad,M);
 // gop ma tran: i = i0+G(p-p0)+R t ; p = PU s+Pu u+Pdc
 int n1=ns+2; V P(nv*n1),Z(nv*n1),Q(k*n1),A(ns*n1),Y(n1),AR(ns*r),YR(r);
 for(int i=0;i<nv;++i){for(int j=0;j<ns;++j)P[i*n1+j]=m.PU[i*ns+j];P[i*n1+ns]=m.Pu[i];P[i*n1+ns+1]=m.Pdc[i]-p0[i];}
 for(int i=0;i<nv;++i)for(int j=0;j<n1;++j){double s=j==ns+1?i0[i]:0;for(int l=0;l<nv;++l)s+=G[i*nv+l]*P[l*n1+j];Z[i*n1+j]=s;}
 for(int a=0;a<k;++a)for(int j=0;j<n1;++j){double s=j==ns+1?-lo[a]:0;for(int l=0;l<nv;++l)s+=W[a*nv+l]*P[l*n1+j];Q[a*n1+j]=s*(N-1)/(hi[a]-lo[a]);}
 for(int i=0;i<ns;++i){for(int j=0;j<n1;++j){double s=j<ns?m.SU[i*ns+j]:j==ns?m.Su[i]:m.Sdc[i];for(int l=0;l<nv;++l)s-=m.SN[i*nv+l]*Z[l*n1+j];A[i*n1+j]=s;}for(int q=0;q<r;++q){double s=0;for(int l=0;l<nv;++l)s-=m.SN[i*nv+l]*R[l*r+q];AR[i*r+q]=s;}}
 for(int j=0;j<n1;++j){double s=j<ns?m.DU[j]:j==ns?m.Du:m.Ddc;for(int l=0;l<nv;++l)s-=m.DN[l]*Z[l*n1+j];Y[j]=s;} for(int q=0;q<r;++q){double s=0;for(int l=0;l<nv;++l)s-=m.DN[l]*R[l*r+q];YR[q]=s;}
 double wmax=0; long clip=0;
 for(int a=4;a+1<c;a+=2){ FILE*g=fopen(v[a],"rb"); V x;double u;while(fread(&u,8,1,g)==1)x.push_back(u);fclose(g); V y(x.size()); m.prepare(*orc::configs[0],atof(v[1]),nullptr);
  double best=1e9; for(int rep=0;rep<3;++rep){ V s(n1),s2(n1),t(r); for(int i=0;i<ns;++i)s[i]=m.sdc.size()?m.sdc[i]:m.s[i]; s[ns+1]=s2[ns+1]=1; timespec b0,b1; clock_gettime(CLOCK_MONOTONIC,&b0); long cl=0;
   for(size_t n=0;n<x.size();++n){ s[ns]=x[n]; int ix[4]; double w[4][4]; for(int a2=0;a2<k;++a2){ double q=0;const double*qq=&Q[a2*n1];for(int j=0;j<n1;++j)q+=qq[j]*s[j]; int z=int(q); if(q<1)z=1; if(z>N-3)z=N-3; double d=q-z; if(d<-1){d=-1;++cl;}if(d>2){d=2;++cl;}
      ix[a2]=z-1; w[a2][0]=-d*(d-1)*(d-2)/6;w[a2][1]=(d+1)*(d-1)*(d-2)/2;w[a2][2]=-(d+1)*d*(d-2)/2;w[a2][3]=(d+1)*d*(d-1)/6; }
     for(int q=0;q<r;++q)t[q]=0; const double*TT=T.data();
     if(k==1){for(int e=0;e<4;++e){const double*c1=TT+(ix[0]+e)*r;for(int q=0;q<r;++q)t[q]+=w[0][e]*c1[q];}}
     else if(k==2){for(int d=0;d<4;++d)for(int e=0;e<4;++e){const double ww=w[0][d]*w[1][e];const double*c1=TT+(long(ix[0]+d)*N+ix[1]+e)*r;for(int q=0;q<r;++q)t[q]+=ww*c1[q];}}
     else for(int d=0;d<4;++d)for(int e=0;e<4;++e){double w2=w[0][d]*w[1][e];for(int g2=0;g2<4;++g2){const double ww=w2*w[2][g2];const double*c1=TT+((long(ix[0]+d)*N+ix[1]+e)*N+ix[2]+g2)*r;for(int q=0;q<r;++q)t[q]+=ww*c1[q];}}
     double o=0;for(int j=0;j<n1;++j)o+=Y[j]*s[j];for(int q=0;q<r;++q)o+=YR[q]*t[q]; y[n]=o;
     for(int i=0;i<ns;++i){double o2=0;const double*aa=&A[i*n1];for(int j=0;j<n1;++j)o2+=aa[j]*s[j];for(int q=0;q<r;++q)o2+=AR[i*r+q]*t[q];s2[i]=o2;} std::swap(s,s2); s[ns+1]=1; }
   clock_gettime(CLOCK_MONOTONIC,&b1); best=std::min(best,(b1.tv_sec-b0.tv_sec)*1e9+(b1.tv_nsec-b0.tv_nsec)); clip=cl; }
  double nsT=best/x.size(); best=1e9; V yr(x.size()); for(int rep=0;rep<2;++rep){ m.prepare(*orc::configs[0],atof(v[1]),nullptr); timespec b0,b1; clock_gettime(CLOCK_MONOTONIC,&b0); for(size_t n=0;n<x.size();++n)yr[n]=m.process(x[n]); clock_gettime(CLOCK_MONOTONIC,&b1); best=std::min(best,(b1.tv_sec-b0.tv_sec)*1e9+(b1.tv_nsec-b0.tv_nsec)); }
  g=fopen(v[a+1],"wb"); fwrite(yr.data(),8,yr.size(),g); fwrite(y.data(),8,y.size(),g); fclose(g); printf("%g %g %ld\n",nsT,best/x.size(),clip); } }
