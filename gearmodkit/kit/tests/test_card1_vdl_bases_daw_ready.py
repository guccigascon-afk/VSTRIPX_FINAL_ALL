"""TDD tests for CARD-1: Phase 2A DAW-ready VDL COMP and VDL SAT DSP Bases."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

GEARMODKIT_DIR = Path(__file__).resolve().parents[2]
COMP_DIR = GEARMODKIT_DIR / "VDL_COMP_DSP_Base_1_0_4"
SAT_DIR = GEARMODKIT_DIR / "VDL_SAT_DSP_Base_1_0_0"

RT_FORBIDDEN_RE = re.compile(
    r"\b(?:new|delete|malloc|calloc|realloc|free|aligned_alloc|posix_memalign|"
    r"_aligned_malloc|_aligned_free|alloca|unique_ptr|shared_ptr|make_unique|"
    r"make_shared|mutex|recursive_mutex|lock_guard|unique_lock|fopen|fwrite|"
    r"printf|cout|cerr|sleep|wait)\b"
)

MOCK_JUCE_HEADER = r"""#pragma once
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <memory>
#include <optional>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

#ifndef JUCE_CALLTYPE
#define JUCE_CALLTYPE
#endif
#ifndef JucePlugin_Name
#define JucePlugin_Name "MockPlugin"
#endif

