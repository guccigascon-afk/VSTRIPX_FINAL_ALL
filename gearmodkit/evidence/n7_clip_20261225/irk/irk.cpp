// irk: M steps of circuit time inside each outer sample, then the mean over a two-sample triangle (order-2 B-spline), then a 5-tap FIR that undoes the triangle's
// exactly known droop up to 20 kHz. No switching. SCHEME 0 = trapezoidal steps (today's rule); 1 = TR-BDF2 with gamma = 2 - sqrt 2 (Bank 1985; L-stable, both stages the
// same matrices: Bonaventura & Della Rocca, MOX 50/2020, eq. (1)-(2)). A stage of any DIRK method is one ordinary solve of the runtime: the state it reads is s = K Q
// (Q = the known part of the stage's charge), it writes s2 (old) and s (new) with K q = (s+s2)/2, q' = (s-s2)/2.
#include GEAR
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <ctime>
#include <vector>
#ifndef MSUB
#define MSUB 4
#endif
#ifndef SCHEME
#define SCHEME 1
#endif
#ifndef NTAP
#define NTAP 12
#endif
static double cpu(){timespec t;clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t);return t.tv_sec+1e-9*t.tv_nsec;}
struct Irk{
  static constexpr int m=MSUB,NT=NTAP,H=NT/2,P=SCHEME==1?2*m:m; gmkdk::Model M; int ns=0;
  double tau[P+1],w0[P+1],w1[P+1],tap[P+1][NT],c[3],x[2*NT],o[5]; int xp=0; double pend=0,yl=0; std::vector<double> kq,qd;
  const double g=2-std::sqrt(2.),R=(std::sqrt(2.)/4)/(g/2);
  void prepare(double fs,const double*pot){
    M.prepare(*NS::configs[0],SCHEME==1?fs*m/g:fs*m,pot);M.setRtMode(true);M.fails=0;ns=M.ns;kq.assign(ns,0);qd.assign(ns,0);for(int i=0;i<ns;++i)kq[i]=M.s[i];
    for(int i=0;i<=P;++i)tau[i]=SCHEME==1?((i/2)+(i&1?g:0.))/m:double(i)/m;
    for(int i=0;i<=P;++i){double sum=0;for(int k=0;k<NT;++k){double d=(k-(H-1))-tau[i],a=d/H,w=std::fabs(a)<1?std::cyl_bessel_i(0.,7.*std::sqrt(1-a*a))/std::cyl_bessel_i(0.,7.):0,sc=std::fabs(d)<1e-12?1:std::sin(M_PI*d)/(M_PI*d);sum+=tap[i][k]=sc*w;}for(int k=0;k<NT;++k)tap[i][k]/=sum;w0[i]=w1[i]=0;}
    for(int i=0;i<P;++i){double a=tau[i],b=tau[i+1],h=b-a; w1[i]+=h*(2*a+b)/6;w1[i+1]+=h*(a+2*b)/6; w0[i]+=h/2-h*(2*a+b)/6;w0[i+1]+=h/2-h*(a+2*b)/6;} // piecewise linear y times t, 1-t
    auto resp=[&](double w){double r=0;for(int i=0;i<=P;++i)r+=w0[i]*std::cos(w*tau[i])+w1[i]*std::cos(w*(1-tau[i]));return r;};
    double W=2*M_PI*20000/fs,wa=.7*W,A[2][2],b[2];for(int r=0;r<2;++r){double w=r?W:wa;A[r][0]=2*(std::cos(w)-1);A[r][1]=2*(std::cos(2*w)-1);b[r]=1/resp(w)-1;}
    double D=A[0][0]*A[1][1]-A[0][1]*A[1][0];c[1]=(b[0]*A[1][1]-A[0][1]*b[1])/D;c[2]=(A[0][0]*b[1]-A[1][0]*b[0])/D;c[0]=1-2*c[1]-2*c[2];
    for(double&q:x)q=0;xp=0;yl=M.ydc;pend=0;for(int i=0;i<=P;++i)pend+=w1[i]*yl;for(double&q:o)q=yl;
  }
  double process(double u){
    x[xp]=x[xp+NT]=u;xp=(xp+1)%NT;const double*xc=x+xp; double m0=w0[0]*yl,m1=w1[0]*yl;
    for(int i=1;i<=P;++i){ double ui=0;for(int k=0;k<NT;++k)ui+=tap[i][k]*xc[k];
      if(SCHEME==1&&!(i&1)){ // BDF2 stage. M.s2 = K q0 - q0' .. of stage 1: s2(in) = Kq0+q0', s = Kq1+q1'
        for(int a=0;a<ns;++a){double k2=.5*(M.s[a]-M.s2[a]);M.s[a]=kq[a]+R*(qd[a]+k2);} }
      const double y=M.process(ui); m0+=w0[i]*y;m1+=w1[i]*y;yl=y;
      if(SCHEME==1&&!(i&1)){ for(int a=0;a<ns;++a){kq[a]=.5*(M.s[a]+M.s2[a]);qd[a]=.5*(M.s[a]-M.s2[a]);} } }
    const double z=pend+m0;pend=m1; for(int i=0;i<4;++i)o[i]=o[i+1];o[4]=z; return c[0]*o[2]+c[1]*(o[1]+o[3])+c[2]*(o[0]+o[4]);
  }
  double latency()const{return H-1+1+2;} // node xc[H-1] is H samples behind the newest... see README
};
int main(int c,char**v){ const double fs=std::atof(v[1]); double P[16]; for(double&q:P)q=std::atof(v[2]); const int reps=std::atoi(v[3]);
 for(int a=4;a+1<c;a+=2){ std::FILE*f=std::fopen(v[a],"rb"); if(!f)return 2; std::fseek(f,0,SEEK_END); size_t n=size_t(std::ftell(f))/8; std::rewind(f); std::vector<double>x(n),y(n); if(std::fread(x.data(),8,n,f)!=n)return 2; std::fclose(f);
  double best=1e9; long bad=0; for(int r=0;r<reps;++r){ static Irk S; S.prepare(fs,P); if(!S.M.dcok)return 3; double t=cpu(); for(size_t i=0;i<n;++i)y[i]=S.process(x[i]); best=std::min(best,cpu()-t); bad=S.M.fails; }
  f=std::fopen(v[a+1],"wb"); std::fwrite(y.data(),8,n,f); std::fclose(f); std::printf("%ld %.3f %d 0\n",bad,100*best/(double(n)/fs),NTAP/2+2); } }
