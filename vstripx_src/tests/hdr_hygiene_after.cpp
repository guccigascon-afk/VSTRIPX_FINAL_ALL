// Header hygiene test TU 2: gmk_dk_runtime.h included BEFORE <immintrin.h> / <x86intrin.h>
#include "mp573/gmk_dk_runtime.h"
#if defined(_MSC_VER) && (defined(_M_X64) || defined(_M_AMD64))
#include <intrin.h>
#include <immintrin.h>
#elif (defined(__GNUC__) || defined(__clang__)) && defined(__x86_64__)
#include <immintrin.h>
#include <x86intrin.h>
#endif

int hdrHygieneAfterCheck() {
    gmkdk::Model m;
    return m.hasAvx2 ? 1 : 0;
}
