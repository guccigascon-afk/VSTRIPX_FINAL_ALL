// GENERATED from reports/trim_R2_MIC10_1k.csv (sha256 2a9e7c8d) | gmk 0.16.1 dk (-20 dBu, 1 kHz) | netlist MP573_R2.net sha256 42b27d1c | MIC10, rs 150, load 24k | trim law of P1 (P1A + P1B one shaft)
// trim law of the P1 shaft measured on the DK model; knob dB -> P1 fraction by interpolation. do not edit.
#pragma once
namespace mp573trim {
constexpr int n = 41;
constexpr double x[n]  = {0.0000, 0.0250, 0.0500, 0.0750, 0.1000, 0.1250, 0.1500, 0.1750, 0.2000, 0.2250, 0.2500, 0.2750, 0.3000, 0.3250, 0.3500, 0.3750, 0.4000, 0.4250, 0.4500, 0.4750, 0.5000, 0.5250, 0.5500, 0.5750, 0.6000, 0.6250, 0.6500, 0.6750, 0.7000, 0.7250, 0.7500, 0.7750, 0.8000, 0.8250, 0.8500, 0.8750, 0.9000, 0.9250, 0.9500, 0.9750, 1.0000};
constexpr double db[n] = {-10.0909, -9.3777, -8.7075, -8.0741, -7.4726, -6.8988, -6.3492, -5.8206, -5.3106, -4.8168, -4.3373, -3.8702, -3.4140, -2.9672, -2.5285, -2.0966, -1.6703, -1.2486, -0.8303, -0.4145, +0.0000, +0.4141, +0.8288, +1.2453, +1.6645, +2.0877, +2.5160, +2.9509, +3.3936, +3.8457, +4.3089, +4.7853, +5.2769, +5.7862, +6.3163, +6.8705, +7.4528, +8.0682, +8.7226, +9.4234, +10.1801};
inline double fractionForDb(double d) {
    if (d <= db[0]) return x[0];
    if (d >= db[n - 1]) return x[n - 1];
    for (int i = 1; i < n; ++i) if (d <= db[i]) { double t = (d - db[i - 1]) / (db[i] - db[i - 1]); return x[i - 1] + t * (x[i] - x[i - 1]); }
    return x[n - 1];
}
}
