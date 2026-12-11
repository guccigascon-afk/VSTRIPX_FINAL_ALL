#include "PluginProcessor.h"
#include "PluginEditor.h"

namespace {
juce::StringArray names(const char* const* list, int count) {
    juce::StringArray result;
    for (int i = 0; i < count; ++i) result.add(list[i]);
    return result;
}

juce::AudioProcessorValueTreeState::ParameterLayout layout() {
    using namespace vtrc;
    juce::AudioProcessorValueTreeState::ParameterLayout result;
    const auto id = [](int i) { return juce::ParameterID{kId[i], 1}; };
    for (int i = 0; i < parameterCount; ++i) {
        switch (i) {
            case timing:
                result.add(std::make_unique<juce::AudioParameterChoice>(id(i), kName[i], names(kTimingNames, 3),
                                                                        static_cast<int>(kDefault[i])));
                break;
            case scFilter:
                result.add(std::make_unique<juce::AudioParameterChoice>(id(i), kName[i], names(kScNames, 4),
                                                                        static_cast<int>(kDefault[i])));
                break;
            case quality:
                result.add(std::make_unique<juce::AudioParameterChoice>(id(i), kName[i], names(kQualityNames, 3),
                                                                        static_cast<int>(kDefault[i])));
                break;
            case byMp573: case byLa502: case byMu524: case byTs500: case byDriver:
            case polarity: case stereoLink: case extSidechain:
                result.add(std::make_unique<juce::AudioParameterBool>(id(i), kName[i], kDefault[i] >= 0.5f));
                break;
            default: {
                const char* label = (i == compression || i == mix) ? "%" : i == drive ? "" : "dB";
                result.add(std::make_unique<juce::AudioParameterFloat>(id(i), kName[i],
                    juce::NormalisableRange<float>(kMin[i], kMax[i], kStep[i]), kDefault[i],
                    juce::AudioParameterFloatAttributes().withLabel(label)));
            }
        }
    }
    result.add(std::make_unique<juce::AudioParameterBool>(juce::ParameterID{"bypass", 1}, "Bypass", false));
    return result;
}

void ensureParamInXml(juce::XmlElement& xml, const char* id, float defaultVal) {
    for (auto* child : xml.getChildWithTagNameIterator("PARAM")) {
        if (child->getStringAttribute("id") == id) return;
    }
    auto* el = xml.createNewChildElement("PARAM");
    el->setAttribute("id", id);
    el->setAttribute("value", static_cast<double>(defaultVal));
}
}

VsxProcessor::VsxProcessor()
    : AudioProcessor(BusesProperties()
                         .withInput("Input", juce::AudioChannelSet::stereo(), true)
                         .withOutput("Output", juce::AudioChannelSet::stereo(), true)
                         .withInput("Sidechain", juce::AudioChannelSet::stereo(), false)),
      state(*this, &undoManager, "VSX_STATE", layout()) {
    for (int i = 0; i < vtrc::parameterCount; ++i) params[i] = state.getRawParameterValue(vtrc::kId[i]);
    bypass = state.getRawParameterValue("bypass");
    state.addParameterListener(vtrc::kId[vtrc::quality], this);
    reportedLatency.store(vtrc::kLatency, std::memory_order_relaxed);
    setLatencySamples(vtrc::kLatency);
    slotA = state.copyState();
    slotB = state.copyState();
}

VsxProcessor::~VsxProcessor() {
    cancelPendingUpdate();
    state.removeParameterListener(vtrc::kId[vtrc::quality], this);
}

void VsxProcessor::parameterChanged(const juce::String& parameterID, float newValue) {
    if (parameterID == vtrc::kId[vtrc::quality]) {
        const int q = std::clamp(static_cast<int>(newValue + 0.5f),
                                 static_cast<int>(vtrc::qualityLive),
                                 static_cast<int>(vtrc::qualityZeroLatency));
        const int effQ = isNonRealtime() ? static_cast<int>(vtrc::qualityHq) : q;
        updateLatencyForQuality(effQ, true);
    }
}

