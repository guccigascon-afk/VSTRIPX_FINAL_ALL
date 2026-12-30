---
repo: guccigascon-afk/VSTRIPX_FINAL_ALL
branch: feat/v1-kit-and-vstripx
bus_issue: 62
updated_sha: dd238b0605738031e3a9689bf5f452939b5f1c1d
merge_gate: Board3a
budget_policy: single_verification_per_pr
---

# GMK Control Tower Charter

**Supreme Law:** `QUALITY > TIME PRESSURE`. **100% KIT-ONLY (`gearmodkit/kit/*`)** — `gmk-gears` (`75a4f62`) FROZEN until `T8` (W2 `1176LN` PASS + Owner sign-off). Two-way zero-relay coordination runs strictly on **Issue `#62`** (rotate Bus after `#209` & `#211` finish).

## Verified Completed Milestones (DO NOT RE-DO)
- **Wave 4 — SSL 4000 G-Bus Blind Exam: ALREADY PASSED & FROZEN** (`PR #95` R3 + **`PR #103` R4** `3/3 CI`, `freeze 7/7`, `anchor 19/19`, `pluginval 10` + `#124/#136/#139/#151` + **`#170`** `kit/models/ssl_gbus_closed_loop.lib`). `PR #67` (`wip/exam-ssl-gbus`) rejected/closed.
- **Wave 1, Wave 3 (`M3a`), Wave 5 (`M3b`), Waves 17–23:** Merged through **`89 PRs`** (`a05fd6de` + `LEDGER.md` sync `dd238b06`): `#175` (MOSFET `kind==11`), `#185` (12BH7A/6AQ5A), `#191` (`w12_rude_tube_stale_state` `reset()` guard), `#192`, `#197` (`AG-D5` `vdlmu524_varimu.lib`), `#202` (`A3-6AS6` pentode g3 guard), `#203` (`A1` AVX2 LU 9–16 ports), `#207`/`#208` (`W23`: all `198/198` `kit/tests/*.py` at `0` bare `open()`, `_LEGACY_BARE_OPEN_CAPS` `119->15`), `#210` (`A2` DK absurd-sample guards).
- **Falsified / Closed `rd/` (DO NOT promote):** `s13a_schur_complement` (4–25x slower on diode ladder, `#190` / `#8206420489`), `w6_tube_15khz_profile` (superseded by `#162`).
- **Deferred to `M4 (gmk-gears)` (`6` dirs):** `audit_6as6_pin7`, `vdlmu524_2koren`, `w13_mp573_t2_sat_vbbe_sweep`, `w6_1176_sources_manifest`, `w7_ssl_gbus_prep`, `w8_ssl_gbus_timing_sweep`. **Frozen (`5` dirs):** `[FREEZE:LA2A-PULTEC]`.

## 4 Lanes & Active Critical Path (0% Overlap)
- **Lane A — Claude Opus (C++ Core):** Rebase **`PR #209`** (`fix/a3-core-open-hygiene`, `MANIFEST` + `test_no_unclosed_files.py` after `#208`/`#210`); land **`PR #211`** (`feat/dk-os6`, `6x` Q8 live `101.5/102.1%` vs `121.5%` orig on Claude host, `-5.2 dB` NMR) -> complete `audit-4b` + `verify-cpp` @ `6x` -> unblock **`1176LN` (`PR #71` @ `124a57dd`)** -> Owner `--approvals`.
- **Lane B — Factory Swarm (`:15`):** `W24-OPS-SYNC` (`ops/CONTROL_TOWER.md`, `NEXT_AGENT_PROMPT.md`). `W24-T1a` (`kit/tools/*` bare `open()` cleanup, 8 files) **gated behind `MANIFEST` release** from `#209` & `AG-D6` (all 8 files are tracked in `MANIFEST`), followed by trimming the final 2 `kit/tests/*` entries in `_LEGACY_BARE_OPEN_CAPS` (`15->13`).
- **Lane C — Board 3a (`:00`/`:30`):** Single Zero-Trust merge gate (`Làm ≠ Kiểm`) for `#209`, `#211`, `AG-D6`, `W24-OPS-SYNC`; rotate Bus `#62` (`270` comments) once `#209` & `#211` finish.
- **Lane D — Antigravity (Devbox):** `AG-D6` claimed (`#8218542468`, `rd/vstripx_stress/` -> `kit/tools/extra/dk_stress*`). Only **`1`** unpromoted `rd/` item remains afterward: `w8_discrete_preamp_squeeze` (AVX2 packing only, skip falsified variants).

## Non-Negotiable Gates & Protected Refs
- **Single Verification Budget:** Author targeted TDD -> CI full matrix -> **1** Fresh-Context Verifier pinned to exact SHA -> squash-merge + `[MERGED]`. Zero self-merge. Anti-False-Done: verify end-to-end on live `HEAD` and read latest `[CLAIM]`/`[COUNTER]` before declaring done.
- **Hard Contracts:** `MAX_ZIP <= 5_000_000 B`, stdlib `unittest` only (`0 pytest`, end with `unittest.main(argv=[sys.argv[0]])`), `0` banned binaries/14 tools, MSVC portability, `[FREEZE:LA2A-PULTEC]`, `gmk-gears` FROZEN until `T8`.
- **Protected (NEVER touch):** `main` (`d6085a12`), `PR #2`, `wip/n7-average`, `PR #69`, `.github/workflows/*`, `gmk-gears`. **Excluded:** Do NOT read, sync, or touch `gearmodkit/docs/AGENT_ERRORS.md`.
