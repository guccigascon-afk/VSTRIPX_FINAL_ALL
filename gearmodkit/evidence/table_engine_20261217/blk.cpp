// Bang theo KHOI: moi khoi (toi da 2 cong) mot bang 2 chieu i_b(p_b) voi K_bb cua no; ghep cheo giua khoi bang SW vong quet. Thoi gian khong doi.
#include "orc_dk.h"
#include <cstdio>
#include <cstdlib>
#include <ctime>
using V=std::vector<double>;
static V rd(FILE*f,size_t n){V a(n);if(fread(a.data(),8,n,f)!=n)abort();return a;}
struct Blk{ int n,c[2]; double lo[2],hi[2],K[4],p0[2],i0[2],G[4],W[4],Wi[4]; V T; };
// args: fs N sweeps cfg in out ... ; cfg: nb | per block: n c0 c1 p0[2] i0[2] G[4] W[4] (q=W dp) lo[2] hi[2]
int main(int c,char**v){ gmkdk::Model m; m.prepare(*orc::configs[0],atof(v[1]),nullptr); const int N=atoi(v[2]),SW=atoi(v[3]),nv=m.nv,ns=m.ns; FILE*f=fopen(v[4],"rb"); int nb=int(rd(f,1)[0]); std::vector<Blk> B(nb);
 for(auto&b:B){V h=rd(f,3);b.n=h[0];b.c[0]=h[1];b.c[1]=h[2];V x=rd(f,16);for(int i=0;i<2;++i){b.p0[i]=x[i];b.i0[i]=x[2+i];b.lo[i]=x[12+i];b.hi[i]=x[14+i];}for(int i=0;i<4;++i){b.G[i]=x[4+i];b.W[i]=x[8+i];b.K[i]=m.Km[b.c[i/2]*nv+b.c[i%2]];} double d=b.W[0]*b.W[3]-b.W[1]*b.W[2];b.Wi[0]=b.W[3]/d;b.Wi[1]=-b.W[1]/d;b.Wi[2]=-b.W[2]/d;b.Wi[3]=b.W[0]/d;} fclose(f);
 FILE*ti=getenv("TIN")?fopen(getenv("TIN"),"rb"):nullptr; timespec a0,a1; clock_gettime(CLOCK_MONOTONIC,&a0); long bad=0; V cu(nv),J(nv*nv);
 for(auto&b:B){ b.T.resize(size_t(N)*N*2); if(ti){if(fread(b.T.data(),8,b.T.size(),ti)!=b.T.size())abort();continue;}
  V vv=m.vdc; const int x0=b.c[0],x1=b.c[1]; for(long g=0;g<long(N)*N;++g){ int a=g/N,e=g%N; if(a&1)e=N-1-e; double q0=b.lo[0]+(b.hi[0]-b.lo[0])*a/(N-1),q1=b.lo[1]+(b.hi[1]-b.lo[1])*e/(N-1),d0=b.Wi[0]*q0+b.Wi[1]*q1,d1=b.Wi[2]*q0+b.Wi[3]*q1,P0=b.p0[0]+d0,P1=b.p0[1]+d1; bool ok=false;
   auto res=[&](double&r0,double&r1){m.eval(vv.data(),cu.data(),J.data());r0=vv[x0]+b.K[0]*cu[x0]+b.K[1]*cu[x1]-P0;r1=vv[x1]+b.K[2]*cu[x0]+b.K[3]*cu[x1]-P1;};
   for(int tr=0;tr<2&&!ok;++tr){ if(tr){vv=m.vdc;} double r0,r1; res(r0,r1); double en=std::hypot(r0,r1); for(int it=0;it<200;++it){ if(en<1e-11){ok=true;break;} double j00=J[x0*nv+x0],j01=J[x0*nv+x1],j10=J[x1*nv+x0],j11=J[x1*nv+x1]; double A=1+b.K[0]*j00+b.K[1]*j10,Bb=b.K[0]*j01+b.K[1]*j11,C=b.K[2]*j00+b.K[3]*j10,D=1+b.K[2]*j01+b.K[3]*j11,dt=A*D-Bb*C; double s0=(D*r0-Bb*r1)/dt,s1=(A*r1-C*r0)/dt; double o0=vv[x0],o1=vv[x1],st=1; bool dn=false; for(int h=0;h<40;++h){vv[x0]=o0-st*s0;vv[x1]=o1-st*s1;res(r0,r1);double e2=std::hypot(r0,r1);if(std::isfinite(e2)&&e2<en){en=e2;dn=true;break;}st*=.5;} if(!dn){ok=en<1e-8;break;} } } if(!ok)++bad;
   m.eval(vv.data(),cu.data(),J.data()); size_t id=(size_t(a)*N+e)*2; b.T[id]=cu[x0]-b.i0[0]-b.G[0]*d0-b.G[1]*d1; b.T[id+1]=cu[x1]-b.i0[1]-b.G[2]*d0-b.G[3]*d1; } }
 if(ti)fclose(ti); clock_gettime(CLOCK_MONOTONIC,&a1); fprintf(stderr,"build %.3fs bad %ld",a1.tv_sec-a0.tv_sec+(a1.tv_nsec-a0.tv_nsec)*1e-9,bad); if(getenv("TOUT")){FILE*to=fopen(getenv("TOUT"),"wb");for(auto&b:B)fwrite(b.T.data(),8,b.T.size(),to);fclose(to);}
 const int n1=ns+2,nr=nv+ns+1,NR=(nr+3)/4*4; V M1(n1*NR),M2(nv*NR);   // [p ; x' ; y] = M1 [x u 1] - M2 i, theo cot
 for(int j=0;j<n1;++j){for(int i=0;i<nv;++i)M1[j*NR+i]=j<ns?m.PU[i*ns+j]:j==ns?m.Pu[i]:m.Pdc[i];for(int i=0;i<ns;++i)M1[j*NR+nv+i]=j<ns?m.SU[i*ns+j]:j==ns?m.Su[i]:m.Sdc[i];M1[j*NR+nv+ns]=j<ns?m.DU[j]:j==ns?m.Du:m.Ddc;}
 for(int j=0;j<nv;++j){for(int i=0;i<ns;++i)M2[j*NR+nv+i]=m.SN[i*nv+j];M2[j*NR+nv+ns]=m.DN[j];}
 for(int a=5;a+1<c;a+=2){ FILE*g=fopen(v[a],"rb"); V x;double u;while(fread(&u,8,1,g)==1)x.push_back(u);fclose(g); V y(x.size()); double best=1e9; long cl=0;
  for(int rep=0;rep<3;++rep){ m.prepare(*orc::configs[0],atof(v[1]),nullptr); alignas(64) double s[72]={0},o[96],i_[16]={0}; for(int i=0;i<ns;++i)s[i]=m.sdc.size()?m.sdc[i]:m.s[i]; s[ns+1]=1; m.eval(m.vdc.data(),cu.data(),J.data()); for(int i=0;i<nv;++i)i_[i]=cu[i]; cl=0; timespec b0,b1; clock_gettime(CLOCK_MONOTONIC,&b0);
   for(size_t n=0;n<x.size();++n){ s[ns]=x[n]; for(int i=0;i<NR;++i)o[i]=0; for(int j=0;j<n1;++j){const double z=s[j];const double*q=&M1[j*NR];for(int i=0;i<NR;++i)o[i]+=z*q[i];}
    for(int sw=0;sw<SW;++sw)for(auto&b:B){ double d[2]={0,0}; for(int e=0;e<2;++e){double p=o[b.c[e]];const double*k=&m.Km[b.c[e]*nv];for(int j=0;j<nv;++j)if(j!=b.c[0]&&j!=b.c[1])p-=k[j]*i_[j];d[e]=p-b.p0[e];}
      double w[2][4];int ix[2];for(int e=0;e<2;++e){double q=(b.W[2*e]*d[0]+b.W[2*e+1]*d[1]-b.lo[e])/(b.hi[e]-b.lo[e])*(N-1);cl+=q<0||q>N-1;q=std::min(std::max(q,0.),N-1.);int z=int(q);z=std::min(std::max(z,1),N-3);double t=q-z;ix[e]=z-1;w[e][0]=-t*(t-1)*(t-2)/6;w[e][1]=(t+1)*(t-1)*(t-2)/2;w[e][2]=-(t+1)*t*(t-2)/2;w[e][3]=(t+1)*t*(t-1)/6;}
      double t0=0,t1=0;for(int a2=0;a2<4;++a2){const double*q=&b.T[(size_t(ix[0]+a2)*N+ix[1])*2];double u0=0,u1=0;for(int e=0;e<4;++e){u0+=w[1][e]*q[2*e];u1+=w[1][e]*q[2*e+1];}t0+=w[0][a2]*u0;t1+=w[0][a2]*u1;}
      i_[b.c[0]]=b.i0[0]+b.G[0]*d[0]+b.G[1]*d[1]+t0;i_[b.c[1]]=b.i0[1]+b.G[2]*d[0]+b.G[3]*d[1]+t1; }
    for(int j=0;j<nv;++j){const double z=i_[j];const double*q=&M2[j*NR];for(int i=0;i<NR;++i)o[i]-=z*q[i];} for(int i=0;i<ns;++i)s[i]=o[nv+i]; y[n]=o[nv+ns]; }
   clock_gettime(CLOCK_MONOTONIC,&b1); best=std::min(best,(b1.tv_sec-b0.tv_sec)*1e9+(b1.tv_nsec-b0.tv_nsec)); }
  double nsT=best/x.size(); best=1e9; V yr(x.size()); for(int rep=0;rep<2;++rep){ m.prepare(*orc::configs[0],atof(v[1]),nullptr); timespec b0,b1; clock_gettime(CLOCK_MONOTONIC,&b0); for(size_t n=0;n<x.size();++n)yr[n]=m.process(x[n]); clock_gettime(CLOCK_MONOTONIC,&b1); best=std::min(best,(b1.tv_sec-b0.tv_sec)*1e9+(b1.tv_nsec-b0.tv_nsec)); }
  g=fopen(v[a+1],"wb"); fwrite(yr.data(),8,yr.size(),g); fwrite(y.data(),8,y.size(),g); fclose(g); printf("%g %g %ld\n",nsT,best/x.size(),cl); } }
