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
| **Gate 3 (`T4` — 1176LN W2, `PR #71`)** | Claude (+ EC1/EC5) | **ONLY BLOCKER TO `T8`** | `EC1` (`rd/carbon-1176-fastexp` @ `ce5811dd`, `[AUDIT-GO]`) + `EC5` (`rd/carbon-1176-hf-all` @ `01a09d3c`, `-14.91%..-24.59%` HF/ALL-mode, `7/7` mutants KILLED, `-300 dB` bit-exact, `[AUDIT-GO]`); `EC7` (`rd/carbon-vstripx-stress` @ `164a9fe1`, `[AUDIT-GO]`, also flagged latent `resetStatesToDC()` `wiOk`/`jfOk`/`curOk` clear in `02_model_core.h:201-216`). Next: Claude integrates `01a09d3c` into `PR #71`, restores non-linear `Q8`, runs full freeze + 3/3 CI. |
| **`T6` (Arsenal Catch-up)** | Factory Swarm | **IN PROGRESS** | 6 commercial `LICENSE` + 5 batches = 26 `UNTRIED` tools verified on Issue `#62` + `S4` `refs/soundskulptor` 7/7 TSV audited (`32 TODO` on `CP554/CP5176/EQ573`, 16 bare `open()` in 6/7 `scripts/*.py`, `README.md:7` `87 -> 100`). |
| **`T7` (Kit Debt, CI, Docs)** | Factory Swarm | **~90% DONE** | `#101` (`57325985`), `#102` (`7d4eed81`), `#104` (`9e2ccaad`), `#106` (`42694764`, `EC2` `vdlmu524_2koren`). Remaining: `EC4` (`rd_vstrix_shared_os/`, **STRANDED LOCAL-ONLY** in EC4 sandbox — NOT yet pushed to GitHub), `EC7` harvest (`S6`), `refs/soundskulptor` script bare `open()` (`S8`), `selftest` `K6`/`L11` (`S1` F4). |
| **`T8` (Unfreeze `gmk-gears`)** | Board2b + Claude | **QUEUED** | Unlocks immediately after Gate 3 (`PR #71`) merges `[AUDIT-GO]`. |

## 2. Architecture v2 — 2 Hubs + Parallel Subagent Swarm
- **Tầng 0 (GitHub Actions):** `.github/workflows/manifest.yml` handles `MANIFEST` automatically -> **serial 1-slot `MANIFEST` Branch A/B throttling is RETIRED**.
- **Hub 1 — `Board2b` (`:00` / `:30`, Executive Auditor & Bookkeeper):** Zero-trust diff/CI audit -> immediate squash-merge -> same-turn `ops/LEDGER.md` + `ops/PLAN.md` + Issue `#62` sync (never leave `ops/*.md` stale). Pumps parallel disjoint waves onto Issue `#62`.
- **Hub 2 — `Factory` (`:15` + `+12m one_off`, Parallel Swarm Engine):** Pulls **2–3 disjoint slices (`locked_paths` non-overlapping)** per tick from Issue `#62` -> dispatches **2–3 Fresh-Context Implementer subagents in parallel** (clean worktrees, TDD, Tier 0 `rc=0`) -> independent **Fresh-Context Refuting Verifier `[AUDIT-GO]`** -> opens **2–3 parallel PRs** per cycle. Keeps `stall >= 2` circuit breaker.
- **Spearhead — `Claude Code`:** Dedicated exclusively to heavy C++/DSP core & Gate 3 (`PR #71` 1176LN -> `T8` -> `gmk-gears` / `V-STRIP X`).

## 3. Active Parallel Queue — Swarm Waves 1–2 DONE, Wave 3 Active (Disjoint `locked_paths`)
- **Wave 1 (DONE):** `S1` (`selftest` `K6`/`L11`) & `S2` (`tools.tsv` fold) F4 diffs verified; `S3` (`Harvest-EC2` -> `PR #106` `vdlmu524_2koren`) merged `42694764` (**Note:** `EC4` `rd_vstrix_shared_os/` was NOT in `#106` — still local-only in EC4 sandbox).
- **Wave 2 (DONE):** `S4` (`refs/soundskulptor` 7/7 TSV audited); `S5` (Batch 5 = 26 `UNTRIED` tools verified on Issue `#62`).
- **Wave 3 (ACTIVE QUEUE):**
  1. **`S6` (`Harvest-EC7`):** Push verified `feat/harvest-vstripx-stress` (`35340080`, `test_slim_portable.py PASS`) from `rd/carbon-vstripx-stress` (`164a9fe1`, `[AUDIT-GO]`) into clean PR.
  2. **`S7` (`T6-tools-tsv-fold` + `TOOLS.md` + `USER_PROMPTS.md`):** Fold 6 `LICENSE` + 26 `UNTRIED` (Batches 1–5) + `QUEUE_staff_numeric_posts.tsv` (`32 TODO` on `CP554/CP5176/EQ573`) + fix `gearmodkit/kit/TOOLS.md:98,134` duplicate parentheticals + append `26–29/12` summary to `gearmodkit/docs/USER_PROMPTS.md`.
  3. **`S8` (`T7-soundskulptor-scripts-cleanup`):** Fix 16 bare `open()` across 6/7 `gearmodkit/refs/soundskulptor/scripts/*.py` + `README.md:7` (`87 -> 100`) + `TRUEGRIT`/`TrueGrit` casing (`0` diff `MANIFEST`).
  4. **Unblock `EC4` Push (Owner action in EC4 chat):** Push `rd_vstrix_shared_os/` (`SharedOversampler.h`, `VStripXChain.h`, `rt_guard.h`, `test_shared_os.cpp`, 1,564 lines, `[AUDIT-GO]`, `13/13` mutants KILLED, `-26.9%..-38.7%` CPU, PDC 79) to `rd/carbon-vstrix-os` so Factory can harvest it.

## 4. Hard Guardrails (Immutable Without Explicit User Approval)
- NEVER touch `main`, PR `#2`, `wip/n7-average`, frozen `gmk-gears` (`75a4f62`), `.github/workflows/*`, `gmk_dk_runtime.h`, `dk_rt/*.h` (unless explicit C++ slice), or Claude's open PRs.
- Stdlib `unittest` ONLY (`0` `pytest`), `0` banned binaries, `MAX_ZIP <= 5_000_000`, `0` permanently banned tools (`pedalboard`, `Eigen`, `lmfit`, `optuna`, `auraloss`, `visqol`, `Browserbase MCP`, `aliasingMeasurement`, `apify--rag-web-browser`, `pcbparts-mcp` for vintage tubes, `SymPy`, `jafit`, `lcapy`, `PHSI`).
- NEVER use `send_message` to wake Factory (Trap F1 strips `invoke_subagent`); coordinate strictly via Issue `#62`.
