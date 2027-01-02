#!/usr/bin/env python3
"""Unit tests for gmk.gate.approvals."""
import hashlib
import math
import os
import shutil
import sys
import tempfile
import unittest

_TOOLS = (
    os.path.dirname(os.path.abspath(sys.argv[1]))
    if len(sys.argv) > 1 and sys.argv[1].endswith("gmk.py")
    else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")
)
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)

from gmk.gate.approvals import (  # noqa: E402
    _generated_dk_headers,
    _has_valid_accept,
    _inside,
    _is_externally_approved,
    _is_partitioned_dsp,
    _load_approvals,
    _norm_rel_path,
    _pfloat,
    accept_lines,
    accept_scope,
    strip_fences,
)


def _write(path, text, encoding="utf-8"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding=encoding, newline="\n") as fh:
        fh.write(text)
    return path


def _sha256_lf(path):
    with open(path, "rb") as fh:
        raw = fh.read().replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()


class TestPFloat(unittest.TestCase):
    def test_valid_numbers(self):
        self.assertEqual(_pfloat("0"), 0.0)
        self.assertAlmostEqual(_pfloat("3.14"), 3.14)
        self.assertAlmostEqual(_pfloat("-2.5"), -2.5)
        self.assertAlmostEqual(_pfloat("1e-6"), 1e-6)
        self.assertEqual(_pfloat(42), 42.0)
        self.assertEqual(_pfloat(-0.0), 0.0)
        self.assertEqual(_pfloat("  7.25  "), 7.25)

    def test_non_finite_rejected(self):
        for val in ("nan", "NaN", "NAN", "inf", "+inf", "-inf", "Infinity", "-infinity"):
            self.assertIsNone(_pfloat(val), f"expected None for {val!r}")
        self.assertIsNone(_pfloat(float("nan")))
        self.assertIsNone(_pfloat(float("inf")))
        self.assertIsNone(_pfloat(float("-inf")))
        self.assertIsNone(_pfloat(math.nan))
        self.assertIsNone(_pfloat(math.inf))

    def test_invalid_inputs_rejected(self):
        for val in ("", "   ", "abc", "12px", "1_0_x", None, [], {}):
            self.assertIsNone(_pfloat(val), f"expected None for {val!r}")


