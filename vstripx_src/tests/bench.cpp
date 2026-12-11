// CPU bench: % of one core for stereo realtime, thread CPU time, after prepare.
// usage: bench <rate> <seconds> [param=value ...] [level=dB]; program = noise + tones, -22.8 dBFS rms / -13.6 dBFS peak at level=0.
#include "Strip.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <iterator>
#include <string_view>
#include <vector>
#ifdef _WIN32
#include <windows.h>
#endif

static double cpu() {
#ifdef _WIN32
    FILETIME created{}, exited{}, kernel{}, user{};
    if (!GetThreadTimes(GetCurrentThread(), &created, &exited, &kernel, &user)) std::exit(3);
    auto ticks = [](FILETIME t) { return (static_cast<unsigned long long>(t.dwHighDateTime) << 32) | t.dwLowDateTime; };
    return static_cast<double>(ticks(kernel) + ticks(user)) * 1e-7;
#else
    timespec t;
    if (clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t)) std::exit(3);
    return t.tv_sec + 1e-9 * t.tv_nsec;
#endif
}

int main(int argc, char** argv) {
    if (argc < 3) return 2;
    const double rate = std::atof(argv[1]), seconds = std::atof(argv[2]);
    if (!(rate >= 8000 && rate <= 384000 && seconds > 0 && seconds <= 3600)) return 2;
    float p[vtrc::parameterCount];
    for (int i = 0; i < vtrc::parameterCount; ++i) p[i] = vtrc::kDefault[i];
    float level = 1.0f;   // level=<dB>: program gain (1.1.1 worst-case CPU gate)
    for (int a = 3; a < argc; ++a) {
        const char* eq = std::strchr(argv[a], '=');
        if (!eq) return 2;
        const std::string_view key(argv[a], static_cast<size_t>(eq - argv[a]));
        if (key == "level") { level = static_cast<float>(std::pow(10.0, std::atof(eq + 1) / 20.0)); continue; }
        const auto it = std::find(std::begin(vtrc::kId), std::end(vtrc::kId), key);
        if (it == std::end(vtrc::kId)) return 2;
        p[it - std::begin(vtrc::kId)] = static_cast<float>(std::atof(eq + 1));
    }
    static vtrc::Engine e;
    e.prepare(rate);
    const int block = 256, total = static_cast<int>(rate * seconds);
    std::vector<float> l(block), r(block);
    float* ch[2] = {l.data(), r.data()};
    unsigned s = 1; float lp = 0;
    double used = 0;
    for (int n = 0; n < total; n += block) {
        const int count = std::min(block, total - n);
        for (int i = 0; i < count; ++i) {
            s = s * 1664525u + 1013904223u;
            const float w = (static_cast<float>(s >> 8) / 16777216.0f - 0.5f);
            lp += 0.05f * (w - lp);
            const double t = (n + i) / rate;
            l[i] = 0.08f * std::sin(6.283185307 * 110 * t) + 0.05f * std::sin(6.283185307 * 1870 * t) + 0.6f * lp;
            l[i] *= level;
            r[i] = 0.9f * l[i];
        }
        const double t0 = cpu();
        e.process(ch, 2, count, p, false);
        used += cpu() - t0;
    }
    std::printf("%.3f\n", 100.0 * used / seconds);
    return 0;
}
