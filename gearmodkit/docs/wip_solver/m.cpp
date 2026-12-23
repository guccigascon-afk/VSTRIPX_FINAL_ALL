#include "mp573_dk.h"
#include "ts_dk.h"
#include <cstdio>
#include <vector>
int main(){ double f[]={60,1000,15000}; const gmkdk::Config* C[2]={mp573::configs[0],ts::configs[0]};
 for(int g=0;g<2;++g){ FILE*o=fopen(g?"ts.f64":"mp.f64","wb"); long F=0; auto L=std::make_unique<gmkdk::Model>(),R=std::make_unique<gmkdk::Model>(); L->prepare(*C[g],192000,nullptr);R->prepare(*C[g],192000,nullptr);L->setRtMode(true);R->setRtMode(true);
  for(double a:{0.01,0.1,1.,5.,15.})for(double x:f){L->resetToDC();R->resetToDC();for(int n=0;n<9600;++n){double w=6.283185307179586*x*n/192000,y[2];L->processStereo(*R,a*std::sin(w),.5*a*std::sin(w+1),y[0],y[1]);fwrite(y,8,2,o);}long fn=L->fails+R->fails; if(fn>F)printf("%s %gV %gHz fails +%ld\n",g?"TS500":"MP573",a,x,fn-F);F=fn;}
  fclose(o); printf("%s fails %ld\n",g?"TS500":"MP573",F);} }
