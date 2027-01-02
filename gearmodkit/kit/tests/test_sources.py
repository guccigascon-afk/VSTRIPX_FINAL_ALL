#!/usr/bin/env python3
"""Unit tests for pure-stdlib helpers in gmk.sources."""
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest

_TOOLS = Path(__file__).resolve().parent.parent / "tools"
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

from gmk.core import sha
from gmk.sources import (
    _batroc_host,
    _conn_fail,
    _conn_pages,
    _id_tokens,
    _js_shell,
    _kw_hits,
    _ledger_add,
    _ledger_chain,
    _page_key,
    _png_dims,
    _pop_opt_val,
    _src_plan_cmd,
    _src_split,
    _src_strength,
    _strip_archive_prefix,
    bom_parts,
    src_cover,
    src_family,
    src_part_todo,
)


def _write(path, text):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf8")
    return p


def _mk_ev(root, sid, cls, url, body, tool="kit-fetch", bsha=None, quote=None, img_content=None):
    real_sha = hashlib.sha256(body.encode("utf8")).hexdigest()
    hdr_sha = real_sha if bsha is None else bsha
    extra = f" img_content={img_content}" if img_content is not None else ""
    lines = [
        f"# source: {url}",
        f"# class: {cls}  fetched: 2027-01-01  plan: -",
        f"# capture: tool={tool} status=200{extra} body_sha={hdr_sha}",
    ]
    if quote is not None:
        lines.append(f"# quote: {quote}")
    ev_path = Path(root) / "sources" / "ev" / f"{sid}.txt"
    _write(ev_path, "\n".join(lines) + "\n# ---\n" + body)
    return str(ev_path), real_sha


