// Standalone synthetic reference DSP matching REF.net (R1 + R5 + P1 divider + D1 1N4148 clamp + RL).
#pragma once
#include "ModelData.h"
#include <algorithm>
#include <cmath>

namespace vdl {
inline constexpr int kLatencySamples = 0;
inline constexpr int kModes = 2;

struct Targets {
    float driveDb = 0.0f;
    float outputDb = 0.0f;
    int mode = 1;
    bool bypass = false;
    bool measurement = false;
};

namespace ref {
inline constexpr float kDriveMinDb = -24.0f;
inline constexpr float kDriveMaxDb = 12.0f;
inline constexpr double kP1Default = 0.6;
inline constexpr double kIs = 2.52e-9;
inline constexpr double kN = 1.752;
inline constexpr double kRs = 0.568;
inline constexpr double kVt = 0.025852;

inline double drivePositionFromDb(double db) noexcept {
    const double d = std::clamp(db, double(kDriveMinDb), double(kDriveMaxDb));
    return std::clamp(kP1Default * std::pow(10.0, d / 20.0), 0.0, 1.0);
}
}  // namespace ref

class Engine {
public:
    void prepare(double /*sr*/) noexcept {}
    void process(float* const* ch, int numCh, int numSamples, const Targets& t) noexcept {
        if (t.bypass) return;
        const double p1 = ref::drivePositionFromDb(t.driveDb);
        const double rSrc = net::R1 + net::R5 + (1.0 - p1) * net::P1;
        const double rBot = p1 * net::P1;
        const double gLin = (1.0 / rSrc) + ((rBot > 0.0) ? (1.0 / rBot) : 0.0) + (1.0 / net::RL);
        const double nVt = ref::kN * ref::kVt;
        const double outGain = std::pow(10.0, std::clamp(double(t.outputDb), -48.0, 24.0) / 20.0);
        for (int c = 0; c < numCh; ++c) {
            float* s = ch[c];
            for (int i = 0; i < numSamples; ++i) {
                if (p1 <= 0.0) { s[i] = 0.0f; continue; }
                const double vin = double(s[i]);
                double v = vin / (rSrc * gLin);
                for (int it = 0; it < 12; ++it) {
                    const double ex = std::exp(std::clamp(v / nVt, -80.0, 40.0));
                    const double id = ref::kIs * (ex - 1.0);
                    const double gd = (ref::kIs / nVt) * ex;
                    const double f = gLin * v - vin / rSrc + id;
                    const double df = gLin + gd;
                    const double dv = f / df;
                    v -= dv;
                    if (std::abs(dv) < 1e-12) break;
                }
                s[i] = float(v * outGain);
            }
        }
    }
};
}  // namespace vdl
