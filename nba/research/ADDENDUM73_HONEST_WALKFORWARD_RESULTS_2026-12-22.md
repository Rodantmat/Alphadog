# ADDENDUM 73 - HONEST WALK-FORWARD RESULTS (2026-12-22)

Status: CONSOLIDATION ONLY. Nothing here was re-computed; every number is copied from a fleet log, with its source tag. No production table, workflow or worker was touched. NOT CERTIFIED (see section 6).

SUPERSEDES: the in-sample / oracle numbers of ADDENDUM72_POOL_FINAL_CANDIDATES_2026-12-22.md (and the anchor numbers of ADDENDUM70/71). ADDENDUM72's table stays on file as the in-sample record; use this addendum for expectations.

## 0. How to read this document

Source tags (all files under nba/research/ unless a path is given):
- ONL-En = AGENT_ONLINE_LOG.md, "entry n" (entry 3 = round 2, entry 4 = round 3, entry 5 = round 4, entry 6 = round 5)
- ROI-En = AGENT_ROI_LOG.md, "Entry n"
- FAC-Rn = AGENT_FACTORS_LOG.md, probe 1 / FACTORS ROUND 2 / 3 / 4
- STR-R1..R5 = AGENT_STRUCTURE_LOG.md (Stage 1-2b = round 1), STR-R6 = same file "Round 6", STR-R7 = AGENT_STRUCTURE_LOG_R7.md "Round 7"
- COMP-E1..E5 = AGENT_COMPOSITION_LOG.md "entry n", COMP-E6 = AGENT_COMPOSITION_LOG_ENTRY6.md
- RANK-R1 (probes 1-4), RANK-R2 (Task 1-4), RANK-R3, RANK-R4, RANK-R5 = AGENT_RANKING_LOG.md
- EXT-R1..R5 = AGENT_EXTRA_LOG.md (ROUND 1 = first block; ROUND 2..5)
- HOOK = SLIPS_SCREEN_HOOKUP_MAP_2026-12-22.md (section number after it)
- BUILD = nba/final_slips_build.py (header "v3.6-hygiene" and code); WF-yml = .github/workflows/*.yml

Basis labels used in every table:
- IS = in-sample (qualification, T, RK or family chosen on the same days that are scored; ADDENDUM72 is IS and also oracle, see ONL-E4).
- WF = monthly walk-forward qualification (buckets re-qualified each month from earlier months only). T / RK / line types / structure family may still be in-sample picks; the log's own caveat is repeated in the Note column.
- WF-N = nested walk-forward (the choice of configuration is itself made on earlier months only).
- Void-adj = 3.5%/leg iid void model; "real voids" = voids measured from board legs without a game-log row.
Units: 1u per slip unless stated. Windows differ per agent (118 to 178 betting days; 26/27 is only about 54-55 days); ROI standard error per set is +-10 to +-15 points in every log, so differences below about 10 points are not distinguishable.

## 1. One-page summary by app (HONEST numbers; IS rows are marked and are not expectations)

Headline reading (RANK-R5 "Multiplicity", STR-R7, COMP-E6): after the reality-check bootstrap, honest expectation is about +5 to +10% ROI for the best Underdog families; RANK-R5 deflated estimates are UD2 rav ~ +4..+10 and UD4 ~ +8..+14. The owner target of ROI above 25-30% at 6-30 slips/day is NOT supported by any log (RANK-R5, STR-R6 Task 3, STR-R7 section 5, COMP-E5 section 4, COMP-E6 section 4, ROI-E5 Task 6).

### 1a. UNDERDOG

| Profile | Strategy | Slips/day | ROI 25/26 | ROI 26/27 | ROI overall | Losing days | Longest losing run | Max DD | Basis | Source and note |
|---|---|---|---|---|---|---|---|---|---|---|
| LIVE primary (builder UD4) | Flex 4 x3, T.545 RK4, key hre*MM, all UD line types, pooled n>=60 + 26/27 veto | 3.0 | +0.4 | +24.4 | +8.7 | 62% | 13d | 33.5u | WF, real voids, playoff days skipped | STR-R7 verdict table row "v3.5 4Fx3 T.545 RK4 ev (live A)" |
| same cell, other window | same | 2.9 | +7.0 | +9.8 | +7.9 [-10,+27] (det +9.6) | 67% | 8d | 40u | WF, void-adj | COMP-E6 overall handoff. Placeable-only (53 flag days, ud_line_flags) = -29.3 [-49,-7] at this cell (COMP-E6 section 3) |
| same cell, 118 test days | same | 2.84 | +3.8 | +11.4 | +7.0 | 64% | 9d | 22.8u | WF (w100), void-aware | ROI-E4 section 5 "live baseline, weak, CI incl 0" |
| LIVE shadow (builder UD2) | Standard 2 x3, T.54 RK5, key hre*MM | 3.00 | -15.6 | +12.2 | -2.9 | 52% | 7d | 39.0u | WF (w100), void-aware | ROI-E4 section 5 "live baseline NEGATIVE in WF". Also +1.8 (-0.2/+5.8), 55%, 8d, 36.7u (FAC-R3); +3.3 (-7.4/+22.2), 50%, 7.8d, 44.5u (STR-R2 verdict); tracker replay -4.0 +-13.7 over 45 days (EXT-R5 T5) |
| UDB (STR-R7 ADOPT) | Standard 2 x2 + Flex 4 x1, T.55, fill key sr, regular + lower_payout pools, independent pools | 3.0 | +11.2 | +32.7 | +18.7 | 52% | 5d | 23.0u | WF qual; set, T and line types chosen in-sample on the same 149 days | STR-R7 verdict table. "honest ~+11..+14" after an 8-point haircut (same row) |
| UDB, whole procedure nested | grid then top-10 by t-stat on prior months | 4.1 | +0.1 (Mar-Jun) | +25.1 (Jul-Dec) | +12.0 [+1.5,+22.6] | 56% | 4d | 14.0u | WF-N, 96 betting days | STR-R5 section 6 first row |
| UDC | Flex 4 x3, T.55 RK3, sr, regular + lower_payout | 2.9 | +2.9 | +35.2 | +13.0 | 58% | 7d | 32.7u | WF qual | STR-R7 verdict table |
| UD4 RK3 candidate | Flex 4 x3, T.545 RK3, all line types | 2.9 | +5.6 (6-T mean) | +30.0 (6-T mean) | +12.3 (6-T mean); the T.545 cell alone +17.5 [-1,+37] | 65% | 8d | 29-35u | WF qual; RK3 chosen after seeing the window | COMP-E6 section 1 and handoff table |
| UD4 evtr5 fill sort | Flex 4 x3, T.545 RK3, fill key hre*MM*exp(5(bl-.5)) | 3 (nominal) | +19.5 | +71.3 | +29.0 [+7,+52] | 59% | 9d | 36.8u | WF qual; RK3 and A=5 in-sample picks; flags excluded | ROI-E5 Task 1. Same key at the live RK4: +3.6 (+5.7/-3.2), 65%, 11d, 43.3u; live ev key at RK4: -1.6 (+7.0/-29.3), 69%, 15d, 50.4u |
| UD2 evtr5 fill sort | Standard 2 x3, T.54 RK5 | 3 (nominal) | +17.2 | +12.8 | +15.6 [0,+32] | 48% | 5d | 25.1u | WF qual; A in-sample | ROI-E5 Task 1 (ev key: +3.8, +1.8/+7.4) |
| UD2 rav fill key | rank by hd*mm, fill by rank-average of hand blend and prior-month bucket v (rav_hand_shr), regular + lower_payout, plateau T.54-.56 x RK3-5 | 2.8 | +18.0 | +28.9 | +20.8 [+6,+38] | 44% | 5d | 12u | IS for T/RK/constants; deflated estimate +4..+10 | RANK-R5 plateau table + "Multiplicity" |
| UD4 rav fill key | same key, Flex 4 | 2.5 | +18.8 | +57.1 | +24.9 [+5,+45] | 61% | 7d | 25u | IS for T/RK/constants; deflated estimate +8..+14 | RANK-R5 plateau table + "Multiplicity". Same table, live key rl: UD2 +12.4 [0,+29] (+9.1/+21.9), UD4 +11.8 [-5,+31] (+8.4/+28.1) |
| UD2 + UD4 rav, stakes 0.3/0.7 | both sets | 2.56 | +18.6 | +44.5 | +23.5 [+6,+41] | 58% | 7d | 20u | IS for T/RK/constants | RANK-R5 plateau table |

Reading: every Underdog row that uses the live key is single-digit to low-teens; rows above +20% are in-sample for T/RK/key constants and RANK-R5's own deflation puts them at +4..+14.

### 1b. PRIZEPICKS (regular lines only; goblin/demon never loaded)

| Profile | Strategy | Slips/day | ROI 25/26 | ROI 26/27 | ROI overall | Losing days | Longest losing run | Max DD | Basis | Source and note |
|---|---|---|---|---|---|---|---|---|---|---|
| LIVE shadow (builder PP5) | Flex 5 x3, T.55 RK5, key hre | 2.7 | +2.5 | +8.0 | +4.0 | 76% | 20d | 80.6u | WF, real voids, playoff days skipped | STR-R7 verdict table. Six smooth neighbours (ENS): +8.4 [-10,+28], H1 +7.1 / H2 +11.5, 65%, 10d, 42.4u. Nested: negative (STR-R7 section 2) |
| PP5 plateau (COMP) | Flex 5 x3, T.54-.55 x RK4-6, key ev (= hre for PP) | 2.9-3.0 | +4.2 (H1) | +37.2 (H2) | +14.9 (cells +4..+28) | 70-74% | 10-11d | 22-54u | WF qual, void-adj; region chosen in-sample; CI contains 0 in every plateau cell | COMP-E6 section 2 and handoff. H1 vs H2 correlation across cells -0.51, so no sub-cell can be called best |
| PP5 T.57 shadow-B | Flex 5 x3, T.57 RK5 | 1.5 | +24.0 | +0.9 | +18.3 | 64% | 15d | 23.5u | IS (T picked after 3 values), 104-118 days | STR-R7 verdict table |
| PP6 | Flex 6 x3, T.55 RK5 | 2.6 | +6.1 | +23.5 | +10.1 | 83% | 25d | 116.6u | WF qual; jackpot structure | STR-R7 verdict table (shadow only) |
| PP 2-4 pick | any | 3 | mixed | mixed | -6..+5 | 50-78% | | 56-91u | WF | STR-R7 verdict table: REJECT (2P and 3F structurally negative) |

### 1c. SLEEPER and FLIFF (payouts UNCONFIRMED; derived from the UD regular pool, PP Flex table as proxy)

| Profile | Strategy | Slips/day | ROI 25/26 | ROI 26/27 | ROI overall | Losing days | Longest losing run | Max DD | Basis | Source and note |
|---|---|---|---|---|---|---|---|---|---|---|
| LIVE shadow SL5 | Flex 5 x3, T.55 RK5 | 1.6 | n/a (no board) | +17.9 (33 days) | +17.9; boot90 [-38.6,+82.6]; break-even payout scale k* .85 | 67% | 8d | 12.9u | WF qual on UD history, 26/27 only | STR-R7 section 3 and verdict table |
| LIVE shadow FL5 | same | 1.7 | n/a | +17.2 (32 days) | +17.2; k* .85 | 66% | 7d | 12.3u | same | STR-R7 section 3 and verdict table |
| Contrary read A | SX5 proxy, Flex 5 | 2.6 (ns3) | | | -4.5 (ns3), -0.3 (ns6), -1.1 (ns10) | 66-70% | 8-12d | 34-95u | WF qual, void-adj | COMP-E5 section 4 and verdict: REJECT until real payouts |
| Contrary read B | live SL5 / FL5 rule, flat PP proxy | | | | SL5 -43.8, FL5 -28.5 (hre key, 45 test days) | | | | WF (w100) | ROI-E3 section 5 |
| Own-board read | weekly WF, PP-table proxy, 24 betting days | | | | Sleeper std -4.0, Fliff std +17.8 | | | | WF | STR-R5 section 6: SE above +-40 points, "no verdict" |

No log has a confirmed Sleeper or Fliff payout table; none of these rows counts as passing the owner two-season rule (the 25/26 season is not testable).

### 1d. BETR

None. No Betr board history exists (STR-R7 section 4); with Betr's measured pricing table and PP legs as a proxy, 5F/6F cells are -9..+5 and need every slip to contain at least one MORE leg (all-LESS discount). No slips.

### 1e. Portfolios (regular-season days, WF, real voids, exposure cap = player/leg/game per day across apps)

| Profile | Strategy | Slips/day | ROI 25/26 | ROI 26/27 | ROI overall | Losing days | Longest losing run | Max DD | Basis | Source and note |
|---|---|---|---|---|---|---|---|---|---|---|
| UDB alone | no cap | 3.0 | +11.2 | +32.7 | +18.7 | 52% | 5d | 23.0u | WF qual | STR-R7 section 5 |
| UDB + UDC | cap 3/2/6 | 3.0 | +0.8 | +45.1 | +15.8 | 49% | 5d | 28.4u | WF qual | STR-R7 section 5 |
| UDB + PP5 T.55 | cap 3/2/6 | 4.4 | +8.0 | +25.0 | +13.3 | 52% | 6d | 42.4u | WF qual | STR-R7 section 5 |
| UDB + PP5 T.57 | cap 3/2/6 | 3.2 | +11.5 | +29.8 | +17.3 | 50% | 4d | 15.5u | IS (T.57) | STR-R7 section 5 (shadow-B) |
| UDB, UDC, PP5, PP6, SL5, FL5 | cap 3/2/6 | 5.3 | +3.7 | +30.1 | +12.4 | 51% | 6d | 61.2u | mixed, SL/FL proxy | STR-R7 section 5: "do not stake (DD x3)" |
| Same six sets | no cap | 11.3 | +5.7 | +24.7 | +12.1 | 57% | 7d | 150.4u | mixed | STR-R7 section 5 |
| UD4x3 + PP5x3 (live design) | independent sets, PP T.54 RK4 | 5.7 | +4.5 | +27.2 | +12.0 [-4,+28] | 64% | 7d | 67u | WF qual, void-adj | COMP-E6 section 4 and handoff (T.545 PP cell +8.7; T.55 RK5 selected cell +17.9) |
| UD4x8 + UD2x8 + PP5x10 | independent sets | 21.6 | +1.5 | +13.9 | +5.4 (+4.7 at the other PP cell) | 54% | 8d | 180u | WF qual, void-adj | COMP-E6 handoff: "only at 0.2-0.3u stakes; +25% ROI unreachable" |

### 1f. ADDENDUM72 rows replaced by honest counterparts

| ADDENDUM72 row (IS, oracle) | ADD72 ROI (25/26, 26/27) | Honest counterpart | Honest ROI (25/26, 26/27) | Source |
|---|---|---|---|---|
| UD 2-pick Std x3 (T.54 RK5) | +17.8 (+11.1, +41.3), lose 37%, run 5d, DD 22u | WF baseline, same cell | +0.7 (-7.4, +22.7) [hre key]; +1.8 (-0.2, +5.8) [ev key], lose 55%, run 8d, DD 36.7u | RANK-R2 Task 1 (UD 2-pick line); FAC-R3 |
| UD 4-pick Flex x6 (T.535 RK4) | +19.4 (+11.7, +50.5), lose 58%, run 6d, DD 31u | WF baseline, same cell | -1.8 (-4.9, +7.5) [hre]; +8.7 (-0.2, +28.0) [ev], lose 57%, run 8d, DD 75.8u | RANK-R2 Task 1; FAC-R3 |
| UD 2x3 + 4x6 combined | +18.8 (+11.5, +47.0), 8.2/day | v3.4 pair .54/5 + .545/4, 5.8/day | +10.8 (+5.0, +25.8) rand-mean; det +12.2; lose 56%, DD 24u | RANK-R4 section 1 (shared-player table) |
| PP 5-pick Flex x6 (T.54 RK5) | +11.5 (+8.9, +21.2), lose 63%, DD 52.8u | WF baseline, same cell | -1.5 [hre] (RANK-R2); -0.1 (+0.2, -0.8), lose 72%, run 11d, DD 112u (FAC-R3); +1.0 (+1.9, -0.8), lose 65%, run 10.7d, DD 90.5u (STR-R2) | as listed |
| Sleeper/Fliff proxy Flex 5 x10 (T.53 RK7) | +13.2 (+12.0, +18.0) | see section 1c: sign disagrees across agents | -43.8 / -28.5 (ROI-E3), -4.5..-0.3 (COMP-E5), +17.9 / +17.2 on 33 / 32 days (STR-R7) | as listed |
| All apps | +14.6, 20.5/day, DD 130.5u | UD4x8 + UD2x8 + PP5x10, 21.6/day | +5.4, DD 180u | COMP-E6 handoff |
| ADD72 own caveat "qualification is in-sample" | | oracle gap measured: ROI restated -1.4 (UD pair), -1.5 (four sets), -2.6 (UD4), -3.5 (SL5), ~0 (UD2, PP5) | non-oracle no-re-check ROI: UD2 +18.3, UD4 +16.8, PP5 +11.5, SL5 +9.7 (still IS) | ONL-E4 section 1 |

Why ADDENDUM72 overstates (all from the logs): (1) qualification and T chosen on the scored days: RANK-R2 reports the in-sample hre baseline overstates the walk-forward one by about 15 points; STR-R2 "the larger problem is IS qualification itself"; (2) stored +19.4 depends on arbitrary DB row order, about +-5 points of luck, because 26% of top-4 UD legs per bucket-day tie on hit_rate_est (RANK-R2 reproduction note; FAC-R2 "any explicit ordering gives UD2x3 +15.0 instead of +17.8"); (3) oracle voids (ONL-E4); (4) postseason and unplaceable legs (section 2, rows 3 and 4).

## 2. Conflicts and resolutions

Status key: RESOLVED = a later round tested it directly and the logs agree; PARTIAL = a later round narrowed it but a disagreement or an untested step remains; UNRESOLVED = no round reconciles it.

| # | Conflict | Positions (source) | What reconciled it, and in which round | Status |
|---|---|---|---|---|
| 1 | Rank/fill key: hre vs hre*MM ("ev") | For hre: STR-R6 finding 2 (mean over 7 sets, real voids: hre +13.4, hre*mm +6.1, v3.5 builder key -0.8; "switch rank key to hre"); STR-R7 uses rank key hre throughout. For hre*MM: RANK-R3 ("hre without the multiplier loses everything", hd_hre_base -10.4 UD4F / -2.6 UD2P); RANK-R4 keeps K = hd*mm (tie share of K 8% UD vs 39% for F-fitted hre); ROI-E4 (stored hre -6.7 vs ev +7.0, paired -0.38 [-0.72,-0.08] worse); COMP-E4/E5 use ev/ev | RANK-R5 finding 3: structure's hre > hd*mm "is NOT reproduced": deterministic ties were an unlucky draw for hre; with random ties hre:sr rl ~ +15 = live. RANK-R5 table: stored hre UD2 +4.3 / UD4 +2.1, hd +5.9/+4.8, hre*mm +11.2/+12.2, hd:hand +10.5/+10.9. STR-R7 was NOT re-run on the live-computable key | PARTIAL. Ties explain the swing (RANK-R4 section 2, RANK-R5), but STR-R6/R7 numbers use stored research columns that RANK-R3 headline 1 and RANK-R5 finding 3 say are not live-reproducible (live hit_rate_est = layer D; live score_roi = unfitted hand blend; history = replay with fitted layers ON). STR-R7 section 2 describes its stored sr column as the "hand-blend score_roi", RANK-R3 says history carries the FITTED score_roi: the two descriptions are not reconciled in the logs |
| 2 | Primary UD set: UD2 vs UD4 | COMP-E4/E5/E6: UD4x3 primary, UD2 shadow in a separate pool (builder v3.5/v3.6 does this: UD4 0.7u live, UD2 0.3u shadow). RANK-R4: UD2 T.545 RK5 ADOPT (+17.7), UD4 only shadow at low stake, "UD4 is not honestly provable" (nested -9..+3). STR-R5/R6/R7: UD2 x2 + UD4 x1 (UDB) ADOPT at 0.3u; "UD4x3 alone at T.545/ev is the weakest option". ROI-E4: live-key UD2 -2.9 (25/26 -15.6) and live-key UD4 +7.0 are both weak; evtr positive for both. RANK-R5: UD2 and UD4 co-primary at 0.3u / 0.3-0.5u | No round ran the sets on one shared framing. Common ground that later rounds agree on: stake <= 0.3-0.5u (STR-R6 MC "recommend 0.3u per slip until live evidence"; RANK-R5 "not 0.7u"; STR-R7 UDB 0.3u) | UNRESOLVED as to which set leads. PARTIAL as to stake: builder v3.6 still stakes UD4 at 0.7u (BUILD header and STAKE dict) |
| 3 | Playoffs dropped in earlier engines | STR-R6 finding 1: STR rounds 2-5 silently dropped legs with no exact (pid,date) game-log team, which removed the Apr 14 - Jun 13 2026 playoffs; a faithful replay loses about 9 ROI points per set. RANK-R5 finding 1: earlier engines dropped them; a faithful replay loses 5-9 points per set. The composition, ROI, factors, online and extra logs do not state how postseason legs were handled | STR-R7 section 1: rule = skip playoff days AND keep playoff legs out of bucket stats (UD-B +18.7 vs naive +5.6; UD-C +13.0 vs +3.2; UD-A +8.7 vs +2.9; paired UD-B +4.9 [-0.1,+11.2], UD-C +7.2 [+0.8,+14.1]); UD playoff-day ROI -16..-28 in 3 of 3 sets (24-46 days). PP: no evidence either way (-4.0..+7.3 paired). 2027 calendar: regular season ends 2027-04-11, play-in 04-13..16, playoffs from 04-17 | RESOLVED as a rule; builder v3.6 does NOT implement it (not in the BUILD header). Irrelevant for live betting until mid-April 2027; composition/ROI numbers have an unknown playoff treatment (UNRESOLVED for those logs) |
| 4 | Prediction/hidden legs unplaceable; placeable-only universe | HOOK 0.4: on 12-21 final UD slips had prediction legs inside Flex (Kornet, Champagnie, Rollins, Dunn, Dieng, Sharpe). COMP-E6 section 3: 39% of the qualified UD pool is prediction or hidden; hidden legs win 74% at mult ~1.06 and inflate every UD number; flags exist only from 2026-10-20 (61 days, 53 graded), so 25/26 and Jan-Oct 2026 cannot be filtered; placeable UD4x3 loses 39% of its slips (145 -> 89) and -29.3 at the v3.5 cell. RANK-R5 finding 2: dropping flagged legs removes the 26/27 edge of all-line-type sets (UD2 live all +20.5 -> +0.1); regular + lower_payout is robust. ROI-E5 Task 6: ev excl +4.5 vs no-excl +8.6, evtr5 +12.6 vs +14.2 | BUILD v3.6 hygiene 1 drops flagged legs BEFORE ranking. COMP-E6, ROI-E5 and RANK-R5 simulated dropping AFTER rank slicing (COMP-E6 calls that "as builder v3.6"; the BUILD header says "BEFORE ranking (ranks are among placeable legs)"). Whether Prediction legs are placeable in UD Standard/Power: COMP-E6 section 3 "unverified"; HOOK 0.4 cites owner 2026-11-14 "Power/Standard only"; BUILD removes them in all structures (hygiene 1) | PARTIAL. The research-vs-builder timing mismatch (after vs before ranking) has not been tested; research numbers on the placeable-only universe cover 53 days only |
| 5 | Leak in round-2 trailing | ROI-E2 trailing used the "last 10 ROWS", which leaks same-day rows of other lines; STR-R2: sort key v leaks (round-1 PP leads +27.3 / +18.4 were leakage, honest ~0); FAC-R3: fav3 sign bug contaminates the S3 composite; RANK-R2: round-1 PP "+15.8% blend" was whole-board and did not survive the pool WF | ROI-E3 correction (a): daily definition gives UD2 tr +9.6 / evtr +12.9 vs leaky +22.3 / +24.6; "round-2 UD2 +26.2% overstated by ~13 pts". ROI-E5 evtr5 key is leak-free (previous 10 board-days, strict less-than) and beats 20 placebos. FAC-R4: S3 invalid, S1/S2 unaffected. Different trailing definitions explain "tr negative on PP" (ROI-E3) vs trWinW (RANK): not comparable (ROI-E3 section 4) | RESOLVED. RANK-R5 finding 3 (evtr as rank+fill negative: UD2 -3.8, UD4 -5.3) vs ROI-E5 (evtr5 as fill sort positive, +0.19 u/day, P .15-.22; as rank key -0.18): consistent, because ROI-E5 tested rank-key use and rejected it. Evidence for evtr5 as a fill key is still not significant |
| 6 | Qualification rule | Owner rule "both seasons >= T" vs pooled n>=60 + 26/27 veto vs plain expanding window | COMP-E5 section 1: "rollboth" is 4-10 points worse out of sample in every structure; pooled + veto vs no veto is a statistical tie (dU <= 0.09 u/day); RANK-R3: both-seasons rule worst of 3; RANK-R4: nested rule choice does not beat B60 | RESOLVED: builder uses pooled + veto (BUILD qualify()) |
| 7 | Threshold T | STR-R5: plain T.55 (reject .54; LCB/EB do not help). RANK-R4: plateau, UD2 centre .545 RK5, UD4/PP5 keep rising to .56-.57. COMP: T.545 UD4 | RANK-R5: plateau T.54-.56 x RK3-5, centre .55; T.535 negative in 25/26. STR-R5: realised leg value = 0.30 + 0.39 x prior-v (bucket value shrunk ~60%), no cliff at .55 | PARTIAL. Builder v3.6 still T.545 (UD4), .54 (UD2), .55 (PP5, SL5, FL5) |
| 8 | Rank depth RK3 vs RK4 (UD4) | COMP-E6 section 1 (six-T mean +11.8..+12.3 vs +4..+8, paired +0.21 u/day [+0.05,+0.38] on reg+lower); ROI-E5 Task 6 (+0.295 u/day, P .006, 5/5 cells); STR-R7 UDC uses RK3. RANK-R5: plateau RK3-5, chose RK4 | ROI-E5 and COMP-E6 both flag the RK3 look as post hoc on the same window (4 RK levels x 5 T) | UNRESOLVED (three agents lean RK3, all post hoc; RK3 shadow-first is the common recommendation) |
| 9 | UD line types | STR-R5 section 3: regular + lower_payout best (+19.1 vs all +17.5), higher_payout rejects; COMP-E6: all vs reg+lower similar, higher_payout dilutes shallow ranks; RANK-R3 section 5: higher_payout and lower_payout standalone pools rejected; RANK-R5: rl only | Agreement on excluding higher_payout (STR-R5, RANK-R3, RANK-R5, COMP-E6); STR-R6 task 2: finer pocket cuts not supported | RESOLVED in research; builder v3.6 still passes all UD line types (BUILD SETS lts None for UD4 and UD2) |
| 10 | Fill key family | STR-R6: rav_sr_shr / rav_ev_shr (+17..+19 marginals, constants in-sample, nested +16.8). RANK-R5: rav_hand_shr "only robust gain", flat across T/RK. ROI-E5: evtr5. COMP-E5/E6: ev/ev, fitted sr would add ~+5 pts but is not live | None has a held-out test. STR-R6 caveat: "rav keys use the .4/.3 shrinkage constants from r5's diagnostic on the same data"; STR-R6 next 5 asks for a Jan-Jun fit tested Jul-Dec | UNRESOLVED |
| 11 | PP5: live small stake or shadow | COMP-E6: go live at 0.4u (33/35 neighbouring cells positive, plateau +14.9, CI includes 0). STR-R7: shadow only (+4.0, ENS +8.4 [-10,+28], nested negative, 76% losing days, run 20, DD 80.6u); promote only after 60 graded live days with ROI > 0. RANK-R4: shadow only, nested +6. ROI-E5: +14.3 16-cell mean | Owner decision (section 4). Builder v3.6 keeps PP5 SHADOW at 0.4u staked-in-note only | UNRESOLVED |
| 12 | Sleeper/Fliff sign | +17.9 / +17.2 (STR-R7) vs -4.5..-0.3 (COMP-E5) vs -43.8 / -28.5 (ROI-E3) | Differences: STR-R7 uses 32-45 days of 26/27 with own-board existence; COMP-E5 and ROI-E3 use different pools, windows and flat PP proxy. No confirmed payout table | UNRESOLVED (needs the real Flex table and 60+ own-board graded days) |
| 13 | Oracle vs real voids and re-check value | EXT-R1: backtest overstated ~3.0-3.5 pts at the post-injury void rate, re-check worth +2.4 (UD4 slip, 4.4% void) to +5.3; ONL-E3: +1.2..+2.2. ONL-E4: real exposure 2.0-2.9% per leg (not 3.5%); re-check +0.2 only, CIs span 0. STR-R6 task 5: 3.0-3.3% in qualified pools, 3.5% iid is "about right" | EXT-R4/R5: 93-95% of pool voids were already Out/Doubtful when the board was built, so the first re-check after the build removes most void exposure; value stated as hygiene, no ROI claim | RESOLVED as policy (ADOPT hygiene, no ROI claim) |
| 14 | Live score_roi vs researched score_roi (flags off) | RANK-R3 headline 1: live board uses the OLD hand blend, history the fitted one | RANK-R4: builder is self-consistent with flags OFF, keyed on hit_rate_d x mult; turning ROI_F_FIT on gives MISMATCH_F (worst in 5 of 5 cells); "do NOT turn the flags on for the builder's sake" | RESOLVED for the builder; owner's pending production swap should pin the builder to hit_rate_d (RANK-R4 verdict table) |
| 15 | Leakage of stored hre / score_roi (retro-rebuild on 12-16) | RANK-R3: layer fits CERTIFIED as-of (48 cells reproduced to 0.000). ROI-E3: not provably point-in-time. ROI-E4/E5: PIT audit shows no leakage (calibration slope 0.6, over-confident; 0/3000 legs used same-day rows). RANK-R2 task 4 and COMP-E5/E6: replay-freeze test still open | Evidence points to no leak, but the decisive test (replay 5 days with maps frozen, owner's replay env) has not been run | PARTIAL |
| 16 | Slips/day and volume | COMP-E5: +20% at 3-5 slips/day, ~+8% at 20+. STR-R6 task 3: +19 at 3/day, +16 at 6/day, +8..+11 at 9-15, ~0 beyond 20. STR-R7 section 5: +19 -> +12 as 3 -> 11 slips/day, DD 23u -> 150u | All agree: the pools saturate (UD4 7-8, UD2 8, PP5 6-10 per day) and marginal slips beyond ~4 per set earn ~0..+2% | RESOLVED |
| 17 | Cross-app exposure caps | COMP-E6 section 5: player cap 3 across apps and game cap 8 legs/day are neutral insurance; tighter caps cost 0.15-1.0 u/day. STR-R7: cap 3/2/6 rejects 700-1,000 of 1,910 slips, ROI ~same, DD lower | Compatible | RESOLVED (adopt as insurance, not optimisation) |
| 18 | Factor / minutes / referee / injury signals | FAC-R4 S1 (demote Under at total > 232.5) +12.6 on UD2 only, -5.1 on UD4, best-of-grid placebo p90 +12.0; ONL-E6 minutes veto and consensus veto; ROI-E5 absence/minutes layers | FAC-R4 handoff: no change to the builder; ONL-E6 handoff: add NO veto today; ROI-E5: "no layer beats evtr5 alone" | RESOLVED as REJECT / SHADOW-LOG; UD2 consensus veto p<.52 is the one pre-registered candidate (ONL-E6) |

## 3. What is live now (read from the repo on 2026-12-22)

Builder: nba/final_slips_build.py, header "FINAL SLIPS BUILDER v3.6-hygiene (base v3.5, repo sha 5cdb890)"; the file read for this document has blob sha 19f04bb7. Writes only nba_score.final_slips; first snapshot per (game_date, app, cand) wins; grades from nba_stats.player_game_log.

| Set | App | Structure | T | RK | Stake (u/slip) | Status | Note (BUILD) |
|---|---|---|---|---|---|---|---|
| UD4 | underdog | Flex 4 x3/day | .545 | 4 | 0.7 | PRIMARY (live) | all line types |
| UD2 | underdog | Standard 2 x3/day | .54 | 5 | 0.3 | SHADOW | separate pool; stacking it before UD4 drops UD4 to ~-4% (BUILD comment) |
| PP5 | prizepicks | Flex 5 x3/day | .55 | 5 | 0.4 | SHADOW | regular + standard lines only |
| SL5 | sleeper | Flex 5 x3/day | .55 | 5 | 0.6 | SHADOW | pool from UD regular legs on the Sleeper board; Flex pricing UNCONFIRMED (PP table proxy 10 / 2 / 0.4) |
| FL5 | fliff | same as SL5 | .55 | 5 | 0.6 | SHADOW | UNCONFIRMED |
| Betr | - | none | | | | none | no composition positive in both seasons |

- Pool and fill: bucket (side, prop, line_type, rank-in-day by K <= RK), K = hit_rate x MM (UD) or hit_rate (others); qualifies on pooled n >= 60 and v >= T over 2025-26 + 2026-27 with veto when 2026-27 n >= 15 has v < T; recomputed from nba_research.legs_graded at every build. Fill key sr = hre*MM (UD) / hre; distinct player and team inside a slip, player cap 2 per day, any two slips of an app share at most 1 player. Payout tables in code: UD Standard 2 = 3.5x; UD Flex 4 = 7.2x / 3 = 1.5x; PP, SL, FL Flex 5 = 10x / 4 = 2x / 3 = 0.4x.
- Shadow flags: payout_note prefix "SHADOW/" for UD2, PP5, SL5, FL5; "UNCONFIRMED Flex pricing (PP table proxy)" for Sleeper/Fliff; "BACKFILL/" for forced or non-today runs.
- Hygiene v3.6 (no change to thresholds, keys, sets or stakes): (1) UD legs with prediction_market or hide on the latest nba_market.ud_line_flags row for (normalised player, base market, line) are removed before ranking, (2) every leg stores player, tier, factor, line_type (never null), event_id, (3) date guard: target = today PT, board built the same PT date, same-slate injury snapshot within 3 h before the board, otherwise skip unless FORCE=1, (4) PP legs must be regular AND standard in the newest pp_board_row run, (5) MODE=selfcheck audit. Env: MODE, DATE, MAXAGEH=6, FORCE, DRY, INJLAGH=3.
- Builder triggers (WF-yml nba-final-slips.yml): cron 22:20 UTC snapshot, 15:05 UTC grade. Adaptive trigger (nba-final-slips-adaptive.yml): fires on completion of "NBA P3 Afternoon Light"; the gate (nba/research_x_adaptive.py) runs the existing builder in MODE=snapshot only if the slate is an early-tip slate (first tip within EARLY_N = 110 min) or the 22:20 UTC slot has passed with no builder rows; refuses when UD2_/UD4_/PP5_/SL5_/FL5_ rows already exist for the date; the 22:20 cron stays as the fallback; manual TEST=1 runs DRY=1 FORCE=1. Reason (EXT-R5 T1): 18 of 65 slates since 10-20 (about 28%) tip before 22:20 UTC. The Extra log ends at round 5; no log entry records a live firing of the adaptive trigger or of the health workflow (round 6 workflows have headers only).
- Re-check (WF-yml nba-final-recheck.yml, nba/final_slips_recheck.py v2): crons 22:00, 22:30, 23:00, 23:30, 00:00, 00:30 UTC (AUTO=1 decides per slip from the first tip of its legs' games: T-120 if 75-150 min, T-60 if 45-75, T-30 if 8-45; once per label; slips with no tips left are no-ops), plus 15:35 UTC for the tracker and the board snapshot. Rule: Out/Doubtful replaced from the same qualified pool (distinct player/team, cap 2, share <= 1, current line and mult); Questionable: T-120 info only, T-60 replace only if a non-Q candidate within .01 hre exists, T-30 keep; no replacement keeps the leg with a void_risk flag. Adds columns legs_orig and recheck to final_slips. grade() verified on an 85-cell payout grid with 0 mismatches; two guards (min=0 row treated as DNP; incomplete game-log day) flagged and NOT applied (EXT-R5 T2). Cost estimate ~300 billed minutes per month in season (EXT-R5).
- Status feed (WF-yml nba-online-status.yml, nba/research_online_status.py): insert-only into nba_research.x_online_status (ESPN scoreboard lines and ESPN injuries); self-gated (writes only if a not-yet-started game tips within 150 min); cron 21:35, 22:05, 22:35, 23:35 UTC daily, weekend 15:20 / 16:20 / 17:20, plus 12-25, 01-01 and 01-18 afternoons; estimated 150-200 billed minutes per month (ONL-E5). Companion tables: nba_research.x_online_inj (official injury-report PDF backfill, ONL-E6), x_board_hourly (EXT-R5 T3), x_tracker (CUSUM replay vs live, EXT-R5 T5), x_extra_health (health workflow 15:50 and 23:20 UTC).
- Not live: every fleet recommendation in this document that is not in the list above (playoff skip, regular + lower_payout, RK3, evtr5 or rav fill key, stake cut, exposure caps).

## 4. Open items and owner decisions

Decision table (all options with their numbers first, per owner preference; none is chosen here). ROI = honest column from section 1.

| Decision | Option | Numbers (source) |
|---|---|---|
| UD structure for v3.7 | A. keep v3.6 (UD4 x3 live, UD2 x3 shadow) | UD4 +8.7 [STR-R7] / +7.9 [-10,+27] [COMP-E6]; UD2 -2.9 [ROI-E4]; DD 33.5-40u at 1u |
| | B. UDB: Standard 2 x2 + Flex 4 x1, T.55, regular + lower_payout | +18.7 (+11.2/+32.7), 52%, run 5d, DD 23.0u [STR-R7]; honest ~+11..+14; nested +12.0 [+1.5,+22.6] [STR-R5] |
| | C. UD4 RK3 shadow-first, key and T as v3.6 | 6-T mean +12.3, T.545 +17.5 [COMP-E6]; post hoc RK pick |
| | D. UD2 + UD4 with rav fill key, 0.3 / 0.7 | +23.5 [+6,+41] IS; deflated +4..+14 [RANK-R5] |
| UD stake per slip | 0.7 (live UD4) / 0.5 / 0.3 | max DD median / p95 at hc8, 100 days: 0.3u 8.9/17.3 (B), 0.5u 14.8/28.8, 0.7u 20.7/40.3; P(final<0) 23% [STR-R6 MC]; UDB 0.3u honest p95 DD 16u, 0.5u 27u [STR-R7] |
| PP5 | shadow (0.4u in note only) | +4.0, DD 80.6u, nested negative [STR-R7] |
| | live 0.4u | plateau +14.9, MC180 P(profit) 75-85% for UD4x3+PP5x3 [COMP-E6] |
| | T.57 shadow-B | +18.3 IS, 1.5/day, DD 23.5u [STR-R7] |
| Prediction legs in UD Standard/Power | exclude everywhere (v3.6) vs only hidden | UD2 15-cell +9.4 (both excluded) vs +1.3 (hidden only, -0.27 u/day) on 53 days [COMP-E6 section 3] |
| Early-tip slates | adaptive trigger (in repo) | 28% of slates tip before 22:20 UTC [EXT-R5] |
| Sleeper / Fliff | keep shadow | k* .85: real payouts more than ~13-15% below the PP-table scale make the average 5F cell negative [STR-R7 section 3] |

Open items (owner or fleet; none done by this document):
1. Confirm Sleeper and Fliff 5-pick Flex tables (screenshot with all tiers) and build the app-side mapping per the owner rule; then 60+ own-board graded days (STR-R5 section 6, STR-R7 next 3).
2. Betr board history (harvester blocked by Turnstile, BETR_BUILD_STATE.md per STR-R7); test forced 1-MORE slips afterwards.
3. Decide whether Prediction legs are placeable in UD Standard/Power (COMP-E6 next 3).
4. Replay-freeze leakage test (owner replay env; RANK-R2 Task 4, COMP-E6 next 5).
5. Research-vs-builder mismatch: re-run the placeable-only evaluation with flags dropped BEFORE ranking, as the builder does (section 2 row 4).
6. Re-run STR-R6/R7 (rank key hre, fill key sr, rav constants) on the live-computable keys, and a held-out test of the rav constants (fit Jan-Jun, test Jul-Dec; STR-R6 next 5).
7. Patch decisions for v3.7 (section 5): playoff rule, regular + lower_payout, T/RK, stakes, exposure caps (player cap 3, game cap 8; COMP-E6 section 5).
8. EXT-R5 flags: builder cron vs early-tip slates (adaptive trigger now covers it), grade() guards (min=0 row, incomplete game log) not applied, extra UD/PP board pull at T-45 (label window2 ~23:15 UTC) not requested; 9% of UD regular pool legs have a different or no line 20 minutes before tip (EXT-R5 T3) and are not re-checked.
9. Keep ROI_SCORE_FIT / ROI_F_FIT OFF for the builder, or pin the builder to hit_rate_d if the owner's production swap proceeds (RANK-R4).
10. Pre-registered forward rules to keep logging: UD2 consensus veto (equal-line consensus side p < .52; adopt only on days after 2026-12-22, n >= 60 days, paired delta >= 0 in both calendar halves, 90% CI excluding 0, <= 2/20 placebos; reject if the first 30 days show delta < 0; ONL-E6 handoff 3); role-demoted Over veto (ONL-E4 section 3; decision rule frozen there); shadow-log fields dm_pre, cons_side_p, fresh_star_tm_out, relative line (ONL-E6 handoff 2).
11. Owner target of ROI above 25-30% at 6-30 slips/day: not supported (section 1 headline); owner may wish to restate the target.

## 5. Timeline estimates

Items marked ESTIMATE are this addendum's own arithmetic or judgement (no fleet log gives the figure); everything else is a log figure. Dates are calendar dates; betting-day counts will run later where a slate is missing.

| Item | Estimate | Basis |
|---|---|---|
| Fleet round (rounds 6 and 7 agents still reporting) | open; the logs read end at COMP-E6, ROI-E5, RANK-R5, STR-R7, FAC-R4, ONL-E6 and EXT-R5 | no end time recorded |
| Builder v3.7 (after the fleet round and the section 4 decisions) | ESTIMATE: about 3-4 h code and selfcheck for the items in section 4 point 7, one DRY=1 day, then shadow first | scope from RANK-R5 recommendation, STR-R7 builder rule, COMP-E6 next 1, ROI-E5 spec; shadow length 2-3 weeks (ROI-E5) to 4+ weeks (ROI-E4 handoff) |
| Slips-screen hookup (option B: additive read path behind a switch, view nba_score.final_slips_screen, no writes to live tables) | about 14 h total; UD-only first cut about 8 h: writer fixes 3.5 h, view + mapping SQL + dry assertions 2 h, slips.js read path + fingerprint + snapshot mode 3 h, PP quote feed 1.5 h, grading mapping check 1 h, Chrome test pass 3 h | HOOK section 9. v3.6 already covers writer-fix items 1-3 of HOOK section 7 (leg fields, prediction/hide filter, date guard); if the 3.5 h block is dropped the remaining total is about 10.5 h (ESTIMATE, arithmetic). Sleeper/Fliff/Betr stay shadow until payouts are certified; test in the owner's real Chrome, not a sandbox |
| First graded final_slips | 2026-12-23 15:05 UTC | EXT-R5 T5 |
| Tracker (CUSUM) first informative read | about 30 graded days per set: about 2027-01-22 at the earliest | EXT-R5 verdict; date = 12-23 + 30 days (ESTIMATE) |
| UD2 consensus veto, first 30-day look | about 2027-01-21 | ONL-E6 handoff 3; date = 12-22 + 30 days |
| Sleeper / Fliff first walk-forward read (30-day eval) | about 2027-01-20 (45-day eval about 2027-02-10); needs confirmed payouts | STR-R5 section 6, STR-R7 next 3 |
| UD2 consensus veto adoption test (n >= 60 days) and PP5 promotion test (60 graded live days, ROI > 0) | about 2027-02-20 / 2027-02-21 | ONL-E6 handoff 3; STR-R7 section 2; dates = start + 60 calendar days (ESTIMATE) |
| Role-demoted Over veto (75-100 days on the candidate pool) | about 2027-03-07 to 2027-04-01 | ONL-E4 section 3; dates ESTIMATE |
| Placeable UD4 confirmation (about 120 more days beyond the 53 flag days) | about 2027-04-21, i.e. at or after the end of the regular season (2027-04-11) | COMP-E6 next 2; date ESTIMATE |
| Playoff-rule re-check | after the 2027 playoffs (play-in 04-13..16, playoffs from 04-17) | STR-R7 section 1 |

## 6. Cross-cutting caveats (apply to every number above)

- Window: about 149 to 178 betting days; the 26/27 part is about 54-55 days (Oct-Dec only for most engines); ROI SE +-10 to +-15 points per set (all logs).
- Multiplicity: RANK-R5 reality check over ~80 key x set x line-type families: null max ROI mean +16.5, p95 +32.0; no single cell significant. About 20 ranker variants x 3 T x 3 structures (RANK-R2), ~25 variants x 3 warm-ups (ROI-E4), ~150 slip-level trailing variants (RANK-R5) were tried.
- The 26/27 UD edge is partly a multiplier regime: higher_payout mean mult 1.896 (25/26) vs 3.013 (26/27); normalising removes 1/3 to 1/2 of UD2's 26/27 gain (RANK-R4 headline 4). Trust the 25/26 column as the stable check.
- board_roi and legs_graded were rebuilt retroactively on 2026-12-16 for all history (ROI-E3 section 0 item b; RANK-R2 Task 4); no evidence of leakage but the freeze test is open (section 2 row 15). Stored hit_rate_est is overconfident by ~2 points in the top decile of UD regular lines on points / pra / pts_reb (RANK-R2 Task 3).
- Void model: iid 3.5% per leg vs measured 2.0-3.6% (ONL-E4, STR-R6 task 5); the effect on ROI is 2-8 points.
- Sleeper, Fliff and Betr payouts are unconfirmed in every log; PP goblin/demon never offered (STR-R7 section 2: goblin .4907 and demon .4995 leg value, no leg-level edge).

## 7. Files read for this document (blob shas at read time)

AGENT_ONLINE_LOG.md 240be7b0; AGENT_ROI_LOG.md 36fed2e3; AGENT_FACTORS_LOG.md de62bfd3; AGENT_STRUCTURE_LOG.md dde5f13e; AGENT_STRUCTURE_LOG_R7.md f75ad425; AGENT_COMPOSITION_LOG.md c9d73e31; AGENT_COMPOSITION_LOG_ENTRY6.md dd08b0d4; AGENT_RANKING_LOG.md 168922dc; AGENT_EXTRA_LOG.md 20708589; ADDENDUM72 9c3e6188; SLIPS_SCREEN_HOOKUP_MAP_2026-12-22.md 7d678a3a; nba/final_slips_build.py 19f04bb7; .github/workflows nba-final-slips.yml 3632329e, nba-final-recheck.yml ef55625e, nba-online-status.yml 8a4d02fa, nba-final-slips-adaptive.yml 5be08a87, nba-final-health.yml cc093043. Also read: ADDENDUM70 15686f7d, ADDENDUM71 c862488b, NBA_SLIPS_MASTER_PLAN_STATUS_2026-12-19.md 73227a67 (updated in the same change).
