# W8-T2 — `1176LN` W2 Device Gaps: `2N3707` & `T1_K` / `T2_K`

- **Date:** 2026-12-29
- **Branch:** `rd/w8-1176-w2-device-gap`
- **Base SHA:** `7d5eff601c5f8013d6235c1f8ba6bd0a4320717a`
- **Read-only reference branch:** `origin/wip/exam-1176` (`git show` only; PR `#71` untouched)
- **Scope:** Close the two W2 `1176LN` device gaps documented in `gearmodkit/rd/w6_1176_sources_manifest/` (`2N3707` / `2N3707_LOW` replacing `PROXY`, and `T1_K` / `T2_K` replacing `PLACEHOLDER`) with primary-sourced SPICE models, structured bounds TSV, and live `ngspice-39` DC/AC/sensitivity verification.

## 1. Primary Sources (Verified URLs)

- **Central Semiconductor `2N3707–2N3711` datasheet (`ds_central_2n3707`):** `https://www.mouser.com/datasheet/2/68/2n3707-3711-15606.pdf`
  - `hFE = 100–400` @ `VCE = 5.0 V`, `IC = 100 uA`
  - `VBE(on) = 0.5–1.0 V` @ `VCE = 5.0 V`, `IC = 1.0 mA`
  - `VCE(sat) <= 1.0 V` @ `IC = 10 mA`, `IB = 0.5 mA`
  - `NF <= 5.0 dB` @ `VCE = 5.0 V`, `IC = 100 uA`, `RG = 10 k`, `BW = 15.7 kHz`
- **TI `2N3707` (1973) datasheet (`ds_ti_2n3707`):** `https://www.rf-microwave.com/resources/products_attachments/5a438725020d4.pdf`
  - `hFE = 100–400` @ `0.1 mA`, `VEBO = 6 V`, `VBE = 0.5–1.0 V` @ `1 mA`.
- **National Semiconductor Transistor Databook (1982), Process 07 (`ds_nsc_p07_table` / `ds_nsc_p07`):**
  - `https://archive.org/details/bitsavers_nationaldaTransistorsDatabook_33681658/page/8-10` (`hFE typ = 360` @ `1 mA`, `Cob typ = 1.7 pF` @ `5 V`)
  - `https://archive.org/details/bitsavers_nationaldaTransistorsDatabook_33681658/page/8-11` (DC/AC curves, `CJE/CJC/TF`, `VAF = 62` from `hoe = 15 uS` on p.8-12)
- **Sowter Type `1260` (UTC `O-12` replacement) specs (`sowter_1260_specs`):** `https://www.sowter.co.uk/specs/1260.php`
  - Ratio `1.58:1` (`500/200`), `Lp ~ 9 H`, Total DCR (ref pri) `~91 ohm`, FR `+/-1.5 dB` `5 Hz–70 kHz` (`6k4:10k`), max level `0.5% THD @ 50 Hz = +6.2 dBu`.
- **UTC Transformer Catalog 1962–63 & UTC Data Chart (`utc_catalog_1962`, `utc_DATA`):**
  - `https://flurrydynelabs.com/Transformer%20Catalogs/UTC_Transformers_Catalog_1962-1963.pdf` (`+/-1 dB` `30–20000 Hz`, 200/250 winding DCR `12 ohm`)
  - `https://bunkerofdoom.com/xfm/UTCCHART/utc_DATA.pdf` (500/600 winding DCR `45 ohm`)
- **Kraftwerk Audio `5002K` (UA-5002 inspired) specs (`kraftwerk_5002k`):** `https://www.kraft-werk.tech/catalog-page/5002k-600-600`
  - `1:1` (`600:600 ohm`), `Lp ~ 2.3 H @ 100 Hz`, primary/secondary DCR `54/54 ohm` (bifilar), tertiary FB winding `~20:1` (`~45 turns`, `1.52 / 255 ohm`), CRGO M6 EI-57 gapped, flat `20 Hz–20 kHz` (`600:600`).

## 2. Live `ngspice-39` Verification Results

### 2.1 `Q2N3707` & `Q2N3707_LOW` (DC Gummel, `VCE(sat)`, `fT`, `BF` Sensitivity)

| Model | `BF` | `hFE @ 0.1 mA` | `hFE @ 1 mA` | `hFE @ 10 mA` | `VBE(on) @ 1 mA` | `VCE(sat) @ 10/0.5 mA` | `fT @ 1 mA` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `Q2N3707` (nominal warm-unit) | `435.1` | `292.9` | `348.4` | `313.5` | `0.5711 V` | `0.0571 V` | `143.1 MHz` |
| `Q2N3707_LOW` (`Q5`, `R-10743` `<250`) | `200.0` | `167.0` | `181.2` | `153.4` | `0.5711 V` | `0.0593 V` | `143.1 MHz` |
| `BF` sweep lower bound | `100.0` | `93.0` | `96.0` | `78.9` | `0.5711 V` | `0.0638 V` | `143.1 MHz` |
| `BF` sweep upper bound | `400.0` | `277.3` | `325.9` | `290.9` | `0.5711 V` | `0.0573 V` | `143.1 MHz` |

- `Q2N3707` satisfies Central/TI `hFE = 100–400 @ 0.1 mA`, `VBE(on) = 0.5–1.0 V @ 1 mA`, and `VCE(sat) <= 1.0 V @ 10/0.5 mA`.
- `Q2N3707_LOW` (`BF = 200.0`) satisfies `R-10743` note 1 (`Q5` low-`hFE` bin `< 250`) across the entire `0.1–10 mA` sweep while staying inside the `100–400` datasheet window at `0.1 mA`.
- **Honest status (`device_gap_bounds.tsv`):** Reverse/saturation Gummel-Poon terms (`NR`, `ISC`, `NC`, `BR`, `IKR`, `VAR`) remain `UNVERIFIED` typical BC546B-class defaults because no measured `2N3707` unit curve is published by TI/Central/National.

