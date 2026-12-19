// V-STRIP X engine (plan v4.1 LOCK + Phase 3: Mix, Polarity, Stereo Link, Ext Sidechain, Quality Live/HQ/Zero-Latency):
//   MP573 LINE30 (trim) -> LA502 opto -> MU524 vari-mu [side-chain filter] -> TS500 (POST) -> OUTPUT driver.
// Kept byte-locked unchanged from donors: Transport.h, dynamics/*, io/*, ts500/*, mu524/*, preamp/Simd2.h.
// PDC policy: Live and HQ both report exact 77 host samples (zero DAW PDC jump); Zero-Latency reports 0 samples.
#pragma once
#include "Params.h"
#include "Transport.h"
#include "io/OutputDriver.h"
#include "dynamics_x/DynamicsX.h"
#include "preamp/Mp573Line.h"
#include "sc/ScFilter.h"
#include "ts500/RawBlocks.h"
#include <array>

namespace vtrc {
// Level scale: 0 dBFS sine = +22 dBu at the connectors, so -18 dBFS = +4 dBu = 0 VU.
inline constexpr double kDbuVolts = 0.7745966692414834;
inline constexpr double kVfs = 1.4142135623730951 * kDbuVolts * 12.589254117941673;   // 13.794 V peak
inline constexpr double kVuVolts = kDbuVolts * 1.5848931924611136;                    // +4 dBu rms
// TS500 (donor, pad=2) = 6 samples at 4x, 4 more than before 15/12: one host sample on top of the FIR chain.
inline constexpr int kTapeDelay4x = 6;
inline constexpr int kLatency = vdl::kLatencySamples + 1;                              // 77 host samples (Live & HQ)
inline constexpr double kTwoXFrom = 88200.0;
inline constexpr double kOptoLineUp = 1.0525676060825209;   // TGL 1.3.3: 10^(0.445/20), LA502 insertion loss
inline constexpr double kMp573LineUp = 0.400442; // -7.949 dB (MIC10: PREAMP VU 0.00 at 1.0)
inline constexpr double kTapeLineUp = 1.2363;    // +1.844 dB
inline constexpr double kDynPadDb = -16.0;
inline const double kDynPad = std::pow(10.0, kDynPadDb / 20.0), kDynMakeup = 1.0 / kDynPad;
inline constexpr float kRouteFadeMs = 10.0f;
inline constexpr float kTapeDriveSmoothMs = 30.0f;

using Dynamics = vsx::DynamicsX;

struct Meters {
    float preampVu = -60, compressGr = 0, outputVu = -60;
};

// VU ballistics: full-wave average, critically damped 2nd order, ~300 ms to 99 %. A sine reads its rms.
struct Vu {
    double a = 1, y = 0, z = 0;
    void prepare(double rate) noexcept { a = 1.0 - std::exp(-1.0 / (0.045 * rate)); y = z = 0; }
    void push(double volts) noexcept { z += a * (std::abs(volts) * 1.1107207345395915 - z); y += a * (z - y); }
    float db() const noexcept { return static_cast<float>(20.0 * std::log10(std::max(y, 1e-9) / kVuVolts)); }
};

struct Voice {
    vdl::Up2<2 * vdl::kAM + 2, vdl::kAM> upA{vdl::kAE};
    vdl::Up2<2 * vdl::kBM + 2, vdl::kBM> upB{vdl::kBE};
    vdl::Down2<2 * vdl::kBM + 2, vdl::kBM> downB{vdl::kBE};
    vdl::Down2<2 * vdl::kAM + 2, vdl::kAM> downA{vdl::kAE};
    vsx::Mp573Line preamp;
    vsx::Mp573Line preamp1x;          // 1x host-rate MP573 for Live (PDC=77) & Zero-Latency (PDC=0), 0 alloc on switch
    vsx::ScFilter sc;
    vsx::ScFilter sc1x;               // 1x host-rate sidechain filter for Zero-Latency
    OutputDriver outputDriver;
    OutputDriver outputDriver1x;      // 1x host-rate output driver for Zero-Latency
    Dynamics dynamics;
    Dynamics dynamics1x;              // 1x host-rate dynamics for Zero-Latency
    vdl::RawBlock tape;
    vdl::RawBlock tape1x;             // 1x host-rate tape for Zero-Latency
    std::array<float, 128> dry{};
    static_assert(kLatency < 128);
    double preampOut = 0, trimX = 0.5, wHpf = 0, wEmph = 0;
    double wPre = 0, wTape = 0, wDrv = 0;
    bool preIdle = false;
    bool pre1xIdle = false;
    bool tapeIdle = false;
    bool tape1xIdle = false;
    std::array<double, 8> tapeDry{};   // dry path of the TS500 bypass crossfade at 4x (kTapeDelay4x)
    int tapeDryPos = 0;
    std::array<double, 32> tape2xDelay{};
    int tape2xPos = 0;
    vsx::DynTargets settings;
    double outputGain = 1, inverseOutputGain = 1;
    double compOut = 0;
    float tapeDrive = 1;
    bool driverLive = false;
    bool driver1xLive = false;
    int dryPos = 0;
    bool use4 = true;

