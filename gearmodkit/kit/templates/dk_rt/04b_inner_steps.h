
// Hard clipping without audible aliasing at 2x-4x (N7; measurements: gearmodkit/evidence/n7_clip_20261225). OFF unless `steps` > 0 is set before prepare(): then the circuit is
// solved on `steps` TR-BDF2 steps inside every sample, and the output is the mean over a triangle two samples wide, its droop undone up to 20 kHz by five taps.
//   gmkdk::InnerSteps m; m.steps = 5;  m.prepare(cfg, 2 * 48000.0, pots);  y = m.process(u);   // 5 at 2x or 3 at 4x; y is latency() samples late (0 when off)
// Two solves per step. TR-BDF2 with gamma = 2 - sqrt 2 is L-stable (the trapezoidal rule is not: it turns clipped stages chaotic) and both of its stages use the same matrices:
// Bonaventura, Della Rocca, MOX report 50/2020, eq. (1), (2). A Model holds s = K q + q' after a solve and s2 = K q - q', and a solve reads s = K x (the known part of the stage's q).
// prepare() allocates; process(), processStereo(), setPotsRt(), resetStatesToDC() do not. Costs 2 x steps solves per sample (turn it on only for a circuit that needs it). Two hard clippers in series far past their rails need more steps than that.
// Meant for 88.2 kHz and up. A port table is not used while on (tables belong to one rate).
class InnerSteps {
public:
    static constexpr int kMaxSteps = 8;
    int steps = 0;                                                    // set before prepare(); 0 = off = Model bit for bit
    Model model;

    InnerSteps() = default;
    InnerSteps(const InnerSteps&) = delete;
    InnerSteps& operator=(const InnerSteps&) = delete;
    InnerSteps(InnerSteps&&) = delete;
    InnerSteps& operator=(InnerSteps&&) = delete;

    void prepare(const Config& cfg, double sampleRate, const double* potx = nullptr) {
        n = steps < 0 ? 0 : steps > kMaxSteps ? kMaxSteps : steps;
        leaf.clear();
        const double sr = (std::isfinite(sampleRate) && sampleRate > 0.0) ? sampleRate : 48000.0;
        model.prepare(cfg, n ? sr * n / kGamma : sr, potx);
        if (n == 0) return;
        model.setTable(false);
        if (model.hasChain) for (auto& st : model.subStages) addLeaf(st); else addLeaf(model);
        const int P = 2 * n;
        for (int i = 0; i <= P; ++i) {                                // node times in samples; input there by a 12-tap Kaiser (beta 7) sinc; weights of a piecewise linear y under the two halves of the triangle
            at[i] = ((i >> 1) + ((i & 1) ? kGamma : 0.0)) / n; w0[i] = w1[i] = 0.0;
            double sum = 0.0;
            for (int k = 0; k < kTaps; ++k) {
                const double d = (k - (kHalf - 1)) - at[i], a = d / kHalf, x = 3.14159265358979323846 * d;
                tap[i][k] = (std::fabs(a) < 1.0 ? bessel0(7.0 * std::sqrt(1.0 - a * a)) : 0.0) * (std::fabs(d) < 1e-12 ? 1.0 : std::sin(x) / x); sum += tap[i][k];
            }
            if (std::isfinite(sum) && std::fabs(sum) > 1e-30) {
                for (int k = 0; k < kTaps; ++k) tap[i][k] /= sum;
            } else {
                for (int k = 0; k < kTaps; ++k) tap[i][k] = (k == kHalf - 1) ? 1.0 : 0.0;
            }
        }
        for (int i = 0; i < P; ++i) {
            const double a = at[i], b = at[i + 1], h = b - a, l = h * (2 * a + b) / 6, r = h * (a + 2 * b) / 6;
            w1[i] += l; w1[i + 1] += r; w0[i] += h / 2 - l; w0[i + 1] += h / 2 - r;
        }
        const double wHi = 2 * 3.14159265358979323846 * std::min(20000.0 / sr, 0.25), wLo = 0.7 * wHi;       // the taps are exact at 0, 0.7 and 1 x this
        const double a = 2 * (std::cos(wLo) - 1), b = 2 * (std::cos(2 * wLo) - 1), c = 2 * (std::cos(wHi) - 1), d = 2 * (std::cos(2 * wHi) - 1);
        const double gLo = meanGain(wLo), gHi = meanGain(wHi), det = a * d - b * c;
        if (std::isfinite(gLo) && std::isfinite(gHi) && std::fabs(gLo) > 1e-12 && std::fabs(gHi) > 1e-12 && std::isfinite(det) && std::fabs(det) > 1e-15) {
            const double p = 1.0 / gLo - 1.0, q = 1.0 / gHi - 1.0;
            f1 = (p * d - b * q) / det; f2 = (a * q - c * p) / det; f0 = 1.0 - 2.0 * f1 - 2.0 * f2;
        } else {
            f0 = 1.0; f1 = 0.0; f2 = 0.0;
        }
        resetStatesToDC();
    }
    int latency() const noexcept { return n ? kHalf + 2 : 0; }
    double dcOutOffset() const noexcept { return model.dcOutOffset(); }
    void setRtMode(bool on) noexcept { model.setRtMode(on); }
    void setPotsRt(const double* potx) noexcept { model.setPotsRt(potx); }
    void setPots(const double* potx, bool allowRebuild = true) { model.setPots(potx, allowRebuild); }
    void resetToDC() noexcept { resetStatesToDC(); }
    void resetStatesToDC() noexcept {
        model.resetStatesToDC();
        if (n == 0) return;
        for (auto& l : leaf) l.m->s2 = l.m->s;                        // q' = 0 (same size: no allocation)
        for (double& q : x) q = 0.0;
        pos = 0; last = model.hasChain ? model.subStages.back().ydc - model.subStages.back().dcOutOff : model.ydc;
        carry = 0.0; for (int i = 0; i <= 2 * n; ++i) carry += w1[i] * last;
        for (double& q : out) q = last;
    }

