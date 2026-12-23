# AGENT ONLINE LOG R8 - online slip-strategy research, round 8 (Sonnet 5.5, WebSearch/WebFetch only), 2026-12-22 PT evening

Script nba/research_online_r8.py (STAGE=FEAT|EXPO|ARB), run only through nba-research-run.yml. Reuses research_gap_r2lib/common (as-of features, nested monthly walk-forward logistic tilt, placebo, pool-method slip evaluator, RC deflation). Tables (new, insert-only): nba_research.x_gap_r8_g1_{ud,pp,pp2}, x_gap_r8_coef_*, x_gap_r8_expo_{m,p}, x_gap_r8_arb_{c1,c1b,c2,c3}. No builder, production table or other workflow touched. Runs: FEAT UD 51231882357, EXPO 51231887525, ARB 51231877487, FEAT PP (two identical reruns, tables pp and pp2). Data legs_graded UNION legs_graded_live to 2026-12-21, regular-season days, hold-out 12-10..12-21 inside.

## 1. Online research (what is new vs entries 1-6 and the R14-R17 / ATLAS / GAP logs)
Sources read: Stokastic best-player-prop-projections and pick'em correlation pages; OddsShopper pick'em projection changes; statz.ai fantasy-vs-sportsbook gap and early-season small-sample guide; RotoWire first-game-back (2014, 18 players, no minutes data); CMU capstone on prior-game minutes and fatigue; arXiv 2603.26620 (Long, optimal parlay wagering); NIH/arXiv fatigue papers (already cited); Underdog help article on payout differences (not fetchable: allowlist). Reddit (r/dfsports, r/PrizePicks, r/UnderdogFantasy) and SSRN did not come back from WebSearch; no sharp-user content was retrievable, stated plainly.
Take-aways: (a) nothing published gives a quantified pick'em edge; every page is promotional or small-sample. (b) statz.ai: sportsbook-vs-projection gaps of 8-15% are only "flags", early-season lines correct around games 20-30, last-season data stays relevant. (c) Long (arXiv): optimal multi-bet stakes factor into single-event Kelly; a combination should include only legs that are individually active (positive edge): transferable as a "no weak leg inside a slip" gate, but it assumes independent events and fixed odds. (d) CMU: prior-game minutes effect on plus-minus has opposite signs in linear vs XGBoost models, i.e. no reliable fatigue signal; rest days not significant. (e) RotoWire: star players beat their average in the first game back, lower tier mostly under: tiny sample, DFS fantasy points not props.

## 2. Idea screen: feasibility with our data and exact as-of test
| # | Idea (source) | Already in logs? | Data | Verdict / as-of test |
|---|---|---|---|---|
| 1 | Line-move / stale line across apps | UD vs PP/SL/FL leg and slip (entries 2,5; ATLAS) ; open-to-close needs timestamps | pp_line_history has no timestamp; board_snapshots morning/window only 2 min apart in 26/27 | BLOCKED for move; own-line change vs the player's previous posted line is NEW: tested (N1) |
| 2 | Cross-app discrepancy vs sharp books | entries 2,5, B01, N01gap | market_consensus window | leg-level realised table by gap bucket added (C3) |
| 3 | Goblin/demon/discount pricing | rejected on owner rule (never on slip screen) | legs_graded mult | equal-line price comparison UD vs PP (C1) as an arbitrage check, no use of demon/goblin on slips |
| 4 | Flex vs Power by pick count | R14-R17 STRUCTURE, ADD72 | done | skip |
| 5 | Correlation-aware construction | entry 1, ATLAS 2-5 (rho 0.02, SHADOW) | done | skip; NEW: team-exposure cap as a frustration control (EXPO) |
| 6 | Bankroll for correlated entries | staking rules (owner), F01 effective bets | done | skip |
| 7 | Injury-news latency | entries 5-6, x_online_status, A08 void | feed live, no 26/27 backlog | skip |
| 8 | Minutes restriction / return from injury | N06ret (rest>=8d), minutes model (entries 5-6) | game log | NEW depth version: team games missed before today and before the previous game (N5) |
| 9 | Back-to-back / rest | N05rest, entry 3 | done | skip; NEW prior-game minutes load / OT (N4) |
| 10 | Ref and pace | N09ref, N08matchup | done | skip |
| 11 | Early-season staleness (statz.ai) | not found by grep | team games played as-of | NEW (N3) |
| 12 | Slate size / weekday (public-money argument) | 3 grep hits, no feature | GL keys per date | NEW (N2) |
| 13 | Published payout-table errors | none found online; UD help page on payout differences not fetchable | legs_graded.mult by line_type | equal-line price gap measured instead (C1) |
| 14 | Kelly "active-leg" principle (arXiv) | not tested | n/a | next round, see list |

