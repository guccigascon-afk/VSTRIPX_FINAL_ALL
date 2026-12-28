# EC7 Findings — V-STRIP X & DK Runtime Adversarial Stress-Test Harness

- **Base commit:** `9820aa936291fca821285bd8b6b0b69bb0877bd2` (`feat/v1-kit-and-vstripx`)
- **Branch:** `rd/carbon-vstripx-stress`
- **Scope:** Read-only stress harness under `gearmodkit/rd/vstripx_stress/` (zero edits to `kit/` or existing files)
- **Toolchain:** `g++ (Debian 12.2.0-14+deb12u1) 12.2.0` (`-std=c++17 -Wall -Wextra -Werror`), Python `3.11.2` (stdlib `unittest` only, `0` `pytest`)

## 1. Full 8-Model Raw Matrix (Release `-O3`, ASan+UBSan+LSan, TSan 4-Threads)

Commands:
- `python3 -I gearmodkit/rd/vstripx_stress/run_stress.py --models ssl_gbus,discrete_preamp,triode_12ax7,ce_bjt --json-out <tmp>/vstripx_batch1.json` (`rc=0`)
- `python3 -I gearmodkit/rd/vstripx_stress/run_stress.py --models jfet_cs,opto_comp,xfmr_amp,vdl_jfetdi --json-out <tmp>/vstripx_batch2.json` (`rc=0`)

| Model | Cfg/Pot | S1a / S1b / S1c (dB) | S2 (nf / fails / spike dB) | S3 (rate / blk dB) | S4 (nf / rec dB) | S5 (alloc / free) | S6 flatness (1k 0.1FS → 15k 2.0FS µs/smp) | ASan+UBSan+LSan | TSan 4T | Overall |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| `ssl_gbus` | 3/2 | -300 / -300 / -300 | 0 / 0 / **+18.2** | -300 / -300 | 0 / -27.3 | 0 / 0 | 2.46x (2.23 → 5.50) | PASS | PASS | PASS |
| `discrete_preamp` | 1/0 | -300 / -300 / - | 0 / 0 / +0.0 | -300 / -300 | 0 / -41.8 | 0 / 0 | **22.85x** (1.77 → **40.41**) | PASS | PASS | PASS |
| `triode_12ax7` | 1/1 | -300 / -300 / -300 | 0 / 0 / +6.0 | -300 / -300 | 0 / -245.4 | 0 / 0 | 3.78x (0.23 → 0.86) | PASS | PASS | PASS |
| `ce_bjt` | 1/0 | -300 / -300 / - | 0 / 0 / +0.1 | -300 / -300 | 0 / -12.0 | 0 / 0 | 5.43x (0.19 → 1.04) | PASS | PASS | PASS |
| `jfet_cs` | 1/0 | -300 / -300 / - | 0 / 0 / -0.0 | -300 / -300 | 0 / **+5.8** | 0 / 0 | 4.31x (0.19 → 0.84) | PASS | PASS | PASS |
| `opto_comp` | 1/0 | -300 / -300 / - | 0 / 0 / -0.0 | -300 / -300 | 0 / -187.1 | 0 / 0 | 3.32x (0.15 → 0.49) | PASS | PASS | PASS |
| `xfmr_amp` | 1/0 | -300 / -300 / - | 0 / 0 / +0.4 | -300 / -300 | 0 / -188.2 | 0 / 0 | 4.12x (0.16 → 0.68) | PASS | PASS | PASS |
| `vdl_jfetdi` | 1/1 | -300 / -300 / -300 | 0 / 0 / +6.6 | -300 / -300 | 0 / -20.0 | 0 / 0 | 2.62x (0.42 → 1.09) | PASS | PASS | PASS |

Notes on candidate coverage:
- `ssl_gbus` is pre-emitted (`gearmodkit/evidence/exam_ssl_gbus/project/dsp/source/ssl_gbus_dk.h`, configs `R2`, `R4`, `R10`, pots `RV1`, `RV2`).
- `discrete_preamp`, `triode_12ax7`, `ce_bjt`, `jfet_cs`, `opto_comp`, `xfmr_amp`, and `vdl_jfetdi` were emitted into a temporary build directory via `python3 -I gearmodkit/kit/tools/gmk.py dk emit`.
- `ua1176` and `vdlmu524_2koren` are **not yet present** on `feat/v1-kit-and-vstripx` @ `9820aa93`. Adding either once merged is a 1-entry addition to `MODELS` in `run_stress.py`.
- `gearmodkit/fixtures/ts500_l36/TS500.net` failed `dk emit` with `FAIL node OUT is not on the modelled circuit`.
- `gearmodkit/evidence/b5_ba283_20261216/BA283AM_R1.net` has no `sync_map.tsv` in its evidence folder.