class TestSourcesHelpers(unittest.TestCase):
    def test_batroc_host(self):
        self.assertEqual(_batroc_host("https://www.GroupDIY.com/threads/1"), "groupdiy.com")
        self.assertEqual(_batroc_host("http://example.org/page"), "example.org")
        self.assertEqual(_batroc_host("  https://WWW.Sweetwater.com/x  "), "sweetwater.com")
        self.assertEqual(_batroc_host("ftp://example.com/a"), "")
        self.assertEqual(_batroc_host(""), "")
        self.assertEqual(_batroc_host(None), "")

    def test_kw_hits(self):
        self.assertEqual(_kw_hits(["TO220"], "set to 220 V"), [])
        self.assertEqual(_kw_hits(["TO220"], "package TO-220 heatsink"), ["TO220"])
        self.assertEqual(_kw_hits(["TO220"], "package TO220 heatsink"), ["TO220"])
        self.assertEqual(_kw_hits(["TO220"], "mounted in TO 220 case"), ["TO220"])
        self.assertEqual(_kw_hits(["VTB9045"], "uses VTB-9045 input"), ["VTB9045"])
        self.assertEqual(_kw_hits(["VTB9045"], "uses vtb 9045 input"), ["VTB9045"])
        self.assertEqual(_kw_hits(["LM3886"], "no match here"), [])
        self.assertEqual(_kw_hits(["TO220", "LM3886"], "amp LM3886 chip"), ["LM3886"])

    def test_src_split(self):
        hd, body = _src_split("# a: 1\n# b: 2\n# ---\nhello\nworld")
        self.assertEqual(hd, ["# a: 1", "# b: 2"])
        self.assertEqual(body, "hello\nworld")
        hd2, body2 = _src_split("no separator\nline 2")
        self.assertEqual(hd2, ["no separator", "line 2"])
        self.assertIsNone(body2)

    def test_id_tokens(self):
        toks = _id_tokens("MP573 uses VTB9045 and BC550C PASS FAIL TODO", gear="MP573")
        self.assertIn("VTB9045", toks)
        self.assertIn("BC550C", toks)
        self.assertNotIn("MP573", toks)
        self.assertNotIn("PASS", toks)
        self.assertNotIn("FAIL", toks)
        self.assertNotIn("TODO", toks)
        self.assertEqual(_id_tokens("VTB9045 VTB9045"), ["VTB9045"])

    def test_pop_opt_val(self):
        args = ["fetch", "--quote", "exact sentence here", "url"]
        self.assertEqual(_pop_opt_val(args, "--quote"), "exact sentence here")
        self.assertEqual(args, ["fetch", "url"])
        for bad in (["--quote"], ["--quote", ""], ["--quote", "--other"]):
            with self.assertRaises(SystemExit):
                _pop_opt_val(list(bad), "--quote")

    def test_strip_archive_prefix(self):
        url = "https://example.com/a/b?x=1"
        wb = f"https://web.archive.org/web/20240101120000id_/{url}"
        self.assertEqual(_strip_archive_prefix(wb), url)
        self.assertEqual(_strip_archive_prefix(url), url)
        self.assertEqual(
            _strip_archive_prefix(f"http://web.archive.org/web/2/{url}"),
            url,
        )

    def test_ledger_chain(self):
        p0 = "0" * 64
        bsha = "a" * 64
        exp = hashlib.sha256(f"{p0}|S001|https://ex.com|{bsha}".encode("utf8")).hexdigest()
        self.assertEqual(_ledger_chain(p0, "S001", "https://ex.com", bsha), exp)
        self.assertNotEqual(_ledger_chain(p0, "S002", "https://ex.com", bsha), exp)

    def test_js_shell(self):
        self.assertFalse(
            _js_shell(200, "text/html", b"<script></script>", "Just a moment... Checking your browser")
        )
        self.assertFalse(_js_shell(200, "text/html", b"<script></script>", "Please log in"))
        self.assertFalse(_js_shell(403, "text/html", b"<script></script>", "tiny"))
        self.assertFalse(_js_shell(200, "application/pdf", b"<script></script>", "tiny"))
        self.assertFalse(_js_shell(200, "text/html", b"<p>no script</p>", "tiny"))
        self.assertFalse(_js_shell(200, "text/html", b"<script></script>", "x" * 1500))
        self.assertTrue(_js_shell(200, "text/html; charset=utf-8", b"<SCRIPT src=a.js>", "Loading"))

    def test_png_dims(self):
        png = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR" + struct.pack(">II", 640, 480)
        self.assertEqual(_png_dims(png), (640, 480))
        # Minimal JPEG with SOF0 segment (height=120, width=320) -> returns (w, h)
        sof0 = b"\xff\xc0" + struct.pack(">H", 8) + b"\x08" + struct.pack(">HH", 120, 320) + b"\x01"
        jpg = b"\xff\xd8" + sof0 + b"\xff\xd9"
        self.assertEqual(_png_dims(jpg), (320, 120))
        self.assertIsNone(_png_dims(b"not an image"))

    def test_page_key(self):
        k1 = _page_key("https://www.Example.com:443/en/docs/p/?b=2&PHPSESSID=abc&a=1#frag", "en-US")
        k2 = _page_key("http://example.com:80/docs/p?a=1&b=2", "en")
        self.assertEqual(k1, k2)
        self.assertEqual(k1, ("example.com", "/docs/p", ["a=1", "b=2"]))
        self.assertEqual(_page_key("not-a-url"), ("not-a-url", "", []))

    def test_conn_fail(self):
        self.assertEqual(_conn_fail({"success": True, "status": "200 OK"}, {}), "")
        self.assertEqual(_conn_fail({"error": "boom"}, {}), "boom")
        self.assertEqual(_conn_fail({}, {"statusCode": 404}), "HTTP 404")
        self.assertEqual(_conn_fail({"success": False}, {}), "success False")
        self.assertEqual(_conn_fail({"status": "pending"}, {}), "status pending")

    def test_conn_pages(self):
        self.assertIsNone(_conn_pages("plain scraped text"))
        bad_json = _conn_pages('{"url": "https://a.com", broken')
        self.assertIn("JSON", bad_json[0]["why"])

        payload = {
            "data": [
                {
                    "metadata": {"sourceURL": "https://ex.com/a", "language": "en"},
                    "markdown": "Hello \\*world\\* PHPSESSID=12345&amp;ok=1",
                },
                {
                    "url": "https://ex.com/b",
                    "html": "<html><body><p>Body text</p><script>x()</script></body></html>",
                },
                {
                    "url": "https://ex.com/c",
                    "snippet": "only a snippet",
                },
                {
                    "url": "https://ex.com/d",
                    "final_url": "https://ex.com/login",
                    "markdown": "Please sign in",
                },
            ]
        }
        wrapped = "=====UNTRUSTED_WEB_BEGIN=====\n" + json.dumps(payload) + "\n=====UNTRUSTED_WEB_END====="
        pages = _conn_pages(wrapped)
        self.assertEqual(len(pages), 4)
        self.assertEqual(pages[0]["why"], "")
        self.assertIn("*world*", pages[0]["text"])
        self.assertNotIn("PHPSESSID", pages[0]["text"])
        self.assertEqual(pages[1]["text"], "Body text")
        self.assertIn("excerpt", pages[2]["why"])
        self.assertIn("login", pages[3]["why"])


