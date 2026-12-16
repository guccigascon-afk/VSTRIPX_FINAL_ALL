// JUCE wrapper checks (adapted from TGL 1.3.3): parameter set, defaults, state round trip, junk state, mono/stereo,
// no heap in the callback, exact host bypass after 77 samples, generic editor construction (argument "editor").
#define VDL_RT_GUARD_ONLY
#include "rt_guard.h"
#include "PluginProcessor.h"

static juce::RangedAudioParameter* parameter(VsxProcessor& p, const char* id) { return p.state.getParameter(id); }

int main(int argc, char**) {
    juce::ScopedJuceInitialiser_GUI juce;
    // processors on the heap, as in a host: 330 KB each, three or four of them overflow the 1 MB main stack of Windows
    auto pHeap = std::make_unique<VsxProcessor>(); auto& p = *pHeap;
    if (argc > 1) {
        std::unique_ptr<juce::AudioProcessorEditor> editor(p.createEditorIfNeeded());
        if (!editor) return 10;
        std::printf("PASS editor %dx%d\n", editor->getWidth(), editor->getHeight());
        return 0;
    }
    const int latency = p.getLatencySamples();
    if (latency != vtrc::kLatency || p.getParameters().size() != vtrc::parameterCount + 1) return 1;
    for (const auto* id : vtrc::kId)
        if (!parameter(p, id)) return 2;
    if (!p.getBypassParameter()) return 2;
    for (int i = 0; i < vtrc::parameterCount; ++i)
        if (std::abs(parameter(p, vtrc::kId[i])->convertFrom0to1(parameter(p, vtrc::kId[i])->getValue())
                     - vtrc::kDefault[i]) > 1e-4f) return 9;
    parameter(p, "compression")->setValueNotifyingHost(0.4f);
    parameter(p, "scFilter")->setValueNotifyingHost(1.0f);
    parameter(p, "drive")->setValueNotifyingHost(0.7f);
    parameter(p, "gain")->setValueNotifyingHost(0.9f);
    juce::MemoryBlock state;
    p.getStateInformation(state);
    auto cloneHeap = std::make_unique<VsxProcessor>(); auto& clone = *cloneHeap;
    clone.setStateInformation(state.getData(), static_cast<int>(state.getSize()));
    for (const auto* id : vtrc::kId)
        if (parameter(p, id)->getValue() != parameter(clone, id)->getValue()) return 4;
    const unsigned char junk[4]{0, 1, 2, 3};
    clone.setStateInformation(junk, 4);
    if (parameter(clone, "compression")->getValue() != parameter(p, "compression")->getValue()) return 5;

    juce::MidiBuffer midi;
    for (auto set : {juce::AudioChannelSet::mono(), juce::AudioChannelSet::stereo()}) {
        auto layout = p.getBusesLayout();
        layout.inputBuses.set(0, set);
        layout.outputBuses.set(0, set);
        if (!p.setBusesLayout(layout)) return 6;
        for (double rate : {44100.0, 48000.0, 96000.0, 192000.0}) {
            juce::AudioBuffer<float> audio(set.size(), 257);
            p.prepareToPlay(rate, 257);
            bool valid = true;
            armed = true;
            for (int b = 0; b < 60; ++b) {
                for (int c = 0; c < set.size(); ++c)
                    for (int i = 0; i < audio.getNumSamples(); ++i)
                        audio.setSample(c, i, 0.25f * std::sin(0.1f * static_cast<float>(i + b * 257 + c)));
                if (b == 20) parameter(p, "scFilter")->setValueNotifyingHost(0.0f);
                if (b == 30) parameter(p, "timing")->setValueNotifyingHost(0.0f);
                if (b == 35) parameter(p, "quality")->setValue(0.0f); // H1: RT quality automation (Live) must do 0 allocs // H1: quality automation must not call setLatencySamples on RT thread
                if (b == 40) parameter(p, "quality")->setValue(0.5f); // H1: back to HQ with 0 allocs
                if (b == 45) p.reset();   // F16(a): VsxProcessor::reset() MUST do 0 heap allocations
                if (b % 5 == 0) p.processBlockBypassed(audio, midi);
                else p.processBlock(audio, midi);
                for (int c = 0; c < set.size(); ++c)
                    for (int i = 0; i < audio.getNumSamples(); ++i) valid = valid && std::isfinite(audio.getSample(c, i));
            }
            armed = false;
            p.prepareToPlay(rate, 257);
            audio.clear();
            p.processBlockBypassed(audio, midi);
            audio.clear();
            audio.setSample(0, 0, 1);
            p.processBlockBypassed(audio, midi);
            if (!valid || allocations || frees) return 7;
            for (int i = 0; i < audio.getNumSamples(); ++i)
                if (audio.getSample(0, i) != (i == latency ? 1.f : 0.f)) return 8;
            parameter(p, "scFilter")->setValueNotifyingHost(1.0f);
            parameter(p, "timing")->setValueNotifyingHost(1.0f);
        }
    }
    // B8 regression: extra output channels cleared, narrower buffer clamped safely (alloc == 0).
    {
        auto layout = p.getBusesLayout();
        layout.inputBuses.set(0, juce::AudioChannelSet::stereo());
        layout.outputBuses.set(0, juce::AudioChannelSet::stereo());
        if (!p.setBusesLayout(layout)) return 11;
        p.prepareToPlay(48000.0, 128);
        juce::AudioBuffer<float> wide(3, 128);
        wide.clear();
        for (int i = 0; i < 128; ++i) wide.setSample(2, i, 0.5f);
        juce::AudioBuffer<float> narrow(1, 128);
        narrow.clear();
        armed = true;
        p.processBlock(wide, midi);
        p.processBlock(narrow, midi);
        p.reset();
        armed = false;
        if (allocations || frees) return 12;
        for (int i = 0; i < 128; ++i)
            if (wide.getSample(2, i) != 0.0f || !std::isfinite(narrow.getSample(0, i))) return 13;
    }
    // Phase 3: stateVersion=2 (r5) -> stateVersion=3 migration with defaults matching r5
    {
        juce::XmlElement v2("VSX_STATE");
        v2.setAttribute("stateVersion", 2);
        auto addP = [&](const char* id, double val) {
            auto* el = v2.createNewChildElement("PARAM");
            el->setAttribute("id", id);
            el->setAttribute("value", val);
        };
        addP("gain", 3.5);
        addP("compression", 45.0);
        addP("timing", 0.0);
        addP("scFilter", 1.0);
        addP("drive", 6.5);
        addP("output", -2.0);
        addP("byMp573", 0.0); addP("byLa502", 0.0); addP("byMu524", 0.0); addP("byTs500", 0.0); addP("byDriver", 0.0);
        addP("bypass", 0.0);
        juce::MemoryBlock mb;
        juce::AudioProcessor::copyXmlToBinary(v2, mb);

        auto migHeap = std::make_unique<VsxProcessor>(); auto& mig = *migHeap;
        // Dirty Phase 3 params first to prove v2 migration resets them to r5 defaults
        parameter(mig, "mix")->setValueNotifyingHost(0.25f);
        parameter(mig, "polarity")->setValueNotifyingHost(1.0f);
        parameter(mig, "stereoLink")->setValueNotifyingHost(0.0f);
        parameter(mig, "extSidechain")->setValueNotifyingHost(1.0f);
        parameter(mig, "quality")->setValueNotifyingHost(1.0f); // Zero-Latency
        mig.setStateInformation(mb.getData(), static_cast<int>(mb.getSize()));

        auto valOf = [&](const char* id) {
            auto* pr = parameter(mig, id);
            return pr->convertFrom0to1(pr->getValue());
        };
        if (std::abs(valOf("gain") - 3.5f) > 1e-2f ||
            std::abs(valOf("mix") - 100.0f) > 1e-2f ||
            std::abs(valOf("polarity") - 0.0f) > 1e-2f ||
            std::abs(valOf("stereoLink") - 1.0f) > 1e-2f ||
            std::abs(valOf("extSidechain") - 0.0f) > 1e-2f ||
            std::abs(valOf("quality") - 1.0f) > 1e-2f ||
            mig.getLatencySamples() != vtrc::kLatency) {
            std::printf("FAIL v2->v3 state migration mismatch\n");
            return 14;
        }
        // Verify A/B toggle & Live/HQ PDC stability (77 -> 77) vs Zero-Latency (0) via deferred AsyncUpdater
        parameter(mig, "quality")->setValueNotifyingHost(0.0f); // Live
        mig.flushPendingLatencyUpdate();
        if (mig.getLatencySamples() != vtrc::kLatency) return 15;
        parameter(mig, "quality")->setValueNotifyingHost(0.5f); // HQ
        mig.flushPendingLatencyUpdate();
        if (mig.getLatencySamples() != vtrc::kLatency) return 16;
        parameter(mig, "quality")->setValueNotifyingHost(1.0f); // Zero-Latency
        mig.flushPendingLatencyUpdate();
        if (mig.getLatencySamples() != 0) return 17;
        mig.copyAB();
        mig.toggleAB();
        if (!mig.isSlotB()) return 18;
        mig.toggleAB();
        if (mig.isSlotB()) return 19;
    }

    // Phase 3: Optional Sidechain bus enabled + processBlock 0 heap allocs + isNonRealtime() -> HQ
    {
        auto scProcHeap = std::make_unique<VsxProcessor>(); auto& scProc = *scProcHeap;
        auto scLay = scProc.getBusesLayout();
        scLay.inputBuses.set(0, juce::AudioChannelSet::stereo());
        scLay.outputBuses.set(0, juce::AudioChannelSet::stereo());
        scLay.inputBuses.set(1, juce::AudioChannelSet::stereo());
        if (!scProc.setBusesLayout(scLay)) return 20;
        scProc.setNonRealtime(true);
        scProc.prepareToPlay(48000.0, 128);
        if (scProc.getLatencySamples() != vtrc::kLatency) return 21;
        juce::AudioBuffer<float> scBuf(4, 128);
        scBuf.clear();
        for (int i = 0; i < 128; ++i) scBuf.setSample(2, i, 0.5f * std::sin(0.1f * static_cast<float>(i)));
        parameter(scProc, "extSidechain")->setValueNotifyingHost(1.0f);
        parameter(scProc, "compression")->setValueNotifyingHost(1.0f);
        armed = true;
        scProc.processBlock(scBuf, midi);
        armed = false;
        if (allocations || frees) return 22;
    }

    std::printf("PASS callback, state, defaults, reset alloc=0, ch-clamp, bypass %d-sample PDC, alloc %lu / free %lu\n",
                latency, allocations, frees);
    return 0;
}
