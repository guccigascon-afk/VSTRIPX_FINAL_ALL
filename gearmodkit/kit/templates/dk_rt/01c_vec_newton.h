// Newton step of 9..16 ports for stages made only of diodes without breakdown (kind 0), JFETs (3) and BJTs with NKF 0.5 (1), AVX2 + FMA. Any other circuit, CPU or build keeps solvePorts().
// Members: 03c_vec_newton.h. A lambda in a target function has no target of its own (Clang refuses the intrinsics in it), so every helper here is a function.
#if defined(GMK_KMT_AVX2) && !defined(GMK_DK_LIBM_REF)
#define GMK_VEC_NEWTON 1
#if defined(_MSC_VER) && !defined(__clang__)
#define GMK_AVX2_INL __forceinline
#elif defined(__SANITIZE_ADDRESS__) || defined(__SANITIZE_THREAD__)
#define GMK_AVX2_INL GMK_AVX2_FN inline                              // one function of 1000 checked loads takes GCC minutes
#else
#define GMK_AVX2_INL GMK_AVX2_FN __attribute__((always_inline)) inline
#endif
#define GMK_P4(v, a, b, c, d) _mm256_permute4x64_pd(v, (a) | (b) << 2 | (c) << 4 | (d) << 6)
GMK_AVX2_INL __m256d vecAbs(__m256d a) noexcept { return _mm256_andnot_pd(_mm256_set1_pd(-0.0), a); }
GMK_AVX2_INL __m256d vecNeg(__m256d a) noexcept { return _mm256_xor_pd(_mm256_set1_pd(-0.0), a); }
GMK_AVX2_INL double vecHmax(__m256d a) noexcept { const __m128d m = _mm_max_pd(_mm256_castpd256_pd128(a), _mm256_extractf128_pd(a, 1)); return _mm_cvtsd_f64(_mm_max_sd(m, _mm_unpackhi_pd(m, m))); }
GMK_AVX2_INL __m256d vecPick(const double* x, int a, int b, int c, int d) noexcept { return _mm256_insertf128_pd(_mm256_castpd128_pd256(_mm_loadh_pd(_mm_load_sd(x + a), x + b)), _mm_loadh_pd(_mm_load_sd(x + c), x + d), 1); }
GMK_AVX2_INL void vecAdd2(double* q, __m128d a) noexcept { _mm_storeu_pd(q, _mm_add_pd(_mm_loadu_pd(q), a)); }