## 3. Five executed tests (standard gates: nested monthly walk-forward, both seasons, paired day-block bootstrap, placebo for passers, RC family; hold-out inside)
Gate G1 (leg level): p5 of the log-loss gain over the recalibrated hit_rate_d baseline must be > 0 in BOTH 25/26 and 26/27 at rk<=12; only passers go to the slip stage with placebo, RC deflation and hold-out. No feature passed, so no slip stage, no placebo and no deflation arithmetic were needed (deflated ROI is n/a, stated rather than invented). Void-aware: legs_graded_live excludes voided legs (survivorship); the iid/status-aware void layer of A08 was NOT re-applied here, because nothing reached the slip stage.
Gain in log-loss x1e4 (positive = feature helps), 90% day-block CI lower bound p5, rk<=12:
| Feature family (as-of) | UD 25/26 (p5) | UD 26/27 (p5) | PP 25/26 (p5) | PP 26/27 (p5) | Verdict |
|---|---|---|---|---|---|
| N1 own-line change vs previous posted line (chg1, chg5 mean of last 5) | -2.33 (-5.06) | +0.07 (-6.36) | +0.71 (-2.71) | -0.26 (-3.74) | REJECT |
| N2 slate size and weekend (ngames, wkd) | -0.86 (-2.21) | -0.89 (-2.75) | +0.44 (-2.05) | -0.93 (-4.09) | REJECT |
| N3 season stage (team games played, <12 flag) | -0.76 (-1.91) | -1.81 (-3.57) | -0.68 (-3.95) | -0.24 (-2.78) | REJECT (26/27 UD significantly worse) |
| N4 prior-game minutes load, b2b interaction, OT proxy | -1.57 (-4.05) | -0.36 (-1.50) | -3.76 (-6.93) | -0.21 (-1.76) | REJECT |
| N5 games missed before today / before previous game (return depth) | -1.71 (-3.15) | -1.06 (-2.08) | -1.79 (-4.18) | +0.68 (-0.34) | REJECT |
Mean fitted coefficients are |coef| <= 0.05 (UD): the feature weights are noise-sized. rk<=5 scope: also negative or CI spanning 0 in every cell except UD N1 26/27 +3.64 (p5 -4.26) against -4.17 in 25/26. Coverage 0.70-1.00 per feature. Conclusion: hit_rate_d already absorbs the line-history, schedule-position and minutes-load information; there is nothing to add from these families. The nested baseline is the stricter comparator (recalibrated hd), as in GAP round 2.

