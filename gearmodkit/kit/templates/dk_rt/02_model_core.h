class InnerSteps;                                                                // 04b_inner_steps.h
class Model {
    friend class InnerSteps;
public:
    static constexpr int kMaxCore = 4;
    static constexpr int kMaxSmwPots = 32;                                 // pot elements that stay live; dk emit refuses more
    static constexpr int kMaxActive = 32;
    static constexpr double kSmwSpan = 0.25;
    static constexpr double kStepTol = GMK_DK_STEP_TOL;
    static constexpr double kAwSpan = 3.0;                                 // op-amp anti-windup starts at this many VHALF, same as dk_engine.py AW_SPAN

    const Config* c = nullptr;
    const Model* tblShare = nullptr;                                       // set before prepare(): reuse the table of that (already prepared) Model instead of building a second one (stereo)
    const Model* tblShareBound = nullptr;
    int M = 0, ns = 0, nv = 0, nr = 0;
    double fs = 0, K = 0;
    long fails = 0, maxit = 0, samples = 0, iters = 0, dcCalls = 0;
    bool dcok = false;
    bool dcStale = false;                                                  // pots moved since the last dc()
    bool hasAvx2 = false;                                                  // cached in prepare()
    // Audio thread mode. It used to cap the solver at 16 + 12 iterations and then keep the old voltages: audible on hard driven tube stages, and not the mode
    // `dk verify-cpp` checked. The iteration limits are now the same in every mode (still hard limits), so this only marks the model.
    bool rtMode = false;
    double ecVal = 0.0;
    void setEc(double ec) noexcept {
        ecVal = ec;
        for (auto& st : subStages) st.setEc(ec);
    }
    double dcOutOffset() const noexcept { return dcOutOff; }
    int portBlocks() const noexcept {                                       // blocks the port equations are solved in (03b_port_blocks.h); 0 = one dense system
#if GMK_PORT_BLOCKS_ON
        if (blkOn && blkGood) return int(blkSub.size());
#endif
        return 0;
    }
    void setRtMode(bool on) noexcept {
        rtMode = on;
        for (auto& st : subStages) st.setRtMode(on);
    }

