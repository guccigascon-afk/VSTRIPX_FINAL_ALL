// Prototype V-STRIP X 4-stage DSP chain (MP573 -> DynamicsX -> TS500 -> OutputDriver)
// with RT-safe 10 ms per-module bypass fades (matching vstripx_src/source/Strip.h)
// + Naive Per-Stage Resampling baseline for apples-to-apples CPU & latency comparison.
#pragma once

#include "SharedOversampler.h"
#include <algorithm>
#include <array>
#include <cmath>

namespace vsx_proto {

struct StripParams {
    double drive = 1.0;          // Preamp drive (1.0 = unity)
    double compAmount = 0.0;     // 0..1
    double tapeDrive = 1.0;      // TS500 drive (1.0 = unity)
    double outGain = 1.0;        // Output trim
    bool linearIdentity = false; // true = bypass nonlinearities for exact resampler/alignment proof
    bool byMp573 = false;
    bool byDyn = false;
    bool byTs500 = false;
    bool byDriver = false;
};

inline StripParams sanitizeParams(const StripParams& raw) noexcept {
    StripParams p = raw;
    auto clampFinite = [](double v, double lo, double hi, double fallback) noexcept -> double {
        return std::isfinite(v) ? std::clamp(v, lo, hi) : fallback;
    };
    p.drive      = clampFinite(raw.drive,      0.0, 16.0, 1.0);
    p.compAmount = clampFinite(raw.compAmount, 0.0,  1.0, 0.0);
    p.tapeDrive  = clampFinite(raw.tapeDrive,  0.0, 16.0, 1.0);
    p.outGain    = clampFinite(raw.outGain,    0.0, 16.0, 1.0);
    return p;
}

struct VStripXChain {
    struct RateCoeffs {
        double preA = 0.5;
        double atkA = 0.01;
        double relA = 0.001;
        double tapeA = 0.2;
        double drvA = 0.5;
        float fPreStep = 0.0f;
        float fDynStep = 0.0f;
        float fTapeStep = 0.0f;
        float fDrvStep = 0.0f;
    };

    std::array<RateCoeffs, 4> rateTable{};  // 0=1x, 1=2x, 2=4x, 3=8x
    bool ratesReady = false;

    // Stage 1 (MP573): Class-A asymmetric saturation + subtle HF slew/LPF at preamp rate
    double preLp[2] = {0.0, 0.0};
    double preA = 0.5;

    // Stage 2 (DynamicsX): linked stereo opto/vari-mu detector + smooth gain reduction
    double env[2] = {0.0, 0.0};
    double grSmooth[2] = {1.0, 1.0};
    double atkA = 0.01, relA = 0.001;

    // Stage 3 (TS500): nonlinear tape shaper with EXACT 2-sample intrinsic latency (matching RawBlock ADAA2+Fir3)
    double tapeD1[2] = {0.0, 0.0};
    double tapeD2[2] = {0.0, 0.0};
    double tapeHyst[2] = {0.0, 0.0};
    double tapeA = 0.2;

    // Stage 4 (OutputDriver): Class-AB output transformer saturation
    double drvState[2] = {0.0, 0.0};
    double drvA = 0.5;

    // Per-module 10 ms smoothstep bypass fades (matching vstripx_src/source/Strip.h kRouteFadeMs)
    vdl::Fade fPre, fDyn, fTape, fDrv;
    float wPre = 0.0f, wDyn = 0.0f, wTape = 0.0f, wDrv = 0.0f;
    bool fadeInit = false;

    static constexpr int osToIndex(int os) noexcept {
        if (os >= 8) return 3;
        if (os >= 4) return 2;
        if (os >= 2) return 1;
        return 0;
    }