// ---- explicit inverse of P (I + Km J), P = pivot order of the last full factorization: in-place block Gauss-Jordan, four columns a step. A product with it is one matrix-vector product, a
// substitution is a chain of 2 N dependent steps: 14 ports, 3 to 4 solves a sample, -7 % time although it takes more instructions than the LU.
inline constexpr double kVecMaxL = 100.0;                         // block multiplier above this, or a NaN: take a new pivot order
template <int N, int J, int B> GMK_AVX2_INL void vecBuild(const double* k1, const double* k2, __m256d a, __m256d b, __m256d* c) noexcept {
    if constexpr (B * 4 < N) { c[B] = _mm256_fmadd_pd(_mm256_load_pd(k2 + B * 4), b, _mm256_fmadd_pd(_mm256_load_pd(k1 + B * 4), a, c[B])); vecBuild<N, J, B + 1>(k1, k2, a, b, c); }
}
GMK_AVX2_INL __m256d vecM2(__m256d a, __m256d b) noexcept { return _mm256_fmadd_pd(a, GMK_P4(b, 0, 3, 0, 3), _mm256_mul_pd(_mm256_permute_pd(a, 5), GMK_P4(b, 2, 1, 2, 1))); }
GMK_AVX2_INL __m256d vecM2aL(__m256d a, __m256d b) noexcept { return _mm256_fmsub_pd(GMK_P4(a, 3, 3, 0, 0), b, _mm256_mul_pd(GMK_P4(a, 1, 1, 2, 2), GMK_P4(b, 2, 3, 0, 1))); }
GMK_AVX2_INL __m256d vecM2aR(__m256d a, __m256d b) noexcept { return _mm256_fmsub_pd(a, GMK_P4(b, 3, 0, 3, 0), _mm256_mul_pd(_mm256_permute_pd(a, 5), GMK_P4(b, 2, 1, 2, 1))); }
GMK_AVX2_INL void vecInv4(__m256d* c) noexcept {                       // inverse of a 4x4 block by 2x2 blocks, one division
    const __m256d A = _mm256_permute2f128_pd(c[0], c[1], 0x20), B = _mm256_permute2f128_pd(c[0], c[1], 0x31), C = _mm256_permute2f128_pd(c[2], c[3], 0x20), D = _mm256_permute2f128_pd(c[2], c[3], 0x31);
    const __m256d det = _mm256_fmsub_pd(_mm256_unpacklo_pd(c[0], c[2]), _mm256_unpackhi_pd(c[1], c[3]), _mm256_mul_pd(_mm256_unpackhi_pd(c[0], c[2]), _mm256_unpacklo_pd(c[1], c[3])));   // |A| |C| |B| |D|
    const __m256d dA = GMK_P4(det, 0, 0, 0, 0), dC = GMK_P4(det, 1, 1, 1, 1), dB = GMK_P4(det, 2, 2, 2, 2), dD = GMK_P4(det, 3, 3, 3, 3);
    const __m256d DC = vecM2aL(D, C), AB = vecM2aL(A, B);
    __m256d X = _mm256_fmsub_pd(dD, A, vecM2(B, DC)), W = _mm256_fmsub_pd(dA, D, vecM2(C, AB)), Y = _mm256_fmsub_pd(dB, C, vecM2aR(D, AB)), Z = _mm256_fmsub_pd(dC, B, vecM2aR(A, DC));
    const __m256d t = _mm256_mul_pd(AB, GMK_P4(DC, 0, 2, 1, 3)); const __m128d t2 = _mm_add_pd(_mm256_castpd256_pd128(t), _mm256_extractf128_pd(t, 1));
    const __m128d u = _mm_mul_pd(_mm256_castpd256_pd128(det), _mm_permute_pd(_mm256_extractf128_pd(det, 1), 1));   // |A||D| , |C||B|
    const __m128d dm = _mm_sub_pd(u, t2), d1 = _mm_add_sd(dm, _mm_unpackhi_pd(dm, dm));
    const __m256d r = _mm256_div_pd(_mm256_setr_pd(1.0, -1.0, -1.0, 1.0), _mm256_broadcastsd_pd(d1));
    X = _mm256_mul_pd(X, r); Y = _mm256_mul_pd(Y, r); Z = _mm256_mul_pd(Z, r); W = _mm256_mul_pd(W, r);
    c[0] = GMK_P4(_mm256_unpackhi_pd(X, Y), 2, 0, 3, 1); c[1] = GMK_P4(_mm256_unpacklo_pd(X, Y), 2, 0, 3, 1);
    c[2] = GMK_P4(_mm256_unpackhi_pd(Z, W), 2, 0, 3, 1); c[3] = GMK_P4(_mm256_unpacklo_pd(Z, W), 2, 0, 3, 1);
}
template <int N, int J> GMK_AVX2_INL void vecBuildA(double* A, const double* KP, const double* Jb, const int* ra, const int* rb, const double* E) noexcept {
    if constexpr (J < N) {
        const double* e = E + J * 16; __m256d c[4] = {_mm256_load_pd(e), _mm256_load_pd(e + 4), _mm256_load_pd(e + 8), _mm256_load_pd(e + 12)};
        vecBuild<N, J, 0>(KP + ra[J] * 16, KP + rb[J] * 16, _mm256_broadcast_sd(Jb + 2 * J), _mm256_broadcast_sd(Jb + 2 * J + 1), c);
        for (int k = 0; k < 4; ++k) _mm256_store_pd(A + J * 16 + 4 * k, c[k]);
        vecBuildA<N, J + 1>(A, KP, Jb, ra, rb, E);
    }
}
template <int R> GMK_AVX2_INL __m256d vecPanelCol(const double* p, __m256d w) noexcept {
    return _mm256_fnmadd_pd(_mm256_load_pd(p + 48 + R * 4), GMK_P4(w, 3, 3, 3, 3), _mm256_fnmadd_pd(_mm256_load_pd(p + 32 + R * 4), GMK_P4(w, 2, 2, 2, 2),
           _mm256_fnmadd_pd(_mm256_load_pd(p + 16 + R * 4), GMK_P4(w, 1, 1, 1, 1), vecNeg(_mm256_mul_pd(_mm256_load_pd(p + R * 4), GMK_P4(w, 0, 0, 0, 0))))));
}
GMK_AVX2_INL __m256d vecOver(__m256d a, __m256d top) noexcept { return _mm256_cmp_pd(vecAbs(a), top, _CMP_NLE_UQ); }     // true for a NaN too
template <int N, int P, int R> GMK_AVX2_INL void vecPanelRow(double* p, const __m256d* v, __m256d& bad) noexcept {     // rows R of the panel: -A_RP App^-1
    if constexpr (R * 4 < N) {
        if constexpr (R != P) {
            const __m256d m0 = vecPanelCol<R>(p, v[0]), m1 = vecPanelCol<R>(p, v[1]), m2 = vecPanelCol<R>(p, v[2]), m3 = vecPanelCol<R>(p, v[3]);
            _mm256_store_pd(p + R * 4, m0); _mm256_store_pd(p + 16 + R * 4, m1); _mm256_store_pd(p + 32 + R * 4, m2); _mm256_store_pd(p + 48 + R * 4, m3);
            if constexpr (R > P) { const __m256d t = _mm256_set1_pd(kVecMaxL); bad = _mm256_or_pd(bad, _mm256_or_pd(_mm256_or_pd(vecOver(m0, t), vecOver(m1, t)), _mm256_or_pd(vecOver(m2, t), vecOver(m3, t)))); }
        }
        vecPanelRow<N, P, R + 1>(p, v, bad);
    }
}
template <int N, int P, int J, int R> GMK_AVX2_INL void vecUpdR(double* c, const double* p, __m256d t0, __m256d t1, __m256d t2, __m256d t3) noexcept {
    if constexpr (R * 4 < N) {
        __m256d a = R == P ? _mm256_mul_pd(_mm256_load_pd(p + R * 4), t0) : _mm256_fmadd_pd(_mm256_load_pd(p + R * 4), t0, _mm256_load_pd(c + R * 4));
        a = _mm256_fmadd_pd(_mm256_load_pd(p + 16 + R * 4), t1, a); a = _mm256_fmadd_pd(_mm256_load_pd(p + 32 + R * 4), t2, a); _mm256_store_pd(c + R * 4, _mm256_fmadd_pd(_mm256_load_pd(p + 48 + R * 4), t3, a));
        vecUpdR<N, P, J, R + 1>(c, p, t0, t1, t2, t3);
    }
}
template <int N, int P, int J> GMK_AVX2_INL void vecUpd(double* A) noexcept {                                            // other columns, the next panel first
    if constexpr (J < N) {
        if constexpr (J / 4 != P) { double* c = A + J * 16; vecUpdR<N, P, J, 0>(c, A + P * 64, _mm256_broadcast_sd(c + P * 4), _mm256_broadcast_sd(c + P * 4 + 1), _mm256_broadcast_sd(c + P * 4 + 2), _mm256_broadcast_sd(c + P * 4 + 3)); }
        vecUpd<N, P, J + 1>(A);
    }
}
template <int N, int P> GMK_AVX2_INL void vecGJ(double* A, __m256d& bad) noexcept {
    if constexpr (P * 4 < N) {
        double* p = A + P * 64; __m256d v[4] = {_mm256_load_pd(p + P * 4), _mm256_load_pd(p + 16 + P * 4), _mm256_load_pd(p + 32 + P * 4), _mm256_load_pd(p + 48 + P * 4)};
        vecInv4(v); for (int k = 0; k < 4; ++k) _mm256_store_pd(p + 16 * k + P * 4, v[k]);
        vecPanelRow<N, P, 0>(p, v, bad); vecUpd<N, P, 0>(A); vecGJ<N, P + 1>(A, bad);
    }
}
template <int N> GMK_AVX2_FN GMK_NOINLINE inline bool vecInvert(double* A, const double* KP, const double* Jb, const int* ra, const int* rb, const double* E) noexcept {
    vecBuildA<N, 0>(A, KP, Jb, ra, rb, E);
    for (int j = N; j < ((N + 3) & ~3); ++j) for (int k = 0; k < 4; ++k) _mm256_store_pd(A + j * 16 + 4 * k, _mm256_load_pd(E + j * 16 + 4 * k));      // pad: identity
    __m256d bad = _mm256_setzero_pd(); vecGJ<N, 0>(A, bad); return _mm256_movemask_pd(bad) == 0;
}
// y = b - KP x, even and odd columns apart: two chains
template <int N, int J, int B> GMK_AVX2_INL void vecMulB(const double* KP, __m256d x, __m256d* a) noexcept { if constexpr (B * 4 < N) { a[B] = _mm256_fnmadd_pd(_mm256_load_pd(KP + J * 16 + B * 4), x, a[B]); vecMulB<N, J, B + 1>(KP, x, a); } }
template <int N, int J> GMK_AVX2_INL void vecMulJ(const double* KP, const double* x, __m256d* a, __m256d* b) noexcept {
    if constexpr (J < N) { vecMulB<N, J, 0>(KP, _mm256_broadcast_sd(x + J), (J & 1) ? b : a); vecMulJ<N, J + 1>(KP, x, a, b); }
}
template <int N> GMK_AVX2_INL void vecSubMul(const double* KP, const double* x, __m256d* r) noexcept {
    __m256d b[4]; b[0] = b[1] = b[2] = b[3] = _mm256_setzero_pd(); vecMulJ<N, 0>(KP, x, r, b);
    for (int k = 0; k < 4; ++k) r[k] = _mm256_add_pd(r[k], b[k]);
}

