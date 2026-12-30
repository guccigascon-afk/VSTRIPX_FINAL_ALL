---
repo: guccigascon-afk/VSTRIPX_FINAL_ALL
branch: feat/v1-kit-and-vstripx
bus_issue: 62
updated_sha: 31fce1648b02a1f65ba5148b2f3b7abad1944f46
merge_gate: Board3a
budget_policy: single_verification_per_pr
---

# GMK Control Tower Charter

**Supreme Law:** `QUALITY > TIME PRESSURE`. **100% KIT-ONLY (`gearmodkit/kit/*`)** — `gmk-gears` (`75a4f62`) FROZEN until `T8` (W2 `1176LN` PASS + Owner sign-off). Two-way zero-relay coordination runs strictly on **Issue `#62`** (rotate Bus `>200` comments after `#175`–`#179` merge).

## Verified Completed Milestones (DO NOT RE-DO)
- **Wave 4 — SSL 4000 G-Bus Blind Exam: ALREADY PASSED & FROZEN** (`PR #95` R3 + **`PR #103` R4** `3/3 CI`, `freeze 7/7`, `anchor 19/19`, `pluginval 10` + `#124/#136/#139/#151` + **`#170`** `kit/models/ssl_gbus_closed_loop.lib`). `PR #67` (`wip/exam-ssl-gbus`) rejected/closed.
- **Wave 1, Wave 3 (`M3a` core), Wave 5 (`M3b`):** Merged through **54 PRs** (`#166` refused-sample, `#167` charter/ledger-sync, `#168` `sources.py`, `#169` AST ratchet, `#170` SSL G-Bus model, `#171/#172` 168 bare `open()` -> 0, `#173` Chan `kind==12` `GMK_DEV_MASK=0x1FFFu`, `#174` `gmk_shared_os.h`).
- **Falsified / Closed `rd/` (DO NOT promote):** `s13a_schur_complement` (4–25x slower on diode ladder, `#8206420489`), `w6_tube_15khz_profile` (superseded by `#162`).
- **Deferred to `M4 (gmk-gears)` (`6` dirs):** `audit_6as6_pin7`, `vdlmu524_2koren`, `w13_mp573_t2_sat_vbbe_sweep`, `w6_1176_sources_manifest`, `w7_ssl_gbus_prep`, `w8_ssl_gbus_timing_sweep`. **Frozen (`5` dirs):** `[FREEZE:LA2A-PULTEC]`.

## 4 Lanes & Active Critical Path (0% Overlap)
- **Lane A — Claude Opus (C++ Core):** `PR #175` (`AG-P6` MOSFET `f5818c5f`, 0 code blockers, awaiting `selftest`) -> rebase & open **`AG-P4`** (`feat/ag-p4-thermal @ 1d34fd02`, 3 real `--temp` bugs; 6-file hunk rebase after `#175`) -> **`1176LN` (`PR #71` @ `124a57dd`)** unblock (sync `2N3707_LOW` `#165` + `tp_map.tsv:6,10`, re-emit `ua1176_dk.h` with `#142` AVX2 `col20`, measure `Q8` live CPU `<= 95%`, clear `hph.txt`).
- **Lane B — Factory Swarm (`:15`):** `PR #176`–`#179` (`W17-T1a..d`, all 4 `[AUDIT-GO]`, 234 bare `open()` -> 0, ratchet `133->119`, awaiting CI) -> burn down remaining `_LEGACY_BARE_OPEN_CAPS` + `kit/tests/s1_ready.py:10`.
- **Lane C — Board 3a (`:00`/`:30`):** Single Zero-Trust merge gate (`Làm ≠ Kiểm`), Bus rotation (`#62` -> new Bus after `#175`–`#179`), prune 4 verified-dead branches (`docs/aide-sync-ops-3fb7097a`, `feat/w6-t1-usedamp-newton`, `wip/blind-rooms`, `wip/part-cpu`). Trợ Lý on-demand only (no duplicate pre-audits).
- **Lane D — Antigravity (Devbox):** Only **2** `rd/` items left to promote to `kit/`: `w12_rude_tube_stale_state` (Landmine #5 `reset()` guard) + `w8_discrete_preamp_squeeze` (AVX2 packing `17.97 us/smp` only, skip falsified variants), plus `1176LN` evidence hygiene (`PROXY` cleanup) and heavy benches.

## Non-Negotiable Gates & Protected Refs
- **Single Verification Budget:** Author targeted TDD -> CI full matrix -> **1** Fresh-Context Verifier pinned to exact SHA -> squash-merge + `[MERGED]`. Zero self-merge. Anti-False-Done: verify end-to-end on live `HEAD` and read latest `[CLAIM]`/`[COUNTER]` before declaring done.
- **Hard Contracts:** `MAX_ZIP <= 5_000_000 B`, stdlib `unittest` only (`0 pytest`, end with `unittest.main(argv=[sys.argv[0]])`), `0` banned binaries/14 tools, MSVC portability, `[FREEZE:LA2A-PULTEC]`, `gmk-gears` FROZEN until `T8`.
- **Protected (NEVER touch):** `main` (`d6085a12`), `PR #2`, `wip/n7-average`, `PR #69`, `.github/workflows/*`, `gmk-gears`. **Excluded:** Do NOT read, sync, or touch `gearmodkit/docs/AGENT_ERRORS.md`.
