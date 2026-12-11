// V-STRIP X engine (plan v4.1 LOCK, fork of TGL Levels 1.3.3):
//   MP573 LINE30 (trim) -> LA502 opto -> MU524 vari-mu [side-chain filter] -> TS500 (POST) -> OUTPUT driver.
// Kept unchanged from TGL 1.3.3: Transport, dynamics/ (VTRC-FUSE-R3 33e0be39), io/OutputDriver (VTRC-IO-R1 d53e851e),
// rates (chain at 4x, or 2x when rate >= 88.2k; preamp slot at 2x), PDC 76.
// Replaced: preamp MP566 -> MP573 DK (MP573_R2 42b27d1c); EQ and side-chain EQ -> sc/ScFilter.h; the TGL Magflux slot
// (TS500 FX-B6 shaper, IN/POST) -> ts500/ = VDLTS500 0.1.6 RawBlock (netlist TS500 golden r2 1331c01e) frozen at
// 15 ips / Sat ~ (Mid) / Bias-EQ ~ / OUTPUT P2 0 dB, POST (after the comp feedback tap), one control: DRIVE.
// Its 2-sample 4x latency (ADAA2 + Fir3) takes the place of the Magflux 2-sample delay: PDC unchanged.
// Removed: every switch the LOCK fixes (Params.h kFixed*) and the meter selector.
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
inline constexpr int kLatency = vdl::kLatencySamples;                                  // 76 host samples
inline constexpr double kTwoXFrom = 88200.0;
inline constexpr double kOptoLineUp = 1.0525676060825209;   // TGL 1.3.3: 10^(0.445/20), LA502 insertion loss
// MP573 LINE30 line-up to 0 VU at -18 dBFS, trim 0 (CALIBRATION, not from the netlist; the MP573 audit load is 24k,
// the strip load is not modelled). Measured 1 kHz -18 dBFS by verify_x.py cal (Nexperia BC550C S017 + Woods VTB1148 DCR S015); guarded by that gate.
inline constexpr double kMp573LineUp = 1.0631;   // +0.532 dB (PREAMP VU 0.00 at 1.0)
// Line-up after the TS500 (outside the comp loop): frozen 15"/Mid/EQ~ at DRIVE centre loses 1.20 dB at 1 kHz -18 dBFS by
// itself (VDLTS500 0.1.6 standalone, kReferenceGainDb = 0) and the strip 1.844 dB in total -> unity default. CALIBRATION,
// measured by verify_x.py cal (48 kHz), not from a netlist.
inline constexpr double kTapeLineUp = 1.2363;   // +1.844 dB
// r4/r5 staging (DECISIONS_X S5 + r5 fix): -16 dB pad keeps LA502/MU524 inside MU524's NAT-verified <= +10 dBu window
// (eliminating +23..+28 dB overload H3), while dynamics.vari.cvFtScale = kDynPad keeps post-makeup MU524 CV feedthrough
// at canonical 1x hardware level (avoiding +16 dB amplification of stereo-link silent-R thump).
inline constexpr double kDynPadDb = -16.0;
inline const double kDynPad = std::pow(10.0, kDynPadDb / 20.0), kDynMakeup = 1.0 / kDynPad;
inline constexpr float kRouteFadeMs = 10.0f;
inline constexpr float kTapeDriveSmoothMs = 30.0f;   // = VDLTS500 0.1.6 kDriveSmoothMs (Transport.h)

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
    vsx::ScFilter sc;
    OutputDriver outputDriver;
    Dynamics dynamics;
    vdl::RawBlock tape;
    std::array<float, 128> dry{};
    static_assert(kLatency < 128);
    double preampOut = 0, trimX = 0.5, wHpf = 0, wEmph = 0;
    double wPre = 0, wTape = 0, wDrv = 0;   // r4/r5 bypass weights 0..1 (1 = block bypassed), faded by Engine
    bool preIdle = false;                  // MP573 not running (fully bypassed): states frozen, reset to DC on re-entry
    bool tapeIdle = false;                 // TS500 not running (fully bypassed): states reset cleanly on re-entry
    double tapeD1 = 0, tapeD2 = 0;         // bypass path of TS500 (4x path): same 2-sample (4x) latency as the block
    std::array<double, 16> tape2xDelay{};  // bypass path of TS500 (2x path, >= 88.2k): exact 14-sample (2x) = 7 host samples
    int tape2xPos = 0;
    vsx::DynTargets settings;
    double outputGain = 1, inverseOutputGain = 1;
    double compOut = 0;
    float tapeDrive = 1;
    bool driverLive = false;
    int dryPos = 0;
    bool use4 = true;

    // TS500 frozen (LOCK): SW1 Mid, head bump 15" (bumpVariant(15", EQ~) = 2), low-pass none (lpVariant = 0).
    static constexpr float kMw[vdl::kModes] = {0, 1, 0}, kBw[4] = {0, 0, 1, 0}, kLw[3] = {1, 0, 0};
    // Comp side-chain: donor sense (TGL 1.3.3 compTap POST, unchanged), then the side-chain filter.
    static double sideHook(void* user, double sense) noexcept {
        auto* v = static_cast<Voice*>(user);
        return v->sc.apply(sense * kDynMakeup, v->wHpf, v->wEmph);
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
        t.fir = {};
    }

    void prepare(double rate, const vdl::ts500::ClampBank& bank, double trimDb) {   // off the audio thread
        upA.reset(); upB.reset(); downB.reset(); downA.reset();
        use4 = rate < kTwoXFrom;
        const double inner = rate * (use4 ? 4 : 2);
        // MP573 internal rate >= 88.2 kHz (alias gate 15 kHz +20 dBu, DECISIONS_MP573): 2x host below, 1x host from 88.2 kHz.
        preamp.prepare(use4 ? rate * 2 : rate, trimDb);
        trimX = preamp.xApplied;
        sc.prepare(inner);
        dynamics.prepare(inner, use4);
        dynamics.vari.cvFtScale = kDynPad;
        dynamics.sidechain = &sideHook;
        dynamics.sidechainUser = this;
        tape.prepare(rate * 4, bank);   // TS500 at 4x host = VDLTS500 0.1.6 (2x cap tested in r5: +28.5 dB alias FAIL @96k)
        outputDriver.prepare(rate * 2);
        driverLive = false;
        dry.fill(0);
        preampOut = compOut = 0;
        wPre = wTape = wDrv = wHpf = wEmph = 0;
        preIdle = false;
        tapeIdle = false;
        tapeD1 = tapeD2 = 0;
        tape2xDelay.fill(0);
        tape2xPos = 0;
        dryPos = 0;
    }

    // Zero-alloc reset of wet DSP states only (preserves dry delay line for click-free host un-bypass).
    void resetWetRealtime() noexcept {
        upA.reset(); upB.reset(); downB.reset(); downA.reset();
        preamp.model.resetStatesToDC();
        preamp.countdown = 0;
        sc.hpf.clear(); sc.emph.clear(); sc.hpfLive = sc.emphLive = false;
        dynamics.resetStates();
        resetTape(tape);
        outputDriver.reset();
        driverLive = false;
        preampOut = compOut = 0;
        preIdle = false;
        tapeIdle = false;
        tapeD1 = tapeD2 = 0;
        tape2xDelay.fill(0);
        tape2xPos = 0;
    }

    // Zero-alloc full voice reset (called by Engine::resetRealtime()).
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

    // preamp at 2x host; returns volts / kVfs
    double stage(double x) noexcept {
#ifdef VSX_ABLATE_PREAMP   // test build only (alias identity gate): MP573 removed
        preampOut = x * kVfs;
#else
        if (wPre >= 1.0) {
            preIdle = true;                        // fully bypassed: skip the Newton solver (CPU), keep the signal path
            preampOut = x * kVfs;
        } else {
            if (preIdle) { preamp.model.resetStatesToDC(); preIdle = false; }   // RT-safe re-entry (0 dc/LU calls)
            const double wet = kMp573LineUp * preamp.process(x * kVfs, trimX);
            preampOut = wet + wPre * (x * kVfs - wet);
        }
#endif
        return preampOut / kVfs;
    }
    // comp -> TS500 at the inner rate; returns FS before the OUTPUT driver (TS500 FS = strip FS = +22 dBu)
    double tail(double yv, bool deferCv = false) noexcept {
        const double a = yv * kVfs;
#ifdef VSX_ABLATE_DYN   // test build only (alias identity gate): LA502 + MU524 removed
        compOut = a;
#else
        if (dynamics.dynIdle && (settings.optoIn > 0.0 || settings.variIn > 0.0)) {
            sc.hpf.clear(); sc.emph.clear(); sc.hpfLive = sc.emphLive = false;
        }
        compOut = kDynMakeup * (deferCv ? dynamics.processWithoutCv(a * kDynPad, settings) : dynamics.processVolts(a * kDynPad, settings));
#endif
        const double x = compOut * (1.0 + settings.optoIn * (kOptoLineUp - 1.0)) / kVfs;
        if (use4) return tapeAt(x);
        // Host >= 88.2 kHz: comp at 2x host (TGL inner rate), TS500 at 4x host like the donor, through the B pair that
        // the 4x path uses between 2x and 4x (exact 14-sample delay at 2x = 7 host samples -> PDC = 76).
        tape2xDelay[tape2xPos] = x;
        const double dry2x = tape2xDelay[(tape2xPos - 14 + 16) & 15];
        tape2xPos = (tape2xPos + 1) & 15;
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
            tapeD1 = tapeD2 = 0;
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
#ifdef VSX_ABLATE_TAPE   // test build only (alias gate): TS500 removed, chain transport kept
        return x;
#else
        const double dry = tapeD2;                // TS500 latency = 2 samples at its rate (RawBlocks.h)
        tapeD2 = tapeD1; tapeD1 = x;
        if (wTape >= 1.0) {
            tapeIdle = true;
            return dry;
        }
        if (tapeIdle) {
            resetTape(tape);
            tapeIdle = false;
        }
        const double wet = kTapeLineUp * tape.process(static_cast<float>(x), tapeDrive, kMw, kBw, kLw);
        return wet + wTape * (dry - wet);
#endif
    }
    float drive2x(double fs) noexcept {
#ifdef VSX_ABLATE_DRIVER   // test build only (alias gate): output driver removed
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

    void upsamplePreamp2x(float input, float (&inner)[4]) noexcept {
        float a, b, pa, pb;
        if (use4) {   // host < 88.2 kHz: MP573 at 2x host, between the A halfbands
            upA.process(input, a, b);
            pa = static_cast<float>(stage(a));
            pb = static_cast<float>(stage(b));
        } else {      // host >= 88.2 kHz: MP573 at host rate (already >= 88.2 kHz), then A up to the 2x comp rate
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
        // sequenced: the driver is stateful. TGL 1.3.3 Strip.h:216 passes both calls as arguments (unspecified order;
        // GCC runs y[1] first), fixed here.
        const float d0 = drive2x(y[0]);
        const float d1 = drive2x(y[1]);
        return downA.process(d0, d1);
    }
    float render(float x) noexcept {
        float inner[4];
        double y[4];
        upsamplePreamp2x(x, inner);
        for (int j = 0; j < (use4 ? 4 : 2); ++j) y[j] = tail(inner[j]);
        return back(y);
    }
};

struct Engine {
    vdl::ts500::ClampBank tapeBank;   // built once off the audio thread (rate independent)
    bool tapeBankReady = false;
    std::array<Voice, 2> voices;
    vdl::Smooth1 sDrive, sAmount, sFast, sSlow, sOutput;
    vdl::Fade fHpf, fEmph, fStock, fBypass, fPre, fOpto, fVari, fTape, fDrv, fAllBypass;
    std::array<Vu, 2> preampVu, outputVu;
    double rate = 48000;
    float lastOutDb = 1e9f, lastTrimDb = 1e9f, lastDriveDb = 1e9f, out = 1, driveGain = 1;
    double inverseOut = 1, trimX = 0.5;
    bool first = true;
    // Idle (TGL 1.1.7 rule): after kIdleSeconds of exact digital silence, wet output below kIdleLevel and GR below
    // kIdleGrDb, the voices stop until the next non-zero input sample. MP573 states are frozen, not reset.
    static constexpr double kIdleSeconds = 1.0, kIdleLevel = 1e-7, kIdleGrDb = 0.001;
    int quiet = 0, idleHold = 48000;
    bool idle = false;
    bool hostBypassIdle = false;
    bool allBypassIdle = false;

    void prepare(double sr, float trimDb = kDefault[gain]) {
        rate = std::isfinite(sr) && sr >= 8000 && sr <= 384000 ? sr : 48000;
        if (!std::isfinite(trimDb)) trimDb = kDefault[gain];
        trimDb = std::clamp(trimDb, kMin[gain], kMax[gain]);
        if (!tapeBankReady) { tapeBank.build(); tapeBankReady = true; }
        for (auto& v : voices) v.prepare(rate, tapeBank, trimDb);
        trimX = voices[0].trimX; lastTrimDb = trimDb;
        sDrive.setTime(kTapeDriveSmoothMs, rate);
        for (auto* s : {&sAmount, &sOutput}) s->setTime(vdl::kControlSmoothMs, rate);
        sFast.setTime(5, rate);
        sSlow.setTime(5, rate);
        fHpf.setTime(kRouteFadeMs, rate);
        fStock.setTime(kRouteFadeMs, rate);
        fEmph.setTime(kRouteFadeMs, rate);
        fBypass.setTime(vdl::kBypassFadeMs, rate);
        fAllBypass.setTime(vdl::kBypassFadeMs, rate);
        for (auto* f : {&fPre, &fOpto, &fVari, &fTape, &fDrv}) f->setTime(kRouteFadeMs, rate);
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

    // Strictly real-time safe reset (0 heap allocs, 0 dc() calls), called from VsxProcessor::reset().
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
    int latencySamples() const noexcept { return kLatency; }

    static float sanitize(float x) noexcept { return std::isfinite(x) && std::abs(x) <= vdl::kInputLimit ? x : 0.0f; }

    // raw: values in parameter units (Params.h). Returns the meters at the end of this block.
    Meters process(float* const* data, int channels, int samples, const float* raw, bool bypassOn) noexcept {
        Meters meters;
        channels = std::clamp(channels, 0, 2);
        if (samples <= 0 || channels == 0) return meters;
        float p[parameterCount];
        for (int i = 0; i < parameterCount; ++i)
            p[i] = std::isfinite(raw[i]) ? std::clamp(raw[i], kMin[i], kMax[i]) : kDefault[i];
        const auto choice = [&](Param k) { return static_cast<int>(p[k] + 0.5f); };
        const int mode = choice(timing), scPos = choice(scFilter);
        const float tAmount = p[compression] * 0.01f;
        const float tFast = mode == timingFast ? 1.0f : 0.0f, tSlow = mode == timingSlow ? 1.0f : 0.0f;
        const float tHpf = (scPos == scHpf90 || scPos == scHpf90Emph6k) ? 1.0f : 0.0f, tEmph = scPos == scHpf90Emph6k ? 1.0f : 0.0f;
        const float tStock = scPos == scStock ? 1.0f : 0.0f;   // r4: Off = neither stock HPF nor ours
        const float tPre = p[byMp573] >= 0.5f ? 1.0f : 0.0f, tOpto = p[byLa502] >= 0.5f ? 1.0f : 0.0f, tVari = p[byMu524] >= 0.5f ? 1.0f : 0.0f;
        const float tTape = p[byTs500] >= 0.5f ? 1.0f : 0.0f, tDrv = p[byDriver] >= 0.5f ? 1.0f : 0.0f;
        const float tOut = p[output], tBypass = bypassOn ? 1.0f : 0.0f;
        const float tDrive = static_cast<float>(vdl::ts500::driveDbFromPosition(p[drive] * 0.1));   // P1 rotation -> dB
        if (p[gain] != lastTrimDb) { lastTrimDb = p[gain]; trimX = mp573trim::fractionForDb(p[gain]); }   // pot glides in Mp573Line
        const float tAllBy = (tPre >= 1.0f && tOpto >= 1.0f && tVari >= 1.0f && tTape >= 1.0f && tDrv >= 1.0f) ? 1.0f : 0.0f;
        if (first) {
            sAmount.snap(tAmount); sFast.snap(tFast); sSlow.snap(tSlow); sOutput.snap(tOut); sDrive.snap(tDrive);
            fHpf.pos = tHpf; fEmph.pos = tEmph; fBypass.pos = tBypass; fStock.pos = tStock;
            fPre.pos = tPre; fOpto.pos = tOpto; fVari.pos = tVari; fTape.pos = tTape; fDrv.pos = tDrv;
            fAllBypass.pos = tAllBy;
            first = false;
        }
        const double link = channels == 2 ? kFixedLink : 0.0;

        for (int i = 0; i < samples; ++i) {
            const double fw = sFast.next(tFast), sw = sSlow.next(tSlow);
            const double wPre = fPre.next(tPre), wTape = fTape.next(tTape), wDrv = fDrv.next(tDrv);
            const vsx::DynTargets settings{sAmount.next(tAmount), kFixedOpto * (1.0 - fOpto.next(tOpto)), kFixedVari * (1.0 - fVari.next(tVari)),
                                           fw, sw, std::max(0.0, 1.0 - fw - sw)};
            const double wHpf = fHpf.next(tHpf), wEmph = fEmph.next(tEmph), wStock = fStock.next(tStock);
            if (const float o = sOutput.next(tOut); o != lastOutDb) { lastOutDb = o; out = vdl::dbToGain(o); inverseOut = 1. / out; }
            const float bp = fBypass.next(tBypass);
            const bool allBlocksBy = (wPre >= 1.0 && settings.optoIn <= 0.0 && settings.variIn <= 0.0 && wTape >= 1.0 && wDrv >= 1.0);
            const float ab = fAllBypass.next(allBlocksBy ? 1.0f : 0.0f);
            if (const float dd = sDrive.next(tDrive); dd != lastDriveDb) { lastDriveDb = dd; driveGain = vdl::dbToGain(dd); }
            float inputSample[2], drySample[2], wetSample[2];
            bool silent = true;
            for (int c = 0; c < channels; ++c) {
                auto& v = voices[c];
                v.trimX = trimX; v.settings = settings; v.wHpf = wHpf; v.wEmph = wEmph;
                v.dynamics.stockWeight = wStock;   // Stock = MU524 HPF in; 90 / 90+6k / Off = HPF released (+ G2 for 90 / 90+6k)
                v.wPre = wPre; v.wTape = wTape; v.wDrv = wDrv;
                v.outputGain = out; v.inverseOutputGain = inverseOut;
                v.tapeDrive = driveGain;
                inputSample[c] = sanitize(data[c][i]);
                silent = silent && inputSample[c] == 0.0f;
                drySample[c] = v.delayDry(inputSample[c]);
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
                } else if (channels == 2 && link > 0) {
                    float inner[2][4];
                    double y[2][4];
                    for (int c = 0; c < 2; ++c) voices[c].upsamplePreamp2x(inputSample[c], inner[c]);
                    const bool dynActive = settings.optoIn > 0.0 || settings.variIn > 0.0;
                    for (int j = 0; j < (voices[0].use4 ? 4 : 2); ++j) {
                        y[0][j] = voices[0].tail(inner[0][j], true);
                        y[1][j] = voices[1].tail(inner[1][j], true);
                        if (dynActive) {
                            const double left = voices[0].dynamics.localCommand(settings);
                            const double right = voices[1].dynamics.localCommand(settings);
                            const double shared = std::min(left, right);   // low-going diode control bus (stronger command wins)
                            voices[0].dynamics.applyCt(left + link * (shared - left));
                            voices[1].dynamics.applyCt(right + link * (shared - right));
                        }
                    }
                    for (int c = 0; c < 2; ++c) wetSample[c] = voices[c].back(y[c]);
                } else {
                    for (int c = 0; c < channels; ++c) wetSample[c] = voices[c].render(inputSample[c]);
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
                        for (int c = 0; c < channels; ++c) released = released && voices[c].dynamics.meterDb() < kIdleGrDb;
                        idle = released;
                    }
                }
            }
            for (int c = 0; c < channels; ++c) {
                const auto& v = voices[c];
                const float dry = drySample[c], wet = wetSample[c] * out;
                data[c][i] = bp >= 1.0f ? dry : wet + bp * (dry - wet);
                preampVu[c].push(v.preampOut);
                outputVu[c].push(data[c][i] * kVfs);
            }
        }
        for (int c = 0; c < channels; ++c) {
            meters.preampVu = std::max(meters.preampVu, preampVu[c].db());
            meters.outputVu = std::max(meters.outputVu, outputVu[c].db());
            if (!bypassOn) meters.compressGr = std::max(meters.compressGr, static_cast<float>(voices[c].dynamics.meterDb()));
        }
        return meters;
    }
};
}
