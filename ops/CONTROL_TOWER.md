---
repo: guccigascon-afk/VSTRIPX_FINAL_ALL
branch: feat/v1-kit-and-vstripx
bus_issue: 226
updated_sha: b258fc7404c493822dadf9be8636a79721eeae6e
merge_gate: Board4a
budget_policy: single_verification_per_pr
claude_lanes: PAUSED
---

# GMK Control Tower Charter (v3)

**Supreme Law:** `QUALITY > TIME PRESSURE`. **Hiến pháp Kit-First:** `HANDWORK.md <= 10`, **`0` handscripts** outside kit, generalize fixes into `gearmodkit/kit/` (no local gear hacks), read `gearmodkit/docs/USER_PROMPTS.md` verbatim before any T8 gear, GPLv3/AGPLv3 100% out-of-process. Coordination runs strictly on **Issue `#226`** (`[CONTROL TOWER BUS v2] GMK Board 4a — T8 Unfreeze & Kit-First Coordination`, prev `#62` CLOSED at 310+ comments; rotate at `200`).

## Verified Completed Milestones (DO NOT RE-DO)
- **Wave 4 — SSL 4000 G-Bus Blind Exam: PASSED & FROZEN** (`PR #95` R3 + `PR #103` R4 `3/3 CI`, `freeze 7/7`, `anchor 19/19`, `pluginval 10` + `#170` `kit/models/ssl_gbus_closed_loop.lib`).
- **Waves 1–26 & `1176LN` Release Exam (`106 PRs merged`, `b258fc74`):** `VERSION 0.16.32`, `MANIFEST 122` entries, **`0` bare `open()` across `266/266` `gearmodkit/kit/*.py`** (`_LEGACY_BARE_OPEN_CAPS = {}`), `make_slim.py` = `1,258,952 B <= 5_000_000 B`. Key recent merges: **`#71`** (`06258727`, **1176LN Release Exam PASSED**: Q8 live, ALL 6x, max CPU 80.4%, 0 exceptions), **`#224`** (`f58d530c`, **`4/4 CI GREEN` gate live**), `#229` (`bdae5fd5`, COMP/SAT checks restored), `#225` (`6f128bfa`, real Sylvania `6BC8` + Philips `ECC189`), `#228` (`80f8152f`, `W26-OPS-SYNC`).
- **`[UNFREEZE:T8]` ACTIVE:** `guccigascon-afk/gmk-gears` **`T8.0` MERGED (`2e755a75`)**. Approved `T8` order: `(1) T8.0 [DONE 2e755a75]` -> `(2) MP573` -> `(3) Rude Tube` -> `(4) VDLMU524 (real ECC189 unblocked by #225)` -> `(5) V-STRIP X`.
- **Falsified / Closed `rd/` (DO NOT promote):** `s13a_schur_complement` (`#190`), `w6_tube_15khz_profile` (superseded by `#162`). **Frozen (`5` dirs):** `[FREEZE:LA2A-PULTEC]`.

## 4 Gemini Lanes on Bus `#226` (`CLAUDE LANES: PAUSED`, `4/4 CI GREEN`)
- **Lane A — Board 4a (`:00`/`:30`):** Executive Control Tower & single Zero-Trust merge gate (`Làm ≠ Kiểm`). Verify live state on both repos before placing items in `READY QUEUE`.
- **Lane B — Factory-1 (`:15`):** `0% MANIFEST` satellite lane (`ops/*`, docs, tests, disjoint `rd/` & `gmk-gears` non-MANIFEST work).
- **Lane C — Factory-2 (`:35`):** Kit Core `MANIFEST` lane (replacing paused Claude lanes for `gearmodkit/kit/*` + `MANIFEST` rebuilds).
- **Lane D — Support-AG (`:45`):** Hot-reserve, scout, forensics, and overflow verification.

## Control Tower v3 Operational Rules
- **`45m` Lease:** Every active task claim carries a `45m` lease on Bus `#226`; expired leases return to queue automatically.
- **`[DISCOVERED]`:** Side-findings outside `locked_paths` are posted as `[DISCOVERED]` on Bus `#226` — never edited inline.
- **`[NO-GO] <= 20 lines`:** Refuting Verifier rejections report root cause + failing command/assertion in `<= 20 lines`.
- **`/tmp/` Zero-Excuse VM:** Clone and run builds/tests/mutations strictly inside `/tmp/` (avoid `/working_dir` ENOSPC).

## Non-Negotiable Gates & Protected Refs
- **Single Verification Budget:** Author targeted TDD -> `4/4 CI` full matrix -> **1** Fresh-Context Verifier pinned to exact SHA -> squash-merge + `[MERGED]`. Zero self-merge. Anti-False-Done: verify end-to-end on live `HEAD` and read latest `[CLAIM]`/`[COUNTER]`.
- **Hard Contracts:** `MAX_ZIP <= 5_000_000 B`, stdlib `unittest` only (`0 pytest`, end with `unittest.main(argv=[sys.argv[0]])`), `0` banned binaries/14 tools, MSVC portability, `[FREEZE:LA2A-PULTEC]`.
- **Protected (NEVER touch / CẤM XÓA):** `main`, `PR #2` (`feat/v1-kit-and-vstripx` -> `main`), **`wip/n7-average`, `wip/blind-rooms`, `wip/part-cpu`** (hold `8ca88f9` for `gmk-gears` CI), `PR #69`, `.github/workflows/*`. **Excluded from manual edits:** `gearmodkit/docs/AGENT_ERRORS.md`, `ops/LEDGER.md`.

