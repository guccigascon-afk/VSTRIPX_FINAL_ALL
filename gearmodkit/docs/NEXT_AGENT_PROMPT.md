# NEXT_AGENT_PROMPT — Gear Mod Kit (`v0.16.32`, 4-Lane Flow-Like-Water OS)
LEASE: `gearmodkit/kit/MANIFEST`, `gearmodkit/kit/templates/gmk_dk_runtime.h` (auto-rebuilt by `.github/workflows/manifest.yml` — NEVER push manually via MCP), `gearmodkit/kit/tools/gmk/selftest.py`.

## State of Record
- **Charter (Read First):** **`ops/CONTROL_TOWER.md`** (`< 60` lines — single source of truth for all 4 lanes).
- **Repo/Branch:** `guccigascon-afk/VSTRIPX_FINAL_ALL` · `feat/v1-kit-and-vstripx` @ `070ad65a` (`45 PRs merged`, `VERSION 0.16.32`) · Bus: **Issue `#62`**.
- **Supreme Law:** `QUALITY > TIME PRESSURE`. **100% KIT-ONLY (`gearmodkit/kit/*`)** — `gmk-gears` FROZEN until T8; `[FREEZE:LA2A-PULTEC]`.
- **Recent Landings:** `#154` (W13-T1), `#156` (W9-T2), `#158` (W14-T2), `#159` (W14-T1 14/14 banned tools), `#160` (W14-T3), `#162` (AG-P1 `tubesOnly()`), `#163` (AG-P2 `cache.py`), `#164` (W15-T1), `#165` (W15-T2 `audio_promoted_rd.lib`).

## Active 4-Lane Queue (0% Overlap, Claim on Issue `#62` Before Editing)
- **Lane A (Claude Opus — C++ Core):** `PR #166` (`AG-P3` `78532f3a`, 3/3 CI GREEN, in Board 3a Tier-3 audit) -> **`AG-P5`** (Chan Core `kind==12`, `GMK_DEV_MASK 0xFFFu->0x1FFFu`, `RPAR`) -> `AG-P4` (`T_K`) -> `AG-P6/P7` -> `PR #71` (1176LN) -> `PR #2`.
- **Lane B (Factory Swarm `:15` — Python Kit/Hygiene):** `W15-T3` (`sources.py` `with open(...)`) -> `W16-T1` (`kit/tests/` `open()` cleanup) -> `W16-T2` (`kit/`+`rd/` AST contract gate).
- **Lane C (Board 3a `:00`/`:30` + Trợ Lý `:45`):** Single Zero-Trust merge gate (only after 3/3 CI GREEN), fast static hygiene, batched `ops/*` sync.
- **Lane D (Antigravity Devbox):** Heavy `ngspice`/stress suites skipped by fast CI (`[AG-BENCH]`) + non-`dk_rt` `rd/` -> `kit/` promotions (`AG-D1`).

## Hard Guardrails
- NEVER touch `main`, `PR #2`, `wip/n7-average`, `PR #69`, `gmk-gears`, `.github/workflows/*` via MCP (`403`), or `AGENT_ERRORS.md` (excluded from Board/Aide ops scope).
- `MAX_ZIP <= 5_000_000 B`, stdlib `unittest` only (`0 pytest`, end with `unittest.main(argv=[sys.argv[0]])`), `0` banned binaries (`.wav/.vst3/.so/.dll/.exe/.dylib/.a`), `0/14` banned tools (`pedalboard`, `Eigen`, `lmfit`, `optuna`, `auraloss`, `visqol`, `Browserbase MCP`, `aliasingMeasurement`, `apify--rag-web-browser`, `pcbparts-mcp` vintage tubes, `SymPy`, `jafit`, `lcapy`, `PHSI`).
- Single Verification Budget + raw-log iron law: exact SHA, `rc=0`, slim zip bytes, and F7 `0 B diff` on every PR; zero self-merge.
