# EC6 S0–S2 Evidence Dossier: Pultec `EQP-1A` / `EQP-1A3` Program Equalizer

- **Date:** 2026-12-29
- **Stage scope:** S0 (Evidence & Spec Lock) -> S2 (Golden Netlist & Component Readiness)
- **Status:** `READY_FOR_S1_DIGITIZATION` (no ephemeral temp paths, no fabricated values)

---

## 1. Primary Reference Anchors

| Artifact | URL / Repo Path | Verified Status | Notes |
|---|---|---|---|
| Pultec `EQP-1A` Equalizer Manual & Schematic PDF | https://funkwerkes.com/web/wp-content/techdocs/MixedProAudio/Pultec-EQP-1A-Equalizer-Manual-2.pdf | `HTTP 200` (PDF, `108,122,903` B, HEAD-checked) | Contains `TRIAD HS-56` strapping table (`600 ohm: 1-6, 3-4 C.T.; 250 ohm: 2-5`) and passive EQ circuit (`3 kHz / 4 kHz / 5 kHz` etc.) |
| `EQP-1A3` DIY build notes | https://medias.audiofanzine.com/files/pultec-eqp-1a3-diy-473852.pdf | Indexed via search (PDF) | Documents solid-state `EQP-1A3` variant using `Triad HS-56V` for input and output transformers |
| Existing kit `12AX7` model | `gearmodkit/kit/models/audio_std.lib:203-204` | PRESENT | `.MODEL 12AX7 TRIODE (MU=112.8 EX=1.063 KG1=819.9 KP=602 KVB=9112 GG=6.177e-4 XI=1.314 CG=9.901)` (DAFx-11 RSD-1 grid current) |
| Existing kit `12AU7` model | `gearmodkit/kit/models/audio_std.lib:286-287` | PRESENT | `.MODEL 12AU7 TRIODE (MU=17 EX=1.5 KG1=3147.24 KP=92.0856 KVB=300 GG=3.589e-4 XI=1.361 CG=10)` (uTracer manual p.52 ECC82 grid current, max 9.4%, median 3.7%; `CG=10` borrowed from `12AX7`) |

---

## 2. Core Topology & Active Components

| Block | Component | Verified Info / Spec | Repo Gap |
|---|---|---|---|
| Input / Interstage transformer | `Triad HS-56` (also `UTC` equivalents across revisions) | Strapping snippet confirmed from manual PDF: `600 ohm` (`1-6`, `3-4 C.T.`), `250 ohm` (`2-5`) | Needs full winding DCR, inductance, leakage L, and turns ratio extracted from manual PDF |
| Output transformer | `Triad HS-29` (tube `EQP-1A` / `HS-56V` in SS `EQP-1A3`) | Historical Pultec output iron | **UNVERIFIED:** Exact `HS-29` impedance taps, turns ratio, and core data not yet pulled from primary Triad catalog / Pultec manual |
| Passive EQ network | Multi-tap inductor + film/mica caps + boost/attenuation pots | Interactive passive LCR shelving (LF simultaneous boost + cut) and bell (HF boost w/ bandwidth + HF attenuation) | Exact inductor tap values (mH/H) and series DCR must be extracted from the 108 MB manual PDF (do not guess) |
| Tube makeup amplifier (`EQP-1A`) | `12AX7` + `12AU7` (push-pull / line driver stage) | Both `12AX7` and `12AU7` `.MODEL` cards **already exist** in `audio_std.lib` | Verify B+ rail voltage, `6X4` rectifier sag (if modeled), and feedback loop R/C values from manual PDF |

---

## 3. S1 -> S2 Readiness Checklist & Risks

1. **Both makeup-amp triodes exist in kit:** Unlike `LA-2A` (missing `12BH7A` and `6AQ5A`), `EQP-1A` already has `12AX7` and `12AU7` cards with measured grid-current parameters in `audio_std.lib`.
2. **Passive-filter interaction:** The signature "low-end trick" (simultaneous LF boost and LF attenuation) emerges naturally from the nodal passive network — model it directly as a coupled LCR network (or exact DK nodal matrix), **never** as two independent biquads.
3. **S1 extraction target:** Pull exact schematic page from `Pultec-EQP-1A-Equalizer-Manual-2.pdf` and Triad catalog entries for `HS-56` and `HS-29` before locking the S2 golden netlist.
4. **S5 headless validation target:** Once built, verify simultaneous LF boost+cut phase/magnitude response against ngspice golden render using `bpts` + `DawDreamer` + `Tracktion/rtcheck` (never `pedalboard`).
