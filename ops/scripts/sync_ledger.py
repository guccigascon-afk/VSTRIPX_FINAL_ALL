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
MERGE_PR_RE = re.compile(r"^Merge pull request #(\d+)\b")
PR_REF_RE = re.compile(r"\(#(\d+)\)")
PIPE_RUN_RE = re.compile(r"(\\*)\|")
EXISTING_PR_ROW_RE = re.compile(r"^\|\s*`?#(\d+)`?\s*\|")
SUPERSEDES_PR_RE = re.compile(r"\b(?:supersedes|replaces)\s+`?#(\d+)`?", re.IGNORECASE)
OPEN_ACTIVE_HEADER_RE = re.compile(r"^- \*\*Open Active:\*\*\s*$")
OPEN_ACTIVE_PR_RE = re.compile(r"^\s+-\s+`?PR #(\d+)`?\b")
LEDGER_SYNC_SUBJECT = "chore(ops): sync LEDGER.md after merge"


class LedgerError(RuntimeError):
    """Raised when the ledger file or inputs fail validation (fail-closed)."""


def _run_git(args: list[str], *, allow_empty: bool = False) -> str:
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
    if not value and not allow_empty:
        raise LedgerError(f"git {' '.join(args)} returned empty output")
    return value


def _commit_changed_files(sha: str) -> list[str]:
    raw = _run_git(["diff-tree", "--no-commit-id", "--name-only", "-r", sha], allow_empty=True)
    return [line.strip() for line in raw.splitlines() if line.strip()]


def _resolve_effective_head(ledger_path: Path) -> str:
    """Resolve HEAD, skipping leading pure bot ledger-sync commits.

    ledger-sync.yml commits ops/LEDGER.md with HEAD set to the pre-bot commit,
    so the bot commit itself can never contain its own SHA. Skipping leading
    commits whose subject is LEDGER_SYNC_SUBJECT and whose diff touches only
    the ledger file makes `--check` and `--write` idempotent on live HEAD.
    """
    head = _run_git(["rev-parse", "HEAD"])
    try:
        top = Path(_run_git(["rev-parse", "--show-toplevel"])).resolve()
        rel_ledger = ledger_path.resolve().relative_to(top).as_posix()
    except (LedgerError, ValueError):
        rel_ledger = ledger_path.as_posix()

    raw = _run_git(["log", "--pretty=%H%x09%s", "-n", "25", head], allow_empty=True)
    for line in raw.splitlines():
        if not line:
            continue
        sha, subj = line.split("\t", 1) if "\t" in line else (line, "")
        sha = sha.strip()
        if subj.strip() == LEDGER_SYNC_SUBJECT:
            changed = _commit_changed_files(sha)
            if changed == [rel_ledger]:
                continue
        return sha
    return head


