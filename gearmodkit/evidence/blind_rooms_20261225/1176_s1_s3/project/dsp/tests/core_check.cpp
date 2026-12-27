#include <chrono>
#include <ctime>
#ifndef _WIN32
#include <time.h>
#endif
#define VDL_RT_GUARD_ONLY
#include "rt_guard.h"
#include "DspCore.h"
static void* volatile sink=nullptr;
int main(int argc,char** argv){
    if(argc>1){auto owner=std::make_unique<int>(7);armed=true;
        if(!std::strcmp(argv[1],"new"))sink=new int[32];
        else if(!std::strcmp(argv[1],"reset"))owner.reset();
        else if(!std::strcmp(argv[1],"malloc"))sink=std::malloc(37);
        armed=false;std::printf("alloc=%lu free=%lu\n",allocations,frees);return allocations||frees?1:0;
    }
    int failures=0;
    for(double sr:{44100.,48000.,88200.,96000.,192000.}){
        vdl_comp::Engine e,ref;e.prepare(sr);ref.prepare(sr);
        float l[8193]{},r[8193]{},a[8193]{},b[8193]{};
        float* ch[]{l,r};float* rc[]{a,b};float p[vdl_comp::kParamCount];
        for(int k=0;k<vdl_comp::kParamCount;++k)p[k]=vdl_comp::kDefault[k];
        armed=true;
        for(int size:{0,1,17,64,257,8193})for(int nc:{1,2})for(int pass=0;pass<6;++pass){
            for(int k=0;k<vdl_comp::kParamCount;++k)p[k]=pass%2?vdl_comp::kMin[k]:vdl_comp::kMax[k];
            for(int i=0;i<size;++i){l[i]=.3f*std::sin(.031f*i);r[i]=.2f*std::cos(.047f*i);}
            e.process(ch,nc,size,p,pass%3==0);
            for(int c=0;c<nc;++c)for(int i=0;i<size;++i)if(!std::isfinite(ch[c][i]))++failures;
        }
        e.reset();e.reset();
        for(int k=0;k<vdl_comp::kParamCount;++k)p[k]=vdl_comp::kDefault[k];
        for(int size:{1,64,257})for(int nc:{1,2}){
            e.reset();ref.reset();
            for(int j=0;j<5;++j){
                for(int i=0;i<size;++i){l[i]=a[i]=.2f*std::sin(.03f*(i+j*size));r[i]=b[i]=-.5f*l[i];}
                e.process(ch,nc,size,p,false);ref.process(rc,nc,size,p,false);
                #ifdef GMK_DK_BRIDGE
                // Newton + SMW pot updates are path dependent in the last bits (measured 6e-8 = -144 dBFS): same bound as silence.
                // Bound follows the output peak (a circuit may put out 20 V = 20.0 FS): -120 dB of it, never below 1e-6.
                float pk=1.f;for(int i=0;i<size;++i)pk=std::max(pk,std::fabs(a[i]));
                for(int i=0;i<size;++i)if(!(std::fabs(l[i]-a[i])<=1e-6f*pk)||(nc==2&&!(std::fabs(r[i]-b[i])<=1e-6f*pk))){
                    ++failures;std::printf("reset repeat: sample %d differs by %.2e, limit %.2e (peak %.2f)\n",i,double(std::fabs(l[i]-a[i])),double(1e-6f*pk),double(pk));break;}
#else
                if(std::memcmp(l,a,size*sizeof(float))||(nc==2&&std::memcmp(r,b,size*sizeof(float))))++failures;
#endif
            }
        }
        // Dirty-pot reset repeatability: changing pots after reset() must match a clean ref with identical targets
        for(int k=0;k<vdl_comp::kParamCount;++k)p[k]=vdl_comp::kMax[k];
        for(int i=0;i<64;++i){l[i]=.25f*std::sin(.03f*i);r[i]=-.25f*l[i];}
        e.process(ch,2,64,p,false);
        e.reset();ref.reset();
        for(int k=0;k<vdl_comp::kParamCount;++k)p[k]=vdl_comp::kMin[k]+0.25f*(vdl_comp::kMax[k]-vdl_comp::kMin[k]);
        for(int i=0;i<64;++i){l[i]=a[i]=.2f*std::sin(.03f*i);r[i]=b[i]=-.5f*l[i];}
        e.process(ch,2,64,p,false);ref.process(rc,2,64,p,false);
#ifdef GMK_DK_BRIDGE
        {float pk=1.f;for(int i=0;i<64;++i)pk=std::max(pk,std::fabs(a[i]));
        for(int i=0;i<64;++i)if(!(std::fabs(l[i]-a[i])<=1e-6f*pk)||!(std::fabs(r[i]-b[i])<=1e-6f*pk)){
            ++failures;std::printf("dirty-pot reset repeat: sample %d differs by %.2e, limit %.2e (peak %.2f)\n",i,double(std::fabs(l[i]-a[i])),double(1e-6f*pk),double(pk));break;}}
#endif
        for(int k=0;k<vdl_comp::kParamCount;++k)p[k]=vdl_comp::kDefault[k];
        e.reset();
        std::fill(l,l+8193,0.f);std::fill(r,r+8193,0.f);e.process(ch,2,8193,p,false);
#ifdef GMK_DK_BRIDGE
        // A biased circuit settles to its operating point by Newton (tol 1e-10 V): residue ~1e-10 is not silence
        // to the bit but is -190 dBFS. A real output DC offset (DC-coupled --out) still fails here.
        for(float x:l)if(!(std::fabs(x)<=1e-6f))++failures;
#else
        for(float x:l)if(x!=0)++failures;
#endif
        // PDC bypass check after all fades have settled; blocks also prime all delay states.
        e.reset();int latency=e.latencySamples();
        if(latency<0||latency>8192)++failures;
        for(int j=0;j<1200;++j){
            for(int i=0;i<64;++i)l[i]=.2f*std::sin(.037f*(j*64+i));
            e.process(ch,1,64,p,true);
            if(j>=1100)for(int i=0;i<64;++i){float want=.2f*std::sin(.037f*(j*64+i-latency));if(l[i]!=want)++failures;}
        }
        armed=false;
#ifdef GMK_DK_BRIDGE
        if(sr==44100.){
            // DAW stress gate: 1.0 FS hot input + max Drive + mixed pot extremes (0.0 & 1.0) + worst config
            e.reset();
            for(int k=0;k<vdl_comp::kParamCount;++k)p[k]=vdl_comp::kDefault[k];
            p[0]=vdl_comp::kMax[0]; // max Drive / Input Trim
            for(int k=3;k<vdl_comp::kParamCount;++k){
                if(std::strcmp(vdl_comp::kId[k],"config")==0) p[k]=vdl_comp::kMax[k];
                else p[k]=(k%2==0)?0.f:1.f;
            }
            const int Nstress=4410; // 100 ms stereo @ 44.1k
            auto nowWallSec=[]() noexcept -> double {
                return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
            };
            auto nowCpuSec=[]() noexcept -> double {
#ifdef _WIN32
                return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
#else
                struct timespec ts{};
                if(clock_gettime(CLOCK_THREAD_CPUTIME_ID,&ts)==0)
                    return double(ts.tv_sec)+double(ts.tv_nsec)*1e-9;
                return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
#endif
            };
            double bestDt=1e30,bestWall=1e30;
            for(int run=0;run<3;++run){
                e.reset();
                for(int i=0;i<Nstress;++i){l[i]=std::sin(2.f*3.14159265f*1000.f*i/44100.f);r[i]=std::cos(2.f*3.14159265f*1000.f*i/44100.f);}
                armed=true;
                const double t0=nowCpuSec(),w0=nowWallSec();
                e.process(ch,2,Nstress,p,false);
                const double dt=nowCpuSec()-t0,dw=nowWallSec()-w0;
                armed=false;
                if(dt<bestDt)bestWall=dw;
                bestDt=std::min(bestDt,dt);
            }
            double cpuPct=bestDt/(double(Nstress)/44100.0)*100.0;
            float maxPk=0.f;
            for(int c=0;c<2;++c)for(int i=0;i<Nstress;++i){
                if(!std::isfinite(ch[c][i])||std::fabs(ch[c][i])>16.01f)++failures;
                maxPk=std::max(maxPk,std::fabs(ch[c][i]));
            }
            std::printf("daw_stress_44k: cpu=%.1f%% wall=%.2fms peak=%.2f (limit <=16.0, cpu<100%%)\n",cpuPct,bestWall*1000.0,double(maxPk));
            if(cpuPct>=100.0){++failures;std::printf("FAIL daw_stress_44k CPU overload: %.1f%% >= 100%%\n",cpuPct);}
        }
#endif
        std::printf("rate=%.0f latency=%d accumulated_failures=%d\n",sr,latency,failures);
    }
    std::printf("alloc=%lu free=%lu failures=%d\n",allocations,frees,failures);
    return failures||allocations||frees?1:0;
}
