"""Unit tests for gmk.specs (pure stdlib unittest, no bare open(), no network)."""
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk import specs


def _mkproj(root, gear="LA2A", manifest_rows=(), targets="", ev=None, netlist=""):
    (root / "DECISIONS.md").write_text(f"# {gear}\n", encoding="utf8")
    (root / "sources" / "ev").mkdir(parents=True, exist_ok=True)
    man = ["# id\tkind\ttarget\tdate\tsha256\tpage\tnote"]
    for sid, kind, note, target in manifest_rows:
        man.append("\t".join((sid, kind, target, "2027-01-01", "-", "-", note)))
    (root / "sources" / "manifest.tsv").write_text("\n".join(man) + "\n", encoding="utf8")
    if targets:
        (root / "targets.tsv").write_text(targets, encoding="utf8")
    for name, body in (ev or {}).items():
        (root / "sources" / "ev" / name).write_text(body, encoding="utf8")
    if netlist:
        (root / "netlist").mkdir(exist_ok=True)
        (root / "netlist" / "main.net").write_text(netlist, encoding="utf8")


class TestHelpers(unittest.TestCase):
    def test_num_formats_and_invalid(self):
        for s, exp in (("1,000", 1000.0), ("1,000,000", 1e6), ("1,5", 1.5), ("-3.5", -3.5), ("+2", 2.0), ("± 0.5", 0.5)):
            self.assertEqual(specs.num(s), exp)
        with self.assertRaises(ValueError):
            specs.num("not-a-number")

    def test_scalar_helpers(self):
        for fn, args, exp in (
            (specs.g, (1000.0,), "1000"), (specs.hz, ("DC", ""), 0.0), (specs.hz, ("20", "k"), 20000.0),
            (specs.hz, ("1.000", ""), 1000.0), (specs.hz, ("50", ""), 50.0), (specs.dbu, (4.0, "V"), 6.2),
            (specs.dbu, (4.0, "u"), 4.0), (specs.pm, ("+/- 0.5 dB",), "± 0.5 dB"),
            (specs.volts, ("500", "m"), 0.5), (specs.volts, ("2", ""), 2.0),
        ):
            self.assertEqual(fn(*args), exp)
        self.assertEqual(specs.paren("10 dBu (at 1 kHz)").strip(), "10 dBu")
        self.assertAlmostEqual(specs.dbv(0.7745966692), 0.0, places=4)


class TestParsers(unittest.TestCase):
    def test_statements_and_pieces(self):
        text = (
            "## Specs\n"
            "• Frequency Response: 20 Hz - 20 kHz ±0.5 dB\n"
            "| Max Input | +24 dBu |\n"
            "This is a long prose sentence that should not be kept as a spec.\n"
            "Gain:\n"
            "Mic: 0 to 60 dB\n"
        )
        stmts = specs._statements(text)
        labs = [lab for lab, _ in stmts]
        self.assertIn("Frequency Response", labs)
        self.assertIn("Max Input", labs)
        self.assertIn("Gain", labs)
        pieces = specs._pieces(["Mic, +8 dBu, Line, +24 dBu"], specs._LV)
        self.assertEqual(len(pieces), 2)
        self.assertIn("+8 dBu", pieces[0])
        self.assertIn("+24 dBu", pieces[1])

    def test_freqs_and_fr(self):
        self.assertEqual(specs._freqs("bandwidth 10 Hz - 80 kHz at 1 kHz"), [1000.0])
        self.assertEqual(specs._freqs("20 Hz to 20 kHz"), [20.0, 20000.0])
        self.assertEqual(specs._freqs("no frequency here"), [1000.0])

        fr = specs._fr("20 Hz - 20 kHz ±0.5 dB")
        self.assertEqual(fr, [(20.0, 0.0, 0.5), (20000.0, 0.0, 0.5)])
        self.assertEqual(specs._fr("20 Hz - 20 kHz +0/-3 dB"), [(20.0, 0.0, 3.0), (20000.0, 0.0, 3.0)])
        self.assertEqual(specs._fr("20 Hz - 20 kHz 3 dB"), [])
        self.assertEqual(specs._fr("20 Hz - 20 kHz -1 dB -3 dB"), [])
        pts = specs._fr("-1 dB at 20 Hz and 20 kHz")
        self.assertEqual(pts, [(20.0, -1.0, None), (20000.0, -1.0, None)])

    def test_gain_parsing(self):
        self.assertEqual(specs._gain(["0 to 60 dB"])[0][1], 60.0)
        self.assertEqual(specs._gain(["min 10 dB, max 40 dB"])[0][1], 40.0)
        self.assertEqual(specs._gain(["20 dB + 10 dB = 30 dB"])[0][1], 30.0)
        self.assertEqual(specs._gain(["Mic: 50 dB; Line: 20 dB"]), [
            ("Mic: 50 dB", 50.0, None),
            ("Line: 20 dB", 20.0, None),
        ])
        self.assertIsNone(specs._gain(["> 40 dB"])[0][1])
        self.assertIsNone(specs._gain(["40 dB ±5 dB"])[0][1])
        self.assertIsNone(specs._gain(["10 dB, 20 dB"])[0][1])


