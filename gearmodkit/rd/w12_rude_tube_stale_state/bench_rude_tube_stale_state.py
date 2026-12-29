#!/usr/bin/env python3
"""Deterministic runner for W12-T3 Rude Tube stale-state guard bench.

Compiles rude_tube_stale_state_bench.cpp strictly inside a TemporaryDirectory
with ASan/UBSan and -Wall -Wextra -Werror so zero binaries touch the worktree.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "rude_tube_stale_state_bench.cpp"

COMPILE_FLAGS = [
    "g++",
    "-std=c++17",
    "-O2",
    "-Wall",
    "-Wextra",
    "-Werror",
    "-fsanitize=address,undefined",
    f"-I{HERE}",
]


def run_bench(scenario: str = "all") -> dict:
    with tempfile.TemporaryDirectory(prefix="gmk_w12_t3_") as tmpdir:
        exe = Path(tmpdir) / "rude_tube_stale_state_bench"
        compile_cmd = [*COMPILE_FLAGS, str(SRC), "-o", str(exe)]
        c = subprocess.run(
            compile_cmd,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if c.returncode != 0:
            return {
                "compile_ok": False,
                "compile_rc": c.returncode,
                "compile_stderr": c.stderr,
                "sanitizers": "address,undefined",
                "overall_pass": False,
                "scenarios": {},
            }

        run_cmd = [str(exe), "--scenario", scenario, "--json"]
        r = subprocess.run(
            run_cmd,
            capture_output=True,
            text=True,
            timeout=60,
        )
        payload = json.loads(r.stdout) if r.stdout.strip().startswith("{") else {}
        payload["compile_ok"] = True
        payload["compile_rc"] = c.returncode
        payload["run_rc"] = r.returncode
        payload["sanitizers"] = "address,undefined"
        if r.stderr:
            payload["stderr"] = r.stderr
        return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run W12-T3 Rude Tube stale-state guard bench.")
    parser.add_argument("--scenario", default="all", help="Scenario name or 'all'.")
    parser.add_argument("--json", action="store_true", help="Print JSON output.")
    args = parser.parse_args(argv)

    result = run_bench(scenario=args.scenario)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"compile_ok={result.get('compile_ok')} sanitizers={result.get('sanitizers')}")
        print(f"overall_pass={result.get('overall_pass')}")
        for name, data in result.get("scenarios", {}).items():
            ndb = "-inf" if data.get("is_neg_inf") else data.get("null_db")
            print(f"  {name}: max_abs_diff={data.get('max_abs_diff')} null_db={ndb} passed={data.get('passed')}")
        for name, data in result.get("single_fault_probes", {}).items():
            ndb = "-inf" if data.get("is_neg_inf") else data.get("null_db")
            print(f"  [probe] {name}: max_abs_diff={data.get('max_abs_diff')} null_db={ndb}")
    return 0 if result.get("compile_ok") and result.get("overall_pass") and result.get("run_rc") == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
