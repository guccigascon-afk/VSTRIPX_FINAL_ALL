"""Unit tests for ops/scripts/sync_ledger.py (stdlib unittest only)."""

from __future__ import annotations

import os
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


def run_sync(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-W", "error::ResourceWarning", "-I", str(SCRIPT_PATH), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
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


if __name__ == "__main__":
    unittest.main()
