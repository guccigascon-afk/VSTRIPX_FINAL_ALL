# V Doan GMK — Master Plan (v2 Exhaust-Mode, 100% NO-CLAUDE)

- **Repo:** `guccigascon-afk/VSTRIPX_FINAL_ALL` | **Dev branch:** `feat/v1-kit-and-vstripx` @ `4416e2ef` (`VERSION 0.16.32`)
- **Product repo (frozen):** `gmk-gears` @ `75a4f62` (unfreezes only at `T8`)
- **Live Sync Bus (Single Source of Live State):** GitHub [Issue #62](https://github.com/guccigascon-afk/VSTRIPX_FINAL_ALL/issues/62) (`<!-- GMK_STATE_V1 -->`)
- **Operating Mode:** **100% NO-CLAUDE AUTONOMOUS** — Claude is OFF. Zero `[TO:CLAUDE]` tags, zero waiting for Claude. All tasks (`T4` prep, `T6`, `T7`, large single-file `<= 100 KB` updates via `create_or_update_file`) are owned and executed by **Board2b + Factory Parallel Swarm**.

## 1. North Star & 3 Gates to Unfreeze `gmk-gears` (`T8`)
Goal: Reusable white-box analog modeling factory (`gearmodkit`) + automated headless verification (`NMR <= 0 dB` via `os-pick`, `CPU_FAIL = 95%` RT fuse only, 0 1-ear ABX, 0 banned tools) -> DAW-ready, laptop-friendly, hardware-faithful plugins (`gmk-gears`, `V-STRIP X`).

| Gate / Track | Owner | Status | Verified Proof |
| :--- | :--- | :--- | :--- |
| **Gate 1 (`T3` — `MANIFEST` Action)** | Done | **DONE** | PR `#100` (`09537057`) — `.github/workflows/manifest.yml` removes serial `MANIFEST` merge bottleneck. |
| **Gate 2 (`T5` — SSL 4000 G-Bus R4)** | Done | **DONE** | PR `#103` (`82431a1d`, CI `52339534516` 3/3 GREEN) — Makeup `0/+10/+20 dB`, Threshold `-20..+20 dBu`, `U4B` off-rail compression, `freeze 7/7`, `anchor 19/19`, `verify-cpp -145..-149 dB`, `os-pick 2x`, `pluginval L10`, 48k stereo CPU `34%/75%`. |
| **Gate 3 (`T4` — 1176LN W2)** | Factory Swarm (`S10`) | **ONLY BLOCKER TO `T8`** | `EC1` (`rd/carbon-1176-fastexp` @ `ce5811dd`, `[AUDIT-GO]`) + `EC5` (`rd/carbon-1176-hf-all` @ `01a09d3c`, `-14.91%..-24.59%` HF/ALL-mode, `7/7` mutants KILLED, `-300 dB` bit-exact, `[AUDIT-GO]`); `EC7` (`rd/carbon-vstripx-stress` @ `164a9fe1`, `[AUDIT-GO]`, flagged latent `resetStatesToDC()` `wiOk`/`jfOk`/`curOk` clear in `02_model_core.h:201-216`). Next (`S10`, NO-CLAUDE): Factory builds isolated `rd/carbon-1176-w2-ready` integrating `01a09d3c` + 3-line `resetStatesToDC()` fix + non-linear `Q8` + local `bundle_runtime.py` + `gmk.py freeze` to `[AUDIT-GO]` (pushing all `<= 100 KB` files; only `gmk_dk_runtime.h` `311 KB` regenerates via 1-command `bundle_runtime.py`). |
| **`T6` (Arsenal Catch-up)** | Factory Swarm (`S7`, `S9`) | **IN PROGRESS** | 6 commercial `LICENSE` + 5 batches = 26 `UNTRIED` tools verified on Issue `#62` + `S4` `refs/soundskulptor` 7/7 TSV audited (`32 TODO` on `CP554/CP5176/EQ573`, 16 bare `open()` in 6/7 `scripts/*.py`, `README.md:7` `87 -> 100`). Next: `S7` pushes `tools.tsv` (`71 KB`) directly via single-file `create_or_update_file` (fixing 4 banned tools + ALL 9 Batch-1 `USE` column-shift rows + Batch 5); `S9` runs Batch 6 `UNTRIED` + `EC6` `LA-2A`/`EQP-1A` S0–S2 evidence pack. |
| **`T7` (Kit Debt, CI, Docs)** | Factory Swarm (`S6`, `S7`, `S8`) | **~90% DONE** | `#101` (`57325985`), `#102` (`7d4eed81`), `#104` (`9e2ccaad`), `#106` (`42694764`, `EC2` `vdlmu524_2koren`), `#107` (`TOOLS.md:98,134` + `ops/*` + `NEXT_AGENT_PROMPT.md` NO-CLAUDE sync). Remaining: `S6` (`EC7` harvest), `S7` (`USER_PROMPTS.md` `51 KB` + `AGENT_ERRORS.md` `#182+`), `S8` (`refs/soundskulptor` 16 bare `open()` + `README.md:7` + `32 TODO`), and `EC4` (`rd_vstrix_shared_os/`, **STRANDED LOCAL-ONLY** in EC4 sandbox). |
| **`T8` (Unfreeze `gmk-gears`)** | Board2b + Factory | **QUEUED** | Unlocks immediately after Gate 3 (`T4` 1176LN W2) merges `[AUDIT-GO]`. |

## 2. Architecture v2 — 2 Autonomous Hubs + Parallel Subagent Swarm (NO CLAUDE)
- **Tầng 0 (GitHub Actions):** `.github/workflows/manifest.yml` handles `MANIFEST` automatically -> **serial 1-slot `MANIFEST` Branch A/B throttling is RETIRED**.
- **Hub 1 — `Board2b` (`:00` / `:30`, Executive Auditor & Bookkeeper):** Zero-trust diff/CI audit -> immediate squash-merge -> same-turn `ops/LEDGER.md` + `ops/PLAN.md` + Issue `#62` sync. Pumps parallel disjoint waves onto Issue `#62`.
- **Hub 2 — `Factory` (`:15` + `+12m one_off`, Parallel Swarm Engine):** Pulls **2–3 disjoint slices (`locked_paths` non-overlapping)** per tick from Issue `#62` -> dispatches **2–3 Fresh-Context Implementer subagents in parallel** (clean worktrees, TDD, Tier 0 `rc=0`) -> independent **Fresh-Context Refuting Verifier `[AUDIT-GO]`** -> opens **2–3 parallel PRs** per cycle (using single-file `create_or_update_file` for files `60–100 KB` like `tools.tsv` `71 KB` and `AGENT_ERRORS.md` `104 KB`, `F7_DIFF_BYTES=0`). Keeps `stall >= 2` circuit breaker.

## 3. Active Parallel Queue — Waves 3 & 4 (100% NO-CLAUDE, Disjoint `locked_paths`)
- **Wave 1–2 (DONE):** `S1` (`selftest` `K6`/`L11` F4), `S2` (partial `tools.tsv` F4), `S3` (`Harvest-EC2` -> `PR #106` `42694764`), `S4` (`refs/soundskulptor` 7/7 TSV audited), `S5` (Batch 5 = 26 `UNTRIED` tools verified).
- **Wave 3 (ACTIVE — PULL IMMEDIATELY):**
  1. **`S6` (`Harvest-EC7`):** Push verified `feat/harvest-vstripx-stress` (`35340080`, `test_slim_portable.py PASS`) from `rd/carbon-vstripx-stress` (`164a9fe1`, `[AUDIT-GO]`) into clean PR (`locked_paths`: `gearmodkit/rd/vstripx_stress/*`).
  2. **`S7` (`T6-tools-tsv-fold` + Docs Debt, NO-CLAUDE single-file MCP push):**
     - `gearmodkit/kit/tools.tsv` (`71 KB` via `create_or_update_file`, `F7_DIFF_BYTES=0`): fix 4 banned tools (`lmfit` L114, `optuna` L115, `Eigen` L188, `pedalboard` L255), fix **ALL 9** Batch-1 `USE` column-shift rows (`ddgs`, `mutmut`, `waybackpy`, `scikit-rf`, `chowdsp_wdf`, `ctrack`, `dsp-props`, `hyperfine`, `picobench`), and fold Batch 5 (`fitR`, `spiceybun`, `gainstagefx REDD.47`, `Tube_Sources`, `magnet-curve-digitizer`).
     - `gearmodkit/docs/USER_PROMPTS.md` (`51 KB` via `create_or_update_file`): append `26–29/12` decisions.
     - `gearmodkit/docs/AGENT_ERRORS.md` (`104 KB`): append `#182+` entries (Trap F1 `send_message`, Trap F2 wakeup loses MCP, `EC4` local-only drop, `S3` false claim, `[TO:CLAUDE]` while Claude is off).
  3. **`S8` (`T7-soundskulptor-cleanup`):** Fix 16 bare `open()` across 6/7 `gearmodkit/refs/soundskulptor/scripts/*.py` (`build_refs.py` 6, `crawl_forum.py` 2, `crawl_site.py` 1, `parse_forum.py` 3, `prodtext.py` 2, `specs.py` 2) + `README.md:7` (`87 -> 100`) + `TRUEGRIT`/`TrueGrit` casing + process `32 TODO` (`CP554` 12, `CP5176` 14, `EQ573` 6) in `QUEUE_staff_numeric_posts.tsv` (`0` diff `MANIFEST`).
- **Wave 4 (QUEUED — PULL RIGHT AFTER WAVE 3 SLOTS FREE):**
  4. **`S9` (`T6-Batch6` + `EC6-LA2A-EQP1A`):** Audit `UNTRIED` Batch 6 in `tools.tsv` + build `EC6` (`LA-2A` + `EQP-1A` S0–S2 Evidence Pack in `gearmodkit/rd/ec6_la2a_eqp1a/`, `0` diff `MANIFEST`).
  5. **`S10` (`T4-1176-NoClaude-Prep`):** Isolated branch `rd/carbon-1176-w2-ready` integrating `rd/carbon-1176-hf-all` (`01a09d3c`) + 3-line `resetStatesToDC()` fix (`dk_rt/02_model_core.h:201-216`) + non-linear `Q8` restore + local `bundle_runtime.py` + `gmk.py freeze` to `[AUDIT-GO]`.
- **Owner-Only Local Rescue (`EC4`):** `rd_vstrix_shared_os/` (4 files, 1,564 lines, `[AUDIT-GO]`, `13/13` mutants KILLED, `-26.9%..-38.7%` CPU, PDC 79) sits 100% local in the `EC4` chat sandbox — needs 1 user prompt with `@GitHub MCP Server` inside `EC4` chat to push `rd/carbon-vstrix-os`.

## 4. Hard Guardrails (Immutable Without Explicit User Approval)
- NEVER touch `main`, PR `#2`, `wip/n7-average`, frozen `gmk-gears` (`75a4f62`), `.github/workflows/*`, `gmk_dk_runtime.h` (`> 290 KB` via MCP), or `PR #71` directly.
- Stdlib `unittest` ONLY (`0` `pytest`), `0` banned binaries, `MAX_ZIP <= 5_000_000`, `0` permanently banned tools (`pedalboard`, `Eigen`, `lmfit`, `optuna`, `auraloss`, `visqol`, `Browserbase MCP`, `aliasingMeasurement`, `apify--rag-web-browser`, `pcbparts-mcp` for vintage tubes, `SymPy`, `jafit`, `lcapy`, `PHSI`).
- NEVER use `send_message` to wake Factory (Trap F1 strips `invoke_subagent`); coordinate strictly via Issue `#62`.
