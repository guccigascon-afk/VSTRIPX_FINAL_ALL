// V-STRIP X parameters (plan v4.1 LOCK, 2026-12-10). New plugin, new IDs: never rename or reorder.
// One knob per donor + one output knob; everything else is fixed below (minimal build).
#pragma once

namespace vtrc {
enum Param { gain, compression, timing, scFilter, drive, output, byMp573, byLa502, byMu524, byTs500, byDriver, parameterCount };   // r4: per-block bypass appended (Thang 2026-12-10)

enum Timing { timingFast, timingSlow, timingAuto };
enum ScFilter { scStock, scHpf90, scHpf90Emph6k, scOff };   // plan v4.1 S2: Stock 235 / 90 / 90+6k; r4: Off = flat (MU524 HPF released, no HPF/bell)

inline constexpr const char* kId[parameterCount] = {"gain", "compression", "timing", "scFilter", "drive", "output", "byMp573", "byLa502", "byMu524", "byTs500", "byDriver"};
inline constexpr const char* kName[parameterCount] = {"Gain", "Compress", "Auto/Fast/Slow", "Side-chain", "TS500 Drive", "Output", "Bypass MP573", "Bypass LA502", "Bypass MU524", "Bypass TS500", "Bypass Output driver"};
inline constexpr float kMin[parameterCount] = {-10, 0, 0, 0, 0, -24, 0, 0, 0, 0, 0};
inline constexpr float kMax[parameterCount] = {10, 100, 2, 3, 10, 12, 1, 1, 1, 1, 1};
// Calibrated default: -18 dBFS in -> 0 VU at PREAMP and OUTPUT -> -18 dBFS out (verify_x.py cal). TS500 Drive = P1
// rotation 0..10, centre 5 = 0 dB (VDLTS500 outNorm); no loudness compensation (kReferenceGainDb = 0), OUTPUT is the trim.
inline constexpr float kDefault[parameterCount] = {0, 0, 2, 0, 5, 0, 0, 0, 0, 0, 0};
inline constexpr float kStep[parameterCount] = {0.1f, 0.1f, 1, 1, 0.01f, 0.1f, 1, 1, 1, 1, 1};

inline constexpr const char* kTimingNames[] = {"Fast", "Slow", "Auto"};
inline constexpr const char* kScNames[] = {"Stock 235 Hz", "HPF 90 Hz", "HPF 90 Hz + 6 kHz", "Off"};

// Fixed (LOCK): MP573 LINE, SW4 30, phase 0; opto + vari tube in; stereo link on; OUTPUT driver in;
// TS500 (VDLTS500 0.1.6) 15 ips, Sat ~ (Mid), Bias/EQ ~, OUTPUT P2 0 dB, POST (after the comp feedback tap).
inline constexpr double kFixedOpto = 1, kFixedVari = 1, kFixedLink = 1;
}
