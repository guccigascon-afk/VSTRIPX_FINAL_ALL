#pragma once
#include <JuceHeader.h>
#include "Strip.h"

// V-STRIP X 0.1.0: MP573 LINE -> LA502 + MU524 (R3) -> TS500 frozen POST -> TGL output driver.
// Generic editor (no skin yet); plan v4.1 LOCK controls only.
class VsxProcessor final : public juce::AudioProcessor {
public:
    VsxProcessor();
    void prepareToPlay(double, int) override;
    void releaseResources() override {}
    void reset() override;
    void processBlock(juce::AudioBuffer<float>&, juce::MidiBuffer&) override;
    void processBlockBypassed(juce::AudioBuffer<float>&, juce::MidiBuffer&) override;
    bool isBusesLayoutSupported(const BusesLayout&) const override;

    const juce::String getName() const override { return JucePlugin_Name; }
    bool acceptsMidi() const override { return false; }
    bool producesMidi() const override { return false; }
    double getTailLengthSeconds() const override { return 1.0; }
    bool hasEditor() const override { return true; }
    juce::AudioProcessorEditor* createEditor() override;
    int getNumPrograms() override { return 1; }
    int getCurrentProgram() override { return 0; }
    void setCurrentProgram(int) override {}
    const juce::String getProgramName(int) override { return "Default"; }   // VST3 validator: program needs a name
    void changeProgramName(int, const juce::String&) override {}
    void getStateInformation(juce::MemoryBlock&) override;
    void setStateInformation(const void*, int) override;
    juce::AudioProcessorParameter* getBypassParameter() const override;

    juce::AudioProcessorValueTreeState state;
    std::atomic<float> preampVu{-60}, compressGr{0}, outputVu{-60};
    static_assert(std::atomic<float>::is_always_lock_free);

private:
    void run(juce::AudioBuffer<float>&, bool bypassed);
    vtrc::Engine engine;
    std::array<std::atomic<float>*, vtrc::parameterCount> params{};
    std::atomic<float>* bypass = nullptr;
    std::atomic<bool> pendingSnap{false};
};
