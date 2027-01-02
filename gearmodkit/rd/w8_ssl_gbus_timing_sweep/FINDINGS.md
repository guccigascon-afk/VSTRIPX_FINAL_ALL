# W8-T1 Findings: SSL G-Bus Timing Sweep (`R104`, `R105`, `R112`)

- **Branch:** `rd/w8-ssl-gbus-timing-sweep`
- **Base SHA:** `7d5eff601c5f8013d6235c1f8ba6bd0a4320717a`
- **Date:** 2026-12-29
- **Simulator:** `ngspice-39` (batch transient burst via `gearmodkit/kit/tools/gmk.py spice gr` on a temporary copy of `SSL_GBUS_R4.net`)
- **Scope:** `gearmodkit/rd/w8_ssl_gbus_timing_sweep/*` only (read-only against `gearmodkit/rd/w7_ssl_gbus_prep/*` and `gearmodkit/evidence/exam_ssl_gbus/*`)

## 1. Objective & Circuit Setup

Closes the 3 `DERIVED_NOT_MEASURED` rows in `gearmodkit/rd/w7_ssl_gbus_prep/scope.tsv` using full closed-loop transient burst runs on a `tempfile.TemporaryDirectory()` copy of `gearmodkit/evidence/exam_ssl_gbus/project/netlist/SSL_GBUS_R4.net` (SHA-256 prefix `5c077e03`):

- **Models:** `gearmodkit/kit/models/audio_std.lib` (`65f8ec32`)
- **Rails / Fixtures:** `gearmodkit/evidence/exam_ssl_gbus/project/sync_map.tsv` (`+15/-15 V` audio, `+12/-12 V` sidechain)
- **Settings:** `RV1=0.164,RV2=0,SW_R2A=LO,SW_R2B=LO,SW_R4A=HI,SW_R4B=HI` (4:1 ratio)
- **Input / Probe Nodes:** `IN` -> `OUT` (1 kHz sine burst: `-40 dBu` pre for `0.05 s` -> `+10 dBu` attack window -> `-40 dBu` release window, `ppc=256` for `timing_w8.tsv`, `ppc=64` in CI unittest)
- **Timing Network (`SSL_GBUS_R4.net:101-104`):** `D3` (`1N4148`, `A=CV_NEG`, `K=CV_RAW`) -> `R_ATK` (`CV_NEG`..`CV_ENV`) -> `C_REL=0.47u || R_REL` (`CV_ENV`..`0V`), buffered by `U5B` (`TL072B`) into `U7A`/`U7B` CV summers (`EC`, `EC_SC`).
- **Metric:** `gmk.py spice gr` 63.2% envelope settling time (`tau63_atk`, `tau63_rel`) at `1 ms` period resolution and steady-state gain reduction (`gr_ss`).

## 2. Raw Measured Results (`timing_w8.tsv`)

| Setting | Role | `R_ATK` | `R_REL` | Raw `R_ATK*C` (ms) | Raw `R_REL*C` (ms) | Window `atk/rel` (s) | `gr_ss` (dB) | `tau63_atk` (ms) | `tau63_rel` (ms) | Prior `scope.tsv` | Status |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `atk_1ms` | `anchor_atk_rel` | `8200` (`R_ATK`) | `180000` (`R_REL`) | `3.854` | `84.600` | `0.20 / 0.40` | `-16.555` | `1.50` | `82.50` | `1.50 ms / 82.50 ms` | `MEASURED_NGSPICE` |
| `atk_3ms` | `anchor_atk` | `27000` (`R103`) | `180000` (`R_REL`) | `12.690` | `84.600` | `0.40 / 0.40` | `-15.871` | `4.50` | `79.50` | `4.50 ms / 79.50 ms` | `MEASURED_NGSPICE` |
| `atk_10ms` | `target_close_gap` | `82000` (`R104`) | `180000` (`R_REL`) | `38.540` | `84.600` | `0.40 / 0.40` | `-14.554` | `9.50` | `79.50` | `-` (`DERIVED_NOT_MEASURED`) | `MEASURED_NGSPICE` |
| `atk_30ms` | `target_close_gap` | `270000` (`R105`) | `180000` (`R_REL`) | `126.900` | `84.600` | `0.60 / 0.40` | `-11.803` | `24.50` | `76.50` | `-` (`DERIVED_NOT_MEASURED`) | `MEASURED_NGSPICE` |
| `rel_0.6s` | `target_close_gap` | `8200` (`R_ATK`) | `560000` (`R112`) | `3.854` | `263.200` | `0.20 / 1.50` | `-17.295` | `1.50` | `263.50` | `-` (`DERIVED_NOT_MEASURED`) | `MEASURED_NGSPICE` |

## 3. Physical Observations & Parity

1. **Anchor parity:** `atk_1ms` (`-16.555 dB`, `1.50 ms`, `82.50 ms`) and `atk_3ms` (`-15.871 dB`, `4.50 ms`, `79.50 ms`) match `gearmodkit/evidence/exam_ssl_gbus/project/evidence/timing_r4.txt:7-8` bit-for-bit.
2. **Release RC match:** `rel_0.6s` (`R112=560k`) measures `tau63_rel = 263.50 ms` vs `R112 * C_REL = 263.200 ms` (`+0.11%`), consistent with `rel_0.3s` (`-1.10%`) and `rel_1.2s` (`+0.09%`) in `scope.tsv`.
3. **Attack divider & feedback speedup:** Because `R_ATK` is in series with `CV_ENV` while `R_REL=180k` shunts `C_REL` to ground, increasing `R_ATK` creates a resistive divider `R_REL / (R_ATK + R_REL)` in the sidechain loop (`0.956` at `8.2k`, `0.870` at `27k`, `0.687` at `82k`, `0.400` at `270k`). This shifts `gr_ss` from `-16.555 dB` to `-11.803 dB` and combines with feedback VCA speedup so `tau63_atk` tracks `9.50 ms` (for `R104=82k`, raw RC `38.540 ms`, Thevenin `(R_ATK||R_REL)*C = 26.476 ms`) and `24.50 ms` (for `R105=270k`, raw RC `126.900 ms`, Thevenin `50.760 ms`).
4. **Resolution convergence (`ppc=64` vs `ppc=256`):** In live verification, `ppc=64` yields identical `tau63_atk` and `tau63_rel` on every row and agrees on `gr_ss` within `0.006 dB`.

## 4. Verification Summary

- `python3 -I gearmodkit/rd/w8_ssl_gbus_timing_sweep/run_ssl_timing_sweep.py --verify` -> `rc=0`
- `python3 -I gearmodkit/rd/w8_ssl_gbus_timing_sweep/test_w8_ssl_timing_sweep.py dummy_gmk_path` -> `rc=0` (`7/7` tests passed, including live `ngspice-39` transient checks and Gate 3 negative mutations: wrong `R104=8.2k`, wrong `R112=180k`, `NaN` value, wrong `status`, non-monotonic `tau63_atk_ms`)
- `python3 -I gearmodkit/kit/tests/test_selftest_contract.py` -> `rc=0`
- `python3 -I gearmodkit/kit/tests/test_slim_portable.py` -> `rc=0`
- `python3 -I gearmodkit/kit/tools/gmk.py manifest --check --verify-copies` -> `rc=0`
