// CPU of the MP573 DK core (no JUCE): one channel, MIC10 target-fit config, 1 kHz sine at 0 dBu, run at the internal rate the product uses for a 48 kHz host (96 kHz).
// Prints `rate <host>: <pct>% @ 48k` = thread CPU time / audio time, minimum of 5 runs. Excludes the JUCE half-band oversampler (needs JUCE, so it cannot be re-run by `gmk freeze`).
// Re-run: g++ -O3 -DNDEBUG -std=c++17 -Idsp/source dsp/bench/cpu_bench.cpp -o /tmp/mp573_cpu_bench && /tmp/mp573_cpu_bench
#include "mp573_dk.h"
#include "mp573_trim.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <ctime>
static double cpuSec() { timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return t.tv_sec + 1e-9 * t.tv_nsec; }
int main() {
    const double host = 48000.0, fs = host * 2.0, seconds = 10.0; const int n = (int) (fs * seconds);
    const double amp = 0.7746 * std::sqrt(2.0);                       // 0 dBu peak in volts
    double x = 0.5, best = 1e9, sink = 0.0;
    for (int run = 0; run < 5; ++run) {
        gmkdk::Model m; m.prepare(*mp573::configs[0], fs, &x); m.resetToDC();
        const double t0 = cpuSec();
        for (int i = 0; i < n; ++i) sink += m.process(amp * std::sin(6.283185307179586 * 1000.0 * i / fs));
        best = std::min(best, (cpuSec() - t0) / seconds);
    }
    std::printf("rate %.0f: %.2f%% @ 48k\n", host, 100.0 * best);
    return sink == 12345.678 ? 1 : 0;
}
