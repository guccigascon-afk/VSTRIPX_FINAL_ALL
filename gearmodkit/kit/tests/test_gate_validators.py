"""Unit tests for gmk.gate.validators (pure stdlib unittest)."""

from pathlib import Path
import sys
import tempfile
import unittest

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk.core import seal, sha
from gmk.gate import validators as V


def _hph(blk="1.0e-6", rst="1.0e-7", nans=0, infs=0, sub=0, tv=0, heap=0, inc_heap=True, rc=0, verdict="=> PASS"):
    det = {
        "ABI & Extensions": "ok",
        "Bypass & Smoothing": "ok",
        "DSP Invariance": f"Max delta across block sizes: {blk} | post-reset max sample delta: {rst}",
        "Extended Contracts": "ok",
        "Numerical Health": f"NaNs: {nans}, Infs: {infs}, Subnormals: {sub}",
        "Parameters": "ok",
        "Ports": "ok",
        "Real-Time Safety": f"RT allocs: 0, RT frees: 0, bytes: 0, thread violations: {tv}",
        "State & Determinism": "ok",
    }
    lines = [f"# hph validate demo.vst3 (rc {rc})"]
    if inc_heap:
        lines.append(f"# heap calls inside process(): same thread {heap}")
    lines.append("=== Validation Report: demo.vst3 ===")
    for c in V.HPH_CHECKS:
        lines.extend([f"  [PASS] {c} | 1 ms", f"    -> {det[c]}"])
    lines.append(f"Summary: {len(V.HPH_CHECKS)}/{len(V.HPH_CHECKS)} checks passed (0 failed)")
    if verdict:
        lines.append(verdict)
    return "\n".join(lines) + "\n"


def _vcpp(null_db="-130.0", dc="1e-6", oracle=True, odiff="0.01", hdiff="0.1", res="-85.0", hdr=None, cmd=None):
    lines = [x for x in (hdr, cmd) if x]
    lines += ["compile : PASS", f"null {null_db} dB (PASS <= -120 dB)", f"dc {dc} V (PASS <= 1e-4 V)"]
    if oracle:
        lines.append(f"oracle ngspice: diff {odiff} dB max harm diff (2-5) {hdiff} dB max residual {res} dBc")
    return "\n".join(lines) + "\n"


def _a4b(lvl=-10.0, null_db="-75.0", gain="0.05", h2a="-50.0", h2b="-50.5", spur=None, cmd=None, extra=()):
    lines = ([cmd] if cmd else []) + [
        f"=== 4B vs 4A ORACLE ({lvl:g} dBu sine) ===",
        f"Null (B-A re A rms) {null_db} dB",
        f"Gain tuyệt đối B/A {gain} dB",
        f"H2 {h2a} / {h2b} dBc",
        "H3 -55.0 / -55.2 dBc",
    ]
    if spur:
        lines.append(spur)
    lines += list(extra) + ["=> PASS"]
    return "\n".join(lines) + "\n"


def _pv(name="Demo.vst3", h="0123456789abcdef", strict="10", end="SUCCESS", started=None, extra=()):
    lines = [f"# vst3 {name} sha256 {h}", f"Started validating: {started or name}", f"Strictness level: {strict}"]
    lines += list(extra) + ([end] if end else [])
    return "\n".join(lines) + "\n"


cap = V.check_audit4b_product_paths
cod = V._check_verify_cpp_outdir