    void prepare(const Config& cfg, double sampleRate, const double* potx) {
        if (!(sampleRate > 0.0) || !std::isfinite(sampleRate)) sampleRate = 48000.0;
        if (c == &cfg && std::fabs(fs - sampleRate) < 1e-9 && dcok && tblShare == tblShareBound &&
            (!cfg.stages.empty() ? (hasChain && subStages.size() == cfg.stages.size()) : !hasChain)) {
            if (cfg.npotgroups > 0) {
                const bool hasPot0 = int(cfg.pot0.size()) >= cfg.npotgroups;
                const double* px = potx ? potx : (hasPot0 ? cfg.pot0.data() : nullptr);
                auto potAt = [&](int g) noexcept -> double {
                    const double raw = potx ? potx[g] : (size_t(g) < cfg.pot0.size() ? cfg.pot0[size_t(g)] : 0.5);
                    return std::isfinite(raw) ? std::min(std::max(raw, 0.0), 1.0) : 0.5;
                };
                bool potDiff = dcStale;
                if (!potDiff) {
                    if (hasChain) {
                        for (const auto& st : subStages)
                            if (st.c && st.c->npotgroups > 0) {
                                for (int g = 0; g < st.c->npotgroups; ++g)
                                    if (g < int(st.pot.size()) && std::fabs(st.pot[size_t(g)] - potAt(g)) > 1e-12) { potDiff = true; break; }
                                if (potDiff) break;
                            }
                    } else if (int(pot.size()) >= cfg.npotgroups) {
                        for (int g = 0; g < cfg.npotgroups; ++g)
                            if (std::fabs(pot[size_t(g)] - potAt(g)) > 1e-12) { potDiff = true; break; }
                    }
                }
                if (potDiff) {
                    if (px) {
                        setPots(px, true);
                    } else {
                        std::vector<double> pdef(size_t(cfg.npotgroups));
                        for (int g = 0; g < cfg.npotgroups; ++g) pdef[size_t(g)] = potAt(g);
                        setPots(pdef.data(), true);
                    }
                    recomputeDC();
                }
            }
            resetStatesToDC();
            fails = 0; maxit = 0; samples = 0; iters = 0;
            for (auto& st : subStages) { st.fails = 0; st.maxit = 0; st.samples = 0; st.iters = 0; }
            return;
        }
        tblShareBound = tblShare;
#if GMK_PORT_BLOCKS_ON
        blkOn = false;                                                        // the blocks of the last circuit: dc() below must not touch them
#endif
        hasAvx2 = detectAvx2Fma();
        c = &cfg; fs = sampleRate; dcOutOff = cfg.dcOutSubtract;
        if (!cfg.stages.empty()) {
            hasChain = true;
            M = cfg.M; ns = cfg.ns; nv = cfg.nv; nr = 0;
            subStages.clear();
            subStages.resize(cfg.stages.size());
            bool ok = true;
            for (size_t i = 0; i < cfg.stages.size(); ++i) {
                const double* px = (cfg.stages[i].npotgroups > 0) ? potx : nullptr;
                if (tblShare && tblShare->hasChain && tblShare->subStages.size() == cfg.stages.size())
                    subStages[i].tblShare = &tblShare->subStages[i];
                subStages[i].prepare(cfg.stages[i], sampleRate, px);
                ok &= subStages[i].dcok;
                dcCalls += subStages[i].dcCalls;
            }
            dcok = ok; dcStale = false;
            fails = 0; maxit = 0; samples = 0; iters = 0;
            return;
        }
        hasChain = false; subStages.clear();
        hasEc = cfg.hasEc;
        M = cfg.M; ns = cfg.ns; nv = cfg.nv; nr = 2 + ns + nv + (hasEc ? 1 : 0);
        dev = cfg.dev;
        for (auto& d : dev) if (d.kind == 1) {                                // BJT: reciprocals once instead of ~14 divisions per eval
            const double* p = d.p;
            d.c[0] = 1.0 / (p[3] * VT); d.c[1] = 1.0 / (p[4] * VT);
            d.c[2] = p[9] != 0 ? 1.0 / (p[10] * VT) : 0.0; d.c[3] = p[11] != 0 ? 1.0 / (p[12] * VT) : 0.0;
            d.c[4] = 1.0 / p[1]; d.c[5] = 1.0 / p[2];
            d.c[6] = p[5] != 0 ? 1.0 / p[5] : 0.0; d.c[7] = p[6] != 0 ? 1.0 / p[6] : 0.0;
            d.c[8] = p[7] != 0 ? 1.0 / p[7] : 0.0; d.c[9] = p[8] != 0 ? 1.0 / p[8] : 0.0;
            const double vb = p[18] * VT;                                     // base-emitter breakdown: evaluated below c[11] only, where IBBE exp(-(vbe + VBBE)/vb) > IBBE exp(-45)
            d.c[10] = p[17] > 0.0 ? 1.0 / vb : 0.0; d.c[11] = p[17] > 0.0 ? 45.0 * vb - p[17] : -1e300;
            d.c[12] = p[17] > 0.0 ? vb * std::log(vb / (std::sqrt(2.0) * p[19])) : 0.0;
        }
        for (auto& d : dev) if (d.kind == 12) chanDerive(d);
        blk.assign(nv, 0); bsz.assign(nv, 1);                                 // Ji is block diagonal: 2x2 per BJT, 1x1 otherwise
        for (auto& d : dev) {
            if (d.kind != 10) blk[d.k] = d.k;                  // kind 10 (op-amp output) sits in its stage 1's block
            if (d.kind == 5) { blk[d.k + 1] = d.k; bsz[d.k] = bsz[d.k + 1] = 2; }
            if (d.kind == 1 || d.kind == 3 || d.kind == 4 || d.kind == 6 || d.kind == 7 || d.kind == 8 || d.kind == 11) { blk[d.k + 1] = d.k; bsz[d.k] = bsz[d.k + 1] = 2; }
            if (d.kind == 9 || (d.kind == 11 && d.p[5] > 0.0)) { blk[d.k + 1] = d.k; blk[d.k + 2] = d.k; bsz[d.k] = bsz[d.k + 1] = bsz[d.k + 2] = 3; }
        }
        vcrit.assign(nv, 0);
        for (auto& d : dev) {
            if (d.kind == 0) { double vt = d.p[1] * VT; vcrit[d.k] = vt * std::log(vt / (std::sqrt(2.0) * d.p[0])); }
            if (d.kind == 1) for (int j = 0; j < 2; ++j) { double vt = d.p[3 + j] * VT; vcrit[d.k + j] = vt * std::log(vt / (std::sqrt(2.0) * d.p[0])); }
            if (d.kind == 3) { double vt = d.p[4] * VT; double vc = vt * std::log(vt / (std::sqrt(2.0) * d.p[3])); vcrit[d.k] = vc; vcrit[d.k + 1] = vc; }
            if (d.kind == 4 && d.p[5] > 0.0 && !(d.p[7] > 0.0)) { double vt = d.p[6] * VT; vcrit[d.k + 1] = vt * std::log(vt / (std::sqrt(2.0) * d.p[5])); }
            if (d.kind == 6) { double vt = d.p[1] * VT; vcrit[d.k] = vt * std::log(vt / (std::sqrt(2.0) * d.p[0])); }
            if (d.kind == 8) { double vt = d.p[2] * VT; vcrit[d.k + 1] = vt * std::log(vt / (std::sqrt(2.0) * std::max(d.p[1], 1e-30))); }
            if (d.kind == 9 && d.p[6] > 0.0 && !(d.p[8] > 0.0)) { double vt = d.p[7] * VT; vcrit[d.k + 2] = vt * std::log(vt / (std::sqrt(2.0) * d.p[6])); }
            if (d.kind == 11 && d.p[3] > 0.0) { double nbd = d.p[4] > 0.0 ? d.p[4] : 1.0; double vt = nbd * VT; vcrit[d.k] = vt * std::log(vt / (std::sqrt(2.0) * d.p[3])); }
        }
        curv.assign(nv, 1e-3);
        vRevCut.assign(nv, -1e300);
        revPair.assign(nv, -1);
        revOva.assign(nv, 0.0);
        revOvb.assign(nv, 0.0);
        for (auto& d : dev) {                                                 // how fast the device current bends with each port voltage (1/V)
            const double* p = d.p; const int k = d.k;
            switch (d.kind) {
                case 0: curv[k] = 1.0 / (p[1] * VT); if (p[3] > 0.0) curv[k] = std::max(curv[k], 1.0 / ((p[5] > 0.0 ? p[5] : p[1]) * VT)); break;
                case 1: curv[k] = 1.0 / (p[3] * VT); curv[k + 1] = 1.0 / (p[4] * VT); if (p[17] > 0.0) curv[k] = std::max(curv[k], 1.0 / (p[18] * VT)); break;
                case 2: curv[k] = 1.0 / p[0]; break;
                case 3: curv[k] = curv[k + 1] = 1.0 / (p[4] * VT); break;
                case 4: curv[k + 1] = 1.0 + p[3] / std::sqrt(p[4] > 1.0 ? p[4] : 1.0); curv[k] = curv[k + 1] / std::max(p[0], 1.0);   // the plate bends the current mu times less than the grid
                     if (p[7] > 0.0) curv[k + 1] = std::max(curv[k + 1], p[9]); else if (p[5] > 0.0) curv[k + 1] = std::max(curv[k + 1], 1.0 / (p[6] * VT)); break;
                case 5: curv[k] = 2.0 * p[0] / p[1]; curv[k + 1] = 2.0 / p[3]; break;
                case 10: curv[k] = 2.0 / p[1]; break;
                case 6: curv[k] = 1.0 / (p[1] * VT); break;
                case 7: {                                                     // the two ports only read (input current x r_in, EC): what a step leaves over is output CURRENT. In volts on a 10k I/V
                    const double al = std::log(10.0) / (20.0 * p[0]), im = p[2] > 0.0 ? p[2] : 1e-3, rv = 4e4;     // resistor, gain up to 4: 4e4 im ((dv0 / (r_in im))^2 + (al dv1)^2); tanh(iraw / im) included
                    curv[k] = std::max(al, rv / (p[1] * p[1] * im)); curv[k + 1] = std::max(al, rv * im * al * al); break; }
                case 8: curv[k] = 1.0 / p[0]; curv[k + 1] = 1.0 / (p[2] * VT); break;
                case 9: curv[k] = curv[k + 1] = curv[k + 2] = 1.0 + p[4]; if (p[8] > 0.0) curv[k + 2] = std::max(curv[k + 2], p[10]); else if (p[6] > 0.0) curv[k + 2] = std::max(curv[k + 2], 1.0 / (p[7] * VT)); break;
                case 12: curv[k] = std::max(3.0 * p[7], 40.0) / (p[0] * p[3] * p[6]); break;                          // flux port: the offset just after a turn, the knee at 95 % of BS
                case 11: curv[k] = p[3] > 0.0 ? 1.0 / ((p[4] > 0.0 ? p[4] : 1.0) * VT) : 1.0; curv[k + 1] = 1.0; if (p[5] > 0.0) curv[k + 2] = 1.0; break;
                default: break;
            }
        }
        curvRev = curv;
        for (auto& d : dev) {
            const double* p = d.p; const int k = d.k;
            if (d.kind == 0 && p[3] <= 0.0) {
                vRevCut[k] = -36.0 * p[1] * VT;
                curvRev[k] = 0.0;
            } else if (d.kind == 1) {
                const double nMax = (p[11] != 0.0) ? std::max(p[4], p[12]) : p[4];
                vRevCut[k + 1] = -36.0 * nMax * VT;
                curvRev[k + 1] = std::max(2.0 * d.c[6], 2.0);
                revPair[k + 1] = k;
                revOva[k + 1] = d.c[6];
                revOvb[k + 1] = d.c[7];
            }
        }
        tkp.setup(dev, curv, nv); vecSetup();
        Jlu.assign(nv * nv, 0); invd.assign(nv, 0); jpiv.assign(nv, 0); luValid = false;
        G.assign(M * M, 0); Cd.assign(M * M, 0); A.assign(M * M, 0); X.assign(M * nr, 0); piv.assign(M, 0); eqr.assign(M, 1.0); eqc.assign(M, 1.0); refr.assign(M, 0.0); refx.assign(M, 0.0);
        Um.assign(M * ns, 0); Qm.assign(ns * M, 0); NvM.assign(nv * M, 0); NiM.assign(M * nv, 0); bu.assign(M, 0); bdc.assign(M, 0); bec.assign(M, 0); dd.assign(M, 0);
        for (auto& t : cfg.U) Um[t.r * ns + t.c] += t.v;
        for (auto& t : cfg.Q) Qm[t.r * M + t.c] += t.v;
        for (auto& t : cfg.Nv) NvM[t.r * M + t.c] += t.v;
        for (auto& t : cfg.Ni) NiM[t.r * nv + t.c] += t.v;
        for (auto& t : cfg.bu) bu[t.r] += t.v;
        for (auto& t : cfg.bdc) bdc[t.r] += t.v;
        if (hasEc) for (auto& t : cfg.bEc) bec[t.r] += t.v;
        for (auto& t : cfg.d) dd[t.r] += t.v;
        for (int i = 0; i < M; ++i) for (int j = 0; j < M; ++j) {                // Cd = U Q
            double acc = 0; for (int q = 0; q < ns; ++q) acc += Um[i * ns + q] * Qm[q * M + j]; Cd[i * M + j] = acc; }
        Pu.assign(nv, 0); Pdc.assign(nv, 0); Pec.assign(nv, 0); PU.assign(nv * ns, 0); Km.assign(nv * nv, 0); syncKmT();
        Su.assign(ns, 0); Sdc.assign(ns, 0); Sec.assign(ns, 0); Dec = 0.0; SU.assign(ns * ns, 0); SN.assign(ns * nv, 0); DU.assign(ns, 0); DN.assign(nv, 0);
        s.assign(ns, 0); s2.assign(ns, 0); v.assign(nv, 0); vdc.assign(nv, 0); vn.assign(nv, 0); cur.assign(nv, 0); Ji.assign(nv * nv, 0);
        JiDc.assign(nv * nv, 0); Mschur.assign(nv * nv, 0); Yschur.assign(nv, 0); Sschur.assign(ns * nv, 0);
        dv.assign(nv, 0); xdc.assign(M, 0); pin.assign(nv, 0); pinPrev.assign(nv, 0); vEx.assign(nv, 0); vTan.assign(nv, 0); errEx = errTan = 0.0; pinOk = false; vprev.assign(nv, 0); vpp.assign(nv, 0); vJ.assign(nv, 0); dRef.assign(nv, 0); rRef.assign(nv, 0); Jf.assign(nv * nv, 0); jfOk = false; wiOk = false; keepWait = 0; keepBack = 1; Wi.assign(nv * nv, 0); WiK.assign(nv * nv, 0); syncWiT(); vsave.assign(nv, 0);
        curDc.assign(nv, 0); Bv.assign(nv, 0); Av.assign(nv * ns, 0); Blin.assign(ns, 0); Alin.assign(ns * ns, 0); Clin.assign(ns, 0);
        ds.assign(ns, 0); dvLin.assign(nv, 0); rfp.assign(nv, 0); invScale.assign(nv, 1.0 / VT);
        coreIsLin.assign(nv, 0); ncore = 0;
        McV.assign((size_t)nv * kMaxCore, 0); ScV.assign((size_t)ns * kMaxCore, 0);
        gtmp.assign(std::max(ns, nv) + 8, 0.0); gtmp2.assign(std::max(ns, nv) + 8, 0.0);
        linAllowed = (GMK_DK_FASTPATH != 0);
        if (cfg.hasEc) linAllowed = false;
        for (auto& d : dev) {
            if (d.kind == 1) invScale[d.k + 1] = 0.0;   // reverse-biased vbc is linear until collector saturation (v > 0.3 V)
            if (d.kind == 2) { invScale[d.k] = 0.0; coreIsLin[d.k] = 1; if (d.p[3] > 0.0) linAllowed = false; }
            if (d.kind != 1 && d.kind != 2) linAllowed = false;
        }
        gainAtReady = false;
#if GMK_DK_ENABLE_GAIN_AT
        prepareGainAt();
#endif
        pot.assign(std::max(cfg.npotgroups, 1), 0.5);
        for (int g = 0; g < cfg.npotgroups; ++g) { const double raw = potx ? potx[g] : (size_t(g) < cfg.pot0.size() ? cfg.pot0[g] : 0.5); pot[g] = std::isfinite(raw) ? std::min(std::max(raw, 0.0), 1.0) : 0.5; }
        fs = sampleRate;
        smwReserve();
        dcok = dc();
        dcStale = false;
        precomputeSmwAnchors();
        blkSetup();
        tblSetup();
    }