class TestRead(unittest.TestCase):
    def test_in_out_and_noise_filtering(self):
        miss = []
        rows = specs._read("Max Input Level", ["+24 dBu (1 kHz)"], miss)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], "in")
        self.assertEqual(rows[0][1], 24.0)
        self.assertEqual(miss, [])

        miss = []
        self.assertEqual(specs._read("Max Output", ["nominal +4 dBu", "LED +10 dBu"], miss), [])
        self.assertEqual(specs._read("Input Noise", ["-90 dBu"], miss), [])

        miss = []
        bare = specs._read("Max Output", ["+20 dB"], miss)
        self.assertEqual(len(bare), 1)
        self.assertIn("ĐOÁN: dB without its reference", bare[0][2])
        self.assertEqual(specs._read("Output Headroom", ["+20 dB"], miss), [])

        miss = []
        self.assertEqual(specs._read("Max Output", ["+20 dBu p-p"], miss), [])
        self.assertEqual(len(miss), 1)

        miss = []
        nested = specs._read("Mic Input", ["max input +18 dBu; gain 0 to 50 dB"], miss)
        self.assertEqual({r[0] for r in nested}, {"in", "gain"})

    def test_fr_gain_thd_and_malformed(self):
        miss = []
        fr = specs._read("Frequency Response", ["20 Hz - 20 kHz"], miss)
        self.assertEqual(len(fr), 2)
        self.assertIn(specs.FLAT.strip(), fr[0][2])

        miss = []
        self.assertEqual(specs._read("Frequency Response", ["-3 dB/oct"], miss), [])
        self.assertEqual(len(miss), 1)

        miss = []
        self.assertEqual(specs._read("Gain Matching", ["0.5 dB"], miss), [])
        self.assertEqual(specs._read("Gain", ["from 10 dB"], miss), [])
        self.assertEqual(len(miss), 2)

        miss = []
        thd = specs._read("THD", ["< 0.5% at 1 kHz, input = +4 dBu"], miss)
        self.assertEqual(len(thd), 1)
        self.assertEqual((thd[0][0], thd[0][1], thd[0][5]), ("thd", 0.5, "4"))

        miss = []
        low = specs._read("THD", ["> 1% at 1 kHz"], miss)
        self.assertIn(specs.LOW.strip(), low[0][2])

        miss = []
        combo = specs._read("THD", ["output of +22 dBm with 0.5% at 1 kHz"], miss)
        self.assertEqual(combo[0][0], "out")
        self.assertEqual(combo[0][5], "22@")

        miss = []
        self.assertEqual(specs._read("THD", ["IMD 0.1% SMPTE"], miss), [])
        self.assertEqual(specs._read("THD", ["2nd harmonic 0.2%"], miss), [])
        self.assertEqual(specs._read("THD", ["0.1% to 0.5%"], miss), [])
        self.assertEqual(len(miss), 3)

        miss = []
        self.assertEqual(specs._read("Unknown", [""], miss), [])
        self.assertEqual(specs._read("Gain", ["no numbers here"], miss), [])


class TestBenchAndStaff(unittest.TestCase):
    def test_sig_and_bench(self):
        s = specs._sig("input signal = sine 1kHz, 0.775 VAC")
        self.assertIsNotNone(s)
        self.assertEqual(s[0], 1000.0)
        self.assertIsNone(specs._sig("square wave 1kHz, 1 VAC"))
        self.assertIsNone(specs._sig("input 1kHz 1 V p-p"))

        text = (
            "Input signal = sine 1 kHz, 1 VAC\n"
            "TP1 = 2.0 VAC\n"
            "TP2 = 15.0 VDC\n"
            "TP3 = 3.0 VAC bad\n"
            "| Point | Output (mVrms) |\n"
            "| --- | --- |\n"
            "| Main | 1000 |\n"
        )
        rows, lost = specs._bench(text)
        self.assertGreaterEqual(len(rows), 2)
        nodes = {r[0] for r in rows}
        self.assertIn("TP1", nodes)
        self.assertIn("TP2", nodes)
        self.assertEqual(lost, 2)

    def test_staff_keeps_admin_without_quotes(self):
        forum = (
            "UserA\nPosts: 10\nReply #1\nTP1 = 1.0 VDC\n"
            "Admin\nPosts: 500\n> quoted line\nTP2 = 5.0 VDC\nLogged\n"
        )
        st = specs._staff(forum)
        self.assertIn("TP2 = 5.0 VDC", st)
        self.assertNotIn("TP1 = 1.0 VDC", st)
        self.assertNotIn("quoted line", st)


