# X2 - PRIOR SLIP-STRATEGY WORK INDEX (built 2026-12-23, read-only)

Purpose: the new study retests nothing blindly and loses nothing.

## 0. How to read
- Apps: PP PrizePicks, UD Underdog, SL Sleeper, FL Fliff, BT Betr. Seasons: 24/25, 25/26, 26/27 (A = opening..Nov 8, B = Nov 9+).
- **Data flags:** H = ranked, gated or bucket-qualified by rebuilt model columns (hit_rate_est/hre, hit_rate_d, hit_prob, score_certified, roi, roi_floor, score_roi, or keys built on them: K, sr, ev, rav). E = UD 24/25 flat multipliers used as regular ("EQUIV"). L = UD lower_payout rows (mispriced, see below). G = modelled PP goblin/demon multipliers. M = modelled SL/FL history prices. OM = other model (older final_hp, or the Nov "honest blend").
- **Indep** = independent of rebuilt scores (the dependency flag). "Y" does not mean clean: the leg universe is still the rebuilt/back board (includes close-snapshot-only rows; DNP legs absent), and E/L/G/M price caveats still apply.
- Leak status (SEASON_BAR_P5_LEAKAGE.md): no post-game results found reaching the probability chain (trace, not a recompute); but rebuilt values differ from what was known before tip, lines include close-only rows, design choices are hindsight; clean pre-tip values exist only from 12-17.
- UD lower_payout: discounted lines stored at the standard 1.7857 (7.9% of rows 26/27 to Nov 8, 25.8% Nov 9-Dec 9, 17.3% Dec 10-16, 0.1% Dec 17-21); none of the affected ones are in the window snapshot.
- **Nothing is certified anywhere** (X2_MISSION_LOG section 5): the "passing" tables in SEASON_BAR_P1/P2/P3 and FINAL_CANDIDATES_2026-12-22 are unconfirmed.
- Flat single-leg ROI (X2 verified): PP regular -10.7..-10.9, goblin -13.6..-16.0, demon -25.9..-27.6; UD regular -10.8..-11, lower -16..-20, higher -17..-22; SL -18.9; FL -8.6.
- ROI below is as reported by the source at the time (%), mostly in-sample unless marked WF (walk-forward) / RC (reality check) / placebo.
- Coverage of this index: nba/research read by full text, excerpt or verdict sections (long agent logs were not read line by line). X2_ONLINE_R1.md and RERUN_ONLINE are online-research feeds, not results.

## 1. Strategy family catalogue

### 1a. September-October 2026 (NBA_SLIP_BUILDING_STRATEGY.md) - VOID as results
Declared void 11-19 (NBA_HONEST_REBUILD section 3: historical baseline_hp/final_hp/score contaminated; 8 of 20 props had simulated lines). Keep as an idea list only.
| # | Family | Reported then | Indep |
|---|---|---|---|
| V1 | Recalibrated-p cross-game 3P/5P/6P flex (PP) | +24 (3P), +60 (5P) | N (OM) |
| V2 | Harness v3/v4: rank x threshold x structure configs, S1->S2 selection, day bootstrap | top-20 +42.6 in S2; effective sample = days | N (OM) |
| V3 | Gold-cell map, signals matrix, certified slip layer, gates, live hurdles; UD port; family A (steals-anchored) | up to OOS +144 (5P) | N (OM) |
| V4 | All-goblin 3P Power | -86 | N (G) |
Still valid from that era: measured correlation (same-player overlapping props strongly positive; cross-game about independent), UD payout = table(n) x product of modifiers with same-game discount.

### 1b. November 2026 honest rebuild (NBA_HONEST_REBUILD.md, research_pass*.py, universe/portfolio/final*) - own walk-forward model, not the December columns
| # | Family (app) | Data | ROI 24/25 / 25/26 / 26/27 | Verdict then | Indep |
|---|---|---|---|---|---|
| N1 | Per-leg edge at real prices, all apps (8d) | OM | PP regular Over -9..-12, Under -4..-6 per leg | no proven edge | Y |
| N2 | Cell scan 43,016 cells, 26 features, regular legs UD/PP (8h) | OM | 5 UD cells vs 1-5 on shuffles; PP 0 | nothing beyond chance | Y |
| N3 | UD 2P Standard, top regular single-stat Unders by blend (8u, 8y) | OM | +19 / +33 / +33 (pooled +28.7) | only cell positive 3 seasons, small drawdown | Y |
| N4 | Same legs, every structure 2-6 Flex/Power PP+UD (8y) | OM | PP 4F +19u/+36u/+23u; UD 3P +13/+21/+44 | thin; choose-best-of-grid fails WF (-28..-34) | Y |
| N5 | Trailing hit rate as ranker; season avg / last5 vs line (8v) | none | UD 2P -12/-16/+57; PP -27/-16/+24 | rejected | Y |
| N6 | Line vs sportsbooks as ranker; one-prop families; 25 factor filters (8v) | OM | UD rebounds Under 2P +11/+23/+48; no filter beats baseline | lead only | Y |
| N7 | Defensive-prop Under cells (pass12) | OM | UD 2P def Under +13/+14/+12; stocks +41/+28/+17; PP def Under 3P +12/+1/+11 | leads | Y |
| N8 | PP half-point lines only | OM | 3P +17->+27; 4F +10->+24; 5F +24->+39 | real improvement as placed | Y |
| N9 | Goblin/demon at real quotes (pass28, price v2) | real quotes + v2 estimate | demons -39; goblins -13; blend>+5% goblin More +5.5/+1.9/+25.8 | do not play; old modelled price was +37% too high | Y |
| N10 | SL/FL boards played in PP's order, 4-5P Max (8ak) | OM, M (25/26) | SL 4P +42 (25/26) +135 (26/27); FL 5P +64 / +234 | wired then | Y |
| N11 | Elected live set replay, all apps (8at) | OM | +3.9 / +25.4 / +62.8 | near zero 24/25 | Y |
| N12 | Skip rules: game spread >7.5-8.5 (PP), rest >=2.8 d (11-23/24) | OM | PP >7.5: +41/+48/+135 vs +26/+31/+97 (luck p .02-.09) | spread and rest rules taken live then | Y |
| N13 | Universe/portfolio 2-6 picks, certification on prior seasons only (11-25) | OM | chosen set +161/+114/+219 but -78 from Nov 8; all season-weightings correlate -0.14..-0.19 with Nov 8+ | **prior ROI did not predict Nov 8+** | Y |
| N14 | research_best / final sets (11-26) | OM, selection uses 26/27 | union +23/+16/+46, Nov 8+ +31 | in-sample; live parity poor (80% legs differ prod vs v2 scores) | Y |

