#include GEAR
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <ctime>
static double cpu(){timespec t;clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t);return t.tv_sec+1e-9*t.tv_nsec;}
int main(int c,char**v){ // fs in out [pots at 0.5]
 std::FILE*f=std::fopen(v[2],"rb");std::fseek(f,0,SEEK_END);size_t n=size_t(std::ftell(f))/8;std::rewind(f);std::vector<double>x(n);if(std::fread(x.data(),8,n,f)!=n)return 2;std::fclose(f);
 static gmkdk::Model m;double P[16];for(double&q:P)q=1.0;m.prepare(*NS::configs[0],std::atof(v[1]),P);m.setRtMode(true);double t=cpu();for(auto&s:x)s=m.process(s);t=cpu()-t;
 f=std::fopen(v[3],"wb");std::fwrite(x.data(),8,n,f);std::fclose(f);std::printf("%ld %.2f %d\n",long(m.fails),100*t/(double(n)/std::atof(v[1])),int(m.dcok));}