    // Opt-in scratch buffer allocation for gainAt() (call in prepare() off-thread if gainAt() will be used on audio thread).
    void prepareGainAt() {
        if (hasChain) { for (auto& st : subStages) st.prepareGainAt(); gainAtReady = true; return; }
        Wl.assign(nv * nv, 0); Gu.assign(nv, 0); GU.assign(nv * ns, 0); JG.assign(nv * (ns + 1), 0); wpiv.assign(nv, 0);
        Al.assign(ns * ns, 0); Zl.assign(ns * ns, 0); Bl.assign(ns, 0); Cl.assign(ns, 0); zx.assign(ns, 0);
        gainAtReady = true;
    }

    // Strictly real-time safe state reset: 0 heap allocations, 0 dc() / M x M LU calls.
    void resetStatesToDC() noexcept {
        ecVal = 0.0;
        if (hasChain) { for (auto& st : subStages) st.resetStatesToDC(); return; }
        s = sdc;
        v = vdc; ++tkGen;
#if GMK_PORT_BLOCKS_ON
        blkLive = false;
#endif
        vprev = vdc; vpp = vdc; pinOk = false; errEx = errTan = 0.0;
        for (size_t i = 0; i < dev.size(); ++i)
            std::copy(std::begin(devdc[i].p), std::end(devdc[i].p), std::begin(dev[i].p));
        for (int k = 0; k < kMaxCore; ++k) xPrev[k] = 0.0;
        luValid = false; wiOk = false; jfOk = false; curOk = false;
        ordOk = false;                                                         // the same output after every reset, to the bit
        vecDrop();
        keepWait = 0; keepBack = 1; keepHits = 0;
        if (tblOn) tblInit();
    }

    // Audio-thread safe resetToDC() delegates to resetStatesToDC() (never calls dc()).
    void resetToDC() noexcept { resetStatesToDC(); }

    // Port table (Config::tables): tableOn() = this Model reads the table, not Newton. setTable(false/true) switches (A/B tests, off-thread; resets the state).
    bool tableOn() const noexcept {
        if (hasChain) { for (const auto& st : subStages) if (st.tableOn()) return true; return false; }
        return tblOn;
    }
    void setTable(bool on) noexcept {
        if (hasChain) { for (auto& st : subStages) st.setTable(on); return; }
        tblOn = on && tblHas();
        if (tblOn) tblRebindPot();
        resetStatesToDC();
    }

    // Off-thread only: full DC operating-point re-solve (e.g. after moving a DC bias pot during prepare).
    bool recomputeDC() {
        if (hasChain) { bool ok = true; for (auto& st : subStages) { ok &= st.recomputeDC(); dcCalls += 1; } dcok = ok; dcStale = false; return ok; }
        if (!c) { dcok = false; dcStale = false; return false; }
        dcok = dc();
#if GMK_PORT_BLOCKS_ON
        blkLive = false;
#endif
        if (c && c->dcOutSubtract != 0.0 && std::isfinite(ydc)) dcOutOff = ydc;
        if (tblOn) { tblRebindPot(); tblInit(); }
        dcStale = false;
        return dcok;
    }

    // Strictly RT-safe pot update: noexcept, 0 allocs, never falls back to full M x M LU rebuild().
    void setPotsRt(const double* potx) noexcept {
        if (!potx) return;
        if (hasChain) {
            for (auto& st : subStages) if (st.c && st.c->npotgroups > 0) st.setPotsRt(potx);
            dcStale = true;
            return;
        }
        if (!c) return;
        if (npe > kMaxSmwPots || c->npotgroups > kMaxSmwPots) { ++fails; return; }
        double potSan[kMaxSmwPots];
        const int ngSave = std::min(c->npotgroups, kMaxSmwPots);
        for (int g = 0; g < ngSave; ++g) {
            const double raw = potx[g];
            if (!std::isfinite(raw)) {
                ++fails;
                potSan[g] = pot[size_t(g)];
            } else {
                potSan[g] = std::min(std::max(raw, 0.0), 1.0);
            }
        }
        if (potx != pot.data()) {
            bool anyChanged = false;
            for (const auto& p : c->pots) {
                if (p.group >= 0 && p.group < ngSave && std::fabs(potSan[p.group] - pot[size_t(p.group)]) > 1e-12) {
                    anyChanged = true; break;
                }
            }
            if (!anyChanged) return;
        }
        double potPrev[kMaxSmwPots];
        for (int g = 0; g < ngSave; ++g) potPrev[g] = pot[size_t(g)];
        for (int g = 0; g < ngSave; ++g) pot[size_t(g)] = potSan[g];
        bool ok = false;
        if (nAnchors > 0) {
            int best = 0; double bestDist = 1e30;
            for (int a = 0; a < nAnchors; ++a) {
                double dmax = 0.0;
                for (int g = 0; g < c->npotgroups; ++g) dmax = std::max(dmax, std::fabs(pot[size_t(g)] - anchors[a].potRef[size_t(g)]));
                if (dmax < bestDist) { bestDist = dmax; best = a; }
            }
            ok = smwUpdateFrom(anchors[best]);
        }
        if (!ok) {
            ++fails;                                                        // the knob did not move: never without a sign
            for (int g = 0; g < ngSave; ++g) pot[size_t(g)] = potPrev[g];
            return;
        }
        buildLinear();
        if (tblOn && tblBasis) tblRebindPot();
        luValid = false;
        dcStale = true;
    }

    // Pot change: uses SMW low-rank update (0 allocs, 0 full M x M LU) when an anchor covers potx.
    // Pass allowRebuild=false on the audio thread to forbid full M x M LU fallback.
    void setPots(const double* potx, bool allowRebuild = true) {
        if (!potx) return;
        if (!allowRebuild) { setPotsRt(potx); return; }
        if (hasChain) {
            for (auto& st : subStages) if (st.c && st.c->npotgroups > 0) st.setPots(potx, allowRebuild);
            dcStale = true;
            return;
        }
        if (!c) return;
        for (int g = 0; g < c->npotgroups; ++g) {
            const double raw = potx[g];
            if (!std::isfinite(raw)) { ++fails; continue; }
            pot[size_t(g)] = std::min(std::max(raw, 0.0), 1.0);
        }
        bool ok = false;
        if (!hasEc && nAnchors > 0) {
            int best = 0; double bestDist = 1e30;
            for (int a = 0; a < nAnchors; ++a) {
                double dmax = 0.0;
                for (int g = 0; g < c->npotgroups; ++g) dmax = std::max(dmax, std::fabs(pot[size_t(g)] - anchors[a].potRef[size_t(g)]));
                if (dmax < bestDist) { bestDist = dmax; best = a; }
            }
            if (bestDist <= kSmwSpan) ok = smwUpdateFrom(anchors[best]);
        }
        if (!ok) {
            rebuild(2 * fs);
            if (!hasEc && nAnchors == 0 && npe > 0 && npe <= kMaxSmwPots) {
                makeSmwRef(anchors[0]);
                nAnchors = 1;
            }
        }
        buildLinear();
        if (tblOn && tblBasis) tblRebindPot();
        luValid = false;
        dcStale = true;
    }