    double process(double u) noexcept {
        if (n == 0) return model.process(u);
        push(u); double m0 = w0[0] * last, m1 = w1[0] * last;
        for (int i = 1; i <= 2 * n; ++i) {
            before(i); last = model.process(input(i)); after(i);
            m0 += w0[i] * last; m1 += w1[i] * last;
        }
        return finish(m0, m1);
    }
    void processStereo(InnerSteps& R, double uL, double uR, double& yL, double& yR) noexcept {
        if (n == 0 && R.n == 0) { model.processStereo(R.model, uL, uR, yL, yR); return; }
        if (n != R.n) { yL = process(uL); yR = R.process(uR); return; }
        push(uL); R.push(uR); double l0 = w0[0] * last, l1 = w1[0] * last, r0 = R.w0[0] * R.last, r1 = R.w1[0] * R.last;
        for (int i = 1; i <= 2 * n; ++i) {
            before(i); R.before(i); model.processStereo(R.model, input(i), R.input(i), last, R.last); after(i); R.after(i);
            l0 += w0[i] * last; l1 += w1[i] * last; r0 += R.w0[i] * R.last; r1 += R.w1[i] * R.last;
        }
        yL = finish(l0, l1); yR = R.finish(r0, r1);
    }

private:
    static constexpr int kTaps = 12, kHalf = kTaps / 2;
    static constexpr double kRoot2 = 1.41421356237309504880, kGamma = 2.0 - kRoot2, kR = (kRoot2 / 4) / (kGamma / 2);      // kR: weight of q' of the first two stages over that of the third
    struct Leaf { Model* m; std::vector<double> s0, d0, mem, mem0, mem2, mem20, chan0; const double* at; };      // one circuit of a chain; s0, d0 = K q + q' and q' at the start of the step
    int n = 0, pos = 0; bool lost = false;
    std::vector<Leaf> leaf;
    double at[2 * kMaxSteps + 1]{}, w0[2 * kMaxSteps + 1]{}, w1[2 * kMaxSteps + 1]{}, tap[2 * kMaxSteps + 1][kTaps]{};
    double f0 = 1.0, f1 = 0.0, f2 = 0.0, x[2 * kTaps]{}, out[5]{}, last = 0.0, carry = 0.0;

