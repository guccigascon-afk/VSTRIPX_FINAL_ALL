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
    : label(std::move(labelText)), lo(minVal), hi(maxVal),
      value(invertedGr ? 0.0f : minVal), peakHold(invertedGr ? 0.0f : minVal), isGr(invertedGr) {}

void VsxMeter::setValue(float v) noexcept {
    if (!std::isfinite(v)) v = isGr ? 0.0f : lo;
    const float clamped = std::clamp(v, lo, hi);
    bool dirty = std::abs(clamped - value) > 0.05f;
    value = clamped;
    if (clamped >= peakHold) {
        peakHold = clamped;
        peakHoldTicks = 30;   // ~1s hold at 30 Hz
        dirty = true;
    } else if (peakHoldTicks > 0) {
        --peakHoldTicks;
    } else if (peakHold > value + 0.05f) {
        peakHold = std::max(value, peakHold - (hi - lo) * 0.025f);
        dirty = true;
    }
    if (dirty) repaint();
}

void VsxMeter::paint(juce::Graphics& g) {
    auto r = getLocalBounds().toFloat();
    g.setColour(juce::Colour(0xff0d1015));
    g.fillRoundedRectangle(r, 4.0f);
    g.setColour(kBorder);
    g.drawRoundedRectangle(r, 4.0f, 1.0f);

    auto barArea = r.reduced(5.0f, 18.0f);
    auto bar = barArea.withTrimmedRight(14.0f);
    g.setColour(juce::Colour(0xff232a35));
    g.fillRect(bar);

    const float span = std::max(hi - lo, 1e-3f);
    const float norm = std::clamp((value - lo) / span, 0.0f, 1.0f);
    const float pkNorm = std::clamp((peakHold - lo) / span, 0.0f, 1.0f);

    if (isGr) {
        const float h = bar.getHeight() * norm;
        g.setColour(norm > 0.65f ? kHot : kWarm);
        g.fillRect(bar.getX(), bar.getY(), bar.getWidth(), h);
        if (pkNorm > 0.01f) {
            const float py = bar.getY() + bar.getHeight() * pkNorm;
            g.setColour(kText);
            g.fillRect(bar.getX(), py - 1.0f, bar.getWidth(), 2.0f);
        }
    } else {
        const float h = bar.getHeight() * norm;
        g.setColour(value > 0.0f ? kHot : (value > -3.0f ? kWarm : juce::Colour(0xff44c77b)));
        g.fillRect(bar.getX(), bar.getBottom() - h, bar.getWidth(), h);
        if (pkNorm > 0.01f) {
            const float py = bar.getBottom() - bar.getHeight() * pkNorm;
            g.setColour(peakHold > 0.0f ? kHot : kText);
            g.fillRect(bar.getX(), py - 1.0f, bar.getWidth(), 2.0f);
        }
    }

    // dB scale ticks
    g.setFont(juce::FontOptions(8.5f));
    const float vuTicks[] = {3.0f, 0.0f, -3.0f, -6.0f, -12.0f, -20.0f};
    const float grTicks[] = {0.0f, 4.0f, 8.0f, 12.0f, 16.0f, 20.0f};
    const float* ticks = isGr ? grTicks : vuTicks;
    for (int i = 0; i < 6; ++i) {
        const float tn = std::clamp((ticks[i] - lo) / span, 0.0f, 1.0f);
        const float ty = isGr ? (bar.getY() + bar.getHeight() * tn) : (bar.getBottom() - bar.getHeight() * tn);
        g.setColour(kBorder);
        g.drawHorizontalLine(static_cast<int>(ty), bar.getRight(), bar.getRight() + 3.0f);
        g.setColour(kMuted);
        g.drawText(juce::String(static_cast<int>(ticks[i])),
                   static_cast<int>(bar.getRight() + 2.0f), static_cast<int>(ty - 5.0f), 14, 10,
                   juce::Justification::centredLeft);
    }

    g.setColour(kMuted);
    g.setFont(juce::FontOptions(9.5f));
    g.drawText(label, r.removeFromTop(16.0f).toNearestInt(), juce::Justification::centred);
    const juce::String valStr = isGr ? juce::String(value, 1) : (value <= lo + 0.1f ? "-inf" : juce::String(value, 1));
    g.setColour(kText);
    g.drawText(valStr, getLocalBounds().removeFromBottom(16), juce::Justification::centred);
}