    void precomputeRates(double hostRate) noexcept {
        static constexpr int kOs[4] = {1, 2, 4, 8};
        static constexpr double kTwoPi = 6.28318530717958647692;
        for (int idx = 0; idx < 4; ++idx) {
            const int osFactor = kOs[idx];
            const double preRate = (osFactor == 1) ? hostRate : (2.0 * hostRate);
            const double innerRate = hostRate * static_cast<double>(osFactor);
            const double drvRate = preRate;
            RateCoeffs rc;
            rc.preA  = 1.0 - std::exp(-kTwoPi * 32000.0 / std::max(preRate, 1.0));
            rc.atkA  = 1.0 - std::exp(-1.0 / (0.005 * std::max(innerRate, 1.0)));
            rc.relA  = 1.0 - std::exp(-1.0 / (0.080 * std::max(innerRate, 1.0)));
            rc.tapeA = 1.0 - std::exp(-kTwoPi * 24000.0 / std::max(innerRate, 1.0));
            rc.drvA  = 1.0 - std::exp(-kTwoPi * 35000.0 / std::max(drvRate, 1.0));
            vdl::Fade tmp;
            tmp.setTime(10.0f, preRate);   rc.fPreStep = tmp.step;
            tmp.setTime(10.0f, innerRate); rc.fDynStep = tmp.step;
            tmp.setTime(10.0f, innerRate); rc.fTapeStep = tmp.step;
            tmp.setTime(10.0f, drvRate);   rc.fDrvStep = tmp.step;
            rateTable[static_cast<size_t>(idx)] = rc;
        }
        ratesReady = true;
    }

    void selectRateRt(int osFactor) noexcept {
        const RateCoeffs& rc = rateTable[static_cast<size_t>(osToIndex(osFactor))];
        preA  = rc.preA;
        atkA  = rc.atkA;
        relA  = rc.relA;
        tapeA = rc.tapeA;
        drvA  = rc.drvA;
        fPre.step  = rc.fPreStep;
        fDyn.step  = rc.fDynStep;
        fTape.step = rc.fTapeStep;
        fDrv.step  = rc.fDrvStep;
        resetRt();
    }

    void prepareRt(double hostRate, int osFactor) noexcept {
        if (!ratesReady) precomputeRates(hostRate);
        selectRateRt(osFactor);
    }

    void resetRt() noexcept {
        for (int c = 0; c < 2; ++c) {
            preLp[c] = 0.0;
            env[c] = 0.0;
            grSmooth[c] = 1.0;
            tapeD1[c] = tapeD2[c] = tapeHyst[c] = 0.0;
            drvState[c] = 0.0;
        }
        fPre.pos = fDyn.pos = fTape.pos = fDrv.pos = 0.0f;
        wPre = wDyn = wTape = wDrv = 0.0f;
        fadeInit = false;
    }

    // Seed slow envelope/GR and bypass-fade positions from outgoing lane during OS switch.
    void seedSlowStateFrom(const VStripXChain& other) noexcept {
        for (int c = 0; c < 2; ++c) {
            env[c] = other.env[c];
            grSmooth[c] = other.grSmooth[c];
        }
        fPre.pos = other.fPre.pos;
        fDyn.pos = other.fDyn.pos;
        fTape.pos = other.fTape.pos;
        fDrv.pos = other.fDrv.pos;
        wPre = other.wPre;
        wDyn = other.wDyn;
        wTape = other.wTape;
        wDrv = other.wDrv;
        fadeInit = other.fadeInit;
    }

    void syncInitialFades(const StripParams& p) noexcept {
        if (!fadeInit) {
            fPre.pos = p.byMp573 ? 1.0f : 0.0f;
            fDyn.pos = p.byDyn ? 1.0f : 0.0f;
            fTape.pos = p.byTs500 ? 1.0f : 0.0f;
            fDrv.pos = p.byDriver ? 1.0f : 0.0f;
            wPre = fPre.pos; wDyn = fDyn.pos; wTape = fTape.pos; wDrv = fDrv.pos;
            fadeInit = true;
        }
    }

    void advancePreampFade(const StripParams& p) noexcept {
        if (p.linearIdentity) return;
        syncInitialFades(p);
        wPre = fPre.next(p.byMp573 ? 1.0f : 0.0f);
    }

    void advanceDriverFade(const StripParams& p) noexcept {
        if (p.linearIdentity) return;
        syncInitialFades(p);
        wDrv = fDrv.next(p.byDriver ? 1.0f : 0.0f);
    }

