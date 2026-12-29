# W11-T3: VDLMU524 6BC8/ECC189 Vari-Mu Push-Pull ngspice & 2-Koren Parity Bench

- **Branch**: `rd/w11-vdlmu524-varimu-ngspice`
- **Base SHA**: `bc246a1f755ed37a12619fd21933a7d1373f602f`
- **Simulator**: `ngspice-39` (batch `-b`)
- **Reference model**: `gearmodkit/rd/vdlmu524_2koren/varimu_2koren.py` (`VDLMU524_DEFAULT`: `mu1=46.0`, `ex1=1.10`, `kg1_1=140.0`, `kp1=130.0`, `kvb1=300.0`, `mu2=11.0`, `ex2=2.20`, `kg1_2=54000.0`, `kp2=25.0`, `kvb2=5.0`, `gg=6.177e-4`, `xi=1.314`, `cg=9.901`, `gmin=1e-12`, `delta_p=1e-2`)
- **Hardware refs**: `gearmodkit/refs/soundskulptor/FACTS.tsv` (`SS072`, `SS100`) and `gearmodkit/refs/soundskulptor/probe_mu524_t1_20261214.txt` (starved-plate `B+ = 45..48 V`, nominal `46.5 V`; XLR 2-3 DC input resistance `4.59 kΩ`; `SS100` idle `TP1 = TP2 = 30 VDC`; `SS072` GR calibration targets `TP6 = -2 V -> -3 dB`, `TP6 = -3.6 V -> -6 dB`).

## Files

- `vdlmu524_varimu.lib`: Standalone 2-Koren triode subcircuit (`VDLMU524_TRIODE`) using ngspice behavioral `B`-sources matching `varimu_2koren.py` (rational `C2` plate gate at `Vp = 0`, log-space cutoff branch for `a < -37`, smooth DAFx-11 positive grid conduction, optional `SCALE` mismatch knob), plus balanced push-pull stage (`VDLMU524_PP_STAGE`, `RP = 4.7 kΩ`, `RK = 220 Ω`, `RIN_LOAD = 10 kΩ`, ideal input/output baluns).
- `bench_vdlmu524_varimu.py`: Live `ngspice` + `varimu_2koren.py` cross-verification driver (DC parity, 1 kHz AC GR sweep, 1 kHz transient FFT, 3 mutation probes).
- `test_w11_vdlmu524_varimu.py`: Stdlib `unittest` suite (`0 pytest`), 6 tests.

## Measured Results (`ngspice-39`)

### (a) DC Operating Point & Plate-Current Parity (`Vp = 30.0 V`, `Vg = -0.5 .. -15.0 V`, `n = 30`)

- `max_ip_rel_err`: `3.213e-07` (gate `<= 1e-6`)
- `max_ip_abs_err`: `2.019e-10 A` (gate `<= 1e-9 A`)
- `max_ig_abs_err`: `4.546e-15 A` (gate `<= 1e-12 A`)

| `Vg` (V) | `Ip` ngspice (mA) | `Ip` Python 2-Koren (mA) | Rel. Error |
| ---: | ---: | ---: | ---: |
| -0.5 | 3.97965 | 3.97965 | `1.515e-08` |
| -1.0 | 1.01813 | 1.01813 | `1.983e-07` |
| -2.0 | 0.07733 | 0.07733 | `8.614e-09` |
| -5.0 | 0.00075 | 0.00075 | `5.886e-08` |
| -10.0 | 0.00000 | 0.00000 | `3.213e-07` |
| -15.0 | 0.00000 | 0.00000 | `7.167e-08` |

The residual `~3e-7` relative error is bounded by ngspice's default ASCII `print` precision.

### (b) Differential AC Gain Reduction Sweep (`B+ = 46.5 V`, `f = 1 kHz`, `Vctrl = -0.5 .. -12.0 V`)

- Quiescent OP at `Vctrl = -0.5 V`: `Vp1 = 39.203 V`, `Vp2 = 39.203 V`, `Vk = 0.683 V`
- Reference differential gain (`Vctrl = -0.5 V`): `10.3001 V/V` (`20.26 dB`)
- Minimum GR at `Vctrl = -12.0 V`: `-102.06 dB` (gate `<= -15.0 dB`)
- Monotonic across all 19 control-voltage steps: `True`
- Linearly interpolated `SS072` calibration bias points (referenced to `Vctrl = -0.5 V`):
  - `Vg_3dB` (`-3 dB` GR): `-0.9967 V`
  - `Vg_6dB` (`-6 dB` GR): `-1.3582 V`

### (c) Balanced Push-Pull Transient FFT (`1 kHz`, `Vctrl = -1.2 V`, `Vin_diff_peak = 0.4 V`, 1024-pt coherent FFT)

| Case | `H1` (V pk) | `H2 / H1` (dB) | `H3 / H1` (dB) | `H2` below `H3` (dB) |
| :--- | ---: | ---: | ---: | ---: |
| Matched (`SCALE1 = SCALE2 = 1.0`) | 2.42190 | -186.07 | -55.14 | **130.94** (gate `>= 40 dB`) |
| Mismatched (`SCALE2 = 1.15`) | 2.46051 | -57.21 | -55.16 | **2.05** (`H2` jumped `+128.86 dB`) |

### (d) Mutation Probes (3/3 killed)

- `mismatch_triode_pair` (`SCALE2 = 1.25`): `H2_below_H3 = -2.15 dB` (fails `>= 40 dB`).
- `invert_vg_sign`: `max_ip_rel_err = 9.119e+09` (fails `<= 1e-6`).
- `zero_b_plus` (`B+ = 0.0 V`): `gain_ref = 0.000e+00`, `gr_min = 0.00 dB` (fails gain/GR assertions).

## Caveats

1. **Matched pair vs real tube mismatch**: Nominal push-pull `H2` cancellation (`130.94 dB` below `H3`) assumes identical halves; real 6BC8/ECC189 dual triodes exhibit finite section mismatch, which injects substantial `H2` as demonstrated by the `SCALE2 = 1.15` case (`H2/H1 = -57.21 dB`).
2. **Ideal linear baluns**: `VDLMU524_PP_STAGE` uses ideal linear VCVS/behavioral baluns rather than the physical UTM2545 input/output transformers. It does not model core saturation, winding DCR (`194 Ω` primary), leakage inductance, or the unresolved T1 turns-ratio discrepancy noted in `probe_mu524_t1_20261214.txt` (`2:1` schematic vs `~2.41:1` unit ratio).
3. **Unfitted `SS072` TP6 mapping**: `Vg_3dB = -0.9967 V` and `Vg_6dB = -1.3582 V` reflect `VDLMU524_DEFAULT` directly at the grid-control node (vs `SS072` manual `TP6 = -2.0 V` / `-3.6 V` measured upstream of the bias divider/cathode self-bias). Re-fitting the 2-Koren parameters and full MU524 bias network to measured `SS072`/`SS100` hardware remains follow-up work.
4. **No sidechain/rectifier dynamics**: Control voltage `Vctrl` is held static during each AC/transient run; attack/release envelope dynamics are out of scope for this bench.
