// GUI-free runtime. No heap access, locks, logging, I/O or ownership changes in process().
#pragma once
#include "Transport.h"
#include "RawBlocks.h"
#include "Compensation.h"
namespace vdl {
struct Targets { float driveDb=0, outputDb=0; int mode=0; bool bypass=false, measurement=false; };
inline float referenceGain(int m,float drive) noexcept {
    const int mi=std::clamp(m,0,kModes-1);
    const float d=std::isfinite(drive)?std::clamp(drive,kDriveMin,kDriveMax):0.0f;
    const float p=(d-kDriveMin)*4.0f;
    const int i=std::clamp((int)p,0,239);const float f=p-i;
    return dbToGain(kReferenceGainDb[mi][i]+f*(kReferenceGainDb[mi][i+1]-kReferenceGainDb[mi][i]));
}
struct Voice {
    Up2<2*kAM+2,kAM> upA{kAE};Up2<2*kBM+2,kBM> upB{kBE};
    Down2<2*kBM+2,kBM> dnB{kBE};Down2<2*kAM+2,kAM> dnA{kAE};
    RawBlock raw[kModes];float dry[128]{},hpX=0,hpY=0,hpR=0;int dp=0;
    void prepare(double sr) noexcept {
        if(!std::isfinite(sr)||sr<=0.0)sr=48000.0;
        upA.reset();upB.reset();dnA.reset();dnB.reset();
        for(int m=0;m<kModes;++m)raw[m].prepare(4*sr,m);
        hpR=kHpfHz>0?std::exp(-2*3.141592653589793*kHpfHz/sr):0;
        hpX=hpY=0;dp=0;std::fill(dry,dry+128,0.0f);
    }
    float process(float x,float drive,const float* weights,const float* gains) noexcept {
        float a,b,s[4];upA.process(x,a,b);upB.process(a,s[0],s[1]);upB.process(b,s[2],s[3]);
        for(float& v:s){double sum=0;for(int m=0;m<kModes;++m)sum+=weights[m]*gains[m]*raw[m].process(v*drive);v=(float)sum;}
        const float b0=dnB.process(s[0],s[1]),b1=dnB.process(s[2],s[3]);
        const float y=dnA.process(b0,b1);
        if(kHpfHz<=0)return y;
        const float hp=y-hpX+hpR*hpY;hpX=y;hpY=hp;return hp;
    }
    float delayDry(float x) noexcept {dry[dp]=x;const float y=dry[(dp-kLatencySamples+128)&127];dp=(dp+1)&127;return y;}
};
struct Engine {
    Voice voices[2];Smooth1 drive,out;Fade modes[kModes],bypass;bool first=true;double lastSr_=0.0;
    void prepare(double sr) noexcept {
        if(!std::isfinite(sr)||sr<=0.0)sr=48000.0;
        lastSr_=sr;
        for(auto& v:voices)v.prepare(sr);
        drive.setTime(kDriveSmoothMs,sr);out.setTime(kDriveSmoothMs,sr);
        for(auto& m:modes)m.setTime(kModeFadeMs,sr);
        bypass.setTime(kBypassFadeMs,sr);
        first=true;
    }
    void reset(double sr) noexcept {prepare(sr);}
    void reset() noexcept {if(lastSr_>0.0)prepare(lastSr_);}
    void process(float* const* ch,int channels,int n,const Targets& t) noexcept {
        channels=std::clamp(channels,0,2);if(n<=0||channels==0)return;
        const float d=std::isfinite(t.driveDb)?std::clamp(t.driveDb,kDriveMin,kDriveMax):0;
        const float o=std::isfinite(t.outputDb)?std::clamp(t.outputDb,-48.0f,24.0f):0;
        const int mode=std::clamp(t.mode,0,kModes-1);
        if(first){drive.snap(d);out.snap(o);for(int m=0;m<kModes;++m)modes[m].pos=m==mode?1:0;bypass.pos=t.bypass?1:0;first=false;}
        // Tone Doc Sat 1.4.7: dB->gain conversions and the reference-gain lookup are hoisted to block rate, only at the exact smoother
        // fixed point (probe copies). During a Drive/Output change the original per-sample trajectory is kept, so output is bit-identical.
        auto driveProbe=drive,outProbe=out;driveProbe.next(d);outProbe.next(o);
        const bool driveSettled=driveProbe.y==drive.y&&driveProbe.z==drive.z,outSettled=outProbe.y==out.y&&outProbe.z==out.z;
        const float blockG=driveSettled?dbToGain(drive.y):0.0f,blockOg=outSettled?dbToGain(out.y):0.0f;
        float blockGain[kModes]{};
        if(driveSettled)for(int m=0;m<kModes;++m)blockGain[m]=t.measurement?1.0f:referenceGain(m,drive.y);
        for(int i=0;i<n;++i){
            const float dd=driveSettled?drive.y:drive.next(d),g=driveSettled?blockG:dbToGain(dd);
            const float og=outSettled?blockOg:dbToGain(out.next(o)),bp=bypass.next(t.bypass?1.0f:0.0f);
            float w[kModes],gain[kModes],total=0;
            for(int m=0;m<kModes;++m){w[m]=modes[m].next(m==mode?1.0f:0.0f);total+=w[m];gain[m]=driveSettled?blockGain[m]:(t.measurement?1:referenceGain(m,dd));}
            for(auto& v:w)v/=std::max(total,1e-20f);
            for(int c=0;c<channels;++c){float x=ch[c][i];if(!std::isfinite(x)||std::abs(x)>kInputLimit)x=0;
                const float rawWet=voices[c].process(x,g,w,gain)*og,wet=std::isfinite(rawWet)?rawWet:0.0f,dry=voices[c].delayDry(x);
                ch[c][i]=(bp>=1.0f)?dry:((bp<=0.0f)?wet:(wet+bp*(dry-wet)));}
        }
    }
};
}
