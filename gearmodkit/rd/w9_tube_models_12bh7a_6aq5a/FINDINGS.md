# W9-T1 Findings: `12BH7A` & `6AQ5A` Primary Datasheets, Koren Fits & Live `ngspice` Verification

- **Date:** 2026-12-29
- **Base SHA:** `613a76aa9f7ec861f3ba0d277b7cf5d464b4fc3a`
- **Branch:** `rd/w9-tube-models-12bh7a-6aq5a`
- **Locked Path:** `gearmodkit/rd/w9_tube_models_12bh7a_6aq5a/*` (`0` diff outside this directory)
- **Simulator:** `ngspice-39` (batch mode strictly inside `tempfile.TemporaryDirectory()`)
- **Context:** Closes the `12BH7A` (`EQP-1A` makeup) and `6AQ5A` (`LA-2A` sidechain / EL panel driver) tube model gap disclosed in `gearmodkit/rd/w8_la2a_eqp1a_ngspice_prep/FINDINGS.md`.

---

## 1. Primary Datasheet Sourcing (`MEASURED_DATASHEET`)

Primary vintage PDFs were fetched from authoritative archives, visually inspected, SHA-256 hashed, and **deleted** after extraction (`0` binary PDFs committed). Cross-checked against secondary manufacturers (`Tung-Sol` 1962-07-01 for `12BH7A`; `GE ET-T1288A` 1961-12 for `6AQ5A`). Full ledger in `SOURCES.tsv`.

- **`12BH7A`** — RCA Tube Division, *Medium-Mu Twin Triode*, Mar. 1, 1955 (Tentative Data 1), SHA-256 `d88c6e9f0fb7ff6b179203e4ff1a471d5855ae9de5d32fd76a82ae8137f7a2de`:
  - Per-unit capacitances (p.1): `Cgp = 2.6 pF`, `Ccg = 3.2 pF`, `Ccp = 0.5 pF` (Unit 1) / `0.4 pF` (Unit 2).
  - Class A1 (p.2): `Vp = 250 V, Vg = -10.5 V -> Ip = 11.5 mA, gm = 3100 umho, rp = 5300 ohm, mu = 16.5`; `Vp = 250 V, Vg = -14 V -> Ip = 4.0 mA`; cutoff `Vg ≈ -23 V -> Ip = 50 uA`.
- **`6AQ5A`** — RCA Electron Tube Division, *Beam Power Tube*, 11-58 (Data 1–2), SHA-256 `a113db7aa881a8e78e740ad4f15a300407498abed14726b563f1029513aa977b`:
  - Capacitances (p.1): `Cgp = 0.4 pF`, `Cin = 8.0 pF`, `Cout = 8.5 pF`.
  - **Pentode Mode** Class A1 (p.2):
    - `250/250/-12.5 V -> Ip0 = 45 mA, Ig20 = 4.5 mA, gm = 4100 umho, rp = 52000 ohm` *(note: printed value is `52000`, not `50000`)*.
    - `180/180/-8.5 V -> Ip0 = 29 mA, Ig20 = 3.0 mA, gm = 3700 umho, rp = 58000 ohm`.
    - Class AB1 Push-Pull zero-signal (p.2, 2 tubes halved per tube): `250/250/-15 V -> Ip0 = 35 mA, Ig20 = 2.5 mA`.
  - **Triode Connection** (`Vg2` tied to `Vp`, p.3 Vertical-Deflection Amplifier):
    - `250/-12.5 V -> Ip = 49.5 mA, gm = 4800 umho, rp = 1970 ohm, mu = 9.5`; cutoff `Vg1 ≈ -37 V -> Ip = 0.5 mA`.

---

## 2. Fitted Koren Parameters & GMK Drop-In Format (`DERIVED_FIT`)

Verified directly against `gearmodkit/kit/templates/dk_rt/00_tube_kernel.h` (read-only):
- **Triode (`TRIODE`)**: `Ip = (2 / KG1) * E1^EX` (`2x` factor matches `12AU7` in `audio_std.lib`).
- **Pentode (`PENTODE`)**: `Ip = (1 / KG1) * E1^EX * atan(Vp / KVB)`, `Ig2 = (Vg2/MU + Vg1)^EX / KG2` (`1x` factor matches `6V6GT` in `audio_std.lib`).

Fitted via `scipy.optimize.least_squares` (`0` banned tools):

```spice
.MODEL 12BH7A TRIODE (MU=18.1157 EX=1.4533 KG1=1410.076 KP=95.5231 KVB=5000.0)
.MODEL 6AQ5A PENTODE (MU=11.1208 EX=1.6563 KG1=2190.601 KG2=10101.91 KP=25.2390 KVB=35.4970)
.MODEL 6AQ5A_TRIODE TRIODE (MU=10.0453 EX=1.3484 KG1=1257.359 KP=50.1821 KVB=171.735)
```

