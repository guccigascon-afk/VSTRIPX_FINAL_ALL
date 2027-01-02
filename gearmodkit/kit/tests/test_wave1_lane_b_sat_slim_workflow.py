#!/usr/bin/env python3
"""Wave-1 Lane B regression tests (C2-a, C2-b, C5-b, C5-a).

Covers:
- C2-a: VDL_SAT_DSP_Base_1_0_0 DspCore.h prepare(NaN/<=0) & referenceGain(NaN/OOB) under ASan+UBSan
- C2-b: VDL_SAT_DSP_Base_1_0_0 DspCore.h bypass bit-exactness, wet NaN firewall, and FILES_SHA256 sync
- C5-b: gearmodkit/make_slim.py excludes rd/ prefix (0 gear-mod-kit/rd/ entries in slim zip)
- C5-a: .github/workflows/kit-largefile-sync.yml rejects symlink, rename/copy escape, traversal, binary, and gitlink patches
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
import zipfile
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
KIT_DIR = TESTS_DIR.parent
GMK_DIR = KIT_DIR.parent
REPO_ROOT = GMK_DIR.parent
SAT_DIR = GMK_DIR / "VDL_SAT_DSP_Base_1_0_0"
WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "kit-largefile-sync.yml"


def _compile_and_run_cpp(source_code: str, include_dir: Path) -> subprocess.CompletedProcess[str]:
    cxx = shutil.which("g++") or shutil.which("clang++")
    if not cxx:
        raise unittest.SkipTest("No C++17 compiler (g++/clang++) available")
    with tempfile.TemporaryDirectory(prefix="wave1_b_cpp_") as td:
        td_path = Path(td)
        src = td_path / "harness.cpp"
        exe = td_path / "harness"
        src.write_text(source_code, encoding="utf-8")
        cmd = [
            cxx,
            "-std=c++17",
            "-O1",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-fsanitize=address,undefined",
            "-fno-omit-frame-pointer",
            f"-I{include_dir}",
            str(src),
            "-o",
            str(exe),
        ]
        comp = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if comp.returncode != 0:
            raise AssertionError(f"C++ compile failed (rc={comp.returncode}):\n{comp.stderr}\n{comp.stdout}")
        return subprocess.run([str(exe)], capture_output=True, text=True, check=False, timeout=30)


def _extract_workflow_patch_script() -> str:
    wf_text = WORKFLOW_PATH.read_text(encoding="utf-8")
    m = re.search(
        r"Apply bounded Kit patches.*?python3 - << 'PY'\n(.*?)\n[ \t]*PY",
        wf_text,
        re.S,
    )
    if not m:
        raise AssertionError("Could not extract inline Python patch validator from kit-largefile-sync.yml")
    return textwrap.dedent(m.group(1))


def _run_workflow_validator_in_tmp_repo(script: str, patch_text: str) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory(prefix="wave1_b_wf_") as td:
        repo = Path(td)
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
        kit_readme = repo / "gearmodkit" / "kit" / "README.md"
        kit_readme.parent.mkdir(parents=True, exist_ok=True)
        kit_readme.write_text("line1\nline2\n", encoding="utf-8")
        subprocess.run(["git", "add", "gearmodkit/kit/README.md"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)

        patch_file = repo / "ops" / "kit_patches" / "001_test.patch"
        patch_file.parent.mkdir(parents=True, exist_ok=True)
        patch_file.write_text(patch_text, encoding="utf-8")
        subprocess.run(["git", "add", "ops/kit_patches/001_test.patch"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "add patch"], cwd=repo, check=True)

        return subprocess.run(
            [sys.executable, "-c", script],
            cwd=repo,
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )


class TestWave1LaneB(unittest.TestCase):
    def test_c2a_sat_prepare_and_reference_gain_nan_nonpositive_sr_asan(self) -> None:
        cpp = r"""
#include <cmath>
#include <cstdio>
#include <limits>
#include "DspCore.h"

