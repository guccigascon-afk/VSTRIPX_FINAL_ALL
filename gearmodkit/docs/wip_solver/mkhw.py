# mkhw.py NAME : v2-style runtime hooks + Highway kernel into a copy of base
import shutil,sys,re
D='/tmp/claude-0/s/965460109556/scratchpad/cpu/'; n=sys.argv[1]
src=open(D+'mk.py').read().replace("shutil.copy(D+'tk/gmk_dk_tubes.h',dst)","None")
sys.argv=['mk.py',n]; exec(src)
p=D+n+'/gmk_dk_runtime.h'; s=open(p).read()
data=open(D+'hw/tube_data.h').read()
glue='''} // namespace gmkdk
#ifndef TK_MATH
#define TK_MATH 1
#endif
#define HWY_HEADER_ONLY
#define HWY_DISABLED_TARGETS (HWY_AVX3 | HWY_AVX3_DL | HWY_AVX3_ZEN4 | HWY_AVX3_SPR | HWY_AVX10_2 | HWY_SSSE3 | HWY_SSE4)
#undef HWY_TARGET_INCLUDE
#define HWY_TARGET_INCLUDE "gmk_dk_tubes-inl.h"
#include "hwy/foreach_target.h"
#include "gmk_dk_tubes-inl.h"
namespace gmkdk {
#ifdef GMK_X64_AVX2
inline bool tubeRun(TubePair& K, TubeIO& x, bool avx2) noexcept { return avx2 ? N_AVX2::tubeStepT(K, x) : N_SSE2::tubeStepT(K, x); }
#else
inline bool tubeRun(TubePair& K, TubeIO& x, bool) noexcept { return HWY_NAMESPACE::tubeStepT(K, x); }
#endif
'''
s=s.replace('#include "gmk_dk_tubes.h"\n',data+glue)
s=s.replace('const bool conv = tkp.step(s.data(), R.s.data(), uL, uR, s2.data(), R.s2.data(), yL, yR, okL, okR);','TubeIO io{s.data(), R.s.data(), uL, uR, s2.data(), R.s2.data(), 0.0, 0.0, false, false}; const bool conv = tubeRun(tkp, io, TK_USE_AVX2); okL = io.okL; okR = io.okR; yL = io.yL; yR = io.yR;')
s=s.replace('tkp.out(tkp.v0, v.data(), &R != this ? R.v.data() : t)','tkp.lastV(v.data(), &R != this ? R.v.data() : t)')
s=s.replace('tkp.setK(Km.data()); tkp.setLin(ns, ','tkp.setMats(ns, Km.data(), ')
s=s.replace('if (!hasAvx2) tkp.on = false;','')
open(p,'w').write(s); shutil.copy(D+'hw/gmk_dk_tubes-inl.h',D+n)