### Exposure-cap test (frustration control, STAGE=EXPO), UD pool-method proxy (base is the proxy evaluator, NOT builder v3.7; it does not reproduce ADD72 exactly)
Cap = max number of slips per day in which one team appears (tcap1/2/3), plus tcap2 with double slips per day. As-of qualification, same pool, paired vs uncapped on the same legs. T .55 RK5 (the other two cells, T .54 RK5 and T .535 RK4, behave the same):
| struct | variant | slips/day | ROI | 25/26 | 26/27 | lose days % | run | max DD u | paired dROI [90% CI] | hold-out |
|---|---|---|---|---|---|---|---|---|---|---|
| 2P | BASE | 2.9 | +18.5 | +15.7 | +26.3 | 35 | 6 | 27.5 | | |
| 2P | tcap2 | 2.9 | +15.0 | +11.0 | +26.3 | 37 | 6 | 27.5 | -3.5 [-6.9,0.0] | 0 |
| 2P | tcap1 | 2.6 | +5.5 | +0.7 | +24.4 | 42 | 6 | 32.5 | -13.7 [-25.1,-2.2] | -61.9 |
| 4F | BASE | 4.0 | +16.4 | +14.4 | +43.0 | 58 | 6 | 45.7 | | |
| 4F | tcap2 | 2.9 | -2.4 | -7.5 | +50.0 | 66 | 8 | 65.8 | -18.1 [-29.1,-7.9] | +3.5 |
| 4F | tcap1 | 1.6 | +5.4 | +2.5 | +24.5 | 70 | 16 | 29.0 | -14.2 [-28.7,-0.7] | 0 |
| 3F | BASE / tcap2 / tcap1 | 2.8 | -1.2 / -4.4 / -3.2 | | | 53 / 54 / 47 | 6 | 28 / 32 / 30 | -3.1 [-6.5,+0.5] (tcap2) | |
Reading: a team-exposure cap lowers ROI (its CI excludes 0 on the negative side for 2P tcap1, 4F tcap1/tcap2), does NOT shorten losing runs or reduce max DD (4F tcap2 DD 65.8 vs 45.7, run 8 vs 6), and only 4F tcap1 lowers DD in units (29.0 vs 45.7) because it cuts volume to 1.6 slips/day (2P tcap1 DD rises 27.5 to 32.5). The drought/frustration is not driven by same-team concentration. REJECT. No placebo run (the rule is a construction constraint, and the paired CI already excludes a positive effect).
Note: 3F is negative in the base (-1.2%), consistent with the 3-pick flex finding in ADD72; 5F ~0.