int main() {
    const float nanF = std::numeric_limits<float>::quiet_NaN();
    const float infF = std::numeric_limits<float>::infinity();
    const double nanD = std::numeric_limits<double>::quiet_NaN();
    const double infD = std::numeric_limits<double>::infinity();

    // referenceGain with NaN, +/-Inf, and OOB mode indices
    const int badModes[] = {-5, 0, 1, 2, 99};
    const float badDrives[] = {nanF, -infF, infF, -1e9f, 1e9f, 0.0f};
    for (int m : badModes) {
        for (float d : badDrives) {
            float g = vdl::referenceGain(m, d);
            if (!std::isfinite(g) || g <= 0.0f) {
                std::fprintf(stderr, "BAD_REF_GAIN m=%d g=%f\n", m, g);
                return 2;
            }
        }
    }

    // Voice::prepare with invalid sample rates
    const double badSrs[] = {nanD, 0.0, -48000.0, infD, -infD};
    for (double sr : badSrs) {
        vdl::Voice v;
        v.prepare(sr);
        if (!std::isfinite(v.hpR) || v.hpR < 0.0f || v.hpR >= 1.0f) {
            std::fprintf(stderr, "BAD_VOICE_HPR sr=%f hpR=%f\n", sr, v.hpR);
            return 3;
        }
    }

    // Engine::prepare + process with invalid sample rates
    for (double sr : badSrs) {
        vdl::Engine eng;
        eng.prepare(sr);
        if (!std::isfinite(eng.lastSr_) || eng.lastSr_ <= 0.0) {
            std::fprintf(stderr, "BAD_LAST_SR sr=%f lastSr=%f\n", sr, eng.lastSr_);
            return 4;
        }
        if (!std::isfinite(eng.drive.a) || eng.drive.a <= 0.0f || eng.drive.a >= 1.0f) {
            std::fprintf(stderr, "BAD_DRIVE_A sr=%f a=%f\n", sr, eng.drive.a);
            return 5;
        }
        if (!std::isfinite(eng.out.a) || eng.out.a <= 0.0f || eng.out.a >= 1.0f) {
            std::fprintf(stderr, "BAD_OUT_A sr=%f a=%f\n", sr, eng.out.a);
            return 6;
        }
        float bufL[64], bufR[64];
        for (int i = 0; i < 64; ++i) {
            bufL[i] = 0.25f * std::sin(0.1f * i);
            bufR[i] = -0.25f * std::cos(0.1f * i);
        }
        float* ch[2] = {bufL, bufR};
        vdl::Targets t;
        t.driveDb = nanF;
        t.outputDb = 0.0f;
        t.mode = 0;
        t.bypass = false;
        eng.process(ch, 2, 64, t);
        for (int i = 0; i < 64; ++i) {
            if (!std::isfinite(bufL[i]) || !std::isfinite(bufR[i])) {
                std::fprintf(stderr, "NON_FINITE_OUT i=%d\n", i);
                return 7;
            }
        }
    }
    return 0;
}
"""
        res = _compile_and_run_cpp(cpp, SAT_DIR / "source")
        self.assertEqual(
            res.returncode,
            0,
            f"C2-a ASan/UBSan check failed (rc={res.returncode}):\nstderr={res.stderr}\nstdout={res.stdout}",
        )

    def test_c2b_sat_bypass_bit_exact_and_nan_firewall(self) -> None:
        cpp = r"""
#include <cmath>
#include <cstdio>
#include <cstring>
#include <limits>
#include "DspCore.h"

