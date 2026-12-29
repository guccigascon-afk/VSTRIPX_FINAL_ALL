#!/usr/bin/env python3
"""Live ngspice verification bench for W9-T1 12BH7A & 6AQ5A Koren models.

Runs strictly inside tempfile.TemporaryDirectory(); zero repo writes.
Supports --json and --mutate <MUTATION_NAME>.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
DEFAULT_LIB = HERE / "models_w9_tubes.lib"

MUTATIONS = (
    "MUTATE_12BH7A_MU",
    "MUTATE_6AQ5A_KG1",
    "MUTATE_POLARITY_FLIP",
)


def _run_ngspice(netlist: str) -> str:
    with tempfile.TemporaryDirectory() as td:
        cir = Path(td) / "bench.cir"
        cir.write_text(netlist, encoding="utf-8")
        proc = subprocess.run(
            ["ngspice", "-b", str(cir)],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"ngspice failed (rc={proc.returncode}):\n{proc.stdout}\n{proc.stderr}"
            )
        return proc.stdout + "\n" + proc.stderr


def _parse_kv(output: str, key: str) -> float:
    m = re.search(rf"^\s*{re.escape(key)}\s*=\s*([+-]?[0-9.eE+-]+)", output, re.M)
    if not m:
        raise ValueError(f"Could not parse '{key}' from ngspice output:\n{output[:1000]}")
    return float(m.group(1))


def _load_mutated_lib(lib_path: Path, mutation: str | None) -> str:
    text = lib_path.read_text(encoding="utf-8")
    if mutation is None:
        return text
    if mutation == "MUTATE_12BH7A_MU":
        new_text, n = re.subn(
            r"(SUBCKT\s+12BH7A[^\n]*MU=)18\.1157",
            r"\g<1>9.0000",
            text,
        )
        if n != 1:
            raise RuntimeError("Failed to apply MUTATE_12BH7A_MU")
        return new_text
    if mutation == "MUTATE_6AQ5A_KG1":
        new_text, n = re.subn(
            r"(SUBCKT\s+6AQ5A\s+P\s+G2\s+G1\s+K[^\n]*KG1=)2190\.601",
            r"\g<1>4381.202",
            text,
        )
        if n != 1:
            raise RuntimeError("Failed to apply MUTATE_6AQ5A_KG1")
        return new_text
    if mutation == "MUTATE_POLARITY_FLIP":
        new_text, n = re.subn(
            r"(SUBCKT\s+12BH7A[\s\S]*?)BIP\s+P\s+K\s+I=",
            r"\g<1>BIP K P I=",
            text,
            count=1,
        )
        if n != 1:
            raise RuntimeError("Failed to apply MUTATE_POLARITY_FLIP")
        return new_text
    raise ValueError(f"Unknown mutation: {mutation}")


def _measure_triode(lib_text: str, subckt: str, vp: float, vg: float) -> dict[str, float]:
    dv = 0.05
    with tempfile.TemporaryDirectory() as td:
        lib_file = Path(td) / "m.lib"
        lib_file.write_text(lib_text, encoding="utf-8")
        cir = f"""* Triode DC + small-signal check for {subckt}
.include {lib_file}
VP  p 0 DC {vp}
VG  g 0 DC {vg}
X1  p g 0 {subckt}
.control
op
let c0 = -i(VP)
echo "ip0 = $&c0"
alter VG {vg + dv}
op
let cg_p = -i(VP)
echo "ip_gp = $&cg_p"
alter VG {vg - dv}
op
let cg_m = -i(VP)
echo "ip_gm = $&cg_m"
alter VG {vg}
alter VP {vp + dv}
op
let cp_p = -i(VP)
echo "ip_pp = $&cp_p"
alter VP {vp - dv}
op
let cp_m = -i(VP)
echo "ip_pm = $&cp_m"
quit 0
.endc
.end
"""
        out = _run_ngspice(cir)
    ip0 = _parse_kv(out, "ip0")
    ip_gp = _parse_kv(out, "ip_gp")
    ip_gm = _parse_kv(out, "ip_gm")
    ip_pp = _parse_kv(out, "ip_pp")
    ip_pm = _parse_kv(out, "ip_pm")
    gm = (ip_gp - ip_gm) / (2.0 * dv)
    gp = (ip_pp - ip_pm) / (2.0 * dv)
    rp = 1.0 / max(gp, 1e-12)
    mu = gm * rp
    return {
        "ip_ma": ip0 * 1e3,
        "gm_umho": gm * 1e6,
        "rp_ohm": rp,
        "mu": mu,
    }


def _measure_pentode(
    lib_text: str, subckt: str, vp: float, vg2: float, vg1: float
) -> dict[str, float]:
    dv = 0.05
    with tempfile.TemporaryDirectory() as td:
        lib_file = Path(td) / "m.lib"
        lib_file.write_text(lib_text, encoding="utf-8")
        cir = f"""* Pentode DC + small-signal check for {subckt}
