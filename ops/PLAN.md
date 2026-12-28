# V Doan GMK — Master Plan (v2 Exhaust-Mode)

- **Repo:** `guccigascon-afk/VSTRIPX_FINAL_ALL` | **Dev branch:** `feat/v1-kit-and-vstripx` @ `4416e2ef` (`VERSION 0.16.32`)
- **Product repo (frozen):** `gmk-gears` @ `75a4f62` (unfreezes only at `T8`)
- **Live Sync Bus (Single Source of Live State):** GitHub [Issue #62](https://github.com/guccigascon-afk/VSTRIPX_FINAL_ALL/issues/62) (`<!-- GMK_STATE_V1 -->`)

## 1. North Star & 3 Gates to Unfreeze `gmk-gears` (`T8`)
Goal: Reusable white-box analog modeling factory (`gearmodkit`) + automated headless verification (`NMR <= 0 dB` via `os-pick`, `CPU_FAIL = 95%` RT fuse only, 0 1-ear ABX, 0 banned tools) -> DAW-ready, laptop-friendly, hardware-faithful plugins (`gmk-gears`, `V-STRIP X`).

| Gate / Track | Owner | Status | Verified Proof |
| :--- | :--- | :--- | :--- |
| **Gate 1 (`T3` — `MANIFEST` Action)** | Claude | **DONE** | PR `#100` (`09537057`) — `.github/workflows/manifest.yml` removes serial `MANIFEST` merge bottleneck. |
| **Gate 2 (`T5` — SSL 4000 G-Bus R4)** | Claude | **DONE** | PR `#103` (`82431a1d`, CI `52339534516` 3/3 GREEN) — Makeup `0/+10/+20 dB`, Threshold `-20..+20 dBu`, `U4B` off-rail compression, `freeze 7/7`, `anchor 19/19`, `verify-cpp -145..-149 dB`, `os-pick 2x`, `pluginval L10`, 48k stereo CPU `34%/75%`. |
| **Gate 3 (`T4` — 1176LN W2, `PR #71`)** | Claude (+ EC1/EC5) | **ONLY BLOCKER TO `T8`** | `EC1` pushed `rd/carbon-1176-fastexp` @ `ce5811dd` (`-23.5%..-25.5%` CPU, `[AUDIT-GO]`); `EC5` pushed `rd/carbon-1176-hf-all` @ `01a09d3c` (`-14.91%..-24.59%` HF/ALL-mode, `7/7` mutants KILLED, `-300 dB` bit-exact, `[AUDIT-GO]`); `EC7` pushed `rd/carbon-vstripx-stress` @ `164a9fe1` (`[AUDIT-GO]`). Next: Claude integrates into `PR #71`, restores non-linear `Q8`, runs full freeze + 3/3 CI. |
| **`T6` (Arsenal Catch-up)** | Factory Swarm | **IN PROGRESS** | 6 commercial `LICENSE` + 5 batches = 26 `UNTRIED` tools verified on Issue `#62` + `S4` `refs/soundskulptor` 7/7 TSV audited. Ready to fold into `tools.tsv`. |
| **`T7` (Kit Debt, CI, Docs)** | Factory Swarm | **~90% DONE** | `#101` (`57325985`), `#102` (`7d4eed81`), `#104` (`9e2ccaad`), `#106` (`42694764`, `vdlmu524_2koren`), and all prior `P2` items verified on HEAD. Remaining: `selftest` `K6`/`L11` + R&D harvest (`EC7`). |
| **`T8` (Unfreeze `gmk-gears`)** | Board2b + Claude | **QUEUED** | Unlocks immediately after Gate 3 (`PR #71`) merges `[AUDIT-GO]`. |

## 2. Architecture v2 — 2 Hubs + Parallel Subagent Swarm
- **Tầng 0 (GitHub Actions):** `.github/workflows/manifest.yml` handles `MANIFEST` automatically -> **serial 1-slot `MANIFEST` Branch A/B throttling is RETIRED**.
- **Hub 1 — `Board2b` (`:00` / `:30`, Executive Auditor & Bookkeeper):** Zero-trust diff/CI audit -> immediate squash-merge -> same-turn `ops/LEDGER.md` + `ops/PLAN.md` + Issue `#62` sync (never leave `ops/*.md` stale). Pumps parallel disjoint waves onto Issue `#62`.
- **Hub 2 — `Factory` (`:15` + `+12m one_off`, Parallel Swarm Engine):** Pulls **2–3 disjoint slices (`locked_paths` non-overlapping)** per tick from Issue `#62` -> dispatches **2–3 Fresh-Context Implementer subagents in parallel** (clean worktrees, TDD, Tier 0 `rc=0`) -> independent **Fresh-Context Refuting Verifier `[AUDIT-GO]`** -> opens **2–3 parallel PRs** per cycle. Keeps `stall >= 2` circuit breaker.
- **Spearhead — `Claude Code`:** Dedicated exclusively to heavy C++/DSP core & Gate 3 (`PR #71` 1176LN -> `T8` -> `gmk-gears` / `V-STRIP X`).

## 3. Active Parallel Queue — Swarm Waves 1–2 DONE, Wave 3 Active (Disjoint `locked_paths`)
- **Wave 1 (DONE):** `S1` (`selftest` `K6`/`L11`) & `S2` (`tools.tsv` fold) F4 diff verified; `S3` (`Harvest-EC2-EC4` -> `PR #106` `vdlmu524_2koren`) merged `42694764`.
- **Wave 2 (DONE):** `S4` (`refs/soundskulptor` 7/7 TSV audited); `S5` (Batch 5 = 26 `UNTRIED` tools verified on Issue `#62`).
- **Wave 3 (ACTIVE QUEUE):**
  1. **`S6` (`Harvest-EC7`):** Audit & harvest `rd/carbon-vstripx-stress` (`164a9fe1`, `[AUDIT-GO]`) into clean PR.
  2. **`S7` (`T6-tools-tsv-fold`):** Fold 6 `LICENSE` + 26 `UNTRIED` (Batches 1–5) + `QUEUE_staff_numeric_posts.tsv` cleanup into `gearmodkit/kit/tools.tsv` (`0` banned tools).
  3. **`S8` (`T7a-selftest-k6-l11-pr`):** Push verified `S1` (`selftest.py` `K6`/`L11` + regression test) into clean PR.

## 4. Hard Guardrails (Immutable Without Explicit User Approval)
- NEVER touch `main`, PR `#2`, `wip/n7-average`, frozen `gmk-gears` (`75a4f62`), `.github/workflows/*`, `gmk_dk_runtime.h`, `dk_rt/*.h` (unless explicit C++ slice), or Claude's open PRs.
- Stdlib `unittest` ONLY (`0` `pytest`), `0` banned binaries, `MAX_ZIP <= 5_000_000`, `0` permanently banned tools (`pedalboard`, `Eigen`, `lmfit`, `optuna`, `auraloss`, `visqol`, `Browserbase MCP`, `aliasingMeasurement`, `apify--rag-web-browser`, `pcbparts-mcp` for vintage tubes, `SymPy`, `jafit`, `lcapy`, `PHSI`).
- NEVER use `send_message` to wake Factory (Trap F1 strips `invoke_subagent`); coordinate strictly via Issue `#62`.