class TestStripFencesAndAccept(unittest.TestCase):
    def test_normal_backtick_and_tilde_fences(self):
        text = "before\n```python\nhidden1\n```\nmiddle\n~~~\nhidden2\n~~~\nafter"
        out = strip_fences(text)
        self.assertIn("before", out)
        self.assertIn("middle", out)
        self.assertIn("after", out)
        self.assertNotIn("hidden1", out)
        self.assertNotIn("hidden2", out)

    def test_multiple_and_nested_fences(self):
        text = (
            "top\n"
            "````md\n"
            "```python\n"
            "still hidden\n"
            "```\n"
            "still hidden 2\n"
            "````\n"
            "visible\n"
            "~~~\n"
            "```\n"
            "tilde hidden\n"
            "~~~\n"
            "end"
        )
        out = strip_fences(text)
        self.assertIn("top", out)
        self.assertIn("visible", out)
        self.assertIn("end", out)
        self.assertNotIn("still hidden", out)
        self.assertNotIn("tilde hidden", out)

    def test_backtick_info_with_backtick_not_fence(self):
        text = "```foo`bar\nkept line\n"
        out = strip_fences(text)
        self.assertIn("kept line", out)

    def test_unclosed_fence_fails_closed(self):
        for opener in ("```", "```txt", "~~~", "~~~~"):
            text = f"lead\n{opener}\nsecret after unclosed\nACCEPT f.txt sha256=abcdef01: long enough reason text"
            out = strip_fences(text)
            self.assertIn("lead", out)
            self.assertNotIn("secret after unclosed", out)
            self.assertNotIn("ACCEPT", out)

    def test_indented_close_rule(self):
        text = "```\nhidden\n    ```\nstill hidden\n   ```\nvisible"
        out = strip_fences(text)
        self.assertNotIn("hidden", out)
        self.assertIn("visible", out)

    def test_accept_lines_filters_fences_and_bullets(self):
        text = (
            "ACCEPT a.txt sha256=01234567: valid top line reason\n"
            "- accept_src S1: valid bullet src reason\n"
            "* ACCEPT b.txt sha256=89abcdef: valid star line\n"
            "```\n"
            "ACCEPT hidden.txt sha256=01234567: hidden in fence\n"
            "```\n"
            "```\n"
            "ACCEPT stray.txt sha256=01234567: hidden unclosed fence\n"
        )
        lines = accept_lines(text)
        self.assertEqual(len(lines), 3)
        self.assertTrue(any("a.txt" in ln for ln in lines))
        self.assertTrue(any("S1" in ln for ln in lines))
        self.assertTrue(any("b.txt" in ln for ln in lines))

    def test_accept_scope_and_has_valid_accept(self):
        with tempfile.TemporaryDirectory(prefix="gmk_k20_") as td:
            fp = _write(os.path.join(td, "ev.txt"), "data\n")
            h = _sha256_lf(fp)
            h8 = h[:8]

            # Without ## Block -> whole stripped text
            no_blk = f"ACCEPT ev.txt sha256={h8}: reason long enough here"
            self.assertIn("ACCEPT", accept_scope(no_blk))
            self.assertTrue(_has_valid_accept(fp, no_blk))

            # Full 64-hex, uppercase, matching path prefix, bullet, em-dash
            sub_fp = _write(os.path.join(td, "sub", "ev.txt"), "data\n")
            fancy = f"- ACCEPT sub/ev.txt sha256={h.upper()} \u2014 reason long enough here"
            self.assertFalse(_has_valid_accept(fp, fancy))
            self.assertTrue(_has_valid_accept(sub_fp, fancy))

            # Wrong hash / short reason / fenced / unclosed fence
            self.assertFalse(_has_valid_accept(fp, "ACCEPT ev.txt sha256=00000000: reason long enough here"))
            self.assertFalse(_has_valid_accept(fp, f"ACCEPT ev.txt sha256={h8}: too short"))
            self.assertFalse(_has_valid_accept(fp, f"```\nACCEPT ev.txt sha256={h8}: reason long enough here\n```"))
            self.assertFalse(_has_valid_accept(fp, f"```\n## Block\n### B1\nACCEPT ev.txt sha256={h8}: reason long enough here"))

            # With ## Block: only last ### subsection counts
            multi_blk = (
                "## Block\n"
                "### B1\n"
                f"ACCEPT ev.txt sha256={h8}: reason long enough here\n"
                "### B2\n"
                "no accept here\n"
            )
            self.assertFalse(_has_valid_accept(fp, multi_blk))

            stray_fence = (
                "## Block\n"
                "### B1\n"
                "```\n"
                "### B2\n"
                f"ACCEPT ev.txt sha256={h8}: reason long enough here\n"
            )
            self.assertFalse(_has_valid_accept(fp, stray_fence))


class TestInsideAndLoadApprovals(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="gmk_k20_ap_")
        self.root = os.path.join(self.base, "proj")
        os.makedirs(self.root)
        self.ext = os.path.join(self.base, "ext")
        os.makedirs(self.ext)

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def test_inside_boundaries_and_prefix_collision(self):
        self.assertTrue(_inside(self.root, self.root))
        self.assertTrue(_inside(self.root, os.path.join(self.root, "a", "b.tsv")))
        sibling = self.root + "_other"
        os.makedirs(sibling)
        self.assertFalse(_inside(self.root, os.path.join(sibling, "a.tsv")))
        self.assertFalse(_inside(self.root, os.path.join(self.ext, "a.tsv")))

    def test_load_approvals_missing_none_or_dir(self):
        self.assertEqual(_load_approvals(self.root), [])
        self.assertEqual(_load_approvals(self.root, None), [])
        self.assertEqual(_load_approvals(self.root, ""), [])
        self.assertEqual(_load_approvals(self.root, os.path.join(self.ext, "nope.tsv")), [])
        self.assertEqual(_load_approvals(self.root, self.ext), [])

    def test_load_approvals_ignores_file_inside_root(self):
        in_root = _write(
            os.path.join(self.root, "APPROVALS.tsv"),
            "ev/a.txt\t0123456789abcdef\n",
        )
        nested = _write(
            os.path.join(self.root, "sub", "APPROVALS.tsv"),
            "ev/a.txt\t0123456789abcdef\n",
        )
        self.assertEqual(_load_approvals(self.root, in_root), [])
        self.assertEqual(_load_approvals(self.root, nested), [])

    def test_load_approvals_ignores_symlink_into_root(self):
        in_root = _write(
            os.path.join(self.root, "APPROVALS.tsv"),
            "ev/a.txt\t0123456789abcdef\n",
        )
        link = os.path.join(self.ext, "link.tsv")
        try:
            os.symlink(in_root, link)
        except OSError:
            return
        self.assertEqual(_load_approvals(self.root, link), [])

    def test_load_approvals_valid_and_malformed_lines(self):
        ap = os.path.join(self.ext, "APPROVALS.tsv")
        content = (
            "# comment\n"
            "\n"
            "file\tsha256\n"
            "PATH\tSHA\n"
            "evidence\tsha_hex\n"
            "no_tab_here\n"
            "short.txt\t1234567\n"
            "toolong.txt\t" + ("a" * 65) + "\n"
            "badhex.txt\tzzzzzzzz\n"
            "dir\\file1.txt\tABCDEF01\n"
            "dir/file2.txt\t" + ("0123456789ABCDEF" * 4) + "\textra col\n"
        )
        _write(ap, content)
        rows = _load_approvals(self.root, ap)
        self.assertEqual(
            rows,
            [
                ("dir/file1.txt", "abcdef01"),
                ("dir/file2.txt", ("0123456789abcdef" * 4)),
            ],
        )

    def test_load_approvals_empty_and_invalid_utf8(self):
        empty = _write(os.path.join(self.ext, "empty.tsv"), "")
        self.assertEqual(_load_approvals(self.root, empty), [])
        bad = os.path.join(self.ext, "bad.tsv")
        with open(bad, "wb") as fh:
            fh.write(b"\xff\xfe\tnothex\nok/good.txt\tdeadbeef\n")
        self.assertEqual(_load_approvals(self.root, bad), [("ok/good.txt", "deadbeef")])


