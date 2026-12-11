// G2 side-chain filter = ColourStrip det.py analog response (B1 style): |digital - analog| <= 0.05 dB, 20 Hz .. 16 kHz,
// at the comp inner rates (176.4 / 192 kHz; 384 kHz = 2x of 192 kHz host).
#include "sc/ScFilter.h"
#include <complex>
#include <cstdio>
int main() {
    using C = std::complex<double>;
    double A, B, n[3], d[3];
    vsx::hpAnalog(A, B); vsx::bellAnalog(n, d);
    double worst = 0, wf = 0, wr = 0;
    for (double fs : {176400.0, 192000.0, 384000.0}) {
        vsx::DetBiq h, b; h.setHp(A, B, fs); b.setBell(n, d, fs);
        for (double f = 20; f <= 16000; f *= 1.01) {
            const C s(0, 2 * M_PI * f), z = std::exp(C(0, -2 * M_PI * f / fs));
            const C ha = s * s / (s * s + A * s + B), ba = (n[0] + n[1] * s + n[2] * s * s) / (d[0] + d[1] * s + d[2] * s * s);
            const C hd = (h.b0 + h.b1 * z + h.b2 * z * z) / (1. + h.a1 * z + h.a2 * z * z);
            const C bd = (b.b0 + b.b1 * z + b.b2 * z * z) / (1. + b.a1 * z + b.a2 * z * z);
            for (double e : {20 * std::log10(std::abs(hd) / std::abs(ha)), 20 * std::log10(std::abs(bd) / std::abs(ba))})
                if (std::abs(e) > worst) { worst = std::abs(e); wf = f; wr = fs; }
        }
    }
    const double f0 = std::sqrt(B) / (2 * M_PI), q = std::sqrt(B) / A;
    double pk = 0, pf = 0;
    for (double f = 1000; f <= 20000; f *= 1.0005) {
        const C s(0, 2 * M_PI * f); const double m = std::abs((n[0] + n[1] * s + n[2] * s * s) / (d[0] + d[1] * s + d[2] * s * s));
        if (m > pk) { pk = m; pf = f; }
    }
    std::printf("G2 HPF f0 %.1f Hz Q %.3f; bell peak %+.2f dB at %.0f Hz; worst digital error %.4f dB at %.0f Hz fs %.0f\n",
                f0, q, 20 * std::log10(pk), pf, worst, wf, wr);
    if (worst > 0.05) { std::printf("FAIL sc_check\n"); return 1; }
    std::printf("PASS sc_check\n");
    return 0;
}
