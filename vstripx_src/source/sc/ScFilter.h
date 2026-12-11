// V-STRIP X side-chain filter (plan v4.1 S2, G2 block of ColourStrip 0.5.3 = canonical): HPF 90 Hz Sallen-Key 2nd order
// unity + bell Wien K = 2 (~ +6 dB at ~6 kHz). Transfer functions and discretisation copied from ColourStrip
// Research/dsp/det.py + Source/Dsp/colour_core.hpp DetBiq (HPF bilinear k = 2 fs; bell matched-Z, det.py B1), values from
// colour_strip.net G2 section VCA (C7 C8 100n, R11 12k4, R12 24k9; R13 R14 1k, R15 12k7, C9 2n2, R16 12k1, C10 2n2,
// R17 R18 10k). Detector idea = Derr-style PROXY, UNVERIFIED vs Empirical Labs (no schematic).
// Runs on the comp sense signal in Voice::sideHook, ahead of the MU524 C15 high-pass; linear, audio path untouched.
#pragma once
#include <cmath>

namespace vsx {
namespace g2 {   // colour_strip.net (G2 463fbecc, kept in G4b 8a73ebaa) section VCA
inline constexpr double C7 = 100e-9, C8 = 100e-9, R11 = 12.4e3, R12 = 24.9e3;
inline constexpr double R13 = 1e3, R14 = 1e3, R15 = 12.7e3, C9 = 2.2e-9, R16 = 12.1e3, C10 = 2.2e-9, R17 = 10e3, R18 = 10e3;
}

struct DetBiq {   // = ColourStrip colour_core.hpp DetBiq
    double b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0, z1 = 0, z2 = 0;
    static void quadZ(double a, double b, double c, double T, double& c1, double& c2) noexcept {
        const double disc = b * b - 4 * a * c;
        if (disc < 0) { const double sg = -b / (2 * a), w = std::sqrt(-disc) / (2 * a); c1 = -2 * std::exp(sg * T) * std::cos(w * T); c2 = std::exp(2 * sg * T); }
        else { const double r1 = (-b + std::sqrt(disc)) / (2 * a), r2 = (-b - std::sqrt(disc)) / (2 * a); c1 = -(std::exp(r1 * T) + std::exp(r2 * T)); c2 = std::exp((r1 + r2) * T); }
    }
    void setHp(double A, double B, double fs) noexcept {   // s^2 / (s^2 + A s + B)
        const double k = 2.0 * fs, kk = k * k, D0 = B + A * k + kk;
        b0 = kk / D0; b1 = -2.0 * kk / D0; b2 = kk / D0; a1 = (2.0 * B - 2.0 * kk) / D0; a2 = (B - A * k + kk) / D0;
    }
    void setBell(const double* n, const double* d, double fs) noexcept {   // (n0 + n1 s + n2 s^2) / (d0 + d1 s + d2 s^2)
        const double T = 1.0 / fs; double z1c, z2c, p1, p2; quadZ(n[2], n[1], n[0], T, z1c, z2c); quadZ(d[2], d[1], d[0], T, p1, p2);
        const double g = (n[0] / d[0]) * (1 + p1 + p2) / (1 + z1c + z2c);
        b0 = g; b1 = g * z1c; b2 = g * z2c; a1 = p1; a2 = p2;
    }
    void clear() noexcept { z1 = z2 = 0; }
    double run(double x) noexcept { const double y = b0 * x + z1; z1 = b1 * x - a1 * y + z2; z2 = b2 * x - a2 * y; return y; }
};

// det.py hp_an / bell_an
inline void hpAnalog(double& A, double& B) noexcept {
    using namespace g2;
    A = (C7 + C8) / (C7 * C8 * R12); B = 1.0 / (C7 * C8 * R11 * R12);
}
inline void bellAnalog(double (&n)[3], double (&d)[3]) noexcept {
    using namespace g2;
    const double K = 1 + R17 / R18, a = R14 / (R13 + R14), Rth = R13 * R14 / (R13 + R14), ts = R15 * C9, tp = R16 * C10;
    n[0] = K * a; n[1] = K * a * (ts + tp); n[2] = K * a * ts * tp;
    d[0] = 1.0; d[1] = ts + tp + (1 - K) * C9 * (Rth + R16); d[2] = ts * tp + (1 - K) * C9 * Rth * tp;
}

struct ScFilter {
    DetBiq hpf, emph;
    bool hpfLive = false, emphLive = false;
    void prepare(double fs) noexcept {
        double A, B, n[3], d[3];
        hpAnalog(A, B); bellAnalog(n, d);
        hpf.setHp(A, B, fs); emph.setBell(n, d, fs);
        hpf.clear(); emph.clear();
        hpfLive = emphLive = false;
    }
    // wHpf, wEmph: faded 0..1 weights. A stage with weight 0 costs nothing and restarts from rest.
    double apply(double x, double wHpf, double wEmph) noexcept {
        if (wHpf <= 0) { if (hpfLive) { hpf.clear(); hpfLive = false; } }
        else { hpfLive = true; x += wHpf * (hpf.run(x) - x); }
        if (wEmph <= 0) { if (emphLive) { emph.clear(); emphLive = false; } }
        else { emphLive = true; x += wEmph * (emph.run(x) - x); }
        return x;
    }
};
}
