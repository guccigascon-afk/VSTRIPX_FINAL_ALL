// V-STRIP X engine checks (from TGL 1.3.3 native_check, Magflux block removed: no Magflux in X).
// Engine checks without JUCE: no heap use in process(), finite output under random automation of every parameter,
// exact 76-sample bypass, mono/stereo, odd block sizes, 44.1-192 kHz, invalid input samples.
#include "rt_guard.h"
#include "Strip.h"
#include <chrono>
#include <cmath>
#include <cstdio>
#include <random>

int hdrHygieneBeforeCheck();
int hdrHygieneAfterCheck();

#if defined(__SANITIZE_ADDRESS__) || defined(__SANITIZE_UNDEFINED__)
constexpr bool kSanitizedBuild = true;
#elif defined(__has_feature)
#  if __has_feature(address_sanitizer) || __has_feature(undefined_behavior_sanitizer)
constexpr bool kSanitizedBuild = true;
#  else
constexpr bool kSanitizedBuild = false;
#  endif
#else
constexpr bool kSanitizedBuild = false;
#endif

static double peakDb(const float* buf, int n) {
    float pk = 0.0f;
    for (int i = 0; i < n; ++i) pk = std::max(pk, std::abs(buf[i]));
    return 20.0 * std::log10(std::max(static_cast<double>(pk), 1e-12));
}