    static constexpr float kMw[vdl::kModes] = {0, 1, 0}, kBw[4] = {0, 0, 1, 0}, kLw[3] = {1, 0, 0};

    static double sideHook(void* user, double sense) noexcept {
        auto* v = static_cast<Voice*>(user);
        return v->sc.apply(sense * kDynMakeup, v->wHpf, v->wEmph);
    }
    static double sideHook1x(void* user, double sense) noexcept {
        auto* v = static_cast<Voice*>(user);
        return v->sc1x.apply(sense * kDynMakeup, v->wHpf, v->wEmph);
    }

    static void resetTape(vdl::RawBlock& t) noexcept {
        vdl::RawBlock::clr(t.dcIn); vdl::RawBlock::clr(t.pre);
        vdl::RawBlock::clr(t.loC6); vdl::RawBlock::clr(t.loC7);
        vdl::RawBlock::clr(t.hiC6); vdl::RawBlock::clr(t.hiC7);
        vdl::RawBlock::clr(t.midC6); vdl::RawBlock::clr(t.midC7);
        vdl::RawBlock::clr(t.de);
        for (int k = 0; k < 3; ++k) {
            vdl::RawBlock::clr(t.cut[k]); vdl::RawBlock::clr(t.boost[k]); vdl::RawBlock::clr(t.lp[k]);
            t.on[k] = t.bon[k] = t.lon[k] = true;
        }
        t.t1.phi = 0; t.t1.vp = 0;
        for (int k = 0; k < 4; ++k) vdl::RawBlock::clr(t.coil.lp[k]);
        for (int k = 0; k < vdl::ts500::kCoreBins; ++k) t.core.p[k] = 0;
        for (int k = 0; k < 4; ++k) { t.headErr.net.s[k] = 0; t.headErr.J[k] = 0; }
        t.adaa[0] = {}; if (t.stage[0]) t.adaa[0].prime(*t.stage[0], 0.0, 0.0);
        t.adaa[2] = {}; if (t.stage[2]) t.adaa[2].prime(*t.stage[2], 0.0, 0.0);
        t.adaa[1] = {}; if (t.railBuf) t.adaa[1].prime(*t.railBuf, 0.0, 0.0);
        t.aMid = {}; if (t.stage[1]) t.aMid.prime(*t.stage[1], 0.0, 0.0);
        t.fir = {}; t.firMid = {};
        t.loZ[0] = t.loZ[1] = t.hiZ[0] = t.hiZ[1] = 0; t.padZ[0] = t.padZ[1] = 0;
    }