void VsxProcessor::handleAsyncUpdate() {
    const int want = desiredLatency.load(std::memory_order_acquire);
    if (reportedLatency.exchange(want, std::memory_order_acq_rel) != want) {
        setLatencySamples(want);
    }
}

void VsxProcessor::updateLatencyForQuality(int qual, bool deferToMessageThread) {
    const int want = vtrc::Engine::latencyForQuality(qual);
    desiredLatency.store(want, std::memory_order_release);
    if (deferToMessageThread) {
        if (reportedLatency.load(std::memory_order_acquire) != want)
            triggerAsyncUpdate();
    } else if (reportedLatency.exchange(want, std::memory_order_acq_rel) != want) {
        setLatencySamples(want);
    }
}

void VsxProcessor::prepareToPlay(double rate, int) {
    const int q = std::clamp(static_cast<int>(params[vtrc::quality]->load(std::memory_order_relaxed) + 0.5f),
                             static_cast<int>(vtrc::qualityLive),
                             static_cast<int>(vtrc::qualityZeroLatency));
    const int effQ = isNonRealtime() ? static_cast<int>(vtrc::qualityHq) : q;
    engine.prepare(rate, params[vtrc::gain]->load(std::memory_order_relaxed), effQ);
    updateLatencyForQuality(effQ, false);
}

void VsxProcessor::reset() {
    engine.resetRealtime();
}

bool VsxProcessor::isBusesLayoutSupported(const BusesLayout& buses) const {
    const auto mainIn = buses.getMainInputChannelSet();
    const auto mainOut = buses.getMainOutputChannelSet();
    if (buses.outputBuses.size() != 1) return false;
    if (buses.inputBuses.size() < 1 || buses.inputBuses.size() > 2) return false;
    if (mainIn != mainOut) return false;
    if (mainIn != juce::AudioChannelSet::mono() && mainIn != juce::AudioChannelSet::stereo()) return false;
    if (buses.inputBuses.size() == 2) {
        const auto sc = buses.getChannelSet(true, 1);
        if (!sc.isDisabled() && sc != juce::AudioChannelSet::mono() && sc != juce::AudioChannelSet::stereo())
            return false;
    }
    return true;
}

void VsxProcessor::processBlock(juce::AudioBuffer<float>& buffer, juce::MidiBuffer&) {
    run(buffer, bypass->load(std::memory_order_relaxed) >= 0.5f);
}

void VsxProcessor::processBlockBypassed(juce::AudioBuffer<float>& buffer, juce::MidiBuffer&) { run(buffer, true); }

void VsxProcessor::run(juce::AudioBuffer<float>& buffer, bool bypassed) {
    const int numSamples = buffer.getNumSamples();
    if (numSamples == 0) return;
    juce::ScopedNoDenormals noDenormals;
    if (pendingSnap.exchange(false, std::memory_order_acq_rel))
        engine.requestSnap();

    const int mainCh = std::min(getMainBusNumInputChannels(), buffer.getNumChannels());
    const float* const* scPtrs = nullptr;
    int scCh = 0;
    if (getBusCount(true) > 1) {
        if (const auto* scBus = getBus(true, 1); scBus != nullptr && scBus->isEnabled()) {
            const int scOffset = getChannelIndexInProcessBlockBuffer(true, 1, 0);
            const int nSc = scBus->getNumberOfChannels();
            if (nSc > 0 && scOffset >= 0 && scOffset + nSc <= buffer.getNumChannels()) {
                scPtrs = buffer.getArrayOfReadPointers() + scOffset;
                scCh = nSc;
            }
        }
    }

    float values[vtrc::parameterCount];
    for (int i = 0; i < vtrc::parameterCount; ++i) values[i] = params[i]->load(std::memory_order_relaxed);
    if (isNonRealtime())
        values[vtrc::quality] = static_cast<float>(vtrc::qualityHq);
    const int effQ = std::clamp(static_cast<int>(values[vtrc::quality] + 0.5f),
                                static_cast<int>(vtrc::qualityLive),
                                static_cast<int>(vtrc::qualityZeroLatency));
    if (desiredLatency.load(std::memory_order_relaxed) != vtrc::Engine::latencyForQuality(effQ))
        updateLatencyForQuality(effQ, true);

    const auto m = engine.process(buffer.getArrayOfWritePointers(), mainCh,
                                  numSamples, values, bypassed, scPtrs, scCh);

    const int outCh = std::min(getMainBusNumOutputChannels(), buffer.getNumChannels());
    for (int ch = mainCh; ch < outCh; ++ch)
        buffer.clear(ch, 0, numSamples);
    // Also clear any stray channels beyond main+sidechain if a host passes an oversized buffer
    const int usedCh = std::max(outCh, scCh > 0 ? getChannelIndexInProcessBlockBuffer(true, 1, 0) + scCh : mainCh);
    for (int ch = usedCh; ch < buffer.getNumChannels(); ++ch)
        buffer.clear(ch, 0, numSamples);

    preampVu.store(m.preampVu, std::memory_order_relaxed);
    compressGr.store(m.compressGr, std::memory_order_relaxed);
    outputVu.store(m.outputVu, std::memory_order_relaxed);
}

