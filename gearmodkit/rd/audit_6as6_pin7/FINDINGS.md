# F-01: 6AS6 / 5725 Pin 7 Datasheet & Model Audit

- **Scope:** Wave 4 `S12a` (`F-01`), read-only audit of repo `6AS6` / `5725` / pin 7 (`g3`) references against primary tube datasheets.
- **Base commit:** `e61a55ff8385da40b94cf972dc2ad7d109a500eb`
- **Audit date:** 2026-12-29 (NZDT)
- **Locked path:** `gearmodkit/rd/audit_6as6_pin7/` (0 modifications outside this directory)

## 1. Executive Verdict

**VERIFIED GAP (HIGH — modeling + library omission, zero existing pin-7 miswire in kit models because no 6AS6 card exists yet):**

1. **Authoritative hardware pinout (7-pin miniature B7G, base `7CM`, bottom view):** Pin 7 of the `6AS6` / `5725` is the **separate suppressor grid (`g3`)**, **NOT** internally tied to the cathode (`k`, pin 2) as in `6AK5` / `EF95` (base `7BD`).
2. **Primary-source datasheet symbol nuance caught:** Tung-Sol `6AS6` Plate `#3436` (March 1, 1959) routes the suppressor grid (`g3`) to pin 7 in its base diagram and states verbatim: *"THE SUPPRESSOR GRID IS TERMINATED IN A SEPARATE BASE CONNECTION AND IS INTENDED TO BE USED AS AN ADDITIONAL CONTROL GRID IN GATING, SWITCHING, OR MIXER SERVICE."* However, the Tung-Sol drawing prints `IS` inside the pin-7 circle. By contrast, RCA `5725` Tentative Data 1 (`4-57`) unambiguously labels `Pin 2 - Cathode, Internal Shield` and `Pin 7 - Grid No.3`. Downstream schematic/netlist capture must follow RCA `5725` (`7CM`) / the Tung-Sol text and never treat pin 7 as a cathode pin.
3. **Repo model & library gap:**
   - **No `.MODEL 6AS6` / `5725` / `6AS6W` / `6187` / `CV4011` card** exists anywhere in `gearmodkit/kit/models/audio_std.lib` or `gearmodkit/fixtures/`.
   - **Kit `PENTODE` primitive is strictly 4-terminal (`P`, `G2`, `G`, `K`)** in `dk_engine.py`, `gmk/dk/setup.py`, and `gmk/spice.py`, implicitly assuming `Vg3k = 0 V` (`g3` tied to `k`).
   - That assumption **breaks** dual-control operation (such as Rude Tube's `G3` bias at ~`+4 V` noted in `gearmodkit/refs/groupdiy_dossier_20261218.md:29`) because `6AS6` exhibits strong `g3`-to-plate / `g3`-to-screen current steering (`Ib` drops 30.8%, `Ic2` rises 37.1%, and `gm(g1->p)` drops 42.2% when `Ec3` shifts from `0 V` to `-3 V` at `Eb = Ec2 = 120 V`, `Ec1 = -2 V`).

## 2. Authoritative 6AS6 / 5725 Pinout (Base `7CM`, B7G Bottom View)

| Pin | RCA `5725` (`4-57`, `7CM`) | Tung-Sol `6AS6` (`1959`, Plate `#3436`, `7CM`) | `6AK5` / `EF95` contrast (NOT interchangeable) |
| --- | --- | --- | --- |
| **Pin 1** | Grid No.1 (`g1`, control grid) | `G1` (control grid) | `g1` |
| **Pin 2** | Cathode (`k`), Internal Shield (`IS`) | `K` (cathode) | `k` (internally tied to pin 7) |
| **Pin 3** | Heater (`h`) | `H` (heater) | `h` |
| **Pin 4** | Heater (`h`) | `H` (heater) | `h` |
| **Pin 5** | Plate (`p`, anode) | `P` (plate/anode) | `p` |
| **Pin 6** | Grid No.2 (`g2`, screen grid) | `G2` (screen grid) | `g2` |
| **Pin 7** | **Grid No.3 (`g3`, suppressor — separate)** | **`g3` routed to pin 7** *(drawing circle quirk prints `IS`; text explicitly states suppressor is separate)* | `k` + `IS` + `g3` tied internally |

## 3. Verified Electrical & Dual-Control Characteristics

Primary source: Tung-Sol `6AS6`, Plate `#3436` (March 1, 1959), pp. 1–2 (`https://frank.pocnet.net/sheets/127/6/6AS6.pdf`, HTTP 200). Cross-checked with RCA `5725` (`4-57`, `https://frank.pocnet.net/sheets/049/5/5725.pdf`, HTTP 200).

### 3.1 Class A1 Typical Operating Conditions (`Ef = 6.3 V`, `If = 175 mA`, `Eb = 120 V`, `Ec2 = 120 V`, `Ec1 = -2 V`)

| Parameter | Condition A: Dual-Control (`Ec3 = -3 V`) | Condition B: `g3` tied to `k` (`Ec3 = 0 V`) | Delta (A vs B) |
| --- | ---: | ---: | ---: |
| Plate resistance `rp` (approx.) | — | `0.11 MΩ` | — |
| `gm(g1 -> p)` | `1,850 µmhos` | `3,200 µmhos` | `-42.2%` |
| `gm(g3 -> p)` | `810 µmhos` | `470 µmhos` | `+72.3%` |
| Plate current `Ib` | `3.6 mA` | `5.2 mA` | `-30.8%` |
| Screen current `Ic2` | `4.8 mA` | `3.5 mA` | `+37.1%` |
| Total `Ib + Ic2` (approx. `Ik`) | `8.4 mA` | `8.7 mA` | `-3.4%` |
| `Ec1` for `Ib = 10 µA` (approx.) | — | `-7.5 V` | — |
| `Ec3` for `Ib = 10 µA` (approx.) | `-10 V` | — | — |

### 3.2 Design-Center Maximum Ratings (Tung-Sol `6AS6`) & RCA `5725` Comparison

- Heater: `6.3 V`, `175 mA` AC/DC (`±10%` on RCA `5725`).
- Max heater-cathode voltage: `90 V` (`6AS6`); `100 V` (`5725`).
- Max plate voltage: `180 V` (`6AS6`); `200 V` (`5725`).
- Max grid #2 (screen) voltage: `140 V` (`6AS6`); `155 V` (`5725`).
- Max positive grid #3 (suppressor) voltage: `27 V` (`6AS6`); `30 V` (`5725`).
- Max plate dissipation: `1.7 W` (`6AS6`); `1.65 W` (`5725`).
- Max grid #2 dissipation: `0.75 W` (`6AS6`); `0.55 W` (`5725`).
- Max grid #3 current (RCA `5725`): `0.2 mA`.

### 3.3 Interelectrode Capacitances (Tung-Sol `6AS6`, with external shield / without shield)

- `g1` to `p` (max.): `0.02 pF` / `0.025 pF`
- `g3` to `p`: `0.7 pF` / `0.7 pF`
- Input (1) `g1` to all others: `4 pF` / `3.9 pF`
- Input (2) `g3` to all others: `3.4 pF` / `3.3 pF`
- Output `p` to all others: `3 pF` / `2.2 pF`
- Coupling `g1` to `g3` (max.): `0.15 pF` / `0.15 pF`

## 4. Repository Audit Inventory & Repo-vs-Datasheet Diff

Exact `git grep` findings on base commit `e61a55ff8385da40b94cf972dc2ad7d109a500eb`:

| Repo Path | Line(s) | Current Content / Declaration | Audit Status vs Datasheet |
| --- | ---: | --- | --- |
| `gearmodkit/refs/groupdiy_dossier_20261218.md` | `29` | Rude Tube: `EF86 → 6AS6 → ECC88; meter = dòng cathode 6AS6 (post #94); pentode 2 mode: giảm HT + G3 dòng không đổi ~+4 V (#106) [FORUM].` | **Physically plausible for `6AS6`**, confirms `G3` (pin 7) is driven independently — requires 5-pin dual-control model (`P, G2, G1, G3, K`). |
| `gearmodkit/kit/TOOLS.md` | `11` | `EF86 Philips, 6AS6 Tung-Sol: ảnh quét` | **Confirmed:** both Tung-Sol `6AS6` (`FP-2003-12-20`) and RCA `5725` (`FP-2011-11-11`) PDFs on Frank's are raster scans (`pdftotext` yields 0 lines). |
| `gearmodkit/kit/tools.tsv` | `77` | `Tube_Sources`: notes `không có 6BC8/6AS6; chỉ tra cứu ngoài` | **Consistent** — external primary datasheets required. |
| `gearmodkit/docs/AGENT_ERRORS.md` | `390` | `#157`: uTracer PDFs (`28fae071…`, `fb431785…`) do **not** contain `EF86`, `6AS6`, `E88CC`. | **Consistent** — no uTracer curve source in repo. |
| `gearmodkit/kit/models/audio_std.lib` | `289-350` | Lists `6V6GT`, `EL84`, `EL34`, `6L6GC`, `KT66`, `EF86`, `6SJ7`, `5879`, `6973`, `7591`, `5881`, `7027A`, `7199P`, `ECF82P`. **No `6AS6` or `5725` card.** | **GAP (missing card).** |
| `gearmodkit/kit/tools/dk_engine.py` | `330, 341, 767` | `PENTODE_KEYS = ('MU', 'EX', 'KG1', 'KG2', 'KP', 'KVB', 'ISG', 'NG', 'GG', 'XI', 'CG')`; `PORTS`: `PENTODE=('Vpk', 'Vg2k', 'Vgk')`. | **GAP (4-pin only):** no `G3` port, no `Vg3k`, no `g3` current-steering or `Ig3` term. |
| `gearmodkit/kit/tools/gmk/dk/setup.py` | `73-78` | `elif typ == 'PENTODE' and {'P', 'G2', 'G', 'K'} <= set(P):` (`n = {'P','G2','G','K'}`). | **GAP (4-pin only):** cannot bind `G3` (pin 7) from a netlist. |
| `gearmodkit/kit/tools/gmk/spice.py` | `388-398` | `B{ref}_P` and `B{ref}_G2` depend only on `V({vp},{vk})`, `V({vg2},{vk})`, `V({vg1},{vk})`. | **GAP (4-pin only):** ignores `G3` (pin 7) and forces `Vg3k = 0`. |

Other `pin 7` hits in the repo (`read2.net`, `ts500_golden/REPORT.md`, `ts500_r2/*`, `FACTS.tsv`, `test_anchor_specs.py`) refer to **op-amps** (`U7`/`U3b`/`U12b`/`U1`) or **transformers** (`T1`), not `6AS6`.

## 5. Actionable Remediation Plan (for future PRs; NOT executed here)

1. **Netlist / schematic guard (immediate):** Document and enforce `7CM` pinout for `6AS6`/`5725`: `Pin 7 = G3` (never net to `K` unless the schematic explicitly jumpers pin 7 to pin 2). Flag any `6AK5`/`EF95` drop-in substitution as invalid when pin 7 carries bias/signal.
2. **Data acquisition (prerequisite for `.MODEL 6AS6`):** Digitize Tung-Sol `6AS6` / `5725` raster plate & screen curve families across multiple `Ec3` steps (`0 V`, `-1 V`, `-2 V`, `-3 V`, `-5 V`) with a provenance-logged digitizer (or obtain measured `.utd` tracer data) before fitting any model card.
3. **5-terminal dual-control pentode extension (only when a `6AS6` target gear requires it):**
   - Add an optional `G3` pin (or separate `PENTODE_DC` / `kind`) in `dk_engine.py`, `gmk/dk/setup.py`, `gmk/spice.py`, and `gmk_dk_runtime.h` that introduces `Vg3k` as a 4th port, models `Ib`/`Ic2` current partitioning as a function of `Vg3k` while preserving `Ib + Ic2 ≈ Ik`, and checks `Vg3k` against max positive rating (`+27 V` for `6AS6`, `+30 V` for `5725`).
   - Add regression tests verifying the two Tung-Sol operating points (`Ec3 = 0 V` vs `Ec3 = -3 V`) and verifying `6AS6` `g3`-to-`k` tied mode reduces cleanly to standard 4-pin pentode behavior.
4. **Rude Tube follow-up:** Before trusting `groupdiy_dossier_20261218.md:29` (`G3` ~`+4 V` constant current), verify against the actual schematic and primary tube curves (note Tung-Sol `6AS6` allows up to `+27 V` positive on `g3`).

## 6. Verified External Sources

See `SOURCES.tsv` in this directory for machine-readable rows. All URLs verified HTTP `200` on 2026-12-29:

- [Tung-Sol 6AS6 Datasheet (Plate #3436, March 1, 1959)](https://frank.pocnet.net/sheets/127/6/6AS6.pdf)
- [RCA 5725 Tentative Data 1 (4-57)](https://frank.pocnet.net/sheets/049/5/5725.pdf)
- [Tung-Sol 5725 / 6AS6W / 6187 Datasheet (Plate #4866, Jan 1, 1957)](https://frank.pocnet.net/sheets/127/5/5725.pdf)
- [Tung-Sol 5725 / 6AS6W / 6187 Datasheet (mirror sheet 087)](https://frank.pocnet.net/sheets/087/5/5725.pdf)
- [RadioMuseum 6AS6 Tube Page](https://www.radiomuseum.org/tubes/tube_6as6.html)
- [RadioMuseum 5725 Tube Page](https://www.radiomuseum.org/tubes/tube_5725.html)
- [RadioMuseum Forum: 6AS6 Suppressor Action](https://www.radiomuseum.org/forum/6as6_6as6_suppressor_action.html)
- [RadioMuseum Forum: Dual Control Pentodes](https://www.radiomuseum.org/forum/dual_control_pentodes.html)
