// Thread-local allocation accounting for realtime tests (from V-STRIP X tests/rt_guard.h).
#pragma once
#include <atomic>
#include <cstdlib>
#include <cstdio>
#include <cstring>
#include <cmath>
#include <new>
#include <memory>
#ifdef _WIN32
#include <malloc.h>
#endif

#if defined(__GNUC__) || defined(__clang__)
#define RT_NOINLINE __attribute__((noinline))
#else
#define RT_NOINLINE
#endif

static thread_local bool rt_armed = false;
static thread_local unsigned long rt_allocations = 0, rt_frees = 0;
static inline void rt_hit() noexcept { if (rt_armed) ++rt_allocations; }
static inline void rt_release() noexcept { if (rt_armed) ++rt_frees; }

RT_NOINLINE void* operator new(std::size_t n) {
    rt_hit();
    if (auto* p = std::malloc(n ? n : 1)) return p;
    throw std::bad_alloc();
}
RT_NOINLINE void* operator new[](std::size_t n) { return ::operator new(n); }
RT_NOINLINE void* operator new(std::size_t n, const std::nothrow_t&) noexcept {
    try { return ::operator new(n); } catch (...) { return nullptr; }
}
RT_NOINLINE void* operator new[](std::size_t n, const std::nothrow_t& t) noexcept { return ::operator new(n, t); }
RT_NOINLINE void operator delete(void* p) noexcept { rt_release(); std::free(p); }
RT_NOINLINE void operator delete[](void* p) noexcept { ::operator delete(p); }
RT_NOINLINE void operator delete(void* p, std::size_t) noexcept { ::operator delete(p); }
RT_NOINLINE void operator delete[](void* p, std::size_t) noexcept { ::operator delete(p); }
RT_NOINLINE void operator delete(void* p, const std::nothrow_t&) noexcept { ::operator delete(p); }
RT_NOINLINE void operator delete[](void* p, const std::nothrow_t&) noexcept { ::operator delete(p); }

RT_NOINLINE void* operator new(std::size_t n, std::align_val_t a) {
    rt_hit();
    void* p = nullptr;
#ifdef _WIN32
    p = _aligned_malloc(n ? n : 1, static_cast<size_t>(a));
#else
    if (posix_memalign(&p, static_cast<size_t>(a), n ? n : 1)) p = nullptr;
#endif
    if (!p) throw std::bad_alloc();
    return p;
}
RT_NOINLINE void* operator new[](std::size_t n, std::align_val_t a) { return ::operator new(n, a); }
RT_NOINLINE void* operator new(std::size_t n, std::align_val_t a, const std::nothrow_t&) noexcept {
    try { return ::operator new(n, a); } catch (...) { return nullptr; }
}
RT_NOINLINE void* operator new[](std::size_t n, std::align_val_t a, const std::nothrow_t& t) noexcept { return ::operator new(n, a, t); }
RT_NOINLINE void operator delete(void* p, std::align_val_t) noexcept {
    rt_release();
#ifdef _WIN32
    _aligned_free(p);
#else
    std::free(p);
#endif
}
RT_NOINLINE void operator delete[](void* p, std::align_val_t a) noexcept { ::operator delete(p, a); }
RT_NOINLINE void operator delete(void* p, std::size_t, std::align_val_t a) noexcept { ::operator delete(p, a); }
RT_NOINLINE void operator delete[](void* p, std::size_t, std::align_val_t a) noexcept { ::operator delete(p, a); }
RT_NOINLINE void operator delete(void* p, std::align_val_t a, const std::nothrow_t&) noexcept { ::operator delete(p, a); }
RT_NOINLINE void operator delete[](void* p, std::align_val_t a, const std::nothrow_t&) noexcept { ::operator delete(p, a); }

#ifdef VDL_WRAP_C_HEAP
extern "C" {
void* __real_malloc(size_t);
void* __real_calloc(size_t, size_t);
void* __real_realloc(void*, size_t);
void  __real_free(void*);
void* __wrap_malloc(size_t n) { rt_hit(); return __real_malloc(n); }
void* __wrap_calloc(size_t n, size_t s) { rt_hit(); return __real_calloc(n, s); }
void* __wrap_realloc(void* p, size_t n) { rt_hit(); return __real_realloc(p, n); }
void  __wrap_free(void* p) { rt_release(); __real_free(p); }
}
#endif
