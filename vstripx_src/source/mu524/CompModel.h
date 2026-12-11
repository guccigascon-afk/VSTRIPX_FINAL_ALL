// netlist mu524.net MU524-G0 sha256 9faf3753 | VDLMU524 Hardware 1.2.1 | Sound Skulptor MU524 vari-mu, feedback, per channel.
// Labels: V verified (doc) | C computed | M measured (NAT R0/R1) | I inferred | D design choice | U unknown.
// Sources: [S] schematic Rev 1.2 | [P] parts list | [G] setup guide | [F] vendor forum | NAT R0/R1 ch1 REPORTs (reports/).
// Path: IN (P1 shunt) -> T1 2:1 (LF core, Mu524T1, M) -> ECC189 push-pull pair (measured law, CompModel::pair*) -> C6 -> node A
//  -> U1.2 OUT + rail clip; sidechain = node A -> HPF -> U3.1 x11 -> 1N914 rectifier -> R26/C16/R24+P3 (Mu524Detector)
//  -> U4.1 x1 / x4.03 LIMIT -> TP6 -> D5/TR5 knee -> CV -> grids (Mu524Cv, Mu524Tube: law from setup steps 9/10).
// R/C values: Mu524Net.h (gen_consts.py, check_sync). History, constant labels and evidence: research/HISTORY_CompModel_header.txt,
//  DECISIONS.md. Above the NAT range (|q| > kQm): EXTRAPOLATED, UNVERIFIED (see kQm).
#pragma once
#include "Mu524Net.h"   // 1.2.0: component values from netlist MU524-G0 (gen_consts.py), no hand-typed R/C
#include <algorithm>
#include <cmath>
namespace vdl_comp {
// MU524 detector (schematic Rev1.2 p.2): node A -> C15/R18(/R19) 1-pole HPF -> U3.1 x11 -> full-wave rectifier with
// uncompensated 1N914 drops (D2,D3) -> node J -> R26 (|| R25 FAST) -> C16 470n; J to ground via R24 + P3 (REC).
// Output = C16 voltage (<= 0). Backward Euler + safeguarded Newton on J (bracketed, bounded iterations, no allocation).
// Reference: research/r2/det.c (same equations). Wired into CompModel::processFrame.
struct Mu524Detector {
    static constexpr double kR26=net::R26,kR25=net::R25,kR24=net::R24,kC16=net::C16,kR18=net::R18,kR19=net::R19,kC15=net::C15; // V [S][P]
    static constexpr double kG311=1+net::R22/net::R20,kVclip=14.5;              // C 1+R22/R20; I OPA2134 swing
    static constexpr double kIs=2.52e-9,kNVt=1.752*0.025852;     // I generic 1N914 model
    double a=0,Rc=kR26,Rl=kR24+0.33e6,vc=0,J=0,hb=1,ha=0,hx=0,hy=0,rate=96000; bool fast=false,hpf=false;
    int lastIters=0;
    double qC=0,bC=0,gLC=1,lnKC=0;   // 1.0.8 CPU: per-setting constants (same expressions as before, computed once)
    void cache() noexcept {qC=a/Rc;bC=qC/(1+qC);gLC=1/Rl+(1-bC)/Rc;lnKC=std::log(kIs/(gLC*kNVt));}
    void prepare(double r) noexcept {rate=std::isfinite(r)&&r>0?r:96000;a=1/(rate*kC16);vc=J=hx=hy=0;setSwitches(fast,hpf,Rl-kR24);}
    void setSwitches(bool fastAttk,bool hpfOn,double p3Ohm) noexcept {
        fast=fastAttk;hpf=hpfOn;Rc=fast?kR26*kR25/(kR26+kR25):kR26;
        Rl=kR24+(std::isfinite(p3Ohm)?std::clamp(p3Ohm,0.,2.2e6):0.33e6);
        const double R=hpf?kR18*kR19/(kR18+kR19):kR18,fc=1/(6.283185307179586*R*kC15);
        const double k=std::tan(3.141592653589793*fc/rate);hb=1/(1+k);ha=(1-k)/(1+k);cache();
    }
    void setContinuous(double rcOhm,double hpfHz,double p3Ohm) noexcept {   // plugin controls (D): continuous
        Rc=std::isfinite(rcOhm)?std::clamp(rcOhm,kR26*kR25/(kR26+kR25),kR26):kR26;fast=Rc<kR26;
        Rl=kR24+(std::isfinite(p3Ohm)?std::clamp(p3Ohm,0.,2.2e6):0.33e6);
        const double fLo=1/(6.283185307179586*kR18*kC15),fHi=1/(6.283185307179586*(kR18*kR19/(kR18+kR19))*kC15);
        const double fc=std::isfinite(hpfHz)?std::clamp(hpfHz,fLo,fHi):fLo;hpf=fc>fLo;
        const double k=std::tan(3.141592653589793*fc/rate);hb=1/(1+k);ha=(1-k)/(1+k);cache();
    }
    double stepV1(double v1) noexcept {           // core: U3.1 output sample -> C16 voltage
        if(!std::isfinite(v1))v1=0;
        if(!std::isfinite(vc)||!std::isfinite(J))vc=J=0;   // non-finite guard
        v1=std::clamp(v1,-kVclip,kVclip);const double v2=-v1,q=qC;
        const double gL=gLC;   // 1.0.2 O1: one exp per diode per iteration, shared by f and g (same equations)
        // rtsafe: Newton when it lands inside the bracket AND halves it fast enough, else bisection
        // (exp() is clamped, so far up the diode curve a pure Newton step is only ~nVt per iteration).
        // 1.0.4 CPU: both diodes off (reverse >= 25 nVt) -> linear solution is exact to ~1e-15 V (residual Is*e^-25 / gL),
        // closer to the root than the Newton stop (1e-9). Skips the iteration on most samples.
        {const double jl=(2*kIs+vc/((1+q)*Rc))/gL;
         if(jl-v1<-25*kNVt&&jl-v2<-25*kNVt){lastIters=0;J=jl;vc=(vc+q*J)/(1+q);if(std::abs(vc)<1e-30)vc=0;return vc;}}
        // 1.0.8 CPU: exactly one diode forward (the other carries < Is*e^-25): the node equation
        //  Is*exp((j-vd)/nVt) + gL*j - C = 0, C = 2Is + vc/((1+q)Rc), is solved in closed form: j = C/gL - nVt*W(z),
        //  ln z = ln(Is/(gL nVt)) + (C/gL - vd)/nVt; W by Newton on w + ln w = ln z (2..4 log). Same equations as the
        //  bracketed Newton below (kept for the both-forward / non-converged case); difference ~1e-12 V.
        {const double vd=std::min(v1,v2),vo=std::max(v1,v2),C=2*kIs+vc/((1+q)*Rc),jlin=C/gL;
         if(jlin-vo<-25*kNVt){
            const double L=lnKC+(jlin-vd)/kNVt;
            double w=L>1?L-std::log(L):std::exp(L)*(1-std::exp(L)*(1-1.5*std::exp(L)));   // asymptotic / series start
            if(L>-30){bool ok=false;
             for(int i=0;i<8;++i){double dw;
              if(w>0.5){dw=(w+std::log(w)-L)/(1+1/w);}else{const double ew=std::exp(w);dw=(w*ew-std::exp(L))/(ew*(1+w));}
              w-=dw;if(std::abs(dw)<1e-13*(1+std::abs(w))){ok=true;break;}}
             if(ok&&w>=0){const double j=jlin-kNVt*w;
              if(j-vo<-25*kNVt){lastIters=1;J=j;vc=(vc+q*J)/(1+q);if(std::abs(vc)<1e-30)vc=0;return vc;}}}}}
        double lo=std::min({vc,0.,-std::abs(v1)})-1,hi=std::max(vc,0.),j=std::clamp(J,lo,hi);int it=0;
        double dxOld=hi-lo,dx=dxOld;
        // 1.0.4 CPU: a diode whose anode-cathode voltage stays < -25 nVt over the whole bracket (j <= hi) carries < Is*e^-25:
        // its term is dropped (one exp per iteration instead of two; effect on J < 1e-15 V).
        const bool on1=hi-v1>-25*kNVt,on2=hi-v2>-25*kNVt;
        for(;it<60;++it){
            const double e1=on1?std::exp(std::clamp((j-v1)/kNVt,-50.,80.)):0.,e2=on2?std::exp(std::clamp((j-v2)/kNVt,-50.,80.)):0.;
            const double fj=kIs*(e1+e2-2)+j/Rl+(j-(vc+q*j)/(1+q))/Rc;if(fj>0)hi=j;else lo=j;
            const double g=kIs/kNVt*(e1+e2)+gL;
            if((((j-hi)*g-fj)*((j-lo)*g-fj)>0)||(std::abs(2*fj)>std::abs(dxOld*g))){dxOld=dx;dx=.5*(hi-lo);j=lo+dx;}
            else{dxOld=dx;dx=fj/g;j-=dx;}
            if(std::abs(dx)<1e-9)break;
        }
        lastIters=it;J=j;vc=(vc+q*J)/(1+q);if(std::abs(vc)<1e-30)vc=0;return vc;
    }
    double process(double nodeA) noexcept {       // node A volts -> C16 volts (HPF state always advances)
        if(!std::isfinite(nodeA))nodeA=0;
        if(!std::isfinite(hx)||!std::isfinite(hy))hx=hy=0;
        const double y=hb*(nodeA-hx)+ha*hy;hx=nodeA;hy=std::abs(y)<1e-25?0:y;return stepV1(kG311*y);
    }
};
// MU524 static gain law (1.0.4, replaces the 1.0.3 PCHIP TP6->GR spline). Audio path (pair, grid, cutoff, U1.2) unchanged.
//  TP6 -> GR is built from the schematic CV chain and a degenerated triode law, calibrated by EXECUTING the vendor setup
//  procedure on the model (research/r3/calib_tube.py, closed form, no capture data):
//  C16 -> U4.1 x1 / x4.0303 (LIMIT) -> D4 ideal diode -> TP6 (= ST.LNK bus) -> TR3 Atn1 (k1) -> U1.1 -> R29 10k -> V5;
//  D5 1N914 (cathode at R30, V pixel-checked) + R30 2k7 from TR5 Atn2 wiper Vw (TL431A span -2.495..0 V) -> soft knee, slope
//  R30/(R29+R30) = 0.213 beyond it; U4.2+D6: CV = min(V5,0); TR1 centre + R3/R4 3k3: grid bias = 0.7674*CV (C).
//  Tube (per half, identical): Ia = I0 exp((Vgk + Vak/mu)/Vx), Vgk = vg - Ia*Rk (Rk 500R = TR2 centre, unbypassed),
//  Vak = Bp - Ia(RL+Rk), Bp = B+ - R8*(Ia1+Ia2) (DC). Operating point Ia0 1.42596 mA from plate 30.4 V / B+ 46.0 V [F] (C).
//  GR(vb) = small-signal plate gain ratio Av(Ia0)/Av(Ia(vb)), Av = RL*Ia/(Vx + Ia*Req), Req = Rk + (RL+Rk)/mu.
//  Calibration: mu 34 (ECC189 data point, I). Step 9 (TR5 CCW) -> k1; step 10 -> Vw; schematic note -8.0 V >< -20 dB -> Vx.
//  TR5 CCW end = -2.495 V (C: the 0 V end needs k1 = 2.5 > 1 and Vw > 0 = outside TR3/TR5 range -> rejected).
//  Results (C): k1 0.7442, Vw -1.215 V, Vx 0.2092 V; GR(2 V) = 2.958 dB (vendor 3: TR5 set after TR3, knee touches 2 V),
//  GR(3.6) = 6.000, GR(8) = 20.000. Law shape nearly mu-independent (mu 20..45: <=0.1 dB, 0.25..14.5 V).
//  vs 1.0.3 PCHIP: 2..8 V within 0.4 dB; below 2 V LESS GR (1 V: 0.82 vs 1.40 dB); above 8 V MORE (10 V: 29.3 vs 26.4 dB).
//  Both end deviations have the sign of the 1.0.3 residuals (R0 bottom: model too much GR; R1 top: too little) = prediction
//  consistent in sign; magnitude NOT checked (R0/R1 REPORTs not in this package). > 8 V: exponential law extrapolated (U).
//  Cross-check (C): Av0 = 10.47/half -> node A 1.8 V/V needs T2eff 0.533 (forum 1.8/3.41 = 0.528: agrees; Z3002E DCR 0.70: no);
//  T1 1:2 step-up would need Av 4..5.5 and then misses the -8 V note by ~10 dB -> supports the 2:1 label (I until T1 DCR).
//  Round 3 (R0/R1 REPORTs, research/r3/recheck.py): law R1 1 kHz max |err| 0.94 dB (PASS <=1.0), R0 1.05 (1.0.3: 1.55 / 1.45).
//  CORRECTED 2026-11-09: the same exponential device used as the AUDIO cell predicted (before data) H3 -19.1 dBc at R0 -0.1 dBFS,
//  phase ~0 (expansive); data -14.9 dBc @ -4 deg. The audio pair kept here gives -46.9 dBc (H2 -35.7 vs data -19.6): 16/32 dB too
//  clean at the top. Earlier 'FALSIFIED' verdict compared against this pair, not data, and is withdrawn. Audio path unchanged
//  pending Thang's decision (research/r3/harm.py).
struct Mu524Tube {
    static constexpr double kRL=net::R6,kRk=net::TR2/2,kR8=net::R8,kBsup=46.0,kMu=34;
    static constexpr double kVx=0.2092280565,kLnI0=-7.3184277630,kIa0=1.4259597806e-03,kBp0=44.65959781;   // C (calib_tube.py)
    static constexpr double kReq=kRk+(kRL+kRk)/kMu,kBeta=net::R3/(net::R3+net::TR1/2);   // TR1 centred (I)
    static constexpr double kAv0=kRL*kIa0/(kVx+kIa0*kReq);
    static double solve(double c,double& u) noexcept {   // Ia from c = vg + Bp/mu: Vx ln(Ia/I0) + Req Ia = c; Newton in u = ln Ia
        if(!std::isfinite(c))c=kBp0/kMu;
        if(!std::isfinite(u))u=std::log(kIa0);
        const double ulin=kLnI0+c/kVx;if(u>ulin)u=ulin;   // root <= ulin; f convex increasing -> monotone from the right
        for(int i=0;i<60;++i){const double e=std::exp(u),f=kVx*(u-kLnI0)+kReq*e-c,du=f/(kVx+kReq*e);
            u-=std::clamp(du,-8.,8.);if(std::abs(du)<1e-12)break;}
        u=std::clamp(u,-80.,0.);return std::exp(u);
    }
    static double grDb(double vb) noexcept {             // small-signal GR at grid bias vb (both halves, Bp self-consistent)
        if(!std::isfinite(vb))return 0;
        double u=std::log(kIa0),bp=kBp0,ia=kIa0;
        for(int i=0;i<80;++i){ia=solve(vb+bp/kMu,u);const double nb=kBsup-2*kR8*ia;const bool done=std::abs(nb-bp)<1e-12;bp=nb;if(done)break;}
        return std::max(0.,20*std::log10(kAv0*(kVx+ia*kReq)/(kRL*ia)));
    }
};
struct Mu524Cv {
    // kAlpha/kVfs, U4.1 gain, TP6 clamp, link: unchanged from 1.0.3.
    // 1.2.1 (C, 2026-11-26): alpha_eff 2.351 -> 2.93875 (x1.25, +1.94 dB detector drive). ONE fit on R0 relgain (NAT, 30/1k Hz,
    //  grid -0.1..-34.6 dBFS): R0 max |err| 1.23 -> 0.34 dB; R1 holdout 0.80 -> 0.47 dB. Physical cause UNVERIFIED (sidechain gain,
    //  rectifier, or card level absorbed in alpha_eff as in calib_alpha.py).
    static constexpr double kGainLimit=1+net::R28/net::R27,kVclip=14.5,kAlpha=1.8,kDetResid=2.93875/1.8,kVfs=1.4142135623730951*0.7746*3.1622776601683795;
    static constexpr double kR29=net::R29,kR30=net::R30,kIs=2.52e-9,kNVt=1.752*0.025852;      // V [S][P]; 1N914 as the detector (I)
    static constexpr double kK1=0.7441564550,kVw=-1.2149385345;                          // C: setup steps 9/10 (calib_tube.py)
    static constexpr int kN=4096;static constexpr double kH=kVclip/(kN-1);               // TP6 step 3.5 mV
    double tab[kN]{};   // GR dB vs |TP6|; built once in the constructor (not on the audio thread), linear interpolation
    static double cvExact(double tp6abs) noexcept {      // V5 node with D5: I = Is(exp((Vw - Vu - I(R29+R30))/nVt) - 1)
        const double vu=-kK1*std::max(tp6abs,0.);double lo=-kIs,hi=1e-2;
        for(int i=0;i<200&&hi-lo>1e-18;++i){const double m=.5*(lo+hi);
            const double f=m-kIs*(std::exp(std::clamp((kVw-vu-m*(kR29+kR30))/kNVt,-60.,80.))-1);(f>0?hi:lo)=m;}
        return std::min(vu+.5*(lo+hi)*kR29,0.);
    }
    static double grExact(double tp6abs) noexcept {return Mu524Tube::grDb(Mu524Tube::kBeta*cvExact(tp6abs));}
    Mu524Cv() noexcept {for(int k=0;k<kN;++k)tab[k]=grExact(k*kH);}
    double grDb(double x) const noexcept {               // x = |TP6| volts -> GR dB (>= 0); TP6 <= U4.1 swing 14.5 V
        if(!std::isfinite(x)||x<=0)return 0;
        const double p=std::min(x,kVclip)/kH;const int k=std::min(int(p),kN-2);const double f=p-k;return tab[k]+f*(tab[k+1]-tab[k]);
    }
    static double tp6Gain(double vc,double gain) noexcept {   // continuous U4.1 gain (plugin "compression", D)
        const double x=std::isfinite(vc)?-vc:0.,gn=std::isfinite(gain)?std::clamp(gain,1.,kGainLimit):1.;
        return std::clamp(gn*std::max(x,0.),0.,kVclip);
    }
    static double linkTp6(double a,double b) noexcept {return std::max(a,b);}
};
// 1.0.6 T1 (UTM2545, "mic input transformer" [P]) LF core saturation, flux domain (Thang approved 2026-11-09).
//  Source x (plugin units, after IN) drives the primary through Rs; magnetizing branch h(phi) shunts it:
//  dphi/dt = x - k*h(phi), h = phi*(1+|phi/phis|^p), output = dphi/dt (ideal ratio already in kG). Evidence (M): 30 Hz H3 phase
//  ~-90 deg (flux = integral of v), ~independent of LIMIT (pre-cell), H1 at 30 Hz falls as input rises.
//  k = 2*pi*2 Hz (D; [W] +-0.2 dB @20 Hz needs fc <= 4.3 Hz). p = 16 (1.2.1, C: one fix on R0 30 Hz H3 vs level; p 8 gave H3 -19.7 vs data -33.8 dBc at -6.6 dBFS, p 16 -30.2).
//  phis: R0 30 Hz -0.1 dBFS H3 -5.4 dBc (1-D bisection; 1.2.1 re-bisected for p 16). Backward Euler + Newton.
struct Mu524T1 {
    static constexpr double kFc=2.0,kP=16;
    static constexpr double kPhis=0.0025096225494940336;   // C: research/r4/calib_t1.py (R0 30 Hz -0.1 dBFS H3 -5.4 dBc)
    double phi=0,T=1/96000.,k=2*3.141592653589793*kFc,phis=kPhis;
    void prepare(double r) noexcept {T=1/(std::isfinite(r)&&r>0?r:96000);phi=0;}
    double h(double f) const noexcept {const double u=f/phis,u2=u*u,u8=u2*u2*u2*u2*u2*u2*u2*u2;return f*(1+u8);}
    double hp(double f) const noexcept {const double u=f/phis,u2=u*u,u8=u2*u2*u2*u2*u2*u2*u2*u2;return 1+17*u8;}
    double process(double x) noexcept {
        if(!std::isfinite(x))x=0;
        if(!std::isfinite(phi))phi=0;
        const double b=phi+T*x,c=T*k;
        // Solve F(f)=f+c*h(f)-b=0 (F odd, increasing, convex for f>0). Start at the linear root b/(1+c): |root| <= |b/(1+c)| and
        // F has the sign of b there -> Newton converges monotonically. Linear region (u^8 < 1e-12): the start is the root to
        // ~1e-12 relative (CPU fast path).
        double f=b/(1+c);
        {const double u=f/phis,u2=u*u,u8=u2*u2*u2*u2*u2*u2*u2*u2;
         if(u8>1e-12)for(int i=0;i<40;++i){   // 1.0.8 CPU: h and h' share u^8 (same values as h(f), hp(f))
             const double v_=f/phis,v2=v_*v_,v8=v2*v2*v2*v2*v2*v2*v2*v2,F=f+c*(f*(1+v8))-b,d=F/(1+c*(1+17*v8));f-=d;if(std::abs(d)<1e-12*phis)break;}}
        const double v=(f-phi)/T;phi=std::abs(f)<1e-30?0:f;return v;
    }
};
struct ModelTargets { float compression=0, attackMs=4.68f, releaseMs=262, scFilterHz=15.390625f, link=0; };   // = Params defaults
inline float safe(float x,float lo,float hi,float fallback) noexcept {
    return std::isfinite(x)?std::clamp(x,lo,hi):fallback;
}
struct CompModel {
    // 1.2.0 CPU (Thang approved 2026-11-18: "toi uu CPU het muc, alias khong qua te o nominal"): T1 + pair + C6 + detector run
    //  at the 2x frame rate; the 1.0.7 internal 4x stage (23-tap halfbands, kLatencyOs 12) is removed. Measured (research/cpu_2x):
    //  -46 % CPU; nominal use (IN 5/OUT 5, sine <= -6 dBFS, 1..17 kHz, LIMIT off/on) worst spur -87.6 dBc (4x: -95.1), dGR <= 0.001 dB.
    //  Cost at the extreme: IN 10, -1 dBFS, LIMIT, 17 kHz: -39 dBc (4x -82); HOT 9..17 kHz: -41..-28 dBc (4x -79..-50).
    static constexpr int kLatencyOs=0;
    double vdet[2]{},vbias[2]{};
    // 1.0.10: feedthrough HP (RBJ biquad, Butterworth Q, 20 Hz, D: any 10..30 Hz gives the same 2f result), per channel, at the frame rate.
    static constexpr double kFtHz=20.0;double fb0=1,fb1=-2,fb2=1,fa1=0,fa2=0,fz1[2]{},fz2[2]{},vft[2]{};
    // 1.0.3 B2: OUT stage U1.2 (V [S]): gain 1+(Ra||R15)/(Rb+R16), P2 2k2 wiper to (-) -> 1 .. 1+(2k2||100k)/220 = 10.7847
    //  (0 .. +20.656 dB). Clip after OUT at the U1.2/THAT leg: +27.5 dBu max output before clip, no GR (V [W] product page)
    //  / THAT1646 x2 (V datasheet) -> 12.99 Vpk; in plugin units / (kAlpha*kVfs) (vendor alpha 1.8) = 2.0832 (+6.37 dBFS).
    //  Plugin Output dB = U1.2 gain inside 0..+20.656 dB; below 0 / above +20.656 the remainder is a digital post gain (D).
    //  Clip shape (D): linear to -1 dB of the rail, then tanh knee to the rail (op-amp rail clip is hard; 2x runtime alias U).
    static constexpr double kU12Max=1+(net::P2*net::R15/(net::P2+net::R15))/net::R16;
    static constexpr double kVclipU12=1.4142135623730951*0.7746*23.71373705661655/2;   // 10^(27.5/20) -> 12.9886 Vpk per leg
    static constexpr double kClipPu=kVclipU12/(Mu524Cv::kAlpha*Mu524Cv::kVfs);
    static constexpr double kKneePu=kClipPu*0.8912509381337456;                       // -1 dB
    // 1.0.3 grid current (replaces Revolver kVg tanh, INVALID). Per triode half, positive grid excursions only (grid DC-coupled
    //  through T1 to the CV source: no coupling cap, so no blocking/bias shift = memoryless).
    //  Grid volts per half per plugin unit: kG = IN10 10k/(10k+2k2+2k2) (C, loading ignored) * T1 2:1 step-down (schematic
    //  label; I, confirmed by plate gain 9.9/half from forum data vs mu*RL/(rp+RL+(mu+1)Rk) ~10) * 1/2 (half) * kVfs.
    //  Onset Vgk = 0 (I): v_on(G) = Vk0*e^-G + Vx*G.  Vk0 = 1.426 mA * 0.5k = 0.713 V (C: forum plate DC 30.4 V endorsed by JPK,
    //  B+ 46 V, R6/R7 10k, R8 470R; Rk 0.5k/half = TR2 centred, I). Vx = Ip/gm = 15 mA / 12.5 mA/V = 1.2 V (C: ECC189 data point
    //  [r-type.org]; constant over bias = exponential-device assumption, I; true remote-cutoff Vx grows toward cutoff and
    //  degeneration slows GR vs bias, so 1.2*G is a LOWER bound on bias shift -> may clip slightly early under GR).
    //  Shape (D): identity to v_on, then v_on + w*tanh((v-v_on)/w), w = 0.25 V (grid diode scale + source impedance, I).
    static constexpr double kInAtt=net::P1/(net::P1+net::R1+net::R2),kT1=net::T1,kVk0=1.426e-3*(net::TR2/2),kVx=15./12.5,kGw=0.25;
    static constexpr double kG=kInAtt*kT1*0.5*Mu524Cv::kVfs;      // grid volts per half per plugin unit (0.6014)
    static constexpr double kEps=0.2055,kVinf=2.9981,kS0=106.115,kP=3.1767;   // push-pull pair law (M MU524 R0; KEEP w/ caveat)
    static constexpr double kNpToDb=8.685889638065035;
    // 1.0.7: C6 2u2 [S] into the T2 primary, load ~10k (R11 reflected, T2 ~1:1, I) -> 7.234 Hz 1-pole (C). Replaces the 2 Hz DC
    //  block (D). T2 primary inductance (U) not modelled: data 30 Hz phase suggests a total corner nearer 15 Hz (not adopted).
    // 1.0.7 CV common-mode feedthrough (Thang approved): grid bias vb (TR1 -> T1 centre, both grids) moves both plate currents;
    //  half imbalance leaks it to the differential output, through the cell gain and C6 like the signal: e += kKappa*vb.
    //  Explains low-level LF H2 (rectifier ripple at 2f on CV) and its LIMIT dependence (M). Sign + (same sense as eps > 0, D,
    //  pre-registered). kKappa = the ONE value read: R0 100 Hz -30.1 dBFS H2 -51.9 dBc (research/r5/calib_kappa.py).
    static constexpr double kKappa=1.5098786860342796e-02;   // C: research/r5/calib_kappa.py
    // 1.0.9 (LF H2 fix): ripple tap moved upstream of the D5/TR5 knee: vb_lin = -kBeta*kK1*|TP6| (= vb below the knee, so the
    //  kKappa read point R0 100 Hz -30.1 dBFS, TP6 1.59 V, is unchanged; nothing re-read). Evidence (M): R1-R0 low-level LF H2
    //  +6.5 dB, 1.0.8 predicted -5.8 dB; the gap 12.4 dB = the knee slope 0.213 (-13.4 dB) on the LIMIT side. Physical path
    //  upstream of D5 (TP6/U4.1/link bus coupling) = I, not shown on [S].
    static constexpr double kVbLin=-Mu524Tube::kBeta*Mu524Cv::kK1;
    static constexpr double kC6Hz=1/(2*3.141592653589793*net::R11*net::C6);
    Mu524Detector det[2];Mu524T1 t1[2];Mu524Cv cv;double limitGain=1,tp[2]{};
    double rate=96000,G[2]{},dx[2]{},dy[2]{},db=1,da=1;ModelTargets t;   // 1.0.2: legacy ratio-law state removed
    static double gridOn(double g) noexcept {return gridOnE(g,std::exp(-g));}
    static double gridOnE(double g,double e) noexcept {return (kVk0*e+kVx*g)/kG;}   // e = exp(-g), shared per frame (CPU, same value)   // onset in plugin units at log GR g [Np]
    static double gridClip(double v,double on) noexcept {        // positive side of one half, plugin units
        if(v<=on)return v;
        const double w=kGw/kG;return on+w*std::tanh((v-on)/w);
    }
    static double clipU12(double v) noexcept {   // node-A volts / kA after OUT gain -> bounded by kClipPu, C1 at the knee
        const double a=std::abs(v);if(a<=kKneePu)return v;
        return std::copysign(kKneePu+(kClipPu-kKneePu)*std::tanh((a-kKneePu)/(kClipPu-kKneePu)),v);
    }
    double u12=1,post=1;                                  // OUT split (set per host sample by the runtime)
    void setOutputGain(float og) noexcept {
        const double g=std::isfinite(og)&&og>0?double(og):1.;u12=std::clamp(g,1.,kU12Max);post=g/u12;
    }
    double outU12(double a) const noexcept {return post*clipU12(u12*a);}
    // 1.0.5 FIX (Thang approved 2026-11-09): kVinf/kS0 were read (1.0.6 Revolver-era, NAT R0) in units normalised to the legacy
    //  onset kV0 = -18 dBFS; 1.0.2 removed kV0 but kept the constants -> pair under-driven 18 dB (H2 -16..-20, H3 -32 dB vs R0/R1).
    //  Restored as the scale of V (no new parameter, nothing fitted). Check (steady tones, 1 kHz -0.1 dBFS): R0 H2/H3 -19.4/-14.0
    //  vs data -19.6/-14.9; R1 (holdout) -19.4/-13.9 vs -16.0/-11.1.
    static constexpr double kV0Legacy=0.12589254117941673;   // 10^(-18/20)
    static double pairScale(double g) noexcept {return kV0Legacy*(kVinf+kS0*std::exp(-kP*g));}
    // 1.2.0 (Thang approved 2026-11-18: "ngoai suy 1:1 theo du lieu R1"): the 1.0.3 guard (identity to |q| 2.45, tanh soft
    //  limit to 3, D) is REMOVED. It acted as a brickwall above the NAT range: at +3..+20 dB over R1/R0 top the pair output froze,
    //  node A froze, GR stopped rising with TP6 far below its rail (probe 1.1.8: guard active 55..95 % of samples). Its 1.0.3
    //  reason (output rose with input, loop could not pull back) came from the blind detector (fed g*x), fixed by B1 the same day.
    //  Replacement = the device each half already is (per-half current ratio y = Ia/Ib, Ib = quiescent current at this GR):
    //   falling half: y = e^-|q| (measured law, -> 0 = cutoff; kBc bound below kept).
    //   rising half : y = e^q for q <= kQm (measured law, unchanged); beyond the measured edge the same tube law that gives GR
    //     (Mu524Tube: Vx ln Ia + Req Ia = c) adds its degeneration: ln(y/ym) + r (y - ym) = (1 + r ym)(q - kQm),
    //     r = Req Ib / Vx; the factor (1 + r ym) keeps value and slope at kQm (the edge degeneration is already inside V). Evidence the data pair IS this device at depth (C): V(G->inf)*kG = 0.227 V vs tube Vx 0.209 V; and
    //     .5 V(1+eps) 0.227 pu vs Ib RL kT2eff/(alpha Vfs)/g 0.188 pu at R1 top.
    //   ceiling: the rising half reaches Vgk = 0 (grid current onset) on its load line: kItop = 3.1773 mA (C: same tube law,
    //     Vak = B+ - Ia (R8+RL+Rk), other half cut off; Vak 11.1 V). Cross-check (D, not used): Mullard C3 Vg 0 curve on the
    //     same load line 3.48 mA (+0.8 dB). y <= kItop/Ib, shape = the cutoff knee (identity to -1 dB, tanh), D.
    //  Region |q| > kQm = EXTRAPOLATED, UNVERIFIED (no capture above R0/R1 -0.1 dBFS = +10 dBu at IN 10).
    static constexpr double kQm=2.45;
    static constexpr double kItop=3.1772917e-3;   // C: tube law at Vgk = 0 on the load line (see above)
    static double ibOf(double g) noexcept {       // quiescent current per half at cell gain g (closed-form inverse of Av law)
        const double a=g*Mu524Tube::kAv0;return std::max(a*Mu524Tube::kVx/std::max(Mu524Tube::kRL-a*Mu524Tube::kReq,1.),1e-12);
    }
    static double rise(double q,double r) noexcept {   // rising half y for q > kQm (see kQm note): Newton on u = ln y
        // ln(y/ym) + r (y - ym) = (1 + r ym)(q - kQm): device law with the edge degeneration already inside V -> C1 at kQm,
        //  y <= e^q, slope -> (1 + r ym)/r (degenerated, linear). Start u0 = min(q, ln(c/r)) is above the root (F convex, increasing).
        const double ym=std::exp(kQm),c=kQm+r*ym+(1+r*ym)*(q-kQm);double u=r>0?std::min(q,std::log(c/r)):q;
        for(int i=0;i<60;++i){const double e=std::exp(u),F=u+r*e-c,du=F/(1+r*e);u-=du;if(std::abs(du)<1e-13*(1+std::abs(u)))break;}
        return std::exp(u);
    }
    static double yCeil(double y,double yt) noexcept {  // y - 1 bounded by yt - 1, knee at -1 dB (same shape as cutoff)
        const double d=y-1,D=yt-1,k=D*0.8912509381337456;
        return d<=k?y:1+k+(D-k)*std::tanh((d-k)/(D-k));
    }
    // Pair with per-half grid current. Identity: V(sinh q + eps(cosh q - 1)) = V/2[(1+eps)(e^qA - 1) - (1-eps)(e^-qB - 1)]
    // with qA = qB = q when neither half conducts -> the 1.0.2 expression is used (bit-identical below onset).
    // Plate cutoff per half (1.0.3): the half whose current falls cannot raise its plate above the load top: 44.66-30.4 =
    //  14.26 V/plate at no GR (C, forum values). Headroom ~ Ip ~ cell gain (exponential device, I) and the signal scales the
    //  same way, so in pre-gain units (d = node A / g) the bound is constant: 14.26 * 0.528 (node A / plate diff, C) /
    //  (kAlpha*kVfs) = 1.208 pu per half. The pair's own cutoff V/2(1+-eps) reaches this only at high GR (V -> 3); at low GR
    //  (V ~ 109, degenerated) it would allow > 50x. Shape (D): identity to -1 dB of the bound, tanh knee (remote cutoff = soft).
    static constexpr double kPlateUp=14.26,kT2eff=1.8/3.41,kBc=kPlateUp*kT2eff/(Mu524Cv::kAlpha*Mu524Cv::kVfs),kBk=kBc*0.8912509381337456;
    static double cutoff(double t) noexcept {   // t = falling-current half's contribution magnitude (>= 0)
        return t<=kBk?t:kBk+(kBc-kBk)*std::tanh((t-kBk)/(kBc-kBk));
    }
    struct PairG {double V,on,r,yt;};   // per-frame constants (depend on G only)
    static PairG pairG(double G) noexcept {return pairG(G,std::exp(-G));}
    static PairG pairG(double G,double g) noexcept {   // g = exp(-G), computed once per frame by the caller
        const double ib=ibOf(g);return {pairScale(G),gridOnE(G,g),Mu524Tube::kReq*ib/Mu524Tube::kVx,std::max(kItop/ib,1.+1e-9)};
    }
    static double halfY(double q,const PairG& p) noexcept {   // current ratio of one half driven by q (q > 0 = rising)
        if(q<=0)return std::exp(q);
        return yCeil(q<=kQm?std::exp(q):rise(q,p.r),p.yt);
    }
    static double pairStage(double s,double G) noexcept {   // measured R0 law alone, no limits (test reference only)
        const double V=pairScale(G),ep=std::exp(s/V),em=1/ep;return V*(.5*(ep-em)+kEps*(.5*(ep+em)-1));
    }
    static double pairGrid(double s,double G) noexcept {return pairGridV(s,pairG(G));}   // test entry
    static double pairGridV(double s,const PairG& p) noexcept {
        const double V=p.V,sa=gridClip(s,p.on),sb=-gridClip(-s,p.on);   // half A clips +s, half B clips -s
        double ta,tb;
        if(sa==s&&sb==s&&std::abs(s)<=kQm*V){   // common path: one exp, same operands as 1.0.2..1.1.8 -> bit-identical when no limit acts
            const double ep=std::exp(s/V),em=1/ep,ym=std::max(ep,em);
            ta=.5*V*(1+kEps)*(ep-1);tb=-.5*V*(1-kEps)*(em-1);
            if(ym-1<=(p.yt-1)*0.8912509381337456&&ta>=-kBk&&tb<=kBk)return V*(.5*(ep-em)+kEps*(.5*(ep+em)-1));
        }
        ta=.5*V*(1+kEps)*(halfY(sa/V,p)-1);tb=-.5*V*(1-kEps)*(halfY(-sb/V,p)-1);   // tb > 0: B current falls
        const bool limA=ta<-kBk,limB=tb>kBk;
        if(limA)ta=-cutoff(-ta);
        if(limB)tb=cutoff(tb);
        return ta+tb;
    }
    void prepare(double osRate) noexcept {
        rate=std::isfinite(osRate)&&osRate>0?osRate:96000;
        for(int c=0;c<2;++c)G[c]=dx[c]=dy[c]=0;
        det[0].prepare(rate);det[1].prepare(rate);t1[0].prepare(rate);t1[1].prepare(rate);vbias[0]=vbias[1]=0;tp[0]=tp[1]=0;
        {const double w=2*3.141592653589793*kFtHz/rate,cw=std::cos(w),al=std::sin(w)/(2*0.7071067811865476),a0=1+al;   // frame rate = rate (2x)
         fb0=(1+cw)/2/a0;fb1=-(1+cw)/a0;fb2=fb0;fa1=-2*cw/a0;fa2=(1-al)/a0;for(int c=0;c<2;++c)fz1[c]=fz2[c]=vft[c]=0;}
        {const double k=std::tan(3.141592653589793*kC6Hz/rate);db=1/(1+k);da=(1-k)/(1+k);}   // C6 coupling 1-pole at the 2x frame rate (1.2.0)
        setTargets({});
    }
    void setTargets(const ModelTargets& in) noexcept {
        t.compression=safe(in.compression,0,10,0);t.attackMs=safe(in.attackMs,1.41f,15.51f,4.68f);
        t.releaseMs=safe(in.releaseMs,62.5f,1096.5f,262);t.scFilterHz=safe(in.scFilterHz,15.390625f,234.609375f,15.390625f);t.link=safe(in.link,0,1,0);
        // MU524 mapping (D, continuous stand-ins for hardware switches; IDs/ranges unchanged):
        //  compression 0..10 -> U4.1 gain 1..4.0303 geometric (0 = LIMIT off, 10 = LIMIT on);
        //  attack ms -> tau_a = Rc*C16, Rc clamped 3.0k..33k (1.41..15.51 ms: FAST..slow);
        //  release ms = REC knob -> P3 = tau/C16 - R26 - R24, clamped 0..2.2M (62.5..1096.5 ms); FAST also shortens release
        //  (Rc in the discharge path, as in hardware);
        //  scfilter Hz -> HPF corner clamped 15.39 (hardware HPF off) .. 234.61 Hz (HPF on).
        limitGain=std::pow(Mu524Cv::kGainLimit,t.compression/10.);
        {const double C=Mu524Detector::kC16,rc=.001*t.attackMs/C,p3=.001*t.releaseMs/C-Mu524Detector::kR26-Mu524Detector::kR24;
         for(auto& d:det)d.setContinuous(rc,t.scFilterHz,p3);}
    }
    // 1.2.0 CPU (idle path, bit-exact): dynamic state for the settled check of the runtime. With zero input the model reaches
    //  a fixed point (all flush-to-zero guards fire, C16 at its diode-leak equilibrium); then a silent frame changes nothing.
    static constexpr int kSigN=28;
    void signature(double* o) const noexcept {
        int n=0;for(int c=0;c<2;++c){o[n++]=G[c];o[n++]=dx[c];o[n++]=dy[c];o[n++]=vdet[c];o[n++]=vbias[c];o[n++]=fz1[c];o[n++]=fz2[c];
         o[n++]=vft[c];o[n++]=tp[c];o[n++]=det[c].vc;o[n++]=det[c].J;o[n++]=det[c].hx;o[n++]=det[c].hy;o[n++]=t1[c].phi;}
    }
    // Snap to the silent fixed point once every state is negligible (AGENTS 4b tier 2, gate: null <= -120 dBFS vs no idle path):
    //  C16/J < 1e-6 V, G < 1e-5 Np (table floor at TP6 0+ is 2.1e-6 Np), signal states < 1e-9 pu (-180 dBFS).
    bool nearSilent() const noexcept {
        for(int c=0;c<2;++c){
            if(std::abs(det[c].vc)>1e-6||std::abs(det[c].J)>1e-6||std::abs(G[c])>1e-5)return false;
            for(double x:{dx[c],dy[c],vdet[c],vbias[c],fz1[c],fz2[c],vft[c],tp[c],det[c].hx,det[c].hy,t1[c].phi})if(std::abs(x)>1e-9)return false;
        }
        return true;
    }
    void snapSilent() noexcept {
        for(int c=0;c<2;++c){det[c].vc=det[c].J=det[c].hx=det[c].hy=0;G[c]=dx[c]=dy[c]=vdet[c]=vbias[c]=fz1[c]=fz2[c]=vft[c]=tp[c]=0;t1[c].phi=0;}
    }
    double grDb() const noexcept {return kNpToDb*std::max(G[0],G[1]);}
    double grDb(int c) const noexcept {return kNpToDb*G[c&1];}
    // sc==input (same buffer) means internal SC in this runtime; feedback model then senses its own output.
    void processFrame(const float* input,const float* sc,float* output,int channels) noexcept {
        channels=std::clamp(channels,1,2);const bool external=sc!=input;
        constexpr double kA=Mu524Cv::kAlpha*Mu524Cv::kDetResid*Mu524Cv::kVfs;   // detector drive per plugin unit at node A (= 1.0.2)
        for(int c=0;c<channels;++c){
            const double xin=std::isfinite(input[c])?double(input[c]):0.;
            const double g=std::exp(-G[c]);const PairG pg=pairG(G[c],g);
            const double e=pairGridV(t1[c].process(xin),pg)+kKappa*vft[c];   // T1 -> pair (+ 1.0.10 AC-coupled CV feedthrough)
            const double d=db*(e-dx[c])+da*dy[c];dx[c]=e;dy[c]=std::abs(d)<1e-25?0:d;   // bilinear 1-pole HP (C6)
            const double a=g*d;                                // node A (plugin units; volts = kA*a), before OUT
            const double xs=external?(std::isfinite(sc[c])?double(sc[c]):0.):a;
            vdet[c]=det[c].process(kA*xs);
            output[c]=float(outU12(a));
            // MU524 detector feed (V [S]: SIDECH = node A, after T2, before OUT): the real cell output incl. pair + grid harmonics.
            // 1.0.3 B1: was g*x (linear) -> loop blind to pair expansion -> output rose with input at high drive. External key = kA*sc.
            tp[c]=Mu524Cv::tp6Gain(vdet[c],limitGain);
        }
        if(channels==2&&t.link>.5f)tp[0]=tp[1]=Mu524Cv::linkTp6(tp[0],tp[1]);   // ST.LNK: max |TP6| (I)
        for(int c=0;c<channels;++c){G[c]=cv.grDb(tp[c])/kNpToDb;vbias[c]=kVbLin*tp[c];
            const double y=fb0*vbias[c]+fz1[c];fz1[c]=fb1*vbias[c]-fa1*y+fz2[c];fz2[c]=fb2*vbias[c]-fa2*y;vft[c]=std::abs(y)<1e-25?0:y;}   // next-sample gain + grid bias (1-sample loop delay)
    }
};
}
