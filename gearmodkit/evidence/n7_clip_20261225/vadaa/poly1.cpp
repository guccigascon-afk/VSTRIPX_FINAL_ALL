// Prototype 2: polygon path inside the outer sample. One solve per sample as today; where the device currents leave their linear prediction the segment is halved
// (recursively, up to LMAX times). Output = point sample + integral over a hat kernel of (fine path - chord): zero where nothing was refined.
#include GEAR
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <vector>
#include <array>
#ifndef LMAX
#define LMAX 4
#endif
#ifndef TOL
#define TOL 1e-3
#endif
using V=std::vector<double>;
static double cpu(){timespec t;clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t);return t.tv_sec+1e-9*t.tv_nsec;}
struct Poly{ gmkdk::Model m[LMAX+1]; int nv,ns; long solves=0,n=0,hist[LMAX+1]; double fsO; long fails=0;
 // state at the current time: K q and q' in units of level lv; port voltages, currents, slopes
 int lv; V Kq,qd,v,i,J,dvs; double hs; V W,r,vT,i0; double y0,lev; std::vector<std::array<double,2>> pts; const double*uu; static double T[33][8];
 void prep(const gmkdk::Config&c,double fs,const double*P){ for(int l=0;l<=LMAX;++l){m[l].prepare(c,fs*(1<<l),P);m[l].setRtMode(true);m[l].fails=0;hist[l]=0;} nv=m[0].nv;ns=m[0].ns; fsO=fs;
  lv=0;Kq=m[0].sdc;qd.assign(ns,0);v=m[0].vdc;i.assign(nv,0);J.assign(nv*nv,0);W=J;r=i;vT=i;i0=i;dvs=i; if(nv)m[0].eval(v.data(),i.data(),J.data()); y0=m[0].ydc;lev=0;solves=n=fails=0;pts.reserve(64);}
 double uat(double t){ int a=int(std::lround(t*32)); double x=0;for(int j=0;j<8;++j)x+=T[a][j]*uu[j];return x; }
 bool solve(int l,double u1,double&y){ // from the current state over one step of level l; true = accepted (state moved)
  gmkdk::Model&M=m[l]; const double f=std::ldexp(1.,l-lv); ++solves; ++hist[l];
  for(int a=0;a<ns;++a)M.s[a]=f*Kq[a]+qd[a]; V so(M.s);
  const double ds=1./(1<<l); for(int q=0;q<nv;++q){double g=dvs[q]*ds;M.v[q]=v[q];M.vprev[q]=v[q]-g;M.vpp[q]=v[q]-2*g;double x=v[q];for(int j=0;j<nv;++j)x+=M.Km[q*nv+j]*i[j];M.pinPrev[q]=x;} M.pinOk=true;
  V pp(M.pinPrev); y=M.process(u1);
  // linear prediction with the slopes at the start of the step
  bool ok=true; if(l<LMAX&&nv){ for(int q=0;q<nv;++q){r[q]=M.pin[q]-pp[q];for(int j=0;j<nv;++j){double x=q==j;for(int k=0;k<nv;++k)x+=M.Km[q*nv+k]*J[k*nv+j];W[q*nv+j]=x;}}
   for(int c=0;c<nv;++c){int p=c;for(int k=c+1;k<nv;++k)if(std::fabs(W[k*nv+c])>std::fabs(W[p*nv+c]))p=k;if(p!=c){for(int j=0;j<nv;++j)std::swap(W[c*nv+j],W[p*nv+j]);std::swap(r[c],r[p]);}
    for(int k=c+1;k<nv;++k){double g=W[k*nv+c]/W[c*nv+c];if(g!=0){for(int j=c;j<nv;++j)W[k*nv+j]-=g*W[c*nv+j];r[k]-=g*r[c];}}}
   for(int k=nv-1;k>=0;--k){double x=r[k];for(int j=k+1;j<nv;++j)x-=W[k*nv+j]*r[j];r[k]=x/W[k*nv+k];}
   double e=0; V dI(nv); for(int q=0;q<nv;++q){double x=M.cur[q]-i[q];for(int j=0;j<nv;++j)x-=J[q*nv+j]*r[j];dI[q]=x;e+=M.DN[q]*x;}
   double e2=0; for(int a=0;a<ns;++a){double x=0;for(int q=0;q<nv;++q)x+=M.SN[a*nv+q]*dI[q];e2+=M.DU[a]*x;}
   ok=std::max(std::fabs(e),std::fabs(e2))<=TOL*std::max(lev,1e-6); }
  if(ok){ lv=l; for(int a=0;a<ns;++a){Kq[a]=.5*(M.s[a]+so[a]);qd[a]=.5*(M.s[a]-so[a]);} for(int q=0;q<nv;++q){dvs[q]=(M.v[q]-v[q])/ds;v[q]=M.v[q];} if(nv)M.eval(v.data(),i.data(),J.data()); }
  return ok; }
 void seg(int l,double t0){ const double t1=t0+1./(1<<l); double y; if(solve(l,uat(t1),y)){pts.push_back({t1,y});return;} seg(l+1,t0); seg(l+1,.5*(t0+t1)); }
 double pend=0;
 double step(const double*u){ uu=u; pts.clear(); ++n; seg(0,0.); const double y1=pts.back()[1]; double R0=0,R1=0; if(pts.size()>1){ double ta=0,da=0; for(auto&p:pts){ double tb=p[0],d=p[1]-(y0+tb*(y1-y0)),h=tb-ta; R1+=h*(da*(2*ta+tb)+d*(ta+2*tb))/6; R0+=h*(da+d)/2; ta=tb;da=d;} R0-=R1; }
  const double out=y0+pend+R0; pend=R1; y0=y1; lev=std::max(std::fabs(y1-m[0].ydc),lev*(1-20./fsO)); return out; }
};
double Poly::T[33][8];
int main(int c,char**v){ const double fs=std::atof(v[1]); double P[16]; for(double&q:P)q=std::atof(v[2]); const int reps=std::atoi(v[3]);
 for(int a=0;a<=32;++a)for(int j=0;j<8;++j){double x=1;for(int k=0;k<8;++k)if(k!=j)x*=(a/32.+3-k)/(j-k);Poly::T[a][j]=x;}
 for(int a=4;a+1<c;a+=2){ std::FILE*f=std::fopen(v[a],"rb"); if(!f)return 2; std::fseek(f,0,SEEK_END); size_t n=size_t(std::ftell(f))/8; std::rewind(f); V x(n+16),y(n); if(std::fread(x.data()+8,8,n,f)!=n)return 2; std::fclose(f);
  double best=1e9; long bad=0; for(int r=0;r<reps;++r){ static Poly m; m.prep(*NS::configs[0],fs,P); m.pend=0; if(!m.m[0].dcok)return 3; double t=cpu(); const double*u=x.data()+8;
   for(long i=0;i<(long)n;++i)y[i]=m.step(u+i-7); best=std::min(best,cpu()-t); bad=0; for(auto&q:m.m)bad+=q.fails;
   if(getenv("AVFV")&&!r){fprintf(stderr,"solves/sample %.2f | per level",double(m.solves)/n);for(long h:m.hist)fprintf(stderr," %.3f",double(h)/n);fprintf(stderr,"\n");}}
  f=std::fopen(v[a+1],"wb"); std::fwrite(y.data(),8,n,f); std::fclose(f); std::printf("%ld %.3f 4 0\n",bad,100*best/(double(n)/fs)); } }
