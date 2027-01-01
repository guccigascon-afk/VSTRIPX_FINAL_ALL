#!/usr/bin/env python3
"""Portable S1-S6 DK Runtime Adversarial Stress-Test Runner.

Compiles and runs dk_stress_harness.cpp inside a temporary directory against
either a pre-emitted *_dk.h header or a netlist emitted on the fly via gmk.py.
Pure Python stdlib only. Exit 0 on PASS, 1 on FAIL, 2 on usage/input error.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any

HERE = Path(__file__).resolve().parent
KIT_DIR = HERE.parents[1]
GMK_PY = KIT_DIR / "tools" / "gmk.py"
TEMPLATES_DIR = KIT_DIR / "templates"
DEFAULT_HARNESS_CPP = HERE / "dk_stress_harness.cpp"

_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


def _find_compiler() -> tuple[str | None, str | None]:
    """Return (kind, exe) for available C++17 compiler ('posix'|'msvc')."""
    for name in ("g++", "clang++"):
        exe = shutil.which(name)
        if exe:
            return ("posix", exe)
    cl_exe = shutil.which("cl")
    if cl_exe:
        return ("msvc", cl_exe)
    return (None, None)


def _probe_sanitizer(kind: str, compiler: str, work: Path, flags: list[str], tag: str) -> bool:
    """Return True if compiler and runtime support the given sanitizer flags."""
    if kind != "posix":
        return False
    src = work / f"probe_{tag}.cpp"
    exe = work / f"probe_{tag}"
    src.write_text("int main() { return 0; }\n", encoding="utf-8")
    cmd = [compiler, "-std=c++17", *flags, str(src), "-o", str(exe)]
    try:
        comp = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return comp.returncode == 0 and exe.is_file()


def _emit_model(args: argparse.Namespace, work: Path) -> tuple[Path | None, str, str, str]:
    """Emit netlist via gmk.py dk emit. Returns (header_path, ns, name, err)."""
    if not GMK_PY.is_file():
        return None, "", "", f"gmk.py not found: {GMK_PY}"
    net_p = Path(args.net).resolve()
    models_p = Path(args.models).resolve()
    map_p = Path(args.map).resolve()
    for label, p in (("--net", net_p), ("--models", models_p), ("--map", map_p)):
        if not p.is_file():
            return None, "", "", f"missing {label} file: {p}"
    name = args.name or net_p.stem
    ns = args.ns or re.sub(r"[^A-Za-z0-9_]", "_", name)
    if not _IDENT_RE.match(ns):
        return None, "", "", f"invalid C++ namespace identifier: {ns!r}"
    if not _SAFE_NAME_RE.match(name):
        return None, "", "", f"invalid model name: {name!r}"
    outdir = work / "emit"
    outdir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable, "-I", str(GMK_PY), "dk", "emit",
        str(net_p),
        "--models", str(models_p),
        "--map", str(map_p),
        "--gnd", args.gnd,
        "--in", args.in_node,
        "--out", args.out_node,
        "--name", ns,
        "--outdir", str(outdir),
    ]
    for cfg in args.config:
        cmd.extend(["--config", cfg])
    try:
        r = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return None, "", "", f"dk emit failed to launch: {exc}"
    hdr = outdir / f"{ns}_dk.h"
    if r.returncode != 0 or not hdr.is_file():
        detail = (r.stdout + "\n" + r.stderr).strip()[:600]
        return None, "", "", f"dk emit failed (rc={r.returncode}): {detail}"
    return hdr, ns, name, ""


def _compile_lane(
    kind: str,
    compiler: str,
    harness_cpp: Path,
    header: Path,
    ns: str,
    model_name: str,
    work: Path,
    lane: str,
    posix_flags: list[str],
    msvc_flags: list[str],
) -> tuple[Path | None, str]:
    """Compile one harness lane into work directory."""
    hdr_posix = header.resolve().as_posix()
    inc_dir = str(TEMPLATES_DIR)
    if kind == "msvc":
        out_bin = work / f"dk_stress_{lane}.exe"
        obj_file = work / f"dk_stress_{lane}.obj"
        cmd = [
            compiler, "/nologo", "/std:c++17", "/W4", "/WX", "/EHsc",
            *msvc_flags,
            f"/I{inc_dir}",
            f'/DMODEL_HEADER="{hdr_posix}"',
            f"/DMODEL_NS={ns}",
            f'/DMODEL_NAME="{model_name}"',
            str(harness_cpp),
            f"/Fo:{obj_file}",
            f"/Fe:{out_bin}",
        ]
    else:
        out_bin = work / f"dk_stress_{lane}"
        cmd = [
            compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror",
            *posix_flags,
            f"-I{inc_dir}",
            f'-DMODEL_HEADER="{hdr_posix}"',
            f"-DMODEL_NS={ns}",
            f'-DMODEL_NAME="{model_name}"',
            str(harness_cpp),
            "-o", str(out_bin),
            "-pthread",
        ]
    try:
        comp = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return None, str(exc)
    if comp.returncode != 0 or not out_bin.is_file():
        return None, (comp.stdout + "\n" + comp.stderr).strip()[:1200]
    return out_bin, ""


def _run_bin(
    bin_path: Path,
    run_args: list[str],
    env_extra: dict[str, str] | None = None,
    use_setarch: bool = False,
) -> tuple[int, str, str]:
    cmd = [str(bin_path), *run_args]
    if use_setarch and os.name != "nt" and shutil.which("setarch"):
        cmd = ["setarch", platform.machine(), "-R", *cmd]
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    try:
        r = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=180,
        )
        return r.returncode, r.stdout.strip(), r.stderr.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "", str(exc)


def _parse_json_line(out: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    if not lines:
        return {}
    try:
        val = json.loads(lines[-1])
        return val if isinstance(val, dict) else {}
    except json.JSONDecodeError:
        return {}


def _run_release_lane(
    kind: str,
    compiler: str,
    harness_cpp: Path,
    header: Path,
    ns: str,
    model_name: str,
    work: Path,
    sr: float,
    skip_bench: bool,
    bench_samples: int,
    opt_level: int = 2,
) -> dict[str, Any]:
    posix_opt = f"-O{opt_level}"
    msvc_opt = {0: "/Od", 1: "/O1", 2: "/O2"}.get(opt_level, "/O2")
    out_bin, cerr = _compile_lane(
        kind, compiler, harness_cpp, header, ns, model_name, work,
        "release", [posix_opt], [msvc_opt],
    )
    if out_bin is None:
        return {"compile_ok": False, "rc": 1, "pass": False, "error": cerr}
    run_args = ["--mode", "single", "--json", "--sr", str(sr)]
    if skip_bench:
        run_args.append("--skip-bench")
    if bench_samples > 0:
        run_args.extend(["--bench-samples", str(bench_samples)])
    rc, out, se = _run_bin(out_bin, run_args)
    data = _parse_json_line(out)
    data["compile_ok"] = True
    data["rc"] = rc
    data["pass"] = (rc == 0) and bool(data.get("pass", False))
    if se:
        data["stderr"] = se[:400]
    if not data.get("model"):
        data["raw"] = out[:400]
    return data


def _run_asan_ubsan_lane(
    kind: str,
    compiler: str,
    harness_cpp: Path,
    header: Path,
    ns: str,
    model_name: str,
    work: Path,
    sr: float,
) -> dict[str, Any]:
    san_flags = ["-O0", "-fsanitize=address,undefined", "-fno-omit-frame-pointer"]
    if not _probe_sanitizer(kind, compiler, work, san_flags, "asan"):
        return {
            "skipped": True,
            "compile_ok": False,
            "pass": False,
            "reason": "ASan/UBSan runtime not available",
        }
    out_bin, cerr = _compile_lane(
        kind, compiler, harness_cpp, header, ns, model_name, work,
        "asan_ubsan", san_flags, [],
    )
    if out_bin is None:
        return {"compile_ok": False, "rc": 1, "pass": False, "error": cerr}
    rc, out, se = _run_bin(
        out_bin,
        ["--mode", "single", "--skip-bench", "--json", "--sr", str(sr)],
        env_extra={
            "ASAN_OPTIONS": "detect_leaks=1:halt_on_error=1",
            "UBSAN_OPTIONS": "print_stacktrace=1:halt_on_error=1",
        },
    )
    data = _parse_json_line(out)
    data["compile_ok"] = True
    data["rc"] = rc
    data["pass"] = (rc == 0) and bool(data.get("pass", False))
    if se:
        data["stderr"] = se[:400]
    return data


def _run_tsan_lane(
    kind: str,
    compiler: str,
    harness_cpp: Path,
    header: Path,
    ns: str,
    model_name: str,
    work: Path,
    sr: float,
) -> dict[str, Any]:
    tsan_flags = ["-O0", "-fsanitize=thread", "-fno-omit-frame-pointer"]
    if not _probe_sanitizer(kind, compiler, work, tsan_flags, "tsan"):
        return {
            "skipped": True,
            "compile_ok": False,
            "pass": False,
            "reason": "TSan runtime not available",
        }
    out_bin, cerr = _compile_lane(
        kind, compiler, harness_cpp, header, ns, model_name, work,
        "tsan", tsan_flags, [],
    )
    if out_bin is None:
        return {"compile_ok": False, "rc": 1, "pass": False, "error": cerr}
    rc, out, se = _run_bin(
        out_bin,
        ["--tsan", "--json", "--sr", str(sr)],
        env_extra={"TSAN_OPTIONS": "halt_on_error=1:second_deadlock_stack=1"},
        use_setarch=True,
    )
    data = _parse_json_line(out)
    data["compile_ok"] = True
    data["rc"] = rc
    data["pass"] = (rc == 0) and bool(data.get("pass", False))
    if se:
        data["stderr"] = se[:400]
    return data


def _print_summary(report: dict[str, Any]) -> None:
    model = report.get("model", "?")
    lanes = report.get("lanes", {})
    rel = lanes.get("release", {})
    if not rel.get("compile_ok"):
        print(f"[{model}] FAIL compile: {rel.get('error', 'unknown')}")
        return
    s1 = rel.get("s1", {})
    s2 = rel.get("s2", {})
    s3 = rel.get("s3", {})
    s4 = rel.get("s4", {})
    s5 = rel.get("s5", {})
    s6 = rel.get("s6", {})
    s1c = f"{s1.get('s1c_db', 0.0):.0f}" if s1.get("has_s1c") else "-"
    print(
        f"[{model}] {'PASS' if report.get('pass') else 'FAIL'} "
        f"| S1:{'P' if s1.get('pass') else 'F'}({s1.get('s1a_db', 0.0):.0f}/{s1.get('s1b_db', 0.0):.0f}/{s1c}dB) "
        f"S2:{'P' if s2.get('pass') else 'F'}(nf={s2.get('non_finite', -1)},fl={s2.get('fails', -1)}) "
        f"S3:{'P' if s3.get('pass') else 'F'}(rt={s3.get('rate_cycle_null_db', 0.0):.0f},blk={s3.get('block_worst_null_db', 0.0):.0f}dB) "
        f"S4:{'P' if s4.get('pass') else 'F'}(nf={s4.get('non_finite', -1)}) "
        f"S5:{'P' if s5.get('pass') else 'F'}(a={s5.get('allocs', -1)},f={s5.get('frees', -1)}) "
        f"S6:flat={s6.get('flatness_ratio', 0.0):.2f}x"
    )
    for lname in ("asan_ubsan", "tsan"):
        if lname in lanes:
            lv = lanes[lname]
            if lv.get("skipped"):
                print(f"  {lname}: SKIP ({lv.get('reason', '')})")
            else:
                print(f"  {lname}: {'PASS' if lv.get('pass') else 'FAIL'} (rc={lv.get('rc', -1)})")


def _build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Portable S1-S6 DK runtime adversarial stress-test runner"
    )
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--header", default="", help="Path to pre-emitted *_dk.h header")
    mode.add_argument("--net", default="", help="Path to netlist to emit on the fly via gmk.py dk emit")

    ap.add_argument("--ns", default="", help="C++ namespace inside *_dk.h (required with --header)")
    ap.add_argument("--name", default="", help="Display name for model")

    ap.add_argument("--models", default="", help="SPICE model library (required with --net)")
    ap.add_argument("--map", default="", help="sync_map.tsv path (required with --net)")
    ap.add_argument("--in", dest="in_node", default="", help="Input node (required with --net)")
    ap.add_argument("--out", dest="out_node", default="", help="Output node (required with --net)")
    ap.add_argument("--gnd", default="", help="Ground nodes comma list (required with --net)")
    ap.add_argument("--config", action="append", default=[], help="Config entry NAME=KEY=VAL (repeatable, required with --net)")

    ap.add_argument("--harness", default="", help="Override path to dk_stress_harness.cpp")
    ap.add_argument("--sanitizers", action="store_true", help="Also run ASan/UBSan and TSan lanes")
    ap.add_argument("--opt", type=int, choices=(0, 1, 2), default=2, help="Release lane optimization level (default: 2)")
    ap.add_argument("--sr", type=float, default=48000.0, help="Nominal sample rate (default: 48000.0)")
    ap.add_argument("--skip-bench", action="store_true", help="Skip S6 CPU flatness benchmark")
    ap.add_argument("--bench-samples", type=int, default=0, help="Override S6 sample count per case")
    ap.add_argument("--json", action="store_true", help="Emit JSON report to stdout")
    return ap


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    ap = _build_parser()
    try:
        args = ap.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    if not TEMPLATES_DIR.is_dir():
        print(f"ERROR: templates directory not found: {TEMPLATES_DIR}", file=sys.stderr)
        return 2

    harness_cpp = Path(args.harness).resolve() if args.harness else DEFAULT_HARNESS_CPP
    if not harness_cpp.is_file():
        print(f"ERROR: harness source not found: {harness_cpp}", file=sys.stderr)
        return 2

    if args.header:
        if not args.ns:
            print("ERROR: --ns is required when using --header", file=sys.stderr)
            return 2
        if not _IDENT_RE.match(args.ns):
            print(f"ERROR: invalid C++ namespace identifier: {args.ns!r}", file=sys.stderr)
            return 2
        header_path = Path(args.header).resolve()
        if not header_path.is_file():
            print(f"ERROR: header file not found: {header_path}", file=sys.stderr)
            return 2
        ns = args.ns
        model_name = args.name or args.ns
        if not _SAFE_NAME_RE.match(model_name):
            print(f"ERROR: invalid model name: {model_name!r}", file=sys.stderr)
            return 2
    else:
        missing = [
            flag for flag, val in (
                ("--models", args.models),
                ("--map", args.map),
                ("--in", args.in_node),
                ("--out", args.out_node),
                ("--gnd", args.gnd),
            ) if not val
        ]
        if not args.config:
            missing.append("--config")
        if missing:
            print(f"ERROR: missing required flag(s) with --net: {', '.join(missing)}", file=sys.stderr)
            return 2
        header_path = None
        ns = ""
        model_name = ""

    kind, compiler = _find_compiler()
    if kind is None or compiler is None:
        print("ERROR: no C++17 compiler found (g++, clang++, or cl)", file=sys.stderr)
        return 2

    if not math.isfinite(args.sr) or not (args.sr > 0.0):
        print(f"ERROR: invalid sample rate: {args.sr}", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory(prefix="gmk_dk_stress_") as td:
        work = Path(td)
        if header_path is None:
            header_path, ns, model_name, err = _emit_model(args, work)
            if header_path is None:
                print(f"ERROR: {err}", file=sys.stderr)
                return 2

        lanes: dict[str, Any] = {}
        if args.sanitizers:
            with ThreadPoolExecutor(max_workers=3) as pool:
                fut_rel = pool.submit(
                    _run_release_lane,
                    kind, compiler, harness_cpp, header_path, ns, model_name, work,
                    args.sr, args.skip_bench, args.bench_samples, args.opt,
                )
                fut_asan = pool.submit(
                    _run_asan_ubsan_lane,
                    kind, compiler, harness_cpp, header_path, ns, model_name, work, args.sr,
                )
                fut_tsan = pool.submit(
                    _run_tsan_lane,
                    kind, compiler, harness_cpp, header_path, ns, model_name, work, args.sr,
                )
                lanes["release"] = fut_rel.result()
                lanes["asan_ubsan"] = fut_asan.result()
                lanes["tsan"] = fut_tsan.result()
        else:
            lanes["release"] = _run_release_lane(
                kind, compiler, harness_cpp, header_path, ns, model_name, work,
                args.sr, args.skip_bench, args.bench_samples, args.opt,
            )

        overall_pass = all(bool(v.get("pass", False)) and not bool(v.get("skipped", False)) for v in lanes.values())
        report: dict[str, Any] = {
            "pass": overall_pass,
            "model": model_name,
            "compiler": Path(compiler).name,
            "lanes": lanes,
        }

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        _print_summary(report)
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
