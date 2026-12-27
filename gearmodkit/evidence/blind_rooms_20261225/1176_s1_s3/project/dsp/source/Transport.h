// Device-neutral transport/smoothing extracted from final Thump 3.4.1.
#pragma once
#include <algorithm>
#include <cmath>
namespace vdl {
    inline constexpr float kDriveMin=-24.0f,kDriveMax=36.0f;
    inline constexpr int kOsFactor = 4;
    inline constexpr int kAM = 34;
    inline constexpr float kAE[70] = {
        1.638370392e-06f, -5.107133005e-06f, 1.136821049e-05f, -2.170745944e-05f, 3.776821119e-05f,
        -6.160182508e-05f, 9.571749050e-05f, -1.431303745e-04f, 2.074075416e-04f, -2.927115935e-04f,
        4.038427393e-04f, -5.462810574e-04f, 7.262321538e-04f, -9.506813573e-04f, 1.227464244e-03f,
        -1.565364941e-03f, 1.974258836e-03f, -2.465323872e-03f, 3.051355882e-03f, -3.747240963e-03f,
        4.570665853e-03f, -5.543193594e-03f, 6.691911148e-03f, -8.051996808e-03f, 9.670817415e-03f,
        -1.161467591e-02f, 1.398038091e-02f, -1.691612325e-02f, 2.066166085e-02f, -2.563235818e-02f,
        3.261526245e-02f, -4.330124272e-02f, 6.209410499e-02f, -1.051558072e-01f, 3.179929220e-01f,
        3.179929220e-01f, -1.051558072e-01f, 6.209410499e-02f, -4.330124272e-02f, 3.261526245e-02f,
        -2.563235818e-02f, 2.066166085e-02f, -1.691612325e-02f, 1.398038091e-02f, -1.161467591e-02f,
        9.670817415e-03f, -8.051996808e-03f, 6.691911148e-03f, -5.543193594e-03f, 4.570665853e-03f,
        -3.747240963e-03f, 3.051355882e-03f, -2.465323872e-03f, 1.974258836e-03f, -1.565364941e-03f,
        1.227464244e-03f, -9.506813573e-04f, 7.262321538e-04f, -5.462810574e-04f, 4.038427393e-04f,
        -2.927115935e-04f, 2.074075416e-04f, -1.431303745e-04f, 9.571749050e-05f, -6.160182508e-05f,
        3.776821119e-05f, -2.170745944e-05f, 1.136821049e-05f, -5.107133005e-06f, 1.638370392e-06f
    };

    inline constexpr int kBM = 6;
    inline constexpr float kBE[14] = {
        8.695965927e-06f, -3.761784603e-04f, 2.587039458e-03f, -1.029713300e-02f, 3.073958816e-02f,
        -8.215178384e-02f, 3.094885203e-01f, 3.094885203e-01f, -8.215178384e-02f, 3.073958816e-02f,
        -1.029713300e-02f, 2.587039458e-03f, -3.761784603e-04f, 8.695965927e-06f
    };

    // Latency in input samples: 2*M_A + M_B + 2. The "+2" is a 2-sample delay at the 4x
    // rate that makes the total group delay an exact integer.
    inline constexpr int kLatencySamples = 2 * kAM + kBM + 2;   // = 76

    // dot product with 4 independent accumulators (no long dependency chain; vectorisable without fast-math)
    template <int N>
    inline float dot (const float* a, const float* b)
    {
        float s0 = 0, s1 = 0, s2 = 0, s3 = 0; int k = 0;
        for (; k + 4 <= N; k += 4) { s0 += a[k] * b[k]; s1 += a[k + 1] * b[k + 1]; s2 += a[k + 2] * b[k + 2]; s3 += a[k + 3] * b[k + 3]; }
        for (; k < N; ++k) s0 += a[k] * b[k];
        return (s0 + s1) + (s2 + s3);
    }

    // Polyphase half-band stages. Mirrored delay lines (each sample written twice) so every dot product
    // reads one contiguous block -> the compiler vectorises it. Same maths as a circular buffer.
    template <int NE, int M>
    struct Up2      // 1 sample in -> 2 samples out
    {
        const float* E; float h[2 * NE] = {}; int pos = 0;
        explicit Up2 (const float* e) : E (e) {}
        void reset() { std::fill (h, h + 2 * NE, 0.0f); pos = 0; }
        void process (float x, float& o0, float& o1)
        {
            pos = (pos == 0 ? NE - 1 : pos - 1); h[pos] = h[pos + NE] = x;    // h[pos + k] == x[n - k], k < NE
            const float* hp = h + pos;
            o0 = 2.0f * dot<NE> (E, hp);                                                // polyphase branch E (x2 for zero-stuffing)
            o1 = hp[M];                                                     // centre-tap branch (2 * 0.5)
        }
    };

    template <int NE, int M>
    struct Down2    // 2 samples in -> 1 sample out
    {
        const float* E; float va[2 * NE] = {}, vb[2 * (M + 2)] = {}; int pa = 0, pb = 0;
        explicit Down2 (const float* e) : E (e) {}
        void reset() { std::fill (va, va + 2 * NE, 0.0f); std::fill (vb, vb + 2 * (M + 2), 0.0f); pa = pb = 0; }
        float process (float a, float b)
        {
            pa = (pa == 0 ? NE - 1 : pa - 1); va[pa] = va[pa + NE] = a;     // va[pa + k] == a[n - k]
            float acc = dot<NE> (E, va + pa);
            acc += 0.5f * vb[pb + M];                                       // b[n - 1 - M]: centre tap
            pb = (pb == 0 ? M + 1 : pb - 1); vb[pb] = vb[pb + M + 2] = b;   // vb[pb + k] == b[n - k]
            return acc;
        }
    };

