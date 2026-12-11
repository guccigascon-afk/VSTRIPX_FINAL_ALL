// V-STRIP X dynamics = VTRC-FUSE-R3 rack (LA502 opto -> MU524, shared CT, Fast/Slow/Auto) with the MU524 cell taken from
// the canonical VDLMU524 Hardware 1.2.1 (netlist MU524-G0 9faf3753, CompModel.h + Mu524Net.h byte copies in ../mu524/).
// Why (DECISIONS_X D3): the TGL 1.3.3 R3 MU524 audio cell (Mu524Channel, ECC189 datasheet triodes) tops out near 13 dB GR
// and gives 10.4 dB at TP6 -8 V (setup-guide note: 20 dB); VDLMU524 DECISIONS rejected that branch (2.0-2.4, "GR ceiling
// ~13 dB"). Canonical cell: TP6 -> GR law calibrated on setup steps 9/10 and the -8 V / -20 dB note, pair law measured on
// NAT R0/R1, T1 core, C6, CV feedthrough, U1.2 clip.
// Kept from R3 (unchanged files ../dynamics/): LA502 audio + LED, B1 sense mux, C15/R18 HPF (released), U3A drive x1.25 fit,
// R3Timing (C16 fast / C36 slow, auto = max), B4 LED inverter, TP6 rail clamp, stereo low-going bus.
// Unit bridge (C): canonical plugin unit = MU524 XLR volts / kMuVfs (+10 dBu peak, IN at 10 as in R3 muLoad);
// node A volts = kAlpha * kMuVfs * a (canonical comment "volts = kA*a" without the detector residual, which R3 muScGain carries).
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include "../dynamics/La502.h"
#include "../dynamics/Mu524Circuit.h"
#include "../dynamics/VtrcRackConstants.h"
namespace mu524c {
#include "../mu524/Mu524Net.h"
#include "../mu524/CompModel.h"
}

namespace vsx {
using CM = mu524c::vdl_comp::CompModel;
using MuCv = mu524c::vdl_comp::Mu524Cv;

struct DynTargets {
    double amount = 0, optoIn = 1, variIn = 1, fastWeight = 0, slowWeight = 0, autoWeight = 1;
};

// Canonical MU524 cell, one channel (CompModel::processFrame body for channel 0 without its own detector; the rack drives TP6).
struct MuCell {
    static constexpr double kMuVfs = MuCv::kVfs;                     // 3.4645 V peak
    static constexpr double kNodeAVolts = MuCv::kAlpha * MuCv::kVfs;
    CM m;
    double nodeA = 0;
    double cvFtScale = 1.0;   // set by Strip when wrapping DynamicsX with kDynPad so CV feedthrough keeps canonical 1x level after makeup
    void prepare(double rate) noexcept { m.prepare(rate); m.setOutputGain(1.0f); nodeA = 0; }
    void resetAudioStates() noexcept {
        m.t1[0].phi = 0;
        m.dx[0] = 0;
        m.dy[0] = 0;
        nodeA = 0;
    }
    void resetAllStates() noexcept {
        resetAudioStates();
        m.G[0] = 0;
        m.tp[0] = 0;
        m.vbias[0] = 0;
        m.fz1[0] = 0;
        m.fz2[0] = 0;
        m.vft[0] = 0;
    }
    double audio(double volts) noexcept {   // MU524 XLR in volts -> XLR out volts (OUT at unity U1.2 gain)
        const double x = volts / kMuVfs;
        const double g = std::exp(-m.G[0]);
        const CM::PairG pg = CM::pairG(m.G[0], g);
        const double e = CM::pairGridV(m.t1[0].process(x), pg) + cvFtScale * CM::kKappa * m.vft[0];
        const double d = m.db * (e - m.dx[0]) + m.da * m.dy[0];
        m.dx[0] = e; m.dy[0] = std::abs(d) < 1e-25 ? 0 : d;
        const double a = g * d;
        nodeA = kNodeAVolts * a;
        return m.outU12(a) * kMuVfs;
    }
    void control(double tp6Abs) noexcept {   // next-sample gain + grid bias feedthrough (canonical 1-sample loop delay)
        m.tp[0] = tp6Abs;
        m.G[0] = m.cv.grDb(tp6Abs) / CM::kNpToDb;
        m.vbias[0] = CM::kVbLin * tp6Abs;
        const double y = m.fb0 * m.vbias[0] + m.fz1[0];
        m.fz1[0] = m.fb1 * m.vbias[0] - m.fa1 * y + m.fz2[0];
        m.fz2[0] = m.fb2 * m.vbias[0] - m.fa2 * y;
        m.vft[0] = std::abs(y) < 1e-25 ? 0 : y;
    }
    double grDb() const noexcept { return CM::kNpToDb * m.G[0]; }
};

constexpr double parallel(double a, double b) noexcept { return a * b / (a + b); }

struct DynamicsX {
    vdl_comp::La502Audio opto;
    MuCell vari;
    vdl_comp::OnePole senseHpf, senseHpfStock;
    double stockWeight = 1;   // X S2: 1 = MU524 SW2A HPF in (C15 -> R18 || R19, ~235 Hz), 0 = released (R18, ~15 Hz)
    vdl_comp::R3Timing<true> timing;
    double previousDrive = 0;
    bool secondPhase = false, halfRate = false;
    double (*sidechain)(void*, double) = nullptr;
    void* sidechainUser = nullptr;
    double w1 = 0, muXlr = 0, sense = 0, scIn = 0, detectorDrive = 0, selectedCt = 0, tp6 = 0, ledVolts = 0;
    double optoWeight = 0, variWeight = 0;
    bool optoIdle = false, variIdle = false, dynIdle = false;

