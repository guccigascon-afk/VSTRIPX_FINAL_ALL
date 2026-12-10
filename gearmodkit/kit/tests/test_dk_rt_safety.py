#!/usr/bin/env python3
"""0.16.0 C++ DK Runtime RT-Safety & Header-Hygiene Test.
Verifies:
  1. #include <immintrin.h> BEFORE gmk_dk_runtime.h compiles cleanly with -std=c++17 -O2 -Wall -Wextra -Werror.
  2. #include <immintrin.h> AFTER  gmk_dk_runtime.h compiles cleanly with -std=c++17 -O2 -Wall -Wextra -Werror.
  3. Global operator new counter asserts 0 heap allocations during resetStatesToDC(), resetToDC(),
     RT setPots(), and processSample() (both quiet fast-path and hot nonlinear signal).
  4. Compile-time GMK_DEV_MASK and emitted constexpr M/NS/NV/kDevMask work cleanly.
Usage: python3 -I kit/tests/test_dk_rt_safety.py <path/to/gmk.py>"""
import os
import shutil
import subprocess
import sys
import tempfile

GMK = os.path.abspath(sys.argv[1])
cc = shutil.which("g++") or shutil.which("clang++")
if not cc:
    print("NOT RUN: g++ or clang++ not installed")
    sys.exit(3)

