#pragma once
#include <JuceHeader.h>
#include "PluginProcessor.h"

class VsxMeter final : public juce::Component {
public:
    VsxMeter(juce::String labelText, float minVal, float maxVal, bool invertedGr = false);
    void setValue(float v) noexcept;
    void paint(juce::Graphics& g) override;

private:
    juce::String label;
    float lo = -20.0f, hi = 3.0f, value = -60.0f;
    float peakHold = -60.0f;
    int peakHoldTicks = 0;
    bool isGr = false;
};

class VsxEditor final : public juce::AudioProcessorEditor, private juce::Timer {
public:
    explicit VsxEditor(VsxProcessor& processor);
    ~VsxEditor() override;

    void paint(juce::Graphics& g) override;
    void resized() override;

private:
    void timerCallback() override;
    void setupKnob(juce::Slider& s, juce::Label& l, const juce::String& text);
    void setupCombo(juce::ComboBox& c, juce::Label& l, const juce::String& text, const char* const* items, int count);
    void setupSmallBtn(juce::TextButton& b);

    VsxProcessor& proc;

    juce::Slider gainKnob, compKnob, driveKnob, outputKnob, mixKnob;
    juce::Label gainLabel, compLabel, driveLabel, outputLabel, mixLabel, timingLabel, scLabel, qualLabel;
    juce::ComboBox timingBox, scBox, qualBox;
    juce::ToggleButton bypassBtn{"BYPASS"}, byPreBtn{"Byp"}, byLaBtn{"Byp LA"}, byMuBtn{"Byp MU"}, byTapeBtn{"Byp"}, byDrvBtn{"Byp"};
    juce::ToggleButton polarityBtn{"Pol 180"}, linkBtn{"Link"}, extScBtn{"Ext SC"};
    juce::TextButton undoBtn{"Undo"}, redoBtn{"Redo"}, abBtn{"A"}, copyAbBtn{"A>B"};

    VsxMeter preampMeter{"PRE VU", -20.0f, 3.0f, false};
    VsxMeter grMeter{"GR dB", 0.0f, 20.0f, true};
    VsxMeter outputMeter{"OUT VU", -20.0f, 3.0f, false};

    using SA = juce::AudioProcessorValueTreeState::SliderAttachment;
    using CA = juce::AudioProcessorValueTreeState::ComboBoxAttachment;
    using BA = juce::AudioProcessorValueTreeState::ButtonAttachment;

    std::unique_ptr<SA> gainAtt, compAtt, driveAtt, outputAtt, mixAtt;
    std::unique_ptr<CA> timingAtt, scAtt, qualAtt;
    std::unique_ptr<BA> bypassAtt, byPreAtt, byLaAtt, byMuAtt, byTapeAtt, byDrvAtt;
    std::unique_ptr<BA> polarityAtt, linkAtt, extScAtt;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(VsxEditor)
};