### 1c. December 2026 rounds (12-17..12-22)
| # | Family (app; line types) | Rank / layers / structure | Data | Reported ROI | Verdict | Source | Indep |
|---|---|---|---|---|---|---|---|
| D1 | Single-rank tops and bands, all apps | every rank x prop x side x top-N/rank band | H,E,L | see section 2 | clues | BAND_REGISTER + addenda 1-16 | mixed |
| D2 | Trailings (all apps) | tr5..tr40, shr10/30/60, streak, trAll, two-stage trail->hre; PP Under assists tr40->hre top1 | H (final rank) | PP ast +12 weighted (+9.5 24/25); UD Under points tr10 +10.2 (current only) | PP fails as Power 2/3/4 | addenda 7,8,10,11 | N |
| D3 | Layer stacks (laygrid 720-1440) | rank over rank | H | RC p .82 | reject | ADD30-38 | N |
| D4 | Signals rounds 9-14 | rest, b2b, opp b2b, rest gap, minutes, tz, usage vacated, crew, pace, referee | H | UD Under reb +27.8 3P was the baseline hre stack; RC p .91; single leg +2.4 now, -4.3 25/26 | reject (+1-2 pts at most) | SLIPS_ADDENDUM20-29, register add9 | N |
| D5 | allb rank grid; SL/FL RC; derived 3-season RC | all ranks | H,M | nothing survives RC | reject | ADD30-34,48 | N |
| D6 | Consensus rank of rankers | vote | none of H | no +EV population | reject | ADD35, ADD44 | Y |
| D7 | Window->close movement; late-move filter; predictability | move filter | prices only | UD down>2 -17.5 vs up>2 -3.9; Under reb "need moved for" +1.9 | validation only; not predictable | ADD36,37,39 | Y |
| D8 | Game script, schedule density, form trend, travel/timezone, rung ladder, negative filters | buckets | mostly none of H (filters on ranked picks H) | none positive | reject | ADD42-46 | Y (ADD45 N) |
| D9 | Compositions (UD then derived) | Under reb + Over pts Standard 2; +Over reb Flex3; +Over reb_ast Flex4; anchors pra/stocks; overlap rules; gates | H,E | 2P +27.0 (339 d, RC p .12-.18); Flex3 +16.6; Flex4 +55..65 (inflated) | candidates, uncertified | ADD50-59 | N |
| D10 | Portfolio sim / walk-forward | UD 4F, PP, mixes, caps | H,E,L | UD 4F WF +19, negative since Nov 7; PP regular -7; higher_payout no buckets | lower_payout dropped | ADD62-65, 68 | N |
| D11 | Line-level persistence + consensus signal (UD 17 lines) | frozen line list | none | hit .551 vs .465; frozen >=.53 N=6 +39.4 IS, about +6 OOS; WF UD +15.3, PP -5.6 | lead | ADD66 | Y |
| D12 | UD real payout + caps; Under turnovers 4F threshold | caps | H pool | +12.7..+17.5 | lead | ADD67,68 | N |
| D13 | Pool method (ADD72) then honest WF (ADD73) | hre pool: UD4, UD2, UDB 2P+4F, PP5, SL5, FL5 | H | IS UD2 +17.8 UD4 +19.4; WF UD4 +8.7 (+0.4/+24.4), UD2 -2.9, UDB +18.7, PP5 +4.0, SL5 +17.9, FL5 +17.2 | expect +5..+10 UD; >25-30 at 6-30/day not supported; builder final_slips_build.py v3.6-v3.8 | ADD69-73, BUILDER_V38 | N |
| D14 | Final candidates fc1 (same 154 days 2026) | UD2 tr10 gate; UD2 veto; P4 k.5; P5; gated GA; PP Keep-list EV 4F; Core P6L5G12; SL/FL stacks; Betr PP core | H,L | 25/26 / 26/27: UD2 gate +54.9/+34.0; P4 +21.9/+26.9; GA +23.3/+44.9; PP EV +15.9/+22.1; Betr +2.5/+9.7 | unconfirmed | FINAL_CANDIDATES | N |
| D15 | STRUCTURE R2-R17 | 2-6, Flex/Power/Perfect, T plateau, books P3L2G6, k.5, caps, mirrors, line shopping, same-game late wave, goblin/demon, N_eff | H,L,G | P4 k.5 +25.3 (+24.6/+27.0); P3L2G6 +17.5; gated +27.5..+36.3; PP core +15.3 | shadow; rejects in section 4 | AGENT_STRUCTURE_LOG*, SPEC_STRUCTURE_* | N |
| D16 | RANKING r2-r12 | trailing blends, rav fills, market veto mvw3b2, EV keys, conformal, recalibration | H | UD2 rav+veto +24.5 (+28.9/+13.1); UD4 +26.6; PP keepwf_def +22.8 (+19.1/+42.7); PP trailing blends about 0 | shadow | AGENT_RANKING_LOG*, SPEC_RANK_R9/R11/R12 | N |
| D17 | ATLAS 1-6 | bottom-up band atlas; designed same-game stacks; multiplicity re-test; rules, stops | H,E,L,G | UD 2P o2_AN stack +14.4; correlation +5..+10 opposing pairs | stacks shadow; 6-30/day no app reaches target | AGENT_ATLAS_LOG* | N |
| D18 | COMPOSITION e1-e10 | correlation, balance, placeable-only, payout-aware fills, goblin Over sets | H,L,G | UD 4x3 placeable about 0..+4; PP 5Px3 +28 IS (nested -4.5..+23) | see section 4 | AGENT_COMPOSITION_LOG* | N |
| D19 | ROI e1-e15 | evtr5, hier:p fills, as-of Over drop, tr10>=.6 gate, EB | H | PP/SL/FL nothing deflated-positive at 6-30/day | tr10 gate, Over drop, hier:p shadow | AGENT_ROI_LOG* | N |
| D20 | FACTORS r1-r8 | L2 per-leg model, opp defence, pace, pe20, opp_rebr, referee, role | H | factors add nothing beyond hre | weak UD shadows only | AGENT_FACTORS_LOG* | N |
| D21 | ONLINE r1-r8 | injury Out/Doubtful veto, late re-check, minutes model veto, UD-vs-PP line veto, feature families | H pool | veto precision 100 recall 60; re-check about +0.2 | veto adopted as hygiene | AGENT_ONLINE_LOG* | veto Y; ROI N |
| D22 | EXTRA r1-r10 | void simulation, cross-app line discrepancy, day of week, MINH floor, stake scaling, throttles, drift pause, fill order | H | UD4 +19.4 -> +16.3 at 4.4% voids; fill asc +23.7 vs desc +19.4 | throttles/floors reject | AGENT_EXTRA_LOG* | N |
| D23 | GAP audit + execution (independent methods, leg level vs hd) | book weighting, NB minutes model, CLV, push, volatility, EB, eff-bets, Betr/Pick6, pair dependence | H base | see section 4; model top legs have negative CLV (UD, PP) | mostly reject | AGENT_GAP_* | N (CLV Y) |