VsxEditor::VsxEditor(VsxProcessor& processor) : AudioProcessorEditor(&processor), proc(processor) {
    setResizable(true, true);
    setResizeLimits(820, 390, 1280, 680);
    setSize(860, 410);

    setupKnob(gainKnob, gainLabel, "GAIN (dB)");
    setupKnob(compKnob, compLabel, "COMPRESS (%)");
    setupKnob(driveKnob, driveLabel, "DRIVE");
    setupKnob(outputKnob, outputLabel, "OUTPUT (dB)");
    setupKnob(mixKnob, mixLabel, "MIX (%)");
    setupCombo(timingBox, timingLabel, "TIMING", vtrc::kTimingNames, 3);
    setupCombo(scBox, scLabel, "SIDE-CHAIN", vtrc::kScNames, 4);
    setupCombo(qualBox, qualLabel, "QUALITY", vtrc::kQualityNames, 3);

    for (auto* b : {&bypassBtn, &byPreBtn, &byLaBtn, &byMuBtn, &byTapeBtn, &byDrvBtn, &polarityBtn, &linkBtn, &extScBtn}) {
        b->setColour(juce::ToggleButton::textColourId, kText);
        b->setColour(juce::ToggleButton::tickColourId, kWarm);
        addAndMakeVisible(*b);
    }
    for (auto* b : {&undoBtn, &redoBtn, &abBtn, &copyAbBtn}) setupSmallBtn(*b);

    undoBtn.onClick = [this] { proc.undoManager.undo(); };
    redoBtn.onClick = [this] { proc.undoManager.redo(); };
    abBtn.onClick = [this] {
        proc.toggleAB();
        abBtn.setButtonText(proc.isSlotB() ? "B" : "A");
        copyAbBtn.setButtonText(proc.isSlotB() ? "B>A" : "A>B");
    };
    copyAbBtn.onClick = [this] { proc.copyAB(); };

    addAndMakeVisible(preampMeter);
    addAndMakeVisible(grMeter);
    addAndMakeVisible(outputMeter);

    auto& s = proc.state;
    gainAtt     = std::make_unique<SA>(s, vtrc::kId[vtrc::gain], gainKnob);
    compAtt     = std::make_unique<SA>(s, vtrc::kId[vtrc::compression], compKnob);
    driveAtt    = std::make_unique<SA>(s, vtrc::kId[vtrc::drive], driveKnob);
    outputAtt   = std::make_unique<SA>(s, vtrc::kId[vtrc::output], outputKnob);
    mixAtt      = std::make_unique<SA>(s, vtrc::kId[vtrc::mix], mixKnob);
    timingAtt   = std::make_unique<CA>(s, vtrc::kId[vtrc::timing], timingBox);
    scAtt       = std::make_unique<CA>(s, vtrc::kId[vtrc::scFilter], scBox);
    qualAtt     = std::make_unique<CA>(s, vtrc::kId[vtrc::quality], qualBox);
    bypassAtt   = std::make_unique<BA>(s, "bypass", bypassBtn);
    byPreAtt    = std::make_unique<BA>(s, vtrc::kId[vtrc::byMp573], byPreBtn);
    byLaAtt     = std::make_unique<BA>(s, vtrc::kId[vtrc::byLa502], byLaBtn);
    byMuAtt     = std::make_unique<BA>(s, vtrc::kId[vtrc::byMu524], byMuBtn);
    byTapeAtt   = std::make_unique<BA>(s, vtrc::kId[vtrc::byTs500], byTapeBtn);
    byDrvAtt    = std::make_unique<BA>(s, vtrc::kId[vtrc::byDriver], byDrvBtn);
    polarityAtt = std::make_unique<BA>(s, vtrc::kId[vtrc::polarity], polarityBtn);
    linkAtt     = std::make_unique<BA>(s, vtrc::kId[vtrc::stereoLink], linkBtn);
    extScAtt    = std::make_unique<BA>(s, vtrc::kId[vtrc::extSidechain], extScBtn);

    startTimerHz(30);
}