    void prepare(double rate, const vdl::ts500::ClampBank& bank, double trimDb) {   // off the audio thread
        upA.reset(); upB.reset(); downB.reset(); downA.reset();
        use4 = rate < kTwoXFrom;
        const double inner = rate * (use4 ? 4 : 2);
        preamp.prepare(use4 ? rate * 2 : rate, trimDb);
        preamp1x.prepare(rate, trimDb);
        trimX = preamp.xApplied;
        sc.prepare(inner);
        sc1x.prepare(rate);
        dynamics.prepare(inner, use4);
        dynamics.vari.cvFtScale = kDynPad;
        dynamics.sidechain = &sideHook;
        dynamics.sidechainUser = this;
        dynamics1x.prepare(rate, false);
        dynamics1x.vari.cvFtScale = kDynPad;
        dynamics1x.sidechain = &sideHook1x;
        dynamics1x.sidechainUser = this;
        tape.prepare(rate * 4, bank);
        tape1x.prepare(rate, bank, 0);
        outputDriver.prepare(rate * 2);
        outputDriver1x.prepare(rate);
        driverLive = false;
        driver1xLive = false;
        dry.fill(0);
        preampOut = compOut = 0;
        wPre = wTape = wDrv = wHpf = wEmph = 0;
        preIdle = false;
        pre1xIdle = false;
        tapeIdle = false;
        tape1xIdle = false;
        tapeDry.fill(0); tapeDryPos = 0;
        tape2xDelay.fill(0);
        tape2xPos = 0;
        dryPos = 0;
    }

    // Zero-alloc reset of wet DSP states only (preserves dry delay line for click-free host un-bypass).
    void resetWetRealtime() noexcept {
        upA.reset(); upB.reset(); downB.reset(); downA.reset();
        preamp.model.resetStatesToDC();
        preamp.countdown = 0;
        preamp1x.model.resetStatesToDC();
        preamp1x.countdown = 0;
        sc.hpf.clear(); sc.emph.clear(); sc.hpfLive = sc.emphLive = false;
        sc1x.hpf.clear(); sc1x.emph.clear(); sc1x.hpfLive = sc1x.emphLive = false;
        dynamics.resetStates();
        dynamics1x.resetStates();
        resetTape(tape);
        resetTape(tape1x);
        outputDriver.reset();
        outputDriver1x.reset();
        driverLive = false;
        driver1xLive = false;
        preampOut = compOut = 0;
        preIdle = false;
        pre1xIdle = false;
        tapeIdle = false;
        tape1xIdle = false;
        tapeDry.fill(0); tapeDryPos = 0;
        tape2xDelay.fill(0);
        tape2xPos = 0;
    }

    void resetRealtime() noexcept {
        resetWetRealtime();
        dry.fill(0);
        dryPos = 0;
        wPre = wTape = wDrv = wHpf = wEmph = 0;
    }

    float delayDry(float x) noexcept {
        dry[dryPos] = x;
        const float out = dry[(dryPos - kLatency + 128) & 127];
        dryPos = (dryPos + 1) & 127;
        return out;
    }

    double stage(double x) noexcept {
#ifdef VSX_ABLATE_PREAMP
        preampOut = x * kVfs;
#else
        if (wPre >= 1.0) {
            preIdle = true;
            preampOut = x * kVfs;
        } else {
            if (preIdle) { preamp.model.resetStatesToDC(); preIdle = false; }
            const double wet = kMp573LineUp * preamp.process(x * kVfs, trimX);
            preampOut = wet + wPre * (x * kVfs - wet);
        }
#endif
        return preampOut / kVfs;
    }

    double stage1x(double x) noexcept {
#ifdef VSX_ABLATE_PREAMP
        preampOut = x * kVfs;
#else
        if (wPre >= 1.0) {
            pre1xIdle = true;
            preampOut = x * kVfs;
        } else {
            if (pre1xIdle) { preamp1x.model.resetStatesToDC(); pre1xIdle = false; }
            const double wet = kMp573LineUp * preamp1x.process(x * kVfs, trimX);
            preampOut = wet + wPre * (x * kVfs - wet);
        }
#endif
        return preampOut / kVfs;
    }

