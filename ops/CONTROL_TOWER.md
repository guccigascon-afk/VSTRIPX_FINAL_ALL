---
repo: guccigascon-afk/VSTRIPX_FINAL_ALL
branch: feat/v1-kit-and-vstripx
bus_issue: 226
updated_sha: cbd2f7a2e2442115a1bc8efd7207dedc05e63c00
merge_gate: Board4a
budget_policy: single_verification_per_pr
---

# GMK Control Tower Charter

**Supreme Law:** `QUALITY > TIME PRESSURE`. **Hiến pháp Kit-First:** `HANDWORK.md <= 10`, **`0` handscripts** outside kit, generalize fixes into `gearmodkit/kit/` (no local gear hacks), read `gearmodkit/docs/USER_PROMPTS.md` verbatim before any T8 gear, GPLv3/AGPLv3 100% out-of-process. Coordination runs strictly on **Issue `#226`** (`[CONTROL TOWER BUS v2] GMK Board 4a — T8 Unfreeze & Kit-First Coordination`, prev `#62` CLOSED at 310+ comments; rotate at `200`).

## Verified Completed Milestones (DO NOT RE-DO)
- **Wave 4 — SSL 4000 G-Bus Blind Exam: PASSED & FROZEN** (`PR #95` R3 + `PR #103` R4 `3/3 CI`, `freeze 7/7`, `anchor 19/19`, `pluginval 10` + `#170` `kit/models/ssl_gbus_closed_loop.lib`).
- **Waves 1–25 & `1176LN` Release Exam (`102 PRs merged`, `cbd2f7a2` `chore(ops): sync LEDGER.md after merge`):** `VERSION 0.16.32`, `MANIFEST 122` entries, **`0` bare `open()` across `266/266` `gearmodkit/kit/*.py`** (`_LEGACY_BARE_OPEN_CAPS = {}`), `make_slim.py` = `1,258,444 B <= 5_000_000 B`. Recent key merges: `#219` (`f9d7f775`, AVX2 9–16 port Newton), `#220` (`7c4232cb`, A5 `sensitivity.py`), `#221` (`df3dc477`, `W25-T8-PREP` `vdlmu524_2koren/FINDINGS.md` 6/6 pre-staging), `#222` (`5827be64`, `W25-OPS-SYNC`), `#223` (`ad637749`, `dk op` / `XL` / `_validate_pluginval`), **`#71`** (`06258727`, **1176LN Release Exam PASSED**: Q8 live, ALL 6x, max CPU 80.4%, 0 exceptions).
- **`[UNFREEZE:T8]` ACTIVE:** `guccigascon-afk/gmk-gears` (`main` @ `75a4f62b`, ref `gmk-gears#26`). Approved `T8` order (Opus #2): `(1) T8.0 gmk-gears base repairs` (`KIT_REF`, keep `knob_check.h`, `vdl_sha.py` LF, re-run 14 `CHECK_RESULTS.json`/`tests/RESULTS.json`) -> `(2) MP573` -> `(3) Rude Tube` -> `(4) VDLMU524 (real ECC189 after #225)` -> `(5) V-STRIP X`.
- **Falsified / Closed `rd/` (DO NOT promote):** `s13a_schur_complement` (`#190`), `w6_tube_15khz_profile` (superseded by `#162`). **Frozen (`5` dirs):** `[FREEZE:LA2A-PULTEC]`.

## 4 Lanes on Bus `#226` & Merge Gate Queue (Sequential, `4/4 CI` after `#224`)
- **Lane A — Board 4a (`:00`/`:30`):** Executive Control Tower & single Zero-Trust merge gate (`Làm ≠ Kiểm`; handover completed from Board 3a).
- **Lane B — Factory Swarm (`:15`):** `W26-OPS-SYNC` (`ops/CONTROL_TOWER.md`, `gearmodkit/docs/NEXT_AGENT_PROMPT.md`, `ops/ZERO_DROP_MASTER_LEDGER.md` synced to Bus `#226` / `cbd2f7a2`).
- **Lane C — Support-Scout (`:45`):** Cross-verify `PR #225` + post-merge `#224`/`#225`.
- **Lane D — Claude External:** `Claude-1` closes `#225`/`#227` (stops taking new packages after rebuilding `MANIFEST` on `#225`/`#227`); `Opus-2` closes `K2` raw `vst3validator` log -> `T8.0`.
- **Queue:** (1) `PR #224` (`ci/heavy-tests-own-step` @ `e0d13ddb`, owner-approved workflow edit for `4/4 CI GREEN` + `[AUDIT-GO]`) -> (2) `PR #225` (`feat/6bc8-real-card` @ `61f69698`, real Sylvania `6BC8` + Philips `ECC189` cards) -> (3) `PR #227` (`feat/scan-deskew-opening` @ `d90d9354`, `K1` `scan_curve.py` auto-deskew + morphological opening + log axis).
- **Ban / Closed:** Ban synthetic `6BC8`/`ECC189` clone (`SYNTHETIC_TEST_CLONE` from `test_fit_sections.py:9`) on `VDLMU524` until `PR #225` merges (real tube is `ECC189`). `K2` (`Program 000: has no name` in `VDL_COMP_DSP_Base_1_0_4` & `VDL_SAT_DSP_Base_1_0_0`) already on base (`"Default"`, `test_vdl_program_name.py`), closed pending Opus #2 raw `vst3validator` log.

## Non-Negotiable Gates & Protected Refs
- **Single Verification Budget:** Author targeted TDD -> CI full matrix -> **1** Fresh-Context Verifier pinned to exact SHA -> squash-merge + `[MERGED]`. Zero self-merge. Anti-False-Done: verify end-to-end on live `HEAD` and read latest `[CLAIM]`/`[COUNTER]`.
- **Hard Contracts:** `MAX_ZIP <= 5_000_000 B`, stdlib `unittest` only (`0 pytest`, end with `unittest.main(argv=[sys.argv[0]])`), `0` banned binaries/14 tools, MSVC portability, `[FREEZE:LA2A-PULTEC]`.
- **Protected (NEVER touch):** `main`, `PR #2` (`feat/v1-kit-and-vstripx` -> `main`), `wip/n7-average`, `PR #69`, `.github/workflows/*` (except owner-approved `#224`). **Excluded:** `gearmodkit/docs/AGENT_ERRORS.md`.
