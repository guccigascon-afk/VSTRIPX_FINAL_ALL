#!/usr/bin/env python3
"""Build deterministic full release zip for Gear Mod Kit and validate MANIFEST + versions."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parent

EXCLUDE_EXACT = {
    "STATE.md",
    "AUDIT_HANDOFF.md",
    "docs/AGENT_ERRORS.md",
    "docs/AUDIT_HANDOFF.md",
}

EXCLUDE_PREFIXES = (
    "dist/",
    ".git/",
    "gmk_st",
    "gmk_vcpp_",
    "gmk_4b_",
    "gmk_tmp",
)
EXCLUDE_DIR_NAMES = {"__pycache__", "build", ".pytest_cache"}
EXCLUDE_BASENAMES = {"telemetry.jsonl"}
EXCLUDE_SUFFIXES = (".pyc", ".pyo", ".zip")
ZIP_DATE = (2026, 1, 1, 0, 0, 0)


def should_include(rel: str) -> bool:
    if rel in EXCLUDE_EXACT:
        return False
    if any(rel.startswith(p) for p in EXCLUDE_PREFIXES):
        return False
    parts = rel.split("/")
    if any(part in EXCLUDE_DIR_NAMES for part in parts):
        return False
    if parts[-1] in EXCLUDE_BASENAMES:
        return False
    if any(rel.endswith(suf) for suf in EXCLUDE_SUFFIXES):
        return False
    return True


def _sha_file(path: Path) -> str:
    raw = path.read_bytes()
    if b"\x00" not in raw:
        raw = raw.replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()


def validate_full(ver: str) -> list[str]:
    errs: list[str] = []
    for rel in ("README.md", "SKILL.md", "kit/AGENTS.md", "docs/HANDOFF.md"):
        p = ROOT / rel
        if p.is_file():
            head = p.read_text(encoding="utf-8", errors="replace")[:1500]
            if ver not in head:
                errs.append(f"version mismatch: {rel} does not mention {ver}")
    pj = ROOT / ".claude-plugin" / "plugin.json"
    if pj.is_file():
        data = json.loads(pj.read_text(encoding="utf-8"))
        if data.get("version") != ver:
            errs.append(f"version mismatch: .claude-plugin/plugin.json version={data.get('version')!r} != {ver!r}")
    man = ROOT / "kit" / "MANIFEST"
    if not man.is_file():
        errs.append("kit/MANIFEST missing")
    else:
        for line in man.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rel_p, h = line.split()
            fp = ROOT / "kit" / rel_p
            if not fp.is_file():
                errs.append(f"MANIFEST missing file: kit/{rel_p}")
            elif _sha_file(fp) != h:
                errs.append(f"MANIFEST sha mismatch: kit/{rel_p}")
    return errs


def build_full(out_path: Path) -> tuple[int, int]:
    ver = (ROOT / "kit" / "VERSION").read_text(encoding="utf-8").strip()
    errs = validate_full(ver)
    if errs:
        print("FAIL full package validation:", file=sys.stderr)
        for e in errs:
            print("  -", e, file=sys.stderr)
        raise SystemExit(1)

    files: list[tuple[Path, str]] = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT).as_posix()
        if should_include(rel):
            files.append((p, rel))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p, rel in files:
            zi = zipfile.ZipInfo(f"gearmodkit/{rel}", date_time=ZIP_DATE)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, p.read_bytes())

    return len(files), out_path.stat().st_size


def main() -> int:
    ver = (ROOT / "kit" / "VERSION").read_text(encoding="utf-8").strip()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "-o",
        "--out",
        type=Path,
        default=ROOT / "dist" / f"gearmodkit_{ver}_full.zip",
        help="Output zip path",
    )
    args = ap.parse_args()
    count, size = build_full(args.out)
    print(f"wrote {args.out} ({count} files, {size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
