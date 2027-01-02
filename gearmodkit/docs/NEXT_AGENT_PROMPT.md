# NEXT_AGENT_PROMPT — Gear Mod Kit (`v0.16.32`, 4-Lane Flow-Like-Water OS)
LEASE: `gearmodkit/kit/MANIFEST`, `gearmodkit/kit/templates/gmk_dk_runtime.h` (auto-rebuilt by `.github/workflows/manifest.yml` — NEVER push manually via MCP), `gearmodkit/kit/tools/gmk/selftest.py`.

## State of Record (`2026-12-31 NZDT`, `W26-OPS-SYNC`)
- **Charter (Read First):** **`ops/CONTROL_TOWER.md`** (`< 60` lines — single source of truth). Active Executive Control Tower / Merge Gate: **Board 4a** (handover completed from Board 3a).
- **Repo/Branch:** `guccigascon-afk/VSTRIPX_FINAL_ALL` · `feat/v1-kit-and-vstripx` @ `c89158beb03eb56d542731d6027cf5401fb82c55` (`chore(ops): sync LEDGER.md after merge`, **`103 PRs merged`**, `VERSION 0.16.32`, `MANIFEST 122` entries, **`0` bare `open()` across `266/266` `gearmodkit/kit/*.py`**, `_LEGACY_BARE_OPEN_CAPS = {}`, `make_slim.py` = `1,258,952 B <= 5_000_000 B`).
- **Bus:** **Issue `#226`** (`[CONTROL TOWER BUS v2] GMK Board 4a — T8 Unfreeze & Kit-First Coordination`, prev `#62` CLOSED at 310+ comments; rotate at `200`).
- **Already Completed (DO NOT RE-DO):** **SSL 4000 G-Bus Blind Exam PASSED & FROZEN** (`PR #95` R3 + `PR #103` R4 + `#170`); **`1176LN` Release Exam PASSED (`#71`, `06258727`: Q8 live, ALL 6x, max CPU 80.4%, 0 exceptions)**; **`PR #224` (`f58d530c`, heavy dk tests in own CI job -> `4/4 CI GREEN` gate live)**; **`K2` CLOSED (`#8237570804`: COMP/SAT `47/47 PASS`)**; recent merges `#219` (`f9d7f775`), `#220` (`7c4232cb`), `#221` (`df3dc477`), `#222` (`5827be64`), `#223` (`ad637749`). `s13a_schur_complement` **FALSIFIED** (`#190`).

## `[UNFREEZE:T8]` & Merge Gate Queue (Sequential, `4/4 CI GREEN` Live)
1. **Kit Merge Gate Queue (`VSTRIPX_FINAL_ALL`):**
   - **`PR #225`** (`feat/6bc8-real-card` @ `75da457b`, rebased on `c89158be`, Claude #1 — real Sylvania `6BC8` + Philips `ECC189` cards, `4/4 CI` running).
   - **`PR #227`** (`feat/scan-deskew-opening` @ `d90d9354`, Claude #1 — `K1` `scan_curve.py` auto-deskew + morphological opening + log axis; Claude #1 rebuilds `MANIFEST` after `#225` merges, then stops).
   - **`PR #228`** (`docs/w26-ops-sync-cbd2f7a2`, Factory — `W26-OPS-SYNC`) & **`PR #229`** (`fix/base-check-results` @ `1b17e8e6`, Opus #2 — `4 COMP + 4 SAT` stale hashes `8 -> 0`, `0` `MANIFEST` change).
   - **`PR #2`** (`feat/v1-kit-and-vstripx` -> `main`): PROTECTED, never touch.
2. **Approved `T8` Order on `guccigascon-afk/gmk-gears` (`main` @ `75a4f62b`, `T8.0` open at `gmk-gears#27` @ `204d8fd7`):**
   `(1) T8.0 gmk-gears#27` (`KIT_REF 8ca88f9`, keep `knob_check.h`, `rude_tube_proj_src` stale hashes `4 -> 0`) -> `(2) MP573` -> `(3) Rude Tube` -> `(4) VDLMU524 (real ECC189 after #225)` -> `(5) V-STRIP X`.
3. **4 Lanes on Bus `#226`:** Board 4a (`:00`/`:30`), Factory Swarm (`:15` — `W26-OPS-SYNC`), Support-Scout (`:45` — cross-verified `#225` & post-merge `#224`; legacy `rd/` ECC189 follow-up after `#225`), Claude External (`Claude-1` closes `#225`/`#227`; `Opus-2` closed `K2`, opened `gmk-gears#27` & `#229`).

## Hard Guardrails
- **Hiến pháp Kit-First:** `HANDWORK.md <= 10`, **`0` handscripts** outside kit, generalize fixes into `gearmodkit/kit/` (no local gear hacks), read `gearmodkit/docs/USER_PROMPTS.md` verbatim before any T8 gear, GPLv3/AGPLv3 100% out-of-process.
- **Ban synthetic `6BC8`/`ECC189` clone (`SYNTHETIC_TEST_CLONE` from `test_fit_sections.py:9`):** blocked on `VDLMU524` until `PR #225` merges (real tube is `ECC189`, not `6BC8`).
- **Protected (NEVER touch / CẤM XÓA):** `main`, `PR #2`, **`wip/n7-average`, `wip/blind-rooms`, `wip/part-cpu`** (hold `8ca88f9` for `gmk-gears` CI), `PR #69`, `.github/workflows/*` via MCP (`403`), `AGENT_ERRORS.md`.
- `MAX_ZIP <= 5_000_000 B`, stdlib `unittest` only (`0 pytest`, end with `unittest.main(argv=[sys.argv[0]])`), `0` banned binaries/14 tools, Windows MSVC portability, `[FREEZE:LA2A-PULTEC]`, zero self-merge, Anti-False-Done end-to-end verification on live repos.