    static double bessel0(double z) noexcept { double t = 1.0, s = 1.0; for (int k = 1; k < 40; ++k) { t *= (z / (2 * k)) * (z / (2 * k)); s += t; } return s; }
    double meanGain(double w) const noexcept { double g = 0.0; for (int i = 0; i <= 2 * n; ++i) g += w0[i] * std::cos(w * at[i]) + w1[i] * std::cos(w * (1 - at[i])); return g; }
    void addLeaf(Model& m) { const size_t k = size_t(m.ns), d = m.dev.size(); leaf.push_back({&m, std::vector<double>(k), std::vector<double>(k), std::vector<double>(d), std::vector<double>(d), std::vector<double>(d), std::vector<double>(d), std::vector<double>(d * size_t(kChanMemN)), nullptr}); }
    static double* memory(Dev& d) noexcept { return d.kind == 6 ? &d.p[10] : d.kind == 2 && d.p[3] > 0.0 ? &d.p[4] : nullptr; }      // devices with a clock of their own: opto cell, core with HYST
    static double* memory2(Dev& d) noexcept { return d.kind == 6 && d.p[13] > 0.0 ? &d.p[14] : nullptr; }                             // secondary opto cell (VTL5C2 dual-tau)
    void push(double u) noexcept { x[pos] = x[pos + kTaps] = u; pos = pos + 1 == kTaps ? 0 : pos + 1; }
    double input(int i) const noexcept { double a = 0.0; const double* q = x + pos; for (int k = 0; k < kTaps; ++k) a += tap[i][k] * q[k]; return a; }
    double finish(double m0, double m1) noexcept {
        const double z = carry + m0; carry = m1;
        for (int i = 0; i < 4; ++i) out[i] = out[i + 1];
        out[4] = z; return f0 * out[2] + f1 * (out[1] + out[3]) + f2 * (out[0] + out[4]);
    }
    void before(int i) noexcept {
        for (auto& l : leaf) {
            Model& m = *l.m; const size_t k = l.s0.size();
            if (i & 1) {                                              // stage 1: the trapezoidal rule over gamma x step, from the state as it is
                for (size_t a = 0; a < k; ++a) { l.s0[a] = m.s[a]; l.d0[a] = 0.5 * (m.s[a] - m.s2[a]); }
                for (size_t a = 0; a < m.dev.size(); ++a) {
                    if (const double* q = memory(m.dev[a])) l.mem0[a] = *q;
                    if (const double* q = memory2(m.dev[a])) l.mem20[a] = *q;
                    if (m.dev[a].kind == 12) std::copy_n(m.dev[a].p + kChanMem, kChanMemN, &l.chan0[a * size_t(kChanMemN)]);      // no clock of its own: it follows the flux, so only a lost step touches it
                }
            } else {                                                  // stage 2: BDF2 to the end of the step
                if (!lost) for (size_t a = 0; a < k; ++a) m.s[a] = l.s0[a] - l.d0[a] + kR * (l.d0[a] + 0.5 * (m.s[a] - m.s2[a]));
                for (size_t a = 0; a < m.dev.size(); ++a) {
                    if (const double* q = memory(m.dev[a])) l.mem[a] = *q;
                    if (const double* q = memory2(m.dev[a])) l.mem2[a] = *q;
                }
            }
            l.at = m.s.data();
        }
        if (i & 1) lost = false;
    }
    void after(int i) noexcept {
        for (auto& l : leaf) lost |= !l.s0.empty() && l.m->s.data() == l.at;                         // a refused solve does not swap s and s2
        if (i & 1) return;
        for (auto& l : leaf) {
            Model& m = *l.m;
            if (lost) for (size_t a = 0; a < l.s0.size(); ++a) { m.s[a] = l.s0[a]; m.s2[a] = l.s0[a] - 2 * l.d0[a]; }       // back to the start of the step: same rule as Model, keep the last good state
            for (size_t a = 0; a < m.dev.size(); ++a) {
                if (double* q = memory(m.dev[a])) *q = lost ? l.mem0[a] : l.mem[a] + (1 - kGamma) / kGamma * (*q - l.mem[a]);       // the Model's clock ran gamma x step; this stage is (1 - gamma) x step long
                if (double* q = memory2(m.dev[a])) *q = lost ? l.mem20[a] : l.mem2[a] + (1 - kGamma) / kGamma * (*q - l.mem2[a]);
                if (lost && m.dev[a].kind == 12) std::copy_n(&l.chan0[a * size_t(kChanMemN)], kChanMemN, m.dev[a].p + kChanMem);
            }
        }
    }
};

