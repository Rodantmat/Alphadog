# AGENT GAP EXEC LOG ROUND 2 (gap-audit executor, Sonnet 5.5) - started 2026-12-23 ~01:45Z (2026-12-22 PT evening)

Scope: finish V01; then A20, D01, A13, A17, M01, D03, A08, K01, N01, A18 (audit order) + 10 NEW ideas from online research (N01..N10 below). Round 1 rejected B01, C01, B07, F01, C02, A15, A01, G01, J01 (see AGENT_GAP_EXEC_LOG.md).
Scripts (all research_*.py under nba/, run through nba-research-run.yml, tables nba_research.x_gap_r2_* / x_gap_v01_*): research_gap_r2lib.py (as-of features + nested tilt harness), research_gap_r2_feat.py (A13, A17, M01, A18, N01 defender, A20, new ideas), research_gap_r2_pairs.py (D03 + D01), research_gap_r2_k01_a08.py (K01, A08). No builder, production table or other workflow touched.

## Common method (read first) and deviations
- Universe/evaluator: round-1 POOL METHOD (research_gap_common.py): legs_graded UNION legs_graded_live (hold-out 12-10..12-21 inside), UD regular+lower_payout placeable-only, regular-season days, as-of qualification (side,prop,lt,rank<=5 cell EB value >= .55 from earlier days), slips by pool fill, player cap 2, <=1 shared player, team-unique. Proxy of the builder primary, NOT builder v3.7.
- G1 (leg level) for the feature ideas = NESTED monthly logistic tilt: won ~ a + b*logit(hd) [+ c*z...] fitted on rk<=12 legs of EARLIER months only (ridge l2=8 on the standardised z, none on a, b), applied to month M; gain = log-loss(recalibrated hd) - log-loss(with z), x1e-4, paired 5-day block bootstrap 90% CI per season, scope rk<=12 (rk<=5 also stored). Baseline is the recalibrated hd, i.e. the stricter comparator. PASS needs p5>0 in BOTH 25/26 and 26/27 at rk<=12.
- Slip stage (UD only, G2 as round 1: paired dROI p5>0, positive both seasons, hold-out>=0, RC p<.20, deflated >= +2) runs only when G1 passes (FORCE not used). Placebo (permute z within day x prop, 5 reps) runs only for G1 passers.
- Other apps: PrizePicks (regular, hit-rate level, mult 1), Sleeper, Fliff are leg-level G1 reads only (no slip stage; payouts unconfirmed; Sleeper/Fliff exist in 26/27 only so they can never meet the two-season rule). Betr has no graded legs (J01).
- Side alignment: every feature is signed so that + favours the leg's side (Over=+1, Under=-1); the fitted coefficient sign is free and stored (x_gap_r2_coef_*).
- Features are as-of: game-log rows strictly before the slate date, morning market snapshot, injury report snapshot <= 21:30Z of the slate date, referee crew + official stats from earlier games only. Known approximations: injury P(out) fixed map Out 1 / Doubtful .9 / Questionable .45 / Probable .1; WOWY lift shrunk n/(n+8); team abbreviations from the game-log matchup string.
- Pooled slope option (POOLED=1): OLS-style slope of (won - hd) on the standardised side-aligned feature with day-block CI, used only where the nested fit is data-starved (referees, line move: 26/27 only).
- Online research used for the 10 new ideas (WebSearch only): Stokastic NBA DFS research (minutes, usage, pace projection) https://www.stokastic.com/articles/nba-dfs/nba-dfs-research ; OddsShopper "How to make your own NBA projections for player props" https://www.oddsshopper.com/articles/betting-101/how-to-make-your-own-nba-projections and "Why did my PrizePicks projection change" https://www.oddsshopper.com/articles/betting-101/why-pickem-projections-change (pick'em lines follow sportsbook consensus moves); Action Network CLV primer https://www.actionnetwork.com/education/closing-line-value-sports-betting-freedman and EdgeLab line-movement series https://dev.to/edgelab/sharp-money-vs-public-money-what-betting-line-movement-data-reveals-bdo (line move = information); NIH fatigue/travel papers https://pmc.ncbi.nlm.nih.gov/articles/PMC8636381 and https://arxiv.org/pdf/2112.14649 (rest and fatigue effects); BettingPros referee report https://www.bettingpros.com/nba/referee-report/ (crew foul/pace tendencies). These are practitioner/promotional pages and a few papers: they supply the ideas, not evidence of edge.

