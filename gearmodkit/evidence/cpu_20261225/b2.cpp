// bench: ./b sig[idle|sine|loud] freq out|- reps ; stereo processStereo. Per-block (64 host samples) min over reps; prints mean / worst block ns per host sample, iterations
#include HDR
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#ifdef CG
#include <valgrind/callgrind.h>
#else
#define CALLGRIND_TOGGLE_COLLECT
#endif
// a fixed latency-bound multiply chain after every block: block time / chain time does not move with the clock of the core (shared VM: 20 % steps)
static double sinkC = 1.0; static double now(); static double cal() { const double t0 = now(); double x = sinkC; for (int i = 0; i < 4000; ++i) x = x * 0.999999 + 1e-6; sinkC = x; return now() - t0; }
static double now() { timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return 1e9 * t.tv_sec + t.tv_nsec; }
int main(int c, char** a) {
    const double lv = atof(a[1]), f = atof(a[2]); const int reps = atoi(a[4]), sec = c > 5 ? atoi(a[5]) : 9600;   // lv = dBFS, -999 idle
    const double fs = 48000.0 * OS, A = lv < -900 ? 0.0 : VFS * std::pow(10.0, lv / 20); const int H = sec, B = 64, nb = H / B;
    gmkdk::Model L, R; double px[8]; for (double& x : px) x = 0.5;
    L.prepare(*NS::configs[CFG], fs, px); R.prepare(*NS::configs[CFG], fs, px); L.setRtMode(true); R.setRtMode(true);
    std::vector<double> best(nb, 1e18), y; std::vector<long> it(nb); long mx = 0, fl = 0;
    for (int r = 0; r < reps; ++r) {
        L.resetToDC(); R.resetToDC(); y.clear(); y.reserve(size_t(2 * H * OS)); long n = 0;
        const long f0 = L.fails + R.fails;
        CALLGRIND_TOGGLE_COLLECT;
        for (int b = 0; b < nb; ++b) {
            const long i0 = L.iters + R.iters; const double t0 = now();
            for (int k = 0; k < B * OS; ++k, ++n) { const double p = 6.283185307179586 * f * n / fs; double yl, yr; L.processStereo(R, A * std::sin(p), 0.5 * A * std::sin(p + 1.0), yl, yr); y.push_back(yl); y.push_back(yr); }
            best[size_t(b)] = std::min(best[size_t(b)], [&] { const double d = now() - t0; return d / cal() * 32000.0 / 3.0 / B; }()); it[size_t(b)] = L.iters + R.iters - i0;
        }
        CALLGRIND_TOGGLE_COLLECT;
        fl = L.fails + R.fails - f0; mx = std::max(L.maxit, R.maxit);
    }
    double m = 0, w = 0, im = 0, iw = 0; for (int b = 0; b < nb; ++b) { m += best[size_t(b)] / nb; w = std::max(w, best[size_t(b)]); im += double(it[size_t(b)]) / nb; iw = std::max(iw, double(it[size_t(b)])); }
    std::printf("%.1f %.1f it %.4f worst %.4f maxit %ld fails %ld\n", m, w, im / (2 * B * OS), iw / (2 * B * OS), mx, fl);
    if (strcmp(a[3], "-")) { FILE* o = fopen(a[3], "wb"); fwrite(y.data(), 8, y.size(), o); fclose(o); }
}
