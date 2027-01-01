/* LD_PRELOAD helper of hph_check.py (Linux, glibc). hph reads mallinfo2() right before and right after every process() call; mallinfo2 covers the
   whole program, so memory work of the plugin's message thread counts as a fault of the audio call. Between the two reads this file counts heap calls
   per thread. At exit it writes to the file
   $GMK_HPH_HEAP: # heap calls inside process(): same thread N, other threads M (.. calls watched)   (N = the audio call itself) */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <malloc.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>
static __thread int busy;
static _Atomic int armed, owner, init_state;
static _Atomic long same, other, calls;
static void *(*r_malloc)(size_t), *(*r_calloc)(size_t, size_t), *(*r_realloc)(void *, size_t), *(*r_memalign)(size_t, size_t), *(*r_valloc)(size_t), *(*r_pvalloc)(size_t);
static int (*r_posix)(void **, size_t, size_t);
static void (*r_free)(void *);
static char boot[65536];
static _Atomic size_t used;                                /* dlsym itself may allocate before the real functions are known */
static void *early(size_t n) {
    size_t step = (n + 15) & ~(size_t)15;
    size_t off = atomic_fetch_add_explicit(&used, step, memory_order_relaxed);
    return off + step <= sizeof boot ? boot + off : 0;
}
static void ensure_init(void) {
    if (atomic_load_explicit(&init_state, memory_order_acquire) == 2) return;
    int expected = 0;
    if (atomic_compare_exchange_strong_explicit(&init_state, &expected, 1, memory_order_acq_rel, memory_order_acquire)) {
        busy = 1;
        r_calloc = dlsym(RTLD_NEXT, "calloc");
        r_realloc = dlsym(RTLD_NEXT, "realloc");
        r_memalign = dlsym(RTLD_NEXT, "memalign");
        r_free = dlsym(RTLD_NEXT, "free");
        r_valloc = dlsym(RTLD_NEXT, "valloc");
        r_pvalloc = dlsym(RTLD_NEXT, "pvalloc");
        r_posix = dlsym(RTLD_NEXT, "posix_memalign");
        r_malloc = dlsym(RTLD_NEXT, "malloc");
        busy = 0;
        atomic_store_explicit(&init_state, 2, memory_order_release);
    } else {
        while (atomic_load_explicit(&init_state, memory_order_acquire) != 2) {
            /* Wait for initializing thread to publish real symbols. */
        }
    }
}
static void count(void) {
    if (atomic_load_explicit(&armed, memory_order_acquire) && !busy) {
        _Atomic long *slot = (int)syscall(SYS_gettid) == atomic_load_explicit(&owner, memory_order_acquire) ? &same : &other;
        atomic_fetch_add_explicit(slot, 1, memory_order_relaxed);
    }
}
void *malloc(size_t n) {
    if (atomic_load_explicit(&init_state, memory_order_acquire) != 2) { if (busy) return early(n); ensure_init(); }
    count(); return r_malloc(n);
}
void *calloc(size_t a, size_t b) {
    if (atomic_load_explicit(&init_state, memory_order_acquire) != 2) { if (busy) return early(a * b); ensure_init(); }
    count(); return r_calloc(a, b);
}
void *realloc(void *p, size_t n) {
    if (atomic_load_explicit(&init_state, memory_order_acquire) != 2) {
        if (busy) {
            void *np = early(n);
            if (np && p && ((char *)p >= boot && (char *)p < boot + sizeof boot)) memcpy(np, p, n);
            return np;
        }
        ensure_init();
    }
    count(); return r_realloc(p, n);
}
void *memalign(size_t a, size_t n) {
    if (atomic_load_explicit(&init_state, memory_order_acquire) != 2) { if (busy) return early(n); ensure_init(); }
    count(); return r_memalign(a, n);
}
void *aligned_alloc(size_t a, size_t n) { return memalign(a, n); }
int posix_memalign(void **p, size_t a, size_t n) {
    if (atomic_load_explicit(&init_state, memory_order_acquire) != 2) {
        if (busy) { void *q = early(n); if (!q) return 12; *p = q; return 0; }
        ensure_init();
    }
    count(); return r_posix(p, a, n);
}
void *valloc(size_t n) {
    if (atomic_load_explicit(&init_state, memory_order_acquire) != 2) { if (busy) return early(n); ensure_init(); }
    count(); return r_valloc(n);
}
void *pvalloc(size_t n) {
    if (atomic_load_explicit(&init_state, memory_order_acquire) != 2) { if (busy) return early(n); ensure_init(); }
    count(); return r_pvalloc(n);
}
void free(void *p) {
    if (!p || ((char *)p >= boot && (char *)p < boot + sizeof boot)) return;
    if (atomic_load_explicit(&init_state, memory_order_acquire) != 2) { if (busy) return; ensure_init(); }
    count(); r_free(p);
}
struct mallinfo2 mallinfo2(void) {
    static struct mallinfo2 (*real)(void);
    struct mallinfo2 (*fn)(void) = __atomic_load_n(&real, __ATOMIC_ACQUIRE);
    if (!fn) {
        busy = 1;
        fn = dlsym(RTLD_NEXT, "mallinfo2");
        __atomic_store_n(&real, fn, __ATOMIC_RELEASE);
        busy = 0;
    }
    int end = atomic_exchange_explicit(&armed, 0, memory_order_acq_rel);
    struct mallinfo2 m = fn();
    if (end) {
        atomic_fetch_add_explicit(&calls, 1, memory_order_relaxed);
    } else {
        atomic_store_explicit(&owner, (int)syscall(SYS_gettid), memory_order_release);
        atomic_store_explicit(&armed, 1, memory_order_release);
    }
    return m;
}
__attribute__((destructor)) static void report(void) {
    atomic_store_explicit(&armed, 0, memory_order_release);
    const char *path = getenv("GMK_HPH_HEAP");
    long n_calls = atomic_load_explicit(&calls, memory_order_relaxed);
    FILE *f = n_calls && path ? fopen(path, "w") : 0;
    if (f) {
        fprintf(
            f,
            "# heap calls inside process(): same thread %ld, other threads %ld (%ld calls watched)\n",
            atomic_load_explicit(&same, memory_order_relaxed),
            atomic_load_explicit(&other, memory_order_relaxed),
            n_calls
        );
        fclose(f);
    }
}
