import shutil,os,sys
D='/tmp/claude-0/s/965460109556/scratchpad/cpu/'
name=sys.argv[1] if len(sys.argv)>1 else 'v2'
src=D+'base/rude_tube_proj_src/dsp/source'; dst=D+name
shutil.rmtree(dst,ignore_errors=True); shutil.copytree(src,dst); shutil.copy(D+'tk/gmk_dk_tubes.h',dst)
p=dst+'/gmk_dk_runtime.h'; s=open(p).read()
def rep(a,b,n=1):
    global s
    assert s.count(a)==n,(a,s.count(a)); s=s.replace(a,b)
rep("class Model {\npublic:",'#include "gmk_dk_tubes.h"\nclass Model {\npublic:')
rep("    void processStereo(Model& R, double uL, double uR, double& yL, double& yR) noexcept {\n","""#ifdef GMK_X64_AVX2
    // Both channels of a two-tube stage in one SIMD Newton. The pair (matrices, seed) is validated when a generation changes: reset, pots, prepare.
    bool tubeStep(Model& R, double uL, double uR, double& yL, double& yR) noexcept {
        if (tkMat != tkp.matL || R.tkMat != tkp.matR || tkp.peer != &R) {       // matrices moved (pots, prepare): same circuit on both sides? The predictor history stays valid.
            if (c != R.c || pot != R.pot || std::fabs(fs - R.fs) >= 1e-9 || !tkp.lin) { tubeSync(R); return false; }
            tkp.matL = tkMat; tkp.matR = R.tkMat; 
        }
        if (tkGen != tkp.genL || R.tkGen != tkp.genR || tkp.peer != &R) {
            tkp.seed(v.data(), R.v.data()); tkp.genL = tkGen; tkp.genR = R.tkGen; tkp.peer = &R;
        }
        if (!(std::fabs(uL) < 1e9 && std::fabs(uR) < 1e9)) { tubeSync(R); return false; }      // NaN/Inf/absurd input: scalar path and its state guard
        const long it0 = tkp.iters; bool okL = false, okR = false;
        const bool conv = tkp.step(s.data(), R.s.data(), uL, uR, s2.data(), R.s2.data(), yL, yR, okL, okR);
        iters += tkp.iters - it0; ++samples;
        if (&R != this) { R.iters += tkp.iters - it0; ++R.samples; }
        if (!conv) { tubeSync(R); return false; }
        if (okL) std::swap(s, s2); else { ++fails; yL = 0.0; }
        if (&R != this) { if (okR) std::swap(R.s, R.s2); else { ++R.fails; yR = 0.0; } }
        return true;
    }
    void tubeSync(Model& R) noexcept {                                      // hand the last good point to the scalar solver, reseed afterwards
        double t[8]; if (tkp.peer == &R && tkp.genL == tkGen && tkp.genR == R.tkGen) tkp.out(tkp.v0, v.data(), &R != this ? R.v.data() : t);
        else return;
        for (Model* m : {this, &R}) { m->vprev = m->v; m->vpp = m->v; m->luValid = false; m->pinOk = false; }
        ++tkGen;
    }
#endif
    void processStereo(Model& R, double uL, double uR, double& yL, double& yR) noexcept {
#ifdef GMK_X64_AVX2
        if (tkp.on && tubeStep(R, uL, uR, yL, yR)) return;
#endif
""")
# mono: same kernel, channel duplicated
rep("            if (!ok) { ++fails; return 0.0; }                       // keep the last good state (same rule as commitCh in processStereo)","            if (!ok) { ++fails; return 0.0; }")
rep("    double processFullNewton(double u) noexcept {\n","""    double processFullNewton(double u) noexcept {
#ifdef GMK_X64_AVX2
        if (tkp.on) { double yl, yr; if (tubeMono(u, yl, yr)) return yl; }
#endif
""")
rep("#ifdef GMK_X64_AVX2\n    // Both channels of a two-tube","""#ifdef GMK_X64_AVX2
    bool tubeMono(double u, double& yl, double& yr) noexcept { return tubeStep(*this, u, u, yl, yr); }
    // Both channels of a two-tube""")
rep("        v = vdc;\n        vprev = vdc; vpp = vdc;","        v = vdc; ++tkGen;\n        vprev = vdc; vpp = vdc;")
rep("        syncKmT();\n        return true;\n    }","        syncKmT(); tubeMats();\n        return true;\n    }")
i=s.index("SN[a * nv + j] = acc; }\n        }\n        syncKmT();"); s=s.replace("SN[a * nv + j] = acc; }\n        }\n        syncKmT();","SN[a * nv + j] = acc; }\n        }\n        syncKmT(); tubeMats();")
rep("    inline void syncKmT() noexcept {\n        if (nv > 0","""    inline void syncKmT() noexcept {
        if (nv > 0""")
rep("    // ---- port table state","""#ifdef GMK_X64_AVX2
    TubePair tkp; unsigned tkGen = 1, tkMat = 1;
    void tubeMats() noexcept {
        if (!tkp.on) return;
        tkp.setK(Km.data()); tkp.setLin(ns, Pu.data(), Pdc.data(), PU.data(), Du, Ddc, DU.data(), DN.data(), Su.data(), Sdc.data(), SU.data(), SN.data());
        ++tkMat;
    }
#else
    unsigned tkGen = 1, tkMat = 1; void tubeMats() noexcept {}
#endif
    // ---- port table state""")
rep("        Jlu.assign(nv * nv, 0);","""#ifdef GMK_X64_AVX2
        tkp.setup(dev, curv, nv); if (!hasAvx2) tkp.on = false;
#endif
        Jlu.assign(nv * nv, 0);""")
open(p,'w').write(s)
