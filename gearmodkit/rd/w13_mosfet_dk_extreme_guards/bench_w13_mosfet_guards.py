#!/usr/bin/env python3
"""Runner for Wave 13 Task W13-T2: MOSFET DK extreme-double guard bench."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
BENCH_SRC = HERE / "mosfet_dk_extreme_bench.cpp"
HEADER_SRC = HERE / "mosfet_dk_extreme_guards.hpp"

COMPILE_FLAGS = [
    "-std=c++17",
    "-O2",
    "-Wall",
    "-Wextra",
    "-Werror",
    "-fno-omit-frame-pointer",
    "-fsanitize=address,undefined",
]


def _run_binary(binary: Path, args: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(binary), *args],
        capture_output=True,
        text=True,
        timeout=30,
        env=env,
        check=False,
    )


def run_bench() -> dict[str, Any]:
    if not BENCH_SRC.is_file() or not HEADER_SRC.is_file():
        return {
            "ok": False,
            "error": "missing source files",
            "baseline_rc": -1,
            "rt_allocs": -1,
            "mutations": {},
        }

    env = os.environ.copy()
    env.setdefault("ASAN_OPTIONS", "detect_leaks=1:abort_on_error=1")
    env.setdefault("UBSAN_OPTIONS", "print_stacktrace=1:halt_on_error=1")

    with tempfile.TemporaryDirectory() as td:
        binary = Path(td) / "mosfet_dk_extreme_bench"
        cmd = ["g++", *COMPILE_FLAGS, f"-I{HERE}", str(BENCH_SRC), "-o", str(binary)]
        comp = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
        lsan_enabled = True
        if comp.returncode != 0:
            return {
                "ok": False,
                "error": "compile failed",
                "compile_rc": comp.returncode,
                "stderr": comp.stderr.strip(),
                "compile_flags": COMPILE_FLAGS,
            }

        base = _run_binary(binary, ["--json"], env)
        if base.returncode != 0 and "LeakSanitizer" in base.stderr and "supported" in base.stderr:
            lsan_enabled = False
            env["ASAN_OPTIONS"] = "detect_leaks=0:abort_on_error=1"
            base = _run_binary(binary, ["--json"], env)

        base_json: dict[str, Any] = {}
        try:
            base_json = json.loads(base.stdout)
        except json.JSONDecodeError:
            base_json = {"parse_error": True, "raw_stdout": base.stdout.strip()}

        mutations: dict[str, dict[str, Any]] = {}
        killed = 0
        for mid in (1, 2, 3):
            mr = _run_binary(binary, ["--json", f"--mutate={mid}"], env)
            is_killed = mr.returncode != 0
            if is_killed:
                killed += 1
            mutations[str(mid)] = {
                "rc": mr.returncode,
                "killed": is_killed,
                "stderr": mr.stderr.strip()[:240],
            }

    rt_allocs = base_json.get("rt_allocs", -1)
    ok = (
        base.returncode == 0
        and rt_allocs == 0
        and base_json.get("ok") is True
        and killed == 3
    )
    return {
        "ok": ok,
        "compile_flags": COMPILE_FLAGS,
        "lsan_enabled": lsan_enabled,
        "baseline_rc": base.returncode,
        "baseline_stderr": base.stderr.strip()[:240],
        "baseline": base_json,
        "rt_allocs": rt_allocs,
        "mutations_killed": killed,
        "mutations_total": 3,
        "mutations": mutations,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run W13-T2 MOSFET DK extreme-double guard bench")
    parser.add_argument("--json", action="store_true", help="Emit JSON summary")
    args = parser.parse_args(argv)

    result = run_bench()
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(
            f"ok={result['ok']} baseline_rc={result.get('baseline_rc')} "
            f"rt_allocs={result.get('rt_allocs')} "
            f"mutations={result.get('mutations_killed', 0)}/{result.get('mutations_total', 3)}"
        )
        if not result["ok"]:
            if result.get("error"):
                print(f"error={result['error']}", file=sys.stderr)
            if result.get("stderr"):
                print(result["stderr"], file=sys.stderr)
            if result.get("baseline_stderr"):
                print(result["baseline_stderr"], file=sys.stderr)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
