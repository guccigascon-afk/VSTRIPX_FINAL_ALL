// 1.1.1: two-lane double helper for the preamp linear update. Separate multiply and add (no FMA contraction), so
// every lane follows the same rounding sequence as the scalar loop it replaces (bit-identical on SSE2).
#pragma once
#include <cmath>
#if defined(__SSE2__) || defined(_M_X64) || defined(_M_AMD64) || (defined(_M_IX86_FP) && _M_IX86_FP >= 2)
#include <emmintrin.h>
namespace simd2 {
struct D2 { __m128d v; };
inline D2 load(const double* p) noexcept { return {_mm_loadu_pd(p)}; }
inline D2 set1(double x) noexcept { return {_mm_set1_pd(x)}; }
inline D2 pack(double a, double b) noexcept { return {_mm_set_pd(b, a)}; }
inline D2 add(D2 a, D2 b) noexcept { return {_mm_add_pd(a.v,b.v)}; }
inline D2 sub(D2 a, D2 b) noexcept { return {_mm_sub_pd(a.v,b.v)}; }
inline D2 mul(D2 a, D2 b) noexcept { return {_mm_mul_pd(a.v,b.v)}; }
inline D2 div(D2 a, D2 b) noexcept { return {_mm_div_pd(a.v,b.v)}; }
inline D2 sqrt(D2 x) noexcept { return {_mm_sqrt_pd(x.v)}; }
inline D2 madd(D2 acc, D2 a, D2 b) noexcept { return {_mm_add_pd(acc.v, _mm_mul_pd(a.v, b.v))}; }
inline void store(double* p, D2 a) noexcept { _mm_storeu_pd(p, a.v); }
}
#elif defined(__ARM_NEON) && defined(__aarch64__)
#include <arm_neon.h>
namespace simd2 {
struct D2 { float64x2_t v; };
inline D2 load(const double* p) noexcept { return {vld1q_f64(p)}; }
inline D2 set1(double x) noexcept { return {vdupq_n_f64(x)}; }
inline D2 pack(double a, double b) noexcept { return {vsetq_lane_f64(b, vdupq_n_f64(a), 1)}; }
inline D2 add(D2 a, D2 b) noexcept { return {vaddq_f64(a.v,b.v)}; }
inline D2 sub(D2 a, D2 b) noexcept { return {vsubq_f64(a.v,b.v)}; }
inline D2 mul(D2 a, D2 b) noexcept { return {vmulq_f64(a.v,b.v)}; }
inline D2 div(D2 a, D2 b) noexcept { return {vdivq_f64(a.v,b.v)}; }
inline D2 sqrt(D2 x) noexcept { return {vsqrtq_f64(x.v)}; }
inline D2 madd(D2 acc, D2 a, D2 b) noexcept { return {vaddq_f64(acc.v, vmulq_f64(a.v, b.v))}; }
inline void store(double* p, D2 a) noexcept { vst1q_f64(p, a.v); }
}
#else
namespace simd2 {
struct D2 { double v[2]; };
inline D2 load(const double* p) noexcept { return {{p[0], p[1]}}; }
inline D2 set1(double x) noexcept { return {{x, x}}; }
inline D2 pack(double a, double b) noexcept { return {{a,b}}; }
inline D2 add(D2 a, D2 b) noexcept { return {{a.v[0]+b.v[0],a.v[1]+b.v[1]}}; }
inline D2 sub(D2 a, D2 b) noexcept { return {{a.v[0]-b.v[0],a.v[1]-b.v[1]}}; }
inline D2 mul(D2 a, D2 b) noexcept { return {{a.v[0]*b.v[0],a.v[1]*b.v[1]}}; }
inline D2 div(D2 a, D2 b) noexcept { return {{a.v[0]/b.v[0],a.v[1]/b.v[1]}}; }
inline D2 sqrt(D2 x) noexcept { return {{std::sqrt(x.v[0]),std::sqrt(x.v[1])}}; }
inline D2 madd(D2 acc, D2 a, D2 b) noexcept { return {{acc.v[0] + a.v[0] * b.v[0], acc.v[1] + a.v[1] * b.v[1]}}; }
inline void store(double* p, D2 a) noexcept { p[0] = a.v[0]; p[1] = a.v[1]; }
}
#endif
