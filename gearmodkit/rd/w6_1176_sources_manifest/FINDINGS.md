# W6-T2 — `S10 1176LN` Primary Sources & W2 Gap Dossier

- **Date:** 2026-12-29
- **Branch:** `rd/w6-1176-sources-manifest`
- **Base SHA:** `8c02c3bc6975862f445332f6f30333d80751b78d` (`origin/feat/v1-kit-and-vstripx`)
- **Read-only reference branch:** `origin/wip/exam-1176` at `124a57dd24c8f2707bc54d98434eb046e67ff5b6` (inspected via `git show` / `git grep` only; PR `#71` untouched)
- **Scope:** Package and live-verify the `11/11` primary PDF sources for `S10 1176LN` (zero `.pdf` binaries committed) and document the exact remaining W2 gap blockers.

## 1. Verified `11/11` Primary PDF Sources

Every URL below returned `HTTP 200`, `%PDF-` magic header, exact byte size, and exact 64-hex SHA-256 match against `origin/wip/exam-1176:gearmodkit/evidence/blind_rooms_20261225/1176_s1_s3/project/sources/manifest.tsv`.

| # | Source ID | Bytes | SHA-256 | `manifest.tsv` Line | Live Status | Verified URL |
|---|---|---:|---|---|---|---|
| 1 | `ua_manual_2002` | `120982` | `c952cb2f6b90de41574aed329329aa2ff32db03126bd1eb312cb0b7bd0a49677` | `L4` | `200` (`%PDF-`, exact) | `https://barryrudolph.com/recall/manuals/uaaudio1176ln.pdf` |
| 2 | `mnats_revd_volts` | `40569` | `b2db44260ed87132f15a103bdb8176388e8a0d44af901bc0438863cedb37e5c0` | `L5` | `200` (`%PDF-`, exact) | `https://web.archive.org/web/20121114135524id_/http://mnats.net:80/files/1176REVD_VOLTS.pdf` |
| 3 | `mnats_revd_bom` | `93287` | `d381558c8905bc2408a247254a88012728316e570df33f6120556c40c7b56c11` | `L6` | `200` (`%PDF-`, exact) | `https://web.archive.org/web/20160928075316id_/http://mnats.net/files/1176LN_REVD_V2.2_DOC.pdf` |
| 4 | `urei_manual_sn7652` | `8045666` | `c1ff4c806d8e707b2e7b1abd6bd8d0569fafed08ff2976f96a635a848e5cb522` | `L8` | `200` (`%PDF-`, exact) | `https://web.archive.org/web/20070221135743id_/http://classes.berklee.edu:80/mpe/pdf_files/manuals_pdf/urei_1176ln.pdf` |
| 5 | `ua_manual_2009` | `2457675` | `dfe79b3754931e011be2dca6c6d49bc2ff7b353fd303fa3423e32de695f98dcc` | `L9` | `200` (`%PDF-`, exact) | `https://media.uaudio.com/assetlibrary/1/1/1176ln_manual.pdf` |
| 6 | `ds_onsemi_2n5457` | `262967` | `d547280c34509502772575b907afb58426da1e4795766b036d3a3e46eefcaf66` | `L10` | `200` (`%PDF-`, exact) | `https://www.onsemi.com/pdf/datasheet/2n5457-d.pdf` |
| 7 | `ds_onsemi_pn100a` | `269872` | `833ca3ce9a9e4807e6eb8bb7f90a275d11f7df9f74141f235f3babe08e1b5df6` | `L11` | `200` (`%PDF-`, exact) | `https://www.onsemi.com/pdf/datasheet/pn100a-d.pdf` |
| 8 | `ds_fairchild_2n3391a` | `300862` | `b075e1a2135ac0483919030cfca71ebd1bb0020ef8d06192d66f3e54ae79d9d1` | `L12` | `200` (`%PDF-`, exact) | `https://www.mouser.com/datasheet/2/308/FairchildSemiconductor_16142054259057-1117362.pdf` |
| 9 | `ds_ti_2n3707` | `74471` | `fc55d0ff3f7c6553aec1dbb4b8de340cc412319cd438e5ffbe8775b95f8d52b1` | `L13` | `200` (`%PDF-`, exact) | `https://www.rf-microwave.com/resources/products_attachments/5a438725020d4.pdf` |
| 10 | `ds_rca_2n3053` | `381785` | `218cbb082709fbca508a22c797c97c807661adca734373e45864ec0801151f32` | `L14` | `200` (`%PDF-`, exact) | `https://web.archive.org/web/2024id_/https://w140.com/tekwiki/images/d/d0/RCA_2N3053_data_1975.pdf` |
| 11 | `ds_fairchild_fdh333` | `278602` | `26e1e30f27ba65265f7091d430cf28b6f485ac1903429ea9ba5bcfa38bf72aaf` | `L15` | `200` (`%PDF-`, exact) | `https://www.mouser.com/datasheet/2/308/FDH333-1295027.pdf` |

