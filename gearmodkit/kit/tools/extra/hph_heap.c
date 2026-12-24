/* LD_PRELOAD helper of hph_check.py (Linux, glibc). hph reads mallinfo2() right before and right after every process() call; mallinfo2 covers the
   whole program, so memory work of the plugin's message thread counts as a fault of the audio call. Between the two reads this file counts heap calls
   per thread. At exit it writes to the file
   $GMK_HPH_HEAP: # heap calls inside process(): same thread N, other threads M (.. calls watched)   (N = the audio call itself) */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <malloc.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>
static __thread int busy;
static volatile int armed, owner;
static volatile long same, other, calls;
static void *(*r_malloc)(size_t), *(*r_calloc)(size_t, size_t), *(*r_realloc)(void *, size_t), *(*r_memalign)(size_t, size_t), *(*r_valloc)(size_t), *(*r_pvalloc)(size_t);
static int (*r_posix)(void **, size_t, size_t);
static void (*r_free)(void *);
static char boot[65536]; static size_t used;              /* dlsym itself may allocate before the real functions are known */
static void *early(size_t n) { void *p = boot + used; used += (n + 15) & ~(size_t)15; return used <= sizeof boot ? p : 0; }
static void init(void) {
    busy = 1;
    r_calloc = dlsym(RTLD_NEXT, "calloc"); r_realloc = dlsym(RTLD_NEXT, "realloc"); r_memalign = dlsym(RTLD_NEXT, "memalign"); r_free = dlsym(RTLD_NEXT, "free");
    r_valloc = dlsym(RTLD_NEXT, "valloc"); r_pvalloc = dlsym(RTLD_NEXT, "pvalloc"); r_posix = dlsym(RTLD_NEXT, "posix_memalign");
    r_malloc = dlsym(RTLD_NEXT, "malloc"); busy = 0;
}
static void count(void) { if (armed && !busy) __sync_add_and_fetch((int)syscall(SYS_gettid) == owner ? &same : &other, 1); }
void *malloc(size_t n) { if (!r_malloc) { if (busy) return early(n); init(); } count(); return r_malloc(n); }
void *calloc(size_t a, size_t b) { if (!r_malloc) { if (busy) return early(a * b); init(); } count(); return r_calloc(a, b); }
void *realloc(void *p, size_t n) { if (!r_malloc) init(); count(); return r_realloc(p, n); }
void *memalign(size_t a, size_t n) { if (!r_malloc) init(); count(); return r_memalign(a, n); }
void *aligned_alloc(size_t a, size_t n) { return memalign(a, n); }
int posix_memalign(void **p, size_t a, size_t n) { if (!r_malloc) init(); count(); return r_posix(p, a, n); }
void *valloc(size_t n) { if (!r_malloc) init(); count(); return r_valloc(n); }
void *pvalloc(size_t n) { if (!r_malloc) init(); count(); return r_pvalloc(n); }
void free(void *p) {
    if (!p || ((char *)p >= boot && (char *)p < boot + sizeof boot)) return;
    if (!r_malloc) init();
    count(); r_free(p);
}
struct mallinfo2 mallinfo2(void) {
    static struct mallinfo2 (*real)(void);
    if (!real) { busy = 1; real = dlsym(RTLD_NEXT, "mallinfo2"); busy = 0; }
    int end = armed; armed = 0;
    struct mallinfo2 m = real();
    if (end) ++calls; else { owner = (int)syscall(SYS_gettid); armed = 1; }
    return m;
}
__attribute__((destructor)) static void report(void) {
    armed = 0;
    const char *path = getenv("GMK_HPH_HEAP");
    FILE *f = calls && path ? fopen(path, "w") : 0;
    if (f) { fprintf(f, "# heap calls inside process(): same thread %ld, other threads %ld (%ld calls watched)\n", same, other, calls); fclose(f); }
}
