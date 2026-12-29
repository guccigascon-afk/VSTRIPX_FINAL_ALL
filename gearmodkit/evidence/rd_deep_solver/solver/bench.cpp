#include HDR
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <string>
static double now(){timespec t;clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t);return t.tv_sec*1e9+t.tv_nsec;}
int main(int c,char**a){double fs=atof(a[1]),f=atof(a[2]),amp=atof(a[3]);int cfg=atoi(a[4]),N=atoi(a[5]);int reps=c>7?atoi(a[7]):1;
 static gmkdk::Model m;m.prepare(*NS_::configs[cfg],fs,nullptr);m.setRtMode(true);
 FILE*o=a[6][0]=='-'?nullptr:fopen(a[6],"wb");double best=1e30;
 for(int r=0;r<reps;++r){m.resetToDC();double t=now();for(int i=0;i<N;i++){double y=m.process(amp*std::sin(2*M_PI*f*i/fs));if(o&&!r)fwrite(&y,8,1,o);}best=std::min(best,(now()-t)/N);}
 printf("f %g amp %g cfg %d ns/spl %.1f it %.3f maxit %ld fails %ld\n",f,amp,cfg,best,double(m.iters)/m.samples,m.maxit,m.fails);}
