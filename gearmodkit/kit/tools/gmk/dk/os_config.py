"""gmk.dk.os_config: `dk bridge --os-config NAME=N,..`: one oversampling per switch position of the product, one latency for all.
A 1176LN needs 8x in ALL only; solved at 8x everywhere it costs 2-3 times what the other five positions need.
Every position solves at its own rate behind its own pair of half-band filters; a switch fades between two such lanes, both delayed to kLatencyOs. A plain product keeps its text, byte for byte."""
import re, sys


def parse_os_config(text, cfgs, os_f):
    """'B=2,C=4' + ['A=SET', 'B=SET', 'C=SET'] + 8 -> [8, 2, 4]"""
    names = [c.split('=', 1)[0].strip() for c in cfgs.split(';') if c.strip()]; out = {}
    if odd := [n for n in names if not re.fullmatch(r'[\w.+-]+', n)]: sys.exit(f'FAIL dk bridge --os-config: config name {odd[0]!r}: letters, digits and . _ + - only, or os-pick and the release gate cannot read it')
    for t in text.split(','):
        k, _, v = (x.strip() for x in t.partition('='))
        if k not in names or not cfgs.count('='): sys.exit(f'FAIL dk bridge --os-config: {k!r} is no config of the product ({", ".join(names) or "it has none"})')
        if k in out: sys.exit(f'FAIL dk bridge --os-config: {k} is given twice')
        if v not in ('2', '4', '6', '8'): sys.exit(f'FAIL dk bridge --os-config {k}={v}: must be 2, 4, 6 or 8')
        if int(v) > os_f: sys.exit(f'FAIL dk bridge --os-config {k}={v} is above --os {os_f}: --os is the heaviest of all configs')
        out[k] = int(v)
    got = [out.get(n, os_f) for n in names]
    if max(got) < os_f: sys.exit(f'FAIL dk bridge: no config is left at --os {os_f}; use --os {max(got)}' + (f' --os-max {os_f} for the same latency' if os_f else ''))
    return got


LANE = '''    // One switch position on its own oversampling: up, solve, down, delay to kLatencyOs. y = the channel at 2x; false: a frame that this position does not solve (1x host, see `once`).
    bool lane(int l, int k, const float* input, int n, double* y) noexcept {
        const size_t ki = size_t(k); const int s1 = subCfg_[ki]; const bool on = onceCfg_[ki];
        if (on && phase) return false;
        double v[2][4] = {}; float u[2][4] = {};
        for (int c = 0; c < n; ++c) {
            const float x = input[c]; auto& s = lanes_[size_t(l)][size_t(c)]; u[c][0] = x;
            if (s1 == 2) s.up1.process(x, u[c][0], u[c][1]);
            if (s1 == 4) { float a, b; s.up1.process(x, a, b); s.up2.process(a, u[c][0], u[c][1]); s.up2.process(b, u[c][2], u[c][3]); }
        }
        for (int j = 0; j < s1; ++j) {
            if (n == 2) dk_[0][ki].processStereo(dk_[1][ki], double(u[0][j]) * kVfsIn, double(u[1][j]) * kVfsIn, v[0][j], v[1][j]);
            else for (int c = 0; c < n; ++c) v[c][j] = dk_[size_t(c)][ki].process(double(u[c][j]) * kVfsIn);
        }
        for (int c = 0; c < n; ++c) {
            auto& s = lanes_[size_t(l)][size_t(c)]; float d[4]; for (int j = 0; j < s1; ++j) d[j] = float(v[c][j] / kVfsOut);
            float o = d[0];
            if (s1 >= 2) for (int j = 0; j < s1; ++j) d[j] = s.delay2(d[j]);
            if (s1 == 2) o = s.down1.process(d[0], d[1]);
            if (s1 == 4) { const float a = s.down2.process(d[0], d[1]); const float b = s.down2.process(d[2], d[3]); o = s.down1.process(a, b); }
            y[c] = s.delayN(o, (kLatencyOs - latencyOf(s1)) / (on ? 2 : 1));
        }
        return true;
    }
    void processFrame(const float* input, const float* /*sc*/, float* output, int channels) noexcept {
        const int n = std::min(channels, 2);
        phase ^= 1;
        primed_ = true;
        if (potsMoving_) smoothPots();
        const bool fading = fade_ < 1.0;
        double inSq = 0.0, outSq = 0.0, y[2] = {}, o[2] = {};
        const bool now = lane(lane_, cfg_, input, n, y), was = fading && lane(lane_ ^ 1, prevCfg_, input, n, o);
        const double ang = fade_ * 1.5707963267948966, gNew = fading ? std::sin(ang) : 1.0, gOld = std::cos(ang);
        for (int c = 0; c < n; ++c) {
            // a position solved once per host sample fills one frame of two: the runtime's decimator takes that one, its centre tap is 0.5
            const float a = now ? float(y[c]) : 0.0f, b = was ? float(o[c]) : 0.0f;
            output[c] = (onceCfg_[size_t(cfg_)] ? 2.0f * a : a) * (fading ? float(gNew) : 1.0f) + (was ? (onceCfg_[size_t(prevCfg_)] ? 2.0f * b : b) * float(gOld) : 0.0f);
            if (now) { inSq += double(input[c]) * input[c]; outSq += double(a) * a; }      // the meter compares solved frames with solved frames
        }
'''