template <int N> GMK_AVX2_INL void vecApply(const double* A, __m256d* b) noexcept {                                      // b <- A b
    alignas(32) double x[16]; for (int k = 0; k < 4; ++k) { _mm256_store_pd(x + 4 * k, b[k]); b[k] = _mm256_setzero_pd(); }
    vecSubMul<N>(A, x, b); for (int k = 0; k < 4; ++k) b[k] = vecNeg(b[k]);
}

struct VecDev {                                                   // device constants, one lane per BJT / junction; state of the last evaluation for the quadratic term
    static constexpr int kB = 8, kJ = 16, kF = 8;
    int nb = 0, nj = 0, nf = 0, kb[kB] = {}, jk[kJ] = {};
    alignas(32) double IS[kB] = {}, ISE[kB] = {}, ISC[kB] = {}, C[10][kB] = {}, bA[kB] = {}, bB[kB] = {}, bI[kB] = {}, bV[kB] = {};
    alignas(32) double jis[kJ] = {}, jivt[kJ] = {};
    int fk[kF] = {}; double vto[kF] = {}, beta[kF] = {}, lam[kF] = {};
    alignas(32) double Ef[kB] = {}, Er[kB] = {}, En[kB] = {}, Ec[kB] = {}, Eb[kB] = {}, cc[kB] = {}, iqb[kB] = {}, iop[kB] = {}, isq[kB] = {}, jE[kJ] = {};
    int freg[kF] = {};
    double gs = 0.0; bool denOk = true;                          // denOk: no BJT near the end of its Early law, where a reverse junction bends too
};
GMK_AVX2_INL __m256d vecGather4(const double* v, const int* k, int o) noexcept { return vecPick(v, k[0] + o, k[1] + o, k[2] + o, k[3] + o); }
GMK_AVX2_INL __m256d vecC(const double* C, int n) noexcept { return _mm256_load_pd(C + n * VecDev::kB); }
// i(v) and J(v), J as [J(k,k) J(k+1,k) J(k,k+1) J(k+1,k+1)] at Jb[2k] for a two-port device, [g 0] for a diode
GMK_AVX2_FN GMK_NOINLINE inline void vecEval(VecDev& D, const double* v, double* cur, double* Jb) noexcept {
    const __m256d one = _mm256_set1_pd(1.0), two = _mm256_set1_pd(2.0), four = _mm256_set1_pd(4.0), G = _mm256_set1_pd(GMIN_DEV), GS = _mm256_set1_pd(D.gs), z = _mm256_setzero_pd(), half = _mm256_set1_pd(0.5);
    D.denOk = true;
    for (int o = 0; o < D.nb; o += 4) {
        const __m256d be = vecGather4(v, D.kb + o, 0), bc = vecGather4(v, D.kb + o, 1);
        const double* C = D.C[0] + o;                                                                        // C[n] of these lanes: C + n * kB
        const __m256d IS = _mm256_load_pd(D.IS + o), ISE = _mm256_load_pd(D.ISE + o), ISC = _mm256_load_pd(D.ISC + o);
        const __m256d Ef = _mm256_mul_pd(IS, fastExpCutoff4Avx2(_mm256_mul_pd(be, vecC(C, 0)))), Er = _mm256_mul_pd(IS, fastExpCutoff4Avx2(_mm256_mul_pd(bc, vecC(C, 1))));
        const __m256d En = _mm256_mul_pd(ISE, fastExpCutoff4Avx2(_mm256_mul_pd(be, vecC(C, 2)))), Ec = _mm256_mul_pd(ISC, fastExpCutoff4Avx2(_mm256_mul_pd(bc, vecC(C, 3))));
        const __m256d gbe0 = _mm256_mul_pd(G, be), gbc0 = _mm256_mul_pd(G, bc);
        const __m256d cbe = _mm256_add_pd(_mm256_sub_pd(Ef, IS), gbe0), cbc = _mm256_add_pd(_mm256_sub_pd(Er, IS), gbc0);
        const __m256d gbe = _mm256_fmadd_pd(Ef, vecC(C, 0), G), gbc = _mm256_fmadd_pd(Er, vecC(C, 1), G);
        __m256d cben = _mm256_sub_pd(En, ISE), gben = _mm256_mul_pd(En, vecC(C, 2)); const __m256d cbcn = _mm256_sub_pd(Ec, ISC), gbcn = _mm256_mul_pd(Ec, vecC(C, 3));
        __m256d Eb = z; const __m256d mb = _mm256_cmp_pd(be, _mm256_load_pd(D.bV + o), _CMP_LT_OQ);
        if (_mm256_movemask_pd(mb)) {                                                                        // base-emitter breakdown
            const __m256d ib = _mm256_load_pd(D.bB + o);
            Eb = _mm256_and_pd(mb, _mm256_mul_pd(_mm256_load_pd(D.bI + o), fastExpCutoff4Avx2(_mm256_mul_pd(_mm256_sub_pd(z, _mm256_add_pd(be, _mm256_load_pd(D.bA + o))), ib))));
            cben = _mm256_sub_pd(cben, Eb); gben = _mm256_fmadd_pd(Eb, ib, gben);
        }
        _mm256_store_pd(D.Eb + o, Eb);
        __m256d den = _mm256_fnmadd_pd(vecC(C, 7), be, _mm256_fnmadd_pd(vecC(C, 6), bc, one));
        const __m256d small = _mm256_cmp_pd(_mm256_andnot_pd(_mm256_set1_pd(-0.0), den), _mm256_set1_pd(1e-12), _CMP_LT_OQ);
        den = _mm256_blendv_pd(den, _mm256_or_pd(_mm256_set1_pd(1e-12), _mm256_and_pd(den, _mm256_set1_pd(-0.0))), small);
        const __m256d a0 = _mm256_fmadd_pd(four, _mm256_fmadd_pd(vecC(C, 8), cbe, _mm256_mul_pd(vecC(C, 9), cbc)), one), arg = _mm256_max_pd(a0, _mm256_set1_pd(1e-30));
        const __m256d sq = _mm256_sqrt_pd(arg), op = _mm256_add_pd(one, sq);
        const __m256d ds = _mm256_mul_pd(den, sq), rr = _mm256_div_pd(one, _mm256_mul_pd(ds, op));             // one division: 1/den, 1/sq, 1/(1+sq) from their product
        const __m256d iop = _mm256_mul_pd(rr, ds), iden = _mm256_mul_pd(rr, _mm256_mul_pd(sq, op)), isq = _mm256_mul_pd(rr, _mm256_mul_pd(den, op));
        const __m256d iqb = _mm256_mul_pd(_mm256_mul_pd(two, den), iop), cc = _mm256_sub_pd(cbe, cbc), it = _mm256_mul_pd(cc, iqb);
        const __m256d dsq = _mm256_and_pd(_mm256_cmp_pd(a0, _mm256_set1_pd(1e-30), _CMP_GT_OQ), _mm256_mul_pd(two, _mm256_mul_pd(isq, iop)));
        const __m256d ic = _mm256_sub_pd(_mm256_fnmadd_pd(cbc, vecC(C, 5), it), cbcn);
        const __m256d ib = _mm256_add_pd(_mm256_fmadd_pd(cbe, vecC(C, 4), cben), _mm256_fmadd_pd(cbc, vecC(C, 5), cbcn));
        const __m256d qbe = _mm256_fmadd_pd(iden, vecC(C, 7), _mm256_mul_pd(dsq, _mm256_mul_pd(vecC(C, 8), gbe))), qbc = _mm256_fmadd_pd(iden, vecC(C, 6), _mm256_mul_pd(dsq, _mm256_mul_pd(vecC(C, 9), gbc)));
        const __m256d J00 = _mm256_fnmadd_pd(it, qbe, _mm256_mul_pd(gbe, iqb));
        const __m256d gcr = _mm256_fmadd_pd(gbc, vecC(C, 5), gbcn);
        const __m256d J01 = _mm256_add_pd(_mm256_sub_pd(z, _mm256_add_pd(_mm256_fmadd_pd(it, qbc, _mm256_mul_pd(gbc, iqb)), gcr)), GS);
        const __m256d J10 = _mm256_sub_pd(_mm256_fmadd_pd(gbe, vecC(C, 4), gben), GS), J11 = _mm256_sub_pd(gcr, GS);
        const __m256d i0 = _mm256_fmadd_pd(GS, bc, ic), i1 = _mm256_fnmadd_pd(GS, _mm256_add_pd(be, bc), ib);
        _mm256_store_pd(D.Ef + o, Ef); _mm256_store_pd(D.Er + o, Er); _mm256_store_pd(D.En + o, En); _mm256_store_pd(D.Ec + o, Ec); _mm256_store_pd(D.cc + o, cc);
        _mm256_store_pd(D.iqb + o, iqb); _mm256_store_pd(D.iop + o, iop); _mm256_store_pd(D.isq + o, isq);
        D.denOk &= _mm256_movemask_pd(_mm256_cmp_pd(den, half, _CMP_LE_OQ)) == 0;
        const __m256d ilo = _mm256_unpacklo_pd(i0, i1), ihi = _mm256_unpackhi_pd(i0, i1);
        const __m256d a_ = _mm256_unpacklo_pd(J00, J10), b_ = _mm256_unpackhi_pd(J00, J10), c_ = _mm256_unpacklo_pd(J01, J11), d_ = _mm256_unpackhi_pd(J01, J11);
        const int m = D.nb - o; const int* k = D.kb + o;
        _mm_storeu_pd(cur + k[0], _mm256_castpd256_pd128(ilo)); _mm256_storeu_pd(Jb + 2 * k[0], _mm256_permute2f128_pd(a_, c_, 0x20));
        if (m > 1) { _mm_storeu_pd(cur + k[1], _mm256_castpd256_pd128(ihi)); _mm256_storeu_pd(Jb + 2 * k[1], _mm256_permute2f128_pd(b_, d_, 0x20)); }
        if (m > 2) { _mm_storeu_pd(cur + k[2], _mm256_extractf128_pd(ilo, 1)); _mm256_storeu_pd(Jb + 2 * k[2], _mm256_permute2f128_pd(a_, c_, 0x31)); }
        if (m > 3) { _mm_storeu_pd(cur + k[3], _mm256_extractf128_pd(ihi, 1)); _mm256_storeu_pd(Jb + 2 * k[3], _mm256_permute2f128_pd(b_, d_, 0x31)); }
    }
    alignas(32) double ji[VecDev::kJ], jg[VecDev::kJ];
    for (int o = 0; o < D.nj; o += 4) {
        const __m256d x = vecGather4(v, D.jk + o, 0), iv = _mm256_load_pd(D.jivt + o), is = _mm256_load_pd(D.jis + o), E = _mm256_mul_pd(is, fastExpCutoff4Avx2(_mm256_mul_pd(x, iv)));
        _mm256_store_pd(D.jE + o, E); _mm256_store_pd(ji + o, _mm256_fmadd_pd(_mm256_sub_pd(G, GS), x, _mm256_sub_pd(E, is))); _mm256_store_pd(jg + o, _mm256_fmadd_pd(E, iv, _mm256_sub_pd(G, GS)));
    }
    const int nd = D.nj - 2 * D.nf;                                                                          // diode lanes first, then gate-source, gate-drain pairs
    for (int l = 0; l < nd; ++l) { const int k = D.jk[l]; cur[k] = ji[l]; Jb[2 * k] = jg[l]; Jb[2 * k + 1] = 0.0; }
    for (int f = 0; f < D.nf; ++f) {
        const int k = D.fk[f], l = nd + 2 * f; const double vgs = v[k], vgd = v[k + 1], vds = vgs - vgd, B = D.beta[f];
        const bool rev = vds < 0.0; const double vs = (rev ? vgd : vgs) - D.vto[f], w = rev ? -vds : vds;       // symmetric: the lower channel end is the source
        double cd = 0, da = 0, db = 0; int reg = 0;                                                              // cd(a, b), a = source-side overdrive, b = |vds|
        if (vs > 0.0) {
            const double lm = 1.0 + D.lam[f] * w;
            if (vs <= w) { cd = B * vs * vs * lm; da = 2 * B * vs * lm; db = B * vs * vs * D.lam[f]; reg = 1; }
            else { const double t = 2 * vs - w; cd = B * w * t * lm; da = 2 * B * w * lm; db = 2 * B * (vs - w) * lm + B * w * t * D.lam[f]; reg = 2; }
        }
        D.freg[f] = reg + (rev && reg ? 4 : 0);
        const double dgs = rev ? db : da + db, dgd = rev ? -(da + db) : -db; if (rev) cd = -cd;                  // rev: a = vgd - vto, b = vgd - vgs, current -cd
        const double g1 = jg[l], g2 = jg[l + 1];                                                                 // both already hold g - gs
        // same shift as eval(): i0 += gs v1, i1 -= gs (v0 + v1)
        cur[k] = cd - ji[l + 1]; cur[k + 1] = ji[l] + ji[l + 1];
        Jb[2 * k] = dgs; Jb[2 * k + 1] = g1; Jb[2 * k + 2] = dgd - g2; Jb[2 * k + 3] = g2;
    }
}
// quadratic term of i(v + x) - i(v) - J x at the point of the last vecEval, added to q
GMK_AVX2_INL void vecQuad(const VecDev& D, const double* v, const double* x, double* q) noexcept {
    const __m256d half = _mm256_set1_pd(0.5), G = _mm256_set1_pd(GMIN_DEV), two = _mm256_set1_pd(2.0);
    for (int o = 0; o < D.nb; o += 4) {
        const __m256d d0 = vecGather4(x, D.kb + o, 0), d1 = vecGather4(x, D.kb + o, 1);
        const double* C = D.C[0] + o;                                                                        // C[n] of these lanes: C + n * kB
        const __m256d af = _mm256_mul_pd(d0, vecC(C, 0)), ar = _mm256_mul_pd(d1, vecC(C, 1)), an = _mm256_mul_pd(d0, vecC(C, 2)), ac = _mm256_mul_pd(d1, vecC(C, 3)), ab = _mm256_mul_pd(d0, _mm256_load_pd(D.bB + o));
        const __m256d f1 = _mm256_mul_pd(_mm256_load_pd(D.Ef + o), af), r1 = _mm256_mul_pd(_mm256_load_pd(D.Er + o), ar);
        const __m256d e1 = _mm256_fmadd_pd(G, d0, f1), b1 = _mm256_fmadd_pd(G, d1, r1), e2 = _mm256_mul_pd(half, _mm256_mul_pd(f1, af)), b2 = _mm256_mul_pd(half, _mm256_mul_pd(r1, ar));
        const __m256d n2 = _mm256_mul_pd(half, _mm256_fnmadd_pd(_mm256_load_pd(D.Eb + o), _mm256_mul_pd(ab, ab), _mm256_mul_pd(_mm256_load_pd(D.En + o), _mm256_mul_pd(an, an))));
        const __m256d m2 = _mm256_mul_pd(half, _mm256_mul_pd(_mm256_load_pd(D.Ec + o), _mm256_mul_pd(ac, ac)));
        const __m256d isq = _mm256_load_pd(D.isq + o), iop = _mm256_load_pd(D.iop + o), w0 = _mm256_load_pd(D.iqb + o), cc = _mm256_load_pd(D.cc + o);
        const __m256d s1 = _mm256_mul_pd(_mm256_mul_pd(two, isq), _mm256_fmadd_pd(vecC(C, 8), e1, _mm256_mul_pd(vecC(C, 9), b1)));                                                     // sqrt(1 + 4 q2): arg1 / (2 sq)
        const __m256d s2 = _mm256_mul_pd(isq, _mm256_fnmadd_pd(_mm256_mul_pd(half, s1), s1, _mm256_mul_pd(two, _mm256_fmadd_pd(vecC(C, 8), e2, _mm256_mul_pd(vecC(C, 9), b2)))));   // (arg2 - s1^2) / (2 sq)
        const __m256d nd = _mm256_mul_pd(two, _mm256_fmadd_pd(vecC(C, 6), d1, _mm256_mul_pd(vecC(C, 7), d0)));                                                                         // -(2 den)'
        const __m256d w1 = _mm256_sub_pd(_mm256_setzero_pd(), _mm256_mul_pd(iop, _mm256_fmadd_pd(w0, s1, nd))), w2 = _mm256_sub_pd(_mm256_setzero_pd(), _mm256_mul_pd(iop, _mm256_fmadd_pd(w1, s1, _mm256_mul_pd(w0, s2))));
        const __m256d t2 = _mm256_fmadd_pd(cc, w2, _mm256_fmadd_pd(_mm256_sub_pd(e1, b1), w1, _mm256_mul_pd(_mm256_sub_pd(e2, b2), w0)));
        const __m256d q0 = _mm256_sub_pd(_mm256_fnmadd_pd(b2, vecC(C, 5), t2), m2), q1 = _mm256_add_pd(_mm256_fmadd_pd(e2, vecC(C, 4), n2), _mm256_fmadd_pd(b2, vecC(C, 5), m2));
        const __m256d lo = _mm256_unpacklo_pd(q0, q1), hi = _mm256_unpackhi_pd(q0, q1);
        const int m = D.nb - o; const int* k = D.kb + o;
        vecAdd2(q + k[0], _mm256_castpd256_pd128(lo)); if (m > 1) vecAdd2(q + k[1], _mm256_castpd256_pd128(hi)); if (m > 2) vecAdd2(q + k[2], _mm256_extractf128_pd(lo, 1)); if (m > 3) vecAdd2(q + k[3], _mm256_extractf128_pd(hi, 1));
    }
    alignas(32) double j2[VecDev::kJ];
    for (int o = 0; o < D.nj; o += 4) { const __m256d a = _mm256_mul_pd(vecGather4(x, D.jk + o, 0), _mm256_load_pd(D.jivt + o)); _mm256_store_pd(j2 + o, _mm256_mul_pd(_mm256_mul_pd(half, _mm256_load_pd(D.jE + o)), _mm256_mul_pd(a, a))); }
    const int nd = D.nj - 2 * D.nf;
    for (int l = 0; l < nd; ++l) q[D.jk[l]] += j2[l];
    for (int f = 0; f < D.nf; ++f) {
        const int k = D.fk[f], l = nd + 2 * f, r = D.freg[f]; const bool rev = (r & 4) != 0; double c2 = 0.0;
        if (r & 3) {
            const double dv = x[k] - x[k + 1], da = rev ? x[k + 1] : x[k], db = rev ? -dv : dv, vds = v[k] - v[k + 1], w = rev ? -vds : vds, a = (rev ? v[k + 1] : v[k]) - D.vto[f], L = D.lam[f];
            if ((r & 3) == 1) c2 = D.beta[f] * (da * da * (1 + L * w) + 2 * a * da * L * db);
            else c2 = D.beta[f] * (db * (2 * da - db) * (1 + L * w) + (db * (2 * a - w) + w * (2 * da - db)) * L * db);
            if (rev) c2 = -c2;
        }
        q[k] += c2 - j2[l + 1]; q[k + 1] += j2[l] + j2[l + 1];
    }
}
inline bool vecSameRegion(const VecDev& D, const double* w) noexcept {
    for (int f = 0; f < D.nf; ++f) {
        const int k = D.fk[f]; const double vds = w[k] - w[k + 1]; const bool rev = vds < 0.0; const double a = (rev ? w[k + 1] : w[k]) - D.vto[f];
        const int r = a > 0.0 ? ((a <= std::fabs(vds) ? 1 : 2) + (rev ? 4 : 0)) : 0;
        if (r != D.freg[f]) return false;
    }
    return true;
}
// State of one Model's fast solver. The voltages, the last port sources and the error of both first guesses stay in the Model, so nothing here goes stale when another path moves them; what does
// belong to Km (row order, inverse) is dropped by vecDrop(). Plain data: a copied Model carries it on.
struct VecState {
    VecDev D; bool on = false, ordered = false, luOk = false;     // circuit fits; at and E are the row order of Model::KmP; AI and Jf belong to the current Km
    alignas(32) double E[16 * 16] = {}, AI[16 * 16] = {}, Jb[34] = {}, Jf[34] = {};     // unit columns in pivot order, inverse, slopes now, slopes inside the inverse
    alignas(32) double v[16] = {}, vo[16] = {}, pin[16] = {}, i[18] = {}, q[18] = {}, x1[16] = {}, vx[16] = {}, vt[16] = {};
    alignas(32) double cvF[16] = {}, cvR[16] = {}, cut[16] = {}, vcr[16] = {}, vt2[16] = {}, brk[16] = {};
    int at[16] = {}, ra[16] = {}, rb[16] = {};                    // port in each row; first and second port of the device of each port
    int wait = 0, back = 1; long solved = 0, fallbacks = 0, lost = 0;                 // lost: iterations of refused samples
};
GMK_AVX2_INL bool vecMayLimit(const VecState& S, const __m256d* n, const __m256d* o) noexcept {         // could Model::limit() move a port?
    __m256d m = _mm256_setzero_pd();
    for (int k = 0; k < 4; ++k) m = _mm256_or_pd(m, _mm256_or_pd(_mm256_cmp_pd(n[k], _mm256_load_pd(S.brk + 4 * k), _CMP_LT_OQ),
        _mm256_and_pd(_mm256_cmp_pd(n[k], _mm256_load_pd(S.vcr + 4 * k), _CMP_GT_OQ), _mm256_cmp_pd(vecAbs(_mm256_sub_pd(n[k], o[k])), _mm256_load_pd(S.vt2 + 4 * k), _CMP_GT_OQ))));
    return _mm256_movemask_pd(m) != 0;
}
GMK_AVX2_INL void vecLoad(const double* p, __m256d* r) noexcept { for (int k = 0; k < 4; ++k) r[k] = _mm256_load_pd(p + 4 * k); }
GMK_AVX2_INL void vecStore(double* p, const __m256d* r) noexcept { for (int k = 0; k < 4; ++k) _mm256_store_pd(p + 4 * k, r[k]); }
GMK_AVX2_INL void vecRows(const double* x, const int* at, __m256d* r) noexcept { for (int k = 0; k < 4; ++k) r[k] = vecPick(x, at[4 * k], at[4 * k + 1], at[4 * k + 2], at[4 * k + 3]); }

