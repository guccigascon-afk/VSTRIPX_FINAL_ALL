#ifdef GMK_VEC_NEWTON
    // Fast solver of 9..16 ports (kernels: 01c_vec_newton.h). Newton on p - v - Km i(v) = 0 with a second-order step: x1 = W^-1 r, then x2 = -W^-1 Km ((J - Jf) x1 + i'' x1^2 / 2), W = P (I + Km Jf).
    // The inverse of the last sample is kept while it is good enough: (J - Jf) x1 is exactly what it gets wrong. The accepted current is i + Jf (x1 + x2) + q, which satisfies p = v + Km i to
    // rounding, so an accepted sample obeys the network equations and only the device law carries the error below.
    //
    // Stop (vecNewton): an estimate of the volts still missing, below kStepTol. c = i''/i' (curv, 1/V: 1/(N VT) for a junction). What the step leaves out is, in volts at the port where it arises,
    // c^2 |x1|^3 / 6 + c |x1| |x2| (third order of the device law); what reaches a port behind an amplifying device was already amplified once in x2, hence 1.4 max(c |x1|) max|x2|; and for a kept
    // inverse the next term of its series, |x2| times the ratio of the last two terms at the worst port. The larger of the three, no JFET in another region, no port limited: accept. Checked with one
    // more full Newton step (test_dk_vec_newton.py): 4e-7 V left at worst, 1e-10 V typical, solvePorts() 4e-7 and 2e-9. Never a fixed count, never a shortened step.
    // x2 is taken only inside the radius of the series (c |x1| <= 3): without that hot amplifiers ran into cycles, 0.6 % of the samples; with it 0.005 %.
    // Falls back to solvePorts(), from the same last solution: NaN, a step of 1e5 V, 40 iterations.
    VecState vec;
    void vecDrop() noexcept { vec.ordered = vec.luOk = false; vec.wait = 0; vec.back = 1; }        // Km moved, or a reset: the same output after it, to the bit
    void vecSetup() noexcept {
        vec = VecState{};
        if (!hasAvx2 || nv < 9 || nv > 16 || !(kStepTol > 0.0 && kStepTol <= 1e-7)) return;         // the estimate of the stop is checked at 1e-7 V; a build with a looser one keeps solvePorts()
        VecState& S = vec; VecDev& D = S.D; D.gs = c->gshift;
        for (double& x : D.bV) x = -1e300;
        for (int q = 0; q < 16; ++q) {
            S.cut[q] = S.brk[q] = -1e300; S.vcr[q] = S.vt2[q] = 1e300; S.ra[q] = S.rb[q] = q < nv ? q : 0;
            if (q < nv) { S.cvF[q] = curv[size_t(q)]; S.cvR[q] = curvRev[size_t(q)]; S.cut[q] = vRevCut[size_t(q)]; S.vcr[q] = vcrit[size_t(q)]; }
        }
        for (const auto& d : dev) {                                            // diodes first: their junction lanes come before those of the JFETs
            const double* p = d.p; const int k = d.k;
            if (d.kind == 0) {
                if (p[3] > 0.0 || D.nj == VecDev::kJ) return;
                D.jk[D.nj] = k; D.jis[D.nj] = p[0]; D.jivt[D.nj++] = 1.0 / (p[1] * VT); S.vt2[k] = 2 * p[1] * VT;
            } else if (d.kind == 1) {
                if (p[13] != 0.5 || D.nb == VecDev::kB) return;
                const int l = D.nb++; D.kb[l] = k; D.IS[l] = p[0]; D.ISE[l] = p[9]; D.ISC[l] = p[11]; for (int n = 0; n < 10; ++n) D.C[n][l] = d.c[n];
                if (p[17] > 0.0) { D.bA[l] = p[17]; D.bB[l] = d.c[10]; D.bI[l] = p[19]; D.bV[l] = d.c[11]; S.brk[k] = std::max(d.c[12] - p[17], d.c[11]); }
                S.vt2[k] = 2 * p[3] * VT; S.vt2[k + 1] = 2 * p[4] * VT;
            } else if (d.kind != 3) return;
            if (d.kind != 0) { S.ra[k] = S.ra[k + 1] = k; S.rb[k] = S.rb[k + 1] = k + 1; }
        }
        for (const auto& d : dev) if (d.kind == 3) {
            const double* p = d.p; if (D.nf == VecDev::kF || D.nj + 2 > VecDev::kJ) return;
            const int f = D.nf++; D.fk[f] = d.k; D.vto[f] = p[0]; D.beta[f] = p[1]; D.lam[f] = p[2];
            for (int k = d.k; k < d.k + 2; ++k) {                              // gate junctions off below -0.3 V: what is left there is the channel, third order only through LAMBDA
                D.jk[D.nj] = k; D.jis[D.nj] = p[3]; D.jivt[D.nj++] = 1.0 / (p[4] * VT); S.vt2[k] = 2 * p[4] * VT; S.cut[k] = -0.3; S.cvR[k] = 4.0;
            }
        }
        S.on = true;
    }
    void vecOrder() noexcept {                                                 // row order of a full partial pivoting of I + Km J: first sample, and when a block multiplier passes kVecMaxL
        VecState& S = vec; const int n = nv; double A[256]; const double* K_ = Km.data();
        for (int r = 0; r < n; ++r) { S.at[r] = r; for (int l = 0; l < n; ++l) A[r * n + l] = (r == l) + K_[r * n + S.ra[l]] * S.Jb[2 * l] + K_[r * n + S.rb[l]] * S.Jb[2 * l + 1]; }
        for (int k = 0; k < n; ++k) {
            int p = k; for (int r = k + 1; r < n; ++r) if (std::fabs(A[r * n + k]) > std::fabs(A[p * n + k])) p = r;
            jpiv[size_t(k)] = p; if (p != k) { std::swap(S.at[k], S.at[p]); for (int l = 0; l < n; ++l) std::swap(A[k * n + l], A[p * n + l]); }
            const double d = 1.0 / (A[k * n + k] == 0.0 ? 1e-30 : A[k * n + k]);
            for (int r = k + 1; r < n; ++r) { const double f = A[r * n + k] * d; for (int l = k + 1; l < n; ++l) A[r * n + l] -= f * A[k * n + l]; }
        }
        std::memset(KmP, 0, sizeof KmP); std::memset(S.E, 0, sizeof S.E);
        for (int r = 0; r < 16; ++r) { if (r >= n) S.at[r] = r; S.E[S.at[r] * 16 + r] = 1.0; }         // rows past n read zero ports, their columns are the identity
        for (int r = 0; r < n; ++r) for (int l = 0; l < n; ++l) KmP[l * 16 + r] = K_[S.at[r] * n + l];
        for (int r = 0; r < n; ++r) ordPos[S.at[r]] = r;                      // one order for both solvers: refreshOrdered_avx2 may use it, but an LU made with another one is void
        for (int f = 0; f < S.D.nf; ++f) {                                     // channel curvature in volts: i'' = 2 beta through the port impedances of this Km, 4 at least
            const int k = S.D.fk[f]; const double z = std::max(std::max(std::fabs(K_[k * n + k]), std::fabs(K_[k * n + k + 1])), std::max(std::fabs(K_[(k + 1) * n + k]), std::fabs(K_[(k + 1) * n + k + 1])));
            S.cvR[k] = S.cvR[k + 1] = std::max(4.0, 2.0 * S.D.beta[f] * z);
        }
        S.ordered = ordOk = true; luValid = jfOk = wiOk = false;
    }
    // One sample: S.pin, S.vo (last solution), S.vx (first guess: extrapolation) -> S.v, S.i. dp: change of the port sources, or null.
    template <int N> GMK_AVX2_FN GMK_NOINLINE bool vecNewton(const double* dp, long& its) noexcept {
        VecState& S = vec; constexpr int B = (N + 3) / 4; const __m256d z = _mm256_setzero_pd(); constexpr double tol = kStepTol;
        __m256d v[4], r[4]; alignas(32) double tmp[16], old[16];
        vecLoad(S.vx, v);
        if (dp) {                                                              // the kept inverse, solved for that change, is the better guess on fast signals
            vecRows(dp, S.at, r); vecApply<N>(S.AI, r);
            for (int k = 0; k < 4; ++k) v[k] = _mm256_add_pd(r[k], _mm256_load_pd(S.vo + 4 * k));
            vecStore(S.vt, v);
        }
        vecLoad(S.vo, r);
        if (vecMayLimit(S, v, r)) { vecStore(S.v, v); limit(S.v, S.vo); vecLoad(S.v, v); }
        bool renew = !S.luOk; double prev = 1e300;
        for (int it = 1; it <= 40; ++it) {
            vecStore(S.v, v); vecEval(S.D, S.v, S.i, S.Jb);
            for (int k = 0; k < 4; ++k) _mm256_store_pd(tmp + 4 * k, _mm256_sub_pd(_mm256_load_pd(S.pin + 4 * k), v[k]));
            if (it == 1 && !renew && S.wait > 0) { --S.wait; renew = true; }
            __m256d x1[4], x2[4]; double m1 = 0, m2 = 0, rho = 0, err = 0; int nan;
            for (;;) {
                if (renew) {
                    if (!(S.ordered && ordOk)) vecOrder();
                    if (!vecInvert<N>(S.AI, KmP, S.Jb, S.ra, S.rb, S.E)) { vecOrder(); vecInvert<N>(S.AI, KmP, S.Jb, S.ra, S.rb, S.E); }
                    std::memcpy(S.Jf, S.Jb, sizeof S.Jf); S.luOk = true;
                }
                vecRows(tmp, S.at, x1); vecSubMul<N>(KmP, S.i, x1); vecApply<N>(S.AI, x1); vecStore(S.x1, x1);
                std::memset(S.q, 0, sizeof S.q);                                // q = (J - Jf) x1 + i'' x1^2 / 2
                if (!renew) for (int j = 0; j < N; ++j) { S.q[S.ra[j]] += (S.Jb[2 * j] - S.Jf[2 * j]) * S.x1[j]; S.q[S.rb[j]] += (S.Jb[2 * j + 1] - S.Jf[2 * j + 1]) * S.x1[j]; }
                vecQuad(S.D, S.v, S.x1, S.q);
                for (int k = 0; k < 4; ++k) x2[k] = z;
                vecSubMul<N>(KmP, S.q, x2); vecApply<N>(S.AI, x2);
                __m256d n1 = z, n2 = z, e = z, c1 = z, un = z, ca[4], cb[4]; const __m256d revOk = _mm256_castsi256_pd(_mm256_set1_epi64x(S.D.denOk ? -1 : 0));
                for (int k = 0; k < B; ++k) {                                  // c: curvature of each port, that of an off junction where v, v + x1 and v + x1 + x2 are all below its cut
                    const __m256d w1 = _mm256_add_pd(v[k], x1[k]), top = _mm256_max_pd(v[k], _mm256_max_pd(w1, _mm256_add_pd(w1, x2[k]))), a = vecAbs(x1[k]), b = vecAbs(x2[k]);
                    const __m256d c_ = _mm256_blendv_pd(_mm256_load_pd(S.cvF + 4 * k), _mm256_load_pd(S.cvR + 4 * k), _mm256_and_pd(revOk, _mm256_cmp_pd(top, _mm256_load_pd(S.cut + 4 * k), _CMP_LT_OQ)));
                    un = _mm256_or_pd(un, _mm256_cmp_pd(a, b, _CMP_UNORD_Q)); ca[k] = _mm256_mul_pd(c_, a); cb[k] = _mm256_mul_pd(c_, b); n1 = _mm256_max_pd(a, n1); n2 = _mm256_max_pd(b, n2); c1 = _mm256_max_pd(ca[k], c1);
                    e = _mm256_max_pd(e, _mm256_mul_pd(ca[k], _mm256_fmadd_pd(_mm256_set1_pd(1.0 / 6), _mm256_mul_pd(ca[k], a), b)));
                }
                nan = _mm256_movemask_pd(un); if (nan) break;                // max_pd drops a NaN of one lane, so nothing below may be the test for it
                m1 = vecHmax(n1); m2 = vecHmax(n2); rho = vecHmax(c1); err = std::max(vecHmax(e), 1.4 * rho * m2);
                if (renew) break;
                __m256d g = z; const __m256d lo = _mm256_set1_pd(0.02 * rho + 1e-300);       // the step after x2 is x2 times the ratio of the last two, port by port (a small port may drive the one that moves most)
                for (int k = 0; k < B; ++k) g = _mm256_max_pd(g, _mm256_div_pd(cb[k], _mm256_add_pd(ca[k], lo)));
                const double chord = m2 * std::max(m2 / (m1 + 1e-300), vecHmax(g)); err = std::max(err, chord);
                if (m2 <= 0.25 * m1 && (it > 1 || chord <= tol)) break;
                renew = true;                                                  // inverse too old here; refused on a first step: for the next 1, 2, 4.. 16 samples do not even try
                if (it == 1) { S.wait = S.back; S.back = std::min(2 * S.back, 16); }
            }
            const bool fresh = renew; renew = false; if (!fresh && it == 1) S.back = 1;
            if (nan || !(m1 < 1e5) || !(m2 < 1e300)) { S.lost += it; return false; }
            const bool two = m2 <= 0.5 * m1 && rho <= 3.0;                     // else the series of the exponential says nothing: plain Newton step
            __m256d w[4], dx[4]; for (int k = 0; k < 4; ++k) { dx[k] = two ? _mm256_add_pd(x1[k], x2[k]) : x1[k]; w[k] = _mm256_add_pd(v[k], dx[k]); }
            vecStore(tmp, w); bool ok = two && err < tol && vecSameRegion(S.D, tmp);
            if (vecMayLimit(S, w, v)) { vecStore(old, v); if (limit(tmp, old)) { ok = false; renew = true; } vecLoad(tmp, w); }
            if (ok) {
                vecStore(S.v, w); vecStore(tmp, dx);
                for (int j = 0; j < N; ++j) { S.i[S.ra[j]] += S.Jf[2 * j] * tmp[j]; S.i[S.rb[j]] += S.Jf[2 * j + 1] * tmp[j]; }
                for (int k = 0; k < B; ++k) _mm256_store_pd(S.i + 4 * k, _mm256_add_pd(_mm256_load_pd(S.i + 4 * k), _mm256_load_pd(S.q + 4 * k)));
                __m256d eE = z, eT = z;                                         // the two guesses compared as in solvePorts(): curvature x distance^2
                for (int k = 0; k < B; ++k) {
                    const __m256d c_ = _mm256_load_pd(S.cvF + 4 * k), a = _mm256_sub_pd(w[k], _mm256_load_pd(S.vx + 4 * k)), b = _mm256_sub_pd(w[k], _mm256_load_pd(S.vt + 4 * k));
                    eE = _mm256_max_pd(eE, _mm256_mul_pd(c_, _mm256_mul_pd(a, a))); eT = _mm256_max_pd(eT, _mm256_mul_pd(c_, _mm256_mul_pd(b, b)));
                }
                errEx += 0.25 * (vecHmax(eE) + 1e-30 - errEx);
                if (dp) errTan += 0.25 * (vecHmax(eT) + 1e-30 - errTan); else errTan = 0.98 * errTan + 1e-30;
                its = it; return true;
            }
            if (m1 > 1e-2 || m1 > 0.25 * prev) renew = true;
            prev = m1; for (int k = 0; k < 4; ++k) v[k] = w[k];
        }
        S.lost += 40; return false;
    }
    bool vecNewtonAny(const double* dp, long& its) noexcept {                  // an odd count takes the next even size (port nv: zero, identity column): half the code to compile
#ifdef GMK_DK_NV_ONLY
        if constexpr (GMK_DK_NV_ONLY >= 9 && GMK_DK_NV_ONLY <= 16) return vecNewton<(GMK_DK_NV_ONLY + 1) & ~1>(dp, its); else { (void)dp; (void)its; return false; }
#else
        return nv <= 10 ? vecNewton<10>(dp, its) : nv <= 12 ? vecNewton<12>(dp, its) : nv <= 14 ? vecNewton<14>(dp, its) : vecNewton<16>(dp, its);
#endif
    }
    bool vecStep() noexcept {                                                  // solvePorts() for the circuits of vecSetup(). False: nothing written but the state dropped
        VecState& S = vec; const int n = nv; const bool tang = S.luOk && pinOk && 0.5 * errEx > kStepTol && errTan <= errEx; alignas(32) double dp[16] = {};
        for (int q = 0; q < n; ++q) { const size_t i = size_t(q); S.pin[q] = pin[i]; S.vo[q] = v[i]; S.vx[q] = 3 * (v[i] - vprev[i]) + vpp[i]; dp[q] = pin[i] - pinPrev[i]; }
        long its = 0;
        if (!vecNewtonAny(tang ? dp : nullptr, its)) { vecDrop(); ++S.fallbacks; luValid = pinOk = false; return false; }
        for (int q = 0; q < n; ++q) { const size_t i = size_t(q); vpp[i] = vprev[i]; vprev[i] = v[i]; v[i] = S.v[q]; cur[i] = S.i[q]; pinPrev[i] = pin[i]; }
        pinOk = curOk = true; ++S.solved; ++samples; iters += its; maxit = std::max(maxit, its);
        return true;
    }
    // processFullNewton() with one product for [s' ; y]
    double vecProcess(double u) noexcept {
        alignas(32) double p[16], a[32];
        vecPre(PUT, PuP, PdcP, SUT, SuP, SdcP, s.data(), u, ns, p, a);
        for (int q = 0; q < nv; ++q) pin[size_t(q)] = p[q];
        if (!solveNonlinearStep()) { refuse(); return 0.0; }
        if (vecPost(SNT, cur.data(), nv, ns, a) && std::fabs(a[ns]) < 1e6) { std::copy_n(a, ns, s.data()); advanceDevices(); refusedRun = 0; return a[ns]; }
        refuse(); return 0.0;
    }
#else
    void vecSetup() noexcept {}
    void vecDrop() noexcept {}
#endif

