"""Stdlib unit tests for gmk.admin."""

import contextlib
import datetime
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

KIT_DIR = Path(__file__).resolve().parents[1]
TOOLS_DIR = KIT_DIR / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk import admin


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def _tools_tsv(*rows: tuple[str, str, str]) -> str:
    return "\n".join(["name\tstate\tnote", *(f"{n}\t{s}\t{t}" for n, s, t in rows)]) + "\n"


def _licenses_tsv(*rows: tuple[str, str, str]) -> str:
    return "\n".join(["name\tspdx_license\tisolation", *(f"{n}\t{l}\t{i}" for n, l, i in rows)]) + "\n"


def _res(rc: int = 0, stdout: str = "", stderr: str = "") -> SimpleNamespace:
    return SimpleNamespace(returncode=rc, stdout=stdout, stderr=stderr)


class TestFindersAndLinuxMissing(unittest.TestCase):
    def test_find_juce_env_and_sibling(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj = root / "proj"
            proj.mkdir()
            j_env = root / "juce_env"
            j_path = root / "juce_path"
            j_sib = root / "JUCE"
            for d in (j_env, j_path, j_sib):
                (d / "modules" / "juce_core").mkdir(parents=True)

            with mock.patch.dict(os.environ, {"JUCE_DIR": str(j_env), "JUCE_PATH": str(j_path)}, clear=False):
                self.assertEqual(admin.find_juce(str(proj)), os.path.abspath(str(j_env)))
            with mock.patch.dict(os.environ, {"JUCE_DIR": "", "JUCE_PATH": str(j_path)}, clear=False):
                self.assertEqual(admin.find_juce(str(proj)), os.path.abspath(str(j_path)))
            with mock.patch.dict(os.environ, {"JUCE_DIR": "", "JUCE_PATH": ""}, clear=False):
                with mock.patch("os.path.expanduser", return_value=str(root / "no_home")):
                    self.assertEqual(admin.find_juce(str(proj)), os.path.abspath(str(j_sib)))

    def test_find_juce_none_when_missing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "proj"
            proj.mkdir()
            with mock.patch.dict(os.environ, {"JUCE_DIR": "", "JUCE_PATH": ""}, clear=False):
                with mock.patch("os.path.expanduser", return_value=str(Path(td) / "no_home")):
                    with mock.patch("os.path.isdir", return_value=False):
                        self.assertIsNone(admin.find_juce(str(proj)))

    def test_linux_missing_all_present_and_all_missing(self) -> None:
        with mock.patch("shutil.which", return_value="/usr/bin/tool"):
            with mock.patch("os.path.isfile", return_value=True):
                self.assertEqual(admin.linux_missing(), [])

        with mock.patch("shutil.which", return_value=None):
            with mock.patch("os.path.isfile", return_value=False):
                hints = dict(admin.linux_missing())
        self.assertEqual(list(hints), ["juce-headers", "xvfb", "netgen-lvs"])
        self.assertIn("libasound2-dev", hints["juce-headers"])
        self.assertIn("pkg-config", hints["juce-headers"])
        self.assertIn("xvfb", hints["xvfb"])
        self.assertIn("netgen-lvs", hints["netgen-lvs"])

    def test_find_msvc_selects_latest_glob_match(self) -> None:
        def fake_glob(pattern: str) -> list[str]:
            if "cl.exe" in pattern:
                return [r"C:\VS\2019\VC\Tools\MSVC\14.29\bin\Hostx64\x64\cl.exe", r"C:\VS\2022\VC\Tools\MSVC\14.40\bin\Hostx64\x64\cl.exe"]
            if "cmake.exe" in pattern:
                return [r"C:\VS\2019\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe", r"C:\VS\2022\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe"]
            return []

        with mock.patch("glob.glob", side_effect=fake_glob):
            cl, cm = admin.find_msvc()
        self.assertIn("14.40", cl or "")
        self.assertIn("2022", cm or "")
        with mock.patch("glob.glob", return_value=[]):
            self.assertEqual(admin.find_msvc(), (None, None))


class TestCheckGlibcForHph(unittest.TestCase):
    def test_non_linux_always_ok(self) -> None:
        with mock.patch("platform.system", return_value="Darwin"):
            self.assertEqual(admin.check_glibc_for_hph("2.31"), (True, "non-Linux"))

    def test_boundary_2_38_false_and_2_39_true(self) -> None:
        with mock.patch("platform.system", return_value="Linux"):
            ok_38, msg_38 = admin.check_glibc_for_hph("2.38")
            ok_39, msg_39 = admin.check_glibc_for_hph("2.39")
            ok_40, msg_40 = admin.check_glibc_for_hph("2.40")
        self.assertFalse(ok_38)
        self.assertIn("2.38 < 2.39", msg_38)
        self.assertTrue(ok_39)
        self.assertEqual(msg_39, "GLIBC 2.39 OK")
        self.assertTrue(ok_40)
        self.assertEqual(msg_40, "GLIBC 2.40 OK")

    def test_unknown_and_short_version(self) -> None:
        with mock.patch("platform.system", return_value="Linux"):
            self.assertEqual(admin.check_glibc_for_hph(""), (True, "GLIBC version unknown"))
            self.assertEqual(admin.check_glibc_for_hph("2"), (True, "GLIBC 2"))

    def test_confstr_and_libc_ver_fallback(self) -> None:
        with mock.patch("platform.system", return_value="Linux"):
            with mock.patch("os.confstr", create=True, return_value="glibc 2.39"):
                self.assertEqual(admin.check_glibc_for_hph(), (True, "GLIBC 2.39 OK"))
            with mock.patch("os.confstr", create=True, side_effect=OSError("no confstr")):
                with mock.patch("platform.libc_ver", return_value=("glibc", "2.38")):
                    ok2, msg2 = admin.check_glibc_for_hph()
            self.assertFalse(ok2)
            self.assertIn("2.38 < 2.39", msg2)


class TestDetectors(unittest.TestCase):
    def test_detect_dawdreamer(self) -> None:
        with mock.patch("importlib.util.find_spec", return_value=object()):
            self.assertTrue(admin.detect_dawdreamer())
        with mock.patch("importlib.util.find_spec", return_value=None):
            self.assertFalse(admin.detect_dawdreamer())

    def test_detect_vtspicer(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            vt = Path(td) / "vtspicer"
            _write(vt / "lib" / "tube.js", "// stub\n")
            with mock.patch.dict(os.environ, {"VTSPICER_DIR": str(vt)}, clear=False):
                self.assertEqual(admin.detect_vtspicer(node_exe="/usr/bin/node"), (True, str(vt)))
                self.assertEqual(admin.detect_vtspicer(node_exe=None), (False, str(vt)))
                with mock.patch("shutil.which", return_value="/usr/bin/node"):
                    self.assertEqual(admin.detect_vtspicer(), (True, str(vt)))
            empty = Path(td) / "empty"
            empty.mkdir()
            with mock.patch.dict(os.environ, {"VTSPICER_DIR": str(empty)}, clear=False):
                with mock.patch("os.path.expanduser", return_value=str(empty)):
                    self.assertEqual(admin.detect_vtspicer(node_exe="/usr/bin/node"), (False, None))


class TestAuditArsenalTables(unittest.TestCase):
    def test_missing_files_return_ok_with_zero_counts(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            res = admin.audit_arsenal_tables(os.path.join(td, "a.tsv"), os.path.join(td, "b.tsv"))
        self.assertEqual(res, {"ok": True, "tools_count": 0, "license_count": 0, "banned_hits": [], "missing_oop_tags": []})

    def test_pcbparts_mcp_scoped_ban_rules(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            lic = _write(root / "LICENSES.tsv", _licenses_tsv())
            t_pass = _write(root / "p.tsv", _tools_tsv(("pcbparts-mcp", "OPTION", "tra linh kiện; cấm dùng cho bóng cổ")))
            r_pass = admin.audit_arsenal_tables(str(t_pass), str(lic))
            self.assertTrue(r_pass["ok"])
            self.assertEqual(r_pass["tools_count"], 1)

            t_nocav = _write(root / "n.tsv", _tools_tsv(("pcbparts-mcp", "OPTION", "tra linh kiện bán dẫn")))
            r_nocav = admin.audit_arsenal_tables(str(t_nocav), str(lic))
            self.assertFalse(r_nocav["ok"])
            self.assertEqual(r_nocav["banned_hits"], ["pcbparts-mcp (state=OPTION)"])

            t_use = _write(root / "u.tsv", _tools_tsv(("pcbparts-mcp", "USE", "cấm dùng cho bóng cổ")))
            r_use = admin.audit_arsenal_tables(str(t_use), str(lic))
            self.assertFalse(r_use["ok"])
            self.assertEqual(r_use["banned_hits"], ["pcbparts-mcp (state=USE)"])

            t_no = _write(root / "no.tsv", _tools_tsv(("pcbparts-mcp", "NO", "bị cấm")))
            self.assertTrue(admin.audit_arsenal_tables(str(t_no), str(lic))["ok"])

    def test_other_banned_tool_fails_unless_no(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            lic = _write(root / "LICENSES.tsv", _licenses_tsv())
            t_bad = _write(root / "t.tsv", _tools_tsv(("pedalboard", "OPTION", "audio fx")))
            res = admin.audit_arsenal_tables(str(t_bad), str(lic))
            self.assertFalse(res["ok"])
            self.assertEqual(res["banned_hits"], ["pedalboard (state=OPTION)"])

    def test_gpl_and_agpl_require_oop_tag(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            tools = _write(root / "tools.tsv", _tools_tsv())
            lic_ok = _write(root / "ok.tsv", _licenses_tsv(("netgen-lvs", "GPL-2.0", "oop"), ("wpd", "AGPLv3", "process (oop)"), ("alt", "MIT", "linked")))
            r_ok = admin.audit_arsenal_tables(str(tools), str(lic_ok))
            self.assertTrue(r_ok["ok"])
            self.assertEqual(r_ok["license_count"], 3)

            lic_gpl = _write(root / "gpl.tsv", _licenses_tsv(("dawdreamer", "GPLv3", "in-process")))
            r_gpl = admin.audit_arsenal_tables(str(tools), str(lic_gpl))
            self.assertFalse(r_gpl["ok"])
            self.assertIn("dawdreamer", r_gpl["missing_oop_tags"][0])

            lic_agpl = _write(root / "agpl.tsv", _licenses_tsv(("wpd", "AGPL-3.0", "")))
            r_agpl = admin.audit_arsenal_tables(str(tools), str(lic_agpl))
            self.assertFalse(r_agpl["ok"])
            self.assertIn("wpd", r_agpl["missing_oop_tags"][0])


class TestCmdDoctorAndCliHelpers(unittest.TestCase):
    def test_cmd_doctor_explicit_root_and_arsenal(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write(root / "notes" / "pluginval_log.txt", "ran pluginval --strictness-level 5\n")
            _write(root / "build" / "dummy.vst3", "bin")
            bins = {k: f"/usr/bin/{k}" for k in ("python3", "ngspice", "g++", "cmake", "hph", "netgen-lvs", "node")}
            bins["/usr/bin/ngspice"] = "/usr/bin/ngspice"

            def fake_run(cmd, **_kw):
                if cmd[0].endswith("ngspice"):
                    return _res(1, "", "ng fail")
                if cmd[0] == "cmake":
                    raise subprocess.TimeoutExpired(cmd, 10)
                return _res(0, f"{cmd[0]} v1\n")

            buf = io.StringIO()
            with (
                mock.patch("shutil.which", side_effect=bins.get),
                mock.patch("subprocess.run", side_effect=fake_run),
                mock.patch("platform.system", return_value="Linux"),
                mock.patch("gmk.admin.is_windows", return_value=False),
                mock.patch("gmk.admin.linux_missing", return_value=[]),
                mock.patch("gmk.admin.highway.problems", return_value=["no hw"]),
                mock.patch("gmk.admin.check_glibc_for_hph", return_value=(False, "GLIBC 2.38 < 2.39 required for hph")),
                mock.patch("gmk.admin.detect_vtspicer", return_value=(False, None)),
                mock.patch("gmk.admin.detect_dawdreamer", return_value=False),
                mock.patch("gmk.admin.audit_arsenal_tables", return_value={"ok": False, "tools_count": 2, "license_count": 1, "banned_hits": ["pedalboard"], "missing_oop_tags": []}),
                contextlib.redirect_stdout(buf),
            ):
                admin.cmd_doctor(["--root", str(root), "--tools", "shell,git", "--missing", "pluginval", "--arsenal"])

            probe = root / "evidence" / f"probe_{datetime.date.today().isoformat()}.txt"
            self.assertTrue(probe.is_file())
            with open(probe, encoding="utf-8") as f:
                body = f.read()
            for expected in (
                "session tools (as reported by the agent): shell, git",
                "KHÔNG CÓ CÔNG CỤ pluginval",
                "ngspice: /usr/bin/ngspice | rc=1 | ng fail",
                "cmake: /usr/bin/cmake | ERROR TimeoutExpired",
                "hph (MIT) (oop): WARN /usr/bin/hph (GLIBC 2.38 < 2.39 required for hph)",
                "arsenal audit: FAIL (banned=['pedalboard'], missing_oop=[])",
                "pluginval_log.txt",
                "dummy.vst3",
            ):
                self.assertIn(expected, body)
            self.assertIn("arsenal (out-of-process):", buf.getvalue())

    def test_cmd_doctor_without_root_uses_tempdir(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            buf = io.StringIO()
            with (
                mock.patch("tempfile.gettempdir", return_value=td),
                mock.patch("shutil.which", return_value=None),
                mock.patch("platform.system", return_value="Windows"),
                mock.patch("gmk.admin.is_windows", return_value=True),
                mock.patch("gmk.admin.find_msvc", return_value=(r"C:\cl.exe", r"C:\cmake.exe")),
                mock.patch("gmk.admin.highway.problems", return_value=[]),
                mock.patch("os.walk", return_value=[]),
                contextlib.redirect_stdout(buf),
            ):
                admin.cmd_doctor([])
            probe = Path(td) / "gmk_doctor" / f"probe_{datetime.date.today().isoformat()}.txt"
            self.assertTrue(probe.is_file())
            with open(probe, encoding="utf-8") as f:
                body = f.read()
            self.assertIn("MSVC cl.exe: C:\\cl.exe", body)
            self.assertIn("no --root: nothing written to ./evidence", buf.getvalue())
            self.assertIn("cmake=OK(Visual Studio, not on PATH)", buf.getvalue())

    def test_cmd_version_and_dsp_stamp(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            admin.cmd_version([])
        self.assertIn(admin.VERSION, buf.getvalue())

        buf2 = io.StringIO()
        with mock.patch("gmk.gate.cmd_manifest") as mm, contextlib.redirect_stdout(buf2):
            admin.cmd_version(["--write"])
        mm.assert_called_once_with(["--update"])
        self.assertIn("MANIFEST written", buf2.getvalue())

        with tempfile.TemporaryDirectory() as td:
            vst3 = _write(Path(td) / "fx.vst3", "fake")
            buf3 = io.StringIO()
            with (
                mock.patch("gmk.admin.dsp_stamp_line", return_value="# dsp sha256 a.h=12345678"),
                mock.patch("gmk.gate.validators.vst3_binary", return_value=True),
                mock.patch("gmk.gate.validators.vst3_sha", return_value="0123456789abcdef"),
                contextlib.redirect_stdout(buf3),
            ):
                with self.assertRaises(SystemExit) as cm:
                    admin.cmd_dsp_stamp(["--root", td, "--vst3", str(vst3)])
            self.assertEqual(cm.exception.code, 0)
            self.assertIn("# vst3 fx.vst3 sha256 0123456789abcdef", buf3.getvalue())

            with mock.patch("gmk.admin.dsp_stamp_line", return_value="# dsp stamp: none"), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as cm2:
                    admin.cmd_dsp_stamp(["--root", td])
            self.assertEqual(cm2.exception.code, 1)

    def test_cmd_tools_filters(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fake_kit = Path(td)
            rows = [
                "# comment",
                "name\tdesc\tstage\tc3\tc4\tc5\tlin\twin\tstate\tnote\tref",
                "ngspice\tmô phỏng mạch\tS2\tBSD\tfoss\tcli\tok\tok\tUSE\tnguồn chuẩn\tr1",
                "foo\tkhác\tS4\tMIT\tfoss\tlib\tok\tno\tOPTION\tdự phòng\tr2",
            ]
            _write(fake_kit / "tools.tsv", "\n".join(rows) + "\n")
            with mock.patch.object(admin, "KIT", str(fake_kit)):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    admin.cmd_tools([])
                self.assertIn("2 tool: USE 1, OPTION 1", buf.getvalue())
                buf2 = io.StringIO()
                with contextlib.redirect_stdout(buf2):
                    admin.cmd_tools(["S2", "USE", "mo phong"])
                self.assertIn("USE S2 ngspice:", buf2.getvalue())
                with self.assertRaises(SystemExit):
                    admin.cmd_tools(["nonexistent_tool_xyz"])


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
