#!/usr/bin/env python3
"""0.16.32 group C: release-gate integrity (G1-G5). Every case below was a silent PASS before.
G1 fence trick (one ``` line + self-signed ACCEPT => failing evidence passes)   G2 --allow-accept must say so on the verdict line
G3 `check` without --release must say it is not a release verdict               G4 superseded/ must not hide `=> FAIL audit-diff`
G5 a plugin product (juce_add_plugin / .jucer / cited .vst3) needs a valid pluginval log that names the plugin it tested; deleting it must FAIL
G7 dirty input (missing arg, binary DECISIONS.md, bad bytes in the netlist) => one `FAIL <reason>` line, rc != 0, no traceback.
Usage: python3 -I kit/tests/test_gate_integrity.py <path/to/gmk.py>"""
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


def reset(b=None):
    shutil.rmtree(P); shutil.copytree(b or BAK, P)


def rd(p):
    with open(os.path.join(P, p), encoding="utf-8") as f: return f.read()
def wr(p, t):
    os.makedirs(os.path.dirname(os.path.join(P, p)) or P, exist_ok=True)
    with open(os.path.join(P, p), "w", encoding="utf-8") as f: f.write(t)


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
        with open(os.path.join(P, "sources", "ev", f"{c_}.txt"), "wb") as f: f.write(ev_)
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
    assert r.returncode == 0 and last(r) == "=> PASS", "clean fixture must PASS: " + r.stdout[-400:]
    shutil.copytree(P, BAK)

    def sha8(p): return gm.sha(os.path.join(P, p), 8)

    # ---- G3: no --release => the verdict line says so; --release does not carry the note
    NOTE = "KHÔNG phải phán quyết phát hành"
    r = run("check", "--root", "."); must("G3a check without --release: verdict line carries the not-a-release note", NOTE in last(r) and last(r).startswith("=> PASS"), r)
    r = run(*REL); must("G3b check --release: no such note", NOTE not in last(r) and last(r) == "=> PASS", r)
    r = run("check", "--root", ".", "--json"); must("G3c --json without --release: note present in lines/verdict", NOTE in r.stdout, r)
    wr("audit4b_t.txt", "hello\n")
    r = run("check", "--root", "."); must("G3d same-evidence 'hello' without --release is still not release-grade: note present", NOTE in last(r), r)
    reset()

    # ---- G1: fence trick (X13)
    def self_accept(rel, fenced_trick):
        d = rd("DECISIONS.md"); acc = f"- ACCEPT {rel} sha256={sha8(rel)}: self-signed by agent for audit attack test"
        i = d.rfind("\n### Block 1")
        if fenced_trick:
            d = d[:i] + "\n```" + d[i:] + acc + "\n```\n"        # one stray ``` before the last heading, closed after the ACCEPT
        else:
            d = d + acc + "\n"
        wr("DECISIONS.md", d)
    with open(os.path.join(P, "audit4b_t.txt"), "a", encoding="utf-8") as f: f.write("=> FAIL broken\n")
    self_accept("audit4b_t.txt", True)
    r = run(*REL, "--allow-accept")
    must_fail("G1a X13 fence trick: failing evidence + fenced self-signed ACCEPT", r, r"failing verdict")
    r = run(*REL)
    must_fail("G1b X13 fence trick without --allow-accept", r, r"failing verdict")
    reset()
    with open(os.path.join(P, "audit4b_t.txt"), "a", encoding="utf-8") as f: f.write("=> FAIL broken\n")
    d = rd("DECISIONS.md"); i = d.rfind("\n### Block 1")
    wr("DECISIONS.md", d[:i] + "\n```" + d[i:] + f"- ACCEPT audit4b_t.txt sha256={sha8('audit4b_t.txt')}: self-signed by agent, never closed fence\n")
    r = run(*REL, "--allow-accept"); must_fail("G1c unterminated ``` swallows the ACCEPT (fail closed)", r, r"failing verdict")
    reset()
    # valid fences still work: an example ACCEPT inside a closed fence is ignored, a real one outside counts
    with open(os.path.join(P, "audit4b_t.txt"), "a", encoding="utf-8") as f: f.write("=> SỬA\n")
    d = rd("DECISIONS.md")
    wr("DECISIONS.md", d + "```\n- ACCEPT audit4b_t.txt sha256=00000000: example only inside a code fence\n```\n"
       + f"- ACCEPT audit4b_t.txt sha256={sha8('audit4b_t.txt')}: H4 0.1 dB above floor, inaudible per user\n")
    r = run(*REL, "--allow-accept")
    must("G1d valid fence + one real ACCEPT: rc 0 and exactly 1 ACCEPT counted", r.returncode == 0 and len([l for l in r.stdout.splitlines() if l.startswith("ACCEPT")]) == 1, r)
    reset()
    # one implementation: release_verdict_bad and _has_valid_accept agree on every shape of the decisions text
    from gmk.gate import release_verdict_bad
    from gmk.gate.approvals import _has_valid_accept
    bad_p = os.path.join(td, "audit4b_x.txt")
    with open(bad_p, "w", encoding="utf-8") as f: f.write("=> SỬA\n")
    bs = gm.sha(bad_p, 8)
    acc = f"- ACCEPT audit4b_x.txt sha256={bs}: reason that is long enough to count"
    shapes = {"plain": f"## Block\n### B1\n{acc}\n", "closed fence": f"## Block\n### B1\n```\n{acc}\n```\n", "stray before heading": f"## Block\n```\n### B1\n{acc}\n```\n",
              "unterminated": f"## Block\n### B1\n```\n{acc}\n", "fence before heading, open": f"## Block\n```\n### B1\n{acc}\n", "no accept": "## Block\n### B1\nnothing\n"}
    for k, v in shapes.items():
        a_, b_ = release_verdict_bad(bad_p, v) == [], _has_valid_accept(bad_p, v)
        must(f"G1e one parser: release_verdict_bad ({a_}) == _has_valid_accept ({b_}) for '{k}'", a_ == b_)
    must("G1f plain ACCEPT is valid", release_verdict_bad(bad_p, shapes["plain"]) == [])
    for k in ("closed fence", "stray before heading", "unterminated", "fence before heading, open", "no accept"):
        must(f"G1g '{k}' is NOT a valid ACCEPT", release_verdict_bad(bad_p, shapes[k]) != [])

    # ---- G2: --allow-accept with an unapproved ACCEPT says so on the verdict line (rc stays 0: CI waits for the human)
    with open(os.path.join(P, "audit4b_t.txt"), "a", encoding="utf-8") as f: f.write("=> SỬA\n")
    wr("DECISIONS.md", rd("DECISIONS.md") + f"- ACCEPT audit4b_t.txt sha256={sha8('audit4b_t.txt')}: H4 0.1 dB above floor, inaudible per user\n")
    BAK2 = BAK + "2"; shutil.copytree(P, BAK2)
    r = run(*REL, "--allow-accept")
    must("G2a --allow-accept + 1 unapproved ACCEPT: rc 0, verdict line says 'PASS KÈM 1 ACCEPT CHƯA DUYỆT', not a bare PASS",
         r.returncode == 0 and re.match(r"^=> PASS KÈM 1 ACCEPT CHƯA DUYỆT\b", last(r)) and last(r) != "=> PASS", r)
    r = run(*REL); must("G2b without --allow-accept: rc 2 ACCEPT_PENDING (unchanged)", r.returncode == 2 and "ACCEPT_PENDING" in last(r), r)
    r = run(*REL, "--allow-accept", "--json")
    must("G2c --json: status names the unapproved ACCEPT (not a bare PASS)", r.returncode == 0 and '"status": "PASS_WITH_UNAPPROVED_ACCEPT"' in r.stdout.replace('":"', '": "'), r)
    ap = os.path.join(td, "APPROVALS.tsv")
    with open(ap, "w", encoding="utf-8") as f: f.write(f"file\tsha256\tapprover\tdate\tnote\naudit4b_t.txt\t{gm.sha(os.path.join(P, 'audit4b_t.txt'), 64)}\thuman\t2026-12-21\tok\n")
    r = run(*REL, "--approvals", ap)
    must("G2d externally approved ACCEPT: rc 0, verdict `=> PASS (1 ACCEPT đã duyệt)`", r.returncode == 0 and last(r) == "=> PASS (1 ACCEPT đã duyệt)", r)
    r = run(*REL, "--allow-accept", "--approvals", ap); must("G2e approved + --allow-accept: still reports approved, not KÈM", r.returncode == 0 and "KÈM" not in last(r), r)
    shutil.copyfile(ap, os.path.join(P, "APPROVALS_in.tsv"))
    r = run(*REL, "--allow-accept", "--approvals", os.path.join(P, "APPROVALS_in.tsv"))
    must_fail("G2f --approvals file inside the Project tree is refused", r, r"inside the Project tree")
    reset()

    # ---- G4: superseded/ must not hide `=> FAIL audit-diff` (X20)
    wr("tests/superseded/audit_diff_hidden.txt", "LAYER 1A\nLAYER 1C\ndGain\n=> FAIL audit-diff (dk and ngspice disagree)\n")
    r = run(*REL); must_fail("G4a X20 FAIL audit-diff inside superseded/", r, r"FAIL audit-diff")
    reset()
    wr("tests/superseded/audit_diff_hidden.txt", "LAYER 1A\nLAYER 1C\ndGain\n=> MODEL GAP audit-diff: solver PASS; full cards differ at H2 5.0 dB\n")
    r = run(*REL); must_fail("G4b MODEL GAP inside superseded/ and not in DECISIONS", r, r"MODEL GAP")
    reset()
    wr("tests/superseded/old_run.txt", "=> FAIL old evidence of a replaced run\n")
    r = run(*REL); must("G4c control: other old evidence in superseded/ stays exempt", r.returncode == 0, r)
    reset()
    wr("tests/superseded/audit4b_fail.txt", f"# cmd: gmk.py audit-4b --f 5000\nnetlist netlist/T.net sha256 {nsha}\nproduct: T, 5000 Hz @ -10 dBu, Oracle\n=> SỬA\n")
    r = run(*REL); must_fail("G4d B5a failing audit4b inside superseded/", r, r"audit4b_fail\.txt.*superseded")
    reset()
    wr("tests/superseded/os_pick_fail.txt", f"netlist netlist/T.net sha256 {nsha}\nproduct: --set SW1=A | --linearize - (Oracle: full circuit)\n=> os-pick: FAIL alias -30 dB\n")
    r = run(*REL); must_fail("G4e B5b failing os-pick inside superseded/", r, r"os_pick_fail\.txt.*put away")
    reset()

    # ---- G5: plugin product needs a valid pluginval log (X16)
    wr("CMakeLists.txt", "juce_add_plugin(T FORMATS VST3)\n")
    r = run(*REL); must_fail("G5a plugin product (juce_add_plugin) without any pluginval log", r, r"pluginval")
    NAMED = "# vst3 T.vst3 sha256 " + "0" * 16 + "\nStarted validating: /somewhere/T.vst3\n"      # built and tested elsewhere: no T.vst3 on disk to compare with
    wr("evidence/pluginval_t.txt", f"{stamp}\n{NAMED}Strictness level: 10\nSUCCESS\n")
    r = run(*REL); must("G5b plugin product with a valid log: PASS", r.returncode == 0, r)
    wr("evidence/pluginval_t.txt", "Strictness level: 10\nFAILED: crash\n")
    r = run(*REL); must_fail("G5c X16b log replaced by a failing one", r, r"pluginval")
    wr("evidence/pluginval_t.txt", f"{NAMED}Strictness level: 10\nSUCCESS\n"); wr("evidence/pluginval_old.txt", f"{NAMED}Strictness level: 5\nSUCCESS\n")
    r = run(*REL); must_fail("G5d one valid log does not hide a bad one on disk", r, r"pluginval_old")
    os.remove(os.path.join(P, "CMakeLists.txt"))
    r = run(*REL); must("G5e not a plugin product (no CMake/jucer/vst3): pluginval stays optional", r.returncode == 0, r)
    reset()
    wr("T.jucer", "<JUCERPROJECT/>\n")
    r = run(*REL); must_fail("G5f Project.jucer counts as a plugin product", r, r"pluginval")
    # which plugin the log is about: name and sha256, written by `gmk.py dsp-stamp --vst3` (Y9: a typed log for an empty Fake.vst3 passed check and freeze)
    LOG = "Started validating: /somewhere/T.vst3\nStrictness level: 10\nSUCCESS\n"; SO = "build/T.vst3/Contents/x86_64-linux/T.so"
    def stamped(path):
        r_ = run("dsp-stamp", "--vst3", path); return r_, r_.stdout + LOG
    wr("evidence/pluginval_t.txt", f"{stamp}\n{LOG}"); r = run(*REL); must_fail("G5g log that does not say which plugin", r, r"pluginval_t\.txt.*dsp-stamp --vst3")
    wr(SO, "\x7fELF this build"); r_, good = stamped("build/T.vst3")
    must("G5h dsp-stamp --vst3 prints the source stamp and the plugin line", r_.returncode == 0 and re.fullmatch(r"# dsp sha256 .*\n# vst3 T\.vst3 sha256 [0-9a-f]{16}\n", r_.stdout), r_)
    wr("evidence/pluginval_t.txt", good); r = run(*REL); must("G5i log of the plugin on disk: PASS", r.returncode == 0, r)
    wr(SO, "\x7fELF next build"); r = run(*REL); must_fail("G5j plugin built again after the log", r, r"STALE .*pluginval_t\.txt.*build/T\.vst3")
    os.rename(os.path.join(P, "build/T.vst3"), os.path.join(P, "build/New.vst3")); r = run(*REL); must_fail("G5k only a plugin of another name on disk", r, r"New\.vst3")
    shutil.rmtree(os.path.join(P, "build")); wr("evidence/pluginval_t.txt", good.replace("/somewhere/T.vst3", "/somewhere/Other.vst3")); r = run(*REL); must_fail("G5l pluginval ran on another plugin than the line names", r, r"Other\.vst3")
    reset()
    for tag, make in (("an empty file", lambda: wr("Fake.vst3", "")), ("a folder without a binary", lambda: wr("Fake.vst3/Contents/moduleinfo.json", "{}"))):
        make(); wr("DECISIONS.md", rd("DECISIONS.md") + "- Fake.vst3 evidence/pluginval_t.txt\n"); typed = f"{stamp}\nStrictness level: 10\nSUCCESS\n"
        wr("evidence/pluginval_t.txt", typed); r = run(*REL); must_fail(f"G5m Y9 typed log, {tag}", r, r"pluginval_t\.txt")
        r_, _ = stamped("Fake.vst3"); must(f"G5n dsp-stamp --vst3 refuses {tag}", r_.returncode == 2 and r_.stdout == "" and r_.stderr.startswith("FAIL") and len(r_.stderr.splitlines()) == 1, r_)
        sys.path.insert(0, os.path.dirname(GMK)); from gmk.gate.validators import vst3_sha
        wr("evidence/pluginval_t.txt", f"# vst3 Fake.vst3 sha256 {vst3_sha(os.path.join(P, 'Fake.vst3'))}\n{typed}"); r = run(*REL); must_fail(f"G5o Y9 typed log with the right sha of {tag}", r, r"no plugin binary")
        reset()
    r_ = run("dsp-stamp", "--vst3", "none.vst3"); must("G5p dsp-stamp --vst3 on a missing file", r_.returncode == 2 and "none.vst3" in r_.stderr and "Traceback" not in r_.stderr, r_)
    reset()

    def wb(p, b, m="wb"):
        with open(os.path.join(P, p), m) as f: f.write(b)
    # ---- G7: dirty input => one FAIL line, rc != 0, no traceback
    for name, args, setup in (
        ("G7a `--approvals` without argument", (*REL, "--approvals"), None),
        ("G7b `--root` without argument", ("check", "--release", "--root"), None),
        ("G7c binary DECISIONS.md", REL, lambda: wb("DECISIONS.md", b"\xff\xfe\x00\x80binary\xff")),
        ("G7d netlist with byte 0xff", REL, lambda: wb("netlist/T.net", b"\xff\n", "ab")),
    ):
        if setup: setup()
        r = run(*args)
        o = r.stdout + r.stderr
        must(f"{name}: rc != 0, a `FAIL ` line, no Traceback", r.returncode != 0 and "Traceback" not in o and re.search(r"^.*FAIL ", o, re.M), r)
        reset()
finally:
    shutil.rmtree(td, ignore_errors=True)

print("FAIL:\n" + "\n".join(fails) if fails else "PASS (gate integrity G1-G5, G7)")
sys.exit(1 if fails else 0)
