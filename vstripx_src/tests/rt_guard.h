// Thread-local allocation accounting for realtime tests (from Dynamics 1.1.1). Arm around the audio calls only.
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
static thread_local bool armed=false;
static thread_local unsigned long allocations=0,frees=0;
static void hit() noexcept {if(armed)++allocations;}
static void release() noexcept {if(armed)++frees;}
void* operator new(std::size_t n){hit();if(auto* p=std::malloc(n?n:1))return p;throw std::bad_alloc();}
void* operator new[](std::size_t n){return ::operator new(n);}
void* operator new(std::size_t n,const std::nothrow_t&) noexcept {try{return ::operator new(n);}catch(...){return nullptr;}}
void* operator new[](std::size_t n,const std::nothrow_t& t) noexcept{return ::operator new(n,t);}
void operator delete(void* p) noexcept{release();std::free(p);}
void operator delete[](void* p) noexcept{::operator delete(p);}
void operator delete(void* p,std::size_t) noexcept{::operator delete(p);}
void operator delete[](void* p,std::size_t) noexcept{::operator delete(p);}
void operator delete(void* p,const std::nothrow_t&) noexcept{::operator delete(p);}
void operator delete[](void* p,const std::nothrow_t&) noexcept{::operator delete(p);}
void* operator new(std::size_t n,std::align_val_t a){
    hit();void* p=nullptr;
#ifdef _WIN32
    p=_aligned_malloc(n?n:1,(size_t)a);
#else
    if(posix_memalign(&p,(size_t)a,n?n:1))p=nullptr;
#endif
    if(!p) throw std::bad_alloc();
    return p;
}
void* operator new[](std::size_t n,std::align_val_t a){return ::operator new(n,a);}
void* operator new(std::size_t n,std::align_val_t a,const std::nothrow_t&) noexcept {try{return ::operator new(n,a);}catch(...){return nullptr;}}
void* operator new[](std::size_t n,std::align_val_t a,const std::nothrow_t& t) noexcept{return ::operator new(n,a,t);}
void operator delete(void* p,std::align_val_t) noexcept {release();
#ifdef _WIN32
    _aligned_free(p);
#else
    std::free(p);
#endif
}
void operator delete[](void* p,std::align_val_t a) noexcept{::operator delete(p,a);}
void operator delete(void* p,std::size_t,std::align_val_t a) noexcept{::operator delete(p,a);}
void operator delete[](void* p,std::size_t,std::align_val_t a) noexcept{::operator delete(p,a);}
void operator delete(void* p,std::align_val_t a,const std::nothrow_t&) noexcept{::operator delete(p,a);}
void operator delete[](void* p,std::align_val_t a,const std::nothrow_t&) noexcept{::operator delete(p,a);}
#ifdef VDL_WRAP_C_HEAP
extern "C" {
void* __real_malloc(size_t);void* __real_calloc(size_t,size_t);void* __real_realloc(void*,size_t);void __real_free(void*);
void* __wrap_malloc(size_t n){hit();return __real_malloc(n);}
void* __wrap_calloc(size_t n,size_t s){hit();return __real_calloc(n,s);}
void* __wrap_realloc(void* p,size_t n){hit();return __real_realloc(p,n);}
void __wrap_free(void* p){release();__real_free(p);}
}
#endif