def per_config(h, ns_, os_cfg, names):
    """the text of CompModel.h with one oversampling -> the same with one per config"""
    def sub(a, b, times=1):
        nonlocal h
        assert h.count(a) == times, (h.count(a), a); h = h.replace(a, b)
    n = len(os_cfg)
    sub('    int osMode_ = kOs, sub = kSub, phase = 0;\n', f'''    static constexpr std::array<int, {n}> kOsCfg{{{{{", ".join(map(str, os_cfg))}}}}};      // {", ".join(names)}
    std::array<int, {n}> subCfg_{{}}; std::array<bool, {n}> onceCfg_{{}}; std::array<double, {n}> solveRate_{{}};
    int osMode_ = kOs, sub = kSub, phase = 0;
    // kOs = every position on its own factor; a lower mode caps them all, a higher one (--os-max) lifts them all
    int osOf(int k) const noexcept {{ return osMode_ == kOs ? kOsCfg[size_t(k)] : (osMode_ > kOs ? osMode_ : std::min(osMode_, kOsCfg[size_t(k)])); }}
''')
    sub('    std::array<Stage, 2> st_;\n', '    std::array<std::array<Stage, 2>, 2> lanes_; int lane_ = 0, warm_ = 0;      // the position that plays, and the one that fades out; frames until the filters of the new one are full\n')
    sub('sub = subAtFor(osRate, osMode_); once = sub == 1 && onceAtFor(osRate, osMode_); phase = 0;\n        rate = once ? 0.5 * osRate : osRate;                       // frames solved per second\n',
        f'''sub = 1; once = false; phase = 0; rate = osRate;
        for (int k = 0; k < {n}; ++k) {{
            const size_t i = size_t(k); subCfg_[i] = subAtFor(osRate, osOf(k)); onceCfg_[i] = subCfg_[i] == 1 && onceAtFor(osRate, osOf(k)); sub = std::max(sub, subCfg_[i]);
            solveRate_[i] = (onceCfg_[i] ? 0.5 * osRate : osRate) * subCfg_[i];
        }}
''')
    sub('.prepare(*' + ns_ + '::configs[k], rate * sub,', '.prepare(*' + ns_ + '::configs[k], solveRate_[size_t(k)],')
    sub('0.25 * rate * sub', '0.25 * solveRate_[size_t(k)]', 2)
    sub('        for (auto& s : st_) s.reset();\n', '        for (auto& l : lanes_) for (auto& s : l) s.reset();\n', 2)
    sub('            for (auto& ch : dk_) enterConfig(ch[size_t(cfg_)]);\n            fade_ =', '            for (auto& ch : dk_) enterConfig(ch[size_t(cfg_)]);\n            nextLane();\n            fade_ =')
    sub('                for (auto& ch : dk_) enterConfig(ch[size_t(cfg_)]);\n                fade_ = 0.0;\n', '                for (auto& ch : dk_) enterConfig(ch[size_t(cfg_)]);\n                nextLane();\n                fade_ = 0.0;\n')
    a, b = h.index('    void processFrame('), h.index('        if (fading) {\n            fade_ = std::min(')
    h = h[:a] + LANE + h[b:]
    sub('            fade_ = std::min(1.0, fade_ + fadeStep_);\n', '            if (warm_ > 0) --warm_; else fade_ = std::min(1.0, fade_ + fadeStep_);      // empty filters give a step: the old position plays alone until they are full\n')
    sub('    void applyPots() noexcept {', '    void nextLane() noexcept { lane_ ^= 1; warm_ = 2 * kLatencyOs; for (auto& s : lanes_[size_t(lane_)]) s.reset(); }\n    void applyPots() noexcept {')
    h, k = re.subn(r'this adapter solves the circuit at \d+x a 44\.1/48 kHz host \(--os\)', 'this adapter solves each config at its own factor (kOsCfg, --os / --os-config) of a 44.1/48 kHz host', h); assert k == 1
    return h