class TestPdfAndOcr(unittest.TestCase):
    def test_text_and_pages_mocked(self):
        with tempfile.TemporaryDirectory() as td:
            p_txt = Path(td) / "a.txt"
            p_txt.write_text("hello", encoding="utf8")
            self.assertEqual(specs._text(str(p_txt)), "hello")
            self.assertEqual(specs._text(str(Path(td) / "a.bin")), "")
            self.assertEqual(specs._pages(str(p_txt)), 0)

            p_pdf = str(Path(td) / "m.pdf")
            with mock.patch("gmk.specs.shutil.which", return_value=None):
                self.assertEqual(specs._text(p_pdf), "")
                self.assertEqual(specs._pages(p_pdf), 0)

            ok = subprocess.CompletedProcess([], 0, b"LA2A\nPages: 7\n", b"")
            fail = subprocess.CompletedProcess([], 1, b"err", b"")
            with mock.patch("gmk.specs.shutil.which", return_value="/usr/bin/x"):
                with mock.patch("gmk.specs.subprocess.run", return_value=ok):
                    self.assertIn("LA2A", specs._text(p_pdf))
                    self.assertEqual(specs._pages(p_pdf), 7)
                with mock.patch("gmk.specs.subprocess.run", return_value=fail):
                    self.assertEqual(specs._text(p_pdf), "")
                    self.assertEqual(specs._pages(p_pdf), 0)

    def test_ocr_missing_and_success(self):
        with tempfile.TemporaryDirectory() as td:
            pdf = Path(td) / "scan.pdf"
            pdf.write_bytes(b"%PDF-1.4")
            with mock.patch("gmk.specs.shutil.which", return_value=None):
                with self.assertRaises(SystemExit):
                    specs._ocr(str(pdf))

            def fake_run(cmd, **_kw):
                if cmd[0] == "pdftoppm":
                    Path(cmd[-1] + "-1.png").write_bytes(b"PNG")
                    return subprocess.CompletedProcess(cmd, 0, b"", b"")
                return subprocess.CompletedProcess(cmd, 0, b"OCR LA2A", b"")

            with mock.patch("gmk.specs.shutil.which", return_value="/usr/bin/x"), \
                 mock.patch("gmk.specs.subprocess.run", side_effect=fake_run):
                specs._ocr(str(pdf))
            self.assertEqual(Path(str(pdf) + ".txt").read_text(encoding="utf8"), "OCR LA2A")


class TestNamedMutantKill(unittest.TestCase):
    def test_named_exact_boundaries_and_ocr(self):
        # MUTANT KILL specs.py:244-250
        for g, t, ocr, exp in (
            ("LA2A", "LA-2A", False, True), ("LA2A", "LA 2A", False, True),
            ("LA2A", "XLA2A", False, False), ("LA2A", "LA2AX", False, False),
            ("511", "Model 511", False, True), ("511", "2.511", False, False), ("511", "511.2", False, False),
            ("LA2A", "lA2A", True, True), ("LA2A", "1A2A", True, True), ("LA2A", "1A2A", False, False),
            ("1073", "lO73", True, True), ("1073", "lO73", False, False),
            ("LA-2A", "LA_2A", False, True), ("511", "5 11", False, False), ("511", "5-11", False, False),
        ):
            self.assertIs(specs._named(g, t, ocr), exp, (g, t, ocr))


