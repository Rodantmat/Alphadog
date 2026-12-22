# AGENT ROI LOG (front: internal data analysis / ROI finding) - started 2026-12-22

## Entry 1 - 2026-12-22 (all in nba_research.legs_graded, regular lines unless said; v = avg(won x MM), MM=mult/1.7857 for UD and PP goblin/demon, 1.0 for PP regular)
### A. Bucket mining (side, prop, line_type, cumulative rank<=k by hit_rate_est), qualified = v>=thr in 25/26 (n>=60) AND 26/27 (n>=15)
| app / line type | buckets tested | qual v>=.52 | v>=.535 | v>=.55 |
|---|---|---|---|---|
| PP regular | 168 | 50 | 17 | 4 |
| PP goblin | 56 | 0 | 0 | 0 |
| PP demon | 56 | 3 (Over threes_made rk<=5/8/12, v .52-.55) | 0 | 0 |
| UD regular | 140 | 30 | 15 | 3 |
| UD higher_payout | 112 | 8 (Under reb_ast rk<=1..12 and 3 more) | 5 | 2 |
| UD lower_payout | 112 | 0 | 0 | 0 |
Verdict: lowering T below .535/.54 adds nothing usable: break-even per-leg v is ~.535 for UD 2-pick standard (3.5x) and ~.54 for PP 5-Flex, so v .52-.535 buckets lose at slip level. Goblin/demon, UD lower_payout: reject (market prices them fairly; lower_payout MM<.75 wins 77% but v .48). UD higher_payout: only Under reb_ast (rk<=5 v .540/.574, n 974/173) - tiny, shadow at most.
### B. Deeper ranks / lower T on PP (research_pool_slips.py, PP regular, Flex, ns 3/6)
| set | slips/day | ROI (5F ns6) | 25/26 | 26/27 | 
|---|---|---|---|---|
| T.54 RK5 (current) | 5.5 | +11.5% | +8.9% | +21.2% |
| T.54 RK8 | 5.9 | -4.4% | -8.1% | +9.0% |
| T.54 RK12 / RK20 | 5.9 | -4.0% | -7.7% | +9.0% |
| T.53 RK12 (+demon) | 6.0 | -7.7% | -15.7% | +20.8% |
Same pattern for 4F and 6F (25/26 negative). Verdict: REJECT deeper ranks / lower T on PP. (In-sample both.)
### C. Line-value bands (side, prop, exact line, rank<=8, v>=.55 both seasons, n>=40/15): 20 cells on PP+UD of ~800 tested; expected false positives under null ~40 -> NOISE, reject.
### D. Player trailing (prior 10 rows same player/prop/side/line_type, trn>=8): trailing win rate is a real, season-stable signal on legs ranked top-8 by hre
| tr band | PP v 25/26 | PP v 26/27 | UD v 25/26 | UD v 26/27 |
|---|---|---|---|---|
| <.35 | .476 | .507 | .469 | .472 |
| .35-.5 | .499 | .502 | .507 | .512 |
| .5-.65 | .515 | .517 | .508 | .494 |
| >.65 | .536 | .527 | .536 | .530 |
UD Under pra/points/pts_ast/pts_reb with tr>=.7: v .541-.556 (25/26) and .536-.565 (26/27), n 1100-3100 / 160-450.
PP: no trailing bucket reaches .54 in both seasons (0 added buckets).
### E. Added trailing pool on top of current pool (nba/research_roi_trail_pool.py; base T.54 RK5 NB=3, added TA=.54 TR=.7 TW=10, NAD=3 slips, <=1 shared player incl. vs base slips). UD in-sample:
| struct | base slips/d | base ROI | base 25/26 | base 26/27 | added slips/d | added ROI | add 25/26 | add 26/27 | combined slips/d | comb ROI | comb lose% | run | maxDD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 Std | 2.98 | +16.3% | +9.5% | +41.0% | 2.89 | +13.0% | +3.6% | +49.6% | 5.67 | +14.7% | 42% | 6d | 65u |
| 4 Flex | 2.20 | +11.2% | +8.4% | +23.3% | 2.86 | +10.0% | +4.7% | +35.0% | 4.71 | +10.6% | 59% | 9d | 47u |
(T.535 RK4 base, 3F/5F/6F: add 3F -2.1%, 5F +6.1%, 6F +17.6% but 83% losing days -> reject 3F; 5F/6F not stable.)
Parameter sensitivity of the ADDED set ROI (2S / 4F): TR.6 +3.3/+7.4, TR.8 +7.7/+6.5, TW20 -2.2/-7.2, TW5(TR.8) +6.5/+13.0, TA.535 +7.8/+2.1, base +13.0/+10.0. Positive in 5 of 6 variants for 2S, but fragile.
### F. WALK-FORWARD (weekly requalification from Nov 8, ~4 weeks only): UD 2S added +31.3% (2.7 slips/d, 27d, 26% losing days, run 2d, DD 5.5u) vs UD 2S base pool -3.7%; combined +12.8%. UD 4F added -20.4%, base -4.7%; 5F/6F negative. PP WF: base 5F +10.6% but all other PP structs negative, added trailing slips all negative (-23% to -56%) -> PP trailing REJECT; PP pool largely in-sample.
VERDICT: UD 2-pick Std trailing pool = SHADOW (best candidate; only structure that is positive in-sample both seasons AND in the short walk-forward). UD 4F trailing: shadow-weak. UD 3F/5F/6F, all PP additions, goblin/demon, line bands, lower T: reject.
NEXT: (1) widen UD 2S WF test with weekly requal on 25/26 (train on 24/25 not available -> use first 100 days of 25/26 as train) to get a longer walk-forward; (2) trailing window blends (5/10/20) as a continuous score instead of cutoff; (3) Sleeper/Fliff derived from UD trailing legs (needs confirmed payouts); (4) trailing + opponent/rest interaction; (5) check overlap with live final_slips_build to avoid double-counting players.