namespace juce {

template <typename T>
using Optional = std::optional<T>;

template <typename T>
constexpr T jmin(T a, T b) { return a < b ? a : b; }

struct ScopedNoDenormals {
    ScopedNoDenormals() = default;
    ~ScopedNoDenormals() {}
};

class String {
public:
    String() = default;
    String(const char* s) : v_(s ? s : "") {}
    String(const std::string& s) : v_(s) {}
    bool operator==(const String& o) const { return v_ == o.v_; }
    bool operator!=(const String& o) const { return v_ != o.v_; }
    bool operator==(const char* o) const { return v_ == (o ? o : ""); }
    bool operator!=(const char* o) const { return !(*this == o); }
    const std::string& toStdString() const { return v_; }
    const char* toRawUTF8() const { return v_.c_str(); }
    bool isEmpty() const { return v_.empty(); }
private:
    std::string v_;
};

class StringArray {
public:
    void add(const String& s) { items_.push_back(s); }
    void add(const char* s) { items_.emplace_back(s); }
    int size() const { return static_cast<int>(items_.size()); }
    const String& operator[](int i) const { return items_[static_cast<size_t>(i)]; }
private:
    std::vector<String> items_;
};

class Identifier {
public:
    Identifier() = default;
    Identifier(const char* s) : s_(s) {}
    Identifier(const String& s) : s_(s) {}
    const String& toString() const { return s_; }
    bool operator==(const Identifier& o) const { return s_ == o.s_; }
    bool operator==(const char* o) const { return s_ == o; }
private:
    String s_;
};

class XmlElement {
public:
    explicit XmlElement(const String& tag) : tag_(tag) {}
    const String& getTagName() const { return tag_; }
    bool hasTagName(const char* name) const { return tag_ == name; }
    bool hasTagName(const String& name) const { return tag_ == name; }
    bool hasTagName(const Identifier& id) const { return tag_ == id.toString(); }
    bool hasAttribute(const char* name) const { return attrs_.count(name) > 0; }
    int getIntAttribute(const char* name, int def = 0) const {
        auto it = attrs_.find(name);
        if (it == attrs_.end()) return def;
        return std::atoi(it->second.c_str());
    }
    String getStringAttribute(const char* name, const String& def = "") const {
        auto it = attrs_.find(name);
        if (it == attrs_.end()) return def;
        return String(it->second);
    }
    void setAttribute(const char* name, int v) { attrs_[name] = std::to_string(v); }
    void setAttribute(const char* name, const String& v) { attrs_[name] = v.toStdString(); }
    void setAttribute(const char* name, const char* v) { attrs_[name] = v ? v : ""; }
    const std::unordered_map<std::string, std::string>& attributes() const { return attrs_; }
private:
    String tag_;
    std::unordered_map<std::string, std::string> attrs_;
};

class MemoryBlock {
public:
    void clear() { bytes_.clear(); }
    void append(const void* data, size_t n) {
        const auto* p = static_cast<const uint8_t*>(data);
        bytes_.insert(bytes_.end(), p, p + n);
    }
    const void* getData() const { return bytes_.data(); }
    size_t getSize() const { return bytes_.size(); }
private:
    std::vector<uint8_t> bytes_;
};

inline void copyXmlToBinary(const XmlElement& xml, MemoryBlock& dest) {
    dest.clear();
    std::string ser = xml.getTagName().toStdString() + "\n";
    for (const auto& kv : xml.attributes()) {
        ser += kv.first + "=" + kv.second + "\n";
    }
    dest.append(ser.data(), ser.size());
}

inline std::unique_ptr<XmlElement> getXmlFromBinary(const void* data, int size) {
    if (!data || size <= 0) return nullptr;
    std::string raw(static_cast<const char*>(data), static_cast<size_t>(size));
    size_t nl = raw.find('\n');
    if (nl == std::string::npos) return nullptr;
    std::string tag = raw.substr(0, nl);
    if (tag.empty()) return nullptr;
    auto xml = std::make_unique<XmlElement>(String(tag));
    size_t pos = nl + 1;
    while (pos < raw.size()) {
        size_t next = raw.find('\n', pos);
        if (next == std::string::npos) next = raw.size();
        std::string line = raw.substr(pos, next - pos);
        size_t eq = line.find('=');
        if (eq != std::string::npos) {
            xml->setAttribute(line.substr(0, eq).c_str(), line.substr(eq + 1).c_str());
        }
        pos = next + 1;
    }
    return xml;
}

class ValueTree {
public:
    ValueTree() = default;
    explicit ValueTree(const Identifier& type) : type_(type) {}
    Identifier getType() const { return type_; }
    bool isValid() const { return !type_.toString().isEmpty(); }
    void setProperty(const char* k, const String& v, void* = nullptr) { props_[k] = v.toStdString(); }
    void setProperty(const char* k, int v, void* = nullptr) { props_[k] = std::to_string(v); }
    String getProperty(const char* k, const String& def = "") const {
        auto it = props_.find(k);
        return it == props_.end() ? def : String(it->second);
    }
    std::unique_ptr<XmlElement> createXml() const {
        auto x = std::make_unique<XmlElement>(type_.toString());
        for (const auto& kv : props_) {
            x->setAttribute(kv.first.c_str(), kv.second.c_str());
        }
        return x;
    }
    static ValueTree fromXml(const XmlElement& xml) {
        ValueTree vt(Identifier(xml.getTagName()));
        for (const auto& kv : xml.attributes()) {
            vt.props_[kv.first] = kv.second;
        }
        return vt;
    }
private:
    Identifier type_;
    std::unordered_map<std::string, std::string> props_;
};

class AudioChannelSet {
public:
    AudioChannelSet() = default;
    explicit AudioChannelSet(int ch) : ch_(ch) {}
    static AudioChannelSet disabled() { return AudioChannelSet(0); }
    static AudioChannelSet mono() { return AudioChannelSet(1); }
    static AudioChannelSet stereo() { return AudioChannelSet(2); }
    bool isDisabled() const { return ch_ == 0; }
    int size() const { return ch_; }
    bool operator==(const AudioChannelSet& o) const { return ch_ == o.ch_; }
    bool operator!=(const AudioChannelSet& o) const { return ch_ != o.ch_; }
private:
    int ch_ = 0;
};

struct BusesLayout {
    std::vector<AudioChannelSet> inputBuses;
    std::vector<AudioChannelSet> outputBuses;
    AudioChannelSet getMainInputChannelSet() const {
        return inputBuses.empty() ? AudioChannelSet::disabled() : inputBuses[0];
    }
    AudioChannelSet getMainOutputChannelSet() const {
        return outputBuses.empty() ? AudioChannelSet::disabled() : outputBuses[0];
    }
    AudioChannelSet getChannelSet(bool isInput, int idx) const {
        const auto& v = isInput ? inputBuses : outputBuses;
        if (idx < 0 || static_cast<size_t>(idx) >= v.size()) return AudioChannelSet::disabled();
        return v[static_cast<size_t>(idx)];
    }
};

struct BusesProperties {
    BusesProperties& withInput(const char*, AudioChannelSet, bool = true) { return *this; }
    BusesProperties& withOutput(const char*, AudioChannelSet, bool = true) { return *this; }
};

struct ParameterID {
    std::string id;
    int version = 1;
    ParameterID(const char* i, int v = 1) : id(i ? i : ""), version(v) {}
    ParameterID(const String& i, int v = 1) : id(i.toStdString()), version(v) {}
};

template <typename T>
struct NormalisableRange {
    T start, end, interval, skew;
    NormalisableRange(T s, T e, T i = T(0), T sk = T(1)) : start(s), end(e), interval(i), skew(sk) {}
};

struct AudioParameterFloatAttributes {
    AudioParameterFloatAttributes& withLabel(const char*) { return *this; }
};

class AudioProcessorParameter {
public:
    virtual ~AudioProcessorParameter() = default;
    std::string id;
    std::atomic<float> value{0.0f};
};

class RangedAudioParameter : public AudioProcessorParameter {};

class AudioParameterFloat : public RangedAudioParameter {
public:
    AudioParameterFloat(ParameterID pid, const char*, NormalisableRange<float>, float def,
                        AudioParameterFloatAttributes = {}) {
        id = pid.id;
        value.store(def);
    }
    AudioParameterFloat(const char* pid, const char*, NormalisableRange<float>, float def,
                        AudioParameterFloatAttributes = {}) {
        id = pid ? pid : "";
        value.store(def);
    }
};

class AudioParameterChoice : public RangedAudioParameter {
public:
    AudioParameterChoice(ParameterID pid, const char*, const StringArray&, int def) {
        id = pid.id;
        value.store(static_cast<float>(def));
    }
    AudioParameterChoice(const char* pid, const char*, const StringArray&, int def) {
        id = pid ? pid : "";
        value.store(static_cast<float>(def));
    }
};

class AudioParameterBool : public RangedAudioParameter {
public:
    AudioParameterBool(ParameterID pid, const char*, bool def) {
        id = pid.id;
        value.store(def ? 1.0f : 0.0f);
    }
    AudioParameterBool(const char* pid, const char*, bool def) {
        id = pid ? pid : "";
        value.store(def ? 1.0f : 0.0f);
    }
};

template <typename T>
class AudioBuffer {
public:
    AudioBuffer(int numChannels, int numSamples)
        : ch_(numChannels), n_(numSamples), data_(static_cast<size_t>(numChannels * numSamples), T(0)) {
        ptrs_.resize(static_cast<size_t>(numChannels));
        for (int c = 0; c < numChannels; ++c) {
            ptrs_[static_cast<size_t>(c)] = data_.data() + static_cast<size_t>(c * numSamples);
        }
    }
    int getNumChannels() const { return ch_; }
    int getNumSamples() const { return n_; }
    T* const* getArrayOfWritePointers() { return ptrs_.data(); }
    const T* const* getArrayOfReadPointers() const { return ptrs_.data(); }
    T* getWritePointer(int c) { return ptrs_[static_cast<size_t>(c)]; }
    const T* getReadPointer(int c) const { return ptrs_[static_cast<size_t>(c)]; }
    void clear() { std::fill(data_.begin(), data_.end(), T(0)); }
    void clear(int c, int start, int num) {
        std::fill(ptrs_[static_cast<size_t>(c)] + start,
                  ptrs_[static_cast<size_t>(c)] + start + num, T(0));
    }
private:
    int ch_ = 0;
    int n_ = 0;
    std::vector<T> data_;
    std::vector<T*> ptrs_;
};

class MidiBuffer {};

class AudioPlayHead {
public:
    class PositionInfo {
    public:
        void setIsPlaying(bool p) { playing_ = p; }
        bool getIsPlaying() const { return playing_; }
        void setTimeInSamples(int64_t t) { timeInSamples_ = t; }
        Optional<int64_t> getTimeInSamples() const { return timeInSamples_; }
    private:
        bool playing_ = false;
        Optional<int64_t> timeInSamples_;
    };
    virtual ~AudioPlayHead() = default;
    virtual Optional<PositionInfo> getPosition() const = 0;
};

class AudioProcessor;

class AudioProcessorEditor {
public:
    explicit AudioProcessorEditor(AudioProcessor&) {}
    virtual ~AudioProcessorEditor() = default;
};

class GenericAudioProcessorEditor : public AudioProcessorEditor {
public:
    explicit GenericAudioProcessorEditor(AudioProcessor& p) : AudioProcessorEditor(p) {}
};

class AudioProcessor {
public:
    using BusesLayout = juce::BusesLayout;
    using BusesProperties = juce::BusesProperties;
    explicit AudioProcessor(const BusesProperties& = BusesProperties()) {}
    virtual ~AudioProcessor() = default;
    static std::unique_ptr<XmlElement> getXmlFromBinary(const void* data, int size) {
        return juce::getXmlFromBinary(data, size);
    }
    virtual void prepareToPlay(double, int) = 0;
    virtual void releaseResources() = 0;
    virtual void reset() {}
    virtual void processBlock(AudioBuffer<float>&, MidiBuffer&) = 0;
    virtual bool isBusesLayoutSupported(const BusesLayout&) const = 0;
    virtual const String getName() const = 0;
    virtual bool acceptsMidi() const = 0;
    virtual bool producesMidi() const = 0;
    virtual double getTailLengthSeconds() const = 0;
    virtual bool hasEditor() const = 0;
    virtual AudioProcessorEditor* createEditor() = 0;
    virtual int getNumPrograms() = 0;
    virtual int getCurrentProgram() = 0;
    virtual void setCurrentProgram(int) = 0;
    virtual const String getProgramName(int) = 0;
    virtual void changeProgramName(int, const String&) = 0;
    virtual void getStateInformation(MemoryBlock&) = 0;
    virtual void setStateInformation(const void*, int) = 0;
    virtual AudioProcessorParameter* getBypassParameter() const { return nullptr; }

