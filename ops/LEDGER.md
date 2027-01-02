# V Doan GMK — Verified Ledger

- **Synced At:** `2027-01-02T06:37Z`
- **HEAD (`feat/v1-kit-and-vstripx`):** `4a70e44f8be35e7009d091662b33886413a30b66` (`VERSION 0.16.32`)
- **Mode:** `100% NO-CLAUDE AUTONOMOUS` (`FULL OPERATION: ON`)
- **Product Repo:** `gmk-gears` @ `75a4f62` (**FROZEN** until `T8`)
- **Full 45-Row Zero-Drop Ledger:** `ops/ZERO_DROP_MASTER_LEDGER.md`

## 1. Merged PR Chain (`#91`–`#120`)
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
| `#104` | `9e2ccaad` | `T7c` `NEXT_AGENT_PROMPT.md` + `VERSION 0.16.32` + 5 headers | 3/3 CI GREEN (`52333159980`) |
| `#103` | `82431a1d` | **Gate 2 (`T5`)** `SSL_GBUS_R4` Makeup/Threshold/U4B fix + full freeze | 3/3 CI GREEN (`52339534516`), `freeze 7/7`, `anchor 19/19`, CPU `34%/75%` |
| `#106` | `42694764` | **Swarm Wave 1 `S3`** VDLMU524 C1-smooth 2-Koren vari-mu + analytic Jacobian (`gearmodkit/rd/vdlmu524_2koren/`) | 3/3 CI GREEN (`52368290999`), `14/14 OK`, ASan/UBSan `rc=0`, `0` diff `MANIFEST` |
| `#108` | `b61775c9` | feat(rd): harvest EC7 V-STRIP X & DK Runtime stress harness (S6a) | Merged |
| `#109` | `6153f43b` | docs(kit): fix tools.tsv schema/PHSI/Batch 1-5 + sync USER_PROMPTS & AGENT_ERRORS | Merged |
| `#110` | `c2a92b60` | fix(refs): close 17 bare open() UTF-8 in soundskulptor scripts, normalize TrueGrit, process 32 TODOs | Merged |
| `#111` | `73d63b62` | feat(rd): harvest vstrix_shared_os from rd/carbon-vstrix-os (EC4) | Merged |
| `#107` | `0c1b223f` | docs(ops,kit): sync to v0.16.32 + permanent Zero-Drop Master Ledger (100% NO-CLAUDE) | Merged |
| `#112` | `123d18fd` | fix(rd): fail-closed on unknown or empty --models in run_stress.py (H1) | Merged |
| `#113` | `278e4171` | ci(ops): add ledger-sync workflow and idempotent sync_ledger.py (S14, A-04) | Merged |
| `#114` | `e00ea0e0` | test(fit_curve): wire non-pytest Hypothesis property tests into closed-loop suite (S12b) | Merged |
| `#116` | `839500af` | fix(selftest): accept FAIL ngspice review_job in K6/L11 aborted tran checks (S1, B-01) | Merged |
| `#117` | `565f9241` | docs(ops): restore verbatim North Star, bans, T6/T8 & F1-F7 from d201dbf9 (0 deletions) | Merged |
| `#118` | `ed0f568d` | feat(dk-runtime): EC1+EC5 AVX2 luSolve1Col + EC7 resetStatesToDC() fix (S10 runtime) | Merged |
| `#120` | `e61a55ff` | fix(jfet_cs): lower C2 10u->1u for <=-40 dB S4 DC recovery (E-12) | Merged |
| `#121` | `aef0703d` | refs(soundskulptor): clear remaining 57 TODO + 28 SKIMMED rows, add SS107-SS124 (S8b) | Auto-synced on merge |
| `#122` | `3859bbd5` | docs(rd): add S9 ec6_batch6 dossier, S5 tools audit, EF86 sign-off & LA-2A/EQP-1A S0-S2 | Auto-synced on merge |
| `#123` | `9140edbc` | fix(ops): restore ledger-sync schema, add schema regression test, deduplicate PLAN & FALLBACK_RUNBOOK | Auto-synced on merge |
| `#124` | `542f7e16` | feat(s11b): rebase ssl_gbus pot smoother + slew clamp on e61a55ff (supersedes #119) | Auto-synced on merge |
| `#125` | `fa04b2b3` | rd(s12a): audit 6AS6/5725 pin 7 datasheet vs 4-pin PENTODE model (F-01) | Auto-synced on merge |
| `#115` | `3b29bf31` | feat(core): add OPAMP to CURVE_TYPES and enforce curve evidence in coverage matrix (S12c, F-05) | Auto-synced on merge |
| `#128` | `58886846` | rd(s13c): enhanced Level-1 MOSFET DK nodal model with 4-circuit ngspice parity & 3 gates (F-07) | Auto-synced on merge |
| `#129` | `319464fc` | rd(s13a): Schur complement block solver (32/64 smp, nv<=64) with 3 gates (F-03) | Auto-synced on merge |
| `#126` | `c4c5c4e9` | rd(s11a): root-cause & AVX2 col20 A/B mitigation for discrete_preamp 40.41 us/smp spike (E-10) | Auto-synced on merge |
| `#130` | `12948cb5` | test(p21b): harvest test_p21b_p1_p2_simd.py with factorSolve std::fma allowlist (W5-PR-A1) | Auto-synced on merge |
| `#127` | `e6fef9d0` | feat(rd): S13b Chan (1991) ferromagnetic hysteresis DK solver | Auto-synced on merge |
| `#131` | `39fe5041` | docs(evidence): archive 14 verbatim rd/deep-solver-soul-fuzz files | Auto-synced on merge |
| `#132` | `573674a9` | docs: sync START_HERE.md directory map with ops/, rd/, skills/ | Auto-synced on merge |
| `#133` | `533a3b73` | feat(dk_rt): port P3 chordOnClamp & regression test W5-S11d | Auto-synced on merge |
| `#134` | `ea3aa48d` | rd(w6-t2): package 11/11 verified 1176LN sources manifest & W2 gap dossier | Auto-synced on merge |
| `#136` | `24d0b802` | feat(rd): W7-T3 SSL G-Bus S0-S2 prep & Blackmer RMS ngspice harness | Auto-synced on merge |
| `#135` | `adf9f4ca` | rd(w6-t1): tube 96kHz 15kHz_loud root-cause profile & post-#133 A/B benchmark | Auto-synced on merge |
| `#137` | `0b89b9bb` | rd(w7-t1): harden S13c MOSFET DK nodal NaN & parameter guards | Auto-synced on merge |
| `#138` | `1ee59b33` | rd(w7-t2): harden S13a Schur complement factorReducedLU & prepare guards | Auto-synced on merge |
| `#139` | `45402730` | rd(w8-t1): close SSL G-Bus timing gaps R104, R105, R112 via live ngspice | Auto-synced on merge |
| `#140` | `f97951e2` | rd(w8-t3): add LA-2A T4B and EQP-1A live ngspice verification bench | Auto-synced on merge |
| `#141` | `229daac7` | rd(w8-t2): close 1176LN W2 device gaps (2N3707, T1_O12_BOUND, T2_5002_BOUND) | Auto-synced on merge |
| `#142` | `79cf6bf8` | feat(dk-rt): port AVX2 col20 LU/solve/gemvT for 17<=NV<=20 from S11a PR #126 | Auto-synced on merge |
| `#143` | `144711a5` | rd(w8-t4): discrete_preamp AVX2 batched BJT squeeze + interleaved A/B bench | Auto-synced on merge |
| `#145` | `1738d930` | rd(w9-t3): add extreme-double overflow and CapCompanion guards to s13c | Auto-synced on merge |
| `#146` | `d9a1484d` | feat(rd/w10): add LA-2A full-chain ngspice reference bench and tests (W10-T3) | Auto-synced on merge |
| `#147` | `18a372ec` | fix(rd/s13b): harden Chan hysteresis extreme-double and config overflow guards (W10-T1) | Auto-synced on merge |
| `#144` | `4bd61a44` | rd(w9-t1): add 12BH7A & 6AQ5A ngspice-verified tube models and parity suite | Auto-synced on merge |
| `#148` | `dc8763df` | rd(w11-t1): LA-2A closed-loop sidechain opto-feedback ngspice benchmark | Auto-synced on merge |
| `#149` | `390e3489` | rd(w11-t3): VDLMU524 vari-mu dual-triode ngspice parity benchmark | Auto-synced on merge |
| `#150` | `be9474f0` | rd(w11-t2): S13a Block Schur-Complement extreme-double & config guards | Auto-synced on merge |
| `#151` | `5b4d0fb6` | feat(rd): W12-T1 SSL G-Bus stereo-linked feedforward VCA ngspice bench | Auto-synced on merge |
| `#153` | `d10cfeb9` | feat(rd): W12-T3 Rude Tube stale-state repro & reset() idempotence guard bench | Auto-synced on merge |
| `#152` | `353cca9f` | rd(w12-t2): Chan hysteresis DC-bias substep & rollback proof | Auto-synced on merge |
| `#155` | `319ecedc` | rd(w13-t2): MOSFET DK extreme-double guards & rt_allocs=0 ASan/UBSan bench | Auto-synced on merge |
| `#154` | `ecaccf97` | rd(w13-t1): MP573DK T2_SAT & VBBE supply-sag ngspice-39 vs Python parity bench | Auto-synced on merge |
| `#156` | `6f298254` | rd(w9-t2): Pultec EQP-1A/1A3 primary S1 LCR extraction & live ngspice bench | Auto-synced on merge |
| `#160` | `4d81dacc` | kit(W14-T3): add deterministic regression suite for models, digitize & ear | Auto-synced on merge |
| `#158` | `4b92b14b` | kit(W14-T2): wire --temp validation across dk/{cli,bridge,emit}.py & OPAMP4 doc | Auto-synced on merge |
| `#162` | `42286ea7` | fix(dk-rt): damp Newton early only in tube-only circuits (AG-P1, replaces #157) | Auto-synced on merge |
| `#163` | `03c27659` | fix(cache): harden gmk/cache.py with angle-bracket hashing, self-healing, and Landmine Gate 3 tests (AG-P2) | Auto-synced on merge |
| `#164` | `8f6248b7` | fix(rd/ec6): pass argv=[sys.argv[0]] to unittest.main in test_ec6_dossier.py (W15-T1) | Auto-synced on merge |
| `#165` | `7f03c420` | feat(kit/models): promote verified W8/W9/W11 rd/ SPICE models into audio_promoted_rd.lib (W15-T2) | Auto-synced on merge |
| `#159` | `c55d098d` | kit(W14-T1): primary LICENSE audit ledger (LICENSES.tsv), tools.tsv sync & gmk doctor --arsenal | Auto-synced on merge |
| `#166` | `45c2416d` | fix(dk-rt): a refused sample no longer moves device memory (AG-P3) | Auto-synced on merge |
| `#168` | `9c39489c` | fix(kit/sources): close 35 bare open() handles + ResourceWarning hygiene test (W15-T3) | Auto-synced on merge |
| `#169` | `4d28cbc4` | test(kit): extend AST contract & bare-open ratchet gates to kit/ + rd/ (W16-T2) | Auto-synced on merge |
| `#171` | `1f236410` | fix(kit/tests): close 50 bare open() handles in sources & arsenal tests (W16-T1a) | Auto-synced on merge |
| `#172` | `84c73f7b` | fix(kit/tests): close 118 bare open() handles in gate & audit tests (W16-T1b) | Auto-synced on merge |
| `#170` | `20405832` | feat(kit/models): promote SSL G-Bus closed-loop behavioral macro-model (AG-D1) | Auto-synced on merge |
| `#173` | `08f13faa` | dk: Chan hysteresis core as device kind 12 (AG-P5) | Auto-synced on merge |
| `#174` | `73929413` | feat(kit/templates): promote standalone RT-safe gmk_shared_os.h (AG-D2) | Auto-synced on merge |
| `#167` | `b612ffbb` | ops(aide): add CONTROL_TOWER.md, fix sync_ledger.py bot-commit drift, sync PLAN & NEXT_AGENT_PROMPT | Auto-synced on merge |
| `#176` | `a3b81ab9` | fix(kit/tests): close bare open() in audit4b_config & audit_fixes and tighten ratchet caps (W17-T1a) | Auto-synced on merge |
| `#177` | `ba46399e` | fix(kit/tests): close bare open() in test_anchor.py and test_freeze.py (W17-T1b) | Auto-synced on merge |
| `#178` | `2ecfa40d` | fix(kit/tests): close bare open() in test_v0153, test_stage_hooks, test_read2, test_s1_check (W17-T1c) | Auto-synced on merge |
| `#179` | `526d04db` | fix(kit/tests): close bare open() in test_d1_verify_cpp_shipped and test_dk_parallel_symmetry (W17-T1d) | Auto-synced on merge |
| `#180` | `f55deb7c` | ops(board3a): sync CONTROL_TOWER.md and NEXT_AGENT_PROMPT.md to verified HEAD 31fce164 truth | Auto-synced on merge |
| `#185` | `e7526283` | feat(kit/models): promote MP573 T2_SAT + VBBE supply-sag macro-model (AG-D3) | Auto-synced on merge |
| `#175` | `d42bbaba` | dk: SPICE level 1 MOSFET cards as ngspice reads them (AG-P6) | Auto-synced on merge |
| `#181` | `e89687b6` | fix(tests): wrap 51 bare open() calls with context managers in trust/m3a/pentode tests (W18-T1a) | Auto-synced on merge |
| `#182` | `03e41db9` | fix(tests): wrap 38 bare open() calls with context managers in hph/d5/audit4b tests (W18-T1b) | Auto-synced on merge |
| `#184` | `42017670` | fix(tests): wrap 19 bare open() calls with context managers in bridge/ospick tests (W18-T1d) | Auto-synced on merge |
| `#183` | `b8f44006` | fix(tests): wrap 34 bare open() calls with context managers in anchor/gate/tube tests (W18-T1c) | Auto-synced on merge |
| `#189` | `c0510b9e` | fix(tests): W19-T1d close bare open() in slim, refusals, vcpp_hdr, bridge, opamps, dk_table | Auto-synced on merge |
| `#186` | `5da18ce2` | fix(tests): W19-T1a close bare open() in sources, hil, tube_grid, s1_ready | Auto-synced on merge |
| `#187` | `9c822785` | fix(tests): W19-T1b close bare open() in bom, vcpp_part, bjt_be, hung_branch | Auto-synced on merge |
| `#188` | `ac9d509b` | fix(tests): W19-T1c close bare open() in schematic_gate, rt_safety, opamp_slew, table_live_pots | Auto-synced on merge |
| `#190` | `7cc5a2a6` | docs: record S13a reduced Schur solve as rejected by measurement | Auto-synced on merge |
| `#191` | `b024b63d` | feat(kit/templates): promote Landmine #5 reset() stale-state guard gmk_reset_guard.h (AG-D4) | Auto-synced on merge |
| `#193` | `eb2d21e9` | fix(kit/tests): W20-T1a eliminate 10 bare open() in test_anchor_specs & test_curve_check_root | Auto-synced on merge |
| `#195` | `9396bd0a` | fix(kit/tests): W20-T1c eliminate 21 bare open() across 5 test files | Auto-synced on merge |
| `#192` | `38232c7f` | dk: one temperature for the whole circuit (AG-P4) | Auto-synced on merge |
| `#194` | `2c6f86c0` | fix(kit/tests): W20-T1b eliminate 27 bare open() across 5 test files | Auto-synced on merge |
| `#196` | `3bc71968` | fix(kit/tests): W20-T1d eliminate 28 bare open() across 7 test files | Auto-synced on merge |
| `#201` | `8ff3db9c` | fix(tests): W21-T1d open() hygiene (partition, rt, n3, fence, probe, misc 11 files) | Auto-synced on merge |
| `#197` | `eb4fe103` | feat(kit/models): promote VDLMU524 vari-mu 2-Koren push-pull macro-model (AG-D5) | Auto-synced on merge |
| `#199` | `9b3a2f38` | fix(tests): close bare open() handles in newton/exam/friction/n5/angle/12ax7 tests (W21-T1b) | Auto-synced on merge |
| `#200` | `a1e680f6` | fix(tests): close bare open() handles in prune/vcpp/dc/bjt/slew/zener/m2/reg tests (W21-T1c) | Auto-synced on merge |
| `#202` | `45c30dc7` | fix(kit): refuse a PENTODE whose suppressor grid g3 is not at the cathode | Auto-synced on merge |
| `#203` | `7c60ba39` | dk: LU of 9 to 16 ports keeps the pivot order of the last full one | Auto-synced on merge |
| `#198` | `18b0e6af` | fix(tests): close bare open() handles in fitv2/opamp/z5v1 tests (W21-T1a) | Auto-synced on merge |
| `#204` | `aead65de` | fix(tests): W22-T1b open() hygiene (s1_evidence, ospick_rules, release_verdict, d2_manifest_copies) | Auto-synced on merge |
| `#205` | `b8e21173` | fix(tests): W22-T1d open() hygiene (win, 12at7, partition, chain, vdl, tube, probe, n7, help) | Auto-synced on merge |
| `#206` | `56c14fe8` | fix(tests): W22-T1c open() hygiene (xfmr, blind, s0s1, gmk_run, freeze, step_limit, cut_loading) | Auto-synced on merge |
| `#207` | `df56008e` | fix(tests): W23-T1a open() hygiene (ospick_config, m3a_models_fit) | Auto-synced on merge |
| `#208` | `82c02cbf` | fix(tests): W23-T1b tighten _LEGACY_BARE_OPEN_CAPS (119 -> 15 entries) | Auto-synced on merge |
| `#210` | `a05fd6de` | dk: one absurd input sample no longer breaks a circuit for good (A2) | Auto-synced on merge |
| `#209` | `7d8f525f` | kit: selftest and dk tools close every file, nine silent passes now fail (A3) | Auto-synced on merge |
| `#212` | `10729e24` | chore(ops): sync CONTROL_TOWER.md and NEXT_AGENT_PROMPT.md to dd238b06 (W24-OPS-SYNC) | Auto-synced on merge |
| `#215` | `c681c242` | fix(tests): W24-T1b tighten _LEGACY_BARE_OPEN_CAPS (10 -> 8, lock 0 bare open in kit/tests) | Auto-synced on merge |
| `#211` | `63b4b87c` | dk bridge: --os 6, a 3x step after the runtime's 2x | Auto-synced on merge |
| `#214` | `6fb625c1` | feat(kit/tools): promote portable DK runtime S1-S6 stress harness dk_stress (AG-D6) | Auto-synced on merge |
| `#217` | `49aa2f06` | fix(kit/tools): W24-T1a close final 50 bare open() across 8 tools and tighten ratchet 8->0 | Auto-synced on merge |
| `#218` | `919d0260` | fix(gate): A4 — gates no longer pass on NaN, cut or misparsed evidence | Auto-synced on merge |
| `#220` | `7c4232cb` | feat(dk): A5 — sensitivity.py, which nonlinear parts the output needs | Auto-synced on merge |
| `#219` | `f9d7f775` | dk: Newton loop of 9 to 16 ports in AVX2, about 0.57x the time (1176LN) | Auto-synced on merge |
| `#221` | `df3dc477` | docs(rd): add FINDINGS.md for vdlmu524_2koren T8/M4 pre-staging | Auto-synced on merge |
| `#222` | `5827be64` | docs(ops): W25-OPS-SYNC sync CONTROL_TOWER, NEXT_AGENT_PROMPT, ZERO_DROP_MASTER_LEDGER to 793292dd (97 PRs) | Auto-synced on merge |
| `#223` | `ad637749` | fix(dk/gate): seal dk_engine nodes, guard ac windings, tighten _validate_pluginval | Auto-synced on merge |
| `#71` | `06258727` | feat(exam-1176): 1176LN release exam passed (Q8 live, ALL 6x, max CPU 80.4%, 0 exceptions) | Auto-synced on merge |
| `#224` | `f58d530c` | ci: heavy dk tests in their own job, out of selftest --fast | Auto-synced on merge |
| `#229` | `bdae5fd5` | fix(vdl): run the checks of both DSP bases again | Auto-synced on merge |
| `#225` | `6f128bfa` | fix(kit/models): real 6BC8 and ECC189 cards in place of the test fixture | Auto-synced on merge |
| `#228` | `80f8152f` | docs(ops): W26-OPS-SYNC to Board 4a, Bus #226, protected wip refs | Auto-synced on merge |
| `#227` | `8aacb296` | scan_curve: read sheared scans on black squared paper | Auto-synced on merge |
| `#230` | `b58e6903` | test(kit): add K6/K7/K8 unit tests (gen_consts, audit_mutate, symfold) | Auto-synced on merge |
| `#231` | `bea43818` | test(kit): add K10/K11 unit tests (knobs, core value conflicts) | Auto-synced on merge |
| `#232` | `d38bcefc` | fix(kit/study): narrow read_telemetry JSON except clause (K5) | Auto-synced on merge |
| `#234` | `13da16e5` | chore(ops): sync Control Tower v3, Bus #226 refs, and prune stale Open Active PRs (OPS-SYNC-V3) | Auto-synced on merge |
| `#233` | `133c4624` | fix(dk): K3 fail-closed guards for empty XL winding and isolated-node pruning | Auto-synced on merge |
| `#235` | `22d40461` | test(kit): add K13/K14/K15 unit tests (model_swap, os_config, audit_netlist) | Auto-synced on merge |
| `#236` | `3f647697` | fix(gate): K4 pass os.path.basename(f) in recursive _validate_pluginval | Auto-synced on merge |
| `#237` | `ba6d2530` | test(kit): add K16/K17/K18 unit tests (inputs, tablegen, highway) | Auto-synced on merge |
| `#238` | `555d5044` | test(kit): add K19/K20/K21 unit tests (bundle_runtime, approvals, dk_common) | Auto-synced on merge |
| `#239` | `b0073b0d` | fix(dk): K12 add math.isfinite guards in xfmr_spec | Auto-synced on merge |
| `#240` | `c6955892` | fix(rd): sync vdlmu524_2koren & w11_vdlmu524_varimu_ngspice to promoted ECC189 (K9) | Auto-synced on merge |
| `#241` | `7b5db309` | fix(runner): K22 harden GMK_RUN_STAGE_TIMEOUT parsing | Auto-synced on merge |
| `#242` | `92562bf6` | test(kit): add K24/K25/K26 unit tests (s1_gate, hph_check, digitize) | Auto-synced on merge |
| `#243` | `ed258753` | fix(fit_curve): K23 harden GMK_TIMEOUT parsing | Auto-synced on merge |
| `#244` | `51efd9f2` | fix(digitize): K27 harden GMK_TIMEOUT via gmk.core.effective_timeout | Auto-synced on merge |
| `#245` | `eec5c8f5` | fix(dk/xfmr_spec): K12-FOLLOWUP guard fx params with math.isfinite | Auto-synced on merge |
| `#246` | `1fa98b27` | test(kit): add K29/K30/K31 unit tests (wrapper_check, bridge_suite, dk_emit) | Auto-synced on merge |
| `#247` | `4c36bb9f` | fix(scan_curve): K28 harden pdfimages timeout/errors and Image.open lifecycle | Auto-synced on merge |
| `#248` | `953ed2a3` | test(kit): add K35/K36/K37 unit tests (check_sync, admin, dk_setup) | Auto-synced on merge |
| `#249` | `97fa20da` | test(kit): add K38/K39/K40 unit tests (specs, ear, stage) | Auto-synced on merge |
| `#250` | `e39c0ebb` | fix(core,runner): K22-FOLLOWUP enforce re.ASCII and close Popen pipes | Auto-synced on merge |
| `#251` | `9ae04913` | fix(dk/regen): K32 wrap subprocess TimeoutExpired and OSError fail-closed | Auto-synced on merge |
| `#252` | `66a9d03c` | test(kit): add stdlib unit tests for gate/validators, ac, and dk/cli (K41-K43) | Auto-synced on merge |
| `#253` | `02421a5a` | fix(kit): A6.1+A6.2+A6.3 close CRITICAL silent-pass gates in fit_curve, s1_gate, and ear | Auto-synced on merge |
| `#254` | `9ca3e04d` | fix(sources): K34 harden _pdf_blank against non-zero rc, TimeoutExpired, and OSError | Auto-synced on merge |
| `#255` | `a18ed3a5` | test(kit): add K44/K45/K46 unit tests (cache, study, dk/bridge) | Auto-synced on merge |
| `#256` | `27d0b9eb` | test(kit): add K47/K48/K49 unit tests (audit, ospick, spice) | Auto-synced on merge |
| `#257` | `dea4f304` | fix(dk/partition): A7.2 fail-closed --cut-check on NaN and all-skipped pots | Auto-synced on merge |
| `#258` | `d336d555` | test(kit): K50 test_dk_regen --os 2 speedup + K51/K52/K53 unit tests (gmk, runner, dk/common) | Auto-synced on merge |
| `#259` | `2523e8a8` | test(kit): add K54/K55/K56 unit tests (sources, sensitivity, knobs) | Auto-synced on merge |
| `#262` | `c3628496` | fix(kit): fail-closed A6.6 opamp collision, A7.5 stage ACCEPT & A7.2b mixed-pot cut-check | Auto-synced on merge |
| `#263` | `9ef7816a` | fix(kit): Wave A8-B1 CLI hardening (pdf_curve, check_sync, audit_netlist, check_deck) | Auto-synced on merge |
| `#261` | `a55eb675` | kit(core): harden A7.3+A7.4+A6.4+A6.8/xfmr+K33 gates & update MANIFEST | Auto-synced on merge |
| `#265` | `287e5858` | fix(kit): harden A6.7 model_swap, A6.8/core & A7.6 ac sens_row | Auto-synced on merge |
| `#266` | `bcb22b0e` | perf(tests): speed up test_p21b_p1_p2_simd & test_ag_p5_chan_core in selftest --fast | Auto-synced on merge |
| `#264` | `579b96cd` | fix(gmk): harden ear.py (A9.1/A9.2/A9.4/A9.5) and dk/knobs.py (A9.8) fail-closed | Auto-synced on merge |
| `#268` | `ce2c78f1` | fix(kit): A8-B2 harden dk/bridge NaN/Inf recovery, scan_curve OCR/series, and dk_stress fail-closed sanitizers | Auto-synced on merge |
| `#269` | `549c2608` | perf(tests): cut 6 redundant C++ builds & -O1 non-bench in test_w6_usedamp_newton.py (-43%, 0% MANIFEST) | Auto-synced on merge |
| `#270` | `dd66c88d` | kit(A9-TEMPLATES): harden VDL CMake JUCE 8.0.12, hph_heap atomics, hph_check fail-closed, dk_stress solo release | Auto-synced on merge |
| `#271` | `f4dc896d` | perf(tests): use -O1 on non-bench C++ builds in test_m2_n8_simd_minimax & test_avx2_col16 | Auto-synced on merge |
| `#267` | `72e7831f` | fix(gmk/gate/approvals): harden ACCEPT path scoping, fenced Block handling & external approval lookup | Auto-synced on merge |
| `#273` | `5331570a` | fix(kit): harden extra tools (bridge_suite, daw_torture, wrapper_check, audit_mutate) [A9-EXTRA-TOOLS] | Auto-synced on merge |
| `#274` | `bb1f219f` | fix(kit): harden tablegen, digitize, and wrapper_gate (A9-CORE-B3) | Auto-synced on merge |
| `#276` | `7368c0ab` | perf(tests): Wave 4 CI speedup (-O1 non-bench builds in carbon_1176_solver & dk_state_guard) | Auto-synced on merge |
| `#277` | `2ebf9b6e` | fix(kit): harden s1_gate, runner, inputs, and highway [A9-CORE-B4] | Auto-synced on merge |
| `#278` | `a6e69003` | perf(tests): Wave 5 CI speedup (-O1 non-bench builds in port_blocks, port_simd & m3a_dk_bridge) | Auto-synced on merge |
| `#279` | `365a4d21` | fix(kit): harden cache, dk/emit, and study (A9-CORE-B5) | Auto-synced on merge |
| `#280` | `bd68c6ea` | fix(kit): harden audit_netlist, bundle_runtime, gen_consts, and gmk [A9-CORE-B6] | Auto-synced on merge |
| `#281` | `d7ed1ec1` | fix(kit): A9-CORE-B7 harden admin, hph_check, and check_deck (MANIFEST:72,77,88) | Auto-synced on merge |
| `#282` | `fe40bf8c` | fix(gmk/core): harden run_cmd, dsp_stamp, build_cpp cache, and header helpers (A9-CORE-B8) | Auto-synced on merge |
| `#284` | `aeddcd42` | fix(gmk/audit): harden audit-diff/curve-check CLI and header helpers (A9-CORE-B9) | Auto-synced on merge |
| `#283` | `23e6f88a` | fix(kit): replace WP1 open-gap selftest no-op with real gmk check assertion (WP1-SELFTEST-OPEN-GAP) | Auto-synced on merge |
| `#285` | `dc16b2ea` | fix(dk_rt): enforce solveNonlinearStep convergence, kMaxIn before tblOn, and single clip sample count (A7.1) | Auto-synced on merge |
| `#286` | `dedba543` | feat(vdl): CARD-1 Phase 2A DAW-ready COMP and SAT DSP bases | Auto-synced on merge |
| `#287` | `941fb473` | feat(core): add LT1206 to built-in OPAMP1 (CARD-3) | Auto-synced on merge |
| `#288` | `4a70e44f` | fix(dk_rt): add div0/NaN guards in chanBias, gridCurrent, and InnerSteps (CARD-2) | Auto-synced on merge |

## 2. Open & Recently Closed PRs
- **Open Active:**
  - `PR #2` (`feat/v1-kit-and-vstripx` -> `main`) — **PROTECTED** integration PR (hold for final human approval after `S1`–`S14`).
- **Closed Obsolete:**
  - `PR #67` (superseded by `#95` & `#103`), `PR #69` (R&D extracted in `#91`/`#96`, branch preserved), `PR #78` (parked).

## 3. Verified `[AUDIT-GO]` R&D Branches & Automation Anchors
| Branch | HEAD SHA | Status | Harvest Target |
| :--- | :--- | :--- | :--- |
| `rd/carbon-vdlmu524` (`EC2`) | `834d438d` | **MERGED** via PR `#106` (`42694764`) | Closed |
| `rd/carbon-t7b-ci` (`EC3`) | `37a6f12d` | **MERGED** via PR `#102` (`7d4eed81`) | Closed |
| `rd/carbon-vstripx-stress` (`EC7`) | `164a9fe1` | **MERGED** via PR `#108` (`b61775c9`) | Closed (`S6a`) |
| `rd/carbon-vstrix-os` (`EC4`) | `21eb4a2e` | **MERGED** via PR `#111` (`73d63b62`) | Closed (`S6b`) |
| `rd/carbon-1176-hf-all` (`EC1+EC5`) | `01a09d3c` | **MERGED** (runtime) via PR `#118` (`ed0f568d`) | `S10` nonlinear `Q8` remaining |

- `.github/workflows/manifest.yml`: auto-rebuilds `gmk_dk_runtime.h` + `MANIFEST` on push touching `gearmodkit/kit/**`.
- `.github/workflows/ledger-sync.yml`: runs `python3 -I ops/scripts/sync_ledger.py --write` and `--check` on push to `feat/v1-kit-and-vstripx`.