### 1d. Season-bar sweeps (12-22/23). Bar: 26/27 A >30 and B >45; 25/26 positive a plus
| # | Family | Data | Result | Indep |
|---|---|---|---|---|
| B1 | P1 search generation 1 + December OOS | H | OOS PP +1.5, UD -2.7, SL -25, FL -27, BT -2.6 | N |
| B2 | P2 trailing sets (PP) + UD 2P sets | none of H for PP trailing; L | PP A/B/25-26: line same home/away >=.55 6P 89/220/+13; last10 >=.55 Over 5P 197/152/+14; player+prop+side >=.575 4P 131/100/+1; position-vs-opp 5P 40/151/+137. P4: window-only placebo says luck; UD 2P FAILED (lower_payout) | Y (PP) |
| B3 | P3 generation 2 without hit_rate_est (x_deep_comp2) | pre-tip inputs, E | only PP 5P line-distance >=0.25 sd: A52 / B72 / 25-26 +10 / 24-25 -51, within chance | Y |
| B4 | P4 confirmation (window-only placebo; pre-tip days 12-17..21) | mixed | none confirmed; real pre-tip days all negative | - |
| B5 | P5 leakage trace; rebuilt vs captured; estimates over-claim at top (.58-.61 predicted, .48-.59 hit) | - | live-logged slips 12-18..21: UD +34..36 (25 slips), PP -27 (14) | - |
| B6 | SEASON BAR rerun (research_x_rerun_season, table x_rerun_bands phase season_bar*; **no write-up found at index time, may still be running**) | H columns available as ranks/gates | final phase PASS-SOLID rows: PP 33, UD 18, SL 13, BT 11, FL 3; pre2526 phase 0; in-sample search over >40,000 configs | 15 PASS-SOLID rows look score-free (PP 8, UD 5, BT 2) |
B6 score-free passers, A/B/25-26 (unconfirmed, in-sample): PP reg+goblin Under defense, neg_mult band 1-12 Power, 3/day 289/288/+49 (G), 6/day 213/216/+48 (G); UD reg Under+Over neg_mult trz20>.35 & rested Flex 254/271/+8; UD reg+higher Under tr10 band 1-20 Flex 305/209/+32, 6/day 131/129/+9; PP reg pts_reb linediff Power 213/204/+13; PP reg+demon neg_mult (tr20,trz20,"ev" gate - check ev definition) 220/198/+36 (G); PP reg Under steals neg_mult Power 178/205/+5; PP reg Under mult tr10>=.6 150/235/+10; BT Over mult trz20>.35 perfect 141/134/+50.

## 2. Tops and positive / near-break-even bands (owner: KEEP for enrichment)
Where stored: markdown register NBA_SLIPS_BAND_REGISTER_2026-12-17.md and ..._ADDENDUM[2-16]_2026-12-18.md; tables:
| Table (nba_research.) | Rows by app | Positive (definition) | Near | Indep |
|---|---|---|---|---|
| x_atlas_bands | PP 55,452; UD 47,651; BT 24,850; SL 20,108; FL 19,615 | roi_w>0: PP 5,730; UD 4,655; FL 2,244; BT 1,845; SL 1,384 | roi_w -3..0: PP 2,356; UD 2,356; FL 1,922; SL 1,197; BT 1,120 | mixed (rank_key) |
| x_atlas2_bands (x_atlas2_depth) | UD 107,680; PP 59,821; FL 42,330; SL 36,800; BT 34,371 | UD 25,063; PP 15,086; FL 10,713; SL 7,017; BT 5,744 | UD 11,930; PP 5,188; FL 5,054; SL 3,629; BT 2,709 | mixed |
| x_rank_r8_bands | PP(+PR) 4,342; UD(+UN) 6,792 | keep_pos PP 30, UD 25 | keep_near 47 / 47 | N (K-ranked) |
| x_rank_r10_bands | FL 173, SL 136, PP 36, UD 19 | keep_pos PP 23, UD 10, SL/FL 0 | PP 36, UD 19 | N (ranks built on hit_rate_d) |
| x_deep_data_trail_bands | PP 87, UD 58, BT 49, FL 43, SL 34 | stored only if hit rate >.545 in 25/26 and 26/27 (hit rates, not ROI) | - | Y |
| x_rerun_bands | 580 per app | slip-set rows, see B6 | - | mixed (rank_by/gates) |
Atlas positives are counts from very large searches (chance-level until shown otherwise). Filter rank_key / feat against the H list to get the independent subset.