## 2. Gate 3 Mutation Proof & Stdlib `unittest`

- **Gate 3 Mutation Proof (`python3 -I gearmodkit/rd/vstripx_stress/mutation_proof.py`):** `rc=0`, **4/4 KILLED** on temporary copies of `stress_harness.cpp` + `gmk_dk_runtime.h` (`ssl_gbus`):
  - Clean baseline: `rc=0`
  - `M1_skip_s0_reset`: **KILLED** (`rc=1`, S1 failed: `a=-61.0, b=-120.4, c=-61.0 dB`)
  - `M2_rt_heap_alloc`: **KILLED** (`rc=1`, S5 alloc guard failed; `volatile std::uintptr_t` sink prevents C++17 heap elision)
  - `M3_nan_in_process`: **KILLED** (`rc=1`, S1/S2 failed: `a=inf, nf=9776`)
  - `M4_block_boundary_bug`: **KILLED** (`rc=1`, S3 block-size invariance failed)
- **Stdlib `unittest` (`python3 -I gearmodkit/rd/vstripx_stress/test_vstripx_stress.py -v`):** `Ran 5 tests in 140.089s`, `OK`, `rc=0`.

## 3. Code Audit Finding (Latent Stale-State Risk — Not Modified in `kit/`)

In `gearmodkit/kit/templates/gmk_dk_runtime.h:1643-1657` (`dk_rt/02_model_core.h:201-216`), `Model::resetStatesToDC()` resets `s`, `v`, `vprev`, `vpp`, `pinOk`, `errEx`, `errTan`, `dev`, `xPrev`, `luValid`, `keepWait`, `keepBack`, and `keepHits`, but does **not** explicitly reset `wiOk`, `jfOk`, `curOk`, `vJ`, `pin`, `pinPrev`, `vEx`, `vTan`, `dRef`, or `rRef`.

All 8 tested models still achieved `-300.0 dB` (bit-exact) on S1a/S1b/S1c because `luValid = false` triggers a fresh factor on the next solve. However, clearing `wiOk`, `jfOk`, and `curOk` explicitly in `resetStatesToDC()` closes the latent invariant gap if future Newton fast-paths check `wiOk` or `curOk` independently of `luValid`.

Proposed minimal unified diff (NOT applied — `kit/` is locked):

```diff
--- a/gearmodkit/kit/templates/dk_rt/02_model_core.h
+++ b/gearmodkit/kit/templates/dk_rt/02_model_core.h
@@ -211,6 +211,7 @@
         for (size_t i = 0; i < dev.size(); ++i)
             for (int j = 0; j < 17; ++j) dev[i].p[j] = devdc[i].p[j];
         for (int k = 0; k < kMaxCore; ++k) xPrev[k] = 0.0;
-        luValid = false; keepWait = 0; keepBack = 1; keepHits = 0;
+        luValid = false; wiOk = false; jfOk = false; curOk = false;
+        keepWait = 0; keepBack = 1; keepHits = 0;
         if (tblOn) tblInit();
     }
```

## 4. Top 3 Most Fragile Assumptions / Remaining Blind Spots

1. **Overload recovery & unmodeled reverse-junction breakdown (`S4`):** `jfet_cs` showed `+5.8 dB` residual deviation after 1 s of silence following `±5.0 FS` DC steps (and `ce_bjt` `-12.0 dB`, `vdl_jfetdi` `-20.0 dB`, `ssl_gbus` `-27.3 dB`). `dk emit` already warns on missing `VBBE`/`NBBE`/`IBBE` for `discrete_preamp` and `ce_bjt`; real DAW transients can leave coupling capacitors biased far longer than 1 s.
2. **CPU worst-case blow-up under high-frequency overdrive (`S6`):** `discrete_preamp` jumped `22.85x` from `1.77 µs/sample` (`1 kHz 0.1 FS`) to **`40.41 µs/sample`** (`15 kHz 2.0 FS`), exceeding the `20.83 µs` single-core budget at 48 kHz (`194.0%` core).
3. **Un-smoothed step automation transients (`S2`) & wrapper-layer state:** Raw stepped `setPotsRt()` every 1–16 samples produced **`+18.2 dB`** peak excursions on `ssl_gbus` (driven by slamming the `+20 dB` Makeup Gain pot `RV2` from `0.0` to `1.0`, with `0` NaN/Inf and `0` Newton fails). Additionally, this harness exercises `gmkdk::Model` directly rather than full JUCE/VST3 plugin wrappers (`Oversampling` / DC blocker / pot smoother state), and `ua1176` / `vdlmu524_2koren` remain to be added once merged onto `feat/v1-kit-and-vstripx`.