## Naming note
The audit's own N01 (defender ratings) keeps its name. My ten NEW ideas are labelled R2-1 ... R2-10 here (table/feature names in the DB: N01gap, N02move, N03mdis, N04minsd, N05rest, N06ret, N07homesp, N08matchup, N09ref, N10form).

## V01 finished
See the updated V01 entry in AGENT_GAP_EXEC_LOG.md (final: REJECT as a screen, KEEP as a diagnostic). Headline: model top legs have NEGATIVE closing-line value on UD (-0.37 lines 25/26, -0.05 lines 26/27, CI excluding 0, monotone in rank), PP and the 25/26 sportsbook consensus; cell-level CLV vs ROI correlation about 0; app price never moves in 25/26 so only the LINE move is a usable app-own proxy.

## A20 per-prop blend {hd, market p} - 2026-12-23 - REJECT (blocked inputs, no gain)
Run: research_gap_r2_feat.py SETS=A20 (x_gap_r2_g1_ud3 / _pp / _sl / _fl). Own-model p from A01 failed round 1 and R10 tags were not used, so the blend is {hd, market exact-line p}: logit(won) ~ a + b*logit(hd) + c*(logit(pmk)-logit(hd)) + per (prop x side) deviations of c ridge-shrunk (lambda 40) toward the global c, nested monthly.
Coverage: exact-line market p exists for 32,881 UD legs (25/26 rk<=12) but only 1,150 in 26/27 (PP 18,819 / 6,190; Sleeper 871; Fliff 1,227).
dLL x1e4 [p5] (positive = blend better than recalibrated hd): UD 25/26 -0.3 [-4.4], 26/27 +2.0 [-22.8]; PP -5.9 [-10.1] / +0.4 [-2.7]; Sleeper 26/27 -14.7 [-23.1]; Fliff -3.0 [-5.0]. Global (non per-prop) version R2-3 below: UD +2.9 [-0.9] / +2.7 [-20.8]. Pooled slope of (won - hd) on logit(pmk)-logit(hd): UD +1.65pp/sd (CI +1.16,+2.10) in 25/26 and +1.18pp/sd (CI -2.09,+3.50, n=1,150) in 26/27: same sign, i.e. where the market is above hd the legs do win more than hd says, but the nested log-loss gain is not distinguishable from zero and 26/27 market coverage is too thin.
Verdict: REJECT per gate (G1 p5 <= 0 everywhere, slip stage not run). Lead for later: market-above-hd disagreement has a positive residual in both UD seasons; revisit when 26/27 exact-line market coverage > ~10k legs.