class TestSourcesWorkspace(unittest.TestCase):
    def test_src_strength_edges(self):
        with tempfile.TemporaryDirectory() as td:
            url = "https://ex.com/page"
            # body_sha mismatch + no fetch_ledger.tsv
            fp, _ = _mk_ev(td, "S001", "web", url, "body text", bsha="f" * 64)
            bad = _src_strength(td, "S001", "web", url, "FOUND", "tool=kit-fetch", fp, 1)
            self.assertTrue(any("body_sha mismatch" in b for b in bad))
            self.assertTrue(any("fetch_ledger.tsv" in b for b in bad))
            self.assertTrue(any("verbatim >=20-char quote" in b for b in bad))

            # #pre entry allowed only with ACCEPT_SRC in DECISIONS.md
            fp2, _ = _mk_ev(td, "S002", "web", url, "clean body", quote=None)
            _write(Path(td) / "sources" / "fetch_ledger.tsv", "# pre-ledger: S002\n")
            bad_pre = _src_strength(td, "S002", "web", url, "NOT_FOUND", "tool=kit-fetch", fp2, 2)
            self.assertTrue(any("no fetch_ledger.tsv entry" in b for b in bad_pre))
            self.assertTrue(any("NOT_FOUND from a" in b and "<4000" in b for b in bad_pre))

            _write(Path(td) / "DECISIONS.md", "# Gear\n- ACCEPT_SRC S002: verified before ledger existed\n")
            bad_pre_ok = _src_strength(td, "S002", "web", url, "NOT_FOUND", "tool=kit-fetch", fp2, 2)
            self.assertFalse(any("fetch_ledger.tsv" in b for b in bad_pre_ok))
            self.assertTrue(any("<4000" in b for b in bad_pre_ok))

            # Honest ledger entry, FOUND with short (<20) quote vs valid quote
            q_short = "too short quote"
            q_long = "this exact sentence is over twenty characters long"
            fp3, bsha3 = _mk_ev(td, "S003", "web", url, q_long + " more", quote=q_short)
            _ledger_add(td, "S003", url, bsha3)
            bad_q = _src_strength(td, "S003", "web", url, "FOUND", "tool=kit-fetch", fp3, 3)
            self.assertTrue(any("verbatim >=20-char quote" in b for b in bad_q))

            fp4, bsha4 = _mk_ev(td, "S004", "web", url, q_long + " more", quote=q_long)
            _ledger_add(td, "S004", url, bsha4)
            bad_ok = _src_strength(td, "S004", "web", url, "FOUND", "tool=kit-fetch", fp4, 4)
            self.assertEqual(bad_ok, [])

            # Weak tool without ACCEPT_SRC vs with ACCEPT_SRC
            bad_w = _src_strength(td, "S005", "web", url, "FOUND", "tool=manual", fp4, 5)
            self.assertTrue(any("not a capture" in b for b in bad_w))
            _write(
                Path(td) / "DECISIONS.md",
                "# Gear\n- ACCEPT_SRC S005: manually inspected archived reference\n",
            )
            self.assertEqual(_src_strength(td, "S005", "web", url, "FOUND", "tool=manual", fp4, 5), [])

            # kit-fetch without '# ---' header separator
            fp_noh = Path(td) / "sources" / "ev" / "S006.txt"
            _write(fp_noh, "raw text without separator")
            bad_noh = _src_strength(td, "S006", "web", url, "FOUND", "tool=kit-fetch", str(fp_noh), 6)
            self.assertTrue(any("# ---" in b for b in bad_noh))

    def test_src_cover(self):
        with tempfile.TemporaryDirectory() as td:
            n, bad, msg = src_cover(td)
            self.assertEqual(n, 0)
            self.assertEqual(bad, [])
            self.assertIn("--release still needs 7", msg)

            ev_path = Path(td) / "sources" / "ev" / "S001.txt"
            _write(ev_path, "$ grep -rn VTB9045 .\nmatch\n")
            ev_sha = sha(str(ev_path))
            _write(
                Path(td) / "sources" / "search_log.tsv",
                f"S001\trepo\tgrep:VTB9045\tOPENED\t2027-01-01\tsources/ev/S001.txt\t{ev_sha}\tFOUND\ttool=kit-grep\n",
            )
            n2, bad2, msg2 = src_cover(td)
            self.assertEqual(n2, 1)
            self.assertEqual(bad2, [])
            self.assertIn("6 of the 7", msg2)
            self.assertNotIn("repo", msg2)

    def test_bom_parts_src_family_and_todo(self):
        with tempfile.TemporaryDirectory() as td:
            _write(Path(td) / "DECISIONS.md", "# Neve 1073 → MP573 | Ledger\n")
            self.assertEqual(src_family(td, "MP573"), ["Neve 1073"])
            self.assertIsNone(src_family(td, "Neve 1073"))

            _write(Path(td) / "DECISIONS.md", "# MP573\n- family: 1073, BA283\n")
            self.assertEqual(src_family(td, "MP573"), ["1073", "BA283"])

            _write(Path(td) / "DECISIONS.md", "# MP573\n- family: NONE custom design\n")
            self.assertEqual(src_family(td, "MP573"), [])

            bom = (
                "board,status,refs,value_as_printed,description\n"
                "MAIN,fitted,T1,A262A3C,Mic input transformer (Carnhill)\n"
                "MAIN,fitted,V1,12AT7/ECC81,Dual triode\n"
                "MAIN,fitted,U1,OPA134,Op-Amp\n"
                "MAIN,fitted,U2,LM317,Voltage regulator\n"
                "MAIN,dnp,T2,VTB9045,Output transformer\n"
                "MAIN,fitted,R1,10K,Resistor\n"
            )
            _write(Path(td) / "sources" / "BOM.csv", bom)
            parts = bom_parts(td)
            self.assertEqual(
                parts,
                [
                    ("T1", "Carnhill A262A3", ["A262A3"], "xfmr"),
                    ("V1", "12AT7 ECC81", ["12AT7", "ECC81"], "tube"),
                    ("U1", "OPA134", ["OPA134"], "semi"),
                ],
            )
            todo = src_part_todo(td)
            self.assertEqual([(r, c) for r, c, _ in todo], [("T1", ["A262A3"]), ("V1", ["12AT7", "ECC81"])])
            self.assertEqual(len(todo[0][2]), 2)
            self.assertEqual(len(todo[1][2]), 1)

            # _src_plan_cmd writes search_plan.tsv
            self.assertEqual(_src_plan_cmd(td), 0)
            self.assertTrue((Path(td) / "sources" / "search_plan.tsv").is_file())


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
