#pragma once
#include <JuceHeader.h>
#include "DspCore.h"
static_assert(std::atomic<float>::is_always_lock_free,"Lock-free parameters required");
class CompProcessor final:public juce::AudioProcessor {
public:
 CompProcessor();
 void prepareToPlay(double sr,int) override {if(std::abs(sr-lastSr_)>1e-6){lastSr_=sr;engine.prepare(sr);}else engine.reset();wasPlaying_=false;hasExpectedSamplePos_=false;expectedSamplePos_=0;setLatencySamples(engine.latencySamples());}
 void releaseResources() override {engine.reset();wasPlaying_=false;hasExpectedSamplePos_=false;expectedSamplePos_=0;}
 void reset() override {engine.reset();wasPlaying_=false;hasExpectedSamplePos_=false;expectedSamplePos_=0;} // the VST3 wrapper calls it when the host stops processing
 void processBlock(juce::AudioBuffer<float>&,juce::MidiBuffer&) override;
 bool isBusesLayoutSupported(const BusesLayout&) const override;
 const juce::String getName() const override{return JucePlugin_Name;}
 bool acceptsMidi() const override{return false;}bool producesMidi() const override{return false;}
 double getTailLengthSeconds() const override{
#ifdef GMK_DK_BRIDGE
 return 0.25;
#else
 return 0;
#endif
 }
 bool hasEditor() const override{return true;}
 juce::AudioProcessorEditor* createEditor() override{return new juce::GenericAudioProcessorEditor(*this);}
 int getNumPrograms() override{return 1;}int getCurrentProgram() override{return 0;}
 void setCurrentProgram(int) override{}const juce::String getProgramName(int) override{return "Default";}
 void changeProgramName(int,const juce::String&) override{}
 void getStateInformation(juce::MemoryBlock&) override;void setStateInformation(const void*,int) override;
 juce::AudioProcessorParameter* getBypassParameter() const override{return state.getParameter("bypass");}
 juce::AudioProcessorValueTreeState state;
private:
 vdl_comp::Engine engine;
 std::atomic<float>* param[vdl_comp::kParamCount]{};
 std::atomic<float>* bypass=nullptr;
 double lastSr_=0.0;
 bool wasPlaying_=false;
 bool hasExpectedSamplePos_=false;
 int64_t expectedSamplePos_=0;
};
