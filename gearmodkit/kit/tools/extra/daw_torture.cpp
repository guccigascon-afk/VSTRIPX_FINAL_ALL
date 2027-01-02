// daw_torture.cpp — a hostile host against the Engine of a finished product (dk bridge). Built and run by daw_torture.py; no JUCE.
// Usage: daw_torture <seed>. One "name value" pair per line; the same seed gives the same session. It judges nothing: the limits are in daw_torture.py.
#include "DspCore.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <random>
#include <vector>
using namespace vdl_comp;
using V = std::vector<float>;
using E = std::unique_ptr<Engine>;

static constexpr double kRates[]{44100, 48000, 88200, 96000, 176400, 192000};
static constexpr int kCuts[]{1, 3, 7, 13, 513};

static int modeParam() { for (int i = 0; i < kParamCount; ++i) if (!std::strcmp(kId[i], "config")) return i; return -1; }
static bool isKnob(int i) { return !std::strncmp(kId[i], "pot_", 4); }
static E make(double sr) { E e(new Engine); e->prepare(sr); return e; }
static void block(Engine& e, V& l, V& r, size_t at, int n, const float* p) { float* c[2]{&l[at], &r[at]}; e.process(c, 2, n, p, false); }
static void run(Engine& e, V& l, V& r, const float* p, const int* cut, int cuts) {
    int k = 0;
    for (size_t i = 0; i < l.size();) { const int n = int(std::min(l.size() - i, size_t(cut[k++ % cuts]))); block(e, l, r, i, n, p); i += size_t(n); }
}
static double diff(const V& a, const V& b) { double m = 0; for (size_t i = 0; i < a.size(); ++i) { const double d = std::fabs(double(a[i]) - b[i]); if (!(d <= m)) m = d; } return m; }
static void music(V& l, V& r, double sr, double a) {
    for (size_t i = 0; i < l.size(); ++i) { const double t = double(i) / sr; l[i] = float(a * (std::sin(6.2831853 * 997 * t) + 0.5 * std::sin(6.2831853 * 83 * t))); r[i] = float(a * std::sin(6.2831853 * 3001 * t)); }
}
static void play(Engine& e, double sr, V& l, V& r, const float* p) { const int c[]{512}; l.assign(4096, 0); r = l; music(l, r, sr, 0.3); run(e, l, r, p, c, 1); }
static long gaveUp(Engine& e) { long n = 0; for (auto& ch : e.block.runtime.model.dk_) for (auto& m : ch) n += m.fails; return n; }
struct Rest { double l = 0, r = 0; };
// where a new engine stands at these controls with silence at its input (an output without a capacitor may hold a DC)
static Rest restOf(double sr, const float* p) { E e = make(sr); const int c[]{512}; V l(2048, 0), r(2048, 0); run(*e, l, r, p, c, 1); return {double(l.back()), double(r.back())}; }
static double away(const V& v, double lo, double hi) { double m = 0; for (float x : v) { const double d = std::max(double(x) - hi, lo - double(x)); if (!(d <= m)) m = d; } return m; }
// silence until a block stays within `floor` of the rest, at most `seconds`; -> how far the last block was from it
static double settle(Engine& e, double sr, const float* p, double seconds, double floor, double minSeconds = 0) {
    const Rest q = restOf(sr, p); const int c[]{64}; double far = 0;
    const long minBlocks = minSeconds > 0 ? long(std::ceil(minSeconds * sr / 2048.0)) : 0;
    for (long i = 0, n = long(seconds * sr / 2048) + 1; i < n; ++i) { V l(2048, 0), r(2048, 0); run(e, l, r, p, c, 1); far = std::max(away(l, q.l, q.l), away(r, q.r, q.r)); if (i + 1 >= minBlocks && far <= floor) break; }
    return far;
}

