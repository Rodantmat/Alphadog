# AGENT_RANKING_LOG - ENTRY 8 PRE-REGISTRATION (frozen 2026-12-22, before any R8 number was produced)

Engine nba/research_rank_r8.py (on research_rank_r7 -> r6 -> r5 -> r3). Data: nba_research.x_rank_r8_legs = legs_graded UNION legs_graded_live (12-17..12-21, graded, non-playoff) -> eval days 2025-12-01..2026-12-21,
walk-forward (every statistic from days strictly before the eval day), exact void expectation (3.5%/leg), placeable-only (UD: prediction/hide-flagged legs removed BEFORE ranking, F2), playoff window days skipped and postseason legs out of the statistics,
plateau = 9 cells (T .54/.55/.56 x RK 3/4/5), 1u per slip, regular+lower_payout lines. Hold-out slices (pure post-hoc slices of the same walk-forward arrays, no refit): H = 2026-12-10..12-21 (r7 was written with data to 12-16, so 12-10..12-16 is "recent, partly seen"), F = 2026-12-17..12-21 (never seen by r7: fresh).

## Task 1 (UD2, UD4; fills base and rav_hand_shr; reference = BLD builder rule with key K, same fill)
Candidates (frozen, 6): R1 W0k40n12d0.03D2s1 | R2 W1k40n12d0.03D2s1 | R3 BLD0 (r5 pooled rule) | T1 BLD+Kpl3 | T2 R2+Kpl3 | T3 R1+Kpl3.   Placebos: Kpl3 with p_lcb permuted within day x prop (3 seeds) and a random ranker (2 seeds), BLD rule.
Multiplicity: studentised White/Hansen reality check over the 6 candidates (+ any extra rule in the run), selection bias = E[max centred bootstrap dROI]; deflated dROI = raw - bias; paired 5-day block bootstrap (3000) 90% interval.
DECISION RULE: ADOPT iff for BOTH UD2 and UD4 in the same fill: paired dROI 5th percentile > 0, deflated dROI > +1, hold-out H dROI >= 0, ROI(25/26) > 0 and ROI(26/27) > 0.
SHADOW iff for both sets: dROI >= +2, P(dROI>0) >= .80, both seasons > 0, H dROI >= -3.  Otherwise REJECT (builder unchanged). The hold-out H/F is ~8-12 days (~30 slips per cell) = sign sanity gate only, never evidence of an edge.

## Task 2 (per prop-line rankings and trailings, individually; descriptive + walk-forward)
Cell = prop family x side x line bucket (5 quantile buckets of the line per prop, edges from the line distribution only) per app (UD, PP). Trailing windows per leg from nba_stats.player_game_log strictly before the date: hit rate of THIS line over the last 3/5/10/20 games, season-weighted
(game weights W_POST/W_PRE/W_LAST/W_OLD = 1/.25/.25/.1 for games after Nov 7 of the current season / before Nov 7 / last season / older), side flipped. Rank bands: rank of the leg within (day, side, prop, line_type) by K = hd*mm, ranks 1..10 individually + 11-20 + 21+.
Band ROI = mean(won*mult) - 1 per leg (single-leg at its own multiplier), by season (25/26, 26/27), n, hit rate. KEEP rule: n>=30 per season and ROI >= -0.02 in BOTH seasons ("positive or near break-even").
Walk-forward test of the KEEP rule: bands selected monthly from data before the month (same rule, n>=30/season-to-date or >=60 pooled), evaluated on the month; compared with all legs of the same ranks; placebo = 30 random relabelings of the won outcome within (prop, side, line_type) x rank<=5 strata.
Report: number of bands positive in both seasons vs the number expected under the placebo (multiplicity), list of the bands that are positive in both (marked as in-sample).

## Task 3 (derived Sleeper/Fliff/Betr)
Target legs: Sleeper/Fliff own-board legs of 2026-10-20..12-21 (standard-odds |mult-1.7857|<.15 for slips; all legs for the per-prop table), Betr = UD standard-odds board legs as a PROXY (no Betr graded board exists in 26/27; betr_window_legs ends 2026-04-12), Betr payouts 2/3/4 picks = 3/6/10 all-or-nothing.
Qualification derived ONLY from donor history (PP regular, UD regular standard-odds, and PP+UD pooled), walk-forward by day, both seasons, shrunk v = (S + 60*mu)/(C+60), cell (side, prop, rank-in-bucket<=r) as the builder, n>=60, v>=T, T .54/.55/.56 x RK 3/4/5. Fill sets SL5, SL4, FL5, FL4 (PP flex proxy: 5 picks 10/2/0.4, 4 picks 6/1.5), BT2/BT3/BT4.
ROI at payout scale s in {0.7,0.8,0.9,1.0,1.1}: ROI_s = (s*gross - stake)/stake with gross = XV + C. Verdict for these apps is SHADOW at best (26/27 only, proxy pay); break-even payout scale reported.

## Task 4 (new ranking/trailing techniques; key = K*exp(a*signal) or replacement p, rule BLD, UD2/UD4, fills base/rav_hand_shr)
Frozen candidate list (10): Kh_p{1,3} player random-effect (EB mean of won-hd residual per player over prior legs, k=200), Kh_o{1,3} opponent x prop-family x side random effect (k=300), Kmc{1,3} minutes-conditioned smoothed hit rate (games with minutes within 25% of the trailing-5 mean), Kmt{1,2} minutes trend (last5 vs last20 minutes, side-signed, clipped +-30%),
Krs3 rest/B2B-matched trailing (games with the same rest class weighted x2).  Reality check over all 10 (+ r7 Kpl3 as reference), net of multiplicity; AUC diagnostics on top-5-by-K legs by season. Same ADOPT/SHADOW/REJECT thresholds as Task 1 (ADOPT also needs deflated > +1).

## Rule for the whole report
Everything with a raw-vs-deflated gap is reported with both numbers; any statement about "best" is the best of the frozen list, never of an unlisted post-hoc variant.