// Port sources and the part of [s' ; y] that does not wait for the device currents: columns, y is row ns
GMK_AVX2_FN GMK_NOINLINE inline void vecPre(const double* PT, const double* Pu, const double* Pd, const double* ST, const double* Su, const double* Sd, const double* s, double u, int ns, double* pin, double* a) noexcept {
    const __m256d uu = _mm256_set1_pd(u), z = _mm256_setzero_pd();
    {
        __m256d a0 = _mm256_fmadd_pd(_mm256_load_pd(Pu), uu, _mm256_load_pd(Pd)), a1 = _mm256_fmadd_pd(_mm256_load_pd(Pu + 4), uu, _mm256_load_pd(Pd + 4)), a2 = _mm256_fmadd_pd(_mm256_load_pd(Pu + 8), uu, _mm256_load_pd(Pd + 8)), a3 = _mm256_fmadd_pd(_mm256_load_pd(Pu + 12), uu, _mm256_load_pd(Pd + 12)), b0 = z, b1 = z, b2 = z, b3 = z;
        int j = 0; const double* c = PT;
        for (; j + 2 <= ns; j += 2, c += 32) {
            const __m256d x = _mm256_broadcast_sd(s + j), y = _mm256_broadcast_sd(s + j + 1);
            a0 = _mm256_fmadd_pd(_mm256_load_pd(c), x, a0); a1 = _mm256_fmadd_pd(_mm256_load_pd(c + 4), x, a1); a2 = _mm256_fmadd_pd(_mm256_load_pd(c + 8), x, a2); a3 = _mm256_fmadd_pd(_mm256_load_pd(c + 12), x, a3);
            b0 = _mm256_fmadd_pd(_mm256_load_pd(c + 16), y, b0); b1 = _mm256_fmadd_pd(_mm256_load_pd(c + 20), y, b1); b2 = _mm256_fmadd_pd(_mm256_load_pd(c + 24), y, b2); b3 = _mm256_fmadd_pd(_mm256_load_pd(c + 28), y, b3);
        }
        if (j < ns) { const __m256d x = _mm256_broadcast_sd(s + j); a0 = _mm256_fmadd_pd(_mm256_load_pd(c), x, a0); a1 = _mm256_fmadd_pd(_mm256_load_pd(c + 4), x, a1); a2 = _mm256_fmadd_pd(_mm256_load_pd(c + 8), x, a2); a3 = _mm256_fmadd_pd(_mm256_load_pd(c + 12), x, a3); }
        _mm256_store_pd(pin, _mm256_add_pd(a0, b0)); _mm256_store_pd(pin + 4, _mm256_add_pd(a1, b1)); _mm256_store_pd(pin + 8, _mm256_add_pd(a2, b2)); _mm256_store_pd(pin + 12, _mm256_add_pd(a3, b3));
    }
    for (int o = 0; o < ns + 1; o += 16) {
        __m256d a0 = _mm256_fmadd_pd(_mm256_load_pd(Su + o), uu, _mm256_load_pd(Sd + o)), a1 = _mm256_fmadd_pd(_mm256_load_pd(Su + o + 4), uu, _mm256_load_pd(Sd + o + 4)), a2 = _mm256_fmadd_pd(_mm256_load_pd(Su + o + 8), uu, _mm256_load_pd(Sd + o + 8)), a3 = _mm256_fmadd_pd(_mm256_load_pd(Su + o + 12), uu, _mm256_load_pd(Sd + o + 12)), b0 = z, b1 = z, b2 = z, b3 = z;
        int j = 0; const double* c = ST + o;
        for (; j + 2 <= ns; j += 2, c += 64) {
            const __m256d x = _mm256_broadcast_sd(s + j), y = _mm256_broadcast_sd(s + j + 1);
            a0 = _mm256_fmadd_pd(_mm256_load_pd(c), x, a0); a1 = _mm256_fmadd_pd(_mm256_load_pd(c + 4), x, a1); a2 = _mm256_fmadd_pd(_mm256_load_pd(c + 8), x, a2); a3 = _mm256_fmadd_pd(_mm256_load_pd(c + 12), x, a3);
            b0 = _mm256_fmadd_pd(_mm256_load_pd(c + 32), y, b0); b1 = _mm256_fmadd_pd(_mm256_load_pd(c + 36), y, b1); b2 = _mm256_fmadd_pd(_mm256_load_pd(c + 40), y, b2); b3 = _mm256_fmadd_pd(_mm256_load_pd(c + 44), y, b3);
        }
        if (j < ns) { const __m256d x = _mm256_broadcast_sd(s + j); a0 = _mm256_fmadd_pd(_mm256_load_pd(c), x, a0); a1 = _mm256_fmadd_pd(_mm256_load_pd(c + 4), x, a1); a2 = _mm256_fmadd_pd(_mm256_load_pd(c + 8), x, a2); a3 = _mm256_fmadd_pd(_mm256_load_pd(c + 12), x, a3); }
        _mm256_store_pd(a + o, _mm256_add_pd(a0, b0)); _mm256_store_pd(a + o + 4, _mm256_add_pd(a1, b1)); _mm256_store_pd(a + o + 8, _mm256_add_pd(a2, b2)); _mm256_store_pd(a + o + 12, _mm256_add_pd(a3, b3));
    }
}
// a -= SN cur; false when a state left its limits (or is NaN)
GMK_AVX2_FN GMK_NOINLINE inline bool vecPost(const double* NT, const double* cur, int nv, int ns, double* a) noexcept {
    const __m256d sg = _mm256_set1_pd(-0.0), top = _mm256_set1_pd(1e7); __m256d bad = _mm256_setzero_pd();
    for (int o = 0; o < ns + 1; o += 16) {
        __m256d a0 = _mm256_load_pd(a + o), a1 = _mm256_load_pd(a + o + 4), a2 = _mm256_load_pd(a + o + 8), a3 = _mm256_load_pd(a + o + 12);
        const double* c = NT + o;
        for (int q = 0; q < nv; ++q, c += 32) {
            const __m256d x = _mm256_broadcast_sd(cur + q);
            a0 = _mm256_fnmadd_pd(_mm256_load_pd(c), x, a0); a1 = _mm256_fnmadd_pd(_mm256_load_pd(c + 4), x, a1); a2 = _mm256_fnmadd_pd(_mm256_load_pd(c + 8), x, a2); a3 = _mm256_fnmadd_pd(_mm256_load_pd(c + 12), x, a3);
        }
        _mm256_store_pd(a + o, a0); _mm256_store_pd(a + o + 4, a1); _mm256_store_pd(a + o + 8, a2); _mm256_store_pd(a + o + 12, a3);
        bad = _mm256_or_pd(bad, _mm256_or_pd(_mm256_or_pd(_mm256_cmp_pd(_mm256_andnot_pd(sg, a0), top, _CMP_NLT_UQ), _mm256_cmp_pd(_mm256_andnot_pd(sg, a1), top, _CMP_NLT_UQ)),
                                             _mm256_or_pd(_mm256_cmp_pd(_mm256_andnot_pd(sg, a2), top, _CMP_NLT_UQ), _mm256_cmp_pd(_mm256_andnot_pd(sg, a3), top, _CMP_NLT_UQ))));
    }
    return _mm256_movemask_pd(bad) == 0;
}
#endif
