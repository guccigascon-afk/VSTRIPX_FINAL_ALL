#!/usr/bin/env python3
"""0.14.1 / việc 1 — DSP stamp attacks (X0, X1). check --release must FAIL when the shipped DSP source differs from the
source the evidence was made on. Own file: the frozen test_trust_attacks.py (sha 3881df29) was not in the 0.14.0 zip.
Controls (must PASS): baseline with tool-written stamps, a stamp-neutral edit (file outside dsp_src).
Usage: python3 -I kit/tests/test_dsp_stamp.py <path/to/gmk.py>"""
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
    return subprocess.run([sys.executable, "-X", "utf8", "-I", GMK, *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)


def chk_fail(name, rc, out):
    if rc == 0:
        fails.append(f"{name}: expected FAIL (rc!=0), got PASS (rc=0)\n{out[-300:]}")


try:
    P = os.path.join(td, "P")
    BAK = os.path.join(td, "bak")
    os.makedirs(os.path.join(P, "netlist"))
    os.makedirs(os.path.join(P, "spice"))
    os.makedirs(os.path.join(P, "source"))
    os.makedirs(os.path.join(P, "sources", "ev"))

    net_txt = ".section MAIN 1\nR0 R 10k 1=IN 2=0V\nR1 R 10k 1=IN 2=N1\nR2 R 10k 1=N1 2=0V\nD1 D D_TEST A=N1 K=0V\n"
    with open(os.path.join(P, "netlist", "T.net"), "w", encoding="utf-8") as fh:
        fh.write(net_txt)
    lib_txt = (
        "* gmk: UNVERIFIED src=s_unv\n.MODEL D_TEST D (IS=1e-14 N=1.0 RS=1.0)\n"
    )
    with open(os.path.join(P, "spice", "models.lib"), "w", encoding="utf-8") as fh:
        fh.write(lib_txt)
    with open(os.path.join(P, "sync_map.tsv"), "w", encoding="utf-8") as fh:
        fh.write("R1\t-\tsource\tschematic\t10k\n")
    with open(os.path.join(P, "source", "ModelData.h"), "w", encoding="utf-8") as fh:
        fh.write("constexpr double R1 = 10000.0;\n")

    # Source ledger (8 classes, kit-fetch captures with body_sha)
    sys.path.insert(0, os.path.dirname(GMK))
    from gmk import core as gm

    with open(os.path.join(P, "sources", "sch.txt"), "w", encoding="utf-8") as fh:   # Gate `schematic:` (required by --release)
        fh.write("test drawing, sheet 1: the circuit of this test, drawn by hand\n")
    with open(os.path.join(P, "sources", "manifest.tsv"), "w", encoding="utf-8") as fh:
        fh.write(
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
        with open(fp_, "wb") as fh:
            fh.write(ev_)
        srows.append("\t".join([f"S_{c_}", c_, "atk", "OPENED", "2026-12-07", f"sources/ev/{c_}.txt", hashlib.sha256(ev_).hexdigest(), "FOUND", f"tool={tl_}"]))
    with open(os.path.join(P, "sources", "search_log.tsv"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(srows) + "\n")

    # DECISIONS.md + lock netlist
    dec_p = os.path.join(P, "DECISIONS.md")
    with open(dec_p, "w", encoding="utf-8") as fh:
        fh.write(
            "# Test — DECISIONS\n\n## Gate\n- board: MAIN\n- map: sync_map.tsv\n- lib: spice/models.lib\n"
            "- sources: sources/manifest.tsv\n- schematic: sch\n- dsp: source/ModelData.h@MAIN\n- dsp_src: source/ModelData.h\n\n## Đích và cách đo\n- Tham chiếu: test fixture\n- Sound brief: test fixture\n\n## Netlist (nguồn duy nhất)\n"
            "| Tên | File | sha256 (8) | Ngày | Từ |\n|---|---|---|---|---|\n\n## Block\n"
        )
    rlk = run_gmk(P, "lock", "netlist/T.net", "--name", "R1", "--root", ".")
    if rlk.returncode != 0:
        raise RuntimeError(f"lock failed: {rlk.stdout}\n{rlk.stderr}")
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from s1_ready import s1_ready; s1_ready(P, "netlist/T.net")
    nsha = gm.sha(os.path.join(P, "netlist", "T.net"), 8)

    stamp = gm.dsp_stamp_line(P)   # 0.14.1: the line audit-4b / verify-cpp write; hand-run evidence (cpu) gets it from `gmk.py dsp-stamp`
    assert stamp.startswith("# dsp sha256 "), stamp
    with open(os.path.join(P, "verify_cpp_t.txt"), "w", encoding="utf-8") as fh:
        fh.write(
            f"# netlist netlist/T.net sha256 {nsha}\n{stamp}\ncompile : PASS\nMAIN : null -130 dB (PASS <= -120 dB)\noracle ngspice: gain +0.000 vs +0.000 dB (diff 0.0000 dB) | max harm diff (> -90 dBc) 0.00 dB, max residual -120.0 dBc (PASS: gain <= 0.1 dB)\n"
        )
    a4b_p = os.path.join(P, "audit4b_t.txt")
    with open(a4b_p, "w", encoding="utf-8") as fh:
        fh.write(
            f"# netlist netlist/T.net sha256 {nsha}\n{stamp}\n=== 4B vs 4A ORACLE (0 dBu)\nNull (B-A re A rms)            -90.0 dB  PASS (ngưỡng -60)\nGain tuyệt đối B/A             +0.000 dB  PASS\nH2   -90.0 /   -90.0 dBc  (bỏ qua < -60.0)  BỎ QUA\nH3   -90.0 /   -90.0 dBc  (bỏ qua < -67.0)  BỎ QUA\nH4 -71.9 / -83.3 dBc SỬA\n=> SỬA\n=== 4B vs 4A ORACLE (+10 dBu)\nNull (B-A re A rms)            -90.0 dB  PASS (ngưỡng -60)\nGain tuyệt đối B/A             +0.000 dB  PASS\nH2   -90.0 /   -90.0 dBc  (bỏ qua < -60.0)  BỎ QUA\nH3   -90.0 /   -90.0 dBc  (bỏ qua < -67.0)  BỎ QUA\nNull (B-A re A rms)            -85.0 dB  PASS (ngưỡng -60)\n=> PASS\n=== 4B vs 4A ORACLE (+18 dBu)\nNull (B-A re A rms)            -90.0 dB  PASS (ngưỡng -60)\nGain tuyệt đối B/A             +0.000 dB  PASS\nH2   -90.0 /   -90.0 dBc  (bỏ qua < -60.0)  BỎ QUA\nH3   -90.0 /   -90.0 dBc  (bỏ qua < -67.0)  BỎ QUA\nNull (B-A re A rms)            -82.0 dB  PASS (ngưỡng -60)\n=> PASS\n"
        )
    asha = gm.sha(a4b_p, 8)
    with open(os.path.join(P, "cpu_t.txt"), "w", encoding="utf-8") as fh:
        fh.write(stamp + "\nCPU 120.0 ns/spl PASS\n")

    with open(dec_p, encoding="utf-8") as fh:
        dec_txt = fh.read()
    dec_txt += (
        "\n### Block 1 — PASS\n"
        "- D_TEST: UNVERIFIED, `ear` `BỎ QUA`\n"
        "verify_cpp_t.txt audit4b_t.txt cpu_t.txt\n"
        f"- ACCEPT audit4b_t.txt sha256={asha}: H4 0.1 dB above floor, inaudible per user\n"
    )
    with open(dec_p, "w", encoding="utf-8") as fh:
        fh.write(dec_txt)

    # Positive baseline must PASS and print ACCEPT at top
    r_base = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    if r_base.returncode != 0 or "ACCEPT      " not in r_base.stdout:
        fails.append(f"baseline: expected PASS + top ACCEPT line, got rc={r_base.returncode}\nSTDOUT:\n{r_base.stdout}\nSTDERR:\n{r_base.stderr}")

    shutil.copytree(P, BAK)

    def reset():
        shutil.rmtree(P)
        shutil.copytree(BAK, P)


    # extra DSP file that holds product constants NOT bound to the netlist (what X1 mutates)
    with open(os.path.join(BAK, "source", "Dsp.h"), "w", encoding="utf-8") as fh:
        fh.write("constexpr double kVfs = 13.79;\n")
    shutil.rmtree(P); shutil.copytree(BAK, P)
    with open(dec_p, encoding="utf-8") as fh:
        d0 = fh.read().replace("- dsp_src: source/ModelData.h", "- dsp_src: source/*.h")
    with open(dec_p, "w", encoding="utf-8") as fh:
        fh.write(d0)
    # re-stamp with the function the tools use (verify_cpp, audit4b: ACCEPT sha must follow the new audit4b bytes)
    st = gm.dsp_stamp_line(P)
    assert st.startswith("# dsp sha256 ") and "source/Dsp.h=" in st, st
    for fn in ("verify_cpp_t.txt", "audit4b_t.txt", "cpu_t.txt"):
        fp = os.path.join(P, fn)
        with open(fp, encoding="utf-8") as fh:
            L = [l for l in fh.read().splitlines() if not l.startswith("# dsp sha256 ")]
        k = 1 if L[0].startswith("# netlist") else 0
        with open(fp, "w", encoding="utf-8") as fh:
            fh.write("\n".join(L[:k] + [st] + L[k:]) + "\n")
    asha2 = gm.sha(os.path.join(P, "audit4b_t.txt"), 8)
    with open(dec_p, encoding="utf-8") as fh:
        d0 = fh.read().replace(asha, asha2)
    with open(dec_p, "w", encoding="utf-8") as fh:
        fh.write(d0)
    shutil.rmtree(BAK); shutil.copytree(P, BAK)

    r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    if r.returncode != 0:
        fails.append(f"control baseline (tool-written stamp): expected PASS, got rc={r.returncode}\n{r.stdout[-500:]}")

    def attack(name, expect, fn):
        reset(); fn()
        r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
        chk_fail(name, r.returncode, r.stdout)
        if r.returncode != 0 and expect not in r.stdout:
            fails.append(f"{name}: failed but not for the expected reason ({expect!r})\n{r.stdout[-400:]}")

    def edit(rel, a_, b_):
        fp = os.path.join(P, rel)
        with open(fp, encoding="utf-8") as fh:
            t = fh.read()
        assert a_ in t, (rel, a_)
        with open(fp, "w", encoding="utf-8") as fh:
            fh.write(t.replace(a_, b_, 1))

    # X0 control: constant bound to the netlist (R1) edited in the Gate-declared header -> check_sync catches it
    attack("X0 netlist-bound constant edited", "FAIL", lambda: edit("source/ModelData.h", "10000.0", "12000.0"))
    # X1: product constant NOT bound to the netlist edited after the evidence was made (kVfs 13.79 -> 17.79)
    attack("X1 kVfs edited after evidence", "FAIL STALE", lambda: edit("source/Dsp.h", "13.79", "17.79"))
    # X1b: stamp removed from one evidence file
    def rm_stamp():
        fp = os.path.join(P, "cpu_t.txt")
        with open(fp, encoding="utf-8") as fh:
            _lines = fh.read().splitlines()
        with open(fp, "w", encoding="utf-8") as fh:
            fh.write("\n".join(l for l in _lines if not l.startswith("# dsp sha256 ")) + "\n")
    attack("X1b stamp missing in cpu evidence", "no `# dsp sha256` stamp", rm_stamp)
    # X1c: new DSP file added after the evidence (glob in dsp_src)
    def add_new():
        with open(os.path.join(P, "source", "New.h"), "w") as fh:
            fh.write("constexpr double kNew = 1.0;\n")
    attack("X1c new DSP file after evidence", "FAIL STALE", add_new)
    # X1d: models.lib edited after the evidence
    attack("X1d models.lib edited after evidence", "FAIL STALE", lambda: edit("spice/models.lib", "IS=1e-14", "IS=2e-14"))
    # X1e: Gate without dsp_src:
    attack("X1e Gate without dsp_src", "no dsp_src: in Gate", lambda: edit("DECISIONS.md", "- dsp_src: source/*.h\n", ""))
    # X1f: stamp line lies about a file name (extra file listed that does not exist in the Gate set)
    attack("X1f stamp lists a different file set", "FAIL STALE", lambda: edit("verify_cpp_t.txt", "source/Dsp.h=", "source/Other.h="))
    # ---- việc 2: VERIFIED <=> curve-check evidence (spec X2 + 4 variants). Evidence is written by the real `gmk.py curve-check` (needs ngspice).
    import math
    def restamp():   # a VERIFIED upgrade edits models.lib, which the DSP stamp covers: re-stamp the way a re-run of the tools would
        st2 = gm.dsp_stamp_line(P)
        for fn in ("verify_cpp_t.txt", "audit4b_t.txt", "cpu_t.txt"):
            fp = os.path.join(P, fn)
            with open(fp, encoding="utf-8") as fh:
                L = [l for l in fh.read().splitlines() if not l.startswith("# dsp sha256 ")]
            k = 1 if L[0].startswith("# netlist") else 0
            with open(fp, "w", encoding="utf-8") as fh:
                fh.write("\n".join(L[:k] + [st2] + L[k:]) + "\n")
        with open(dec_p, encoding="utf-8") as fh:
            dt = fh.read()
        dt = re.sub(r"(ACCEPT audit4b_t.txt sha256=)[0-9a-f]{8}", lambda m: m.group(1) + gm.sha(os.path.join(P, "audit4b_t.txt"), 8), dt)
        with open(dec_p, "w", encoding="utf-8") as fh:
            fh.write(dt)
    def ds_setup():
        ds = b"datasheet page text\n"
        with open(os.path.join(P, "sources", "ds.txt"), "wb") as fh:
            fh.write(ds)
        with open(os.path.join(P, "sources", "manifest.tsv"), "a", encoding="utf-8") as f:
            f.write("s_ver\tfile\tsources/ds.txt\t2026-12-09\t%s\tp.1\tverified-claim test\n" % hashlib.sha256(ds).hexdigest())
        edit("spice/models.lib", "UNVERIFIED src=s_unv", "VERIFIED src=s_ver"); restamp()
    def write_csv(method):
        rows = "".join(f"{v:.3f},{1e-14 * (math.exp(v / 0.025852) - 1):.6e}\n" for v in (0.40, 0.45, 0.50, 0.55))
        with open(os.path.join(P, "d_test.csv"), "w") as fh:
            fh.write(f"# src=s_ver page=p.1 method={method}\nv_v,i_a\n" + rows)
    def curve(method="table"):
        write_csv(method)
        return subprocess.run([sys.executable, "-I", GMK, "curve-check", "spice/models.lib", "D_TEST", "d_test.csv", "--kind", "diode", "--max-err", "10"], cwd=P, capture_output=True, text=True, timeout=180)
    if shutil.which("ngspice"):
        attack("X2 VERIFIED model, no curve-check evidence", "no evidence/curve_D_TEST.txt", lambda: ds_setup())
        def ok_ev():
            ds_setup(); rc = curve()
            if rc.returncode != 0: fails.append("X2 setup: curve-check failed\n" + rc.stdout[-400:] + rc.stderr[-200:])
        reset(); ok_ev(); restamp(); r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
        if r.returncode != 0: fails.append("X2 control: VERIFIED + tool-written evidence must PASS\n" + r.stdout[-500:])
        def card_changed(): ok_ev(); edit("spice/models.lib", "IS=1e-14", "IS=2e-14"); restamp()
        attack("X2b card edited after curve-check", "STALE curve evidence (model card", card_changed)
        def csv_changed(): ok_ev(); edit("d_test.csv", "0.450", "0.451")
        attack("X2c CSV edited after curve-check", "STALE curve evidence (CSV", csv_changed)
        def plot_data(): ds_setup(); curve("plot tool=WebPlotDigitizer"); restamp()
        attack("X2d data read from a plot -> never VERIFIED", "method=plot", plot_data)
        def fake_ev():
            ds_setup()
            os.makedirs(os.path.join(P, "evidence"), exist_ok=True)
            with open(os.path.join(P, "evidence", "curve_D_TEST.txt"), "w") as fh:
                fh.write("hello\n")
        attack("X2e hand-typed evidence file", "unreadable or not PASS", fake_ev)
    else:
        fails.append("X2: ngspice not installed (NOT RUN, not a pass)")

    # ---- việc 3 (X3): S1 gate. bom_args in Gate -> check re-runs bom-diff with the saved flags
    def bom_setup(r2="10k"):
        with open(os.path.join(P, "bom.csv"), "w") as fh:
            fh.write(f"refs,value,qty\nR0 R1,10k,2\nR2,{r2},1\nD1,D_TEST,1\n")
        with open(dec_p, encoding="utf-8") as fh:
            d_ = fh.read().replace("- bom_args: sources/BOM.csv\n", "- bom_args: bom.csv --board MAIN\n", 1)
        with open(dec_p, "w", encoding="utf-8") as fh:
            fh.write(d_)
    reset(); bom_setup(); r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    if r.returncode != 0 or "S1 bom" not in r.stdout: fails.append("X3 control: matching BOM must PASS and be listed\n" + r.stdout[-500:])
    attack("X3 BOM disagrees with netlist (R2 22k vs 10k)", "FAIL", lambda: bom_setup("22k"))
    def bom_gone(): bom_setup(); os.remove(os.path.join(P, "bom.csv"))
    attack("X3b saved BOM file removed", "S1 bom", bom_gone)
    attack("X3c old Gate key wire_args is refused, not skipped", "netgen", lambda: edit("DECISIONS.md", "- dsp_src:", "- wire_args: groups.txt\n- dsp_src:"))

    # X1g: evidence glued from two runs: a second stamp line from other source must not hide behind the first
    def two_stamps():
        fp = os.path.join(P, "verify_cpp_t.txt")
        with open(fp, encoding="utf-8") as fh:
            L = fh.read().splitlines()
        st1 = next(l for l in L if l.startswith("# dsp sha256 "))
        import re as _re
        with open(fp, "a", encoding="utf-8") as fh:
            fh.write(_re.sub(r"(source/Dsp.h=)[0-9a-f]{8}", r"\g<1>deadbeef", st1) + "\n")
    attack("X1g second stamp line disagrees", "FAIL STALE", two_stamps)
    # X1h: dsp_src: source/**/*.h covers sub-folders: a new file there after the evidence -> STALE
    def sub_dir():
        edit("DECISIONS.md", "- dsp_src: source/*.h", "- dsp_src: source/**/*.h")
        os.makedirs(os.path.join(P, "source", "sub"))
        with open(os.path.join(P, "source", "sub", "A.h"), "w") as fh:
            fh.write("constexpr double kA = 1.0;\n")
    attack("X1h new file in a sub-folder under **", "FAIL STALE", sub_dir)
    # control: a file OUTSIDE dsp_src (README) changes -> still PASS (the stamp is not a whole-tree hash)
    reset()
    with open(os.path.join(P, "README.txt"), "w") as fh:
        fh.write("notes\n")
    r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    if r.returncode != 0:
        fails.append(f"control: file outside dsp_src changed must PASS, got rc={r.returncode}\n{r.stdout[-400:]}")

finally:
    shutil.rmtree(td, ignore_errors=True)

print("FAIL:\n" + "\n".join(fails) if fails else "PASS (X0, X1, X1b-h, X2, X2b-e, X3, X3b, X3c caught; controls pass)")
sys.exit(1 if fails else 0)