### 2.2 `T1_O12_BOUND` & `T2_5002_BOUND` (AC Frequency Response & `K` Sweep)

| Subcircuit | `Lp` (H) | `K` | `Gain @ 1 kHz` | `20 Hz` (rel) | `20 kHz` (rel) | `20–20k Flatness` | `f-3dB LF` | `f-3dB HF` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `T1_O12_BOUND` (Sowter 1260 AP fit) | `9.0` | `0.99993794` | `-11.40 dB` | `-0.28 dB` | `-0.06 dB` | `0.25 dB` | `5.16 Hz` | `> 100 kHz` |
| `T1_O12_BOUND` (UTC O-12 lower `Lp`) | `3.1` | `0.99993794` | `-11.40 dB` | `-1.94 dB` | `-0.01 dB` | `1.77 dB` | `14.97 Hz` | `> 100 kHz` |
| `T1_O12_BOUND` (`K` sweep) | `9.0` | `0.9999` | `-11.40 dB` | `-0.28 dB` | `-0.16 dB` | `0.25 dB` | `5.16 Hz` | `> 100 kHz` |
| `T1_O12_BOUND` (`K` sweep) | `9.0` | `0.9995` | `-11.41 dB` | `-0.27 dB` | `-2.83 dB` | `2.83 dB` | `5.15 Hz` | `20.77 kHz` |
| `T1_O12_BOUND` (`K` sweep) | `9.0` | `0.999` | `-11.45 dB` | `-0.24 dB` | `-6.67 dB` | `6.70 dB` | `5.11 Hz` | `10.46 kHz` |
| `T1_O12_BOUND` (`K` sweep) | `9.0` | `0.99` | `-14.29 dB` | `+2.56 dB` | `-22.83 dB` | `25.63 dB` | `n/a` | `1.75 kHz` |
| `T1_O12_BOUND` (broken mutant) | `9.0` | `0.5` | `-48.56 dB` | `+30.31 dB` | `-26.00 dB` | `56.12 dB` | `n/a` | `1.41 kHz` |
| `T2_5002_BOUND` (Kraftwerk 5002K) | `2.3` | `0.9999` | `-6.77 dB` | `-3.60 dB` | `-0.01 dB` | `3.33 dB` | `22.68 Hz` | `> 100 kHz` |
| `T2_5002_BOUND` (`K` sweep) | `2.3` | `0.9995` | `-6.77 dB` | `-3.60 dB` | `-0.20 dB` | `3.33 dB` | `22.68 Hz` | `90.33 kHz` |
| `T2_5002_BOUND` (`K` sweep) | `2.3` | `0.999` | `-6.78 dB` | `-3.60 dB` | `-0.77 dB` | `3.32 dB` | `22.68 Hz` | `45.18 kHz` |
| `T2_5002_BOUND` (`K` sweep) | `2.3` | `0.99` | `-7.02 dB` | `-3.42 dB` | `-12.89 dB` | `13.06 dB` | `21.76 Hz` | `4.73 kHz` |
| `T2_5002_BOUND` (broken mutant) | `2.3` | `0.5` | `-31.19 dB` | `+15.51 dB` | `-25.97 dB` | `44.36 dB` | `n/a` | `1.41 kHz` |

- Note on `T2_5002_BOUND` passive LF corner: In an open-loop `600:600 ohm` resistive test fixture with `Lp = 2.3 H`, `f-3dB LF = 22.68 Hz` (`-3.60 dB @ 20 Hz`). In the actual 1176LN output stage, the low-impedance `Q6` emitter follower and `20:1` tertiary NFB winding lower the effective source impedance and extend the LF response below `20 Hz`.
- **Honest status (`device_gap_bounds.tsv`):**
  - `T1_K` = `0.99993794` is marked `UNVERIFIED` (derived from Sowter 1260 AP plot fit `L_leak = 1.1170 mH`, not a direct UTC O-12 measurement). Core saturation remains `UNVERIFIED` / open.
  - `T2_K` = `0.9999` is marked `BOUND` (no published leakage inductance or AP plot for UA-5002 / Kraftwerk 5002K). Core saturation (`T2_SAT`) remains `UNVERIFIED` / open.

## 3. Deliverables & Status

1. `models_1176_w8.lib` — SPICE models `Q2N3707`, `Q2N3707_LOW`, `T1_O12_BOUND`, `T2_5002_BOUND`.
2. `device_gap_bounds.tsv` — 20 primary-sourced rows using `MEASURED_DATASHEET`, `BOUND`, or `UNVERIFIED` (zero `PROXY`/`PLACEHOLDER`).
3. `verify_1176_device_gaps.py` — live `ngspice` DC/AC/sensitivity verifier running strictly inside `tempfile.TemporaryDirectory()`.
4. `test_w8_1176_device_gap.py` — stdlib `unittest` suite (`unittest.main(argv=[sys.argv[0]])`) with live `ngspice` assertions and 4 mutation kills.
5. `FINDINGS.md` — this dossier.

## 4. Verification Commands (`rc=0`)

1. `python3 -I gearmodkit/rd/w8_1176_w2_device_gap/test_w8_1176_device_gap.py dummy_gmk_path` -> `Ran 10 tests ... OK` (`rc=0`)
2. `python3 -I gearmodkit/kit/tests/test_selftest_contract.py` -> `rc=0`
3. `python3 -I gearmodkit/kit/tests/test_slim_portable.py` -> `rc=0`
4. `python3 -I gearmodkit/kit/tools/gmk.py manifest --check --verify-copies` -> `rc=0`
