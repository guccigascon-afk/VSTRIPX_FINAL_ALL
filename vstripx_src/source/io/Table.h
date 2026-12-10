// Uniform cubic-Hermite table, extracted unchanged from TGL Levels 1.3.3 preamp/Mp566.h (only user left: OutputDriver).
#pragma once
#include "../preamp/Simd2.h"
#include <algorithm>
namespace mp566 {
template<int N> struct Table {
    struct Cubic { double y, b, c, d; };
    Cubic segment[N]{};
    double lo = 0, inv = 1;
    template<class F> void fill(double begin, double end, F f) noexcept {
        lo = begin;
        inv = N / (end - begin);
        double y, slope;
        f(begin, y, slope);
        for (int i = 0; i < N; ++i) {
            double next, nextSlope;
            f(begin + (i + 1) / inv, next, nextSlope);
            const double delta = next - y, b = slope / inv, endB = nextSlope / inv;
            segment[i] = {y, b, 3 * delta - 2 * b - endB, b + endB - 2 * delta};
            y = next;
            slope = nextSlope;
        }
    }
    void eval(double x, double& y, double& dy) const noexcept {
        const double t = (x - lo) * inv;
        const int index = std::clamp(static_cast<int>(t), 0, N - 1);
        const double u = t - index;
        const auto& c = segment[index];
        y = c.y + u * (c.b + u * (c.c + u * c.d));
        dy = inv * (c.b + u * (2 * c.c + 3 * u * c.d));
    }

    // Parallel Horner evaluation for two independent voltages. The gathers do not change
    // cell selection, and each lane uses the scalar arithmetic order.
    void evalPair(simd2::D2 x, simd2::D2& y, simd2::D2& dy) const noexcept {
        using namespace simd2;
        const D2 t = mul(sub(x, set1(lo)), set1(inv));
        double coordinates[2];
        store(coordinates, t);
        const int m = std::clamp(static_cast<int>(coordinates[0]), 0, N - 1);
        const int n = std::clamp(static_cast<int>(coordinates[1]), 0, N - 1);
        const D2 u = sub(t, pack(m, n));
        const auto& a = segment[m];
        const auto& b = segment[n];
        const D2 base = pack(a.y, b.y), first = pack(a.b, b.b);
        const D2 second = pack(a.c, b.c), third = pack(a.d, b.d);
        y = madd(base, u, madd(first, u, madd(second, u, third)));
        dy = mul(set1(inv), madd(first, u, add(mul(set1(2), second), mul(mul(set1(3), u), third))));
    }
};
// Koren plate current factorises: ip = scale * vp^ex * softplus(a)^ex, a = kp (1/mu + vg / sqrt(kvb + vp^2)).
}
