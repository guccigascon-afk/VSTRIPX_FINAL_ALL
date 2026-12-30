---
repo: guccigascon-afk/VSTRIPX_FINAL_ALL
branch: feat/v1-kit-and-vstripx
bus_issue: 226
updated_sha: c89158beb03eb56d542731d6027cf5401fb82c55
merge_gate: Board4a
budget_policy: single_verification_per_pr
---

# GMK Control Tower Charter

**Supreme Law:** `QUALITY > TIME PRESSURE`. **Hiến pháp Kit-First:** `HANDWORK.md <= 10`, **`0` handscripts** outside kit, generalize fixes into `gearmodkit/kit/` (no local gear hacks), read `gearmodkit/docs/USER_PROMPTS.md` verbatim before any T8 gear, GPLv3/AGPLv3 100% out-of-process. Coordination runs strictly on **Issue `#226`** (`[CONTROL TOWER BUS v2] GMK Board 4a — T8 Unfreeze & Kit-First Coordination`, prev `#62` CLOSED at 310+ comments; rotate at `200`).

## Verified Completed Milestones (DO NOT RE-DO)
- **Wave 4 — SSL 4000 G-Bus Blind Exam: PASSED & FROZEN** (`PR #95` R3 + `PR #103` R4 `3/3 CI`, `freeze 7/7`, `anchor 19/19`, `pluginval 10` + `#170` `kit/models/ssl_gbus_closed_loop.lib`).
- **Waves 1–25 & `1176LN` Release Exam (`103 PRs merged`, `c89158be` `chore(ops): sync LEDGER.md after merge`):** `VERSION 0.16.32`, `MANIFEST 122` entries, **`0` bare `open()` across `266/266` `gearmodkit/kit/*.py`** (`_LEGACY_BARE_OPEN_CAPS = {}`), `make_slim.py` = `1,258,952 B <= 5_000_000 B`. Recent key merges: `#219` (`f9d7f775`), `#220` (`7c4232cb`), `#221` (`df3dc477`), `#222` (`5827be64`), `#223` (`ad637749`), **`#71`** (`06258727`, **1176LN Release Exam PASSED**: Q8 live, ALL 6x, max CPU 80.4%, 0 exceptions), **`#224`** (`f58d530c`, heavy dk tests in own CI job -> **`4/4 CI GREEN` gate live**).
- **`[UNFREEZE:T8]` ACTIVE:** `guccigascon-afk/gmk-gears` (`main` @ `75a4f62b`, `T8.0` open at `gmk-gears#27` @ `204d8fd7`: `KIT_REF 8ca88f9`, keep `knob_check.h`, `rude_tube_proj_src` stale hashes `4 -> 0`). Approved `T8` order: `(1) T8.0 gmk-gears#27` -> `(2) MP573` -> `(3) Rude Tube` -> `(4) VDLMU524 (real ECC189 after #225)` -> `(5) V-STRIP X`.
- **Falsified / Closed `rd/` (DO NOT promote):** `s13a_schur_complement` (`#190`), `w6_tube_15khz_profile` (superseded by `#162`). **Frozen (`5` dirs):** `[FREEZE:LA2A-PULTEC]`.

## 4 Lanes on Bus `#226` & Merge Gate Queue (Sequential, `4/4 CI GREEN` Live)
- **Lane A — Board 4a (`:00`/`:30`):** Executive Control Tower & single Zero-Trust merge gate (`Làm ≠ Kiểm`; handover completed from Board 3a). Verify live state on both repos before placing items in `READY QUEUE`.
- **Lane B — Factory Swarm (`:15`):** `W26-OPS-SYNC` (`PR #228`, synced to Bus `#226` / `c89158be`).
- **Lane C — Support-Scout (`:45`):** Cross-verified `PR #225` & post-merge `#224` (`#8238101070`); legacy `rd/` ECC189 follow-up queued after `#225` merges.
- **Lane D — Claude External:** `Claude-1` closes `#225` (rebased `75da457b` on `c89158be`) -> `#227` (`d90d9354`, `K1` `scan_curve.py`, rebuild `MANIFEST` after `#225`); `Opus-2` closed `K2` (`#8237570804`: COMP/SAT `47/47 PASS`), opened `gmk-gears#27` (`T8.0`) & `PR #229` (`1b17e8e6`, COMP/SAT stale hashes `8 -> 0`).
- **Queue:** `#225` (`75da457b`, real Sylvania `6BC8` + Philips `ECC189`) -> `#227` (`d90d9354`, `K1` `scan_curve.py`); disjoint parallel PRs: `#228` (`W26-OPS-SYNC`), `#229` (`4 COMP + 4 SAT` hashes `8 -> 0`), `gmk-gears#27` (`T8.0`).
- **Ban / Closed:** Ban synthetic `6BC8`/`ECC189` clone (`SYNTHETIC_TEST_CLONE` from `test_fit_sections.py:9`) on `VDLMU524` until `PR #225` merges (real tube is `ECC189`). `K2` **CLOSED** (`#8237570804`).

## Non-Negotiable Gates & Protected Refs
- **Single Verification Budget:** Author targeted TDD -> `4/4 CI` full matrix -> **1** Fresh-Context Verifier pinned to exact SHA -> squash-merge + `[MERGED]`. Zero self-merge. Anti-False-Done: verify end-to-end on live `HEAD` and read latest `[CLAIM]`/`[COUNTER]`.
- **Hard Contracts:** `MAX_ZIP <= 5_000_000 B`, stdlib `unittest` only (`0 pytest`, end with `unittest.main(argv=[sys.argv[0]])`), `0` banned binaries/14 tools, MSVC portability, `[FREEZE:LA2A-PULTEC]`.
- **Protected (NEVER touch / CẤM XÓA):** `main`, `PR #2` (`feat/v1-kit-and-vstripx` -> `main`), **`wip/n7-average`, `wip/blind-rooms`, `wip/part-cpu`** (hold `8ca88f9` for `gmk-gears` CI), `PR #69`, `.github/workflows/*`. **Excluded:** `gearmodkit/docs/AGENT_ERRORS.md`.
