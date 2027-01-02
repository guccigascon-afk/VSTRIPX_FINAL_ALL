# W8-T3 Findings: `LA-2A` & `EQP-1A` Live `ngspice` Verification Bench

- **Date:** 2026-12-29
- **Base SHA:** `7d5eff601c5f8013d6235c1f8ba6bd0a4320717a`
- **Branch:** `rd/w8-la2a-eqp1a-ngspice-prep`
- **Locked Path:** `gearmodkit/rd/w8_la2a_eqp1a_ngspice_prep/*` (`0` diff outside this directory)
- **Simulator:** `ngspice-39` (batch mode inside `tempfile.TemporaryDirectory()`)
- **Inherited EC6 Dossier Path:** `gearmodkit/rd/ec6_la2a_eqp1a/` (read-only; note that the dispatch refers to `s9_ec6_batch6`, while the directory present at Base SHA is `gearmodkit/rd/ec6_la2a_eqp1a/`).

---

## 1. Pultec `EQP-1A` Passive LCR Filter & Tube Makeup Stage (`12AX7` / `12AU7`)

### Passive Coupled Boost/Cut Network (`.ac dec 60 10 20000`, `MODEL_NOMINAL`)
Component values follow a classic coupled RC/LCR Pultec ladder (`R_src = 600 ohm`, `R_load = 100k`, `C_lb = 680 nF`, `C_lc = 22 nF`, `L_hf = 0.15 H`, `C_hf = 6.8 nF`, `R_bw = 150..1650 ohm`). Marked `MODEL_NOMINAL` pending S1 schematic extraction from the 108 MB Pultec manual PDF.

| Metric | Value | Units | Status |
|---|---:|---|---|
| Flat bypass insertion loss (`1 kHz`) | `-20.538` | dB | `PASS` |
| Flat ripple (`20 Hz - 20 kHz`) | `0.0001` | dB | `PASS` |
| LF Boost only (`40 Hz` rel `1 kHz`) | `+12.591` | dB | `PASS` |
| LF Cut only (`40 Hz` rel `1 kHz`) | `-11.808` | dB | `PASS` |
| Simultaneous LF Boost+Cut (`30 Hz` rel `1 kHz`) | `+4.045` | dB | `INFO` |
| Simultaneous LF Boost+Cut dip frequency | `192.2` | Hz | `INFO` |
| Simultaneous LF Boost+Cut dip depth (rel `1 kHz`) | `-4.933` | dB | `PASS` |
| Bass bump above dip (`30 Hz - dip`) | `+8.978` | dB | `PASS` |
| HF Boost sharp peak (`5 kHz` bell) | `+15.005 @ 5021.6 Hz` | dB | `PASS` |
| HF Boost sharp `-3 dB` BW | `1939.6` | Hz | `PASS` |
| HF Boost broad `-3 dB` BW (`+10.428 dB`) | `3950.8` | Hz | `INFO` |
| HF Cut (`20 kHz` rel `1 kHz`) | `-7.220` | dB | `PASS` |

### Tube Makeup Stage (`12AX7` + `12AU7`, live `.op` + `.ac`)
Loaded read-only from `gearmodkit/kit/models/audio_std.lib` (`12AX7` lines 204, `12AU7` line 287). `12BH7A` and `6AQ5A` (used in `LA-2A`) are **absent** from `audio_std.lib` and are **not** fabricated here.

| Metric | Value | Units | Provenance | Status |
|---|---:|---|---|---|
| Supply `B+` | `250.0` | V | `MODEL_NOMINAL` | `INFO` |
| `V(p1)` (`12AX7` plate) | `176.417` | V | `MEASURED_NGSPICE` | `PASS` |
| `V(k1)` (`12AX7` cathode) | `1.104` | V | `MEASURED_NGSPICE` | `INFO` |
| `I(a1)` (`12AX7` plate current) | `0.7358` | mA | `MEASURED_NGSPICE` | `PASS` |
| `V(k2)` (`12AU7` cathode follower) | `12.698` | V | `MEASURED_NGSPICE` | `PASS` |
| `I(a2)` (`12AU7` current) | `1.2698` | mA | `MEASURED_NGSPICE` | `INFO` |
| Midband gain (`1 kHz`) | `+29.702` | dB | `MEASURED_NGSPICE` | `PASS` |

Restores the `-20.538 dB` passive EQ insertion loss with `+9.164 dB` headroom.

---

## 2. Teletronix `LA-2A` `T4B` Opto-Attenuator Transfer & Timing Bench

Per `gearmodkit/rd/ec6_la2a_eqp1a/LA2A_S0_S2.md`, `VTL5C3` is **not** substituted for `T4B`. This bench uses a dedicated EL+CdS dual-stage memory divider (`R_ser = 68k`, `R_dark = 10 MEG`, `R_on_eff = 2.0k`, `gamma = 1.6`, `tau_a = 4.5 ms`, `tau_r1 = 60 ms`, `tau_m_chg = 150 ms`, `tau_r2 = 1.2 s`, `w_fast = 0.72`, `w_slow = 0.28`). Sample-to-sample `T4B` spread parameters remain `MODEL_NOMINAL` / `BOUND`.

| Metric | Value | Units | Provenance | Status |
|---|---:|---|---|---|
| Dark GR (`s = 0.0`) | `-0.059` | dB | `MODEL_NOMINAL` | `PASS` |
| Illuminated GR (`s = 1.0`) | `-30.883` | dB | `MODEL_NOMINAL` | `PASS` |
| Transient peak GR | `-29.838` | dB | `BOUND` | `PASS` |
| Fast attack `t_90` | `10.64` | ms | `BOUND` | `PASS` |
| Release at `+80 ms` (`state_frac`) | `-18.461 dB (0.4155)` | dB (ratio) | `BOUND` | `PASS` |
| Release at `+400 ms` (`state_frac`) | `-8.368 dB (0.1608)` | dB (ratio) | `BOUND` | `PASS` |
| Release at `+1200 ms` (`state_frac`) | `-3.844 dB (0.0821)` | dB (ratio) | `BOUND` | `INFO` |

---

## 3. Mutation / Negative Kill Proofs (4 Verified)

1. `short_lf_boost_cap=True` -> LF boost collapses (`< 2 dB`) and Pultec trick bump collapses (`< 2 dB`).
2. `short_hf_inductor=True` -> `5 kHz` resonant HF bell collapses into a high shelf peaking at `>= 18 kHz`.
3. `b_plus_volts=0.0` -> `V(p1)` collapses to `~0 V` and makeup gain collapses (`< 0 dB`).
4. `invert_resistance=True` -> `T4B` illuminated GR collapses (`> -1 dB`).

---

## 4. `UNVERIFIED / GAPS`
- `12BH7A` and `6AQ5A` `.MODEL` cards are **missing** from `gearmodkit/kit/models/audio_std.lib`.
- `Pultec-EQP-1A-Equalizer-Manual-2.pdf` (108 MB) schematic component values remain pending S1 digitization (`EQP-1A` values here are `MODEL_NOMINAL`).
- `T4B` EL luminance-vs-voltage and CdS sample-to-sample spread curves are not yet present in `gearmodkit/kit/models/curves/` (`BOUND` / `MODEL_NOMINAL`).