    double gainAt(double f) {
        if (hasChain) { double g = 1.0; for (auto& st : subStages) g *= st.gainAt(f); return g; }
        if (!c || !(fs > 0.0) || !std::isfinite(fs) || !std::isfinite(f)) return 0.0;
        if (!gainAtReady) prepareGainAt();
        evalDc(vdc.data(), cur.data(), Ji.data());
        const int n = nv;
        for (int q = 0; q < n; ++q) for (int j = 0; j < n; ++j) {           // W = I + Km Ji
            double a = 0; for (int l = blk[j]; l < blk[j] + bsz[j]; ++l) a += Km[q * n + l] * Ji[l * n + j];
            Wl[q * n + j] = a + (q == j ? 1.0 : 0.0);
        }
        for (int k = 0; k < n; ++k) {                                       // LU with partial pivoting
            int pv = k; double best = std::fabs(Wl[k * n + k]);
            for (int i = k + 1; i < n; ++i) if (std::fabs(Wl[i * n + k]) > best) { best = std::fabs(Wl[i * n + k]); pv = i; }
            wpiv[k] = pv; if (pv != k) for (int j = 0; j < n; ++j) std::swap(Wl[k * n + j], Wl[pv * n + j]);
            double d = Wl[k * n + k]; if (d == 0.0) Wl[k * n + k] = d = 1e-30;
            for (int i = k + 1; i < n; ++i) { double fct = (Wl[i * n + k] /= d); if (fct != 0) for (int j = k + 1; j < n; ++j) Wl[i * n + j] -= fct * Wl[k * n + j]; }
        }
        auto wsolve = [&](double* b) {
            for (int k = 0; k < n; ++k) if (wpiv[k] != k) std::swap(b[k], b[wpiv[k]]);
            for (int i = 0; i < n; ++i) { double a = b[i]; for (int j = 0; j < i; ++j) a -= Wl[i * n + j] * b[j]; b[i] = a; }
            for (int i = n - 1; i >= 0; --i) { double a = b[i]; for (int j = i + 1; j < n; ++j) a -= Wl[i * n + j] * b[j]; b[i] = a / Wl[i * n + i]; }
        };
        for (int q = 0; q < n; ++q) Gu[q] = Pu[q];                          // v = W^-1 (Pu u + PU s)
        if (n) wsolve(Gu.data());
        for (int j = 0; j < ns; ++j) { for (int q = 0; q < n; ++q) dv[q] = PU[q * ns + j]; if (n) wsolve(dv.data()); for (int q = 0; q < n; ++q) GU[q * ns + j] = dv[q]; }
        for (int q = 0; q < n; ++q) {                                       // JG = Ji [Gu GU]
            for (int j = 0; j <= ns; ++j) {
                double a = 0;
                for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) a += Ji[q * n + l] * (j == 0 ? Gu[l] : GU[l * ns + j - 1]);
                JG[q * (ns + 1) + j] = a;
            }
        }
        double Dl = Du; for (int q = 0; q < n; ++q) Dl -= DN[q] * JG[q * (ns + 1)];
        for (int a = 0; a < ns; ++a) {
            double b = Su[a]; for (int q = 0; q < n; ++q) b -= SN[a * n + q] * JG[q * (ns + 1)]; Bl[a] = b;
            double cl_ = DU[a]; for (int q = 0; q < n; ++q) cl_ -= DN[q] * JG[q * (ns + 1) + 1 + a]; Cl[a] = cl_;
            for (int j = 0; j < ns; ++j) { double x = SU[a * ns + j]; for (int q = 0; q < n; ++q) x -= SN[a * n + q] * JG[q * (ns + 1) + 1 + j]; Al[a * ns + j] = x; }
        }
        const std::complex<double> z = std::polar(1.0, 2.0 * 3.14159265358979323846 * f / fs);
        for (int i = 0; i < ns; ++i) { for (int j = 0; j < ns; ++j) Zl[i * ns + j] = -Al[i * ns + j]; Zl[i * ns + i] += z; zx[i] = Bl[i]; }
        for (int k = 0; k < ns; ++k) {                                      // (zI - Al) x = Bl, complex Gauss with pivoting
            int pv = k; double best = std::abs(Zl[k * ns + k]);
            for (int i = k + 1; i < ns; ++i) if (std::abs(Zl[i * ns + k]) > best) { best = std::abs(Zl[i * ns + k]); pv = i; }
            if (pv != k) { for (int j = 0; j < ns; ++j) std::swap(Zl[k * ns + j], Zl[pv * ns + j]); std::swap(zx[k], zx[pv]); }
            std::complex<double> d = Zl[k * ns + k]; if (d == 0.0) Zl[k * ns + k] = d = 1e-30;
            for (int i = k + 1; i < ns; ++i) { const std::complex<double> fct = Zl[i * ns + k] / d; if (fct != 0.0) { for (int j = k + 1; j < ns; ++j) Zl[i * ns + j] -= fct * Zl[k * ns + j]; zx[i] -= fct * zx[k]; } }
        }
        for (int i = ns - 1; i >= 0; --i) { std::complex<double> a = zx[i]; for (int j = i + 1; j < ns; ++j) a -= Zl[i * ns + j] * zx[j]; zx[i] = a / Zl[i * ns + i]; }
        std::complex<double> h = Dl; for (int i = 0; i < ns; ++i) h += Cl[i] * zx[i];
        return std::abs(h);
    }

    // Largest input (V) the Newton solver takes, the limit of the tube kernel too. One rounding step of 1e9 is 1e-7, above the 1e-8 the residual must reach: from about 1e19 the
    // residual of a diode clipper rounded to 0 far from any solution, that point was committed, and the circuit rang or was refused for ever after one such sample.
    static constexpr double kMaxIn = 1e9;
    double processSample(double u) noexcept { return process(u); }

    double process(double u) noexcept {
        if (!(std::fabs(u) < kMaxIn)) { ++samples; ++fails; return 0.0; }         // NaN, Inf or absurd: refused before the table/solver, state and solution stay
        if (tblOn) return tblProcess(u);
        if (nv == 0 && !hasChain) {
            const double y = Du * u + Ddc + (hasEc ? Dec * ecVal : 0.0) + dot(DU.data(), s.data(), ns);
            double* __restrict sn = s2.data();
            const double* __restrict sp = s.data();
            const double* __restrict su = SU.data();
            bool ok = std::isfinite(y);
            for (int i = 0; i < ns; ++i) {
                double a = Su[i] * u + Sdc[i] + (hasEc ? Sec[i] * ecVal : 0.0);
                const double* __restrict row = su + size_t(i) * size_t(ns);
                for (int j = 0; j < ns; ++j) a += row[j] * sp[j];
                sn[i] = a;
                ok &= std::isfinite(a);
            }
            ++samples;
            if (!ok) { ++fails; return 0.0; }                       // keep the last good state (same rule as commitCh in processStereo)
            std::swap(s, s2);
            return y;
        }
        if (hasChain) {
            double x = u;
            long f = 0, it = 0, stepIt = 0;
            for (auto& st : subStages) {
                const long it0 = st.iters;
                x = st.process(x) - st.dcOutOffset();
                stepIt += (st.iters - it0);
                f += st.fails;
                it += st.iters;
            }
            fails = f; iters = it; if (stepIt > maxit) maxit = stepIt; ++samples;
            return x;
        }
        if (linReady) {
            for (int i = 0; i < ns; ++i) ds[i] = s[i] - sdc[i];
            gemv(Av.data(), nv, ns, ds.data(), gtmp.data(), hasAvx2);
            for (int q = 0; q < nv; ++q) dvLin[q] = Bv[q] * u + gtmp[q];
            double x[kMaxCore];
            const bool coreOk = solveCores(x);
            double dvmax = coreOk ? 0.0 : 10.0;
            for (int q = 0; q < nv && dvmax < kActiveTheta; ++q) {
                double d = dvLin[q];
                for (int ci = 0; ci < ncore; ++ci) d -= McV[q * kMaxCore + ci] * x[ci];
                rfp[q] = d;
                const double sc = invScale[q];
                if (sc > 0.0) dvmax = std::max(dvmax, std::fabs(d) * sc);
                else if (!coreIsLin[q] && vdc[q] + d > 0.3) dvmax = 10.0;
            }
            if (dvmax < kActiveTheta) {
                double y = ydc + Dlin * u + dot(Clin.data(), ds.data(), ns);
                for (int ci = 0; ci < ncore; ++ci) y += Yc[ci] * x[ci];
                ++samples;
                gemv(Alin.data(), ns, ns, ds.data(), gtmp.data(), hasAvx2);
                if (ncore == 2) {                                              // same operation order as the generic loop below
                    const double x0 = x[0], x1 = x[1];
                    for (int i = 0; i < ns; ++i) {
                        double a = sdc[i] + Blin[i] * u + gtmp[i];
                        a += ScV[i * kMaxCore] * x0; a += ScV[i * kMaxCore + 1] * x1;
                        s2[i] = a;
                    }
                } else for (int i = 0; i < ns; ++i) {
                    double a = sdc[i] + Blin[i] * u + gtmp[i];
                    for (int ci = 0; ci < ncore; ++ci) a += ScV[i * kMaxCore + ci] * x[ci];
                    s2[i] = a;
                }
                bool ok = std::isfinite(y);                                    // a NaN input passes the dvmax test (std::max drops NaN)
                for (int i = 0; i < ns; ++i) ok &= std::isfinite(s2[i]);
                if (!ok) { ++fails; return 0.0; }                              // keep the last good state
                std::swap(s, s2);
                for (int q = 0; q < nv; ++q) { vpp[q] = vprev[q]; vprev[q] = v[q]; v[q] = vdc[q] + rfp[q]; }
                for (int ci = 0; ci < ncore; ++ci) xPrev[ci] = x[ci];
                pinOk = false;
                return y;
            }
            // Active-Set Schur-Complement Newton on ports exceeding theta = GMK_DK_FAST_THETA (Vt)
            if (nv <= kMaxActive) {
                double yAct = 0.0;
                if (solveActiveSet(u, yAct)) { pinOk = false; return yAct; }
            }
            for (int ci = 0; ci < ncore; ++ci) xPrev[ci] = 0.0;
        }
        return processFullNewton(u);
    }

    double processFullNewton(double u) noexcept {
        if (!c) { ++fails; return 0.0; }
        if (!(std::fabs(u) < kMaxIn)) { refuse(); return 0.0; }
        { double yl, yr; if (!hasEc && tkp.on && tubeStep(*this, u, u, yl, yr)) return yl; }
#ifdef GMK_VEC_NEWTON
        if (vec.on && !hasEc && ns < 32) return vecProcess(u);
#endif
        gemv(PU.data(), nv, ns, s.data(), gtmp.data(), hasAvx2);
        for (int q = 0; q < nv; ++q) pin[q] = Pu[q] * u + Pdc[q] + (hasEc ? Pec[q] * ecVal : 0.0) + gtmp[q];
        if (!solveNonlinearStep()) {
            refuse();
            return 0.0;
        }
        const double y = Du * u + Ddc + (hasEc ? Dec * ecVal : 0.0) + dot(DU.data(), s.data(), ns) - dot(DN.data(), cur.data(), nv);
        gemv(SU.data(), ns, ns, s.data(), gtmp.data(), hasAvx2);
        gemv(SN.data(), ns, nv, cur.data(), gtmp2.data(), hasAvx2);
        bool sOk = std::isfinite(y) && std::fabs(y) < 1e6;
        for (int i = 0; i < ns; ++i) {
            const double sn = Su[i] * u + Sdc[i] + (hasEc ? Sec[i] * ecVal : 0.0) + gtmp[i] - gtmp2[i];
            s2[i] = sn;
            sOk &= std::isfinite(sn) && std::fabs(sn) < 1e7;
        }
        if (sOk) {
            std::swap(s, s2); advanceDevices(); refusedRun = 0;
            return y;
        }
        refuse();
        return 0.0;
    }

    // A refused sample keeps the last state. When that state itself drives the output over the ceiling (a 2.4e6 V sample left a capacitor charged: accepted, and the next output was
    // over 1e6 V), every later sample is refused too, and the model was silent until somebody reset it. So many good inputs refused in a row: start again from DC.
    static constexpr int kMaxRefused = 64;
    int refusedRun = 0;
    void refuse() noexcept {
        ++fails;
        if (++refusedRun < kMaxRefused) return;
        const double ec = ecVal; resetStatesToDC(); ecVal = ec; refusedRun = 0;
    }

    long tubeKernelIters() const noexcept { long n = tkp.iters; for (const auto& st : subStages) n += st.tubeKernelIters(); return n; }      // 0 = the kernel never ran (CPU, circuit, no Highway headers)

    // Both channels of a two-tube stage in one Newton (01b_tubes.h). R = *this: mono, the channel twice. False: this pair, input or CPU is not for the kernel, or
    // 24 iterations were not enough; nothing is written then and the scalar solver takes the sample from the same last solution.
    bool tubeStep(Model& R, double uL, double uR, double& yL, double& yR) noexcept {
#ifdef GMK_TK_ON
        const bool two = &R != this;
        if (tkMat != tkp.matL || R.tkMat != tkp.matR || tkp.peer != &R) {       // matrices moved (pots, prepare) or a new pair: same circuit on both sides?
            if (!tkp.lin || c != R.c || pot != R.pot || std::fabs(fs - R.fs) >= 1e-9 || R.nv != nv) return false;
            tkp.matL = tkMat; tkp.matR = R.tkMat;
        }
        if (tkGen != tkp.genL || R.tkGen != tkp.genR || tkp.peer != &R) {       // another path moved the voltages (reset, scalar solver): restart the predictor from them
            tkp.seed(v.data(), R.v.data()); tkp.genL = tkGen; tkp.genR = R.tkGen; tkp.peer = &R;
        }
        TubeIO x{s.data(), R.s.data(), uL, uR, s2.data(), R.s2.data(), 0.0, 0.0, false, false};
        const long it0 = tkp.iters;
        if (!(std::fabs(uL) < 1e9 && std::fabs(uR) < 1e9) || !tubeRun(tkp, x, hasAvx2)) {      // NaN, Inf, absurd input: the scalar path and its state guard
            for (Model* m : {this, &R}) { m->vprev = m->v; m->vpp = m->v; m->luValid = false; m->pinOk = false; ++m->tkGen; }
            return false;
        }
        tkp.lastV(v.data(), two ? R.v.data() : v.data());
        const long it = tkp.iters - it0;
        auto commit = [it](Model& m, bool ok, double& y) noexcept { ++m.samples; m.iters += it; m.maxit = std::max(m.maxit, it); if (ok) { std::swap(m.s, m.s2); m.refusedRun = 0; } else { m.refuse(); y = 0.0; } };
        yL = x.yL; yR = x.yR; commit(*this, x.okL, yL); if (two) commit(R, x.okR, yR);
        return true;
#else
        (void)R; (void)uL; (void)uR; (void)yL; (void)yR; return false;
#endif
    }

    // 0.16.23: paired stereo SIMD (AVX2+FMA when the CPU has it, else SSE2 __m128d on x86_64, NEON float64x2_t on ARM64) — reads shared circuit matrices ONCE for both L & R.
    // Supports partitioned chains (hasChain) stage-by-stage; falls back to scalar process() if topologies differ or exceed stack bounds.
    void processStereo(Model& R, double uL, double uR, double& yL, double& yR) noexcept {
        auto commitCh = [](Model& ch, double& y) noexcept {
            const double yMax = ch.nv > 0 ? 1e6 : HUGE_VAL, sMax = ch.nv > 0 ? 1e7 : HUGE_VAL;     // same limits as mono: processFullNewton (nv > 0), isfinite only (nv == 0)
            bool ok = std::fabs(y) < yMax;                                                         // false for NaN and Inf too
            for (int i = 0; ok && i < ch.ns; ++i) ok = std::fabs(ch.s2[i]) < sMax;
            if (ok) { std::swap(ch.s, ch.s2); ch.advanceDevices(); ch.refusedRun = 0; }
            else { ch.refuse(); y = 0.0; }
        };
        if (!(std::fabs(uL) < kMaxIn && std::fabs(uR) < kMaxIn)) { yL = process(uL); yR = R.process(uR); return; }      // each channel decides for itself
        if (tblOn && R.tblOn && c == R.c && tblK == R.tblK && tblR == R.tblR && tblN == R.tblN && ns == R.ns && tblN1 <= kMaxTblN1 && pot == R.pot && std::fabs(fs - R.fs) < 1e-9 && tblPotGrp == R.tblPotGrp) {
            tblProcessStereo(R, uL, uR, yL, yR); return;
        }
        if (tblOn || R.tblOn) { yL = process(uL); yR = R.process(uR); return; }
        if (nv == 0 && !hasChain) {
#ifdef GMK_KMT_AVX2
            if (hasAvx2 && !hasEc && !R.hasEc && c == R.c && pot == R.pot && std::fabs(fs - R.fs) < 1e-9 && !R.hasChain && !linReady && !R.linReady && R.nv == 0 && ns == R.ns && ns <= 32) {
                stereoOutStateColAvx2(Du, Ddc, DU.data(), nullptr, SUT, nullptr, SuP, SdcP,
                                      s.data(), R.s.data(), nullptr, nullptr, uL, uR, yL, yR, s2.data(), R.s2.data(), 0, ns);
                commitCh(*this, yL); commitCh(R, yR);
                ++samples; ++R.samples;
                return;
            }
#endif
            yL = process(uL); yR = R.process(uR); return;
        }
        if (hasChain && R.hasChain && subStages.size() == R.subStages.size()) {
            double xL = uL, xR = uR;
            long fL = 0, itL = 0, stItL = 0, fR = 0, itR = 0, stItR = 0;
            for (size_t i = 0; i < subStages.size(); ++i) {
                auto& sA = subStages[i]; auto& sB = R.subStages[i];
                const long it0L = sA.iters, it0R = sB.iters;
                sA.processStereo(sB, xL, xR, xL, xR);
                xL -= sA.dcOutOff; xR -= sB.dcOutOff;
                stItL += (sA.iters - it0L); fL += sA.fails; itL += sA.iters;
                stItR += (sB.iters - it0R); fR += sB.fails; itR += sB.iters;
            }
            fails = fL; iters = itL; if (stItL > maxit) maxit = stItL; ++samples;
            R.fails = fR; R.iters = itR; if (stItR > R.maxit) R.maxit = stItR; ++R.samples;
            yL = xL; yR = xR;
            return;
        }
        if (!hasEc && !R.hasEc && tkp.on && !linReady && !R.linReady && tubeStep(R, uL, uR, yL, yR)) return;
#if defined(GMK_X64_AVX2) || defined(GMK_ARM64_NEON)
        if (c != R.c || pot != R.pot || std::fabs(fs - R.fs) >= 1e-9 || hasChain || R.hasChain || hasEc || R.hasEc || linReady || R.linReady || nv <= 0 || nv != R.nv || ns != R.ns || ns > 32 || nv > 16) {
            yL = process(uL); yR = R.process(uR); return;
        }
#ifdef GMK_X64_AVX2
        if (hasAvx2) {
#ifdef GMK_KMT_AVX2
            stereoPinColAvx2(PUT, PuP, PdcP, s.data(), R.s.data(), uL, uR, pin.data(), R.pin.data(), nv, ns);
            const bool okL = solveNonlinearStep();
            const bool okR = R.solveNonlinearStep();
            stereoOutStateColAvx2(Du, Ddc, DU.data(), DN.data(), SUT, SNT, SuP, SdcP,
                                  s.data(), R.s.data(), cur.data(), R.cur.data(), uL, uR, yL, yR, s2.data(), R.s2.data(), nv, ns);
#else
            stereoPinAvx2(PU.data(), Pu.data(), Pdc.data(), s.data(), R.s.data(), uL, uR, pin.data(), R.pin.data(), nv, ns);
            const bool okL = solveNonlinearStep();
            const bool okR = R.solveNonlinearStep();
            stereoOutStateAvx2(Du, Ddc, DU.data(), DN.data(), SU.data(), SN.data(), Su.data(), Sdc.data(),
                               s.data(), R.s.data(), cur.data(), R.cur.data(), uL, uR, yL, yR, s2.data(), R.s2.data(), nv, ns);
#endif
            if (okL) commitCh(*this, yL); else { refuse(); yL = 0.0; }
            if (okR) commitCh(R, yR); else { R.refuse(); yR = 0.0; }
            return;
        }
        using V2 = __m128d;
        auto vset = [](double a, double b) noexcept -> V2 { return _mm_set_pd(b, a); };
        auto vspl = [](double a) noexcept -> V2 { return _mm_set1_pd(a); };
        auto vadd = [](V2 a, V2 b) noexcept -> V2 { return _mm_add_pd(a, b); };
        auto vsub = [](V2 a, V2 b) noexcept -> V2 { return _mm_sub_pd(a, b); };
        auto vmul = [](V2 a, V2 b) noexcept -> V2 { return _mm_mul_pd(a, b); };
        auto vsto = [](double* dst, V2 vv_) noexcept { _mm_store_pd(dst, vv_); };
#else
        using V2 = float64x2_t;
        auto vset = [](double a, double b) noexcept -> V2 { double t[2] = {a, b}; return vld1q_f64(t); };
        auto vspl = [](double a) noexcept -> V2 { return vdupq_n_f64(a); };
        auto vadd = [](V2 a, V2 b) noexcept -> V2 { return vaddq_f64(a, b); };
        auto vsub = [](V2 a, V2 b) noexcept -> V2 { return vsubq_f64(a, b); };
        auto vmul = [](V2 a, V2 b) noexcept -> V2 { return vmulq_f64(a, b); };
        auto vsto = [](double* dst, V2 vv_) noexcept { vst1q_f64(dst, vv_); };
#endif
        const V2 uVec = vset(uL, uR);
        alignas(16) V2 sp[32];
        const double* __restrict sL = s.data();
        const double* __restrict sR = R.s.data();
        for (int j = 0; j < ns; ++j) sp[j] = vset(sL[j], sR[j]);

        const double* __restrict pPU = PU.data();
        const double* __restrict pPu = Pu.data();
        const double* __restrict pPdc = Pdc.data();
        for (int q = 0; q < nv; ++q) {
            V2 acc = vadd(vmul(vspl(pPu[q]), uVec), vspl(pPdc[q]));
            const double* __restrict row = pPU + (size_t)q * ns;
            for (int j = 0; j < ns; ++j) acc = vadd(acc, vmul(vspl(row[j]), sp[j]));
            alignas(16) double tmp[2]; vsto(tmp, acc);
            pin[q] = tmp[0]; R.pin[q] = tmp[1];
        }

        const bool okL = solveNonlinearStep();
        const bool okR = R.solveNonlinearStep();

        alignas(16) V2 cp[16];
        const double* __restrict curL = cur.data();
        const double* __restrict curR = R.cur.data();
        for (int q = 0; q < nv; ++q) cp[q] = vset(curL[q], curR[q]);

        V2 yVec = vadd(vmul(vspl(Du), uVec), vspl(Ddc));
        const double* __restrict pDU = DU.data();
        const double* __restrict pDN = DN.data();
        for (int j = 0; j < ns; ++j) yVec = vadd(yVec, vmul(vspl(pDU[j]), sp[j]));
        for (int q = 0; q < nv; ++q) yVec = vsub(yVec, vmul(vspl(pDN[q]), cp[q]));
        alignas(16) double ytmp[2]; vsto(ytmp, yVec);
        yL = ytmp[0]; yR = ytmp[1];

        const double* __restrict pSU = SU.data();
        const double* __restrict pSN = SN.data();
        const double* __restrict pSu = Su.data();
        const double* __restrict pSdc = Sdc.data();
        double* __restrict s2L = s2.data();
        double* __restrict s2R = R.s2.data();
        for (int i = 0; i < ns; ++i) {
            V2 acc = vadd(vmul(vspl(pSu[i]), uVec), vspl(pSdc[i]));
            const double* __restrict rowS = pSU + (size_t)i * ns;
            for (int j = 0; j < ns; ++j) acc = vadd(acc, vmul(vspl(rowS[j]), sp[j]));
            const double* __restrict rowN = pSN + (size_t)i * nv;
            for (int q = 0; q < nv; ++q) acc = vsub(acc, vmul(vspl(rowN[q]), cp[q]));
            alignas(16) double stmp[2]; vsto(stmp, acc);
            s2L[i] = stmp[0]; s2R[i] = stmp[1];
        }
        if (okL) commitCh(*this, yL); else { refuse(); yL = 0.0; }
        if (okR) commitCh(R, yR); else { R.refuse(); yR = 0.0; }
#else
        yL = process(uL); yR = R.process(uR);
#endif
    }

