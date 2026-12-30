# EC6 S0–S2 Evidence Dossier: Teletronix `LA-2A` Leveling Amplifier

- **Date:** 2026-12-29
- **Stage scope:** S0 (Evidence & Spec Lock) -> S2 (Golden Netlist & Component Readiness)
- **Status:** `READY_FOR_S1_DIGITIZATION` (no ephemeral temp paths, no fabricated values)

---

## 1. Primary Reference Anchors

| Artifact | URL / Repo Path | Verified Status | Notes |
|---|---|---|---|
| 1968 `LA-2A` schematic & DIY layout archive | http://www.recproaudio.com/diy_pro_audio/teletronix_la2a.htm | `HTTP 200` (HTML, 19,905 B) | Cayocosta legacy docs referencing original Teletronix 1968 `LA-2A` schematic, turret board layout, heater layout, parts list |
| UAD `LA-2A` reference level note | https://help.uaudio.com/hc/en-us/articles/4419496124180 | `HTTP 200` (already audited in `gearmodkit/evidence/table_engine_20261217/AUDIT_LEDGER.tsv:36`) | Internal reference level `-12 dBFS`; **does not** state `+4 dBu` (do not infer `0 dBFS = +16 dBu`) |
| Existing kit `12AX7` model | `gearmodkit/kit/models/audio_std.lib:203-204` | PRESENT | `.MODEL 12AX7 TRIODE (MU=112.8 EX=1.063 KG1=819.9 KP=602 KVB=9112 GG=6.177e-4 XI=1.314 CG=9.901)` with DAFx-11 Table 1 measured grid current (RSD-1) |
| Existing kit `VTL5C3` opto curves | `gearmodkit/kit/models/curves/VTL5C3_*.csv` | PRESENT (reference template only) | **Not** `T4B`! Only `VTL5C3` exists in `audio_std.lib:208`; `T4B` requires separate EL+CdS model |

---

## 2. Core Topology & Active Components

| Block | Component | Verified Info / Spec | Repo Gap |
|---|---|---|---|
| Input transformer | `UTC A-10` (or `HA-100X` on reissue/variants) | Primary taps: `50, 125/150, 200/250, 333, 500/600` ohm; secondary: `50k` ohm split (`20 Hz – 20 kHz`, max `+15 dBm`) | Needs turns ratio, DCR, leakage L, and core hysteresis curve digitized for `*_HYST` |
| Output transformer | `UTC A-24` | Primary: `15k` ohm; secondary taps: `500, 333, 200, 125, 50` ohm (`20 Hz – 40 kHz`, max `+15 dBm`, hipot `1000 V`) | Needs exact tap strapping & core B-H params for 600-ohm load |
| Optical attenuator | `T4B` opto-electric cell | Electroluminescent (EL) light panel driving cadmium sulfide (CdS) photocell(s) (one for GR audio path, one for meter path on dual-cell `T4B`) | **HIGH GAP:** Zero `T4B` curves in `gearmodkit/kit/models/curves/`; EL threshold + nonlinear CdS memory/dual-stage release must be modeled separately from `VTL5C3` |
| Audio preamp / driver tubes | `12AX7A` (V1, V3) & `12BH7A` (V2 cathode follower/output driver) | `12AX7` already modeled in `audio_std.lib:204` | **MISSING:** `12BH7A` has **no** `.MODEL` card in `gearmodkit/kit/models/audio_std.lib` |
| Sidechain tubes | `12AX7A` + `6AQ5A` | Sidechain amp driving the `T4B` EL panel; `R3` stereo adjust + Limit/Compress switch | **MISSING:** `6AQ5A` has **no** `.MODEL` card in `gearmodkit/kit/models/audio_std.lib` |

---

## 3. S1 -> S2 Readiness Checklist & Risks

1. **Do NOT substitute `VTL5C3` for `T4B`:** `VTL5C3` is LED-driven (`I_LED`, fast ~2.5 ms attack / ~5.4 ms release), whereas `T4B` uses a high-voltage AC **EL panel + CdS photocell** with program-dependent dual-time-constant release memory.
2. **Acquire missing tube models:** Add sourced `.MODEL` cards (with `gmk:` provenance tags) for `12BH7A` and `6AQ5A` before S2 ngspice DC/AC bring-up.
3. **Verify exact 1968 schematic BOM:** Extract R/C values (including `R37` HF emphasis trim and `C4`/`C12` coupling caps) directly from the 1968 schematic before locking the golden netlist.
4. **S5 headless validation target:** Once built, verify via `bpts` WAV regression + `DawDreamer` block-size invariance (1..4096) + `Tracktion/rtcheck` RT-safety in Linux CI (never `pedalboard`).