    void setLatencySamples(int n) { latency_ = n; }
    int getLatencySamples() const { return latency_; }
    int getTotalNumInputChannels() const { return mainCh_; }
    int getTotalNumOutputChannels() const { return mainCh_; }
    int getMainBusNumInputChannels() const { return mainCh_; }
    int getChannelCountOfBus(bool, int busIdx) const { return busIdx == 0 ? mainCh_ : 0; }
    int getChannelIndexInProcessBlockBuffer(bool, int, int) const { return 0; }
    void setPlayHead(AudioPlayHead* ph) { playHead_ = ph; }
    AudioPlayHead* getPlayHead() const { return playHead_; }
private:
    int latency_ = 0;
    int mainCh_ = 2;
    AudioPlayHead* playHead_ = nullptr;
};

class AudioProcessorValueTreeState {
public:
    struct ParameterLayout {
        std::vector<std::unique_ptr<RangedAudioParameter>> params;
        void add(std::unique_ptr<RangedAudioParameter> p) { params.push_back(std::move(p)); }
    };
    AudioProcessorValueTreeState(AudioProcessor&, void*, const Identifier& type, ParameterLayout layout)
        : state(type), params_(std::move(layout.params)) {
        for (auto& p : params_) byId_[p->id] = p.get();
    }
    std::atomic<float>* getRawParameterValue(const char* id) const {
        auto it = byId_.find(id ? id : "");
        return it == byId_.end() ? nullptr : &it->second->value;
    }
    AudioProcessorParameter* getParameter(const char* id) const {
        auto it = byId_.find(id ? id : "");
        return it == byId_.end() ? nullptr : it->second;
    }
    ValueTree copyState() const { return state; }
    void replaceState(const ValueTree& vt) {
        state = vt;
        ++replaceCount;
    }
    ValueTree state;
    int replaceCount = 0;
private:
    std::vector<std::unique_ptr<RangedAudioParameter>> params_;
    std::unordered_map<std::string, RangedAudioParameter*> byId_;
};

} // namespace juce

juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter();
"""

HARNESS_CPP = r"""#include "PluginProcessor.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <memory>

class MockPlayHead final : public juce::AudioPlayHead {
public:
    juce::Optional<PositionInfo> getPosition() const override {
        if (!hasPos) return std::nullopt;
        PositionInfo info;
        info.setIsPlaying(playing);
        if (hasSamplePos) info.setTimeInSamples(samplePos);
        return info;
    }
    bool hasPos = true;
    bool playing = false;
    bool hasSamplePos = true;
    int64_t samplePos = 0;
};

static double energy(const juce::AudioBuffer<float>& b) {
    double e = 0.0;
    for (int c = 0; c < b.getNumChannels(); ++c) {
        const float* p = b.getReadPointer(c);
        for (int i = 0; i < b.getNumSamples(); ++i) e += double(p[i]) * double(p[i]);
    }
    return e;
}

static void feedImpulse(juce::AudioProcessor& proc, int n, float amp = 0.5f) {
    juce::AudioBuffer<float> buf(2, n);
    juce::MidiBuffer midi;
    buf.getWritePointer(0)[0] = amp;
    buf.getWritePointer(1)[0] = amp;
    proc.processBlock(buf, midi);
}

static double processSilenceEnergy(juce::AudioProcessor& proc, int n) {
    juce::AudioBuffer<float> buf(2, n);
    juce::MidiBuffer midi;
    proc.processBlock(buf, midi);
    return energy(buf);
}

