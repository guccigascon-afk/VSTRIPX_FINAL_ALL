"""Unit tests for ops/scripts/sync_ledger.py (stdlib unittest only)."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parent / "sync_ledger.py"

SAMPLE_LEDGER = """# V Doan GMK — Verified Ledger

- **Synced At:** `2026-12-28T20:39Z` (`2026-12-29T09:39 NZDT`)
- **HEAD (`feat/v1-kit-and-vstripx`):** `4269476407fd6d33bb5651f3febfea55ca4b6828` (`VERSION 0.16.32`)
- **Mode:** `v2 Exhaust-Mode`

## 1. Merged PR Chain (`#91`–`#106`)
| PR | Merge SHA | Scope | Key Verification |
| :--- | :--- | :--- | :--- |
| `#91` | `f1b80c22` | Block-diagonal DK solver core (Claude) | 3/3 CI GREEN |
| `#106` | `42694764` | **Swarm Wave 1 `S3`** VDLMU524 vari-mu | 3/3 CI GREEN |

## 2. Open & Recently Closed PRs
- **Open Active:**
  - `PR #71` (`wip/exam-1176` @ `124a57dd`)
"""


def run_sync(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-W", "error::ResourceWarning", "-I", str(SCRIPT_PATH), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=str(cwd) if cwd is not None else None,
        check=False,
    )


class TestSyncLedger(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp_dir = Path(self._tmp.name)
        self.ledger = self.tmp_dir / "LEDGER.md"
        with self.ledger.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(SAMPLE_LEDGER)

    def _read_ledger(self) -> str:
        with self.ledger.open("r", encoding="utf-8") as fh:
            return fh.read()

    def test_updates_header_and_appends_new_pr_row_with_escaped_pipe(self) -> None:
        head = "abcdef1234567890abcdef1234567890abcdef12"
        proc = run_sync([
            "--ledger", str(self.ledger),
            "--write",
            "--head", head,
            "--version", "0.16.33",
            "--subject", "feat(ops): sync A | B pipeline (#107)",
            "--utc", "2026-12-28T23:10Z",
        ])
        self.assertEqual(proc.returncode, 0, f"stderr={proc.stderr!r} stdout={proc.stdout!r}")
        text = self._read_ledger()
        self.assertIn("- **Synced At:** `2026-12-28T23:10Z`", text)
        self.assertIn(
            f"- **HEAD (`feat/v1-kit-and-vstripx`):** `{head}` (`VERSION 0.16.33`)",
            text,
        )
        expected_row = "| `#107` | `abcdef12` | feat(ops): sync A \\| B pipeline | Auto-synced on merge |"
        self.assertIn(expected_row, text)
        # Ensure appended row is at the end of Section 1, before Section 2
        row_idx = text.index(expected_row)
        prev_idx = text.index("| `#106` |")
        sec2_idx = text.index("## 2.")
        self.assertLess(prev_idx, row_idx)
        self.assertLess(row_idx, sec2_idx)

    def test_existing_pr_not_duplicated(self) -> None:
        head = "1111222233334444555566667777888899990000"
        proc = run_sync([
            "--ledger", str(self.ledger),
            "--write",
            "--head", head,
            "--version", "0.16.32",
            "--subject", "fix(kit): follow-up (#106)",
            "--utc", "2026-12-28T23:15Z",
        ])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        text = self._read_ledger()
        self.assertEqual(text.count("| `#106` |"), 1)
        self.assertIn(f"`{head}`", text)
        self.assertIn("`2026-12-28T23:15Z`", text)

    def test_strict_idempotency_same_and_different_utc(self) -> None:
        head = "deadbeef00112233445566778899aabbccddeeff"
        args = [
            "--ledger", str(self.ledger),
            "--write",
            "--head", head,
            "--version", "0.16.34",
            "--subject", "feat(dsp): add filter (#108)",
            "--utc", "2026-12-28T23:20Z",
        ]
        first = run_sync(args)
        self.assertEqual(first.returncode, 0, first.stderr)
        snapshot_bytes = self.ledger.read_bytes()

        second = run_sync(args)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(self.ledger.read_bytes(), snapshot_bytes)

        # Different wall-clock UTC with identical HEAD/VERSION/PR must also stay 0-byte diff
        third = run_sync([
            "--ledger", str(self.ledger),
            "--write",
            "--head", head,
            "--version", "0.16.34",
            "--subject", "feat(dsp): add filter (#108)",
            "--utc", "2026-12-29T01:45Z",
        ])
        self.assertEqual(third.returncode, 0, third.stderr)
        self.assertEqual(self.ledger.read_bytes(), snapshot_bytes)

    def test_non_pr_commit_updates_header_without_new_row(self) -> None:
        head = "9999888877776666555544443333222211110000"
        before_rows = [ln for ln in SAMPLE_LEDGER.splitlines() if ln.startswith("| `#")]
        proc = run_sync([
            "--ledger", str(self.ledger),
            "--write",
            "--head", head,
            "--version", "0.16.35",
            "--subject", "chore(ops): manual maintenance commit",
            "--utc", "2026-12-28T23:30Z",
        ])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        text = self._read_ledger()
        after_rows = [ln for ln in text.splitlines() if ln.startswith("| `#")]
        self.assertEqual(after_rows, before_rows)
        self.assertIn("- **Synced At:** `2026-12-28T23:30Z`", text)
        self.assertIn(
            f"- **HEAD (`feat/v1-kit-and-vstripx`):** `{head}` (`VERSION 0.16.35`)",
            text,
        )

    def test_check_exit_codes_and_no_mutation(self) -> None:
        original = self.ledger.read_bytes()
        # Out of sync -> exit 1, file untouched
        out_of_sync = run_sync([
            "--ledger", str(self.ledger),
            "--check",
            "--head", "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "--version", "0.16.32",
            "--subject", "chore: bump",
            "--utc", "2026-12-28T23:40Z",
        ])
        self.assertEqual(out_of_sync.returncode, 1, out_of_sync.stderr)
        self.assertEqual(self.ledger.read_bytes(), original)

        # In sync (even with different UTC) -> exit 0, file untouched
        in_sync = run_sync([
            "--ledger", str(self.ledger),
            "--check",
            "--head", "4269476407fd6d33bb5651f3febfea55ca4b6828",
            "--version", "0.16.32",
            "--subject", "feat: existing (#106)",
            "--utc", "2026-12-29T05:00Z",
        ])
        self.assertEqual(in_sync.returncode, 0, f"stderr={in_sync.stderr!r} stdout={in_sync.stdout!r}")
        self.assertEqual(self.ledger.read_bytes(), original)

        # Same HEAD/VERSION but missing PR row -> exit 1
        missing_pr = run_sync([
            "--ledger", str(self.ledger),
            "--check",
            "--head", "4269476407fd6d33bb5651f3febfea55ca4b6828",
            "--version", "0.16.32",
            "--subject", "feat: missing row (#109)",
            "--utc", "2026-12-29T05:00Z",
        ])
        self.assertEqual(missing_pr.returncode, 1, missing_pr.stderr)
        self.assertEqual(self.ledger.read_bytes(), original)

    def test_fail_closed_missing_file(self) -> None:
        missing = self.tmp_dir / "DOES_NOT_EXIST.md"
        proc = run_sync([
            "--ledger", str(missing),
            "--write",
            "--head", "4269476407fd6d33bb5651f3febfea55ca4b6828",
            "--version", "0.16.32",
            "--subject", "chore: test",
            "--utc", "2026-12-28T23:50Z",
        ])
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("FAIL:", proc.stderr)
        self.assertFalse(missing.exists())

    def test_fail_closed_missing_markers(self) -> None:
        cases = {
            "missing_synced_at": SAMPLE_LEDGER.replace("- **Synced At:**", "- **Updated:**"),
            "missing_head": SAMPLE_LEDGER.replace("- **HEAD (`feat/v1-kit-and-vstripx`):**", "- **Commit:**"),
            "missing_sec1": SAMPLE_LEDGER.replace("## 1.", "## One."),
            "missing_sec2": SAMPLE_LEDGER.replace("## 2.", "## Two."),
            "sec2_before_sec1": "## 2. Open\n\n## 1. Merged\n| `#91` | `f1b80c22` | x | y |\n- **Synced At:** `a`\n- **HEAD (`b`):** `c` (`VERSION 1.0.0`)\n",
            "missing_table": (
                "# Ledger\n"
                "- **Synced At:** `2026-12-28T20:39Z`\n"
                "- **HEAD (`feat/v1-kit-and-vstripx`):** `4269476407fd6d33bb5651f3febfea55ca4b6828` (`VERSION 0.16.32`)\n"
                "## 1. Merged\nno table here\n## 2. Open\n"
            ),
        }
        for name, broken_content in cases.items():
            with self.subTest(case=name):
                bad_file = self.tmp_dir / f"{name}.md"
                with bad_file.open("w", encoding="utf-8", newline="\n") as fh:
                    fh.write(broken_content)
                before = bad_file.read_bytes()
                proc = run_sync([
                    "--ledger", str(bad_file),
                    "--write",
                    "--head", "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
                    "--version", "0.16.33",
                    "--subject", "feat: test (#110)",
                    "--utc", "2026-12-28T23:55Z",
                ])
                self.assertEqual(proc.returncode, 2, f"{name} should fail closed: {proc.stderr}")
                self.assertIn("FAIL:", proc.stderr, f"{name} should emit FAIL:")
                self.assertEqual(bad_file.read_bytes(), before, f"{name} must not corrupt file")

    def test_preserves_clean_trailing_newline_and_no_temp_leftovers(self) -> None:
        proc = run_sync([
            "--ledger", str(self.ledger),
            "--write",
            "--head", "cccccccccccccccccccccccccccccccccccccccc",
            "--version", "0.16.33",
            "--subject", "feat: clean newline (#111)",
            "--utc", "2026-12-28T23:59Z",
        ])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        content = self._read_ledger()
        self.assertTrue(content.endswith("\n"))
        self.assertFalse(content.endswith("\n\n"))
        entries = set(os.listdir(self.tmp_dir))
        self.assertEqual(entries, {"LEDGER.md"})

    def _init_git_repo(self) -> tuple[Path, list[str]]:
        repo = self.tmp_dir / "repo"
        repo.mkdir()
        (repo / "gearmodkit" / "kit").mkdir(parents=True)
        with (repo / "gearmodkit" / "kit" / "VERSION").open("w", encoding="utf-8", newline="\n") as fh:
            fh.write("0.16.32\n")

        def git(*cmd: str) -> str:
            res = subprocess.run(
                ["git", *cmd],
                cwd=str(repo),
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            return res.stdout.strip()

        git("init", "-q")
        git("config", "user.name", "Tester")
        git("config", "user.email", "tester@example.com")
        shas: list[str] = []
        for idx, msg in enumerate([
            "chore: base commit",
            "feat(kit): add solver (#107)",
            "Merge pull request #108 from owner/feat-x",
            "chore(kit): regenerate MANIFEST and the runtime bundle after merge",
        ]):
            with (repo / f"f{idx}.txt").open("w", encoding="utf-8", newline="\n") as fh:
                fh.write(f"{idx}\n")
            git("add", ".")
            git("commit", "-q", "-m", msg)
            shas.append(git("rev-parse", "HEAD"))
        return repo, shas

    def test_consecutive_merges_and_bot_commit_preserve_all_pr_rows(self) -> None:
        repo, shas = self._init_git_repo()
        base_sha, sha107, sha108, bot_sha = shas
        ledger_path = repo / "ops" / "LEDGER.md"
        ledger_path.parent.mkdir(parents=True)
        initial = SAMPLE_LEDGER.replace("4269476407fd6d33bb5651f3febfea55ca4b6828", base_sha)
        with ledger_path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(initial)

        proc = run_sync(["--ledger", str(ledger_path), "--write"], cwd=repo)
        self.assertEqual(proc.returncode, 0, f"stderr={proc.stderr!r} stdout={proc.stdout!r}")
        with ledger_path.open("r", encoding="utf-8") as fh:
            text = fh.read()

        self.assertIn(f"- **HEAD (`feat/v1-kit-and-vstripx`):** `{bot_sha}` (`VERSION 0.16.32`)", text)
        row107 = f"| `#107` | `{sha107[:8]}` | feat(kit): add solver | Auto-synced on merge |"
        row108 = f"| `#108` | `{sha108[:8]}` | Merge pull request #108 from owner/feat-x | Auto-synced on merge |"
        self.assertIn(row107, text)
        self.assertIn(row108, text)
        self.assertLess(text.index(row107), text.index(row108))
        self.assertNotIn("regenerate MANIFEST", text)

        # Idempotent 2nd run
        snap = ledger_path.read_bytes()
        proc2 = run_sync(["--ledger", str(ledger_path), "--write"], cwd=repo)
        self.assertEqual(proc2.returncode, 0, proc2.stderr)
        self.assertEqual(ledger_path.read_bytes(), snap)

    def test_non_ancestor_old_head_falls_back_to_head_commit(self) -> None:
        repo = self.tmp_dir / "repo_div"
        repo.mkdir()
        (repo / "gearmodkit" / "kit").mkdir(parents=True)
        with (repo / "gearmodkit" / "kit" / "VERSION").open("w", encoding="utf-8", newline="\n") as fh:
            fh.write("0.16.32\n")

        def git(*cmd: str) -> str:
            res = subprocess.run(
                ["git", *cmd],
                cwd=str(repo),
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            return res.stdout.strip()

        git("init", "-q")
        git("config", "user.name", "Tester")
        git("config", "user.email", "tester@example.com")
        with (repo / "a.txt").open("w", encoding="utf-8") as fh:
            fh.write("a\n")
        git("add", ".")
        git("commit", "-q", "-m", "feat(dsp): fallback test (#120)")
        head_sha = git("rev-parse", "HEAD")

        ledger_path = repo / "LEDGER.md"
        broken_old = SAMPLE_LEDGER.replace(
            "4269476407fd6d33bb5651f3febfea55ca4b6828",
            "000000000000000000000000000000000000dead",
        )
        with ledger_path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(broken_old)

        proc = run_sync(["--ledger", str(ledger_path), "--write"], cwd=repo)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        with ledger_path.open("r", encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn(f"`{head_sha}`", text)
        self.assertIn(f"| `#120` | `{head_sha[:8]}` | feat(dsp): fallback test | Auto-synced on merge |", text)

    def test_backslash_pipe_escaping_even_and_odd(self) -> None:
        cases = [
            ("112", "feat: A | B (#112)", r"feat: A \| B"),
            ("113", r"feat: A \| B (#113)", r"feat: A \| B"),
            ("114", r"feat: A \\| B (#114)", r"feat: A \\\| B"),
            ("115", r"feat: A \\\| B (#115)", r"feat: A \\\| B"),
        ]
        head = "1234567890abcdef1234567890abcdef12345678"
        for pr, subject, expected_scope in cases:
            with self.subTest(pr=pr, subject=subject):
                f = self.tmp_dir / f"bs_{pr}.md"
                with f.open("w", encoding="utf-8", newline="\n") as fh:
                    fh.write(SAMPLE_LEDGER)
                proc = run_sync([
                    "--ledger", str(f),
                    "--write",
                    "--head", head,
                    "--version", "0.16.32",
                    "--subject", subject,
                    "--utc", "2026-12-28T23:12Z",
                ])
                self.assertEqual(proc.returncode, 0, proc.stderr)
                with f.open("r", encoding="utf-8") as fh:
                    text = fh.read()
                expected_row = f"| `#{pr}` | `{head[:8]}` | {expected_scope} | Auto-synced on merge |"
                self.assertIn(expected_row, text)

    def test_existing_pr_without_backticks_not_duplicated(self) -> None:
        no_ticks = SAMPLE_LEDGER.replace("| `#106` |", "| #106 |")
        f = self.tmp_dir / "noticks.md"
        with f.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(no_ticks)
        head = "2222333344445555666677778888999900001111"
        proc = run_sync([
            "--ledger", str(f),
            "--write",
            "--head", head,
            "--version", "0.16.32",
            "--subject", "fix(kit): follow-up (#106)",
            "--utc", "2026-12-28T23:15Z",
        ])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        with f.open("r", encoding="utf-8") as fh:
            text = fh.read()
        self.assertEqual(text.count("| #106 |"), 1)
        self.assertEqual(text.count("| `#106` |"), 0)

    def test_appends_to_first_contiguous_table_in_section_1(self) -> None:
        two_tables = """# V Doan GMK — Verified Ledger

