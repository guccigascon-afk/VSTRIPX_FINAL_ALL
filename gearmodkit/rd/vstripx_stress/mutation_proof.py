#!/usr/bin/env python3
"""EC7 Gate 3: Mutation Proof for the V-STRIP X & DK Runtime Stress Harness.

Copies stress_harness.cpp and gmk_dk_runtime.h into a temporary directory under /tmp,
verifies clean baseline PASS (rc == 0), then injects 4 concrete mutants and verifies
4/4 KILLED (rc != 0). Never modifies any repository file.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
HARNESS_CPP = HERE / "stress_harness.cpp"
RUNTIME_H = REPO / "gearmodkit" / "kit" / "templates" / "gmk_dk_runtime.h"
MODEL_H = REPO / "gearmodkit" / "evidence" / "exam_ssl_gbus" / "project" / "dsp" / "source" / "ssl_gbus_dk.h"
MODEL_NS = "ssl_gbus"
MODEL_NAME = "ssl_gbus"


def compile_and_run(work: Path, tag: str, src_cpp: Path, inc_dir: Path) -> tuple[int, str]:
    out_bin = work / f"mut_{tag}"
    cmd = [
        "g++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror",
        f"-I{inc_dir}",
        f'-DMODEL_HEADER="{MODEL_H}"',
        f"-DMODEL_NS={MODEL_NS}",
        f'-DMODEL_NAME="{MODEL_NAME}"',
        str(src_cpp),
        "-o", str(out_bin),
        "-pthread",
    ]
    c = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if c.returncode != 0:
        return -99, f"COMPILE_FAIL: {(c.stdout + c.stderr).strip()[:300]}"
    r = subprocess.run([str(out_bin), "--mode", "single"], capture_output=True, text=True, timeout=180)
    return r.returncode, (r.stdout + r.stderr).strip()


def apply_mutation(text: str, target: str, replacement: str, label: str) -> str:
    if text.count(target) != 1:
        raise RuntimeError(f"Mutant {label}: expected exactly 1 match for anchor, got {text.count(target)}")
    return text.replace(target, replacement, 1)


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="vstripx_mut_"))
    try:
        base_cpp = HARNESS_CPP.read_text(encoding="utf-8")
        base_rt = RUNTIME_H.read_text(encoding="utf-8")

        def stage(tag: str, cpp_text: str, rt_text: str) -> tuple[int, str]:
            d = work / tag
            inc = d / "inc"
            inc.mkdir(parents=True, exist_ok=True)
            cpp_p = d / "stress_harness.cpp"
            rt_p = inc / "gmk_dk_runtime.h"
            cpp_p.write_text(cpp_text, encoding="utf-8")
            rt_p.write_text(rt_text, encoding="utf-8")
            return compile_and_run(d, tag, cpp_p, inc)

        # Clean baseline MUST PASS
        rc, out = stage("baseline", base_cpp, base_rt)
        print(f"[BASELINE] rc={rc} | {out}")
        if rc != 0:
            print("FAIL: clean baseline did not pass")
            return 1

        mutants: list[tuple[str, str, str, str]] = [
            (
                "M1_skip_s0_reset",
                "Forget to reset capacitor state s[0] in resetStatesToDC() -> S1 MUST FAIL",
                base_cpp,
                apply_mutation(
                    base_rt,
                    "        s = sdc;\n",
                    "        for (size_t i = 1; i < s.size(); ++i) s[i] = sdc[i];\n",
                    "M1",
                ),
            ),
            (
                "M2_rt_heap_alloc",
                "Inject new/delete inside S5 RT window -> S5 alloc guard MUST FAIL",
                apply_mutation(
                    base_cpp,
                    "    mL.resetStatesToDC();\n",
                    "    { double* leakp = new double(1.0); volatile std::uintptr_t sinkp = reinterpret_cast<std::uintptr_t>(leakp); (void)sinkp; delete leakp; }\n    mL.resetStatesToDC();\n",
                    "M2",
                ),
                base_rt,
            ),
            (
                "M3_nan_in_process",
                "Inject quiet_NaN() inside Model::process() -> S1/S2/S3/S4 MUST FAIL",
                base_cpp,
                apply_mutation(
                    base_rt,
                    "    double process(double u) noexcept {\n        if (tblOn) return tblProcess(u);\n",
                    "    double process(double u) noexcept {\n        if (samples == 500) return std::numeric_limits<double>::quiet_NaN();\n        if (tblOn) return tblProcess(u);\n",
                    "M3",
                ),
            ),
            (
                "M4_block_boundary_bug",
                "Perturb output at block boundary in S3 block-size loop -> S3 MUST FAIL",
                apply_mutation(
                    base_cpp,
                    "            for (std::size_t i = off; i < end; ++i) {\n                const double y = mBlk.process(sig[i]);\n",
                    "            for (std::size_t i = off; i < end; ++i) {\n                const double y = mBlk.process(sig[i]) + (i == off ? 1e-4 : 0.0);\n",
                    "M4",
                ),
                base_rt,
            ),
        ]

        killed = 0
        print("\nMutant                 Status  rc   Detail")
        print("-" * 96)
        for tag, desc, cpp_t, rt_t in mutants:
            mrc, mout = stage(tag, cpp_t, rt_t)
            is_killed = (mrc > 0)
            if is_killed:
                killed += 1
            status = "KILLED" if is_killed else "SURVIVED"
            print(f"{tag:<22} {status:<7} {mrc:<4} {mout[:70]}")

        print(f"\nMUTATION SCORE: {killed}/{len(mutants)} KILLED")
        return 0 if killed == len(mutants) else 1
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