## Entry 2 - 2026-12-22 ROUND 2 (evaluator nba/research_roi_trail2.py; ALL UD line types like the live sets; monthly walk-forward WF = qualify + any tuning only on data before each test block, 100-day warm-up, test blocks 2026-02..12-16 = 118 days: 64d in 25/26, 54d in 26/27; slips/day and ROI per 1u slip)
Method: score = hre * exp(A*(blend-.5)) re-ranks legs inside the qualified buckets (no cutoff). blend = weighted mean of Bayes-shrunk trailing win rates (same player/prop/side/line type). Schemes: W1 = L5/L10/L20/season-to-date weights 1/.25/.25/.1 (my reading of "season-weighted 1.0/0.25/0.25/0.1"), L10 only, EQ = equal. A in 0,2,5,10,30. Paired bootstrap over days vs A=0.
CAVEAT: my re-implementation of the live qualification gives in-sample UD2 +15.8% (25/26 +17.5, 26/27 +10.5) and UD4 +31.4%/+21.1% depending on sharing, not exactly ADDENDUM72 (+17.8%/+19.4%); tie-breaks/pooling differ. WF A=0 baselines are therefore "my evaluator's".
### 1. Leg level (qualified UD2 buckets T.54 RK5, test blocks only, v by blend bin)
| scheme | season | <.45 | .45-.5 | .5-.55 | .55-.6 | >.6 |
|---|---|---|---|---|---|---|
| L10 | 25/26 | .483 (1333) | .636 (73) | .506 (1006) | .526 (638) | .539 (832) |
| L10 | 26/27 | .454 (315) | .396 (20) | .560 (286) | .541 (152) | .564 (311) |
| EQ | 25/26 | .497 | .514 | .504 | .519 | .534 |
| EQ | 26/27 | .457 | .491 | .585 | .459 | .582 |
Real, season-stable gradient (bottom bin ~.45-.50 vs top .53-.58); most of the value is DROPPING low-trailing legs from qualified buckets.
### 1b. Slip level, standalone set, WF (A=0 is the live ranking)
| set | scheme | A=0 | A=2 | A=5 | A=10 | A=30 | tuned monthly |
|---|---|---|---|---|---|---|---|
| UD2 x3 | L10 | -5.4% | +26.2% | +26.2% | +28.5% | +31.9% | +23.7% |
| UD2 x3 | EQ | -5.4% | +24.2% | +19.7% | +16.8% | +11.2% | +13.7% |
| UD2 x3 | W1 | -5.4% | n/a | +18.4% (25/26 +12.7, 26/27 +25.2) | n/a | n/a | n/a |
| UD4 x6 | L10 | +4.1% | +21.8% | +21.9% | +21.6% | +22.9% | +19.5% |
| UD4 x6 | EQ | +4.1% | +14.4% | +17.7% | +14.2% | +17.3% | -1.2% |
| UD4 x6 | W1 | +4.1% | +13.2% | +16.5% | +23.5% | +19.8% | -6.2% |
Both seasons positive in 25/26 and 26/27 for every UD2 cell and nearly all UD4 cells. Paired bootstrap (mean units/day gain vs A=0, CI95): UD2 L10 A=5 +0.95 [+0.10,+1.78] P(<=0)=.01; UD2 EQ A=2 +0.89 [+0.01,+1.72]; UD4 L10 A=5 +1.01 [-0.31,+2.34] P=.06; UD4 W1 A=10 +1.10 [-0.30,+2.45] P=.06. Monthly-tuned A is WORSE than fixed A (picks noise) -> use one fixed moderate A. In-sample (fixed qualification, both seasons, selection bias): A>0 does NOT beat A=0 for UD2 (+15.8% vs +12..+22%) so the gain is a walk-forward/requalification-robustness effect, not an in-sample edge.
### 2. Longer WF training (UD, A=5 W1 vs A=0, monthly requalification)
| warm-up days | UD2 base | UD2 +trail score | UD4 base | UD4 +trail score |
|---|---|---|---|---|
| 60 (158d test) | -11.0% | +14.3% (+8.7/+25.2) | -3.7% | +15.1% (+10.5/+25.1) |
| 100 (118d) | -5.4% | +18.4% (+12.7/+25.2) | +4.1% | +16.5% (+10.1/+25.1) |
| 140 (78d) | +1.3% | +23.0% (+18.2/+25.2) | +13.1% | +29.9% (+39.5/+25.1) |
Hard-cutoff trailing ADDED pool (round 1 idea, TR.7 TA.54 TW10) in the same WF: UD2 adds -2.8%/-3.9%/-15.4% (warm 60/100/140), UD4 adds -3.8%/-12.2%/-39.0% -> the round-1 +13% was in-sample. REJECT the hard-cutoff added pool.
### 3. Sleeper / Fliff derived from UD regular legs (T.53 RK7, 5-pick Flex x10/day, PP Flex proxy 10/2/0.4, UNCONFIRMED payouts; legs filtered to the app board only for the 54 days with board history, assumed on-board before)
| app | scheme | WF A=0 | WF best A | in-sample A=0 | in-sample best |
|---|---|---|---|---|---|
| Sleeper | W1/L10 | -18.8% | -11.2% (W1 A=10) | +18.5% | +18.5% (A=0) |
| Fliff | W1/L10 | -18.6% | -14.5% (L10 A=5) | +14.2% | +15.9% (L10 A=2) |
Trailing score does not rescue it; WF negative at every A. REJECT (stay shadow only, do not scale).
### 4. Live-set combination UD2 then UD4 (share<=1, cap 2/day; = final_slips_build logic), true combined
| variant | WF ROI | WF 25/26 | WF 26/27 | slips/d | lose% | run | DD | in-sample ROI (218d) | in-sample lose/run/DD |
|---|---|---|---|---|---|---|---|---|---|
| live (A=0) | +7.0% | -1.9% | +18.5% | 8.62 | 55% | 11d | 76.3u | +25.5% | 43%/5d/18.5u |
| + hard-cutoff ADD4 | +5.4% | -2.4% | +15.9% | 9.34 | 50% | 11d | 65.0u | +24.7% | 41%/5d/18.5u |
| + ADD2 + ADD4 | +3.4% | -2.5% | +11.6% | 11.12 | 49% | 11d | 67.9u | +22.8% | 41%/8d/21.0u |
| trail score UD2 only L10 A=5 | +10.3% | +7.7% | +13.8% | 8.56 | 54% | 10d | 37.8u | +20.4% | 48%/10d/47.9u |
| trail score UD2 only L10 A=10 | +12.4% | +10.5% | +15.0% | 8.56 | 53% | 6d | 30.5u | n/a | n/a |
| trail score both L10 A=2 | +13.6% | +10.5% | +17.6% | 8.55 | 48% | 4d | 66.3u | +16.3% | 49%/9d/43.2u |
| trail score both L10 A=5 | +12.7% | +10.6% | +15.5% | 8.56 | 53% | 5d | 43.5u | +20.1% | 47%/9d/40.1u |
| trail score both W1 A=5 | +6.1% | +3.0% | +10.2% | 8.56 | 55% | 7d | 80.1u | +15.5% | 48%/9d/61.7u |
Paired vs live (units/day, CI95): L10 UD2-only A=10 +0.47 [-0.36,+1.29] P(<=0)=.14; L10 both A=2 +0.56 [-0.70,+1.76] P=.18; W1 both A=5 -0.08 (none). With sharing, UD2 takes the best trailing legs and UD4 gets leftovers, so the combined gain is much smaller than the standalone gains (+20-30 pts) and not significant. Order UD4 first then UD2: L10 both A=5 +16.2% vs live +7.8% but W1 variants worse (+2..+6%).
VERDICT round 2: (a) continuous trailing score inside qualified buckets beats the hard cutoff and is the only trailing idea that survives WF -> SHADOW UD2 x3 with L10 trailing re-rank (A=5): standalone WF +26.2% (25/26 +31.0, 26/27 +20.6), 3 slips/d, lose 41%, run 5d, DD 16.8u. (b) UD4 trailing re-rank: shadow-weak (CI includes 0). (c) hard-cutoff added pool, Sleeper/Fliff derived: REJECT. (d) do NOT replace the live ranking yet: combined live+score gain is +3 to +6 pts and not significant; ADD-ONS dilute.
CAVEATS: single 118-day WF window (339 UD2 slips; SE of ROI ~ +-20 pts); 3 schemes x 5 A grid tested (multiple comparisons; but sign is the same in all cells); W1 weight reading is mine; implementation differs slightly from live qualify.
NEXT (5): (1) run shadow UD2-trail alongside live UD2 for 4+ weeks and compare; (2) rank-extension EXT=+2/+3 inside qualified buckets with trailing score (env EXT, not yet run); (3) trailing on LEG-level opponent/rest interaction; (4) per-prop trailing window (pts vs reb); (5) rolling-origin test per week instead of per month, plus bootstrapped A selection with shrinkage toward 5.


