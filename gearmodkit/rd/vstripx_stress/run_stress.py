#!/usr/bin/env python3
"""EC7: Orchestrator for V-STRIP X & DK Runtime Adversarial Stress-Test Harness.

Emits all available DK models into /tmp, compiles and runs:
  - Release (-O3 -Wall -Wextra -Werror + custom operator new/delete RT alloc guard)
  - ASan + UBSan + LSan (-fsanitize=address,undefined)
  - TSan (-fsanitize=thread, --mode threads4, wrapped in setarch -R when available)

Stdlib-only. Never modifies repo files or writes binaries into the repo.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
HARNESS_CPP = HERE / "stress_harness.cpp"
TEMPLATES_DIR = REPO / "gearmodkit" / "kit" / "templates"
GMK_PY = REPO / "gearmodkit" / "kit" / "tools" / "gmk.py"
EMIT_ROOT = Path("/tmp/vstripx_emit")
BIN_ROOT = Path("/tmp/vstripx_bins")

# Declarative manifest of all real DK models on feat/v1-kit-and-vstripx @ 9820aa93.
# To add future models (e.g. ua1176, vdlmu524_2koren), append a single dict entry here.
MODELS: list[dict[str, Any]] = [
    {
        "name": "ssl_gbus",
        "ns": "ssl_gbus",
        "header": str(REPO / "gearmodkit/evidence/exam_ssl_gbus/project/dsp/source/ssl_gbus_dk.h"),
        "emit": None,
    },
    {
        "name": "discrete_preamp",
        "ns": "discrete_preamp",
        "header": None,
        "emit": [
            "gearmodkit/fixtures/bridge_suite/discrete_preamp.net",
            "--models", "gearmodkit/kit/models/audio_std.lib",
            "--map", "gearmodkit/fixtures/bridge_suite/discrete_preamp_map.tsv",
            "--gnd", "0V,GND", "--in", "IN", "--out", "OUT",
            "--name", "discrete_preamp", "--config", "MAIN=",
        ],
    },
    {
        "name": "triode_12ax7",
        "ns": "triode_12ax7",
        "header": None,
        "emit": [
            "gearmodkit/fixtures/bridge_suite/triode_12ax7.net",
            "--models", "gearmodkit/fixtures/bridge_suite/models.lib",
            "--map", "gearmodkit/fixtures/bridge_suite/sync_map.tsv",
            "--gnd", "0V,GND", "--in", "IN", "--out", "OUT",
            "--name", "triode_12ax7", "--config", "MAIN=",
        ],
    },
    {
        "name": "ce_bjt",
        "ns": "ce_bjt",
        "header": None,
        "emit": [
            "gearmodkit/fixtures/bridge_suite/ce_bjt.net",
            "--models", "gearmodkit/fixtures/bridge_suite/models.lib",
            "--map", "gearmodkit/fixtures/bridge_suite/sync_map.tsv",
            "--gnd", "0V,GND", "--in", "IN", "--out", "OUT",
            "--name", "ce_bjt", "--config", "MAIN=",
        ],
    },
    {
        "name": "jfet_cs",
        "ns": "jfet_cs",
        "header": None,
        "emit": [
            "gearmodkit/fixtures/bridge_suite/jfet_cs.net",
            "--models", "gearmodkit/fixtures/bridge_suite/models.lib",
            "--map", "gearmodkit/fixtures/bridge_suite/sync_map.tsv",
            "--gnd", "0V,GND", "--in", "IN", "--out", "OUT",
            "--name", "jfet_cs", "--config", "MAIN=",
        ],
    },
    {
        "name": "opto_comp",
        "ns": "opto_comp",
        "header": None,
        "emit": [
            "gearmodkit/fixtures/bridge_suite/opto_comp.net",
            "--models", "gearmodkit/fixtures/bridge_suite/models.lib",
            "--map", "gearmodkit/fixtures/bridge_suite/sync_map.tsv",
            "--gnd", "0V,GND", "--in", "IN", "--out", "OUT",
            "--name", "opto_comp", "--config", "MAIN=",
        ],
    },
    {
        "name": "xfmr_amp",
        "ns": "xfmr_amp",
        "header": None,
        "emit": [
            "gearmodkit/fixtures/bridge_suite/xfmr_amp.net",
            "--models", "gearmodkit/fixtures/bridge_suite/models.lib",
            "--map", "gearmodkit/fixtures/bridge_suite/sync_map.tsv",
            "--gnd", "0V,GND", "--in", "IN", "--out", "SEC",
            "--name", "xfmr_amp", "--config", "MAIN=",
        ],
    },
    {
        "name": "vdl_jfetdi",
        "ns": "vdl_jfetdi",
        "header": None,
        "emit": [
            "gearmodkit/evidence/b5_jfetdi_20261216/VDL_JFETDI_R1.net",
            "--models", "gearmodkit/kit/models/audio_std.lib",
            "--map", "gearmodkit/evidence/b5_jfetdi_20261216/sync_map.tsv",
            "--gnd", "0V,GND", "--in", "IN", "--out", "OUT",
            "--name", "vdl_jfetdi", "--config", "LO=SW1=LO", "--config", "HI=SW1=HI",
        ],
    },
]


def emit_model(spec: dict[str, Any]) -> tuple[str | None, str]:
    if spec["header"]:
        p = Path(spec["header"])
        return (str(p), "") if p.is_file() else (None, f"missing header: {p}")
    outdir = EMIT_ROOT / spec["name"]
    hdr = outdir / f"{spec['name']}_dk.h"
    if hdr.is_file():
        return str(hdr), ""
    outdir.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-I", str(GMK_PY), "dk", "emit", *spec["emit"], "--outdir", str(outdir)]
    r = subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True, timeout=60)
    if r.returncode != 0 or not hdr.is_file():
        return None, (r.stdout + "\n" + r.stderr).strip()[:400]
    return str(hdr), ""


def compile_lane(
    spec: dict[str, Any], header: str, lane: str, extra_flags: list[str]
) -> tuple[Path | None, str]:
    BIN_ROOT.mkdir(parents=True, exist_ok=True)
    out_bin = BIN_ROOT / f"stress_{spec['name']}_{lane}"
    cmd = [
        "g++", "-std=c++17", "-Wall", "-Wextra", "-Werror",
        *extra_flags,
        f"-I{TEMPLATES_DIR}",
        f'-DMODEL_HEADER="{header}"',
        f"-DMODEL_NS={spec['ns']}",
        f'-DMODEL_NAME="{spec["name"]}"',
        str(HARNESS_CPP),
        "-o", str(out_bin),
        "-pthread",
    ]
    r = subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        return None, (r.stdout + "\n" + r.stderr).strip()[:600]
    return out_bin, ""


def run_bin(
    bin_path: Path, args: list[str], env_extra: dict[str, str] | None = None, use_setarch: bool = False
) -> tuple[int, str, str]:
    cmd = [str(bin_path), *args]
    if use_setarch and shutil.which("setarch"):
        cmd = ["setarch", platform.machine(), "-R", *cmd]
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    r = subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True, env=env, timeout=300)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def run_suite(selected: list[str] | None, skip_sanitizers: bool) -> dict[str, Any]:
    known = {m["name"] for m in MODELS}
    if selected is not None:
        unknown = sorted(set(selected) - known)
        if unknown:
            return {"pass": False, "count": 0, "models": [], "error": f"unknown model(s): {', '.join(unknown)}"}
        targets = [m for m in MODELS if m["name"] in selected]
    else:
        targets = list(MODELS)
    if not targets:
        return {"pass": False, "count": 0, "models": [], "error": "no models selected"}
    results: list[dict[str, Any]] = []
    overall_ok = True

    for spec in targets:
        name = spec["name"]
        entry: dict[str, Any] = {"name": name, "lanes": {}}
        hdr, err = emit_model(spec)
        if not hdr:
            entry["emit_error"] = err
            entry["pass"] = False
            overall_ok = False
            results.append(entry)
            continue
        entry["header"] = hdr

        # 1. Release lane (with RT alloc guard)
        rel_bin, cerr = compile_lane(spec, hdr, "rel", ["-O3"])
        if not rel_bin:
            entry["lanes"]["release"] = {"pass": False, "error": cerr}
            overall_ok = False
        else:
            rc, out, se = run_bin(rel_bin, ["--mode", "single", "--json"])
            data: dict[str, Any] = {}
            try:
                data = json.loads(out.splitlines()[-1]) if out else {}
            except json.JSONDecodeError:
                data = {"raw": out, "stderr": se}
            data["rc"] = rc
            data["pass"] = (rc == 0) and bool(data.get("pass", False))
            entry["lanes"]["release"] = data
            if not data["pass"]:
                overall_ok = False

        if not skip_sanitizers:
            # 2. ASan + UBSan + LSan lane
            asan_bin, cerr = compile_lane(
                spec, hdr, "asan",
                ["-O0", "-fsanitize=address,undefined", "-fno-omit-frame-pointer"],
            )
            if not asan_bin:
                entry["lanes"]["asan"] = {"pass": False, "error": cerr}
                overall_ok = False
            else:
                rc, out, se = run_bin(
                    asan_bin, ["--mode", "single", "--skip-bench", "--json"],
                    env_extra={"ASAN_OPTIONS": "detect_leaks=1:halt_on_error=1", "UBSAN_OPTIONS": "print_stacktrace=1:halt_on_error=1"},
                )
                entry["lanes"]["asan"] = {"rc": rc, "pass": rc == 0, "stderr": se[:300]}
                if rc != 0:
                    overall_ok = False

            # 3. TSan lane (4 concurrent threads)
            tsan_bin, cerr = compile_lane(
                spec, hdr, "tsan",
                ["-O1", "-fsanitize=thread", "-fno-omit-frame-pointer"],
            )
            if not tsan_bin:
                entry["lanes"]["tsan"] = {"pass": False, "error": cerr}
                overall_ok = False
            else:
                rc, out, se = run_bin(
                    tsan_bin, ["--mode", "threads4", "--json"],
                    env_extra={"TSAN_OPTIONS": "halt_on_error=1:second_deadlock_stack=1"},
                    use_setarch=True,
                )
                tdata: dict[str, Any] = {}
                try:
                    tdata = json.loads(out.splitlines()[-1]) if out else {}
                except json.JSONDecodeError:
                    tdata = {"raw": out}
                tdata["rc"] = rc
                tdata["stderr"] = se[:300]
                tdata["pass"] = (rc == 0) and bool(tdata.get("pass", False))
                entry["lanes"]["tsan"] = tdata
                if not tdata["pass"]:
                    overall_ok = False

        entry["pass"] = all(bool(v.get("pass", False)) for v in entry["lanes"].values())
        results.append(entry)

    return {"pass": overall_ok and len(results) > 0, "count": len(results), "models": results}


def print_table(report: dict[str, Any]) -> None:
    hdr = (
        f"{'Model':<16} {'Cfg/Pot':<8} {'S1(a/b/c dB)':<21} {'S2(nf/fl/spk)':<16} "
        f"{'S3(rt/blk dB)':<15} {'S4(nf/rec)':<12} {'S5(a/f)':<8} {'S6(flat/1k/15k2)':<22} {'ASan':<5} {'TSan':<5} {'OK'}"
    )
    print(hdr)
    print("-" * len(hdr))
    for m in report["models"]:
        rel = m["lanes"].get("release", {})
        if "s1" not in rel:
            print(f"{m['name']:<16} ERROR: {rel.get('error', m.get('emit_error', 'unknown'))}")
            continue
        s1, s2, s3, s4, s5, s6 = rel["s1"], rel["s2"], rel["s3"], rel["s4"], rel["s5"], rel["s6"]
        s1c = f"{s1['s1c_db']:.0f}" if s1["has_s1c"] else "-"
        s1s = f"{s1['s1a_db']:.0f}/{s1['s1b_db']:.0f}/{s1c}"
        s2s = f"{s2['non_finite']}/{s2['fails']}/{s2['spike_db']:+.1f}"
        s3s = f"{s3['rate_cycle_null_db']:.0f}/{s3['block_worst_null_db']:.0f}"
        s4s = f"{s4['non_finite']}/{s4['recovery_null_db']:.1f}"
        s5s = f"{s5['allocs']}/{s5['frees']}"
        s6s = f"{s6['flatness_ratio']:.2f}x/{s6['c1k_01']['us']:.2f}/{s6['c15k_20']['us']:.2f}"
        asan_s = "PASS" if m["lanes"].get("asan", {}).get("pass") else ("SKIP" if "asan" not in m["lanes"] else "FAIL")
        tsan_s = "PASS" if m["lanes"].get("tsan", {}).get("pass") else ("SKIP" if "tsan" not in m["lanes"] else "FAIL")
        ok_s = "PASS" if m["pass"] else "FAIL"
        cp = f"{rel['configs']}/{rel['pots']}"
        print(f"{m['name']:<16} {cp:<8} {s1s:<21} {s2s:<16} {s3s:<15} {s4s:<12} {s5s:<8} {s6s:<22} {asan_s:<5} {tsan_s:<5} {ok_s}")


def main() -> int:
    ap = argparse.ArgumentParser(description="EC7 DK runtime stress-test runner")
    ap.add_argument("--models", default="", help="Comma-separated subset of models")
    ap.add_argument("--skip-sanitizers", action="store_true", help="Run Release lane only")
    ap.add_argument("--json", action="store_true", help="Print JSON report")
    ap.add_argument("--json-out", default="", help="Write JSON report to path")
    args = ap.parse_args()

    selected = [x.strip() for x in args.models.split(",") if x.strip()] if args.models else None
    report = run_suite(selected, args.skip_sanitizers)
    if "error" in report:
        print(f"ERROR: {report['error']}", file=sys.stderr)
        return 2
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print_table(report)
        print(f"\nOVERALL: {'PASS' if report['pass'] else 'FAIL'} ({report['count']} models)")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
