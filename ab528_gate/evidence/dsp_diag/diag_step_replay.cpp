#include <cstdlib>
#include <complex>
#include <sstream>
#include <vector>
#include <algorithm>
#include <cstdio>
#include <cmath>
#include <cstring>
#include <string>
#include <memory>
#include <chrono>
#include <array>
#include <map>
#include <functional>
#include <cstdint>
#include <atomic>
#include <thread>
#include <mutex>
#include <limits>
#include <numeric>
#define private public
#define protected public
#include "gear_dk.h"
int main() {
    gmkdk::Model m;
    setenv("GMK_TRACE","",1); unsetenv("GMK_TRACE");
    m.prepare(*gear::configs[0], 48000.0*8, nullptr);

    for (auto& d : m.dev) { if (d.kind == 2) { d.p[2] = 0.0; d.p[4] = 0.0; } if (d.kind == 6) d.p[10] = 0.0; }
    m.rebuild(0.0); m.luValid = false; std::fill(m.v.begin(), m.v.end(), 0.0);
    for (int st = 1; st <= 20; ++st) {
        double a = double(st) / 20;
        for (int q = 0; q < m.nv; ++q) m.pin[q] = a * m.Pdc[q];
        m.luValid = false; m.vsave = m.v;
        if (st == 7) setenv("GMK_TRACE","1",1); else unsetenv("GMK_TRACE");
        bool plain = m.newton(m.pin.data(), (st == 7 ? 60 : 200), 1e-10);
        bool ok = plain;
        if (!plain && st != 7) { m.v = m.vsave; m.vprev = m.vsave; m.vpp = m.vsave; m.luValid = false; ok = m.newton(m.pin.data(), 200, 1e-10, true); }
        std::printf("step %2d a=%.2f plain=%d final=%d maxit=%ld\n", st, a, (int)plain, (int)ok, m.maxit);
    }
    return 0;
}
