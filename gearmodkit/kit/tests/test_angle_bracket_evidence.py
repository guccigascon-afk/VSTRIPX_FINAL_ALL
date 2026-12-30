#!/usr/bin/env python3
"""0.16.32 B1: the cited-evidence scan of the last DECISIONS block stripped everything between any `<` and the next `>` (re.sub(r'<[^>]*>')),
also a `<` inside a code span (`<0.08 dB`) -> it ate the evidence file names up to the next `>` (e.g. the `=>` of a verdict line): cited files vanished from the check.
Real placeholders `<name>` are still ignored; a file named after a lone `<` is still counted.
Usage: python3 -I kit/tests/test_angle_bracket_evidence.py <path/to/gmk.py>"""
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
    out = r.stdout + r.stderr
    if r.returncode == 0: fails.append(f"{name}: expected FAIL, got rc=0\n{out[-300:]}")
    elif not re.search(reason, out): fails.append(f"{name}: failed (rc={r.returncode}) but not for /{reason}/\n{out[-300:]}")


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
    BLK0 = "\n### Block 1 — PASS\n- D_TEST: UNVERIFIED, `ear` `BỎ QUA`\nverify_cpp_t.txt audit4b_t.txt cpu_t.txt\n"
    def with_block(tail):
        reset(); wr("DECISIONS.md", rd("DECISIONS.md").replace(BLK0, "\n### Block 1 — PASS\n- D_TEST: UNVERIFIED, `ear` `BỎ QUA`\n" + tail))
    # A: `<0.08 dB` in a code span, then the evidence names, then a `>` later: a file missing must still be FAIL (it was eaten -> not checked)
    with_block("- THD `<0.08 dB`\nverify_cpp_t.txt audit4b_t.txt cpu_t.txt ghost_missing.txt\n=> PASS\n")
    r = run(*REL)
    must_fail("A code-span `<0.08 dB` must not hide a cited missing file", r, r"ghost_missing\.txt")
    must("A2 ... and no false `no evidence file` FAIL", "no evidence file" not in r.stdout, r)
    # B: evidence made on a netlist not in the ledger, cited after `<` ... `>`: must still be FAIL
    wr("cpu_t.txt", rd("cpu_t.txt")); wr("bad_t.txt", "# netlist netlist/T.net sha256 deadbeefdeadbeef\n")
    with_block("- THD `<0.08 dB`\nverify_cpp_t.txt audit4b_t.txt cpu_t.txt bad_t.txt\n=> PASS\n")
    wr("bad_t.txt", "# netlist netlist/T.net sha256 deadbeefdeadbeef\n")
    r = run(*REL)
    must_fail("B code-span `<` must not hide a stale-netlist evidence file", r, r"bad_t\.txt.*not in the ledger")
    # C control: real placeholder `<tên>` is still ignored (no file name inside it is checked)
    with_block("- THD <ghost_in_placeholder.txt> ok\nverify_cpp_t.txt audit4b_t.txt cpu_t.txt\n")
    r = run(*REL)
    must("C placeholder <ghost.txt> is still ignored as a file (no `file missing` for it)", not re.search(r"ghost_in_placeholder\.txt[^\n]*(missing|thiếu)|(missing|thiếu)[^\n]*ghost_in_placeholder\.txt", r.stdout + r.stderr), r)
    # D control: a lone `<` then a cited file: still counted (missing file FAIL)
    with_block("- THD `<0.08 dB`\nverify_cpp_t.txt audit4b_t.txt cpu_t.txt\nghost_lone.txt\n")
    r = run(*REL)
    must_fail("D file named after a lone `<` is still counted", r, r"ghost_lone\.txt")
finally:
    shutil.rmtree(td, ignore_errors=True)
print("FAIL:\n" + "\n".join(fails) if fails else "PASS (B1: `<` in a code span does not hide cited evidence; real <placeholders> still ignored)")
sys.exit(1 if fails else 0)