class TestNormRelPathAndExternalApproval(unittest.TestCase):
    def test_norm_rel_path_valid(self):
        self.assertEqual(_norm_rel_path("a/b.txt"), "a/b.txt")
        self.assertEqual(_norm_rel_path("./a/b.txt"), "a/b.txt")
        self.assertEqual(_norm_rel_path("a\\b\\c.txt"), "a/b/c.txt")
        self.assertEqual(_norm_rel_path("  dir/sub/../file.txt  "), "dir/file.txt")

    def test_norm_rel_path_rejects_traversal_and_absolute(self):
        bad = (
            "",
            None,
            "   ",
            ".",
            "..",
            "../secret.txt",
            "a/../../secret.txt",
            "/etc/passwd",
            "\\windows\\system32",
            "C:\\Users\\a.txt",
            "d:rel/file.txt",
        )
        for p in bad:
            self.assertIsNone(_norm_rel_path(p), f"expected None for {p!r}")

    def test_is_externally_approved(self):
        with tempfile.TemporaryDirectory(prefix="gmk_k20_ext_") as td:
            fp = _write(os.path.join(td, "sub", "ev.txt"), "hello\n")
            sha64 = _sha256_lf(fp)
            approvals = [("sub/ev.txt", sha64[:12])]

            self.assertTrue(_is_externally_approved(td, "sub/ev.txt", approvals))
            self.assertTrue(_is_externally_approved(td, "sub\\ev.txt", approvals))
            self.assertFalse(_is_externally_approved(td, "sub/ev.txt", []))
            self.assertFalse(_is_externally_approved(td, "", approvals))
            self.assertFalse(_is_externally_approved(td, "../sub/ev.txt", approvals))
            self.assertFalse(_is_externally_approved(td, "/abs/ev.txt", approvals))
            self.assertFalse(_is_externally_approved(td, "sub/ev.txt", [("../sub/ev.txt", sha64)]))
            self.assertFalse(_is_externally_approved(td, "sub/ev.txt", [("sub/ev.txt", "0" * 16)]))
            self.assertFalse(_is_externally_approved(td, "sub/missing.txt", [("sub/missing.txt", sha64)]))

            # No basename fallback when root/norm does not exist
            root_bn = _write(os.path.join(td, "only_root.txt"), "rootdata\n")
            bn_sha = _sha256_lf(root_bn)
            self.assertFalse(_is_externally_approved(td, "nested/only_root.txt", [("nested/only_root.txt", bn_sha[:8])]))


