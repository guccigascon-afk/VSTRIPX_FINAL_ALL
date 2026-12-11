// Calibration + donor anchors for the dynamics (V-STRIP X): (1) canonical MU524 cell small-signal gain at 1 kHz, no GR
// (-> DynamicsX::muRackGain); (2) TP6 -> GR law at the setup-guide points (2.0 V 3 dB, 3.6 V 6 dB, 8.0 V 20 dB).
#include <cstdio>
#include <cmath>
#include "dynamics_x/DynamicsX.h"
int main() {
    const double fs = 192000;
    vsx::MuCell c; c.prepare(fs);
    const double A = 0.1; double s = 0, q = 0; const int N = (int)fs, n0 = N / 2;
    for (int i = 0; i < N; ++i) { const double ph = 2 * M_PI * 1000 * i / fs; const double y = c.audio(A * std::sin(ph)); c.control(0);
        if (i >= n0) { s += y * std::sin(ph); q += y * std::cos(ph); } }
    const double g = 2 * std::hypot(s, q) / (N - n0) / A;
    std::printf("cell gain 1 kHz %.6f (%.3f dB) -> muRackGain %.10f\n", g, 20 * std::log10(g), 1 / g);
    for (double v : {2.0, 3.6, 8.0}) std::printf("TP6 -%.1f V -> GR %.3f dB\n", v, c.m.cv.grDb(v));
}
