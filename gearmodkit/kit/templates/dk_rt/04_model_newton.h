    static constexpr int kMaxAnchors = 5;
    int npe = 0, nAnchors = 0;
    SmwAnchor anchors[kMaxAnchors];
    std::vector<double> Wm, Zm, rhsS, zS, Ysm, Ssm;

    static double potG(const Pot& p, double x) noexcept { return 1.0 / std::max(p.tot * (p.hi ? 1 - x : x), 1e-3); }

    void smwReserve() {
        npe = (int)c->pots.size();
        nAnchors = 0;
        const int m = std::max(npe, 1);
        Wm.assign((size_t)M * m, 0.0); Zm.assign((size_t)M * m, 0.0);
        rhsS.assign(M, 0.0); zS.assign(M, 0.0);
        Ysm.assign((size_t)m * nr, 0.0); Ssm.assign((size_t)m * m, 0.0);
    }

    void solveRhs(const double* rhs, double* out) noexcept {
        for (int i = 0; i < M; ++i) out[i] = rhs[piv[i]] * eqr[piv[i]];
        for (int i = 0; i < M; ++i) { double acc = out[i]; for (int j = 0; j < i; ++j) acc -= A[i * M + j] * out[j]; out[i] = acc; }
        for (int i = M - 1; i >= 0; --i) { double acc = out[i]; for (int j = i + 1; j < M; ++j) acc -= A[i * M + j] * out[j]; out[i] = acc / A[i * M + i]; }
        for (int i = 0; i < M; ++i) out[i] *= eqc[i];
    }

    void makeSmwRef(SmwAnchor& anc) {
        const int m = npe;
        anc.potRef.assign(c->npotgroups, 0.0);
        for (int g = 0; g < c->npotgroups; ++g) anc.potRef[g] = pot[g];
        anc.gRef.assign(m, 0.0);
        for (int k = 0; k < m; ++k) {
            const Pot& p = c->pots[k];
            anc.gRef[k] = potG(p, pot[p.group]);
            std::fill(rhsS.begin(), rhsS.end(), 0.0);
            if (p.a >= 0) rhsS[p.a] += 1.0;
            if (p.b >= 0) rhsS[p.b] -= 1.0;
            for (int i = 0; i < M; ++i) Wm[(size_t)i * m + k] = rhsS[i];
            solveRhs(rhsS.data(), zS.data());
            for (int i = 0; i < M; ++i) Zm[(size_t)i * m + k] = zS[i];
        }
        anc.WtZ.assign((size_t)m * m, 0.0);
        anc.WtX0.assign((size_t)m * nr, 0.0);
        for (int a = 0; a < m; ++a) {
            for (int k = 0; k < m; ++k) { double acc = 0; for (int i = 0; i < M; ++i) acc += Wm[(size_t)i * m + a] * Zm[(size_t)i * m + k]; anc.WtZ[a * m + k] = acc; }
            for (int col = 0; col < nr; ++col) { double acc = 0; for (int i = 0; i < M; ++i) acc += Wm[(size_t)i * m + a] * X[i * nr + col]; anc.WtX0[a * nr + col] = acc; }
        }
        anc.LZp.assign((size_t)nv * m, 0.0); anc.LZd.assign(m, 0.0); anc.LZs.assign((size_t)ns * m, 0.0);
        for (int k = 0; k < m; ++k) {
            for (int q = 0; q < nv; ++q) { double acc = 0; for (int i = 0; i < M; ++i) acc += NvM[q * M + i] * Zm[(size_t)i * m + k]; anc.LZp[q * m + k] = acc; }
            { double acc = 0; for (int i = 0; i < M; ++i) acc += dd[i] * Zm[(size_t)i * m + k]; anc.LZd[k] = acc; }
            for (int a = 0; a < ns; ++a) { double acc = 0; for (int i = 0; i < M; ++i) acc += 2 * K * Qm[a * M + i] * Zm[(size_t)i * m + k]; anc.LZs[a * m + k] = acc; }
        }
        anc.Pu0 = Pu; anc.Pdc0 = Pdc; anc.PU0 = PU; anc.Km0 = Km;
        anc.DU0 = DU; anc.DN0 = DN; anc.Su0 = Su; anc.Sdc0 = Sdc; anc.SU0 = SU; anc.SN0 = SN;
        anc.Du0 = Du; anc.Ddc0 = Ddc;
    }

    void precomputeSmwAnchors() {
        nAnchors = 0;
        if (hasEc || npe == 0 || npe > kMaxSmwPots || c->npotgroups <= 0) return;
        if (c->npotgroups == 1) {
            const double saved = pot[0];
            static constexpr double kPts[kMaxAnchors] = {0.05, 0.25, 0.50, 0.75, 0.95};
            for (int a = 0; a < kMaxAnchors; ++a) {
                pot[0] = kPts[a];
                rebuild(2 * fs);
                makeSmwRef(anchors[a]);
            }
            nAnchors = kMaxAnchors;
            pot[0] = saved;
            setPots(pot.data(), true);
            dcStale = false;
        } else {                                                           // away from the ends: from 1 mOhm (a pot at 0 or 1) the way back to a high-ohm pot is singular
            const std::vector<double> saved = pot; bool atEnd = false;
            for (auto& x : pot) { const double y = std::min(std::max(x, 0.05), 0.95); if (y != x) { x = y; atEnd = true; } }
            if (atEnd) rebuild(2 * fs);
            makeSmwRef(anchors[0]);
            nAnchors = 1;
            if (atEnd) { const std::vector<double> x = saved; setPots(x.data(), true); dcStale = false; }
        }
    }

    bool smwUpdateFrom(const SmwAnchor& anc) noexcept {
        if (hasEc) return false;
        const int m = npe;
        double D[kMaxSmwPots];
        for (int k = 0; k < m; ++k) { const Pot& p = c->pots[k]; D[k] = potG(p, pot[p.group]) - anc.gRef[k]; }
        for (int a = 0; a < m; ++a) for (int k = 0; k < m; ++k) Ssm[a * m + k] = (a == k ? 1.0 : 0.0) + D[a] * anc.WtZ[a * m + k];
        for (int a = 0; a < m; ++a) for (int col = 0; col < nr; ++col) Ysm[a * nr + col] = D[a] * anc.WtX0[a * nr + col];
        for (int k = 0; k < m; ++k) {
            int pv = k; for (int i = k + 1; i < m; ++i) if (std::fabs(Ssm[i * m + k]) > std::fabs(Ssm[pv * m + k])) pv = i;
            if (std::fabs(Ssm[pv * m + k]) < 1e-9) return false;
            if (pv != k) {
                for (int j = 0; j < m; ++j) std::swap(Ssm[k * m + j], Ssm[pv * m + j]);
                for (int col = 0; col < nr; ++col) std::swap(Ysm[k * nr + col], Ysm[pv * nr + col]);
            }
            for (int i = k + 1; i < m; ++i) {
                const double f = Ssm[i * m + k] / Ssm[k * m + k];
                for (int j = k; j < m; ++j) Ssm[i * m + j] -= f * Ssm[k * m + j];
                for (int col = 0; col < nr; ++col) Ysm[i * nr + col] -= f * Ysm[k * nr + col];
            }
        }
        for (int i = m - 1; i >= 0; --i) for (int col = 0; col < nr; ++col) {
            double acc = Ysm[i * nr + col];
            for (int j = i + 1; j < m; ++j) acc -= Ssm[i * m + j] * Ysm[j * nr + col];
            Ysm[i * nr + col] = acc / Ssm[i * m + i];
        }
        const double* Y = Ysm.data();
        auto upd = [&](const double* lz, int col) noexcept { double a = 0; for (int k = 0; k < m; ++k) a += lz[k] * Y[k * nr + col]; return a; };
        for (int q = 0; q < nv; ++q) {
            const double* lz = &anc.LZp[q * m];
            Pu[q] = anc.Pu0[q] - upd(lz, 0); Pdc[q] = anc.Pdc0[q] - upd(lz, 1);
            for (int j = 0; j < ns; ++j) PU[q * ns + j] = anc.PU0[q * ns + j] - upd(lz, 2 + j);
            for (int j = 0; j < nv; ++j) Km[q * nv + j] = anc.Km0[q * nv + j] - upd(lz, 2 + ns + j);
        }
        Du = anc.Du0 - upd(anc.LZd.data(), 0); Ddc = anc.Ddc0 - upd(anc.LZd.data(), 1);
        for (int j = 0; j < ns; ++j) DU[j] = anc.DU0[j] - upd(anc.LZd.data(), 2 + j);
        for (int j = 0; j < nv; ++j) DN[j] = anc.DN0[j] - upd(anc.LZd.data(), 2 + ns + j);
        for (int a = 0; a < ns; ++a) {
            const double* lz = &anc.LZs[a * m];
            Su[a] = anc.Su0[a] - upd(lz, 0); Sdc[a] = anc.Sdc0[a] - upd(lz, 1);
            for (int j = 0; j < ns; ++j) SU[a * ns + j] = anc.SU0[a * ns + j] - upd(lz, 2 + j);
            for (int j = 0; j < nv; ++j) SN[a * nv + j] = anc.SN0[a * nv + j] - upd(lz, 2 + ns + j);
        }
        syncKmT(); tubeMats(); blkSync();
        return true;
    }

    void assembleG() noexcept {
        std::fill(G.begin(), G.end(), 0.0);
        for (auto& t : c->G0) G[t.r * M + t.c] += t.v;
        for (auto& p : c->pots) {
            double x = pot[p.group]; double R = std::max(p.tot * (p.hi ? 1 - x : x), 1e-3), g = 1 / R;
            if (p.a >= 0) G[p.a * M + p.a] += g;
            if (p.b >= 0) G[p.b * M + p.b] += g;
            if (p.a >= 0 && p.b >= 0) { G[p.a * M + p.b] -= g; G[p.b * M + p.a] -= g; }
        }
    }

    void factorSolve() noexcept {
        for (int i = 0; i < M; ++i) {
            double rmax = 0.0;
            for (int j = 0; j < M; ++j) rmax = std::max(rmax, std::fabs(A[i * M + j]));
            eqr[i] = rmax > 0.0 ? 1.0 / rmax : 1.0;
            for (int j = 0; j < M; ++j) A[i * M + j] *= eqr[i];
        }
        for (int j = 0; j < M; ++j) {
            double cmax = 0.0;
            for (int i = 0; i < M; ++i) cmax = std::max(cmax, std::fabs(A[i * M + j]));
            eqc[j] = cmax > 0.0 ? 1.0 / cmax : 1.0;
            for (int i = 0; i < M; ++i) A[i * M + j] *= eqc[j];
        }
        for (int i = 0; i < M; ++i) piv[i] = i;
        for (int k = 0; k < M; ++k) {
            int p = k; double best = std::fabs(A[k * M + k]);
            for (int i = k + 1; i < M; ++i) if (std::fabs(A[i * M + k]) > best) { best = std::fabs(A[i * M + k]); p = i; }
            if (p != k) { for (int j = 0; j < M; ++j) std::swap(A[k * M + j], A[p * M + j]); std::swap(piv[k], piv[p]); }
            double d = A[k * M + k]; if (d == 0.0) A[k * M + k] = d = 1e-30;
            for (int i = k + 1; i < M; ++i) {
                double f = (A[i * M + k] /= d);
                if (f != 0) for (int j = k + 1; j < M; ++j) A[i * M + j] -= f * A[k * M + j];
            }
        }
        for (int col = 0; col < nr; ++col) {
            for (int i = 0; i < M; ++i) {
                int src = piv[i]; double b;
                if (col == 0) b = bu[src]; else if (col == 1) b = bdc[src];
                else if (col < 2 + ns) b = Um[src * ns + (col - 2)];
                else if (col < 2 + ns + nv) b = NiM[src * nv + (col - 2 - ns)];
                else b = bec[src];
                X[i * nr + col] = b * eqr[src];
            }
            for (int i = 0; i < M; ++i) { double acc = X[i * nr + col]; for (int j = 0; j < i; ++j) acc -= A[i * M + j] * X[j * nr + col]; X[i * nr + col] = acc; }
            for (int i = M - 1; i >= 0; --i) { double acc = X[i * nr + col]; for (int j = i + 1; j < M; ++j) acc -= A[i * M + j] * X[j * nr + col]; X[i * nr + col] = acc / A[i * M + i]; }
            for (int i = 0; i < M; ++i) X[i * nr + col] *= eqc[i];
        }
        // One refinement step, residual in double-double: the states carry 2K x (rail volts, DC flux of a class-A output transformer), so the 1e-8 that plain LU leaves on a node matrix
        // with K near 1 walked the output 3e-5 V off its DC point (1176LN). Same step in dk_engine.py set_fs(). Off the audio thread, like rebuild().
        for (int col = 0; col < nr; ++col) {
            for (int i = 0; i < M; ++i) {
                double hi = col == 0 ? bu[i] : col == 1 ? bdc[i] : col < 2 + ns ? Um[i * ns + (col - 2)] : col < 2 + ns + nv ? NiM[i * nv + (col - 2 - ns)] : bec[i], lo = 0.0;
                for (int j = 0; j < M; ++j) {
                    const double a = -(G[i * M + j] + K * Cd[i * M + j]); if (a == 0.0) continue;
                    const double x = X[j * nr + col], p = a * x, e = std::fma(a, x, -p), t = hi + p, z = t - hi;
                    lo += ((hi - (t - z)) + (p - z)) + e; hi = t;
                }
                refr[i] = hi + lo;
            }
            solveRhs(refr.data(), refx.data());
            for (int i = 0; i < M; ++i) if (std::isfinite(refx[i])) X[i * nr + col] += refx[i];
        }
    }

    void rebuild(double Kval) noexcept {
        K = Kval; assembleG();
        for (int i = 0; i < M * M; ++i) A[i] = G[i] + K * Cd[i];
        factorSolve();
        auto Xc = [&](int i, int col) noexcept { return X[i * nr + col]; };
        for (int q = 0; q < nv; ++q) {
            double a0 = 0, a1 = 0;
            for (int i = 0; i < M; ++i) { double w = NvM[q * M + i]; if (w == 0) continue; a0 += w * Xc(i, 0); a1 += w * Xc(i, 1); }
            Pu[q] = a0; Pdc[q] = a1;
            for (int j = 0; j < ns; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += NvM[q * M + i] * Xc(i, 2 + j); PU[q * ns + j] = acc; }
            for (int j = 0; j < nv; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += NvM[q * M + i] * Xc(i, 2 + ns + j); Km[q * nv + j] = acc; }
        }
        Du = 0; Ddc = 0;
        for (int i = 0; i < M; ++i) { Du += dd[i] * Xc(i, 0); Ddc += dd[i] * Xc(i, 1); }
        for (int j = 0; j < ns; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += dd[i] * Xc(i, 2 + j); DU[j] = acc; }
        for (int j = 0; j < nv; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += dd[i] * Xc(i, 2 + ns + j); DN[j] = acc; }
        for (int a = 0; a < ns; ++a) {
            double su = 0, sdc_ = 0;
            for (int i = 0; i < M; ++i) { double w = 2 * K * Qm[a * M + i]; if (w == 0) continue; su += w * Xc(i, 0); sdc_ += w * Xc(i, 1); }
            Su[a] = su; Sdc[a] = sdc_;
            for (int j = 0; j < ns; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += 2 * K * Qm[a * M + i] * Xc(i, 2 + j); SU[a * ns + j] = acc - (a == j ? 1.0 : 0.0); }
            for (int j = 0; j < nv; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += 2 * K * Qm[a * M + i] * Xc(i, 2 + ns + j); SN[a * nv + j] = acc; }
        }
        if (hasEc) {
            const int ecCol = 2 + ns + nv;
            for (int q = 0; q < nv; ++q) {
                double ae = 0;
                for (int i = 0; i < M; ++i) { double w = NvM[q * M + i]; if (w != 0) ae += w * Xc(i, ecCol); }
                Pec[q] = ae;
            }
            double de = 0;
            for (int i = 0; i < M; ++i) de += dd[i] * Xc(i, ecCol);
            Dec = de;
            for (int a = 0; a < ns; ++a) {
                double se = 0;
                for (int i = 0; i < M; ++i) { double w = 2 * K * Qm[a * M + i]; if (w != 0) se += w * Xc(i, ecCol); }
                Sec[a] = se;
            }
        } else {
            std::fill(Pec.begin(), Pec.end(), 0.0);
            std::fill(Sec.begin(), Sec.end(), 0.0);
            Dec = 0.0;
        }
        syncKmT(); tubeMats(); blkSync();
    }

    void eval(const double* vv, double* i, double* Jo) noexcept {
        evalDev(vv, i, Jo);
        if (!c) return;
        const double g = c->gshift;
        if (g != 0.0) for (auto& d : dev) {                                    // 0.16.26: exact split, i(v) = S v + i'(v)
            const int k = d.k;
            if (d.kind == 0) { i[k] -= g * vv[k]; if (Jo) Jo[k * nv + k] -= g; }
            else if (d.kind == 1 || d.kind == 3) {
                i[k] += g * vv[k + 1]; i[k + 1] -= g * (vv[k] + vv[k + 1]);
                if (Jo) { Jo[k * nv + k + 1] += g; Jo[(k + 1) * nv + k] -= g; Jo[(k + 1) * nv + k + 1] -= g; }
            }
        }
    }
    // 0.16.32 M-B: tubes-only evaluation in phases (all exp, then all log1p, then all pow) so the libm latency chains of the tubes of a stage
    // overlap (rude_tube 7-14 % less CPU per sample). Same operations per value as evalDev -> bit-exact (test_tube_eval_il). Only when every
    // device is a pentode (kind 9) or a triode (kind 4), none with the GG grid law, at most 8; otherwise false and evalDev runs per device.
    bool evalTubesIL(const double* vv, double* i, double* Jo) noexcept {
        if constexpr ((GMK_DEV_MASK & ((1u << 4) | (1u << 9))) == 0) return false;   // no tube in this build: per-device path
        constexpr int MX = 8; const int nd = int(dev.size());
        if (nd > MX) return false;
        for (int j = 0; j < nd; ++j) { const Dev& d = dev[j]; if (!((d.kind == 9 && !(d.p[8] > 0.0)) || (d.kind == 4 && !(d.p[7] > 0.0) && !(d.p[10] > 0.0 && d.p[11] > 0.0)))) return false; }
        if (Jo) for (int q = 0; q < nv; ++q) for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) Jo[l * nv + q] = 0.0;
        const double g = GMIN_DEV;
        double A[MX], EA[MX], L1[MX], SG[MX], E1[MX], PW[MX], SV[MX], AT[MX], PU[MX], TH[MX], EG[MX];
        bool on[MX], scr[MX];
        // phase 1: arguments + first exp; independent calls (atan, screen pow, tanh, grid exp)
        for (int j = 0; j < nd; ++j) {
            const Dev& d = dev[j]; const int k = d.k; const double* p = d.p;
            if (d.kind == 4) {
                const double vpk = vv[k], vgk = vv[k + 1];
                on[j] = vpk > 0.0;
                if (on[j]) { const double sv = std::sqrt(p[4] + vpk * vpk); SV[j] = sv; const double a = p[3] * (1.0 / p[0] + vgk / sv); A[j] = a; EA[j] = fastExp(a > 50.0 ? -a : a); }
                if (p[5] > 0.0) { const double vt = p[6] * VT; EG[j] = expCutoff(vgk / vt); }
            } else {
                const double vpk = vv[k], vg2k = vv[k + 1], vg1k = vv[k + 2], mu = p[0], ex = p[1];
                on[j] = !(vpk <= 0.0 || vg2k <= 1e-6);
                if (on[j]) { const double a = p[4] * (1.0 / mu + vg1k / vg2k); A[j] = a; EA[j] = fastExp(a > 50.0 ? -a : a); AT[j] = std::atan(vpk / p[5]); }
                scr[j] = !(vg2k <= 0.0 || (vg2k / mu + vg1k) <= 1e-30);
                if (scr[j]) { const double u2 = vg2k / mu + vg1k; PU[j] = (ex == 1.5 ? u2 * std::sqrt(u2) : std::pow(u2, ex)); TH[j] = vg2k < 0.5 ? fastTanh(vg2k * 100.0) : 1.0; }
                if (p[6] > 0.0) { const double vt = p[7] * VT; EG[j] = expCutoff(vg1k / vt); }
            }
        }
        // phase 2: softplus
        for (int j = 0; j < nd; ++j) if (on[j]) {
            const double a = A[j], ea = EA[j];
            if (a > 50.0) { L1[j] = a + std::log1p(ea); SG[j] = 1.0 / (1.0 + ea); }
            else if (a < -50.0) { L1[j] = ea; SG[j] = ea / (1.0 + ea); }
            else { L1[j] = std::log1p(ea); SG[j] = ea / (1.0 + ea); }
        }
        // phase 3: e1^ex
        for (int j = 0; j < nd; ++j) if (on[j]) {
            const Dev& d = dev[j]; const double* p = d.p; const int k = d.k;
            const double e1 = d.kind == 4 ? (vv[k] / p[3]) * L1[j] : (vv[k + 1] / p[4]) * L1[j]; E1[j] = e1;
            if (e1 > 1e-30) { const double ex = p[1]; PW[j] = ex == 1.5 ? e1 * std::sqrt(e1) : std::pow(e1, ex); }
        }
        // phase 4: assemble (formulas as in evalDev)
        for (int j = 0; j < nd; ++j) {
            const Dev& d = dev[j]; const int k = d.k; const double* p = d.p;
            if (d.kind == 4) {
                const double vpk = vv[k], vgk = vv[k + 1], ex = p[1], kg1 = p[2], kp = p[3], isg = p[5], ng = p[6];
                if (!on[j]) { i[k] = g * vpk; if (Jo) { Jo[k * nv + k] = g; Jo[k * nv + k + 1] = 0.0; } }
                else {
                    const double sv = SV[j], l1p = L1[j], sig = SG[j], e1 = E1[j];
                    if (e1 <= 1e-30) { i[k] = g * vpk; if (Jo) { Jo[k * nv + k] = g; Jo[k * nv + k + 1] = 0.0; } }
                    else {
                        double de1_pk = l1p / kp - (vpk * vpk * vgk / (sv * sv * sv)) * sig;
                        double de1_gk = (vpk / sv) * sig;
                        const double coef = (2.0 / kg1) * PW[j];
                        const double dcoef = ex * coef / e1;
                        i[k] = coef + g * vpk;
                        if (Jo) { Jo[k * nv + k] = dcoef * de1_pk + g; Jo[k * nv + k + 1] = dcoef * de1_gk; }
                    }
                }
                if (isg > 0.0) {
                    const double vt = ng * VT, eg = EG[j];
                    i[k + 1] = isg * (eg - 1.0) + g * vgk;
                    if (Jo) { Jo[(k + 1) * nv + k] = 0.0; Jo[(k + 1) * nv + k + 1] = isg * eg / vt + g; }
                } else { i[k + 1] = g * vgk; if (Jo) { Jo[(k + 1) * nv + k] = 0.0; Jo[(k + 1) * nv + k + 1] = g; } }
            } else {
                const double vpk = vv[k], vg2k = vv[k + 1], vg1k = vv[k + 2], mu = p[0], ex = p[1], kg1 = p[2], kg2 = p[3], kp = p[4], kvb = p[5], isg = p[6], ng = p[7];
                if (!on[j]) { i[k] = g * vpk; if (Jo) Jo[k * nv + k] = g; }
                else {
                    const double l1p = L1[j], sig = SG[j], e1 = E1[j];
                    if (e1 <= 1e-30) { i[k] = g * vpk; if (Jo) Jo[k * nv + k] = g; }
                    else {
                        double at = AT[j], dat = kvb / (kvb * kvb + vpk * vpk);
                        const double base = PW[j] / kg1, dbase = ex * base / e1;
                        double de1_g2 = l1p / kp - (vg1k / vg2k) * sig, de1_g1 = sig;
                        i[k] = base * at + g * vpk;
                        if (Jo) { Jo[k * nv + k] = base * dat + g; Jo[k * nv + k + 1] = dbase * de1_g2 * at; Jo[k * nv + k + 2] = dbase * de1_g1 * at; }
                    }
                }
                if (!scr[j]) { i[k + 1] = g * vg2k; if (Jo) Jo[(k + 1) * nv + k + 1] = g; }
                else {
                    const double u2 = vg2k / mu + vg1k, pu2 = PU[j] / kg2, du2 = ex * pu2 / u2;
                    const double sg = TH[j];
                    const double dsg = vg2k < 0.5 ? 100.0 * (1.0 - sg * sg) : 0.0;
                    i[k + 1] = pu2 * sg + g * vg2k;
                    if (Jo) { Jo[(k + 1) * nv + k + 1] = du2 * sg / mu + pu2 * dsg + g; Jo[(k + 1) * nv + k + 2] = du2 * sg; }
                }
                if (isg > 0.0) { double vt = ng * VT, eg = EG[j]; i[k + 2] = isg * (eg - 1.0) + g * vg1k; if (Jo) Jo[(k + 2) * nv + k + 2] = isg * eg / vt + g; }
                else { i[k + 2] = g * vg1k; if (Jo) Jo[(k + 2) * nv + k + 2] = g; }
            }
        }
        return true;
    }
    bool evalSemiIL(const double* vv, double* i, double* Jo, uint64_t& doneMask, bool& joZeroed) noexcept {
        doneMask = 0;
        joZeroed = false;
#if defined(GMK_KMT_AVX2) && !defined(GMK_DK_LIBM_REF)
        if (!hasAvx2) return false;
        if constexpr ((GMK_DEV_MASK & ((1u << 0) | (1u << 1) | (1u << 3))) == 0) return false;
        const int nd = int(dev.size());
        if (nd == 0) return false;
        double* __restrict ea = eaScratch;
        double* __restrict er = erScratch;
        int off[64];
        uint64_t eligMask = 0;
        int na = 0;
        const int ndCap = (nd < 64) ? nd : 64;
        for (int j = 0; j < ndCap; ++j) {
            const Dev& d = dev[size_t(j)];
            const int kd = d.kind;
            if (kd == 0) {
                if (d.p[3] > 0.0) continue;
                if (na + 1 > 80) continue;
                off[j] = na;
                const double vt = d.p[1] * VT;
                ea[na++] = vv[d.k] / vt;
                eligMask |= (uint64_t(1) << j);
            } else if (kd == 3) {
                if (na + 2 > 80) continue;
                off[j] = na;
                const double vt = d.p[4] * VT;
                ea[na++] = vv[d.k] / vt;
                ea[na++] = vv[d.k + 1] / vt;
                eligMask |= (uint64_t(1) << j);
            } else if (kd == 1) { // kind == 1 BJT
                const double* dc_ = d.c;
                const double* p = d.p;
                const double vbe = vv[d.k], vbc = vv[d.k + 1];
                const int need = 2 + (p[9] != 0.0 ? 1 : 0) + (p[11] != 0.0 ? 1 : 0) + (vbe < dc_[11] ? 1 : 0);
                if (na + need > 80) continue;
                off[j] = na;
                ea[na++] = vbe * dc_[0];
                ea[na++] = vbc * dc_[1];
                if (p[9] != 0.0) ea[na++] = vbe * dc_[2];
                if (p[11] != 0.0) ea[na++] = vbc * dc_[3];
                if (vbe < dc_[11]) ea[na++] = -(vbe + p[17]) * dc_[10];
                eligMask |= (uint64_t(1) << j);
            }
        }
        if (na == 0) return false;
        evalExpBatchAvx2(ea, er, na);
        if (Jo) {
            for (int q = 0; q < nv; ++q) for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) Jo[l * nv + q] = 0.0;
            joZeroed = true;
        }
        const double g = GMIN_DEV;
        // Pre-pass: batch 4-wide AVX2 div/sqrt/div in chunks of 4 for high-injection NKF==0.5 BJTs.
        int bjtIdx[32]; int nbjt = 0;
        alignas(32) double bjtCbe[4], bjtGbe[4], bjtCbc[4], bjtGbc[4], bjtCben[4], bjtGben[4], bjtCbcn[4], bjtGbcn[4];
        alignas(32) double bjtDen[4], bjtArg[4], bjtInvDen[4], bjtSq[4], bjtInvOp[4];
        for (int j = 0; j < ndCap; ++j) {
            if (((eligMask >> j) & 1u) == 0) continue;
            const Dev& d = dev[size_t(j)];
            if (d.kind == 1 && nbjt < 32 && d.p[13] == 0.5 && (d.c[8] != 0.0 || d.c[9] != 0.0)) {
                bjtIdx[nbjt++] = j;
            }
        }
        uint64_t bjtDoneMask = 0;
        for (int b0 = 0; b0 + 4 <= nbjt; b0 += 4) {
            for (int b = 0; b < 4; ++b) {
                const Dev& d = dev[size_t(bjtIdx[b0 + b])]; const int k = d.k; const double* p = d.p; const double* dc_ = d.c;
                int idx = off[bjtIdx[b0 + b]];
                const double IS = p[0], ISE = p[9], ISC = p[11];
                const double vbe = vv[k], vbc = vv[k + 1];
                const double ef = er[idx++], er_ = er[idx++];
                const double cbe = IS * (ef - 1.0) + g * vbe, gbe = IS * ef * dc_[0] + g;
                const double cbc = IS * (er_ - 1.0) + g * vbc, gbc = IS * er_ * dc_[1] + g;
                double cben = 0.0, gben = 0.0, cbcn = 0.0, gbcn = 0.0;
                if (ISE != 0.0) { const double en = er[idx++]; cben = ISE * (en - 1.0); gben = ISE * en * dc_[2]; }
                if (ISC != 0.0) { const double en = er[idx++]; cbcn = ISC * (en - 1.0); gbcn = ISC * en * dc_[3]; }
                if (vbe < dc_[11]) { const double eb = p[19] * er[idx++]; cben -= eb; gben += eb * dc_[10]; }
                double den = 1.0 - dc_[6] * vbc - dc_[7] * vbe;
                if (std::fabs(den) < 1e-12) den = (den >= 0.0) ? 1e-12 : -1e-12;
                bjtCbe[b] = cbe; bjtGbe[b] = gbe; bjtCbc[b] = cbc; bjtGbc[b] = gbc;
                bjtCben[b] = cben; bjtGben[b] = gben; bjtCbcn[b] = cbcn; bjtGbcn[b] = gbcn;
                bjtDen[b] = den;
                bjtArg[b] = std::max(1.0 + 4.0 * (dc_[8] * cbe + dc_[9] * cbc), 1e-30);
            }
            bjt4HighInjAvx2(bjtDen, bjtArg, bjtInvDen, bjtSq, bjtInvOp);
            for (int b = 0; b < 4; ++b) {
                const int dj = bjtIdx[b0 + b];
                const Dev& d = dev[size_t(dj)]; const int k = d.k; const double* dc_ = d.c;
                const double invDen = bjtInvDen[b], sq = bjtSq[b], invOp = bjtInvOp[b];
                const double cbe = bjtCbe[b], gbe = bjtGbe[b], cbc = bjtCbc[b], gbc = bjtGbc[b];
                const double iqb = 2.0 * bjtDen[b] * invOp;
                const double it = (cbe - cbc) * iqb;
                i[k] = it - cbc * dc_[5] - bjtCbcn[b];
                i[k + 1] = cbe * dc_[4] + bjtCben[b] + cbc * dc_[5] + bjtCbcn[b];
                if (Jo) {
                    const double dsqInvOp = (bjtArg[b] > 1e-30) ? (2.0 / (sq + bjtArg[b])) : 0.0;
                    const double idqbe = invDen * dc_[7] + dsqInvOp * dc_[8] * gbe;
                    const double idqbc = invDen * dc_[6] + dsqInvOp * dc_[9] * gbc;
                    Jo[k * nv + k] = gbe * iqb - it * idqbe;
                    Jo[k * nv + k + 1] = -gbc * iqb - it * idqbc - gbc * dc_[5] - bjtGbcn[b];
                    Jo[(k + 1) * nv + k] = gbe * dc_[4] + bjtGben[b];
                    Jo[(k + 1) * nv + k + 1] = gbc * dc_[5] + bjtGbcn[b];
                }
                bjtDoneMask |= (uint64_t(1) << dj);
            }
        }
        for (int j = 0; j < ndCap; ++j) {
            if (((eligMask >> j) & 1u) == 0) continue;
            if (((bjtDoneMask >> j) & 1u) != 0) continue;
            const Dev& d = dev[size_t(j)]; const int k = d.k; const double* p = d.p;
            int idx = off[j];
            if (d.kind == 0) {
                const double vt = p[1] * VT, e = er[idx++];
                i[k] = p[0] * (e - 1.0) + g * vv[k];
                if (Jo) Jo[k * nv + k] = p[0] * e / vt + g;
            } else if (d.kind == 3) {
                const double vgs = vv[k], vgd = vv[k + 1], vto = p[0], beta = p[1], lam = p[2], is = p[3], vt = p[4] * VT;
                const double egs = er[idx++], egd = er[idx++];
                const double iggs = is * (egs - 1.0) + g * vgs, ggs = is * egs / vt + g;
                const double iggd = is * (egd - 1.0) + g * vgd, ggd = is * egd / vt + g;
                const double vds = vgs - vgd;
                double cd = 0.0, dcd_gs = 0.0, dcd_gd = 0.0;
                if (vds >= 0.0) {
                    const double vgst = vgs - vto;
                    if (vgst > 0.0) {
                        const double lmod = 1.0 + lam * vds;
                        if (vgst <= vds) {
                            cd = beta * vgst * vgst * lmod;
                            dcd_gs = 2.0 * beta * vgst * lmod + beta * vgst * vgst * lam;
                            dcd_gd = -beta * vgst * vgst * lam;
                        } else {
                            cd = beta * vds * (2.0 * vgst - vds) * lmod;
                            dcd_gs = beta * (2.0 * vgst * lmod + vds * (2.0 * vgst - vds) * lam);
                            dcd_gd = -beta * ((2.0 * vgst - 2.0 * vds) * lmod + vds * (2.0 * vgst - vds) * lam);
                        }
                    }
                } else {
                    const double vgdt = vgd - vto;
                    if (vgdt > 0.0) {
                        const double lmod = 1.0 - lam * vds, va = -vds;
                        if (vgdt <= va) {
                            cd = -beta * vgdt * vgdt * lmod;
                            dcd_gs = beta * vgdt * vgdt * lam;
                            dcd_gd = -2.0 * beta * vgdt * lmod - beta * vgdt * vgdt * lam;
                        } else {
                            cd = -beta * va * (2.0 * vgdt - va) * lmod;
                            dcd_gs = beta * ((2.0 * vgdt - 2.0 * va) * lmod + va * (2.0 * vgdt - va) * lam);
                            dcd_gd = -beta * (2.0 * vgdt * lmod + va * (2.0 * vgdt - va) * lam);
                        }
                    }
                }
                i[k] = cd - iggd; i[k + 1] = iggs + iggd;
                if (Jo) {
                    Jo[k * nv + k] = dcd_gs; Jo[k * nv + k + 1] = dcd_gd - ggd;
                    Jo[(k + 1) * nv + k] = ggs; Jo[(k + 1) * nv + k + 1] = ggd;
                }
            } else { // scalar BJT (tail < 4 or non-NKF==0.5)
                const double IS = p[0], ISE = p[9], ISC = p[11], NKF = p[13];
                const double* dc_ = d.c;
                const double vbe = vv[k], vbc = vv[k + 1];
                const double ef = er[idx++], er_ = er[idx++];
                const double cbe = IS * (ef - 1.0) + g * vbe, gbe = IS * ef * dc_[0] + g;
                const double cbc = IS * (er_ - 1.0) + g * vbc, gbc = IS * er_ * dc_[1] + g;
                double cben = 0.0, gben = 0.0, cbcn = 0.0, gbcn = 0.0;
                if (ISE != 0.0) { const double en = er[idx++]; cben = ISE * (en - 1.0); gben = ISE * en * dc_[2]; }
                if (ISC != 0.0) { const double en = er[idx++]; cbcn = ISC * (en - 1.0); gbcn = ISC * en * dc_[3]; }
                if (vbe < dc_[11]) { const double eb = p[19] * er[idx++]; cben -= eb; gben += eb * dc_[10]; }
                const double ova = dc_[6], ovb = dc_[7];
                double den = 1.0 - ova * vbc - ovb * vbe;
                if (std::fabs(den) < 1e-12) den = (den >= 0.0) ? 1e-12 : -1e-12;
                double iqb, idqbe, idqbc;
                if (dc_[8] == 0.0 && dc_[9] == 0.0) {
                    const double q1 = 1.0 / den;
                    iqb = den; idqbe = q1 * ovb; idqbc = q1 * ova;
                } else if (NKF == 0.5) {
                    const double q2 = dc_[8] * cbe + dc_[9] * cbc;
                    const double arg = std::max(1.0 + 4.0 * q2, 1e-30);
                    const double sq = std::sqrt(arg);
                    const double invDen = 1.0 / den;
                    const double invOp = 1.0 / (1.0 + sq);
                    const double dsqInvOp = (1.0 + 4.0 * q2 > 0.0) ? (2.0 / (sq + arg)) : 0.0;
                    iqb = 2.0 * den * invOp;
                    idqbe = invDen * ovb + dsqInvOp * dc_[8] * gbe;
                    idqbc = invDen * ova + dsqInvOp * dc_[9] * gbc;
                } else {
                    const double q1 = 1.0 / den, dq1be = q1 * q1 * ovb, dq1bc = q1 * q1 * ova;
                    const double q2 = dc_[8] * cbe + dc_[9] * cbc;
                    const double arg = std::max(1.0 + 4.0 * q2, 1e-30), sq = std::pow(arg, NKF);
                    const double qb = q1 * (1.0 + sq) * 0.5;
                    const double dsq = (1.0 + 4.0 * q2 > 0.0) ? (NKF * 4.0 * std::pow(arg, NKF - 1.0)) : 0.0;
                    iqb = 1.0 / qb;
                    idqbe = iqb * (dq1be * (1.0 + sq) * 0.5 + q1 * dsq * dc_[8] * gbe * 0.5);
                    idqbc = iqb * (dq1bc * (1.0 + sq) * 0.5 + q1 * dsq * dc_[9] * gbc * 0.5);
                }
                const double it = (cbe - cbc) * iqb;
                i[k] = it - cbc * dc_[5] - cbcn;
                i[k + 1] = cbe * dc_[4] + cben + cbc * dc_[5] + cbcn;
                if (Jo) {
                    Jo[k * nv + k] = gbe * iqb - it * idqbe;
                    Jo[k * nv + k + 1] = -gbc * iqb - it * idqbc - gbc * dc_[5] - gbcn;
                    Jo[(k + 1) * nv + k] = gbe * dc_[4] + gben;
                    Jo[(k + 1) * nv + k + 1] = gbc * dc_[5] + gbcn;
                }
            }
        }
        doneMask = eligMask;
        if (nd <= 64) {
            const uint64_t allMask = (nd == 64) ? ~uint64_t(0) : ((uint64_t(1) << nd) - 1u);
            return eligMask == allMask;
        }
        return false;
