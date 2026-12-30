#!/usr/bin/env python3
"""0.16.32 N5: `check --release` only READS text; `gmk.py freeze` (re-runs the `# cmd`, compares the fresh output) is the release arbiter.
Two holes were reproduced with a PASS and no hint: C5 evidence typed by hand (no `# cmd` = nothing was ever run), C4 netlist edited + sha re-written in
DECISIONS and in the evidence headers. rc / the last `=> PASS` line stay as they are; a `freeze` line now says "not run yet" and names every cited
verify_cpp/audit4b/cpu file that freeze would refuse (no `# cmd`).  C6 (a self-computed body_sha on a web capture) is a gap: needs network replay, see CHANGELOG.
Usage: python3 -I kit/tests/test_n5_gate_hardening.py <path/to/gmk.py>"""
import hashlib, os, re, shutil, subprocess, sys, tempfile

GMK = os.path.abspath(sys.argv[1])
sys.path.insert(0, os.path.dirname(GMK))
from gmk import core as gm

td = tempfile.mkdtemp(prefix="gmk_gi_")
fails = []
P = os.path.join(td, "P"); BAK = os.path.join(td, "bak")


def run(*args, cwd=None):
    return subprocess.run([sys.executable, "-I", GMK, *args], cwd=cwd or P, capture_output=True, text=True, timeout=180)


def last(r):
    ls = [l for l in r.stdout.splitlines() if l.strip()]
    return ls[-1] if ls else ""


def must(name, cond, r=None):
    if not cond:
        fails.append(f"{name}" + (f"\n   rc={r.returncode} last={last(r)!r}\n   {(r.stdout + r.stderr)[-350:]}" if r is not None else ""))


def must_fail(name, r, reason):
    """rc != 0 AND the reason is in the output: a FAIL for another reason does not count (G6)."""
    out = r.stdout + r.stderr
    if r.returncode == 0:
        fails.append(f"{name}: expected FAIL, got rc=0\n{out[-300:]}")
    elif not re.search(reason, out):
        fails.append(f"{name}: failed (rc={r.returncode}) but not for /{reason}/\n{out[-300:]}")


def reset():
    shutil.rmtree(P); shutil.copytree(BAK, P)


def rd(p):
    with open(os.path.join(P, p), encoding="utf-8") as f:
        return f.read()
def wr(p, t):
    os.makedirs(os.path.dirname(os.path.join(P, p)) or P, exist_ok=True)
    with open(os.path.join(P, p), "w", encoding="utf-8") as f:
        f.write(t)


LEVEL = ("=== 4B vs 4A ORACLE ({lv} dBu)\nNull (B-A re A rms)            -90.0 dB  PASS (ngưỡng -60)\nGain tuyệt đối B/A             +0.000 dB  PASS\n"
         "H2   -50.0 /   -50.0 dBc  (bỏ qua < -60.0)  BỎ QUA\nH3   -90.0 /   -90.0 dBc  (bỏ qua < -67.0)  BỎ QUA\n")

