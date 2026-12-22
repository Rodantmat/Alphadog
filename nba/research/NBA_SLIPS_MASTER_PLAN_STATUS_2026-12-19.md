# MASTER PLAN STATUS AND TIME ESTIMATES (updated 2026-12-19 ~13:27 Bogota; companion to NBA_SLIPS_MASTER_PLAN_2026-12-17.md)
Owner 13:08 Bogota: "Realign... data-grounded Phase 3 and Phase 4. Keep going" - Phase 4 started; Phase 3 stays open in parallel (index: ADDENDUM49).

| Phase | Status | Remaining estimate |
|---|---|---|
| 0 Foundation | done | - |
| 1A Rankings | done (allb grid 216 stacks/app; RC) | - |
| 1B Trailings | done (laygrid 720 stacks, RC) | - |
| 2 Layering | done on stored data (RC p 0.82: nothing) | - |
| 3 Signals | exhaustive on stored data (ADDENDUM49); injury snapshots not stored (proposal d) | parallel passes as new data/ideas appear |
| 4 Composition | IN PROGRESS: pool and all-pairs grids UD/PP and derived apps (A50-51), Flex 3 triples (A52), gates (A53). Lead: UD Under rebounds + Over points (+ Over rebounds Flex 3) | ~2 h: quads/Flex 4, PP and derived structures, walk-forward, overlap rule, other anchors |
| 5 Structure | partially covered (Standard 2 / Flex 3 / Power 3 grids) | ~2 h |
| 6 Gates | RC/SPA, bootstrap CI, drawdown, monthly in place (A53) | ~1.5 h |
| 7 Final candidates + election | after owner | - |

Finding to date: nothing passes the multiple-testing certification (best p_RC 0.12-0.18, UD pair). Leads: UD pair Standard 2 (+27.0% over 339 days, DD 19.5u) and Flex 3 with Over rebounds (+16.6%, DD 12.4u). PP: nothing (p 0.99).

---

## UPDATE 2026-12-22 (progress 12-21 / 12-22; appended, nothing above was changed)
Companion: nba/research/ADDENDUM73_HONEST_WALKFORWARD_RESULTS_2026-12-22.md (consolidated honest walk-forward numbers, conflicts, what is live, open items, timeline). It supersedes the in-sample / oracle numbers of ADDENDUM72_POOL_FINAL_CANDIDATES_2026-12-22.md. Every figure below is taken from a fleet log; source tags are defined in ADDENDUM73 section 0.

| Phase | Status on 2026-12-22 | Remaining |
|---|---|---|
| 4 Composition | ran through composition entry 6 (AGENT_COMPOSITION_LOG.md entries 1-5, AGENT_COMPOSITION_LOG_ENTRY6.md). Honest UD4x3 at the deployed cell +7.9 [-10,+27] void-adjusted (+9.6 deterministic); RK3 candidate 6-T mean +12.3; PP5x3 plateau +14.9 (CI includes 0); UD4x3 + PP5x3 5.7/day +12.0, DD 67u | RK3 shadow, placeable-only tracking, PP5 payout confirmation |
| 5 Structure | ran through round 7 (AGENT_STRUCTURE_LOG.md, AGENT_STRUCTURE_LOG_R7.md). UDB (Standard 2 x2 + Flex 4 x1, T.55, regular + lower_payout) +18.7 (25/26 +11.2, 26/27 +32.7), 3.0/day, DD 23.0u, honest ~+11..+14; playoff rule found (+5.8..+13.1 ROI points for UD) | owner choice of UD structure; builder v3.7 |
| 6 Gates | multiplicity: reality-check null max ROI mean +16.5, p95 +32.0 (AGENT_RANKING_LOG.md round 5); deflated UD2 +4..+10, UD4 +8..+14; owner target above 25-30% ROI not supported in any log | none |
| 7 Final candidates + election | owner elected 2026-12-22 (nba-final-slips.yml; builder header "owner 2026-12-22: wire the final candidates; rule: positive in 2025-26 AND 2026-27"). Builder nba/final_slips_build.py is v3.6-hygiene: UD4 Flex 4 x3 live at 0.7u; UD2, PP5, SL5, FL5 shadow at 0.3 / 0.4 / 0.6 / 0.6u; Betr none | v3.7 after the fleet round and owner decisions |

Additional 12-21 / 12-22 deliverables (all additive; no production table other than nba_score.final_slips, nba_research and the new x_ tables was written, per the logs):
- Late re-check (nba/final_slips_recheck.py v2, nba-final-recheck.yml, cron 22:00-00:30 UTC per slip first tip), grade() verified on an 85-cell payout grid with 0 mismatches; tracker x_tracker (CUSUM) rebuilt daily at 15:35 UTC; first graded final_slips row expected 12-23 15:05 UTC (AGENT_EXTRA_LOG.md round 5).
- Status feed nba_research.x_online_status (nba-online-status.yml, self-gated) and injury-report backfill x_online_inj (AGENT_ONLINE_LOG.md entries 5 and 6).
- Adaptive builder trigger nba-final-slips-adaptive.yml (early-tip slates, event-driven after P3) and health workflow nba-final-health.yml (workflow headers; no log entry records a live firing yet).
- Builder v3.6 hygiene: unplaceable UD legs (prediction_market / hide) removed before ranking, full leg fields, date guard, PP regular + standard only, selfcheck mode.
- SLIPS_SCREEN_HOOKUP_MAP_2026-12-22.md: the Slips screen does not read final_slips; recommended path is an additive view plus a flagged read path in slips.js, about 14 h (about 8 h UD-only); real-Chrome test required.

Open items carried forward (details and numbers in ADDENDUM73 sections 2, 4, 5): UD primary set and stake (builder still 0.7u on UD4 while three agents recommend 0.3-0.5u); hre vs hre*MM key and live-reproducible keys; research-vs-builder timing of the prediction/hide filter (after vs before ranking); playoff rule not yet in the builder; PP5 shadow vs 0.4u live; Sleeper/Fliff real payout tables (re-test about 2027-01-20); Betr board history; replay-freeze leakage test; slips-screen hookup.
Timeline estimates (ESTIMATE where not a log figure): builder v3.7 about 3-4 h plus 2-4 weeks shadow; slips-screen hookup about 14 h (HOOK section 9); tracker first informative read about 2027-01-22; PP5 promotion test about 2027-02-21; placeable-UD4 confirmation about 2027-04-21.