class TestDkHeaderHelpers(unittest.TestCase):
    def test_is_partitioned_dsp(self):
        with tempfile.TemporaryDirectory(prefix="gmk_k20_dk_") as td:
            part = _write(
                os.path.join(td, "part.h"),
                '// GENERATED by gmk 0.16.32 dk partition | foo.net | partitioned @ X\n'
                'static const char* a = "mod_S1";\n'
                'static const char* b = "mod_S2";\n',
            )
            emit = _write(
                os.path.join(td, "emit.h"),
                "// GENERATED by gmk 0.16.32 dk emit | foo.net\n",
            )
            self.assertTrue(_is_partitioned_dsp(td, {"dsp": ["part.h@Stage"]}))
            self.assertFalse(_is_partitioned_dsp(td, {"dsp": [os.path.basename(emit)]}))
            self.assertFalse(_is_partitioned_dsp(td, {"dsp": ["missing.h"]}))
            self.assertFalse(_is_partitioned_dsp(td, {}))
            self.assertTrue(os.path.isfile(part))

    def test_generated_dk_headers(self):
        with tempfile.TemporaryDirectory(prefix="gmk_k20_gen_") as td:
            h1 = _write(os.path.join(td, "dsp", "a.h"), "// GENERATED by gmk 0.16.32 dk emit | a.net\n")
            h2 = _write(os.path.join(td, "dsp", "b.h"), "// GENERATED by gmk 0.16.32 dk partition | b.net\n")
            _write(os.path.join(td, "dsp", "hand.h"), "// hand-written\n")
            _write(os.path.join(td, "dsp", "note.txt"), "// GENERATED by gmk 0.16.32 dk emit | n.net\n")

            cfg = {
                "dsp": ["dsp\\a.h+extra@Tag", "dsp/hand.h", "dsp/missing.h"],
                "emit": ["dsp/a.h", "dsp/b.h", "dsp/note.txt"],
            }
            got = _generated_dk_headers(td, cfg)
            self.assertEqual(
                got,
                [
                    ("dsp/a.h", _sha256_lf(h1)),
                    ("dsp/b.h", _sha256_lf(h2)),
                ],
            )


class TestAcceptShaVerification(unittest.TestCase):
    def _run_cmd_check_accept(self, td, accept_line, approvals_rows=None):
        import contextlib
        import io
        from gmk.gate import commands

        dec = _write(
            os.path.join(td, "DECISIONS.md"),
            "## Netlist (nguồn duy nhất)\n"
            "## Gate\n"
            "## Block\n"
            "### R1 · test — PASS\n"
            f"- {accept_line}\n",
        )
        args = ["--root", td, "--decisions", dec]
        if approvals_rows is not None:
            app_dir = tempfile.mkdtemp(prefix="gmk_a74_app_")
            self.addCleanup(shutil.rmtree, app_dir, True)
            app_file = _write(
                os.path.join(app_dir, "APPROVALS.tsv"),
                "".join(f"{p}\t{h}\n" for p, h in approvals_rows),
            )
            args += ["--approvals", app_file]
        buf = io.StringIO()
        rc = None
        with contextlib.redirect_stdout(buf):
            try:
                commands._cmd_check(args)
            except SystemExit as exc:
                rc = exc.code
        return rc, buf.getvalue()

    def test_accept_mismatched_sha_fails_closed(self):
        with tempfile.TemporaryDirectory(prefix="gmk_a74_bad_") as td:
            ev = _write(os.path.join(td, "ev.txt"), "real content\n")
            real_sha = _sha256_lf(ev)
            _, out = self._run_cmd_check_accept(
                td,
                "ACCEPT ev.txt sha256=deadbeef: bad hash",
                approvals_rows=[("ev.txt", real_sha)],
            )
            accept_lines_out = [l for l in out.splitlines() if l.startswith("ACCEPT")]
            self.assertTrue(accept_lines_out, out)
            self.assertIn("FAIL", accept_lines_out[0], out)
            self.assertNotIn("APPROVED via APPROVALS.tsv", accept_lines_out[0], out)

    def test_accept_missing_file_fails_closed(self):
        with tempfile.TemporaryDirectory(prefix="gmk_a74_miss_") as td:
            _, out = self._run_cmd_check_accept(
                td,
                "ACCEPT missing.txt sha256=deadbeef: missing file",
                approvals_rows=[("missing.txt", "deadbeef")],
            )
            accept_lines_out = [l for l in out.splitlines() if l.startswith("ACCEPT")]
            self.assertTrue(accept_lines_out, out)
            self.assertIn("FAIL", accept_lines_out[0], out)
            self.assertNotIn("APPROVED via APPROVALS.tsv", accept_lines_out[0], out)

    def test_accept_matching_prefix_and_full_sha_approved(self):
        with tempfile.TemporaryDirectory(prefix="gmk_a74_ok_") as td:
            ev = _write(os.path.join(td, "ev.txt"), "verified content\n")
            real_sha = _sha256_lf(ev)
            for tag, claim in (("prefix", real_sha[:8]), ("full", real_sha)):
                with self.subTest(tag=tag):
                    _, out = self._run_cmd_check_accept(
                        td,
                        f"ACCEPT ev.txt sha256={claim}: approved ok",
                        approvals_rows=[("ev.txt", real_sha)],
                    )
                    accept_lines_out = [l for l in out.splitlines() if l.startswith("ACCEPT")]
                    self.assertTrue(accept_lines_out, out)
                    self.assertNotIn("FAIL", accept_lines_out[0], out)
                    self.assertIn("[APPROVED via APPROVALS.tsv]", accept_lines_out[0], out)