private:
    std::vector<double> vEx, vTan, pinPrev;                       // the two first guesses, port sources of the previous sample
    double errEx = 0.0, errTan = 0.0;                             // running error of each guess
    bool pinOk = false;
    void luSolve(double* b) const noexcept {
#ifdef GMK_DK_NV_ONLY                                                  // os-pick trial builds: one circuit, one size, a third of the compile time
        luSolveN<GMK_DK_NV_ONLY>(b); return;
#else
        switch (nv) {
            case 1: luSolveN<1>(b); break; case 2: luSolveN<2>(b); break; case 3: luSolveN<3>(b); break; case 4: luSolveN<4>(b); break;
            case 5: luSolveN<5>(b); break; case 6: luSolveN<6>(b); break; case 7: luSolveN<7>(b); break; case 8: luSolveN<8>(b); break;
            case 9: luSolveN<9>(b); break; case 10: luSolveN<10>(b); break; case 11: luSolveN<11>(b); break; case 12: luSolveN<12>(b); break;
            case 13: luSolveN<13>(b); break; case 14: luSolveN<14>(b); break; case 15: luSolveN<15>(b); break; case 16: luSolveN<16>(b); break;
            default: luSolveN<0>(b);
        }
#endif
    }
    void wiMul(const double* __restrict x, double* __restrict y) const noexcept {
#if defined(GMK_KMT_AVX2)
        if (hasAvx2 && nv >= 1 && nv <= 16) {
            switch (nv) {
                case 1: gemvT_N_avx2<1>(WiT, x, y); return; case 2: gemvT_N_avx2<2>(WiT, x, y); return;
                case 3: gemvT_N_avx2<3>(WiT, x, y); return; case 4: gemvT_N_avx2<4>(WiT, x, y); return;
                case 5: gemvT_N_avx2<5>(WiT, x, y); return; case 6: gemvT_N_avx2<6>(WiT, x, y); return;
                case 7: gemvT_N_avx2<7>(WiT, x, y); return; case 8: gemvT_N_avx2<8>(WiT, x, y); return;
                case 9: gemvT_N_avx2<9>(WiT, x, y); return; case 10: gemvT_N_avx2<10>(WiT, x, y); return;
                case 11: gemvT_N_avx2<11>(WiT, x, y); return; case 12: gemvT_N_avx2<12>(WiT, x, y); return;
                case 13: gemvT_N_avx2<13>(WiT, x, y); return; case 14: gemvT_N_avx2<14>(WiT, x, y); return;
                case 15: gemvT_N_avx2<15>(WiT, x, y); return; case 16: gemvT_N_avx2<16>(WiT, x, y); return;
                default: break;
            }
        }
#endif
        const double* __restrict W = Wi.data();
        for (int i = 0; i < nv; ++i) {
            double a = 0.0;
            for (int j = 0; j < nv; ++j) a += W[size_t(i) * size_t(nv) + size_t(j)] * x[j];
            y[i] = a;
        }
    }
    inline bool solveNonlinearStep() noexcept {
#if GMK_PORT_BLOCKS_ON
        if (blkOn && blkGood) {
            if (blkSolve()) return true;
            ++blkFallbacks; blkLive = false; luValid = false; pinOk = false;     // dense solver for this sample, from the last solution
        }
#endif
#ifdef GMK_VEC_NEWTON
        if (vec.on && vecStep()) return true;
#endif
        return solvePorts();
    }
    bool solvePorts() noexcept {
        // 0.16.25: first guess of the sample. Extrapolation of the last 3 solutions is free and exact enough on slow signals. When it is not (fast or clipped
        // signal: the estimate after one Newton step is above the tolerance), solve the last LU for the known change of the port sources instead: it costs one
        // substitution and saves 1-3 device evaluations (MP573 at 96 kHz: -42 % instructions at clip, -15 % at 15 kHz). Only the start moves, not the solution.
        bool tang = false;
        for (int q = 0; q < nv; ++q) vEx[q] = kStepTol > 0.0 ? 3 * (v[q] - vprev[q]) + vpp[q] : 2 * v[q] - vprev[q];
        if (kStepTol > 0.0 && luValid && pinOk && 0.5 * errEx > kStepTol && errTan <= errEx) {
            if (wiOk) {
                for (int q = 0; q < nv; ++q) dRef[q] = pinPrev[q] - pin[q];
                wiMul(dRef.data(), vTan.data());
            } else {
                for (int q = 0; q < nv; ++q) vTan[q] = pinPrev[q] - pin[q];              // Jlu = -(I + Km J)
                luSolve(vTan.data());
            }
            tang = true;
            for (int q = 0; q < nv; ++q) {
                const double vtq = (vTan[q] += v[q]);
                tang &= std::isfinite(vtq) && std::fabs(vtq) < 1e5;
            }
        }
        for (int q = 0; q < nv; ++q) { vn[q] = tang ? vTan[q] : vEx[q]; vpp[q] = vprev[q]; vprev[q] = v[q]; pinPrev[q] = pin[q]; }
        pinOk = true;
        limit(vn.data(), v.data()); std::swap(v, vn);
        curOk = false;
        bool ok = true;
        const int nUndamped = refusedRun > 0 ? 8 : 32;
        const int nDamped = refusedRun >= 4 ? 8 : (refusedRun > 0 ? 16 : 40);
        if (!newton(pin.data(), nUndamped, GMK_DK_NEWTON_TOL, false, kStepTol)) {
            v = vprev; luValid = false; --fails; --samples;
            const bool rescued = newton(pin.data(), nDamped, GMK_DK_NEWTON_TOL, true) || (refusedRun == 0 && sourceStep());
            if (!rescued) {
                --fails;
                v = vprev; curOk = false; ok = false;
            }
        }
        {
            bool vOk = true;
            for (int q = 0; q < nv; ++q) vOk &= std::isfinite(v[size_t(q)]) && std::fabs(v[size_t(q)]) < 1e5;
            if (!vOk) { v = vprev; luValid = false; curOk = false; ok = false; }
        }
        double eE = 0.0, eT = 0.0;                                         // curvature x distance^2 = volts left after one Newton step from that guess
        for (int q = 0; q < nv; ++q) {
            const double a = v[q] - vEx[q]; eE = std::max(eE, curv[q] * a * a);
            if (tang) { const double b = v[q] - vTan[q]; eT = std::max(eT, curv[q] * b * b); }
        }
        errEx += 0.25 * (eE + 1e-30 - errEx);                                  // + 1e-30: the average of an exact guess stays above the denormal range
        if (tang) errTan += 0.25 * (eT + 1e-30 - errTan); else errTan = 0.98 * errTan + 1e-30;      // an unused guess is tried again after a while
        if (!curOk) eval(v.data(), cur.data(), nullptr);
        return ok;
    }
    // Device memory (core with HYST, Chan core, opto cell) is state like s: call this only where s and s2 swap, so a refused sample moves neither. A new device with memory
    // keeps it in Dev::p and steps it here; resetStatesToDC() restores all of Dev::p.
    void advanceDevices() noexcept {
        if constexpr ((GMK_DEV_MASK & (1u << 2)) != 0)
            for (auto& d : dev) if (d.kind == 2 && d.p[3] > 0.0) { d.p[4] += (1.0 - std::exp(-1.0 / (fs * 0.002))) * (v[d.k] - d.p[4]); }
        if constexpr ((GMK_DEV_MASK & (1u << 12)) != 0)
            for (auto& d : dev) if (d.kind == 12) chanCommit(d, d.p[9] + v[d.k]);
        if constexpr ((GMK_DEV_MASK & (1u << 6)) != 0)
            for (auto& d : dev) if (d.kind == 6) {
                double ic = std::max(cur[d.k], 0.0), uc = d.p[10], tau = (ic > uc) ? d.p[7] : d.p[8];
                d.p[10] = uc + (1.0 - std::exp(-1.0 / (fs * std::max(tau, 1e-9)))) * (ic - uc);
                if (d.p[13] > 0.0 && d.p[11] > 0.0 && d.p[12] > 0.0) {
                    double uc2 = d.p[14], tau2 = (ic > uc2) ? d.p[11] : d.p[12];
                    d.p[14] = uc2 + (1.0 - std::exp(-1.0 / (fs * std::max(tau2, 1e-9)))) * (ic - uc2);
                }
            }
    }
