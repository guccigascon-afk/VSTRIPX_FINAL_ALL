// Header hygiene test TU 1: <immintrin.h> included BEFORE gmk_dk_runtime.h
#if defined(_MSC_VER) && (defined(_M_X64) || defined(_M_AMD64))
#include <intrin.h>
#include <immintrin.h>
#elif (defined(__GNUC__) || defined(__clang__)) && defined(__x86_64__)
#include <immintrin.h>
#include <x86intrin.h>
#endif
#include "mp573/gmk_dk_runtime.h"

int hdrHygieneBeforeCheck() {
    gmkdk::Model m;
    return m.hasAvx2 ? 1 : 0;
}
