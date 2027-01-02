"""Live ngspice DC/AC/sensitivity verifier for W8-T2 1176LN W2 device gaps."""
import csv
import json
import math
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_LIB = os.path.join(HERE, "models_1176_w8.lib")
DEFAULT_TSV = os.path.join(HERE, "device_gap_bounds.tsv")

EXPECTED_FIELDS = (
    "device",
    "param",
    "nominal",
    "min_bound",
    "max_bound",
    "unit",
    "status",
    "source_id",
    "source_url",
    "notes",
)
VALID_STATUSES = frozenset({"MEASURED_DATASHEET", "BOUND", "UNVERIFIED"})
REQUIRED_DEVICES = frozenset({"Q2N3707", "Q2N3707_LOW", "T1_O12_BOUND", "T2_5002_BOUND"})
BANNED_STATUS_TOKENS = ("PROXY", "PLACEHOLDER")


def load_bounds_tsv(path=DEFAULT_TSV):
    with open(path, "r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        return list(reader.fieldnames or ()), list(reader)


def validate_bounds_rows(rows, fieldnames=None):
    errors = []
    if fieldnames is not None and tuple(fieldnames) != EXPECTED_FIELDS:
        errors.append(f"Unexpected TSV header: {fieldnames}")
    if not rows:
        errors.append("Bounds TSV has zero rows")
        return errors

    seen_devices = set()
    seen_keys = set()
    for idx, row in enumerate(rows, start=2):
        dev = (row.get("device") or "").strip()
        param = (row.get("param") or "").strip()
        status = (row.get("status") or "").strip()
        src_id = (row.get("source_id") or "").strip()
        src_url = (row.get("source_url") or "").strip()

        if not dev or not param:
            errors.append(f"Line {idx}: empty device or param")
            continue
        key = (dev, param)
        if key in seen_keys:
            errors.append(f"Line {idx}: duplicate key {dev}.{param}")
        seen_keys.add(key)
        seen_devices.add(dev)

        if status not in VALID_STATUSES:
            errors.append(f"Line {idx}: invalid status {status!r} for {dev}.{param}")
        if any(tok in status.upper() for tok in BANNED_STATUS_TOKENS):
            errors.append(f"Line {idx}: banned status token in {status!r}")
        if not src_id:
            errors.append(f"Line {idx}: missing source_id for {dev}.{param}")
        if not src_url.startswith("https://"):
            errors.append(f"Line {idx}: source_url must be https:// for {dev}.{param}: {src_url!r}")

        try:
            nom = float(row["nominal"])
            lo = float(row["min_bound"])
            hi = float(row["max_bound"])
        except (KeyError, ValueError, TypeError):
            errors.append(f"Line {idx}: non-numeric nominal/min/max for {dev}.{param}")
            continue
        if not (lo <= nom <= hi):
            errors.append(f"Line {idx}: {dev}.{param} nominal {nom} outside [{lo}, {hi}]")

    missing = REQUIRED_DEVICES - seen_devices
    if missing:
        errors.append(f"Missing required devices: {sorted(missing)}")
    return errors


def validate_model_lib(lib_text):
    errors = []
    for name in ("Q2N3707", "Q2N3707_LOW"):
        m = re.search(rf"\.MODEL\s+{name}\s+NPN\((.*?)\)", lib_text, re.S | re.I)
        if not m:
            errors.append(f"Missing .MODEL {name} NPN")
            continue
        body = m.group(1)
        bm = re.search(r"\bBF\s*=\s*([0-9.eE+-]+)", body, re.I)
        if not bm:
            errors.append(f"Missing BF in {name}")
            continue
        bf = float(bm.group(1))
        if name == "Q2N3707" and not (100.0 <= bf <= 600.0):
            errors.append(f"{name} BF={bf} out of plausible datasheet/Process-07 range [100, 600]")
        if name == "Q2N3707_LOW" and not (100.0 <= bf < 250.0):
            errors.append(f"{name} BF={bf} violates R-10743 Q5 bound [100, 250)")

    for name in ("T1_O12_BOUND", "T2_5002_BOUND"):
        m = re.search(rf"\.SUBCKT\s+{name}\b(.*?)\.ENDS\s+{name}", lib_text, re.S | re.I)
        if not m:
            errors.append(f"Missing .SUBCKT {name}")
            continue
        body = m.group(1)
        km = re.search(r"\bKCOUP\s*=\s*([0-9.eE+-]+)", body, re.I)
        if not km:
            errors.append(f"Missing KCOUP in {name}")
            continue
        kcoup = float(km.group(1))
        if not (0.999 <= kcoup < 1.0):
            errors.append(f"{name} KCOUP={kcoup} violates tight audio transformer bound [0.999, 1.0)")

    return errors


def _run_ngspice(netlist, workdir):
    cir_path = os.path.join(workdir, "sim.cir")
    with open(cir_path, "w", encoding="utf-8") as fh:
        fh.write(netlist)
    proc = subprocess.run(
        ["ngspice", "-b", cir_path],
        cwd=workdir,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ngspice exited {proc.returncode}:\n{proc.stdout}\n{proc.stderr}")
    return proc.stdout + "\n" + proc.stderr


def _parse_print_table(output, min_cols=2):
    rows = []
    for line in output.splitlines():
        s = line.strip()
        if not s or not re.match(r"^\d+\s+", s):
            continue
        parts = s.split()
        if len(parts) < min_cols + 1:
            continue
        try:
            vals = [float(p.rstrip(",")) for p in parts[1:]]
        except ValueError:
            continue
        rows.append(vals)
    return rows


def _log_interp_x_for_y(points, target_y):
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if (y0 <= target_y <= y1) or (y1 <= target_y <= y0):
            if y1 == y0:
                return x0
            t = (target_y - y0) / (y1 - y0)
            return x0 * ((x1 / x0) ** t) if x0 > 0 and x1 > 0 else x0 + t * (x1 - x0)
    return None


def measure_bjt(lib_path, model_name, bf_override=None, workdir=None):
    with open(lib_path, "r", encoding="utf-8") as fh:
        lib_text = fh.read()
    if bf_override is not None:
        pat = rf"(\.MODEL\s+{re.escape(model_name)}\s+NPN\(.*?\bBF\s*=\s*)([0-9.eE+-]+)"
        lib_text, count = re.subn(pat, rf"\g<1>{bf_override}", lib_text, count=1, flags=re.S | re.I)
        if count != 1:
            raise ValueError(f"Could not override BF for {model_name}")

    def _run(wd):
        local_lib = os.path.join(wd, "models.lib")
        with open(local_lib, "w", encoding="utf-8") as fh:
            fh.write(lib_text)

        # 1. DC Gummel sweep (VCE=5V, VBE=0.45..0.80V)
        gummel_cir = f"""* BJT Gummel sweep
.include models.lib
VC c 0 DC 5.0
VB b 0 DC 0.6
Q1 c b 0 {model_name}
.control
set noaskquit
set filetype=ascii
dc VB 0.45 0.80 0.002
let ic = -i(VC)
let ib = -i(VB)
let hfe = ic / ib
print v(b) ic ib
quit
.endc
.end
"""
        out_dc = _run_ngspice(gummel_cir, wd)
        rows = _parse_print_table(out_dc, min_cols=4)
        if not rows:
            raise RuntimeError(f"No Gummel rows parsed for {model_name}")

        # Columns after Index: [v-sweep, v(b), ic, ib]
        pts = [(r[2], r[1], r[2] / r[3]) for r in rows if r[2] > 0 and r[3] > 0]

        def interp_at_ic(target_ic, field_idx):
            for (ic0, vbe0, hfe0), (ic1, vbe1, hfe1) in zip(pts, pts[1:]):
                if ic0 <= target_ic <= ic1:
                    t = (math.log10(target_ic) - math.log10(ic0)) / (math.log10(ic1) - math.log10(ic0))
                    a0 = vbe0 if field_idx == 0 else hfe0
                    a1 = vbe1 if field_idx == 0 else hfe1
                    return a0 + t * (a1 - a0)
            return None

        hfe_0p1 = interp_at_ic(1e-4, 1)
        hfe_1m = interp_at_ic(1e-3, 1)
        hfe_10m = interp_at_ic(1e-2, 1)
        vbe_1m = interp_at_ic(1e-3, 0)

        # 2. VCE(sat) @ IC=10mA, IB=0.5mA (conventional current into collector/base)
        sat_cir = f"""* BJT VCE(sat)
.include models.lib
IC 0 c DC 10m
IB 0 b DC 0.5m
Q1 c b 0 {model_name}
.control
set noaskquit
op
print v(c)
quit
.endc
.end
"""
        out_sat = _run_ngspice(sat_cir, wd)
        m_sat = re.search(r"v\(c\)\s*=\s*([0-9.eE+-]+)", out_sat, re.I)
        if not m_sat:
            raise RuntimeError(f"Could not parse VCE(sat) for {model_name}:\n{out_sat}")
        vce_sat = float(m_sat.group(1))

        # 3. fT estimate via AC short-circuit current gain @ IC ~ 1mA, VCE=5V
        ac_cir = f"""* BJT fT AC sweep
.include models.lib
VC c 0 DC 5.0
IB 0 b DC {1e-3 / (hfe_1m or 200.0):.8e} AC 1
Q1 c b 0 {model_name}
.control
set noaskquit
ac dec 20 1e5 1e9
let beta_mag = mag(-i(VC))
print frequency beta_mag
quit
.endc
.end
"""
        out_ac = _run_ngspice(ac_cir, wd)
        ac_rows = _parse_print_table(out_ac, min_cols=2)
        ft_hz = _log_interp_x_for_y([(r[0], r[1]) for r in ac_rows], 1.0)
        if ft_hz is None and ac_rows:
            # Extrapolate from f=10MHz assuming -20 dB/dec
            ref = min(ac_rows, key=lambda r: abs(r[0] - 1e7))
            ft_hz = ref[0] * ref[1]

        return {
            "model": model_name,
            "bf_override": bf_override,
            "hfe_0p1mA": hfe_0p1,
            "hfe_1mA": hfe_1m,
            "hfe_10mA": hfe_10m,
            "vbe_on_1mA_v": vbe_1m,
            "vce_sat_10mA_v": vce_sat,
            "ft_mhz": (ft_hz / 1e6) if ft_hz is not None else None,
        }

    if workdir is not None:
        return _run(workdir)
    with tempfile.TemporaryDirectory() as td:
        return _run(td)


def measure_transformer_ac(
    lib_path,
    subckt_name,
    r_src=600.0,
    r_load=200.0,
    lp=9.0,
    n=1.5811388,
    rpri=45.0,
    rsec=12.0,
    kcoup=0.99993794,
    workdir=None,
):
    def _run(wd):
        netlist = f"""* Transformer AC response {subckt_name}
.include {lib_path}
VIN in 0 AC 1
RSRC in p1 {r_src}
X1 p1 0 s1 0 {subckt_name} LP={lp} N={n} RPRI={rpri} RSEC={rsec} KCOUP={kcoup}
RLOAD s1 0 {r_load}
.control
set noaskquit
ac dec 40 5 100k
let mag_db = db(v(s1))
print frequency mag_db
quit
.endc
.end
"""
        out = _run_ngspice(netlist, wd)
        rows = _parse_print_table(out, min_cols=2)
        if not rows:
            raise RuntimeError(f"No AC rows parsed for {subckt_name}")

        pts = [(r[0], r[1]) for r in rows]
        ref_1k = min(pts, key=lambda p: abs(p[0] - 1000.0))[1]
        norm = [(f, db - ref_1k) for f, db in pts]
        band = [db for f, db in norm if 20.0 <= f <= 20000.0]
        db_20 = min(norm, key=lambda p: abs(p[0] - 20.0))[1]
        db_20k = min(norm, key=lambda p: abs(p[0] - 20000.0))[1]
        flatness_db = max(band) - min(band)

        low_side = [(f, db) for f, db in norm if f <= 1000.0]
        high_side = [(f, db) for f, db in norm if f >= 1000.0]
        f3_low = _log_interp_x_for_y(low_side, -3.0)
        f3_high = _log_interp_x_for_y(high_side, -3.0)

        return {
            "subckt": subckt_name,
            "lp_h": lp,
            "n": n,
            "kcoup": kcoup,
            "gain_1k_db": ref_1k,
            "rel_20hz_db": db_20,
            "rel_20khz_db": db_20k,
            "flatness_20_20k_db": flatness_db,
            "f3_low_hz": f3_low,
            "f3_high_hz": f3_high,
        }

    if workdir is not None:
        return _run(workdir)
    with tempfile.TemporaryDirectory() as td:
        return _run(td)


def run_all_checks(lib_path=DEFAULT_LIB, tsv_path=DEFAULT_TSV):
    fieldnames, rows = load_bounds_tsv(tsv_path)
    tsv_errors = validate_bounds_rows(rows, fieldnames=fieldnames)
    with open(lib_path, "r", encoding="utf-8") as fh:
        lib_text = fh.read()
    lib_errors = validate_model_lib(lib_text)

    with tempfile.TemporaryDirectory() as td:
        q_nom = measure_bjt(lib_path, "Q2N3707", workdir=td)
        q_low = measure_bjt(lib_path, "Q2N3707_LOW", workdir=td)
        bf_sens = [
            measure_bjt(lib_path, "Q2N3707", bf_override=bf, workdir=td)
            for bf in (100.0, 200.0, 400.0, 435.1)
        ]

        t1_nom = measure_transformer_ac(
            lib_path,
            "T1_O12_BOUND",
            r_src=600.0,
            r_load=200.0,
            lp=9.0,
            n=1.5811388,
            rpri=45.0,
            rsec=12.0,
            kcoup=0.99993794,
            workdir=td,
        )
        t1_lp_low = measure_transformer_ac(
            lib_path,
            "T1_O12_BOUND",
            r_src=600.0,
            r_load=200.0,
            lp=3.1,
            n=1.5811388,
            rpri=45.0,
            rsec=12.0,
            kcoup=0.99993794,
            workdir=td,
        )
        t1_k_sweep = [
            measure_transformer_ac(
                lib_path,
                "T1_O12_BOUND",
                r_src=600.0,
                r_load=200.0,
                lp=9.0,
                n=1.5811388,
                rpri=45.0,
                rsec=12.0,
                kcoup=k,
                workdir=td,
            )
            for k in (0.99993794, 0.9999, 0.9995, 0.999, 0.99, 0.5)
        ]

        t2_nom = measure_transformer_ac(
            lib_path,
            "T2_5002_BOUND",
            r_src=600.0,
            r_load=600.0,
            lp=2.3,
            n=1.0,
            rpri=54.0,
            rsec=54.0,
            kcoup=0.9999,
            workdir=td,
        )
        t2_k_sweep = [
            measure_transformer_ac(
                lib_path,
                "T2_5002_BOUND",
                r_src=600.0,
                r_load=600.0,
                lp=2.3,
                n=1.0,
                rpri=54.0,
                rsec=54.0,
                kcoup=k,
                workdir=td,
            )
            for k in (0.9999, 0.9995, 0.999, 0.99, 0.5)
        ]

    return {
        "tsv_errors": tsv_errors,
        "lib_errors": lib_errors,
        "q2n3707": q_nom,
        "q2n3707_low": q_low,
        "bf_sensitivity": bf_sens,
        "t1_o12_nominal": t1_nom,
        "t1_o12_lp_3p1h": t1_lp_low,
        "t1_o12_k_sweep": t1_k_sweep,
        "t2_5002_nominal": t2_nom,
        "t2_5002_k_sweep": t2_k_sweep,
    }


def main():
    res = run_all_checks()
    print(json.dumps(res, indent=2))
    if res["tsv_errors"] or res["lib_errors"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
