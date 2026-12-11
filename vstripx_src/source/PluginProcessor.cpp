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
            case byMp573: case byLa502: case byMu524: case byTs500: case byDriver:
                result.add(std::make_unique<juce::AudioParameterBool>(id(i), kName[i], false));
                break;
            default: {
                const char* label = i == compression ? "%" : i == drive ? "" : "dB";
                result.add(std::make_unique<juce::AudioParameterFloat>(id(i), kName[i],
                    juce::NormalisableRange<float>(kMin[i], kMax[i], kStep[i]), kDefault[i],
                    juce::AudioParameterFloatAttributes().withLabel(label)));
            }
        }
    }
    result.add(std::make_unique<juce::AudioParameterBool>(juce::ParameterID{"bypass", 1}, "Bypass", false));
    return result;
}
}

VsxProcessor::VsxProcessor()
    : AudioProcessor(BusesProperties().withInput("Input", juce::AudioChannelSet::stereo(), true)
                                      .withOutput("Output", juce::AudioChannelSet::stereo(), true)),
      state(*this, nullptr, "VSX_STATE", layout()) {
    for (int i = 0; i < vtrc::parameterCount; ++i) params[i] = state.getRawParameterValue(vtrc::kId[i]);
    bypass = state.getRawParameterValue("bypass");
    setLatencySamples(vtrc::kLatency);
}

void VsxProcessor::prepareToPlay(double rate, int) {
    engine.prepare(rate, params[vtrc::gain]->load(std::memory_order_relaxed));
    setLatencySamples(engine.latencySamples());
}

void VsxProcessor::reset() {
    engine.resetRealtime();
}

bool VsxProcessor::isBusesLayoutSupported(const BusesLayout& buses) const {
    const auto main = buses.getMainInputChannelSet();
    return buses.inputBuses.size() == 1 && buses.outputBuses.size() == 1 && main == buses.getMainOutputChannelSet()
        && (main == juce::AudioChannelSet::mono() || main == juce::AudioChannelSet::stereo());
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
    const int numChannels = std::min(getMainBusNumInputChannels(), buffer.getNumChannels());
    float values[vtrc::parameterCount];
    for (int i = 0; i < vtrc::parameterCount; ++i) values[i] = params[i]->load(std::memory_order_relaxed);
    const auto m = engine.process(buffer.getArrayOfWritePointers(), numChannels,
                                  numSamples, values, bypassed);
    for (int ch = numChannels; ch < buffer.getNumChannels(); ++ch)
        buffer.clear(ch, 0, numSamples);
    preampVu.store(m.preampVu, std::memory_order_relaxed);
    compressGr.store(m.compressGr, std::memory_order_relaxed);
    outputVu.store(m.outputVu, std::memory_order_relaxed);
}

juce::AudioProcessorEditor* VsxProcessor::createEditor() { return new VsxEditor(*this); }

void VsxProcessor::getStateInformation(juce::MemoryBlock& dest) {
    if (auto xml = state.copyState().createXml()) {
        xml->setAttribute("stateVersion", 2);
        copyXmlToBinary(*xml, dest);
    }
}

void VsxProcessor::setStateInformation(const void* data, int size) {
    if (auto xml = getXmlFromBinary(data, size); xml && xml->hasTagName(state.state.getType())) {
        state.replaceState(juce::ValueTree::fromXml(*xml));
        pendingSnap.store(true, std::memory_order_release);
    }
}

juce::AudioProcessorParameter* VsxProcessor::getBypassParameter() const { return state.getParameter("bypass"); }

juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter() { return new VsxProcessor(); }
