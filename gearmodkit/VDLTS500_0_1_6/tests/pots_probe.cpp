// Pot positions the product renders at, in the netlist's --set units (wiper resistance fraction, HI end = 1), for `gmk audit-4b --dsp`:
// the kit builds this file with the product source and FAILs when --set differs (TS-X8, 21/12: Oracle P1=0.5 vs product
// drive 0 dB = P1 0.525886, product 0.60 dB hotter inside). Same controls as render_wav.cpp. Not part of the plug-in.
#include <algorithm>
#include <cstdio>
#include <cmath>
#include "DspCore.h"
namespace vdl {
// P1 DRIVE: U1a gain dbToGain(driveDb) = driveGainFromPosition(P1) (exact inverse). P2 OUTPUT: output <= 0 dB is the P2 wiper
// ratio (DspCore: p2 = min(og, 1)), output > 0 dB is digital gain after the model (P2 stays at 1).
inline int gmkPots(const Targets& t,char* buf,int n) noexcept {
    const double p1=ts500::drivePositionFromDb(std::clamp(t.driveDb,ts500::kDriveMinDb,ts500::kDriveMaxDb));
    const double p2=std::min(std::pow(10.0,std::clamp(t.outputDb,-48.0f,24.0f)/20.0),1.0);
    return std::snprintf(buf,n,"P1=%.6f,P2=%.6f",p1,p2);
}
}
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
int main(int argc,char** argv){
    vdl::Targets t;
    for(int i=1;i<argc;++i){const char* eq=std::strchr(argv[i],'=');char* end=nullptr;const float v=eq?std::strtof(eq+1,&end):NAN;
        if(!eq||!end||end==eq+1||*end||!std::isfinite(v))return 2;const std::string k(argv[i],(size_t)(eq-argv[i]));
        if(k=="drive"&&v>=-24&&v<=36)t.driveDb=v;
        else if(k=="output"&&v>=-48&&v<=24)t.outputDb=v;
        else if(k=="mode"&&v==(int)v&&v>=0&&v<vdl::kModes)t.mode=(int)v;
        else if(k=="speed"&&v==(int)v&&v>=0&&v<=2)t.speed=(int)v;   // TS500: 0 = 7.5", 1 = 15", 2 = 30"
        else if(k=="eq"&&v==(int)v&&v>=0&&v<=2)t.eq=(int)v;         // TS500: 0 = EQ-, 1 = EQ~, 2 = EQ+
        else if(k=="bypass"&&(v==0||v==1))t.bypass=v==1;
        else if(k=="measurement"&&(v==0||v==1))t.measurement=v==1;
        else return 2;
    }
    char b[128];vdl::gmkPots(t,b,(int)sizeof b);std::printf("%s\n",b);return 0;
}