class TestPathSafetyGuards(unittest.TestCase):
    def test_split_cmd_tokens_and_tmp(self):
        self.assertIn("C:/work/out", V._split_cmd_tokens(r"dk --outdir C:\work\out --name d"))
        roots = V._tmp_roots()
        self.assertTrue(V._is_in_tmp("/tmp/foo/bar", roots))
        self.assertTrue(V._is_in_tmp(tempfile.gettempdir() + "/sub", roots))
        self.assertFalse(V._is_in_tmp("/nonexistent_proj_dir/out", roots))

    def test_vcpp_outdir_guards(self):
        with tempfile.TemporaryDirectory() as td:
            root, r = Path(td), td
            outside = root.parent / "outside_k41_dir"
            outside.mkdir(exist_ok=True)
            try:
                (root / "escape_link").symlink_to(outside)
                cases = [
            (r"dk --outdir C:\evil\out", "Windows"),
            (r"dk --outdir \evil\out", "absolute"),
            ("dk --outdir /tmp/evil_out", "/tmp"),
            ("dk --outdir /etc/evil_out", "absolute"),
            ("dk --outdir ..", "escapes"),
            ("dk --outdir ../escape", "escapes"),
            ("dk --outdir sub/../../escape", "escapes"),
            ("dk --outdir escape_link", "escapes"),
            ("dk --outdir escape_link/nested", "escapes"),
            ("gmk.py dk verify-cpp --outdir", "missing directory"),
            ("dk --outdir --name foo", "missing directory"),
            ("gmk.py dk verify-cpp --name foo", "lacks `--outdir`"),
            ("dk --outdir 'unclosed", "unparsable"),
                ]
                for cmd, want in cases:
                    with self.subTest(cmd=cmd):
                        errs = cod(cmd, "v.txt", root=r)
                        self.assertTrue(any(want in e for e in errs), f"{errs!r} missing {want!r}")
                for ok in ("--outdir dsp", "--outdir=dsp/sub", "--outdir ."):
                    self.assertEqual(cod(f"gmk.py dk verify-cpp {ok}", "v.txt", root=r), [])
            finally:
                outside.rmdir()

    def test_a4b_product_guards(self):
        with tempfile.TemporaryDirectory() as td:
            root, r = Path(td), td
            (root / "out.wav").write_bytes(b"RIFF")
            outside = root.parent / "outside_k41_prod"
            outside.mkdir(exist_ok=True)
            ext = outside / "ext.wav"
            ext.write_bytes(b"RIFF")
            try:
                (root / "link_ext.wav").symlink_to(ext)
                cases = [
            (r"a4b --product C:\evil\a.wav", "Windows"),
            (r"a4b --product \evil\a.wav", "absolute"),
            ("a4b --product /tmp/evil.wav", "/tmp"),
            ("a4b --product /etc/passwd", "absolute"),
            ("a4b --product ../outside.wav", "escapes"),
            ("a4b --product link_ext.wav", "escapes"),
            ("a4b --product missing.wav", "missing"),
            ("gmk.py audit-4b --product", "missing path"),
            ("gmk.py audit-4b --product=,", "empty path value"),
            ("a4b --product 'unclosed", "unparsable"),
                ]
                for cmd, want in cases:
                    with self.subTest(cmd=cmd):
                        errs = cap(cmd, str(root))
                        self.assertTrue(any(want in e for e in errs), f"{errs!r} missing {want!r}")
                self.assertEqual(cap("a4b --product out.wav", str(root)), [])
                self.assertEqual(cap("gmk.py audit-4b --product=out.wav", str(root)), [])
                self.assertEqual(cap("gmk.py audit-4b --levels -10", str(root)), [])
            finally:
                ext.unlink()
                outside.rmdir()


vv = V._validate_verify_cpp


