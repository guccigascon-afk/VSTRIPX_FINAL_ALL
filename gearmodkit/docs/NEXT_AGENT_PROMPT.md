# NEXT_AGENT_PROMPT — Gear Mod Kit (`v0.16.32`, 100% NO-CLAUDE, FULL OPERATION)
LEASE: `gearmodkit/kit/MANIFEST`, `gearmodkit/kit/dk_rt/gmk_dk_runtime.h` (auto-rebuilt by `.github/workflows/manifest.yml` — NEVER push manually), `gearmodkit/kit/tools/gmk/selftest.py`.

## State of Record
- **Repo/Branch:** `guccigascon-afk/VSTRIPX_FINAL_ALL` · `feat/v1-kit-and-vstripx` · Bus: **Issue `#62`** (`<!-- GMK_STATE_V1 -->`) · Zero-Drop Ledger: **`ops/ZERO_DROP_MASTER_LEDGER.md`** (45 rows, `S1`–`S14`).
- **Mode:** **100% NO-CLAUDE AUTONOMOUS** (Claude OFF — zero `[TO:CLAUDE]` tags). **3 Hubs:** Board2b (`:00`/`:30` audit/merge), Factory Swarm (`:15`), Antigravity (local `git` for `>100 KB`, `.github/workflows/*`, C++/DSP).
- **Product Repo:** `gmk-gears` @ `75a4f62` (**FROZEN** until `T8`).
- **Done:** Gate 1 & 2 (`PR #83`–`#106` incl. `EC2` `#106`, `EC3` `#102`, `manifest.yml` `#100`) + **`PR #108`** (`S6a` EC7 harvest) **MERGED**.

## Active Queue (`S1`–`S14`, Disjoint `locked_paths`)
- **PR `#109` (`S7`, Antigravity)** & **PR `#110` (`S8a`, Antigravity):** Content `[AUDIT-GO]` (`D-04` 21/21 verified in `#109`), awaiting final `selftest` CI GREEN -> Board2b squash-merge.
- **Factory (`:15`):** `S6b` (push local `a8221761` `EC4` `21eb4a2e`, do NOT open duplicate `S8a`), `S8b` (`57 TODO` + `28 SKIM` -> `0/0` after `#110`), `S9a`/`S9b` (`Batch 6` + `EC6` + `EF86` + 6 S5 tools), `S12a` (`6AS6 pin 7`).
- **Antigravity (`T4` / `S1` / `S10`–`S14`):** `S1` (`gearmodkit/kit/tools/gmk/selftest.py` diff `200ac139`), `S10` (`rd/carbon-1176-w2-ready`: `01a09d3c` + `resetStatesToDC()` + nonlinear `Q8` -> replace/close `PR #71`), `S11a/b/c` (3 EC7 runtime defects), `S12b/c` (`Hypothesis` non-pytest + `CURVE_TYPES` `OPAMP`/`MOSFET`), `S13a/b/c` (`Schur`/`Chan`/`MOSFET` `dk`), `S14` (`.github/workflows/ledger-sync.yml`).

## Hard Guardrails (Lines 26–28)
- NEVER touch `main`, `PR #2`, `wip/n7-average`, `PR #69`, `PR #71` directly, frozen `gmk-gears`, `.github/workflows/*` via MCP (`403`), or manually push `gmk_dk_runtime.h`.
- `0 pytest`, `0` banned binaries (`.wav/.vst3/.so/.dll/.exe`), `0` banned tools (`pedalboard`, `Eigen`, `lmfit`, `optuna`, `auraloss`, `visqol`, `Browserbase MCP`, `aliasingMeasurement`, `apify--rag-web-browser`, `pcbparts-mcp` vintage tubes, `SymPy`, `jafit`, `lcapy`, `PHSI`).
- Raw-log iron law: every claim requires exact commit SHA, `rc=0`, and post-push SHA-256 / `0 B` diff verification.
