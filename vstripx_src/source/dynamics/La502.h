// netlist VTRC-FUSE-R3 33e0be39256d679deea45e703aa3899236374958f98776f2848eb73f745ab9ad
#pragma once
#include "R3Timing.h"
#include "VtrcLa502Constants.h"

namespace vdl_comp {
namespace la = vtrcLa502;

struct OnePole {
    double coefficient = 0, memory = 0;
    void prepare(double rate, double timeConstant) noexcept {
        coefficient = 1 / (1 + 2*rate*timeConstant);
        memory = 0;
    }

    double lowPass(double x) noexcept {
        const double correction = coefficient*(x-memory);
        const double y = memory+correction;
        memory = y+correction;
        return y;
    }

    double highPass(double x) noexcept { return x-lowPass(x); }
};

struct La502Audio {
    // Donor setup steps 1 and 5: RATIO left (3), GAIN min in the rack. The 3 position
    // shorts R3/R4. Stock PEAK P2 and wiper load R19 are still on the pad.
    // B2 takes its control amount from the same electrical wiper position.
    // T1/T2 winding DCR from Sound Skulptor forum topic 19. Core/parasitics UNVERIFIED.
    static constexpr double t1Rp = 2000, t1Rs = 2000, t2Rp = 5, t2Rs = 24;
    static constexpr double t1Dcr = t1Rp*la::T1*la::T1 + t1Rs;
    static constexpr double sourceOhms = la::R2 + parallel(la::R1,t1Dcr);
    static constexpr double t1Open = la::T1*la::R1/(la::R1+t1Dcr);
    static constexpr double t2Zout = (la::R8/7 + t2Rp)*la::T2*la::T2 + t2Rs;
    static constexpr double darkConductance = 1/1e7;  // OC1 proxy, VTL5C3 class.
    static constexpr double shunt = 1/la::R5 + 1/la::P2 + darkConductance;
    static constexpr double denominator = 1+sourceOhms*shunt;
    static constexpr double darkPad = t1Open / denominator;

    // LA502 calibration from the setup guide and resistor ladder. P3 at 0 ohm.
    // Static I_LED to photocell conductance UNVERIFIED. Meter trim maxima anchor this
    // nominal curve. Photocell resistance remains inside the audio pad.
    static constexpr double refVolts = 2.495;
    static constexpr double at3 = refVolts*la::P4/(la::R37+la::P4)/la::R33;
    static constexpr double at20 = refVolts / la::R33;
    static constexpr double excess3 = (1.4125375446227544-1)*denominator/sourceOhms;
    static constexpr double excess20 = 9*denominator/sourceOhms;
    static constexpr double quadratic = (excess20/at20-excess3/at3)/(at20-at3);
    static constexpr double linear = excess3/at3-quadratic*at3;

    static constexpr double kSlowWeight = 0.18611443370685302;  // OC1 memory weight, target-fit (see prepare)
    double litFast = 0, litSlow = 0, attackFast = 0, releaseFast = 0, attackSlow = 0, releaseSlow = 0;
    double pad = darkPad, padDenominator = denominator, peakPosition = 0;

    void prepare(double rate) noexcept {
        // OC1 memory, target-fit layer (UNVERIFIED; OC1 part not marked). 2026-11-26: fitted once to LA-2A published
        // timing, since Sound Skulptor states its LED/LDR was selected for time constants very close to the LA2A
        // (JPK, gearspace LA502T thread). Kept: attack 2.5 ms (VTL5C3 class), static I_LED -> R law (meter anchors).
        // Fit (LED step for 6 dB steady GR, GR in dB): attack63 5 ms (LA502 ATTK label with RC off), 50 % release 60 ms
        // (LA-2A), back to 0.2 dB GR 0.5 s after 0.3 s and 5 s after 20 s of GR (LA-2A 0.5-5 s, "complete" = 0.2 dB).
        // Held out: steady GR unchanged (6.000 dB); 50 % release after 20 s of GR 72 ms (LA-2A ~60 ms). Not independent:
        //   the 5 s full release is a fit target (UA's "1-15 s" wording for the last 50 % is consistent, same quantity).
        // 1.0.0-1.1.3 proxy (35 ms / 60 ms / 250 ms, w 0.2) released 50 % in 23 ms, fully in 0.24 s, no memory after 0.3 s.
        attackFast = -std::expm1(-1/(0.0025*rate));
        releaseFast = -std::expm1(-1/(0.10511575406216482*rate));
        attackSlow = -std::expm1(-1/(0.5683778347874177*rate));
        releaseSlow = -std::expm1(-1/(5.653856704080028*rate));
        litFast = litSlow = 0;
        pad = darkPad;
        padDenominator = denominator;
        peakPosition = 0.;
    }

    void setPeakPosition(double position) noexcept {
        if(position==peakPosition) return;
        peakPosition=position;
        const double lower=position*la::P2;
        const double upper=(1-position)*la::P2;
        const double loadedPot=upper+parallel(lower,la::R19);
        padDenominator=1+sourceOhms*(1/la::R5+1/loadedPot+darkConductance);
        updatePad();
    }

    double darkPadAtPosition() const noexcept { return t1Open/padDenominator; }

    static constexpr double outputGain(double downstreamOhms) noexcept {
        const double load = parallel(la::R17,downstreamOhms);
        return la::T2*load/(load+t2Zout);
    }

    double audio(double input, double transformerGain) const noexcept {
        // Nominal OPA2134 swing proxy, retained ahead of the output transformer.
        return transformerGain*std::clamp(pad*input,-14.5,14.5);
    }

    void light(double cv) noexcept {
        constexpr double maxLedVolts = 12.5; // 14.5 V swing less 2 V LED; OC1 LED UNVERIFIED.
        const double current = std::clamp(cv,0.,maxLedVolts)/la::R33;
        // Smooth the illumination states before applying the steady-state LDR law, so
        // a carrier peak cannot instantly change R_OC and a sustained burst builds memory.
        if (current == litFast && current == litSlow) return;
        litFast += (current-litFast)*(current > litFast ? attackFast : releaseFast);
        litSlow += (current-litSlow)*(current > litSlow ? attackSlow : releaseSlow);
        updatePad();
    }

private:
    void updatePad() noexcept {
        const double light = litFast*(1-kSlowWeight)+litSlow*kSlowWeight;
        pad = t1Open/(padDenominator+sourceOhms*light*(linear+quadratic*light));
    }
};

} // namespace vdl_comp