## 4. Three cross-app arbitrage checks with realised outcomes (STAGE=ARB, regular season days, both seasons, both sides present in legs_graded)
### C1 equal-line price arbitrage: same player, prop, side AND line on UD and PP (outcome identical by construction, only the price differs); about 207k matched leg pairs (137k in 25/26, 70k in 26/27)
Gap = PP mult minus UD mult. Single-leg ROI at each app's own multiplier (breakeven leg win rate is ~.56, so all ROIs are negative; only differences matter):
| season | bucket | n | wr | ROI at UD mult | ROI at PP mult | ROI best of two |
|---|---|---|---|---|---|---|
| 25/26 | PP pays >0.2 more | 17,507 | .444 | -22.9% | -8.8% | -8.8% |
| 25/26 | PP pays 0.05-0.2 more | 9,098 | .462 | -20.0% | -13.8% | -13.8% |
| 25/26 | same price | 93,196 | .503 | -11.4% | -11.4% | -11.3% |
| 25/26 | UD pays more | 17,045 | .519 | -11.3..-13.0% | -15.7..-28.0% | -11.3..-13.0% |
| 26/27 | PP pays >0.2 more | 15,818 | .383 | -33.5% | -17.0% | -17.0% |
| 26/27 | PP pays 0.05-0.2 more | 20,925 | .491 | -19.3% | -12.9% | -12.9% |
| 26/27 | same price | 18,002 | .509 | -14.4% | -14.3% | -14.1% |
| 26/27 | UD pays more | 15,026 | .28-.48 | -15.6..-20.8% | -20.7..-38.5% | |
By line-type pair (n>=300): UD lower_payout vs PP regular (20,328 legs in 26/27, 11,705 in 25/26, wr .503/.506): PP regular pays more, ROI -10.1% vs -18.6% in 26/27 and -9.6% vs -19.9% in 25/26. UD higher_payout vs PP regular: UD pays more (-8.5% vs -11.7%, 25/26). The big gaps are PP demon/goblin vs UD higher/lower payout (e.g. UD higher_payout vs PP demon wr .279 in 26/27).
Routing the same leg to the app that pays more gains +3.4 points per leg [90% day-boot +2.9,+3.9, 206 days] over always using UD; mechanically non-negative, and the gain is in both seasons.
Reading and caveats: this is the only real price inefficiency found, but (i) PP legs_graded.mult is a per-leg proxy (1.786 for regular, a payout-map value for demon/goblin), not a settled PP payout; PP entries pay from a fixed table, so the equivalence is approximate; (ii) owner rule forbids PP goblin/demon on slips, which removes the large buckets; what remains usable is UD lower_payout legs against PP regular (about +9 points per leg on 20k legs) and UD higher_payout vs PP regular (UD better); (iii) a slip lives on one app, so per-leg routing means PP slips built from legs that UD underprices, and PP is capped at ~4/day with negative hold-out; (iv) no slip-level ROI was measured. Verdict: LEAD for round 9 (paired slip-level routing test), not adopt.
### C2 cross-app middles (Over on the lower-line app + Under on the higher-line app, main = median regular line per player/prop/day)
P(middle) and expected wins of the two legs (breakeven sum of expected wins is ~1.12 at .56 each):
| pair (over app / under app) | delta | season | n | P(middle) | wr over-low | wr under-high | exp wins |
|---|---|---|---|---|---|---|---|
| UD / PP | 1.0 | 25/26 | 637 | .072 | .534 | .538 | 1.072 |
| UD / PP | 2+ | 25/26 | 67 | .119 | .507 | .612 | 1.119 |
| UD / PP | 1.0 | 26/27 | 273 | .051 | .465 | .586 | 1.051 |
| UD / PP | 2+ | 26/27 | 137 | .124 | .577 | .547 | 1.124 |
| UD / SL | 2+ | 26/27 | 121 | .149 | .579 | .570 | 1.149 |
| PP / UD | 1.0 | 25/26 | 691 | .069 | .543 | .527 | 1.069 |
| PP / SL | 1.0 | 26/27 | 557 | .057 | .517 | .540 | 1.057 |
| PP / FL | 1.0 | 26/27 | 195 | .072 | .497 | .574 | 1.072 |
| SL / PP | 1.0 | 26/27 | 676 | .046 | .484 | .562 | 1.046 |
(30 rows in x_gap_r8_arb_c2.) A middle needs both legs; exp wins ~1.05-1.07 at a 1-point gap, below the 1.12 breakeven (about -5%); at gap >=2 exp wins are 1.12-1.22 (around or above breakeven) but n is 15-137 per cell and 2+ gaps occur on ~3 legs a day. Pick'em has no single-leg entry (UD forbids single-leg slips), so a true lock is not constructible. Verdict: no executable arbitrage; REJECT as a strategy, keep as a data point (middle chance at delta 1.0 is 4-7%).
### C3 pick'em main line vs sharp consensus main line (window), realised win rate by side-aligned gap (+ = app line easier for the leg side), rk<=12 regular legs
| app | season | gap bucket | n | wr | hre | resid | consensus p |
|---|---|---|---|---|---|---|---|
| UD | 25/26 | 0 | 18,373 | .510 | .507 | +.004 | .502 |
| UD | 25/26 | +1 | 5,275 | .513 | .527 | -.014 | .537 |
| UD | 25/26 | >=+1.5 | 1,368 | .504 | .545 | -.042 | .589 |
| UD | 26/27 | >=+1.5 | 55 | .618 | .508 | +.110 | .542 |
| PP | 25/26 | >=+1.5 | 1,490 | .524 | .520 | +.004 | .592 |
| PP | 26/27 | +1 | 564 | .525 | .508 | +.017 | .525 |
| SL | 26/27 | >=+1.5 | 2,520 | .826 | .835 | -.009 | .784 |
| FL | 26/27 | +1 | 2,243 | .573 | .557 | +.016 | .557 |
Reading: when the app line is easier than the sharp main line by >=1.5, the exact-line consensus probability (.59) over-states the realised win rate (.50-.52) in 25/26 on both UD and PP; the same legs in 26/27 are tiny samples (n=55) with the opposite sign. An easy line is not a free edge: it usually reflects news or alt-line extrapolation. The model hre already sits between. No consistent two-season sign, REJECT (kept in the earlier consensus-veto SHADOW only).