int main(int argc, char** argv) {
    const unsigned seed = argc > 1 ? unsigned(std::atoi(argv[1])) : 0; std::mt19937 g(seed);
    auto U = [&](double lo, double hi) { return std::uniform_real_distribution<double>(lo, hi)(g); };
    const int mode = modeParam(), one[]{512}; float P0[kParamCount];
    for (int i = 0; i < kParamCount; ++i) P0[i] = kDefault[i];
    { // 1. the host cuts the same stream in other blocks
        const double sr = kRates[seed % 6]; V x(6000), y(6000); music(x, y, sr, 1.0); V p = x, q = y; E a = make(sr), b = make(sr);
        run(*a, x, y, P0, one, 1); run(*b, p, q, P0, kCuts, 5); std::printf("cut %g\n", std::max(diff(x, p), diff(y, q)));
    }
    const double home = kRates[g() % 6]; E e = make(home), fresh = make(home); V l, r, l1, r1; play(*fresh, home, l1, r1, P0);
    { // 2. automation of every control, rate changes, +30 dBu pulses, DC, subnormals, NaN, Inf
        double top = 0, sr = home; bool finite = true; const double loud = 24.4949 * std::sqrt(2.0) / double(CompModel::kVfsIn);
        for (int step = 0; step < 24; ++step) {
            const int kind = step % 8, cut = kCuts[g() % 5]; float p[kParamCount]; std::copy(P0, P0 + kParamCount, p); l.assign(1026, 0); r.assign(1026, 0);
            if (step % 6 == 5) { sr = kRates[g() % 6]; e->prepare(sr); }
            for (size_t i = 0; i < l.size(); ++i) {
                double x = 0; const double t = double(i) / sr;
                switch (kind) { case 0: x = 0.5 * std::sin(6.2831853 * 15000 * t); break; case 1: x = (i / 37) % 2 ? loud : -loud; break; case 2: x = i % 97 ? 0 : loud; break; case 3: x = 0.9; break; case 4: x = 1e-41 * double(i % 7); break;
                                case 5: x = i % 11 ? U(-1, 1) : std::nan(""); break; case 6: x = i % 211 ? 0.1 : (i % 2 ? INFINITY : 3e38); break; default: x = U(-1, 1); }
                l[i] = float(x); r[i] = float(kind == 6 ? x : -0.7 * x);
            }
            for (size_t i = 0; i < l.size(); i += size_t(cut)) {
                for (int k = 0; k < kParamCount; ++k) if (isKnob(k)) p[k] = float(g() % 3 ? U(kMin[k], kMax[k]) : g() % 2 ? kMax[k] : kMin[k]);
                if (mode >= 0 && g() % 4 == 0) p[mode] = float(int(U(kMin[mode], kMax[mode] + 0.999)));
                block(*e, l, r, i, int(std::min(l.size() - i, size_t(cut))), p);
            }
            for (const V* v : {&l, &r}) for (float x : *v) { finite &= std::isfinite(x); if (std::isfinite(x)) top = std::max(top, double(std::fabs(x))); }
        }
        std::printf("finite %d\ntop %g\nfails %ld\n", int(finite), top, gaveUp(*e));
    }
    // 3. stop/play: prepare() and reset() keep nothing of that
    e->prepare(home); play(*e, home, l, r, P0); std::printf("prepare %g\n", std::max(diff(l1, l), diff(r1, r)));
    e->prepare(home); run(*e, l, r, P0, one, 1); e->reset(); play(*e, home, l, r, P0); std::printf("reset %g\n", std::max(diff(l1, l), diff(r1, r)));
    { // 4. silence after a loud pulse: the circuit comes back to rest
        l.assign(1024, float(24.4949 * std::sqrt(2.0) / double(CompModel::kVfsIn))); r = l; run(*e, l, r, P0, one, 1); std::printf("rest %g\n", settle(*e, home, P0, 20, 1e-4));
    }
    double click = 0, knobs = 0;      // 5. silence in, a knob moved long ago, then another mode: silence out, and it plays at the knobs as they stand
    if (mode >= 0) {
        E m = make(48000); float p[kParamCount]; std::copy(P0, P0 + kParamCount, p); settle(*m, 48000, p, 0.1, 0);      // the first block of an instance jumps to its knobs: play before they move
        const int n = int(kMax[mode] - kMin[mode]) + 1;
        for (int k = 0; k < kParamCount; ++k) if (isKnob(k)) p[k] = float(U(kMin[k], kMax[k]));
        for (int s = 0; s < 2; ++s) {
            settle(*m, 48000, p, 20, 1e-6, 0.5); const Rest q0 = restOf(48000, p);
            p[mode] = float(int(kMin[mode]) + (int(p[mode]) - int(kMin[mode]) + 1 + int(g() % unsigned(std::max(1, n - 1)))) % n);
            const Rest q1 = restOf(48000, p); V a(9600, 0), b(9600, 0); run(*m, a, b, p, one, 1);
            click = std::max(click, std::max(away(a, std::min(q0.l, q1.l), std::max(q0.l, q1.l)), away(b, std::min(q0.r, q1.r), std::max(q0.r, q1.r))));
            E q = make(48000); settle(*m, 48000, p, 20, 1e-6); settle(*q, 48000, p, 20, 1e-6); play(*m, 48000, l, r, p); play(*q, 48000, l1, r1, p); knobs = std::max(knobs, std::max(diff(l1, l), diff(r1, r)));
        }
        for (int s = 0; s < 2 && n > 1; ++s) {      // the knobs move in this mode, then away from it and back before the fade has ended
            for (int k = 0; k < kParamCount; ++k) if (isKnob(k)) p[k] = float(U(kMin[k], kMax[k]));
            settle(*m, 48000, p, 20, 1e-6, 0.5); const Rest q0 = restOf(48000, p); const float here = p[mode];
            p[mode] = float(int(kMin[mode]) + (int(here) - int(kMin[mode]) + 1 + int(g() % unsigned(n - 1))) % n); const Rest q1 = restOf(48000, p);
            V a(144, 0), b(144, 0), c(9600, 0), d(9600, 0); run(*m, a, b, p, one, 1); p[mode] = here; run(*m, c, d, p, one, 1); a.insert(a.end(), c.begin(), c.end()); b.insert(b.end(), d.begin(), d.end());
            click = std::max(click, std::max(away(a, std::min(q0.l, q1.l), std::max(q0.l, q1.l)), away(b, std::min(q0.r, q1.r), std::max(q0.r, q1.r))));
        }
        std::printf("click %g\nknobs %g\n", click, knobs);
    }
    std::printf("fails_end %ld\nmodes %d\nend 1\n", gaveUp(*e), mode >= 0 ? int(kMax[mode] - kMin[mode]) + 1 : 1);
    return 0;
}
