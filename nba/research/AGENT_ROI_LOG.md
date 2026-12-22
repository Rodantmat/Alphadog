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