class TestVerifyCppValidator(unittest.TestCase):
    def test_rerun_and_thresholds(self):
        want, cmd = V._verify_cpp_rerun("# cmd: gmk.py dk verify-cpp a.net --outdir /tmp/old --name old\n", "dsp/foo_dk.h")
        self.assertEqual(want, "--outdir dsp --name foo")
        self.assertNotIn("/tmp/old", cmd)
        self.assertTrue(cmd.endswith(want))
        self.assertEqual(vv(_vcpp(), "v.txt"), [])
        self.assertTrue(vv("null -130 dB\n", "v.txt"))
        self.assertTrue(vv(_vcpp(null_db="-90.0"), "v.txt"))
        self.assertEqual(vv(_vcpp(null_db="-90.0"), "v.txt", is_partitioned=True), [])
        self.assertTrue(vv(_vcpp(null_db="-50.0"), "v.txt", is_partitioned=True))
        self.assertTrue(vv(_vcpp(oracle=False), "v.txt"))
        self.assertEqual(vv(_vcpp(oracle=False), "v.txt", accepted=True), [])
        self.assertTrue(vv(_vcpp(dc="2e-3"), "v.txt"))
        self.assertTrue(vv(_vcpp(odiff="0.5"), "v.txt"))
        self.assertTrue(vv(_vcpp(hdiff="3.0", res="-50.0"), "v.txt"))
        self.assertGreaterEqual(len(vv(_vcpp() + "oracle wav: null -40.0 dB gain_diff nan dB gain 0.0\n", "v.txt")), 3)

    def test_shipped_header_checks(self):
        with tempfile.TemporaryDirectory() as td:
            root, r = Path(td), td
            (root / "dsp").mkdir()
            h_sha = "abcdef0123456789" * 4
            ship = [("dsp/amp_dk.h", h_sha)]
            ok = _vcpp(hdr=f"# verify-cpp header: dsp/amp_dk.h sha256 {h_sha[:8]}", cmd="# cmd: gmk.py dk verify-cpp a.net --outdir dsp --name amp")
            self.assertEqual(vv(ok, "v.txt", shipped_dk_headers=ship, root=r), [])
            self.assertTrue(any("mismatch" in e for e in vv(ok.replace(h_sha[:8], "deadbeef"), "v.txt", shipped_dk_headers=ship, root=r)))
            self.assertTrue(vv(ok.replace("dsp/amp_dk.h", "/tmp/gmk_vcpp_x/amp_dk.h"), "v.txt", shipped_dk_headers=ship, root=r))
            self.assertTrue(any("absolute" in e for e in vv(ok.replace("dsp/amp_dk.h", "/etc/amp_dk.h"), "v.txt", shipped_dk_headers=ship, root=r)))
            self.assertTrue(any("escapes" in e for e in vv(ok.replace("dsp/amp_dk.h", "../amp_dk.h"), "v.txt", shipped_dk_headers=ship, root=r)))
            self.assertTrue(any("missing `# cmd:`" in e for e in vv(_vcpp(hdr=f"# verify-cpp header: dsp/amp_dk.h sha256 {h_sha[:8]}"), "v.txt", shipped_dk_headers=ship, root=r)))


va4 = V._validate_audit4b


class TestAudit4bAndCoverage(unittest.TestCase):
    def test_validate_audit4b(self):
        self.assertEqual(va4(_a4b(), "a.txt"), [])
        self.assertTrue(va4("no header here\n", "a.txt"))
        self.assertTrue(any("band" in e for e in va4(_a4b(cmd="# cmd: gmk.py audit-4b --band 10000"), "a.txt")))
        self.assertTrue(any("null" in e for e in va4(_a4b(null_db="-40.0"), "a.txt")))
        self.assertTrue(any("gain" in e for e in va4(_a4b(gain="1.2"), "a.txt")))
        self.assertTrue(any("H2" in e for e in va4(_a4b(h2a="-40.0", h2b="-50.0"), "a.txt")))
        self.assertTrue(any("sign flip" in e for e in va4(_a4b(h2a="-40.0", h2b="-40.0", extra=("H2 -40.0 / -40.0 dBc lệch dấu",)), "a.txt")))
        self.assertTrue(any("spur" in e for e in va4(_a4b(spur="Spur không hài (alias) -95.0 @5000 Hz / -60.0 @6000 Hz dBc"), "a.txt")))
        self.assertTrue(any("incomplete" in e for e in va4("=== 4B vs 4A ORACLE (-10 dBu sine) ===\nNull (B-A re A rms) -80.0 dB\n=> PASS\n", "a.txt")))

    def test_coverage_pots_and_core_curve(self):
        self.assertTrue(V.has_core_curve("T1", "T1_SAT\tval\n"))
        self.assertTrue(V.has_core_curve("T1", "T1_BS\tval\n"))
        self.assertFalse(V.has_core_curve("T1", "T1_OTHER\tval\n"))
        b1 = "pots: product R1=0.5 = --set\n" + _a4b(-20.0)
        b2 = "pots: product R1=0.5 = --set\n" + _a4b(-10.0)
        b3 = "pots: product R1=1.0 = --set\n" + _a4b(0.0)
        rows = {"D1": ("D", "1N4148"), "R1": ("POT", "10k")}
        self.assertEqual(V.pots_to_move([b1, b2], rows), {"R1": ([0.5], 1)})
        self.assertEqual(V.pots_to_move([b1, b3], rows), {})
        self.assertTrue(any("only 2 different level" in e for e in V.audit4b_coverage([b1, b2], rows)))
        self.assertTrue(any("R1 only at 0.5" in e for e in V.audit4b_coverage([b1, b2, "pots: product R1=0.5 = --set\n" + _a4b(0.0)], rows)))
        self.assertEqual(V.audit4b_coverage([b1, b2, b3], rows), [])