THIRD = '''// 3x step of --os 6: linear phase, 31 taps, flat within 0.001 dB to 20 kHz and -109 dB from 76 kHz at a 96 kHz lower rate. Up and down together delay 10 lower-rate samples.
struct ThirdBand {
    static constexpr int kN = 31, kIn = 11;
    static constexpr float kHalf[16] = {8.78812548e-05f, 0.000350787235f, 0.000430742297f, -0.000605085483f, -0.00283334383f, -0.00339501174f, 0.00201362454f, 0.0120485265f, 0.0145474182f, -0.00434004902f, -0.0381052899f, -0.049129603f, 0.00669124336f, 0.132251446f, 0.267168517f, 0.325636392f};
    static constexpr float tap(int k) noexcept { return k < 0 || k >= kN ? 0.0f : kHalf[k < 16 ? k : kN - 1 - k]; }
    float xu[2 * kIn] = {}, xd[2 * kN] = {}; int pu = 0, pd = 0;      // each sample is kept twice: the newest n are always in one piece
    void reset() noexcept { std::fill(std::begin(xu), std::end(xu), 0.0f); std::fill(std::begin(xd), std::end(xd), 0.0f); pu = pd = 0; }
    void up(float x, float* o) noexcept {
        pu = pu ? pu - 1 : kIn - 1; xu[pu] = xu[pu + kIn] = x;
        for (int j = 0; j < 3; ++j) { float a = 0.0f; for (int i = 0; i < kIn; ++i) a += tap(3 * i + j) * xu[pu + i]; o[j] = 3.0f * a; }
    }
    float down(const float* v) noexcept {
        push(v[0]); float a = 0.0f; for (int i = 0; i < kN; ++i) a += tap(i) * xd[pd + i];
        push(v[1]); push(v[2]); return a;
    }
    void push(float x) noexcept { pd = pd ? pd - 1 : kN - 1; xd[pd] = xd[pd + kN] = x; }
};
'''


def add_third(h):
    """the text of CompModel.h -> the same with 6x (runtime 2x, then ThirdBand). Called only when a factor of the product is 6: the others keep their text.
    A 96 kHz host solves at 3x its own rate (`once` with sub 3), a 192 kHz host at 2x: 264.6 kHz or more everywhere. Same latency as 8x: 20 samples at 2x."""
    def sub(a, b, times=1):
        nonlocal h
        assert h.count(a) == times, (h.count(a), a); h = h.replace(a, b)
    per = 'subCfg_{}' in h
    sub('struct CompModel {\n', THIRD + 'struct CompModel {\n')
    sub('return s == 1 ? 0 : (s == 2 ? 14 : 20); }', 'return s == 1 ? 0 : (s == 2 ? 14 : (s == 3 ? 10 : 20)); }')
    sub('int targetOs) noexcept { int s = ', 'int targetOs) noexcept { if (targetOs == 6) return osRate > 2.2 * 96000.0 ? 1 : 3; int s = ')
    sub('int targetOs) noexcept { return osRate > 1.1', 'int targetOs) noexcept { if (targetOs == 6) return osRate > 1.1 * 96000.0 && osRate <= 2.2 * 96000.0; return osRate > 1.1')
    sub('kSubMax == 1) ? 16 : latencyOfInner(', 'kSubMax == 1) ? 16 : kSubMax == 3 ? 20 : latencyOfInner(')
    sub('(os >= 8 && kOsMax >= 8) ? 8 : (', '(os >= 8 && kOsMax >= 8) ? 8 : (os >= 6 && kOsMax >= 6) ? 6 : (')
    sub('down1{vdl::kBE}, down2{vdl::kBE};\n', 'down1{vdl::kBE}, down2{vdl::kBE};\n        ThirdBand third;\n')
    sub('down1.reset(); down2.reset();\n', 'down1.reset(); down2.reset(); third.reset();\n')
    if per:
        sub('subCfg_[i] == 1 && onceAtFor(', '(subCfg_[i] == 1 || subCfg_[i] == 3) && onceAtFor(')
        sub('            if (s1 == 4) { float a, b; s.up1', '            if (s1 == 3) s.third.up(x, u[c]);\n            if (s1 == 4) { float a, b; s.up1')
        sub('            if (s1 >= 2) for (', '            if (s1 == 3) o = s.third.down(d);\n            if (s1 == 2 || s1 == 4) for (')
        sub('(kLatencyOs - latencyOf(s1))', '(kLatencyOs - latencyOf(s1) * (on ? 2 : 1))')
    else:
        sub('once = sub == 1 && onceAtFor(', 'once = (sub == 1 || sub == 3) && onceAtFor(')
        sub('            if (sub == 4) { float a, b; s.up1', '            if (sub == 3) s.third.up(x, u[c]);\n            if (sub == 4) { float a, b; s.up1')
        sub('            if (sub == 4) {\n', '            if (sub == 3) y = s.third.down(v[c]);\n            if (sub == 4) {\n')
        sub('? 16 : latencyOfInner(sub, kInnerSteps);', '? 16 : latencyOfInner(sub, kInnerSteps) * (once ? 2 : 1);')
    return h
