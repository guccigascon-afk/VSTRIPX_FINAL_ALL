// sub1: prototype. A = outer-rate model, B = same circuit at m x outer rate. One trapezoidal step when the device currents stay on their chord, m steps otherwise; output = order-2 B-spline over the virtual fine grid.
#include GEAR
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <ctime>
#include <vector>
#ifndef MSUB
#define MSUB 4
#endif
#ifndef TOL
static double gTol=std::getenv("TOL")?std::atof(std::getenv("TOL")):1e-3;
#define TOL gTol
#endif
#ifndef NTAP
#define NTAP 12
#endif
static double cpu(){timespec t;clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t);return t.tv_sec+1e-9*t.tv_nsec;}
using gmkdk::Model;
struct Sub {
  static constexpr int m=MSUB, NT=NTAP, H=NT/2;
  Model A,B; int nv=0,ns=0;
  double tap[m][NT];                       // tap[j]: value j/m after the centre sample
  double wa[m+1][4];                       // unused
  double wM0[4],wM1[4];                    // Hermite moments (y0,y1,d0,d1) on the fine grid
  double x[2*NT]; int xp=0;
  std::vector<double> s0,s20,v0,vp0,vpp0,i0,i1,vm,im,di,dvv;
  double env=0,decay=0; long dbg=std::getenv("DBG")?std::atol(std::getenv("DBG")):0; bool wasLin=true,lastHard=false,inB=false,i0ok=false;
  // output pipeline: intervals k; y at nodes
  struct Iv{double y0,y1,dL,dR;double M0,M1;bool hard;}; Iv iv[4]; // iv[3] newest
  long nh=0,nc=0,n=0;
  void prepare(double fs,const double*P){
    A.prepare(*NS::configs[0],fs,P);B.prepare(*NS::configs[0],fs*m,P);A.setRtMode(true);B.setRtMode(true);nv=A.nv;ns=A.ns;
    for(auto*q:{&s0,&s20})q->assign(ns,0.); for(auto*q:{&v0,&vp0,&vpp0,&i0,&i1,&vm,&im,&di,&dvv})q->assign(nv,0.);
    A.s2=A.s;B.s2=B.s;
    for(int j=0;j<m;++j){double t=double(j)/m,sum=0;for(int k=0;k<NT;++k){double d=(k-(H-1))-t,w;double a=d/H; w=std::fabs(a)<1?std::cyl_bessel_i(0.,7.*std::sqrt(1-a*a))/std::cyl_bessel_i(0.,7.):0; double sc=std::fabs(d)<1e-12?1:std::sin(M_PI*d)/(M_PI*d); tap[j][k]=sc*w; sum+=tap[j][k];} for(int k=0;k<NT;++k)tap[j][k]/=sum;}
    for(int c=0;c<4;++c){wM0[c]=wM1[c]=0;for(int j=0;j<=m;++j){double t=double(j)/m,h[4]={(1+2*t)*(1-t)*(1-t),t*t*(3-2*t),t*(1-t)*(1-t),t*t*(t-1)},e=(j==0||j==m)?.5:1.;wM0[c]+=e*(1-t)*h[c]/m;wM1[c]+=e*t*h[c]/m;}}
    decay=std::exp(-1./(fs*0.05)); double y=A.ydc; for(auto&q:iv)q={y,y,0,0,.5*y,.5*y,false}; for(double&q:x)q=0; env=0;wasLin=true;lastHard=inB=false;nh=nc=n=0;i0ok=false;xp=0;
  }
  static void conv(Model&F,Model&T,double r){ // state of F -> T, K_T = r K_F
    for(int k=0;k<F.ns;++k){double q=.5*(F.s[k]+F.s2[k])*r,i=.5*(F.s[k]-F.s2[k]);T.s[k]=q+i;T.s2[k]=q-i;}
    for(size_t d=0;d<F.dev.size();++d){T.dev[d].p[4]=F.dev[d].kind==2?F.dev[d].p[4]:T.dev[d].p[4]; if(F.dev[d].kind==6)T.dev[d].p[10]=F.dev[d].p[10];}
  }
  static double proj(const Model&M,const double*e){const int nv=M.nv; double y=0;for(int q=0;q<nv;++q)y+=M.DN[q]*e[q]; double z=0;for(int k=0;k<M.ns;++k){double t=0;for(int q=0;q<nv;++q)t+=M.SN[k*nv+q]*e[q];z+=M.DU[k]*t;} return std::fabs(y)+std::fabs(z);}
  // volts at the output caused by the current deviation d at the middle of a step; circuit reaction from the slopes at the chord middle vm_
  static double measure(Model&M,const std::vector<double>&d,const std::vector<double>&vm_,double lim){
    if(proj(M,d.data())<=lim)return 0; const int nv=M.nv; double a[64],e[64];
    M.eval(vm_.data(),M.gtmp.data(),M.Ji.data());M.refreshJN<0>();M.Jf=M.Ji;M.jfOk=true;M.wiOk=false;
    for(int q=0;q<nv;++q){double t=0;for(int j=0;j<nv;++j)t-=M.Km[q*nv+j]*d[j];a[q]=t;} M.luSolve(a);
    for(int q=0;q<nv;++q){double t=d[q];for(int l=M.blk[q];l<M.blk[q]+M.bsz[q];++l)t-=M.Jf[q*nv+l]*a[l];e[q]=t;}
    return proj(M,e);
  }
  double fine(const double*xc){ // m steps of B from the present state
    double yy[m+1];yy[0]=iv[3].y1; auto&I=iv[3];
    for(int j=1;j<=m;++j){double u=0;if(j<m){for(int k=0;k<NT;++k)u+=tap[j][k]*xc[k];}else u=xc[H];
      yy[j]=B.process(u); if(j==m/2){im=B.cur;vm=B.v;}}
    double M0=.5*yy[0]/m,M1=.5*yy[m]/m;for(int j=1;j<m;++j){double t=double(j)/m;M0+=(1-t)*yy[j]/m;M1+=t*yy[j]/m;}
    push({yy[0],yy[m],(-1.5*yy[0]+2*yy[1]-.5*yy[2])*m,(1.5*yy[m]-2*yy[m-1]+.5*yy[m-2])*m,M0,M1,true}); return yy[m];
  }
  std::vector<double>*dump=nullptr;
  void push(Iv q){if(dump)dump->push_back(q.hard);iv[0]=iv[1];iv[1]=iv[2];iv[2]=iv[3];iv[3]=q;}
  double process(double u){
    ++n; x[xp]=x[xp+NT]=u;xp=(xp+1)%NT;const double*xc=x+xp; // xc[0] oldest .. xc[NT-1] newest; step goes from xc[H-1] to xc[H]
    const double un=xc[H]; bool hard; double y=0;
    if(lastHard){ if(!inB){enterB();} for(int q=0;q<nv;++q)i0[q]=B.cur[q],v0[q]=B.v[q]; y=fine(xc); hard=true; ++nh;
      for(int q=0;q<nv;++q)di[q]=im[q]-.5*(i0[q]+B.cur[q]); lastHard=measure(B,di,vm,TOL*env)>TOL*env; i0ok=false; }
    else {
      if(inB){conv(B,A,1./m);A.v=B.v;A.vprev=v0;A.vpp=v0;A.pinOk=false;inB=false;i0=B.cur;i0ok=true;}
      s0=A.s;s20=A.s2;v0=A.v;vp0=A.vprev;vpp0=A.vpp; if(nv)A.cur[0]=NAN;
      y=A.process(un); hard=false; ++nc;
      const bool lin=nv&&std::isnan(A.cur[0]); if(nv&&!(lin&&wasLin)){ if(!A.pinOk)A.eval(A.v.data(),A.cur.data(),nullptr); i1=A.cur; if(!i0ok)A.eval(v0.data(),i0.data(),nullptr);
        for(int q=0;q<nv;++q)vm[q]=.5*(v0[q]+A.v[q]); A.eval(vm.data(),im.data(),nullptr); for(int q=0;q<nv;++q)di[q]=im[q]-.5*(i0[q]+i1[q]);
        env=std::max(env*decay,std::fabs(y-A.ydc));
        hard=measure(A,di,vm,TOL*env)>TOL*env; if(dbg&&n>=dbg&&n<dbg+12){std::fprintf(stderr,"n %ld y %.4f meas %.2e env %.3f lin %d luV %d\n v0",n-1,y,measure(A,di,vm,TOL*env),env,int(lin),int(A.luValid));for(double z:v0)std::fprintf(stderr," %.4f",z);std::fprintf(stderr,"\n v1");for(double z:A.v)std::fprintf(stderr," %.4f",z);std::fprintf(stderr,"\n i0");for(double z:i0)std::fprintf(stderr," %.3e",z);std::fprintf(stderr,"\n im");for(double z:im)std::fprintf(stderr," %.3e",z);std::fprintf(stderr,"\n i1");for(double z:i1)std::fprintf(stderr," %.3e",z);std::fprintf(stderr,"\n");} i0=i1;i0ok=true;
      } else i0ok=false;
      wasLin=lin&&!hard;
      if(hard){A.s=s0;A.s2=s20;A.v=v0;A.vprev=vp0;A.vpp=vpp0;enterB();y=fine(xc);++nh;lastHard=true;i0ok=false;}
      else push({iv[3].y1,y,0,0,0,0,false});
    }
    env=std::max(env*decay,std::fabs(y-A.ydc));
    // finish interval iv[2] (iv[1] before, iv[3] after), then output at the node between iv[1] and iv[2]: latency 2 more
    Iv&I=iv[2]; if(!I.hard){ const Iv&L=iv[1],&R=iv[3]; double d0,d1; bool l=!L.hard,r=!R.hard; double c=I.y1-I.y0;
      if(l&&r){double a=L.y0,b=I.y0,cc=I.y1,d=R.y1; d0=(-2*a-3*b+6*cc-d)/6; d1=(a-6*b+3*cc+2*d)/6;} // cubic through 4 points
      else if(l){d0=.5*(I.y1-L.y0);d1=1.5*c-.5*(I.y0-L.y0);} else if(r){d1=.5*(R.y1-I.y0);d0=1.5*c-.5*(R.y1-I.y1);} else {d0=L.dR;d1=R.dL; d0=.5*(d0+c);d1=.5*(d1+c);}
      I.M0=wM0[0]*I.y0+wM0[1]*I.y1+wM0[2]*d0+wM0[3]*d1; I.M1=wM1[0]*I.y0+wM1[1]*I.y1+wM1[2]*d0+wM1[3]*d1; }
    return iv[1].M1+iv[2].M0;
  }
  void enterB(){conv(A,B,m);B.v=A.v;B.vprev=A.v;B.vpp=A.v;B.pinOk=false;B.luValid=false;inB=true;}
  double latency()const{return H-1+2;}
};
int main(int c,char**v){ const double fs=std::atof(v[1]); double P[16]; for(double&q:P)q=std::atof(v[2]); const int reps=std::atoi(v[3]);
 for(int a=4;a+1<c;a+=2){ std::FILE*f=std::fopen(v[a],"rb"); if(!f)return 2; std::fseek(f,0,SEEK_END); size_t n=size_t(std::ftell(f))/8; std::rewind(f); std::vector<double>x(n),y(n); if(std::fread(x.data(),8,n,f)!=n)return 2; std::fclose(f);
  double best=1e9; long bad=0; static Sub S; for(int r=0;r<reps;++r){ S.prepare(fs,P); if(!S.A.dcok)return 3; double t=cpu(); std::vector<double>fl;if(std::getenv("DUMP"))S.dump=&fl;for(size_t i=0;i<n;++i)y[i]=S.process(x[i]);if(S.dump){std::FILE*g=std::fopen(std::getenv("DUMP"),"wb");std::fwrite(fl.data(),8,fl.size(),g);std::fclose(g);S.dump=nullptr;} best=std::min(best,cpu()-t); bad=S.A.fails+S.B.fails; }
  if(std::getenv("SUBSTAT"))std::fprintf(stderr,"hard %.1f %% coarse %.1f %%\n",100.*S.nh/n,100.*S.nc/n);
  f=std::fopen(v[a+1],"wb"); std::fwrite(y.data(),8,n,f); std::fclose(f); std::printf("%ld %.3f %.6f 2\n",bad,100*best/(double(n)/fs),S.latency()); } }