def _is_ancestor(old_sha: str, new_sha: str) -> bool:
    proc = subprocess.run(
        ["git", "merge-base", "--is-ancestor", old_sha, new_sha],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return proc.returncode == 0


def _collect_commits(
    old_head: str,
    head: str,
    subject_override: str | None,
) -> list[tuple[str, str]]:
    if subject_override is not None:
        return [(head, subject_override)]
    if old_head == head:
        return []
    if _is_ancestor(old_head, head):
        raw = _run_git(
            ["log", "--reverse", "--pretty=%H%x09%s", f"{old_head}..{head}"],
            allow_empty=True,
        )
        commits: list[tuple[str, str]] = []
        for line in raw.splitlines():
            if not line:
                continue
            if "\t" in line:
                sha, subj = line.split("\t", 1)
            else:
                sha, subj = line, ""
            commits.append((sha.strip(), subj))
        return commits
    subject = _run_git(["log", "-1", "--pretty=%s", head], allow_empty=True)
    return [(head, subject)]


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
    return PIPE_RUN_RE.sub(
        lambda m: m.group(1) + (r"\|" if len(m.group(1)) % 2 == 0 else "|"),
        collapsed,
    )


def _extract_pr(subject: str) -> tuple[str | None, str | None]:
    merge_match = MERGE_PR_RE.match(subject)
    if merge_match is not None:
        pr_num = merge_match.group(1)
        return pr_num, _escape_scope(subject, pr_num)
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


def _first_table_indices(lines: list[str], sec1_idx: int, sec2_idx: int) -> list[int]:
    indices: list[int] = []
    for idx in range(sec1_idx + 1, sec2_idx):
        if lines[idx].startswith("|"):
            indices.append(idx)
        elif indices:
            break
    return indices


def _extract_old_head(content: str) -> str:
    lines = content.splitlines()
    _find_unique_line(lines, lambda ln: SYNCED_AT_RE.match(ln) is not None, "Synced At:")
    head_idx = _find_unique_line(
        lines, lambda ln: HEAD_LINE_RE.match(ln) is not None, "HEAD (`...`):"
    )
    sec1_idx = _find_unique_line(lines, lambda ln: ln.startswith("## 1."), "## 1.")
    sec2_idx = _find_unique_line(lines, lambda ln: ln.startswith("## 2."), "## 2.")
    if sec1_idx >= sec2_idx:
        raise LedgerError("## 1. must appear before ## 2.")
    head_match = HEAD_LINE_RE.match(lines[head_idx])
    assert head_match is not None
    return head_match.group(2)


def _prune_open_active_prs(
    lines: list[str],
    sec2_idx: int,
    pruned_prs: set[str],
) -> list[str]:
    """Remove bullets for merged/superseded PRs from Section 2 Open Active."""
    if not pruned_prs:
        return lines
    out: list[str] = []
    in_sec2 = False
    in_open_active = False
    for idx, line in enumerate(lines):
        if idx == sec2_idx:
            in_sec2 = True
            out.append(line)
            continue
        if in_sec2 and line.startswith("## "):
            in_sec2 = False
            in_open_active = False
        if in_sec2:
            if OPEN_ACTIVE_HEADER_RE.match(line):
                in_open_active = True
                out.append(line)
                continue
            if in_open_active:
                if line.startswith("- ") or (line.strip() and not line[0].isspace()):
                    in_open_active = False
                else:
                    match = OPEN_ACTIVE_PR_RE.match(line)
                    if (
                        match is not None
                        and match.group(1) in pruned_prs
                        and "PROTECTED" not in line.upper()
                    ):
                        continue
        out.append(line)
    return out


def compute_synced_ledger(
    content: str,
    *,
    head: str,
    version: str,
    subject: str = "",
    utc: str,
    commits: list[tuple[str, str]] | None = None,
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

    sec1_table_indices = _first_table_indices(lines, sec1_idx, sec2_idx)
    if len(sec1_table_indices) < 2:
        raise LedgerError("Section 1 markdown table is missing or incomplete")

    seen_prs: set[str] = set()
    superseded_prs: set[str] = set()
    for idx in sec1_table_indices:
        match = EXISTING_PR_ROW_RE.match(lines[idx])
        if match is not None:
            seen_prs.add(match.group(1))
            for sup_match in SUPERSEDES_PR_RE.finditer(lines[idx]):
                superseded_prs.add(sup_match.group(1))

    commit_entries = commits if commits is not None else [(head, subject)]
    new_rows: list[str] = []
    for commit_sha, commit_subject in commit_entries:
        commit_sha = commit_sha.strip()
        if len(commit_sha) < 8 or any(ch.isspace() for ch in commit_sha):
            raise LedgerError(f"invalid commit SHA: {commit_sha!r}")
        pr_num, escaped_scope = _extract_pr(commit_subject)
        if pr_num is not None and escaped_scope is not None and pr_num not in seen_prs:
            seen_prs.add(pr_num)
            row = f"| `#{pr_num}` | `{commit_sha[:8]}` | {escaped_scope} | Auto-synced on merge |"
            for sup_match in SUPERSEDES_PR_RE.finditer(row):
                superseded_prs.add(sup_match.group(1))
            new_rows.append(row)

    if current_sha == head and current_ver == version and not new_rows:
        return content, False

    updated = list(lines)
    updated[synced_idx] = f"- **Synced At:** `{utc}`"
    updated[head_idx] = f"- **HEAD (`{branch}`):** `{head}` (`VERSION {version}`)"

    if new_rows:
        insert_at = sec1_table_indices[-1] + 1
        updated[insert_at:insert_at] = new_rows

    updated = _prune_open_active_prs(
        updated, sec2_idx + len(new_rows), seen_prs | superseded_prs
    )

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
    parser.add_argument("--subject", default=None, help="Override commit subject (single commit)")
    parser.add_argument("--utc", default=None, help="Override UTC ISO timestamp")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    ledger_path = Path(args.ledger)

    try:
        if not ledger_path.is_file():
            raise LedgerError(f"ledger file not found: {ledger_path}")

        with ledger_path.open("r", encoding="utf-8") as fh:
            original = fh.read()

        old_head = _extract_old_head(original)
        head = args.head if args.head is not None else _resolve_effective_head(ledger_path)
        version = args.version if args.version is not None else _read_version()
        utc = args.utc if args.utc is not None else _default_utc()
        commits = _collect_commits(old_head, head.strip(), args.subject)

        updated, changed = compute_synced_ledger(
            original,
            head=head,
            version=version,
            utc=utc,
            commits=commits,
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
