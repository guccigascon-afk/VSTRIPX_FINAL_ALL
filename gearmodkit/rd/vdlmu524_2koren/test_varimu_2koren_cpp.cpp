// Standalone C++17 verification harness for varimu_2koren.h (0 external libraries).
#include "varimu_2koren.h"

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>

using gmkdk_rd::Varimu2KorenParams;
using gmkdk_rd::Varimu2KorenEval;
using gmkdk_rd::evalVarimu2Koren;
using gmkdk_rd::solveVarimu2KorenNewton;

static int dumpParityPoints() {
    const Varimu2KorenParams p{};
    const double vps[] = {0.0, 1e-4, 1e-2, 0.5, 5.0, 30.0, 150.0, 350.0};
    const double vgs[] = {-50.0, -25.0, -10.0, -3.6, -1.414, 0.0, 0.5, 2.0};
    for (double vp : vps) {
        for (double vg : vgs) {
            const Varimu2KorenEval e = evalVarimu2Koren(p, vp, vg);
            std::printf("%.17g %.17g %.17g %.17g %.17g %.17g %.17g\n",
                        vp, vg, e.ip, e.ig, e.dip_dvp, e.dip_dvg, e.dig_dvg);
        }
    }
    return 0;
}

// Deterministic xorshift64* PRNG (0 external deps) for randomized C++ adversarial Newton stress
struct Rng {
    uint64_t state;
    explicit Rng(uint64_t seed) : state(seed) {}
    double uniform(double lo, double hi) {
        uint64_t x = state;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        state = x;
        const double u = static_cast<double>((x * 0x2545F4914F6CDD1DULL) >> 11) * (1.0 / 9007199254740992.0);
        return lo + (hi - lo) * u;
    }
};

