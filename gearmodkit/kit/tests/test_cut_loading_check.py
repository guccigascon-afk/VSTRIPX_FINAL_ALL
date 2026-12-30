#!/usr/bin/env python3
"""CUT: `dk partition|bridge --cut` warns/FAILs BEFORE emitting when a cut node is not transparent.
The kit drives the stage after the cut with the OPEN-circuit output of the stage before it behind a series resistance Re(Z_out(1 kHz))
(partition.py rs_next). That is exact for a resistive source impedance (heavy reverse load included) and wrong when Z_out is reactive
(coupling cap / transformer leakage): error ~ (Z_out - Re Z_out)/(Z_out + Z_load). The new check evaluates this with a small-signal AC solve
(monolithic vs chained stages, config + two knob points, --test-freqs band) in ~1 s, instead of after a 15 min verify-cpp.
Cases: resistive source, heavy load -> ok (control); reactive source, heavy load -> FAIL + estimate matches the --oracle-monolithic null;
reactive + ~no load -> ok-ish; --cut-check warn emits rc 0; off = old output; output of the old path unchanged when under the limit.
Usage: python3 -I kit/tests/test_cut_loading_check.py <path/to/gmk.py>"""
import os, re, subprocess, sys, tempfile

GMK = os.path.abspath(sys.argv[1])
KIT = os.path.dirname(os.path.dirname(GMK))
MODELS = os.path.join(KIT, "models", "audio_std.lib")
fails = []

NET = """# cut loading: IN-RS-[CS]-N1 || RB ; N1-RC-N2-RL-OUT ; OUT-RO-0 + diode
RS  R 10k  1=IN 2=%(a)s
%(cs)sRB  R 10k  1=N1 2=0
RC  R 1k   1=N1 2=N2
RL  R %(rl)s   1=N2 2=OUT
RO  R 10k  1=OUT 2=0
D1  D 1N4148 A=OUT K=0
"""


def net(td, name, reactive, rl):
    p = os.path.join(td, name + ".net")
    with open(p, "w") as f:
        f.write(NET % dict(a="NA" if reactive else "N1", cs="CS  C 10n  1=NA 2=N1\n" if reactive else "", rl=rl))
    return p


def part(n, *extra, load="off"):
    # the detector cases below are about the OPEN-circuit cut (`--cut-load off`, the pre-0.16.32 default); the loaded cut (default on) is checked at the end
    return subprocess.run([sys.executable, "-I", GMK, "dk", "partition", n, "--models", MODELS, "--in", "IN", "--out", "OUT", "--cut", "N1",
                           "--gnd", "0", "--board", "", "--cut-load", load, *extra], capture_output=True, text=True, timeout=120)


def err_db(r):
    m = re.search(r"cut N1: loading error (-?\d+\.\d) dB (\w+)", r.stdout)
    return (float(m.group(1)), m.group(2)) if m else (None, None)


def must(name, cond, r=None):
    if not cond:
        fails.append(name + (f"\n   rc={r.returncode}\n   {(r.stdout + r.stderr)[-400:]}" if r is not None else ""))


