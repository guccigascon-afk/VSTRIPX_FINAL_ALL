# NEXT_AGENT_PROMPT — Gear Mod Kit (`v0.16.32`, 4-Lane Flow-Like-Water OS)
LEASE: `gearmodkit/kit/MANIFEST`, `gearmodkit/kit/templates/gmk_dk_runtime.h` (auto-rebuilt by `.github/workflows/manifest.yml` — NEVER push manually via MCP), `gearmodkit/kit/tools/gmk/selftest.py`.

## State of Record (`2026-12-30 14:55 NZDT`)
- **Charter (Read First):** **`ops/CONTROL_TOWER.md`** (`< 60` lines — single source of truth; NEVER trust stale Issue `#62` header checklists).
- **Repo/Branch:** `guccigascon-afk/VSTRIPX_FINAL_ALL` · `feat/v1-kit-and-vstripx` @ `31fce1648b02a1f65ba5148b2f3b7abad1944f46` (`54 PRs merged`, `VERSION 0.16.32`) · Bus: **Issue `#62`**.
- **Already Completed (DO NOT RE-DO):** **SSL 4000 G-Bus Blind Exam PASSED & FROZEN** (`PR #95` R3 + `PR #103` R4 `freeze 7/7`, `anchor 19/19`, `pluginval 10` + `#170` `kit/models/ssl_gbus_closed_loop.lib`); `M3a` core (`#166`, `#173` Chan `kind==12` `0x1FFFu`, `#174` `gmk_shared_os.h`); `M3b` (`#159`, `#163`); `W15/W16` (`#168`, `#169` AST ratchet, `#171`, `#172`). `s13a_schur_complement` **FALSIFIED** (4–25x slower).

## True Remaining Critical Path (Before `T8` Unfreeze `gmk-gears`)
1. **Merge Open PRs (0% overlap):** `PR #175` (`AG-P6` MOSFET `f5818c5f`, 0 code blockers, awaiting `selftest`) + `PR #176`–`#179` (`W17-T1a..d`, all 4 `[AUDIT-GO]`, 234 bare `open()` -> 0, ratchet `133->119`, awaiting CI).
2. **Lane A (Claude):** Rebase & open `AG-P4` (`feat/ag-p4-thermal @ 1d34fd02`, 3 real `--temp` bugs; 6-file rebase after `#175`) -> unblock **`1176LN` (`PR #71` @ `124a57dd`)**: sync `2N3707_LOW` (`#165`) + `tp_map.tsv:6,10`, re-emit `ua1176_dk.h` with `#142` AVX2 `col20`, measure `Q8` live CPU `<= 95%`, clear `hph.txt` -> Owner `--approvals` -> unlock `T8`.
3. **Lane D (Antigravity):** Promote the last **2** `rd/` items to `kit/` (`w12_rude_tube_stale_state` `reset()` guard + `w8_discrete_preamp_squeeze` AVX2 packing only) + `1176LN` `PROXY` evidence cleanup.
4. **Lane B (Factory `:15`) & Lane C (Board 3a `:00`/`:30`):** Burn down remaining `_LEGACY_BARE_OPEN_CAPS` (`s1_ready.py:10`); rotate Bus `#62` (`>220` comments) and prune 4 dead branches (`docs/aide-sync-ops-3fb7097a`, `feat/w6-t1-usedamp-newton`, `wip/blind-rooms`, `wip/part-cpu`).

## Hard Guardrails
- NEVER touch `main`, `PR #2`, `wip/n7-average`, `PR #69`, `gmk-gears`, `.github/workflows/*` via MCP (`403`), or `AGENT_ERRORS.md` (excluded from Board/Aide ops scope).
- `MAX_ZIP <= 5_000_000 B`, stdlib `unittest` only (`0 pytest`, end with `unittest.main(argv=[sys.argv[0]])`), `0` banned binaries/14 tools, Windows MSVC portability, `[FREEZE:LA2A-PULTEC]`, zero self-merge, Anti-False-Done end-to-end verification.