### 2a. Twenty most promising recorded bands independent of rebuilt scores
None is certified; all found by large searches. Format: ROI (weighted 1.0/.25/.25/.1 for register rows).
| # | App / line / side / prop | Rank and depth | n | ROI / note | Where |
|---|---|---|---|---|---|
|1| UD reg Under steals | trAll ranks 4-6 | 115 | +18.0; seasons [29,10]; without best 5 days +7.8 | register 12-17 |
|2| UD reg Under steals | shr10 4-6 | 126 | +14.8 [28,3] | register |
|3| UD higher Under reb_ast | rate10 top1 | 260 | +11.5 [12,5] | register |
|4| UD lower Under stocks (L) | gap_sea top1 | 209 | +11.0 [13,4] | register |
|5| UD higher Under reb_ast | gap5 top1 | - | +8.8 [5,26] | register |
|6| UD higher Under reb_ast | cons_books top1 | - | +8.8 [7,26] | register |
|7| UD reg Under stocks | min_delta top1 | 194 | +7.7 [7,19] | register |
|8| UD lower Under rebounds (L) | cons_edge top1 | 472 | +7.5 [14,2,5] | register |
|9| UD lower Under stocks (L) | tr10 top1 | 200 | +8.2 multi-season | register add4 |
|10| UD reg Under assists | streak top1 | 248 | +5.8 | add4 |
|11| PP reg Under pra | totalball x ev, depth 2 (hit 56.5 / 61.0) | 315/105 | +0.9 / +8.9 (25/26 / 26/27) | trail_bands |
|12| UD reg Under rebounds | position-vs-opp x ev, d5 | 780/164 | +0.7 / +6.7 | trail_bands |
|13| UD reg Under steals | last20 x ev, d3 | 310/66 | +0.8 / +8.2 | trail_bands |
|14| UD reg Under reb_ast | opp x ev, d2 | 320/61 | +0.4 / +8.3 | trail_bands |
|15| UD reg Under steals | last10 x ev, d3 | 310/66 | +0.2 / +8.2 | trail_bands |
|16| PP reg Under turnovers | leg10 x ev, d2 | 297/94 | +1.0 / +4.5 | trail_bands |
|17| PP reg Under pts_ast | last10 x ev, d3 | 478/154 | +0.5 / +2.0 | trail_bands |
|18| UD reg Over points | home/away x ev, d2 | 314/82 | +1.2 / +0.2 | trail_bands |
|19| FL Under stocks (current only) | rate40 4-6 | - | +17.1 | register |
|20| SL Under stocks (current only) | rate40 4-6 | - | +13.7 | register |

### 2b. Other recorded independent leads (keep)
- UD trailing: lower Over double_double shr30 top2 +25.3 (n104), shr10 +23.6, tr10 +16.9, tr5 +16.4, shr60 +11.0 (L risk, high); reg Under points_q1 trAll 1-3 +12.0, shr10 1-3 +11.0; reg Under blocks min_delta top1 +8.0; lower Under stocks trAll +7.1, shr10 top2 +4.0; reg Under stocks tr40 +4.4; reg Under steals streak +3.5; reg Under assists tr20_min +3.4; reg Under threes_made cons_books 4-6 +3.0 (n418).
- FL (current): Under blocks cons_p top3 +15.3; pts_reb cons_edge 4-6 +15.3; pts_ast cons_books 11-15 +14.5; points rest 4-6 +14.1; reb_ast rate40 4-6 +13.9; points cons_gap 4-6 +13.3.
- SL (current): Under pts_ast cons_books 11-15 +12.2; reb_ast rate40 4-6 +11.7; blocks cons_p top3 +11.6; points gap10/rest +9.6.
- BT (derived): Under pts_reb n_on_board 4-6 +10.8; rebounds shr60 4-6 +9.3; pts_ast book chance 1-3 +9.5; Under threes_made trAll top1 n210 +11.8 (25/26 only).
- PP: trailing alone gave no multi-season band (best Under stocks shr10 ranks 26-40 +7.8, n106).
- Deep-trail high hit rates whose price is derived or variable (BT points Under pvoall 59.2/59.6; SL threes Under position-vs-opp 57.0/71.0; FL threes 56.5/70.3; FL steals 57.7/57.1; UD higher reb_ast 57.7/57.8): price before use.

### 2c. Score-dependent bands (re-evaluate after the audit)
UD lower Over double_double edge_hp_be top2 +33.9; SL Under fantasy_score score_roi 4-6 +16.9; FL Under steals score_roi top3 +13.9; UD Under turnovers rest->score_roi top1 +11.3 (no current legs); SL/FL derived Under steals edge_hp_be +14.5; PP oreb Over (49 days: P2 +28.6, P3 +62.5, Flex3 +22.9); UD Over fantasy_score; r8 two-season single-rank bands (PP points Under r02 +11.7/+17.9, steals Under r04 +3.8/+14.0, pts_reb Under r08 +1.9/+14.6, turnovers Over r03 -0.7/+15.3; UD rebounds Under r01 +0.8/+21.4, reb_ast Over r03 +4.5/+6.2, points Over r01 +4.5/+3.0); r10 (UD reb_ast Under lower line>=12.5 cum<=3 +7.0/+9.4, pra Under lower 23.5-29.5 +9.2/+5.1; PP rebounds Under line>=7.5 cum<=3 +3.1/+2.7; points Under cum<=3 +2.6/+2.3).

## 3. Rankings, trailings, signals, enrichment factors tried

