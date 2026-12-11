#include "PluginEditor.h"

namespace {
const juce::Colour kBg{0xff14181e};
const juce::Colour kPanel{0xff1d232c};
const juce::Colour kBorder{0xff2e3746};
const juce::Colour kText{0xffe6ebf2};
const juce::Colour kMuted{0xff8c99ad};
const juce::Colour kAccent{0xff3aa0ff};
const juce::Colour kWarm{0xfff2a93b};
const juce::Colour kHot{0xffe04f4f};
}

VsxMeter::VsxMeter(juce::String labelText, float minVal, float maxVal, bool invertedGr)
    : label(std::move(labelText)), lo(minVal), hi(maxVal), value(invertedGr ? 0.0f : minVal), isGr(invertedGr) {}

void VsxMeter::setValue(float v) noexcept {
    if (!std::isfinite(v)) v = isGr ? 0.0f : lo;
    const float clamped = std::clamp(v, lo, hi);
    if (std::abs(clamped - value) > 0.05f) {
        value = clamped;
        repaint();
    }
}

void VsxMeter::paint(juce::Graphics& g) {
    auto r = getLocalBounds().toFloat();
    g.setColour(juce::Colour(0xff0d1015));
    g.fillRoundedRectangle(r, 4.0f);
    g.setColour(kBorder);
    g.drawRoundedRectangle(r, 4.0f, 1.0f);

    auto bar = r.reduced(6.0f, 18.0f);
    g.setColour(juce::Colour(0xff232a35));
    g.fillRect(bar);

    const float norm = std::clamp((value - lo) / std::max(hi - lo, 1e-3f), 0.0f, 1.0f);
    if (isGr) {
        const float h = bar.getHeight() * norm;
        g.setColour(norm > 0.65f ? kHot : kWarm);
        g.fillRect(bar.getX(), bar.getY(), bar.getWidth(), h);
    } else {
        const float h = bar.getHeight() * norm;
        g.setColour(value > 0.0f ? kHot : (value > -3.0f ? kWarm : juce::Colour(0xff44c77b)));
        g.fillRect(bar.getX(), bar.getBottom() - h, bar.getWidth(), h);
    }

    g.setColour(kMuted);
    g.setFont(juce::FontOptions(10.0f));
    g.drawText(label, r.removeFromTop(16.0f).toNearestInt(), juce::Justification::centred);
    const juce::String valStr = isGr ? juce::String(value, 1) : (value <= lo + 0.1f ? "-inf" : juce::String(value, 1));
    g.setColour(kText);
    g.drawText(valStr, getLocalBounds().removeFromBottom(16), juce::Justification::centred);
}

VsxEditor::VsxEditor(VsxProcessor& processor) : AudioProcessorEditor(&processor), proc(processor) {
    setSize(780, 360);

    setupKnob(gainKnob, gainLabel, "GAIN (dB)");
    setupKnob(compKnob, compLabel, "COMPRESS (%)");
    setupKnob(driveKnob, driveLabel, "DRIVE");
    setupKnob(outputKnob, outputLabel, "OUTPUT (dB)");
    setupCombo(timingBox, timingLabel, "TIMING", vtrc::kTimingNames, 3);
    setupCombo(scBox, scLabel, "SIDE-CHAIN", vtrc::kScNames, 4);

    for (auto* b : {&bypassBtn, &byPreBtn, &byLaBtn, &byMuBtn, &byTapeBtn, &byDrvBtn}) {
        b->setColour(juce::ToggleButton::textColourId, kText);
        b->setColour(juce::ToggleButton::tickColourId, kWarm);
        addAndMakeVisible(*b);
    }
    addAndMakeVisible(preampMeter);
    addAndMakeVisible(grMeter);
    addAndMakeVisible(outputMeter);

    auto& s = proc.state;
    gainAtt   = std::make_unique<SA>(s, vtrc::kId[vtrc::gain], gainKnob);
    compAtt   = std::make_unique<SA>(s, vtrc::kId[vtrc::compression], compKnob);
    driveAtt  = std::make_unique<SA>(s, vtrc::kId[vtrc::drive], driveKnob);
    outputAtt = std::make_unique<SA>(s, vtrc::kId[vtrc::output], outputKnob);
    timingAtt = std::make_unique<CA>(s, vtrc::kId[vtrc::timing], timingBox);
    scAtt     = std::make_unique<CA>(s, vtrc::kId[vtrc::scFilter], scBox);
    bypassAtt = std::make_unique<BA>(s, "bypass", bypassBtn);
    byPreAtt  = std::make_unique<BA>(s, vtrc::kId[vtrc::byMp573], byPreBtn);
    byLaAtt   = std::make_unique<BA>(s, vtrc::kId[vtrc::byLa502], byLaBtn);
    byMuAtt   = std::make_unique<BA>(s, vtrc::kId[vtrc::byMu524], byMuBtn);
    byTapeAtt = std::make_unique<BA>(s, vtrc::kId[vtrc::byTs500], byTapeBtn);
    byDrvAtt  = std::make_unique<BA>(s, vtrc::kId[vtrc::byDriver], byDrvBtn);

    startTimerHz(30);
}

VsxEditor::~VsxEditor() { stopTimer(); }

