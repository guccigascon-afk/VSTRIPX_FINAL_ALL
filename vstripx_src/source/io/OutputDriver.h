// VTRC-IO-R1 d53e851e. Gyraf G9 SRPP, Koren 12AU7 proxy, trapezoidal companions.
// LL5402 magnetizing inductance (not in netlist): kPrimaryL = 12 H across the series primaries, forum measurement
//   (groupdiy.com/goto/post?id=876108: "measured the series-connected 5402 primaries to around 12H"; author taken as
//   gyraf from the post order, not confirmed) [F, UNVERIFIED].
//   Lundahl's data sheet gives no Lp (only >800 ohm at 50 Hz, +20 dBu). Linear inductance; no core loss or saturation data.
//   Held-out: gyraf reports a -3 dB point of 22-28 Hz for SRPP + LL5402 (6922 SRPP, not 12AU7); this model: about 19.5 Hz.
// 1.1.5 core (target-fit layer, SUBSTITUTE, UNVERIFIED vs LL5402): LL5402 core data NOT AVAILABLE (Lundahl THD is with a
//   -15 ohm mixed-feedback drive, residual source unstated). Builder substitute: Sowter 8940 (cathode-follower line out,
//   DCR 58/10 ohm, 25 H, 3:1), data sheet THD at 50 Hz, 40 ohm source, 600 ohm: 0.05 % at +20 dBu, 0.5 % at +28 dBu.
//   Kept: the LL5402 linear part above. Added: i_m = phi/Lm (1 + (phi/kCoreFlux)^2), phi = primary flux, fitted once to
//   0.05 % @ +20 dBu in that fixture (tools/fit_core.py). Held out: +28 dBu -> 0.315 % (-4.0 dB vs 0.5 %, PASS <= 6 dB).
//   Cross-check: +22 dBu -> 0.079 % (LL5402 sheet 0.1 % with its own drive). kCoreFlux = 0 switches the core off (= 1.1.4).
//   The excess current phi^3/(Lm kCoreFlux^2) is applied explicitly from the predicted flux (fixture: same THD to 4 digits).
#pragma once

#include "OutputConstants.h"
#include "Table.h"

namespace vtrc {
struct OutputDriver {
    // Koren, Improved Vacuum-Tube Models for SPICE, table 1 (12AU7).
    static constexpr double mu = 21.5, ex = 1.3, kg1 = 1180, kp = 84, kvb = 300;
    static constexpr double ratio = vtrcOutput::TR2;
    static constexpr double load = 1 / (1 / vtrcOutput::R32 + 1 / vtrcOutput::R44 + 1 / vtrcOutput::RL);
    static constexpr double seriesR = vtrcOutput::RP + (vtrcOutput::RS + load) / (ratio * ratio);
    static constexpr double kPrimaryL = 12.0;
    static constexpr double kCoreFlux = 0.2547367300589913;    // V*s at the series primaries [SUBSTITUTE fit]
    static constexpr double reflectedR = (vtrcOutput::RS + load) / (ratio * ratio);
    double current(double grid, double plate, double& gm, double& gp) const noexcept {
        const double inverse = 1 / std::sqrt(kvb + plate * plate);
        const double a = kp * (1 / mu + grid * inverse);
        if (plate <= 0 || a < -30) { gm = gp = 0; return 0; }
        double s, ds, p, dp;
        if (a < 50) curve->shape.eval(a, s, ds);
        else { s = std::pow(a, ex); ds = ex * s / a; }
        if (plate >= 1 && plate < 257) curve->power.eval(plate, p, dp);
        else { p = std::pow(plate, ex); dp = ex * p / plate; }
        const double scale = curve->scale;
        gm = scale * p * ds * kp * inverse;
        gp = scale * dp * s - gm * grid * plate * inverse * inverse;
        return scale * s * p;
    }

    // Eliminate R30 and the bottom cathode companion; solve bottom current and upper cathode voltage.
    bool solve(double grid, double cathodeMemory, double cathodeR,
               double loadMemory, double conductance) noexcept {
        for (int iteration = 0; iteration < 16; ++iteration) {
            double gb, pb, gt, pt;
            const double k = cathodeMemory + cathodeR * ia;
            const double bottom = current(grid - k, plate - vtrcOutput::R30 * ia - k, gb, pb);
            const double top = current(-vtrcOutput::R30 * ia, vtrcOutput::VHT - plate, gt, pt);
            const double f = ia - bottom;
            const double h = top - ia - conductance * (plate - loadMemory);
            if (std::max(std::abs(f), std::abs(h)) < 1e-10) return true;
            const double a = 1 + gb * cathodeR + pb * (vtrcOutput::R30 + cathodeR);
            const double b = -pb;
            const double c = -gt * vtrcOutput::R30 - 1;
            const double d = -pt - conductance;
            const double determinant = a * d - b * c;
            if (std::abs(determinant) < 1e-12 || !std::isfinite(determinant)) return false;
            const double dv = (c * f - a * h) / determinant;
            const double di = (b * h - d * f) / determinant;
            const double step = 1 / std::max({1., std::abs(dv) / 40, std::abs(di) / .006});
            plate = std::clamp(plate + step * dv, 0., vtrcOutput::VHT);
            ia = std::max(0., ia + step * di);
            if (std::abs(dv) < .001 && std::abs(di) < 1e-7) return true;
        }
        return false;
    }