public:

private:
    struct SmwAnchor {
        std::vector<double> potRef, gRef, WtZ, WtX0, LZp, LZd, LZs;
        std::vector<double> Pu0, Pdc0, PU0, Km0, DU0, DN0, Su0, Sdc0, SU0, SN0;
        double Du0 = 0, Ddc0 = 0;
    };

    bool hasChain = false;
    bool hasEc = false;
    double dcOutOff = 0.0;
    double Dec = 0.0;
    std::vector<Model> subStages;
    std::vector<double> G, Cd, A, X, Um, Qm, NvM, NiM, bu, bdc, bec, dd, pot, eqr, eqc, refr, refx;
    std::vector<int> piv, blk, bsz;
    std::vector<double> Wi, WiK;                                  // W^-1 and W^-1 Km of the kept LU, built once it has been reused
    bool wiOk = false;
    int keepWait = 0, keepBack = 1, keepHits = 0;                 // after a refused reuse, refactor for 1, 2, 4 .. 16 samples; build Wi/WiK after 2 consecutive reuses
    std::vector<double> Jf, dRef, rRef;                           // device slopes inside the kept LU, refinement work
    bool jfOk = false;                                            // Jlu/Jf belong to the current Km (0.16.21: an LU may outlive its sample)
    std::vector<double> vpp, vJ, curv, curvRev, vRevCut, revOva, revOvb; // predictor history, linearisation point, 1/V curvature scale & reverse-bias metadata
    std::vector<int> revPair;
    bool curOk = false;
    std::vector<double> vprev, vsave, vcrit, Jlu, sdc;
    std::vector<double> invd;                                              // 1 / diag(U) of Jlu (luSolve multiplies instead of dividing)
    std::vector<int> jpiv;
    bool luValid = false;
    bool ordOk = false;                                                    // KmP follows the current Km and jpiv
    std::vector<Dev> dev, devdc;
    std::vector<double> Pu, Pdc, Pec, PU, Km, Su, Sdc, Sec, SU, SN, DU, DN, s, s2, v, vdc, vn, cur, Ji, dv, xdc, pin;
    std::vector<double> JiDc, Mschur, Yschur, Sschur;
    std::vector<double> curDc, Bv, Av, Blin, Alin, Clin, ds, dvLin, invScale, rfp, gtmp, gtmp2;
    std::vector<int> coreIsLin;
