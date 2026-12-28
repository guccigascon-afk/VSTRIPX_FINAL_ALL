# V Doan GMK — Verified Ledger

- **Synced At:** `2026-12-28T20:39Z` (`2026-12-29T09:39 NZDT`)
- **HEAD (`feat/v1-kit-and-vstripx`):** `4269476407fd6d33bb5651f3febfea55ca4b6828` (`VERSION 0.16.32`)
- **Mode:** `v2 Exhaust-Mode` (2 Hubs + Parallel Subagent Swarm; serial `MANIFEST` throttle retired after `#100`)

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
| `#106` | `42694764` | **Swarm Wave 1 `S3`** VDLMU524 C1-smooth 2-Koren vari-mu + analytic Jacobian (`gearmodkit/rd/vdlmu524_2koren/`) | 3/3 CI GREEN (`52368290999`), `14/14 OK`, ASan/UBSan `rc=0`, `0` diff `MANIFEST` |

## 2. Open & Recently Closed PRs
- **Open Active:**
  - `PR #71` (`wip/exam-1176` @ `124a57dd`) — **Gate 3 Blocker** (awaiting Claude integration of `rd/carbon-1176-fastexp` @ `ce5811dd` + non-linear `Q8`).
  - `PR #2` (`feat/v1-kit-and-vstripx` -> `main`) — Protected release PR (DO NOT touch).
- **Closed Obsolete (2026-12-28):**
  - `PR #67` (superseded by `#95` & `#103`), `PR #69` (R&D extracted in `#91`/`#96`, branch preserved), `PR #78` (parked).

## 3. Ready R&D Branches & F4 Handoffs for Claude
- `rd/carbon-1176-fastexp` @ `ce5811ddcac1ac867471abbcf8d47a15a6c8b7d9` (`EC1`, `[AUDIT-GO]`, `-23.5%..-25.5%` CPU on `ua1176 R4/R8/R12`, ready for Claude -> `PR #71`).
- **Swarm Wave 1 `S1` (`T7a-selftest-k6-l11`, `#8159319326`):** `[AUDIT-GO]` unified diff (`11` lines) for `selftest.py` (`141 KB > 60 KB` F4) + `test_selftest_k6_l11.py`.
- **Swarm Wave 1 `S2` (`T6-tools-tsv-batch1-4`, `#8161701210`):** `[AUDIT-GO]` unified diff (`+32/-32`) for `tools.tsv` (`71 KB > 60 KB` F4, `sha256 a825cc9f...`, `14/14` banned tools `state=NO`).

## 4. Active Hubs
- **Board2b** (`:00`/`:30`): Auditor, Merge Gatekeeper, `ops/*` Bookkeeper.
- **Factory** (`:15` + `+12m one_off`): Parallel Subagent Swarm (Wave 1 DONE; Wave 2 `S4` `refs/soundskulptor` + `S5` `UNTRIED` Batch 5 queued), `stall = 0`.
- **Claude Code**: Gate 3 (`PR #71`) + F4 apply (`S1`/`S2`) -> `T8` unfreeze `gmk-gears`.