**URL note:** `ds_fairchild_fdh333` is verified at `FDH333-1295027.pdf` (matches `urls.tsv` on `origin/wip/exam-1176`), not `FDH333-1295227.pdf`.

## 2. Additional 8 Entries in `origin/wip/exam-1176` `sources/manifest.tsv`

Beyond the 11 recovered PDFs above, `1176_s1_s3/project/sources/manifest.tsv` (19 data rows total) tracks 8 additional artifacts, including browser-captured PNGs and re-fetched files whose SHA-256 values differ from earlier runs:

- `urei_r10743` (`L7`, `sources/ua_1176LN_seriesD.png`): `d9f997f9d098479defbea84775acb597e20ead3a579bd751b68ac03d61b18c91` — note records `was sha256 428a0ebc1457` (owner-captured PNG 2026-12-27; original JPG could not be fetched).
- `ds_mmbd1501` (`L16`, `sources/ds_mmbd1501.pdf`): `ef0d54684f3237e2d72a2645ef0dfe020750f48822fa924149d89cccad367a24` — note records `was sha256 a66f0aec3c77` (RS-Online CDN re-fetch of Fairchild MMBD1500 Rev B3).
- `sowter_1260_specs` (`L17`, `sources/sowter_1260_specs.html`): `e7487ef0719eb0139107b86cf0e8f26b7b4d340d4c12293d41be5c48f6e61e8c` — note records `was sha256 4ca2eeef7052` (`gmk normalized sha`).
- `sowter_1260_plot` (`L18`, `sources/sowter_1260_plot.png`): `43eb03fad322d2e20161e8883f3d1e455c6a53c338262482fd2bf76f113dfcbc` — note records `was sha256 c1b107ef4df7` (owner-captured PNG 2026-12-27; 26 digitized AP points -> `L_leak=1.1170 mH`, `k=0.99993794`).
- `utc_DATA` (`L19`, `sources/docs/utc_DATA.pdf`): `dbbf347d416094919f3a0a9420f896e370767acc67ad46005ed6c8bd2bd6be41`.
- `ds_nsc_1982_index` (`L20`, `sources/nsc1982_p1-11.png`): `753dcbb4cbb2268536b24e357fc289497d429f96b06dce83364bd6a25a772851` (archive.org reader screenshot).
- `ds_nsc_p07_table` (`L21`, `sources/nsc1982_p8-10.png`): `496edec084c0ae220f0caaf05bff217d715d3840e3faaaed2869b66ffbc5d231` (archive.org reader screenshot).
- `ds_nsc_p07` (`L22`, `sources/nsc1982_p8-11.png`): `931d058dab344f28205f2bd2ded575e917891fb98bc86fa70ef9fab05a8e32d8` (archive.org reader screenshot).

## 3. Exact W2 Gap Blockers (from `origin/wip/exam-1176`)

All references below are inside `gearmodkit/evidence/blind_rooms_20261225/1176_s1_s3/project/` on `origin/wip/exam-1176` (`124a57dd24c8f2707bc54d98434eb046e67ff5b6`).

### 3.1 `T1_K` — UTC O-12 Input Transformer
- `sources/tp_map.tsv:6`: `T1_K` still set to `PLACEHOLDER 0.9999` (`leakage not published; kit default 0.9999`).
- `sync_map.tsv:13`: upgraded to `UNVERIFIED 0.99993794` using Sowter 1260 AP plot (`sowter_1260_specs` + `sowter_1260_plot`: `Lp=9 H`, `DCR=91 ohm`, `L_leak=1.1170 mH`).
- `sync_map.tsv:10-12`: `T1_LM` = `PROXY 3.1` H, `T1_DCR_P` = `UNVERIFIED 45` ohm (`utc_DATA`), `T1_DCR_S` = `hãng 12` ohm (UTC 1962-63 catalog).
- `DECISIONS.md:73,86`: linear frequency response closed (`ac --sens 20%` below `0.1 dB`), but **core saturation** (Kraftwerk Ko12 reference: `+8 dBm`, `2% @ 30 Hz`) remains **OPEN**.