class TestA9G1ApprovalsHardening(unittest.TestCase):
    def test_cross_directory_and_partial_segment_rejected(self):
        with tempfile.TemporaryDirectory(prefix="gmk_a9g1_") as td:
            fp = _write(os.path.join(td, "sub", "report.txt"), "report body\n")
            h8 = _sha256_lf(fp)[:8]
            self.assertFalse(_has_valid_accept(fp, f"ACCEPT other/report.txt sha256={h8}: reason long enough here"))
            self.assertFalse(_has_valid_accept(fp, f"ACCEPT b/report.txt sha256={h8}: reason long enough here"))

    def test_traversal_and_absolute_tokens_rejected(self):
        with tempfile.TemporaryDirectory(prefix="gmk_a9g1_trv_") as td:
            fp = _write(os.path.join(td, "sub", "report.txt"), "report body\n")
            h8 = _sha256_lf(fp)[:8]
            abs_fp = fp.replace("\\", "/")
            for bad_tok in (
                "../sub/report.txt",
                "sub/../../report.txt",
                abs_fp,
                "C:\\sub\\report.txt",
                "/abs/sub/report.txt",
            ):
                with self.subTest(bad_tok=bad_tok):
                    self.assertFalse(_has_valid_accept(fp, f"ACCEPT {bad_tok} sha256={h8}: reason long enough here"))

    def test_normalized_same_dir_and_bare_basename_preserved(self):
        with tempfile.TemporaryDirectory(prefix="gmk_a9g1_ok_") as td:
            fp = _write(os.path.join(td, "sub", "report.txt"), "report body\n")
            h8 = _sha256_lf(fp)[:8]
            for good_tok in ("sub/report.txt", "./sub/report.txt", "sub\\report.txt", "report.txt"):
                with self.subTest(good_tok=good_tok):
                    self.assertTrue(_has_valid_accept(fp, f"ACCEPT {good_tok} sha256={h8}: reason long enough here"))

    def test_multiline_non_shadowing(self):
        with tempfile.TemporaryDirectory(prefix="gmk_a9g1_ml_") as td:
            fp = _write(os.path.join(td, "sub", "report.txt"), "report body\n")
            h8 = _sha256_lf(fp)[:8]
            txt = (
                f"ACCEPT other/report.txt sha256={h8}: wrong dir line first\n"
                f"ACCEPT sub/report.txt sha256=00000000: wrong hash line second\n"
                f"ACCEPT sub/report.txt sha256={h8}: valid line third here\n"
            )
            self.assertTrue(_has_valid_accept(fp, txt))

    def test_deleted_subdir_no_root_fallback(self):
        with tempfile.TemporaryDirectory(prefix="gmk_a9g1_del_") as td:
            root_fp = _write(os.path.join(td, "report.txt"), "unrelated root content\n")
            root_sha = _sha256_lf(root_fp)
            approvals = [("sub/report.txt", root_sha[:12])]
            self.assertFalse(_is_externally_approved(td, "sub/report.txt", approvals))

    def test_fenced_block_heading_preserves_accept_scope(self):
        with tempfile.TemporaryDirectory(prefix="gmk_a9g1_fen_") as td:
            fp = _write(os.path.join(td, "report.txt"), "report body\n")
            h8 = _sha256_lf(fp)[:8]
            for fence in ("```", "~~~"):
                with self.subTest(fence=fence):
                    txt = (
                        f"{fence}md\n"
                        "## Block\n"
                        "### Old\n"
                        f"{fence}\n"
                        f"ACCEPT report.txt sha256={h8}: valid outside fence\n"
                    )
                    scope = accept_scope(txt)
                    self.assertNotEqual(scope, "")
                    self.assertIn("ACCEPT report.txt", scope)
                    self.assertTrue(_has_valid_accept(fp, txt))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])

