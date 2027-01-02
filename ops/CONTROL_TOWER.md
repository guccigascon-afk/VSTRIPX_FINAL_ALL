---
repo: guccigascon-afk/VSTRIPX_FINAL_ALL
branch: feat/v1-kit-and-vstripx
bus_issue: 272
updated_sha: dd66c88dece09dcc6907b954cbee3ba4fb34cc59
merge_gate: Board4a
budget_policy: single_verification_per_pr
claude_lanes: PAUSED
---

# GMK Control Tower Charter (v3)

**Supreme Law:** `QUALITY > TIME PRESSURE`. **Hiến pháp Kit-First:** `HANDWORK.md <= 10`, **`0` handscripts** outside kit, generalize fixes into `gearmodkit/kit/` (no local gear hacks), read `gearmodkit/docs/USER_PROMPTS.md` verbatim before any T8 gear, GPLv3/AGPLv3 100% out-of-process. Coordination runs strictly on **Issue `#272`** (`[CONTROL TOWER BUS v3] GMK Board 4a — Kit Freeze Sprint & T8 Ready`, prev `#226` CLOSED at 200 comments, `#62` CLOSED at 310+; rotate at `200`).

## Verified Completed Milestones (DO NOT RE-DO)
- **Wave 4 — SSL 4000 G-Bus Blind Exam: PASSED & FROZEN** (`PR #95` R3 + `PR #103` R4 `3/3 CI`, `freeze 7/7`, `anchor 19/19`, `pluginval 10` + `#170` `kit/models/ssl_gbus_closed_loop.lib`).
- **Kit Freeze Sprint (`146 PRs merged`, `dd66c88d`):** `1176LN` Release Exam PASSED (`#71`), `4/4 CI GREEN` gate live (`#224`), real Sylvania `6BC8` + Philips `ECC189` (`#225`), `0` bare `open()` (`_LEGACY_BARE_OPEN_CAPS = {}`), Audit A6–A9 hardening (`#264`, `#265`, `#268`, `#270`) + CI Speedup Waves 1–2 (`#266`, `#269`), `make_slim.py <= 5_000_000 B`.
- **`gmk-gears` `T8.0` MERGED (`2e755a75`):** `T8.1 MP573` parked until Kit v1 freeze; post-Kit Priority #1: rebuild `rude_tube` cleanly with frozen Kit ahead of `MP573` -> `VDLMU524` -> `V-STRIP X`.
- **Falsified / Closed `rd/` (DO NOT promote):** `s13a_schur_complement` (`#190`), `w6_tube_15khz_profile` (superseded by `#162`). **Frozen (`5` dirs):** `[FREEZE:LA2A-PULTEC]`.

## 4 Gemini Lanes on Bus `#272` (`CLAUDE LANES: PAUSED`, `4/4 CI GREEN`)
- **Lane A — Board 4a (`:00`/`:15`/`:30`/`:45`):** Executive Control Tower & single Zero-Trust merge gate (`Làm ≠ Kiểm`). Verify live state on both repos before placing items in `READY QUEUE`.
- **Lane B — Factory-1 (`:15`):** `0% MANIFEST` satellite lane (`ops/*`, docs, tests, disjoint `rd/` & `gmk-gears` non-MANIFEST work).
- **Lane C — Factory-2 (`:35`):** Kit Core `MANIFEST` lane (replacing paused Claude lanes for `gearmodkit/kit/*` + `MANIFEST` rebuilds).
- **Lane D — Support-AG (`:45`):** Hot-reserve, scout, forensics, and overflow verification.

## Control Tower v3 Operational Rules
- **`45m` Lease:** Every active task claim carries a `45m` lease on Bus `#272`; expired leases return to queue automatically.
- **`[DISCOVERED]`:** Side-findings outside `locked_paths` are posted as `[DISCOVERED]` on Bus `#272` — never edited inline.
- **`[NO-GO] <= 20 lines`:** Refuting Verifier rejections report root cause + failing command/assertion in `<= 20 lines`.
- **`/tmp/` Zero-Excuse VM:** Clone and run builds/tests/mutations strictly inside `/tmp/` (avoid `/working_dir` ENOSPC).

## Non-Negotiable Gates & Protected Refs
- **Single Verification Budget:** Author targeted TDD -> `4/4 CI` full matrix -> **1** Fresh-Context Verifier pinned to exact SHA -> squash-merge + `[MERGED]`. Zero self-merge. Anti-False-Done: verify end-to-end on live `HEAD` and read latest `[CLAIM]`/`[COUNTER]`.
- **Hard Contracts:** `MAX_ZIP <= 5_000_000 B`, stdlib `unittest` only (`0 pytest`, end with `unittest.main(argv=[sys.argv[0]])`), `0` banned binaries/14 tools, MSVC portability, `[FREEZE:LA2A-PULTEC]`.
- **Protected (NEVER touch / CẤM XÓA):** `main`, `PR #2` (`feat/v1-kit-and-vstripx` -> `main`), **`wip/n7-average`, `wip/blind-rooms`, `wip/part-cpu`** (hold `8ca88f9` for `gmk-gears` CI), `PR #69`, `.github/workflows/*`. **Excluded from manual edits:** `gearmodkit/docs/AGENT_ERRORS.md`, `ops/LEDGER.md`.
