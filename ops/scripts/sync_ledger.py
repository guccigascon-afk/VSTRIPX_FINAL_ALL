#!/usr/bin/env python3
"""Idempotent updater/checker for ops/LEDGER.md (stdlib only)."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

SYNCED_AT_RE = re.compile(r"^- \*\*Synced At:\*\*\s+.*$")
HEAD_LINE_RE = re.compile(
    r"^- \*\*HEAD \(`([^`]+)`\):\*\*\s+`([^`]+)`\s+\(`VERSION\s+([^`]+)`\)\s*$"
)
PR_REF_RE = re.compile(r"\(#(\d+)\)")
UNESCAPED_PIPE_RE = re.compile(r"(?<!\\)\|")


class LedgerError(RuntimeError):
    """Raised when the ledger file or inputs fail validation (fail-closed)."""


def _run_git(args: list[str]) -> str:
    proc = subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if proc.returncode != 0:
        raise LedgerError(f"git {' '.join(args)} failed (rc={proc.returncode}): {proc.stderr.strip()}")
    value = proc.stdout.strip()
    if not value:
        raise LedgerError(f"git {' '.join(args)} returned empty output")
    return value


def _read_version() -> str:
    candidates = [
        Path("gearmodkit/kit/VERSION"),
        Path(__file__).resolve().parents[2] / "gearmodkit" / "kit" / "VERSION",
    ]
    for path in candidates:
        if path.is_file():
            with path.open("r", encoding="utf-8") as fh:
                ver = fh.read().strip()
            if not ver:
                raise LedgerError(f"VERSION file is empty: {path}")
            return ver
    raise LedgerError("could not locate gearmodkit/kit/VERSION")


def _default_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def _escape_scope(raw: str, pr_num: str) -> str:
    collapsed = " ".join(raw.split()).strip()
    if not collapsed:
        return f"PR #{pr_num}"
    return UNESCAPED_PIPE_RE.sub(r"\|", collapsed)


def _extract_pr(subject: str) -> tuple[str | None, str | None]:
    matches = list(PR_REF_RE.finditer(subject))
    if not matches:
        return None, None
    last = matches[-1]
    pr_num = last.group(1)
    scope_raw = subject[: last.start()] + subject[last.end() :]
    return pr_num, _escape_scope(scope_raw, pr_num)


def _find_unique_line(lines: list[str], predicate, label: str) -> int:
    hits = [idx for idx, line in enumerate(lines) if predicate(line)]
    if len(hits) != 1:
        raise LedgerError(f"expected exactly 1 {label} marker, found {len(hits)}")
    return hits[0]


def compute_synced_ledger(
    content: str,
    *,
    head: str,
    version: str,
    subject: str,
    utc: str,
) -> tuple[str, bool]:
    head = head.strip()
    version = version.strip()
    utc = utc.strip()
    if not head or len(head) < 8 or any(ch.isspace() for ch in head):
        raise LedgerError(f"invalid HEAD SHA: {head!r}")
    if not version or any(ch.isspace() for ch in version):
        raise LedgerError(f"invalid VERSION: {version!r}")
    if not utc:
        raise LedgerError("empty UTC timestamp")

    lines = content.splitlines()
    synced_idx = _find_unique_line(
        lines, lambda ln: SYNCED_AT_RE.match(ln) is not None, "Synced At:"
    )
    head_idx = _find_unique_line(
        lines, lambda ln: HEAD_LINE_RE.match(ln) is not None, "HEAD (`...`):"
    )
    sec1_idx = _find_unique_line(
        lines, lambda ln: ln.startswith("## 1."), "## 1."
    )
    sec2_idx = _find_unique_line(
        lines, lambda ln: ln.startswith("## 2."), "## 2."
    )
    if sec1_idx >= sec2_idx:
        raise LedgerError("## 1. must appear before ## 2.")

    head_match = HEAD_LINE_RE.match(lines[head_idx])
    assert head_match is not None
    branch, current_sha, current_ver = head_match.groups()

    sec1_table_indices = [
        idx for idx in range(sec1_idx + 1, sec2_idx) if lines[idx].startswith("|")
    ]
    if len(sec1_table_indices) < 2:
        raise LedgerError("Section 1 markdown table is missing or incomplete")

    pr_num, escaped_scope = _extract_pr(subject)
    pr_needed = False
    if pr_num is not None:
        pr_row_re = re.compile(rf"^\|\s*`#{re.escape(pr_num)}`\s*\|")
        already_present = any(
            pr_row_re.match(lines[idx]) is not None for idx in sec1_table_indices
        )
        pr_needed = not already_present

    if current_sha == head and current_ver == version and not pr_needed:
        return content, False

    updated = list(lines)
    updated[synced_idx] = f"- **Synced At:** `{utc}`"
    updated[head_idx] = f"- **HEAD (`{branch}`):** `{head}` (`VERSION {version}`)"

    if pr_needed and pr_num is not None and escaped_scope is not None:
        new_row = f"| `#{pr_num}` | `{head[:8]}` | {escaped_scope} | Auto-synced on merge |"
        insert_at = sec1_table_indices[-1] + 1
        updated.insert(insert_at, new_row)

    new_content = "\n".join(updated) + "\n"
    return new_content, new_content != content


def _atomic_write(path: Path, content: str) -> None:
    mode = os.stat(path).st_mode & 0o777
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=path.parent,
            prefix=".sync_ledger.",
            suffix=".tmp",
            delete=False,
        ) as fh:
            tmp_path = fh.name
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp_path, mode)
        os.replace(tmp_path, path)
        tmp_path = None
    finally:
        if tmp_path is not None and os.path.exists(tmp_path):
            os.unlink(tmp_path)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Idempotently update or check ops/LEDGER.md."
    )
    parser.add_argument(
        "--ledger",
        default="ops/LEDGER.md",
        help="Path to ledger markdown file (default: ops/LEDGER.md)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check",
        action="store_true",
        help="Check whether ledger is in sync without modifying it (default).",
    )
    mode.add_argument(
        "--write",
        action="store_true",
        help="Update ledger atomically if out of sync.",
    )
    parser.add_argument("--head", default=None, help="Override git rev-parse HEAD")
    parser.add_argument("--version", default=None, help="Override gearmodkit/kit/VERSION")
    parser.add_argument("--subject", default=None, help="Override git log -1 --pretty=%s")
    parser.add_argument("--utc", default=None, help="Override UTC ISO timestamp")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    ledger_path = Path(args.ledger)

    try:
        if not ledger_path.is_file():
            raise LedgerError(f"ledger file not found: {ledger_path}")

        head = args.head if args.head is not None else _run_git(["rev-parse", "HEAD"])
        version = args.version if args.version is not None else _read_version()
        subject = (
            args.subject
            if args.subject is not None
            else _run_git(["log", "-1", "--pretty=%s"])
        )
        utc = args.utc if args.utc is not None else _default_utc()

        with ledger_path.open("r", encoding="utf-8") as fh:
            original = fh.read()

        updated, changed = compute_synced_ledger(
            original,
            head=head,
            version=version,
            subject=subject,
            utc=utc,
        )

        if args.write:
            if changed:
                _atomic_write(ledger_path, updated)
                print(f"updated {ledger_path}")
            else:
                print(f"already in sync: {ledger_path}")
            return 0

        if changed:
            print(f"out of sync: {ledger_path}", file=sys.stderr)
            return 1
        print(f"in sync: {ledger_path}")
        return 0
    except LedgerError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
