#!/usr/bin/env python3
"""Stdlib-only verifier for S10 1176LN primary PDF sources manifest (W6-T2).

Default mode is --offline for deterministic CI validation.
Use --live to probe all URLs over HTTPS and confirm HTTP 200, %PDF- magic,
exact byte count, and exact 64-hex SHA-256 hash.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import http.client
import time
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MANIFEST = os.path.join(HERE, "SOURCES_MANIFEST.tsv")
USER_AGENT = (
    "Mozilla/5.0 (compatible; Google-Agent; "
    "+https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
)
REQUIRED_COLUMNS = (
    "id",
    "expected_bytes",
    "expected_sha256",
    "verified_url",
    "live_http_status",
    "content_length_or_bytes",
    "fetch_notes",
    "wip_exam_1176_ref",
)
EXPECTED_SOURCE_IDS = (
    "ua_manual_2002",
    "mnats_revd_volts",
    "mnats_revd_bom",
    "urei_manual_sn7652",
    "ua_manual_2009",
    "ds_onsemi_2n5457",
    "ds_onsemi_pn100a",
    "ds_fairchild_2n3391a",
    "ds_ti_2n3707",
    "ds_rca_2n3053",
    "ds_fairchild_fdh333",
)
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def load_manifest(path: str = DEFAULT_MANIFEST) -> tuple[list[str], list[dict[str, str]]]:
    with open(path, "r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        fieldnames = list(reader.fieldnames or ())
        rows = list(reader)
    return fieldnames, rows


def validate_manifest_rows(
    rows: list[dict[str, str]],
    *,
    fieldnames: list[str] | None = None,
    require_exact_ids: bool = True,
) -> list[str]:
    """Return a list of validation error strings (empty list means valid)."""
    errors: list[str] = []
    if fieldnames is not None:
        missing_cols = [c for c in REQUIRED_COLUMNS if c not in fieldnames]
        if missing_cols:
            errors.append(f"Missing columns: {missing_cols}")

    if not rows:
        errors.append("Manifest contains zero rows")
        return errors

    seen_ids: set[str] = set()
    for idx, row in enumerate(rows, start=1):
        for col in REQUIRED_COLUMNS:
            if col not in row:
                errors.append(f"Row {idx}: missing column {col!r}")
                continue
        sid = (row.get("id") or "").strip()
        if not sid:
            errors.append(f"Row {idx}: empty source id")
        elif sid in seen_ids:
            errors.append(f"Row {idx}: duplicate source id {sid!r}")
        else:
            seen_ids.add(sid)

        sha = (row.get("expected_sha256") or "").strip()
        if not SHA256_RE.match(sha):
            errors.append(f"Row {idx} ({sid}): invalid 64-hex sha256 {sha!r}")

        exp_raw = (row.get("expected_bytes") or "").strip()
        exp_bytes = None
        if not exp_raw.isdigit() or int(exp_raw) <= 0:
            errors.append(f"Row {idx} ({sid}): invalid expected_bytes {exp_raw!r}")
        else:
            exp_bytes = int(exp_raw)

        got_raw = (row.get("content_length_or_bytes") or "").strip()
        if not got_raw.isdigit() or int(got_raw) <= 0:
            errors.append(f"Row {idx} ({sid}): invalid content_length_or_bytes {got_raw!r}")
        elif exp_bytes is not None and int(got_raw) != exp_bytes:
            errors.append(
                f"Row {idx} ({sid}): byte mismatch expected={exp_bytes} recorded={got_raw}"
            )

        status = (row.get("live_http_status") or "").strip()
        if status != "200":
            errors.append(f"Row {idx} ({sid}): live_http_status must be '200', got {status!r}")

        url = (row.get("verified_url") or "").strip()
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme != "https" or not parsed.netloc:
            errors.append(f"Row {idx} ({sid}): invalid HTTPS URL {url!r}")
        if not parsed.path or parsed.path == "/":
            errors.append(f"Row {idx} ({sid}): URL lacks specific file path {url!r}")

        ref = (row.get("wip_exam_1176_ref") or "").strip()
        if not ref:
            errors.append(f"Row {idx} ({sid}): empty wip_exam_1176_ref")

    if require_exact_ids:
        missing_ids = [sid for sid in EXPECTED_SOURCE_IDS if sid not in seen_ids]
        extra_ids = sorted(seen_ids - set(EXPECTED_SOURCE_IDS))
        if missing_ids:
            errors.append(f"Missing expected source IDs: {missing_ids}")
        if extra_ids:
            errors.append(f"Unexpected extra source IDs: {extra_ids}")

    return errors


def verify_live(rows: list[dict[str, str]], timeout: int = 45) -> tuple[int, list[str]]:
    """Fetch each URL via urllib.request and check HTTP 200, %PDF-, bytes, and SHA-256."""
    errors: list[str] = []
    ok_count = 0
    for row in rows:
        sid = row["id"]
        url = row["verified_url"]
        exp_bytes = int(row["expected_bytes"])
        exp_sha = row["expected_sha256"]
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        status = 0
        body = b""
        last_exc: Exception | None = None
        for attempt in range(1, 4):
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    status = getattr(resp, "status", 0)
                    body = resp.read()
                last_exc = None
                break
            except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as exc:
                last_exc = exc
                if attempt < 3:
                    time.sleep(2 * attempt)
        if last_exc is not None:
            msg = f"FAIL {sid}: fetch error {last_exc} ({url})"
            print(msg, flush=True)
            errors.append(msg)
            continue

        is_pdf = body[:5] == b"%PDF-"
        got_bytes = len(body)
        got_sha = hashlib.sha256(body).hexdigest()
        matched = status == 200 and is_pdf and got_bytes == exp_bytes and got_sha == exp_sha
        tag = "PASS" if matched else "FAIL"
        print(
            f"{tag} {sid:22s} HTTP={status} bytes={got_bytes} (exp={exp_bytes}) "
            f"pdf={is_pdf} sha_match={got_sha == exp_sha} sha={got_sha[:12]}..",
            flush=True,
        )
        if matched:
            ok_count += 1
        else:
            errors.append(
                f"{sid}: status={status} is_pdf={is_pdf} bytes={got_bytes}/{exp_bytes} "
                f"sha={got_sha}/{exp_sha}"
            )
    return ok_count, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify S10 1176LN primary PDF sources manifest.")
    parser.add_argument("--manifest", default=DEFAULT_MANIFEST, help="Path to SOURCES_MANIFEST.tsv")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="Offline schema/integrity check (default)")
    mode.add_argument("--live", action="store_true", help="Live HTTPS fetch + SHA-256 verification")
    parser.add_argument("--timeout", type=int, default=45, help="Per-URL timeout in seconds for --live")
    args = parser.parse_args(argv)

    fieldnames, rows = load_manifest(args.manifest)
    errors = validate_manifest_rows(rows, fieldnames=fieldnames)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print(f"OFFLINE CHECK PASS: {len(rows)}/{len(EXPECTED_SOURCE_IDS)} sources valid in {os.path.basename(args.manifest)}")
    if not args.live:
        return 0

    ok_count, live_errors = verify_live(rows, timeout=args.timeout)
    print(f"LIVE CHECK SUMMARY: {ok_count}/{len(rows)} exact SHA-256 matches")
    if live_errors:
        for err in live_errors:
            print(f"LIVE ERROR: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
