#if GMK_PORT_BLOCKS_ON
    // Port blocks: v + Km i(v) = p is one system of nv equations, but Km seldom couples every device to every other. Behind an op-amp output a voltage goes on and nothing comes back (SSL G-Bus:
    // rectifier -> log -> timing -> threshold -> VCA). Take the graph "port l moves port q", |Km(q,l)| / |Km(l,l)| = volts at q per volt at l however hard the device conducts; its strongly connected
    // groups, in topological order, are solved one after the other, each by this same Newton at its own size with its own iteration count. (The undirected graph is one piece: the rejected
    // `nldecompose`.) Only for groups that send back nothing: a return path of 1e-6 (1176LN output pair) was tried with predicted currents and repeated sweeps, right to -120 dB but slower than the
    // dense solver. And only when no group is over half the ports: below that the dense AVX2 kernels win. A block that fails leaves the sample to the dense solver.
    // Structure is found in prepare(); the audio thread allocates nothing.
    static constexpr double kBlkLink = 1e-12;
    static constexpr int kBlkMinPorts = 6;
    std::vector<Model> blkSub;
    std::vector<int> blkPerm, blkAt;                              // ports in solving order; first place of each block, then nv
    std::vector<double> blkK, blkRem;                             // Km in that order (column-major); port sources less the blocks already solved
    bool blkOn = false, blkGood = false, blkLive = false, blkState = false;
    long blkFallbacks = 0;

    double blkRatio(const std::vector<double>& Kx, int q, int l) const noexcept {
        double d = std::fabs(Kx[size_t(l * nv + l)]), top = 0.0; const double a = std::fabs(Kx[size_t(q * nv + l)]);
        for (int i = 0; i < nv; ++i) top = std::max(top, std::fabs(Kx[size_t(i * nv + l)]));
        if (d < 1e-9 * top) d = top;                                           // a port no current of its own can move (op-amp and VCA outputs): its largest effect anywhere
        return a > 0.0 ? a / d : 0.0;
    }

    void blkSetup() {
        blkOn = false; blkSub.clear();
        if (nv < kBlkMinPorts || linReady || tkp.on) return;
        const size_t n = size_t(nv); std::vector<char> to(n * n, 0);
        auto mark = [&](const std::vector<double>& Kx) { for (int q = 0; q < nv; ++q) for (int l = 0; l < nv; ++l) if (!(blkRatio(Kx, q, l) <= kBlkLink)) to[size_t(q) * n + size_t(l)] = 1; };
        mark(Km); for (int a = 0; a < nAnchors; ++a) mark(anchors[a].Km0);      // pots elsewhere: links open there too
        for (int q = 0; q < nv; ++q) for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) to[size_t(q) * n + size_t(l)] = 1;   // ports of one device stay together
        for (size_t k = 0; k < n; ++k) for (size_t i = 0; i < n; ++i) if (to[i * n + k]) for (size_t j = 0; j < n; ++j) to[i * n + j] |= to[k * n + j];
        std::vector<int> grp(n, -1); int ng = 0;
        for (size_t i = 0; i < n; ++i) if (grp[i] < 0) { for (size_t j = i; j < n; ++j) if (j == i || (to[i * n + j] && to[j * n + i])) grp[j] = ng; ++ng; }
        for (size_t i = 0; i < n; ++i) if (2 * std::count(grp.begin(), grp.end(), grp[i]) > nv + 1) return;
        std::vector<char> done(size_t(ng), 0); blkPerm.clear(); blkAt.assign(1, 0);
        for (int step = 0; step < ng; ++step) for (int g = 0; g < ng; ++g) if (!done[size_t(g)]) {                       // next group that only finished groups drive
            bool ready = true;
            for (size_t i = 0; i < n; ++i) if (grp[i] == g) for (size_t j = 0; j < n; ++j) if (to[i * n + j] && grp[j] != g && !done[size_t(grp[j])]) ready = false;
            if (!ready) continue;
            for (int i = 0; i < nv; ++i) if (grp[size_t(i)] == g) blkPerm.push_back(i);
            blkAt.push_back(int(blkPerm.size())); done[size_t(g)] = 1; break;
        }
        blkState = false;
        blkSub.resize(size_t(ng));
        for (int b = 0; b < ng; ++b) blkSub[size_t(b)].blkInit(*this, &blkPerm[size_t(blkAt[size_t(b)])], blkAt[size_t(b) + 1] - blkAt[size_t(b)]);
        for (int b = 0; b + 1 < ng; ++b) {
            for (double& x : blkSub[size_t(b)].curv) x *= 10.0;       // what a step leaves over in a block, the amplifiers behind it multiply
            for (double& x : blkSub[size_t(b)].vRevCut) x = -1e300;   // keep full curvature on upstream blocks ahead of downstream gain/hysteresis
        }
        for (auto& d : dev) blkState |= d.kind == 2 || d.kind == 6 || d.kind == 12;
        blkK.assign(n * n, 0.0); blkRem.assign(n, 0.0);
        blkOn = true; blkLive = false; blkFallbacks = 0; blkSync();
    }

    void blkInit(const Model& P, const int* ports, int m) {                    // this Model = the ports `ports` of P, only the parts Newton uses
        c = P.c; nv = m; ns = 0; M = 0; fs = P.fs; hasAvx2 = P.hasAvx2; rtMode = P.rtMode;
        const size_t n = size_t(m); std::vector<int> at(size_t(P.nv), -1);
        for (int i = 0; i < m; ++i) at[size_t(ports[i])] = i;
        dev.clear(); for (const auto& d : P.dev) if (at[size_t(d.k)] >= 0) { dev.push_back(d); dev.back().k = at[size_t(d.k)]; }
        blk.resize(n); bsz.resize(n); vcrit.resize(n); curv.resize(n);
        curvRev.resize(n); vRevCut.resize(n); revPair.resize(n); revOva.resize(n); revOvb.resize(n);
        for (size_t i = 0; i < n; ++i) {
            const size_t p = size_t(ports[i]);
            blk[i] = at[size_t(P.blk[p])]; bsz[i] = P.bsz[p]; vcrit[i] = P.vcrit[p]; curv[i] = P.curv[p];
            curvRev[i] = P.curvRev[p]; vRevCut[i] = P.vRevCut[p];
            if (P.revPair[p] >= 0) {
                revPair[i] = at[size_t(P.revPair[p])];
                if (revPair[i] < 0) vRevCut[i] = -1e300;
            } else revPair[i] = -1;
            revOva[i] = P.revOva[p]; revOvb[i] = P.revOvb[p];
        }
        for (auto* x : {&v, &vn, &vprev, &vpp, &vJ, &vEx, &vTan, &vsave, &pin, &pinPrev, &cur, &dv, &dRef, &rRef, &invd}) x->assign(n, 0.0);
        for (auto* x : {&Km, &Ji, &Jf, &Jlu, &Wi, &WiK}) x->assign(n * n, 0.0);
        gtmp.assign(n + 8, 0.0); gtmp2.assign(n + 8, 0.0); jpiv.assign(n, 0);
    }

    void blkSync() noexcept {                                                  // Km moved (pot, rate)
        if (!blkOn) return;
        const int n = nv, nb = int(blkSub.size()); bool good = true;
        for (int b = 0; b < nb; ++b) for (int l = blkAt[size_t(b)]; l < blkAt[size_t(b) + 1]; ++l) for (int q = 0; q < n; ++q) {
            const int pq = blkPerm[size_t(q)], pl = blkPerm[size_t(l)]; blkK[size_t(l * n + q)] = Km[size_t(pq * n + pl)];
            if (q < blkAt[size_t(b)]) good &= blkRatio(Km, pq, pl) <= kBlkLink;                         // a pot opened a way back: dense until it closes
        }
        for (int b = 0; b < nb; ++b) {
            Model& S = blkSub[size_t(b)]; const int o = blkAt[size_t(b)], m = S.nv;
            for (int q = 0; q < m; ++q) for (int l = 0; l < m; ++l) S.Km[size_t(q * m + l)] = blkK[size_t((o + l) * n + o + q)];
            S.syncKmT(); S.luValid = false;
        }
        if (good != blkGood) blkLive = false;
        blkGood = good;
    }

    void blkSeed() noexcept {                                                  // voltages were moved elsewhere (reset, dense step)
        for (size_t b = 0; b < blkSub.size(); ++b) {
            Model& S = blkSub[b]; const int o = blkAt[b];
            for (int q = 0; q < S.nv; ++q) { const size_t i = size_t(q), p = size_t(blkPerm[size_t(o + q)]); S.v[i] = v[p]; S.vprev[i] = vprev[p]; S.vpp[i] = vpp[p]; }
            S.luValid = false; S.ordOk = false; S.pinOk = false; S.errEx = S.errTan = 0.0; S.keepWait = 0; S.keepBack = 1; S.keepHits = 0;
        }
        blkLive = true;
    }
    void blkDevState() noexcept {                                              // hysteresis and opto memory: this Model owns and advances it, its blocks read a copy
        for (size_t b = 0; b < blkSub.size(); ++b) for (auto& s_ : blkSub[b].dev) if (s_.kind == 2 || s_.kind == 6 || s_.kind == 12)
            for (auto& d : dev) if (d.k == blkPerm[size_t(blkAt[b] + s_.k)]) {
                if (d.kind == 12) std::copy_n(d.p + kChanMem, kChanMemN, s_.p + kChanMem);
                else for (int j : {2, 4, 10, 14}) s_.p[j] = d.p[j];
            }
    }

    bool blkSolve() noexcept {
        if (!blkLive) blkSeed();
        if (blkState) blkDevState();                                           // every sample: InnerSteps and dc() write this Model's copy
        const int n = nv, nb = int(blkSub.size()); double* __restrict rem = blkRem.data(); long itMax = 0;
        for (int q = 0; q < n; ++q) rem[q] = pin[size_t(blkPerm[size_t(q)])];
        for (int b = 0; b < nb; ++b) {
            Model& S = blkSub[size_t(b)]; const int o = blkAt[size_t(b)], m = S.nv; const long f0 = S.fails, i0 = S.iters;
            for (int q = 0; q < m; ++q) S.pin[size_t(q)] = rem[o + q];
            S.solvePorts();
            if (S.fails != f0) return false;
            itMax = std::max(itMax, S.iters - i0);
            for (int l = 0; l < m; ++l) { const double x = S.cur[size_t(l)]; const double* __restrict k = &blkK[size_t((o + l) * n)]; for (int q = o + m; q < n; ++q) rem[q] -= k[q] * x; }
        }
        for (int b = 0; b < nb; ++b) { const Model& S = blkSub[size_t(b)]; const int o = blkAt[size_t(b)];
            for (int q = 0; q < S.nv; ++q) { const size_t p = size_t(blkPerm[size_t(o + q)]); vpp[p] = vprev[p]; vprev[p] = v[p]; v[p] = S.v[size_t(q)]; cur[p] = S.cur[size_t(q)]; } }
        ++samples; iters += itMax; maxit = std::max(maxit, itMax);
        return true;
    }
#else
    void blkSetup() noexcept {}
    void blkSync() noexcept {}
#endif