vpv = V._validate_pluginval


class TestCpuAndPluginval(unittest.TestCase):
    def test_cpu_report_and_validate_cpu(self):
        body = "1kHz 10.0% @ 48k\n10kHz 20.0% @ 48k\n"
        self.assertIn("10.00%..20.00%", V.cpu_report(body))
        self.assertIn("2.00x @ 48k", V.cpu_report(body))
        self.assertEqual(V._validate_cpu(body, "cpu.txt"), [])
        self.assertEqual(V._validate_cpu("100.0 ns/spl\n5.0% CPU\n0.1 s/s\n", "cpu.txt"), [])
        self.assertTrue(V._validate_cpu("no cpu metrics\n", "cpu.txt"))
        self.assertTrue(V._validate_cpu("99.0% @ 48k\n", "cpu.txt"))
        self.assertEqual(V._validate_cpu("99.0% @ 192k\n", "cpu.txt"), [])
        self.assertTrue(V._validate_cpu("nan ns/spl\n", "cpu.txt"))
        self.assertTrue(V._validate_cpu("98.0% CPU\n", "cpu.txt"))
        self.assertTrue(V._validate_cpu("1.2 s/s\n", "cpu.txt"))
        sealed = seal("10.0% @ 48k\n")
        self.assertEqual(V._validate_cpu(sealed, "cpu.txt"), [])
        self.assertTrue(any("edited" in e for e in V._validate_cpu(sealed.replace("10.0%", "11.0%"), "cpu.txt")))

    def test_pluginval_and_vst3_helpers(self):
        with tempfile.TemporaryDirectory() as td:
            root, r = Path(td), td
            bdir = root / "Demo.vst3" / "Contents" / "x86_64-linux"
            bdir.mkdir(parents=True)
            (bdir / "Demo.so").write_bytes(b"\x7fELF\x02\x01\x01\x00")
            s = V.vst3_sha(str(root / "Demo.vst3"))
            self.assertEqual(len(s), 16)
            self.assertTrue(V.vst3_binary(str(root / "Demo.vst3")))
            self.assertEqual(vpv(_pv(h=s, extra=("0 FAILED",)), "pluginval.txt", root=r), [])
            self.assertTrue(vpv(_pv(h="0" * 16), "pluginval.txt", root=r))
            self.assertTrue(vpv(_pv(strict="5"), "pluginval.txt"))
            self.assertTrue(vpv(_pv(end="FAILURE"), "pluginval.txt"))
            self.assertTrue(vpv(_pv(extra=("Skipping vst3 validator",)), "pluginval.txt"))
            self.assertTrue(vpv(_pv(extra=("FAILED: crash (0 FAILED so far)",)), "pluginval.txt"))
            self.assertTrue(vpv(_pv(started="Other.vst3"), "pluginval.txt"))
            self.assertTrue(vpv("Strictness level: 10\nSUCCESS\n", "pluginval.txt"))
            nb = root / "Empty.vst3"
            nb.mkdir()
            (nb / "readme.txt").write_text("not binary", encoding="utf-8")
            self.assertFalse(V.vst3_binary(str(nb)))


