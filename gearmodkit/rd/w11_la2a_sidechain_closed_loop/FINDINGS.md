# W11-T1: LA-2A Closed-Loop Sidechain + T4B Attenuator Bench

- **Branch**: `rd/w11-la2a-sidechain-closed-loop`
- **Base SHA**: `bc246a1f755ed37a12619fd21933a7d1373f602f`
- **Date**: `2026-12-30`
- **Simulator**: `ngspice-39` (live batch execution, `-b`)
- **Provenance**: `MODEL_BEHAVIORAL_OPTO` (no VTL5C3 substitution)
- **Closes**: W10-T3 disclosed open-loop sidechain caveat

## 1. Model Summary (`la2a_closed_loop.lib`)

Subcircuit `LA2A_CLOSED_LOOP in out sc_det v_fast v_slow` models a closed-loop envelope-domain LA-2A electro-optical attenuator:
- Audio divider: `R_SER = 68 kOhm` feeding shunt T4B CdS photocell conductance `B_CELL` (`r_dark = 10 MEG`, `r_on = 2 kOhm`, `gamma = 1.6`).
- Feedback detector `B_SC`: soft-knee (`knee = 0.05 V`) rectified output excess driving a bounded `tanh(...)` EL-panel command `[0, 1)`, with `COMPRESS` (`sc_gain_comp = 2.8`) vs `LIMIT` (`sc_gain_lim = 14.0`) loop gains.
- Dual-stage EL/CdS optical memory states (`v_fast`, `v_slow`): smooth asymmetric RC networks (`tau_a = 16 ms`, `tau_r1 = 55 ms`, `tau_m_chg = 140 ms`, `tau_r2 = 1.20 s`, weights `w_fast = 0.68`, `w_slow = 0.32`).

## 2. Live `ngspice-39` Static Transfer Curve (`-30` to `+20 dBu`)

| Input (dBu) | Compress GR (dB) | Limit GR (dB) |
|---:|---:|---:|
| -30 | -0.1466 | -1.1303 |
| -20 | -0.1801 | -1.4381 |
| -10 | -0.6714 | -3.1475 |
| 0 | -7.3133 | -9.4600 |
| +5 | -11.4900 | -13.6809 |
| +10 | -15.6102 | -18.0778 |
| +15 | -19.5899 | -22.4826 |
| +20 | -23.3493 | -26.7187 |

- Effective ratio (`+5` to `+20 dBu`): Compress **`4.78:1`**, Limit **`7.64:1`**.
- Both curves are strictly monotonic, and Limit applies steeper ratio and deeper GR than Compress above threshold.

## 3. Step-Burst Transient (`-30 dBu -> +12 dBu`, 1.0 s burst)

| Metric | Compress | Limit |
|---|---:|---:|
| Idle GR (dB) | -0.1466 | -1.1303 |
| Peak GR (dB) | -17.2226 | -19.8466 |
| Attack `t90` (ms) | 12.28 | 11.54 |
| Release `t50` (ms) | 92.12 | 110.64 |
| Release `t90` (ms) | 1320.91 | 1709.61 |
| Ratio `t90_rel / t50_rel` | 14.34x | 15.45x |
| GR at +100 ms release (dB) | -8.3157 | -10.9272 |
| GR at +500 ms release (dB) | -4.1988 | -6.5542 |
| GR at +1500 ms release (dB) | -1.5513 | -3.3904 |

Closed-loop attack `t90` lands within the target ~10 ms window (`11.54–12.28 ms`), and the dual-stage release ratio is `14.34x–15.45x` (`>> 2.5x`).

## 4. Mutation Probes (3/3 Killed)

| Mutation | Key Deviation vs Nominal | Status |
|---|---|---|
| `open_feedback_loop` (`fb_gain = 0.0`) | GR flat at `-0.1358 dB` (`-30` to `+20 dBu`), ratio `1.000:1` | KILLED |
| `invert_cell_polarity` (`cell_pol = -1.0`) | GR inverted: `-30.8028 dB` at `-30 dBu` vs `-0.0589 dB` at `+20 dBu` | KILLED |
| `disable_slow_tail` (`w_fast = 1.0, w_slow = 0.0`) | `t90_rel` collapses `1320.91 ms -> 120.57 ms` (`10.96x` shorter); GR at +500 ms returns to `-0.1466 dB` | KILLED |

## 5. Disclosed Caveats

- `MODEL_BEHAVIORAL_OPTO`: The EL-panel luminance-vs-voltage curve, CdS photo-resistance power law, and dual-stage memory weights are behavioral models tuned to published UA LA-2A manual specs (~10 ms attack, 40–80 ms fast + 0.5–5 s slow release). Real T4B unit-to-unit spread and temperature drift remain **unmeasured**.
- Envelope-domain sidechain: audio path operates on RMS envelope voltage rather than full-band AC waveform rectification.
- Companion tube models `12BH7A` and `6AQ5A` remain absent from `gearmodkit/kit/models/audio_std.lib`; no T4B curves exist in `gearmodkit/kit/models/curves/`.