## Entry 3 - 2026-12-22 ROUND 3: COMBINED ranker walk-forward (engine nba/research_final_rankers.py; pool method = live builder; monthly WF requalification, 100-day warm-up unless noted, test 2026-02..12-16 = 118 days: 64d 25/26, 54d 26/27)
PRE-REGISTERED rankers inside the qualified buckets (settings fixed, nothing tuned): hre | ev=hre*mm | sr=score_roi | rf=roi_floor | tr=hre*exp(5*(bl-.5)) | evtr=ev*exp(5*(bl-.5)) | ens=mean of the three within-day percentile ranks of (sr, rf, evtr). bl=(t10*n10+1.5)/(n10+3), t10 = mean over the previous 10 board-days of the DAILY mean win of (player,prop,side,line_type).
### 0. Two corrections to earlier rounds
(a) Round-2 trailing (last 10 ROWS) leaks same-day rows of other lines. Same engine with TRDEF=rows reproduces round 2 (UD2 tr +22.3%/evtr +24.6%, COMB tr +15.6%); the leak-free daily definition gives UD2 tr +9.6%, evtr +12.9%, COMB tr +11.5%. The round-2 UD2 +26.2% is therefore overstated by ~13 pts; use the daily definition (spec below).
(b) nba_score.board_roi AND nba_research.legs_graded were REBUILT RETROACTIVELY on 2026-12-16 for all history (built_at = 2026-12-16/17 for every day back to 2025-10; identical values in both tables). hit_rate_est, score_roi, roi_floor are therefore not provably point-in-time for any backtest day (hre baseline included). Only forward shadow settles it.
### 1. UD standalone WF (A=hre baseline; paired CI = units/day vs hre, 95%)
| set | ranker | ROI | 25/26 | 26/27 | slips/d | lose% | run | DD u | drought d | paired vs hre |
|---|---|---|---|---|---|---|---|---|---|---|
| UD2 x3 | hre | -5.4% | -8.9 | -1.2 | 3.0 | 50 | 7 | 30.5 | 69 | - |
| UD2 | ev | -2.9 | -15.8 | +12.4 | 3.0 | 52 | 7 | 39.6 | 83 | +0.07 [-0.47,+0.63] |
| UD2 | sr | +9.0 | -4.7 | +25.3 | 3.0 | 43 | 7 | 25.8 | 42 | +0.43 [-0.16,+1.04] |
| UD2 | rf | -3.0 | -15.9 | +12.4 | 3.0 | 52 | 7 | 40.3 | 82 | +0.07 |
| UD2 | tr | +9.6 | +8.9 | +10.3 | 3.0 | 44 | 5 | 30.6 | 43 | +0.45 [-0.41,+1.31] |
| UD2 | evtr | +12.9 | +13.0 | +12.8 | 3.0 | 44 | 5 | 24.2 | 42 | +0.55 [-0.33,+1.44] |
| UD2 | ens | +12.3 | +7.6 | +18.0 | 3.0 | 42 | 5 | 29.0 | 25 | +0.53 [-0.29,+1.33] |
| UD4 x6 | hre | +6.0 | -3.4 | +18.6 | 5.7 | 54 | 6 | 51.8 | 77 | - |
| UD4 | ev / sr / rf | +8.5 / +10.6 / +10.7 | -5.8 / -1.5 / -2.2 | +27.3 / +26.7 / +27.8 | 5.8 | 51-55 | 6-9 | 42-50 | 70-74 | +0.14 / +0.26 / +0.27 (CI incl 0) |
| UD4 | tr | +11.4 | +12.6 | +9.8 | 5.8 | 54 | 5 | 54.6 | 51 | +0.31 [-0.85,+1.47] |
| UD4 | evtr | +12.1 | +10.3 | +14.4 | 5.7 | 56 | 6 | 71.8 | 51 | +0.34 [-0.79,+1.60] |
| UD4 | ens | +9.0 | +4.2 | +15.5 | 5.8 | 53 | 13 | 48.6 | 66 | +0.17 [-0.66,+1.01] |
UD3 Flex x6 (hre -6.2%; best ens +5.5%, P(<=0) .01 vs a negative base) and UD5 Flex x6 (hre -7.0%; best tr/evtr +3.5%, 67-68% losing days, DD ~100u): REJECT 3F and 5F under any ranker. ev/sr/rf alone are NEGATIVE in 25/26 for UD2 and UD4: payout-aware sort keys look great in-sample (FIX UD2 ens +40%, UD4 sr +27%) but do not hold walk-forward on 25/26; only trailing-based keys (tr, evtr, ens) are positive in both seasons.
### 2. UD combined live order UD2 then UD4 (share<=1, cap 2/day) - same ranker for both, 3 warm-ups (WF ROI; 25/26|26/27 in brackets)
| ranker | warm 60 (158d) | warm 100 (118d) | warm 140 (78d) | warm-100 lose% / run / DD / drought |
|---|---|---|---|---|
| hre (live) | +5.3 (0.0|16.5) | +4.9 (-3.8|16.5) | +17.4 (19.1|16.5) | 53% / 11d / 80.5u / 75d |
| tr | +7.0 (2.7|16.3) | +11.5 (7.9|16.3) | +17.4 (19.7|16.3) | 47% / 7d / 64.4u / 45d |
| evtr | +4.9 (0.8|13.9) | +10.2 (7.5|13.9) | +14.3 (15.2|13.9) | 48% / 6d / 60.8u / 45d |
| ens | +7.4 (4.5|13.7) | +9.6 (6.5|13.7) | +17.5 (25.2|13.7) | 51% / 5d / 39.3u / 49d |
| ev / sr / rf | +4.5 / +5.4 / +4.3 (warm 100; 25/26 negative) | | | 48-53% / 6d / 61-82u |
Paired vs hre (warm 100): tr +0.56 [-0.69,+1.77], evtr +0.45, ens +0.40 [-0.60,+1.34] u/day: NONE significant; at warm 140 hre baseline already +17.4% so there is no headroom. Mixed pairs (UD2/UD4): evtr/hre +13.6% (6.0|23.7, DD 44.5u, P .05), evtr/tr +12.9, ens/evtr +11.5, others +7..+11 - same noise band, no mix beats a simple same-ranker choice by a clear margin.
In-sample (fixed qualification, 218d) COMB: hre +23.9%, ens +27.9% (DD 39.9u, lose 43%), tr +14.6%, evtr +18.1%, ev +30.6%, rf +31.8%, sr +22.2% (selection bias; do not use).
### 3. Rank extension EXT (candidates up to qualified rank +k, sorted by ranker) - WF warm 100 standalone
| set | ranker | EXT0 | EXT1 | EXT2 | EXT3 |
|---|---|---|---|---|---|
| UD2 | hre | -5.4 | -9.5 | -9.5 | -9.5 |
| UD2 | tr / evtr | +9.6 / +12.9 | +4.0 / +3.9 | -1.1 / +0.1 | -6.0 / -3.9 |
| UD2 | ens | +12.3 | +15.5 (11.2|20.6; P .03; DD 26u) | +8.6 | +13.6 |
| UD4 | hre | +6.0 | +1.2 | -4.6 | -2.0 |
| UD4 | tr / evtr | +11.4 / +12.1 | +13.3 / +12.1 | +9.4 / +8.1 | +7.1 / +4.4 |
| UD4 | ens | +9.0 | +16.4 (8.7|26.4; P .04; DD 23.5u) | +5.4 | +12.3 |
Combined with EXT=1: hre +0.4, tr +0.6, evtr +3.7, ens +9.9 (warm 100; 7.0|13.7; DD 39.7u) / +6.0 (warm 60) / +20.8 (warm 140): no gain over EXT=0 in the combined build (+9.6 / +7.4 / +17.5). VERDICT: EXT=0 (no extension); extension helps only ens standalone and is not stable in the combined build, hurts hre/tr/evtr.
### 4. PrizePicks (regular only, Flex, WF; payouts known PP tables)
| set | ranker | warm60 ROI (25/26|26/27) | warm100 | warm140 | lose% / run / DD (w100) |
|---|---|---|---|---|---|
| PP5 x6 (live) | hre | +4.2 (1.2|10.7) | +0.1 (-7.8|10.7) | +2.6 (-14.2|10.7) | 65 / 10 / 79 |
| PP5 | sr | +9.6 (6.5|16.7) | +7.6 (0.8|16.7) | +13.3 (6.3|16.7) | 67 / 9 / 56 |
| PP5 | ens | +9.2 (5.0|18.8) | +6.4 (-2.7|18.8) | +12.3 (-1.4|18.8) | 65 / 9 / 56 |
| PP4 x6 | hre | -0.4 | -1.4 | +2.0 | 55 / 9 / 62 |
| PP4 x6 | ens | +13.1 (9.9|19.7) | +8.4 (-0.5|19.7) | +17.5 (12.8|19.7) | 43 / 5 / 47 |
| PP4 | sr | +5.2 | +3.0 | +8.2 | 50 / 5 / 58 |
PP3 Flex: all negative (hre -12.8%, sr -3.5%). PP6: hre +13.4% but 77% losing days, run 19d, DD 70u (ens +26.7% from one 63% month; run 25d): REJECT on frustration. tr is NEGATIVE on PP at every warm-up (PP4 -9..-15%, PP5 -3..-11%): do NOT use trailing on PP (contradicts the ranking agent's trWinW result: different trailing definition, so not comparable). rf = hre for PP (ties). Best honest PP = PP4 x6 with ens (both seasons positive at 2 of 3 warm-ups, 25/26 ~0 at warm 100); PP5 sr is the simpler alternative.
### 5. Betr / Sleeper / Fliff
- Betr: NO board or graded legs exist for Betr in board_roi/legs_graded (apps present: underdog, prizepicks, sleeper, fliff). Proxy = PP regular legs with Power 3/6/10: BT2 x3 hre -10.3% / sr 0.0 / ens +0.9; BT3 x3 hre -14.3% / sr +17.2% (P .02 vs hre, 25/26 +11.1, 26/27 +24.7, 59% lose, DD 42u) - proxy payouts unconfirmed, outcomes are PP's lines, not Betr's: UNVALIDATABLE, no live Betr set.
- Sleeper/Fliff only have 54 board days (2026-10-20..12-16) and per-leg `mult` (Sleeper mean 2.38, Fliff 1.88), so the PP-Flex flat proxy is invalid: with the flat proxy and the OWN board qualification (T.54 RK5) the sets show +140%..+460% ROI (artifact: soft/low-mult legs pay a flat 10x). Derived-from-UD (live SL5/FL5 rule, 45 test days, flat PP proxy): SL5 hre -43.8% (sr -27.1, rf -17.2, ens -18.8, own-hre -18.4); FL5 hre -28.5% (rf -13.1, own-hre -7.5, ens -32.1). Own-board with product-of-mult Power payout (UNCONFIRMED; 28-34 days, T raw 1.03): SLM2 hre -23.8 (tr +13.6), SLM3 hre -34.0 (ens -11.8), FLM2 hre +2.8 (ens +5.4), FLM3 hre -9.0 (tr +15.9, ens +1.3): all noise, nothing positive in a way that survives a multiplicity haircut. VERDICT: REJECT Sleeper and Fliff sets (the live SL5/FL5 are negative in WF) - keep paper only until payouts are confirmed AND >=60 own-board days exist.
### 6. Verdict round 3
- UD: honest WF lift over the live hre ranking is real in sign (tr/evtr/ens > hre at warm 60/100 in both seasons; ev/sr/rf alone fail 25/26) but small and NOT statistically significant (best paired +0.5 u/day, CI includes 0; 118 test days). Recommended: ens (both UD2 and UD4, EXT=0) = lowest DD / run / drought and positive in both seasons at all three warm-ups; tr is the clean-input fallback (no stored score columns). Do not scale stake on the claim; run in shadow next to live for 4+ weeks.
- PP: PP4 x6 ens shadow (PP5 sr alternative); no trailing; replace nothing until forward data agrees.
- Sleeper/Fliff/Betr: reject (no honest method).
CAVEATS: one 118-day window; 7 rankers x 6 structures x 3 warm-ups tested (sign pattern, not individual cells, is the evidence); sr/rf/hre rebuilt 2026-12-16; Underdog flex 5-pick table (10x/2.5x) and 3-pick (3.25x/1.09x) are from research files, unconfirmed.
NEXT (5): (1) forward shadow ens vs hre for 4 weeks with logged per-slip scores; (2) rebuild sr/rf/hre point-in-time (as of each day) to remove the retro-rebuild caveat; (3) per-prop A (trailing sharpness) with shrinkage, walk-forward; (4) PP trailing with the ranking agent's window-weighted definition under the daily no-leak rule; (5) Sleeper/Fliff: confirm payout tables, then 60+ day own-board WF with true mult.

## Entry 4 - 2026-12-22 ROUND 4 (engine nba/research_roi_r4.py = round-3 engine + void-aware pay + PIT features; exact live-builder framing: U4F = UD4 T.545 RK4 3 slips, U2I = UD2 T.54 RK5 3 slips, INDEPENDENT pools (no sharing between them), live key = hre*MM ("ev"); monthly WF requalification, 100-day warm-up unless noted, 118 test days = 64d 25/26 + 54d 26/27; leak-free daily trailing; void-aware = each leg voids with p=.035 (common random numbers, 12 draws/slip): Std slip with a void refunds (1.0); Flex n with v voids pays as an (n-v)-pick Flex on the remaining legs, <2 legs left = refund; Flex-table assumptions for 3-pick unconfirmed as before)
### 1. Rankers inside the v3.5 framing (WF, void-aware; paired CI = units/day vs the live key ev, 95%)
| set | ranker | warm 100 ROI (25/26 / 26/27) | warm 60 | warm 140 | lose% / run / DD (w100) | paired vs ev (w100) |
|---|---|---|---|---|---|---|
| U4F x3 | hre (stored only) | -6.7 (-10.5/-1.1) | -4.2 | +0.8 | 66 / 8d / 35.4u | -0.38 [-0.72,-0.08] WORSE than ev |
| U4F | ev (LIVE) | +7.0 (+3.8/+11.4) | +6.5 | +13.0 | 64 / 9d / 22.8u | - |
| U4F | tr | +17.1 (+19.5/+13.6) | +11.9 | +14.8 | 68 / 7d / 31.1u | +0.28 [-0.57,+1.12] |
| U4F | evtr | +17.1 (+17.4/+16.7) | +11.6 | +16.9 | 66 / 7d / 31.0u | +0.28 [-0.57,+1.13] |
| U4F | ens | +4.7 (-2.3/+14.5) | +8.8 | +25.4 | 61 / 11d / 29.6u | -0.06 [-0.57,+0.47] |
| U4F | pittr (PIT hit-rate instead of stored hre) | +24.3 (+22.9/+26.2) | +19.3 | +24.1 | 58 / 6d / 21.4u | +0.48 [-0.41,+1.29] |
| U2I x3 | ev (LIVE) | -2.9 (-15.6/+12.2) | -0.7 | +14.4 | 52 / 7d / 39.0u | - |
| U2I | tr | +9.5 (+8.0/+11.2) | +4.4 | +16.7 | 44 / 5d / 28.9u | +0.37 [-0.41,+1.11] |
| U2I | evtr | +12.9 (+12.1/+13.8) | +5.8 | +18.5 | 44 / 5d / 21.6u | +0.47 [-0.31,+1.21] |
| U2I | ens | +11.1 (+6.3/+16.8) | +4.5 | +15.9 | 42 / 5d / 25.5u | +0.42 [-0.28,+1.11] |
| U2I | pittr | +8.8 (+6.3/+11.8) | +1.7 | +14.1 | 42 / 6d / 23.1u | +0.35 [-0.37,+1.06] |
Void effect (VOID=0 vs .035, w100): U4F ev +9.1 vs +7.0, evtr +18.6 vs +17.1; U2I ev -2.9 vs -2.9; ens +11.3 vs +11.1 => void costs ~1.5-2 pts on Flex, ~0 on 2-Std. Live key ev is NEGATIVE in 25/26 for U2I (-15.6%, 117-day drought) and weak for U4F; every trailing-based key (tr, evtr) is positive in BOTH seasons at all warm-ups for both sets. ens is NOT robust inside this framing for U4F (25/26 -2.3 at w100) -> round-3 ens recommendation downgraded for UD4. Best simple choice: evtr (hre*mm*exp(5(bl-.5))) for both sets. No difference is significant (every CI includes 0; best P(<=0)=.11-.13), sign pattern is the evidence. Same data refreshed: FIX (in-sample) ev U4F +29.2, U2I +34.5 (not for decisions).
### 2. Point-in-time audit (UD legs rk<=10, 116k legs; PIT hit-rate = 0.5*[Normal(EWMA mean(halflife~4 games) vs line, sd from L20 floored)] + 0.5*[shrunk L20 hit rate], using only player_game_log rows strictly before the game date, last 2.5 seasons of logs)
| subset | season | n | AUC hre | AUC pit | AUC sr / rf | LR coef on logit hre (se) | on logit pit (se) alone |
|---|---|---|---|---|---|---|---|
| ALL10 | 25/26 | 83,991 | .5545 | .5273 | .520 / .507 | +0.811 (.033) [with pit +0.057 (.014)] | 0.176 |
| ALL10 | 26/27 | 23,657 | .6759 | .6427 | .561 / .587 | +0.902 (.032) [pit +0.067 (.028)] | 0.694 |
| REG rk<=5 (the pooled qualified region) | both | 22,831 | .5306 | .5096 | .529 / .531 | +0.585 (.096) [pit +0.026 (.026)] | 0.054 (.026) |
Calibration (ALL10, quintiles of hre): predicted .430/.484/.511/.541/.660 vs won .429/.484/.516/.541/.648; REG5: predicted .472/.494/.515/.533/.561 vs won .462/.500/.528/.538/.531 (top quintile OVER-confident by 3 pts, bottom 1 pt). Brier: hre .2421 vs pit .2534 vs constant .2495 (ALL10 both), REG5 hre .2494 vs pit .2623 vs const .2499.
Findings: (a) stored hre beats the game-log PIT estimate on every metric and the PIT adds almost nothing once hre is in the model (REG5 coef +0.026 +-.026): hre contains PIT information plus (market/price/injury) information; hre adds beyond PIT with LR chi2 ~38 in REG5 (ll -15816 -> -15797). (b) Leakage bound: a hindsight-contaminated hre would show win rate ABOVE predicted and a logit slope >= 1; instead calibration is within 1-3 pts and the slope in the pooled region is 0.6 (over-confident, the opposite of leakage). So the retro-rebuild (12-16) does not look like it is manufacturing edge in hre; the bigger leakage risk is in the SELECTION layer (qualification thresholds, T chosen on the same 25/26+26/27 data), which WF already handles. (c) Slip-level: replacing stored hre by PIT inside the ranker (pittr) gives U4F +24.3/+19.3/+24.1 (w100/60/140, both seasons positive, +7 pts over evtr but paired +0.20 [-0.32,+0.70]) and U2I +8.8/+1.7/+14.1 (below evtr) -> no consistent gain; the stored columns are NOT carrying a leak that PIT lacks (PIT-only is as profitable for UD4, less for UD2). sr/rf/ev-type stored payout-aware keys are the least trustworthy part (round 3: negative alone in 25/26).
### 3. Per-prop trailing sharpness (ptr = hre*mm*exp(A_p*(bl-.5)); A_p = 5*shrunk_slope_p/slope_all, slope = OLS of won*mm on (bl-.5) over UD legs rk<=5 BEFORE each test month, shrinkage k=2000 legs, clipped [0,15])
Last-block A_p (n legs): points 3.6 (7.4k), rebounds 2.4, assists 1.1, threes_made 2.0, pra 1.4, pts_reb 5.2, pts_ast 2.4, reb_ast 0.0, stocks 3.4, steals 6.4, blocks 8.0, points_q1 13.0, rebounds_q1 10.5, double_double 14.3. Raw seasonal slope table is noisy (25/26 all-prop slope only +0.012 per unit bl; 26/27 +0.199; individual props flip sign between seasons e.g. reb_ast -.035/+.042, assists -.013/+.089) so the shrinkage keeps A_p near 5 for the big props (combos and assists lower, singles higher).
| set | ptr w100 (25/26/26/27) | w60 | w140 | vs evtr paired (w100) |
|---|---|---|---|---|
| U4F | +18.4 (+17.4/+19.9), 66% lose, DD 31.0u | +12.9 | +19.0 | +0.04 [-0.28,+0.37] P.42 |
| U2I | +17.8 (+12.1/+24.6), 40% lose, DD 21.1u | +13.2 | +26.0 | +0.15 [-0.14,+0.46] P.17 |
ptr >= evtr in 6/6 cells (both seasons positive) but the lift is +1 to +8 pts and not significant; ptr + minutes factor (ptrm) is worse (U4F +9.4). VERDICT: tiny, consistent, cheap; adopt as the SHADOW variant of evtr if desired, otherwise evtr is fine.
### 4. New method research (web: rotogrinders/stokastic/oddsshopper projection guides: minutes is the main lever, usage reallocation when a high-usage teammate is out, pace = team pace x opp pace / league, game total as environment; recent games beat season when role changes). Tested from player_game_log only (no teammate-absence/pace tables used): minutes trend mr=L5min/L20min (clip .7-1.3), usage proxy ur=(FGA+.44FTA+TOV)/min L5 vs L20, game environment env = mean L10 game total (pts both teams) of own + opp team vs league L150 mean (clip .8-1.2), rest days. Multipliers (pre-registered, nothing tuned): evm = evtr*exp(2*sgn*(mr-1)), eve = evtr*exp(3*sgn*(env-1)), evu = evtr*exp(2*sgn*(ur-1)), evbu = evtr*1.04 for Under with rest<=1 day; sgn=+1 Over, -1 Under.
Leg-level (qualified UD2/UD4 legs, v=won*mm): minutes trend, usage, env show NO season-stable gradient (e.g. UD2 Over mr<.93: v .628 in 25/26 but .489 in 26/27; Over mr>1.07 .506 then .612). Only stable pattern: Under on back-to-back (rest<=1d) v .580/.608 (UD2), .576/.607 (UD4) vs rest>=3d .538/.565 and .531/.547: about +3-4 pts v in both seasons and both sets, but evbu (a 4% re-rank bump) changes almost no slips (paired +0.00 UD2, +0.06 UD4 [-0.11,+0.23]).
Slip level WF (w100/60/140 ROI): UD2 evm +22.9/+16.1/+24.5 (both seasons positive every time; vs evtr +0.30 [-0.11,+0.71] P.08, w60 +0.31 [-0.05,+0.66] P.05) BUT UD4 evm +11.7/+8.2/+26.3 (w100 below evtr); eve UD2 +12.9/+6.1/+18.3, UD4 +22.4/+14.7/+28.4; evu UD2 +20.7/+11.9/+30.7, UD4 +20.3/+16.5/+4.6 (25/26 -19% at w140). Inconsistent across sets/warm-ups with ~6 variants x 2 sets x 3 warm-ups tried -> treated as noise except minutes trend on UD2 (shadow-only, exploratory, multiple-comparison risk). No pace/total/teammate-out data beyond these proxies was available; teammate-absence usage shift (the strongest sharp-model lever) needs the absence panel and was NOT tested.
### 5. Standard final table (WF, void-aware, w100, 118 test days, per 1u slip; UD only, regular+alt lines as live)
| app | structure | slips/day | ROI | 25/26 | 26/27 | losing days % | longest losing run | max DD | verdict |
|---|---|---|---|---|---|---|---|---|---|
| UD | 4-pick Flex x3 (T.545 RK4) live key ev | 2.84 | +7.0% | +3.8 | +11.4 | 64 | 9d | 22.8u | live baseline, weak, CI incl 0 |
| UD | 4F x3 evtr | 2.83 | +17.1% | +17.4 | +16.7 | 66 | 7d | 31.0u | SHADOW-> candidate (both seasons, 3/3 warm-ups) |
| UD | 4F x3 ptr | 2.84 | +18.4% | +17.4 | +19.9 | 66 | 7d | 31.0u | shadow variant of evtr |
| UD | 4F x3 pittr (PIT hit rate) | 2.81 | +24.3% | +22.9 | +26.2 | 58 | 6d | 21.4u | shadow: leak-free input check (best UD4 cell, not significant) |
| UD | 4F x3 ens | 2.84 | +4.7% | -2.3 | +14.5 | 61 | 11d | 29.6u | REJECT (25/26 negative) |
| UD | 2-pick Std x3 (T.54 RK5) live key ev | 3.00 | -2.9% | -15.6 | +12.2 | 52 | 7d | 39.0u | live baseline NEGATIVE in WF |
| UD | 2S x3 evtr | 3.00 | +12.9% | +12.1 | +13.8 | 44 | 5d | 21.6u | SHADOW -> candidate (3/3 warm-ups positive) |
| UD | 2S x3 ptr | 3.00 | +17.8% | +12.1 | +24.6 | 40 | 5d | 21.1u | shadow variant |
| UD | 2S x3 ens | 3.00 | +11.1% | +6.3 | +16.8 | 42 | 5d | 25.5u | ok, not better than evtr |
| UD | 2S x3 evm (minutes trend) | 3.00 | +22.9% | +20.9 | +25.2 | 39 | 5d | 19.8u | exploratory shadow only (multiple comparisons; fails on UD4) |
| UD | 3F / 5F / 6F | - | - | - | - | - | - | - | REJECT (round 3) |
| PP / Sleeper / Fliff / Betr | not re-run this round | | | | | | | | see round 3 |
HANDOFF: (1) For the live v3.5 builder the data-supported change is ONE line: replace the sort key hre*MM with hre*MM*exp(5*(bl-.5)) (bl = (t10*n10+1.5)/(n10+3), t10 = mean of the previous 10 board-days' daily mean win of the same (player,prop,side,line_type)); keep qualification, ranks, thresholds, UD4x3 and UD2x3 independent. It was positive in both seasons at all three warm-ups for both sets, +0.3 to +0.5 u/day over ev, but NOT statistically significant and only 118 WF days -> run as forward SHADOW 4+ weeks before switching, log per-slip evtr vs ev. (2) Drop the ens recommendation for UD4. (3) Stored hre/sr/rf: no evidence of leakage (calibration and slope), but sr/rf/ev payout-aware keys alone are the unstable part; PIT-only (pittr) is a clean cross-check for forward shadow. (4) Per-prop A (ptr): shadow variant only. (5) New-feature ideas (minutes/usage/env/b2b): reject except minutes on UD2 as exploratory; teammate-out usage shift untested - next. CAVEATS: one 118-day window; ~25 variants x 3 warm-ups examined this round (selection risk); all results use the 12-16 rebuilt stored columns; Flex 3-pick table and void rules are assumptions; scripts: nba/research_roi_r4.py (TASK=A framing, P PIT audit, M feature bins, S prop slopes; env RANKERS, WARMS, SETS, VOID).



---

## Entry 5 - ROI finder round 5 (evtr key, PIT/ptr, PP5, absence, layering)

Engine: `nba/research_roi_r5.py` (modes t1,t3,t4,t5,t6). Runs: t1 51171530383, t3 51171538827, t4 51171546264, t5 51171551624, t6 re-run with TAG=roi5t6x (run 51175373470). Framing = composition round 5 (pooled qualification n>=60, v=avg(won*MM)>=T from 2025-07-01, monthly requalify, v3.5 veto, top-7 per group, distinct team, cap 2, share<=1, exact 3.5%/leg void model, ud_line_flags prediction/hide legs EXCLUDED after rank slicing). Test window 2026-01-01..12-16. H1=25/26 (Jan-Jun), H2=26/27 (Jul-Dec; data exist Oct-Dec only). Paired CI = per-day mean of unit differences summed over cells, 5-day block bootstrap, 3000 draws. Placebo = bl shuffled within day. ALL RESULTS ARE WALK-FORWARD for the key (bl uses strictly earlier board-days; A fixed a priori, not fitted); the choice of A=5 and the RK3 finding are in-sample selections on this window.

Key definition (leak-free): bl = (sum of daily-mean won over previous <=10 board-days of the same (app,player,prop,side,line_type) key + 1.5)/(n+3); 0.5 if n=0. evtr5 = hre*MM*exp(5*(bl-0.5)). Round-2 "last 10 rows" leaked same-day rows; this does not.

### Task 1: evtr5 vs live ev as FILL SORT (rank/qualification unchanged)
| Cell | ev ROI (H1/H2) | evtr5 ROI (H1/H2) |
|---|---|---|
| UD4 T.545 RK3 | +15.4 (+10.2/+38.3) | +29.0 [+7,+52] (+19.5/+71.3), lose 59%, run 9, DD 36.8 |
| UD4 T.545 RK4 (live) | -1.6 (+7.0/-29.3), lose 69%, run 15, DD 50.4 | +3.6 (+5.7/-3.2), lose 65%, run 11, DD 43.3 |
| UD4 T.55 RK4 reg+lower | +1.8 | +4.2 |
| UD2 T.55 RK5 reg+lower | +3.2 | +10.8 |
| UD2 T.54 RK5 | +3.8 (+1.8/+7.4) | +15.6 [0,+32] (+17.2/+12.8), lose 48%, run 5, DD 25.1 |

Pooled paired evtr5 minus ev (units/day): UD4 3 cells +0.187 CI90 [-0.18,+0.55] P(<=0) .22; all 5 cells +0.217 [-0.11,+0.52] P .147 (5/5 cells positive, H1 +.144, H2 +.348); 9-cell UD4 grid +0.119 [-0.18,+0.45] P .24 (5/9 positive, negative at T.555); t6 20-cell grid (4 RK x 5 T) +0.127 [-0.15,+0.44] P .22, 14/20 cells positive, H1 +.138 H2 +.105. A in {3,8}: +0.10/+0.18 (UD4), +0.17/+0.21 (all 5): robust to A. Placebo (20 shuffles): mean -0.235, max -0.032 vs actual +0.187 - actual beats every placebo. evd (hit_rate_d) -0.124 (reject). evtr5 as RANK key too (rankboth): -0.179 (UD4), -0.117 (9-cell) - breaks qualification, reject. Monthly consistency of evtr5-ev units: UD4 RK4 positive 4/7 months, UD4 RK3 4/7, UD2 5/7 (Jan-Feb negative for UD4, Mar large positive).
Ladder (evtr5 UD4 RK4): x3 +3.6, x4 +8.2, x6 +8.5, x8 +4.4 (ev: -1.6,-2.6,-4.2,-0.5). UD4 RK3 evtr5: x3 +29.0, x4 +23.7, x6 +9.9, x8 +6.9 (ev +15.4,+15.1,+8.3,+6.1). UD2 T.54 RK5 evtr5: x3 +15.6, x4 +11.1, x6 +2.4, x8 +1.6. Edge decays past ~4 slips/set/day.
VERDICT: evtr5 = fill-sort key (not rank key) for UD sets, with ev-sorted shadow control. Not significant on its own (P .15-.22); the support is sign consistency across cells/halves, all placebos beaten, A robustness. Treat as "probably >= ev", not proven.

### Task 2: per-prop trailing (ptr) and point-in-time hit rate (pit)
ptr (A_p=5*shrunk slope_p/slope_all, k=2000, fit before month) vs evtr5: +0.088 (UD4, CI90 [-0.14,+0.39]), -0.014 (all 5). No gain. pittr vs evtr5: +0.166 (UD4 3 cells, P .18), +0.072 (all 5, P .34); pittr 5-cell mean +15.6% vs evtr5 +12.6%. pit alone / hpev: -0.03 / -0.05. Round-4 +24.3% cross-check does NOT reproduce here (pittr UD4 T.545 RK4 +17.5 vs evtr5 +3.6, but at RK3 they are about equal).
PIT leakage audit: 0/3000 legs used pgl rows dated >= game date; AUC pit .5205 vs pit lagged 3 days .5195 (no same-day dependence), positive control with game-day data .6555; stat-vs-line-vs-won consistency 100% (n=39,712); duplicate (player,date) pgl rows 0. Caveat: 12.3% of legs have no pgl row on game date (PIT falls back to hre); those legs win ~.53 so not DNP grading. LR coefficient of logit(pit) given hre +.02..+.07; AUC hre .55-.65 > pit .52-.61.
VERDICT: PIT leak-free, adds nothing over hre. ptr shadow only; pittr optional second shadow.

### Task 3: PP5 (16 cells T .54-.555 x RK3-6, x3 slips)
ev baseline PP5x3: 16-cell mean +14.3% (H1 +7.2, H2 +29.4), lose 74%, DD 44. Best: T.55 RK5 +28.3 [+5,+52] (H1 +22.0 / H2 +41.1, run 11, DD 21.9), T.55 RK4 +26.5 (+20.7/+40.5, DD 21.9). T.54 RK5 +15.2 (H1 -1.7). Paired vs ev (units/day): w5a5 -0.339, w10a5 -0.337 (P .83), w20a5 -0.843 (CI90 [-1.26,-0.26], significantly negative), w10a2/a8 about -0.33, ptr -0.095, rank-both -0.469. PP5x6: w10a5 -0.146, ptr +0.131 (CI90 [-0.29,+0.78], 12/16 cells, P .22 = noise).
Ladder PP5 T.55 RK5 ev: x3 +28.3, x4 +27.1, x6 +11.3, x10 +12.6.
VERDICT: REJECT trailing / ptr for PP (agrees with round 3). Keep PP5 on plain ev.

### Task 4: teammate-absence usage shift
As-of panel: latest non-NOT_YET_SUBMITTED snapshot with snapshot_ts <= game_date 21:30 UTC. Validity (L10 min>=15): listed Out & sat 982 (25/26), 232 (26/27); listed Out but played 1 and 0 (precision ~100%); recall 50% / 39% (late sitters unlisted). 46% of pool legs have fresh teammate-Out minutes >0, 26% >=30.
Leg level (n ~31k / ~9k): residual (won-hre) by absence bin ~0 within noise; LR z*over / z*under coefficients -0.013/-0.011 (25/26), +0.037/+0.023 (26/27, placebo exceedance 3% on over side), placebo sd t ~0.8-0.9. Slip level evtr5*exp(g*sgn*z): g=.05 +0.021 (P .41), g=.10 -0.049, g=.20 -0.195 (P .89); Under veto lm>=30 -0.130; Over veto -0.014; placebo g=.10 actual -0.054 vs placebo mean -0.078 (6/20 >= actual); negative control (long-term absences) -0.057.
VERDICT: REJECT. Usage shift already priced into hre.

### Task 5: layering (minutes-trend factor, Over-minutes veto), nested
Minutes model scored 32,940 player-games: MAE L10 5.10 vs ridge 4.88. Over dm<=-12% flags only 65 pool legs (H1 won .468 vs .498 rest). Paired vs evtr5 alone (4 cells): mr factor -0.211 (CI90 [-0.42,-0.016], significantly worse); veto12 +0.006 (neutral); veto5 -0.051; mr+veto12 -0.200; ptr +0.037; evabs g=.05 +0.021; evabs+veto12 +0.033. Nested selection from 2026-03 chose ptr+none every month: ROI +15.6 vs fixed evtr5 +23.8 vs live ev +1.0; nested minus fixed evtr5 -0.187 (P .935).
VERDICT: no layer beats evtr5 alone. veto12 harmless shadow flag at most.

### Task 6 (follow-up): RK x T grid, flag decomposition, portfolios
UD4 x3, 5 T values (.535-.555), mean ROI (H1/H2), bothH>0:
| RK | ev | evtr5 |
|---|---|---|
| 2 | -7.1 (-7.3/-1.1) 1/5 | -1.3 (-2.1/+16.5) 2/5 |
| 3 | +10.9 (+5.1/+45.1) 5/5 | +21.1 (+14.5/+61.7) 4/5 |
| 4 | -1.1 (+1.5/-8.5) 1/5 | +2.1 (+2.2/+2.5) 1/5 |
| 5 | +2.0 (-1.1/+10.8) 2/5 | +2.4 (+2.0/+5.0) 2/5 |
Paired RK3 vs RK4: ev +0.295 u/day CI90 [+0.09,+0.53] P .006, 5/5 cells; evtr5 +0.471 [+0.19,+0.77] P .001, 5/5 cells (H1 +.369, H2 +.673). RK2 vs RK3 -0.44/-0.58 (RK3 beats RK2 significantly). RK4 vs RK5 about 0. evtr5 RK3 vs live ev RK4: +0.563 [+0.16,+1.02] P .010, 4/5 cells. CAVEAT: RK3-vs-RK4 was a post-hoc look at this same window (RK index selected in-sample; 4 RK levels x 5 T tested) so multiple-comparison inflation applies; the effect is positive in both halves, which is the only out-of-sample-ish support. H2 has only ~Oct-Dec.
Flag decomposition (5 cells, ev): excl=True +4.5% (=pred-only; hide adds nothing beyond pred in-window), hide-only exclusion +2.9, no exclusion +8.6; evtr5 +12.6 / +11.8 / +14.2. Prediction legs excluded hurts ev mean but removes unplayable legs; honest baseline = excluded. ev no-excl minus excl +0.132 u/day (P .146).
Portfolios (independent pools, units/day basis, 149 days):
| Set | spd | ROI | H1 | H2 | lose | run | DD | CI95 ROI | 
|---|---|---|---|---|---|---|---|---|
| live ev: UD4 RK4 + UD2 + PP5x3 | 8.26 | +10.4 | +10.2 | +10.8 | 58% | 7 | 48.9 | [-3,+24] CI90 |
| evtr5: UD4 RK4 + UD2 + PP5x3 | 8.28 | +16.2 | +14.9 | +18.9 | 55% | 9 | 58.3 | [+3,+29] |
| evtr5: UD4 RK3 + UD2 + PP5x3 | 8.09 | +23.8 | +19.5 | +34.0 | 53% | 9 | 44.5 | [+10,+38] |
| evtr5: UD4 RK3 x4 + UD2 x6 + PP5 x4 | 12.42 | +14.9 | +12.8 | +19.8 | 53% | 8 | 61.3 | [+4,+26] |
| UD only evtr5 UD4 RK4 + UD2 | 5.55 | +10.1 | +11.5 | +7.0 | 58% | 6 | 60.4 | |
| UD only ev UD4 RK4 + UD2 | 5.53 | +1.3 | +4.4 | -5.8 | 62% | 6 | 51.6 | |
Paired vs live ev set: evtr5 RK4 +0.483 u/day [-0.28,+1.20] P .17; evtr5 RK3 +1.072 [+0.22,+1.86] P .017.
Target check: owner target 6-30 slips/day at ROI > 25-30% is NOT supported by this data. The best honest portfolio gives ~8 slips/day at +16% (RK4) to +24% (RK3, in-sample RK pick); widening to 12 slips/day drops ROI to +15%.

### Spec (builder-ready), UD sets
```
-- bl per leg (as of target date D), key = (app, player_id, prop, side, line_type)
WITH d AS (
  SELECT key, game_date, avg(won::int) AS dw          -- daily mean win, graded legs only
  FROM nba_research.legs_graded
  WHERE won IS NOT NULL AND game_date < :D            -- STRICT less-than: no same-day rows
  GROUP BY key, game_date),
r AS (SELECT key, dw, row_number() OVER (PARTITION BY key ORDER BY game_date DESC) rn FROM d)
SELECT key, (sum(dw)+1.5)/(count(*)+3.0) AS bl   -- over rn<=10; legs with no rows: bl=0.5
FROM r WHERE rn<=10 GROUP BY key;
```
Per leg: ev = hre*MM (MM=mult/1.7857 for UD); evtr = ev*exp(5*(bl-0.5)).
1. Qualification (n>=60, v>=T, veto) and rank-within-group RK stay on ev, exactly as v3.6 (top-7 per date/side/prop/line_type by -ev, then -hre, then pid).
2. ud_line_flags (prediction_market, hide) exclusion after rank slicing, unchanged.
3. Fill sort of the surviving legs: ORDER BY evtr DESC, hre DESC, player_id ASC (tie-breaks).
4. Slip rules unchanged: distinct team, cap 2/day per player, share<=1.
5. Do not apply bl to the rank/qualification stage; do not apply to PP sets.
6. Keep an ev-sorted shadow of every set for the paired control; log both.
Recommendation (numbers above, decision remains owner's): primary = evtr5 fill sort on UD4 and UD2 sets; PP5 stays plain ev (T.55 RK4/5, regular, x3); RK3 for UD4 is a candidate (+0.47 u/day over RK4, P .001 but post-hoc) - run as a parallel shadow set for 2-3 weeks before promotion; ptr/pittr/absence/minutes layers rejected or shadow only.

Not verified: H2 (26/27) covers Oct-Dec only (61 flag days); all lifts are in-sample for A and RK choices; slip payouts assume the stated tables; 12.3% of legs lack same-day pgl rows.



---

## Entry 6 - ROI finder round 6 (2026-12-22): see nba/research/AGENT_ROI_LOG_ENTRY6.md (full entry: fill-sort re-test on the structure-r6 set, new trailing methods, calibration/payout keys, Sleeper/Fliff break-even thresholds, daily adaptivity, final table, handoff). Headline: placeable-only recommended cell +12.6% (pooled 12 cells +3.8%), no trailing method helps, isotonic-calibrated hre (cal) is the only shadow-worthy fill key (+0.16 u/day vs sr, CI includes 0), stake scaling and day skipping add nothing to non-trailing keys, 25-30% target not supported.


## Entry 7 - ROI finder round 7 (2026-12-22): see nba/research/AGENT_ROI_LOG_ENTRY7.md (engine nba/research_roi_r7.py, table nba_research.x_roi_r7_lines). Headline: hier:p (empirical-Bayes hierarchical calibration of hre by family x side x line_type x line-bucket) is the only fill key with 26/27 positive in all 3 frames (shadow); Over legs in qualified pools lose, hier:p + Over drop gives rec cell +19.9%, UD2 / UD2+UD4 at 8-23 slips/day +16..+22% best pockets (grid mean +4..+6%), sr alone ~0% at every volume; Platt stack, Kelly+DD cap, family restriction add nothing; 25% not reached honestly.


## Entry 8 - ROI finder round 8 (2026-12-22): see nba/research/AGENT_ROI_LOG_ENTRY8.md (engine nba/research_roi_r8.py, table nba_research.x_roi_r8_lines). Headline: the Over drop is rediscovered as-of by a side-level trailing-value rule (hier k150 + SA_r0 pooled12 +15.3% vs fixed +16.5%, rec cell +19.5%, placebo 20/20; finer fam/line-bucket as-of cells add nothing); hier k50-150 equivalent, k300 worse; true holdout 12-13..12-21 (9 days) mixed (C +30.9%, G +25.0%, E +2.6%, D -5.0%, F -17.1%, sr control -15.7%) and inconclusive; exposure caps (leg-reuse budget, team/game/game-side/family-side totals) cut volume and DD proportionally, no free lunch; UD2 n10 hier+as-of +19.7% (8 spd), n30 +15.0% (20 spd); PP/Sleeper/Fliff Under tilt exists in-sample but no PP structure profitable; stake table: UD2 n10 0.14u/slip on 100u for p95 DD <= 15u at 50% edge; 25% not reached.



## Entry 9 - ROI finder round 9 (2026-12-22): see nba/research/AGENT_ROI_LOG_ENTRY9.md (engine nba/research_roi_r9.py + research_roi_r9_dump.py, tables nba_research.x_roi_r9_lines / x_roi_r9_slips / x_roi_calib_daily + view x_roi_calib_roll20). Headline: the 12-13..12-21 miss is mostly variance (qualified-pool calibration held, HO gap vs p_hier +0.2 pt on 64 legs; 55 legs without the partial 12-21: -5.7 pt, ~1 sd) on top of a mild whole-board Under-edge erosion since mid-November (top-3 Under gap UD -2.6 / PP -1.4 / Sleeper -4.2 pt, z -1.6..-1.8, same games so one observation) and a UD regular-line depth collapse (regular markets per player-game 1.8-3.6 -> 0.35-0.77); regime throttles/day filters (54 configs x 5 series, placebo, paired CI) do not work (no persistence of the trailing gap, 0/54 shorten droughts, only DD win is 25/26-only); the 'oth' edge = 25/26 turnovers (gone on UD) + 6 weeks of Q1/H1 Unders (15 slips in 26/27), placebo-equivalent; Flex 4-5 beats Power 2 in point estimate but CIs include 0 and nested trailing-ROI selection is worse than random (beats 37-56/300); UD4F T.55 RK5 n6 adds +1.4 slips/day to UDBR+UDHR P3L2G6 (added +65% on 52 slips, paired +4.3 [-1.2,+10.7], du/day CI excludes 0) = SHADOW; x_roi_calib_daily + roll20 view backfilled from 10-20, refresh with MODE=D4.