    // R3 values (R3Oracle.h, TGL 1.3.3), unchanged.
    static constexpr double muLoad = vtrcMu524::R1 + vtrcMu524::R2 + parallel(vtrcMu524::P1, vdl_comp::px::kT1Rp + vtrcMu524::R5 / (vtrcMu524::T1 * vtrcMu524::T1));
    static constexpr double optoGainAlone = vdl_comp::La502Audio::outputGain(1e12);
    static constexpr double optoGainLoaded = vdl_comp::La502Audio::outputGain(muLoad);
    static constexpr double muScGain = 1.25 * (1 + vtrcMu524::R22 / vtrcMu524::R20);
    static constexpr double maxTp6 = vdl_comp::px::kRail - vdl_comp::px::kD4Drop;
    // Rack trim after the MU524 XLR (R3 muRackGain role): canonical cell small-signal gain 1 kHz, no GR, measured by
    // tests/cal_mu.cpp -> unity VARI IN vs OUT. CALIBRATION constant.
    static constexpr double muRackGain = 1.0;

    void prepare(double rate, bool use4) noexcept {
        opto.prepare(rate);
        vari.prepare(rate);
        senseHpf.prepare(rate, vtrcMu524::R18 * vtrcMu524::C15);   // MU524 HPF released (R3)
        senseHpfStock.prepare(rate, parallel(vtrcMu524::R18, vtrcMu524::R19) * vtrcMu524::C15);   // HPF in (stock X)
        halfRate = use4 && rate >= 176400;             // R3Realtime / ModelAdapter<.., true>
        timing.prepare(halfRate ? rate * 0.5 : rate);
        previousDrive = 0; secondPhase = false;
        w1 = muXlr = sense = scIn = detectorDrive = selectedCt = tp6 = ledVolts = 0;
        optoWeight = variWeight = 0;
        optoIdle = variIdle = dynIdle = false;
    }
    void resetStates() noexcept {
        opto.litFast = 0; opto.litSlow = 0;
        opto.pad = opto.darkPadAtPosition();
        vari.resetAllStates();
        senseHpf.memory = 0;
        senseHpfStock.memory = 0;
        timing.fast.voltage = 0;
        timing.slow.voltage = 0;
        previousDrive = 0; secondPhase = false;
        w1 = muXlr = sense = scIn = detectorDrive = selectedCt = tp6 = ledVolts = 0;
        optoWeight = variWeight = 0;
        optoIdle = variIdle = dynIdle = false;
    }
    void applyCt(double ct) noexcept {
        if (dynIdle) return;
        selectedCt = ct;
        ledVolts = -vtrcRack::B4 * selectedCt;
        opto.light(ledVolts);
        tp6 = std::clamp(selectedCt, -maxTp6, 0.);
        vari.control(-tp6);
    }
    double processWithoutCv(double input, const DynTargets& s) noexcept {
        optoWeight = s.optoIn; variWeight = s.variIn;
        if (s.optoIn <= 0.0 && s.variIn <= 0.0) {
            dynIdle = true;
            optoIdle = true;
            variIdle = true;
            w1 = input;
            return input;
        }
        if (dynIdle) {
            resetStates();
            optoWeight = s.optoIn; variWeight = s.variIn;
        }
        if (s.optoIn > 0.0) {
            if (optoIdle) {
                opto.litFast = 0; opto.litSlow = 0;
                opto.pad = opto.darkPadAtPosition();
                optoIdle = false;
            }
            opto.setPeakPosition(s.amount);
            const double optoGain = optoGainAlone + s.variIn * (optoGainLoaded - optoGainAlone);
            const double optoXlr = opto.audio(input, optoGain);
            w1 = input + s.optoIn * (optoXlr - input);
        } else {
            optoIdle = true;
            w1 = input;
        }
        if (s.variIn > 0.0) {
            if (variIdle) {
                vari.resetAudioStates();
                variIdle = false;
            }
            muXlr = vari.audio(w1);
        } else {
            variIdle = true;
        }
        const double bypassSense = vtrcRack::B1_BYPASS_GAIN * w1;
        const double activeSense = vtrcRack::B1_ACTIVE_GAIN * vari.nodeA;
        sense = bypassSense + s.variIn * (activeSense - bypassSense);
        if (sidechain) sense = sidechain(sidechainUser, sense);
        scIn = senseHpf.highPass(sense);
        const double stock = senseHpfStock.highPass(sense);   // both run: the switch is a 10 ms crossfade
        scIn += stockWeight * (stock - scIn);
        detectorDrive = std::clamp(scIn * s.amount * muScGain, -vdl_comp::px::kRail, vdl_comp::px::kRail);
        if (halfRate) {
            if (secondPhase) timing.process((std::abs(previousDrive) + std::abs(detectorDrive)) * 0.5, vdl_comp::TimingMode::automatic);
            else previousDrive = detectorDrive;
            secondPhase = !secondPhase;
        } else {
            timing.process(detectorDrive, vdl_comp::TimingMode::automatic);
        }
        return w1 + s.variIn * (muRackGain * muXlr - w1);
    }
    double localCommand(const DynTargets& s) const noexcept {
        const double fast = timing.fast.voltage, slow = timing.slow.voltage;
        return -(s.fastWeight * fast + s.slowWeight * slow + s.autoWeight * std::max(fast, slow));
    }
    double processVolts(double input, const DynTargets& s) noexcept {
        const double out = processWithoutCv(input, s);
        applyCt(localCommand(s));
        return out;
    }
    double meterDb() const noexcept {
        return optoWeight * 20 * std::log10(opto.darkPadAtPosition() / opto.pad) + variWeight * vari.grDb();
    }
};
}