### 3a. Rankings (best effect)
- Model columns (H): hit_rate_est, hit_rate_d, hit_prob, score_certified, roi, roi_floor, score_roi, edge_hre_be, edge_hp_be, hp_x_mult, EV keys, keepwf_def (+22.8 PP), rav fills (+24.5 UD2 with veto), hier:p, pe20 blend, K-rank.
- Older/OM: final_hp, baseline_hp, score, confidence, edge, true_hp, market_hp, honest blend, gbm, gbm_s (N3: UD 2P +28.7).
- Price: mult, neg_mult (B6), line difference vs books/other apps (linediff, B6 PP pts_reb 213/204), n_on_board, sample_n.
- Market: cons_p, cons_edge, cons_books, cons_gap, devig probability, book disagreement, consensus of rankers (reject).
- Persistence: frozen line lists (+6 OOS).

### 3b. Trailings
tr5/10/20/40, shr10/30/60, streak, trAll, rate10/20/40, min_l10 / min_delta, gap5/10/sea, gapz10, rest, tr20_min; player+line same home/away; player+prop+side; position-vs-opponent; opponent; home/away; leg10; total x spread buckets; glha; prop/player trailing (pass26); bucket-qualification trailing; z-distance trz20 (B6). Best independent: UD reg Under steals trAll +18.0 (band 1); PP position-vs-opp 5P 25/26 +137 (failed placebo). Verdicts "trailing as standalone ranker is negative" (8v, r10, pass18-19).

### 3c. Signals
rest, b2b, opp b2b, rest gap, minutes level/trend, timezone/travel, schedule density, form trend, usage vacated, teammates out, own Questionable, injury Out/Doubtful (veto adopted), crew/referee (PF/FTA terciles matter for fouls, UD Under turnovers +3.7; no ranker lift), pace, total, spread, blowout, home/away, role/starter, opponent defence (oppdef, weak UD tie-breaker), opp_rebr, volatility (A15), window->close move, app own-line move (morning->window: PP lines down hit 47.6), cross-app line discrepancy (residual +1.0..+4.7 pts when own line >=.25 better), day of week, slate size/weekend, season stage, minutes load/OT, games missed, streak flags (Sep-Oct, OM), bad-day signs.
Best effect: injury veto (hygiene), spread skip PP (N12), rest skip, cross-app discrepancy residual. In December rounds every signal added at most 1-2 points.

### 3d. Enrichment / layering / composition / gates
Rank-over-rank stacks, two-stage trail->hre, signal->hre, market veto (mvw3b2), EB shrink, L2 per-leg model, NB minutes model, per-book weighting, recalibration / isotonic layers E,F, conformal; same-game stacks, anchor pairs, Over/Under balance, team/game/player caps, N_eff budget, P3L2G6 caps, hurdles MINH/T/k, tr10>=.6 gate, placebo, RC/SPA, walk-forward, without-best-days, day bootstrap, throttles, drift pause, stake scaling, void shrink, sub/shrink/drop of pulled legs.

### 3e. Owner directive items (NBA_SLIPS_ORIGINAL_DIRECTIVE) not tried or only partly tried
- Partly: season weighting (fixed weights only; 11-25 compared 6 schemes on the OM set; no half-life fit per app/rank); election study at 6-30 slips/day with cross-app exposure; player-form 90-100% trailing (only on rebuilt universe, r10 reject); injury-conditioned signals (early rounds untestable; injury_report_snapshots usable later); goblin/demon rankings and compositions (real quotes only from about 10-20); Flex for SL/FL (payouts unconfirmed); Betr own graded history (lines 2025-11-23..2026-06-13 exist, rebuild J01 rejected); replay-freeze leakage test (open, X2 0b); re-running rankings/trailings on pre-tip-only inputs (only P3/x_deep_comp2 and x2 work started).
- Not found as tried: starter status at pick time (not available pre-window); on/off and shot quality (listed open 12-18; defender_ratings N01 tested and rejected); dunks prop (no result source); Q1/H1/fantasy lines beyond thin current-season looks; new online-only ranking/trailing lists in RERUN_ONLINE / X2_ONLINE_R1 (check against this index before running).
- Untested GAP-audit ideas: A02-A07, A09-A12, A14, A16, A19, A21, A22, B02-B06, B08-B10, B13-B19, B21-B24, C03-C14, D02, D04-D12, E01-E08, F02-F10, G02-G08, H01-H08, I01-I08, J02-J10, K02-K06, L01-L08, M02+ (some may be covered by GAP exec R3/R8 rounds; check AGENT_GAP_EXEC_LOG_R2).

## 4. Rejected, with stated reason
| Rejected | Reason | Indep |
|---|---|---|
| Trailing hit rate / season avg / last5 as ranker (Nov; r10) | negative on both apps | Y |
| Referee rankers on PP Under assists | all negative (-2 to -18) | N |
| PP goblin/demon (bands, slips, R12) | negative at real quotes; modelled prices inflate; Flex unmapped | Y (N9) |
| PP goblin Under | exists only 26/27, -9..-14, board artifact suspected | Y |
| SL Over / UD higher Over | payout tiers not edge, -14..-28 | Y |
| Layer stacks, signal stacks | RC p .82 / .91; baseline confound | N |
| Consensus rank | no +EV population | Y |
| UD pair sets (P2) | lower_payout mispricing | - |
| PP P2 trailing sets (P4) | window-only placebo: luck | Y |
| Over points roi->gapz10 (UD) | current season -16.7, depth fragile | N |
| Over/Under forced balance | harmful | N |
| UD 3F/5F/6F compositions; PP 2-4 pick (R) | lower ROI | N |
| Cross-app mirrors / line shopping; same-game late wave | no gain | N |
| High-total rule; F01 cap; intraday stop; MINH floor; stake up on high hre; drawdown-scaled stake; drift pause; team-exposure cap | lower ROI and/or longer drawdown | N |
| EB mechanism; L2 per-leg factor model; rest/pace/blowout/home/role/usage factors | nothing beyond hre | N |
| N1-N5 online feature families (own-line change, slate size, season stage, minutes load, games missed) | no lift / worse | N |
| Conformal; recalibration (r11-12) | no log-loss gain | N |
| All form trailings (r10) | rejected | N |
| GAP B01, C01, C02(leg shadow), A15, G01, F01, A01, J01, A20, D01/D03 (near miss), A13, A17, M01, K01, A08, N01, A18, R2-1..R2-10 | no paired gain vs base | N |
| Season weighting schemes (FAC-R5; 11-25) | no better; negative rank correlation with later ROI | Y (11-25) |
| Sep-Oct engine results | contaminated history | - |