    void prepare(double rate) noexcept {
        curve = &tables();
        ia = .003;
        plate = vtrcOutput::VHT * .5;
        solve(0, 0, vtrcOutput::R29, 0, 0);
        biasCurrent = ia;
        biasPlate = plate;
        const double k = vtrcOutput::R29 * ia;
        double gb, pb, gt, pt;
        current(-k, plate - vtrcOutput::R30 * ia - k, gb, pb);
        current(-vtrcOutput::R30 * ia, vtrcOutput::VHT - plate, gt, pt);
        const double a = 1 + pb * vtrcOutput::R30;
        const double c = -1 - gt * vtrcOutput::R30;
        const double d = -pt - 1 / seriesR;
        const double slope = c * gb / (c * pb + a * d) * load / (ratio * seriesR);
        inputGain = 1 / slope;  // small-signal midband line-up, no gain after the transformer
        inputHp = 1 / (1 + 2 * rate * (vtrcOutput::R28 + vtrcOutput::R45) * vtrcOutput::C10);
        capacitiveK = 2 * rate * (vtrcOutput::C11 + vtrcOutput::C12);
        cathodeR = 1 / (capacitiveK + 1 / vtrcOutput::R29);
        capacitiveOutR = 1 / (2 * rate * vtrcOutput::C13);
        inductiveR = 2 * rate * vtrcOutput::LS / (ratio * ratio);
        magnetizingR = 2 * rate * kPrimaryL;
        step = 1 / rate;
        branchR = reflectedR + inductiveR;
        parallelR = magnetizingR * branchR / (magnetizingR + branchR);
        conductance = 1 / (vtrcOutput::RP + capacitiveOutR + parallelR);
        reset();
    }

    void reset() noexcept {
        ia = biasCurrent; plate = biasPlate;
        cathodeState = capacitiveK * vtrcOutput::R29 * ia;
        capState = plate;
        inductorState = magnetizingState = gridState = 0.;
        flux = lastNode = 0.;
    }

    double process(double input) noexcept {
        const double driven = input * inputGain;
        const double change = inputHp * (driven - gridState);
        const double grid = (driven - (gridState + change)) * vtrcOutput::R28 / (vtrcOutput::R28 + vtrcOutput::R45);
        // Node after RP: Lm companion || (leakage + reflected load) companion, as one Thevenin source.
        double excess = 0;
        if (kCoreFlux > 0) {
            const double predicted = flux + step * lastNode, u = predicted / kCoreFlux;
            excess = std::clamp(predicted * u * u / kPrimaryL, -0.05, 0.05);
        }
        const double nodeMemory = (magnetizingState * branchR + inductorState * magnetizingR) / (magnetizingR + branchR)
                                - parallelR * excess;
        const double loadMemory = capState + nodeMemory;
        if (!solve(grid, cathodeState * cathodeR, cathodeR, loadMemory, conductance)) {
            // A bounded monotone fallback handles out-of-range transient predictors.
            double lo = 0;
            double hi = .06;
            for (int n = 0; n < 34; ++n) {
                ia = (lo + hi) * .5;
                double lower = -vtrcOutput::VHT, upper = 2 * vtrcOutput::VHT;
                for (int j = 0; j < 30; ++j) {
                    plate = (lower + upper) * .5;
                    double gm, gp;
                    if (current(-vtrcOutput::R30 * ia, vtrcOutput::VHT - plate, gm, gp)
                          > ia + conductance * (plate - loadMemory)) lower = plate;
                    else upper = plate;
                }
                const double k = (cathodeState + ia) * cathodeR;
                double gm, gp;
                if (current(grid - k, plate - vtrcOutput::R30 * ia - k, gm, gp) > ia) lo = ia;
                else hi = ia;
            }
        }
        const double loadCurrent = conductance * (plate - loadMemory);
        gridState += 2 * change;
        cathodeState = 2 * capacitiveK * (cathodeState + ia) * cathodeR - cathodeState;
        const double node = parallelR * loadCurrent + nodeMemory;
        lastNode = node;
        const double branchCurrent = (node - inductorState) / branchR;
        const double magnetizingCurrent = (node - magnetizingState) / magnetizingR;
        capState += 2 * capacitiveOutR * loadCurrent;
        inductorState = -2 * inductiveR * branchCurrent - inductorState;
        magnetizingState = -2 * magnetizingR * magnetizingCurrent - magnetizingState;
        flux = kPrimaryL * magnetizingCurrent;   // the linear companion carries phi/Lm (no separate integrator, no drift)
        const double output = -branchCurrent * load / ratio;  // secondary polarity via SW4
        if (!std::isfinite(output) || std::abs(plate) > 2 * vtrcOutput::VHT) { reset(); return 0; }
        return output;
    }

    double inputGain = 1, ia = 0, plate = 0;
private:
    struct Tables {
        mp566::Table<1280> shape;
        mp566::Table<1024> power;
        const double scale = 2 / (kg1 * std::pow(kp, ex));
        Tables() noexcept {
            shape.fill(-30, 50, [](double a, double& f, double& d) {
                const double e = std::exp(-std::abs(a));
                const double sp = std::max(a, 0.) + std::log1p(e);
                f = std::pow(sp, ex);
                d = ex * f / sp * (a >= 0 ? 1 / (1 + e) : e / (1 + e));
            });
            power.fill(1, 257, [](double x, double& f, double& d) {
                f = std::pow(x, ex);
                d = ex * f / x;
            });
        }
    };
    static const Tables& tables() noexcept { static const Tables value; return value; }

    const Tables* curve = nullptr;
    double biasCurrent = 0, biasPlate = 0;
    double inputHp = 0, capacitiveK = 0, cathodeR = 0, capacitiveOutR = 0, inductiveR = 0, conductance = 0;
    double magnetizingR = 0, branchR = 0, parallelR = 0, step = 0, flux = 0, lastNode = 0;
    double cathodeState = 0, capState = 0, inductorState = 0, magnetizingState = 0, gridState = 0;
};
}