    // Polyphase allpass IIR 2x oversampler (Laurent de Soras / unevens/hiir v1.30 Ansari elliptic half-band design).
    // Kept opt-in alongside linear-phase kBE FIR so lag-0 null checks against FIR references remain unaffected.
    inline constexpr double kHiir8Coefs[8] = {
        0.03583278843106211, 0.13409014194306690, 0.27204014339645760, 0.42432487127186852,
        0.57205719723570025, 0.70629214213863944, 0.82712476199732399, 0.94150309417375511
    };  // tbw = 0.05, passband ripple < 1e-6 dB, stopband >= 106.59 dB
    inline constexpr double kHiir12Coefs[12] = {
        0.01905900555847816, 0.07350243453590233, 0.15595824835004349, 0.25649919975582064,
        0.36505369019691541, 0.47327898479453673, 0.57550107979153264, 0.66880950143571882,
        0.75264474712868645, 0.82822659299557388, 0.89806364643390790, 0.96567015903493525
    };  // tbw = 0.04, passband ripple < 1e-6 dB, stopband >= 148.87 dB

    template <int NC = 8>
    struct HiirUp2  // 1 sample in -> 2 samples out (polyphase allpass IIR)
    {
        static_assert (NC == 8 || NC == 12, "HiirUp2 supports NC=8 or NC=12");
        double coef[NC];
        double x0[NC] = {}, y0[NC] = {};
        HiirUp2() noexcept {
            const double* src = (NC == 8) ? kHiir8Coefs : kHiir12Coefs;
            for (int i = 0; i < NC; ++i) coef[i] = src[i];
        }
        explicit HiirUp2 (const double* c) noexcept {
            for (int i = 0; i < NC; ++i) coef[i] = c[i];
        }
        void reset() noexcept {
            std::fill (x0, x0 + NC, 0.0);
            std::fill (y0, y0 + NC, 0.0);
        }
        void process (float in, float& o0, float& o1) noexcept {
            double even = double (in);
            double odd  = double (in);
            for (int i = 0; i < NC; i += 2) {
                const double ye = coef[i] * (even - y0[i]) + x0[i];
                x0[i] = even; y0[i] = ye; even = ye;
                const double yo = coef[i + 1] * (odd - y0[i + 1]) + x0[i + 1];
                x0[i + 1] = odd; y0[i + 1] = yo; odd = yo;
            }
            o0 = float (even);
            o1 = float (odd);
        }
    };

    template <int NC = 8>
    struct HiirDown2  // 2 samples in -> 1 sample out (polyphase allpass IIR)
    {
        static_assert (NC == 8 || NC == 12, "HiirDown2 supports NC=8 or NC=12");
        double coef[NC];
        double x0[NC] = {}, y0[NC] = {};
        double prevOdd = 0.0;
        HiirDown2() noexcept {
            const double* src = (NC == 8) ? kHiir8Coefs : kHiir12Coefs;
            for (int i = 0; i < NC; ++i) coef[i] = src[i];
        }
        explicit HiirDown2 (const double* c) noexcept {
            for (int i = 0; i < NC; ++i) coef[i] = c[i];
        }
        void reset() noexcept {
            std::fill (x0, x0 + NC, 0.0);
            std::fill (y0, y0 + NC, 0.0);
            prevOdd = 0.0;
        }
        float process (float a, float b) noexcept {
            // Exact half-band polyphase decimator: even sample -> even-indexed branch (c[0], c[2]...), previous odd sample -> odd-indexed branch (c[1], c[3]...).
            double even = double (a);
            double odd  = prevOdd;
            prevOdd = double (b);
            for (int i = 0; i < NC; i += 2) {
                const double ye = coef[i] * (even - y0[i]) + x0[i];
                x0[i] = even; y0[i] = ye; even = ye;
                const double yo = coef[i + 1] * (odd - y0[i + 1]) + x0[i + 1];
                x0[i + 1] = odd; y0[i + 1] = yo; odd = yo;
            }
            return float (0.5 * (even + odd));
        }
    };

    // Fixed mode curves, constructed without allocation.
    inline float dbToGain (float db) { return std::exp (0.11512925465f * db); }   // ln(10)/20

    struct Smooth1                     // two cascaded one-poles (critically damped): no slope kink at the
    {                                  // start of a change -> no HF tick on gain steps
        float y = 0.0f, z = 0.0f, a = 1.0f;
        void setTime (float ms, double rate) { a = 1.0f - std::exp (-2.0f / (0.001f * ms * (float) rate)); }
        void snap (float v) { y = z = v; }
        float next (float t)
        {
            z += a * (t - z); y += a * (z - y);
            if (std::abs (t - y) < 1.0e-6f && std::abs (t - z) < 1.0e-6f) y = z = t;
            return y;
        }
    };

    struct Fade                        // linear ramp 0..1, raised-cosine shaped (smoothstep)
    {
        float pos = 0.0f, step = 0.001f;
        void setTime (float ms, double rate) { step = 1.0f / std::max (1.0f, 0.001f * ms * (float) rate); }
        float next (float target)
        {
            if (pos < target) pos = std::min (target, pos + step);
            else if (pos > target) pos = std::max (target, pos - step);
            return pos * pos * (3.0f - 2.0f * pos);
        }
    };

    inline constexpr float kDriveSmoothMs  = 30.0f;    // Drive / Output gain smoothing (time constant)
    inline constexpr float kModeFadeMs     = 25.0f;    // Mode switch crossfade
    inline constexpr float kBypassFadeMs   = 25.0f;    // Bypass crossfade
    inline constexpr float kInputLimit     = 1.0e4f;   // |x| above this (+80 dBFS), NaN or Inf = invalid input -> 0


}