## 5. Dependency flags
Per result: "Indep" column in 1b-1d, 2, 4. Rule: anything ranked, gated or bucket-qualified by H columns = N. Game logs, lines, multipliers, window consensus, injury snapshots only = Y. Everything in D2-D5, D9-D23 and FINAL_CANDIDATES must be re-evaluated after the audit; D6-D8, D11, B2 (PP), B3, the trailing/consensus register rows and x_deep_data_trail_bands can be reused now subject to price caveats.

## 6. Gaps against the directive
Coverage: ++ broad, + some, - thin, 0 none. "Clean" = on price-correct, pre-tip-equivalent inputs.
| Step | PP reg | PP gob/dem | UD reg | UD lower | UD higher | SL | FL | BT | Clean |
|---|---|---|---|---|---|---|---|---|---|
| Rankings | ++ | - | ++ | + (mispriced) | + | + (M) | + (M) | - (derived) | - |
| Trailings | ++ | - | ++ | + | + | + | + | - | + (register, trail_bands, B3) |
| Layering | ++ | 0 | ++ | - | - | - | - | 0 | 0 |
| Signals | + | 0 | + | - | - | - | - | 0 | - (N2, N6) |
| Composition | + | - (research only; owner rule bars goblin/demon on screen) | ++ | - | - | - | - | - | 0 |
| Structure | ++ (2-6 P/F; goblin Flex tiers unpriced) | - | ++ (5P/6P thin) | - | - | - (Flex unpriceable) | - | - (perfect/dynamic, table priced) | - |
| Gates | ++ | - | ++ | - | - | - | - | - | 0 |
| Election study | - | 0 | + | 0 | 0 | - | - | - | 0 |
| Season weighting | - | 0 | - | 0 | 0 | 0 (about 50-60 real days) | 0 | 0 | - |
| Exposure/correlation | + | 0 | ++ | - | - | - | - | 0 | - |
Biggest gaps:
1. No ranking/trailing/layer/composition result has been confirmed on pre-tip inputs with correct prices.
2. UD lower_payout must be re-graded at real prices (x_ud_clean_legs / x_salvage_ud_map are in progress) before any lower-leg or mixed pair result counts.
3. PP goblin/demon: price per leg for past seasons is an estimate (nba_score.pp_alt_price_v2); Flex tiers unmapped.
4. SL/FL/BT: real prices only for current season, payouts unconfirmed; Betr has no graded own-board history.
5. Election study (6-30 slips/day, cross-app exposure) and fitted season weighting largely missing.
6. Prior-season selection failed to predict Nov 8+ (N13): selection method itself needs testing before more search.

## 7. nba_research tables and size
Schema total: **1,166,745,600 bytes (1.17 GB / 1,113 MiB)**, 306 tables + 3 views (task said 309); database 84.68 GB, so the schema is about 1.4% of it. Nothing was dropped. rows = pg_class.reltuples estimate (0 often means never analyzed); size = KiB including indexes.

**Largest (cleanup candidates for the other chat to judge; check dependencies first):** legs_graded 2,381,373 / 407 MiB (core, needed); trail_day 2,808,011 / 201 MiB (rebuildable by research_rank_tops/materialize); x_atlas2_bands 171 MiB; x_ud_clean_legs 137 MiB and x_salvage_ud_map 111 MiB (new, active today - keep); x_atlas_bands 58; x_salvage_ud_graded_stored 41; x_rank_r12_b01_ud 41 (scratch); legs_graded_live 33 (only clean pre-tip record - keep); x_atlas2_depth 26. Band tables hold owner-ordered "keep" bands.

| Family | Tables / MiB | Holds | Written by |
|---|---|---|---|
| core | 5 / 643 | graded leg store, pre-tip live legs, trailing per day, referee history, shadow slips | materialize; final-slips grading; rank_tops; ref_backfill/ref_crew; shadow_track |
| atlas | 103 / 275 | band atlas, strategies, nulls, same-game stacks, multiplicity tests, rules/stops | atlas, atlas2, atlas3_s3, atlas4_s4(b), atlas5_s5, atlas6_s6(b) |
| salvage, ud | 3 / 289 | UD clean-price re-grade | x_salvage_udclean |
| rank | 11 / 73 | ranking pools, line logs, cells, bands | rank_pool, rank_eval, rank_r3..r12 |
| deep | 19 / 35 | deep compositions, data/trail bands, idea cells | x_deep_comp(2), x_deep_data(_fast,_trail), x_deep_ideas |
| structure | 37 / 19 | structure results, day series, cells | structure_sweep, structure_r2..r17 |
| roi | 12 / 18 | ROI-round line logs, calibration, slips | roi_r6..r15, roi_r9_dump |
| online | 12 / 18 | injury/status snapshots, flags | online4..7, online5_inj, online_status, online6_* |
| board | 1 / 13 | hourly board snapshots | x_board_hourly |
| factors | 5 / 9 | flags, rules, outputs | factors..factors8 |
| composition, comp | 5 / 3 | composition results, lines | composition..composition10 |
| gap | 85 / 1.6 | per-test metrics and pairs | gap_* |
| routing, rerun, final, extra, tracker | 11 / 4 | routing slips, season-bar rerun, final candidate series/test slips, drift/health, tracker | x_rerun_season, final_cands/final_yardstick, extra*, x_health, x_v38_cand_tracker |