juce::AudioProcessorEditor* VsxProcessor::createEditor() { return new VsxEditor(*this); }

void VsxProcessor::getStateInformation(juce::MemoryBlock& dest) {
    if (auto xml = state.copyState().createXml()) {
        xml->setAttribute("stateVersion", 3);
        copyXmlToBinary(*xml, dest);
    }
}

void VsxProcessor::setStateInformation(const void* data, int size) {
    if (auto xml = getXmlFromBinary(data, size); xml && xml->hasTagName(state.state.getType())) {
        const int ver = xml->getIntAttribute("stateVersion", 1);
        if (ver <= 2) {
            // Migrate r5 (stateVersion <= 2) cleanly with defaults matching r5 behavior verbatim.
            ensureParamInXml(*xml, vtrc::kId[vtrc::mix], vtrc::kDefault[vtrc::mix]);
            ensureParamInXml(*xml, vtrc::kId[vtrc::polarity], vtrc::kDefault[vtrc::polarity]);
            ensureParamInXml(*xml, vtrc::kId[vtrc::stereoLink], vtrc::kDefault[vtrc::stereoLink]);
            ensureParamInXml(*xml, vtrc::kId[vtrc::extSidechain], vtrc::kDefault[vtrc::extSidechain]);
            ensureParamInXml(*xml, vtrc::kId[vtrc::quality], vtrc::kDefault[vtrc::quality]);
            xml->setAttribute("stateVersion", 3);
        }
        state.replaceState(juce::ValueTree::fromXml(*xml));
        const int q = std::clamp(static_cast<int>(params[vtrc::quality]->load(std::memory_order_relaxed) + 0.5f),
                                 static_cast<int>(vtrc::qualityLive),
                                 static_cast<int>(vtrc::qualityZeroLatency));
        const int effQ = isNonRealtime() ? static_cast<int>(vtrc::qualityHq) : q;
        updateLatencyForQuality(effQ, false);
        pendingSnap.store(true, std::memory_order_release);
    }
}

void VsxProcessor::toggleAB() {
    if (activeSlot == 0) {
        slotA = state.copyState();
        activeSlot = 1;
        state.replaceState(slotB.createCopy());
    } else {
        slotB = state.copyState();
        activeSlot = 0;
        state.replaceState(slotA.createCopy());
    }
    pendingSnap.store(true, std::memory_order_release);
}

void VsxProcessor::copyAB() {
    if (activeSlot == 0) slotB = state.copyState();
    else slotA = state.copyState();
}

juce::AudioProcessorParameter* VsxProcessor::getBypassParameter() const { return state.getParameter("bypass"); }

juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter() { return new VsxProcessor(); }
