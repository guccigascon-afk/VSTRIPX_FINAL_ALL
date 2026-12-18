#!/usr/bin/env python3
"""Donor files in V-STRIP X are byte copies of their canonical sources (sha256).
usage:
  same_files.py <VDLTS500_0_1_6 dir> <MP573DK dir>
  same_files.py <TGL_Levels_1.3.3 dir> <VDLTS500_0_1_6 dir> <VDLMU524_Hardware 1.2.1 dir> <MP573DK dir>"""
import hashlib, os, sys
X = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "source")
if len(sys.argv) == 3:
    tgl, ts, mu, mp = None, sys.argv[1], None, sys.argv[2]
elif len(sys.argv) == 5:
    tgl, ts, mu, mp = sys.argv[1:5]
else:
    sys.exit(__doc__)
pairs = []
if tgl and tgl != "-":
    pairs += [(f, os.path.join(tgl, "source", f)) for f in
              ["Transport.h", "io/OutputConstants.h", "preamp/Simd2.h", "dynamics/La502.h", "dynamics/R3Timing.h",
               "dynamics/Mu524Circuit.h", "dynamics/VtrcLa502Constants.h", "dynamics/VtrcMu524Constants.h", "dynamics/VtrcRackConstants.h"]]
pairs += [(f"ts500/{f}", os.path.join(ts, "source", f)) for f in ["ModelData.h", "Ts500Circuit.h", "CubicAdaa.h", "RawBlocks.h"]]
if mu and mu != "-":
    pairs += [(f"mu524/{f}", os.path.join(mu, "source", f)) for f in ["Mu524Net.h", "CompModel.h"]]
pairs += [(f"mp573/{f}", os.path.join(mp, "Source", f)) for f in ["gmk_dk_runtime.h", "mp573_dk.h", "mp573_trim.h"]]
h = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
bad = []
for f, ref in pairs:
    a, b = h(os.path.join(X, f)), h(ref)
    print(f"{'OK ' if a == b else 'DIFF'} {f} {a[:8]}")
    if a != b: bad.append(f)
ok_od = True
if tgl and tgl != "-":
    od = open(os.path.join(X, "io/OutputDriver.h")).read().replace('#include "Table.h"', '#include "../preamp/Mp566.h"')
    ok_od = od == open(os.path.join(tgl, "source/io/OutputDriver.h")).read()
    print(f"{'OK ' if ok_od else 'DIFF'} io/OutputDriver.h (only the include line differs)")
print("RESULT:", "PASS" if not bad and ok_od else f"FAIL {bad}")
sys.exit(0 if not bad and ok_od else 1)