static void testStateMigration(juce::AudioProcessor& proc, juce::AudioProcessorValueTreeState& state) {
    // 1. getStateInformation writes stateVersion="1"
    juce::MemoryBlock mb;
    proc.getStateInformation(mb);
    auto saved = juce::getXmlFromBinary(mb.getData(), static_cast<int>(mb.getSize()));
    assert(saved != nullptr);
    assert(saved->hasTagName(state.state.getType()));
    assert(saved->getIntAttribute("stateVersion", -1) == 1);

    // 2. setStateInformation loads ver=1
    const int before1 = state.replaceCount;
    proc.setStateInformation(mb.getData(), static_cast<int>(mb.getSize()));
    assert(state.replaceCount == before1 + 1);

    // 3. setStateInformation accepts legacy ver=0 (missing stateVersion attribute)
    juce::XmlElement legacy(state.state.getType().toString());
    juce::MemoryBlock mbLegacy;
    juce::copyXmlToBinary(legacy, mbLegacy);
    const int beforeLegacy = state.replaceCount;
    proc.setStateInformation(mbLegacy.getData(), static_cast<int>(mbLegacy.getSize()));
    assert(state.replaceCount == beforeLegacy + 1);

    // 4. setStateInformation rejects ver=2
    juce::XmlElement future(state.state.getType().toString());
    future.setAttribute("stateVersion", 2);
    juce::MemoryBlock mbFuture;
    juce::copyXmlToBinary(future, mbFuture);
    const int beforeFuture = state.replaceCount;
    proc.setStateInformation(mbFuture.getData(), static_cast<int>(mbFuture.getSize()));
    assert(state.replaceCount == beforeFuture);

    // 5. setStateInformation rejects negative ver
    juce::XmlElement neg(state.state.getType().toString());
    neg.setAttribute("stateVersion", -1);
    juce::MemoryBlock mbNeg;
    juce::copyXmlToBinary(neg, mbNeg);
    const int beforeNeg = state.replaceCount;
    proc.setStateInformation(mbNeg.getData(), static_cast<int>(mbNeg.getSize()));
    assert(state.replaceCount == beforeNeg);

    // 6. setStateInformation rejects wrong XML tag
    juce::XmlElement wrongTag("OTHER_PLUGIN");
    wrongTag.setAttribute("stateVersion", 1);
    juce::MemoryBlock mbWrong;
    juce::copyXmlToBinary(wrongTag, mbWrong);
    const int beforeWrong = state.replaceCount;
    proc.setStateInformation(mbWrong.getData(), static_cast<int>(mbWrong.getSize()));
    assert(state.replaceCount == beforeWrong);

    // 7. setStateInformation handles nullptr and n <= 0 safely
    const int beforeNull = state.replaceCount;
    proc.setStateInformation(nullptr, 0);
    proc.setStateInformation(mb.getData(), 0);
    proc.setStateInformation(mb.getData(), -5);
    assert(state.replaceCount == beforeNull);
}

