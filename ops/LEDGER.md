# V Doan GMK — Verified Ledger

- **Synced At:** `2026-12-28T18:06Z` (`2026-12-29T07:06 NZDT`)
- **HEAD (`feat/v1-kit-and-vstripx`):** `82431a1da9606a35787b72f6f93e524269a702a4` (`VERSION 0.16.32`)
- **Mode:** `v2 Exhaust-Mode` (2 Hubs + Parallel Subagent Swarm; serial `MANIFEST` throttle retired after `#100`)

## 1. Merged PR Chain (`#91`–`#104`)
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

## 2. Open & Recently Closed PRs
- **Open Active:**
  - `PR #71` (`wip/exam-1176` @ `124a57dd`) — **Gate 3 Blocker** (awaiting Claude integration of `rd/carbon-1176-fastexp` @ `296ff341` + non-linear `Q8`).
  - `PR #2` (`feat/v1-kit-and-vstripx` -> `main`) — Protected release PR (DO NOT touch).
- **Closed Obsolete (2026-12-28):**
  - `PR #67` (superseded by `#95` & `#103`), `PR #69` (R&D extracted in `#91`/`#96`, branch preserved), `PR #78` (parked).

## 3. Ready R&D Branches & Unmerged Evidence
- `rd/carbon-1176-fastexp` @ `296ff3417f26626b10f4e8de5038f8acd2fcaf19` (`EC1`, `[AUDIT-GO]`, `-23.5%..-25.5%` CPU on `ua1176 R4/R8/R12`, ready for Claude -> `PR #71`).
- `rd/carbon-vdlmu524` @ `834d438d69abff380eb1eb3762bddf60affc2b85` (queued in Swarm Wave 1 `S3`).
- `Issue #62` raw `T6` evidence: 6 commercial `LICENSE` audits + 21 `UNTRIED` tools (Batches 1–4, latest `#8157478976`) -> queued in Swarm Wave 1 `S2`.

## 4. Active Hubs
- **Board2b** (`:00`/`:30`): Auditor, Merge Gatekeeper, `ops/*` Bookkeeper.
- **Factory** (`:15` + `+12m one_off`): Parallel Subagent Swarm (`S1`, `S2`, `S3`), `stall = 0`.
- **Claude Code**: Gate 3 (`PR #71`) -> `T8` unfreeze `gmk-gears`.
