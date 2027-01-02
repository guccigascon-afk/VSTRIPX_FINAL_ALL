# S9 `ec6_batch6` Findings (`D-05`, `E-06`, `F-02`, `D-07`)

- **Date:** 2026-12-29
- **Base commit:** `ed0f568de521a90b2ba37a74e02d6704a419f9a1` (`origin/feat/v1-kit-and-vstripx`)
- **Branch:** `feat/s9-ec6-batch6-dossier`
- **Locked path:** `gearmodkit/rd/ec6_la2a_eqp1a/*` (`0` diff outside this directory)
- **Banned-tool policy:** `pedalboard` (`https://github.com/spotify/pedalboard`, GPL-3.0) remains permanently **BANNED** (`NO` in `gearmodkit/kit/tools.tsv:255`). None of the 6 audited tools link or depend on `pedalboard`.

---

## 1. `D-05` / `E-06` — Six S5 / Headless Tools Audit

All 6 repositories were live-verified on `2026-12-29` via GitHub API / `raw.githubusercontent.com` using `User-Agent: Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)`. Full structured rows live in `S5_TOOLS_AUDIT.tsv`.

| Tool | Repo URL | HTTP | SPDX | Tag / Commit | Linux Headless | Decision |
|---|---|---:|---|---|---|---|
| `DawDreamer` | https://github.com/DBraun/DawDreamer | 200 | `GPL-3.0` | `v0.9.0` / `d36abd99bd6d` | YES (x86_64/aarch64, Dockerfile) | `OPTION_OUT_OF_PROCESS` (do not copy/link; import before `jax`) |
| `universal-netlist` | https://github.com/IntelligentElectron/universal-netlist | 200 | `Apache-2.0` | `v2.0.2` / `a02ddfd04ec3` | YES (standalone binary) | `OPTION_OUT_OF_PROCESS` (Altium/Cadence/KiCad reader) |
| `bpts` | https://github.com/keithhetrick/bellweather-audio-attest | 200 | `Apache-2.0` | `v1.0.0` / `c4178265c74d` | YES (C++20 CLI, Docker lanes) | `ACCEPT_S5_REGRESSION` (signed WAV regression) |
| `Tracktion/rtcheck` | https://github.com/Tracktion/rtcheck | 200 | `GPL-3.0` | `NONE` / `1439c05af2f9` | YES (CI Linux, CTest) | `OPTION_DEV_CI_ONLY` (GPL-3.0; dev/CI RT-safety only) |
| `reaper-harness` | https://github.com/synchain-oss/reaper-harness | 200 | `MIT` | `v0.2.1` / `7d3de0b4c111` | **NO** (Windows x64 + REAPER 7.82 desktop) | `UNTRIED_WIN_LOCAL_ONLY` (not for hosted Linux CI) |
| `sccache-action` | https://github.com/mozilla-actions/sccache-action | 200 | `Apache-2.0` | `v0.0.11` / `fc920bf0ec8d` | YES (GitHub Actions) | `ACCEPT_CI_CACHE` (requires sccache >= v0.11.0) |

### Key Gotchas Verified
- **`DawDreamer`:** `LICENSE` returned HTTP 403 on GitHub API rate limit, so raw file `https://raw.githubusercontent.com/DBraun/DawDreamer/main/LICENSE` was fetched directly (**HTTP 200, 35,149 B, GNU GPL v3**). README explicitly warns about LLVM global-state conflict with `jax`: always `import dawdreamer` first.
- **`reaper-harness`:** Default branch is `dev` (not `main`). README explicitly states **Windows x64 + VST3 only** tested on REAPER 7.82, macOS refused, **local only** (not meant for hosted CI runners), and requires a REAPER 7 license.
- **`Tracktion/rtcheck`:** No git tags (`NONE`); pin by commit SHA `1439c05af2f9` if used in CI. GPL-3.0 means test/CI harness only, never linked into commercial release binaries.
- **`bpts` (`bellweather-audio-attest`):** Pure WAV comparator/attestation layer (`bpts bless/verify/compare/scan`) with zero JUCE/VST3/GPL linkage.

---

## 2. `F-02` — `EF86` Sign-Off Audit

**Status: `CONDITIONAL / NOT YET SIGNED OFF`** (existing pentode model is useful for regression tests but lacks grid current, independent validation, and triode-strapped characterization).

