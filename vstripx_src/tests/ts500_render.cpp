// VDLTS500 0.1.6 standalone reference for the alias gate: frozen 15 ips / Sat ~ (Mid) / EQ ~, sine in, float32 mono out.
// usage: ts500_render <rate> <freq> <dBFS> <driveDb>    or    ts500_render <rate> - <gainDb> <driveDb>  (float32 stdin, scaled)   build: g++ -O2 -std=c++17 -I<VDLTS500_0_1_6>/source ts500_render.cpp
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include "DspCore.h"
int main(int argc, char** argv) {
    if (argc < 5) return 2;
    const double rate = std::atof(argv[1]), f0 = std::atof(argv[2]), db = std::atof(argv[3]);
    static vdl::Engine e; e.prepare(rate);
    vdl::Targets t; t.driveDb = static_cast<float>(std::atof(argv[4])); t.mode = 1; t.speed = 1; t.eq = 1;
    std::vector<float> l, r;
    if (argv[2][0] == '-' && argv[2][1] == 0) {   // external signal: the strip's own pre-TS500 signal
        float v;
        while (std::fread(&v, 4, 1, stdin) == 1) l.push_back(static_cast<float>(v * std::pow(10, db / 20)));
    } else {
        l.resize(static_cast<size_t>(rate * 2.5));
        for (size_t i = 0; i < l.size(); ++i) l[i] = static_cast<float>(std::pow(10, db / 20) * std::sin(2 * M_PI * f0 * i / rate));
    }
    const int n = static_cast<int>(l.size());
    r = l;
    for (int i = 0; i < n; i += 512) { float* c[2] = {l.data() + i, r.data() + i}; e.process(c, 1, std::min(512, n - i), t); }
    std::fwrite(l.data(), 4, n, stdout);
}