try:
    for d in ("netlist", "spice", "source", "sources/ev"):
        os.makedirs(os.path.join(P, d))
    wr("netlist/T.net", ".section MAIN 1\nR0 R 10k 1=IN 2=0V\nR1 R 10k 1=IN 2=N1\nR2 R 10k 1=N1 2=0V\nD1 D D_TEST A=N1 K=0V\n")
    wr("spice/models.lib", "* gmk: UNVERIFIED src=s_unv\n.MODEL D_TEST D (IS=1e-14 N=1.0 RS=1.0)\n")
    wr("sync_map.tsv", "R1\t-\tsource\tschematic\t10k\n")
    wr("source/ModelData.h", "constexpr double R1 = 10000.0;\n")
    wr("sources/sch.txt", "test drawing, sheet 1: the circuit of this test, drawn by hand\n")      # Gate `schematic:` (required by --release)
    wr("sources/manifest.tsv", "s_unv\turl\thttps://example.com/d\t2026-12-07\t-\tp.1\tunverified test\n"
       f"sch\tdrawing\tsources/sch.txt\t2026-12-24\t{gm.sha(os.path.join(P, 'sources', 'sch.txt'))}\tp.1\ttest drawing\n")
    rows = []
    for c_ in ("repo", "project", "designer-forum", "build-thread", "bench", "patent", "datasheet", "web"):
        if c_ in ("repo", "project"):
            ev_ = b"$ grep -rn atk docs\natk hit\n"; tl_ = "kit-grep" if c_ == "repo" else "project_search"
        else:
            bd_ = "attack test page text with one quotable verbatim sentence\n"
            ev_ = (f"# source: https://example.com\n# class: {c_}  fetched: 2026-12-07  plan: -\n"
                   f"# capture: tool=kit-fetch status=200 via=direct text_bytes={len(bd_)} body_sha={hashlib.sha256(bd_.encode()).hexdigest()}\n"
                   f"# quote: attack test page text with one quotable verbatim sentence\n# ---\n" + bd_).encode("utf-8")
            tl_ = "kit-fetch"
            from gmk.sources import _ledger_add; _ledger_add(P, f"S_{c_}", "atk", hashlib.sha256(bd_.encode("utf-8")).hexdigest())      # as `sources fetch` does
        with open(os.path.join(P, "sources", "ev", f"{c_}.txt"), "wb") as f:
            f.write(ev_)
        rows.append("\t".join([f"S_{c_}", c_, "atk", "OPENED", "2026-12-07", f"sources/ev/{c_}.txt", hashlib.sha256(ev_).hexdigest(), "FOUND", f"tool={tl_}"]))
    wr("sources/search_log.tsv", "\n".join(rows) + "\n")
    wr("DECISIONS.md",
       "# Test — DECISIONS\n\n## Gate\n- board: MAIN\n- map: sync_map.tsv\n- lib: spice/models.lib\n- sources: sources/manifest.tsv\n- schematic: sch\n"
       "- dsp: source/ModelData.h@MAIN\n- dsp_src: source/ModelData.h\n\n## Đích và cách đo\n- Tham chiếu: test fixture\n- Sound brief: test fixture\n\n"
       "## Netlist (nguồn duy nhất)\n| Tên | File | sha256 (8) | Ngày | Từ |\n|---|---|---|---|---|\n\n## Block\n")
    r = run("lock", "netlist/T.net", "--name", "R1", "--root", ".")
    assert r.returncode == 0, r.stdout + r.stderr
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from s1_ready import s1_ready; s1_ready(P, "netlist/T.net")
    nsha = gm.sha(os.path.join(P, "netlist", "T.net"), 8)
    stamp = gm.dsp_stamp_line(P)
    wr("verify_cpp_t.txt", f"# netlist netlist/T.net sha256 {nsha}\n{stamp}\ncompile : PASS\nMAIN : null -130 dB (PASS <= -120 dB)\n"
       "oracle ngspice: gain +0.000 vs +0.000 dB (diff 0.0000 dB) | max harm diff (> -90 dBc) 0.00 dB, max residual -120.0 dBc (PASS: gain <= 0.1 dB)\n")
    wr("audit4b_t.txt", f"# netlist netlist/T.net sha256 {nsha}\n{stamp}\n" + "".join(LEVEL.format(lv=lv) for lv in ("-20", "0", "12")) + "=> PASS\n")
    wr("cpu_t.txt", stamp + "\nCPU 120.0 ns/spl PASS\n")
    wr("DECISIONS.md", rd("DECISIONS.md") + "\n### Block 1 — PASS\n- D_TEST: UNVERIFIED, `ear` `BỎ QUA`\nverify_cpp_t.txt audit4b_t.txt cpu_t.txt\n")
    REL = ("check", "--root", ".", "--release")
    r = run(*REL)
    assert r.returncode == 0 and last(r) == "=> PASS", "clean fixture must PASS: " + r.stdout[-1500:]
    shutil.copytree(P, BAK)
    def freeze_line(r): return next((l for l in r.stdout.splitlines() if l.startswith("freeze")), "")
    # C5: hand-typed evidence (no `# cmd`)
    r = run(*REL)
    fl = freeze_line(r)
    must("C5a hand-typed evidence: rc 0 and last line stay `=> PASS`", r.returncode == 0 and last(r) == "=> PASS", r)
    must("C5b check --release prints a `freeze` line (not run: only text was read)", bool(fl), r)
    for bn in ("verify_cpp_t.txt", "audit4b_t.txt", "cpu_t.txt"):
        must(f"C5c freeze line names {bn} (no `# cmd`, freeze would refuse it)", bn in fl, r)
    # positive control: a `# cmd` line removes the file from the list
    wr("cpu_t.txt", rd("cpu_t.txt") + "# cmd: g++ -O2 cpu.cpp -o cpu && ./cpu\n")
    r = run(*REL); fl = freeze_line(r)
    must("C5d a file with `# cmd` is not listed", "cpu_t.txt" not in fl and "verify_cpp_t.txt" in fl, r)
    reset()
    # C4: netlist edited, sha re-written everywhere -> check still PASS (text only) but must not look final
    old = gm.sha(os.path.join(P, "netlist", "T.net"), 8)
    wr("netlist/T.net", rd("netlist/T.net").replace("R2 R 10k", "R2 R 20k"))
    new = gm.sha(os.path.join(P, "netlist", "T.net"), 8)
    for f in ("DECISIONS.md", "verify_cpp_t.txt", "audit4b_t.txt"):
        wr(f, rd(f).replace(old, new))
    r = run(*REL); must("C4 netlist edited + sha re-written: the parts list of the drawing sees it (E1 H6)", r.returncode == 1 and "bom-diff" in r.stdout and "R2" in r.stdout, r)
    s1_ready(P, "netlist/T.net")      # ... and the parts list re-typed as well
    r = run(*REL)
    must("C4a netlist edited + sha re-written: check --release is blind (rc 0, documents the hole)", r.returncode == 0 and last(r) == "=> PASS", r)
    must("C4b ... but the output says freeze was not run", "freeze" in freeze_line(r) and "gmk.py freeze" in freeze_line(r), r)
finally:
    shutil.rmtree(td, ignore_errors=True)
print("FAIL:\n" + "\n".join(fails) if fails else "PASS (N5: freeze is named as the release arbiter; hand-typed evidence is listed)")
sys.exit(1 if fails else 0)
