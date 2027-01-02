#define VDL_RT_GUARD_ONLY
#include "rt_guard.h"
#include "PluginProcessor.h"
#include "knob_check.h"
// The plugin against Engine: every measurement of the kit drives Engine, so whatever the plugin does around it (a gain, a crossed knob, a cut range, a latency
// the host is not told) shows only here. Default, each control at both ends, 8 mixed settings; stereo and mono. 0 = the same to the last bit.
static int plugin_is_engine(){
 int settings=0,latency=0;
 for(int nch:{2,1}){
  CompProcessor p;
  if(nch==1){auto l=p.getBusesLayout();l.inputBuses.getReference(0)=l.outputBuses.getReference(0)=juce::AudioChannelSet::mono();if(!p.setBusesLayout(l)){std::printf("FAIL the plugin refuses mono\n");return 6;}}
  p.prepareToPlay(48000.,512);vdl_comp::Engine reference;reference.prepare(48000.);latency=reference.latencySamples();
  if(p.getLatencySamples()!=latency){std::printf("FAIL the plugin reports a latency of %d samples, Engine has %d\n",p.getLatencySamples(),latency);return 6;}
  juce::MidiBuffer midi;juce::AudioBuffer<float> b(nch,512),expected(nch,512);float v[vdl_comp::kParamCount];
  const int count=1+2*vdl_comp::kParamCount+8;
  for(int s=0,t=0;s<count;++s){
   for(int k=0;k<vdl_comp::kParamCount;++k){
    const float lo=vdl_comp::kMin[k],hi=vdl_comp::kMax[k],mixed=float(std::fmod(.37*(k+1)+.21*(s+1),1.));
    const float want=s==0||(s<=2*vdl_comp::kParamCount&&(s-1)/2!=k)?vdl_comp::kDefault[k]:s>2*vdl_comp::kParamCount?lo+mixed*(hi-lo):s%2?lo:hi;
    auto* q=p.state.getParameter(vdl_comp::kId[k]);
    if(s)q->setValueNotifyingHost(q->convertTo0to1(want));                    // s==0: what the host finds when it opens the plugin
    const float half=lo+(hi-lo)*float(std::pow(.5,1./vdl_comp::kSkew[k]));
    if(q->getName(64)!=juce::String(vdl_comp::kName[k]).substring(0,64)||!(std::abs(q->convertFrom0to1(.5f)-half)<=vdl_comp::kStep[k]*.501f+1e-3f*(hi-lo))){std::printf("FAIL %s: named %s in the plugin, half way it is %g, Params.h says %s and %g\n",vdl_comp::kId[k],q->getName(64).toRawUTF8(),double(q->convertFrom0to1(.5f)),vdl_comp::kName[k],double(half));return 6;}
    v[k]=p.state.getRawParameterValue(vdl_comp::kId[k])->load();
    if(!(std::abs(v[k]-want)<=vdl_comp::kStep[k]*.501f+1e-4f*(hi-lo))){std::printf("FAIL %s: Params.h says %g, the plugin holds %g\n",vdl_comp::kId[k],double(want),double(v[k]));return 6;}
   }
   for(int block=0;block<4;++block){
    for(int i=0;i<512;++i,++t)for(int c=0;c<nch;++c)b.setSample(c,i,c?.3f*std::sin(.07f*float(t)):.7f*std::sin(.03f*float(t)));
    for(int c=0;c<nch;++c)expected.copyFrom(c,0,b,c,0,512);
    { juce::ScopedNoDenormals guard; reference.process(expected.getArrayOfWritePointers(),nch,512,v,false); }
    armed=true;p.processBlock(b,midi);armed=false;
    for(int c=0;c<nch;++c)for(int i=0;i<512;++i)if(!(b.getSample(c,i)==expected.getSample(c,i))){
     double xy=0,yy=0;for(int j=0;j<512;++j){xy+=double(b.getSample(c,j))*expected.getSample(c,j);yy+=double(expected.getSample(c,j))*expected.getSample(c,j);}
     std::printf("FAIL the plugin is not Engine: %s channel %d, plugin = %.4g x Engine, at",nch==1?"mono":"stereo",c,yy>0?xy/yy:0.);
     for(int k=0;k<vdl_comp::kParamCount;++k)std::printf(" %s=%g",vdl_comp::kId[k],double(v[k]));std::printf("\n");return 6;}
   }
   ++settings;
  }
  juce::MemoryBlock saved;p.getStateInformation(saved);CompProcessor q;q.setStateInformation(saved.getData(),int(saved.getSize()));
  for(int k=0;k<vdl_comp::kParamCount;++k)if(const float x=q.state.getRawParameterValue(vdl_comp::kId[k])->load();!(std::abs(x-v[k])<=1e-4f*(vdl_comp::kMax[k]-vdl_comp::kMin[k]))){
   std::printf("FAIL %s: saved at %g, a project opened again holds %g\n",vdl_comp::kId[k],double(v[k]),double(x));return 6;}
 }
 std::printf("PLUGIN = ENGINE to the last bit: %d settings of %d control(s), stereo and mono, latency %d\n",settings,vdl_comp::kParamCount,latency);return 0;
}
int main(){
 juce::ScopedJuceInitialiser_GUI init;
 if(const int rc=plugin_is_engine())return rc;
 if(const int rc=knobs_as_named())return rc;
 for(double sr:{44100.,48000.,96000.,192000.}){
  CompProcessor p;p.prepareToPlay(sr,8193);vdl_comp::Engine reference;reference.prepare(sr);
  if(p.getLatencySamples()!=reference.latencySamples()){std::printf("FAIL at %g Hz the plugin reports a latency of %d samples, Engine has %d\n",sr,p.getLatencySamples(),reference.latencySamples());return 6;}
  juce::MidiBuffer midi;juce::AudioBuffer<float> b(2,8193);
  for(int n:{0,1,17,64,257,8193})for(int pass=0;pass<8;++pass){
   b.setSize(2,n,false,false,true);b.clear();
   for(int i=0;i<n;++i){b.setSample(0,i,.7f*std::sin(.03f*i));b.setSample(1,i,.3f*std::sin(.07f*i));}
   p.state.getParameter("bypass")->setValueNotifyingHost(pass%2?1:0);
   juce::AudioBuffer<float> expected;expected.makeCopyOf(b);
   float controls[vdl_comp::kParamCount];for(int k=0;k<vdl_comp::kParamCount;++k)controls[k]=p.state.getRawParameterValue(vdl_comp::kId[k])->load();
   const bool bypass=p.state.getRawParameterValue("bypass")->load()>.5f;
   { juce::ScopedNoDenormals guard; reference.process(expected.getArrayOfWritePointers(),2,n,controls,bypass); }
   armed=true;p.processBlock(b,midi);armed=false;
   for(int c=0;c<2;++c)for(int i=0;i<n;++i)if(b.getSample(c,i)!=expected.getSample(c,i)){std::printf("FAIL the plugin is not Engine at %g Hz, block of %d, bypass %d\n",sr,n,int(bypass));return 4;}
   for(int c=0;c<2;++c)for(int i=0;i<n;++i)if(!std::isfinite(b.getSample(c,i))){std::printf("FAIL the output is not finite at %g Hz\n",sr);return 2;}
  }
 }
 // Stop/start: after a loud signal, a host that re-activates the plugin at the same rate (prepareToPlay) or resets it (setProcessing) must get a fresh plugin.
 for(int how=0;how<2;++how){
  juce::MidiBuffer midi;CompProcessor fresh,used;fresh.prepareToPlay(48000.,512);used.prepareToPlay(48000.,512);
  juce::AudioBuffer<float> a(2,512),b(2,512);
  for(int k=0;k<40;++k){for(int i=0;i<512;++i)for(int c=0;c<2;++c)b.setSample(c,i,((k*512+i)/60)%2?.9f:-.9f);used.processBlock(b,midi);}
  if(how)used.reset();else{used.releaseResources();used.prepareToPlay(48000.,512);}
  float worst=0;
  for(int k=0;k<8;++k){for(int i=0;i<512;++i)for(int c=0;c<2;++c){const float x=.3f*std::sin(.05f*float(k*512+i));a.setSample(c,i,x);b.setSample(c,i,x);}
   fresh.processBlock(a,midi);used.processBlock(b,midi);for(int c=0;c<2;++c)for(int i=0;i<512;++i)worst=std::max(worst,std::abs(a.getSample(c,i)-b.getSample(c,i)));}
  if(worst>1e-6f){std::printf("FAIL state survives %s: difference to a fresh plugin %.3g\n",how?"reset()":"stop/start",double(worst));return 5;}
 }
#if !defined(GMK_DK_BRIDGE) || defined(GMK_DK_BRIDGE_SC)
 {
  CompProcessor p;
  auto l=p.getBusesLayout();
  l.inputBuses.getReference(0)=l.outputBuses.getReference(0)=juce::AudioChannelSet::stereo();
  l.inputBuses.getReference(1)=juce::AudioChannelSet::stereo();
  if(!p.setBusesLayout(l)){std::printf("FAIL the plugin refuses stereo sidechain bus\n");return 6;}
  p.prepareToPlay(48000.,512);
  juce::MidiBuffer midi;juce::AudioBuffer<float> b(4,512);
  for(int i=0;i<512;++i){
   b.setSample(0,i,.5f*std::sin(.03f*float(i)));
   b.setSample(1,i,.4f*std::sin(.05f*float(i)));
   b.setSample(2,i,.8f*std::sin(.09f*float(i)));
   b.setSample(3,i,.7f*std::sin(.11f*float(i)));
  }
  armed=true;p.processBlock(b,midi);armed=false;
  for(int c=0;c<2;++c)for(int i=0;i<512;++i)if(!std::isfinite(b.getSample(c,i))){std::printf("FAIL external SC output not finite at ch %d sample %d\n",c,i);return 2;}
 }
 std::printf("JUCE callback alloc=%lu free=%lu (external SC bus exercised)\n",allocations,frees);return allocations||frees?1:0;
#else
 std::printf("JUCE callback alloc=%lu free=%lu (external SC bus disabled for this bridge build)\n",allocations,frees);return allocations||frees?1:0;
#endif
}
