# NEXT_AGENT_PROMPT — Gear Mod Kit (`v0.16.32`, 4-Lane Flow-Like-Water OS)
LEASE: `gearmodkit/kit/MANIFEST`, `gearmodkit/kit/templates/gmk_dk_runtime.h` (auto-rebuilt by `.github/workflows/manifest.yml` — NEVER push manually via MCP), `gearmodkit/kit/tools/gmk/selftest.py`.

## State of Record (`2026-12-30 23:58 NZDT`)
- **Charter (Read First):** **`ops/CONTROL_TOWER.md`** (`< 60` lines — single source of truth; NEVER trust stale Issue `#62` header checklists).
- **Repo/Branch:** `guccigascon-afk/VSTRIPX_FINAL_ALL` · `feat/v1-kit-and-vstripx` @ `dd238b0605738031e3a9689bf5f452939b5f1c1d` (after `a05fd6de`, `89 PRs merged`, `VERSION 0.16.32`) · Bus: **Issue `#62`**.
- **Already Completed (DO NOT RE-DO):** **SSL 4000 G-Bus Blind Exam PASSED & FROZEN** (`PR #95` R3 + `PR #103` R4 `freeze 7/7`, `anchor 19/19`, `pluginval 10` + `#170` `kit/models/ssl_gbus_closed_loop.lib`); `M3a`/`M3b` + Waves 17–23 (`#175` MOSFET `kind==11`, `#185` 12BH7A/6AQ5A, `#191` `w12_rude_tube_stale_state` promoted, `#192`, `#197` `AG-D5` `vdlmu524_varimu.lib`, `#202` `A3-6AS6` pentode g3 guard, `#203` `A1` AVX2 LU 9–16 ports, `#207`/`#208` `W23` `198/198` `kit/tests/*.py` at `0` bare `open()` & `_LEGACY_BARE_OPEN_CAPS` `119->15`, `#210` `A2` DK absurd-sample guards). `s13a_schur_complement` **FALSIFIED** (`#190`).

## True Remaining Critical Path (Before `T8` Unfreeze `gmk-gears`)
1. **Open PRs (CI / Rebase):** `PR #209` (`fix/a3-core-open-hygiene`, rebase onto `a05fd6de` for `MANIFEST` + `test_no_unclosed_files.py`) and `PR #211` (`feat/dk-os6`, `--os 6` Q8 live `101.5/102.1%` vs `121.5%` orig on Claude host, `-5.2 dB` NMR).
2. **Lane A (Claude):** Complete `audit-4b` + `verify-cpp` @ `6x` -> unblock **`1176LN` (`PR #71` @ `124a57dd`)** -> Owner `--approvals` -> unlock `T8`.
3. **Lane D (Antigravity):** Finish **`AG-D6`** (`#8218542468`, `rd/vstripx_stress/` -> `kit/tools/extra/dk_stress*`). Only **`1`** unpromoted `rd/` item remains afterward: `w8_discrete_preamp_squeeze` (AVX2 packing only).
4. **Lane B (Factory `:15`) & Lane C (Board 3a `:00`/`:30`):** After `#209` & `AG-D6` release `MANIFEST`, run `W24-T1a` (`kit/tools/*` bare `open()` cleanup, 8 files + `manifest --update && --check`; `s1_check.py` single-file) and drop the final 2 `kit/tests/*` entries in `_LEGACY_BARE_OPEN_CAPS` (`15->13`); Board 3a rotates Bus `#62` (`270` comments) after `#209` & `#211` merge.

## Hard Guardrails
- NEVER touch `main`, `PR #2`, `wip/n7-average`, `PR #69`, `gmk-gears`, `.github/workflows/*` via MCP (`403`), or `AGENT_ERRORS.md` (excluded from Board/Aide ops scope).
- `MAX_ZIP <= 5_000_000 B`, stdlib `unittest` only (`0 pytest`, end with `unittest.main(argv=[sys.argv[0]])`), `0` banned binaries/14 tools, Windows MSVC portability, `[FREEZE:LA2A-PULTEC]`, zero self-merge, Anti-False-Done end-to-end verification.
