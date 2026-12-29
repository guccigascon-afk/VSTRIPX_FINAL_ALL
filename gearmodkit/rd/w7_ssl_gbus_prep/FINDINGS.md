# W7-T3 Findings: Wave 4 SSL G-Bus Primary Sources & ngspice DC/RMS Prep

- **Branch:** `rd/w7-ssl-gbus-prep`
- **Base SHA:** `cf0de71eb14891fe7c944a03866d36ad790b7fd7`
- **Date:** 2026-12-29
- **Simulator:** `ngspice-39` (batch mode via stdlib `tempfile.TemporaryDirectory()`)
- **Scope:** `gearmodkit/rd/w7_ssl_gbus_prep/*` only (no `.pdf` or binary artifacts committed)

## 1. Primary Source Manifest (`SOURCES.tsv`, 10 entries)

All 7 external primary sources returned live `HTTP 200` on 2026-12-29; `gyraf_ssl_sch` SHA-256 matches `gearmodkit/evidence/exam_ssl_gbus/project/sources/manifest.tsv:4` bit-for-bit.

| ID | HTTP | Bytes | SHA-256 | Repo Anchor |
|---|---|---:|---|---|
| `gyraf_ssl_sch` | `200` | `519880` | `a295aeb63c7a98c339ece731ee2d031f6b3c5b0ef5c4a8844788471fa51984d4` | `gearmodkit/evidence/exam_ssl_gbus/project/sources/manifest.tsv:4` |
| `gyraf_ssl_page` | `200` | `23979` | `-` | `gearmodkit/evidence/exam_ssl_gbus/project/sources/search_log.tsv:2` |
| `ds_that_dn127` | `200` | `89831` | `745c659f6bfa05283596ac288c155c9a1b7fe9a0ce8bb79c43dd7dfecdc8de41` | `gearmodkit/kit/models/audio_std.lib:213-214` |
| `ds_ti_tl074` | `200` | `6081377` | `-` | `gearmodkit/kit/models/audio_std.lib:227` |
| `ds_onsemi_2n3904` | `200` | `-` | `-` | `gearmodkit/kit/models/audio_std.lib:32-34` |
| `ds_vishay_1n4148` | `200` | `93384` | `-` | `gearmodkit/kit/models/audio_std.lib:15-20` |
| `patent_us3681618a` | `200` | `-` | `-` | `gearmodkit/evidence/exam_ssl_gbus/project/sources/search_log.tsv:5` |
| `repo_audio_std_lib` | `LOCAL` | `-` | `-` | `gearmodkit/kit/models/audio_std.lib:213-244` |
| `repo_core_opamp4` | `LOCAL` | `-` | `-` | `gearmodkit/kit/tools/gmk/core.py:139` |
| `repo_ssl_gbus_r4` | `LOCAL` | `-` | `-` | `gearmodkit/evidence/exam_ssl_gbus/project/netlist/SSL_GBUS_R4.net:61-78` |

## 2. Verified Key Model Anchors

- **`DBX202C` VCA:** `gearmodkit/kit/models/audio_std.lib:213-214` defines `.MODEL DBX202C VCA (EC_MV=-50e-3 R_IN=1.0 I_MAX=2e-3)`, tagged `UNVERIFIED src=ds_that_dn127` because `R_IN` and `I_MAX` are generic placeholders while `EC_MV = -50e-3` V/dB (`-20 dB/V`) is sourced from THAT DN127 p.3.
- **`TL074` (`OPAMP4` DIP-14):** `gearmodkit/kit/tools/gmk/core.py:139` registers `OPAMP4 = {'TL074'}` (verified by `gearmodkit/kit/tests/test_m3a_models_fit.py:66`). `gearmodkit/kit/models/audio_std.lib:227` defines `.MODEL TL074 OPAMP (A0=2e5 GBW=3e6 VHR=1.5 SR=20e6)`.
- **Blackmer 3-BJT RMS Core (`B_BLACKMER_RMS`):** `gearmodkit/evidence/exam_ssl_gbus/project/netlist/SSL_GBUS_R4.net:61-78` implements discrete `Q1-Q3` `2N3904` (`R_LOG=10k`, `R_MIN=10MEG` to `V12P`, `R_L1=10k`, `R_L2=20k`) followed by `U4A` `2.048x` non-inverting buffer (`R_BUF1=10k`, `R_BUF2=10.48k`).

## 3. Live `ngspice-39` DC/RMS Verification (`verify_ssl_gbus_ngspice.py`)

