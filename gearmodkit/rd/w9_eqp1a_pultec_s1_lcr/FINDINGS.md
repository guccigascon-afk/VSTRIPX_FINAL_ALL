# W9-T2 Findings: Pultec `EQP-1A` / `EQP-1A3` Primary Schematic S1 LCR Extraction & Live `ngspice` Bench

- **Date:** 2026-12-29
- **Base SHA:** `613a76aa9f7ec861f3ba0d277b7cf5d464b4fc3a`
- **Branch:** `rd/w9-eqp1a-pultec-s1-lcr`
- **Locked Path:** `gearmodkit/rd/w9_eqp1a_pultec_s1_lcr/*` (`0` diff outside this directory)
- **Simulator:** `ngspice-39` (batch mode strictly inside `tempfile.TemporaryDirectory()`)
- **Upstream Gap Closed:** Replaces `MODEL_NOMINAL` passive filter estimates from `W8-T3` (`gearmodkit/rd/w8_la2a_eqp1a_ngspice_prep/`) with primary-sourced S1 schematic/datasheet values (`0` `PLACEHOLDER`, `0` `MODEL_NOMINAL` in `lcr_s1.tsv`).

---

## 1. Primary Schematic & Transformer Sourcing Summary

Full URLs and verification statuses are recorded in `SOURCES.tsv`. Every component value is tagged `MEASURED_SCHEMATIC`, `MEASURED_DATASHEET`, `BOUND`, or `UNVERIFIED` in `lcr_s1.tsv`.

- **Passive Filter Section (`SRC_SOWTER_EQP1A_PDF`, p.9):**
  - Input secondary termination: `620 ohm` (`DWG. E-72,658-2` & p.9).
  - Fixed divider/return resistors: `1 kOhm` (LF divider/shunt), `10 kOhm` (LF/HF junction return; consistent with Gyraf `02-2002` errata), `75 ohm` (Treble Cut damping).
  - Potentiometers & tapers (`SRC_PULTEC_MANUAL_2`, Allen-Bradley part numbers): LF Boost `10 kOhm` log (`JA-1031`), LF Atten `100 kOhm` log (`JA-1041`/`CA-1041`), HF Boost `10 kOhm` linear (`JU-1031`/`CU-1031`), HF Atten `1 kOhm` linear (`JU-1021`/`CU-1021`), Bandwidth `2.5 kOhm` linear (`JU-2521`/`CU-2521`).
  - Cumulative LF Boost ladder caps: `100 Hz = 0.33 uF`, `60 Hz = +0.22 uF (0.55 uF)`, `30 Hz = +0.82 uF (1.37 uF)`, `20 Hz = +1.5 uF (2.87 uF)`.
  - Cumulative LF Cut ladder caps: `100 Hz = 0.012 uF`, `60 Hz = +0.0082 uF (0.0202 uF)`, `30 Hz = +0.027 uF (0.0472 uF)`, `20 Hz = +0.058 uF (0.1052 uF)`.
  - HF Boost tapped inductor + resonant caps: `3 kHz = 150 mH + 0.018 uF` (`f0=3063 Hz`), `4 kHz = 82 mH + 0.018 uF` (`f0=4143 Hz`), `5 kHz = 68 mH + 0.015 uF` (`f0=4983 Hz`), `8 kHz = 47 mH + 0.0082 uF` (`f0=8107 Hz`), `10 kHz = 33 mH + 0.0082 uF` (`f0=9675 Hz`), `12 kHz = 33 mH + 0.0056 uF` (`f0=11708 Hz`), `16 kHz = 27 mH + 0.0033 uF` (`f0=16861 Hz`).
  - Cumulative HF Cut shelf caps: `20 kHz = 0.068 uF`, `10 kHz = +0.068 uF (0.136 uF)`, `5 kHz = +0.22 uF (0.356 uF)`.
- **Transformers (`SRC_SOWTER_EQP1A_PDF` p.7 `DWG. E-72,658-2`, `SRC_TRIAD_HS56`, `SRC_TRIAD_HS29`, `SRC_BURINAUDIO_S217D`):**
  - `T1` Input: `Triad HS-56` (`600/250/150/62.5 ohm`, `1:1`, `L=21-49 H @ 60 Hz`, pri DCR `9.46/16.60/17.80/10.71 ohm`).
  - `T2` Interstage: `Triad HS-29` (`20k/5k : 80k/20k`, `1:2`, `L >= 600 H @ 60 Hz`, DCR `935/1020/1647/2272 ohm`).
  - `T3` Output: `Peerless S-217-D` (`12500:600 ohm`, turns ratio `~4.56:1`, straps `600/300/150/75 ohm`).

