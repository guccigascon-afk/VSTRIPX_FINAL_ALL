// mp573_render: runs MP573Engine (the plugin DSP, oversampling included) on a raw float64 mono file at a host rate.
// usage: mp573_render <hostRate> <mode 0|1> <gainIndex 0..5> <trimDb> <in.f64> <out.f64> [block] [targetFit 0|1]
// Output is shifted by the reported latency, so it lines up with the input. Prints CPU and Newton failures.
#include "../Source/Engine.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>

int main(int argc, char** argv) {
    if (argc < 7) { std::fprintf(stderr, "usage: mp573_render rate mode gain trimDb in out [block] [targetFit]\n"); return 2; }
    const double fs = std::atof(argv[1]); const int mode = std::atoi(argv[2]), gain = std::atoi(argv[3]);
    const float trim = (float) std::atof(argv[4]); const int B = argc > 7 ? std::atoi(argv[7]) : 512;
    const bool fitOn = argc > 8 ? (std::atoi(argv[8]) != 0) : true;
    std::vector<double> in; { FILE* f = std::fopen(argv[5], "rb"); if (!f) { std::fprintf(stderr, "cannot open %s\n", argv[5]); return 1; } double x; while (std::fread(&x, 8, 1, f) == 1) in.push_back(x); std::fclose(f); }
    MP573Engine e; e.setParams(mode, gain, trim, fitOn); e.prepare(fs, B, 1);
    const int lat = e.latencySamples();
    std::vector<float> buf(in.size() + (size_t) lat + (size_t) B, 0.0f);
    for (size_t i = 0; i < in.size(); ++i) buf[i] = (float) in[i];
    auto t0 = std::chrono::steady_clock::now();
    const char* t2 = std::getenv("TRIM2");                  // optional: switch trim to TRIM2 at the half (realtime glide test)
    for (size_t pos = 0; pos < buf.size(); pos += (size_t) B) {
        if (t2 && pos >= in.size() / 2 && pos < in.size() / 2 + (size_t) B) e.setParams(mode, gain, (float) std::atof(t2), fitOn);
        const size_t n = std::min((size_t) B, buf.size() - pos);
        float* ch[1] = { buf.data() + pos };
        juce::dsp::AudioBlock<float> blk(ch, 1, n);
        e.process(blk);
    }
    const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    FILE* o = std::fopen(argv[6], "wb"); if (!o) { std::fprintf(stderr, "cannot write %s\n", argv[6]); return 1; }
    for (size_t i = 0; i < in.size(); ++i) { double y = buf[i + (size_t) lat]; std::fwrite(&y, 8, 1, o); }
    std::fclose(o);
    std::fprintf(stderr, "latency %d | %.2f%% of one core per channel at %.0f Hz host (%.1fx realtime) | newton failures %ld\n",
                 lat, 100.0 * sec / (buf.size() / fs), fs, (buf.size() / fs) / sec, e.newtonFailures());
}