### 3.1 Discrete 3-BJT Blackmer RMS Core (`R_MIN=10MEG`) + `2.048x` Buffer

| `VFWR` (V) | `V(CT)` (V) | `V(V_SC_6P1)` (V) | `U4A` Gain |
|---:|---:|---:|---:|
| `0.0000` | `0.4959` | `1.0155` | `2.0480x` |
| `0.0488` | `0.5383` | `1.1024` | `2.0480x` |
| `0.1944` | `0.5703` | `1.1679` | `2.0480x` |
| `0.7746` | `0.6052` | `1.2395` | `2.0480x` |
| `3.0820` | `0.6411` | `1.3129` | `2.0480x` |
| `6.1520` | `0.6591` | `1.3498` | `2.0480x` |

The idle point `V(V_SC_6P1) = 1.0155 V` matches the `SSL_GBUS_R4.net:79` reference note (`1.016 V with no signal (R_MIN)`) within `0.5 mV`. Across the `+18 dB` span `0.7746 V -> 6.1520 V`, `V(V_SC_6P1)` increases by `+110.3 mV` (`~6.13 mV/dB`).

### 3.2 `DBX202C` Gain-Control Law (`EC_MV = -50e-3` V/dB -> `-20.00 dB/V`)

| `Ec` (V) | `V(OUT)` (V) | Gain (dB) |
|---:|---:|---:|
| `-0.50` | `3.162278` | `+10.0000` |
| `+0.00` | `1.000000` | `+0.0000` |
| `+0.25` | `0.562341` | `-5.0000` |
| `+0.50` | `0.316228` | `-10.0000` |
| `+0.75` | `0.177828` | `-15.0000` |
| `+1.00` | `0.100000` | `-20.0000` |

## 4. `scope.tsv` Timing & Ratio Coverage Summary

- **Attack (`SW3`, `C_REL=0.47u`):** 6 positions (`0.1/0.3/1/3/10/30 ms`, `820R..270k`), strictly monotonic in `R` and `RC`. Positions `0.1–3 ms` are `MEASURED_R4` (`gearmodkit/evidence/exam_ssl_gbus/project/evidence/timing_r4.txt:5-8`, noting `1 ms` burst resolution floor at `0.1–1 ms`); positions `10 ms` (`82k`) and `30 ms` (`270k`) are explicitly marked `DERIVED_NOT_MEASURED`.
- **Release (`SW4`, `C_REL=0.47u`):** 4 fixed positions (`0.1/0.3/0.6/1.2 s`, `180k..1.2MEG`) plus `Auto` dual-RC (`91k||0.47u + 750k||6.8u`, `91.50 ms` measured). `0.1/0.3/1.2 s` are `MEASURED_R4` (`gearmodkit/evidence/exam_ssl_gbus/project/evidence/timing_r4.txt:7,9-10`); `0.6 s` (`560k`) is explicitly marked `DERIVED_NOT_MEASURED`.
- **Ratio (`SW1` feedback loop):** `2:1` (`89.1k`, `Av=8.91`), `4:1` (`269.7k`, `Av=27.0`), `10:1` (`820k`, `Av=82.0`) grounded in `gearmodkit/evidence/exam_ssl_gbus/project/targets.tsv:7-12`.

## 5. Wave 4 Readiness Checklist

- [x] Primary-source URLs live-checked (`HTTP 200`, 7/7) with SHA-256 recorded for `gyraf_ssl_sch` and `ds_that_dn127`; zero `.pdf` binaries committed.
- [x] `DBX202C` `EC_MV = -50e-3` V/dB (`-20.00 dB/V`) verified live in `ngspice-39`.
- [x] Discrete 3-BJT Blackmer RMS core (`R_MIN=10MEG`) + `2.048x` buffer DC OP and monotonic transfer verified live in `ngspice-39`.
- [x] `scope.tsv` schema and physical monotonicity verified with unmeasured switch positions explicitly flagged `DERIVED_NOT_MEASURED`.
- [ ] **Open Wave 4 follow-up:** Measure `R104=82k` (10 ms attack), `R105=270k` (30 ms attack), and `R112=560k` (0.6 s release) in full `SSL_GBUS_R4.net` transient burst runs to replace `DERIVED_NOT_MEASURED` rows.
- [ ] **Open Wave 4 follow-up:** Replace generic `DBX202C` `R_IN=1.0, I_MAX=2e-3` placeholders once sourced from primary datasheet curves.
