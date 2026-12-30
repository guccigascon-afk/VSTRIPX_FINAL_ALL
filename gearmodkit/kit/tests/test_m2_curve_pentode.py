#!/usr/bin/env python3
"""M2 (0.16.31): P1 PENTODE under the VERIFIED<=>curve-check rule; P2 curve-check default threshold;
P3 the library EF86 against the datasheet: its curves (curve-check) and the gain of its 12 RC-coupled stages (spice ac).
   The card was fitted to this gain table and to these curves plus six rows since removed (audio_std.lib names the script, which is in another repo):
   P3 guards the card against a change, it does not validate it.
Usage: python3 -I kit/tests/test_m2_curve_pentode.py <path/to/gmk.py>"""
import math, os, re, shutil, subprocess, sys, tempfile

GMK = os.path.abspath(sys.argv[1]); KIT = os.path.dirname(os.path.dirname(GMK))
td = tempfile.mkdtemp(prefix="gmk_m2_"); fails = []

def run(cwd, *a):
    return subprocess.run([sys.executable, "-I", GMK, *a], cwd=cwd, capture_output=True, text=True, timeout=180)

def need(name, cond, out=""):
    print(f"m2 {name}: {'PASS' if cond else 'FAIL'}")
    if not cond: fails.append(f"{name}\n{str(out)[-500:]}")

# Philips EF86, January 1970, p.2 and p.3, pentode A.F. amplifier: Ra, Rg2, Rk, Rg1 of the next stage, {Vb: gain in V/V}
STAGES = [("100k", "390k", "1k", "330k", {400: 140, 350: 134, 300: 129, 250: 123, 200: 117, 150: 110}), ("220k", "1M", "2k2", "680k", {400: 210, 350: 205, 300: 194, 250: 185, 200: 173, 150: 147})]

def stage_errors(lib):
    """-> gain error (dB) of every datasheet stage in ngspice at 1 kHz; nan = no result"""
    out = []; net, mp = os.path.join(td, "st.net"), os.path.join(td, "st.tsv")
    for ra, rg2, rk, rl, t in STAGES:
        with open(net, "w") as f:
            f.write(f".section MAIN 1\nC1 C 10n 1=IN 2=G\nRG R 1M 1=G 2=0V\nV1 PENTODE EF86 P=P G2=S G=G K=K\nRA R {ra} 1=VCC 2=P\nRS R {rg2} 1=VCC 2=S\nCS C 500n 1=S 2=0V\n"
                    f"RK R {rk} 1=K 2=0V\nCK C 50u 1=K 2=0V\nC2 C 10n 1=P 2=OUT\nRL R {rl} 1=OUT 2=0V\n")
        for vb, gain in t.items():
            with open(mp, "w") as f:
                f.write(f"VCC\t-\tdatasheet\tt\t{vb}\n")
            m = re.search(r"^1000,([-+.\d]+),", run(td, "spice", "ac", net, "--models", lib, "--map", mp, "--in", "IN", "--out", "OUT", "--f", "1000:10000:1").stdout, re.M)
            out.append(float(m.group(1)) - 20 * math.log10(gain) if m else math.nan)
    return out

def project(tag, n=[0]):
    n[0] += 1; P = os.path.join(td, f"P{n[0]}_{tag}"); os.makedirs(P)
    r = run(P, "init", P, "--name", "T", "--code", "T01")
    with open(os.path.join(P, "netlist", "T.net"), "w") as f:
        f.write(".section MAIN 1\nV1 PENTODE EF86 P=P G2=B2 G=G K=K\nRP R 100k 1=B1 2=P\nR2 R 1M 1=B1 2=B2\nRG R 1M 1=G 2=0V\nRK R 1k 1=K 2=0V\n")
    with open(os.path.join(P, "spice", "models.lib"), "w") as f:
        f.write(f"* gmk: {tag} src=ds_philips_ef86\n.MODEL EF86 PENTODE (MU=41.06 EX=1.07 KG1=647.3 KG2=2469 KP=216.3 KVB=12.15)\n")
    run(P, "lock", "netlist/T.net", "--root", ".")
    return P

def verified_line(P):
    r = run(P, "check", "--root", ".")
    return r, [l for l in r.stdout.splitlines() if l.startswith("verified")]