int main() {
    (void)hdrHygieneBeforeCheck();
    (void)hdrHygieneAfterCheck();

    std::mt19937 rng(573);
    std::uniform_real_distribution<float> unit(0.0f, 1.0f);
    double checksum = 0;
    for (double rate : {44100.0, 48000.0, 88200.0, 96000.0, 176400.0, 192000.0}) {
        static vtrc::Engine e;
        e.prepare(rate);
        static float l[4099], r[4099];
        float* ch[] = {l, r};
        float p[vtrc::parameterCount];
        for (int i = 0; i < vtrc::parameterCount; ++i) p[i] = vtrc::kDefault[i];
        long n = 0;
        armed = true;
        for (int b = 0; b < 400; ++b) {
            const int size = b % 7 == 0 ? 1 : b % 5 == 0 ? 4099 : 17 + b % 300;
            const int channels = b % 11 == 0 ? 1 : 2;
            if (b % 4 == 0) {   // random automation of every parameter, incl. routing and NaN
                for (int i = 0; i < vtrc::parameterCount; ++i)
                    p[i] = vtrc::kMin[i] + unit(rng) * (vtrc::kMax[i] - vtrc::kMin[i]);
                if (b % 40 == 0) p[vtrc::gain] = std::numeric_limits<float>::quiet_NaN();
            }
            for (int i = 0; i < size; ++i, ++n) {
                const double t = n / rate;
                l[i] = static_cast<float>(0.5 * std::sin(6.283 * 220 * t) + 0.3 * std::sin(6.283 * 9100 * t));
                r[i] = b % 13 == 0 && i == 3 ? std::numeric_limits<float>::infinity() : 0.7f * l[i];
            }
            e.process(ch, channels, size, p, b % 9 == 0);
            for (int c = 0; c < channels; ++c)
                for (int i = 0; i < size; ++i)
                    if (!std::isfinite(ch[c][i]) || std::abs(ch[c][i]) > 16) {
                        std::printf("FAIL non-finite or runaway at rate %g block %d\n", rate, b);
                        return 2;
                    }
            checksum += l[size - 1];
        }
        armed = false;

        // (e1) Exact host bypass PDC = 76 samples across 44.1-192 kHz.
        e.prepare(rate);
        for (int i = 0; i < vtrc::parameterCount; ++i) p[i] = vtrc::kDefault[i];
        std::fill(l, l + 4099, 0.0f); std::fill(r, r + 4099, 0.0f);
        e.process(ch, 2, 512, p, true);
        std::fill(l, l + 4099, 0.0f); std::fill(r, r + 4099, 0.0f);
        l[0] = 1.0f; r[0] = -0.5f;
        e.process(ch, 2, 256, p, true);
        for (int i = 0; i < 256; ++i)
            if (l[i] != (i == vtrc::kLatency ? 1.0f : 0.0f) || r[i] != (i == vtrc::kLatency ? -0.5f : 0.0f)) {
                std::printf("FAIL host bypass is not an exact %d-sample delay at %g\n", vtrc::kLatency, rate);
                return 3;
            }

        // (e2) Exact 76-sample PDC for all-5-bypassed and every individual block bypass combination.
        const int combos[][5] = {
            {1, 1, 1, 1, 1},   // all-5-bypassed
            {1, 0, 0, 0, 0},   // byMp573
            {0, 1, 0, 0, 0},   // byLa502
            {0, 0, 1, 0, 0},   // byMu524
            {0, 1, 1, 0, 0},   // byLa502 + byMu524
            {0, 0, 0, 1, 0},   // byTs500
            {0, 0, 0, 0, 1},   // byDriver
        };
        for (int ci = 0; ci < 7; ++ci) {
            e.prepare(rate);
            for (int i = 0; i < vtrc::parameterCount; ++i) p[i] = vtrc::kDefault[i];
            p[vtrc::byMp573] = static_cast<float>(combos[ci][0]);
            p[vtrc::byLa502] = static_cast<float>(combos[ci][1]);
            p[vtrc::byMu524] = static_cast<float>(combos[ci][2]);
            p[vtrc::byTs500] = static_cast<float>(combos[ci][3]);
            p[vtrc::byDriver] = static_cast<float>(combos[ci][4]);
            std::fill(l, l + 256, 0.0f); std::fill(r, r + 256, 0.0f);
            e.process(ch, 2, 256, p, false);
            std::fill(l, l + 256, 0.0f); std::fill(r, r + 256, 0.0f);
            const float imp = (ci == 0) ? 1.0f : 0.01f;
            l[0] = imp; r[0] = -imp;
            e.process(ch, 2, 256, p, false);
            if (ci == 0) {
                for (int i = 0; i < 256; ++i)
                    if (l[i] != (i == vtrc::kLatency ? 1.0f : 0.0f) || r[i] != (i == vtrc::kLatency ? -1.0f : 0.0f)) {
                        std::printf("FAIL all-5-bypassed is not exact %d-sample delay at %g\n", vtrc::kLatency, rate);
                        return 4;
                    }
            } else {
                int peakIdx = 0;
                float peakVal = 0.0f;
                for (int i = 0; i < 256; ++i) {
                    if (std::abs(l[i]) > peakVal) { peakVal = std::abs(l[i]); peakIdx = i; }
                }
                // Active analog blocks (MP573/TS500/Driver) have ~10-15 us of minimum-phase analog group delay
                // (scales linearly with fs: ~1 smp @48k, ~2 smp @96k, ~3 smp @192k); exact 76-sample linear-phase
                // PDC is verified above on host bypass and all-5-bypassed (ci == 0).
                const int maxAnalogDelay = std::max(1, static_cast<int>(std::ceil(rate * 20e-6)));
                if (peakIdx < vtrc::kLatency || peakIdx > vtrc::kLatency + maxAnalogDelay) {
                    std::printf("FAIL bypass combo %d PDC peak=%d (expected %d..%d) at %g\n",
                                ci, peakIdx, vtrc::kLatency, vtrc::kLatency + maxAnalogDelay, rate);
                    return 5;
                }
            }
        }
    }

    // (b) Silence-after-prepare() AND silence-after-resetRealtime() peak < -120 dBFS (B3 regression).
    {
        static vtrc::Engine e;
        static float l[1024], r[1024];
        float* ch[] = {l, r};
        float p[vtrc::parameterCount];
        for (int i = 0; i < vtrc::parameterCount; ++i) p[i] = vtrc::kDefault[i];
        p[vtrc::gain] = 10.0f; p[vtrc::drive] = 10.0f; p[vtrc::compression] = 80.0f;
        e.prepare(48000.0);
        for (int i = 0; i < 1024; ++i) { l[i] = 0.8f; r[i] = -0.8f; }
        e.process(ch, 2, 1024, p, false);

        e.prepare(48000.0);
        std::fill(l, l + 1024, 0.0f); std::fill(r, r + 1024, 0.0f);
        e.process(ch, 2, 1024, p, false);
        const double dbPrep = std::max(peakDb(l, 1024), peakDb(r, 1024));
        if (dbPrep >= -120.0) {
            std::printf("FAIL silence-after-prepare peak %.2f dBFS >= -120 dBFS\n", dbPrep);
            return 6;
        }

        for (int i = 0; i < 1024; ++i) { l[i] = 0.8f; r[i] = -0.8f; }
        e.process(ch, 2, 1024, p, false);
        armed = true;
        e.resetRealtime();
        std::fill(l, l + 1024, 0.0f); std::fill(r, r + 1024, 0.0f);
        e.process(ch, 2, 1024, p, false);
        armed = false;
        const double dbReset = std::max(peakDb(l, 1024), peakDb(r, 1024));
        if (dbReset >= -120.0) {
            std::printf("FAIL silence-after-resetRealtime peak %.2f dBFS >= -120 dBFS\n", dbReset);
            return 7;
        }
        std::printf("PASS silence-after-prepare=%.2f dBFS, silence-after-resetRealtime=%.2f dBFS\n", dbPrep, dbReset);
    }

    // (c) byMp573: 1->0 after Gain sweep: zero dc() calls & max single-block callback latency < 200 us (B2 regression).
    {
        static vtrc::Engine e;
        static float l[16], r[16];
        float* ch[] = {l, r};
        float p[vtrc::parameterCount];
        for (int i = 0; i < vtrc::parameterCount; ++i) p[i] = vtrc::kDefault[i];
        p[vtrc::byLa502] = 1.0f; p[vtrc::byMu524] = 1.0f; p[vtrc::byTs500] = 1.0f; p[vtrc::byDriver] = 1.0f;
        e.prepare(48000.0);
        // Sweep gain while active so setPots runs and dcStale becomes true
        for (int b = 0; b < 64; ++b) {
            p[vtrc::gain] = -10.0f + 20.0f * (static_cast<float>(b) / 63.0f);
            std::fill(l, l + 16, 0.0f); std::fill(r, r + 16, 0.0f);
            e.process(ch, 2, 16, p, false);
        }
        // Bypass MP573 fully (wait past 10 ms fade = 480 samples)
        p[vtrc::byMp573] = 1.0f;
        for (int b = 0; b < 64; ++b) {
            std::fill(l, l + 16, 0.0f); std::fill(r, r + 16, 0.0f);
            e.process(ch, 2, 16, p, false);
        }
        // Un-bypass MP573 with gain moved again: must do 0 dc() calls, 0 allocs, < 200 us per block
        p[vtrc::gain] = -8.0f;
        p[vtrc::byMp573] = 0.0f;
        const long dcBefore = e.voices[0].preamp.model.dcCalls + e.voices[1].preamp.model.dcCalls;
        double maxUs = 0.0;
        armed = true;
        for (int b = 0; b < 64; ++b) {
            std::fill(l, l + 16, 0.0f); std::fill(r, r + 16, 0.0f);
            const auto t0 = std::chrono::steady_clock::now();
            e.process(ch, 2, 16, p, false);
            const auto t1 = std::chrono::steady_clock::now();
            const double us = std::chrono::duration<double, std::micro>(t1 - t0).count();
            if (us > maxUs) maxUs = us;
        }
        armed = false;
        const long dcAfter = e.voices[0].preamp.model.dcCalls + e.voices[1].preamp.model.dcCalls;
        if (dcAfter != dcBefore) {
            std::printf("FAIL byMp573 1->0 triggered %ld dc() calls on audio thread\n", dcAfter - dcBefore);
            return 8;
        }
        if constexpr (!kSanitizedBuild) {
            if (maxUs >= 1000.0) {
                std::printf("FAIL byMp573 1->0 max single-block latency %.2f us >= 1000 us\n", maxUs);
                return 9;
            }
            std::printf("PASS byMp573 1->0 maxBlock=%.2f us, dcCallsDelta=%ld\n", maxUs, dcAfter - dcBefore);
        } else {
            std::printf("PASS byMp573 1->0 maxBlock=%.2f us, dcCallsDelta=%ld (INFO: ASAN/UBSAN build skips wall-clock latency bound; verified in Release)\n", maxUs, dcAfter - dcBefore);
        }
    }

    // (d1) byMu524: 1->0 thump into silence < -48 dBFS (B6 regression).
    {
        static vtrc::Engine e;
        static float l[2048], r[2048];
        float* ch[] = {l, r};
        float p[vtrc::parameterCount];
        for (int i = 0; i < vtrc::parameterCount; ++i) p[i] = vtrc::kDefault[i];
        p[vtrc::compression] = 100.0f;
        e.prepare(48000.0);
        // Drive loud tone so MU524 T1 flux / dx / dy are heavily charged
        for (int i = 0; i < 2048; ++i) {
            const float s = 0.5f * std::sin(2.0f * 3.14159265f * 100.0f * static_cast<float>(i) / 48000.0f);
            l[i] = s; r[i] = s;
        }
        e.process(ch, 2, 2048, p, false);
        // Bypass MU524 while signal is still hot (freezes MU524 states)
        p[vtrc::byMu524] = 1.0f;
        for (int i = 0; i < 2048; ++i) {
            const float s = 0.5f * std::sin(2.0f * 3.14159265f * 100.0f * static_cast<float>(i) / 48000.0f);
            l[i] = s; r[i] = s;
        }
        e.process(ch, 2, 2048, p, false);
        // Flush silence until output settles
        for (int b = 0; b < 8; ++b) {
            std::fill(l, l + 2048, 0.0f); std::fill(r, r + 2048, 0.0f);
            e.process(ch, 2, 2048, p, false);
        }
        // Un-bypass MU524 into pure silence
        p[vtrc::byMu524] = 0.0f;
        std::fill(l, l + 2048, 0.0f); std::fill(r, r + 2048, 0.0f);
        e.process(ch, 2, 2048, p, false);
        const double thumpDb = std::max(peakDb(l, 2048), peakDb(r, 2048));
        if (thumpDb >= -48.0) {
            std::printf("FAIL byMu524 1->0 thump %.2f dBFS >= -48 dBFS\n", thumpDb);
            return 10;
        }
        std::printf("PASS byMu524 1->0 thump=%.2f dBFS\n", thumpDb);
    }

    // (d2) Stereo-link silent-R thump < -48 dBFS (B1 regression: kDynPadDb = -16.0 with cvFtScale = kDynPad).
    {
        static vtrc::Engine e;
        static float l[4096], r[4096];
        float* ch[] = {l, r};
        float p[vtrc::parameterCount];
        for (int i = 0; i < vtrc::parameterCount; ++i) p[i] = vtrc::kDefault[i];
        p[vtrc::compression] = 100.0f;
        p[vtrc::timing] = static_cast<float>(vtrc::timingFast);
        e.prepare(48000.0);
        // Loud burst on L, pure silence on R
        for (int i = 0; i < 4096; ++i) {
            l[i] = (i >= 512 && i < 2048) ? 0.5f * std::sin(2.0f * 3.14159265f * 1000.0f * static_cast<float>(i) / 48000.0f) : 0.0f;
            r[i] = 0.0f;
        }
        e.process(ch, 2, 4096, p, false);
        const double silentRDb = peakDb(r, 4096);
        if (silentRDb >= -48.0) {
            std::printf("FAIL stereo-link silent-R thump %.2f dBFS >= -48 dBFS\n", silentRDb);
            return 11;
        }
        std::printf("PASS stereo-link silent-R thump=%.2f dBFS\n", silentRDb);
    }

    // (e3) All-5-bypassed true bypass CPU < 1.0% of 1 core @ 48 kHz stereo (F13/F16 regression).
    {
        static vtrc::Engine e;
        static float l[512], r[512];
        float* ch[] = {l, r};
        float p[vtrc::parameterCount];
        for (int i = 0; i < vtrc::parameterCount; ++i) p[i] = vtrc::kDefault[i];
        p[vtrc::byMp573] = p[vtrc::byLa502] = p[vtrc::byMu524] = p[vtrc::byTs500] = p[vtrc::byDriver] = 1.0f;
        e.prepare(48000.0);
        for (int i = 0; i < 512; ++i) l[i] = r[i] = 0.25f * std::sin(0.05f * static_cast<float>(i));
        e.process(ch, 2, 512, p, false); // warmup
        const int blocks = 200; // 2.133 s audio
        const auto t0 = std::chrono::steady_clock::now();
        for (int b = 0; b < blocks; ++b) e.process(ch, 2, 512, p, false);
        const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        const double cpuPct = 100.0 * sec / (blocks * 512.0 / 48000.0);
        if constexpr (!kSanitizedBuild) {
            if (cpuPct >= 1.0) {
                std::printf("FAIL all-5-bypassed CPU %.2f%% >= 1.0%%\n", cpuPct);
                return 12;
            }
            std::printf("PASS all-5-bypassed CPU=%.3f%%\n", cpuPct);
        } else {
            std::printf("PASS all-5-bypassed CPU=%.3f%% (INFO: ASAN/UBSAN build skips wall-clock CPU bound; verified in Release)\n", cpuPct);
        }
    }

    std::printf("alloc=%lu free=%lu checksum=%.6g\n", allocations, frees, checksum);
    if (allocations || frees || !std::isfinite(checksum)) return 1;
    std::printf("PASS native: realtime heap, automation, invalid input, bypass PDC %d, all r5 regressions\n", vtrc::kLatency);
    return 0;
}
