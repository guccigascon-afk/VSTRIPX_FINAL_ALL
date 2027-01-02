// Offline transport for gmk audit-4b --dsp. fread/fwrite stay outside Engine::process.
#include "DspCore.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

int main(int argc, char** argv) {
#ifdef _WIN32
    if (_setmode(_fileno(stdin), _O_BINARY) == -1 || _setmode(_fileno(stdout), _O_BINARY) == -1) return 2;
#endif
    if (argc < 2) return 2;
    const double sr = std::atof(argv[1]);
    if (!std::isfinite(sr) || sr < 44100.0 || sr > 192000.0) return 2;
    vdl::Targets t;
    for (int i = 2; i < argc; ++i) {
        const char* eq = std::strchr(argv[i], '=');
        char* end = nullptr;
        const float v = eq ? std::strtof(eq + 1, &end) : NAN;
        if (!eq || !end || end == eq + 1 || *end || !std::isfinite(v)) return 2;
        const std::string k(argv[i], static_cast<size_t>(eq - argv[i]));
        if (k == "drive" && v >= -24.0f && v <= 12.0f) t.driveDb = v;
        else if (k == "output" && v >= -48.0f && v <= 24.0f) t.outputDb = v;
        else if (k == "mode" && v == static_cast<int>(v) && v >= 0 && v < vdl::kModes) t.mode = static_cast<int>(v);
        else if (k == "bypass" && (v == 0.0f || v == 1.0f)) t.bypass = (v == 1.0f);
        else if (k == "measurement" && (v == 0.0f || v == 1.0f)) t.measurement = (v == 1.0f);
        else return 2;
    }
    vdl::Engine engine;
    engine.prepare(sr);
    float buf[4096];
    float* ch[] = {buf};
    size_t n;
    while ((n = std::fread(buf, sizeof(float), 4096, stdin))) {
        engine.process(ch, 1, static_cast<int>(n), t);
        for (size_t i = 0; i < n; ++i) {
            if (!std::isfinite(buf[i])) return 2;
        }
        if (std::fwrite(buf, sizeof(float), n, stdout) != n) return 2;
    }
    return (std::ferror(stdin) || std::fflush(stdout)) ? 2 : 0;
}
