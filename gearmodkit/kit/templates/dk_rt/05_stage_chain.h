// RT-safe multi-stage chain combining optional LTI BiquadCascade and nonlinear DK Model stages.
class StageChain {
public:
    int nv = 0, ns = 0;
    long fails = 0, maxit = 0, samples = 0, iters = 0;
    bool dcok = false;

    void prepare(const std::vector<const Config*>& cfgs, double sampleRate, const double* potx = nullptr,
                 const std::vector<BiquadSec>& preSos = {}, double preGain = 1.0) {
        pre.prepare(preSos, preGain);
        stages.clear();
        stages.resize(cfgs.size());
        bool ok = !cfgs.empty();
        nv = 0; ns = 0;
        for (size_t i = 0; i < cfgs.size(); ++i) {
            const double* px = (cfgs[i]->npotgroups > 0) ? potx : nullptr;
            stages[i].prepare(*cfgs[i], sampleRate, px);
            ok &= stages[i].dcok;
            nv += stages[i].nv;
            ns += stages[i].ns;
        }
        dcok = ok;
        fails = 0; maxit = 0; samples = 0; iters = 0;
    }
    void prepare(const Config& cfg, double sampleRate, const double* potx = nullptr,
                 const std::vector<BiquadSec>& preSos = {}, double preGain = 1.0) {
        std::vector<const Config*> cfgs;
        if (!cfg.stages.empty()) {
            cfgs.reserve(cfg.stages.size());
            for (const auto& s : cfg.stages) cfgs.push_back(&s);
        } else {
            cfgs.push_back(&cfg);
        }
        prepare(cfgs, sampleRate, potx, preSos, preGain);
    }
    void resetStatesToDC() noexcept {
        pre.reset();
        for (auto& st : stages) st.resetStatesToDC();
    }
    void resetToDC() noexcept { resetStatesToDC(); }
    void setRtMode(bool on) noexcept { for (auto& st : stages) st.setRtMode(on); }
    void setPotsRt(const double* potx) noexcept {
        for (auto& st : stages) if (st.c && st.c->npotgroups > 0) st.setPotsRt(potx);
    }
    void setPots(const double* potx, bool allowRebuild = true) {
        for (auto& st : stages) if (st.c && st.c->npotgroups > 0) st.setPots(potx, allowRebuild);
    }
    double process(double u) noexcept { return processSample(u); }
    double processSample(double u) noexcept {
        double x = pre.empty() ? u : pre.processSample(u);
        long f = 0, it = 0, stepIt = 0;
        for (auto& st : stages) {
            const long it0 = st.iters;
            x = st.process(x) - st.dcOutOffset();
            stepIt += (st.iters - it0);
            f += st.fails;
            it += st.iters;
        }
        fails = f; iters = it; if (stepIt > maxit) maxit = stepIt; ++samples;
        return x;
    }
private:
    BiquadCascade pre;
    std::vector<Model> stages;
};

} // namespace gmkdk
#endif // GMK_DK_RUNTIME_H
#endif // GMK_TK_PASS
