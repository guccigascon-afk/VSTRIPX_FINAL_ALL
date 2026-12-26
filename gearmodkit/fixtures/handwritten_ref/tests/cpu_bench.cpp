// Minimal CPU benchmark matching F5/F6 output format regexes.
#include "DspCore.h"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <memory>
#include <random>
#include <vector>

int main() {
    const int fs = 48000;
    const size_t n = size_t(fs);
    std::vector<float> l(n), r(n);
    std::mt19937 rng(3);
    std::uniform_real_distribution<float> u(-0.25f, 0.25f);
    for (size_t i = 0; i < n; ++i) { l[i] = u(rng); r[i] = u(rng); }
    auto e = std::make_unique<vdl::Engine>();
    e->prepare(fs);
    vdl::Targets t;
    double best = 1e30;
    for (int run = 0; run < 3; ++run) {
        const auto t0 = std::chrono::steady_clock::now();
        for (size_t i = 0; i < n; i += 512) {
            float* ch[] = {l.data() + i, r.data() + i};
            e->process(ch, 2, int(std::min<size_t>(512, n - i)), t);
        }
        best = std::min(best, std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());
    }
    const double ns = best / double(n) * 1e9;
    std::printf("CPU stereo 48 kHz: %8.1f ns/stereo_spl | %.4f s/s | %5.2f%% CPU\n", ns, best, best * 100.0);
    return 0;
}