class TestPrintedSpecsTodoAndCli(unittest.TestCase):
    def test_printed_specs_forum_keeps_only_staff(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            body = (
                "LA2A thread\n"
                "UserX\nPosts: 3\nReply #1\nMax Output: +20 dBu\nTP1 = 1.0 VDC\n"
                "Admin\nPosts: 99\n> TP9 = 9.0 VDC\nTP2 = 5.0 VDC\nLogged\n"
            )
            _mkproj(root, manifest_rows=[("s1", "file", "forum post", "sources/ev/f.txt")],
                ev={"f.txt": body},
            )
            unread = []
            out = specs.printed_specs(str(root), unread=unread)
            self.assertEqual([r[1] for r in out], ["bench"])
            self.assertIn("TP2", out[0][3])
            self.assertTrue(any("forum post" in u for u in unread))

    def test_printed_specs_multi_source_priority_and_conflict(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _mkproj(root, manifest_rows=[
                    ("m1", "file", "manual 1", "sources/ev/m1.txt"),
                    ("m2", "file", "manual 2", "sources/ev/m2.txt"),
                    ("m3", "file", "manual 3", "sources/ev/m3.txt"),
                ],
                ev={
                    "m1.txt": "LA2A\nTHD: > 0.5% at 1 kHz\nMax Output: +20 dBu\n",
                    "m2.txt": "LA2A\nTHD: < 0.5% at 1 kHz\nMax Output: +22 dBu\n",
                    "m3.txt": "OtherGear\nMax Output: +10 dBu\n",
                },
            )
            unread = []
            out = specs.printed_specs(str(root), unread=unread)
            thd = [r for r in out if r[1] == "thd"]
            self.assertEqual(len(thd), 1)
            self.assertIn("CONFLICT", thd[0][3])
            self.assertIn('taken from "m2"', thd[0][3])
            outs = [r for r in out if r[1] == "out"]
            self.assertEqual(len(outs), 2)
            self.assertTrue(all(len(r) == 6 and "CONFLICT" in r[3] for r in outs))
            self.assertTrue(any("does not name LA2A" in u for u in unread))

    def test_printed_specs_scan_and_ocr_priority(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pdf = root / "sources" / "ev" / "s.pdf"
            _mkproj(root, manifest_rows=[("s1", "file", "scan", "sources/ev/s.pdf")],
            )
            pdf.write_bytes(b"%PDF-1.4")
            with mock.patch("gmk.specs._text", return_value=""), \
                 mock.patch("gmk.specs._pages", return_value=2):
                res = specs.printed_specs(str(root))
                self.assertEqual(res[0][1], "scan")
                self.assertEqual(res[0][2], 2)

                buf = io.StringIO()
                with redirect_stdout(buf), mock.patch("gmk.specs.shutil.which", return_value=None):
                    with self.assertRaises(SystemExit) as cm:
                        specs.cmd_specs(["--root", str(root)])
                self.assertEqual(cm.exception.code, 1)
                self.assertIn("no `pdftotext`", buf.getvalue())

            Path(str(pdf) + ".txt").write_text("LA2A\nMax Output: +20 dBu\n", encoding="utf8")
            with mock.patch("gmk.specs._text", return_value=""), \
                 mock.patch("gmk.specs._pages", return_value=2):
                ocr_res = specs.printed_specs(str(root))
                self.assertEqual(ocr_res[0][1], "out")
                self.assertTrue(ocr_res[0][4].startswith("# OCR "))

    def test_specs_todo_skip_reason_length_and_coverage(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            targets = (
                "# id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n"
                "# skip m1 out 20: 1234567890\n"
                "# skip m1 thd 0.5: too short\n"
                "M1\tfr_db\tholdout\tf=20\t-\t0\t0.5\tm1\tservice_manual\tfr\n"
            )
            _mkproj(root, manifest_rows=[("m1", "file", "manual", "sources/ev/m1.txt")],
                ev={"m1.txt": "LA2A\nMax Output: +20 dBu\nTHD: < 0.5% at 1 kHz\nFrequency Response: 20 Hz - 20 kHz ±0.5 dB\n"},
                targets=targets,
            )
            todo = specs.specs_todo(str(root))
            kinds = [(r[1], r[2]) for r in todo]
            self.assertNotIn(("out", 20.0), kinds)
            self.assertNotIn(("fr", 20.0), kinds)
            self.assertIn(("fr", 20000.0), kinds)
            self.assertIn(("thd", 0.5), kinds)

    def test_set_todo_and_cmd_specs_cli(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _mkproj(root, manifest_rows=[("m1", "file", "manual", "sources/ev/m1.txt")],
                ev={"m1.txt": "LA2A\nMax Output: +20 dBu\n"},
                targets="M1\tout_dbu\tholdout\tf=1000\t0\t10\t1\tm1\tservice_manual\tnote\n",
                netlist="S1 a b c SW1\n",
            )
            with mock.patch.dict(sys.modules, {"audit_netlist": types.SimpleNamespace(read=lambda _p: ({("X", "SW1"): ("SWITCH",)}, None))}):
                st = specs.set_todo(str(root))
                self.assertIn("SW1", st)
                self.assertIn("M1", st)

            with redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as cm:
                specs.cmd_specs(["-h"])
            self.assertEqual(cm.exception.code, 0)
            with redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as cm:
                specs.cmd_specs(["--bogus"])
            self.assertEqual(cm.exception.code, 2)

            buf = io.StringIO()
            with redirect_stdout(buf), \
                 mock.patch("gmk.specs.shutil.which", return_value="/usr/bin/pdftotext"), \
                 mock.patch.dict(sys.modules, {"audit_netlist": types.SimpleNamespace(read=lambda _p: ({}, None))}):
                specs.cmd_specs(["--root", str(root)])
            out = buf.getvalue()
            self.assertIn("M2\t", out)
            self.assertIn("number(s) printed by the maker", out)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