void VsxEditor::setupKnob(juce::Slider& s, juce::Label& l, const juce::String& text) {
    s.setSliderStyle(juce::Slider::RotaryHorizontalVerticalDrag);
    s.setTextBoxStyle(juce::Slider::TextBoxBelow, false, 64, 18);
    s.setColour(juce::Slider::rotarySliderFillColourId, kAccent);
    s.setColour(juce::Slider::thumbColourId, kText);
    s.setColour(juce::Slider::textBoxTextColourId, kText);
    s.setColour(juce::Slider::textBoxOutlineColourId, kBorder);
    addAndMakeVisible(s);
    l.setText(text, juce::dontSendNotification);
    l.setJustificationType(juce::Justification::centred);
    l.setColour(juce::Label::textColourId, kMuted);
    l.setFont(juce::FontOptions(11.0f));
    addAndMakeVisible(l);
}

void VsxEditor::setupCombo(juce::ComboBox& c, juce::Label& l, const juce::String& text, const char* const* items, int count) {
    for (int i = 0; i < count; ++i) c.addItem(items[i], i + 1);
    c.setColour(juce::ComboBox::backgroundColourId, juce::Colour(0xff0f1318));
    c.setColour(juce::ComboBox::textColourId, kText);
    c.setColour(juce::ComboBox::outlineColourId, kBorder);
    addAndMakeVisible(c);
    l.setText(text, juce::dontSendNotification);
    l.setJustificationType(juce::Justification::centredLeft);
    l.setColour(juce::Label::textColourId, kMuted);
    l.setFont(juce::FontOptions(10.5f));
    addAndMakeVisible(l);
}

void VsxEditor::timerCallback() {
    preampMeter.setValue(proc.preampVu.load(std::memory_order_relaxed));
    grMeter.setValue(proc.compressGr.load(std::memory_order_relaxed));
    outputMeter.setValue(proc.outputVu.load(std::memory_order_relaxed));
}

void VsxEditor::paint(juce::Graphics& g) {
    g.fillAll(kBg);
    auto top = getLocalBounds().removeFromTop(46);
    g.setColour(juce::Colour(0xff10141a));
    g.fillRect(top);
    g.setColour(kBorder);
    g.drawHorizontalLine(top.getBottom() - 1, 0.0f, static_cast<float>(getWidth()));

    g.setColour(kText);
    g.setFont(juce::FontOptions(18.0f, juce::Font::bold));
    g.drawText("V-STRIP X", 16, 6, 160, 22, juce::Justification::centredLeft);
    g.setColour(kMuted);
    g.setFont(juce::FontOptions(11.0f));
    g.drawText("0.1.0-r5   |   MP573  ->  LA502 / MU524  ->  TS500  ->  G9 SRPP", 16, 26, 480, 16, juce::Justification::centredLeft);

    const char* titles[4] = {"1. PREAMP (MP573)", "2. DYNAMICS (LA502 + MU524)", "3. TAPE (TS500)", "4. OUTPUT (G9 SRPP)"};
    const int xs[4] = {12, 198, 456, 608};
    const int ws[4] = {178, 250, 144, 160};
    for (int i = 0; i < 4; ++i) {
        juce::Rectangle<float> card(static_cast<float>(xs[i]), 58.0f, static_cast<float>(ws[i]), 290.0f);
        g.setColour(kPanel);
        g.fillRoundedRectangle(card, 6.0f);
        g.setColour(kBorder);
        g.drawRoundedRectangle(card, 6.0f, 1.0f);
        g.setColour(kAccent);
        g.setFont(juce::FontOptions(11.5f, juce::Font::bold));
        g.drawText(titles[i], xs[i] + 10, 66, ws[i] - 20, 18, juce::Justification::centredLeft);
    }
}

void VsxEditor::resized() {
    bypassBtn.setBounds(getWidth() - 96, 11, 84, 24);

    // 1. PREAMP (x=12, w=178)
    gainLabel.setBounds(22, 92, 100, 16);
    gainKnob.setBounds(22, 110, 100, 110);
    byPreBtn.setBounds(28, 312, 80, 24);
    preampMeter.setBounds(132, 96, 46, 236);

    // 2. DYNAMICS (x=198, w=250)
    compLabel.setBounds(208, 92, 108, 16);
    compKnob.setBounds(208, 110, 108, 110);
    timingLabel.setBounds(210, 228, 160, 14);
    timingBox.setBounds(210, 244, 166, 24);
    scLabel.setBounds(210, 272, 160, 14);
    scBox.setBounds(210, 288, 166, 24);
    byLaBtn.setBounds(210, 318, 80, 22);
    byMuBtn.setBounds(296, 318, 86, 22);
    grMeter.setBounds(388, 96, 48, 236);

    // 3. TAPE (x=456, w=144)
    driveLabel.setBounds(474, 92, 108, 16);
    driveKnob.setBounds(474, 110, 108, 110);
    byTapeBtn.setBounds(486, 312, 84, 24);

    // 4. OUTPUT (x=608, w=160)
    outputLabel.setBounds(614, 92, 94, 16);
    outputKnob.setBounds(614, 110, 94, 110);
    byDrvBtn.setBounds(622, 312, 80, 24);
    outputMeter.setBounds(714, 96, 44, 236);
}
