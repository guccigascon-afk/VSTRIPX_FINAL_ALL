// netlist VTRC-FUSE-R3 33e0be39256d679deea45e703aa3899236374958f98776f2848eb73f745ab9ad
#pragma once

#include "VtrcMu524Constants.h"
#include <algorithm>
#include <array>
#include <cmath>

namespace vdl_comp {

enum class TimingMode { fast, slow, automatic };

inline double selectMagnitude(TimingMode mode, double fast, double slow) noexcept {
    if (mode == TimingMode::fast) return fast;
    if (mode == TimingMode::slow) return slow;
    return std::max(fast, slow);
}

constexpr double parallel(double r1, double r2) noexcept { return r1*r2/(r1+r2); }

// UNVERIFIED 1N914 proxy, identical to the R2 timing fixture at its nominal 27 °C.
inline constexpr double diodeIs = 2.52e-9;
inline constexpr double diodeNVt = 1.75 * 8.617333262145e-5 * 300.15;
inline constexpr double diodeRs = 0.57;

inline double omega(double x) noexcept {
    if (x < -20) return std::exp(x);
    double w = x > 1 ? x - std::log(x) : std::exp(x);
    for (int i = 0; i < 8; ++i) {
        const double residual = w + std::log(w) - x;
        const double scaled = residual / (1 + w);
        const double delta = w * scaled / (1 + 0.5 * scaled / (1 + w));
        w -= delta;
        if (std::abs(delta) <= 2e-14 * (1+w)) break;
    }
    return w;
}

// Solve the two full-wave diode currents against the common resistive Thevenin node.
// Negative MU524 voltages are represented by magnitudes. Each branch has its own RECT node.
template<bool table> struct Rectifier {
    double resistance = 0, totalResistance = 0, offset = 0, currentScale = 0;
    static constexpr int tableSize = 4097;
    static constexpr double tableLow = -23, tableHigh = 330;
    static constexpr double tableScale = (tableSize - 1) / (tableHigh - tableLow);
    static const std::array<double, tableSize>& samples() noexcept {
        static const auto values = [] {
            std::array<double, tableSize> result{};
            for (int i = 0; i < tableSize; ++i) result[i] = omega(tableLow + i/tableScale);
            return result;
        }();
        return values;
    }

    void prepare(double conductance, double sourceResistance) noexcept {
        resistance = 1 / conductance;
        totalResistance = resistance + sourceResistance + diodeRs;
        offset = std::log(diodeIs * totalResistance / diodeNVt)
                 + (sourceResistance + diodeRs)*diodeIs/diodeNVt;
        currentScale = diodeNVt / totalResistance;
        if constexpr (table) curve = samples().data();
    }

    double current(double x) const noexcept {
        if constexpr (table) {
            const double index = (x-tableLow)*tableScale;
            // Below tableLow the diode current changes RECT by less than 5 pV.
            if (index < 0) return 0;
            if (index < tableSize-1) {
                const int i = static_cast<int>(index);
                return currentScale*(curve[i]+(index-i)*(curve[i+1]-curve[i]));
            }
        }
        return currentScale*omega(x);
    }

    double process(double drive, double openCircuit) const noexcept {
        const double base = openCircuit - 2*diodeIs*resistance;
        const double x1 = offset+(drive-base)/diodeNVt;
        const double x2 = offset+(-drive-base)/diodeNVt;
        double i1 = current(x1);
        if (x2 - resistance*i1/diodeNVt < -20)
            return base+resistance*i1;
        double i2 = current(x2-resistance*i1/diodeNVt);
        i1 = current(x1-resistance*i2/diodeNVt);
        i2 = current(x2-resistance*i1/diodeNVt);
        return base+resistance*(i1+i2);
    }

    const double* curve = nullptr;
};

template<bool table> struct TimingBranch {
    Rectifier<table> rectifier;
    double rectScale = 0, stateScale = 0, inputMix = 0, stateMix = 0, voltage = 0;

    void prepare(double rate, double chargeOhms, double rectReturn, double cvReturn,
                 double capacitance, double sourceResistance) noexcept {
        const double capG = rate * capacitance;
        const double chargeG = 1 / chargeOhms;
        const double cvG = capG + cvReturn + chargeG;
        stateMix = capG / cvG;
        inputMix = chargeG / cvG;
        const double rectG = 1 / rectReturn + chargeG * (1 - inputMix);
        rectScale = chargeG * stateMix / rectG;
        stateScale = stateMix;
        rectifier.prepare(rectG, sourceResistance);
        voltage = 0;
    }

    double process(double drive) noexcept {
        if (drive == 0 && voltage == 0) return 0;
        const double rect = rectifier.process(drive, rectScale * voltage);
        voltage = stateScale * voltage + inputMix * rect;
        return voltage;
    }
};

template<bool table> struct R3Timing {
    TimingBranch<table> fast, slow;
    void prepare(double rate, double sourceResistance = 1e-5) noexcept {
        namespace mu = vtrcMu524;
        fast.prepare(rate,parallel(mu::R26,mu::R25),mu::R24,0,mu::C16,sourceResistance);
        slow.prepare(rate,mu::R40,mu::R41+mu::R42,0,mu::C36,sourceResistance);
    }

    double process(double drive, TimingMode mode) noexcept {
        const double magnitude = std::abs(drive);
        const double fastCv = fast.process(magnitude);
        const double slowCv = slow.process(magnitude);
        return selectMagnitude(mode, fastCv, slowCv);
    }
};

} // namespace vdl_comp
