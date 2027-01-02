#!/usr/bin/env python3
"""Build slim release zip for Gear Mod Kit (excludes internal dev/archive/libs files)
with automated broken-link & version consistency validation."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parent

EXCLUDE_EXACT = {
    "STATE.md",
    "CLAUDE.md",
    "docs/USER_PROMPTS.md",
    "docs/AGENT_ERRORS.md",
    "AUDIT_HANDOFF.md",
    "docs/AUDIT_HANDOFF.md",
    "docs/AUDIT_BRIEF.md",
    "make_slim.py",
    "docs/CHANGELOG.md",
    "docs/HANDOFF.md",
    "docs/HET_CO_HANDOFF_20261214.md",
    "docs/PROMPT_AGENT_HET_CO.md",
    "docs/SECONDARY_PROJECTS.md",
    "docs/NEXT_AGENT_PROMPT.md",
    "kit/tools/bundle_runtime.py",   # reads kit/templates/dk_rt/ only
}
TOP = "gear-mod-kit"          # agentskills.io: the folder name must equal `name` in SKILL.md
KEEP_FIXTURES = ("fixtures/handwritten_ref/", "fixtures/bridge_suite/", "fixtures/ts500_r2/")   # the only ones the shipped docs and tools use

EXCLUDE_PREFIXES = (
    "docs/archive/",
    "docs/L43/",
    "continuity/",
    "libs/",
    "_RECOVERY/",
    "evidence/",
    "refs/",        # research archive: no shipped tool reads it
    "rd/",          # internal R&D scratchpad: excluded from slim release
    "kit/tests/",   # selftest runs in the full kit
    "kit/templates/dk_rt/",   # sources of kit/templates/gmk_dk_runtime.h: the tools read only that bundle
    "dist/",
    ".git/",
    "gmk_st",
    "gmk_vcpp_",
    "gmk_4b_",
    "gmk_tmp",
)

EXCLUDE_DIR_NAMES = {"__pycache__", "build", ".pytest_cache"}
EXCLUDE_BASENAMES = {"telemetry.jsonl"}  # 0.15.2: PostToolUse flight recorder of the dev session must not ship
EXCLUDE_SUFFIXES = (".pyc", ".pyo", ".zip")
ZIP_DATE = (2026, 1, 1, 0, 0, 0)


def should_include(rel: str, strip_pdf: bool = False) -> bool:
    if rel in EXCLUDE_EXACT:
        return False
    if any(rel.startswith(p) for p in EXCLUDE_PREFIXES):
        return False
    if rel.startswith("fixtures/") and not rel.startswith(KEEP_FIXTURES):
        return False
    parts = rel.split("/")
    if any(part in EXCLUDE_DIR_NAMES for part in parts):
        return False
    if parts[-1] in EXCLUDE_BASENAMES:
        return False
    if any(rel.endswith(suf) for suf in EXCLUDE_SUFFIXES):
        return False
    if strip_pdf and rel.lower().endswith(".pdf"):
        return False
    return True


def check_versions(ver: str) -> list[str]:
    errs: list[str] = []
    for rel in ("README.md", "SKILL.md", "kit/AGENTS.md"):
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
    return errs


def check_links(files: list[tuple[Path, str]]) -> list[str]:
    """Fail if any shipped .md file references an excluded or missing repo path."""
    shipped = {rel for _, rel in files}
    shipped_dirs = set()
    for rel in shipped:
        parts = rel.split("/")
        for i in range(1, len(parts)):
            shipped_dirs.add("/".join(parts[:i]))

    errs: list[str] = []
    # Match backticked paths or markdown link targets
    path_re = re.compile(
        r"`([^`\n]+)`|\]\(([^)\n]+)\)"
    )
    # Only check tokens that clearly look like repo-relative file paths
    repo_prefixes = ("kit/", "skills/", "docs/", "VDLTS500_0_1_6/", "fixtures/", "evidence/", "tests/diag/", "/tmp/")
    for p, rel in files:
        if not rel.endswith(".md"):
            continue
        parent = Path(rel).parent.as_posix()
        txt = p.read_text(encoding="utf-8", errors="replace")
        # Strip fenced code blocks (which often contain example CLI commands)
        txt_clean = re.sub(r"```.*?```", "", txt, flags=re.S)
        for m in path_re.finditer(txt_clean):
            tok = (m.group(1) or m.group(2) or "").strip()
            if not tok or " " in tok or "<" in tok or ">" in tok or "*" in tok or "://" in tok:
                continue
            tok = tok.split("#", 1)[0].rstrip(".,;:")
            if not tok:
                continue
            if tok.startswith("/tmp/"):
                errs.append(f"{rel}: ephemeral path reference {tok!r}")
                continue
            if tok in EXCLUDE_EXACT or any(tok.startswith(ep) for ep in EXCLUDE_PREFIXES):
                # Allow project-local evidence/ if it resolves under parent dir
                if parent != "." and f"{parent}/{tok}" in shipped:
                    continue
                errs.append(f"{rel}: references excluded path {tok!r}")
                continue
            if any(tok.startswith(rp) for rp in repo_prefixes):
                clean = tok.rstrip("/")
                candidates = {clean}
                if parent != ".":
                    candidates.add(f"{parent}/{clean}")
                if not any(c in shipped or c in shipped_dirs for c in candidates):
                    errs.append(f"{rel}: broken path reference {tok!r}")
    return errs


def strip_cpp_comments(raw: bytes) -> bytes:
    """Lossless packaging-time C++ comment & blank-line stripper.

    Removes // and /* */ comments outside string/char/raw-string literals,
    handles CRLF line continuations inside //, avoids confusing C++14 digit
    separators with char literals, replaces block comments with whitespace
    to prevent token pasting, trims trailing horizontal whitespace, and drops
    empty lines while preserving all code, literals, indentation, and
    preprocessor directives.
    """
    text = raw.decode("utf-8")
    out: list[str] = []
    i, n = 0, len(text)
    in_str = False
    in_chr = False
    hex_digits = "0123456789abcdefABCDEF"

    def _is_raw_string_start(pos: int) -> bool:
        if text[pos] != "R" or pos + 1 >= n or text[pos + 1] != '"':
            return False
        if pos == 0 or not (text[pos - 1].isalnum() or text[pos - 1] == "_"):
            return True
        if text[pos - 1] in ("u", "U", "L"):
            return pos == 1 or not (text[pos - 2].isalnum() or text[pos - 2] == "_")
        if pos >= 2 and text[pos - 2:pos] == "u8":
            return pos == 2 or not (text[pos - 3].isalnum() or text[pos - 3] == "_")
        return False

    def _is_digit_sep(pos: int) -> bool:
        if pos <= 0 or pos + 1 >= n:
            return False
        prev_c, next_c = text[pos - 1], text[pos + 1]
        if prev_c not in hex_digits or next_c not in hex_digits:
            return False
        # Exclude u8'x' UTF-8 char literal prefix
        if prev_c == "8" and pos >= 2 and text[pos - 2] == "u":
            if pos == 2 or not (text[pos - 3].isalnum() or text[pos - 3] == "_"):
                return False
        return True

    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
        elif in_chr:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == "'":
                in_chr = False
            i += 1
        elif _is_raw_string_start(i):
            lparen = text.find("(", i + 2)
            if lparen != -1:
                delim = text[i + 2:lparen]
                if len(delim) <= 16 and not any(ch in delim for ch in " \t\r\n\\)"):
                    closer = ")" + delim + '"'
                    end = text.find(closer, lparen + 1)
                    if end != -1:
                        out.append(text[i:end + len(closer)])
                        i = end + len(closer)
                        continue
            out.append(c)
            i += 1
        elif c == '"':
            in_str = True
            out.append(c)
            i += 1
        elif c == "'":
            if _is_digit_sep(i):
                out.append(c)
                i += 1
            else:
                in_chr = True
                out.append(c)
                i += 1
        elif c == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] != "\n":
                if text[i] == "\\":
                    if i + 2 < n and text[i + 1] == "\r" and text[i + 2] == "\n":
                        i += 3
                        continue
                    if i + 1 < n and text[i + 1] == "\n":
                        i += 2
                        continue
                i += 1
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            out.append(" ")
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                if text[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2
        else:
            out.append(c)
            i += 1
    lines = [line.rstrip() for line in "".join(out).splitlines() if line.strip()]
    return ("\n".join(lines) + "\n").encode("utf-8")


REQUIRED_VDL_TEST_FILES = (
    "VDL_COMP_DSP_Base_1_0_4/tests/callback_rt.cpp",
    "VDL_COMP_DSP_Base_1_0_4/tests/rt_guard.h",
    "VDL_COMP_DSP_Base_1_0_4/tests/knob_check.h",
)


def build_slim(out_path: Path, strip_pdf: bool = False) -> tuple[int, int]:
    ver = (ROOT / "kit" / "VERSION").read_text(encoding="utf-8").strip()
    files: list[tuple[Path, str]] = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT).as_posix()
        if should_include(rel, strip_pdf=strip_pdf):
            files.append((p, rel))

    shipped = {rel for _, rel in files}
    missing_vdl = [r for r in REQUIRED_VDL_TEST_FILES if r not in shipped]
    errs = check_versions(ver) + check_links(files)
    if missing_vdl:
        errs.append(f"missing required VDL base test file(s) for resolve_vdl_base: {', '.join(missing_vdl)}")
    if errs:
        print("FAIL slim package validation:", file=sys.stderr)
        for e in errs:
            print("  -", e, file=sys.stderr)
        raise SystemExit(1)

    slim_selftest_stub = (
        '"""Slim package stub for gmk.selftest (full tests live in kit/tests/ of the full kit)."""\n'
        'import sys\n\n\n'
        'def cmd_selftest(a=()):\n'
        '    """gmk.py selftest [--fast] [--serial] [--list] [--only s1,s2,...] [l8|wp2]"""\n'
        '    sys.exit(\n'
        '        "FAIL selftest: this is the slim package, kit/tests is only in the full kit. "\n'
        '        "To check this copy: gmk.py check --root fixtures/handwritten_ref --release"\n'
        '    )\n'
    ).encode("utf-8")
    slim_overrides: dict[str, bytes] = {
        "kit/tools/gmk/selftest.py": slim_selftest_stub,
    }
    rt_path = ROOT / "kit" / "templates" / "gmk_dk_runtime.h"
    if rt_path.is_file():
        slim_overrides["kit/templates/gmk_dk_runtime.h"] = strip_cpp_comments(rt_path.read_bytes())
    manifest_overrides: dict[str, str] = {
        rel[len("kit/"):]: hashlib.sha256(buf).hexdigest()
        for rel, buf in slim_overrides.items()
        if rel.startswith("kit/")
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for p, rel in files:
            zi = zipfile.ZipInfo(f"{TOP}/{rel}", date_time=ZIP_DATE)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            if rel in slim_overrides:
                data = slim_overrides[rel]
            else:
                data = p.read_bytes()
            if rel == "kit/MANIFEST":     # lists what ships: `check` fails on a listed file that is not there
                out_lines = []
                for l in data.splitlines(True):
                    if not l.strip():
                        continue
                    entry = l.split()[0].decode()
                    if not should_include(f"kit/{entry}"):
                        continue
                    if entry in manifest_overrides:
                        out_lines.append(f"{entry} {manifest_overrides[entry]}\n".encode("ascii"))
                    else:
                        out_lines.append(l)
                data = b"".join(out_lines)
            zf.writestr(zi, data, compresslevel=9)      # a ZipInfo ignores the level given to ZipFile

    return len(files), out_path.stat().st_size


def main() -> int:
    ver = (ROOT / "kit" / "VERSION").read_text(encoding="utf-8").strip()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "-o",
        "--out",
        type=Path,
        default=ROOT / "dist" / f"gearmodkit_{ver}_slim.zip",
        help="Output zip path",
    )
    ap.add_argument(
        "--strip-pdf",
        action="store_true",
        help="Also omit *.pdf files (for <1 MB Claude.ai web upload)",
    )
    args = ap.parse_args()
    count, size = build_slim(args.out, strip_pdf=args.strip_pdf)
    print(f"wrote {args.out} ({count} files, {size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
