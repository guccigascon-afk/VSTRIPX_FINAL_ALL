    // ---- port table state (tblSetup / tblProcess) ----
    static constexpr int kMaxTblN1 = 36;
    static constexpr int kPotSlices = 9;
    struct PotSlice {
        std::vector<double> T, p0, i0, G, sdc;
    };
    bool tblOn = false, tblGateFailed = false;
    int tblN = 0, tblK = 0, tblR = 0, tblN1 = 0, tblCur = 0, tblPotGrp = -1;
    double tblLastPot = -1.0;
    const double* tblT0 = nullptr;
    const double* tblT1 = nullptr;
    double tblA_slice = 0.0, tblB_slice = 1.0;
    long tblClip = 0;
    const TableBasis* tblBasis = nullptr;
    struct TblCacheEntry {
        uint64_t kLo = 0, kHi = 0;
        std::vector<double> own;
        std::vector<PotSlice> slices;
        bool gateFailed = false;
    };
    std::vector<double> tblOwn;                                            // r values per grid node, k axes of N
    std::vector<PotSlice> tblPotSlices;                                    // optional kPotSlices tables when 1 pot group moves Km/Pdc
    std::shared_ptr<const TblCacheEntry> tblMemEntry;                      // shared immutable cache entry (off-thread prepare() only)
    const Model* tblSrc = nullptr;
    const std::vector<double>& tblOwnRef() const noexcept {
        if (tblMemEntry) return tblMemEntry->own;
        return tblSrc ? tblSrc->tblOwnRef() : tblOwn;
    }
    const std::vector<PotSlice>& tblSlicesRef() const noexcept {
        if (tblMemEntry) return tblMemEntry->slices;
        return tblSrc ? tblSrc->tblSlicesRef() : tblPotSlices;
    }
    bool tblHas() const noexcept { return tblMemEntry != nullptr || tblSrc != nullptr || !tblOwn.empty() || !tblPotSlices.empty(); }
    std::vector<double> tblQ, tblA, tblAR, tblY, tblYR, tblS, tblS2;      // axis rows, state update, output row, fallback state
    std::vector<double> tblPtmp, tblZtmp, tblP0cur, tblI0cur, tblGcur;    // preallocated scratch for RT-safe tblBuildMats()
    double tblSbuf[2][kMaxTblN1] = {};                                     // inline stack state buffer (zero std::vector swap)

    void tblInit() noexcept {
        if (tblN1 <= 0) return;
        tblCur = 0;
        if (tblN1 <= kMaxTblN1) {
            for (int i = 0; i < ns; ++i) tblSbuf[0][i] = sdc[size_t(i)];
            tblSbuf[0][ns] = 0.0; tblSbuf[0][ns + 1] = 1.0;
            tblSbuf[1][ns] = 0.0; tblSbuf[1][ns + 1] = 1.0;
        } else if (!tblS.empty()) {
            for (int i = 0; i < ns; ++i) tblS[size_t(i)] = sdc[size_t(i)];
            tblS[size_t(ns)] = 0.0; tblS[size_t(ns) + 1] = 1.0; tblS2[size_t(ns) + 1] = 1.0;
        }
    }

    bool tblSolveGrid(const TableBasis* tb, const double* p0v, const double* i0v, const double* Gv, std::vector<double>& Tout) {
        const int N = tb->N, k = tb->k, r = tb->r;
        const size_t nvs = size_t(nv);
        long cells = 1; for (int a = 0; a < k; ++a) cells *= N;
        Tout.assign(size_t(cells) * size_t(r), 0.0);
        std::vector<double> p(nvs), cu(nvs), J(nvs * nvs), dp(nvs); int ix[3] = {0, 0, 0}; long bad = 0;
        v = vdc;
        for (long g = 0; g < cells; ++g) {
            long gg = g; for (int a = k - 1; a >= 0; --a) { ix[a] = int(gg % N); gg /= N; }
            if ((g / N) & 1) ix[k - 1] = N - 1 - ix[k - 1];
            long id = 0; for (int a = 0; a < k; ++a) id = id * N + ix[a];
            for (size_t i = 0; i < nvs; ++i) {
                double d = 0; for (int a = 0; a < k; ++a) d += tb->B[i * size_t(k) + size_t(a)] * (tb->lo[size_t(a)] + (tb->hi[size_t(a)] - tb->lo[size_t(a)]) * ix[a] / (N - 1));
                dp[i] = d; p[i] = p0v[i] + d;
            }
            luValid = false;
            if (!newton(p.data(), 100, 1e-9)) {
                v = vdc; luValid = false;
                if (!newton(p.data(), 400, 1e-9, true)) {
                    v = vdc; std::vector<double> ps(nvs); bool hok = true;
                    for (int st = 1; st <= 8 && hok; ++st) {
                        const double a = double(st) / 8.0;
                        for (size_t i = 0; i < nvs; ++i) ps[i] = p0v[i] + a * dp[i];
                        luValid = false; hok = newton(ps.data(), 200, 1e-9, true);
                    }
                    if (!hok) ++bad;
                }
            }
            eval(v.data(), cu.data(), J.data());
            for (int q = 0; q < r; ++q) {
                double a2 = 0;
                for (size_t i = 0; i < nvs; ++i) {
                    double e = cu[i] - i0v[i]; for (size_t j = 0; j < nvs; ++j) e -= Gv[i * nvs + j] * dp[j];
                    a2 += tb->RT[size_t(q) * nvs + i] * e;
                }
                Tout[size_t(id) * size_t(r) + size_t(q)] = a2;
            }
        }
        v = vdc; vprev = vdc; vpp = vdc; luValid = false;
        return bad * 1000 <= cells;
    }

    // Compute G_dc = J0 (I + Km J0)^-1 at current vdc/Km
    void tblLocalGain(std::vector<double>& p0out, std::vector<double>& i0out, std::vector<double>& Gout) {
        const size_t nvs = size_t(nv);
        p0out.resize(nvs); i0out.resize(nvs); Gout.assign(nvs * nvs, 0.0);
        std::vector<double> J0(nvs * nvs, 0.0), W(nvs * nvs, 0.0);
        eval(vdc.data(), i0out.data(), J0.data());
        for (size_t i = 0; i < nvs; ++i) {
            double pi = vdc[i]; for (size_t j = 0; j < nvs; ++j) pi += Km[i * nvs + j] * i0out[j];
            p0out[i] = pi;
        }
        for (size_t i = 0; i < nvs; ++i) for (size_t j = 0; j < nvs; ++j) {
            double a = (i == j ? 1.0 : 0.0);
            for (size_t l = 0; l < nvs; ++l) a += Km[i * nvs + l] * J0[l * nvs + j];
            W[i * nvs + j] = a;
        }
        // Solve W^T * G^T = J0^T -> G = J0 * W^-1 via Gauss-Jordan on [W | I]
        std::vector<double> Wi_(nvs * nvs, 0.0);
        for (size_t i = 0; i < nvs; ++i) Wi_[i * nvs + i] = 1.0;
        for (size_t k = 0; k < nvs; ++k) {
            size_t pv = k; double best = std::fabs(W[k * nvs + k]);
            for (size_t i = k + 1; i < nvs; ++i) if (std::fabs(W[i * nvs + k]) > best) { best = std::fabs(W[i * nvs + k]); pv = i; }
            if (pv != k) for (size_t j = 0; j < nvs; ++j) { std::swap(W[k * nvs + j], W[pv * nvs + j]); std::swap(Wi_[k * nvs + j], Wi_[pv * nvs + j]); }
            double d = W[k * nvs + k]; if (std::fabs(d) < 1e-30) d = 1e-30;
            for (size_t j = 0; j < nvs; ++j) { W[k * nvs + j] /= d; Wi_[k * nvs + j] /= d; }
            for (size_t i = 0; i < nvs; ++i) if (i != k) {
                double f = W[i * nvs + k];
                if (f != 0.0) for (size_t j = 0; j < nvs; ++j) { W[i * nvs + j] -= f * W[k * nvs + j]; Wi_[i * nvs + j] -= f * Wi_[k * nvs + j]; }
            }
        }
        for (size_t i = 0; i < nvs; ++i) for (size_t j = 0; j < nvs; ++j) {
            double a = 0.0; for (size_t l = 0; l < nvs; ++l) a += J0[i * nvs + l] * Wi_[l * nvs + j];
            Gout[i * nvs + j] = a;
        }
    }

    // RT-safe: zero allocations, recomputes tblQ/tblA/tblAR/tblY/tblYR from current PU/Pu/Pdc/SU/SN/DU/DN
    void tblBuildMats(const double* p0v, const double* i0v, const double* Gv) noexcept {
        const TableBasis* tb = tblBasis;
        const int N = tblN, k = tblK, r = tblR, n1 = tblN1;
        const size_t N1 = size_t(n1), NS = size_t(ns), nvs = size_t(nv);
        double* P = tblPtmp.data(); double* Z = tblZtmp.data();
        for (size_t i = 0; i < nvs; ++i) { for (size_t j = 0; j < NS; ++j) P[i * N1 + j] = PU[i * NS + j]; P[i * N1 + NS] = Pu[i]; P[i * N1 + NS + 1] = Pdc[i] - p0v[i]; }
        for (size_t i = 0; i < nvs; ++i) for (size_t j = 0; j < N1; ++j) { double a2 = j == NS + 1 ? i0v[i] : 0.0; for (size_t l = 0; l < nvs; ++l) a2 += Gv[i * nvs + l] * P[l * N1 + j]; Z[i * N1 + j] = a2; }
        for (int a = 0; a < k; ++a) for (size_t j = 0; j < N1; ++j) {
            double a2 = j == NS + 1 ? -tb->lo[size_t(a)] : 0.0; for (size_t l = 0; l < nvs; ++l) a2 += tb->W[size_t(a) * nvs + l] * P[l * N1 + j];
            tblQ[size_t(a) * N1 + j] = a2 * (N - 1) / (tb->hi[size_t(a)] - tb->lo[size_t(a)]);
        }
        for (size_t i = 0; i < NS; ++i) {
            for (size_t j = 0; j < N1; ++j) { double a2 = j < NS ? SU[i * NS + j] : j == NS ? Su[i] : Sdc[i]; for (size_t l = 0; l < nvs; ++l) a2 -= SN[i * nvs + l] * Z[l * N1 + j]; tblA[i * N1 + j] = a2; }
            for (size_t q = 0; q < size_t(r); ++q) { double a2 = 0; for (size_t l = 0; l < nvs; ++l) a2 -= SN[i * nvs + l] * tb->R[l * size_t(r) + q]; tblAR[i * size_t(r) + q] = a2; }
        }
        for (size_t j = 0; j < N1; ++j) { double a2 = j < NS ? DU[j] : j == NS ? Du : Ddc; for (size_t l = 0; l < nvs; ++l) a2 -= DN[l] * Z[l * N1 + j]; tblY[j] = a2; }
        for (size_t q = 0; q < size_t(r); ++q) { double a2 = 0; for (size_t l = 0; l < nvs; ++l) a2 -= DN[l] * tb->R[l * size_t(r) + q]; tblYR[q] = a2; }
    }

    // RT-safe: called from setPots() when tblOn is true
    void tblRebindPot() noexcept {
        if (!tblBasis) return;
        if (tblPotGrp >= 0) {
            const auto& slices = tblSlicesRef();
            if (slices.size() < 2) return;
            const double pv = std::min(std::max(pot[size_t(tblPotGrp)], 0.0), 1.0);
            if (std::fabs(pv - tblLastPot) > 1e-5) {
                tblLastPot = pv;
                const double pos = pv * double(slices.size() - 1);
                const size_t i0 = std::min(size_t(pos), slices.size() - 2);
                const double a = pos - double(i0), b = 1.0 - a;
                const auto& s0 = slices[i0]; const auto& s1 = slices[i0 + 1];
                tblT0 = s0.T.data(); tblT1 = s1.T.data(); tblA_slice = a; tblB_slice = b;
                for (size_t i = 0; i < tblP0cur.size(); ++i) { tblP0cur[i] = b * s0.p0[i] + a * s1.p0[i]; tblI0cur[i] = b * s0.i0[i] + a * s1.i0[i]; }
                for (size_t i = 0; i < tblGcur.size(); ++i) tblGcur[i] = b * s0.G[i] + a * s1.G[i];
                for (size_t i = 0; i < sdc.size() && i < s0.sdc.size(); ++i) sdc[i] = b * s0.sdc[i] + a * s1.sdc[i];
            }
            tblBuildMats(tblP0cur.data(), tblI0cur.data(), tblGcur.data());
        } else {
            tblBuildMats(tblBasis->p0.data(), tblBasis->i0.data(), tblBasis->G.data());
        }
        // Absorb quiescent cubic-interpolation residual t(q_dc) into constant column (NS+1) of tblY and tblA
        // so u=0, x=sdc is an exact fixed point (zero startup transient / silence floor, zero hot-loop cost).
        const int N = tblN, k = tblK, r = tblR, n1 = tblN1, nss = ns;
        const bool potBlend = (tblPotGrp >= 0);
        const double* __restrict T = potBlend ? tblT0 : tblOwnRef().data();
        const double* __restrict T1 = potBlend ? tblT1 : nullptr;
        if (T && (!potBlend || T1) && N >= 4 && k >= 1 && k <= 3 && r >= 1 && r <= 8 && int(sdc.size()) == nss) {
            int ix[3] = {0, 0, 0}; double w[3][4] = {};
            const double* __restrict pQ = tblQ.data();
            bool okDc = true;
            for (int a = 0; a < k; ++a) {
                const double* __restrict qr = pQ + size_t(a) * size_t(n1);
                double q = qr[size_t(nss + 1)];
                for (int j = 0; j < nss; ++j) q += qr[j] * sdc[size_t(j)];
                if (!(q > -1e9 && q < 1e9)) { okDc = false; break; }
                const double qc = std::min(std::max(q, 0.0), double(N - 1));
                const int z = std::min(std::max(int(qc), 1), N - 3); const double d = qc - z;
                ix[a] = z - 1;
                const double dm1 = d - 1.0, dm2 = d - 2.0, dp1 = d + 1.0;
                w[a][0] = (-1.0 / 6.0) * d * dm1 * dm2;
                w[a][1] = 0.5 * dp1 * dm1 * dm2;
                w[a][2] = -0.5 * dp1 * d * dm2;
                w[a][3] = (1.0 / 6.0) * dp1 * d * dm1;
            }
            if (okDc) {
                double tdc[8] = {};
                auto accNode = [&](size_t off, double ww) noexcept {
                    const double* c0 = T + off;
                    if (potBlend) {
                        const double* c1 = T1 + off;
                        const double wa = ww * tblA_slice, wb = ww * tblB_slice;
                        for (int q = 0; q < r; ++q) tdc[q] += wb * c0[q] + wa * c1[q];
                    } else {
                        for (int q = 0; q < r; ++q) tdc[q] += ww * c0[q];
                    }
                };
                if (k == 1) { for (int e = 0; e < 4; ++e) accNode(size_t(ix[0] + e) * size_t(r), w[0][e]); }
                else if (k == 2) { for (int d = 0; d < 4; ++d) for (int e = 0; e < 4; ++e) accNode((size_t(ix[0] + d) * size_t(N) + size_t(ix[1] + e)) * size_t(r), w[0][d] * w[1][e]); }
                else for (int d = 0; d < 4; ++d) for (int e = 0; e < 4; ++e) { const double w2 = w[0][d] * w[1][e]; for (int g = 0; g < 4; ++g) accNode(((size_t(ix[0] + d) * size_t(N) + size_t(ix[1] + e)) * size_t(N) + size_t(ix[2] + g)) * size_t(r), w2 * w[2][g]); }
                if (tblPotGrp < 0 || std::fabs(ydc) < 1e-6) {
                    double y0 = tblY[size_t(nss + 1)];
                    for (int j = 0; j < nss; ++j) y0 += tblY[size_t(j)] * sdc[size_t(j)];
                    for (int q = 0; q < r; ++q) y0 += tblYR[size_t(q)] * tdc[q];
                    tblY[size_t(nss + 1)] += ydc - y0;
                } else {
                    double dy = 0.0; for (int q = 0; q < r; ++q) dy += tblYR[size_t(q)] * tdc[q];
                    tblY[size_t(nss + 1)] -= dy;
                }
                for (int i = 0; i < nss; ++i) {
                    const double* __restrict ar = tblA.data() + size_t(i) * size_t(n1);
                    double s0 = ar[size_t(nss + 1)];
                    for (int j = 0; j < nss; ++j) s0 += ar[j] * sdc[size_t(j)];
                    for (int q = 0; q < r; ++q) s0 += tblAR[size_t(i) * size_t(r) + size_t(q)] * tdc[q];
                    tblA[size_t(i) * size_t(n1) + size_t(nss + 1)] += sdc[size_t(i)] - s0;
                }
            }
        }
    }

    // ---- deterministic binary disk cache for port tables (gmk_tbl_v1, off-thread prepare() only) ----
    struct TblHash128 {
        uint64_t h1 = 0xcbf29ce484222325ULL;
        uint64_t h2 = 0x84222325cbf29ce4ULL;
        void mixBytes(const void* data, size_t len) noexcept {
            const uint8_t* p = static_cast<const uint8_t*>(data);
            for (size_t i = 0; i < len; ++i) {
                h1 ^= uint64_t(p[i]);
                h1 *= 0x100000001b3ULL;
                h2 ^= uint64_t(p[i]) + 0x9e3779b97f4a7c15ULL + (h2 << 6) + (h2 >> 2);
                h2 *= 0x100000001b3ULL;
            }
        }
        template <typename T>
        void mixPod(const T& v_) noexcept { mixBytes(&v_, sizeof(T)); }
        void mixDoubles(const std::vector<double>& v_) noexcept {
            const uint64_t n_ = uint64_t(v_.size());
            mixPod(n_);
            if (!v_.empty()) mixBytes(v_.data(), v_.size() * sizeof(double));
        }
        void mixInts(const std::vector<int>& v_) noexcept {
            const uint64_t n_ = uint64_t(v_.size());
            mixPod(n_);
            if (!v_.empty()) mixBytes(v_.data(), v_.size() * sizeof(int));
        }
        void mixTrips(const std::vector<Trip>& v_) noexcept {
            const uint64_t n_ = uint64_t(v_.size());
            mixPod(n_);
            for (const auto& tr : v_) { mixPod(tr.r); mixPod(tr.c); mixPod(tr.v); }
        }
    };

    static uint64_t tblFastHash64(const uint8_t* data, size_t len) noexcept {
        uint64_t h = 0xcbf29ce484222325ULL ^ uint64_t(len);
        size_t i = 0;
        for (; i + 8 <= len; i += 8) {
            uint64_t w = 0;
            std::memcpy(&w, data + i, 8);
            h ^= w;
            h *= 0x100000001b3ULL;
        }
        for (; i < len; ++i) {
            h ^= uint64_t(data[i]);
            h *= 0x100000001b3ULL;
        }
        return h;
    }

    static std::shared_ptr<const TblCacheEntry> tblMemLookup(uint64_t kLo, uint64_t kHi) {
        auto& mtx = tblMemMutex();
        auto& mp = tblMemMap();
        std::lock_guard<std::mutex> lk(mtx);
        const uint64_t hk = kLo ^ (kHi * 0x9e3779b97f4a7c15ULL);
        auto it = mp.find(hk);
        if (it != mp.end() && it->second && it->second->kLo == kLo && it->second->kHi == kHi) return it->second;
        return {};
    }

    static void tblMemStore(const std::shared_ptr<const TblCacheEntry>& e) {
        if (!e) return;
        auto& mtx = tblMemMutex();
        auto& mp = tblMemMap();
        std::lock_guard<std::mutex> lk(mtx);
        const uint64_t hk = e->kLo ^ (e->kHi * 0x9e3779b97f4a7c15ULL);
        mp[hk] = e;
    }

    static std::mutex& tblMemMutex() { static std::mutex m; return m; }
    static std::unordered_map<uint64_t, std::shared_ptr<const TblCacheEntry>>& tblMemMap() {
        static std::unordered_map<uint64_t, std::shared_ptr<const TblCacheEntry>> mp;
        return mp;
    }

    static void tblMkdirOne(const std::string& dir) noexcept {
        if (dir.empty()) return;
#if defined(_WIN32)
        (void)_mkdir(dir.c_str());
#else
        (void)mkdir(dir.c_str(), 0755);
#endif
    }

    static std::string tblCachePath(uint64_t kLo, uint64_t kHi) {
#if defined(_MSC_VER)
#pragma warning(push)
#pragma warning(disable: 4996)
#endif
        const char* en = std::getenv("GMK_TBL_CACHE");
        if (en && (std::strcmp(en, "0") == 0 || std::strcmp(en, "off") == 0 || std::strcmp(en, "false") == 0)) return {};
        std::string base;
        if (const char* ov = std::getenv("GMK_TBL_CACHE_DIR"); ov && ov[0]) {
            base = ov;
        } else {
#if defined(_WIN32)
            const char* la = std::getenv("LOCALAPPDATA");
            if (!la || !la[0]) la = std::getenv("TEMP");
            if (!la || !la[0]) return {};
            base = std::string(la) + "\\gmk_tbl_cache";
#else
            const char* xdg = std::getenv("XDG_CACHE_HOME");
            if (xdg && xdg[0]) {
                base = std::string(xdg) + "/gmk_tbl_cache";
            } else if (const char* home = std::getenv("HOME"); home && home[0]) {
                std::string pcache = std::string(home) + "/.cache";
                tblMkdirOne(pcache);
                base = pcache + "/gmk_tbl_cache";
            } else {
                base = "/tmp/gmk_tbl_cache";
            }
#endif
        }
#if defined(_MSC_VER)
#pragma warning(pop)
#endif
        tblMkdirOne(base);
        char fn[64];
        std::snprintf(fn, sizeof(fn), "tbl_%016llx_%016llx.gmk1",
                      static_cast<unsigned long long>(kLo),
                      static_cast<unsigned long long>(kHi));
#if defined(_WIN32)
        return base + "\\" + fn;
#else
        return base + "/" + fn;
#endif
    }

    void tblComputeCacheKey(const TableBasis* tb, int nlGrp, int nSlices, uint64_t& kLo, uint64_t& kHi) const noexcept {
        TblHash128 h;
        const char tag[] = "gmk_tbl_v1";
        h.mixBytes(tag, sizeof(tag) - 1);
        const uint32_t dmask = uint32_t(GMK_DEV_MASK);
        const double ntol = double(GMK_DK_NEWTON_TOL);
        h.mixPod(dmask); h.mixPod(ntol); h.mixPod(c->gshift);
        h.mixPod(fs); h.mixPod(tb->N); h.mixPod(tb->k); h.mixPod(tb->r);
        h.mixPod(ns); h.mixPod(nv); h.mixPod(nlGrp); h.mixPod(nSlices);
        h.mixPod(tb->fs);
        h.mixDoubles(tb->p0); h.mixDoubles(tb->i0); h.mixDoubles(tb->B);
        h.mixDoubles(tb->W);  h.mixDoubles(tb->G);  h.mixDoubles(tb->R);
        h.mixDoubles(tb->RT); h.mixDoubles(tb->lo); h.mixDoubles(tb->hi);
        const uint64_t ndev = uint64_t(c->dev.size());
        h.mixPod(ndev);
        for (const auto& d : c->dev) {
            h.mixPod(d.kind); h.mixPod(d.k);
            h.mixBytes(d.p, sizeof(d.p));
            h.mixInts(d.wpos); h.mixDoubles(d.wratio);
        }
        if (nlGrp < 0) {
            h.mixDoubles(Km);
            h.mixDoubles(vdc);
        } else {
            h.mixPod(c->M); h.mixPod(c->npotgroups);
            h.mixTrips(c->G0); h.mixTrips(c->U); h.mixTrips(c->Q);
            h.mixTrips(c->Nv); h.mixTrips(c->Ni);
            h.mixTrips(c->bu); h.mixTrips(c->bdc); h.mixTrips(c->d);
            const uint64_t np = uint64_t(c->pots.size());
            h.mixPod(np);
            for (const auto& p_ : c->pots) {
                h.mixPod(p_.a); h.mixPod(p_.b); h.mixPod(p_.tot); h.mixPod(p_.hi); h.mixPod(p_.group);
            }
            const uint64_t ncur = uint64_t(pot.size());
            h.mixPod(ncur);
            for (size_t g = 0; g < pot.size(); ++g) {
                const double pv = (int(g) == nlGrp) ? 0.0 : pot[g];
                h.mixPod(pv);
            }
        }
        kLo = h.h1; kHi = h.h2;
    }

    struct TblCacheHeader {
        uint32_t magic;
        uint32_t version;
        uint64_t keyLo;
        uint64_t keyHi;
        uint64_t payloadHash;
        uint32_t flags;     // bit 0: isPotSlices, bit 1: gateFailed
        uint32_t nSlices;
    };

    static bool tblCacheLoad(const std::string& path, uint64_t kLo, uint64_t kHi, int nlGrp, int nSlices,
                             size_t expectedCellsR, std::vector<double>& ownOut, std::vector<PotSlice>& slicesOut,
                             bool& gateFailedOut) {
        if (path.empty()) return false;
#if defined(_MSC_VER)
#pragma warning(push)
#pragma warning(disable: 4996)
#endif
        FILE* f = std::fopen(path.c_str(), "rb");
#if defined(_MSC_VER)
#pragma warning(pop)
#endif
        if (!f) return false;
        TblCacheHeader hdr{};
        if (std::fread(&hdr, sizeof(hdr), 1, f) != 1) { std::fclose(f); return false; }
        if (hdr.magic != 0x314C4254u || hdr.version != 2u || hdr.keyLo != kLo || hdr.keyHi != kHi) { std::fclose(f); return false; }
        const bool isSlices = (hdr.flags & 1u) != 0u;
        const bool gFail = (hdr.flags & 2u) != 0u;
        if (isSlices != (nlGrp >= 0)) { std::fclose(f); return false; }
        if (gFail) {
            std::fclose(f);
            gateFailedOut = true;
            return true;
        }
        if (std::fseek(f, 0, SEEK_END) != 0) { std::fclose(f); return false; }
        const long fsz = std::ftell(f);
        if (fsz < long(sizeof(hdr))) { std::fclose(f); return false; }
        const size_t payLen = size_t(fsz) - sizeof(hdr);
        if (std::fseek(f, long(sizeof(hdr)), SEEK_SET) != 0) { std::fclose(f); return false; }
        std::vector<uint8_t> buf(payLen);
        if (payLen > 0 && std::fread(buf.data(), 1, payLen, f) != payLen) { std::fclose(f); return false; }
        std::fclose(f);
        const uint64_t ph = buf.empty() ? 0xcbf29ce484222325ULL : tblFastHash64(buf.data(), buf.size());
        if (ph != hdr.payloadHash) return false;

        size_t pos = 0;
        auto readVec = [&](std::vector<double>& out) -> bool {
            if (pos + sizeof(uint64_t) > buf.size()) return false;
            uint64_t cnt = 0;
            std::memcpy(&cnt, buf.data() + pos, sizeof(cnt));
            pos += sizeof(cnt);
            if (cnt > (1ULL << 28)) return false;
            const size_t bytes = size_t(cnt) * sizeof(double);
            if (pos + bytes > buf.size()) return false;
            out.resize(size_t(cnt));
            if (bytes > 0) std::memcpy(out.data(), buf.data() + pos, bytes);
            pos += bytes;
            return true;
        };

        gateFailedOut = false;
        if (!isSlices) {
            std::vector<double> tmp;
            if (!readVec(tmp) || tmp.size() != expectedCellsR || pos != buf.size()) return false;
            ownOut = std::move(tmp);
            return true;
        }
        if (int(hdr.nSlices) != nSlices || nSlices < 2) return false;
        std::vector<PotSlice> tmp(static_cast<size_t>(nSlices));
        for (int m = 0; m < nSlices; ++m) {
            if (!readVec(tmp[size_t(m)].T) || tmp[size_t(m)].T.size() != expectedCellsR) return false;
            if (!readVec(tmp[size_t(m)].p0)) return false;
            if (!readVec(tmp[size_t(m)].i0)) return false;
            if (!readVec(tmp[size_t(m)].G)) return false;
            if (!readVec(tmp[size_t(m)].sdc)) return false;
        }
        if (pos != buf.size()) return false;
        slicesOut = std::move(tmp);
        return true;
    }

    static void tblCacheSave(const std::string& path, uint64_t kLo, uint64_t kHi, int nlGrp,
                             const std::vector<double>& ownIn, const std::vector<PotSlice>& slicesIn,
                             bool gateFailedIn) {
        if (path.empty()) return;
        std::vector<uint8_t> buf;
        auto writeVec = [&](const std::vector<double>& v_) {
            const uint64_t cnt = uint64_t(v_.size());
            const size_t o = buf.size();
            const size_t bytes = v_.size() * sizeof(double);
            buf.resize(o + sizeof(cnt) + bytes);
            std::memcpy(buf.data() + o, &cnt, sizeof(cnt));
            if (bytes > 0) std::memcpy(buf.data() + o + sizeof(cnt), v_.data(), bytes);
        };
        if (!gateFailedIn) {
            if (nlGrp < 0) {
                writeVec(ownIn);
            } else {
                for (const auto& sl : slicesIn) {
                    writeVec(sl.T); writeVec(sl.p0); writeVec(sl.i0); writeVec(sl.G); writeVec(sl.sdc);
                }
            }
        }
        const uint64_t ph = buf.empty() ? 0xcbf29ce484222325ULL : tblFastHash64(buf.data(), buf.size());
        TblCacheHeader hdr{};
        hdr.magic = 0x314C4254u;
        hdr.version = 2u;
        hdr.keyLo = kLo;
        hdr.keyHi = kHi;
        hdr.payloadHash = ph;
        hdr.flags = (nlGrp >= 0 ? 1u : 0u) | (gateFailedIn ? 2u : 0u);
        hdr.nSlices = (nlGrp >= 0 && !gateFailedIn) ? uint32_t(slicesIn.size()) : 0u;

        static std::atomic<uint64_t> sTmpSeq{0};
        const uint64_t seq = sTmpSeq.fetch_add(1, std::memory_order_relaxed);
#if defined(_WIN32)
        const int pid = _getpid();
#else
        const int pid = int(getpid());
#endif
        char suf[48];
        std::snprintf(suf, sizeof(suf), ".tmp.%d.%llu", pid, static_cast<unsigned long long>(seq));
        const std::string tmpPath = path + suf;
#if defined(_MSC_VER)
#pragma warning(push)
#pragma warning(disable: 4996)
#endif
        FILE* f = std::fopen(tmpPath.c_str(), "wb");
#if defined(_MSC_VER)
#pragma warning(pop)
#endif
        if (!f) return;
        bool ok = (std::fwrite(&hdr, sizeof(hdr), 1, f) == 1);
        if (ok && !buf.empty()) ok = (std::fwrite(buf.data(), 1, buf.size(), f) == buf.size());
        if (std::fclose(f) != 0) ok = false;
        if (!ok) { std::remove(tmpPath.c_str()); return; }
        if (std::rename(tmpPath.c_str(), path.c_str()) != 0) {
#if defined(_WIN32)
            std::remove(path.c_str());
            if (std::rename(tmpPath.c_str(), path.c_str()) != 0) std::remove(tmpPath.c_str());
#else
            std::remove(tmpPath.c_str());
#endif
        }
    }

    void tblSetup() {
        tblOn = false; tblGateFailed = false; tblOwn.clear(); tblPotSlices.clear(); tblMemEntry.reset(); tblSrc = nullptr; tblS.clear();
        tblBasis = nullptr; tblPotGrp = -1; tblLastPot = -1.0; tblT0 = nullptr; tblT1 = nullptr; tblA_slice = 0.0; tblB_slice = 1.0;
        if (!c || hasChain || c->tables.empty() || nv <= 0 || !dcok) return;
        // A table maps port sources -> currents and has no memory: OPTO (envelope p[10]), CORE with HYST (p[4]) and the Chan core step in advanceDevices(), so they stay on Newton.
        for (const auto& d : dev) if (d.kind == 6 || d.kind == 12 || (d.kind == 2 && d.p[3] > 0.0)) return;
        {
            const Model* sr = tblShare;
            while (sr && sr->tblSrc) sr = sr->tblSrc;
            if (sr && sr->c == c && sr->fs == fs && sr->tblGateFailed) { tblGateFailed = true; return; }
        }
        const TableBasis* tb = nullptr;
        for (const auto& b : c->tables) if (std::fabs(b.fs - fs) <= 1e-4 * fs && int(b.p0.size()) == nv) { tb = &b; break; }
        if (!tb || tb->k < 1 || tb->k > 3 || tb->N < 8 || tb->r < 1 || tb->r > 8) return;
        const int N = tb->N, k = tb->k, r = tb->r, n1 = ns + 2;
        const size_t nvs = size_t(nv);
        if (tb->B.size() != nvs * size_t(k) || tb->W.size() != nvs * size_t(k) || tb->G.size() != nvs * nvs || tb->R.size() != nvs * size_t(r)
            || tb->RT.size() != nvs * size_t(r) || tb->i0.size() != nvs || tb->lo.size() != size_t(k) || tb->hi.size() != size_t(k)) return;

        // Detect which pot groups (if any) affect Km or Pdc
        int nlGrp = -1, nNlGrps = 0;
        if (!c->pots.empty()) {
            std::vector<int> grps;
            for (const auto& p : c->pots) if (std::find(grps.begin(), grps.end(), p.group) == grps.end()) grps.push_back(p.group);
            std::vector<double> potSave = pot, kmSave = Km;
            double kmNorm = 1.0; for (double v_ : kmSave) kmNorm = std::max(kmNorm, std::fabs(v_));
            rebuild(0.0); std::vector<double> kmDcSave = Km, pdcDcSave = Pdc;
            double kmDcNorm = 1.0; for (double v_ : kmDcSave) kmDcNorm = std::max(kmDcNorm, std::fabs(v_));
            double pdcDcNorm = 1.0; for (double v_ : pdcDcSave) pdcDcNorm = std::max(pdcDcNorm, std::fabs(v_));
            for (int g : grps) {
                pot = potSave; pot[size_t(g)] = (potSave[size_t(g)] > 0.5 ? 0.05 : 0.95);
                rebuild(2 * fs);
                double dKm = 0.0; for (size_t i = 0; i < kmSave.size(); ++i) dKm = std::max(dKm, std::fabs(Km[i] - kmSave[i]));
                rebuild(0.0);
                double dKmDc = 0.0; for (size_t i = 0; i < kmDcSave.size(); ++i) dKmDc = std::max(dKmDc, std::fabs(Km[i] - kmDcSave[i]));
                double dPdcDc = 0.0; for (size_t i = 0; i < pdcDcSave.size(); ++i) dPdcDc = std::max(dPdcDc, std::fabs(Pdc[i] - pdcDcSave[i]));
                if (dKm > 1e-4 * kmNorm || dKmDc > 1e-4 * kmDcNorm || dPdcDc > 1e-4 * pdcDcNorm) { nlGrp = g; ++nNlGrps; }
            }
            pot = potSave; rebuild(2 * fs);
            if (nNlGrps > 1) return;                                       // 2+ nonlinear pots in one stage: stay on Newton
        }
        tblPotGrp = nlGrp;

        size_t npts = 1; for (int i = 0; i < k; ++i) npts *= size_t(N);
        const int nSlices = (nlGrp >= 0) ? ((npts > 131072) ? 3 : kPotSlices) : 0;
        const size_t expectedCellsR = npts * size_t(r);
        uint64_t cacheKeyLo = 0, cacheKeyHi = 0;
        std::string cachePath;
        bool tblFromCache = false;

        const Model* shareRoot = tblShare;
        while (shareRoot && shareRoot->tblSrc) shareRoot = shareRoot->tblSrc;
        if (shareRoot && shareRoot->c == c && shareRoot->fs == fs && shareRoot->tblN == N && shareRoot->tblK == k && shareRoot->tblR == r && shareRoot->tblPotGrp == nlGrp && (nlGrp >= 0 ? !shareRoot->tblSlicesRef().empty() : !shareRoot->tblOwnRef().empty())) {
            tblSrc = shareRoot;
        } else {
            tblComputeCacheKey(tb, nlGrp, nSlices, cacheKeyLo, cacheKeyHi);
            cachePath = tblCachePath(cacheKeyLo, cacheKeyHi);
            bool cachedGateFail = false;
            std::shared_ptr<const TblCacheEntry> memHit = cachePath.empty() ? nullptr : tblMemLookup(cacheKeyLo, cacheKeyHi);
            if (memHit) {
                if (memHit->gateFailed) { tblGateFailed = true; return; }
                tblMemEntry = std::move(memHit);
                tblFromCache = true;
            } else if (tblCacheLoad(cachePath, cacheKeyLo, cacheKeyHi, nlGrp, nSlices, expectedCellsR, tblOwn, tblPotSlices, cachedGateFail)) {
                std::shared_ptr<TblCacheEntry> e(new TblCacheEntry());
                e->kLo = cacheKeyLo; e->kHi = cacheKeyHi; e->gateFailed = cachedGateFail;
                if (!cachedGateFail) { e->own = std::move(tblOwn); e->slices = std::move(tblPotSlices); }
                tblMemStore(e);
                if (cachedGateFail) { tblGateFailed = true; return; }
                tblMemEntry = std::move(e);
                tblFromCache = true;
            } else if (nlGrp >= 0) {
                std::vector<double> potSave = pot;
                tblPotSlices.resize(size_t(nSlices));
                bool allOk = true;
                for (int m = 0; m < nSlices; ++m) {
                    pot = potSave;
                    pot[size_t(nlGrp)] = double(m) / double(nSlices - 1);
                    if (!dc()) { allOk = false; break; }
                    tblLocalGain(tblPotSlices[size_t(m)].p0, tblPotSlices[size_t(m)].i0, tblPotSlices[size_t(m)].G);
                    tblPotSlices[size_t(m)].sdc = sdc;
                    if (!tblSolveGrid(tb, tblPotSlices[size_t(m)].p0.data(), tblPotSlices[size_t(m)].i0.data(), tblPotSlices[size_t(m)].G.data(), tblPotSlices[size_t(m)].T)) {
                        allOk = false; break;
                    }
                }
                pot = potSave; dcok = dc(); precomputeSmwAnchors();
                if (!allOk || !dcok) { tblPotSlices.clear(); return; }
            } else {
                if (!tblSolveGrid(tb, tb->p0.data(), tb->i0.data(), tb->G.data(), tblOwn)) { tblOwn.clear(); return; }
                if (!cachePath.empty()) {
                    tblCacheSave(cachePath, cacheKeyLo, cacheKeyHi, nlGrp, tblOwn, tblPotSlices, false);
                    std::shared_ptr<TblCacheEntry> e(new TblCacheEntry());
                    e->kLo = cacheKeyLo; e->kHi = cacheKeyHi; e->own = std::move(tblOwn);
                    tblMemStore(e);
                    tblMemEntry = std::move(e);
                }
            }
        }

        tblBasis = tb; tblN = N; tblK = k; tblR = r; tblN1 = n1; tblClip = 0;
        const size_t N1 = size_t(n1), NS = size_t(ns);
        tblPtmp.assign(nvs * N1, 0.0); tblZtmp.assign(nvs * N1, 0.0);
        tblP0cur.assign(nvs, 0.0); tblI0cur.assign(nvs, 0.0); tblGcur.assign(nvs * nvs, 0.0);
        tblQ.assign(size_t(k) * N1, 0.0); tblA.assign(NS * N1, 0.0); tblAR.assign(NS * size_t(r), 0.0); tblY.assign(N1, 0.0); tblYR.assign(size_t(r), 0.0);
        if (n1 > kMaxTblN1) { tblS.assign(N1, 0.0); tblS2.assign(N1, 0.0); }
        tblLastPot = -1.0;
        tblRebindPot();
        tblOn = true; tblInit();
        // Mid-slice accuracy gate for nonlinear-pot stages: if linear slice interpolation
        // midway between two pot slices deviates > -40 dB from exact Newton, disable table
        // so this stage stays on exact Newton while fixed/linear-pot stages stay on tables.
        if (nlGrp >= 0 && !tblSrc && !tblFromCache && tblPotSlices.size() >= 2) {
            const std::vector<double> potSave = pot, sSave = s, vSave = v, vpSave = vprev, vppSave = vpp;
            const long sampSave = samples, itSave = iters, failSave = fails, maxitSave = maxit, clipSave = tblClip;
            const size_t nInt = tblPotSlices.size() - 1;
            bool gateFail = false;
            for (size_t mi = 0; mi < nInt && !gateFail; ++mi) {
                pot[size_t(nlGrp)] = (double(mi) + 0.5) / double(nInt);
                if (dc()) {
                    const int nTest = 256, nSkip = 64;
                    const double amp = 0.1, w0 = 2.0 * 3.14159265358979323846 * 1000.0 / fs;
                    double yRef[256], yTbl[256];
                    for (int n = 0; n < nTest; ++n) yRef[n] = processFullNewton(amp * std::sin(w0 * double(n)));
                    tblLastPot = -1.0;
                    tblRebindPot();
                    tblInit();
                    for (int n = 0; n < nTest; ++n) yTbl[n] = tblProcess(amp * std::sin(w0 * double(n)));
                    double mRef = 0.0, mTbl = 0.0;
                    for (int n = nSkip; n < nTest; ++n) { mRef += yRef[n]; mTbl += yTbl[n]; }
                    mRef /= double(nTest - nSkip); mTbl /= double(nTest - nSkip);
                    double pRef = 0.0, pErr = 0.0;
                    for (int n = nSkip; n < nTest; ++n) {
                        const double r0 = yRef[n] - mRef, e0 = (yTbl[n] - mTbl) - r0;
                        pRef += r0 * r0; pErr += e0 * e0;
                    }
                    if (pRef > 1e-18 && pErr > 1e-4 * pRef) gateFail = true;
                }
            }
            if (gateFail) {
                if (!cachePath.empty()) {
                    tblCacheSave(cachePath, cacheKeyLo, cacheKeyHi, nlGrp, tblOwn, tblPotSlices, true);
                    std::shared_ptr<TblCacheEntry> e(new TblCacheEntry());
                    e->kLo = cacheKeyLo; e->kHi = cacheKeyHi; e->gateFailed = true;
                    tblMemStore(e);
                }
                tblOn = false; tblGateFailed = true; tblOwn.clear(); tblPotSlices.clear(); tblMemEntry.reset();
                tblSrc = nullptr; tblBasis = nullptr; tblPotGrp = -1; tblLastPot = -1.0; tblT0 = nullptr; tblT1 = nullptr;
            } else if (!cachePath.empty()) {
                tblCacheSave(cachePath, cacheKeyLo, cacheKeyHi, nlGrp, tblOwn, tblPotSlices, false);
                std::shared_ptr<TblCacheEntry> e(new TblCacheEntry());
                e->kLo = cacheKeyLo; e->kHi = cacheKeyHi; e->slices = std::move(tblPotSlices);
                tblMemStore(e);
                tblMemEntry = std::move(e);
            }
            pot = potSave;
            dcok = dc();
            precomputeSmwAnchors();
            s = sSave; v = vSave; vprev = vpSave; vpp = vppSave;
            samples = sampSave; iters = itSave; fails = failSave; maxit = maxitSave; tblClip = clipSave;
            if (tblOn) { tblLastPot = -1.0; tblRebindPot(); tblInit(); }
        }
    }

    template <int R>
    static inline void tblInterpR(const double* __restrict T, int N, int k, const int ix[3], const double w[3][4], double t[8]) noexcept {
        double acc[R] = {};
        if (k == 1) {
            for (int e = 0; e < 4; ++e) {
                const double ww = w[0][e];
                const double* __restrict c1 = T + size_t(ix[0] + e) * size_t(R);
                for (int q = 0; q < R; ++q) acc[q] += ww * c1[q];
            }
        } else if (k == 2) {
            for (int d = 0; d < 4; ++d) {
                const size_t r0 = size_t(ix[0] + d) * size_t(N);
                for (int e = 0; e < 4; ++e) {
                    const double ww = w[0][d] * w[1][e];
                    const double* __restrict c1 = T + (r0 + size_t(ix[1] + e)) * size_t(R);
                    for (int q = 0; q < R; ++q) acc[q] += ww * c1[q];
                }
            }
        } else {
            for (int d = 0; d < 4; ++d) {
                const size_t r0 = size_t(ix[0] + d) * size_t(N);
                for (int e = 0; e < 4; ++e) {
                    const double w2 = w[0][d] * w[1][e];
                    const size_t r1 = (r0 + size_t(ix[1] + e)) * size_t(N);
                    for (int g = 0; g < 4; ++g) {
                        const double ww = w2 * w[2][g];
                        const double* __restrict c1 = T + (r1 + size_t(ix[2] + g)) * size_t(R);
                        for (int q = 0; q < R; ++q) acc[q] += ww * c1[q];
                    }
                }
            }
        }
        for (int q = 0; q < R; ++q) t[q] = acc[q];
    }

    template <int R>
    static inline void tblInterpR2(const double* __restrict T0, const double* __restrict T1, double a, double b, int N, int k, const int ix[3], const double w[3][4], double t[8]) noexcept {
        double acc0[R] = {}, acc1[R] = {};
        if (k == 1) {
            for (int e = 0; e < 4; ++e) {
                const double ww = w[0][e];
                const size_t off = size_t(ix[0] + e) * size_t(R);
                const double* __restrict c0 = T0 + off;
                const double* __restrict c1 = T1 + off;
                for (int q = 0; q < R; ++q) { acc0[q] += ww * c0[q]; acc1[q] += ww * c1[q]; }
            }
        } else if (k == 2) {
            for (int d = 0; d < 4; ++d) {
                const size_t r0 = size_t(ix[0] + d) * size_t(N);
                for (int e = 0; e < 4; ++e) {
                    const double ww = w[0][d] * w[1][e];
                    const size_t off = (r0 + size_t(ix[1] + e)) * size_t(R);
                    const double* __restrict c0 = T0 + off;
                    const double* __restrict c1 = T1 + off;
                    for (int q = 0; q < R; ++q) { acc0[q] += ww * c0[q]; acc1[q] += ww * c1[q]; }
                }
            }
        } else {
            for (int d = 0; d < 4; ++d) {
                const size_t r0 = size_t(ix[0] + d) * size_t(N);
                for (int e = 0; e < 4; ++e) {
                    const double w2 = w[0][d] * w[1][e];
                    const size_t r1 = (r0 + size_t(ix[1] + e)) * size_t(N);
                    for (int g = 0; g < 4; ++g) {
                        const double ww = w2 * w[2][g];
                        const size_t off = (r1 + size_t(ix[2] + g)) * size_t(R);
                        const double* __restrict c0 = T0 + off;
                        const double* __restrict c1 = T1 + off;
                        for (int q = 0; q < R; ++q) { acc0[q] += ww * c0[q]; acc1[q] += ww * c1[q]; }
                    }
                }
            }
        }
        for (int q = 0; q < R; ++q) t[q] = b * acc0[q] + a * acc1[q];
    }

    static inline double dotS(const double* __restrict a, const double* __restrict b, int n) noexcept {
        double s = 0.0;
        for (int i = 0; i < n; ++i) s += a[i] * b[i];
        return s;
    }

    inline double tblProcess(double u) noexcept {
        if (!(std::fabs(u) < kMaxIn)) { ++samples; ++fails; return 0.0; }
        const int N = tblN, k = tblK, r = tblR, n1 = tblN1, nss = ns;
        const bool useBuf = (n1 <= kMaxTblN1);
        double* __restrict x = useBuf ? tblSbuf[tblCur] : tblS.data();
        x[nss] = u;
        int ix[3] = {0, 0, 0}; double w[3][4] = {};
        const double* __restrict pQ = tblQ.data();
        for (int a = 0; a < k; ++a) {
            const double q = dotS(pQ + size_t(a) * size_t(n1), x, n1);
            if (!(q > -1e9 && q < 1e9)) { ++fails; ++samples; tblInit(); return 0.0; }
            if (q < 0.0 || q > double(N - 1)) {
                ++tblClip;
                for (int i = 0; i < nss; ++i) s[size_t(i)] = x[i];
                const double y = processFullNewton(u);
                double* __restrict x2 = useBuf ? tblSbuf[tblCur ^ 1] : tblS2.data();
                for (int i = 0; i < nss; ++i) x2[i] = s[size_t(i)];
                x2[nss + 1] = 1.0;
                if (useBuf) tblCur ^= 1; else std::swap(tblS, tblS2);
                return y;
            }
            const int z = std::min(std::max(int(q), 1), N - 3); const double d = q - z;
            ix[a] = z - 1;
            const double dm1 = d - 1.0, dm2 = d - 2.0, dp1 = d + 1.0;
            w[a][0] = (-1.0 / 6.0) * d * dm1 * dm2;
            w[a][1] = 0.5 * dp1 * dm1 * dm2;
            w[a][2] = -0.5 * dp1 * d * dm2;
            w[a][3] = (1.0 / 6.0) * dp1 * d * dm1;
        }
        double t[8] = {};
        if (tblPotGrp >= 0) {
            switch (r) {
                case 1: tblInterpR2<1>(tblT0, tblT1, tblA_slice, tblB_slice, N, k, ix, w, t); break;
                case 2: tblInterpR2<2>(tblT0, tblT1, tblA_slice, tblB_slice, N, k, ix, w, t); break;
                case 3: tblInterpR2<3>(tblT0, tblT1, tblA_slice, tblB_slice, N, k, ix, w, t); break;
                case 4: tblInterpR2<4>(tblT0, tblT1, tblA_slice, tblB_slice, N, k, ix, w, t); break;
                default: {
                    auto accN = [&](size_t off, double ww) noexcept {
                        const double wa = ww * tblA_slice, wb = ww * tblB_slice;
                        const double* c0 = tblT0 + off; const double* c1 = tblT1 + off;
                        for (int q = 0; q < r; ++q) t[q] += wb * c0[q] + wa * c1[q];
                    };
                    if (k == 1) { for (int e = 0; e < 4; ++e) accN(size_t(ix[0] + e) * size_t(r), w[0][e]); }
                    else if (k == 2) { for (int d = 0; d < 4; ++d) for (int e = 0; e < 4; ++e) accN((size_t(ix[0] + d) * size_t(N) + size_t(ix[1] + e)) * size_t(r), w[0][d] * w[1][e]); }
                    else for (int d = 0; d < 4; ++d) for (int e = 0; e < 4; ++e) { const double w2 = w[0][d] * w[1][e]; for (int g = 0; g < 4; ++g) accN(((size_t(ix[0] + d) * size_t(N) + size_t(ix[1] + e)) * size_t(N) + size_t(ix[2] + g)) * size_t(r), w2 * w[2][g]); }
                    break;
                }
            }
        } else {
            const double* __restrict T = tblOwnRef().data();
            switch (r) {
                case 1: tblInterpR<1>(T, N, k, ix, w, t); break;
                case 2: tblInterpR<2>(T, N, k, ix, w, t); break;
                case 3: tblInterpR<3>(T, N, k, ix, w, t); break;
                case 4: tblInterpR<4>(T, N, k, ix, w, t); break;
                default:
                    if (k == 1) { for (int e = 0; e < 4; ++e) { const double* c1 = T + size_t(ix[0] + e) * size_t(r); for (int q = 0; q < r; ++q) t[q] += w[0][e] * c1[q]; } }
                    else if (k == 2) { for (int d = 0; d < 4; ++d) for (int e = 0; e < 4; ++e) { const double ww = w[0][d] * w[1][e]; const double* c1 = T + (size_t(ix[0] + d) * size_t(N) + size_t(ix[1] + e)) * size_t(r); for (int q = 0; q < r; ++q) t[q] += ww * c1[q]; } }
                    else for (int d = 0; d < 4; ++d) for (int e = 0; e < 4; ++e) { const double w2 = w[0][d] * w[1][e]; for (int g = 0; g < 4; ++g) { const double ww = w2 * w[2][g]; const double* c1 = T + ((size_t(ix[0] + d) * size_t(N) + size_t(ix[1] + e)) * size_t(N) + size_t(ix[2] + g)) * size_t(r); for (int q = 0; q < r; ++q) t[q] += ww * c1[q]; } }
                    break;
            }
        }
        const double y = dotS(tblY.data(), x, n1) + dotS(tblYR.data(), t, r);
        double* __restrict x2 = useBuf ? tblSbuf[tblCur ^ 1] : tblS2.data();
        const double* __restrict pA = tblA.data();
        const double* __restrict pAR = tblAR.data();
        bool ok = std::isfinite(y);
        for (int i = 0; i < nss; ++i) { x2[i] = dotS(pA + size_t(i) * size_t(n1), x, n1) + dotS(pAR + size_t(i) * size_t(r), t, r); ok &= std::isfinite(x2[i]); }
        ++samples;
        if (!ok) { ++fails; tblInit(); return 0.0; }
        if (useBuf) tblCur ^= 1; else std::swap(tblS, tblS2);
        return y;
    }

    inline void tblProcessStereo(Model& R, double uL, double uR, double& yL, double& yR) noexcept {
        if (!(std::fabs(uL) < kMaxIn && std::fabs(uR) < kMaxIn)) { yL = tblProcess(uL); yR = R.tblProcess(uR); return; }
#if defined(GMK_X64_AVX2)
        const int N = tblN, k = tblK, r = tblR, n1 = tblN1, nss = ns;
        double* __restrict xL = tblSbuf[tblCur];
        double* __restrict xR = R.tblSbuf[R.tblCur];
        xL[nss] = uL; xR[nss] = uR;
        alignas(16) __m128d xv[kMaxTblN1];
        for (int j = 0; j < n1; ++j) xv[j] = _mm_set_pd(xR[j], xL[j]);
        int ixL[3] = {}, ixR[3] = {};
        double wL[3][4] = {}, wR[3][4] = {};
        const double* __restrict pQ = tblQ.data();
        const double nm1 = double(N - 1);
        for (int a = 0; a < k; ++a) {
            const double* __restrict qr = pQ + size_t(a) * size_t(n1);
            __m128d qv = _mm_setzero_pd();
            for (int j = 0; j < n1; ++j) qv = _mm_add_pd(qv, _mm_mul_pd(_mm_set1_pd(qr[j]), xv[j]));
            alignas(16) double q2[2]; _mm_store_pd(q2, qv);
            if (!(q2[0] >= 0.0 && q2[0] <= nm1) || !(q2[1] >= 0.0 && q2[1] <= nm1)) {
                yL = tblProcess(uL); yR = R.tblProcess(uR); return;
            }
            auto setW = [&](double q, int& ix, double w[4]) noexcept {
                const int z = std::min(std::max(int(q), 1), N - 3); const double d = q - z;
                ix = z - 1;
                const double dm1 = d - 1.0, dm2 = d - 2.0, dp1 = d + 1.0;
                w[0] = (-1.0 / 6.0) * d * dm1 * dm2;
                w[1] = 0.5 * dp1 * dm1 * dm2;
                w[2] = -0.5 * dp1 * d * dm2;
                w[3] = (1.0 / 6.0) * dp1 * d * dm1;
            };
            setW(q2[0], ixL[a], wL[a]);
            setW(q2[1], ixR[a], wR[a]);
        }
        double tL[8] = {}, tR[8] = {};
        if (tblPotGrp >= 0) {
            switch (r) {
                case 1: tblInterpR2<1>(tblT0, tblT1, tblA_slice, tblB_slice, N, k, ixL, wL, tL); tblInterpR2<1>(R.tblT0, R.tblT1, R.tblA_slice, R.tblB_slice, N, k, ixR, wR, tR); break;
                case 2: tblInterpR2<2>(tblT0, tblT1, tblA_slice, tblB_slice, N, k, ixL, wL, tL); tblInterpR2<2>(R.tblT0, R.tblT1, R.tblA_slice, R.tblB_slice, N, k, ixR, wR, tR); break;
                case 3: tblInterpR2<3>(tblT0, tblT1, tblA_slice, tblB_slice, N, k, ixL, wL, tL); tblInterpR2<3>(R.tblT0, R.tblT1, R.tblA_slice, R.tblB_slice, N, k, ixR, wR, tR); break;
                case 4: tblInterpR2<4>(tblT0, tblT1, tblA_slice, tblB_slice, N, k, ixL, wL, tL); tblInterpR2<4>(R.tblT0, R.tblT1, R.tblA_slice, R.tblB_slice, N, k, ixR, wR, tR); break;
                default: yL = tblProcess(uL); yR = R.tblProcess(uR); return;
            }
        } else {
            const double* __restrict TL = tblOwnRef().data();
            const double* __restrict TR = R.tblOwnRef().data();
            switch (r) {
                case 1: tblInterpR<1>(TL, N, k, ixL, wL, tL); tblInterpR<1>(TR, N, k, ixR, wR, tR); break;
                case 2: tblInterpR<2>(TL, N, k, ixL, wL, tL); tblInterpR<2>(TR, N, k, ixR, wR, tR); break;
                case 3: tblInterpR<3>(TL, N, k, ixL, wL, tL); tblInterpR<3>(TR, N, k, ixR, wR, tR); break;
                case 4: tblInterpR<4>(TL, N, k, ixL, wL, tL); tblInterpR<4>(TR, N, k, ixR, wR, tR); break;
                default: yL = tblProcess(uL); yR = R.tblProcess(uR); return;
            }
        }
        alignas(16) __m128d tv[8];
        for (int q = 0; q < r; ++q) tv[q] = _mm_set_pd(tR[q], tL[q]);
        const double* __restrict pY = tblY.data();
        const double* __restrict pYR = tblYR.data();
        __m128d yv = _mm_setzero_pd();
        for (int j = 0; j < n1; ++j) yv = _mm_add_pd(yv, _mm_mul_pd(_mm_set1_pd(pY[j]), xv[j]));
        for (int q = 0; q < r; ++q) yv = _mm_add_pd(yv, _mm_mul_pd(_mm_set1_pd(pYR[q]), tv[q]));
        alignas(16) double y2[2]; _mm_store_pd(y2, yv);
        yL = y2[0]; yR = y2[1];
        bool okL = std::isfinite(yL), okR = std::isfinite(yR);
        double* __restrict x2L = tblSbuf[tblCur ^ 1];
        double* __restrict x2R = R.tblSbuf[R.tblCur ^ 1];
        const double* __restrict pA = tblA.data();
        const double* __restrict pAR = tblAR.data();
        for (int i = 0; i < nss; ++i) {
            const double* __restrict arow = pA + size_t(i) * size_t(n1);
            const double* __restrict arrow = pAR + size_t(i) * size_t(r);
            __m128d sv = _mm_setzero_pd();
            for (int j = 0; j < n1; ++j) sv = _mm_add_pd(sv, _mm_mul_pd(_mm_set1_pd(arow[j]), xv[j]));
            for (int q = 0; q < r; ++q) sv = _mm_add_pd(sv, _mm_mul_pd(_mm_set1_pd(arrow[q]), tv[q]));
            alignas(16) double s2_[2]; _mm_store_pd(s2_, sv);
            x2L[i] = s2_[0]; x2R[i] = s2_[1];
            okL &= std::isfinite(s2_[0]); okR &= std::isfinite(s2_[1]);
        }
        if (okL) tblCur ^= 1; else { ++fails; tblInit(); yL = 0.0; }
        if (okR) R.tblCur ^= 1; else { ++R.fails; R.tblInit(); yR = 0.0; }
        ++samples; ++R.samples;
#else
        yL = tblProcess(uL); yR = R.tblProcess(uR);
#endif
    }
    int ncore = 0;
    int corePort[kMaxCore]{};
    double cLs[kMaxCore]{}, cL[kMaxCore]{}, cL0[kMaxCore]{}, g0c[kMaxCore]{}, i0c[kMaxCore]{}, Yc[kMaxCore]{}, xPrev[kMaxCore]{};
    double Mcc[kMaxCore * kMaxCore]{};
    std::vector<double> McV, ScV;
    double ydc = 0, Dlin = 0;
    bool linReady = false, linAllowed = true;
    bool gainAtReady = false;
    std::vector<double> Wl, Gu, GU, JG, Al, Bl, Cl; std::vector<int> wpiv; std::vector<std::complex<double>> Zl, zx;
    double Du = 0, Ddc = 0;

    // SMW low-rank pot update state (preallocated in prepare())
