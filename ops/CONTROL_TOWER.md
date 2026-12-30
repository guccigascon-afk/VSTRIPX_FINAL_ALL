---
repo: guccigascon-afk/VSTRIPX_FINAL_ALL
branch: feat/v1-kit-and-vstripx
bus_issue: 62
updated_sha: f448bc97edcaadd80b709900abc41a04b2fa128a
merge_gate: Board3a
budget_policy: single_verification_per_pr
---

# GMK Control Tower Charter

**Supreme Law:** `QUALITY > TIME PRESSURE`. **100% KIT-ONLY (`gearmodkit/kit/*`)** — `gmk-gears` (`75a4f62`) FROZEN until `T8` (W2 `1176LN` PASS + Owner sign-off). Two-way zero-relay coordination runs strictly on **Issue `#62`**.

## Verified Completed Milestones (DO NOT RE-DO)
- **Wave 4 — SSL 4000 G-Bus Blind Exam: ALREADY PASSED & FROZEN** (`PR #95` R3 + **`PR #103` R4** `3/3 CI`, `freeze 7/7`, `anchor 19/19`, `pluginval 10` + `#124/#136/#139/#151` + **`#170`** `kit/models/ssl_gbus_closed_loop.lib`). `PR #67` (`wip/exam-ssl-gbus`) rejected/closed.
- **Wave 1, Wave 3 (`M3a`), Wave 5 (`M3b`), Waves 17–24:** Merged through **`96 PRs`** (`f448bc97` `chore(ops): sync LEDGER.md after merge`, `VERSION 0.16.32`, `MANIFEST 119` entries, **`0` bare `open()` across `262/262` `gearmodkit/kit/*.py`**, `_LEGACY_BARE_OPEN_CAPS = {}`): `#208` (`119->15`), `#209` (`A3`), `#210` (`A2`), `#211` (`63b4b87c`, `--os 6` 3x step), `#212` (`W24-OPS-SYNC`), `#214` (`6fb625c1`, `AG-D6` `dk_stress`), `#215` (`c681c242`, `10->8`), **`#217`** (`W24-T1a`, `49aa2f06`: closed final `50->0` bare `open()` across 8 `kit/tools/` files on `261` files), **`#218`** (`A4-GATE-AUDIT`, `919d0260`: gates reject NaN/cut/misparsed evidence, `48/48` tests, added `test_a4_gate_audit.py` -> `262/262`).
- **Falsified / Closed `rd/` (DO NOT promote):** `s13a_schur_complement` (4–25x slower on diode ladder, `#190` / `#8206420489`), `w6_tube_15khz_profile` (superseded by `#162`).
- **R&D / T8 Prep (`6` M4 dirs):** `w8_discrete_preamp_squeeze` frozen in `rd/`; `W25-T8-PREP` (`vdlmu524_2koren/FINDINGS.md`) completing `6/6` T8/M4 pre-staging packages (`audit_6as6_pin7`, `vdlmu524_2koren`, `w13_mp573_t2_sat_vbbe_sweep`, `w6_1176_sources_manifest`, `w7_ssl_gbus_prep`, `w8_ssl_gbus_timing_sweep`). **Frozen (`5` dirs):** `[FREEZE:LA2A-PULTEC]`.

## 4 Lanes & Active Critical Path (0% Overlap)
- **Lane A — Claude #1 (`PR #219`, `feat/dk-vec-newton`):** AVX2 9–16 port Newton loop, 1176LN Q8 live `62.5–63.1%` core @ 48k, `63.5–64.4%` @ 96k, `79.5–80.3%` @ 192k (vs `101.6–102.6%` at 6x `#211`, `122.2–123.3%` orig); touches `dk_rt/*`, `gmk_dk_runtime.h`, `MANIFEST`; CI running. **Claude Opus #2 (`PR #220`, `feat/a5-dk-sensitivity`):** `sensitivity.py` + `test_dk_sensitivity.py` (`28/28 OK`) + `MANIFEST`; 0-conflict 3-way merge with `#219` verified in either merge order.
- **Lane B — Factory Swarm (`:15`):** `W25-OPS-SYNC` (`ops/CONTROL_TOWER.md`, `gearmodkit/docs/NEXT_AGENT_PROMPT.md`, `ops/ZERO_DROP_MASTER_LEDGER.md` synced to `f448bc97`).
- **Lane C — Board 3a (`:00`/`:30`):** Single Zero-Trust merge gate (`Làm ≠ Kiểm`) for `#219`, `#220`, `W25-OPS-SYNC`; after `#219` merges, re-emit **`1176LN` (`PR #71` `wip/exam-1176`)** DSP + full evidence -> Owner `--approvals` -> unlock **`T8` (`gmk-gears`)**.
- **Lane D — Antigravity / T8 Prep:** `AG-D6` merged (`#214`); complete `W25-T8-PREP` (`6/6` pre-staging packages); `w8_discrete_preamp_squeeze` frozen in `rd/`.

## Non-Negotiable Gates & Protected Refs
- **Single Verification Budget:** Author targeted TDD -> CI full matrix -> **1** Fresh-Context Verifier pinned to exact SHA -> squash-merge + `[MERGED]`. Zero self-merge. Anti-False-Done: verify end-to-end on live `HEAD` and read latest `[CLAIM]`/`[COUNTER]` before declaring done.
- **Hard Contracts:** `MAX_ZIP <= 5_000_000 B`, stdlib `unittest` only (`0 pytest`, end with `unittest.main(argv=[sys.argv[0]])`), `0` banned binaries/14 tools, MSVC portability, `[FREEZE:LA2A-PULTEC]`, `gmk-gears` FROZEN until `T8`.
- **Protected (NEVER touch):** `main` (`d6085a12`), `PR #2` (`feat/v1-kit-and-vstripx` -> `main`), `wip/n7-average`, `PR #69`, `.github/workflows/*`, `gmk-gears`. **Excluded:** Do NOT read, sync, or touch `gearmodkit/docs/AGENT_ERRORS.md`.