    double tail(double yv, bool deferCv = false) noexcept {
        const double a = yv * kVfs;
#ifdef VSX_ABLATE_DYN
        compOut = a;
#else
        if (dynamics.dynIdle && (settings.optoIn > 0.0 || settings.variIn > 0.0)) {
            sc.hpf.clear(); sc.emph.clear(); sc.hpfLive = sc.emphLive = false;
        }
        compOut = kDynMakeup * (deferCv ? dynamics.processWithoutCv(a * kDynPad, settings) : dynamics.processVolts(a * kDynPad, settings));
#endif
        const double x = compOut * (1.0 + settings.optoIn * (kOptoLineUp - 1.0)) / kVfs;
        if (use4) return tapeAt(x);
        tape2xDelay[tape2xPos] = x;
        const double dry2x = tape2xDelay[(tape2xPos - 16 + 32) & 31];
        tape2xPos = (tape2xPos + 1) & 31;
#ifdef VSX_ABLATE_TAPE
        (void)dry2x;
        float u0, u1;
        upB.process(static_cast<float>(x), u0, u1);
        return downB.process(u0, u1);
#else
        if (wTape >= 1.0) {
            tapeIdle = true;
            return dry2x;
        }
        if (tapeIdle) {
            upB.reset(); downB.reset();
            resetTape(tape);
            tapeDry.fill(0); tapeDryPos = 0;
            tapeIdle = false;
        }
        float u0, u1;
        upB.process(static_cast<float>(x), u0, u1);
        const float t0 = static_cast<float>(kTapeLineUp * tape.process(u0, tapeDrive, kMw, kBw, kLw));
        const float t1 = static_cast<float>(kTapeLineUp * tape.process(u1, tapeDrive, kMw, kBw, kLw));
        const double wet2x = downB.process(t0, t1);
        return wet2x + wTape * (dry2x - wet2x);
#endif
    }

    double tapeAt(double x) noexcept {
#ifdef VSX_ABLATE_TAPE
        return x;
#else
        tapeDry[tapeDryPos] = x;
        const double dryS = tapeDry[(tapeDryPos - kTapeDelay4x + 8) & 7];
        tapeDryPos = (tapeDryPos + 1) & 7;
        if (wTape >= 1.0) {
            tapeIdle = true;
            return dryS;
        }
        if (tapeIdle) {
            resetTape(tape);
            tapeIdle = false;
        }
        const double wet = kTapeLineUp * tape.process(static_cast<float>(x), tapeDrive, kMw, kBw, kLw);
        return wet + wTape * (dryS - wet);
#endif
    }

    float drive2x(double fs) noexcept {
#ifdef VSX_ABLATE_DRIVER
        return static_cast<float>(fs);
#else
        if (wDrv >= 1.0) {
            driverLive = false;
            return static_cast<float>(fs);
        }
        if (!driverLive) { outputDriver.reset(); driverLive = true; }
        const double b = fs * kVfs;
        const double wet = outputDriver.process(b * outputGain) * inverseOutputGain / kVfs;
        return static_cast<float>(wet + wDrv * (fs - wet));
#endif
    }

    float drive1x(double fs) noexcept {
#ifdef VSX_ABLATE_DRIVER
        return static_cast<float>(fs);
#else
        if (wDrv >= 1.0) {
            driver1xLive = false;
            return static_cast<float>(fs);
        }
        if (!driver1xLive) { outputDriver1x.reset(); driver1xLive = true; }
        const double b = fs * kVfs;
        const double wet = outputDriver1x.process(b * outputGain) * inverseOutputGain / kVfs;
        return static_cast<float>(wet + wDrv * (fs - wet));
#endif
    }

    // Zero-Latency 1x path (0-sample FIR PDC): preamp1x -> dynamics1x -> tape1x -> outputDriver1x
    double tail1x(double yv, bool deferCv = false) noexcept {
        const double a = yv * kVfs;
#ifdef VSX_ABLATE_DYN
        compOut = a;
#else
        if (dynamics1x.dynIdle && (settings.optoIn > 0.0 || settings.variIn > 0.0)) {
            sc1x.hpf.clear(); sc1x.emph.clear(); sc1x.hpfLive = sc1x.emphLive = false;
        }
        compOut = kDynMakeup * (deferCv ? dynamics1x.processWithoutCv(a * kDynPad, settings) : dynamics1x.processVolts(a * kDynPad, settings));
#endif
        const double x = compOut * (1.0 + settings.optoIn * (kOptoLineUp - 1.0)) / kVfs;
#ifdef VSX_ABLATE_TAPE
        return x;
#else
        if (wTape >= 1.0) {
            tape1xIdle = true;
            return x;
        }
        if (tape1xIdle) {
            resetTape(tape1x);
            tape1xIdle = false;
        }
        const double wet = kTapeLineUp * tape1x.process(static_cast<float>(x), tapeDrive, kMw, kBw, kLw);
        return wet + wTape * (x - wet);
#endif
    }

