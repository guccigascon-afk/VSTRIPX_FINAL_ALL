// CPU table for TS500 (0.14.1): stereo 5 s noise -12 dBFS, block 512, min of 3 runs, mode 1 / speed 1 / eq 0, as product_test.cpp item 12.
// Build: g++ -O2 -std=c++17 -Isource tests/cpu_bench.cpp -o cpu_bench && ./cpu_bench   (header lines of cpu_TS500_0_1_6.txt: `gmk.py dsp-stamp`)
#include "../source/DspCore.h"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <memory>
#include <random>
#include <vector>
int main() {
    for (int fs : {48000, 96000, 192000}) {
        double best = 1e30;
        for (int run = 0; run < 3; ++run) {
            auto e = std::make_unique<vdl::Engine>(); e->prepare(fs);
            const size_t n = size_t(fs) * 5;
            std::vector<float> l(n), r(n); std::mt19937 rng(3); std::uniform_real_distribution<float> u(-0.25f, 0.25f);
            for (size_t i = 0; i < n; ++i) { l[i] = u(rng); r[i] = u(rng); }
            vdl::Targets t; t.mode = 1; t.speed = 1; t.eq = 0;
            const auto t0 = std::chrono::steady_clock::now();
            for (size_t i = 0; i < n; i += 512) { float* ch[] = {l.data() + i, r.data() + i}; e->process(ch, 2, int(std::min<size_t>(512, n - i)), t); }
            best = std::min(best, std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());
        }
        const double ns = best / (5.0 * fs) * 1e9;
        std::printf("CPU stereo %d kHz: %8.1f ns/stereo_spl | %.4f s/s | %5.2f%% CPU\n", fs / 1000, ns, best / 5.0, best / 5.0 * 100.0);
    }
}