## D01 slip-EV optimiser + D03 empirical pair dependence - 2026-12-23 - REJECT (G2 failed; one structure is a near-miss to watch)
Run: research_gap_r2_pairs.py -> x_gap_r2_pairs_{g1,all,ctl,paired,metrics}. UD regular+lower, rk<=5, as-of qualified pool, 2P x3 and 4F x6 per day (round-1 structure counts). Pair covariance = residual (won - hre) product, same game / opposite teams, by (side pair x prop-class pair), expanding as-of, shrunk k=1500 pairs; slip EV by exact enumeration over the top 9 (then 14) legs under the same cap/share/team rules; second-order cov correction on P(all win) (P(n-1) left independent: documented approximation).
D03 G1: all same-game opposite-team pairs: cov -9.9e-4 (CI -17.9,-2.5; 166,001 pairs) in 25/26 and +10.1e-4 (CI -4.9,+24.5; 71,656) in 26/27: sign flips between seasons; cross-game control +1.4e-4 / -24.2e-4 (CI includes 0 in 25/26; -59.3,+11.3 in 26/27). By type (n>=500, 58 type-season rows): ONE type has the same sign with CI excluding 0 in both seasons (UU:A-D, assist-vs-defensive stat Unders: +132e-4 [p5 +3] and +172e-4 [p5 +68]); OO:D-S is negative in both (-56e-4 [n.s.], -208e-4 [p5 -304]); about 120 type tests so 1-2 such hits are chance. No pair type is usable.
D01/D03 slips (paired vs BASE, dROI % points of base slips): ev_indep control 2P +0.50 (p5 0.0), 4F -0.10 (p5 -7.9); ev_cov 2P -4.38 (p5 -9.84; 25/26 -5.7, 26/27 -0.8; deflated -7.5), 4F +4.89 (p5 -2.41; 25/26 +4.8, 26/27 +6.3, hold-out 0.0; RC p .209; deflated +1.80); cov-vs-indep isolated: 2P -4.87 (p5 -10.2), 4F +4.89 (p5 +0.62; 25/26 +5.3, 26/27 0.0). G2 false for both (4F: p5<0, deflated <2, RC p>.20).
Structure metrics: BASE 2P +18.5% (25/26 +15.7, 26/27 +26.3), 2.90 slips/day, losing days 35.3%, longest run 6, max DD 27.5u. BASE 4F +16.4% (+14.4/+43.0), 4.0/day, losing days 57.8%, run 6, DD 45.7u. ev_cov 4F +20.9% (+18.9/+46.1), 4.07/day, losing days 55.8%, run 7, DD 27.7u; ev_cov 2P +14.1% (+10.0/+25.4), DD 30.5u.
Verdict: REJECT (2P effect is significantly negative, 4F positive: opposite signs for the same mechanism = noise; the 4F 26/27 gain also appears in the independence-only optimiser). 4F ev_cov is the nearest miss of the whole round (DD -39% at +4.5pt ROI) but fails G2 on every statistical test: SHADOW-WATCH only, do not build.

## A13 market-anchored residual model (ridge stand-in for GBM) - 2026-12-23 - REJECT
Run: research_gap_r2_feat.py SETS=A13,A13_anch. Features (side-aligned): minutes trend, rest, home split, pace, opponent defensive rating, form; two baselines: recalibrated hd, and recalibrated exact-line market p (anchored, source-27 style). No GBM (runner has no sklearn): ridge logistic on a nested monthly refit.
dLL x1e4 [p5]: UD vs hd 25/26 -0.2 [-4.0], 26/27 -9.5 [-15.9] (significantly worse); UD anchored on market 25/26 +0.6 [-2.7], 26/27 -13.5 [-30.5] (n=1,136); PP +0.9 [-2.7] / -9.3 [-14.7], anchored -2.6 [-7.0] / -8.6 [-19.9]; Sleeper -17.6 [-31.2]; Fliff -21.1 [-36.4]. Out-of-sample the linear tilt adds noise; a nonlinear model was not tried.
Verdict: REJECT (G1). Caveat: untested are non-linear interactions (GBM).

## A17 lineup-scenario mixture (WOWY lift x P(teammate out)) - 2026-12-23 - REJECT
Run: SETS=A17. z = side * sum over up to 3 key teammates (as-of avg minutes >= 18, P(out) >= .3 at the last injury snapshot <= 21:30Z) of P(out) x shrunk with-vs-without lift of the player's own stat / player sd. Injury snapshots exist in both seasons (201 / 63 days).
dLL x1e4 [p5]: UD 25/26 -0.3 [-1.5], 26/27 +1.0 [-0.1] (n=40,225 / 9,762 non-null rows; the non-zero share of z was not logged: gate n>=300 affected legs presumably met but not proven); PP -0.8 [-1.4] / -0.1 [-0.3]; Sleeper 0.0 [-0.2]; Fliff -1.3 [-6.6]. Pooled slope of the residual on z: UD +0.34 (-0.20,+0.88) / +0.64 (-0.50,+1.97).
Verdict: REJECT (G1 fails 25/26). The 26/27 gain is small and borderline; hd already carries most of the teammate-out information.

