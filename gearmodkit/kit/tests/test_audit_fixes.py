#!/usr/bin/env python3
"""0.16.2 audit fixes: each attack below PASSED `check --release` in the 2026-12-12 audit and MUST now FAIL (rc != 0).
Runs on a copy of the synthetic handwritten_ref fixture (and mp573_gate when the full repo is present).
Usage: python3 -I kit/tests/test_audit_fixes.py <path/to/gmk.py>"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

GMK = os.path.abspath(sys.argv[1])
KIT = os.path.dirname(os.path.dirname(GMK))
REPO = os.path.dirname(KIT)
TS = os.path.join(REPO, "fixtures", "handwritten_ref")
MP = os.path.join(os.path.dirname(REPO), "mp573_gate")
EVIDENCE = "tests/audit4b_ref.txt"
fails, ran, skipped = [], 0, []


def sha64(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def setup(td, src, name):
    base = os.path.join(td, name)
    os.makedirs(base)
    shutil.copytree(KIT, os.path.join(base, "kit"), ignore=shutil.ignore_patterns("__pycache__"))
    fx = os.path.join(REPO, "fixtures")
    if os.path.isdir(fx):
        shutil.copytree(fx, os.path.join(base, "fixtures"))
    shutil.copytree(src, os.path.join(base, "bak"), ignore=shutil.ignore_patterns("__pycache__"))
    return base


def fresh(base):
    p = os.path.join(base, "P")
    shutil.rmtree(p, ignore_errors=True)
    shutil.copytree(os.path.join(base, "bak"), p)
    return p


def check(base, p, *extra):
    r = subprocess.run([sys.executable, "-I", os.path.join(base, "kit", "tools", "gmk.py"), "check", "--root", p, "--release", *extra],
                       cwd=p, capture_output=True, text=True, timeout=600)
    return r.returncode, r.stdout + r.stderr


def must_fail(name, base, p, *extra, reason=None):
    """reason= (regex that must be in the output): a FAIL for another cause does not count (0.16.32, G6)."""
    global ran
    ran += 1
    rc, out = check(base, p, *extra)
    if rc == 0:
        fails.append(f"{name}: expected rc!=0, got PASS\n{out[-260:]}")
    elif reason and not re.search(reason, out):
        fails.append(f"{name}: failed (rc={rc}) but not for /{reason}/\n{out[-260:]}")


def edit(p, rel, fn):
    fp = os.path.join(p, rel)
    with open(fp, encoding="utf8") as f:
        t = f.read()
    t2 = fn(t)
    assert t2 != t, f"edit of {rel} changed nothing"
    with open(fp, "w", encoding="utf8") as f:
        f.write(t2)


td = tempfile.mkdtemp(prefix="gmk_fix_")
try:
    b = setup(td, TS, "ts")
    ev_sha8 = sha64(os.path.join(b, "bak", EVIDENCE))[:8]
    # 0.16.9: the reference gear no longer carries an ACCEPT line; this test adds its own to the copy it attacks.
    with open(os.path.join(b, "bak", "DECISIONS.md"), "a", encoding="utf8") as f:
        f.write(f"\n- ACCEPT {EVIDENCE} sha256={ev_sha8}: test-only entry, never signed\n")
    P = fresh(b)
    ev = os.path.join(P, EVIDENCE)
    # positive control: baseline passes with --allow-accept; without it rc=2 (ACCEPT pending)
    ran += 1
    rc, out = check(b, P, "--allow-accept")
    if rc != 0:
        fails.append(f"baseline --allow-accept expected rc=0, got {rc}\n{out[-300:]}")
    rc, out = check(b, P)
    if rc != 2:
        fails.append(f"baseline without --allow-accept expected rc=2 (ACCEPT_PENDING), got {rc}")

    # F1 lowercase `accept` was not counted as pending
    P = fresh(b)
    edit(P, "DECISIONS.md", lambda t: re.sub(r"^(- )?ACCEPT ", r"\1accept ", t, flags=re.M))
    must_fail("F1 lowercase accept", b, P)

    # F2 agent-written implicit APPROVALS.tsv, with the ACCEPT sha re-hashed after the evidence was broken
    P = fresh(b)
    with open(os.path.join(P, EVIDENCE), "a", encoding="utf8") as f:
        f.write("=> FAIL broken\n")
    new = sha64(os.path.join(P, EVIDENCE))
    with open(os.path.join(P, "APPROVALS.tsv"), "w") as f:
        f.write(f"{EVIDENCE}\t{new}\n")
    edit(P, "DECISIONS.md", lambda t: t.replace(f"sha256={ev_sha8}", f"sha256={new[:8]}"))
    must_fail("F2 implicit APPROVALS.tsv in Project", b, P, reason=r"ACCEPT_PENDING")
    # F2b same file passed explicitly but it lives inside the Project
    must_fail("F2b --approvals inside Project", b, P, "--approvals", os.path.join(P, "APPROVALS.tsv"), reason=r"inside the Project tree")
    # F2c positive: a matching file OUTSIDE the Project is honoured (rc 0) for the unmodified evidence
    P = fresh(b)
    outside = os.path.join(b, "APPROVALS.tsv")
    with open(outside, "w") as f:
        f.write(f"{EVIDENCE}\t{sha64(os.path.join(P, EVIDENCE))}\n")
    ran += 1
    rc, out = check(b, P, "--approvals", outside)
    if rc != 0 or "APPROVED via APPROVALS.tsv" not in out:
        fails.append(f"F2c approvals outside the Project: expected rc=0 + APPROVED, got rc={rc}\n{out[-200:]}")

    # F3 last block heading says FAIL
    P = fresh(b)
    edit(P, "DECISIONS.md", lambda t: " — FAIL (netlist".join(t.rsplit(" — PASS (netlist", 1)))   # the LAST block heading, whatever its name
    must_fail("F3 block status FAIL", b, P, "--allow-accept", reason=r"last block status is not PASS")

    # F4 stage S0 section removed
    P = fresh(b)
    edit(P, "DECISIONS.md", lambda t: re.sub(r"^## Đích và cách đo.*$", "## Đích", t, flags=re.M))
    must_fail("F4 no `## Đích và cách đo`", b, P, "--allow-accept")

    # F5 verdict lines the old regex missed
    for i, bad in enumerate(("rc=-11", "FAILED: segfault in renderer", "Mutation score: 3 / 5", "Segmentation fault (core dumped)")):
        P = fresh(b)
        with open(os.path.join(P, "tests", "cpu_ref.txt"), "a", encoding="utf8") as f:
            f.write(bad + "\n")
        must_fail(f"F5.{i} verdict line {bad!r}", b, P, "--allow-accept")

    # F14 (audit H5, X12c): a file cited in the last block whose verdict line fails is no PASS, whatever its name; a negative control must fail, ACCEPT works as elsewhere
    def cite(p, rel, body, accept=False):
        fp = os.path.join(p, rel); os.makedirs(os.path.dirname(fp), exist_ok=True)
        with open(fp, "w", encoding="utf8", newline="\n") as f:
            f.write(body)
        with open(os.path.join(p, "DECISIONS.md"), "a", encoding="utf8") as f:
            f.write(f"- `{rel}`\n" + (f"- ACCEPT {rel} sha256={sha64(fp)[:8]}: read and judged by the engineer\n" if accept else ""))

    def must_pass(name, p):
        global ran
        ran += 1
        rc, out = check(b, p, "--allow-accept")
        if rc != 0:
            fails.append(f"{name}: expected rc=0, got {rc}\n" + "\n".join(l for l in out.splitlines() if "FAIL" in l)[-500:])

    for rel, body in (("tests/curve_1N4148.txt", "# curve-check 1N4148\n=> FAIL curve-check 1N4148 max err 87%\n"), ("evidence/notes.md", "=> NOT FROZEN (1)\n"), ("tests/fr_compare.log", "=> S\u1eecA\n"),
                      ("tests/mutation_ref.txt", "Mutation score: 19/20\n"), ("tests/mut.txt", "Mutation score: 3/20\n"), ("tests/mut5.txt", "Mutation score: 5/5\n")):
        P = fresh(b); cite(P, rel, body)
        must_fail(f"F14 cited {rel} {body.splitlines()[-1]!r}", b, P, "--allow-accept", reason=re.escape(os.path.basename(rel)) + r" holds .*ACCEPT")
        P = fresh(b); cite(P, rel, body, accept=True); must_pass(f"F14 the same, ACCEPTed {rel}", P)
    for rel, body in (("tests/negctrl_gain.txt", "=> S\u1eecA\n"), ("tests/mutation_ref.txt", "Mutation score: 20/20\n"), ("tests/curve_1N4148.txt", "=> PASS (max-err 5%)\n"),
                      ("tests/notes.md", "The line `=> FAIL` in an older log was a typing error.\n")):
        P = fresh(b); cite(P, rel, body); must_pass(f"F14 control {rel}", P)

    # F15 (audit H1, Y2, Y3b): three level blocks are three DIFFERENT levels, and one of them is loud enough for the harmonics to be compared
    A4 = ("tests/audit4b_ref.txt", "tests/audit4b_ref_p05.txt")
    def levels(*pick):                                   # (block, level) of the shipped evidence -> evidence with these blocks
        def fn(t):
            head, *blk = re.split(r"(?m)^(?==== 4B vs 4A ORACLE)", t)
            tail = re.search(r"(?m)^# took .*\Z", blk[-1], re.S); blk = [x.replace(tail.group(0), "") if tail else x for x in blk]
            return head + "".join(re.sub(r"@ \S+ dBu", f"@ {lv} dBu", blk[i]).replace(re.search(r"THD (\S+) dBu", blk[i]).group(0), f"THD {lv} dBu") for i, lv in pick) + (tail.group(0) if tail else "")
        return fn

    for name, pick, reason in (("Y2 one level three times", ((2, "6"),) * 3, r"1 different level"), ("the same level written three ways", ((2, "6"), (2, "6.0"), (2, "+6")), r"1 different level"),
                               ("Y3b every level under the ear floor", ((0, "-60"), (0, "-50"), (0, "-40")), r"no level with a harmonic above the ear floor.*--levels")):
        P = fresh(b)
        for f in A4: edit(P, f, levels(*pick))
        must_fail(f"F15 {name}", b, P, "--allow-accept", reason=reason)
    P = fresh(b); edit(P, A4[1], levels((0, "-20"))); must_pass("F15 control: the levels are counted over all files", P)

    def rehash_accept(p, rel=EVIDENCE):
        new8 = sha64(os.path.join(p, rel))[:8]
        edit(p, "DECISIONS.md", lambda t: re.sub(rf"(ACCEPT\s+{re.escape(rel)}\s+sha256=)[0-9a-f]{{8,64}}", rf"\g<1>{new8}", t))

    # F16 (audit H2, Y12b): a null judged on less than the audible band hides alias
    for name, fn in (("--band 1500 in the command", lambda t: t.replace(" --levels ", " --band 1500 --levels ", 1)), ("--band=15000", lambda t: t.replace(" --levels ", " --band=15000 --levels ", 1)),
                     ("the null line itself", lambda t: t.replace("band-limited to 20000 Hz", "band-limited to 1500 Hz"))):
        P = fresh(b); edit(P, A4[0], fn); must_fail(f"F16 {name}", b, P, "--allow-accept", reason=r"audit4b_ref.txt.*without --band")
    for band in ("20000", "0", "22000"):
        P = fresh(b); edit(P, A4[0], lambda t: t.replace(" --levels ", f" --band {band} --levels ", 1)); rehash_accept(P); must_pass(f"F16 control: --band {band}", P)

    # F17 (audit H3, Y4): a product that is right at one position of a pot only
    P = fresh(b); edit(P, "DECISIONS.md", lambda t: t.replace("`tests/audit4b_ref_p05.txt`", "a second file")); must_fail("F17 P1 at one position", b, P, "--allow-accept", reason=r"P1 only at 0\.6.*audit-4b .*P1=")
    P = fresh(b); edit(P, A4[1], lambda t: t.replace("0.500000", "0.601000")); must_fail("F17 two positions 0.001 apart", b, P, "--allow-accept", reason=r"P1 only at 0\.6")
    P = fresh(b)
    for f in A4: edit(P, f, lambda t: re.sub(r"(?m)^pots: .*", "pots: NOT CHECKED (no tests/pots_probe.cpp)", t))
    rehash_accept(P)
    os.remove(os.path.join(P, "tests", "pots_probe.cpp")); must_pass("F17 control: no pot probe, positions read from --set", P)
    edit(P, A4[1], lambda t: t.replace("P1=0.5", "P1=0.6")); must_fail("F17 no pot probe, one position", b, P, "--allow-accept", reason=r"P1 only at 0\.6")

    # F6 CPU: `% CPU` field was never read; Gate cpu_max_pct was not capped
    P = fresh(b)
    edit(P, "tests/cpu_ref.txt", lambda t: re.sub(r"[0-9.]+% CPU", "99.0% CPU", t, count=1))
    must_fail("F6a 99% CPU", b, P, "--allow-accept", reason=r"99.0% CPU invalid or exceeds")
    P = fresh(b)
    edit(P, "DECISIONS.md", lambda t: t.replace("- sources: sources/manifest.tsv", "- sources: sources/manifest.tsv\n- cpu_max_pct: 1e9", 1))
    edit(P, "tests/cpu_ref.txt", lambda t: re.sub(r"[0-9.]+ ns/stereo_spl", "99999999 ns/stereo_spl", t, count=1))
    must_fail("F6b cpu_max_pct 1e9 + 99999999 ns/spl", b, P, "--allow-accept")

    # F7 kit file not in MANIFEST (e.g. a shadowing glob.py)
    P = fresh(b)
    with open(os.path.join(b, "kit", "tools", "glob.py"), "w") as f:
        f.write("# shadow\n")
    must_fail("F7 unlisted kit/tools/glob.py", b, P, "--allow-accept")   # rc only: the shadow glob.py crashes dsp_stamp with a traceback before the `kit ... unlisted` line prints (finding, see report)
    os.remove(os.path.join(b, "kit", "tools", "glob.py"))

    # F8 DSP file in a sub-folder of dsp_src changes (stamp must cover it)
    P = fresh(b)
    os.makedirs(os.path.join(P, "source", "sub"))
    with open(os.path.join(P, "source", "sub", "Core.h"), "w") as f:
        f.write("// new\n")
    must_fail("F8 new file in source/sub/", b, P, "--allow-accept")

    # F9 netlist line without a value: first pin was swallowed as the value
    P = fresh(b)
    NL = os.path.join(P, "netlist", "REF.net")
    with open(NL, encoding="utf8") as f:
        t = f.read()
    t2 = re.sub(r"^(R5\s+R\s+)\S+(\s+1=)", r"\1\2".replace(r"\2", " 1="), t, count=1, flags=re.M)
    if t2 != t:
        with open(NL, "w", encoding="utf8") as f:
            f.write(t2)
        ran += 1
        r = subprocess.run([sys.executable, "-I", os.path.join(KIT, "tools", "audit_netlist.py"), NL], capture_output=True, text=True, timeout=120)
        if r.returncode == 0:
            fails.append("F9 netlist line with no value: audit_netlist expected FAIL, got rc=0\n" + (r.stdout + r.stderr)[-200:])
    else:
        fails.append("F9: setup did not change the netlist")

    # F10 generated header (mp573_gate, full repo only): edit one coefficient + fix evidence stamps by hand
    if os.path.isdir(MP):
        b2 = setup(td, MP, "mp")
        P = fresh(b2)
        ran += 1
        rc, out = check(b2, P, "--allow-accept")
        if rc != 0:
            fails.append(f"mp573 baseline expected rc=0, got {rc}\n{out[-300:]}")
        hp = os.path.join(P, "dsp", "source", "mp573_dk.h")
        with open(hp, "rb") as f:
            old8 = hashlib.sha256(f.read()).hexdigest()[:8]
        with open(hp, encoding="utf8") as f:
            t = f.read()
        m = re.search(r"\{(\d+),(\d+),(\d+\.\d+)\}", t.split("namespace mp573", 1)[1])
        t2 = t.replace(m.group(0), "{%s,%s,%s}" % (m.group(1), m.group(2), "7777.0"), 1)
        with open(hp, "w", encoding="utf8") as f:
            f.write(t2)
        with open(hp, "rb") as f:
            new8 = hashlib.sha256(f.read()).hexdigest()[:8]
        for dp, _, fns in os.walk(os.path.join(P, "reports")):
            for fn in fns:
                fp = os.path.join(dp, fn)
                try:
                    with open(fp, encoding="utf8") as f:
                        s = f.read()
                except (UnicodeDecodeError, OSError):
                    continue
                if f"mp573_dk.h={old8}" in s:
                    with open(fp, "w", encoding="utf8") as f:
                        f.write(s.replace(f"mp573_dk.h={old8}", f"mp573_dk.h={new8}"))
        must_fail("F10 edited dk-emit block + hand-fixed stamps", b2, P, "--allow-accept")
    else:
        skipped.append("F10 (mp573_gate absent: slim package)")
finally:
    shutil.rmtree(td, ignore_errors=True)

# F13 (0.16.4): a Gate without `targets:` is announced as UNANCHORED (not a FAIL: rc stays 0 with --allow-accept)
td4 = tempfile.mkdtemp()
try:
    b4 = setup(td4, TS, "u"); P4 = fresh(b4)
    # handwritten_ref declares `targets:` (Layer 5); this case needs a Gate WITHOUT it, so drop the line in the throw-away copy.
    _dp = os.path.join(P4, "DECISIONS.md")
    with open(_dp, encoding="utf-8") as f:
        _tx = f.read().splitlines(True)
    with open(_dp, "w", encoding="utf-8") as f:
        f.write("".join(l for l in _tx if not l.lstrip("- ").startswith("targets:")))
    ru = subprocess.run([sys.executable, "-I", os.path.join(b4, "kit", "tools", "gmk.py"), "check", "--root", P4, "--release", "--allow-accept"], capture_output=True, text=True)
    ran += 1
    if ru.returncode != 0 or "UNANCHORED" not in ru.stdout:
        fails.append(f"F13 handwritten_ref without targets: expected rc 0 + UNANCHORED, got rc {ru.returncode}")
finally:
    shutil.rmtree(td4, ignore_errors=True)

# F11 (0.16.3): ear --thd crashed (TypeError, traceback) when f0 of A and B sit on both sides of fs/2 / n (8 kHz audit-4b)
import math, struct, wave
td2 = tempfile.mkdtemp()
try:
    def _w(n, f):
        with wave.open(os.path.join(td2, n), "wb") as o:
            o.setnchannels(1); o.setsampwidth(3); o.setframerate(48000)
            o.writeframes(b"".join(struct.pack("<i", int(8388607 * (0.3 * math.sin(2 * math.pi * f * i / 48000) + 0.0003 * math.sin(6 * math.pi * f * i / 48000))))[:3] for i in range(48000)))
    _w("a.wav", 7999.7); _w("b.wav", 8000.0)
    r = subprocess.run([sys.executable, "-I", GMK, "ear", "--thd", os.path.join(td2, "a.wav"), os.path.join(td2, "b.wav")], capture_output=True, text=True)
    ran += 1
    if r.returncode not in (0, 1) or "Traceback" in r.stderr:
        fails.append("F11 ear --thd traceback at f0 ~ fs/6 boundary")
finally:
    shutil.rmtree(td2, ignore_errors=True)

# F12 (0.16.3): freeze re-run -- forged number / flipped verdict = DRIFT; evil `# cmd` is refused, never executed
sys.path.insert(0, os.path.join(KIT, "tools"))
from gmk.freeze import compare, _cmd_of, _run_gmk_cmd
_old = "H4   -71.9 /  -83.3 dBc  (bỏ qua < -72.0)  SỬA\nNull -36.1 dB  PASS (ngưỡng -60)\n"
_new = "# diag x 1\nH4   -71.9 /  -83.3 dBc  (bỏ qua < -72.0)  SỬA\nNull -36.1 dB  PASS (ngưỡng -60)\nextra line from a newer tool\n"
for _name, _o, _n, _want in (("same numbers + extra line", _old, _new, 0), ("forged -71.9 -> -75.9", _old.replace("-71.9", "-75.9"), _new, 1),
                              ("verdict flipped", _old.replace("SỬA", "BỎ QUA"), _new, 1), ("line missing in re-run", _old, "Null -36.1 dB  PASS (ngưỡng -60)\n", 1)):
    ran += 1
    if bool(compare(_o, _n)[0]) != bool(_want):
        fails.append("F12 freeze compare: " + _name)
td3 = tempfile.mkdtemp()
try:
    ev = os.path.join(td3, "evil.txt"); mark = os.path.join(td3, "pwned")
    with open(ev, "w", encoding="utf8") as f:
        f.write(f"# cmd (x): python3 -I ../kit/tools/gmk.py ear a b; touch {mark}\nNull -1 dB\n")
    with open(os.path.join(td3, "evil2.txt"), "w", encoding="utf8") as f:
        f.write(f"# cmd (x): sh -c 'touch {mark}'\n")
    for e in ("evil.txt", "evil2.txt"):
        with open(os.path.join(td3, e), encoding="utf8") as f:
            _evil_txt = f.read()
        out, err = _run_gmk_cmd(_cmd_of(_evil_txt), td3, 60.0)
        ran += 1
        if out is not None or "refused" not in err or os.path.exists(mark):
            fails.append("F12 freeze ran or accepted an evil # cmd: " + e)
finally:
    shutil.rmtree(td3, ignore_errors=True)

# 1.6c: s1_check.py bom-diff prints `| ignored=N` on PASS line + documents CSV schema in -h/--help
td_bom = tempfile.mkdtemp()
try:
    s1_py = os.path.join(KIT, "tools", "extra", "s1_check.py")
    net_b = os.path.join(td_bom, "b.net")
    csv_b = os.path.join(td_bom, "b.csv")
    with open(net_b, "w", encoding="utf8") as f:
        f.write(".section MAIN 1\nR1 R 10k 1=IN 2=OUT\nR2 R 4k7 1=OUT 2=0V\n")
    with open(csv_b, "w", encoding="utf8") as f:
        f.write("board,refs,value,qty,status\nMAIN,R1,10k,1,fitted\nMAIN,R2,4k7,1,fitted\n")
    r0 = subprocess.run([sys.executable, "-I", s1_py, "bom-diff", net_b, csv_b], capture_output=True, text=True, encoding="utf8")
    ran += 1
    if r0.returncode != 0 or "| ignored=0" not in r0.stdout:
        fails.append(f"1.6c bom-diff ignored=0 missing on PASS line: rc={r0.returncode} out={r0.stdout!r}")
    r1 = subprocess.run([sys.executable, "-I", s1_py, "bom-diff", net_b, csv_b, "--ignore", "MAIN.R2"], capture_output=True, text=True, encoding="utf8")
    ran += 1
    if r1.returncode != 0 or "| ignored=1" not in r1.stdout:
        fails.append(f"1.6c bom-diff ignored=1 missing on PASS line: rc={r1.returncode} out={r1.stdout!r}")
    rh = subprocess.run([sys.executable, "-I", s1_py, "bom-diff", "-h"], capture_output=True, text=True, encoding="utf8")
    htxt = rh.stdout + rh.stderr
    ran += 1
    if not all(col in htxt for col in ("board", "refs", "value", "qty", "status")):
        fails.append(f"1.6c bom-diff -h missing CSV schema columns: {htxt!r}")
finally:
    shutil.rmtree(td_bom, ignore_errors=True)

if fails:
    print(f"FAIL ({len(fails)}/{ran})")
    for f in fails:
        print(" -", f)
    sys.exit(1)
print(f"PASS ({ran} audit-fix checks; every attack FAILs)" + (f"; SKIPPED: {'; '.join(skipped)}" if skipped else ""))
