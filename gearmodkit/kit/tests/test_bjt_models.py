#!/usr/bin/env python3
"""Regression test for BJT silicon models & curve provenance in gearmodkit/kit/models/audio_std.lib:
  1. BC850C and BC550C exist in audio_std.lib with tag src=ds_nexperia_bc850c and verify <= 5% error
     against kit/models/curves/BC550C_vbe_hfe.csv via fit_curve.py verify.
  2. 2N6488 exists in audio_std.lib with tag src=onsemi_2n6488_2n6487d and verifies against
     kit/models/curves/2N6488_vbe_hfe.csv (replacing the old >10^6% placeholder).
  3. All referenced BJT source IDs exist in kit/tools/sources/manifest.tsv with kind=file + page.
Usage: python3 -I kit/tests/test_bjt_models.py <path/to/gmk.py>"""
import os
import shutil
import subprocess
import sys
import tempfile

GMK = os.path.abspath(sys.argv[1])
HERE = os.path.dirname(GMK)
KIT = os.path.dirname(HERE)
LIB = os.path.join(KIT, "models", "audio_std.lib")
FIT_CURVE = os.path.join(HERE, "fit_curve.py")

sys.path.insert(0, HERE)
from gmk.core import lib_cards, load_manifest  # noqa: E402
from gmk.spice import lib_tags  # noqa: E402

fails = []

manifest, _ = load_manifest(os.path.join(HERE, "sources", "manifest.tsv"), HERE)
for sid in ("ds_nexperia_bc850c", "ds_philips_bc550", "onsemi_2n6488_2n6487d"):
    ent = manifest.get(sid)
    if not ent:
        fails.append(f"missing source id in kit manifest: {sid}")
    elif ent["kind"] != "file" or not ent["page"] or ent["page"] == "-":
        fails.append(f"{sid}: requires kind=file + page, got {ent}")

cards = lib_cards(LIB)
tags = lib_tags(LIB)
for model, exp_src in (
    ("BC850C", "ds_nexperia_bc850c"),
    ("BC550C", "ds_nexperia_bc850c"),
    ("2N6488", "onsemi_2n6488_2n6487d"),
):
    if model not in cards:
        fails.append(f"audio_std.lib missing .MODEL {model}")
    elif tags.get(model, {}).get("src") != exp_src:
        fails.append(f"{model} src={tags.get(model, {}).get('src')!r} != {exp_src!r}")

ng = subprocess.run(["which", "ngspice"], capture_output=True, text=True).returncode == 0
if ng:
    td = tempfile.mkdtemp(prefix="gmk_bjt_test_")
    try:
        checks = (
            ("BC850C", os.path.join(KIT, "models", "curves", "BC550C_vbe_hfe.csv"), "5"),
            ("BC550C", os.path.join(KIT, "models", "curves", "BC550C_vbe_hfe.csv"), "5"),
            ("2N6488", os.path.join(KIT, "models", "curves", "2N6488_vbe_hfe.csv"), "25"),
        )
        for model, csv_p, max_err in checks:
            if not os.path.isfile(csv_p):
                fails.append(f"missing curve file: {csv_p}")
                continue
            r = subprocess.run(
                [sys.executable, "-I", FIT_CURVE, "verify", LIB, model, csv_p, "--kind", "bjt", "--pol", "N", "--max-err", max_err, "--out", os.path.join(td, f"curve_{model}.txt")],
                capture_output=True, text=True, cwd=td, timeout=60,
            )
            if r.returncode != 0:
                fails.append(f"fit_curve verify FAIL for {model}: {r.stdout} {r.stderr}")
    finally:
        shutil.rmtree(td, ignore_errors=True)
else:
    print("WARN: ngspice not found, skipped curve verification")

if fails:
    print("FAIL:\n  " + "\n  ".join(fails))
    sys.exit(1)
print("PASS: test_bjt_models (BC850C, BC550C, 2N6488 curves + manifest provenance)")