### 3.2 `T2_K` — UA-5002 Output Transformer
- `sources/tp_map.tsv:10`: `T2_K` still set to `PLACEHOLDER 0.9999` (`leakage not published; kit default 0.9999`).
- `sync_map.tsv:17`: reclassified as `BOUND 0.9999` (no published AP/leakage plot for Kraftwerk 5002K, Kraftwerk 5002-A, or UTM3502; Delatsch unwinding covers turns ratio `20:1` only).
- `sync_map.tsv:14-16`: `T2_LM` = `PROXY 2.3` H, `T2_DCR_P` = `PROXY 35` ohm, `T2_DCR_S` = `PROXY 1.52` ohm.
- `DECISIONS.md:74`: linear frequency response closed (`T2_K`, `T2_LM` `0.091 dB`, `T2_DCR_P` `0.098 dB` all `< 0.1 dB`), but **core saturation (`T2_SAT`)** remains **OPEN** (no published `V*s` or `50 Hz` THD).

### 3.3 `2N3707` / `2N3707_LOW` (Q2, Q3, Q5, Q7–Q10)
- Earlier evidence files (`r3_same_as_r2.txt:3,10,17,24,31` (in project evidence subdir), `results/swap_UA1176LN_R5.csv:2`, `results/thd_R2_calibrated.csv:2`) still carry legacy tags: `2N3707 PROXY, 2N3707_LOW PROXY`.
- `spice/models.lib:335-340`: `2N3707` was replaced with a curve fit to National Semiconductor 1982 Databook Process 07 (`ds_nsc_p07`, `Bf=435.1`, `VBE -43 mV` for warm unit), while explicitly noting `reverse and saturation terms are those of the BC546B card. A typical part, not a measured one.`
- `spice/models.lib:342-344`: `2N3707_LOW` (used only for `Q5` per R-10743 note 1 `hFE < 250`) carries `UNVERIFIED src=ds_ti_2n3707` with `Bf=200` and non-zero reverse/saturation defaults.
- `DECISIONS.md:75`: status remains **OPEN** (typical datasheet curves, no measured unit).

### 3.4 `Q8` Nonlinear CPU & ALL-Button Exception
- `DECISIONS.md:82-84,139-143`: runtime keeps `--linearize CR1,Q14,Q2,Q3,Q5,Q8,Q9` with `ALL` at `8x` and `R4/R8/R12/R20/OFF` at `2x`.
- Current runtime (`e95fa308`, 2026-12-28): `ALL` `15 kHz` CPU = `86.19% @ 48k` / `87.60% @ 192k` (`<= 95%`), but keeping `Q8` live raises CPU to `104.38% @ 48k` / `105.86% @ 192k` (exceeds `95%`; earlier runtime hit `151.84%`).
- With `Q8` linearized:
  - `os-pick` ALL-button top `0.7 dB` (`-19.7` to `-19 dBu`): NMR **`+2.0 dB @ 9391 Hz`** (signed exception 2026-12-27).
  - `audit-4b` ALL-button sine `1 kHz` null at `-19` to `-20.2 dBu`: **`-55.9` to `-56.8 dB`** (fails `-60 dB` limit; not yet covered by signed exception as of 2026-12-28).

### 3.5 Other Open W2 Items
- `FDH333` (`CR2/CR3`): `UNVERIFIED` audible (`spice/models.lib:333-334`, `DECISIONS.md:78`, `results/swap_swap_fdh.csv`).
- `2N5457` (`Q1`): `VTO=-1.2516109` typical `-1.2 V` sample; `12.7 dB` sensitivity before `R59` Q-bias trim (`DECISIONS.md:72,79`).
- `urei_manual_sn7652` ratio thresholds: `targets.tsv:9` notes SN `7652+` is Rev G/H (op-amp input), not Rev D (O-12 transformer input).
- Two-stage release timing: `0.55–3.3 s` after `1 s` hold vs published `50 ms–1.1 s` (`DECISIONS.md:85`).

## 4. Recommended S10 W2 Closure Path
1. Keep the `11/11` primary PDF sources pinned by SHA-256 in `SOURCES_MANIFEST.tsv` and verified by `verify_1176_sources.py`.
2. Replace `sources/tp_map.tsv` `PLACEHOLDER` entries for `T1_K` / `T2_K` only if measured bench/AP leakage plots for UTC O-12 and UA-5002 become available; otherwise maintain explicit `UNVERIFIED`/`BOUND` flags and open core-saturation rows.
3. Measure or obtain real `2N3707` reverse/saturation parameters (and update `Q5` `2N3707_LOW` provenance) to retire legacy `PROXY` strings in downstream evidence.
4. Resolve `Q8` live CPU (`<= 95%`) or obtain explicit sign-off on the `audit-4b` ALL-button `-55.9 dB` null alongside the existing `os-pick` exception.
