// Offline renderer: raw float32 on stdin/stdout, same engine and parameter units as the plugin.
// usage: render <rate> [channels=1|2] [param=value ...] [bypass=0|1] [block=N]   (param names from Params.h)
// Channels=2 reads interleaved stereo. The last block's meters go to stderr.
#include "Strip.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string_view>
#include <vector>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

int main(int argc, char** argv) {
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY); _setmode(_fileno(stdout), _O_BINARY);
#endif
    if (argc < 2) return 2;
    const double rate = std::atof(argv[1]);
    float params[vtrc::parameterCount];
    for (int i = 0; i < vtrc::parameterCount; ++i) params[i] = vtrc::kDefault[i];
    int channels = 1, block = 512; bool bypass = false;
    for (int a = 2; a < argc; ++a) {
        const char* eq = std::strchr(argv[a], '=');
        if (!eq) return 2;
        const std::string_view key(argv[a], static_cast<size_t>(eq - argv[a]));
        const float v = static_cast<float>(std::atof(eq + 1));
        bool found = false;
        for (int i = 0; i < vtrc::parameterCount; ++i) if (key == vtrc::kId[i]) { params[i] = v; found = true; }
        if (key == "channels") { channels = v > 1.5f ? 2 : 1; found = true; }
        if (key == "bypass") { bypass = v > 0.5f; found = true; }
        if (key == "block") {
            if (!std::isfinite(v) || v < 1 || v > (1 << 20) || std::floor(v) != v) return 2;
            block = static_cast<int>(v);
            found = true;
        }
        if (!found) { std::fprintf(stderr, "unknown key\n"); return 2; }
    }
    static vtrc::Engine engine;
    engine.prepare(rate);
    std::vector<float> in(static_cast<size_t>(block * channels)), l(block), r(block);
    float* ch[2] = {l.data(), r.data()};
    vtrc::Meters m;
    while (const size_t got = std::fread(in.data(), sizeof(float), in.size(), stdin)) {
        if (got % channels != 0) return 2;
        const int n = static_cast<int>(got / channels);
        for (int i = 0; i < n; ++i) { l[i] = in[i * channels]; r[i] = channels == 2 ? in[i * 2 + 1] : 0; }
        m = engine.process(ch, channels, n, params, bypass);
        for (int i = 0; i < n; ++i) { in[i * channels] = l[i]; if (channels == 2) in[i * 2 + 1] = r[i]; }
        std::fwrite(in.data(), sizeof(float), static_cast<size_t>(n * channels), stdout);
    }
    std::fprintf(stderr, "preampVu %.3f compressGr %.3f outputVu %.3f\n", m.preampVu, m.compressGr, m.outputVu);
    return 0;
}
