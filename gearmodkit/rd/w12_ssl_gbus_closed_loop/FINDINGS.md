# W12-T1: SSL G-Bus Stereo-Linked Feedforward VCA Bench

- **Branch**: `rd/w12-ssl-gbus-closed-loop`
- **Base SHA**: `451b3fe84d84125834614da41c7c6d03ed348ca9`
- **Date**: `2026-12-30`
- **Simulator**: `ngspice-39` (live batch execution, `-b`)
- **Provenance**: `MODEL_BEHAVIORAL_FEEDFORWARD` (anchored to Gyraf `ssl.pdf`, `gearmodkit/rd/w7_ssl_gbus_prep`, `gearmodkit/rd/w8_ssl_gbus_timing_sweep`, THAT DN127 `DBX202C` `EC_MV = -50e-3` V/dB)

## 1. Circuit Summary (`ssl_gbus_closed_loop.lib`)

Subcircuit `SSL_GBUS_CLOSED_LOOP in_l in_r out_l out_r v_sc_6p1 cv_env ec` models the SSL G-Bus feedforward VCA compressor with stereo-linked sidechain:
- **Stereo-linked detector sum (`B_FWR`)**: averages `|in_l|` and `|in_r|` into the sidechain detector.
- **Blackmer RMS log core (`B_BLACKMER_RMS`)**: matched to `w7` discrete `Q1-Q3` `2N3904` (`R_LOG = 10k`, `R_MIN = 10 MEG`, `V12P = 12 V`, `v_ct_idle = 0.4959 V`, `vt_eff = 0.0261318 V`).
- **2.048x buffer (`E_BUF` / `U4A`)**: scales `ct` to `v_sc_6p1` (`1 + 10.48k / 10k = 2.048x`, `~6.16 mV/dB`).
- **Threshold & ratio network (`SW1`)**: smooth soft-knee excess (`knee_db = 0.25 dB`, `thresh_dbu = 0.0 dBu`) scaled by `1 - 1/R` for `2:1` (`0.500`), `4:1` (`0.750`), and `10:1` (`0.900`).
- **Attack/Release RC network (`C_REL = 0.47 uF`)**: smooth diode-steered `tanh` charge/discharge network across `R_ATK` (`8.2k` / `82k`) and `R_REL` (`180k` / `560k`).
- **Dual `DBX202C` feedforward VCAs**: shared control-voltage bus `ec` (`-20.0 dB/V`, `+0.050 V/dB` GR).

## 2. Live `ngspice-39` Ratio Parity Sweep (`-20` to `+20 dBu`, `thresh = 0 dBu`)

| Ratio | Ideal Slope | Eff. Ratio (`+5` to `+20 dBu`) | GR `-20 dBu` (dB) | GR `0 dBu` (dB) | GR `+10 dBu` (dB) | GR `+20 dBu` (dB) |
|---|---:|---:|---:|---:|---:|---:|
| `2:1` | `0.5000` | `1.9915:1` | `-0.0004` | `-0.0625` | `-4.9552` | `-9.9404` |
| `4:1` | `0.7500` | `3.9492:1` | `-0.0006` | `-0.0938` | `-7.4329` | `-14.9105` |
| `10:1` | `0.9000` | `9.6283:1` | `-0.0007` | `-0.1125` | `-8.9194` | `-17.8926` |

- **Bypass check (`+15 dBu`, `10:1`, `bypass=1`)**: `GR_L = 0.0 dB`, `GR_R = 0.0 dB`, `ec = 0.0 V`.

## 3. Stereo-Link Symmetry (`4:1` ratio)

| Drive Case | `in_l` / `in_r` (dBu) | `GR_L` (dB) | `GR_R` (dB) | `|GR_L - GR_R|` (dB) | `ec` (V) |
|---|---|---:|---:|---:|---:|
| Symmetric `L+R` | `+10.0 / +10.0` | `-7.4329` | `-7.4329` | `0.0` | `0.37164` |
| Asymmetric `L`-only | `+10.0 / -60.0` | `-2.9529` | `-2.9529` | `0.0` | `0.14765` |

## 4. Transient Envelope Measurements (`-20 dBu -> +12 dBu` step burst, `4:1`)

| Preset | `R_ATK` / `R_REL` | Raw RC `atk / rel` (ms) | `atk_tau63` (ms) | `atk_t10_90` (ms) | `rel_tau63` (ms) | `rel_t90` (ms) | Peak GR (dB) |
|---|---|---:|---:|---:|---:|---:|---:|
| `fast_1ms_0.1s` | `8.2k / 180k` | `3.854 / 84.600` | `3.911` | `8.459` | `84.647` | `194.846` | `-8.9261` |
| `slow_10ms_0.6s` | `82k / 560k` | `38.540 / 263.200` | `38.519` | `84.305` | `263.247` | `606.087` | `-8.9163` |

`attack_tau63` and `release_tau63` track analytical `R * C_REL` within `1.5%` on both presets, consistent with `w8_ssl_gbus_timing_sweep` (`rel_0.6s = 263.50 ms` vs `263.200 ms`).

## 5. Mutation Probes (3/3 Killed)

| Mutation | Deviation vs Nominal | Status |
|---|---|---|
| `mut_ratio_slope` (`ratio_mult = 0.25` on `10:1`) | Eff. ratio drops `9.6283:1 -> 1.2887:1`; GR at `+20 dBu` collapses `-17.8926 -> -4.4732 dB` | KILLED |
| `mut_unlinked_stereo` (`link_en = 0.0`) | Symmetric `|GR_L - GR_R| = 7.4329 dB`, asymmetric `2.9529 dB` (`> 0.05 dB` cap) | KILLED |
| `mut_invert_vca_polarity` (`vca_pol = -1.0`) | Compression flips to expansion: `+7.4329 dB` at `+10 dBu`, `+14.9105 dB` at `+20 dBu` | KILLED |

## 6. Verification Commands

- `python3 gearmodkit/rd/w12_ssl_gbus_closed_loop/bench_ssl_gbus_closed_loop.py` -> `rc=0`
- `python3 gearmodkit/rd/w12_ssl_gbus_closed_loop/test_w12_ssl_gbus_closed_loop.py` -> `rc=0` (`8/8` passed)
- `python3 gearmodkit/kit/tests/test_selftest_contract.py` -> `rc=0` (`2/2` passed)
- `python3 gearmodkit/kit/tests/test_slim_portable.py` -> `rc=0` (`PASS`)
- `python3 gearmodkit/kit/tests/test_no_unclosed_files.py` -> `rc=0` (`15/15` passed)
- `python3 gearmodkit/kit/tools/gmk.py manifest --check --verify-copies` -> `rc=0` (`PASS`, 111 entries)

## 7. Disclosed Caveats

- `MODEL_BEHAVIORAL_FEEDFORWARD`: Envelope-domain sidechain and behavioral `B_BLACKMER_RMS` / `B_RC` models avoid full-band AC diode ripple and the resistive `R_ATK/R_REL` steady-state divider seen in `w8_ssl_gbus_timing_sweep` (`SSL_GBUS_R4.net`), keeping ratio parity exact across timing settings.
- `DBX202C` uses THAT DN127 `EC_MV = -50e-3` V/dB (`-20.0 dB/V`); `R_IN` and `I_MAX` remain unmeasured per `w7_ssl_gbus_prep`.
