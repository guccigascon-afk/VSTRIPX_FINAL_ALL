# GMK Execution Plan — 100% NO-CLAUDE FULL OPERATION (`feat/v1-kit-and-vstripx`)

- **Base HEAD:** `4416e2ef586e8a5e6c25d594844f661415a8d176` (`VERSION 0.16.32`)
- **System of Record:** `ops/ZERO_DROP_MASTER_LEDGER.md` (45-row 126p forensic audit), `ops/PLAN.md`, `ops/LEDGER.md`, Issue `#62` (`<!-- GMK_STATE_V1 -->`).
- **Mode:** **100% NO-CLAUDE AUTONOMOUS** (Claude OFF — zero `[TO:CLAUDE]` tags).
- **Large-File Policy (Zero-Excuse):**
  - `gmk_dk_runtime.h` (`305,938 B`): **NEVER push manually** — `.github/workflows/manifest.yml` (`1309f742`) auto-rebuilds `gmk_dk_runtime.h` + `MANIFEST` on push to `feat/v1-kit-and-vstripx` touching `gearmodkit/kit/**`.
  - `<= 60 KB`: `push_files` or `create_or_update_file`.
  - `60–100 KB` (`tools.tsv` `68,255 B`, `USER_PROMPTS.md` `51,821 B`): single-file `create_or_update_file` + mandatory post-push SHA-256 & line-count verify.
  - `> 100 KB` (`AGENT_ERRORS.md` `105,802 B`, `selftest.py` `141,444 B`): rotate/split (`< 80 KB`), Antigravity local `git push`, or GitHub Web UI / Stagehand `setInputFiles` (25 MiB limit).

## Completed Gates
- **Gate 1 & Gate 2:** DONE (`PR #83`–`#106` merged, incl. `EC2` PR `#106` `42694764`, `EC3` PR `#102` `7d4eed81`, `manifest.yml` PR `#100` `09537057`).
- **Correction (2026-12-29 Forensic Audit):** `S1` (`selftest.py` `K6`/`L11` F4, diff `200ac139`) was **NOT** merged — removed erroneous `DONE` label and re-assigned to **Antigravity (`S1`)**.

## Active Open PRs (In-Flight CI / Audit)
- **PR `#107`** (`docs/b2b-sync-4416e2ef` — Board2b): Ops/Docs sync + `ops/ZERO_DROP_MASTER_LEDGER.md`.
- **PR `#108`** (`feat/harvest-vstripx-stress` @ `879fc2e0` — Factory `S6a`): EC7 stress harness harvest.
- **PR `#109`** (`feat/s7-tools-tsv-and-docs` @ `848d8a1d` — Antigravity `S7`): `tools.tsv` (`PHSI L147=NO`, `:65 -> :26-28`, Batch 1–5) + `USER_PROMPTS.md` + `AGENT_ERRORS.md` (`#182-#186`). *(Verify all 21 Batch 1–4 verdicts `D-04`.)*
- **PR `#110`** (`feat/s8-soundskulptor-cleanup` @ `72d302c9` — Antigravity `S8a`): 17 bare `open()` UTF-8 + `TrueGrit` + 32 TODO.

## Master Closure Queue (`S1`–`S14`, Zero-Drop, Disjoint `locked_paths`)
1. **`S6b` (Factory):** Push local `a8221761` (`EC4` `rd/carbon-vstrix-os` @ `21eb4a2e`, `gearmodkit/rd/vstrix_shared_os/*`) -> open PR. *(Do NOT open duplicate `S8a` PR — PR `#110` exists.)*
2. **`S1` (Antigravity):** Apply verified `selftest.py` `K6`/`L11` diff `200ac139` (`+80/-3`) -> open PR.
3. **`S8b` (Factory, after PR `#110`):** Clear remaining **57 `TODO`** (`MP566 14`, `EQP501 10`, `AB528 9`, +24) + **28 `SKIM`** (`CP4500`) in `QUEUE_staff_numeric_posts.tsv` -> `0 TODO / 0 SKIM`.
4. **`S9a` + `S9b` (Factory):** `tools.tsv` Batch 6 + 6 S5/headless tools (`DawDreamer`, `universal-netlist`, `bpts`, `rtcheck`, `reaper-harness`, `sccache-action`) + `EC6` (`LA-2A + EQP-1A` S0–S2) + `EF86` sign-off.
5. **`S10` (Antigravity):** `rd/carbon-1176-w2-ready` — integrate `01a09d3c` (`EC1+EC5`) + fix `Model::resetStatesToDC()` (`dk_rt/02_model_core.h:201-216`) + re-enable nonlinear `Q8` (`T-Q8-nonlinear`) + `gmk.py check --release` 0 blockers -> replace & close obsolete PR `#71`.
6. **`S11a`/`S11b`/`S11c` (Antigravity):** Fix 3 EC7 runtime defects — `discrete_preamp` `40.41 µs/smp`, `ssl_gbus` `RV2 +18.2 dB`, `jfet_cs` `+5.8 dB` 1s DC recovery.
7. **`S12a` (Factory) & `S12b`/`S12c` (Antigravity):** `6AS6 pin 7` verification (`F-01`), `Hypothesis` non-pytest in `closedloop.py` (`F-04`), `CURVE_TYPES` (`OPAMP`/`MOSFET` + `test_coverage_matrix.py`, `F-05`).
8. **`S13a`/`S13b`/`S13c` (Antigravity, `rd/*`):** `Schur` 32–64 smp (`F-03`), `Chan` hysteresis `dk` (`F-06`), `MOSFET` `dk` nodal (`F-07`).
9. **`S14` (Antigravity + Board2b):** `.github/workflows/ledger-sync.yml` (`A-04`), delete stray `docs/ops-system-of-record` (`A-02`), close PR `#71` after `S10` (`G-01`). Final human merge of protected PR `#2` (`G-02`) after `S1`–`S14` pass.