#if defined(GMK_KMT_AVX2)
    alignas(32) double KmT[16 * 16]{};
    alignas(32) double WiT[16 * 16]{};
    alignas(32) double WiKT[16 * 16]{};
    alignas(32) double JluCol[16 * 16]{};
    alignas(32) double KmP[16 * 16]{};                            // KmT with its rows in the pivot order of jpiv (refreshOrdered_avx2)
    int ordPos[16]{};                                             // place of port j in that order
    alignas(32) double KmT20[20 * 20]{};
    alignas(32) double JluCol20[20 * 20]{};
    bool hasKmT20 = false;
    alignas(32) double eaScratch[80]{};
    alignas(32) double erScratch[80]{};
    alignas(32) double PUT[32 * 16]{};
    alignas(32) double SUT[32 * 32]{};
    alignas(32) double SNT[16 * 32]{};
    alignas(32) double PuP[16]{};
    alignas(32) double PdcP[16]{};
    alignas(32) double SuP[32]{};
    alignas(32) double SdcP[32]{};
    inline void setOrder() noexcept {                             // after a full factorization: keep its pivot order
        int at[16]; for (int i = 0; i < nv; ++i) at[i] = i;
        for (int k = 0; k < nv; ++k) std::swap(at[k], at[jpiv[size_t(k)]]);
        for (int i = 0; i < nv; ++i) ordPos[at[i]] = i;
        for (int l = 0; l < nv; ++l) for (int i = 0; i < nv; ++i) KmP[l * 16 + i] = KmT[l * 16 + at[i]];
        ordOk = true;
#ifdef GMK_VEC_NEWTON
        vec.ordered = false;
#endif
    }
    inline void syncKmT() noexcept {
        hasKmT20 = false; ordOk = false; vecDrop();
        if (hasAvx2 && nv >= 17 && nv <= 20 && (int)Km.size() >= nv * nv) {
            std::memset(KmT20, 0, sizeof(KmT20));
            for (int l = 0; l < nv; ++l)
                for (int i = 0; i < nv; ++i)
                    KmT20[l * 20 + i] = Km[size_t(i) * size_t(nv) + size_t(l)];
            hasKmT20 = true;
        }
        if (nv > 0 && nv <= 16 && (int)Km.size() >= nv * nv) {
            const int stride = (nv <= 8) ? 8 : 16;
            std::memset(KmT, 0, sizeof(double) * (size_t)nv * (size_t)stride);
            for (int q = 0; q < nv; ++q)
                for (int j = 0; j < nv; ++j)
                    KmT[j * stride + q] = Km[q * nv + j];
        }
        if (ns >= 0 && ns <= 32 && nv >= 0 && nv <= 16) {
            if ((int)Pu.size() >= nv && (int)Pdc.size() >= nv && (int)PU.size() >= nv * ns) {
                std::memset(PuP, 0, sizeof(PuP)); std::memset(PdcP, 0, sizeof(PdcP));
                for (int q = 0; q < nv; ++q) { PuP[q] = Pu[q]; PdcP[q] = Pdc[q]; }
                for (int j = 0; j < ns; ++j) {
                    double* colP = PUT + (size_t)j * 16;
                    for (int q = 0; q < nv; ++q) colP[q] = PU[(size_t)q * ns + j];
                    for (int q = nv; q < ((nv + 3) & ~3); ++q) colP[q] = 0.0;
                }
            }
            const bool yRow = ns < 32 && (int)DU.size() >= ns && (int)DN.size() >= nv;                      // row ns: the output (vecPre, vecPost)
            if ((int)Su.size() >= ns && (int)Sdc.size() >= ns && (int)SU.size() >= ns * ns && (int)SN.size() >= ns * nv) {
                std::memset(SuP, 0, sizeof(SuP)); std::memset(SdcP, 0, sizeof(SdcP));
                for (int i = 0; i < ns; ++i) { SuP[i] = Su[i]; SdcP[i] = Sdc[i]; }
                if (yRow) { SuP[ns] = Du; SdcP[ns] = Ddc; }
                for (int j = 0; j < ns; ++j) {
                    double* colS = SUT + (size_t)j * 32;
                    for (int i = 0; i < ns; ++i) colS[i] = SU[(size_t)i * ns + j];
                    for (int i = ns; i < 32; ++i) colS[i] = 0.0;
                    if (yRow) colS[ns] = DU[(size_t)j];
                }
                for (int q = 0; q < nv; ++q) {
                    double* colN = SNT + (size_t)q * 32;
                    for (int i = 0; i < ns; ++i) colN[i] = SN[(size_t)i * nv + q];
                    for (int i = ns; i < 32; ++i) colN[i] = 0.0;
                    if (yRow) colN[ns] = DN[(size_t)q];
                }
            }
        }
    }
    inline void syncWiT() noexcept {
        if (nv > 0 && nv <= 16) {
            const int stride = (nv <= 8) ? 8 : 16;
            std::memset(WiT, 0, sizeof(double) * (size_t)nv * (size_t)stride);
            std::memset(WiKT, 0, sizeof(double) * (size_t)nv * (size_t)stride);
            for (int q = 0; q < nv; ++q)
                for (int j = 0; j < nv; ++j) {
                    WiT[j * stride + q] = Wi[q * nv + j];
                    WiKT[j * stride + q] = WiK[q * nv + j];
                }
        }
    }
#else
    inline void syncKmT() noexcept { vecDrop(); }
    inline void syncWiT() noexcept {}
#endif
    TubePair tkp; unsigned tkGen = 1, tkMat = 1;                   // stereo tube kernel; generations of the voltages and of the matrices
    void tubeMats() noexcept {
        if (!tkp.on) return;
        tkp.setMats(ns, Km.data(), Pu.data(), Pdc.data(), PU.data(), Du, Ddc, DU.data(), DN.data(), Su.data(), Sdc.data(), SU.data(), SN.data());
        ++tkMat;
    }