## M01 blowout minutes curve - 2026-12-23 - REJECT
Run: SETS=M01 (spread from the morning game_lines snapshot; z1 = -side*max(|spread|-6,0)/10, z2 = z1 x starter weight, z3 = player-specific Q4-minutes slope on |spread| from player_period_log (as-of, shrunk) x today's |spread|).
dLL x1e4 [p5]: UD -1.5 [-4.1] / -0.4 [-3.3]; PP -1.6 [-4.1] / -0.8 [-2.1]; Sleeper 26/27 +3.1 [-0.3]; Fliff +2.9 [+0.02] (26/27 only). Pooled slopes: |spread| terms -0.15 / +0.83 (n.s.), Q4 term -0.86 (CI -1.50,-0.26) in 25/26 and +0.06 in 26/27: sign flip. Minutes MAE vs ridge (4.88) was not rebuilt (G1 is on the probability).
Verdict: REJECT.

## K01 per-player rung choice - 2026-12-23 - REJECT
Run: research_gap_r2_k01_a08.py WHICH=k01 -> x_gap_r2_k01_{legs,g1,paired,metrics}. UD regular+lower+higher_payout, as-of cell value (side,prop,lt,rank) >= .55; variants: add higher_payout to the pool; one rung per (player, prop, side) by highest cell value; fill key = cell value instead of hre.
Qualified legs per line type (value-1, pct, n): regular 25/26 n=1,721, 26/27 n=236; higher_payout 283 / 121 (hit .488 / .512). Only a handful of player-prop-sides have >1 qualified rung, so one_rung_best_cv = add_higher for 2P/4F/6F and the G1 (chosen rung vs other rung) table is empty.
Slips (paired vs BASE regular+lower, dROI): add_higher 2P -1.39 (p5 -4.66; 25/26 -0.9, 26/27 -2.6), 3F -1.58, 4F -2.13 (p5 -10.1), 5F -2.66, 6F -5.06; fill_by_cv 2P -27.2 (p5 -42.1), 3F -13.2, 4F -24.2, 5F -14.8, 6F -84.3 (all negative, a coarse cell mean is a worse fill key than hre); add_higher_fill_cv 2P -32.8 ... 6F -100.8. RC p .9997. Structure ROI BASE 2P +18.5%, 3F -1.2%, 4F +16.4%, 5F +1.9%, 6F +56.1% (6F 1.6 slips/day, 76% losing days, run 10).
Verdict: REJECT (0 of 20 variant x structure cells positive in both seasons). The higher_payout rung does not earn a place in the pool.

## A08 void-aware EV before ranking - 2026-12-23 - REJECT at leg level; slip level NOT TESTABLE with the pool evaluator
Run: research_gap_r2_k01_a08.py WHICH=a08 -> x_gap_r2_a08_g1. Population: all UD window-board players (as-of avg minutes >= 15, >= 10 prior games), void = no game-log row that day (9,222 / 5,353 player-days; void rate 4.8% / 4.1%). Baseline = status-only logistic (Out/Doubtful flag, questionable flag, P(out)) = the adopted Out+Doubtful veto; model adds avg minutes, rest, return flag, b2b, key teammates out, minutes trend (nested monthly, ridge).
dLL x1e4 [p5] vs the veto: 25/26 all +9.6 [-3.3], not-out/doubtful subset +21.3 [+8.2] (AUC .754 -> .789); 26/27 all -6.1 [-15.5], not-out/doubtful +0.8 [-8.9] (AUC .790 -> .807). Top decile of model p captures 70% (25/26) / 77% (26/27) of voids; the Out/Doubtful veto alone flags only 20% of voids in 25/26 (89 of 445) and 29% in 26/27 (63 of 218), so most voids are not status-predictable.
Slip level: the pool evaluator DROPS voided legs, so a void-avoidance rule cannot show a benefit; legs_graded has no voided rows for 25/26 and legs_graded_live (voids labelled) covers only 12-17..12-21. Not testable without the void-aware simulator (smaller slip payout); not built.
Verdict: REJECT (incremental gain over the veto is real only in 25/26 on the non-flagged subset, absent in 26/27).

## N01 defender-level matchup ratings - 2026-12-23 - REJECT
Run: SETS=N01def. z = side x minutes-weighted shrunk_rating (as-of_date < slate date; channel def_pts for points/PRA/pts_*, def_3p, def_tov, else def_fg) of the opponent top-8 rotation (last 12 team games). Placebo not run (G1 failed).
dLL x1e4 [p5]: UD -1.4 [-2.5] (25/26 CI excludes 0 on the wrong side) / -0.5 [-1.1]; PP -0.2 / -0.2; Sleeper -0.1; Fliff -0.1. Pooled slope: UD -0.04 (-0.66,+0.64) / +1.19 (+0.33,+2.11): flips.
Verdict: REJECT.

## A18 top-down possession allocation - 2026-12-23 - REJECT
Run: SETS=A18. z1 = side x ln(game total / (own pts last 15 + opp pts last 15)), z2 = side x ln(implied team total / own pts last 15) (morning totals and spreads).
dLL x1e4 [p5]: UD +2.0 [-3.2] / -5.8 [-12.4]; PP -0.3 / -2.5; Sleeper +0.3 [-4.6]; Fliff -3.7. Pooled slope (z1 / z2): 25/26 +1.10 (+0.55,+1.66) / +1.47 (+0.87,+2.02) but 26/27 -0.20 / -0.41: the 25/26 effect does not replicate.
Verdict: REJECT.

## NEW IDEAS R2-1 ... R2-10 (from the online scan, tested with the same gates)
R2-1 app line vs sportsbook main line (stale/soft line; closing-line proxy from boards). z = side x (consensus main line - app line). dLL x1e4 [p5]: UD +2.2 [-0.4] (n=36,165) / -26.7 [-55.0] (n=2,526); PP -1.7 / -4.2; Sleeper 0.0; Fliff -0.1. Pooled slope: UD -1.38pp/sd (CI -1.88,-0.83) / -0.60 (-1.64,+0.33): negative in both seasons, i.e. where the app line is softer than the sportsbook main line, legs win LESS than hd credits (hd over-trusts line softness). Nested fit unstable in 26/27. REJECT (G1); shadow-watch the negative sign.
R2-2 line movement as signal: app line move morning -> window, side-aligned (positive = line moved to an easier number for the side). Data: morning app snapshots only from 2026-10-20 (60 days): 26/27 only (script research_gap_r2_n02move.py -> x_gap_r2_n02_all). UD 26/27 (n=7,570, 47 days): legs whose line moved AGAINST them (harder number) beat hd by +3.46pp (CI +0.69,+7.70, n=638); legs whose line moved their way -1.86pp (CI -6.77,+1.77, n=748); unmoved +0.81pp; pooled slope -1.35pp per sd (CI -3.23,-0.06). Sleeper slope -0.51 (-1.11,-0.05); PP -0.27 (-1.44,+1.03); Fliff +0.04 (-0.74,+0.91). Reading: hd takes the posted line as given, but a move carries information (the player is expected to do less/more), so the residual leans against the leg that "gained" an easier line. UD and Sleeper agree in sign. Cannot meet the two-season rule (no 25/26 morning snapshot exists) and 47 days is thin: NOT EVALUABLE for adoption, SHADOW-WATCH (re-test after ~120 days / next season).
R2-3 market-vs-hd disagreement tilt (global, not per prop): UD +2.9 [-0.9] / +2.7 [-20.8] (26/27 n=1,150); PP -1.3 [-2.8] / +0.3 [+0.06] (n=6,190; PP 26/27 p5 just above 0, 25/26 negative); Sleeper -10.6; Fliff -7.7. REJECT (same data limit as A20).
R2-4 minutes uncertainty (sd of last 10 minutes, minutes trend): UD -0.6 [-1.7] / -1.1 [-3.5]; PP 0.0 / -2.8; Sleeper -2.6; Fliff +1.7 [-5.2]. REJECT.
R2-5 rest and schedule (back-to-back, 3 games in 4 nights, rest days): UD -4.0 [-8.6] / -6.1 [-9.5]; PP -4.1 [-7.7] / -0.3; Sleeper -5.5; Fliff -10.3. Pooled b2b slope -0.64 (25/26) vs +1.79 (26/27): sign flip. REJECT.
R2-6 return from absence (rest >= 8 days): UD -1.6 [-3.0] / 0.0 [-0.1]; PP -3.1 / +0.1; Sleeper -0.1; Fliff -3.5. REJECT.
R2-7 home/away split (player's own as-of home-vs-away lift, shrunk) + home flag: UD -0.5 / -0.9; PP -0.1 / -3.2; Sleeper -1.8; Fliff -0.7. Pooled home split +0.64 (+0.11,+1.18) / +0.09. REJECT.
R2-8 pace and opponent defensive rating matchup: UD +2.7 [-0.6] / -6.7 [-12.1]; PP -0.5 / -2.8; Sleeper -17.9; Fliff -19.2. Pooled pace slope +1.15 (+0.64,+1.64) in 25/26 and -1.24 (-2.35,-0.39) in 26/27: significant in both seasons with opposite signs (regime change in how hd treats pace). REJECT.
R2-9 referee crew tendency (as-of per-official foul/points deviation, crew mean): nba_ref.referee_assignments starts 2026-10 (62 days, 1,324 rows): 26/27 only and the nested fit is starved (min training rows not met). Pooled 26/27 (n=2,367): crew foul term +3.48pp/sd (CI +0.58,+5.60) but crew points term -3.88pp/sd (CI -4.79,-1.94): contradictory for two collinear measures. NOT EVALUABLE (no 25/26 data); no effect claimed.
R2-10 recent form (last 5 vs last 20) + empirical over-rate at the line: UD -1.2 [-4.4] / -1.9 [-5.3]; PP -0.6 / -1.4; Sleeper -8.3; Fliff +3.3 [+0.4] (26/27 only). Pooled empirical-rate slope +0.54 (+0.05,+1.04) / +0.08 (n.s.). REJECT.
Multiplicity: 15 evaluable feature sets x (UD 2 seasons + PP 2 + Sleeper 1 + Fliff 1) = 90 leg-level G1 cells; the only positive-p5 cells (Fliff M01 +2.9 [+0.02], Fliff R2-10 +3.3 [+0.4], PP R2-3 26/27 +0.3 [+0.06]) are 26/27-only or fail the other season: 3 observed vs about 4.5 expected by chance at a one-sided 5% level.

## VERDICT TABLE BY APP (leg-level G1 = dLL x1e4 of the nested tilt vs recalibrated hd, rk<=12; slip stage only for UD and only after a G1 pass)
Legend: P = passes both seasons (p5>0), F = fails, d = data-limited (26/27 only or < 2,500 rows), - = not run. Betr: no graded legs (J01) so every idea is "-".
| Idea | UD G1 25/26 [p5] | UD G1 26/27 [p5] | UD slip stage | PrizePicks | Sleeper (26/27 only) | Fliff (26/27 only) | Betr | Verdict |
|---|---|---|---|---|---|---|---|---|
| V01 (CLV harness) | n/a (diagnostic) | n/a | n/a | line CLV adverse both seasons | n/a | n/a | - | REJECT as screen, KEEP diagnostic |
| A20 per-prop blend | -0.3 [-4.4] | +2.0 [-22.8] d | not run | F (-5.9 / +0.4) | F | F | - | REJECT |
| D01 EV optimiser | slip 2P +0.5 / 4F -0.1 (control) | | G2 false | - | - | - | - | REJECT |
| D03 pair dependence (+D01 cov) | pairs: -9.9e-4 / +10.1e-4 | | 2P -4.4, 4F +4.9 (p5 -2.4), G2 false | - | - | - | - | REJECT (4F shadow-watch) |
| A13 residual (+anchored) | -0.2 [-4.0] | -9.5 [-15.9] | not run | F | F | F | - | REJECT |
| A17 teammate-out mixture | -0.3 [-1.5] | +1.0 [-0.1] | not run | F | F | F | - | REJECT |
| M01 blowout minutes | -1.5 [-4.1] | -0.4 [-3.3] | not run | F | F (+3.1 [-0.3]) | F (+2.9 [+0.02]) | - | REJECT |
| A08 void model | AUC .754->.789 (not-flagged) +21.3 [+8.2] | +0.8 [-8.9] | not testable | - | - | - | - | REJECT |
| K01 rung choice | leg G1 empty | | 2P -1.4 / 4F -2.1 / fill_by_cv -27 / -24; 0 of 20 cells > 0 both seasons | - | - | - | - | REJECT |
| N01 defender ratings | -1.4 [-2.5] | -0.5 [-1.1] | not run | F | F | F | - | REJECT |
| A18 top-down | +2.0 [-3.2] | -5.8 [-12.4] | not run | F | F | F | - | REJECT |
| R2-1 app vs sportsbook line gap | +2.2 [-0.4] | -26.7 [-55.0] | not run | F | F | F | - | REJECT (neg. pooled slope both seasons: watch) |
| R2-2 app line move | no 25/26 data | UD slope -1.35pp/sd [-3.23,-0.06], moved-against +3.5pp | not testable | slope -0.27 n.s. | slope -0.51 [-1.11,-0.05] | +0.04 n.s. | - | NOT EVALUABLE, SHADOW-WATCH |
| R2-3 market disagreement | +2.9 [-0.9] | +2.7 [-20.8] d | not run | F (+0.3 [+0.06] in 26/27, -1.3 in 25/26) | F | F | - | REJECT |
| R2-4 minutes uncertainty | -0.6 [-1.7] | -1.1 [-3.5] | not run | F | F | F | - | REJECT |
| R2-5 rest/schedule | -4.0 [-8.6] | -6.1 [-9.5] | not run | F | F | F | - | REJECT |
| R2-6 return from absence | -1.6 [-3.0] | 0.0 [-0.1] | not run | F | F | F | - | REJECT |
| R2-7 home/away split | -0.5 [-1.9] | -0.9 [-3.5] | not run | F | F | F | - | REJECT |
| R2-8 pace/defence matchup | +2.7 [-0.6] | -6.7 [-12.1] | not run | F | F | F | - | REJECT |
| R2-9 referee crew | no 25/26 data | pooled +3.5 / -3.9 (contradictory) d | not testable | - | - | - | - | NOT EVALUABLE |
| R2-10 form + empirical rate | -1.2 [-4.4] | -1.9 [-5.3] | not run | F | F | F (+3.3 [+0.4], 26/27 only) | - | REJECT |

## SUMMARY
- 0 of the 10 queued audit ideas (A20, D01, A13, A17, M01, D03, A08, K01, N01, A18; V01 is a harness) and 0 of the 10 new ideas pass G1 in both seasons on any app; no slip-stage G2 pass; no candidate to adopt or shadow for production. Together with round 1 (9 rejects + V01) 30 items have now been tested without an honest edge over hd.
- Nearest misses (not adopted): D01/D03 4F ev_cov (+4.9 dROI, DD 27.7u vs 45.7u, fails p5/deflation/RC and 2P goes the opposite way); R2-2 app line-move (UD+Sleeper same sign, 26/27 only); R2-1 negative line-gap slope (both UD seasons, nested fit unstable).
- Structural finding for the owner (V01/V01b): top-ranked legs show adverse closing line movement on the apps' own lines in BOTH seasons (UD rk<=5: -0.37 lines in 25/26, -0.05 in 26/27; PP -0.52 / -0.04); the +ROI is not corroborated by CLV, and ~40% (25/26) / ~16% (26/27) of UD lines move after the P3 window.
- Data gaps that block further tests: referee assignments and app morning snapshots start 2026-10; exact-line market p only ~1.2k UD legs in 26/27; no voided legs for 25/26.
- Next 5 ideas: (1) re-test R2-2 on app morning snapshots after ~120 days and as a veto (drop legs whose app line moved to an easier number after the window); (2) build the void-aware slip simulator (smaller-slip payout) to test A08 at slip level; (3) a window-vs-later-snapshot test: re-price the same slate with the close board to see how much of the ROI survives the adverse line move; (4) refit a hd-side adjustment for line softness (R2-1 sign) as a post-hoc shrink; (5) a non-linear (GBM-class) A13 on the 26/27 market-anchored subset once exact-line coverage exceeds ~10k legs.
