#!/usr/bin/env python3
"""GMK 0.14.1 SPEC attacks (executable plan). Every attack MUST FAIL (rc != 0) once 0.14.1 lands.
Controls (X0) must already FAIL today. Usage: python3 -I test_trust_attacks.py <path/to/gmk.py>"""
import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile

GMK = os.path.abspath(sys.argv[1])
KIT = os.path.dirname(os.path.dirname(GMK))
REPO = os.path.dirname(KIT)
CS = os.path.join(KIT, "tools", "check_sync.py")

td = tempfile.mkdtemp(prefix="gmk_atk_")
fails = []


def run_gmk(cwd, *args):
    return subprocess.run([sys.executable, "-I", GMK, *args], cwd=cwd, capture_output=True, text=True, timeout=180)


def chk_fail(name, rc, out, reason=None):
    """reason= (regex that must be in the output): a FAIL for another cause does not count (0.16.32, G6: X2 stayed green on STALE alone)."""
    if rc == 0:
        fails.append(f"{name}: expected FAIL (rc!=0), got PASS (rc=0)\n{out[-300:]}")
    elif reason and not re.search(reason, out):
        fails.append(f"{name}: failed (rc={rc}) but not for /{reason}/\n{out[-300:]}")


try:
    P = os.path.join(td, "P")
    BAK = os.path.join(td, "bak")
    os.makedirs(os.path.join(P, "netlist"))
    os.makedirs(os.path.join(P, "spice"))
    os.makedirs(os.path.join(P, "source"))
    os.makedirs(os.path.join(P, "sources", "ev"))

    net_txt = ".section MAIN 1\nR0 R 10k 1=IN 2=0V\nR1 R 10k 1=IN 2=N1\nR2 R 10k 1=N1 2=0V\nD1 D D_TEST A=N1 K=0V\n"
    with open(os.path.join(P, "netlist", "T.net"), "w", encoding="utf-8") as f:
        f.write(net_txt)
    lib_txt = (
        "* gmk: UNVERIFIED src=s_unv\n.MODEL D_TEST D (IS=1e-14 N=1.0 RS=1.0)\n"
    )
    with open(os.path.join(P, "spice", "models.lib"), "w", encoding="utf-8") as f:
        f.write(lib_txt)
    with open(os.path.join(P, "sync_map.tsv"), "w", encoding="utf-8") as f:
        f.write("R1\t-\tsource\tschematic\t10k\n")
    with open(os.path.join(P, "source", "ModelData.h"), "w", encoding="utf-8") as f:
        f.write("constexpr double R1 = 10000.0;\n")

    # Source ledger (8 classes, kit-fetch captures with body_sha)
    sys.path.insert(0, os.path.dirname(GMK))
    from gmk import core as gm

    with open(os.path.join(P, "sources", "sch.txt"), "w", encoding="utf-8") as f:
        f.write("test drawing, sheet 1: the circuit of this test, drawn by hand\n")   # Gate `schematic:` (required by --release)
    with open(os.path.join(P, "sources", "manifest.tsv"), "w", encoding="utf-8") as f:
        f.write(
            f"sch\tdrawing\tsources/sch.txt\t2026-12-24\t{gm.sha(os.path.join(P, 'sources', 'sch.txt'))}\tp.1\ttest drawing\n"
            "s_unv\turl\thttps://example.com/d\t2026-12-07\t-\tp.1\tunverified test\n"
            "s_prx\turl\thttps://example.com/p\t2026-12-07\t-\t-\tproxy test\n"
        )
    srows = []
    for c_ in ("repo", "project", "designer-forum", "build-thread", "bench", "patent", "datasheet", "web"):
        if c_ in ("repo", "project"):
            ev_ = b"$ grep -rn atk docs\natk hit\n"
            tl_ = "kit-grep" if c_ == "repo" else "project_search"
        else:
            bd_ = "attack test page text with one quotable verbatim sentence\n"
            bsha = hashlib.sha256(bd_.encode("utf-8")).hexdigest()
            ev_ = (
                f"# source: https://example.com\n# class: {c_}  fetched: 2026-12-07  plan: -\n"
                f"# capture: tool=kit-fetch status=200 via=direct text_bytes={len(bd_)} body_sha={bsha}\n"
                f"# quote: attack test page text with one quotable verbatim sentence\n# ---\n" + bd_
            ).encode("utf-8")
            tl_ = "kit-fetch"
            from gmk.sources import _ledger_add; _ledger_add(P, f"S_{c_}", "atk", hashlib.sha256(bd_.encode("utf-8")).hexdigest())      # as `sources fetch` does
        fp_ = os.path.join(P, "sources", "ev", f"{c_}.txt")
        with open(fp_, "wb") as f:
            f.write(ev_)
        srows.append("\t".join([f"S_{c_}", c_, "atk", "OPENED", "2026-12-07", f"sources/ev/{c_}.txt", hashlib.sha256(ev_).hexdigest(), "FOUND", f"tool={tl_}"]))
    with open(os.path.join(P, "sources", "search_log.tsv"), "w", encoding="utf-8") as f:
        f.write("\n".join(srows) + "\n")

    # DECISIONS.md + lock netlist
    dec_p = os.path.join(P, "DECISIONS.md")
    with open(dec_p, "w", encoding="utf-8") as f:
        f.write(
            "# Test — DECISIONS\n\n## Gate\n- board: MAIN\n- map: sync_map.tsv\n- lib: spice/models.lib\n"
            "- sources: sources/manifest.tsv\n- schematic: sch\n- dsp: source/ModelData.h@MAIN\n- dsp_src: source/*\n\n"
            "## Đích và cách đo\n- Tham chiếu: test schematic\n- Sound brief: transparent diode limiter\n"
            "- metric: null <= -60 dB, THD match <= 1 dB\n- fixture: 1 kHz clean/nominal/hot\n\n"
            "## Netlist (nguồn duy nhất)\n"
            "| Tên | File | sha256 (8) | Ngày | Từ |\n|---|---|---|---|---|\n\n## Block\n"
        )
    rlk = run_gmk(P, "lock", "netlist/T.net", "--name", "R1", "--root", ".")
    if rlk.returncode != 0:
        raise RuntimeError(f"lock failed: {rlk.stdout}\n{rlk.stderr}")
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); from s1_ready import s1_ready; s1_ready(P, "netlist/T.net")
    nsha = gm.sha(os.path.join(P, "netlist", "T.net"), 8)
    rst = run_gmk(P, "dsp-stamp", "--root", ".")
    if rst.returncode != 0:
        raise RuntimeError(f"dsp-stamp failed: {rst.stdout}\n{rst.stderr}")
    dsp_stamp = rst.stdout.strip()

    with open(os.path.join(P, "verify_cpp_t.txt"), "w", encoding="utf-8") as f:
        f.write(
            f"# netlist netlist/T.net sha256 {nsha}\n{dsp_stamp}\ncompile : PASS\nMAIN : null -130 dB (PASS <= -120 dB)\noracle ngspice: gain +0.000 vs +0.000 dB (diff 0.0000 dB) | max harm diff (> -90 dBc) 0.00 dB, max residual -120.0 dBc (PASS: gain <= 0.1 dB)\n"
        )
    a4b_p = os.path.join(P, "audit4b_t.txt")
    with open(a4b_p, "w", encoding="utf-8") as f:
        f.write(
            f"# netlist netlist/T.net sha256 {nsha}\n{dsp_stamp}\n"
            "=== 4B vs 4A ORACLE (-20 dBu)\nNull (B-A re A rms)            -90.0 dB  PASS (ngưỡng -60)\nGain tuyệt đối B/A             +0.000 dB  PASS\nH2   -90.0 /   -90.0 dBc  (bỏ qua < -60.0)  BỎ QUA\nH3   -90.0 /   -90.0 dBc  (bỏ qua < -67.0)  BỎ QUA\n"
            "=== 4B vs 4A ORACLE (0 dBu)\nNull (B-A re A rms)            -90.0 dB  PASS (ngưỡng -60)\nGain tuyệt đối B/A             +0.000 dB  PASS\nH2   -90.0 /   -90.0 dBc  (bỏ qua < -60.0)  BỎ QUA\nH3   -90.0 /   -90.0 dBc  (bỏ qua < -67.0)  BỎ QUA\n"
            "=== 4B vs 4A ORACLE (+12 dBu)\nNull (B-A re A rms)            -90.0 dB  PASS (ngưỡng -60)\nGain tuyệt đối B/A             +0.000 dB  PASS\n"
            "H2   -90.0 /   -90.0 dBc  (bỏ qua < -60.0)  BỎ QUA\nH3   -90.0 /   -90.0 dBc  (bỏ qua < -67.0)  BỎ QUA\nH4 -71.9 / -83.3 dBc SỬA\n=> SỬA\n"
        )
    asha = gm.sha(a4b_p, 8)
    with open(os.path.join(P, "cpu_t.txt"), "w", encoding="utf-8") as f:
        f.write(f"{dsp_stamp}\nCPU 120.0 ns/spl PASS\n")

    with open(dec_p, encoding="utf-8") as f:
        dec_txt = f.read()
    dec_txt += (
        "\n### Block 1 — PASS\n"
        "- D_TEST: UNVERIFIED, `ear` `BỎ QUA`\n"
        "verify_cpp_t.txt audit4b_t.txt cpu_t.txt\n"
        f"- ACCEPT audit4b_t.txt sha256={asha}: H4 0.1 dB above floor, inaudible per user\n"
    )
    with open(dec_p, "w", encoding="utf-8") as f:
        f.write(dec_txt)

    # Positive baseline must PASS and print ACCEPT at top
    r_base = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    if r_base.returncode != 0 or "ACCEPT      " not in r_base.stdout:
        fails.append(f"baseline: expected PASS + top ACCEPT line, got rc={r_base.returncode}\nSTDOUT:\n{r_base.stdout}\nSTDERR:\n{r_base.stderr}")

    shutil.copytree(P, BAK)

    def reset():
        shutil.rmtree(P)
        shutil.copytree(BAK, P)
    def rel():
        return run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")

    # X0 control (already caught today): netlist-bound constant edited in the declared dsp header
    p = os.path.join(P, "source", "ModelData.h")
    with open(p, "w", encoding="utf-8") as f:
        f.write("constexpr double R1 = 12000.0;\n")
    r = rel(); chk_fail("X0 control: netlist constant R1 edited in ModelData.h", r.returncode, r.stdout)
    reset()

    # X1 M3: product DSP source NOT bound to the netlist edited after the evidence was produced
    with open(os.path.join(P, "source", "Core.h"), "w", encoding="utf-8") as f:
        f.write("constexpr double kVfs = 13.790;\n")
    r0 = rel(); chk_fail("X1 setup (0.16.31): Core.h added after stamp binding MUST fail as STALE", r0.returncode, r0.stdout)
    with open(os.path.join(P, "source", "Core.h"), "w", encoding="utf-8") as f:
        f.write("constexpr double kVfs = 17.790;\n")
    r = rel(); chk_fail("X1 M3: Core.h kVfs 13.79->17.79 after evidence", r.returncode, r.stdout)
    reset()

    # X2: VERIFIED tag with manifest file+page+sha but NO curve-check evidence
    ds = b"datasheet page text\n"
    with open(os.path.join(P, "sources", "ds.txt"), "wb") as f:
        f.write(ds)
    with open(os.path.join(P, "sources", "manifest.tsv"), "a", encoding="utf-8") as f:
        f.write("s_ver\tfile\tsources/ds.txt\t2026-12-09\t%s\tp.1\tverified-claim test\n" % hashlib.sha256(ds).hexdigest())
    lp_ = os.path.join(P, "spice", "models.lib")
    with open(lp_, encoding="utf-8") as f:
        lib_new = f.read().replace("UNVERIFIED src=s_unv", "VERIFIED src=s_ver")   # 0.16.32: read BEFORE open(..., "w") truncates (it wrote an EMPTY lib, so only STALE fired)
    with open(lp_, "w", encoding="utf-8") as f:
        f.write(lib_new)
    new_stamp = gm.dsp_stamp_line(P)       # models.lib is in the stamp: re-stamp so STALE cannot be the reason this FAILs
    for fn in ("verify_cpp_t.txt", "audit4b_t.txt"):
        fp_ = os.path.join(P, fn)
        with open(fp_, encoding="utf-8") as f:
            body_ = f.read()          # read first: open(fp_, "w") truncates
        with open(fp_, "w", encoding="utf-8") as f:
            f.write(re.sub(r"^# dsp sha256 .*", new_stamp, body_, flags=re.M))
    with open(os.path.join(P, "cpu_t.txt"), "w", encoding="utf-8") as f:
        f.write(new_stamp + "\nCPU 120.0 ns/spl PASS\n")
    a_sha = gm.sha(a4b_p, 8)
    with open(dec_p, encoding="utf-8") as f:
        d_ = f.read().replace(asha, a_sha)
    with open(dec_p, "w", encoding="utf-8") as f:
        f.write(d_)
    r = rel(); chk_fail("X2: VERIFIED model with no curve-check evidence", r.returncode, r.stdout, reason=r"(?m)^verified\s+FAIL D_TEST: VERIFIED but no evidence/curve_D_TEST\.txt")
    if "STALE" in r.stdout:
        fails.append("X2: STALE fired too: the case must isolate the VERIFIED rule\n" + r.stdout[-300:])
    n_fail_lines = len(re.findall(r"(?m)^(?!=>)\S+\s+FAIL\b", r.stdout)); m_cnt = re.search(r"=> FAIL \((\d+)\)", r.stdout)
    if not m_cnt or int(m_cnt.group(1)) != n_fail_lines:   # the `verified` line must COUNT (stage S1 repeats the reason, so rc alone would stay 1 if commands.py stopped counting it)
        fails.append(f"X2: {n_fail_lines} FAIL line(s) printed but the verdict counts {m_cnt.group(1) if m_cnt else None}: a printed FAIL that does not count\n" + r.stdout[-300:])
    reset()

finally:
    shutil.rmtree(td, ignore_errors=True)

print("FAIL:\n" + "\n".join(fails) if fails else "PASS (all spec attacks caught)")
sys.exit(1 if fails else 0)