int main(int argc, char** argv) {
    if (argc > 1 && std::strcmp(argv[1], "--dump") == 0) {
        return dumpParityPoints();
    }

    const Varimu2KorenParams p{};
    const double h = 1e-6;
    double max_abs_err = 0.0;
    double max_true_rel_err = 0.0;
    double worst_vp = 0.0, worst_vg = 0.0;
    const char* worst_name = "";
    int n_pts = 0;
    int n_active = 0;

    // Full grid: Vp in [0, 350], Vg in [-50, +2] + dense boundary points
    const double vp_extra[] = {0.0, 1e-4, 1e-3, 5e-3, 1e-2, 2e-2, 5e-2, 0.1, 0.5, 1.0, 30.0, 45.0, 350.0};
    const double vg_extra[] = {-50.0, -30.0, -15.0, -5.0, -3.737, -1.414, -0.1, 0.0, 0.1, 1.0, 2.0};

    auto checkPoint = [&](double vp, double vg) -> bool {
        ++n_pts;
        const Varimu2KorenEval e = evalVarimu2Koren(p, vp, vg);
        if (!std::isfinite(e.ip) || !std::isfinite(e.ig) ||
            !std::isfinite(e.dip_dvp) || !std::isfinite(e.dip_dvg) || !std::isfinite(e.dig_dvg)) {
            std::fprintf(stderr, "FAIL non-finite at vp=%g vg=%g\n", vp, vg);
            return false;
        }
        if (e.ip < 0.0) {
            std::fprintf(stderr, "FAIL negative Ip=%g at vp=%g vg=%g\n", e.ip, vp, vg);
            return false;
        }
        if (e.dip_dvp < p.gmin * 0.999 || e.dip_dvg < 0.0 || e.dig_dvg < p.gmin * 0.999) {
            std::fprintf(stderr, "FAIL monotonicity at vp=%g vg=%g\n", vp, vg);
            return false;
        }

        const Varimu2KorenEval epp = evalVarimu2Koren(p, vp + h, vg);
        const Varimu2KorenEval epm = evalVarimu2Koren(p, vp - h, vg);
        const double fd_vp = (epp.ip - epm.ip) / (2.0 * h);

        const Varimu2KorenEval egp = evalVarimu2Koren(p, vp, vg + h);
        const Varimu2KorenEval egm = evalVarimu2Koren(p, vp, vg - h);
        const double fd_vg = (egp.ip - egm.ip) / (2.0 * h);
        const double fd_gg = (egp.ig - egm.ig) / (2.0 * h);

        const struct { const char* name; double ana; double fd; } pairs[3] = {
            {"dIp/dVp", e.dip_dvp, fd_vp},
            {"dIp/dVg", e.dip_dvg, fd_vg},
            {"dIg/dVg", e.dig_dvg, fd_gg},
        };
        for (const auto& pr : pairs) {
            const double abs_e = std::fabs(pr.ana - pr.fd);
            if (abs_e > max_abs_err) {
                max_abs_err = abs_e;
                worst_vp = vp;
                worst_vg = vg;
                worst_name = pr.name;
            }
            if (abs_e >= 1e-9) {
                std::fprintf(stderr, "FAIL %s abs_err=%.3e at vp=%g vg=%g (ana=%.12g fd=%.12g)\n",
                             pr.name, abs_e, vp, vg, pr.ana, pr.fd);
                return false;
            }
        }

        // True relative error at optimal relative central-FD step h = 1e-5 * max(|V|, 1.0)
        if (vp >= 0.1) {
            const double h_vp = 1e-5 * std::fmax(std::fabs(vp), 1.0);
            const double h_vg = 1e-5 * std::fmax(std::fabs(vg), 1.0);
            const double r_vp = (evalVarimu2Koren(p, vp + h_vp, vg).ip - evalVarimu2Koren(p, vp - h_vp, vg).ip) / (2.0 * h_vp);
            const double r_vg = (evalVarimu2Koren(p, vp, vg + h_vg).ip - evalVarimu2Koren(p, vp, vg - h_vg).ip) / (2.0 * h_vg);
            const double r_gg = (evalVarimu2Koren(p, vp, vg + h_vg).ig - evalVarimu2Koren(p, vp, vg - h_vg).ig) / (2.0 * h_vg);
            const struct { const char* name; double ana; double fd; } rpairs[3] = {
                {"dIp/dVp", e.dip_dvp, r_vp},
                {"dIp/dVg", e.dip_dvg, r_vg},
                {"dIg/dVg", e.dig_dvg, r_gg},
            };
            for (const auto& pr : rpairs) {
                if (std::fabs(pr.ana) >= 1e-9) {
                    ++n_active;
                    const double true_rel = std::fabs(pr.ana - pr.fd) / std::fabs(pr.ana);
                    if (true_rel > max_true_rel_err) {
                        max_true_rel_err = true_rel;
                    }
                    if (true_rel >= 1e-7) {
                        std::fprintf(stderr, "FAIL %s true_rel=%.3e at vp=%g vg=%g (ana=%.12g fd=%.12g)\n",
                                     pr.name, true_rel, vp, vg, pr.ana, pr.fd);
                        return false;
                    }
                }
            }
        }
        return true;
    };

    for (int ivp = 0; ivp <= 70; ++ivp) {
        const double vp = 5.0 * ivp;
        for (int ivg = 0; ivg <= 104; ++ivg) {
            const double vg = -50.0 + 0.5 * ivg;
            if (!checkPoint(vp, vg)) return 1;
        }
    }
    for (double vp : vp_extra) {
        for (double vg : vg_extra) {
            if (!checkPoint(vp, vg)) return 1;
        }
    }

    // Newton-Raphson sweep in C++ (standard + adversarial 2-cycle regressions + 200 seeded randoms)
    const struct { double rp, rk, rg; } loads[4] = {
        {4700.0, 220.0, 47000.0},
        {47000.0, 1000.0, 470000.0},
        {2200.0, 100.0, 10000.0},
        {15000.0, 470.0, 1000000.0},
    };
    const double vp_srcs[] = {0.0, 1.0, 10.0, 45.0, 150.0, 350.0};
    const double vg_srcs[] = {-50.0, -25.0, -10.0, -3.6, -2.0, -0.5, 0.0, 0.5, 1.5, 2.0};
    const double inits[3][2] = {{0.0, 0.0}, {350.0, -50.0}, {5.0, 2.0}};

    int total_solves = 0;
    int worst_iters = 0;
    double max_resid = 0.0;
    auto checkSolve = [&](const Varimu2KorenParams& prm, double rp, double rk, double rg,
                          double pin0, double pin1, double v0, double v1, const char* tag) -> bool {
        ++total_solves;
        const double k00 = rp + rk, k01 = rk, k10 = rk, k11 = rg + rk;
        const auto res = solveVarimu2KorenNewton(prm, k00, k01, k10, k11, pin0, pin1, v0, v1);
        const double tol_eff = 1e-11 * (1.0 + std::fmax(std::fabs(pin0), std::fabs(pin1)));
        if (!res.converged || !std::isfinite(res.vp) || !std::isfinite(res.vg) || res.resid > tol_eff) {
            std::fprintf(stderr, "FAIL Newton [%s] pin=(%g,%g) init=(%g,%g) it=%d resid=%.3e tol_eff=%.3e\n",
                         tag, pin0, pin1, v0, v1, res.iters, res.resid, tol_eff);
            return false;
        }
        if (res.iters > worst_iters) worst_iters = res.iters;
        if (res.resid > max_resid) max_resid = res.resid;
        return true;
    };

    for (const auto& ld : loads) {
        for (double vps : vp_srcs) {
            for (double vgs : vg_srcs) {
                for (const auto& ini : inits) {
                    if (!checkSolve(p, ld.rp, ld.rk, ld.rg, vps, vgs, ini[0], ini[1], "GRID")) return 1;
                }
            }
        }
    }

    // Adversarial 2-cycle regressions caught by Fresh Refuting Verifier (including gg=0 PATHO)
    Varimu2KorenParams patho{};
    patho.mu1 = 46.0; patho.ex1 = 1.01; patho.kg1_1 = 140.0; patho.kp1 = 500.0; patho.kvb1 = 1.0;
    patho.mu2 = 11.0; patho.ex2 = 2.95; patho.kg1_2 = 54000.0; patho.kp2 = 25.0; patho.kvb2 = 1.0;
    patho.gg = 0.0;

    if (!checkSolve(p, 129031.0, 263.0, 1398.0, 123.3, 7.9, 382.9, -26.7, "REFUTE_DEFAULT_RAND31")) return 1;
    if (!checkSolve(patho, 100000.0, 5000.0, 2000000.0, 10.0, 10.0, -10.0, -50.0, "REFUTE_PATHO_EXT")) return 1;
    if (!checkSolve(patho, 100000.0, 5000.0, 2000000.0, 10.0, 10.0, 500.0, 10.0, "REFUTE_PATHO_EXT2")) return 1;

    Rng rng(20261228ULL);
    for (int idx = 0; idx < 200; ++idx) {
        const double rp = std::pow(10.0, rng.uniform(3.0, 5.3));
        const double rk = std::pow(10.0, rng.uniform(1.5, 3.7));
        const double rg = std::pow(10.0, rng.uniform(3.0, 6.3));
        const double pin0 = rng.uniform(0.0, 350.0);
        const double pin1 = rng.uniform(-50.0, 10.0);
        const double v0 = rng.uniform(-20.0, 450.0);
        const double v1 = rng.uniform(-50.0, 10.0);
        if (!checkSolve(p, rp, rk, rg, pin0, pin1, v0, v1, "RAND")) return 1;
    }

    // Regression 1: kvb=0.0 at subnormal vp and zero vp
    {
        Varimu2KorenParams kvb0{};
        kvb0.kvb1 = 0.0;
        kvb0.kvb2 = 0.0;
        const double sub_vps[] = {1e-300, 1e-200, 1e-154, 0.0};
        const double sub_vgs[] = {-50.0, 0.0, 10.0};
        for (double vp : sub_vps) {
            for (double vg : sub_vgs) {
                const Varimu2KorenEval e = evalVarimu2Koren(kvb0, vp, vg);
                if (!std::isfinite(e.ip) || !std::isfinite(e.ig) ||
                    !std::isfinite(e.dip_dvp) || !std::isfinite(e.dip_dvg) ||
                    !std::isfinite(e.dig_dvg) || e.ip < 0.0) {
                    std::fprintf(stderr, "FAIL REG_KVB0 vp=%g vg=%g ip=%g\n", vp, vg, e.ip);
                    return 1;
                }
            }
        }
    }

    // Regression 2: cg=0.0 with gg > 0.0 (avoid -Wfloat-equal)
    {
        double ig_nl = -1.0, dig_nl = -1.0;
        const double test_vgs[] = {-50.0, 0.0, 2.0};
        for (double vg : test_vgs) {
            gmkdk_rd::evalGridNonlinear(vg, 6.177e-4, 1.314, 0.0, ig_nl, dig_nl);
            if (std::fabs(ig_nl) > 0.0 || std::fabs(dig_nl) > 0.0 ||
                !std::isfinite(ig_nl) || !std::isfinite(dig_nl)) {
                std::fprintf(stderr, "FAIL REG_CG0 vg=%g ig=%g dig=%g\n", vg, ig_nl, dig_nl);
                return 1;
            }
        }
    }

    // Regression 3: High-voltage relative tolerance Newton cases (HiZ_300V)
    {
        const struct { double dp; double pin0; double pin1; const char* tag; } hv_cases[2] = {
            {1e-3, 10000.0, 50.0, "REG_HV_dp1e-3_10000_50"},
            {1e-2, 10000.0, -50.0, "REG_HV_dp1e-2_10000_-50"},
        };
        const double rp = 47000.0, rk = 1000.0, rg = 470000.0;
        const double k00 = rp + rk, k01 = rk, k10 = rk, k11 = rg + rk;
        for (const auto& hc : hv_cases) {
            Varimu2KorenParams hv{};
            hv.delta_p = hc.dp;
            const double tol = 1e-11;
            const double tol_eff = tol * (1.0 + std::fmax(std::fabs(hc.pin0), std::fabs(hc.pin1)));
            const auto res = solveVarimu2KorenNewton(hv, k00, k01, k10, k11, hc.pin0, hc.pin1, 0.0, 0.0, tol, 50);
            if (!res.converged || res.iters >= 50 || !std::isfinite(res.vp) || !std::isfinite(res.vg) ||
                res.resid > tol_eff) {
                std::fprintf(stderr, "FAIL [%s] it=%d resid=%.3e tol_eff=%.3e\n",
                             hc.tag, res.iters, res.resid, tol_eff);
                return 1;
            }
            ++total_solves;
            if (res.iters > worst_iters) worst_iters = res.iters;
            if (res.resid > max_resid) max_resid = res.resid;
        }
    }

    // M3: Golden anchor for absolute Ip, Ig, dIp/dVp, dIp/dVg, dIg/dVg
    {
        const struct {
            double vp, vg;
            double ip, ig, dip_dvp, dip_dvg, dig_dvg;
        } anchors[2] = {
            {
                150.0, -2.0,
                0.033523537821281861, -1.9998478795523911e-12,
                0.00049675713302945292, 0.013759257765591924, 1.0019790739385453e-12
            },
            {
                45.0, 0.5,
                0.022629635391337999, 0.00024890685465544452,
                0.00043029089018346844, 0.015476789776568512, 0.00064860431509828004
            },
        };
        for (const auto& a : anchors) {
            const Varimu2KorenEval e = evalVarimu2Koren(p, a.vp, a.vg);
            const struct { const char* name; double got; double ref; } checks[5] = {
                {"ip", e.ip, a.ip},
                {"ig", e.ig, a.ig},
                {"dip_dvp", e.dip_dvp, a.dip_dvp},
                {"dip_dvg", e.dip_dvg, a.dip_dvg},
                {"dig_dvg", e.dig_dvg, a.dig_dvg},
            };
            for (const auto& c : checks) {
                const double rel = std::fabs(c.got - c.ref) / std::fmax(std::fabs(c.ref), 1e-18);
                if (rel >= 1e-12) {
                    std::fprintf(stderr, "FAIL M3_GOLDEN (%g,%g) %s got=%.17g ref=%.17g rel=%.3e\n",
                                 a.vp, a.vg, c.name, c.got, c.ref, rel);
                    return 1;
                }
            }
        }
    }

    // M2: Deep cutoff (a < -37) dIp/dVp sign & accuracy test
    {
        const double h_dc = 1e-4;
        const struct { double vp, vg; } dc_pts[2] = {{150.0, -50.0}, {100.0, -40.0}};
        for (const auto& pt : dc_pts) {
            double ip0 = 0.0, dvp0 = 0.0, dvg0 = 0.0;
            double ip_p = 0.0, dvp_p = 0.0, dvg_p = 0.0;
            double ip_m = 0.0, dvp_m = 0.0, dvg_m = 0.0;
            gmkdk_rd::evalKorenSection(pt.vp, pt.vg, p.mu1, p.ex1, p.kg1_1, p.kp1, p.kvb1, p.delta_p, ip0, dvp0, dvg0);
            gmkdk_rd::evalKorenSection(pt.vp + h_dc, pt.vg, p.mu1, p.ex1, p.kg1_1, p.kp1, p.kvb1, p.delta_p, ip_p, dvp_p, dvg_p);
            gmkdk_rd::evalKorenSection(pt.vp - h_dc, pt.vg, p.mu1, p.ex1, p.kg1_1, p.kp1, p.kvb1, p.delta_p, ip_m, dvp_m, dvg_m);
            const double fd = (ip_p - ip_m) / (2.0 * h_dc);
            const double rel = std::fabs(dvp0 - fd) / std::fabs(dvp0);
            if (!(std::fabs(dvp0) > 0.0) || rel >= 1e-6) {
                std::fprintf(stderr, "FAIL M2_DEEP_CUTOFF (%g,%g) dvp=%.12e fd=%.12e rel=%.3e\n",
                             pt.vp, pt.vg, dvp0, fd, rel);
                return 1;
            }
        }
    }

    // M6: kvb=0.0, subnormal vp=1e-200 exact non-zero check
    {
        Varimu2KorenParams m6{};
        m6.mu1 = 1.0; m6.ex1 = 1.0; m6.kg1_1 = 2.0; m6.kp1 = 1.0; m6.kvb1 = 0.0;
        m6.mu2 = 1.0; m6.ex2 = 1.0; m6.kg1_2 = 0.0; m6.kp2 = 1.0; m6.kvb2 = 0.0;
        m6.gg = 0.0; m6.gmin = 0.0; m6.delta_p = 0.0;
        const double vp = 1e-200;
        const double l1p = std::log1p(std::exp(1.0));
        const double sig = 1.0 / (1.0 + std::exp(-1.0));
        const Varimu2KorenEval e = evalVarimu2Koren(m6, vp, 0.0);
        if (!(e.ip > 0.0) || std::fabs(e.ip - vp * l1p) / (vp * l1p) >= 1e-12 ||
            std::fabs(e.dip_dvp - l1p) / l1p >= 1e-12 ||
            std::fabs(e.dip_dvg - sig) / sig >= 1e-12) {
            std::fprintf(stderr, "FAIL M6_SUBNORMAL ip=%.17g dvp=%.17g dvg=%.17g\n",
                         e.ip, e.dip_dvp, e.dip_dvg);
            return 1;
        }
    }

    // M8: score = +inf in NMT loop (tiny det ~ 1e-29, huge pin0 ~ 1e200)
    {
        Varimu2KorenParams lin{};
        lin.mu1 = 1.0; lin.ex1 = 1.0; lin.kg1_1 = 0.0; lin.kp1 = 1.0; lin.kvb1 = 0.0;
        lin.mu2 = 1.0; lin.ex2 = 1.0; lin.kg1_2 = 0.0; lin.kp2 = 1.0; lin.kvb2 = 0.0;
        lin.gg = 0.0; lin.xi = 1.0; lin.cg = 1.0; lin.gmin = 1.0; lin.delta_p = 1e-2;
        const double k00 = -1.0 + 1e-14;
        const double k11 = -1.0 + 1e-15;
        const auto res = solveVarimu2KorenNewton(lin, k00, 0.0, 0.0, k11, 1e200, 0.0, 0.0, 0.0, 1e-11, 5);
        if (res.converged || !std::isfinite(res.vp) || !std::isfinite(res.vg)) {
            std::fprintf(stderr, "FAIL M8_INF_SCORE conv=%d vp=%.3e vg=%.3e resid=%.3e\n",
                         res.converged ? 1 : 0, res.vp, res.vg, res.resid);
            return 1;
        }
    }

    // NaN / Inf solver regression tests (guards against std::fmax NaN-swallowing & inf <= inf)
    {
        const double qnan = std::numeric_limits<double>::quiet_NaN();
        const double pinf = std::numeric_limits<double>::infinity();
        const auto r_nan_pin = solveVarimu2KorenNewton(p, 0.0, 0.0, 0.0, 0.0, qnan, 0.0, 0.0, 0.0);
        if (r_nan_pin.converged || !std::isnan(r_nan_pin.resid)) {
            std::fprintf(stderr, "FAIL NAN_PIN conv=%d resid=%.3e\n", r_nan_pin.converged ? 1 : 0, r_nan_pin.resid);
            return 1;
        }
        const auto r_nan_k = solveVarimu2KorenNewton(p, qnan, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0);
        if (r_nan_k.converged || !std::isnan(r_nan_k.resid)) {
            std::fprintf(stderr, "FAIL NAN_K00 conv=%d resid=%.3e\n", r_nan_k.converged ? 1 : 0, r_nan_k.resid);
            return 1;
        }
        const auto r_inf_pin = solveVarimu2KorenNewton(p, 1000.0, 0.0, 0.0, 1000.0, pinf, 0.0, 45.0, 0.0);
        if (r_inf_pin.converged || !std::isnan(r_inf_pin.resid)) {
            std::fprintf(stderr, "FAIL INF_PIN conv=%d resid=%.3e\n", r_inf_pin.converged ? 1 : 0, r_inf_pin.resid);
            return 1;
        }
    }

    std::printf("[CPP GRID] pts=%d max_abs_err=%.3e active_checks=%d max_true_rel_err=%.3e worst=(%s, Vp=%g, Vg=%g)\n",
                n_pts, max_abs_err, n_active, max_true_rel_err, worst_name, worst_vp, worst_vg);
    std::printf("[CPP NEWTON] solves=%d failures=0 worst_iters=%d max_resid=%.3e\n",
                total_solves, worst_iters, max_resid);
    return 0;
}
