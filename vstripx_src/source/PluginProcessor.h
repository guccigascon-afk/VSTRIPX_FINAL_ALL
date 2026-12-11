#pragma once
#include <JuceHeader.h>
#include "Strip.h"

// V-STRIP X: MP573 LINE -> LA502 + MU524 (R3) -> TS500 frozen POST -> G9 SRPP output driver.
// Phase 3: append-only Mix / Polarity / Stereo Link / Ext Sidechain / Quality (Live/HQ/Zero-Latency),
// optional Sidechain bus, UndoManager, A/B comparison, stateVersion=3 migration.
class VsxProcessor final : public juce::AudioProcessor,
                           private juce::AudioProcessorValueTreeState::Listener,
                           private juce::AsyncUpdater {
public:
    VsxProcessor();
    ~VsxProcessor() override;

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
    const juce::String getProgramName(int) override { return "Default"; }
    void changeProgramName(int, const juce::String&) override {}
    void getStateInformation(juce::MemoryBlock&) override;
    void setStateInformation(const void*, int) override;
    juce::AudioProcessorParameter* getBypassParameter() const override;

    // Off-audio-thread UI helpers (Undo/Redo + A/B)
    void toggleAB();
    void copyAB();
    bool isSlotB() const noexcept { return activeSlot == 1; }
    void flushPendingLatencyUpdate() { handleUpdateNowIfNeeded(); }

    juce::UndoManager undoManager;
    juce::AudioProcessorValueTreeState state;
    std::atomic<float> preampVu{-60}, compressGr{0}, outputVu{-60};
    static_assert(std::atomic<float>::is_always_lock_free);

private:
    void parameterChanged(const juce::String& parameterID, float newValue) override;
    void handleAsyncUpdate() override;
    void updateLatencyForQuality(int qual, bool deferToMessageThread);
    void run(juce::AudioBuffer<float>&, bool bypassed);

    vtrc::Engine engine;
    std::array<std::atomic<float>*, vtrc::parameterCount> params{};
    std::atomic<float>* bypass = nullptr;
    std::atomic<bool> pendingSnap{false};
    std::atomic<int> desiredLatency{vtrc::kLatency};
    std::atomic<int> reportedLatency{vtrc::kLatency};
    juce::ValueTree slotA, slotB;
    int activeSlot = 0;
};
