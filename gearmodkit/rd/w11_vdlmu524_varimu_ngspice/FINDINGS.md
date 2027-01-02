# W11-T3: VDLMU524 ECC189 Vari-Mu Push-Pull ngspice & 2-Koren Parity Bench

> **Superseding Provenance Note (2026-12-31, K9 Slice B)**: The legacy synthetic 2-Koren fixture originally used in this R&D bench (`mu1=46.0`, `ex1=1.10`, `kg1_1=140.0`, `kp1=130.0`, `kvb1=300.0`, `mu2=11.0`, `ex2=2.20`, `kg1_2=54000.0`, `kp2=25.0`, `kvb2=5.0`) has been **superseded** by the promoted real `ECC189` card in `gearmodkit/kit/models/vdlmu524_varimu.lib` (fit on Philips PCC189 datasheet graphs, `B+ = 45..48 V`, nominal `46.5 V`; `audio_promoted_rd.lib`). `vdlmu524_varimu.lib`, `bench_vdlmu524_varimu.py`, and `test_w11_vdlmu524_varimu.py` are now synced to the promoted `ECC189` parameters; the DAFx-11 grid current terms (`GG=6.177e-4`, `XI=1.314`, `CG=9.901`) and subcircuit topology are unchanged.

- **Branch**: `feat/v1-kit-and-vstripx` (orig. `rd/w11-vdlmu524-varimu-ngspice`)
- **Base SHA**: `3cbf540971b0441343c59678269466ea6f207e7f` (orig. `bc246a1f755ed37a12619fd21933a7d1373f602f`)
- **Simulator**: `ngspice-39` (batch `-b`)
- **Reference model**: `gearmodkit/kit/models/vdlmu524_varimu.lib` (equations from `gearmodkit/rd/vdlmu524_2koren/varimu_2koren.py`; real `ECC189` params: `mu1=79.756`, `ex1=1.0`, `kg1_1=71.07`, `kp1=124.79`, `kvb1=241.775`, `mu2=12.0107`, `ex2=1.40896`, `kg1_2=7737.81`, `kp2=48.546`, `kvb2=991.943`, `gg=6.177e-4`, `xi=1.314`, `cg=9.901`, `gmin=1e-12`, `delta_p=1e-2`)
- **Hardware refs**: `gearmodkit/refs/soundskulptor/FACTS.tsv` (`SS072`, `SS100`) and `gearmodkit/refs/soundskulptor/probe_mu524_t1_20261214.txt` (starved-plate `B+ = 45..48 V`, nominal `46.5 V`; XLR 2-3 DC input resistance `4.59 kΩ`; `SS100` idle `TP1 = TP2 = 30 VDC`; `SS072` GR calibration targets `TP6 = -2 V -> -3 dB`, `TP6 = -3.6 V -> -6 dB`).

## Files

- `vdlmu524_varimu.lib`: Standalone 2-Koren triode subcircuit (`VDLMU524_TRIODE`) synced identically to `gearmodkit/kit/models/vdlmu524_varimu.lib` (real `ECC189` params, rational `C2` plate gate at `Vp = 0`, log-space cutoff branch for `a < -37`, smooth DAFx-11 positive grid conduction, optional `SCALE` mismatch knob), plus balanced push-pull stage (`VDLMU524_PP_STAGE`, `RP = 4.7 kΩ`, `RK = 220 Ω`, `RIN_LOAD = 10 kΩ`, ideal input/output baluns).
- `bench_vdlmu524_varimu.py`: Live `ngspice` + `varimu_2koren.py` cross-verification driver using real `ECC189` params (DC parity, 1 kHz AC GR sweep, 1 kHz transient FFT, 3 mutation probes).
- `test_w11_vdlmu524_varimu.py`: Stdlib `unittest` suite (`0 pytest`, `0` bare `open()`), 7 tests.

## Measured Results (`ngspice-39`, promoted real `ECC189`)

### (a) DC Operating Point & Plate-Current Parity (`Vp = 30.0 V`, `Vg = -0.5 .. -15.0 V`, `n = 30`)

- `max_ip_rel_err`: `2.931e-07` (gate `<= 1e-6`)
- `max_ip_abs_err`: `8.397e-11 A` (gate `<= 1e-9 A`)
- `max_ig_abs_err`: `4.546e-15 A` (gate `<= 1e-12 A`)

