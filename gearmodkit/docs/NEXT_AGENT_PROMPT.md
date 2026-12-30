# NEXT_AGENT_PROMPT — Gear Mod Kit (`v0.16.32`, 4-Lane Flow-Like-Water OS)
LEASE: `gearmodkit/kit/MANIFEST`, `gearmodkit/kit/templates/gmk_dk_runtime.h` (auto-rebuilt by `.github/workflows/manifest.yml` — NEVER push manually via MCP), `gearmodkit/kit/tools/gmk/selftest.py`.

## State of Record (`2026-12-31 NZDT`)
- **Charter (Read First):** **`ops/CONTROL_TOWER.md`** (`< 60` lines — single source of truth; NEVER trust stale Issue `#62` header checklists).
- **Repo/Branch:** `guccigascon-afk/VSTRIPX_FINAL_ALL` · `feat/v1-kit-and-vstripx` @ `f448bc97edcaadd80b709900abc41a04b2fa128a` (`96 PRs merged`, `VERSION 0.16.32`, `MANIFEST 119` entries, **`0` bare `open()` across `262/262` `gearmodkit/kit/*.py`**, `_LEGACY_BARE_OPEN_CAPS = {}`) · Bus: **Issue `#62`**.
- **Already Completed (DO NOT RE-DO):** **SSL 4000 G-Bus Blind Exam PASSED & FROZEN** (`PR #95` R3 + `PR #103` R4 `freeze 7/7`, `anchor 19/19`, `pluginval 10` + `#170` `kit/models/ssl_gbus_closed_loop.lib`); `M3a`/`M3b` + Waves 17–24 (`#208` `119->15`, `#209` `A3`, `#210` `A2`, `#211` `63b4b87c` `--os 6`, `#212` `W24-OPS-SYNC`, `#214` `6fb625c1` `AG-D6` `dk_stress`, `#215` `c681c242` `10->8`, **`#217` `W24-T1a` `49aa2f06`** closed final `50->0` bare `open()` across 8 `kit/tools/` files on `261` files, **`#218` `A4-GATE-AUDIT` `919d0260`** gates reject NaN/cut/misparsed evidence `48/48` tests, added `test_a4_gate_audit.py` -> `262/262`). `s13a_schur_complement` **FALSIFIED** (`#190`).

## True Remaining Critical Path (Before `T8` Unfreeze `gmk-gears`)
1. **Open PRs (`4` total):**
   - **`PR #219` (`feat/dk-vec-newton`, Claude #1):** AVX2 9–16 port Newton loop, 1176LN Q8 live `62.5–63.1%` core @ 48k, `63.5–64.4%` @ 96k, `79.5–80.3%` @ 192k (vs `101.6–102.6%` at 6x `#211`, `122.2–123.3%` orig); touches `dk_rt/*`, `gmk_dk_runtime.h`, `MANIFEST`; CI running.
   - **`PR #220` (`feat/a5-dk-sensitivity`, Claude Opus #2):** `sensitivity.py` + `test_dk_sensitivity.py` (`28/28 OK`) + `MANIFEST`; 0-conflict 3-way merge with `#219` verified in either merge order.
   - **`PR #71` (`wip/exam-1176`):** queued after `#219` merge -> re-emit DSP + full evidence -> Owner `--approvals` -> unlock **`T8` (`gmk-gears`)**.
   - **`PR #2` (`feat/v1-kit-and-vstripx` -> `main`):** PROTECTED, never touch.
2. **R&D / T8 Prep:** `w8_discrete_preamp_squeeze` frozen in `rd/`; `W25-T8-PREP` (`vdlmu524_2koren/FINDINGS.md`) completing `6/6` T8/M4 pre-staging packages.
3. **Lane B (Factory `:15`) & Lane C (Board 3a `:00`/`:30`):** `W25-OPS-SYNC` synced to `f448bc97`; Board 3a gates `#219`, `#220`, and `W25-OPS-SYNC`.

## Hard Guardrails
- NEVER touch `main`, `PR #2`, `wip/n7-average`, `PR #69`, `gmk-gears`, `.github/workflows/*` via MCP (`403`), or `AGENT_ERRORS.md` (excluded from Board/Aide ops scope).
- `MAX_ZIP <= 5_000_000 B`, stdlib `unittest` only (`0 pytest`, end with `unittest.main(argv=[sys.argv[0]])`), `0` banned binaries/14 tools, Windows MSVC portability, `[FREEZE:LA2A-PULTEC]`, zero self-merge, Anti-False-Done end-to-end verification.