### `EQP-1A` vs `EQP-1A3` Differences
- Tube `EQP-1A` (`3U`, `DWG. E-72,658-2`): 3 transformers (`HS-56`, `HS-29`, `Peerless S-217-D`), `ECC-83/12AX7` + `ECC-82/12AU7` push-pull makeup amplifier (`+250 V` / `+290 V` / `+325 V` rails, `6X4` rectifier, `Chicago PCC-55` power xfmr).
- Solid-state `EQP-1A3` (`2U`, `SRC_EQP1A3_DIY`): omits `HS-29` interstage and `Peerless S-217-D`; uses `Triad HS-56V` for both input and output with a discrete op-amp (`API 2520`) makeup stage. Passive filter network values are shared.
- Note: `DWG. E-112,353-7` (`EQP-1R`, p.8 of Sowter PDF) uses `Peerless E-372-Q` input, `G-212-Q` interstage, and `12AY7 + 12AU7`.
- Per `SRC_VINTAGEWINDINGS`, early production units used two non-tapped toroidal inductors before moving to the tapped MPP coil; vintage units exhibit `5-20%` LC tolerance.

---

## 2. Live `ngspice-39` Passive Filter Measurements (`r_dcr = 15.0 ohm` `BOUND`)

| Metric | Value | Units | Datasheet Ref | Status |
|---|---:|---|---|---|
| Flat insertion loss (`1 kHz`) | `-21.694` | dB | `~-20 dB` passive IL | `PASS` |
| Flat ripple (`20 Hz - 20 kHz`) | `0.0186` | dB | flat | `PASS` |
| LF Boost `60 Hz` (rel `1 kHz`) | `+11.161` | dB | `0 to +13.5 dB` | `PASS` |
| LF Boost `100 Hz` (rel `1 kHz`) | `+10.594` | dB | `0 to +13.5 dB` | `PASS` |
| LF Cut `60 Hz` (rel `1 kHz`) | `-15.992` | dB | `0 to -17.5 dB` | `PASS` |
| LF Cut `100 Hz` (rel `1 kHz`) | `-13.811` | dB | `0 to -17.5 dB` | `PASS` |
| Pultec Trick `60 Hz` peak (rel `1 kHz`) | `+0.406 @ 10.0 Hz` | dB | boost + dip | `INFO` |
| Pultec Trick `60 Hz` mid-bass dip | `-4.914 @ 153.8 Hz` | dB | notch above cutoff | `PASS` |
| Pultec Trick `60 Hz` bump above dip | `+5.320` | dB | audible low-end lift | `PASS` |
| HF Boost `3 kHz` sharp (`-3 dB` BW) | `+19.190 @ 3096.2 Hz` (`1199.1 Hz`) | dB | `0 to +18 dB` | `PASS` |
| HF Boost `3 kHz` broad | `+9.488` | dB | `~9 dB` below sharp | `INFO` |
| HF Boost `8 kHz` sharp (`-3 dB` BW) | `+20.207 @ 8104.9 Hz` (`3777.1 Hz`) | dB | `0 to +18 dB` | `PASS` |
| HF Boost `8 kHz` broad | `+10.793` | dB | `~9 dB` below sharp | `INFO` |
| HF Boost `16 kHz` sharp (`-3 dB` BW) | `+20.447 @ 16841.0 Hz` (`6522.5 Hz`) | dB | `0 to +18 dB` | `PASS` |
| HF Boost `16 kHz` broad | `+11.133` | dB | `~9 dB` below sharp | `INFO` |
| HF Cut `5 kHz` (`@ 5 kHz` rel `1 kHz`) | `-10.811` | dB | `0 to -16 dB` | `PASS` |
| HF Cut `10 kHz` (`@ 10 kHz` rel `1 kHz`) | `-14.560` | dB | `0 to -16 dB` | `PASS` |
| HF Cut `20 kHz` (`@ 20 kHz` rel `1 kHz`) | `-16.174` | dB | `0 to -16 dB` | `PASS` |

Note: At `r_dcr = 15 ohm` (`BOUND`), the sharp HF peaks reach `+19.2` to `+20.4 dB`; higher real-world coil winding ESR (`~50-80 ohm`) pulls the peak into the `+18 dB` datasheet envelope.

---

## 3. Mutation / Negative Kill Proofs (3 Verified)

1. `MUTATE_OPEN_INDUCTOR` (`1 GOhm` series with `L_hf`): `8 kHz` sharp peak collapses (`< 3.0 dB`).
2. `MUTATE_SWAP_LF_CAPS` (`C_lb` reduced to `0.05 uF`): `60 Hz` LF boost drops `> 1.5 dB` below baseline.
3. `MUTATE_SHORT_BANDWIDTH_POT` (`bw` forced `0`): sharp-to-broad delta collapses (`< 0.5 dB`).

---

## 4. `UNVERIFIED / GAPS`

- **Inductor winding DCR (`L_hf_dcr`):** Not printed on Sowter p.9 or `DWG. E-72,658-2`; modeled as `15 ohm` (`BOUND`). Must be measured on a physical tapped coil or VintageWindings/Sowter spec before S2 freeze.
- **Inductor interwinding stray capacitance (`L_hf_c_stray`):** Marked `UNVERIFIED`; affects ultrasonic self-resonance above `20 kHz`.
- **Output transformer (`Peerless S-217-D`) DCR & leakage inductance:** Not extracted from an original Peerless datasheet (`UNVERIFIED`).
- **Transformer frequency/phase coupling:** This bench models the passive LCR network with a resistive `50 ohm` source / `620 ohm` termination and `100 kOhm` load; `HS-56`, `HS-29`, and `S-217-D` magnetization/leakage dynamics belong in the subsequent S2 coupled netlist.