    double processPreamp(int ch, double x, const StripParams& rawP) noexcept {
        if (ch < 0 || ch >= 2) return x;
        if (rawP.linearIdentity) return x;
        const StripParams p = sanitizeParams(rawP);
        syncInitialFades(p);
        if (wPre >= 1.0f) {
            preLp[ch] = vsx_os::flushSubnormal(x);
            return preLp[ch];
        }
        const double d = x * p.drive;
        const double sat = std::tanh(d + 0.06 * d * d);
        preLp[ch] = vsx_os::flushSubnormal(preLp[ch] + preA * (sat - preLp[ch]));
        return vsx_os::flushSubnormal(preLp[ch] + static_cast<double>(wPre) * (x - preLp[ch]));
    }

    void processDynamicsStereo(double xL, double xR, double& yL, double& yR, const StripParams& rawP) noexcept {
        yL = xL;
        yR = xR;
        if (rawP.linearIdentity) return;
        const StripParams p = sanitizeParams(rawP);
        syncInitialFades(p);
        wDyn = fDyn.next(p.byDyn ? 1.0f : 0.0f);
        if (p.compAmount > 0.0 && wDyn < 1.0f) {
            const double det = std::max(std::abs(xL), std::abs(xR));
            for (int c = 0; c < 2; ++c) {
                const double a = (det > env[c]) ? atkA : relA;
                env[c] = vsx_os::flushSubnormal(env[c] + a * (det - env[c]));
                const double over = std::max(0.0, env[c] - 0.15);
                const double targetGr = 1.0 / (1.0 + 3.0 * p.compAmount * over);
                grSmooth[c] = vsx_os::flushSubnormal(grSmooth[c] + atkA * (targetGr - grSmooth[c]));
            }
            const double gL = grSmooth[0] + static_cast<double>(wDyn) * (1.0 - grSmooth[0]);
            const double gR = grSmooth[1] + static_cast<double>(wDyn) * (1.0 - grSmooth[1]);
            yL = vsx_os::flushSubnormal(xL * gL);
            yR = vsx_os::flushSubnormal(xR * gR);
        } else if (p.compAmount <= 0.0) {
            for (int c = 0; c < 2; ++c) {
                env[c] = vsx_os::flushSubnormal(env[c] + relA * (0.0 - env[c]));
                grSmooth[c] = vsx_os::flushSubnormal(grSmooth[c] + relA * (1.0 - grSmooth[c]));
            }
        }
    }

    void processTapeStereo(double xL, double xR, double& yL, double& yR, const StripParams& rawP) noexcept {
        const StripParams p = sanitizeParams(rawP);
        if (!p.linearIdentity) {
            syncInitialFades(p);
            wTape = fTape.next(p.byTs500 ? 1.0f : 0.0f);
        }
        const double in[2] = {xL, xR};
        double out[2];
        for (int c = 0; c < 2; ++c) {
            const double delayed = tapeD2[c];
            tapeD2[c] = tapeD1[c];
            if (p.linearIdentity || wTape >= 1.0f || p.tapeDrive < 1e-3) {
                tapeHyst[c] = vsx_os::flushSubnormal(in[c]);
                tapeD1[c] = vsx_os::flushSubnormal(in[c]);
                out[c] = delayed;
            } else {
                const double td = in[c] * p.tapeDrive;
                const double shaped = std::tanh(td + 0.08 * p.tapeDrive * tapeHyst[c]) / p.tapeDrive;
                tapeHyst[c] = vsx_os::flushSubnormal(tapeHyst[c] + tapeA * (shaped - tapeHyst[c]));
                tapeD1[c] = vsx_os::flushSubnormal(shaped + static_cast<double>(wTape) * (in[c] - shaped));
                out[c] = delayed;
            }
        }
        yL = vsx_os::flushSubnormal(out[0]);
        yR = vsx_os::flushSubnormal(out[1]);
    }

    void processInnerStereo(double xL, double xR, double& yL, double& yR, const StripParams& p) noexcept {
        double cL = 0.0, cR = 0.0;
        processDynamicsStereo(xL, xR, cL, cR, p);
        processTapeStereo(cL, cR, yL, yR, p);
    }

