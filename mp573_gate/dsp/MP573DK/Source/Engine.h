// MP573 DK engine: DSP generated from netlist/MP573_R2.net by `gmk dk emit` (mp573_dk.h = circuit + target-fit, mp573_circuit_dk.h = circuit only).
// Hand-written here: routing only (configuration switch, target-fit toggle, trim law, oversampling, level calibration). No component values.
#pragma once
#include <juce_dsp/juce_dsp.h>
#include <array>
#include <memory>
#include <vector>
#include "mp573_dk.h"
#include "mp573_circuit_dk.h"
#include "mp573_trim.h"

class MP573Engine {
public:
    // 0 dBFS (full-scale sine) = +22 dBu RMS at input and output (DECISIONS_MP573: StripEngine 0 dBFS = +22 dBu)
    static double voltsPerUnit() { return 0.7746 * std::pow(10.0, 22.0 / 20.0) * std::sqrt(2.0); }
    static constexpr int kGains = 6;                                 // 10..60 dB
    static constexpr int kFadeMs = 20;                               // configuration crossfade (relay / rotary switch / target-fit)
    static constexpr int kPotEvery = 32;                            // internal samples between pot matrix rebuilds

    void prepare(double hostRate, int maxBlock, int numChannels) {
        hostFs = hostRate;
        const int factorLog2 = hostRate < 88200.0 ? 1 : 0;   // internal >= 88.2 kHz (alias gate 15 kHz +20 dBu)
        os.reset();
        if (factorLog2 > 0) {
            os = std::make_unique<juce::dsp::Oversampling<float>>((size_t) numChannels, (size_t) factorLog2,
                    juce::dsp::Oversampling<float>::filterHalfBandFIREquiripple, true, false);
            os->initProcessing((size_t) maxBlock);
        }
        internalFs = hostRate * (1 << factorLog2);
        const double x = mp573trim::fractionForDb(trimDb);
        const int totalConfigs = mp573_circuit::nConfigs + mp573::nConfigs;
        chans.assign((size_t) numChannels, {});
        for (auto& ch : chans) {
            ch.models.resize((size_t) totalConfigs);
            for (int c = 0; c < mp573_circuit::nConfigs; ++c)
                ch.models[(size_t) c].prepare(*mp573_circuit::configs[c], internalFs, &x);
            for (int c = 0; c < mp573::nConfigs; ++c)
                ch.models[(size_t) (mp573_circuit::nConfigs + c)].prepare(*mp573::configs[c], internalFs, &x);
        }
        cur = target = configIndex(); xApplied = x; potCountdown = 0; fadePos = 0;
        fadeLen = std::max(1, (int) std::lround(internalFs * kFadeMs / 1000.0));
    }

    int latencySamples() const { return os ? (int) std::lround(os->getLatencyInSamples()) : 0; }
    void reset() { if (os) os->reset(); for (auto& ch : chans) for (auto& m : ch.models) m.resetToDC(); fadePos = 0; target = cur; }

    void setParams(int lineMode, int gainIndex, float trim, bool fitOn = true) {
        mode = lineMode; gain = gainIndex; trimDb = trim; targetFit = fitOn;
    }

    void process(juce::dsp::AudioBlock<float>& block) {
        const int want = configIndex();
        if (want != target && fadePos == 0) startSwitch(want);
        auto up = os ? os->processSamplesUp(block) : block;
        const int n = (int) up.getNumSamples();
        const double V = voltsPerUnit(), invV = 1.0 / V;
        const double xWant = mp573trim::fractionForDb(trimDb);
        for (int i = 0; i < n; ++i) {
            if (--potCountdown <= 0) { potCountdown = kPotEvery; stepPot(xWant); }
            for (size_t c = 0; c < chans.size(); ++c) {
                auto& ch = chans[c];
                float* d = up.getChannelPointer(c);
                const double u = d[i] * V;
                double y = ch.models[(size_t) cur].process(u);
                if (fadePos > 0) {
                    const double a = 1.0 - double(fadePos) / fadeLen;      // 0 -> 1 across the fade
                    const double y2 = ch.models[(size_t) target].process(u);
                    y = (1.0 - a) * y + a * y2;
                }
                d[i] = (float) (y * invV);
            }
            if (fadePos > 0 && --fadePos == 0) cur = target;
        }
        if (os) os->processSamplesDown(block);
    }

    long newtonFailures() const { long f = 0; for (auto& ch : chans) for (auto& m : ch.models) f += m.fails; return f; }

private:
    struct Chan { std::vector<gmkdk::Model> models; };
    std::vector<Chan> chans;
    std::unique_ptr<juce::dsp::Oversampling<float>> os;
    double hostFs = 48000, internalFs = 96000;
    int mode = 1, gain = 2, cur = 0, target = 0, fadePos = 0, fadeLen = 1, potCountdown = 0;
    float trimDb = 0.0f;
    bool targetFit = true;
    double xApplied = 0.5;

    int configIndex() const {
        const int i = (mode ? kGains : 0) + juce::jlimit(0, kGains - 1, gain);
        // mp573_dk.h may hold fewer fit configs than the 12 circuit ones; without this guard the index ran past `models` (crash).
        return targetFit && i < mp573::nConfigs ? mp573_circuit::nConfigs + i : i;
    }

    void startSwitch(int want) {
        target = want;
        for (auto& ch : chans) { auto& m = ch.models[(size_t) target]; m.setPots(&xApplied); m.resetToDC(); }
        fadePos = fadeLen;
    }

    void stepPot(double xWant) {                                    // glide 0.01 of the shaft per 256-sample step (~267 ms full travel at 96 kHz)
        if (std::abs(xWant - xApplied) < 1e-4) return;
        xApplied += juce::jlimit(-0.00125, 0.00125, xWant - xApplied);
        for (auto& ch : chans) {
            ch.models[(size_t) cur].setPots(&xApplied);
            if (fadePos > 0) ch.models[(size_t) target].setPots(&xApplied);
        }
    }
};