VsxEditor::~VsxEditor() { stopTimer(); }

void VsxEditor::setupKnob(juce::Slider& s, juce::Label& l, const juce::String& text) {
    s.setSliderStyle(juce::Slider::RotaryHorizontalVerticalDrag);
    s.setTextBoxStyle(juce::Slider::TextBoxBelow, false, 60, 17);
    s.setColour(juce::Slider::rotarySliderFillColourId, kAccent);
    s.setColour(juce::Slider::thumbColourId, kText);
    s.setColour(juce::Slider::textBoxTextColourId, kText);
    s.setColour(juce::Slider::textBoxOutlineColourId, kBorder);
    addAndMakeVisible(s);
    l.setText(text, juce::dontSendNotification);
    l.setJustificationType(juce::Justification::centred);
    l.setColour(juce::Label::textColourId, kMuted);
    l.setFont(juce::FontOptions(10.5f));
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
    l.setFont(juce::FontOptions(10.0f));
    addAndMakeVisible(l);
}

void VsxEditor::setupSmallBtn(juce::TextButton& b) {
    b.setColour(juce::TextButton::buttonColourId, kPanel);
    b.setColour(juce::TextButton::textColourOffId, kText);
    addAndMakeVisible(b);
}

void VsxEditor::timerCallback() {
    preampMeter.setValue(proc.preampVu.load(std::memory_order_relaxed));
    grMeter.setValue(proc.compressGr.load(std::memory_order_relaxed));
    outputMeter.setValue(proc.outputVu.load(std::memory_order_relaxed));
    undoBtn.setEnabled(proc.undoManager.canUndo());
    redoBtn.setEnabled(proc.undoManager.canRedo());
}

void VsxEditor::paint(juce::Graphics& g) {
    g.fillAll(kBg);
    const int W = getWidth(), H = getHeight();
    auto top = getLocalBounds().removeFromTop(48);
    g.setColour(juce::Colour(0xff10141a));
    g.fillRect(top);
    g.setColour(kBorder);
    g.drawHorizontalLine(top.getBottom() - 1, 0.0f, static_cast<float>(W));

    g.setColour(kText);
    g.setFont(juce::FontOptions(18.0f, juce::Font::bold));
    g.drawText("V-STRIP X", 14, 6, 130, 22, juce::Justification::centredLeft);
    g.setColour(kMuted);
    g.setFont(juce::FontOptions(10.5f));
    g.drawText("MP573 -> LA502/MU524 -> TS500 -> G9", 14, 27, 260, 15, juce::Justification::centredLeft);

    const int pad = 10, cardY = 58, cardH = H - cardY - 12;
    const int availW = W - pad * 5;
    const int w1 = static_cast<int>(availW * 0.22f);
    const int w2 = static_cast<int>(availW * 0.31f);
    const int w3 = static_cast<int>(availW * 0.17f);
    const int w4 = availW - w1 - w2 - w3;
    const int xs[4] = {pad, pad * 2 + w1, pad * 3 + w1 + w2, pad * 4 + w1 + w2 + w3};
    const int ws[4] = {w1, w2, w3, w4};
    const char* titles[4] = {"1. PREAMP (MP573)", "2. DYNAMICS (LA502 + MU524)", "3. TAPE (TS500)", "4. OUTPUT (G9 SRPP)"};

    for (int i = 0; i < 4; ++i) {
        juce::Rectangle<float> card(static_cast<float>(xs[i]), static_cast<float>(cardY),
                                    static_cast<float>(ws[i]), static_cast<float>(cardH));
        g.setColour(kPanel);
        g.fillRoundedRectangle(card, 6.0f);
        g.setColour(kBorder);
        g.drawRoundedRectangle(card, 6.0f, 1.0f);
        g.setColour(kAccent);
        g.setFont(juce::FontOptions(11.0f, juce::Font::bold));
        g.drawText(titles[i], xs[i] + 10, cardY + 7, ws[i] - 20, 18, juce::Justification::centredLeft);
    }
}