Full list (name rows/KiB):
- core: legs_graded 2381373/417272; trail_day 2808011/205904; legs_graded_live 62028/34272; ref_history 2638/496; shadow_slips 32/88
- x_atlas2_*: bands 281002/175056; depth 95990/26920; strat_null 27712/5672; strategies 9504/4384; gates 465/208; ud_filter 121/72; enrich_null 54/48
- x_atlas_*: bands 167676/59184; strategies 3112/816; summary 302/112; capacity 144/48; null 0/16
- x_atlas3_*: walk 196/104; ud_filter 121/72; stops 56/64; filters_p2, filters_f4, portfolio 0/16
- x_atlas4_*: stacks_ud 1466/944, _sl 1360/888, _fl 1361/880, _pp 1328/864; asof_ud 150/120, _fl/_sl/_pp 140/112; stops_ud 130/64, _sl 100/64, _pp 120/64, _fl 110/64; front_ud 38/64, _fl 29/56, _pp/_sl 0/16; f01_fl/_sl/_ud/_pp ~22/48; placebo_fl/_pp/_ud/_sl 0/16
- x_atlas4b_*: decomp_ud 156/64, _pp 151/64, _sl/_fl 130/56; wave2_fl/_ud/_pp/_sl 64/56; slate_pp/_sl/_fl/_ud 0/16
- x_atlas5_*: mult_ud/_pp/_sl/_fl ~2500/640-688; frust_ud 124/80, _pp 0/48, _fl/_sl 0/16; multspec_ud/_fl/_sl/_pp ~155/56; envpair_pp/_ud/_fl/_sl ~75/48; placebo_*, freeze_*, envstd_*, envleg_* (pp,ud,fl,sl) 0/16
- x_atlas6_*: ht_ud 0/48; rules_ud 66/48; chosenols_ud, chosen_ud, split_ud 0/16; legrank_pp/_sl/_fl/_ud 0/16; x_atlas6b_slipidx_* and rules2_* (ud,pp,sl,fl) 0/16
- x_salvage_ud_map 735864/113248; x_salvage_ud_graded_stored 0/42152; x_ud_clean_legs 734860/140440
- x_rank_*: r12_b01_ud 376232/41648; r5_cells 5018/13544; lines 32146/6440; r7_pool 1852/3664; r12_pool 1124/3160; r8_bands 22268/3024; r11_pool 404/1272; r10_pool 220/760; r9_pool 170/576; r8_pool 108/416; r10_bands 364/88
- x_deep_*: comp_v2_results 33290/15272; ideas_cells 13519/9008; comp_results 12657/6056; ideas_series 33917/3456; data_slips_fast 3255/976; ideas_log 737/416; comp_v2_corr, comp_corr 2416/280; data_log 400/96; data_trail_bands 271/88; data_smoke_log 88/48; comp_placebo 60/16; comp_survivors 0/48; data_placebo_fast, data_smoke_placebo_fast, comp_v2_placebo, data_calib, comp_v2_survivors 0/16; data_smoke_trail_bands 0/8
- x_structure_*: res 13536/4192; r3 13217/2360; r2 1082/216; series r13 35092/2888, r14 21216/1792, r10 13582/1128, r12 5840/536, r7 5314/408, r9 4897/400, r11 4843/392, r16 3615/336, r8 2581/240, r15 1212/136; lines r3..r17 (13 tables, 144-504 KiB); cells r9..r17 (9 tables, 48-296 KiB)
- x_roi_*: r11_lines 33887/7584; r7_lines 22246/3712; r9_slips 5720/1560; r15_lines 5195/896; calib_daily 6028/848; lines r13, r12, r14, r6, r8, r10, r9 (232-800 KiB)
- x_online*: inj_t 85468/14536; inj 18217/2184; status 1208/368; 7_out 1361/336; inj_live 1034/296; flag_eval 1071/192; 5_out 1017/184; daily 88/176; 6_out 243/104; 4_out 188/72; flags, avail 0/32
- x_board_hourly 57039/13712; x_factors_*: flags_r8 38642/4432; out 11063/2656; flags_r7 16740/2176; rules_r7 64/104; rules_r8 52/56
- x_composition4_daily 11533/1144; composition4_res 2746/720; composition_res 1550/408; x_comp10_lines 2969/744; x_comp9_lines 287/96
- x_routing_r1_slips 6343/1448; x_rerun_bands 2900/1288; x_rerun_season_counts 396/88; x_final_series 6434/544; x_final_slips_test 11/120; x_final_lines 161/64; x_extra_drift 2634/352; x_extra_health 0/32; x_extra_actions_minutes 59/16; x_extra_adaptive 0/16; x_tracker 117/64
- x_gap_* (85, all under 200 KiB): r3_clv_decomp, r3_clv_timing, r3_clv_slope, r3_move_{decomp,g1,placebo,paired,metrics}, r3_frozen; f01_{neff,metrics,gate}; c01_{cells,keptdrop,metrics,paired}; c02_{paired,metrics,g1}; b01_{perbook,g1,nested,devig}; b07_{pp_outcomes,analytic,presence,graded,pp_totals}; g01_{metrics,gate}; a01_{g1,blend}; a15_{cells,slopes,metrics,paired}; v01_{proxy,cov,val,bk,groups,cell}, v01b_all; j01_{g1,tot,slips_qual_t56,slips_all_rkle5}; r2_{pairs_g1,pairs_metrics,pairs_paired,pairs_ctl,pairs_all,coef_pp,coef_fl,coef_sl,coef_ud1..ud4,g1_ud1..ud4,g1_fl,g1_sl,g1_pp,a08_g1,k01_g1,k01_metrics,k01_paired,k01_legs,n02_all,pooled_udpooled}; r8_{coef_pp,coef_pp2,coef_ud,g1_pp,g1_pp2,g1_ud,expo_m,expo_p,arb_c1,arb_c1b,arb_c2,arb_c3}

