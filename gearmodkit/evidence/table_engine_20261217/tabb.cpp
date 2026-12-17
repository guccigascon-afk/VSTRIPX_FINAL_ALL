#include "orc_dk.h"
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <immintrin.h>
using V=std::vector<double>;
static V rd(FILE*f,size_t n){V a(n);if(fread(a.data(),8,n,f)!=n)abort();return a;}
// args: fs N basis.bin in out ...   basis: nv k r | p0 i0 B(nv*k) W(k*nv) G(nv*nv) R(nv*r) RT(r*nv) lo hi
int main(int c,char**v){ gmkdk::Model m; m.prepare(*orc::configs[0],atof(v[1]),nullptr); const int N=atoi(v[2]),nv=m.nv,ns=m.ns; FILE*f=fopen(v[3],"rb"); V h=rd(f,2); const int nb=h[1]; V p0=rd(f,nv),i0=rd(f,nv),G=rd(f,nv*nv); (void)N;
 struct Bk{int k,r,N;V B,W,R,RT,lo,hi,T,Q,AR,YR;}; std::vector<Bk> bk(nb); timespec a0,a1; clock_gettime(CLOCK_MONOTONIC,&a0); long bad=0,Mt=0;
 for(auto&b:bk){ V h2=rd(f,3);const int k=b.k=h2[0],r=b.r=h2[1],N=b.N=h2[2]; b.B=rd(f,nv*k);b.W=rd(f,k*nv);b.R=rd(f,nv*r);b.RT=rd(f,r*nv);b.lo=rd(f,k);b.hi=rd(f,k);
 auto&B=b.B;auto&RT=b.RT;auto&lo=b.lo;auto&hi=b.hi;auto&T=b.T; long M=1;for(int a=0;a<k;++a)M*=N; Mt+=M; T.resize(M*r); V p(nv),cu(nv),J(nv*nv); m.v=m.vdc;
 for(long g=0;g<M;++g){ long gg=g; std::vector<int> ix(k); for(int a=k-1;a>=0;--a){ix[a]=gg%N;gg/=N;} int row=(g/N)&1; if(row)ix[k-1]=N-1-ix[k-1];  // di zigzag de co diem dau tot
  long id=0;for(int a=0;a<k;++a)id=id*N+ix[a];
  V dp(nv,0.0); for(int i=0;i<nv;++i){for(int a=0;a<k;++a)dp[i]+=B[i*k+a]*(lo[a]+(hi[a]-lo[a])*ix[a]/(N-1)); p[i]=p0[i]+dp[i];}
  m.luValid=false; if(!m.newton(p.data(),100,1e-9)){ m.v=m.vdc; m.luValid=false; if(!m.newton(p.data(),400,1e-9,true))++bad; }
  m.eval(m.v.data(),cu.data(),J.data()); for(int q=0;q<r;++q){double s=0;for(int i=0;i<nv;++i){double e=cu[i]-i0[i];for(int j=0;j<nv;++j)e-=G[i*nv+j]*dp[j];s+=RT[q*nv+i]*e;}T[id*r+q]=s;} }
 } fclose(f); clock_gettime(CLOCK_MONOTONIC,&a1); fprintf(stderr,"build %.2fs bad %ld/%ld ",a1.tv_sec-a0.tv_sec+(a1.tv_nsec-a0.tv_nsec)*1e-9,bad,Mt);
 int n1=ns+2; V P(nv*n1),Z(nv*n1),A(ns*n1),Y(n1);
 for(int i=0;i<nv;++i){for(int j=0;j<ns;++j)P[i*n1+j]=m.PU[i*ns+j];P[i*n1+ns]=m.Pu[i];P[i*n1+ns+1]=m.Pdc[i]-p0[i];}
 for(int i=0;i<nv;++i)for(int j=0;j<n1;++j){double s=j==ns+1?i0[i]:0;for(int l=0;l<nv;++l)s+=G[i*nv+l]*P[l*n1+j];Z[i*n1+j]=s;}
 for(auto&b:bk){ b.Q.resize(b.k*n1);b.AR.resize(ns*b.r);b.YR.resize(b.r); for(int a=0;a<b.k;++a)for(int j=0;j<n1;++j){double s=j==ns+1?-b.lo[a]:0;for(int l=0;l<nv;++l)s+=b.W[a*nv+l]*P[l*n1+j];b.Q[a*n1+j]=s*(b.N-1)/(b.hi[a]-b.lo[a]);}
  for(int q=0;q<b.r;++q){double s=0;for(int l=0;l<nv;++l)s-=m.DN[l]*b.R[l*b.r+q];b.YR[q]=s;for(int i=0;i<ns;++i){s=0;for(int l=0;l<nv;++l)s-=m.SN[i*nv+l]*b.R[l*b.r+q];b.AR[i*b.r+q]=s;}} }
 for(int i=0;i<ns;++i){for(int j=0;j<n1;++j){double s=j<ns?m.SU[i*ns+j]:j==ns?m.Su[i]:m.Sdc[i];for(int l=0;l<nv;++l)s-=m.SN[i*nv+l]*Z[l*n1+j];A[i*n1+j]=s;}}
 for(int j=0;j<n1;++j){double s=j<ns?m.DU[j]:j==ns?m.Du:m.Ddc;for(int l=0;l<nv;++l)s-=m.DN[l]*Z[l*n1+j];Y[j]=s;}
 double wmax=0; long clip=0;
 for(int a=4;a+1<c;a+=2){ FILE*g=fopen(v[a],"rb"); V x;double u;while(fread(&u,8,1,g)==1)x.push_back(u);fclose(g); V y(x.size()); m.prepare(*orc::configs[0],atof(v[1]),nullptr);
  double best=1e9; for(int rep=0;rep<3;++rep){ V s(n1),s2(n1); for(int i=0;i<ns;++i)s[i]=m.sdc.size()?m.sdc[i]:m.s[i]; s[ns+1]=s2[ns+1]=1; timespec b0,b1; clock_gettime(CLOCK_MONOTONIC,&b0); long cl=0;
   for(size_t n=0;n<x.size();++n){ s[ns]=x[n]; double o=0;for(int j=0;j<n1;++j)o+=Y[j]*s[j]; for(int i=0;i<ns;++i){double o2=0;const double*aa=&A[i*n1];for(int j=0;j<n1;++j)o2+=aa[j]*s[j];s2[i]=o2;}
 for(auto&b:bk){const int k=b.k,r=b.r,N=b.N; double t[8]; int ix[4]; double w[4][4]; for(int a2=0;a2<k;++a2){ double q=0;const double*qq=&b.Q[a2*n1];for(int j=0;j<n1;++j)q+=qq[j]*s[j]; int z=int(q); if(q<1)z=1; if(z>N-3)z=N-3; double d=q-z; if(d<-1){d=-1;++cl;}if(d>2){d=2;++cl;}
      ix[a2]=z-1; w[a2][0]=-d*(d-1)*(d-2)/6;w[a2][1]=(d+1)*(d-1)*(d-2)/2;w[a2][2]=-(d+1)*d*(d-2)/2;w[a2][3]=(d+1)*d*(d-1)/6; }
     for(int q=0;q<r;++q)t[q]=0; const double*TT=b.T.data();
     if(k==1){for(int e=0;e<4;++e){const double*c1=TT+(ix[0]+e)*r;for(int q=0;q<r;++q)t[q]+=w[0][e]*c1[q];}}
     else if(k==2){for(int d=0;d<4;++d)for(int e=0;e<4;++e){const double ww=w[0][d]*w[1][e];const double*c1=TT+(long(ix[0]+d)*N+ix[1]+e)*r;for(int q=0;q<r;++q)t[q]+=ww*c1[q];}}
     else for(int d=0;d<4;++d)for(int e=0;e<4;++e){double w2=w[0][d]*w[1][e];for(int g2=0;g2<4;++g2){const double ww=w2*w[2][g2];const double*c1=TT+((long(ix[0]+d)*N+ix[1]+e)*N+ix[2]+g2)*r;for(int q=0;q<r;++q)t[q]+=ww*c1[q];}}
      for(int q=0;q<r;++q)o+=b.YR[q]*t[q]; for(int i=0;i<ns;++i)for(int q=0;q<r;++q)s2[i]+=b.AR[i*r+q]*t[q]; } y[n]=o; std::swap(s,s2); s[ns+1]=1; }
   clock_gettime(CLOCK_MONOTONIC,&b1); best=std::min(best,(b1.tv_sec-b0.tv_sec)*1e9+(b1.tv_nsec-b0.tv_nsec)); clip=cl; }
  double nsT=best/x.size(); best=1e9; V yr(x.size()); for(int rep=0;rep<2;++rep){ m.prepare(*orc::configs[0],atof(v[1]),nullptr); timespec b0,b1; clock_gettime(CLOCK_MONOTONIC,&b0); for(size_t n=0;n<x.size();++n)yr[n]=m.process(x[n]); clock_gettime(CLOCK_MONOTONIC,&b1); best=std::min(best,(b1.tv_sec-b0.tv_sec)*1e9+(b1.tv_nsec-b0.tv_nsec)); }
  g=fopen(v[a+1],"wb"); fwrite(yr.data(),8,yr.size(),g); fwrite(y.data(),8,y.size(),g); fclose(g); printf("%g %g %ld\n",nsT,best/x.size(),clip); } }