- **Synced At:** `2026-12-28T20:39Z`
- **HEAD (`feat/v1-kit-and-vstripx`):** `4269476407fd6d33bb5651f3febfea55ca4b6828` (`VERSION 0.16.32`)

## 1. Merged PR Chain
| PR | Merge SHA | Scope | Key Verification |
| :--- | :--- | :--- | :--- |
| `#91` | `f1b80c22` | Block-diagonal DK solver core | 3/3 CI GREEN |

Notes between tables.

| Key | Value |
| :--- | :--- |
| Foo | Bar |

## 2. Open PRs
- None
"""
        f = self.tmp_dir / "two_tables.md"
        with f.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(two_tables)
        head = "3333444455556666777788889999000011112222"
        proc = run_sync([
            "--ledger", str(f),
            "--write",
            "--head", head,
            "--version", "0.16.32",
            "--subject", "feat(ops): first table only (#130)",
            "--utc", "2026-12-28T23:16Z",
        ])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        with f.open("r", encoding="utf-8") as fh:
            text = fh.read()
        new_row = f"| `#130` | `{head[:8]}` | feat(ops): first table only | Auto-synced on merge |"
        self.assertIn(new_row, text)
        self.assertLess(text.index("| `#91` |"), text.index(new_row))
        self.assertLess(text.index(new_row), text.index("Notes between tables."))

    def test_skips_pure_ledger_sync_bot_commits_at_head(self) -> None:
        repo = self.tmp_dir / "bot_repo"
        repo.mkdir()
        (repo / "ops").mkdir()
        (repo / "gearmodkit" / "kit").mkdir(parents=True)
        (repo / "gearmodkit" / "kit" / "VERSION").write_text("0.16.32\n", encoding="utf-8")
        ledger = repo / "ops" / "LEDGER.md"
        ledger.write_text(SAMPLE_LEDGER, encoding="utf-8")

        def git(*args: str) -> str:
            res = subprocess.run(
                ["git", *args], cwd=repo, capture_output=True, text=True, check=True
            )
            return res.stdout.strip()

        git("init", "-b", "feat/v1-kit-and-vstripx")
        git("config", "user.name", "Tester")
        git("config", "user.email", "tester@example.com")
        git("add", ".")
        git("commit", "-m", "feat(kit): land feature (#201)")
        merge_sha = git("rev-parse", "HEAD")

        # Simulate ledger-sync.yml writing LEDGER.md and committing as bot
        w1 = run_sync(["--ledger", str(ledger), "--write", "--utc", "2026-12-30T00:00Z"], cwd=repo)
        self.assertEqual(w1.returncode, 0, w1.stderr)
        git("add", "ops/LEDGER.md")
        git("commit", "-m", "chore(ops): sync LEDGER.md after merge")

        # Now HEAD is the bot commit; --check without --head must return 0 (no drift)
        chk = run_sync(["--ledger", str(ledger), "--check"], cwd=repo)
        self.assertEqual(chk.returncode, 0, f"expected rc=0 after bot commit: {chk.stderr!r}")

        # --write must be a strict no-op (prevents redundant bot churn)
        before = ledger.read_text(encoding="utf-8")
        w2 = run_sync(["--ledger", str(ledger), "--write", "--utc", "2026-12-30T01:00Z"], cwd=repo)
        self.assertEqual(w2.returncode, 0, w2.stderr)
        self.assertIn("already in sync", w2.stdout)
        self.assertEqual(ledger.read_text(encoding="utf-8"), before)
        self.assertIn(f"`{merge_sha}`", before)

    def test_does_not_skip_bot_subject_commit_touching_other_files(self) -> None:
        repo = self.tmp_dir / "bot_mixed_repo"
        repo.mkdir()
        (repo / "ops").mkdir()
        (repo / "gearmodkit" / "kit").mkdir(parents=True)
        (repo / "gearmodkit" / "kit" / "VERSION").write_text("0.16.32\n", encoding="utf-8")
        ledger = repo / "ops" / "LEDGER.md"
        ledger.write_text(SAMPLE_LEDGER, encoding="utf-8")

        def git(*args: str) -> str:
            res = subprocess.run(
                ["git", *args], cwd=repo, capture_output=True, text=True, check=True
            )
            return res.stdout.strip()

        git("init", "-b", "feat/v1-kit-and-vstripx")
        git("config", "user.name", "Tester")
        git("config", "user.email", "tester@example.com")
        git("add", ".")
        git("commit", "-m", "feat(kit): land feature (#202)")

        w1 = run_sync(["--ledger", str(ledger), "--write", "--utc", "2026-12-30T00:00Z"], cwd=repo)
        self.assertEqual(w1.returncode, 0, w1.stderr)
        (repo / "other.txt").write_text("real change\n", encoding="utf-8")
        git("add", "ops/LEDGER.md", "other.txt")
        git("commit", "-m", "chore(ops): sync LEDGER.md after merge")

        # Must NOT skip because other.txt was also modified
        chk = run_sync(["--ledger", str(ledger), "--check"], cwd=repo)
        self.assertEqual(chk.returncode, 1, f"expected rc=1 for mixed commit: {chk.stdout!r}")

    def test_repo_ledger_matches_sync_schema(self) -> None:
        repo_root = Path(__file__).resolve().parents[2]
        repo_ledger = repo_root / "ops" / "LEDGER.md"
        if not repo_ledger.is_file():
            self.skipTest("ops/LEDGER.md not present")
        # Always verify live ops/LEDGER.md schema & idempotency at its recorded HEAD
        recorded_head = None
        for line in repo_ledger.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^- \*\*HEAD \(`[^`]+`\):\*\*\s+`([^`]+)`", line)
            if m:
                recorded_head = m.group(1)
                break
        self.assertIsNotNone(recorded_head, "ops/LEDGER.md missing HEAD marker")
        schema_proc = run_sync(
            ["--ledger", str(repo_ledger), "--check", "--head", recorded_head],
            cwd=repo_root,
        )
        self.assertEqual(
            schema_proc.returncode,
            0,
            f"ops/LEDGER.md schema mismatch: stdout={schema_proc.stdout!r} stderr={schema_proc.stderr!r}",
        )
        # On the integration branch itself, HEAD must also be strictly in sync
        branch = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
        if branch == "feat/v1-kit-and-vstripx":
            proc = run_sync(["--ledger", str(repo_ledger), "--check"], cwd=repo_root)
            self.assertEqual(
                proc.returncode,
                0,
                f"ops/LEDGER.md out of sync on integration branch: stdout={proc.stdout!r} stderr={proc.stderr!r}",
            )

    def test_prunes_merged_and_superseded_open_active_prs(self) -> None:
        ledger_text = (
            "# Ledger\n"
            "- **Synced At:** `2026-12-30T00:00Z`\n"
            "- **HEAD (`feat/v1-kit-and-vstripx`):** `4269476407fd6d33bb5651f3febfea55ca4b6828` (`VERSION 0.16.32`)\n\n"
            "## 1. Merged\n| PR | SHA | Scope | Ver |\n| :--- | :--- | :--- | :--- |\n"
            "| `#115` | `3b29bf31` | opamp | ok |\n"
            "| `#124` | `542f7e16` | ssl (supersedes #119) | ok |\n\n"
            "## 2. Open\n- **Open Active:**\n"
            "  - `PR #115` — stale\n  - `PR #119` — superseded\n"
            "  - `PR #71` — obsolete\n  - `PR #300` — live\n"
            "  - `PR #2` — **PROTECTED**\n"
            "- **Closed Obsolete:**\n  - `PR #67` (superseded)\n"
        )
        f = self.tmp_dir / "prune.md"
        f.write_text(ledger_text, encoding="utf-8")
        new_head = "abcdef1234567890abcdef1234567890abcdef12"
        cmd = ["--ledger", str(f), "--write", "--head", new_head, "--version", "0.16.32", "--subject", "feat: 1176 (#71)"]
        proc = run_sync([*cmd, "--utc", "2026-12-31T01:00Z"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        sec1, sec2 = f.read_text(encoding="utf-8").split("## 2.", 1)
        for p in ("#115", "#124", "#71"):
            self.assertIn(f"| `{p}` |", sec1)
            self.assertNotIn(f"`PR {p}`", sec2)
        self.assertNotIn("`PR #119`", sec2)
        for keep in ("`PR #300`", "`PR #2`", "- **Closed Obsolete:**", "`PR #67`"):
            self.assertIn(keep, sec2)
        snap = f.read_bytes()
        proc2 = run_sync([*cmd, "--utc", "2026-12-31T02:00Z"])
        self.assertEqual(proc2.returncode, 0, proc2.stderr)
        self.assertEqual(f.read_bytes(), snap)

    def test_protected_pr_never_pruned_from_open_active(self) -> None:
        ledger_text = (
            "# Ledger\n"
            "- **Synced At:** `2026-12-30T00:00Z`\n"
            "- **HEAD (`feat/v1-kit-and-vstripx`):** `4269476407fd6d33bb5651f3febfea55ca4b6828` (`VERSION 0.16.32`)\n\n"
            "## 1. Merged\n| PR | SHA | Scope | Ver |\n| :--- | :--- | :--- | :--- |\n"
            "| `#106` | `42694764` | vdl | ok |\n\n"
            "## 2. Open\n- **Open Active:**\n"
            "  - `PR #2` — **PROTECTED**\n  - `PR #106` — stale\n"
        )
        f = self.tmp_dir / "protect.md"
        f.write_text(ledger_text, encoding="utf-8")
        proc = run_sync(["--ledger", str(f), "--write", "--head", "1234567890abcdef1234567890abcdef12345678", "--version", "0.16.32", "--subject", "chore: guard (supersedes #2) (#200)", "--utc", "2026-12-31T01:05Z"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        _, sec2 = f.read_text(encoding="utf-8").split("## 2.", 1)
        self.assertIn("`PR #2`", sec2)
        self.assertNotIn("`PR #106`", sec2)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