void VsxEditor::resized() {
    const int W = getWidth(), H = getHeight();
    // Top bar controls (right-aligned)
    int rx = W - 12;
    rx -= 80; bypassBtn.setBounds(rx, 12, 80, 24); rx -= 8;
    rx -= 108; qualBox.setBounds(rx, 12, 108, 24);
    qualLabel.setBounds(rx - 52, 12, 50, 24); rx -= 60;
    rx -= 42; copyAbBtn.setBounds(rx, 12, 42, 24); rx -= 4;
    rx -= 30; abBtn.setBounds(rx, 12, 30, 24); rx -= 8;
    rx -= 46; redoBtn.setBounds(rx, 12, 46, 24); rx -= 4;
    rx -= 46; undoBtn.setBounds(rx, 12, 46, 24);

    const int pad = 10, cardY = 58, cardH = H - cardY - 12;
    const int availW = W - pad * 5;
    const int w1 = static_cast<int>(availW * 0.22f);
    const int w2 = static_cast<int>(availW * 0.31f);
    const int w3 = static_cast<int>(availW * 0.17f);
    const int w4 = availW - w1 - w2 - w3;
    const int x1 = pad, x2 = pad * 2 + w1, x3 = pad * 3 + w1 + w2, x4 = pad * 4 + w1 + w2 + w3;
    const int meterW = 54, innerY = cardY + 32, innerH = cardH - 42;

    // 1. PREAMP
    const int c1W = w1 - meterW - 18;
    gainLabel.setBounds(x1 + 8, innerY, c1W, 16);
    gainKnob.setBounds(x1 + 8, innerY + 18, c1W, std::min(116, innerH - 74));
    polarityBtn.setBounds(x1 + 10, cardY + cardH - 56, c1W, 22);
    byPreBtn.setBounds(x1 + 10, cardY + cardH - 30, c1W, 22);
    preampMeter.setBounds(x1 + w1 - meterW - 8, innerY, meterW, innerH);

    // 2. DYNAMICS
    const int c2W = w2 - meterW - 18;
    compLabel.setBounds(x2 + 8, innerY, c2W, 16);
    compKnob.setBounds(x2 + 8, innerY + 18, c2W, std::min(106, innerH - 134));
    const int rowY = innerY + 18 + std::min(106, innerH - 134) + 6;
    timingLabel.setBounds(x2 + 10, rowY, c2W, 14);
    timingBox.setBounds(x2 + 10, rowY + 15, c2W, 22);
    scLabel.setBounds(x2 + 10, rowY + 41, c2W, 14);
    scBox.setBounds(x2 + 10, rowY + 56, c2W, 22);
    const int half2 = c2W / 2;
    linkBtn.setBounds(x2 + 10, cardY + cardH - 56, half2, 22);
    extScBtn.setBounds(x2 + 10 + half2, cardY + cardH - 56, half2, 22);
    byLaBtn.setBounds(x2 + 10, cardY + cardH - 30, half2, 22);
    byMuBtn.setBounds(x2 + 10 + half2, cardY + cardH - 30, half2, 22);
    grMeter.setBounds(x2 + w2 - meterW - 8, innerY, meterW, innerH);

    // 3. TAPE
    driveLabel.setBounds(x3 + 8, innerY, w3 - 16, 16);
    driveKnob.setBounds(x3 + 8, innerY + 18, w3 - 16, std::min(116, innerH - 54));
    byTapeBtn.setBounds(x3 + 12, cardY + cardH - 30, w3 - 24, 22);

    // 4. OUTPUT + MIX
    const int c4W = w4 - meterW - 18;
    const int knobH = std::min(108, (innerH - 58) / 2);
    outputLabel.setBounds(x4 + 8, innerY, c4W, 15);
    outputKnob.setBounds(x4 + 8, innerY + 16, c4W, knobH);
    mixLabel.setBounds(x4 + 8, innerY + 20 + knobH, c4W, 15);
    mixKnob.setBounds(x4 + 8, innerY + 36 + knobH, c4W, knobH);
    byDrvBtn.setBounds(x4 + 10, cardY + cardH - 30, c4W, 22);
    outputMeter.setBounds(x4 + w4 - meterW - 8, innerY, meterW, innerH);
}
