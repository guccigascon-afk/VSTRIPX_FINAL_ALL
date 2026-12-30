# Wave 13 T1 — MP573DK `T2_SAT` & `VBBE` Supply-Sag Parity Bench

## Grounding & Provenance

All circuit parameters are grounded in repository records (`gearmodkit/evidence/table_engine_20261217/mp573_map.tsv`, `gearmodkit/kit/tests/test_inner_steps.py`, and `gearmodkit/kit/tools/dk_engine.py`):

| Parameter | Value | Repo Source |
|---|---|---|
| `VP` (supply rail) | `24.0 V` | `mp573_map.tsv` (`V+` vs TP2 ~ 24.0 V) |
| `I_DC` (Class-A bias) | `0.06383 A` | `mp573_map.tsv` (`I(Q6) = 63.83 mA`, `3.00 V` on `R47 = 47 ohm`) |
| `T2_LM` (total series primary) | `1.32 H` | `mp573_map.tsv` (`0.33 H` per half primary, 4 halves in series) |
| `T2_DCR_P` (series primary) | `16.0 ohm` | `mp573_map.tsv` (`8 + 8 ohm`, VTB1148/VTB1847) |
| `T2_DCR_S` (series secondary) | `42.0 ohm` | `mp573_map.tsv` (`21 + 21 ohm`, VTB1148/VTB1847) |
| `T2_SAT` (`LS` flux scale) | `0.0288539 Wb` | `mp573_map.tsv` (kit `CORE` `sinh` law fit @ `50 Hz +20 dBu`) |
| `N_RATIO` (`T2` turns ratio) | `1:1.7` | `test_inner_steps.py` (Carnhill output transformer) |
| `R_LOAD` | `24000 ohm` | `mp573_map.tsv` (differential line input load proxy) |
| `R_SUP` / `C_BULK` (rail sag) | `15 ohm` / `220 uF` | Bench series rail impedance on dynamic `vbbe` node |

**Naming note on `VBBE`**: In `gearmodkit/kit/tools/dk_engine.py` and `gearmodkit/kit/tests/test_bjt_be_breakdown.py`, `VBBE` is the VBIC-named BJT base-emitter reverse breakdown voltage (`6.0 V`, `NBBE = 1.5`, `IBBE = 1e-5 A` for `2N6488`; `8.0 V` for `BC550C`). In this standalone output-stage bench, node `vbbe` models the `24 V` Class-A supply rail feeding `T2` through `R_SUP` and `C_BULK`, coupling both quiescent bias and dynamic primary/core saturation current to rail sag.

## Core Saturation Model

Both `mp573_t2_sat_vbbe.lib` (`ngspice-39`) and `bench_w13_mp573_t2_sat.py` (trapezoidal discrete-time Newton-Raphson solver) implement the exact `dk_engine.py` `CORE` excess magnetising current law with DC bias flux `L0 = ASYM_SIGN * LM * I_DC`:

```
i_core(lam) = NL_EN * ((LS/LM) * (sinh((lam + L0)/LS) - sinh(L0/LS)) - cosh(L0/LS) * (lam/LM))
```

## Measured Results: Live `ngspice-39` vs Python Parity

| Freq (Hz) | Level (dBu) | SP THD (%) | Py THD (%) | Err (%) | SP H2 (dBc) | SP H3 (dBc) | SP Sag (mV) | SP Ripple Vpp (mV) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1000.0 | +4 | 0.0026 | 0.0026 | -0.0000 | -91.90 | -113.48 | 1.642 | 0.287 |
| 1000.0 | +10 | 0.0051 | 0.0051 | -0.0000 | -85.93 | -113.35 | 3.378 | 0.591 |
| 1000.0 | +16 | 0.0102 | 0.0102 | -0.0000 | -79.86 | -113.05 | 7.141 | 1.250 |
| 1000.0 | +20 | 0.0163 | 0.0163 | -0.0000 | -75.78 | -112.30 | 12.053 | 2.120 |
| 1000.0 | +24 | 0.0262 | 0.0262 | -0.0000 | -71.64 | -109.56 | 20.910 | 3.725 |
| 60.0 | +20 | 14.8211 | 14.8049 | -0.0162 | -18.76 | -24.83 | 2189.916 | 11736.904 |

Key observations:
- Across `+4` to `+24 dBu` at `1 kHz`, THD and `vbbe` rail sag/ripple increase strictly monotonically, and Python tracks live `ngspice-39` to `0.0000%` rounded error.
- At `60 Hz +20 dBu`, flux excursion is `~16.7x` higher than at `1 kHz`, driving strong asymmetric even-order saturation (`H2 = -18.76 dBc` vs `H3 = -24.83 dBc`) and heavy dynamic rail sag (`2189.916 mV` mean sag, `11736.904 mV` peak-to-peak ripple). Note that the unclipped bench model intentionally omits `2N6488` collector rail clamping so `T2_SAT` core nonlinearity is isolated cleanly.

## Mutation-Kill Matrix (3/3 Killed)

| Mutation | CLI Flag | `60 Hz +20 dBu` Effect | Test Result |
|---|---|---|---|
| Disable `T2_SAT` nonlinearity | `--nl-en 0` | THD drops `14.8211% -> 0.0207%` | KILLED |
| Zero `VBBE` sag impedance | `--r-sup 0` | Sag/ripple drop `2189.916 / 11736.904 -> 0.000 / 0.000 mV` | KILLED |
| Invert DC flux asymmetry | `--asym-sign -1` | H2 phase flips `~180 deg`; THD `14.8211% -> 11.5530%` | KILLED |

## Reproduction

```bash
python3 gearmodkit/rd/w13_mp573_t2_sat_vbbe_sweep/bench_w13_mp573_t2_sat.py
python3 gearmodkit/rd/w13_mp573_t2_sat_vbbe_sweep/bench_w13_mp573_t2_sat.py --json
python3 gearmodkit/rd/w13_mp573_t2_sat_vbbe_sweep/test_w13_mp573_t2_sat.py
```