class TestHphValidator(unittest.TestCase):
    def test_hph_files_discovery(self):
        with tempfile.TemporaryDirectory() as td:
            root, r = Path(td), td
            (root / "hph_out.txt").write_text("x", encoding="utf-8")
            (root / "notes_hph.md").write_text("# hph validate d.vst3 (rc 0)\n", encoding="utf-8")
            (root / "superseded").mkdir()
            (root / "superseded" / "hph_old.txt").write_text("x", encoding="utf-8")
            (root / "Demo.vst3").mkdir()
            reps, vsts = V.hph_files(str(root))
            self.assertEqual(sorted(Path(p).name for p in reps), ["hph_out.txt", "notes_hph.md"])
            self.assertEqual([Path(p).name for p in vsts], ["Demo.vst3"])

    def test_hph_bad_metrics_despite_pass(self):
        self.assertEqual(V._validate_hph(_hph(), "hph.txt"), [])
        for kw, want in (
            ({"blk": "2.0e-4"}, "block-size"),
            ({"rst": "2.0e-5"}, "post-reset"),
            ({"blk": "NaN"}, "block-size"),
            ({"nans": 1}, "NaNs: 1"),
            ({"heap": 3}, "3 heap call(s)"),
            ({"tv": 1}, "1 thread violation(s)"),
            ({"inc_heap": False}, "heap calls"),
        ):
            with self.subTest(kw=kw):
                rep = _hph(**kw)
                self.assertTrue(any(want in e for e in V._validate_hph(rep, "hph.txt")))
        self.assertTrue(V.hph_measured(_hph(blk="2.0e-4")))
        self.assertTrue(V.hph_measured(_hph(heap=2)))


rvb = V.release_verdict_bad


class TestReleaseVerdictBad(unittest.TestCase):
    def _w(self, root, name, text):
        p = root / name
        p.write_text(text, encoding="utf-8")
        return str(p)

    def test_mutant_kill(self):
        with tempfile.TemporaryDirectory() as td:
            root, r = Path(td), td
            p15 = self._w(root, "m15.txt", "Mutation score: 15/15\n=> PASS\n")
            p19 = self._w(root, "m19.txt", "Mutation score: 19/20\n=> PASS\n")
            p20 = self._w(root, "m20.txt", "Mutation score: 20/20\n=> PASS\n")
            d15 = self._w(root, "d15.txt", "# diag Mutation score: 15/15\n=> PASS\n")
            d19 = self._w(root, "d19.txt", "# diag Mutation score: 19/20\n=> PASS\n")
            d20 = self._w(root, "d20.txt", "# diag Mutation score: 20/20\n=> PASS\n")
            for bad in (p15, p19, d15, d19):
                self.assertTrue(rvb(bad, ""))
            for ok in (p20, d20):
                self.assertEqual(rvb(ok, ""), [])
            self.assertTrue(rvb(p15, "", cited=True))
            self.assertTrue(rvb(p19, "", cited=True))
            self.assertEqual(rvb(p20, "", cited=True), [])

    def test_verdict_cited_and_accept(self):
        with tempfile.TemporaryDirectory() as td:
            root, r = Path(td), td
            for i, txt in enumerate(("=> FAIL\n", "=> SỬA\n", "FAIL: boom\n", "rc=1\n", "oracle ngspice: NOT RUN\n", "AddressSanitizer: x\n")):
                self.assertTrue(rvb(self._w(root, f"f{i}.txt", txt), ""))
            prose = self._w(root, "notes.txt", "Previously FAIL: old bug\nNOT RUN in draft\n")
            self.assertTrue(rvb(prose, "", cited=False))
            self.assertEqual(rvb(prose, "", cited=True), [])
            bad = self._w(root, "ev.txt", "=> FAIL\n")
            self.assertEqual(rvb(bad, f"## 2027-01-01\nACCEPT ev.txt sha256={sha(bad, 8)}: verified waived\n"), [])
            self.assertTrue(rvb(bad, "## 2027-01-01\nACCEPT ev.txt sha256=00000000: bad\n"))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