## 8. Research scripts (nba/research_*.py; 633 files, all names prefixed research_)
### 8a. Slip/strategy scripts
- Atlas: atlas, atlas2, atlas3_s3 = band atlas stages 1-3; atlas4_s4 / s4b = same-game stacks; atlas5_s5 = multiplicity-corrected re-test; atlas6_s6 / s6b = rules, rank inside slips; audit_mult = multiplier/goblin audit.
- Rankings: rank_tops = every rank x prop x side tops; rank_tops_betr = same on Betr; rank_extra = extra ranks; rank_eval = rankers inside qualified buckets; rank_pool, rank_r3..r9 = trailing/ranking rounds; rank_r10 = new information sources; rank_r10_form = new form trailings; rank_r11_agent, rank_r12_sonnet_agent = rounds 11-12; rank_caps = rank caps and composition.
- Signals/layers: signals = signal filters; sigranks, sigranks2..7 = as-of signal rank modules; layers = layering grid; materialize = scratch graded legs.
- Composition: compose = composition grid; composition, composition2..10 = correlation/exposure/payout-fill rounds; slip_corr = structures + team correlation; slip_exposure = exposure caps; slip_regime = stretch strategies.
- Structure: structure_sweep = engine; structure_r2..r13, r13b, r14, r15, r16, r16b, r17 = structure rounds.
- ROI: roi_trail2 = continuous trailing; roi_trail_pool, pool_slips = pool slip search; final_rankers, roi_r4 = combined rankers; roi_r5..r15, r10c, r13c, r14c, r14f = ROI-finder rounds and helpers; roi_r9_dump = dump; roi_hunt = small-group hunt; roi_cal = per-leg ROI calibration; roi_slip_sweep, _apps = ROI-aware sweeps; roi_score_backtest, roi_score_build, roi_score_weights_v3/v4 = score_roi; roi_layer_v3, _e_v6, _f_v7, roi_coef_build, roi_f_build = ROI layers; roi_tail_v5 = strong-leg tail; roi_identity, roi_live_parity, roi_betr_parity, roi_betr_debug, roi_final_candidates = parity/final tables.
- Factors: factors, factors2..4, 4b, 5, 5b, 5c, 6..8 = factor rounds.
- Online/injury: online2_feedprobe, online2_paired, online4, online5, 5b, 5c, 5d, online5_inj, online5_injprobe, online6_avail/_flags/_ideas/_inj_live, online7, online_r8, online_status.
- Gap audit: gap_a01_nbmodel, a15_volatility, b01_bookweights, b07_integer_push, c01_oversource, c02_jointeb, f01_effbets, g01_stakeunc, j01_betr, common, r2_feat, r2_k01_a08, r2_n02move, r2_pairs, r2lib, r3_clv, r3_dd, r3_feat, r3_move, v01_clv, v01b_linemove.
- Extra/ops: extra2, extra_pool, extra_verify, shadow_track, x_actions_audit, x_adaptive, x_board_hourly, x_books_dry, x_books_parity, x_daily, x_drift, x_health, x_line_verify, x_ppcap, x_r10_replay, x_recheck_test, x_tracker, x_v38_cand_build/_recheck/_tracker, x_v38_verify.
- Final / season bar: final_cands, final_yardstick = candidate evaluators; x_deep_comp, x_deep_comp2 = deep compositions / pre-tip-only; x_deep_data, _fast, _trail = new data/models, trail bands; x_deep_ideas, _p3v, _ppv = ideas and independent checks; x_rerun_season = season-bar sweep; x_salvage_udclean = UD clean-price re-grade.
- Nov passes: cell_scan_honest; top_list_h, top_under_profile; ud_under_slips, ud_regular_meta; ud_halfpoint_under (RETRACTED); pass7..10 (untested variants, structures, more strategies, elected set); pass12 (salvage), 13, 15, 16 (improvements, grid), 17 (other rankers), 18, 19, 19b (trailing layers), 20-22 (factors, other-app line, consensus), 23, 23b, 25 (legs per game), 24, 24b, 27, 29, 30_flex, 31_small (SL/FL/BT), 26 (player/prop trailing), 28 (goblin/demon real quotes).
- Nov portfolio/certify: universe, universe2, portfolio, portfolio2, portfolio3, portfolio_2usd/_caps/_exposure/_paths/_ramp/_roi, certify, best, final, final2, final_strategies, filter_battery, rest_check, bad_days, spread_refine.
- Per-app: betr_4dyn, betr_board_shape, betr_candidate, betr_combo_replay, betr_live_dry, betr_pairs_check, betr_portfolio, betr_priced_only, betr_small_slate, betr_sweep, betr_transfer, betr_unpriced; sleeper_deep, _hist, _ids, _lowvol, _pairmatch, _pairs, _prefill_code, _regrade, _small, _stack, _subjects, _testcheck, _testlinks, _tiers, _transfer; fliff_2pick, _flex_compare, _full_flex_sweep, _scrape_check, _sim, _today, _transfer, _transfer_flex, _version; ud_3pick, ud_leg_types, ud_lowpay, ud_payout_probe, ud_price_aware, ud_price_robust, ud_pricing_regime, ud_rebuild, ud_routes, ud_switch, ud_thin, ud_user_context; pool_roi.
- Slip replay/combos: slips_betr, slips_elected, slips_onestore, 2..5, slips_rebcand, slips_transfer; combo_freeze_v2, combo_players, combo_replay, combo_search, combo_search2; comp_grid (baseline mix, not slips); final_chain_asof, final_hp_form, final_hp_linegap (probability-chain layers).
### 8b. All other research_*.py (about 320): not slip strategy
Grouped by name prefix, not listed one by one: pp*/ppmult (PrizePicks scraping, payout and goblin-multiplier probes), calib*/calibration/conf*/bm/baseline/ladder (probability build and calibration), board/leg/legs/grade/grader/honest (board audits, leg stores, grading), jessi/jon/friend/owner/app/frame/deeplink (user screens and links), portfolio-independent ops (cert, stake, spread, streak, period, market, ref, bin, altless).