    // Live mode runs MP573 at 1x host rate before upA (preserving the Live/HQ PDC).
    void upsamplePreamp2x(float input, float (&inner)[4], bool livePre1x = false) noexcept {
        float a, b, pa, pb;
        if (use4 && !livePre1x) {
            upA.process(input, a, b);
            pa = static_cast<float>(stage(a));
            pb = static_cast<float>(stage(b));
        } else if (use4 && livePre1x) {
            upA.process(static_cast<float>(stage1x(input)), pa, pb);
        } else {
            upA.process(static_cast<float>(stage(input)), pa, pb);
        }
        if (use4) {
            upB.process(pa, inner[0], inner[1]);
            upB.process(pb, inner[2], inner[3]);
        } else {
            inner[0] = pa;
            inner[1] = pb;
        }
    }

    float back(const double (&y)[4]) noexcept {
        if (use4) {
            const float m0 = drive2x(downB.process(static_cast<float>(y[0]), static_cast<float>(y[1])));
            const float m1 = drive2x(downB.process(static_cast<float>(y[2]), static_cast<float>(y[3])));
            return downA.process(m0, m1);
        }
        const float d0 = drive2x(y[0]);
        const float d1 = drive2x(y[1]);
        return downA.process(d0, d1);
    }

    float render(float x, bool livePre1x = false) noexcept {
        float inner[4];
        double y[4];
        upsamplePreamp2x(x, inner, livePre1x);
        for (int j = 0; j < (use4 ? 4 : 2); ++j) y[j] = tail(inner[j]);
        return back(y);
    }
};

struct Engine {
    vdl::ts500::ClampBank tapeBank;
    bool tapeBankReady = false;
    std::array<Voice, 2> voices;
    vdl::Smooth1 sDrive, sAmount, sFast, sSlow, sOutput, sMix;
    vdl::Fade fHpf, fEmph, fStock, fBypass, fPre, fOpto, fVari, fTape, fDrv, fAllBypass, fPol, fLink;
    std::array<Vu, 2> preampVu, outputVu;
    double rate = 48000;
    float lastOutDb = 1e9f, lastTrimDb = 1e9f, lastDriveDb = 1e9f, out = 1, driveGain = 1;
    double inverseOut = 1, trimX = 0.5;
    int activeQuality = qualityHq;
    bool first = true;
    static constexpr double kIdleSeconds = 1.0, kIdleLevel = 1e-7, kIdleGrDb = 0.001;
    int quiet = 0, idleHold = 48000;
    bool idle = false;
    bool hostBypassIdle = false;
    bool allBypassIdle = false;

    void prepare(double sr, float trimDb = kDefault[gain], int qual = qualityHq) {
        rate = std::isfinite(sr) && sr >= 8000 && sr <= 384000 ? sr : 48000;
        if (!std::isfinite(trimDb)) trimDb = kDefault[gain];
        trimDb = std::clamp(trimDb, kMin[gain], kMax[gain]);
        activeQuality = std::clamp(qual, static_cast<int>(qualityLive), static_cast<int>(qualityZeroLatency));
        if (!tapeBankReady) { tapeBank.build(); tapeBankReady = true; }
        for (auto& v : voices) v.prepare(rate, tapeBank, trimDb);
        trimX = voices[0].trimX; lastTrimDb = trimDb;
        sDrive.setTime(kTapeDriveSmoothMs, rate);
        for (auto* s : {&sAmount, &sOutput, &sMix}) s->setTime(vdl::kControlSmoothMs, rate);
        sFast.setTime(5, rate);
        sSlow.setTime(5, rate);
        fHpf.setTime(kRouteFadeMs, rate);
        fStock.setTime(kRouteFadeMs, rate);
        fEmph.setTime(kRouteFadeMs, rate);
        fBypass.setTime(vdl::kBypassFadeMs, rate);
        fAllBypass.setTime(vdl::kBypassFadeMs, rate);
        for (auto* f : {&fPre, &fOpto, &fVari, &fTape, &fDrv, &fPol, &fLink}) f->setTime(kRouteFadeMs, rate);
        for (auto* m : {&preampVu, &outputVu})
            for (auto& vu : *m) vu.prepare(rate);
        lastOutDb = 1e9f;
        lastDriveDb = 1e9f;
        first = true;
        quiet = 0;
        idle = false;
        hostBypassIdle = false;
        allBypassIdle = false;
        idleHold = static_cast<int>(kIdleSeconds * rate);
    }