| `Vg` (V) | `Ip` ngspice (mA) | `Ip` Python 2-Koren (mA) | Rel. Error |
| ---: | ---: | ---: | ---: |
| -0.5 | 4.57352 | 4.57352 | `1.836e-08` |
| -1.0 | 1.37123 | 1.37123 | `4.195e-08` |
| -2.0 | 0.35893 | 0.35893 | `1.139e-07` |
| -5.0 | 0.01306 | 0.01306 | `2.015e-07` |
| -10.0 | 0.00001 | 0.00001 | `2.607e-08` |
| -15.0 | 0.00000 | 0.00000 | `6.074e-09` |

The residual `~3e-7` relative error is bounded by ngspice's default ASCII `print` precision.

### (b) Differential AC Gain Reduction Sweep (`B+ = 46.5 V`, `f = 1 kHz`, `Vctrl = -0.5 .. -12.0 V`)

- Quiescent OP at `Vctrl = -0.5 V`: `Vp1 = 38.582 V`, `Vp2 = 38.582 V`, `Vk = 0.741 V`
- Reference differential gain (`Vctrl = -0.5 V`): `8.4566 V/V` (`18.54 dB`)
- Minimum GR at `Vctrl = -12.0 V`: `-93.16 dB` (gate `<= -15.0 dB`)
- Monotonic across all 19 control-voltage steps: `True`
- Linearly interpolated `SS072` calibration bias points (referenced to `Vctrl = -0.5 V`):
  - `Vg_3dB` (`-3 dB` GR): `-0.9163 V`
  - `Vg_6dB` (`-6 dB` GR): `-1.2851 V`

### (c) Balanced Push-Pull Transient FFT (`1 kHz`, `Vctrl = -1.2 V`, `Vin_diff_peak = 0.4 V`, 1024-pt coherent FFT)

| Case | `H1` (V pk) | `H2 / H1` (dB) | `H3 / H1` (dB) | `H2` below `H3` (dB) |
| :--- | ---: | ---: | ---: | ---: |
| Matched (`SCALE1 = SCALE2 = 1.0`) | 1.84518 | -186.07 | -63.81 | **122.26** (gate `>= 40 dB`) |
| Mismatched (`SCALE2 = 1.15`) | 1.85974 | -60.70 | -63.35 | **-2.64** (`H2` jumped `+125.37 dB`) |

### (d) Mutation Probes (3/3 killed)

- `mismatch_triode_pair` (`SCALE2 = 1.25`): `H2_below_H3 = -6.51 dB` (fails `>= 40 dB`).
- `invert_vg_sign`: `max_ip_rel_err = 1.225e+10` (fails `<= 1e-6`).
- `zero_b_plus` (`B+ = 0.0 V`): `gain_ref = 0.000e+00`, `gr_min = 0.00 dB` (fails gain/GR assertions).

## Caveats

1. **Matched pair vs real tube mismatch**: Nominal push-pull `H2` cancellation (`122.26 dB` below `H3`) assumes identical halves; real ECC189 dual triodes exhibit finite section mismatch, which injects substantial `H2` as demonstrated by the `SCALE2 = 1.15` case (`H2/H1 = -60.70 dB`).
2. **Ideal linear baluns**: `VDLMU524_PP_STAGE` uses ideal linear VCVS/behavioral baluns rather than the physical UTM2545 input/output transformers. It does not model core saturation, winding DCR (`194 Ω` primary), leakage inductance, or the unresolved T1 turns-ratio discrepancy noted in `probe_mu524_t1_20261214.txt` (`2:1` schematic vs `~2.41:1` unit ratio).
3. **Unfitted `SS072` TP6 mapping**: `Vg_3dB = -0.9163 V` and `Vg_6dB = -1.2851 V` reflect the promoted `ECC189` card directly at the grid-control node (vs `SS072` manual `TP6 = -2.0 V` / `-3.6 V` measured upstream of the bias divider/cathode self-bias). Modeling the full MU524 bias network against measured `SS072`/`SS100` hardware remains follow-up work.
4. **No sidechain/rectifier dynamics**: Control voltage `Vctrl` is held static during each AC/transient run; attack/release envelope dynamics are out of scope for this bench.