### Existing Repo Artifacts Inspected
1. `gearmodkit/kit/models/audio_std.lib:315-318`:
   - `.MODEL EF86 PENTODE (MU=36.719 EX=1.228 KG1=979.568 KG2=3321.86 KP=241.643 KVB=5.706)`
   - Marked `gmk: UNVERIFIED src=ds_philips_ef86`.
   - Inline provenance notes joint fit to `EF86_curves.csv` (216 `Ia` rows in upstream repo, 6 rows at `Vg2=140 V, Vg1=-3.5 V` removed as untraceable) **plus** 12 RC stages (`Ra=100k/220k, Vb=150..400 V`), so those 12 RC stages **do not independently validate** the model.
   - Reported errors: `Ia` median `7.78%`, max `37.7%` (low current); `Ig2` median `7.55%`, max `80.5%` (near cutoff); 12 RC stages gain `-0.74..+0.84 dB`, `Ik +5.8..+19.0%`. No grid current data.
2. `ef86_curve` fixture model file (`models.lib`, test fixture — not bundled in slim):
   - **Different** `.MODEL EF86 PENTODE (MU=41.06 EX=1.07 KG1=647.3 KG2=2469 KP=216.3 KVB=12.15 ISG=1e-6 NG=1.5)` used as fixture for `test_m2_curve_pentode`.
   - Do **not** conflate the fixture model with `audio_std.lib`.
3. `ef86_curve` digitized curve CSV (`EF86_curves.csv`, test fixture — not bundled in slim):
   - Total data rows: **252** (`Ia`: **210**, `Ig2`: **42**).
   - Breakdown by `(quantity, Vg2)`: `Ia @ 100 V` = 109, `Ia @ 140 V` = 101, `Ig2 @ 100 V` = 8, `Ig2 @ 140 V` = 14, `Ig2 @ 180 V` = 20.
   - Source header: digitized from Philips/Valvo datasheet `7Z04643-5.6.hf` (11.11.1966), pages 6–7, 300 dpi (`http://www.roehren-museum.de/Tube_CD/pdf/EF86.pdf`).
4. `gearmodkit/docs/AGENT_ERRORS.md:390` (`#157`):
   - Confirms both user-supplied uTracer PDFs (64p + 20p) contain **NO** `EF86` measurement data.

### Primary Datasheet Anchor & Gaps
- **Live-verified PDF:** Mullard/Philips `EF86` datasheet mirror `https://frank.pocnet.net/sheets/010/e/EF86.pdf` (**HTTP 200**, `application/pdf`, `95,875` bytes).
- **Exact blockers before full `EF86` sign-off:**
  1. Extract and verify exact numerical table ratings (`Va=250 V`, `Vg2=140 V`, `Ia=3 mA`, `gm=1.8–2.0 mA/V`, base `B9A / 9CV` pinout table, pentode vs triode-strapped ratings) directly from `EF86.pdf` pages 1–5 (text layer not parsed in this session; marked `UNVERIFIED` pending OCR/table extraction).
  2. Reconcile the two divergent `.MODEL EF86 PENTODE` parameter sets (`audio_std.lib` `MU=36.719` vs `ef86_curve` fixture `models.lib` `MU=41.06`).
  3. Add measured or digitized grid current (`Ig`) curve (`GG`/`XI`/`CG` or `ISG`/`NG`) — currently absent in `audio_std.lib`.
  4. Hold out independent RC stages (not included in the fitting objective) to validate small-signal gain and `Ik` error.
  5. Add a separate triode-strapped (`g2` and `g3` connected to anode) curve/fit if `EF86` triode mode is used in any target schematic.

---

## 3. `D-07` — `EC6` (`LA-2A` + `EQP-1A`) S0–S2 Dossiers

See companion dossiers in this directory:
- `LA2A_S0_S2.md` — Teletronix `LA-2A` (1968 schematic, `T4B`, `UTC A-10`/`A-24`, `12AX7A`/`12BH7A`/`6AQ5A`)
- `EQP1A_S0_S2.md` — Pultec `EQP-1A` / `EQP-1A3` (`Triad HS-56`/`HS-29`, passive LCR filter + `12AX7`/`12AU7` makeup amp)

---

## 4. `UNVERIFIED / GAPS`
- `EF86.pdf` (`frank.pocnet.net`, HTTP 200) internal page tables (pinout `9CV` exact pin assignments, `Va=250 V` / `Vg2=140 V` / `Ia=3 mA` / `gm=1.8–2.0 mA/V`, triode-strapped limits) were **not** OCR-extracted in this turn; flagged explicitly in §2 rather than asserted from memory.
- `Pultec-EQP-1A-Equalizer-Manual-2.pdf` (`funkwerkes.com`, HTTP 200, 108 MB) was HEAD-checked only (too large to pull inline); schematic component values remain pending S1 extraction.
- `T4B` EL-panel luminance-vs-voltage and CdS photocell decay/memory curves are not yet digitized in `gearmodkit/kit/models/curves/` (only `VTL5C3` curves exist today).
- `12BH7A` and `6AQ5A` do **not** currently have `.MODEL` cards in `gearmodkit/kit/models/audio_std.lib`.
