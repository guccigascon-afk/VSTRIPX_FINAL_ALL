#include "PluginProcessor.h"
static juce::AudioProcessorValueTreeState::ParameterLayout layout(){
 juce::AudioProcessorValueTreeState::ParameterLayout p;
 for(int i=0;i<vdl_comp::kParamCount;++i){
#ifdef GMK_DK_BRIDGE
  if(vdl_comp::sameId(vdl_comp::kId[i],"config") && vdl_comp::kConfigCount>1){
   juce::StringArray choices;
   for(int k=0;k<vdl_comp::kConfigCount;++k)choices.add(vdl_comp::kConfigNames[k]);
   p.add(std::make_unique<juce::AudioParameterChoice>(juce::ParameterID{vdl_comp::kId[i],1},vdl_comp::kName[i],choices,int(vdl_comp::kDefault[i])));
   continue;
  }
#endif
  p.add(std::make_unique<juce::AudioParameterFloat>(juce::ParameterID{vdl_comp::kId[i],1},vdl_comp::kName[i],juce::NormalisableRange<float>(vdl_comp::kMin[i],vdl_comp::kMax[i],vdl_comp::kStep[i],vdl_comp::kSkew[i]),vdl_comp::kDefault[i]));
 }
 p.add(std::make_unique<juce::AudioParameterBool>(juce::ParameterID{"bypass",1},"Bypass",false));return p;
}
#if defined(GMK_DK_BRIDGE) && !defined(GMK_DK_BRIDGE_SC)
CompProcessor::CompProcessor():AudioProcessor(BusesProperties().withInput("Input",juce::AudioChannelSet::stereo(),true).withOutput("Output",juce::AudioChannelSet::stereo(),true)),state(*this,nullptr,"STATE",layout()){
#else
CompProcessor::CompProcessor():AudioProcessor(BusesProperties().withInput("Input",juce::AudioChannelSet::stereo(),true).withOutput("Output",juce::AudioChannelSet::stereo(),true).withInput("Sidechain",juce::AudioChannelSet::stereo(),false)),state(*this,nullptr,"STATE",layout()){
#endif
 for(int i=0;i<vdl_comp::kParamCount;++i)param[i]=state.getRawParameterValue(vdl_comp::kId[i]);
 bypass=state.getRawParameterValue("bypass");
}
bool CompProcessor::isBusesLayoutSupported(const BusesLayout& l) const{
 const auto m=l.getMainInputChannelSet();if(m!=l.getMainOutputChannelSet()||(m!=juce::AudioChannelSet::mono()&&m!=juce::AudioChannelSet::stereo()))return false;
#if defined(GMK_DK_BRIDGE) && !defined(GMK_DK_BRIDGE_SC)
 return l.inputBuses.size()==1&&l.outputBuses.size()==1;
#else
 if(l.inputBuses.size()!=2||l.outputBuses.size()!=1)return false;
 const auto s=l.getChannelSet(true,1);return s.isDisabled()||s==juce::AudioChannelSet::mono()||s==juce::AudioChannelSet::stereo();
#endif
}
static constexpr int kStateVersion = 1;
// RT_BEGIN
void CompProcessor::processBlock(juce::AudioBuffer<float>& b,juce::MidiBuffer&){
 juce::ScopedNoDenormals guard;
 if(auto* ph=getPlayHead()){
  if(const auto pos=ph->getPosition()){
   const bool isPlaying=pos->getIsPlaying();
   const auto timeSamples=pos->getTimeInSamples();
   bool needReset=(isPlaying!=wasPlaying_);
   if(isPlaying&&timeSamples){
    if(hasExpectedSamplePos_&&*timeSamples!=expectedSamplePos_)needReset=true;
    expectedSamplePos_=*timeSamples+b.getNumSamples();
    hasExpectedSamplePos_=true;
   }else{
    hasExpectedSamplePos_=false;
   }
   if(needReset)engine.reset();
   wasPlaying_=isPlaying;
  }
 }
 float values[vdl_comp::kParamCount];
 for(int i=0;i<vdl_comp::kParamCount;++i)values[i]=param[i]->load(std::memory_order_relaxed);
 const bool bypassOn=bypass->load(std::memory_order_relaxed)>.5f;
#if defined(GMK_DK_BRIDGE) && !defined(GMK_DK_BRIDGE_SC)
 engine.process(b.getArrayOfWritePointers(),getMainBusNumInputChannels(),b.getNumSamples(),values,bypassOn,nullptr,0);
#else
 const int count=getChannelCountOfBus(true,1);
 const float* const* sc=count?b.getArrayOfReadPointers()+getChannelIndexInProcessBlockBuffer(true,1,0):nullptr;
 engine.process(b.getArrayOfWritePointers(),getMainBusNumInputChannels(),b.getNumSamples(),values,bypassOn,sc,count);
#endif
}
// RT_END
void CompProcessor::getStateInformation(juce::MemoryBlock& dest){auto x=state.copyState().createXml();if(x){x->setAttribute("stateVersion",kStateVersion);copyXmlToBinary(*x,dest);}}
void CompProcessor::setStateInformation(const void* d,int n){if(!d||n<=0)return;auto x=getXmlFromBinary(d,n);if(!x||!x->hasTagName(state.state.getType()))return;const int ver=x->getIntAttribute("stateVersion",0);if(ver<0||ver>kStateVersion)return;state.replaceState(juce::ValueTree::fromXml(*x));}
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter(){return new CompProcessor();}