.include {lib_file}
VP   p  0 DC {vp}
VG2  g2 0 DC {vg2}
VG1  g1 0 DC {vg1}
X1   p g2 g1 0 {subckt}
.control
op
let c0 = -i(VP)
let s0 = -i(VG2)
echo "ip0 = $&c0"
echo "ig20 = $&s0"
alter VG1 {vg1 + dv}
op
let cg_p = -i(VP)
echo "ip_gp = $&cg_p"
alter VG1 {vg1 - dv}
op
let cg_m = -i(VP)
echo "ip_gm = $&cg_m"
alter VG1 {vg1}
alter VP {vp + dv}
op
let cp_p = -i(VP)
echo "ip_pp = $&cp_p"
alter VP {vp - dv}
op
let cp_m = -i(VP)
echo "ip_pm = $&cp_m"
quit 0
.endc
.end
"""
        out = _run_ngspice(cir)
    ip0 = _parse_kv(out, "ip0")
    ig20 = _parse_kv(out, "ig20")
    ip_gp = _parse_kv(out, "ip_gp")
    ip_gm = _parse_kv(out, "ip_gm")
    ip_pp = _parse_kv(out, "ip_pp")
    ip_pm = _parse_kv(out, "ip_pm")
    gm = (ip_gp - ip_gm) / (2.0 * dv)
    gp = (ip_pp - ip_pm) / (2.0 * dv)
    rp = 1.0 / max(gp, 1e-12)
    return {
        "ip_ma": ip0 * 1e3,
        "ig2_ma": ig20 * 1e3,
        "gm_umho": gm * 1e6,
        "rp_ohm": rp,
    }


def _sweep_monotonic_triode(lib_text: str, subckt: str, vg: float) -> list[float]:
    vps = [50.0, 100.0, 150.0, 200.0, 250.0, 300.0]
    ips = [_measure_triode(lib_text, subckt, vp, vg)["ip_ma"] for vp in vps]
    return ips


def _sweep_monotonic_pentode(
    lib_text: str, subckt: str, vg2: float, vg1: float
) -> list[float]:
    vps = [50.0, 100.0, 150.0, 200.0, 250.0]
    ips = [_measure_pentode(lib_text, subckt, vp, vg2, vg1)["ip_ma"] for vp in vps]
    return ips


def run_bench(
    lib_path: Path = DEFAULT_LIB,
    mutation: str | None = None,
) -> dict[str, Any]:
    lib_text = _load_mutated_lib(lib_path, mutation)
    m_12bh7a_p = _measure_triode(lib_text, "12BH7A", 250.0, -10.5)
    m_12bh7a_s = _measure_triode(lib_text, "12BH7A", 250.0, -14.0)
    m_12bh7a_c = _measure_triode(lib_text, "12BH7A", 250.0, -23.0)
    m_6aq5a_250 = _measure_pentode(lib_text, "6AQ5A", 250.0, 250.0, -12.5)
    m_6aq5a_180 = _measure_pentode(lib_text, "6AQ5A", 180.0, 180.0, -8.5)
    m_6aq5a_pp = _measure_pentode(lib_text, "6AQ5A", 250.0, 250.0, -15.0)
    m_6aq5at = _measure_triode(lib_text, "6AQ5A_TRIODE", 250.0, -12.5)

    sw_12bh7a = _sweep_monotonic_triode(lib_text, "12BH7A", -10.5)
    sw_6aq5a = _sweep_monotonic_pentode(lib_text, "6AQ5A", 250.0, -12.5)

    return {
        "mutation": mutation,
        "12bh7a_250_m10p5": m_12bh7a_p,
        "12bh7a_250_m14p0": m_12bh7a_s,
        "12bh7a_250_m23p0": m_12bh7a_c,
        "12bh7a_sweep_ma": sw_12bh7a,
        "6aq5a_250_250_m12p5": m_6aq5a_250,
        "6aq5a_180_180_m8p5": m_6aq5a_180,
        "6aq5a_250_250_m15p0_pp1": m_6aq5a_pp,
        "6aq5a_sweep_ma": sw_6aq5a,
        "6aq5a_triode_250_m12p5": m_6aq5at,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument("--mutate", choices=MUTATIONS, default=None)
    parser.add_argument("--lib", type=Path, default=DEFAULT_LIB)
    args = parser.parse_args(argv)

    data = run_bench(lib_path=args.lib, mutation=args.mutate)
    if args.json:
        print(json.dumps(data, indent=2))
    else:
        p = data["12bh7a_250_m10p5"]
        q = data["6aq5a_250_250_m12p5"]
        t = data["6aq5a_triode_250_m12p5"]
        print(f"mutation={data['mutation']}")
        print(
            f"12BH7A (250/-10.5): Ip={p['ip_ma']:.4f} mA, "
            f"gm={p['gm_umho']:.1f} uS, rp={p['rp_ohm']:.1f} ohm, mu={p['mu']:.3f}"
        )
        print(
            f"6AQ5A  (250/250/-12.5): Ip={q['ip_ma']:.4f} mA, "
            f"Ig2={q['ig2_ma']:.4f} mA, gm={q['gm_umho']:.1f} uS, rp={q['rp_ohm']:.1f} ohm"
        )
        print(
            f"6AQ5A_TRIODE (250/-12.5): Ip={t['ip_ma']:.4f} mA, "
            f"gm={t['gm_umho']:.1f} uS, rp={t['rp_ohm']:.1f} ohm, mu={t['mu']:.3f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
