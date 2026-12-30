---
repo: guccigascon-afk/VSTRIPX_FINAL_ALL
branch: feat/v1-kit-and-vstripx
bus_issue: 62
updated_sha: 070ad65a920c7bd7cc1d523464f2922f161420c3
merge_gate: Board3a
budget_policy: single_verification_per_pr
---

# GMK Control Tower Charter

**Supreme Law:** `QUALITY > TIME PRESSURE`. **100% KIT-ONLY (`gearmodkit/kit/*`)** — zero unrequested plain VST3 builds (`gmk-gears` FROZEN until T8). Two-way zero-relay coordination runs strictly on **Issue `#62`**.

## 4 Lanes & File Locks (0% Overlap)
- **Lane A — Claude Opus (Chief C++ / Numerical):** Exclusive owner of `gearmodkit/kit/templates/dk_rt/*`, `gearmodkit/kit/templates/gmk_dk_runtime.h`, `gearmodkit/kit/tools/gmk/dk/{setup,emit,partition}.py` (Chan/`RPAR`), `dk_engine.py`, `PR #71` (`wip/exam-1176`), and final `PR #2` audit.
- **Lane B — Factory Swarm (`:15`):** Python `gearmodkit/kit/` tools/models/tests and `gearmodkit/rd/` hygiene (`W15-T3` `sources.py`, `W16-T1` `open()` cleanup, `W16-T2` AST contract gate). Zero touch to `dk_rt/*`, `gmk_dk_runtime.h`, `dk/setup.py`, or `ops/*`.
- **Lane C — Board 3a (`:00`/`:30`) + Trợ Lý (`:45`):** Single Zero-Trust merge gate (Board 3a), fast static hygiene (`<30s`), Zero-Drop sweep, and batched `ops/*` + `gearmodkit/docs/NEXT_AGENT_PROMPT.md` sync every 4–6 merges.
- **Lane D — Antigravity (Devbox):** Heavy `ngspice`/stress benchmarks skipped by fast CI (`[AG-BENCH]`) and standalone non-`dk_rt` `rd/` -> `kit/` promotions (`AG-D1`: e.g. `vstrix_shared_os`, `vstripx_stress`, `w12_ssl_gbus_closed_loop`). Claim `locked_paths` on `#62` first.

## Active Priority Queue
1. **Lane A (Claude):** `AG-P3` (`PR #166`, 3/3 CI GREEN, in Board 3a Tier-3 audit) -> **`AG-P5`** (Chan Core `kind==12`, `GMK_DEV_MASK 0xFFFu->0x1FFFu`, `RPAR`) -> `AG-P4` (`T_K`) -> `AG-P6/P7` -> `PR #71` (1176LN) -> `PR #2`.
2. **Lane B (Factory):** `W15-T3` (`sources.py` `with open(...)` single-file push) -> `W16-T1` (`kit/tests/` `open()` cleanup) -> `W16-T2` (kit+rd AST contract gate).
3. **Lane D (Antigravity):** Heavy-bench sweep on live HEAD -> `AG-D1` non-`dk_rt` promotion.

## Non-Negotiable Gates & Budget Policy
- **Single Verification Budget:** Author runs targeted TDD + fast contracts -> GitHub Actions CI runs full matrix -> Board 3a runs **1** Fresh-Context Refuting Verifier **only after 3/3 CI GREEN**. Trợ Lý runs fast static hygiene only (no duplicate heavy C++ suites).
- **Hard Contracts:** `MAX_ZIP <= 5_000_000 B` (alert `>= 4.5 MB`), stdlib `unittest` only (`0 pytest`, end with `unittest.main(argv=[sys.argv[0]])`), `0` banned binaries (`.wav/.vst3/.so/.dll/.exe/.dylib/.a`), `0/14` banned tools, Windows MSVC portability (`#if defined(_MSC_VER)`, `0` bare `M_PI`), `[FREEZE:LA2A-PULTEC]`, `gmk-gears` FROZEN, zero self-merge.

## Protected Refs & Scope Exclusions
- **Protected (NEVER touch):** `main` (`d6085a12`), `PR #2`, `wip/n7-average`, `PR #69`, `.github/workflows/*` (MCP `403`), `gmk-gears`.
- **Hard Scope Exclusion:** `gearmodkit/docs/AGENT_ERRORS.md` is **explicitly excluded** from Board 3a and Trợ Lý `ops/` scope — do **NOT** read, sync, or touch `AGENT_ERRORS.md`.
