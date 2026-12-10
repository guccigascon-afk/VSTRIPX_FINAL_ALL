#include "PluginProcessor.h"

juce::AudioProcessorValueTreeState::ParameterLayout MP573Processor::layout() {
    using namespace juce;
    AudioProcessorValueTreeState::ParameterLayout l;
    l.add(std::make_unique<AudioParameterChoice>(ParameterID { "mode", 1 }, "Mode", StringArray { "Mic", "Line (-26 dB pad)" }, 1));
    l.add(std::make_unique<AudioParameterChoice>(ParameterID { "gain", 1 }, "Gain", StringArray { "10 dB", "20 dB", "30 dB", "40 dB", "50 dB", "60 dB" }, 2));
    l.add(std::make_unique<AudioParameterFloat>(ParameterID { "trim", 1 }, "Trim", NormalisableRange<float> (-10.0f, 10.0f, 0.1f), 0.0f,
                                                AudioParameterFloatAttributes().withLabel("dB")));
    l.add(std::make_unique<AudioParameterBool>(ParameterID { "targetFit", 1 }, "Target Fit (Core Sat)", true));
    return l;
}

MP573Processor::MP573Processor()
    : AudioProcessor(BusesProperties().withInput("Input", juce::AudioChannelSet::stereo(), true)
                                      .withOutput("Output", juce::AudioChannelSet::stereo(), true)),
      params(*this, nullptr, "MP573DK", layout()) {}

bool MP573Processor::isBusesLayoutSupported(const BusesLayout& layouts) const {
    const auto out = layouts.getMainOutputChannelSet();
    if (out != juce::AudioChannelSet::mono() && out != juce::AudioChannelSet::stereo()) return false;
    return layouts.getMainInputChannelSet() == out;
}

void MP573Processor::prepareToPlay(double sampleRate, int samplesPerBlock) {
    engine.setParams((int) *params.getRawParameterValue("mode"), (int) *params.getRawParameterValue("gain"),
                     *params.getRawParameterValue("trim"), *params.getRawParameterValue("targetFit") > 0.5f);
    engine.prepare(sampleRate, samplesPerBlock, getTotalNumOutputChannels());
    setLatencySamples(engine.latencySamples());
    bypassDelay.setSize(getTotalNumOutputChannels(), engine.latencySamples() + 1);
    bypassDelay.clear(); bypassPos = 0;
}

void MP573Processor::processBlock(juce::AudioBuffer<float>& buffer, juce::MidiBuffer&) {
    juce::ScopedNoDenormals noDenormals;
    engine.setParams((int) *params.getRawParameterValue("mode"), (int) *params.getRawParameterValue("gain"),
                     *params.getRawParameterValue("trim"), *params.getRawParameterValue("targetFit") > 0.5f);
    for (int c = getTotalNumInputChannels(); c < getTotalNumOutputChannels(); ++c) buffer.clear(c, 0, buffer.getNumSamples());
    juce::dsp::AudioBlock<float> block(buffer);
    engine.process(block);
}

void MP573Processor::processBlockBypassed(juce::AudioBuffer<float>& buffer, juce::MidiBuffer&) {
    const int L = bypassDelay.getNumSamples();                    // delay = latency + 1 slot ring
    if (L <= 1) return;
    for (int i = 0; i < buffer.getNumSamples(); ++i) {
        for (int c = 0; c < juce::jmin(buffer.getNumChannels(), bypassDelay.getNumChannels()); ++c) {
            float* ring = bypassDelay.getWritePointer(c);
            const float in = buffer.getSample(c, i);
            ring[bypassPos] = in;
            buffer.setSample(c, i, ring[(bypassPos + 1) % L]);
        }
        bypassPos = (bypassPos + 1) % L;
    }
}

void MP573Processor::getStateInformation(juce::MemoryBlock& dest) {
    if (auto xml = params.copyState().createXml()) copyXmlToBinary(*xml, dest);
}

void MP573Processor::setStateInformation(const void* data, int size) {
    if (auto xml = getXmlFromBinary(data, size))
        if (xml->hasTagName(params.state.getType())) params.replaceState(juce::ValueTree::fromXml(*xml));
}

juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter() { return new MP573Processor(); }