int main() {
#ifdef TEST_COMP
    CompProcessor proc;
#else
    VdlProcessor proc;
#endif
    assert(proc.hasEditor());
    std::unique_ptr<juce::AudioProcessorEditor> ed(proc.createEditor());
    assert(ed != nullptr);
    assert(dynamic_cast<juce::GenericAudioProcessorEditor*>(ed.get()) != nullptr);

    const int block = 64;
    proc.prepareToPlay(48000.0, block);

    // Verify impulse produces delayed tail energy in next silent block (sanity)
    feedImpulse(proc, block, 0.5f);
    const double tailRef = processSilenceEnergy(proc, 128);
    assert(tailRef > 0.0);

    // 1. releaseResources() resets engine state
    proc.prepareToPlay(48000.0, block);
    feedImpulse(proc, block, 0.5f);
    proc.releaseResources();
    const double afterRelease = processSilenceEnergy(proc, 128);
    assert(afterRelease == 0.0);

    // 2. AudioPlayHead stop->play triggers reset
    MockPlayHead ph;
    proc.setPlayHead(&ph);
    ph.playing = false;
    ph.samplePos = 0;
    proc.prepareToPlay(48000.0, block);
    feedImpulse(proc, block, 0.5f);
    // Transition stop -> play: must reset so impulse tail is gone
    ph.playing = true;
    ph.samplePos = 0;
    const double afterStopToPlay = processSilenceEnergy(proc, 128);
    assert(afterStopToPlay == 0.0);

    // 3. Steady contiguous playback does NOT spuriously reset
    ph.playing = true;
    ph.samplePos = 0;
    proc.prepareToPlay(48000.0, block);
    feedImpulse(proc, block, 0.5f);
    ph.samplePos = block;
    const double duringContiguous = processSilenceEnergy(proc, 128);
    assert(duringContiguous > 0.0);

    // 4. Seek / loop jump triggers reset
    ph.playing = true;
    ph.samplePos = 0;
    proc.prepareToPlay(48000.0, block);
    feedImpulse(proc, block, 0.5f);
    ph.samplePos = 10000;
    const double afterSeek = processSilenceEnergy(proc, 128);
    assert(afterSeek == 0.0);

    // 5. play->stop transition triggers reset
    ph.playing = true;
    ph.samplePos = 0;
    proc.prepareToPlay(48000.0, block);
    feedImpulse(proc, block, 0.5f);
    ph.playing = false;
    ph.samplePos = block;
    const double afterPlayToStop = processSilenceEnergy(proc, 128);
    assert(afterPlayToStop == 0.0);

    // 5b. Stopped live monitoring with frozen timeSamples does NOT spuriously reset
    ph.playing = false;
    ph.samplePos = 0;
    proc.prepareToPlay(48000.0, block);
    feedImpulse(proc, block, 0.5f);
    ph.playing = false;
    ph.samplePos = 0;
    const double duringStoppedMonitor = processSilenceEnergy(proc, 128);
    assert(duringStoppedMonitor > 0.0);

    // 6. stateVersion=1 migration
    testStateMigration(proc, proc.state);
    std::printf("OK\n");
    return 0;
}
"""


def _extract_rt_block(cpp_text: str) -> str:
    m = re.search(r"//\s*RT_BEGIN[^\n]*\n(.*?)//\s*RT_END", cpp_text, re.S)
    if not m:
        return ""
    return m.group(1)


class TestCard1VdlBasesDawReady(unittest.TestCase):
    def test_release_resources_resets_engine(self):
        for name, base_dir in (("COMP", COMP_DIR), ("SAT", SAT_DIR)):
            with self.subTest(base=name):
                h = (base_dir / "source/PluginProcessor.h").read_text(encoding="utf-8")
                cpp = (base_dir / "source/PluginProcessor.cpp").read_text(encoding="utf-8")
                combined = h + "\n" + cpp
                m = re.search(r"releaseResources\s*\(\s*\)\s*(?:override\s*)?\{([^}]*)\}", combined, re.S)
                self.assertIsNotNone(m, f"{name}: releaseResources() body not found")
                self.assertIn("engine.reset()", m.group(1), f"{name}: releaseResources() must call engine.reset()")

    def test_playhead_transport_reset_and_rt_safety(self):
        for name, base_dir in (("COMP", COMP_DIR), ("SAT", SAT_DIR)):
            with self.subTest(base=name):
                h = (base_dir / "source/PluginProcessor.h").read_text(encoding="utf-8")
                cpp = (base_dir / "source/PluginProcessor.cpp").read_text(encoding="utf-8")
                rt = _extract_rt_block(cpp)
                self.assertTrue(rt, f"{name}: missing RT_BEGIN..RT_END block")
                for tok in ("getPlayHead()", "getPosition()", "getIsPlaying()", "getTimeInSamples()"):
                    self.assertIn(tok, rt, f"{name}: processBlock RT region missing {tok}")
                clean_rt = re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"', " ", rt, flags=re.S)
                self.assertEqual(
                    RT_FORBIDDEN_RE.findall(clean_rt),
                    [],
                    f"{name}: forbidden RT token in processBlock",
                )
                combined = h + "\n" + cpp
                self.assertTrue(
                    "wasPlaying_" in combined and "expectedSamplePos_" in combined,
                    f"{name}: missing transport tracking fields",
                )

    def test_state_version_migration(self):
        for name, base_dir in (("COMP", COMP_DIR), ("SAT", SAT_DIR)):
            with self.subTest(base=name):
                cpp = (base_dir / "source/PluginProcessor.cpp").read_text(encoding="utf-8")
                self.assertRegex(cpp, r"kStateVersion\s*=\s*1", f"{name}: missing kStateVersion = 1")
                self.assertIn('"stateVersion"', cpp, f"{name}: missing stateVersion XML attribute")
                self.assertIn("state.state.getType()", cpp, f"{name}: setStateInformation must use state.state.getType()")
                self.assertNotIn('hasTagName("STATE")', cpp, f"{name}: hardcoded STATE tag must be removed")
                self.assertIn("kStateVersion", cpp)

    def test_juce_8_0_12_pinned_consistently(self):
        comp_cmake = (COMP_DIR / "CMakeLists.txt").read_text(encoding="utf-8")
        self.assertIn("VDL_JUCE_DIR", comp_cmake)
        self.assertIn("FetchContent", comp_cmake)
        self.assertIn("8.0.12", comp_cmake)

        sat_readme = (SAT_DIR / "README.md").read_text(encoding="utf-8")
        self.assertIn("8.0.12", sat_readme)
        self.assertNotIn("9.0.4", sat_readme)

        sat_jucer = (SAT_DIR / "Project.jucer").read_text(encoding="utf-8")
        self.assertNotIn("juce_audio_processors_headless", sat_jucer)

    def test_sat_editor_and_gui_links(self):
        sat_h = (SAT_DIR / "source/PluginProcessor.h").read_text(encoding="utf-8")
        sat_cpp = (SAT_DIR / "source/PluginProcessor.cpp").read_text(encoding="utf-8")
        self.assertRegex(sat_h, r"hasEditor\s*\(\s*\)\s*const\s*override\s*\{\s*return\s+true\s*;\s*\}")
        self.assertIn("createEditor() override;", sat_h)
        self.assertNotIn("new juce::GenericAudioProcessorEditor", sat_h)
        self.assertIn("new juce::GenericAudioProcessorEditor(*this)", sat_cpp)

        sat_cmake = (SAT_DIR / "CMakeLists.txt").read_text(encoding="utf-8")
        self.assertIn("juce::juce_gui_basics", sat_cmake)
        self.assertIn("juce::juce_gui_extra", sat_cmake)
        self.assertIn("juce::juce_audio_utils", sat_cmake)

    def test_cpp17_behavioral_harness_asan_ubsan(self):
        for name, base_dir, macro in (
            ("COMP", COMP_DIR, "TEST_COMP"),
            ("SAT", SAT_DIR, "TEST_SAT"),
        ):
            with self.subTest(base=name):
                with tempfile.TemporaryDirectory() as td:
                    td_path = Path(td)
                    (td_path / "JuceHeader.h").write_text(MOCK_JUCE_HEADER, encoding="utf-8")
                    (td_path / "harness.cpp").write_text(HARNESS_CPP, encoding="utf-8")
                    exe = td_path / f"test_{name.lower()}"
                    cmd = [
                        "g++",
                        "-std=c++17",
                        "-O1",
                        "-Wall",
                        "-Wextra",
                        "-Werror",
                        "-fsanitize=address,undefined",
                        f"-D{macro}",
                        f"-I{td_path}",
                        f"-I{base_dir / 'source'}",
                        str(base_dir / "source/PluginProcessor.cpp"),
                        str(td_path / "harness.cpp"),
                        "-o",
                        str(exe),
                    ]
                    comp = subprocess.run(cmd, capture_output=True, text=True)
                    self.assertEqual(
                        comp.returncode,
                        0,
                        f"{name} compile failed:\n{comp.stdout}\n{comp.stderr}",
                    )
                    run = subprocess.run([str(exe)], capture_output=True, text=True)
                    self.assertEqual(
                        run.returncode,
                        0,
                        f"{name} harness failed:\n{run.stdout}\n{run.stderr}",
                    )
                    self.assertIn("OK", run.stdout)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
