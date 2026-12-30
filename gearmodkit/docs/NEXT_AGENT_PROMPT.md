# NEXT_AGENT_PROMPT — Gear Mod Kit (`v0.16.32`, 4-Lane Flow-Like-Water OS)
LEASE: `gearmodkit/kit/MANIFEST`, `gearmodkit/kit/templates/gmk_dk_runtime.h` (auto-rebuilt by `.github/workflows/manifest.yml` — NEVER push manually via MCP), `gearmodkit/kit/tools/gmk/selftest.py`.

## State of Record (`2026-12-31 NZDT`, `W26-OPS-SYNC`)
- **Charter (Read First):** **`ops/CONTROL_TOWER.md`** (`< 60` lines — single source of truth). Active Executive Control Tower / Merge Gate: **Board 4a** (handover completed from Board 3a).
- **Repo/Branch:** `guccigascon-afk/VSTRIPX_FINAL_ALL` · `feat/v1-kit-and-vstripx` @ `cbd2f7a2e2442115a1bc8efd7207dedc05e63c00` (`chore(ops): sync LEDGER.md after merge`, **`102 PRs merged`**, `VERSION 0.16.32`, `MANIFEST 122` entries, **`0` bare `open()` across `266/266` `gearmodkit/kit/*.py`**, `_LEGACY_BARE_OPEN_CAPS = {}`, `make_slim.py` = `1,258,444 B <= 5_000_000 B`).
- **Bus:** **Issue `#226`** (`[CONTROL TOWER BUS v2] GMK Board 4a — T8 Unfreeze & Kit-First Coordination`, prev `#62` CLOSED at 310+ comments; rotate at `200`).
- **Already Completed (DO NOT RE-DO):** **SSL 4000 G-Bus Blind Exam PASSED & FROZEN** (`PR #95` R3 + `PR #103` R4 + `#170`); **`1176LN` Release Exam PASSED (`#71`, `06258727`: Q8 live, ALL 6x, max CPU 80.4%, 0 exceptions)**; recent key merges `#219` (`f9d7f775`, AVX2 9–16 port Newton), `#220` (`7c4232cb`, A5 `sensitivity.py`), `#221` (`df3dc477`, `W25-T8-PREP` `vdlmu524_2koren/FINDINGS.md` 6/6 pre-staging), `#222` (`5827be64`, `W25-OPS-SYNC`), `#223` (`ad637749`, `dk op` / `XL` / `_validate_pluginval`). `s13a_schur_complement` **FALSIFIED** (`#190`).

## `[UNFREEZE:T8]` & Merge Gate Queue (Sequential, `4/4 CI` after `#224`)
1. **Kit Merge Gate Queue (`VSTRIPX_FINAL_ALL`):**
   - **`PR #224`** (`ci/heavy-tests-own-step` @ `e0d13ddb`, owner-approved workflow edit for `4/4 CI GREEN` + `[AUDIT-GO]`).
   - **`PR #225`** (`feat/6bc8-real-card` @ `61f69698`, Claude #1 — real Sylvania `6BC8` + Philips `ECC189` cards).
   - **`PR #227`** (`feat/scan-deskew-opening` @ `d90d9354`, Claude #1 — `K1` `scan_curve.py` auto-deskew + morphological opening + log axis; Claude #1 stops taking new packages after rebuilding `MANIFEST` on `#225`/`#227`).
   - **`K2`** (`Program 000: has no name` in `VDL_COMP_DSP_Base_1_0_4` & `VDL_SAT_DSP_Base_1_0_0`): already on base (`"Default"`, `test_vdl_program_name.py`), closed pending Opus #2 raw `vst3validator` log.
   - **`PR #2`** (`feat/v1-kit-and-vstripx` -> `main`): PROTECTED, never touch.
2. **Approved `T8` Order on `guccigascon-afk/gmk-gears` (`main` @ `75a4f62b`, ref `gmk-gears#26`, dispatched to Opus #2):**
   `(1) T8.0 gmk-gears base repairs` (`KIT_REF`, keep `knob_check.h`, `vdl_sha.py` LF, re-run 14 `CHECK_RESULTS.json`/`tests/RESULTS.json`) -> `(2) MP573` -> `(3) Rude Tube` -> `(4) VDLMU524 (real ECC189 after #225)` -> `(5) V-STRIP X`.
3. **4 Lanes on Bus `#226`:** Board 4a (`:00`/`:30`), Factory Swarm (`:15` — `W26-OPS-SYNC`), Support-Scout (`:45` — cross-verify `#225` + post-merge `#224`/`#225`), Claude External (`Claude-1` closes `#225`/`#227`; `Opus-2` closes `K2` raw log -> `T8.0`).

## Hard Guardrails
- **Hiến pháp Kit-First:** `HANDWORK.md <= 10`, **`0` handscripts** outside kit, generalize fixes into `gearmodkit/kit/` (no local gear hacks), read `gearmodkit/docs/USER_PROMPTS.md` verbatim before any T8 gear, GPLv3/AGPLv3 100% out-of-process.
- **Ban synthetic `6BC8`/`ECC189` clone (`SYNTHETIC_TEST_CLONE` from `test_fit_sections.py:9`):** blocked on `VDLMU524` until `PR #225` merges (real tube is `ECC189`, not `6BC8`).
- NEVER touch `main`, `PR #2`, `wip/n7-average`, `PR #69`, `.github/workflows/*` via MCP (`403`), or `AGENT_ERRORS.md`.
- `MAX_ZIP <= 5_000_000 B`, stdlib `unittest` only (`0 pytest`, end with `unittest.main(argv=[sys.argv[0]])`), `0` banned binaries/14 tools, Windows MSVC portability, `[FREEZE:LA2A-PULTEC]`, zero self-merge, Anti-False-Done end-to-end verification.