with tempfile.TemporaryDirectory(prefix="gmk_cut_") as td:
    res_heavy, res_light = net(td, "rh", False, "10k"), net(td, "rl", False, "1G")
    rea_heavy, rea_light = net(td, "eh", True, "10k"), net(td, "el", True, "1G")

    # control 1: resistive source + heavy reverse load is exact (Thevenin) -> passes, error at the numeric floor
    for n, lab in ((res_heavy, "resistive/heavy"), (res_light, "resistive/light")):
        r = part(n)
        e, lv = err_db(r)
        must(f"{lab}: control must pass rc=0", r.returncode == 0, r)
        must(f"{lab}: error <= -120 dB and ok (got {e} {lv})", e is not None and e <= -120 and lv == "ok", r)

    # RED: reactive source + heavy load -> FAIL before any emit, message names the node, the limit and the way out
    r = part(rea_heavy)
    e, lv = err_db(r)
    must("reactive/heavy: must FAIL (rc!=0)", r.returncode != 0, r)
    must("reactive/heavy: line 'cut N1: loading error X dB FAIL'", lv == "FAIL" and e is not None and e > -60, r)
    must("reactive/heavy: reason mentions --cut-check", "not transparent" in r.stdout + r.stderr and "--cut-check" in r.stdout + r.stderr, r)

    # estimate agrees with the real oracle null (monolithic vs chained transient) at the same frequency
    r1 = part(rea_heavy, "--cut-check", "warn", "--oracle-monolithic", "--test-freqs", "1000", "--level", "-20", "--test-pots", "0.5")
    e1, _ = err_db(r1)
    m = re.search(r"null\s+(-?\d+\.\d+) dB", r1.stdout)
    must("oracle null parsed", m is not None and e1 is not None, r1)
    if m and e1 is not None:
        must(f"estimate {e1} dB vs oracle null {m.group(1)} dB within 3 dB", abs(e1 - float(m.group(1))) < 3.0, r1)
    must("--cut-check warn: rc 0 although FAIL (oracle FAIL is a separate verdict)", "FAIL" in r1.stdout and "oracle" in r1.stdout)

    # reactive source but ~no reverse load: error small -> not blocked at 1 kHz band
    r = part(rea_light, "--test-freqs", "1000")
    e, lv = err_db(r)
    must(f"reactive/light @1k: error {e} < -55 dB, rc 0", r.returncode == 0 and e is not None and e < -55, r)

    # --cut-check warn emits (rc 0); off prints no cut lines (old behaviour)
    rw = part(rea_heavy, "--cut-check", "warn")
    must("warn: rc 0 and says FAIL", rw.returncode == 0 and "FAIL" in rw.stdout, rw)
    ro = part(rea_heavy, "--cut-check", "off")
    must("off: rc 0 and no 'cut ' line", ro.returncode == 0 and "loading error" not in ro.stdout, ro)
    rb = part(rea_heavy, "--cut-check", "maybe")
    must("bad --cut-check value rejected", rb.returncode != 0 and "--cut-check must be" in rb.stdout + rb.stderr, rb)

    # unchanged: under the limit, the oracle lines are identical with the check on and off
    a = part(res_heavy, "--oracle-monolithic", "--test-freqs", "1000", "--level", "-20")
    b = part(res_heavy, "--cut-check", "off", "--oracle-monolithic", "--test-freqs", "1000", "--level", "-20")
    oa = [l for l in a.stdout.splitlines() if l.strip().startswith(("partition", "oracle"))]
    ob = [l for l in b.stdout.splitlines() if l.strip().startswith(("partition", "oracle"))]
    must("under limit: partition/oracle output identical check on vs off", oa == ob and oa and a.returncode == 0, a)

    # 0.16.32 default --cut-load on: the upstream sees the downstream input impedance, so the same reactive/heavy cut is transparent (linear check
    # and the transient oracle agree); this is what removed the rude_tube OD null error
    rn = part(rea_heavy, "--oracle-monolithic", "--test-freqs", "1000,15000", "--level", "-20", "--test-pots", "0.5", load="on")
    en, lvn = err_db(rn)
    nn = [float(x) for x in re.findall(r"null\s+(-?\d+\.\d+) dB", rn.stdout)]
    must(f"loaded cut: reactive/heavy transparent (linear {en} {lvn}, oracle {nn})", rn.returncode == 0 and lvn == "ok" and nn and max(nn) <= -60, rn)

if fails:
    print("FAIL test_cut_loading_check")
    for f in fails: print(" -", f)
    sys.exit(1)
print("PASS test_cut_loading_check (resistive heavy load exact; reactive source FAIL pre-emit, estimate = oracle; warn/off/old output unchanged)")
