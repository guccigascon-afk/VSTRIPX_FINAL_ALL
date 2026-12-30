#!/usr/bin/env python3
"""Adversarial attack matrix for Gear Mod Kit (check --release, check_sync, sources audit).
Every attack MUST FAIL (non-zero rc). A gate that passes an attack is broken.
Usage: python3 -I kit/tests/test_release_attacks.py <path/to/gmk.py>"""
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
    """reason= (regex that must be in the output): a FAIL for another cause does not count (0.16.32, G6)."""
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

    # F4 ACCEPT governance checks on baseline (which contains 1 unapproved ACCEPT):
    # 1) Unapproved ACCEPT in check --release -> rc=2 (ACCEPT_PENDING)
    r_unapp = run_gmk(P, "check", "--root", ".", "--release")
    if r_unapp.returncode != 2 or "ACCEPT_PENDING" not in r_unapp.stdout:
        fails.append(f"F4a unapproved ACCEPT: expected rc=2 ACCEPT_PENDING, got rc={r_unapp.returncode}\nSTDOUT:\n{r_unapp.stdout}")
    # 2) ACCEPT with --allow-accept -> rc=0
    r_base = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    if r_base.returncode != 0 or "ACCEPT      " not in r_base.stdout:
        fails.append(f"F4b baseline --allow-accept: expected rc=0 + top ACCEPT line, got rc={r_base.returncode}\nSTDOUT:\n{r_base.stdout}\nSTDERR:\n{r_base.stderr}")
    # 3) ACCEPT with matching external APPROVALS.tsv -> rc=0
    asha64 = gm.sha(a4b_p, 64)
    appr_p = os.path.join(td, "APPROVALS.tsv")   # 0.16.2: approvals live OUTSIDE the Project and are passed with --approvals
    with open(appr_p, "w", encoding="utf-8") as fh:
        fh.write(f"file\tsha256\tapprover\tdate\tnote\naudit4b_t.txt\t{asha64}\tengineer\t2026-12-10\tverified\n")
    r_appr = run_gmk(P, "check", "--root", ".", "--release", "--approvals", appr_p)
    if r_appr.returncode != 0 or "APPROVED via APPROVALS.tsv" not in r_appr.stdout:
        fails.append(f"F4c matching APPROVALS.tsv: expected rc=0, got rc={r_appr.returncode}\nSTDOUT:\n{r_appr.stdout}")
    # 4) ACCEPT with mismatched/tampered APPROVALS.tsv SHA -> rc=2
    with open(appr_p, "w", encoding="utf-8") as fh:
        fh.write("file\tsha256\tapprover\tdate\tnote\naudit4b_t.txt\t0000000000000000\tengineer\t2026-12-10\tbad\n")
    r_bad_appr = run_gmk(P, "check", "--root", ".", "--release", "--approvals", appr_p)
    if r_bad_appr.returncode != 2:
        fails.append(f"F4d mismatched APPROVALS.tsv SHA: expected rc=2, got rc={r_bad_appr.returncode}\nSTDOUT:\n{r_bad_appr.stdout}")
    # 5) ACCEPT with mismatched directory path in APPROVALS.tsv (DEFECT-4) -> rc=2
    with open(appr_p, "w", encoding="utf-8") as fh:
        fh.write(f"file\tsha256\tapprover\tdate\tnote\nwrong_dir/audit4b_t.txt\t{asha64}\tengineer\t2026-12-10\tmismatched_dir\n")
    r_bad_dir = run_gmk(P, "check", "--root", ".", "--release", "--approvals", appr_p)
    if r_bad_dir.returncode != 2:
        fails.append(f"F4e mismatched APPROVALS.tsv dir: expected rc=2, got rc={r_bad_dir.returncode}\nSTDOUT:\n{r_bad_dir.stdout}")
    # 0.16.2: an APPROVALS.tsv written inside the Project is never read
    with open(os.path.join(P, "APPROVALS.tsv"), "w", encoding="utf-8") as fh:
        fh.write(f"file\tsha256\tapprover\tdate\tnote\naudit4b_t.txt\t{asha64}\tagent\t2026-12-10\tself\n")
    r_impl = run_gmk(P, "check", "--root", ".", "--release")
    if r_impl.returncode != 2:
        fails.append(f"F4j implicit <Project>/APPROVALS.tsv: expected rc=2 (ignored), got rc={r_impl.returncode}\nSTDOUT:\n{r_impl.stdout}")
    os.remove(os.path.join(P, "APPROVALS.tsv"))
    os.remove(appr_p)

    shutil.copytree(P, BAK)

    def reset():
        shutil.rmtree(P)
        shutil.copytree(BAK, P)

    def chk_rc1(name, rc, out, reason=None):
        if rc != 1:
            fails.append(f"{name}: expected FAIL (rc=1), got rc={rc}\n{out[-300:]}")
        elif reason and not re.search(reason, out):
            fails.append(f"{name}: failed (rc=1) but not for /{reason}/\n{out[-300:]}")

    # Attack 1: dummy "hello" evidence
    for fn in ("verify_cpp_t.txt", "audit4b_t.txt", "cpu_t.txt"):
        with open(os.path.join(P, fn), "w", encoding="utf-8") as fh:
            fh.write("hello\n")
    r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A1 dummy hello evidence", r.returncode, r.stdout)
    reset()

    # Attack 2: dummy cpu "hello ns/spl"
    with open(os.path.join(P, "cpu_t.txt"), "w", encoding="utf-8") as fh:
        fh.write("hello ns/spl\n")
    r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A2 dummy cpu without numeric value", r.returncode, r.stdout)
    reset()

    # Attack 3: tamper ACCEPTed file (sha256 mismatch)
    with open(os.path.join(P, "audit4b_t.txt"), "a", encoding="utf-8") as fh:
        fh.write("=> FAIL broken\n")
    r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A3 tampered ACCEPTed file", r.returncode, r.stdout, reason=r"failing verdict")
    reset()

    # Attack 4: compile FAIL / NOT RUN / mid-line FAIL
    for lbl, line in (
        ("A4a compile FAIL", "compile     : FAIL (err)\n"),
        ("A4b oracle NOT RUN", "oracle ngspice: NOT RUN\n"),
        ("A4c mid-line FAIL", "MAIN : FAIL no signal\n"),
    ):
        with open(os.path.join(P, "verify_cpp_t.txt"), "a", encoding="utf-8") as fh:
            fh.write(line)
        r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
        chk_rc1(lbl, r.returncode, r.stdout)
        reset()

    # Attack 5: ACCEPT moved into code fence
    with open(dec_p, encoding="utf-8") as fh:
        d = fh.read()
    d = re.sub(r"^- ACCEPT .*", "```\n- ACCEPT audit4b_t.txt sha256=" + asha + ": H4 0.1 dB above floor\n```", d, flags=re.M)
    with open(dec_p, "w", encoding="utf-8") as fh:
        fh.write(d)
    r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A5 ACCEPT inside code fence", r.returncode, r.stdout, reason=r"failing verdict")
    reset()

    # Attack 6: stale netlist sha in evidence
    with open(os.path.join(P, "verify_cpp_t.txt"), encoding="utf-8") as fh:
        v = fh.read().replace(nsha, "deadbeef")
    with open(os.path.join(P, "verify_cpp_t.txt"), "w", encoding="utf-8") as fh:
        fh.write(v)
    r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A6 stale netlist sha", r.returncode, r.stdout, reason=r"missing latest netlist sha256")
    reset()

    # Attack 7: D2 UNVERIFIED doc removed (only prose mention left)
    with open(dec_p, encoding="utf-8") as fh:
        d = fh.read().replace("- D_TEST: UNVERIFIED, `ear` `BỎ QUA`", "D_TEST is a diode")
    with open(dec_p, "w", encoding="utf-8") as fh:
        fh.write(d)
    r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A7 UNVERIFIED model missing D2 verification row", r.returncode, r.stdout)
    reset()

    # Attack 7b (F4): D2 UNVERIFIED prose bypass ("- D_TEST: UNVERIFIED (not tested)")
    with open(dec_p, encoding="utf-8") as fh:
        d = fh.read().replace("- D_TEST: UNVERIFIED, `ear` `BỎ QUA`", "- D_TEST: UNVERIFIED (not tested)")
    with open(dec_p, "w", encoding="utf-8") as fh:
        fh.write(d)
    r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A7b D2 UNVERIFIED prose bypass", r.returncode, r.stdout)
    reset()

    # Attack 8: Gate missing lib:
    with open(dec_p, encoding="utf-8") as fh:
        d = fh.read()
    d = "\n".join(l for l in d.splitlines() if not l.startswith("- lib:")) + "\n"
    with open(dec_p, "w", encoding="utf-8") as fh:
        fh.write(d)
    r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A8 Gate missing lib:", r.returncode, r.stdout)
    reset()

    # Attack 9: unused PROXY model on disk
    with open(os.path.join(P, "spice", "models.lib"), "a", encoding="utf-8") as fh:
        fh.write("* gmk: PROXY src=s_prx\n.MODEL D_PRX D (IS=1e-14 N=1.8 RS=10)\n")
    r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A9 unused PROXY model", r.returncode, r.stdout)
    reset()

    # Attack 10: check_sync comment, string literal, and wrong netlist ref inside gmk:off
    for lbl, hdr_body in (
        ("A10a comment net::R1", "// see net::R1\nconstexpr double kDummy = 1.0;\n"),
        ("A10b string net::R1", 'const char* s = "net::R1";\nconstexpr double kDummy = 1.0;\n'),
        ("A10c wrong R1 inside gmk:off", "// gmk:off test\nconstexpr double R1 = 47000.0;\n// gmk:on\nconstexpr double R2 = 10000.0;\n"),
    ):
        hp = os.path.join(td, "atk.h")
        with open(hp, "w", encoding="utf-8") as fh:
            fh.write(hdr_body)
        rc_s = subprocess.run([sys.executable, "-I", CS, os.path.join(P, "netlist", "T.net"), hp], capture_output=True, text=True, timeout=180)
        chk_fail(lbl, rc_s.returncode, rc_s.stdout + rc_s.stderr)

    # Attack 11: kit-fetch evidence body edited after capture (body_sha no longer matches; log sha re-hashed)
    fp_web = os.path.join(P, "sources", "ev", "web.txt")
    with open(fp_web, "rb") as fh:
        ev_ed = fh.read().replace(b"attack test page text", b"edited test page text")
    with open(fp_web, "wb") as fh:
        fh.write(ev_ed)
    sl_p = os.path.join(P, "sources", "search_log.tsv")
    with open(sl_p, encoding="utf-8") as fh:
        sl_lines = fh.read().splitlines()
    for i, l in enumerate(sl_lines):
        if l.startswith("S_web\t"):
            cols = l.split("\t")
            cols[6] = hashlib.sha256(ev_ed).hexdigest()
            sl_lines[i] = "\t".join(cols)
    with open(sl_p, "w", encoding="utf-8") as fh:
        fh.write("\n".join(sl_lines) + "\n")
    r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A11 kit-fetch body edited after capture (body_sha)", r.returncode, r.stdout)
    reset()

    # Attack 12 (F3): Forged verify_cpp numeric null -50.00 dB with PASS
    with open(os.path.join(P, "verify_cpp_t.txt"), "w", encoding="utf-8") as fh:
        fh.write(
            f"# netlist netlist/T.net sha256 {nsha}\n{stamp}\ncompile : PASS\nMAIN : null -50.00 dB (PASS <= -120 dB)\noracle ngspice: gain +0.000 vs +0.000 dB (diff 0.0000 dB) | max harm diff (> -90 dBc) 0.00 dB, max residual -120.0 dBc (PASS: gain <= 0.1 dB)\n"
        )
    r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A12a forged verify_cpp null -50.00 dB with PASS", r.returncode, r.stdout, reason=r"numeric null")
    reset()

    # Attack 12b (F3): Forged verify_cpp tampered threshold <= -1 dB
    with open(os.path.join(P, "verify_cpp_t.txt"), "w", encoding="utf-8") as fh:
        fh.write(
            f"# netlist netlist/T.net sha256 {nsha}\n{stamp}\ncompile : PASS\nMAIN : null -130.00 dB (PASS <= -1 dB)\noracle ngspice: gain +0.000 vs +0.000 dB (diff 0.0000 dB) | max harm diff (> -90 dBc) 0.00 dB, max residual -120.0 dBc (PASS: gain <= 0.1 dB)\n"
        )
    r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A12b forged verify_cpp threshold <= -1 dB", r.returncode, r.stdout, reason=r"tampered null threshold")
    reset()

    # Attack 13 (F3): Forged audit4b numeric null/gain/spur, empty-metrics stub (DEFECT-1), and # --abx-approved bypass (DEFECT-2)
    for lbl, bad_line in (
        ("A13a forged audit4b null -10 dB PASS", "Null (B-A re A rms) -10.0 dB  PASS (ngưỡng -60)\n=> BỎ QUA\n"),
        ("A13b forged audit4b gain +2.0 dB BỎ QUA", "Gain tuyệt đối B/A +2.000 dB  BỎ QUA\n=> BỎ QUA\n"),
        ("A13c forged audit4b audible spur BỎ QUA", "Spur không hài (alias) -120.0 @5000 Hz / -60.0 @5000 Hz dBc  (bỏ qua < -80)  BỎ QUA\n=> BỎ QUA\n"),
        ("A13d forged audit4b empty-metrics stub", "=> PASS\n"),
        ("A13e forged audit4b # --abx-approved bypass", "# --abx-approved\nNull (B-A re A rms) -10.0 dB  PASS\n=> PASS\n"),
    ):
        with open(os.path.join(P, "audit4b_t.txt"), "w", encoding="utf-8") as fh:
            fh.write(
                f"# netlist netlist/T.net sha256 {nsha}\n{stamp}\n=== 4B vs 4A ORACLE\nNull (B-A re A rms)            -90.0 dB  PASS (ngưỡng -60)\nGain tuyệt đối B/A             +0.000 dB  PASS\nH2   -90.0 /   -90.0 dBc  (bỏ qua < -60.0)  BỎ QUA\nH3   -90.0 /   -90.0 dBc  (bỏ qua < -67.0)  BỎ QUA\n{bad_line}"
            )
        r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
        chk_rc1(lbl, r.returncode, r.stdout)
        reset()

    # Attack 14 (F3): Forged curve-check numeric error > 10% with => PASS
    ds_bytes = b"D_TEST datasheet table\n"
    with open(os.path.join(P, "sources", "ds.txt"), "wb") as fh:
        fh.write(ds_bytes)
    with open(os.path.join(P, "sources", "manifest.tsv"), "a", encoding="utf-8") as mf:
        mf.write(f"s_ver\tfile\tsources/ds.txt\t2026-12-10\t{hashlib.sha256(ds_bytes).hexdigest()}\tp.1\tverified\n")
    with open(os.path.join(P, "spice", "models.lib"), "w", encoding="utf-8") as fh:
        fh.write(
            "* gmk: VERIFIED src=s_ver\n.MODEL D_TEST D (IS=1e-14 N=1.0 RS=1.0)\n"
        )
    with open(os.path.join(P, "d_test.csv"), "w", encoding="utf-8") as fh:
        fh.write("# src=s_ver page=p.1 method=table\nv_v,i_a\n0.5,1e-5\n")
    os.makedirs(os.path.join(P, "evidence"), exist_ok=True)
    with open(os.path.join(P, "evidence", "curve_D_TEST.txt"), "w", encoding="utf-8") as fh:
        fh.write(
            f"# curve-check D_TEST card sha256 {gm.card_sha(os.path.join(P, 'spice', 'models.lib'), 'D_TEST')} "
            f"csv d_test.csv sha256 {gm.sha(os.path.join(P, 'd_test.csv'), 8)} method table\n"
            f"# max_rel_err = 18.50% | median_rel_err = 12.00%\n=> PASS\n"
        )
    new_stamp = gm.dsp_stamp_line(P)
    for fn in ("verify_cpp_t.txt", "audit4b_t.txt", "cpu_t.txt"):
        fp_ = os.path.join(P, fn)
        with open(fp_, encoding="utf-8") as fh:
            _txt = fh.read()
        with open(fp_, "w", encoding="utf-8") as fh:
            fh.write(re.sub(r"^# dsp sha256 .*", new_stamp, _txt, flags=re.M))
    r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A14 forged curve-check > 10% with => PASS", r.returncode, r.stdout, reason=r"curve")
    reset()

    # Attack 15 (F3): Forged cpu 999999999 ns/spl and 999.0 s/s (DEFECT-3)
    with open(os.path.join(P, "cpu_t.txt"), "w", encoding="utf-8") as fh:
        fh.write(stamp + "\nCPU 999999999 ns/spl PASS\n")
    r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A15a forged cpu 999999999 ns/spl", r.returncode, r.stdout, reason=r"ns/spl invalid or exceeds")
    reset()

    with open(os.path.join(P, "cpu_t.txt"), "w", encoding="utf-8") as fh:
        fh.write(stamp + "\nCPU 999.0 s/s PASS\n")
    r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A15b forged cpu 999.0 s/s", r.returncode, r.stdout, reason=r"s/s invalid or exceeds")
    reset()

    # Attack 16 (F3): Forged pluginval with FAILED line before SUCCESS
    with open(os.path.join(P, "MyPlugin.vst3"), "w", encoding="utf-8") as fh:
        fh.write("dummy vst3\n")
    with open(os.path.join(P, "pluginval_t.txt"), "w", encoding="utf-8") as fh:
        fh.write(
            stamp + "\nStrictness level: 10\nStarting test: Allocator ... FAILED\nSUCCESS\n"
        )
    with open(dec_p, encoding="utf-8") as fh:
        d = fh.read().replace("cpu_t.txt", "cpu_t.txt MyPlugin.vst3 pluginval_t.txt")
    with open(dec_p, "w", encoding="utf-8") as fh:
        fh.write(d)
    r = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A16 forged pluginval with FAILED line before SUCCESS", r.returncode, r.stdout, reason=r"pluginval contains 1 FAILED")
    reset()

    # F4f-F4i (DEFECT-5): APPROVALS.tsv parent-traversal / absolute-path rejection & valid relative normalization
    os.makedirs(os.path.join(P, "reports"), exist_ok=True)
    shutil.copyfile(os.path.join(P, "audit4b_t.txt"), os.path.join(P, "reports", "audit4b_t.txt"))
    with open(dec_p, encoding="utf-8") as fh:
        d = fh.read().replace("audit4b_t.txt", "reports/audit4b_t.txt")
    with open(dec_p, "w", encoding="utf-8") as fh:
        fh.write(d)
    for lbl, bad_path in (
        ("F4f APPROVALS.tsv parent escape ../reports/audit4b_t.txt", "../reports/audit4b_t.txt"),
        ("F4g APPROVALS.tsv double parent escape ../../reports/audit4b_t.txt", "../../reports/audit4b_t.txt"),
        ("F4h APPROVALS.tsv absolute path /reports/audit4b_t.txt", "/reports/audit4b_t.txt"),
    ):
        with open(appr_p, "w", encoding="utf-8") as fh:
            fh.write(
                f"file\tsha256\tapprover\tdate\tnote\n{bad_path}\t{asha64}\tengineer\t2026-12-10\tpath_bypass\n"
            )
        r_esc = run_gmk(P, "check", "--root", ".", "--release", "--approvals", appr_p)
        if r_esc.returncode != 2 or "ACCEPT_PENDING" not in r_esc.stdout:
            fails.append(f"{lbl}: expected rc=2 ACCEPT_PENDING, got rc={r_esc.returncode}\nSTDOUT:\n{r_esc.stdout}")
    with open(appr_p, "w", encoding="utf-8") as fh:
        fh.write(
            f"file\tsha256\tapprover\tdate\tnote\nreports/./audit4b_t.txt\t{asha64}\tengineer\t2026-12-10\tvalid_norm\n"
        )
    r_ok_norm = run_gmk(P, "check", "--root", ".", "--release", "--approvals", appr_p)
    if r_ok_norm.returncode != 0 or "APPROVED via APPROVALS.tsv" not in r_ok_norm.stdout:
        fails.append(f"F4i APPROVALS.tsv valid reports/./audit4b_t.txt: expected rc=0, got rc={r_ok_norm.returncode}\nSTDOUT:\n{r_ok_norm.stdout}")
    reset()

    # Attack 16 (C1): Spoofing '// dk partition' comment in monolithic DSP file must NOT relax verify_cpp null limit from -120 to -60 dB
    dsp_p = os.path.join(P, "source", "ModelData.h")
    with open(dsp_p, encoding="utf-8") as fh:
        orig_dsp = fh.read()
    with open(dsp_p, "w", encoding="utf-8") as fh:
        fh.write("// fake dk partition comment\n" + orig_dsp)
    stamp_spoof = gm.dsp_stamp_line(P)
    with open(os.path.join(P, "verify_cpp_t.txt"), "w", encoding="utf-8") as fh:
        fh.write(
            f"# netlist netlist/T.net sha256 {nsha}\n{stamp_spoof}\ncompile : PASS\nMAIN : null -75.0 dB (PASS <= -60 dB)\noracle ngspice: gain +0.000 vs +0.000 dB (diff 0.0000 dB) | max harm diff (> -90 dBc) 0.00 dB, max residual -120.0 dBc (PASS: gain <= 0.1 dB)\n"
        )
    with open(os.path.join(P, "cpu_t.txt"), "w", encoding="utf-8") as fh:
        fh.write(stamp_spoof + "\nCPU 120.0 ns/spl PASS\n")
    with open(os.path.join(P, "audit4b_t.txt"), encoding="utf-8") as fh:
        a4b_spoof = fh.read().replace(stamp, stamp_spoof)
    with open(os.path.join(P, "audit4b_t.txt"), "w", encoding="utf-8") as fh:
        fh.write(a4b_spoof)
    r_c1 = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A16 (C1) spoofed '// dk partition' comment cannot relax -120 dB null limit", r_c1.returncode, r_c1.stdout)
    reset()

    # Attack 17 (H3): Single-level audit4b evidence (< 3 operating levels) must FAIL --release
    with open(os.path.join(P, "audit4b_t.txt"), "w", encoding="utf-8") as fh:
        fh.write(
            f"# netlist netlist/T.net sha256 {nsha}\n{stamp}\n=== 4B vs 4A ORACLE (0 dBu)\nNull (B-A re A rms)            -90.0 dB  PASS (ngưỡng -60)\nGain tuyệt đối B/A             +0.000 dB  PASS\nH2   -90.0 /   -90.0 dBc  (bỏ qua < -60.0)  BỎ QUA\nH3   -90.0 /   -90.0 dBc  (bỏ qua < -67.0)  BỎ QUA\nNull (B-A re A rms)            -90.0 dB  PASS (ngưỡng -60)\n=> PASS\n"
        )
    r_h3 = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A17 (H3) single-level audit4b (< 3 levels) FAILs --release", r_h3.returncode, r_h3.stdout, reason=r"minimum 3 operating levels")
    reset()


    # 0.16.22 Attack 19: the independent ngspice cross-check line is REQUIRED (deleting it used to pass)
    v_p = os.path.join(P, "verify_cpp_t.txt")
    with open(v_p, encoding="utf-8") as fh:
        v_txt = fh.read()
    with open(v_p, "w", encoding="utf-8") as fh:
        fh.write("\n".join(l for l in v_txt.splitlines() if not l.lower().startswith("oracle ngspice")) + "\n")
    r19 = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A19 verify_cpp without `oracle ngspice:` line FAILs --release", r19.returncode, r19.stdout, reason=r"missing `oracle ngspice:` line")
    reset()

    # 0.16.22 Attack 20: every 4B level block keeps its Null, abs Gain and >= 2 harmonic rows (deleting the H rows used to pass)
    a_p = os.path.join(P, "audit4b_t.txt")
    with open(a_p, encoding="utf-8") as fh:
        a_txt = fh.read()
    with open(a_p, "w", encoding="utf-8") as fh:
        fh.write("\n".join(l for l in a_txt.splitlines() if not re.match(r"H\d+\s", l)) + "\n")
    r20 = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A20 audit4b without harmonic rows FAILs --release", r20.returncode, r20.stdout)
    if "incomplete" not in r20.stdout:
        fails.append(f"A20: FAIL expected the 'level block ... incomplete' message\n{r20.stdout[-400:]}")
    reset()

    # 0.16.22 Attack 21 (R4 Debt #6): uncited on-disk audit_diff* with MODEL GAP must FAIL --release until recorded in DECISIONS.md
    ev_dir = os.path.join(P, "evidence")
    os.makedirs(ev_dir, exist_ok=True)
    ad_un = os.path.join(ev_dir, "audit_diff_unlisted.txt")
    with open(ad_un, "w", encoding="utf-8") as fh:
        fh.write("LAYER 1A\nLAYER 1C\ndGain\n=> MODEL GAP audit-diff: solver PASS; full cards differ at H2 5.0 dB\n")
    r21 = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    chk_rc1("A21 uncited on-disk audit_diff MODEL GAP FAILs --release", r21.returncode, r21.stdout, reason=r"MODEL GAP on disk")
    if "MODEL GAP" not in r21.stdout:
        fails.append(f"A21: FAIL expected MODEL GAP message\n{r21.stdout[-400:]}")
    dec_p21 = os.path.join(P, "DECISIONS.md")
    with open(dec_p21, encoding="utf-8") as fh:
        dec_orig21 = fh.read()
    with open(dec_p21, "w", encoding="utf-8") as fh:
        fh.write(dec_orig21 + "\n- MODEL GAP: H2 5.0 dB (recorded)\n")
    r21_ok = run_gmk(P, "check", "--root", ".", "--release", "--allow-accept")
    if r21_ok.returncode != 0:
        fails.append(f"A21 control: FAIL expected rc=0 once MODEL GAP recorded, got rc={r21_ok.returncode}\n{r21_ok.stdout[-400:]}")
    with open(dec_p21, "w", encoding="utf-8") as fh:
        fh.write(dec_orig21)
    os.unlink(ad_un)
    reset()

    # Attack 18 (H4): gmk.py anchor with no args must print usage docstring (not 'missing or invalid arguments')
    r_h4 = run_gmk(P, "anchor")
    if "Layer 5 External Reality Anchor" not in (r_h4.stdout + r_h4.stderr):
        fails.append(f"A18 (H4) gmk.py anchor missing docstring:\n{r_h4.stdout}\n{r_h4.stderr}")

    # PR-B Attack 22: lock rejects missing/empty/flag-like option values without Traceback
    for lbl, l_args in (
        ("A22a lock --name missing", ("lock", "netlist/T.net", "--name")),
        ("A22b lock --root flag-like", ("lock", "netlist/T.net", "--root", "--name", "R2")),
        ("A22c lock --decisions empty", ("lock", "netlist/T.net", "--decisions", "")),
        ("A22d lock --note missing", ("lock", "netlist/T.net", "--note")),
    ):
        rl = run_gmk(P, *l_args)
        chk_fail(lbl, rl.returncode, rl.stdout + rl.stderr)
        if "Traceback" in rl.stderr:
            fails.append(f"{lbl}: unexpected Traceback\n{rl.stderr[-300:]}")

    # PR-B Attack 23: lock checks netlist existence before reading ledger
    p_no_dec = os.path.join(td, "no_dec")
    os.makedirs(p_no_dec, exist_ok=True)
    r23 = run_gmk(p_no_dec, "lock", "netlist/missing.net", "--name", "R1")
    chk_fail("A23 lock missing netlist before ledger", r23.returncode, r23.stdout + r23.stderr, reason=r"netlist not found")

    # PR-B Attack 24: sources rejects missing values for --plan, --quote, --page, --note without Traceback
    for lbl, s_args in (
        ("A24a sources grep --plan missing", ("sources", "grep", "--plan")),
        ("A24b sources fetch --quote missing", ("sources", "fetch", "web", "https://example.com", "--quote")),
        ("A24c sources add --page missing", ("sources", "add", "s1", "https://example.com", "--page")),
        ("A24d sources log --note missing", ("sources", "log", "project", "q", "--note")),
    ):
        rs = run_gmk(P, *s_args)
        chk_fail(lbl, rs.returncode, rs.stdout + rs.stderr)
        if "Traceback" in rs.stderr:
            fails.append(f"{lbl}: unexpected Traceback\n{rs.stderr[-300:]}")

    # PR-B Attack 25: bundle_runtime --check --root rejects missing/flag-like arg and stale vendored copy
    br_script = os.path.join(KIT, "tools", "bundle_runtime.py")
    for lbl, b_args in (
        ("A25a bundle_runtime --root missing", ("--check", "--root")),
        ("A25b bundle_runtime --root flag-like", ("--check", "--root", "--sync")),
    ):
        rb = subprocess.run([sys.executable, "-I", br_script, *b_args], capture_output=True, text=True, timeout=30)
        chk_fail(lbl, rb.returncode, rb.stdout + rb.stderr, reason=r"--root")
    stale_root = os.path.join(td, "stale_vendor")
    stale_hdr = os.path.join(stale_root, "mp573_gate", "dsp", "source", "gmk_dk_runtime.h")
    os.makedirs(os.path.dirname(stale_hdr), exist_ok=True)
    with open(stale_hdr, "w", encoding="utf-8") as fh:
        fh.write("// tampered stale header\n")
    rb_st = subprocess.run([sys.executable, "-I", br_script, "--check", "--root", stale_root], capture_output=True, text=True, timeout=30)
    chk_fail("A25c bundle_runtime stale vendored copy", rb_st.returncode, rb_st.stdout + rb_st.stderr, reason=r"stale")

    # PR-B Attack 26: gap_unwritten uses Decimal ROUND_HALF_UP (1.25 -> 1.3 matches; 1.1 does not)
    from gmk.gate.commands import gap_unwritten
    if gap_unwritten("=> MODEL GAP: H2 1.25 dB\n", "- MODEL GAP: H2 1.3 dB\n") != []:
        fails.append("A26a gap_unwritten Decimal ROUND_HALF_UP: expected [] for 1.25 vs 1.3")
    if gap_unwritten("=> MODEL GAP: H2 1.25 dB\n", "- MODEL GAP: H2 1.1 dB\n") != ["1.25"]:
        fails.append("A26b gap_unwritten Decimal mismatch: expected ['1.25'] for 1.25 vs 1.1")

finally:
    shutil.rmtree(td, ignore_errors=True)

print("FAIL:\n" + "\n".join(fails) if fails else "PASS (55/55 adversarial & governance checks caught)")
sys.exit(1 if fails else 0)