td = tempfile.mkdtemp(prefix="gmk_rt_")
fails = []
try:
    net_p = os.path.join(td, "bjt_pot.net")
    lib_p = os.path.join(td, "m.lib")
    map_p = os.path.join(td, "m.tsv")
    out_d = os.path.join(td, "emit")

    open(net_p, "w", encoding="utf-8").write(
        ".section MAIN 1\n"
        "C1 C 10u 1=IN 2=B1\n"
        "R1 R 47k 1=VCC 2=B1\n"
        "R2 R 10k 1=B1 2=0V\n"
        "Q1 NPN QTEST C=C1 B=B1 E=E1\n"
        "RC R 4k7 1=VCC 2=C1\n"
        "RE R 1k 1=E1 2=0V\n"
        "C2 C 10u 1=C1 2=P_HI\n"
        "P1 POT 10k HI=P_HI W=OUT LO=0V\n"
        "RL R 100k 1=OUT 2=0V\n"
    )
    open(lib_p, "w", encoding="utf-8").write(
        "* gmk: UNVERIFIED src=test\n"
        ".MODEL QTEST NPN (IS=1e-14 BF=200 NF=1.0 VAF=100)\n"
    )
    open(map_p, "w", encoding="utf-8").write("VCC\t-\tfixture\tPROXY\t24\n")

    r_emit = subprocess.run(
        [sys.executable, "-I", GMK, "dk", "emit", net_p, "--models", lib_p, "--map", map_p,
         "--gnd", "0V", "--in", "IN", "--out", "OUT", "--config", "MAIN=P1=0.5",
         "--name", "rt", "--outdir", out_d],
        capture_output=True, text=True, timeout=120
    )
    if r_emit.returncode != 0:
        fails.append("dk emit failed:\n" + r_emit.stdout + r_emit.stderr)
    else:
        # 1. Include <immintrin.h> BEFORE gmk_dk_runtime.h
        tu1 = os.path.join(out_d, "tu_before.cpp")
        open(tu1, "w", encoding="utf-8").write(
            "#if defined(__x86_64__) || defined(_M_X64)\n"
            "#include <immintrin.h>\n"
            "#endif\n"
            "#define GMK_DK_FASTPATH 1\n"
            '#include "rt_dk.h"\n'
            "static_assert(rt::M > 0 && rt::NS > 0 && rt::NV > 0, \"compile-time dims\");\n"
            "static_assert((rt::kDevMask & (1u << 1)) != 0u, \"BJT bit in kDevMask\");\n"
            "int main() { gmkdk::Model m; m.prepare(*rt::configs[0], 48000.0, nullptr); return m.dcok ? 0 : 1; }\n"
        )
        b1 = os.path.join(out_d, "tu_before")
        rc1 = subprocess.run(
            [cc, "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", tu1, "-o", b1],
            capture_output=True, text=True, timeout=120
        )
        if rc1.returncode != 0:
            fails.append("TU1 (<immintrin.h> BEFORE gmk_dk_runtime.h) compile failed:\n" + rc1.stderr)

        # 2. Include <immintrin.h> AFTER gmk_dk_runtime.h + zero-allocation RT audit
        tu2 = os.path.join(out_d, "tu_after_rt.cpp")
        open(tu2, "w", encoding="utf-8").write(
            "#define GMK_DK_FASTPATH 1\n"
            "#define GMK_DEV_MASK 0x2u\n"
            '#include "rt_dk.h"\n'
            "#if defined(__x86_64__) || defined(_M_X64)\n"
            "#include <immintrin.h>\n"
            "#endif\n"
            "#include <atomic>\n"
            "#include <cmath>\n"
            "#include <cstdio>\n"
            "#include <cstdlib>\n"
            "#include <new>\n"
            "\n"
            "static std::atomic<bool> g_count{false};\n"
            "static std::atomic<int> g_allocs{0};\n"
            "__attribute__((noinline)) void* operator new(std::size_t n) {\n"
            "    if (g_count.load(std::memory_order_relaxed)) g_allocs.fetch_add(1, std::memory_order_relaxed);\n"
            "    void* p = std::malloc(n ? n : 1);\n"
            "    if (!p) throw std::bad_alloc();\n"
            "    return p;\n"
            "}\n"
            "__attribute__((noinline)) void operator delete(void* p) noexcept { std::free(p); }\n"
            "__attribute__((noinline)) void operator delete(void* p, std::size_t) noexcept { ::operator delete(p); }\n"
            "\n"
            "int main() {\n"
            "    gmkdk::Model m;\n"
            "    m.prepare(*rt::configs[0], 48000.0, nullptr);\n"
            "    if (!m.dcok) { std::fprintf(stderr, \"dcok=0\\n\"); return 1; }\n"
            "    g_allocs.store(0);\n"
            "    g_count.store(true);\n"
            "    m.resetStatesToDC();\n"
            "    m.resetToDC();\n"
            "    const double pts[] = {0.1, 0.3, 0.5, 0.7, 0.9};\n"
            "    for (double p : pts) {\n"
            "        m.setPots(&p, false);\n"
            "        m.resetStatesToDC();\n"
            "        for (int i = 0; i < 256; ++i) {\n"
            "            double u = (i < 128 ? 0.001 : 0.8) * std::sin(2.0 * 3.14159265358979323846 * 1000.0 * i / 48000.0);\n"
            "            double y = m.processSample(u);\n"
            "            if (!std::isfinite(y)) { g_count.store(false); std::fprintf(stderr, \"non-finite y\\n\"); return 2; }\n"
            "        }\n"
            "    }\n"
            "    g_count.store(false);\n"
            "    int allocs = g_allocs.load();\n"
            "    if (allocs != 0) { std::fprintf(stderr, \"FAIL RT allocs=%d\\n\", allocs); return 3; }\n"
            "    if (m.fails != 0) { std::fprintf(stderr, \"FAIL newton fails=%ld\\n\", m.fails); return 4; }\n"
            "    std::printf(\"RT_OK allocs=%d fails=%ld\\n\", allocs, m.fails);\n"
            "    return 0;\n"
            "}\n"
        )
        b2 = os.path.join(out_d, "tu_after_rt")
        rc2 = subprocess.run(
            [cc, "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", tu2, "-o", b2],
            capture_output=True, text=True, timeout=120
        )
        if rc2.returncode != 0:
            fails.append("TU2 (<immintrin.h> AFTER gmk_dk_runtime.h) compile failed:\n" + rc2.stderr)
        else:
            rr = subprocess.run([b2], capture_output=True, text=True, timeout=60)
            if rr.returncode != 0 or "RT_OK allocs=0" not in rr.stdout:
                fails.append(f"TU2 RT run failed (rc={rr.returncode}):\n{rr.stdout}\n{rr.stderr}")
finally:
    shutil.rmtree(td, ignore_errors=True)

print("FAIL:\n" + "\n".join(fails) if fails else "PASS (header order before/after <immintrin.h>, -Wall -Wextra -Werror, 0 RT allocs)")
sys.exit(1 if fails else 0)
