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
