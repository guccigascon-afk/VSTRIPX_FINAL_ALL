# NEXT_AGENT_PROMPT — Gear Mod Kit (`v0.16.32`, EXTREME OPERATIONAL PHASE — 100% KIT-ONLY, 100% NO-CLAUDE)
LEASE: `gearmodkit/kit/MANIFEST`, `gearmodkit/kit/dk_rt/gmk_dk_runtime.h` (auto-rebuilt by `.github/workflows/manifest.yml` — NEVER push manually), `gearmodkit/kit/tools/gmk/selftest.py`.

## State of Record
- **Repo/Branch:** `guccigascon-afk/VSTRIPX_FINAL_ALL` · `feat/v1-kit-and-vstripx` @ `3fb7097a` (after PR `#155` `319ecedc`, **47 unique merged PRs in `#107`–`#155`**, Wave 12 3/3 COMPLETE) · Bus: **Issue `#62`** · Zero-Drop Ledger: **`ops/ZERO_DROP_MASTER_LEDGER.md`**.
- **Mode:** **EXTREME OPERATIONAL PHASE — 100% KIT-ONLY, 100% NO-CLAUDE** (Claude OFF — zero Claude dispatch tags; DO NOT build unrequested plain VST3 plugins; zero new LA-2A/Pultec tasks).
- **4 Disjoint Roles:** **Board 3a** (`:00`/`:30` audit/merge), **Factory Swarm** (`:15` Kit Python/Models/Arsenal), **Antigravity** (local devbox `dk_rt/*`, `gmk_dk_runtime.h`, `MANIFEST`), **Board 3a Aide** (`:45` Zero-Drop sweep, pre-audit, `ops/*` & `docs/*` sync).
- **Product Repo:** `gmk-gears` @ `75a4f62` (**FROZEN** until `T8`).
- **Already Verified DONE on `3fb7097a`:** `kit/tools/gmk/cache.py` core (`AG-P2` needs Landmine #3 tests only), all 8/8 Wave 3 Python DK items (`CURVE_TYPES`, `OPAMP4`/`HALVES4`, `nmos`/`pmos`, `--stereo-link`, `N7 InnerSteps`, isothermal diode `I_S(T)`, Chan `RPAR`), all 6/6 Wave 3/5 Models & Tools (`circuit-codex` 12 cards, `DBX202C`/`TL074`/`THAT2181`/`LM13700`, `fit_curve.py`, `BATROC-GMK 5-Hop`, `digitize.py`, `ear.py`, `doctor --arsenal`), `S8b` (`0` plain TODO / `0` SKIM).

## Active Queue (Disjoint `locked_paths`)
- **Open PRs:** `#154` (`W13-T1` `3/3 CI GREEN` `[AUDIT-GO]`), `#156` (`W9-T2` `[AUDIT-GO]`, CI re-run), `#157` (`AG-P1` **BLOCKED** — ungated `useDamp` breaks `discrete_preamp` & `test_avx2_col20.py`), Wave 14 KIT-ONLY `#158` (`W14-T2`), `#159` (`W14-T1`), `#160` (`W14-T3`).
- **Antigravity (`dk_rt/*`):** `AG-P1` (fix `tubeOnly` gate on `#157`) → `AG-P2` (Landmine #3 race/invalidation tests) → `AG-P3` (`#153` `reset()` guard) → `AG-P4` (`#143` preamp squeeze) → `AG-P5` (`S13b` Chan + rollback) → `AG-P6` (`S13c` MOSFET `kind==11`) → `AG-P7` (`S13a` Schur).
- **Factory (`:15`, `0` `dk_rt/*`):** `#155` merged; `#154`/`#156` & Wave 14 `#158`–`#160` open; **`[DROP:W13-T3]`**; next promote proven `rd/` models/modules into `kit/` (`12BH7A`/`6AQ5A`, `2N3707`, `6BC8`/`ECC189`, `vstrix_shared_os`, `vstripx_stress`, `vdlmu524_2koren`) + finish `T6` `tools.tsv` (`NeuralAmpModelerCore` L207, `Apify MCP` L22) + remove banned `aliasingMeasurement` probe from `admin.py:134,144`.
- **Remaining 45-Row Ledger:** `E-13` (`S10` nonlinear `Q8` + `check --release`), `G-01` (close obsolete `PR #71`), `G-02` (protected `PR #2` final human merge).

## Hard Guardrails
- NEVER touch `main`, `PR #2`, `wip/n7-average`, `PR #69`, `PR #71` directly, frozen `gmk-gears`, `.github/workflows/*` via MCP (`403`), or manually push `gmk_dk_runtime.h`.
- `0 pytest`, every `test_*.py` ends with `unittest.main(argv=[sys.argv[0]])`, `0` banned binaries (`.wav/.vst3/.so/.dll/.exe/.dylib/.a`), `MAX_ZIP <= 5_000_000`, `0` banned tools (`pedalboard`, `Eigen`, `lmfit`, `optuna`, `auraloss`, `visqol`, `Browserbase MCP`, `aliasingMeasurement`, `apify--rag-web-browser`, `pcbparts-mcp` vintage tubes, `SymPy`, `jafit`, `lcapy`, `PHSI`).
- Raw-log iron law: every claim requires exact commit SHA, `rc=0`, and post-push SHA-256 / F7 `0 B diff` verification.
