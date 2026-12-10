// GENERATED from reports/trim_R2_LINE30_1k.csv (sha256 f9573a71) | gmk 0.9.0 dk thd (-20 dBu, 1 kHz) | netlist MP573_R2.net sha256 42b27d1c | LINE30, rs 150, load 24k | trim law of P1 (P1A + P1B one shaft)
// trim law of the P1 shaft measured on the DK model; knob dB -> P1 fraction by interpolation. do not edit.
#pragma once
namespace mp573trim {
constexpr int n = 41;
constexpr double x[n]  = {0.0000, 0.0250, 0.0500, 0.0750, 0.1000, 0.1250, 0.1500, 0.1750, 0.2000, 0.2250, 0.2500, 0.2750, 0.3000, 0.3250, 0.3500, 0.3750, 0.4000, 0.4250, 0.4500, 0.4750, 0.5000, 0.5250, 0.5500, 0.5750, 0.6000, 0.6250, 0.6500, 0.6750, 0.7000, 0.7250, 0.7500, 0.7750, 0.8000, 0.8250, 0.8500, 0.8750, 0.9000, 0.9250, 0.9500, 0.9750, 1.0000};
constexpr double db[n] = {-10.1307, -9.4163, -8.7448, -8.1102, -7.5073, -6.9319, -6.3807, -5.8504, -5.3386, -4.8430, -4.3615, -3.8925, -3.4342, -2.9852, -2.5441, -2.1098, -1.6811, -1.2568, -0.8359, -0.4173, +0.0000, +0.4170, +0.8348, +1.2543, +1.6768, +2.1033, +2.5351, +2.9734, +3.4197, +3.8755, +4.3426, +4.8229, +5.3185, +5.8320, +6.3663, +6.9248, +7.5116, +8.1316, +8.7907, +9.4963, +10.2578};
inline double fractionForDb(double d) {
    if (d <= db[0]) return x[0];
    if (d >= db[n - 1]) return x[n - 1];
    for (int i = 1; i < n; ++i) if (d <= db[i]) { double t = (d - db[i - 1]) / (db[i] - db[i - 1]); return x[i - 1] + t * (x[i] - x[i - 1]); }
    return x[n - 1];
}
}