    double processDriver(int ch, double x, const StripParams& rawP) noexcept {
        if (ch < 0 || ch >= 2) return x;
        const StripParams p = sanitizeParams(rawP);
        if (p.linearIdentity) return vsx_os::flushSubnormal(x * p.outGain);
        syncInitialFades(p);
        const double g = x * p.outGain;
        if (wDrv >= 1.0f) {
            drvState[ch] = vsx_os::flushSubnormal(g);
            return drvState[ch];
        }
        const double sat = std::tanh(0.85 * g) / 0.85;
        drvState[ch] = vsx_os::flushSubnormal(drvState[ch] + drvA * (sat - drvState[ch]));
        return vsx_os::flushSubnormal(drvState[ch] + static_cast<double>(wDrv) * (g - drvState[ch]));
    }
};

// Fair Per-Stage Independent Resampling baseline:
// Each of the 4 modules (MP573, DynamicsX, TS500, OutputDriver) owns its own Up/Down ladder
// and executes each stage EXACTLY ONCE, with matching HostDelay dry/pad, bypassFade, and ScopedNoDenormals.
struct PerStageResampledStrip {
    std::array<std::array<vsx_os::ChannelResampler, 2>, 4> stageRes;
    std::array<vsx_os::HostDelay, 2> dryDelay;
    std::array<vsx_os::HostDelay, 2> padDelay;
    vdl::Fade bypassFade;
    bool firstBlock = true;
    VStripXChain chain;
    int osFactor = 4;
    int padSamples = vsx_os::hostPadForOs(4);

    void prepare(double hostRate, int os) noexcept {
        osFactor = vsx_os::sanitizeOs(os);
        padSamples = vsx_os::hostPadForOs(osFactor);
        for (auto& st : stageRes) for (auto& r : st) r.reset();
        for (auto& d : dryDelay) d.reset();
        for (auto& p : padDelay) p.reset();
        bypassFade.setTime(vdl::kBypassFadeMs, hostRate);
        firstBlock = true;
        chain.precomputeRates(hostRate);
        chain.selectRateRt(osFactor);
    }

    static void upStereo(std::array<vsx_os::ChannelResampler, 2>& r, int os, float inL, float inR,
                         float (&uL)[8], float (&uR)[8]) noexcept {
        if (os == 1) { uL[0] = inL; uR[0] = inR; return; }
        float aL[2], aR[2];
        r[0].upA.process(inL, aL[0], aL[1]);
        r[1].upA.process(inR, aR[0], aR[1]);
        if (os == 2) { uL[0] = aL[0]; uL[1] = aL[1]; uR[0] = aR[0]; uR[1] = aR[1]; return; }
        float bL[4], bR[4];
        r[0].upB.process(aL[0], bL[0], bL[1]); r[0].upB.process(aL[1], bL[2], bL[3]);
        r[1].upB.process(aR[0], bR[0], bR[1]); r[1].upB.process(aR[1], bR[2], bR[3]);
        if (os == 4) { for (int k = 0; k < 4; ++k) { uL[k] = bL[k]; uR[k] = bR[k]; } return; }
        for (int k = 0; k < 4; ++k) {
            r[0].upC.process(bL[k], uL[2 * k], uL[2 * k + 1]);
            r[1].upC.process(bR[k], uR[2 * k], uR[2 * k + 1]);
        }
    }

    static void downStereo(std::array<vsx_os::ChannelResampler, 2>& r, int os,
                           const float (&yL)[8], const float (&yR)[8], float& outL, float& outR) noexcept {
        if (os == 1) { outL = yL[0]; outR = yR[0]; return; }
        if (os == 2) {
            outL = r[0].downA.process(yL[0], yL[1]);
            outR = r[1].downA.process(yR[0], yR[1]);
            return;
        }
        float bL[4], bR[4];
        if (os == 4) {
            for (int k = 0; k < 4; ++k) { bL[k] = yL[k]; bR[k] = yR[k]; }
        } else {
            for (int k = 0; k < 4; ++k) {
                bL[k] = r[0].downC.process(yL[2 * k], yL[2 * k + 1]);
                bR[k] = r[1].downC.process(yR[2 * k], yR[2 * k + 1]);
            }
        }
        const float aL0 = r[0].downB.process(bL[0], bL[1]), aL1 = r[0].downB.process(bL[2], bL[3]);
        const float aR0 = r[1].downB.process(bR[0], bR[1]), aR1 = r[1].downB.process(bR[2], bR[3]);
        outL = r[0].downA.process(aL0, aL1);
        outR = r[1].downA.process(aR0, aR1);
    }