## 5. Per-app table (round 8 contributes no new adopt; best existing candidates for reference, numbers from R17 / ATLAS 5 / GAP, in-sample unless stated)
| app | structure | slips/day | ROI (deflated) | 25/26 | 26/27 | lose days % | longest run | max DD | verdict |
|---|---|---|---|---|---|---|---|---|---|
| UD | 16-source list, count cap N6, W0 stakes (R17) | 6.0 | +22.5 (+14.5) | +26.8 | +19.0 | 52 | 5 | see R17 | existing SHADOW, unchanged |
| UD | UD2 power n10 + veto vebA (R14 FT14-1) | 6.2 | +32.6 (+17.1) | +36.7 | +17.8 | 41 | 6 | 38u | frozen shadow, unchanged |
| UD | + team-exposure cap (this round, proxy 2P) | 2.9 | +15.0 vs +18.5 base | +11.0 | +26.3 | 37 | 6 | 27.5u | REJECT |
| UD | N1-N5 feature tilts | | no leg-level gain | | | | | | REJECT |
| PP | PP2P/3P/4F/5F any gate (R14) | | reject; caps ~4/day | | | | | | no change; N1-N5 also no gain |
| Sleeper | not run: payout unconfirmed, 54 days only, cannot satisfy two-season rule | | | | | | | | no change (cross-app price table C2/C3 only) |
| Fliff | same | | | | | | | | no change |
| Betr | no graded rows | | | | | | | | n/a |

## 6. Ranked idea list for round 9
1. Paired slip-level leg routing UD <-> PP at equal lines (C1): veto UD lower_payout legs whose equal-line PP price is better and place them on PP regular; needs the PP payout table (not the proxy mult) and the PP daily cap. Expected effect measured here only per leg (+3.4 pts, +9 pts for lower_payout vs PP regular).
2. Active-leg gate (Long, arXiv): require every leg in a slip to pass an individual per-leg value floor (min over legs of hd*mult, not the average); a replace-the-weakest-leg paired test inside UD2/UD4. As-of: floor from earlier-month calibration only.
3. Re-run C3 (easy-line-vs-sharp, >=1.5) when 26/27 reaches ~400 such legs; 25/26 says -4 pts vs hre, 26/27 +11 on n=55, so a gate rule needs a forward read, not a backtest.
4. Log displayed vs settled UD multiplier per placed slip (Underdog help page documents payout differences; we could not fetch it) to detect payout-table drift and line-type mispricing in live data; start recording in the placement path.
5. Timestamped UD/PP line snapshots (T-180, T-90, T-30) to test stale-line / move direction without the 2-minute morning/window limit; needs the feed, not new modelling.
Rejected in this round (do not repeat): own-line change vs previous line, slate size/weekday, season stage, prior-game minutes load / OT, games-missed return depth, team-exposure caps, cross-app middles, equal-line consensus-gap bucket rules.

## 7. Limits and honesty notes
- Reddit and SSRN content not retrievable through WebSearch/WebFetch; online evidence is practitioner and small-sample.
- The nested baseline is hit_rate_d recalibrated monthly; a feature that fails here can still help a model that lacks hd, but production ranking uses hd.
- Slip-stage numbers (EXPO) use the pool-method proxy evaluator, not builder v3.7; in-sample qualification, paired vs same-pool base, no placebo, no void layer.
- C1 PP multiplier values are payout-map proxies; claim is per-leg price difference only.
- 26/27 is ~60 days for UD/PP and 54 for SL/FL; all 26/27 cells with n<200 are noise-level.
- Two identical PP FEAT runs (tags pp, pp2) were dispatched after the first dispatch could not be matched to a run id; results identical in design.