---

## 3. Live `ngspice-39` vs Primary Datasheet Error Table

| Tube & Point | Metric | Datasheet | `ngspice-39` | Rel. Error |
|---|---|---:|---:|---:|
| `12BH7A` `250/-10.5` | `Ip` (mA) | `11.50` | `11.683` | `+1.59%` |
| `12BH7A` `250/-10.5` | `gm` (uS) | `3100.0` | `3079.0` | `-0.68%` |
| `12BH7A` `250/-10.5` | `rp` (ohm) | `5300.0` | `5319.1` | `+0.36%` |
| `12BH7A` `250/-10.5` | `mu` | `16.50` | `16.378` | `-0.74%` |
| `12BH7A` `250/-14.0` | `Ip` (mA) | `4.00` | `3.838` | `-4.05%` |
| `12BH7A` `250/-23.0` | `Ip` (mA) | `0.050` | `0.0548` | `+9.63%` |
| `6AQ5A` `250/250/-12.5` | `Ip` (mA) | `45.00` | `46.048` | `+2.33%` |
| `6AQ5A` `250/250/-12.5` | `Ig2` (mA) | `4.50` | `4.472` | `-0.62%` |
| `6AQ5A` `250/250/-12.5` | `gm` (uS) | `4100.0` | `4277.0` | `+4.32%` |
| `6AQ5A` `250/250/-12.5` | `rp` (ohm) | `52000` | `55556` | `+6.84%` |
| `6AQ5A` `180/180/-8.5` | `Ip` (mA) | `29.00` | `27.418` | `-5.46%` |
| `6AQ5A` `180/180/-8.5` | `Ig2` (mA) | `3.00` | `2.901` | `-3.29%` |
| `6AQ5A` `180/180/-8.5` | `gm` (uS) | `3700.0` | `3466.0` | `-6.32%` |
| `6AQ5A` `180/180/-8.5` | `rp` (ohm) | `58000` | `47619` | `-17.90%` |
| `6AQ5A` `250/250/-15.0` (PP/2) | `Ip` (mA) | `35.00` | `36.196` | `+3.42%` |
| `6AQ5A` `250/250/-15.0` (PP/2) | `Ig2` (mA) | `2.50` | `2.774` | `+10.96%` |
| `6AQ5A_TRIODE` `250/-12.5` | `Ip` (mA) | `49.50` | `49.499` | `-0.00%` |
| `6AQ5A_TRIODE` `250/-12.5` | `gm` (uS) | `4800.0` | `4808.0` | `+0.17%` |
| `6AQ5A_TRIODE` `250/-12.5` | `rp` (ohm) | `1970.0` | `1972.4` | `+0.12%` |
| `6AQ5A_TRIODE` `250/-12.5` | `mu` | `9.50` | `9.483` | `-0.18%` |

Both plate-curve sweeps (`12BH7A` `50..300 V`, `6AQ5A` `50..250 V`) are positive and strictly monotonic.

---

## 4. Mutation Kills (3/3 Caught)

1. `MUTATE_12BH7A_MU` (`MU=18.1157 -> 9.0000`) -> caught by Gate 2 (`12BH7A` DC/mu check).
2. `MUTATE_6AQ5A_KG1` (`KG1=2190.601 -> 4381.202`) -> caught by Gate 2 (`6AQ5A` `Ip` halves).
3. `MUTATE_POLARITY_FLIP` (`BIP` current sign negated) -> caught by Gate 2 (negative current / monotonicity failure).

---

## 5. Drop-In Integration Notes & `UNVERIFIED / GAPS`

- To promote into `gearmodkit/kit/models/audio_std.lib` in a future PR, append the three `.MODEL` lines in Section 2 with their `gmk: UNVERIFIED` provenance headers from `models_w9_tubes.lib`.
- **`UNVERIFIED / GAPS`:**
  - Models are fitted to tabulated datasheet operating points and cutoff points; full digitized `Ia(Va, Vg)` curve CSVs (`curve-check`) and grid-current parameters (`GG`/`XI`/`CG`) are not yet present.
  - `12BH7A` `KVB = 5000.0` sits at the fit upper bound (consistent with `12AX7` `9112` and `12AT7` `5125` in `audio_std.lib`).
  - `6AQ5A` `180/180/-8.5` `rp` error is `-17.90%` due to single-exponent Koren knee trade-off across both `180 V` and `250 V` operating points.