    void processBlock(float* L, float* R, int nSamples, const StripParams& p, bool hostBypass = false) noexcept {
        if (nSamples <= 0 || !L || !R) return;
        vsx_os::ScopedNoDenormals noDenormals;
        const bool samePtr = (L == R);
        const float bpTarget = hostBypass ? 1.0f : 0.0f;
        if (firstBlock) {
            bypassFade.pos = bpTarget;
            firstBlock = false;
        }
        const int preOs = (osFactor == 1) ? 1 : 2;
        const int innerOs = osFactor;
        for (int i = 0; i < nSamples; ++i) {
            const float rawL = L[i];
            const float rawR = samePtr ? rawL : R[i];
            const float xL = (std::isfinite(rawL) && std::abs(rawL) <= vdl::kInputLimit) ? vsx_os::flushSubnormal(rawL) : 0.0f;
            const float xR = (std::isfinite(rawR) && std::abs(rawR) <= vdl::kInputLimit) ? vsx_os::flushSubnormal(rawR) : 0.0f;
            const float dL = dryDelay[0].process(xL, vsx_os::kTotalLatency);
            const float dR = dryDelay[1].process(xR, vsx_os::kTotalLatency);
            const float bp = bypassFade.next(bpTarget);

            float sL = xL, sR = xR;
            float uL[8]{}, uR[8]{}, yL[8]{}, yR[8]{};

            // Stage 1: MP573 own resampler
            upStereo(stageRes[0], preOs, sL, sR, uL, uR);
            for (int j = 0; j < preOs; ++j) {
                chain.advancePreampFade(p);
                yL[j] = static_cast<float>(chain.processPreamp(0, uL[j], p));
                yR[j] = static_cast<float>(chain.processPreamp(1, uR[j], p));
            }
            downStereo(stageRes[0], preOs, yL, yR, sL, sR);

            // Stage 2: DynamicsX own resampler
            upStereo(stageRes[1], innerOs, sL, sR, uL, uR);
            for (int j = 0; j < innerOs; ++j) {
                double oL = 0.0, oR = 0.0;
                chain.processDynamicsStereo(uL[j], uR[j], oL, oR, p);
                yL[j] = static_cast<float>(oL); yR[j] = static_cast<float>(oR);
            }
            downStereo(stageRes[1], innerOs, yL, yR, sL, sR);

            // Stage 3: TS500 own resampler
            upStereo(stageRes[2], innerOs, sL, sR, uL, uR);
            for (int j = 0; j < innerOs; ++j) {
                double oL = 0.0, oR = 0.0;
                chain.processTapeStereo(uL[j], uR[j], oL, oR, p);
                yL[j] = static_cast<float>(oL); yR[j] = static_cast<float>(oR);
            }
            downStereo(stageRes[2], innerOs, yL, yR, sL, sR);

            // Stage 4: OutputDriver own resampler
            upStereo(stageRes[3], preOs, sL, sR, uL, uR);
            for (int j = 0; j < preOs; ++j) {
                chain.advanceDriverFade(p);
                yL[j] = static_cast<float>(chain.processDriver(0, uL[j], p));
                yR[j] = static_cast<float>(chain.processDriver(1, uR[j], p));
            }
            downStereo(stageRes[3], preOs, yL, yR, sL, sR);

            const float wL = vsx_os::flushSubnormal(padDelay[0].process(sL, padSamples));
            const float wR = vsx_os::flushSubnormal(padDelay[1].process(sR, padSamples));
            L[i] = vsx_os::flushSubnormal((bp >= 1.0f) ? dL : (wL + bp * (dL - wL)));
            if (!samePtr) {
                R[i] = vsx_os::flushSubnormal((bp >= 1.0f) ? dR : (wR + bp * (dR - wR)));
            }
        }
    }
};

} // namespace vsx_proto
