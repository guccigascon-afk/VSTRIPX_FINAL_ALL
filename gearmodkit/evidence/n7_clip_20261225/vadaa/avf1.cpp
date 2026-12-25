// Prototype 1: segment-averaged currents (average vector field) inside the implicit DK solve, brute quadrature. Interface = lab/plain.cpp.
#include GEAR
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <vector>
#ifndef ORD
#define ORD 1
#endif
#ifndef KEF
#define KEF 1e4
#endif
using V=std::vector<double>;
static double cpu(){timespec t;clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t);return t.tv_sec+1e-9*t.tv_nsec;}
struct Avf{ gmkdk::Model m; int nv,ns; double Ks; long fails=0,its=0,n=0;
 V Pu,Pdc,PU,Km,Su,Sdc,SU,SN,DU,DN; double Du,Ddc;            // endpoint matrices (backward Euler over h/KEF from the end state)
 V S,Sn,e0,e1,ib,it,i1,J1,Jb,vv,ii,JJ,a,B,vn; V iprev; double yt0=0; V tq,wq; V Shist;
 void prep(const gmkdk::Config&c,double fs,const double*P){ m.prepare(c,fs,P); nv=m.nv; ns=m.ns; const double K=m.K; m.rebuild(KEF*K); Ks=KEF;
  Pu=m.Pu;Pdc=m.Pdc;PU=m.PU;Km=m.Km;DU=m.DU;DN=m.DN;Du=m.Du;Ddc=m.Ddc; for(double&q:PU)q*=Ks; for(double&q:DU)q*=Ks; m.rebuild(K);
  S=m.sdc; Sn=S; Shist=S; e0=m.vdc; e1=e0; for(V*q:{&ib,&it,&i1,&vv,&ii,&a,&vn,&iprev})q->assign(nv,0); for(V*q:{&J1,&Jb,&JJ,&B})q->assign(nv*nv,0);
  for(int q=0;q<nv;++q)for(int j=0;j<nv;++j){double x=0;for(int i=0;i<ns;++i)x+=PU[q*ns+i]*m.SN[i*nv+j];B[q*nv+j]=x;}
  static const double g[4]={-.861136311594052575,-.339981043584856265,.339981043584856265,.861136311594052575},w[4]={.347854845137453857,.652145154862546143,.652145154862546143,.347854845137453857};
  V br{0}; for(int k=9;k>=1;--k)br.push_back(std::pow(2.,-k)); for(int k=2;k<=9;++k)br.push_back(1-std::pow(2.,-k)); br.push_back(1); tq.clear();wq.clear();
  for(size_t p=0;p+1<br.size();++p)for(int j=0;j<4;++j){double h=br[p+1]-br[p];tq.push_back(br[p]+h*(g[j]+1)/2);wq.push_back(h*w[j]/2);} fails=its=n=0; yt0=0; }
 void avg(bool jac){ std::fill(ib.begin(),ib.end(),0);std::fill(it.begin(),it.end(),0);if(jac)std::fill(Jb.begin(),Jb.end(),0);
  for(size_t q=0;q<tq.size();++q){double t=tq[q],w=wq[q];for(int k=0;k<nv;++k)vv[k]=e0[k]+t*(e1[k]-e0[k]);m.eval(vv.data(),ii.data(),jac?JJ.data():nullptr);
   for(int k=0;k<nv;++k){ib[k]+=w*ii[k];it[k]+=w*t*ii[k];} if(jac)for(int k=0;k<nv*nv;++k)Jb[k]+=w*t*JJ[k];} }
 double res(const V&A,V&r){ double mx=0; for(int q=0;q<nv;++q){double x=A[q]-e1[q];for(int j=0;j<nv;++j)x-=B[q*nv+j]*ib[j]+Km[q*nv+j]*i1[j];r[q]=x;mx=std::max(mx,std::fabs(x));} return std::isfinite(mx)?mx:1e300; }
 // ub: mean of u over the sample, um: int tau u, u1: end value
 double step(double ub,double um,double u1){ ++n; V r(nv),L(nv*nv); 
  for(int i=0;i<ns;++i){double x=m.Su[i]*ub+m.Sdc[i];for(int j=0;j<ns;++j)x+=m.SU[i*ns+j]*S[j];Sn[i]=x;}
  for(int q=0;q<nv;++q){double x=Pu[q]*u1+Pdc[q];for(int i=0;i<ns;++i)x+=PU[q*ns+i]*Sn[i];a[q]=x;}
  bool ok=nv==0; if(nv){ 
   for(int att=0;att<2&&!ok;++att){ if(att)e1=e0; std::fill(J1.begin(),J1.end(),0); std::fill(JJ.begin(),JJ.end(),0);
   for(int k=0;k<200&&!ok;++k){ ++its; m.eval(e1.data(),i1.data(),J1.data()); avg(true); double r0=res(a,r);
    for(int q=0;q<nv;++q)for(int j=0;j<nv;++j){double x=q==j;for(int l=0;l<nv;++l)x+=B[q*nv+l]*Jb[l*nv+j]+Km[q*nv+l]*J1[l*nv+j];L[q*nv+j]=x;}
    for(int c=0;c<nv;++c){int p=c;for(int i=c+1;i<nv;++i)if(std::fabs(L[i*nv+c])>std::fabs(L[p*nv+c]))p=i;if(p!=c){for(int j=0;j<nv;++j)std::swap(L[c*nv+j],L[p*nv+j]);std::swap(r[c],r[p]);}
     for(int i=c+1;i<nv;++i){double f=L[i*nv+c]/L[c*nv+c];if(f!=0){for(int j=c;j<nv;++j)L[i*nv+j]-=f*L[c*nv+j];r[i]-=f*r[c];}}}
    for(int i=nv-1;i>=0;--i){double x=r[i];for(int j=i+1;j<nv;++j)x-=L[i*nv+j]*r[j];r[i]=x/L[i*nv+i];}
    V old=e1; double lam=1; for(int q=0;q<nv;++q)vn[q]=old[q]+r[q]; bool cl=m.limit(vn.data(),old.data()); e1=vn; double dm=0; for(int q=0;q<nv;++q)dm=std::max(dm,std::fabs(e1[q]-old[q]));
    if(att){V rr(nv); for(;lam>1e-4;lam*=.5){for(int q=0;q<nv;++q)vn[q]=old[q]+lam*r[q];m.limit(vn.data(),old.data());e1=vn;m.eval(e1.data(),i1.data(),nullptr);avg(false);if(res(a,rr)<r0)break;}}
    if(!cl&&dm<1e-9)ok=true; if(!std::isfinite(dm))break; } }
   m.eval(e1.data(),i1.data(),nullptr); avg(false); if(!ok)++fails; }
  for(int i=0;i<ns;++i)for(int q=0;q<nv;++q)Sn[i]-=m.SN[i*nv+q]*ib[q];
  double y; if(ORD==1){ y=m.Du*ub+m.Ddc; for(int i=0;i<ns;++i)y+=m.DU[i]*S[i]; for(int q=0;q<nv;++q)y-=m.DN[q]*ib[q]; }
  else { // triangle around the previous sample time: rising part of the previous segment + falling part of this one
   double fa=Du*(ub-um)+Ddc*.5,ri=Du*um+Ddc*.5; for(int q=0;q<nv;++q){fa-=DN[q]*(ib[q]-it[q]);ri-=DN[q]*it[q];}
   double st=0; for(int i=0;i<ns;++i)st+=DU[i]*(S[i]+(Sn[i]-2*S[i]+Shist[i])/12); y=yt0+fa+st; yt0=ri; Shist=S; }
  std::swap(S,Sn); std::swap(e0,e1); for(int q=0;q<nv;++q)e1[q]=2*e0[q]-e1[q]; if(nv){vn=e1;m.limit(vn.data(),e0.data());e1=vn;} return y; }
};
int main(int c,char**v){ const double fs=std::atof(v[1]); double P[16]; for(double&q:P)q=std::atof(v[2]); const int reps=std::atoi(v[3]);
 // moments of the degree-7 interpolant of u over [0,1] from nodes -3..4
 double Wb[8],Wm[8]; for(int j=0;j<8;++j){double p[8]={1};int d=0;double den=1;for(int k=0;k<8;++k)if(k!=j){for(int i=++d;i>=0;--i)p[i]=(i?p[i-1]:0)-(k-3)*(i<d?p[i]:0);den*=j-k;}Wb[j]=Wm[j]=0;for(int i=0;i<8;++i){Wb[j]+=p[i]/den/(i+1);Wm[j]+=p[i]/den/(i+2);}}
 for(int a=4;a+1<c;a+=2){ std::FILE*f=std::fopen(v[a],"rb"); if(!f)return 2; std::fseek(f,0,SEEK_END); size_t n=size_t(std::ftell(f))/8; std::rewind(f); V x(n+16),y(n); if(std::fread(x.data()+8,8,n,f)!=n)return 2; std::fclose(f);
  double best=1e9; long bad=0; for(int r=0;r<reps;++r){ static Avf m; m.prep(*NS::configs[0],fs,P); if(!m.m.dcok)return 3; double t=cpu(); const double*u=x.data()+8;
   for(long i=0;i<(long)n;++i){ // this step covers samples [i-4, i-3]... nodes i-7..i
    double b=0,mm=0;const double*q=u+i-7;for(int j=0;j<8;++j){b+=Wb[j]*q[j];mm+=Wm[j]*q[j];} y[i]=m.step(b,mm,q[4]); } best=std::min(best,cpu()-t); bad=m.fails; if(getenv("AVFV"))fprintf(stderr,"it/sample %.2f\n",double(m.its)/n);}
  f=std::fopen(v[a+1],"wb"); std::fwrite(y.data(),8,n,f); std::fclose(f); std::printf("%ld %.3f %g %d\n",bad,100*best/(double(n)/fs),ORD==1?3.5:4.0,ORD); } }