try:
    # P1: VERIFIED PENTODE without curve evidence must FAIL on the `verified` line
    P = project("VERIFIED"); r, v = verified_line(P)
    need("P1 VERIFIED PENTODE without evidence -> verified FAIL", v and "FAIL" in v[0] and "EF86" in v[0], r.stdout)
    # negative controls: UNVERIFIED / PROXY unchanged (no verified FAIL)
    for t in ("UNVERIFIED", "PROXY"):
        r, v = verified_line(project(t)); need(f"P1 {t} PENTODE -> no verified FAIL", not any("FAIL" in l for l in v), r.stdout)
    # VERIFIED with valid curve evidence PASSes the `verified` line (evidence from curve-check itself, good data)
    P = project("VERIFIED")
    csv = os.path.join(P, "sources", "curves"); os.makedirs(csv)
    with open(os.path.join(csv, "p.csv"), "w") as f:
        f.write("# src=ds_philips_ef86 page=p.1 method=table\n")
    lib = os.path.join(P, "spice", "models.lib")
    # generate datasheet rows from the model itself (via ngspice through curve-check's own sweep): use a few points, then take ngspice values
    rows = [(-1.0, 140.0, 0.0, 150.0), (-1.0, 140.0, 0.0, 250.0), (-0.5, 140.0, 0.0, 200.0)]
    if shutil.which("ngspice"):
        out = []
        for g1, g2, g3, va in rows:
            with open(os.path.join(csv, "p.csv"), "w") as f:
                f.write(f"# src=ds_philips_ef86 page=p.1 method=table\n{g1},{g2},{g3},{va},1e-3\n")
            rr = run(P, "curve-check", lib, "EF86", os.path.join(csv, "p.csv"), "--kind", "pentode", "--out", "-", "--max-err", "none")
            m = re.search(r"Vg1=\S+\s+\S+\s+(\S+)", rr.stdout)
            out.append(float(m.group(1)))
        with open(os.path.join(csv, "p.csv"), "w") as f:
            f.write("# src=ds_philips_ef86 page=p.1 method=table\n" + "".join(f"{r_[0]},{r_[1]},{r_[2]},{r_[3]},{o}\n" for r_, o in zip(rows, out)))
        rr = run(P, "curve-check", lib, "EF86", os.path.join(csv, "p.csv"), "--kind", "pentode", "--root", ".")
        need("P1 control: curve-check pentode good data writes evidence", rr.returncode == 0 and os.path.isfile(os.path.join(P, "evidence", "curve_EF86.txt")), rr.stdout + rr.stderr)
        r, v = verified_line(P)
        need("P1 control: VERIFIED PENTODE + valid evidence -> verified PASS", v and "FAIL" not in v[0] and "1 model" in v[0], r.stdout)

    # P2: default threshold; the EF86 card is 25.99 % off at worst: FAIL by default, PASS with --max-err 60
    FX = os.path.join(os.path.dirname(KIT), "fixtures", "ef86_curve")
    lib, csvp = os.path.join(FX, "models.lib"), os.path.join(FX, "EF86_curves.csv")
    need("P2 fixture present (no silent skip)", os.path.isfile(lib) and os.path.isfile(csvp) and bool(shutil.which("ngspice")), f"{lib} {csvp} ngspice={shutil.which('ngspice')}")
    if os.path.isfile(lib) and os.path.isfile(csvp) and shutil.which("ngspice"):
        r = run(td, "curve-check", lib, "EF86", csvp, "--kind", "pentode", "--out", "-")
        need("P2 EF86 max 26% default -> FAIL", r.returncode != 0 and "FAIL" in r.stdout and "=> PASS" not in r.stdout, r.stdout[-300:])
        need("P2 EF86 curve data: max 25.99 %, median 2.48 % on 210 points", "max_rel_err = 25.99% | median_rel_err = 2.48%" in r.stdout and ", 210 points)" in r.stdout, r.stdout[-300:])
        cur = {}
        with open(csvp, encoding="utf-8") as f:
            for l in f:
                c = l.split(",")
                if c[0] == "Ia": cur.setdefault((c[1], c[2]), {})[c[4]] = c[5]
        twin = [(a, b) for a in cur for b in cur if a < b and a[0] == b[0] and sum(cur[a][v] == cur[b][v] for v in set(cur[a]) & set(cur[b])) >= 4]
        need("P2 no Vg1 curve of the EF86 data is a copy of another", len(cur) > 5 and not twin, twin)
        r = run(td, "curve-check", lib, "EF86", csvp, "--kind", "pentode", "--out", "-", "--max-err", "60")
        need("P2 EF86 --max-err 60 -> PASS", r.returncode == 0, r.stdout[-300:] + r.stderr)
        r = run(td, "curve-check", lib, "EF86", csvp, "--kind", "pentode", "--out", os.path.join(td, "ev_none.txt"), "--max-err", "none")
        body = ""
        if os.path.isfile(os.path.join(td, "ev_none.txt")):
            with open(os.path.join(td, "ev_none.txt")) as f:
                body = f.read()
        need("P2 --max-err none never writes `=> PASS`", not re.search(r"^=> PASS", body, re.M), body)
        std = os.path.join(KIT, "models", "audio_std.lib")
        r = run(td, "curve-check", std, "EF86", csvp, "--kind", "pentode", "--out", "-", "--max-err", "10")
        need("P3 library EF86 on the datasheet curves: median <= 10 %", r.returncode == 0 and ", 210 points)" in r.stdout, r.stdout[-300:])
        e = stage_errors(std); need(f"P3 library EF86 in the 12 datasheet stages it was fitted to: gain {min(e):+.2f}..{max(e):+.2f} dB, limit 1 dB", len(e) == 12 and all(abs(x) < 1 for x in e), e)
    good = os.path.join(KIT, "models", "curves", "BC547B_vbe_hfe.csv")
    r = run(td, "curve-check", os.path.join(KIT, "models", "audio_std.lib"), "BC547B", good, "--kind", "bjt", "--out", os.path.join(td, "ev_good.txt"))
    body = ""
    if os.path.isfile(os.path.join(td, "ev_good.txt")):
        with open(os.path.join(td, "ev_good.txt")) as f:
            body = f.read()
    need("P2 good data default -> PASS, threshold printed", r.returncode == 0 and re.search(r"^=> PASS .*10", body, re.M), r.stdout + body)
finally:
    shutil.rmtree(td, ignore_errors=True)
if fails:
    print("\n".join(fails)); sys.exit(1)
print("m2 curve/pentode: PASS")