#else
        (void)vv; (void)i; (void)Jo; return false;
#endif
    }
    void evalDev(const double* vv, double* i, double* Jo) noexcept {
#ifndef GMK_TUBE_IL_OFF
        if (evalTubesIL(vv, i, Jo)) return;
#endif
        uint64_t doneMask = 0;
        bool joZeroed = false;
        if (evalSemiIL(vv, i, Jo, doneMask, joZeroed)) return;
        if (Jo && !joZeroed) for (int q = 0; q < nv; ++q) for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) Jo[l * nv + q] = 0.0;
        const double g = GMIN_DEV;
        for (int dj = 0; dj < int(dev.size()); ++dj) {
            if (dj < 64 && ((doneMask >> dj) & 1u) != 0) continue;
            auto& d = dev[size_t(dj)];
            int k = d.k; const double* p = d.p;
            if constexpr ((GMK_DEV_MASK & (1u << 2)) != 0) if (d.kind == 2) {
                double ls = p[0], L = p[1], l0 = p[2], a = (vv[k] + l0) / ls;
                if (l0 == 0.0 && p[3] <= 0.0 && std::fabs(a) < 1.0) {   // small signal: series, no libm
                    double shm, chm; sinhCoshM1(a, shm, chm); i[k] = ls / L * shm; if (Jo) Jo[k * nv + k] = chm / L; continue; }
                double a0 = std::max(-50.0, std::min(50.0, l0 / ls)), c0 = (l0 == 0.0) ? 1.0 : std::cosh(a0), s0 = (l0 == 0.0) ? 0.0 : std::sinh(a0);   // cosh(0) = 1, sinh(0) = 0
                double ac = std::max(-50.0, std::min(50.0, a)), ch, sh; if (std::fabs(ac) >= 1.0) { const double e_ = fastExp(ac), ei_ = 1.0 / e_; ch = 0.5 * (e_ + ei_); sh = 0.5 * (e_ - ei_) + (a - ac) * ch; } else { ch = std::cosh(ac); sh = std::sinh(ac) + (a - ac) * ch; }
                double ik = ls / L * (sh - s0) - c0 * vv[k] / L, gk = (ch - c0) / L;
                if (p[3] > 0.0) { double th = fastTanh((vv[k] - p[4]) / ls); ik += p[3] * th; gk += p[3] * (1.0 - th * th) / ls; }
                i[k] = ik; if (Jo) Jo[k * nv + k] = gk;
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 12)) != 0) if (d.kind == 12) {
                const ChanPoint o = chanAt(d, p[9] + vv[k]); i[k] = o.i - p[10] - vv[k] / p[8]; if (Jo) Jo[k * nv + k] = o.g - 1.0 / p[8];
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 0)) != 0) if (d.kind == 0) {
                double vt = p[1] * VT, e = expCutoff(vv[k] / vt);
                double ik = p[0] * (e - 1.0) + g * vv[k], gk = p[0] * e / vt + g;
                if (p[3] > 0.0 && vv[k] < 0.0) {
                    double ibv = p[4] > 0.0 ? p[4] : 1e-3, vb = (p[5] > 0.0 ? p[5] : p[1]) * VT;
                    double er = expCutoff(-(vv[k] + p[3]) / vb);
                    double er0 = fastExp(std::max(-p[3] / vb, -200.0));
                    ik -= ibv * (er - er0); gk += ibv * er / vb;
                }
                i[k] = ik; if (Jo) Jo[k * nv + k] = gk;
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 3)) != 0) if (d.kind == 3) {
                const double vgs = vv[k], vgd = vv[k + 1], vto = p[0], beta = p[1], lam = p[2], is = p[3], vt = p[4] * VT;
                double egs = expCutoff(vgs / vt), egd = expCutoff(vgd / vt);
                double iggs = is * (egs - 1.0) + g * vgs, ggs = is * egs / vt + g;
                double iggd = is * (egd - 1.0) + g * vgd, ggd = is * egd / vt + g;
                double vds = vgs - vgd, cd = 0.0, dcd_gs = 0.0, dcd_gd = 0.0;
                if (vds >= 0.0) {
                    double vgst = vgs - vto;
                    if (vgst > 0.0) {
                        double lmod = 1.0 + lam * vds;
                        if (vgst <= vds) {
                            cd = beta * vgst * vgst * lmod;
                            dcd_gs = 2.0 * beta * vgst * lmod + beta * vgst * vgst * lam;
                            dcd_gd = -beta * vgst * vgst * lam;
                        } else {
                            cd = beta * vds * (2.0 * vgst - vds) * lmod;
                            dcd_gs = beta * (2.0 * vgst * lmod + vds * (2.0 * vgst - vds) * lam);
                            dcd_gd = -beta * ((2.0 * vgst - 2.0 * vds) * lmod + vds * (2.0 * vgst - vds) * lam);
                        }
                    }
                } else {
                    double vgdt = vgd - vto;
                    if (vgdt > 0.0) {
                        double lmod = 1.0 - lam * vds, va = -vds;
                        if (vgdt <= va) {
                            cd = -beta * vgdt * vgdt * lmod;
                            dcd_gs = beta * vgdt * vgdt * lam;
                            dcd_gd = -2.0 * beta * vgdt * lmod - beta * vgdt * vgdt * lam;
                        } else {
                            cd = -beta * va * (2.0 * vgdt - va) * lmod;
                            dcd_gs = beta * ((2.0 * vgdt - 2.0 * va) * lmod + va * (2.0 * vgdt - va) * lam);
                            dcd_gd = -beta * (2.0 * vgdt * lmod + va * (2.0 * vgdt - va) * lam);
                        }
                    }
                }
                i[k] = cd - iggd; i[k + 1] = iggs + iggd;
                if (Jo) {
                    Jo[k * nv + k] = dcd_gs; Jo[k * nv + k + 1] = dcd_gd - ggd;
                    Jo[(k + 1) * nv + k] = ggs; Jo[(k + 1) * nv + k + 1] = ggd;
                }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 11)) != 0) if (d.kind == 11) {
                // Shichman-Hodges Level 1 MOSFET (ngspice-39 convention: v0 = v_DS, v1 = v_GS, pol via Nv/Ni).
                // p[0]=KP, p[1]=VTO, p[2]=LAMBDA, p[3]=IS_BD (0 disables), p[4]=N_BD (default 1.0).
                // p[5]=GAMMA > 0: third port v2 = v_BS, body effect with p[6]=PHI as ngspice mos1; its bulk diodes are kind 0 devices.
                // When vds < 0, swap effective D/S (va=-vds, vgd=vgs-vds); body diode (anode=S/B, cathode=D) conducts for -vds > 0.
                const double vds = vv[k], vgs = vv[k + 1], kp = p[0], lam = p[2], is_bd = p[3];
                double vto = p[1], arg = 0.0;
                if (p[5] > 0.0) {
                    const double vb = vv[k + 2] - (vds < 0.0 ? vds : 0.0), s0 = std::sqrt(p[6]);
                    const double s = vb <= 0.0 ? std::sqrt(p[6] - vb) : std::max(0.0, s0 - vb / (2.0 * s0));
                    vto += p[5] * (s - s0);
                    if (s > 0.0) arg = p[5] / (2.0 * (vb <= 0.0 ? s : s0));
                }
                double id_ch = 0.0, gds_ch = 0.0, gm_ch = 0.0;
                if (vds >= 0.0) {
                    const double vgst = vgs - vto;
                    if (vgst > 0.0) {
                        const double lmod = 1.0 + lam * vds;
                        if (vgst <= vds) {
                            id_ch = 0.5 * kp * vgst * vgst * lmod;
                            gm_ch = kp * vgst * lmod;
                            gds_ch = 0.5 * kp * vgst * vgst * lam;
                        } else {
                            id_ch = kp * (vgst - 0.5 * vds) * vds * lmod;
                            gm_ch = kp * vds * lmod;
                            gds_ch = kp * ((vgst - vds) * lmod + (vgst - 0.5 * vds) * vds * lam);
                        }
                    }
                } else {
                    const double va = -vds, vgdt = (vgs - vds) - vto;
                    if (vgdt > 0.0) {
                        const double lmod = 1.0 + lam * va;
                        double id_rev, gm_rev, gds_rev;
                        if (vgdt <= va) {
                            id_rev = 0.5 * kp * vgdt * vgdt * lmod;
                            gm_rev = kp * vgdt * lmod;
                            gds_rev = 0.5 * kp * vgdt * vgdt * lam;
                        } else {
                            id_rev = kp * (vgdt - 0.5 * va) * va * lmod;
                            gm_rev = kp * va * lmod;
                            gds_rev = kp * ((vgdt - va) * lmod + (vgdt - 0.5 * va) * va * lam);
                        }
                        id_ch = -id_rev;
                        gm_ch = -gm_rev;
                        gds_ch = gds_rev + gm_rev;
                    }
                }
                double i_bd = 0.0, g_bd = 0.0;
                if (is_bd > 0.0) {
                    const double n_bd = p[4] > 0.0 ? p[4] : 1.0, vt_bd = n_bd * VT;
                    const double ebd = expCutoff(-vds / vt_bd);
                    i_bd = -is_bd * (ebd - 1.0);
                    g_bd = is_bd * ebd / vt_bd;
                }
                i[k] = id_ch + i_bd + g * vds;
                i[k + 1] = g * vgs;
                if (Jo) {
                    Jo[k * nv + k] = gds_ch + g_bd + g; Jo[k * nv + k + 1] = gm_ch;
                    Jo[(k + 1) * nv + k] = 0.0;        Jo[(k + 1) * nv + k + 1] = g;
                }
                if (p[5] > 0.0) {
                    i[k + 2] = g * vv[k + 2];
                    if (Jo) {
                        const double gmb = gm_ch * arg;
                        if (vds < 0.0) Jo[k * nv + k] -= gmb;
                        Jo[k * nv + k + 2] = gmb; Jo[(k + 1) * nv + k + 2] = 0.0;
                        Jo[(k + 2) * nv + k] = 0.0; Jo[(k + 2) * nv + k + 1] = 0.0; Jo[(k + 2) * nv + k + 2] = g;
                    }
                }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 4)) != 0) if (d.kind == 4) {
                const double vpk = vv[k], vgk = vv[k + 1], mu = p[0], ex = p[1], kg1 = p[2], kp = p[3], kvb = p[4], isg = p[5], ng = p[6];
                if (vpk <= 0.0) {
                    i[k] = g * vpk;
                    if (Jo) { Jo[k * nv + k] = g; Jo[k * nv + k + 1] = 0.0; }
                } else {
                    double sv = std::sqrt(kvb + vpk * vpk);
                    double a = kp * (1.0 / mu + vgk / sv), l1p = 0.0, sig = 0.0;
                    if (a > 50.0) { double ea = fastExp(-a); l1p = a + std::log1p(ea); sig = 1.0 / (1.0 + ea); }
                    else if (a < -50.0) { double ea = fastExp(a); l1p = ea; sig = ea / (1.0 + ea); }
                    else { double ea = fastExp(a); l1p = std::log1p(ea); sig = ea / (1.0 + ea); }
                    double e1 = (vpk / kp) * l1p;
                    if (e1 <= 1e-30) {
                        i[k] = g * vpk;
                        if (Jo) { Jo[k * nv + k] = g; Jo[k * nv + k + 1] = 0.0; }
                    } else {
                        double de1_pk = l1p / kp - (vpk * vpk * vgk / (sv * sv * sv)) * sig;
                        double de1_gk = (vpk / sv) * sig;
                        const double coef = (2.0 / kg1) * (ex == 1.5 ? e1 * std::sqrt(e1) : std::pow(e1, ex));
                        const double dcoef = ex * coef / e1;
                        i[k] = coef + g * vpk;
                        if (Jo) { Jo[k * nv + k] = dcoef * de1_pk + g; Jo[k * nv + k + 1] = dcoef * de1_gk; }
                    }
                }
                if (p[7] > 0.0) {                                             // GG XI CG
                    double ig, dig; gridCurrent(vgk, p[7], p[8], p[9], ig, dig);
                    i[k + 1] = ig + g * vgk;
                    if (Jo) { Jo[(k + 1) * nv + k] = 0.0; Jo[(k + 1) * nv + k + 1] = dig + g; }
                } else if (isg > 0.0) {
                    double vt = ng * VT, eg = expCutoff(vgk / vt);
                    i[k + 1] = isg * (eg - 1.0) + g * vgk;
                    if (Jo) { Jo[(k + 1) * nv + k] = 0.0; Jo[(k + 1) * nv + k + 1] = isg * eg / vt + g; }
                } else {
                    i[k + 1] = g * vgk;
                    if (Jo) { Jo[(k + 1) * nv + k] = 0.0; Jo[(k + 1) * nv + k + 1] = g; }
                }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 6)) != 0) if (d.kind == 6) {
                double vt = p[1] * VT, e = expCutoff(vv[k] / vt);
                i[k] = p[0] * (e - 1.0) + g * vv[k];
                const double u_eff = (p[13] > 0.0 && p[11] > 0.0 && p[12] > 0.0) ? ((1.0 - p[13]) * p[10] + p[13] * p[14]) : p[10];
                double xc = std::pow(std::max(u_eff, 0.0) / p[3], p[6]), gldr = 1.0 / p[4] + xc / (p[5] + p[9] * xc);
                i[k + 1] = gldr * vv[k + 1];
                if (Jo) { Jo[k * nv + k] = p[0] * e / vt + g; Jo[k * nv + k + 1] = 0.0; Jo[(k + 1) * nv + k] = 0.0; Jo[(k + 1) * nv + k + 1] = gldr; }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 7)) != 0) if (d.kind == 7) {
                const double ec_mv = p[0], r_in = p[1], i_max = p[2], alpha = fastLog(10.0) / (20.0 * ec_mv);
                double av = alpha * vv[k + 1], arg = std::max(-10.0, std::min(10.0, av)), gain = fastExp(arg);
                double iin = vv[k] / r_in, iraw = -iin * gain;
                i[k] = iin; if (Jo) Jo[k * nv + k] = 1.0 / r_in;
                if (i_max > 0.0) {
                    double th = fastTanh(iraw / i_max), sech2 = 1.0 - th * th;
                    i[k + 1] = i_max * th;
                    if (Jo) { Jo[(k + 1) * nv + k] = -(gain / r_in) * sech2; Jo[(k + 1) * nv + k + 1] = (av > -10.0 && av < 10.0) ? (-iin * gain * alpha) * sech2 : 0.0; }
                } else {
                    i[k + 1] = iraw;
                    if (Jo) { Jo[(k + 1) * nv + k] = -gain / r_in; Jo[(k + 1) * nv + k + 1] = (av > -10.0 && av < 10.0) ? (-iin * gain * alpha) : 0.0; }
                }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 8)) != 0) if (d.kind == 8) {
                const double vt_o = p[0], is_a = p[1], n_a = p[2], vt_a = n_a * VT;
                double ea = expCutoff(vv[k + 1] / vt_a), i_abc = is_a * (ea - 1.0) + g * vv[k + 1], g_abc = is_a * ea / vt_a + g;
                double arg = std::max(-50.0, std::min(50.0, vv[k] / (2.0 * vt_o))), th = fastTanh(arg), sech2 = 1.0 - th * th;
                i[k] = -i_abc * th; i[k + 1] = i_abc;
                if (Jo) { Jo[k * nv + k] = -i_abc * sech2 / (2.0 * vt_o); Jo[k * nv + k + 1] = -g_abc * th; Jo[(k + 1) * nv + k + 1] = g_abc; }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 9)) != 0) if (d.kind == 9) {
                const double vpk = vv[k], vg2k = vv[k + 1], vg1k = vv[k + 2], mu = p[0], ex = p[1], kg1 = p[2], kg2 = p[3], kp = p[4], kvb = p[5], isg = p[6], ng = p[7];
                if (vpk <= 0.0 || vg2k <= 1e-6) { i[k] = g * vpk; if (Jo) Jo[k * nv + k] = g; }
                else {
                    double a = kp * (1.0 / mu + vg1k / vg2k), ea, l1p, sig;
                    if (a > 50.0) { ea = fastExp(-a); l1p = a + std::log1p(ea); sig = 1.0 / (1.0 + ea); }
                    else if (a < -50.0) { ea = fastExp(a); l1p = ea; sig = ea / (1.0 + ea); }
                    else { ea = fastExp(a); l1p = std::log1p(ea); sig = ea / (1.0 + ea); }
                    double e1 = (vg2k / kp) * l1p;
                    if (e1 <= 1e-30) { i[k] = g * vpk; if (Jo) Jo[k * nv + k] = g; }
                    else {
                        double at = std::atan(vpk / kvb), dat = kvb / (kvb * kvb + vpk * vpk);
                        const double base = (ex == 1.5 ? e1 * std::sqrt(e1) : std::pow(e1, ex)) / kg1, dbase = ex * base / e1;
                        double de1_g2 = l1p / kp - (vg1k / vg2k) * sig, de1_g1 = sig;
                        i[k] = base * at + g * vpk;
                        if (Jo) { Jo[k * nv + k] = base * dat + g; Jo[k * nv + k + 1] = dbase * de1_g2 * at; Jo[k * nv + k + 2] = dbase * de1_g1 * at; }
                    }
                }
                if (vg2k <= 0.0 || (vg2k / mu + vg1k) <= 1e-30) { i[k + 1] = g * vg2k; if (Jo) Jo[(k + 1) * nv + k + 1] = g; }
                else {
                    double u2 = vg2k / mu + vg1k, pu2 = (ex == 1.5 ? u2 * std::sqrt(u2) : std::pow(u2, ex)) / kg2, du2 = ex * pu2 / u2;
                    const double sg = vg2k < 0.5 ? fastTanh(vg2k * 100.0) : 1.0;
                    const double dsg = vg2k < 0.5 ? 100.0 * (1.0 - sg * sg) : 0.0;
                    i[k + 1] = pu2 * sg + g * vg2k;
                    if (Jo) { Jo[(k + 1) * nv + k + 1] = du2 * sg / mu + pu2 * dsg + g; Jo[(k + 1) * nv + k + 2] = du2 * sg; }
                }
                if (p[8] > 0.0) { double ig, dig; gridCurrent(vg1k, p[8], p[9], p[10], ig, dig); i[k + 2] = ig + g * vg1k; if (Jo) Jo[(k + 2) * nv + k + 2] = dig + g; }   // GG XI CG
                else if (isg > 0.0) { double vt = ng * VT, eg = expCutoff(vg1k / vt); i[k + 2] = isg * (eg - 1.0) + g * vg1k; if (Jo) Jo[(k + 2) * nv + k + 2] = isg * eg / vt + g; }
                else { i[k + 2] = g * vg1k; if (Jo) Jo[(k + 2) * nv + k + 2] = g; }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 5)) != 0) if (d.kind == 5) {
                const double a0 = p[0], vsl = p[1];
                double th = fastTanh(std::max(-50.0, std::min(50.0, a0 * vv[k] / vsl)));
                i[k] = -vsl * th;
                if (Jo) Jo[k * nv + k] = -a0 * (1.0 - th * th);
                const double e = vv[k + 1] - p[2], lim = kAwSpan * p[3];     // anti-windup, same as dk_engine.py (AW_SPAN, AW_OVER 0.5)
                if (std::fabs(e) > lim) {
                    const double aw = vsl / (0.5 * p[3]);
                    i[k] += aw * (e - std::copysign(lim, e));
                    if (Jo) Jo[k * nv + k + 1] = aw;
                }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 10)) != 0) if (d.kind == 10) {
                const double vmid = p[0], vhalf = p[1];
                double th = fastTanh(std::max(-50.0, std::min(50.0, (vv[k] - vmid) / vhalf)));
                i[k] = -(vmid + vhalf * th);
                if (Jo) Jo[k * nv + k] = -(1.0 - th * th);
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 1)) != 0) if (d.kind == 1) {
                const double IS = p[0], ISE = p[9], ISC = p[11], NKF = p[13];
                const double* dc_ = d.c;
                double vbe = vv[k], vbc = vv[k + 1];
                double ef = expCutoff(vbe * dc_[0]), er = expCutoff(vbc * dc_[1]);
                double cbe = IS * (ef - 1) + g * vbe, gbe = IS * ef * dc_[0] + g;
                double cbc = IS * (er - 1) + g * vbc, gbc = IS * er * dc_[1] + g;
                double cben = 0, gben = 0, cbcn = 0, gbcn = 0;
                if (ISE != 0) { double en = expCutoff(vbe * dc_[2]); cben = ISE * (en - 1); gben = ISE * en * dc_[2]; }
                if (ISC != 0) { double en = expCutoff(vbc * dc_[3]); cbcn = ISC * (en - 1); gbcn = ISC * en * dc_[3]; }
                const double ova = dc_[6], ovb = dc_[7];
                double den = 1 - ova * vbc - ovb * vbe; if (std::fabs(den) < 1e-12) den = (den >= 0) ? 1e-12 : -1e-12;
                double iqb, dqbbe, dqbbc;
                if (dc_[8] == 0.0 && dc_[9] == 0.0) {
                    const double q1 = 1.0 / den;
                    iqb = den;
                    dqbbe = q1 * q1 * ovb;
                    dqbbc = q1 * q1 * ova;
                } else {
                    const double q1 = 1.0 / den, dq1be = q1 * q1 * ovb, dq1bc = q1 * q1 * ova;
                    const double q2 = dc_[8] * cbe + dc_[9] * cbc;
                    const double arg = std::max(1 + 4 * q2, 1e-30), sq = (NKF == 0.5) ? std::sqrt(arg) : std::pow(arg, NKF);
                    const double qb = q1 * (1 + sq) / 2;
                    const double dsq = (1 + 4 * q2 > 0) ? ((NKF == 0.5) ? 2.0 / sq : NKF * 4 * std::pow(arg, NKF - 1)) : 0.0;
                    iqb = 1.0 / qb;
                    dqbbe = dq1be * (1 + sq) / 2 + q1 * dsq * dc_[8] * gbe / 2;
                    dqbbc = dq1bc * (1 + sq) / 2 + q1 * dsq * dc_[9] * gbc / 2;
                }
                if (vbe < dc_[11]) { const double eb = p[19] * expCutoff(-(vbe + p[17]) * dc_[10]); cben -= eb; gben += eb * dc_[10]; }   // reverse breakdown, base current only
                double it = (cbe - cbc) * iqb;
                i[k] = it - cbc * dc_[5] - cbcn;
                i[k + 1] = cbe * dc_[4] + cben + cbc * dc_[5] + cbcn;
                if (Jo) {
                    Jo[k * nv + k] = gbe * iqb - it * iqb * dqbbe;
                    Jo[k * nv + k + 1] = -gbc * iqb - it * iqb * dqbbc - gbc * dc_[5] - gbcn;
                    Jo[(k + 1) * nv + k] = gbe * dc_[4] + gben;
                    Jo[(k + 1) * nv + k + 1] = gbc * dc_[5] + gbcn;
                }
            }
        }
    }

    bool limit(double* vnew, const double* vold) noexcept {
        bool hit = false;
        for (auto& d : dev) {
            const double* p = d.p; int k = d.k;
            if constexpr ((GMK_DEV_MASK & (1u << 2)) != 0) if (d.kind == 2) continue;
            if constexpr ((GMK_DEV_MASK & (1u << 12)) != 0) if (d.kind == 12) continue;
            if constexpr ((GMK_DEV_MASK & (1u << 0)) != 0) if (d.kind == 0) {
                double vt = p[1] * VT, a = vnew[k];
                double vn_ = pnjlim(a, vold[k], vt, vcrit[k]);
                if (p[3] > 0.0 && vn_ < -p[3]) {
                    double ibv = p[4] > 0.0 ? p[4] : 1e-3, vb = (p[5] > 0.0 ? p[5] : p[1]) * VT;
                    double vcr = vb * std::log(vb / (std::sqrt(2.0) * ibv));
                    vn_ = -p[3] - pnjlim(-(vn_ + p[3]), -(vold[k] + p[3]), vb, vcr);
                }
                vnew[k] = vn_; hit |= vn_ != a; continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 3)) != 0) if (d.kind == 3) {
                double vt = p[4] * VT, a = vnew[k], b = vnew[k + 1];
                vnew[k] = pnjlim(a, vold[k], vt, vcrit[k]); vnew[k + 1] = pnjlim(b, vold[k + 1], vt, vcrit[k + 1]);
                hit |= (vnew[k] != a) || (vnew[k + 1] != b); continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 11)) != 0) if (d.kind == 11) {
                if (p[3] > 0.0) {
                    const double n_bd = p[4] > 0.0 ? p[4] : 1.0, vt = n_bd * VT;
                    const double vbd_n = -vnew[k], vbd_o = -vold[k];
                    const double vbd_l = pnjlim(vbd_n, vbd_o, vt, vcrit[k]);
                    if (vbd_l != vbd_n) { vnew[k] = -vbd_l; hit = true; }
                }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 4)) != 0) if (d.kind == 4) {
                if (p[5] > 0.0 && !(p[7] > 0.0)) {
                    double vt = p[6] * VT, b = vnew[k + 1];
                    vnew[k + 1] = pnjlim(b, vold[k + 1], vt, vcrit[k + 1]);
                    hit |= vnew[k + 1] != b;
                } else if (p[7] > 0.0) hit |= gridStepLimit(vnew[k + 1], vold[k + 1]);
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 6)) != 0) if (d.kind == 6) { double vt = p[1] * VT, a = vnew[k]; vnew[k] = pnjlim(a, vold[k], vt, vcrit[k]); hit |= vnew[k] != a; continue; }
            if constexpr ((GMK_DEV_MASK & (1u << 7)) != 0) if (d.kind == 7) continue;
            if constexpr ((GMK_DEV_MASK & (1u << 8)) != 0) if (d.kind == 8) { double vt = p[2] * VT, b = vnew[k + 1]; vnew[k + 1] = pnjlim(b, vold[k + 1], vt, vcrit[k + 1]); hit |= vnew[k + 1] != b; continue; }
            if constexpr ((GMK_DEV_MASK & (1u << 9)) != 0) if (d.kind == 9) {
                if (vold[k] > 1e-9 && vnew[k] <= 0.0) { vnew[k] = 0.1 * vold[k]; hit = true; }
                if (vold[k + 1] > 1e-9 && vnew[k + 1] <= 0.0) { vnew[k + 1] = 0.1 * vold[k + 1]; hit = true; }
                if (p[8] > 0.0) hit |= gridStepLimit(vnew[k + 2], vold[k + 2]);
                else if (p[6] > 0.0) {
                    double vt = p[7] * VT, c_ = vnew[k + 2];
                    vnew[k + 2] = pnjlim(c_, vold[k + 2], vt, vcrit[k + 2]);
                    hit |= vnew[k + 2] != c_;
                }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 5)) != 0) if (d.kind == 5) {
                double vc = p[2] / p[0], vw = 2.0 * p[3] / p[0];
                if ((vold[k] - vc) * (vnew[k] - vc) < 0.0 && std::fabs(vnew[k] - vold[k]) > 5.0 * vw) { vnew[k] = vc; hit = true; }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 10)) != 0) if (d.kind == 10) {       // G4: same step limit as dk_engine.py (OPAMP_O)
                const double a = vold[k] - p[0], b = vnew[k] - p[0], m_ = std::max(p[1], 2.0 * std::fabs(a));
                if (a * b < 0.0 && std::fabs(b - a) > p[1]) { vnew[k] = p[0]; hit = true; }
                else if (std::fabs(b) > m_) { vnew[k] = p[0] + std::copysign(m_, b); hit = true; }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 1)) != 0) if (d.kind == 1) {
                double a = vnew[k], b = vnew[k + 1];
                vnew[k] = pnjlim(a, vold[k], p[3] * VT, vcrit[k]); vnew[k + 1] = pnjlim(b, vold[k + 1], p[4] * VT, vcrit[k + 1]);
                if (p[17] > 0.0 && vnew[k] < -p[17]) vnew[k] = -p[17] - pnjlim(-(vnew[k] + p[17]), -(vold[k] + p[17]), p[18] * VT, d.c[12]);
                hit |= (vnew[k] != a) || (vnew[k + 1] != b);
            }
        }
        return hit;
    }

    static double coreI(double vv, double ls, double L, double l0, double& gk) noexcept {
        const double a = (vv + l0) / ls;
        if (l0 == 0.0 && std::fabs(a) < 1.0) { double shm, chm; sinhCoshM1(a, shm, chm); gk = chm / L; return ls / L * shm; }
        const double a0 = std::max(-50.0, std::min(50.0, l0 / ls)), c0 = (l0 == 0.0) ? 1.0 : std::cosh(a0), s0 = (l0 == 0.0) ? 0.0 : std::sinh(a0);
        const double ac = std::max(-50.0, std::min(50.0, a)); double ch, sh; if (std::fabs(ac) >= 1.0) { const double e_ = fastExp(ac), ei_ = 1.0 / e_; ch = 0.5 * (e_ + ei_); sh = 0.5 * (e_ - ei_) + (a - ac) * ch; } else { ch = std::cosh(ac); sh = std::sinh(ac) + (a - ac) * ch; }
        gk = (ch - c0) / L;
        return ls / L * (sh - s0) - c0 * vv / L;
    }

    // Core-exact solver with linear-core skip (|dv_core| < 1e-4 * cLs) + closed-form 1x1 / 2x2 solve.
    bool solveCores(double* x) noexcept {
        if (ncore == 0) return true;
        bool allLin = true;
        for (int ci = 0; ci < ncore; ++ci) {
            if (std::fabs(dvLin[corePort[ci]]) >= 1e-4 * cLs[ci] || std::fabs(xPrev[ci]) >= 1e-12) { allLin = false; break; }
        }
        if (allLin) {
            for (int ci = 0; ci < ncore; ++ci) x[ci] = 0.0;
            return true;
        }
        double vl[kMaxCore];
        for (int ci = 0; ci < ncore; ++ci) { vl[ci] = vdc[corePort[ci]] + dvLin[corePort[ci]]; x[ci] = xPrev[ci]; }
        for (int it = 0; it < 30; ++it) {
            double J[kMaxCore * kMaxCore], F[kMaxCore];
            for (int ci = 0; ci < ncore; ++ci) {
                double vc = vl[ci]; for (int b = 0; b < ncore; ++b) vc -= Mcc[ci * kMaxCore + b] * x[b];
                double g; const double ic = coreI(vc, cLs[ci], cL[ci], cL0[ci], g);
                F[ci] = x[ci] - (ic - i0c[ci] - g0c[ci] * (vc - vdc[corePort[ci]]));
                for (int b = 0; b < ncore; ++b) J[ci * kMaxCore + b] = (ci == b ? 1.0 : 0.0) + (g - g0c[ci]) * Mcc[ci * kMaxCore + b];
            }
            if (ncore == 1) {
                if (std::fabs(J[0]) < 1e-30) return false;
                F[0] /= J[0];
            } else if (ncore == 2) {
                const double det = J[0] * J[kMaxCore + 1] - J[1] * J[kMaxCore];
                if (std::fabs(det) < 1e-30) return false;
                const double inv = 1.0 / det;
                const double f0 = F[0], f1 = F[1];
                F[0] = (J[kMaxCore + 1] * f0 - J[1] * f1) * inv;
                F[1] = (-J[kMaxCore] * f0 + J[0] * f1) * inv;
            } else {
                for (int k = 0; k < ncore; ++k) {
                    int pv = k; for (int i = k + 1; i < ncore; ++i) if (std::fabs(J[i * kMaxCore + k]) > std::fabs(J[pv * kMaxCore + k])) pv = i;
                    if (pv != k) { for (int j = 0; j < ncore; ++j) std::swap(J[k * kMaxCore + j], J[pv * kMaxCore + j]); std::swap(F[k], F[pv]); }
                    const double d = J[k * kMaxCore + k]; if (d == 0.0) return false;
                    for (int i = k + 1; i < ncore; ++i) { const double f = J[i * kMaxCore + k] / d; for (int j = k; j < ncore; ++j) J[i * kMaxCore + j] -= f * J[k * kMaxCore + j]; F[i] -= f * F[k]; }
                }
                for (int i = ncore - 1; i >= 0; --i) { double a = F[i]; for (int j = i + 1; j < ncore; ++j) a -= J[i * kMaxCore + j] * F[j]; F[i] = a / J[i * kMaxCore + i]; }
            }
            double dvc = 0.0; bool fin = true;
            for (int ci = 0; ci < ncore; ++ci) { x[ci] -= F[ci]; fin &= std::isfinite(x[ci]); }
            if (!fin) return false;
            for (int ci = 0; ci < ncore; ++ci) { double d = 0; for (int b = 0; b < ncore; ++b) d += Mcc[ci * kMaxCore + b] * F[b]; dvc = std::max(dvc, std::fabs(d)); }
            if (dvc < 1e-12) return true;
        }
        return false;
    }

    // Active-Set Schur-Complement Newton: partitions active nonlinear ports (|dv| >= theta = GMK_DK_FAST_THETA (Vt) or active core)
    // from linear/inactive ports held at DC tangent, solving a small na x na reduced Newton system.
    bool solveActiveSet(double u, double& yOut) noexcept {
        bool act[kMaxActive]{};
        for (int q = 0; q < nv; ++q) {
            const double d = dvLin[q];
            const double sc = invScale[q];
            bool hot = false;
            if (sc > 0.0 && std::fabs(d) * sc >= kActiveTheta) hot = true;
            else if (coreIsLin[q]) {
                for (int ci = 0; ci < ncore; ++ci)
                    if (corePort[ci] == q && std::fabs(d) >= 1e-4 * cLs[ci]) hot = true;
            } else if (!coreIsLin[q] && vdc[q] + d > 0.3) hot = true;
            if (hot) {
                const int b0 = blk[q], b1 = b0 + bsz[q];
                for (int l = b0; l < b1; ++l) act[l] = true;
            }
        }
        int idx[kMaxActive]; int na = 0;
        for (int q = 0; q < nv; ++q) if (act[q]) idx[na++] = q;
        if (na == 0 || na >= nv) return false;

        double va[kMaxActive], dx[kMaxActive], F[kMaxActive];
        double J[kMaxActive * kMaxActive];
        for (int a = 0; a < na; ++a) {
            const int q = idx[a];
            va[a] = 2.0 * v[q] - vprev[q];
        }
        for (int q = 0; q < nv; ++q) { vn[q] = vdc[q] + dvLin[q]; rfp[q] = vn[q]; }
        for (int a = 0; a < na; ++a) { vn[idx[a]] = va[a]; rfp[idx[a]] = v[idx[a]]; }
        limit(vn.data(), rfp.data());
        for (int a = 0; a < na; ++a) va[a] = vn[idx[a]];

        bool converged = false;
        for (int it = 1; it <= 24; ++it) {
            for (int a = 0; a < na; ++a) vn[idx[a]] = va[a];
            eval(vn.data(), cur.data(), Ji.data());
            for (int a = 0; a < na; ++a) {
                const int q = idx[a];
                double lin_i = curDc[q];
                for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) lin_i += JiDc[q * nv + l] * (vn[l] - vdc[l]);
                dx[a] = cur[q] - lin_i;
            }
            double rmax = 0.0;
            for (int a = 0; a < na; ++a) {
                const int qa = idx[a];
                double acc = (vdc[qa] + dvLin[qa]) - va[a];
                for (int b = 0; b < na; ++b) acc -= Mschur[qa * nv + idx[b]] * dx[b];
                F[a] = -acc;
                if (!std::isfinite(acc)) return false;
                rmax = std::max(rmax, std::fabs(acc));
            }
            // Jacobian of F_a = va_a + sum_b M_{a,b} dx_b(va) - vLin_a:
            // dF_a / dva_c = delta_{ac} + sum_b M_{a,b} * (Ji_{b,c} - JiDc_{b,c})
            for (int a = 0; a < na; ++a) {
                const int qa = idx[a];
                for (int c_ = 0; c_ < na; ++c_) {
                    const int qc = idx[c_];
                    double acc = (a == c_) ? 1.0 : 0.0;
                    for (int b = 0; b < na; ++b) {
                        const int qb = idx[b];
                        if (blk[qb] == blk[qc])
                            acc += Mschur[qa * nv + qb] * (Ji[qb * nv + qc] - JiDc[qb * nv + qc]);
                    }
                    J[a * na + c_] = acc;
                }
            }
            // Solve J * step = F (Gaussian elimination with partial pivoting)
            for (int k = 0; k < na; ++k) {
                int pv = k; double best = std::fabs(J[k * na + k]);
                for (int i = k + 1; i < na; ++i) if (std::fabs(J[i * na + k]) > best) { best = std::fabs(J[i * na + k]); pv = i; }
                if (pv != k) { for (int j = 0; j < na; ++j) std::swap(J[k * na + j], J[pv * na + j]); std::swap(F[k], F[pv]); }
                const double d = J[k * na + k]; if (std::fabs(d) < 1e-30) return false;
                const double inv = 1.0 / d;
                for (int i = k + 1; i < na; ++i) {
                    const double f = J[i * na + k] * inv;
                    for (int j = k + 1; j < na; ++j) J[i * na + j] -= f * J[k * na + j];
                    F[i] -= f * F[k];
                }
            }
            for (int i = na - 1; i >= 0; --i) {
                double acc = F[i]; for (int j = i + 1; j < na; ++j) acc -= J[i * na + j] * F[j];
                F[i] = acc / J[i * na + i];
            }
            double stepMax = 0.0;
            for (int a = 0; a < na; ++a) stepMax = std::max(stepMax, std::fabs(F[a]));
            double alpha = 1.0;
            for (int ls = 0; ls < 4; ++ls) {
                for (int a = 0; a < na; ++a) { vn[idx[a]] = va[a] - alpha * F[a]; rfp[idx[a]] = va[a]; }
                limit(vn.data(), rfp.data());
                if (stepMax <= 0.05 || ls == 3) break;
                eval(vn.data(), cur.data(), nullptr);
                double rtry = 0.0;
                bool okTry = true;
                for (int a = 0; a < na; ++a) {
                    const int q = idx[a];
                    double lin_i = curDc[q];
                    for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) lin_i += JiDc[q * nv + l] * (vn[l] - vdc[l]);
                    dx[a] = cur[q] - lin_i;
                }
                for (int a = 0; a < na; ++a) {
                    const int qa = idx[a];
                    double acc = (vdc[qa] + dvLin[qa]) - vn[qa];
                    for (int b = 0; b < na; ++b) acc -= Mschur[qa * nv + idx[b]] * dx[b];
                    if (!std::isfinite(acc)) { okTry = false; break; }
                    rtry = std::max(rtry, std::fabs(acc));
                }
                if (okTry && (rtry < rmax || rtry < 1e-8)) break;
                alpha *= 0.5;
            }
            double dmax = 0.0;
            for (int a = 0; a < na; ++a) {
                const double nv_a = vn[idx[a]];
                if (!std::isfinite(nv_a)) return false;
                dmax = std::max(dmax, std::fabs(nv_a - va[a]));
                va[a] = nv_a;
            }
            if (dmax < GMK_DK_NEWTON_TOL && rmax < 1e-8) { converged = true; break; }
        }
        if (!converged) return false;

        // Reconstruct all ports and verify inactive ports stayed below theta
        for (int a = 0; a < na; ++a) vn[idx[a]] = va[a];
        eval(vn.data(), cur.data(), nullptr);
        for (int a = 0; a < na; ++a) {
            const int q = idx[a];
            double lin_i = curDc[q];
            for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) lin_i += JiDc[q * nv + l] * (vn[l] - vdc[l]);
            dx[a] = cur[q] - lin_i;
        }
        for (int q = 0; q < nv; ++q) {
            if (act[q]) continue;
            double d = dvLin[q];
            for (int b = 0; b < na; ++b) d -= Mschur[q * nv + idx[b]] * dx[b];
            const double sc = invScale[q];
            if ((sc > 0.0 && std::fabs(d) * sc >= kActiveTheta) || (!coreIsLin[q] && vdc[q] + d > 0.3))
                return false;
            vn[q] = vdc[q] + d;
        }
        double y = ydc + Dlin * u + dot(Clin.data(), ds.data(), ns);
        for (int b = 0; b < na; ++b) y += Yschur[idx[b]] * dx[b];
        gemv(Alin.data(), ns, ns, ds.data(), gtmp.data(), hasAvx2);
        for (int i = 0; i < ns; ++i) {
            double acc = sdc[i] + Blin[i] * u + gtmp[i];
            for (int b = 0; b < na; ++b) acc += Sschur[i * nv + idx[b]] * dx[b];
            s2[i] = acc;
        }
        bool ok = std::isfinite(y);
        for (int i = 0; i < ns; ++i) ok &= std::isfinite(s2[i]);
        if (!ok) return false;                                                 // full Newton decides and counts it
        ++samples;
        std::swap(s, s2);
        for (int q = 0; q < nv; ++q) { vpp[q] = vprev[q]; vprev[q] = v[q]; v[q] = vn[q]; }
        yOut = y;
        return true;
    }

    // 0.16.24: J = -(Km Ji) - I and its LU for a size known to the compiler: same operations in the same order as the loops below, written out
    // (fold expressions unroll on every compiler at -O2; the loops were a quarter of the CPU of a 2-transistor circuit on a 15 kHz signal).
    template <int N, int K, int I, int... J> static inline void elimRow(double* __restrict m, double inv, std::integer_sequence<int, J...>) noexcept {
        if constexpr (I > K) {
            const double f = (m[I * N + K] *= inv);
            if (f != 0) ((J > K ? void(m[I * N + J] -= f * m[K * N + J]) : void()), ...);
        }
    }
    template <int N, int K, int... I> inline void elimCol(double* __restrict m, std::integer_sequence<int, I...> seq) noexcept {
        int pv = K; double best = std::fabs(m[K * N + K]);
        ((I > K && std::fabs(m[I * N + K]) > best ? void((best = std::fabs(m[I * N + K]), pv = I)) : void()), ...);
        jpiv[K] = pv;
        if (pv != K) (std::swap(m[K * N + I], m[pv * N + I]), ...);
        if (m[K * N + K] == 0.0) m[K * N + K] = 1e-30;
        const double inv = 1.0 / m[K * N + K];
        invd[K] = inv;
        (elimRow<N, K, I>(m, inv, seq), ...);
    }
    template <int N, int... K, int... E> inline void refreshSmall(const double* __restrict Kp, const double* __restrict Jp, double* __restrict Jm, std::integer_sequence<int, K...> seq, std::integer_sequence<int, E...>) noexcept {
        double m[N * N];
        const int* __restrict bk = blk.data(); const int* __restrict bz = bsz.data();
#if defined(GMK_KMT_AVX2)
        if constexpr (N >= 5 && N <= 8) {
            if (hasAvx2) {
                const double* __restrict KT = KmT;
                for (int j = 0; j < N; ++j) {
                    alignas(32) double col[8];
                    kmJiCol_5to8_avx2(KT, Jp, N, bk[j], bz[j], j, col);
                    ((m[K * N + j] = col[K]), ...);
                }
            } else {
                for (int j = 0; j < N; ++j) {
                    const int l0 = bk[j], nb = bz[j];
                    const double a0 = Jp[l0 * N + j];
                    if (nb == 1) ((m[K * N + j] = Kp[K * N + l0] * a0), ...);
                    else {
                        const double a1 = Jp[(l0 + 1) * N + j];
                        ((m[K * N + j] = Kp[K * N + l0] * a0 + Kp[K * N + l0 + 1] * a1), ...);
                        for (int l = 2; l < nb; ++l) { const double al = Jp[(l0 + l) * N + j]; ((m[K * N + j] += Kp[K * N + l0 + l] * al), ...); }
                    }
                }
            }
        } else {
#endif
        for (int j = 0; j < N; ++j) {                                          // one column at a time: its block of Ji is 1 (tube plate, diode), 2 or 3 rows
            const int l0 = bk[j], nb = bz[j];
            const double a0 = Jp[l0 * N + j];
            if (nb == 1) ((m[K * N + j] = Kp[K * N + l0] * a0), ...);
            else {
                const double a1 = Jp[(l0 + 1) * N + j];
                ((m[K * N + j] = Kp[K * N + l0] * a0 + Kp[K * N + l0 + 1] * a1), ...);
                for (int l = 2; l < nb; ++l) { const double al = Jp[(l0 + l) * N + j]; ((m[K * N + j] += Kp[K * N + l0 + l] * al), ...); }
            }
        }
#if defined(GMK_KMT_AVX2)
        }
#endif
        ((m[E] = -m[E] - (E / N == E % N ? 1.0 : 0.0)), ...);
        (elimCol<N, K>(m, seq), ...);
        ((Jm[E] = m[E]), ...);
    }

    template <int N> void refreshJN() noexcept {
        const double* __restrict Kp = Km.data(); const double* __restrict Jp = Ji.data(); double* __restrict Jm = Jlu.data(); const int n = N ? N : nv;
        if constexpr (N == 1) {
            double j00 = -Kp[0] * Jp[0] - 1.0;
            if (j00 == 0.0) j00 = 1e-30;
            Jm[0] = j00; jpiv[0] = 0; invd[0] = 1.0 / j00; luValid = true; return;
        }
        if constexpr (N == 2) {
            double j00 = -(Kp[0] * Jp[0] + Kp[1] * Jp[2]) - 1.0;
            double j01 = -(Kp[0] * Jp[1] + Kp[1] * Jp[3]);
            double j10 = -(Kp[2] * Jp[0] + Kp[3] * Jp[2]);
            double j11 = -(Kp[2] * Jp[1] + Kp[3] * Jp[3]) - 1.0;
            if (std::fabs(j10) > std::fabs(j00)) { jpiv[0] = 1; std::swap(j00, j10); std::swap(j01, j11); }
            else jpiv[0] = 0;
            jpiv[1] = 1;
            if (j00 == 0.0) j00 = 1e-30;
            const double f = j10 / j00;
            j11 -= f * j01;
            if (j11 == 0.0) j11 = 1e-30;
            Jm[0] = j00; Jm[1] = j01; Jm[2] = f; Jm[3] = j11;
            invd[0] = 1.0 / j00; invd[1] = 1.0 / j11; luValid = true; return;
        }
#if defined(GMK_KMT_AVX2)
        if constexpr (N == 0) {
            if (hasKmT20) {
                luFactor_col20_avx2<20>(KmT20, Ji.data(), blk.data(), bsz.data(), nv, JluCol20, jpiv.data(), invd.data());
                luValid = true;
                return;
            }
        }
        if constexpr (N >= 9 && N <= 16) {
            if (hasAvx2) {
                if (!ordOk || !refreshOrdered_avx2<N>(KmP, Jp, blk.data(), bsz.data(), ordPos, JluCol, invd.data())) {
                    refreshKmJiColAvx2<N>(KmT, Jp, blk.data(), bsz.data(), JluCol, jpiv.data(), invd.data()); setOrder();
                }
                luValid = true; return;
            }
        }
#endif
        if constexpr (N >= 3 && N <= 12) { refreshSmall<N>(Kp, Jp, Jm, std::make_integer_sequence<int, N>{}, std::make_integer_sequence<int, N * N>{}); luValid = true; return; }
        const int* __restrict bz = bsz.data();
        for (int q = 0; q < n; ++q) {
            const double* __restrict kq = Kp + q * n; double* __restrict jq = Jm + q * n;
            for (int l0 = 0; l0 < n; ) {                                       // one device block at a time (1-3 ports)
                const int nb = bz[l0]; const double* __restrict j0 = Jp + l0 * n + l0;
                if (nb == 1) jq[l0] = -(kq[l0] * j0[0]);
                else if (nb == 2) {
                    const double* __restrict j1 = j0 + n; const double k0 = kq[l0], k1 = kq[l0 + 1];
                    jq[l0] = -(k0 * j0[0] + k1 * j1[0]); jq[l0 + 1] = -(k0 * j0[1] + k1 * j1[1]);
                } else for (int j = l0; j < l0 + nb; ++j) {
                    double a2 = kq[l0] * Jp[l0 * n + j];
                    for (int l = l0 + 1; l < l0 + nb; ++l) a2 += kq[l] * Jp[l * n + j];
                    jq[j] = -a2;
                }
                l0 += nb;
            }
            jq[q] -= 1.0;
        }
#ifdef GMK_X64_AVX2
        if (hasAvx2) luElimAvx2(Jm, n, jpiv.data());
        else
#endif
        for (int k = 0; k < n; ++k) {
            double* rk = Jm + k * n;
            int pv = k; double best = std::fabs(rk[k]);
            for (int i = k + 1; i < n; ++i) { const double a = std::fabs(Jm[i * n + k]); if (a > best) { best = a; pv = i; } }
            jpiv[k] = pv;
            if (pv != k) { double* rp = Jm + pv * n; for (int j = 0; j < n; ++j) std::swap(rk[j], rp[j]); }
            double pivv = rk[k]; if (pivv == 0.0) rk[k] = pivv = 1e-30;
            const double inv = 1.0 / pivv;
            for (int i = k + 1; i < n; ++i) {
                double* __restrict ri = Jm + i * n; const double* __restrict rkk = rk; const double f = (ri[k] *= inv);
                if (f != 0) for (int j = k + 1; j < n; ++j) ri[j] -= f * rkk[j];
            }
        }
        for (int k = 0; k < n; ++k) invd[k] = 1.0 / Jm[k * n + k];
        luValid = true;
    }

    void swapDynWithDc() noexcept {
        if constexpr ((GMK_DEV_MASK & ((1u << 2) | (1u << 6) | (1u << 12))) != 0) {
            if (devdc.size() != dev.size()) return;
            for (size_t i = 0; i < dev.size(); ++i) {
                if constexpr ((GMK_DEV_MASK & (1u << 2)) != 0) if (dev[i].kind == 2) std::swap(dev[i].p[4], devdc[i].p[4]);
                if constexpr ((GMK_DEV_MASK & (1u << 12)) != 0) if (dev[i].kind == 12) std::swap_ranges(dev[i].p + kChanMem, dev[i].p + kChanMem + kChanMemN, devdc[i].p + kChanMem);
                if constexpr ((GMK_DEV_MASK & (1u << 6)) != 0) if (dev[i].kind == 6) { std::swap(dev[i].p[10], devdc[i].p[10]); std::swap(dev[i].p[14], devdc[i].p[14]); }
            }
        }
    }

    void evalDc(const double* vv, double* i, double* Jo) noexcept {
        swapDynWithDc();
        eval(vv, i, Jo);
        swapDynWithDc();
    }

    void buildLinear() noexcept {
        linReady = false;
        // 0.16.32 V3: ydc (operating-point output) for EVERY stage. It was only set on the BJT fast path, so a --table stage of a tube/diode circuit
        // pinned its quiescent output to 0 V (table absorption in tblRebindPot) while dcOutOffset() is the real DC: rude_tube cut at the EF86 anode
        // put a -72 V step into the next stage (null +5 dB with the table on, -86 dB off).
        if (nv > 0) { evalDc(vdc.data(), curDc.data(), nullptr); ydc = Ddc + dot(DU.data(), sdc.data(), ns) - dot(DN.data(), curDc.data(), nv); }
        else ydc = Ddc + dot(DU.data(), sdc.data(), ns);
        if (!linAllowed || nv == 0 || ns == 0) return;
        evalDc(vdc.data(), curDc.data(), Ji.data());
        JiDc = Ji;
        refreshJN<0>();
        for (int q = 0; q < nv; ++q) Bv[q] = -Pu[q];
        luSolveN<0>(Bv.data());
        for (int j = 0; j < ns; ++j) {
            for (int q = 0; q < nv; ++q) rfp[q] = -PU[q * ns + j];
            luSolveN<0>(rfp.data());
            for (int q = 0; q < nv; ++q) Av[q * ns + j] = rfp[q];
        }
        for (int q = 0; q < nv; ++q) dv[q] = dot(&Ji[q * nv], Bv.data(), nv);
        ydc = Ddc + dot(DU.data(), sdc.data(), ns) - dot(DN.data(), curDc.data(), nv);
        Dlin = Du - dot(DN.data(), dv.data(), nv);
        for (int i = 0; i < ns; ++i) Blin[i] = Su[i] - dot(&SN[i * nv], dv.data(), nv);
        for (int j = 0; j < ns; ++j) {
            for (int q = 0; q < nv; ++q) {
                double acc = 0;
                for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) acc += Ji[q * nv + l] * Av[l * ns + j];
                rfp[q] = acc;
            }
            Clin[j] = DU[j] - dot(DN.data(), rfp.data(), nv);
            for (int i = 0; i < ns; ++i) Alin[i * ns + j] = SU[i * ns + j] - dot(&SN[i * nv], rfp.data(), nv);
        }
        // Full Schur complement Mschur = (I + Km Ji0)^-1 Km, Yschur, Sschur (used by active-set Newton & exact cores)
        for (int col = 0; col < nv; ++col) {
            for (int q = 0; q < nv; ++q) rfp[q] = -Km[q * nv + col];
            luSolveN<0>(rfp.data());
            for (int q = 0; q < nv; ++q) Mschur[q * nv + col] = rfp[q];
            for (int q = 0; q < nv; ++q) {
                double acc = (q == col) ? 1.0 : 0.0;
                for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) acc -= Ji[q * nv + l] * rfp[l];
                dv[q] = acc;
            }
            Yschur[col] = -dot(DN.data(), dv.data(), nv);
            for (int i = 0; i < ns; ++i) Sschur[i * nv + col] = -dot(&SN[i * nv], dv.data(), nv);
        }
        ncore = 0;
        for (auto& d : dev) if (d.kind == 2) {
            if (ncore == kMaxCore) { luValid = false; return; }
            corePort[ncore] = d.k; cLs[ncore] = d.p[0]; cL[ncore] = d.p[1]; cL0[ncore] = d.p[2]; ++ncore;
        }
        for (int ci = 0; ci < ncore; ++ci) {
            const int k = corePort[ci];
            for (int q = 0; q < nv; ++q) McV[q * kMaxCore + ci] = Mschur[q * nv + k];
            g0c[ci] = Ji[k * nv + k]; i0c[ci] = curDc[k];
            Yc[ci] = Yschur[k];
            for (int i = 0; i < ns; ++i) ScV[i * kMaxCore + ci] = Sschur[i * nv + k];
        }
        for (int a = 0; a < ncore; ++a) for (int ci = 0; ci < ncore; ++ci) Mcc[a * kMaxCore + ci] = McV[corePort[a] * kMaxCore + ci];
        for (int ci = 0; ci < kMaxCore; ++ci) xPrev[ci] = 0.0;
        luValid = false;
        linReady = true;
    }

    template <int N, int I, int... J> static inline void fwdRow(const double* __restrict m, double* __restrict b, std::integer_sequence<int, J...>) noexcept {
        double acc = b[I]; ((J < I ? void(acc -= m[I * N + J] * b[J]) : void()), ...); b[I] = acc;
    }
    template <int N, int I, int... J> inline void bwdRow(const double* __restrict m, double* __restrict b, std::integer_sequence<int, J...>) const noexcept {
        double acc = b[I]; ((J > I ? void(acc -= m[I * N + J] * b[J]) : void()), ...); b[I] = acc * invd[I];
    }
    template <int N, int... I> inline void luSolveSmall(const double* __restrict m, double* __restrict b, std::integer_sequence<int, I...> seq) const noexcept {
        double t[N];
        ((t[I] = b[I]), ...);
        ((jpiv[I] != I ? std::swap(t[I], t[jpiv[I]]) : void()), ...);
        (fwdRow<N, I>(m, t, seq), ...);
        (bwdRow<N, N - 1 - I>(m, t, seq), ...);
        ((b[I] = t[I]), ...);
    }

    template <int N> void luSolveN(double* b) const noexcept {
        const int n = N ? N : nv; const double* __restrict Jm = Jlu.data();
        if constexpr (N == 1) { b[0] *= invd[0]; return; }
        if constexpr (N == 2) {
            if (jpiv[0] != 0) std::swap(b[0], b[1]);
            b[1] -= Jm[2] * b[0];
            b[1] *= invd[1];
            b[0] = (b[0] - Jm[1] * b[1]) * invd[0];
            return;
        }
#if defined(GMK_KMT_AVX2)
        if constexpr (N == 0) {
            if (hasKmT20) {
                switch (nv) {
                    case 17: luSolveCol20_N_avx2<17>(JluCol20, jpiv.data(), invd.data(), b); return;
                    case 18: luSolveCol20_N_avx2<18>(JluCol20, jpiv.data(), invd.data(), b); return;
                    case 19: luSolveCol20_N_avx2<19>(JluCol20, jpiv.data(), invd.data(), b); return;
                    case 20: luSolveCol20_N_avx2<20>(JluCol20, jpiv.data(), invd.data(), b); return;
                    default: break;
                }
            }
        }
        if constexpr (N >= 9 && N <= 16) {
            if (hasAvx2) { luSolve1Col_avx2<N>(JluCol, jpiv.data(), invd.data(), b); return; }
        }
#endif
        if constexpr (N >= 3 && N <= 12) { luSolveSmall<N>(Jm, b, std::make_integer_sequence<int, N>{}); return; }
        for (int k = 0; k < n; ++k) if (jpiv[k] != k) std::swap(b[k], b[jpiv[k]]);
        for (int i = 0; i < n; ++i) { double acc = b[i]; for (int j = 0; j < i; ++j) acc -= Jm[i * n + j] * b[j]; b[i] = acc; }
        for (int i = n - 1; i >= 0; --i) { double acc = b[i]; for (int j = i + 1; j < n; ++j) acc -= Jm[i * n + j] * b[j]; b[i] = acc * invd[i]; }
    }

    double resid(const double* p, const double* vv) noexcept {
        eval(vv, cur.data(), nullptr); double m = 0;
        for (int q = 0; q < nv; ++q) { const double a = p[q] - vv[q] - dot(&Km[q * nv], cur.data(), nv); if (!std::isfinite(a)) return INFINITY; m = std::max(m, std::fabs(a)); }
        return m;
    }

    // 0.16.17 last rescue (plain and damped Newton both failed): walk the port sources from the previous sample, whose solution vprev is
    // exact, to this one in 4, then 32 steps. Runs only on such a sample (TS500: a full-level 15 kHz sine switched on from silence).
    bool sourceStep() noexcept {
        for (int n : {4}) {
            v = vprev; luValid = false;
            eval(v.data(), cur.data(), nullptr);
            for (int q = 0; q < nv; ++q) vsave[q] = v[q] + dot(&Km[q * nv], cur.data(), nv);
            bool ok = true;
            for (int k = 1; k <= n && ok; ++k) {
                const double a = double(k) / n;
                for (int q = 0; q < nv; ++q) vpp[q] = vsave[q] + a * (pin[q] - vsave[q]);
                const long f0 = fails, s0 = samples;
                ok = newton(vpp.data(), 16, GMK_DK_NEWTON_TOL);
                if (!ok) { fails = f0; samples = s0; v = vprev; luValid = false; ok = false; }
                else samples = s0;
            }
            vpp = vprev;                                                       // predictor history restarts after a rescue
            if (ok) { --fails; curOk = false; return true; }
        }
        return false;
    }

    // Same solver with the matrix size known to the compiler for the usual small circuits (1-4 tubes/transistors).
    bool newton(const double* p, int maxiter, double tol, bool damped = false, double stepTol = 0.0) noexcept {
#ifdef GMK_DK_NV_ONLY
        return newtonN<GMK_DK_NV_ONLY>(p, maxiter, tol, damped, stepTol);
#else
        switch (nv) {
            case 1: return newtonN<1>(p, maxiter, tol, damped, stepTol); case 2: return newtonN<2>(p, maxiter, tol, damped, stepTol);
            case 3: return newtonN<3>(p, maxiter, tol, damped, stepTol); case 4: return newtonN<4>(p, maxiter, tol, damped, stepTol);
            case 5: return newtonN<5>(p, maxiter, tol, damped, stepTol); case 6: return newtonN<6>(p, maxiter, tol, damped, stepTol);
            case 7: return newtonN<7>(p, maxiter, tol, damped, stepTol); case 8: return newtonN<8>(p, maxiter, tol, damped, stepTol);
            case 9: return newtonN<9>(p, maxiter, tol, damped, stepTol); case 10: return newtonN<10>(p, maxiter, tol, damped, stepTol);
            case 11: return newtonN<11>(p, maxiter, tol, damped, stepTol); case 12: return newtonN<12>(p, maxiter, tol, damped, stepTol);
            case 13: return newtonN<13>(p, maxiter, tol, damped, stepTol); case 14: return newtonN<14>(p, maxiter, tol, damped, stepTol);
            case 15: return newtonN<15>(p, maxiter, tol, damped, stepTol); case 16: return newtonN<16>(p, maxiter, tol, damped, stepTol);
            default: return newtonN<0>(p, maxiter, tol, damped, stepTol);
        }
#endif
    }

    // 0.16.21: solve with the LU of an earlier sample plus one step of iterative refinement against the slopes of this sample (Ji).
    // x1 = LU\r, x2 = LU\(Km (Ji - Jf) x1). The error left is about |x2|^2 / |x1| (geometric series), measured, not assumed. False: refactor (dv untouched).
    template <int N> bool solveKeptN(double stepTol) noexcept {
        const int n = N ? N : nv;
        if (wiOk) {
#if defined(GMK_KMT_AVX2)
            if constexpr (N >= 1 && N <= 16) {
                if (hasAvx2) gemvT_N_avx2<N>(WiT, dv.data(), dRef.data());
                else {
                    const double* __restrict W = Wi.data(); const double* __restrict x = dv.data(); double* __restrict y = dRef.data();
                    for (int i = 0; i < N; ++i) { double a = 0.0; for (int j = 0; j < N; ++j) a += W[i * N + j] * x[j]; y[i] = a; }
                }
            } else {
#endif
            if constexpr (N > 0) {
                const double* __restrict W = Wi.data(); const double* __restrict x = dv.data(); double* __restrict y = dRef.data();
                for (int i = 0; i < N; ++i) { double a = 0.0; for (int j = 0; j < N; ++j) a += W[i * N + j] * x[j]; y[i] = a; }
            } else gemv(Wi.data(), n, n, dv.data(), dRef.data(), hasAvx2);
#if defined(GMK_KMT_AVX2)
            }
#endif
        }
        else { for (int q = 0; q < n; ++q) dRef[q] = dv[q]; luSolveN<N>(dRef.data()); }
        double m1 = 0.0, m2 = 0.0;
        for (int q = 0; q < n; ++q) {
            double a = 0.0; for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) a += (Ji[q * n + l] - Jf[q * n + l]) * dRef[l];
            gtmp[q] = a; m1 = std::max(m1, std::fabs(dRef[q]));
        }
        if (wiOk) {
#if defined(GMK_KMT_AVX2)
            if constexpr (N >= 1 && N <= 16) {
                if (hasAvx2) gemvT_N_avx2<N>(WiKT, gtmp.data(), rRef.data());
                else {
                    const double* __restrict W = WiK.data(); const double* __restrict x = gtmp.data(); double* __restrict y = rRef.data();
                    for (int i = 0; i < N; ++i) { double a = 0.0; for (int j = 0; j < N; ++j) a += W[i * N + j] * x[j]; y[i] = a; }
                }
            } else {
#endif
            if constexpr (N > 0) {
                const double* __restrict W = WiK.data(); const double* __restrict x = gtmp.data(); double* __restrict y = rRef.data();
                for (int i = 0; i < N; ++i) { double a = 0.0; for (int j = 0; j < N; ++j) a += W[i * N + j] * x[j]; y[i] = a; }
            } else gemv(WiK.data(), n, n, gtmp.data(), rRef.data(), hasAvx2);
#if defined(GMK_KMT_AVX2)
            }
#endif
        }
        else {
#if defined(GMK_KMT_AVX2)
            if constexpr (N >= 1 && N <= 16) {
                if (hasAvx2) gemvT_N_avx2<N>(KmT, gtmp.data(), rRef.data());
                else for (int i = 0; i < N; ++i) { double a = 0.0; const double* k = &Km[i * N]; for (int j = 0; j < N; ++j) a += k[j] * gtmp[j]; rRef[i] = a; }
            } else {
#endif
            for (int i = 0; i < n; ++i) { double a = 0.0; const double* k = &Km[i * n]; for (int j = 0; j < n; ++j) a += k[j] * gtmp[j]; rRef[i] = a; }
#if defined(GMK_KMT_AVX2)
            }
#endif
            luSolveN<N>(rRef.data());
        }
        for (int q = 0; q < n; ++q) m2 = std::max(m2, std::fabs(rRef[q]));
        if (!(m2 <= 0.25 * m1)) return false;
        double mp = m1, mc = m2;
        if (!(mc * mc <= 1e-3 * stepTol * mp)) {
            if constexpr (N >= 9 && N <= 16) {
                const int maxExtra = wiOk ? 4 : (keepBack <= 1 ? 2 : 0);
                if (maxExtra == 0) return false;
                const double kTol = 1e-4 * stepTol;
                for (int ex = 0; ex < maxExtra && !(mc * mc <= kTol * mp); ++ex) {
                    for (int q = 0; q < n; ++q) dRef[q] += rRef[q];
                    for (int q = 0; q < n; ++q) {
                        double a = 0.0; for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) a += (Ji[q * n + l] - Jf[q * n + l]) * rRef[l];
                        gtmp[q] = a;
                    }
                    if (wiOk) {
#if defined(GMK_KMT_AVX2)
                        if (hasAvx2) gemvT_N_avx2<N>(WiKT, gtmp.data(), rRef.data());
                        else {
                            const double* __restrict W = WiK.data(); const double* __restrict x = gtmp.data(); double* __restrict y = rRef.data();
                            for (int i = 0; i < N; ++i) { double a = 0.0; for (int j = 0; j < N; ++j) a += W[i * N + j] * x[j]; y[i] = a; }
                        }
#else
                        const double* __restrict W = WiK.data(); const double* __restrict x = gtmp.data(); double* __restrict y = rRef.data();
                        for (int i = 0; i < N; ++i) { double a = 0.0; for (int j = 0; j < N; ++j) a += W[i * N + j] * x[j]; y[i] = a; }
#endif
                    } else {
#if defined(GMK_KMT_AVX2)
                        if (hasAvx2) gemvT_N_avx2<N>(KmT, gtmp.data(), rRef.data());
                        else for (int i = 0; i < N; ++i) { double a = 0.0; const double* k = &Km[i * N]; for (int j = 0; j < N; ++j) a += k[j] * gtmp[j]; rRef[i] = a; }
#else
                        for (int i = 0; i < N; ++i) { double a = 0.0; const double* k = &Km[i * N]; for (int j = 0; j < N; ++j) a += k[j] * gtmp[j]; rRef[i] = a; }
#endif
                        luSolveN<N>(rRef.data());
                    }
                    double mn = 0.0;
                    for (int q = 0; q < n; ++q) mn = std::max(mn, std::fabs(rRef[q]));
                    if (!(mn <= 0.25 * mc)) return false;
                    mp = mc; mc = mn;
                }
                if (!(mc * mc <= kTol * mp)) return false;
            } else {
                return false;
            }
        }
        for (int q = 0; q < n; ++q) dv[q] = dRef[q] + rRef[q];
        if (!wiOk && ++keepHits >= 2) {                                        // reused twice in a row: build Wi / WiK (next samples multiply instead of substituting)
#if defined(GMK_KMT_AVX2)
            if constexpr (N >= 9 && N <= 16) {
                if (hasAvx2) {
                    alignas(32) double B4[N * 4];
                    for (int j0 = 0; j0 < N; j0 += 4) {
                        const int nb = (j0 + 4 <= N) ? 4 : (N - j0);
                        std::memset(B4, 0, sizeof(B4));
                        for (int c = 0; c < nb; ++c) B4[(j0 + c) * 4 + c] = 1.0;
                        luSolve4Col_avx2<N>(JluCol, jpiv.data(), invd.data(), B4);
                        for (int q = 0; q < N; ++q)
                            for (int c = 0; c < nb; ++c) Wi[q * N + j0 + c] = B4[q * 4 + c];
                        for (int q = 0; q < N; ++q)
                            for (int c = 0; c < nb; ++c) B4[q * 4 + c] = Km[q * N + j0 + c];
                        luSolve4Col_avx2<N>(JluCol, jpiv.data(), invd.data(), B4);
                        for (int q = 0; q < N; ++q)
                            for (int c = 0; c < nb; ++c) WiK[q * N + j0 + c] = B4[q * 4 + c];
                    }
                    wiOk = true;
                    syncWiT();
                    return true;
                }
            }
#endif
            for (int j = 0; j < n; ++j) {
                for (int q = 0; q < n; ++q) dRef[q] = q == j ? 1.0 : 0.0;
                luSolveN<N>(dRef.data()); for (int q = 0; q < n; ++q) Wi[q * n + j] = dRef[q];
                for (int q = 0; q < n; ++q) dRef[q] = Km[q * n + j];
                luSolveN<N>(dRef.data()); for (int q = 0; q < n; ++q) WiK[q * n + j] = dRef[q];
            }
            wiOk = true;
            syncWiT();
        }
        return true;
    }

    template <int N> bool tryKeptN(double stepTol) noexcept {
        if (keepWait > 0) { --keepWait; return false; }
        if (solveKeptN<N>(stepTol)) { keepBack = 1; return true; }
        keepHits = 0; keepWait = keepBack; keepBack = std::min(2 * keepBack, 16);
        return false;
    }

    // An op-amp's anti-windup starts or ends between vJ (where the kept slopes were taken) and v: the slope jumps there, and slopes from the other side throw the point back, 4 iterations each
    // time round, for ever (MP566 pink noise +5.23 dBu, 1 sample). dk_engine.py takes new slopes at every point. Below kAwSpan VHALF this is false, up to iteration 11.
    // From iteration 12 on an op-amp circuit takes new slopes too: two NE5534 stages ran 100 iterations on the kept ones, now 20. No other circuit changes.
    bool windupChanged(int it) const noexcept {
        if constexpr ((GMK_DEV_MASK & (1u << 5)) != 0)
            for (auto& d : dev) if (d.kind == 5) {
                const double lim = kAwSpan * d.p[3];
                if (it >= 12 || (std::fabs(vJ[d.k + 1] - d.p[2]) > lim) != (std::fabs(v[d.k + 1] - d.p[2]) > lim)) return true;
            }
        return false;
    }

    // newtonN damps from iteration 12 on only in tube-only circuits. With any other device in the Model (or port block) the line search costs far more
    // iterations than it saves and can fail: discrete_preamp at 48 kHz, 15 kHz 2.0 went from 0 to 1451 failed solves in 48000 samples.
    bool tubesOnly() const noexcept { for (const auto& d : dev) if (d.kind != 4 && d.kind != 9) return false; return true; }
    template <int N> bool newtonN(const double* p, int maxiter, double tol, bool damped, double stepTol) noexcept {
        const int n = N ? N : nv;
        double prev = 1e300;
        int chordOnClamp = 0;
        for (int it = 1; it <= maxiter; ++it) {
            const bool useDamp = damped || (it >= 12 && tubesOnly());
            const bool needJ = it == 1 || !luValid || useDamp || (it == 2 && prev > 1e-2);
            eval(v.data(), cur.data(), needJ ? Ji.data() : nullptr);
#if defined(GMK_KMT_AVX2)
            if constexpr (N >= 1 && N <= 16) {
                if (hasAvx2) gemvT_N_avx2<N>(KmT, cur.data(), gtmp.data());
                else {
                    const double* __restrict Km_ = Km.data(); const double* __restrict x = cur.data(); double* __restrict y = gtmp.data();
                    for (int i = 0; i < N; ++i) { double a = 0.0; for (int j = 0; j < N; ++j) a += Km_[i * N + j] * x[j]; y[i] = a; }
                }
            } else {
#endif
            if constexpr (N > 0) {
                const double* __restrict Km_ = Km.data(); const double* __restrict x = cur.data(); double* __restrict y = gtmp.data();
                for (int i = 0; i < N; ++i) { double a = 0.0; for (int j = 0; j < N; ++j) a += Km_[i * N + j] * x[j]; y[i] = a; }
            } else {
#if defined(GMK_KMT_AVX2)
                if (hasKmT20) gemvT_col20_avx2(KmT20, cur.data(), nv, gtmp.data());
                else
#endif
                gemv(Km.data(), nv, nv, cur.data(), gtmp.data(), hasAvx2);
            }
#if defined(GMK_KMT_AVX2)
            }
#endif
            double rmax = 0; bool finite = true;
            for (int q = 0; q < n; ++q) {
                const double acc = p[q] - v[q] - gtmp[q];
                dv[q] = -acc; finite &= std::isfinite(acc); rmax = std::max(rmax, std::fabs(acc));
            }
            if (!finite) { ++samples; iters += it; ++fails; return false; }
            if (needJ) {
                for (int q = 0; q < n; ++q) vJ[q] = v[q];
                if (it != 1 || damped || stepTol <= 0.0 || !luValid || !jfOk || !tryKeptN<N>(stepTol)) {
                    refreshJN<N>();
                    std::memcpy(Jf.data(), Ji.data(), sizeof(double) * size_t(n) * size_t(n));
                    jfOk = true; wiOk = false; keepHits = 0; luSolveN<N>(dv.data());
                }
            } else if (wiOk) {
                if (!solveKeptN<N>(stepTol)) {
                    refreshJN<N>();
                    std::memcpy(Jf.data(), Ji.data(), sizeof(double) * size_t(n) * size_t(n));
                    jfOk = true; wiOk = false; keepHits = 0; luSolveN<N>(dv.data());
                }
            } else luSolveN<N>(dv.data());
            for (int q = 0; q < n; ++q) vn[q] = v[q] + dv[q];
            bool clamped = limit(vn.data(), v.data());
            double clampDelta = 0.0;
            if (!useDamp && clamped) {
                for (int q = 0; q < n; ++q) clampDelta = std::max(clampDelta, std::fabs((v[q] + dv[q]) - vn[q]));
            }
            if (useDamp) {
                double rn = resid(p, vn.data()), lam = 1.0;
                while (lam > 1e-4 && !(rn < rmax)) {
                    lam *= 0.5;
                    for (int q = 0; q < n; ++q) vn[q] = v[q] + lam * dv[q];
                    limit(vn.data(), v.data());
                    rn = resid(p, vn.data());
                }
                clamped = true;
            }
            double dmax = 0; bool fin2 = true;
            for (int q = 0; q < n; ++q) { fin2 &= std::isfinite(vn[q]); dmax = std::max(dmax, std::fabs(vn[q] - v[q])); }
            if (!fin2) { ++samples; iters += it; ++fails; return false; }
            std::swap(v, vn);                                                 // v = new point, vn = point of this evaluation
            if (stepTol > 0.0 && !clamped && luValid) {
                double e = 0.0;                                                // i(v) - i_lin(v) ~ i'' (|point - vJ| + |dv|/2) |dv| ; i''/i' = curv
                for (int q = 0; q < n; ++q) {
                    const double ad = std::fabs(dv[q]);
                    const double span = std::fabs(vn[q] - vJ[q]) + 0.5 * ad;
                    double eq = curv[q] * ad * span;
                    if (eq >= stepTol) {
                        const double vmax = std::max(v[q], std::max(vn[q], vJ[q]));
                        if (vmax < vRevCut[q]) {
                            const int rp = revPair[q];
                            if (rp < 0) {
                                eq = curvRev[q] * ad * span;
                            } else {
                                const double ova = revOva[q], ovb = revOvb[q];
                                const double d1 = 1.0 - ova * v[q]  - ovb * v[rp];
                                const double d2 = 1.0 - ova * vn[q] - ovb * vn[rp];
                                const double d3 = 1.0 - ova * vJ[q] - ovb * vJ[rp];
                                if (d1 > 0.5 && d2 > 0.5 && d3 > 0.5) eq = curvRev[q] * ad * span;
                            }
                        }
                        if (eq >= stepTol) { e = eq; break; }
                    }
                    e = std::max(e, eq);
                }
                if (e < stepTol) {
                    for (int q = 0; q < n; ++q) { double a = 0.0; for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) a += Ji[q * n + l] * dv[l]; cur[q] += a; }
                    curOk = true; ++samples; iters += it; maxit = std::max<long>(maxit, it); return true;
                }
            }
            if (dmax < tol && rmax < 1e-8) { ++samples; iters += it; maxit = std::max<long>(maxit, it); return true; }
            if (clamped) {
                if (!useDamp && luValid && !windupChanged(it) && clampDelta <= 0.1 && (dmax <= 0.25 * prev || it == 1) && chordOnClamp < 2) {
                    ++chordOnClamp;
                } else {
                    luValid = false;
                    chordOnClamp = 0;
                }
            } else if (dmax > 0.25 * prev || windupChanged(it)) {
                luValid = false;
                chordOnClamp = 0;
            }
            prev = dmax;
        }
        ++samples; iters += maxiter; maxit = std::max<long>(maxit, maxiter); ++fails; return false;
    }

    bool dcNewton(const double* p) noexcept {
        vsave = v;
        if (newton(p, 200, 1e-10)) return true;
        v = vsave; vprev = vsave; vpp = vsave; luValid = false;
        return newton(p, 200, 1e-10, true);
    }

    bool dc() {
        ++dcCalls;
        for (auto& d : dev) { if (d.kind == 2) { d.p[2] = 0.0; d.p[4] = 0.0; } if (d.kind == 6) { d.p[10] = 0.0; d.p[14] = 0.0; } if (d.kind == 12) chanBias(d, 0.0); }
        rebuild(0.0); luValid = false;
        std::fill(v.begin(), v.end(), 0.0);
        bool ok = nv == 0;
        for (int steps = 20; steps <= 200 && !ok; steps *= 10) {               // 0.16.26: the ramp is only a path (a bias network may stall at 20 % of the rails): full rails decide; dk.py dc()
            std::fill(v.begin(), v.end(), 0.0);
            for (int st = 1; st <= steps; ++st) {
                double a = double(st) / steps;
                for (int q = 0; q < nv; ++q) pin[q] = a * Pdc[q];
                luValid = false;
                ok = dcNewton(pin.data());
            }
        }
        eval(v.data(), cur.data(), nullptr);
        for (int i = 0; i < M; ++i) { double acc = X[i * nr + 1]; for (int q = 0; q < nv; ++q) acc -= X[i * nr + 2 + ns + q] * cur[q]; xdc[i] = acc; }
        bool settled = false;
        for (int it = 0; it < 100 && !settled; ++it) {
            double dm = 0;
            for (auto& d : dev) if (d.kind == 6) {
                const double ic = std::max(cur[d.k], 0.0);
                dm = std::max(dm, std::fabs(ic - d.p[10]));
                d.p[10] = ic;
                if (d.p[13] > 0.0 && d.p[11] > 0.0 && d.p[12] > 0.0) {
                    dm = std::max(dm, std::fabs(ic - d.p[14]));
                    d.p[14] = ic;
                }
            }
            if (dm < 1e-12) { settled = true; break; }
            luValid = false; ok &= dcNewton(pin.data());
            eval(v.data(), cur.data(), nullptr);
        }
        ok &= settled;
        for (int i = 0; i < M; ++i) { double acc = X[i * nr + 1]; for (int q = 0; q < nv; ++q) acc -= X[i * nr + 2 + ns + q] * cur[q]; xdc[i] = acc; }
        for (auto& d : dev) if (d.kind == 2 || d.kind == 12) {
            double im = 0; for (size_t j = 0; j < d.wpos.size(); ++j) im += d.wratio[j] * xdc[d.wpos[j]];
            if (d.kind == 12) chanBias(d, im); else d.p[2] = d.p[1] * im;
        }
        vdc = v; vprev = v; vpp = v; pinOk = false;
        rebuild(2 * fs); luValid = false; fails = 0; samples = 0; iters = 0; maxit = 0;
        for (int a = 0; a < ns; ++a) { double acc = 0; for (int i = 0; i < M; ++i) acc += Qm[a * M + i] * xdc[i]; s[a] = K * acc; }
        sdc = s; devdc = dev;
        buildLinear();
        return ok;
    }
};

