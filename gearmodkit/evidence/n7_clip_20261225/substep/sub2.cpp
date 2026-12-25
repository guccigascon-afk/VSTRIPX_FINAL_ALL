// sub2: condensed step. B = circuit at m x outer rate. A = the SAME m fine steps folded into one solve, exact for the linear part, device currents quadratic over the outer step
// (chord + curvature k t(t-1), k from the last two steps), input interpolated. State of A = [s_fine | past inputs | c0 | dc | k | M1]. When a device leaves its polynomial, the m steps of B are run instead. Output = order-2 B-spline over the fine grid.
#include GEAR
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <ctime>
#include <vector>
#ifndef MSUB
#define MSUB 8
#endif
#ifndef NTAP
#define NTAP 8
#endif
static double E(const char*k,double d){const char*s=std::getenv(k);return s?std::atof(s):d;}
static double TOL=E("TOL",1e-3),KAP=E("KAP",1),KH=E("KH",0);
static double cpu(){timespec t;clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t);return t.tv_sec+1e-9*t.tv_nsec;}
using gmkdk::Model; using V=std::vector<double>;
struct Sub {
  static constexpr int m=MSUB, NT=NTAP, H=NT/2;
  Model A,B; int nv=0,ns=0,nx=0,oX=0,oC=0,oD=0,oK=0,oM=0;
  double tap[m+1][NT]; double x[2*NT]; int xp=0;
  V sv,v0,vp0,vpp0,vm,im,di,cm; double env=0,decay=0; bool wasLin=true,lastHard=false,smooth1=false; long nh=0,nc=0; V*dump=nullptr;
  void prepare(double fs,const double*P){
    A.prepare(*NS::configs[0],fs*m,P);B.prepare(*NS::configs[0],fs*m,P);A.setRtMode(true);B.setRtMode(true);nv=B.nv;ns=B.ns;
    for(int j=0;j<=m;++j){double t=double(j)/m,sum=0;for(int k=0;k<NT;++k){double d=(k-(H-1))-t,a=d/H,w=std::fabs(a)<1?std::cyl_bessel_i(0.,5.*std::sqrt(1-a*a))/std::cyl_bessel_i(0.,5.):0,sc=std::fabs(d)<1e-12?1:std::sin(M_PI*d)/(M_PI*d); tap[j][k]=sc*w; sum+=tap[j][k];} for(int k=0;k<NT;++k)tap[j][k]/=sum;}
    // basis: 1 | s(ns) | u taps (NT) | c0 | k | c1
    const int nb=1+ns+NT+3*nv,bS=1,bU=1+ns,bC=bU+NT,bK=bC+nv,bN=bK+nv; V S(ns*nb,0.),S1,yb(nb),M0(nb,0.),M1(nb,0.),p(nv*nb,0.); for(int i=0;i<ns;++i)S[i*nb+bS+i]=1;
    for(int j=0;j<=m;++j){ double t=double(j)/m; V src(nb*(1+nv),0.); // rows: u, currents
      for(int k=0;k<NT;++k)src[bU+k]=tap[j][k]; for(int q=0;q<nv;++q){double*r=&src[(1+q)*nb];r[bC+q]=1-t;r[bN+q]=t;r[bK+q]=t*(t-1);}
      auto row=[&](double dc,double uu,const double*ss,const double*cc,V&o,int at,bool sub){for(int b=0;b<nb;++b){double a=(b==0?dc:0)+uu*src[b];for(int k=0;k<ns;++k)a+=ss[k]*S[k*nb+b];if(sub)for(int q=0;q<nv;++q)a-=cc[q]*src[(1+q)*nb+b];o[at+b]=a;}};
      if(j==0){ // y at the left node: from the state itself, y0 = y of the present point. Needs the stored end value: kept as state (see M1 use): handled by trapezoid weight 1/2m on both sides -> last y goes to the next interval through M1
        continue; }
      row(B.Ddc,B.Du,B.DU.data(),B.DN.data(),yb,0,true); double wl=(1-t)/m,wr=(j==m?1.0:t)/m; for(int b=0;b<nb;++b){M0[b]+=wl*yb[b];M1[b]+=wr*yb[b];}
      if(j==m)for(int q=0;q<nv;++q)row(B.Pdc[q],B.Pu[q],&B.PU[q*ns],&B.Km[q*nv],p,q*nb,true);
      S1.assign(ns*nb,0.);for(int i=0;i<ns;++i)row(B.Sdc[i],B.Su[i],&B.SU[i*ns],&B.SN[i*nv],S1,i*nb,true); S=S1; }
    oX=ns;oC=ns+NT-1;oD=oC+nv;oK=oD+nv;oM=oK+nv;nx=oM+1; Model&a=A; a.ns=nx;
    auto col=[&](const double*r,double&dc,double&u,double*ss,double*cc){dc=r[0];u=r[bU+NT-1];for(int k=0;k<nx;++k)ss[k]=0;for(int k=0;k<ns;++k)ss[k]=r[bS+k];for(int k=0;k<NT-1;++k)ss[oX+k]=r[bU+k];for(int q=0;q<nv;++q){ss[oC+q]=r[bC+q];ss[oK+q]=r[bK+q];cc[q]=-r[bN+q];}};
    a.PU.assign(nv*nx,0.);for(int q=0;q<nv;++q)col(&p[q*nb],a.Pdc[q],a.Pu[q],&a.PU[q*nx],&a.Km[q*nv]);
    a.DU.assign(nx,0.);col(M0.data(),a.Ddc,a.Du,a.DU.data(),a.DN.data());a.DU[oM]=1;
    a.SU.assign(nx*nx,0.);a.SN.assign(nx*nv,0.);a.Su.assign(nx,0.);a.Sdc.assign(nx,0.);
    for(int i=0;i<ns;++i)col(&S[i*nb],a.Sdc[i],a.Su[i],&a.SU[i*nx],&a.SN[i*nv]); col(M1.data(),a.Sdc[oM],a.Su[oM],&a.SU[oM*nx],&a.SN[oM*nv]);
    for(int k=0;k<NT-1;++k){if(k<NT-2)a.SU[(oX+k)*nx+oX+k+1]=1;else a.Su[oX+k]=1;}
    for(int q=0;q<nv;++q){a.SN[(oC+q)*nv+q]=-1; a.SN[(oD+q)*nv+q]=-1;a.SU[(oD+q)*nx+oC+q]=-1; // d = c1-c0
      a.SN[(oK+q)*nv+q]=-.5*KAP;a.SU[(oK+q)*nx+oC+q]=-.5*KAP;a.SU[(oK+q)*nx+oD+q]=-.5*KAP;} // k = (c1-c0-d)/2
    V s0(nx,0.);for(int i=0;i<ns;++i)s0[i]=B.sdc[i]; V cd(nv);if(nv)B.evalDc(B.vdc.data(),cd.data(),nullptr);double ydc=B.Ddc;for(int i=0;i<ns;++i)ydc+=B.DU[i]*B.sdc[i];for(int q=0;q<nv;++q){ydc-=B.DN[q]*cd[q];s0[oC+q]=cd[q];}
    double wr=0;for(int j=1;j<=m;++j)wr+=(j==m?1.:double(j)/m)/m; s0[oM]=wr*ydc; a.sdc=s0;a.s=s0;a.s2=s0;
    a.ds.assign(nx,0.);a.gtmp.assign(std::max(nx,nv)+8,0.);a.gtmp2=a.gtmp;a.Blin.assign(nx,0.);a.Alin.assign(nx*nx,0.);a.Clin.assign(nx,0.);a.Sschur.assign(nx*nv,0.);a.ScV.assign(nx*Model::kMaxCore,0.);a.Av.assign(nv*nx,0.);
    a.syncKmT();a.luValid=false;a.jfOk=false;a.v=a.vprev=a.vpp=a.vdc;a.pinOk=false;a.buildLinear();
    sv=s0;for(auto*q:{&v0,&vp0,&vpp0,&vm,&im,&di,&cm})q->assign(nv,0.);
    decay=std::exp(-1./(fs*0.05));for(double&q:x)q=0;xp=0;env=0;wasLin=true;lastHard=smooth1=false;nh=nc=0;
    if(std::getenv("DBG0")){std::fprintf(stderr,"ydc %.9g A.ydc %.9g lin %d nx %d ns %d nv %d\n",ydc,A.ydc,int(A.linReady),nx,ns,nv);}
  }
  double proj(const double*e){double y=0;for(int q=0;q<nv;++q)y+=A.DN[q]*e[q];double z=0;for(int k=0;k<ns;++k){double t=0;for(int q=0;q<nv;++q)t+=A.SN[k*nv+q]*e[q];z+=A.DU[k]*t;}double w=0;for(int q=0;q<nv;++q)w+=A.SN[oM*nv+q]*e[q];return std::fabs(y)+std::fabs(w)+std::fabs(z);}
  double measure(const V&d,const V&at,double lim){ if(proj(d.data())<=lim)return 0; double a[64],e[64]; Model&M=A;
    M.eval(at.data(),M.gtmp.data(),M.Ji.data());M.refreshJN<0>();M.Jf=M.Ji;M.jfOk=true;M.wiOk=false;
    for(int q=0;q<nv;++q){double t=0;for(int j=0;j<nv;++j)t-=M.Km[q*nv+j]*d[j];a[q]=t;}M.luSolve(a);
    for(int q=0;q<nv;++q){double t=d[q];for(int l=M.blk[q];l<M.blk[q]+M.bsz[q];++l)t-=M.Jf[q*nv+l]*a[l];e[q]=t;} return proj(e); }
  double process(double u){
    x[xp]=x[xp+NT]=u;xp=(xp+1)%NT;const double*xc=x+xp; double y; bool hard=lastHard;
    if(!hard){ sv=A.s;v0=A.v;vp0=A.vprev;vpp0=A.vpp; if(nv)A.cur[0]=NAN; y=A.process(u);++nc; const bool lin=nv&&std::isnan(A.cur[0]);
      if(nv&&!(lin&&wasLin)){ const double*c0=&sv[oC],*k0=&sv[oK],*c1=&A.s[oC];
        for(int q=0;q<nv;++q)vm[q]=.5*(v0[q]+A.v[q])-(smooth1?.125*(A.v[q]-2*v0[q]+vp0[q]):0.); A.eval(vm.data(),im.data(),nullptr);
        for(int q=0;q<nv;++q)di[q]=im[q]-.5*(c0[q]+c1[q])+.25*k0[q];
        const double lim=TOL*std::max(env,std::fabs(y-A.ydc)); hard=measure(di,vm,lim)>lim; if(hard){A.s=sv;A.v=v0;A.vprev=vp0;A.vpp=vpp0;} }
      wasLin=lin&&!hard; if(!hard)smooth1=true; }
    if(hard){ ++nh;wasLin=false;smooth1=false; V&s=A.s; double M0=0,M1=0; if(!lastHard){B.v=A.v;B.vprev=A.v;B.vpp=A.v;B.pinOk=false;B.luValid=false;}
      for(int i=0;i<ns;++i)B.s[i]=s[i]; V c0(nv),cp(nv),cpp(nv);for(int q=0;q<nv;++q)c0[q]=s[oC+q]; v0=B.v;
      for(int j=1;j<=m;++j){double uj=0;for(int k=0;k<NT;++k)uj+=tap[j][k]*xc[k]; if(nv)B.cur[0]=NAN; const double yj=B.process(uj);if(nv&&(std::isnan(B.cur[0])||!B.pinOk))B.eval(B.v.data(),B.cur.data(),nullptr);
        double t=double(j)/m;M0+=(1-t)/m*yj;M1+=(j==m?1.:t)/m*yj;if(j==m/2){im=B.cur;vm=B.v;}if(j==m-2)cpp=B.cur;if(j==m-1)cp=B.cur;}
      y=s[oM]+M0; for(int i=0;i<ns;++i)s[i]=B.s[i];s[oM]=M1;for(int k=0;k<NT-1;++k)s[oX+k]=xc[k+1];
      for(int q=0;q<nv;++q){const double c1=B.cur[q];s[oC+q]=c1;s[oD+q]=m*(c1-cp[q]);s[oK+q]=KH*.5*m*m*(c1-2*cp[q]+cpp[q]);di[q]=im[q]-.5*(c0[q]+c1);}
      A.v=B.v;A.vprev=v0;A.vpp=v0;A.pinOk=false; const double lim=TOL*env; lastHard=measure(di,vm,lim)>lim; }
    if(dump)dump->push_back(hard); env=std::max(env*decay,std::fabs(y-A.ydc)); return y; }
  double latency()const{return H-1+1;}
};
int main(int c,char**v){ const double fs=std::atof(v[1]); double P[16]; for(double&q:P)q=std::atof(v[2]); const int reps=std::atoi(v[3]);
 for(int a=4;a+1<c;a+=2){ std::FILE*f=std::fopen(v[a],"rb"); if(!f)return 2; std::fseek(f,0,SEEK_END); size_t n=size_t(std::ftell(f))/8; std::rewind(f); std::vector<double>x(n),y(n); if(std::fread(x.data(),8,n,f)!=n)return 2; std::fclose(f);
  double best=1e9; long bad=0; static Sub S; for(int r=0;r<reps;++r){ S.prepare(fs,P); if(!S.A.dcok)return 3; double t=cpu(); std::vector<double>fl;if(std::getenv("DUMP"))S.dump=&fl;for(size_t i=0;i<n;++i)y[i]=S.process(x[i]);if(S.dump){std::FILE*g=std::fopen(std::getenv("DUMP"),"wb");std::fwrite(fl.data(),8,fl.size(),g);std::fclose(g);S.dump=nullptr;} best=std::min(best,cpu()-t); bad=S.A.fails+S.B.fails; }
  if(std::getenv("SUBSTAT"))std::fprintf(stderr,"hard %.1f %% coarse %.1f %%\n",100.*S.nh/n,100.*S.nc/n);
  f=std::fopen(v[a+1],"wb"); std::fwrite(y.data(),8,n,f); std::fclose(f); std::printf("%ld %.3f %.6f 2\n",bad,100*best/(double(n)/fs),S.latency()); } }
