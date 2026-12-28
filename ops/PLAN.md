# V Doan GMK — Master Plan (v2 Exhaust-Mode)

- **Repo:** `guccigascon-afk/VSTRIPX_FINAL_ALL` | **Dev branch:** `feat/v1-kit-and-vstripx` @ `82431a1d` (`VERSION 0.16.32`)
- **Product repo (frozen):** `gmk-gears` @ `75a4f62` (unfreezes only at `T8`)
- **Live Sync Bus (Single Source of Live State):** GitHub [Issue #62](https://github.com/guccigascon-afk/VSTRIPX_FINAL_ALL/issues/62) (`<!-- GMK_STATE_V1 -->`)

## 1. North Star & 3 Gates to Unfreeze `gmk-gears` (`T8`)
Goal: Reusable white-box analog modeling factory (`gearmodkit`) + automated headless verification (`NMR <= 0 dB` via `os-pick`, `CPU_FAIL = 95%` RT fuse only, 0 1-ear ABX, 0 banned tools) -> DAW-ready, laptop-friendly, hardware-faithful plugins (`gmk-gears`, `V-STRIP X`).

| Gate / Track | Owner | Status | Verified Proof |
| :--- | :--- | :--- | :--- |
| **Gate 1 (`T3` — `MANIFEST` Action)** | Claude | **DONE** | PR `#100` (`09537057`) — `.github/workflows/manifest.yml` removes serial `MANIFEST` merge bottleneck. |
| **Gate 2 (`T5` — SSL 4000 G-Bus R4)** | Claude | **DONE** | PR `#103` (`82431a1d`, CI `52339534516` 3/3 GREEN) — Makeup `0/+10/+20 dB`, Threshold `-20..+20 dBu`, `U4B` off-rail compression, `freeze 7/7`, `anchor 19/19`, `verify-cpp -145..-149 dB`, `os-pick 2x`, `pluginval L10`, 48k stereo CPU `34%/75%`. |
| **Gate 3 (`T4` — 1176LN W2, `PR #71`)** | Claude (+ EC1) | **ONLY BLOCKER TO `T8`** | `EC1` pushed `rd/carbon-1176-fastexp` @ `296ff341` (`-23.5%..-25.5%` CPU, `[AUDIT-GO]`). Next: Claude integrates into `PR #71`, restores non-linear `Q8`, runs full freeze + 3/3 CI. |
| **`T6` (Arsenal Catch-up)** | Factory Swarm | **IN PROGRESS** | 6 commercial `LICENSE` + 4 batches = 21 `UNTRIED` tools verified on Issue `#62`. Ready to fold into `tools.tsv`. |
| **`T7` (Kit Debt, CI, Docs)** | Factory Swarm | **~85% DONE** | `#101` (`57325985`), `#102` (`7d4eed81`), `#104` (`9e2ccaad`), and all prior `P2` items verified on HEAD. Remaining: `selftest` `K6`/`L11` + R&D harvest (`EC2`/`EC4`). |
| **`T8` (Unfreeze `gmk-gears`)** | Board2b + Claude | **QUEUED** | Unlocks immediately after Gate 3 (`PR #71`) merges `[AUDIT-GO]`. |

## 2. Architecture v2 — 2 Hubs + Parallel Subagent Swarm
- **Tầng 0 (GitHub Actions):** `.github/workflows/manifest.yml` handles `MANIFEST` automatically -> **serial 1-slot `MANIFEST` Branch A/B throttling is RETIRED**.
- **Hub 1 — `Board2b` (`:00` / `:30`, Executive Auditor & Bookkeeper):** Zero-trust diff/CI audit -> immediate squash-merge -> same-turn `ops/LEDGER.md` + `ops/PLAN.md` + Issue `#62` sync (never leave `ops/*.md` stale). Pumps parallel disjoint waves onto Issue `#62`.
- **Hub 2 — `Factory` (`:15` + `+12m one_off`, Parallel Swarm Engine):** Pulls **2–3 disjoint slices (`locked_paths` non-overlapping)** per tick from Issue `#62` -> dispatches **2–3 Fresh-Context Implementer subagents in parallel** (clean worktrees, TDD, Tier 0 `rc=0`) -> independent **Fresh-Context Refuting Verifier `[AUDIT-GO]`** -> opens **2–3 parallel PRs** per cycle. Keeps `stall >= 2` circuit breaker.
- **Spearhead — `Claude Code`:** Dedicated exclusively to heavy C++/DSP core & Gate 3 (`PR #71` 1176LN -> `T8` -> `gmk-gears` / `V-STRIP X`).

## 3. Active Parallel Queue — Swarm Wave 1 (Disjoint `locked_paths`)
1. **`S1` (`T7a-selftest-k6-l11`):** Update `gearmodkit/kit/tools/gmk/selftest.py` (`K6`/`L11` accept both `FAIL ngspice tran` and `FAIL ngspice review_job`) + regression test in `gearmodkit/kit/tests/`.
2. **`S2` (`T6-tools-tsv-batch1-4`):** Fold verified 6 `LICENSE` audits + 21 `UNTRIED` tools (Batches 1–4 from Issue `#62`) into `gearmodkit/kit/tools.tsv` (`0` banned tools).
3. **`S3` (`Harvest-EC2-EC4`):** Audit `rd/carbon-vdlmu524` (`834d438d`) and EC2/EC4 R&D outputs; harvest verified, non-conflicting improvements into clean PR(s) or log `[NO-GO]` with raw evidence on Issue `#62`.

## 4. Hard Guardrails (Immutable Without Explicit User Approval)
- NEVER touch `main`, PR `#2`, `wip/n7-average`, frozen `gmk-gears` (`75a4f62`), `.github/workflows/*`, `gmk_dk_runtime.h`, `dk_rt/*.h` (unless explicit C++ slice), or Claude's open PRs.
- Stdlib `unittest` ONLY (`0` `pytest`), `0` banned binaries, `MAX_ZIP <= 5_000_000`, `0` permanently banned tools (`pedalboard`, `Eigen`, `lmfit`, `optuna`, `auraloss`, `visqol`, `Browserbase MCP`, `aliasingMeasurement`, `apify--rag-web-browser`, `pcbparts-mcp` for vintage tubes, `SymPy`, `jafit`, `lcapy`, `PHSI`).
- NEVER use `send_message` to wake Factory (Trap F1 strips `invoke_subagent`); coordinate strictly via Issue `#62`.
