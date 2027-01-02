# W10-T3 Findings: Teletronix `LA-2A` Complete Signal-Chain Parity Bench (`ngspice-39`)

- **Date:** 2026-12-30 NZDT
- **Base SHA:** `bc246a1f755ed37a12619fd21933a7d1373f602f`
- **Branch:** `rd/w10-la2a-chain-ngspice`
- **Locked Path:** `gearmodkit/rd/w10_la2a_chain_ngspice/*` (`0` diff outside this directory)
- **Simulator:** `ngspice-39` (batch mode inside `tempfile.TemporaryDirectory()`)
- **Model Library:** `la2a_chain.lib` (self-contained; zero edits to `gearmodkit/kit/models/audio_std.lib`)

---

## 1. Model Provenance & `MODEL_BOUND` Disclosure

| Subcircuit | Part | Provenance | Key Caveat / Assumption |
|---|---|---|---|
| `12AX7A` | `V1A`, `V1B`, `V3` | `gearmodkit/kit/models/audio_std.lib:204` (`GE` + `DAFx-11` Table 1) | `2/KG1` GMK Koren triode convention |
| `12BH7A` | `V2A`, `V2B` (WCF) | `W9-T1` commit `29a495d` (`RCA 1955-03-01` datasheet fit) | Single-unit model; no grid current term |
| `6AQ5A` | `V4` (SC EL driver) | `W9-T1` commit `29a495d` (`RCA 1958-11` datasheet fit) | Pentode mode; no grid current term |
| `A10_BOUND` | `UTC A-10` input (`1:10`) | `MODEL_BOUND` | Linear equivalent (`RP=45`, `LM=12 H`, `RS=3.2 k`, `LLS=0.12 H`, `CW=40 pF`); **no core B-H hysteresis** |
| `A24_BOUND` | `UTC A-24` output (`5:1`) | `MODEL_BOUND` | Linear equivalent (`RP=450`, `LM=40 H`, `RS=25`, `LLS=0.8 mH`, `CW=120 pF`); **no core B-H hysteresis** |
| `T4B` divider | `R_ser = 68k`, stepped `R_cell` | `W8-T3` (`MODEL_NOMINAL`) | Steady-state stepped CdS resistance (`10 M` dark down to `1.0 k` deep GR); **not `VTL5C3`** |

---

## 2. Live `ngspice-39` Measurements (Zero Mocked Numbers)

### 2.1 DC Operating Points (`B+ = 275.0 V`, dark `T4B`)

| Stage / Node | Measured Voltage | Derived Current | Notes |
|---|---:|---:|---|
| `B+` rail | `275.000 V` | - | Main high-voltage supply |
| `V1A` (`12AX7A` input amp) | `Vp = 122.258 V`, `Vk = 1.041 V` | `Ia = 0.694 mA` | Cathode receives global NFB (`R_fb = 47k`, `C_fb = 4.7 uF`) |
| `V1B` (`12AX7A` voltage amp) | `Vp = 179.792 V`, `Vk = 1.428 V` | `Ia = 0.952 mA` | Cathode bypassed (`C_k1b = 47 uF`) |
| `V2A` (`12BH7A` WCF top) | `Vp = 268.270 V`, `Vk = 142.762 V` | `Ia = 5.608 mA` | `R_p2a = 1.2k` senses current for `V2B` drive |
| `V2B` (`12BH7A` WCF bot) | `Vp = 137.154 V`, `Vk = 5.608 V` | `Ia = 5.608 mA` | Balanced dead-center near `B+/2 = 137.5 V` |
| `V3` (`12AX7A` sidechain) | `Vp = 179.550 V`, `Vk = 1.432 V` | `Ia = 0.955 mA` | Quiescent DC operating point check |
| `V4` (`6AQ5A` EL driver) | `Vp = 252.695 V`, `Vg2 = 182.090 V`, `Vk = 9.470 V` | `Ia = 22.305 mA`, `Ig2 = 1.977 mA` | Active Class A1 operating point (`R_sg4 = 47k`, `R_k4 = 390`) |

### 2.2 Small-Signal Frequency Response (`dark T4B`, `1 kHz` gain = `+35.106 dB`)

| Frequency | Abs Gain (dB) | Rel `1 kHz` (dB) |
|---|---:|---:|
| `20 Hz` | `+35.756` | `+0.650` |
| `100 Hz` | `+35.126` | `+0.020` |
| `1 kHz` | `+35.106` | `+0.000` |
| `10 kHz` | `+35.111` | `+0.006` |
| `20 kHz` | `+35.110` | `+0.004` |

- Max `|dev|` across `20 Hz – 20 kHz`: **`0.650 dB`** (within UA `±1 dB` spec). The mild `+0.650 dB` lift at `20 Hz` comes from the `C_fb = 4.7 uF` coupling pole in the NFB loop reducing feedback slightly at sub-bass frequencies.

### 2.3 Stepped `T4B` Gain Reduction Sweep (`1 kHz`)

| State | `R_cell` (ohm) | Gain (dB) | GR (dB) |
|---|---:|---:|---:|
| `dark_s0.00` | `10000000.0` | `+35.106` | `+0.000` |
| `s0.05` | `240340.0` | `+31.384` | `-3.722` |
| `s0.10` | `79610.0` | `+26.668` | `-8.437` |
| `s0.20` | `26210.0` | `+19.524` | `-15.582` |
| `s0.40` | `8660.0` | `+10.916` | `-24.190` |
| `s0.60` | `4530.0` | `+5.544` | `-29.562` |
| `s0.80` | `2860.0` | `+1.655` | `-33.451` |
| `s1.00` | `2000.0` | `-1.397` | `-36.503` |
| `deep_1k` | `1000.0` | `-7.353` | `-42.459` |

- Strictly monotonic decreasing: **`True`**, max GR = **`-42.459 dB`**.

### 2.4 Transient `1 kHz` THD at `+10 dBu` Output (`.tran 10u 20m 10m 10u` + `fourier`)

- Input drive: `0.06085 Vpk`
- Measured output fundamental: `2.4480 Vrms` (`+9.995 dBu`)
- Measured THD: **`0.03575%`** (below `< 0.5%` UA spec and `< 1.0%` bench gate; real hardware THD includes iron-core transformer hysteresis and tube sample spread, omitted in linear `MODEL_BOUND` `A10_BOUND`/`A24_BOUND`).

---

## 3. Mutation / Negative Kill Proofs (3 Verified)

1. `invert_r_cell=True` -> GR collapses (`> -1.0 dB`) instead of compressing to `<= -20 dB`.
2. `short_nfb=True` -> `1 kHz` gain shifts by `> 5 dB` relative to closed-loop nominal.
3. `b_plus_v=-275.0` -> tubes cut off, `V(v2_out) < 1.0 V`, gain collapses (`< -20 dB`).

---

## 4. `UNVERIFIED / GAPS`

- `UTC A-10` and `UTC A-24` core B-H hysteresis curves and measured winding leakage/capacitance are not yet digitized (`MODEL_BOUND` linear equivalents used here).
- Full closed-loop AC sidechain-to-EL-panel dynamic transient simulation (linking `V4` output through the EL panel nonlinear threshold and CdS dual-time-constant memory into the audio `R_cell` in a single `.tran` deck) remains future work.
- `12BH7A` and `6AQ5A` Koren fits from `W9-T1` do not yet include grid-current parameters (`GG/XI/CG`).
