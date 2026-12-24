// Linked to the actual JUCE processor, including its APVTS and engine call tree.
#define VDL_RT_GUARD_ONLY
#include "rt_probe.cpp"
#include "PluginProcessor.h"
int main(){
    juce::ScopedJuceInitialiser_GUI init;
    for(double sr:{44100.,48000.,96000.,192000.}){
        VdlProcessor processor;processor.prepareToPlay(sr,8193);
        juce::AudioBuffer<float> buffer(2,8193);juce::MidiBuffer midi;
        for(int n:{0,1,17,64,257,8193})for(int b=0;b<16;++b){
            buffer.setSize(2,n,false,false,true);
            for(int c=0;c<2;++c)for(int i=0;i<n;++i)buffer.setSample(c,i,(float)(.8*std::sin(.013*(b*n+i))));
            for(const char* key:{"drive","output","mode","bypass"}){
                auto* p=processor.state.getParameter(key);p->setValueNotifyingHost(b%2?1.0f:0.0f);
            }
            armed=true;processor.processBlock(buffer,midi);armed=false;
            for(int c=0;c<2;++c)for(int i=0;i<n;++i)if(!std::isfinite(buffer.getSample(c,i)))return 3;
        }
        processor.releaseResources();
    }
    // Stop/start: after a loud signal, prepareToPlay at the same or another rate, or reset() (the VST3 wrapper calls it when the host stops processing), must give a fresh plugin.
    for(const char* how:{"stop/start","rate change","reset()"}){
        juce::MidiBuffer midi;VdlProcessor fresh,used;fresh.prepareToPlay(48000.,512);fresh.setPlayConfigDetails(2,2,48000.,512);
        const double before=how[0]=='r'&&how[1]=='a'?96000.:48000.;used.setPlayConfigDetails(2,2,before,512);used.prepareToPlay(before,512);
        juce::AudioBuffer<float> a(2,512),b(2,512);
        for(int k=0;k<8;++k){for(int i=0;i<512;++i)for(int c=0;c<2;++c)b.setSample(c,i,((k*512+i)/60)%2?.9f:-.9f);used.processBlock(b,midi);}
        if(how[2]=='s')used.reset();else{used.releaseResources();used.setPlayConfigDetails(2,2,48000.,512);used.prepareToPlay(48000.,512);}
        float worst=0;
        for(int k=0;k<8;++k){for(int i=0;i<512;++i)for(int c=0;c<2;++c){const float x=.3f*std::sin(.05f*float(k*512+i));a.setSample(c,i,x);b.setSample(c,i,x);}
            fresh.processBlock(a,midi);used.processBlock(b,midi);for(int c=0;c<2;++c)for(int i=0;i<512;++i)worst=std::max(worst,std::abs(a.getSample(c,i)-b.getSample(c,i)));}
        std::printf("%s: difference to a fresh plugin %.3g\n",how,double(worst));if(worst>1e-6f)return 5;
    }
    std::printf("JUCE processBlock: alloc=%lu free=%lu\n",allocations,frees);return allocations||frees?1:0;
}