    void resetRealtime() noexcept {
        for (auto& v : voices) v.resetRealtime();
        for (auto* m : {&preampVu, &outputVu})
            for (auto& vu : *m) { vu.y = 0; vu.z = 0; }
        lastOutDb = 1e9f;
        lastDriveDb = 1e9f;
        first = true;
        quiet = 0;
        idle = false;
        hostBypassIdle = false;
        allBypassIdle = false;
    }
    void requestSnap() noexcept { first = true; }

    // Live (0) and HQ (1) both report exact 77 samples PDC; Zero-Latency (2) reports 0 samples.
    static int latencyForQuality(int qual) noexcept {
        return qual == qualityZeroLatency ? 0 : kLatency;
    }
    int latencySamples() const noexcept { return latencyForQuality(activeQuality); }

    static float sanitize(float x) noexcept { return std::isfinite(x) && std::abs(x) <= vdl::kInputLimit ? x : 0.0f; }

    // raw: values in parameter units (Params.h). Optional scData/scChannels for external sidechain bus.
    Meters process(float* const* data, int channels, int samples, const float* raw, bool bypassOn,
                   const float* const* scData = nullptr, int scChannels = 0) noexcept {
        Meters meters;
        channels = std::clamp(channels, 0, 2);
        if (samples <= 0 || channels == 0) return meters;
        float p[parameterCount];
        for (int i = 0; i < parameterCount; ++i)
            p[i] = std::isfinite(raw[i]) ? std::clamp(raw[i], kMin[i], kMax[i]) : kDefault[i];
        const auto choice = [&](Param k) { return static_cast<int>(p[k] + 0.5f); };
        const int mode = choice(timing), scPos = choice(scFilter), qual = choice(quality);
        if (qual != activeQuality) {
            // Switching quality resets wet path cleanly without heap allocation or dc() calls.
            for (int c = 0; c < 2; ++c) voices[c].resetWetRealtime();
            activeQuality = qual;
        }
        const bool zeroLat = (activeQuality == qualityZeroLatency);
        const bool livePre1x = (activeQuality == qualityLive);

        const float tAmount = p[compression] * 0.01f;
        const float tFast = mode == timingFast ? 1.0f : 0.0f, tSlow = mode == timingSlow ? 1.0f : 0.0f;
        const float tHpf = (scPos == scHpf90 || scPos == scHpf90Emph6k) ? 1.0f : 0.0f, tEmph = scPos == scHpf90Emph6k ? 1.0f : 0.0f;
        const float tStock = scPos == scStock ? 1.0f : 0.0f;
        const float tPre = p[byMp573] >= 0.5f ? 1.0f : 0.0f, tOpto = p[byLa502] >= 0.5f ? 1.0f : 0.0f, tVari = p[byMu524] >= 0.5f ? 1.0f : 0.0f;
        const float tTape = p[byTs500] >= 0.5f ? 1.0f : 0.0f, tDrv = p[byDriver] >= 0.5f ? 1.0f : 0.0f;
        const float tOut = p[output], tBypass = bypassOn ? 1.0f : 0.0f;
        const float tMix = p[mix] * 0.01f;
        const float tPol = p[polarity] >= 0.5f ? 1.0f : 0.0f;
        const float tLink = p[stereoLink] >= 0.5f ? 1.0f : 0.0f;
        const bool extScOn = (p[extSidechain] >= 0.5f) && (scData != nullptr) && (scChannels > 0);
        const float tDrive = static_cast<float>(vdl::ts500::driveDbFromPosition(p[drive] * 0.1));
        if (p[gain] != lastTrimDb) { lastTrimDb = p[gain]; trimX = mp573trim::fractionForDb(p[gain]); }
        const float tAllBy = (tPre >= 1.0f && tOpto >= 1.0f && tVari >= 1.0f && tTape >= 1.0f && tDrv >= 1.0f) ? 1.0f : 0.0f;
        if (first) {
            sAmount.snap(tAmount); sFast.snap(tFast); sSlow.snap(tSlow); sOutput.snap(tOut); sDrive.snap(tDrive); sMix.snap(tMix);
            fHpf.pos = tHpf; fEmph.pos = tEmph; fBypass.pos = tBypass; fStock.pos = tStock;
            fPre.pos = tPre; fOpto.pos = tOpto; fVari.pos = tVari; fTape.pos = tTape; fDrv.pos = tDrv;
            fAllBypass.pos = tAllBy; fPol.pos = tPol; fLink.pos = tLink;
            first = false;
        }

        for (int i = 0; i < samples; ++i) {
            const double fw = sFast.next(tFast), sw = sSlow.next(tSlow);
            const double wPre = fPre.next(tPre), wTape = fTape.next(tTape), wDrv = fDrv.next(tDrv);
            const vsx::DynTargets settings{sAmount.next(tAmount), kFixedOpto * (1.0 - fOpto.next(tOpto)), kFixedVari * (1.0 - fVari.next(tVari)),
                                           fw, sw, std::max(0.0, 1.0 - fw - sw)};
            const double wHpf = fHpf.next(tHpf), wEmph = fEmph.next(tEmph), wStock = fStock.next(tStock);
            if (const float o = sOutput.next(tOut); o != lastOutDb) { lastOutDb = o; out = vdl::dbToGain(o); inverseOut = 1. / out; }
            const float bp = fBypass.next(tBypass);
            const float mixW = sMix.next(tMix);
            const float polSign = 1.0f - 2.0f * fPol.next(tPol);
            const double link = channels == 2 ? static_cast<double>(fLink.next(tLink)) : 0.0;
            const bool allBlocksBy = (wPre >= 1.0 && settings.optoIn <= 0.0 && settings.variIn <= 0.0 && wTape >= 1.0 && wDrv >= 1.0);
            const float ab = fAllBypass.next(allBlocksBy ? 1.0f : 0.0f);
            if (const float dd = sDrive.next(tDrive); dd != lastDriveDb) { lastDriveDb = dd; driveGain = vdl::dbToGain(dd); }
            float inputSample[2], drySample[2], wetSample[2];
            bool silent = true;
            for (int c = 0; c < channels; ++c) {
                auto& v = voices[c];
                v.trimX = trimX; v.settings = settings; v.wHpf = wHpf; v.wEmph = wEmph;
                v.dynamics.stockWeight = wStock;
                v.dynamics1x.stockWeight = wStock;
                v.wPre = wPre; v.wTape = wTape; v.wDrv = wDrv;
                v.outputGain = out; v.inverseOutputGain = inverseOut;
                v.tapeDrive = driveGain;
                inputSample[c] = sanitize(data[c][i]);
                silent = silent && inputSample[c] == 0.0f;
                const float delayed = v.delayDry(inputSample[c]);
                drySample[c] = zeroLat ? inputSample[c] : delayed;
                if (extScOn) {
                    const int scCh = c < scChannels ? c : 0;
                    const float scSmp = sanitize(scData[scCh][i]);
                    silent = silent && scSmp == 0.0f;
                    const double scVolts = static_cast<double>(scSmp) * kVfs * kDynPad;
                    v.dynamics.useExtSense = true;
                    v.dynamics.extSenseVolts = scVolts;
                    v.dynamics1x.useExtSense = true;
                    v.dynamics1x.extSenseVolts = scVolts;
                } else {
                    v.dynamics.useExtSense = false;
                    v.dynamics1x.useExtSense = false;
                }
            }
            if (bp >= 1.0f) {
                hostBypassIdle = true;
                for (int c = 0; c < channels; ++c) { wetSample[c] = 0; voices[c].preampOut = 0; }
            } else if (ab >= 1.0f && allBlocksBy) {
                allBypassIdle = true;
                for (int c = 0; c < channels; ++c) { wetSample[c] = drySample[c]; voices[c].preampOut = inputSample[c] * kVfs; }
            } else {
                if (hostBypassIdle || allBypassIdle) {
                    for (int c = 0; c < 2; ++c) voices[c].resetWetRealtime();
                    hostBypassIdle = false;
                    allBypassIdle = false;
                    idle = false;
                    quiet = 0;
                }
                if (!silent) { idle = false; quiet = 0; }
                if (idle) {
                    for (int c = 0; c < channels; ++c) { wetSample[c] = 0; voices[c].preampOut = 0; }
                } else if (zeroLat) {
                    const bool dynActive = settings.optoIn > 0.0 || settings.variIn > 0.0;
                    if (channels == 2 && link > 0.0) {
                        double tOut1x[2];
                        for (int c = 0; c < 2; ++c) {
                            const double p1 = voices[c].stage1x(inputSample[c]);
                            tOut1x[c] = voices[c].tail1x(p1, true);
                        }
                        if (dynActive) {
                            const double left = voices[0].dynamics1x.localCommand(settings);
                            const double right = voices[1].dynamics1x.localCommand(settings);
                            const double shared = std::min(left, right);
                            voices[0].dynamics1x.applyCt(left + link * (shared - left));
                            voices[1].dynamics1x.applyCt(right + link * (shared - right));
                        }
                        for (int c = 0; c < 2; ++c) wetSample[c] = voices[c].drive1x(tOut1x[c]);
                    } else {
                        for (int c = 0; c < channels; ++c) {
                            const double p1 = voices[c].stage1x(inputSample[c]);
                            wetSample[c] = voices[c].drive1x(voices[c].tail1x(p1, false));
                        }
                    }
                } else if (channels == 2 && link > 0) {
                    float inner[2][4];
                    double y[2][4];
                    for (int c = 0; c < 2; ++c) voices[c].upsamplePreamp2x(inputSample[c], inner[c], livePre1x);
                    const bool dynActive = settings.optoIn > 0.0 || settings.variIn > 0.0;
                    for (int j = 0; j < (voices[0].use4 ? 4 : 2); ++j) {
                        y[0][j] = voices[0].tail(inner[0][j], true);
                        y[1][j] = voices[1].tail(inner[1][j], true);
                        if (dynActive) {
                            const double left = voices[0].dynamics.localCommand(settings);
                            const double right = voices[1].dynamics.localCommand(settings);
                            const double shared = std::min(left, right);
                            voices[0].dynamics.applyCt(left + link * (shared - left));
                            voices[1].dynamics.applyCt(right + link * (shared - right));
                        }
                    }
                    for (int c = 0; c < 2; ++c) wetSample[c] = voices[c].back(y[c]);
                } else {
                    for (int c = 0; c < channels; ++c) wetSample[c] = voices[c].render(inputSample[c], livePre1x);
                }
                if (ab > 0.0f) {
                    for (int c = 0; c < channels; ++c) wetSample[c] = wetSample[c] + ab * (drySample[c] - wetSample[c]);
                }
                if (!idle && silent) {
                    bool low = true;
                    for (int c = 0; c < channels; ++c) low = low && std::abs(wetSample[c]) < kIdleLevel;
                    quiet = low ? quiet + 1 : 0;
                    if (quiet >= idleHold && (quiet & 63) == 0) {
                        bool released = true;
                        for (int c = 0; c < channels; ++c) {
                            const double gr = zeroLat ? voices[c].dynamics1x.meterDb() : voices[c].dynamics.meterDb();
                            released = released && gr < kIdleGrDb;
                        }
                        idle = released;
                    }
                }
            }
            for (int c = 0; c < channels; ++c) {
                const auto& v = voices[c];
                const float dryS = drySample[c];
                const float wetPol = wetSample[c] * out * polSign;
                const float mixed = dryS + mixW * (wetPol - dryS);
                data[c][i] = bp >= 1.0f ? dryS : mixed + bp * (dryS - mixed);
                preampVu[c].push(v.preampOut);
                outputVu[c].push(data[c][i] * kVfs);
            }
        }
        for (int c = 0; c < channels; ++c) {
            meters.preampVu = std::max(meters.preampVu, preampVu[c].db());
            meters.outputVu = std::max(meters.outputVu, outputVu[c].db());
            if (!bypassOn) {
                const double gr = zeroLat ? voices[c].dynamics1x.meterDb() : voices[c].dynamics.meterDb();
                meters.compressGr = std::max(meters.compressGr, static_cast<float>(gr));
            }
        }
        return meters;
    }
};
}
