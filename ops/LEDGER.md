# V Doan GMK — Verified Ledger

- **Synced At:** `2026-12-28T21:38Z` (`2026-12-29T10:38 NZDT`)
- **HEAD (`feat/v1-kit-and-vstripx`):** `4416e2ef586e8a5e6c25d594844f661415a8d176` (`VERSION 0.16.32`)
- **Mode:** `v2 Exhaust-Mode` (2 Hubs + Parallel Subagent Swarm; serial `MANIFEST` throttle retired after `#100`; Factory `:15` + Board2b `:00`/`:30` schedules upgraded to v2; finished `EC7` `:35` schedule marked completed)

## 1. Merged PR Chain (`#91`–`#106`)
| PR | Merge SHA | Scope | Key Verification |
| :--- | :--- | :--- | :--- |
| `#91` | `f1b80c22` | Block-diagonal DK solver core (Claude) | 3/3 CI GREEN |
| `#95` | `fb52a5cc` | SSL 4000 G-Bus R3 initial exam | 3/3 CI GREEN |
| `#96` | `2b4e4922` | `T3` soul-gap / fuzz extraction (Claude) | 3/3 CI GREEN |
| `#97` | `cd85a4c9` | Kit hardening batch | 3/3 CI GREEN |
| `#98` | `3a86eee7` | Kit hardening batch | 3/3 CI GREEN |
| `#99` | `e2066b7f` | Prior `ops/*.md` sync | Pure `ops/*.md` |
| `#100` | `09537057` | **Gate 1 (`T3`)** `.github/workflows/manifest.yml` | 3/3 CI GREEN |
| `#101` | `57325985` | `T7a-4` 19 bare `open()` UTF-8 fixes | 3/3 CI GREEN, `test_no_unclosed_files` 15/15 |
| `#102` | `7d4eed81` | `T7b-EC3` Profile $\chi^2$ CI harvest (`rd/carbon-t7b-ci` @ `37a6f12d`) | 3/3 CI GREEN (`52323251902`), `41/41 OK` |
| `#104` | `9e2ccaad` | `T7c` `NEXT_AGENT_PROMPT.md` (29L) + `VERSION 0.16.32` + 5 headers | 3/3 CI GREEN (`52333159980`) |
| `#103` | `82431a1d` | **Gate 2 (`T5`)** `SSL_GBUS_R4` Makeup/Threshold/U4B fix + full freeze | 3/3 CI GREEN (`52339534516`), `freeze 7/7`, `anchor 19/19`, CPU `34%/75%` |
| `#106` | `42694764` | **Swarm Wave 1 `S3`** (`EC2` ONLY) VDLMU524 C1-smooth 2-Koren vari-mu + analytic Jacobian (`gearmodkit/rd/vdlmu524_2koren/`) | 3/3 CI GREEN (`52368290999`), `14/14 OK`, ASan/UBSan `rc=0`, `0` diff `MANIFEST` |

## 2. Open & Recently Closed PRs
- **Open Active:**
  - `PR #107` (`docs/b2b-sync-4416e2ef`) — Board2b Tier-1 Docs/Ops Sync (`0` code/`MANIFEST` diff, in CI).
  - `PR #71` (`wip/exam-1176` @ `124a57dd`) — **Gate 3 Blocker** (awaiting Claude integration of `rd/carbon-1176-hf-all` @ `01a09d3c` [includes `EC1` `ce5811dd` + `EC5` AVX2 `luSolve1Col`] + `EC7` `resetStatesToDC()` `wiOk`/`jfOk`/`curOk` clear + non-linear `Q8`).
  - `PR #2` (`feat/v1-kit-and-vstripx` -> `main`) — Protected release PR (DO NOT touch).
- **Closed Obsolete (2026-12-28):**
  - `PR #67` (superseded by `#95` & `#103`), `PR #69` (R&D extracted in `#91`/`#96`, branch preserved), `PR #78` (parked).

## 3. Ready R&D Branches, Stranded Local Work & F4 Handoffs
- **`rd/carbon-1176-hf-all` @ `01a09d3c2cec4d4c00d9c53c18f246c1685692db`** (`EC5` stacked on `EC1` `ce5811dd`, `[AUDIT-GO]` `#8164812600`, `-14.91%..-24.59%` 1176LN 15 kHz/ALL-mode, `7/7` mutants KILLED, `-300.00 dB` bit-exact; run `bundle_runtime.py` locally -> `sha256 8256507272af`).
- **`rd/carbon-1176-fastexp` @ `ce5811ddcac1ac867471abbcf8d47a15a6c8b7d9`** (`EC1`, `[AUDIT-GO]`, `-23.5%..-25.5%` CPU on `ua1176 R4/R8/R12`, ancestor of `rd/carbon-1176-hf-all`).
- **`rd/carbon-vstripx-stress` @ `164a9fe1a9ca6d424e6371a99784a72d686a2106`** (`EC7`, `[AUDIT-GO]` `#8164284158`, Factory `S6` verified `test_slim_portable.py PASS` on local `35340080`, queued to push `feat/harvest-vstripx-stress` at `:15`; also flagged latent `resetStatesToDC()` `wiOk`/`jfOk`/`curOk` clear in `dk_rt/02_model_core.h:201-216`).
- **STRANDED LOCAL-ONLY — `EC4` (`rd_vstrix_shared_os/`, 4 files, 1,564 lines, `[AUDIT-GO]`, `13/13` mutants KILLED, `-26.9%..-38.7%` CPU, PDC 79):** NEVER pushed to GitHub (`rd/carbon-vstrix-os` does not exist on remote). Needs 1 message with `@GitHub MCP Server` in the `EC4` chat to push `rd_vstrix_shared_os/` -> `rd/carbon-vstrix-os`.
- **F4 Large-File Handoffs for Claude:** `S1` (`selftest.py` 141 KB, `#8159319326`), `S2` (`tools.tsv` 71 KB, `#8161701210`).

## 4. Active Hubs
- **Board2b** (`:00`/`:30`, v2 Exhaust-Mode): Auditor, Merge Gatekeeper, `ops/*` Bookkeeper.
- **Factory** (`:15` + `+12m one_off`, v2 Exhaust-Mode Parallel Swarm): Wave 1–2 DONE; Wave 3 `S6` (EC7 harvest) + `S7` (`tools.tsv`/`TOOLS.md`/`USER_PROMPTS.md`) + `S8` (`refs/soundskulptor` 16 bare `open()` + `README.md:7`), `stall = 0`.
- **Claude Code**: Gate 3 (`PR #71` + `01a09d3c` + `resetStatesToDC()`) + F4 apply (`S1`/`S2`) -> `T8` unfreeze `gmk-gears`.