int main() {
    constexpr int N = 512;
    vdl::Engine eng;
    eng.prepare(48000.0);
    vdl::Voice refL, refR;
    refL.prepare(48000.0);
    refR.prepare(48000.0);

    float inL[N], inR[N], expL[N], expR[N];
    for (int i = 0; i < N; ++i) {
        inL[i] = 0.43f * std::sin(2.0f * 3.14159265f * 440.0f * i / 48000.0f);
        inR[i] = 0.37f * std::cos(2.0f * 3.14159265f * 1000.0f * i / 48000.0f);
        expL[i] = refL.delayDry(inL[i]);
        expR[i] = refR.delayDry(inR[i]);
    }
    float* ch[2] = {inL, inR};
    vdl::Targets t;
    t.driveDb = 18.0f;
    t.outputDb = 6.0f;
    t.mode = 1;
    t.bypass = true;
    eng.process(ch, 2, N, t);

    int diffs = 0;
    for (int i = 0; i < N; ++i) {
        if (std::memcmp(&inL[i], &expL[i], sizeof(float)) != 0 ||
            std::memcmp(&inR[i], &expR[i], sizeof(float)) != 0) {
            ++diffs;
        }
    }
    if (diffs != 0) {
        std::fprintf(stderr, "BYPASS_NOT_BIT_EXACT diffs=%d\n", diffs);
        return 2;
    }

    // NaN firewall when bypassed: corrupt wet HPF state with NaN
    eng.voices[0].hpY = std::numeric_limits<float>::quiet_NaN();
    float sL[16], sR[16], eL[16], eR[16];
    for (int i = 0; i < 16; ++i) {
        sL[i] = 0.125f * (i + 1) / 16.0f;
        sR[i] = -0.125f * (i + 1) / 16.0f;
        eL[i] = refL.delayDry(sL[i]);
        eR[i] = refR.delayDry(sR[i]);
    }
    float* ch2[2] = {sL, sR};
    eng.process(ch2, 2, 16, t);
    for (int i = 0; i < 16; ++i) {
        if (!std::isfinite(sL[i]) || !std::isfinite(sR[i]) ||
            std::memcmp(&sL[i], &eL[i], sizeof(float)) != 0 ||
            std::memcmp(&sR[i], &eR[i], sizeof(float)) != 0) {
            std::fprintf(stderr, "BYPASS_NAN_LEAK i=%d val=%f\n", i, sL[i]);
            return 3;
        }
    }

    // NaN firewall when active: corrupted wet must not leak NaN to output
    t.bypass = false;
    eng.voices[0].hpY = std::numeric_limits<float>::quiet_NaN();
    float aL[16]{0.2f}, aR[16]{0.2f};
    float* ch3[2] = {aL, aR};
    eng.process(ch3, 2, 16, t);
    for (int i = 0; i < 16; ++i) {
        if (!std::isfinite(aL[i]) || !std::isfinite(aR[i])) {
            std::fprintf(stderr, "ACTIVE_NAN_LEAK i=%d\n", i);
            return 4;
        }
    }
    return 0;
}
"""
        res = _compile_and_run_cpp(cpp, SAT_DIR / "source")
        self.assertEqual(
            res.returncode,
            0,
            f"C2-b bypass/NaN check failed (rc={res.returncode}):\nstderr={res.stderr}\nstdout={res.stdout}",
        )

        # Verify FILES_SHA256.json is synced with source/DspCore.h
        sha_map = json.loads((SAT_DIR / "FILES_SHA256.json").read_text(encoding="utf-8"))
        actual_sha = hashlib.sha256((SAT_DIR / "source" / "DspCore.h").read_bytes()).hexdigest()
        self.assertEqual(sha_map.get("source/DspCore.h"), actual_sha)

    def test_c5b_make_slim_excludes_rd_prefix(self) -> None:
        make_slim = GMK_DIR / "make_slim.py"
        with tempfile.TemporaryDirectory(prefix="wave1_b_slim_") as td:
            out_zip = Path(td) / "slim.zip"
            proc = subprocess.run(
                [sys.executable, "-I", str(make_slim), "--out", str(out_zip)],
                cwd=GMK_DIR,
                capture_output=True,
                text=True,
                check=False,
                timeout=60,
            )
            self.assertEqual(proc.returncode, 0, f"make_slim.py failed:\n{proc.stderr}\n{proc.stdout}")
            with zipfile.ZipFile(out_zip, "r") as zf:
                rd_entries = [n for n in zf.namelist() if n.startswith("gear-mod-kit/rd/")]
            self.assertEqual(rd_entries, [], f"Expected 0 rd/ entries in slim zip, found {len(rd_entries)}")

    def test_c5a_kit_largefile_sync_workflow_hardening(self) -> None:
        script = _extract_workflow_patch_script()
        if "ALLOWED_MODES" not in script:
            self.skipTest("C5-a workflow patch pending human push (HTTP 403 workflow scope; see Bus #272 [WORKFLOW-SCOPE-BLOCKED])")

        # Positive case: valid regular text patch inside gearmodkit/kit/
        good_patch = (
            "diff --git a/gearmodkit/kit/README.md b/gearmodkit/kit/README.md\n"
            "index 2f1d6b8..a4d8e5f 100644\n"
            "--- a/gearmodkit/kit/README.md\n"
            "+++ b/gearmodkit/kit/README.md\n"
            "@@ -1,2 +1,3 @@\n"
            " line1\n"
            " line2\n"
            "+line3\n"
        )
        ok = _run_workflow_validator_in_tmp_repo(script, good_patch)
        self.assertEqual(ok.returncode, 0, f"Valid kit patch was rejected:\n{ok.stderr}\n{ok.stdout}")

        # Negative 1: symlink creation (new file mode 120000) inside gearmodkit/kit/
        symlink_patch = (
            "diff --git a/gearmodkit/kit/evil_link b/gearmodkit/kit/evil_link\n"
            "new file mode 120000\n"
            "index 0000000..1111111\n"
            "--- /dev/null\n"
            "+++ b/gearmodkit/kit/evil_link\n"
            "@@ -0,0 +1 @@\n"
            "+/etc/passwd\n"
            "\\ No newline at end of file\n"
        )
        res_sym = _run_workflow_validator_in_tmp_repo(script, symlink_patch)
        self.assertNotEqual(res_sym.returncode, 0, "Symlink patch (mode 120000) was NOT rejected")

        # Negative 2: pure rename outside gearmodkit/kit/ paired with a valid hunk
        rename_patch = (
            good_patch
            + "diff --git a/gearmodkit/kit/README.md b/outside.txt\n"
            + "similarity index 100%\n"
            + "rename from gearmodkit/kit/README.md\n"
            + "rename to outside.txt\n"
        )
        res_ren = _run_workflow_validator_in_tmp_repo(script, rename_patch)
        self.assertNotEqual(res_ren.returncode, 0, "Rename escape patch was NOT rejected")

        # Negative 3: copy escape outside gearmodkit/kit/
        copy_patch = (
            good_patch
            + "diff --git a/gearmodkit/kit/README.md b/outside_copy.txt\n"
            + "similarity index 100%\n"
            + "copy from gearmodkit/kit/README.md\n"
            + "copy to outside_copy.txt\n"
        )
        res_copy = _run_workflow_validator_in_tmp_repo(script, copy_patch)
        self.assertNotEqual(res_copy.returncode, 0, "Copy escape patch was NOT rejected")

        # Negative 4: path traversal with ..
        trav_patch = (
            "diff --git a/gearmodkit/kit/../escape.txt b/gearmodkit/kit/../escape.txt\n"
            "new file mode 100644\n"
            "--- /dev/null\n"
            "+++ b/gearmodkit/kit/../escape.txt\n"
            "@@ -0,0 +1 @@\n"
            "+pwned\n"
        )
        res_trav = _run_workflow_validator_in_tmp_repo(script, trav_patch)
        self.assertNotEqual(res_trav.returncode, 0, "Path traversal patch was NOT rejected")

        # Negative 5: GIT binary patch
        bin_patch = (
            "diff --git a/gearmodkit/kit/bin.dat b/gearmodkit/kit/bin.dat\n"
            "new file mode 100644\n"
            "index 0000000..e69de29\n"
            "GIT binary patch\n"
            "literal 0\n"
            "HcmV?d00001\n\n"
        )
        res_bin = _run_workflow_validator_in_tmp_repo(script, bin_patch)
        self.assertNotEqual(res_bin.returncode, 0, "Binary patch was NOT rejected")

        # Negative 6: gitlink/submodule mode 160000
        gitlink_patch = (
            "diff --git a/gearmodkit/kit/sub b/gearmodkit/kit/sub\n"
            "new file mode 160000\n"
            "index 0000000..1111111\n"
            "--- /dev/null\n"
            "+++ b/gearmodkit/kit/sub\n"
            "@@ -0,0 +1 @@\n"
            "+Subproject commit 1111111111111111111111111111111111111111\n"
        )
        res_gl = _run_workflow_validator_in_tmp_repo(script, gitlink_patch)
        self.assertNotEqual(res_gl.returncode, 0, "Gitlink (mode 160000) patch was NOT rejected")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
