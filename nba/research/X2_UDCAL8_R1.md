# X2 UDCAL8 R1 - Underdog value rule: calibration, recalibration, mechanism, robust and derived tests (2026-12-26)

Script: `nba/research_x2_udcal8.py` (parts cal, recal, mech, robust, derived, risk, extra). It imports the slip engine of `research_x2_udflex8.py`. Data to 2026-12-25. NBA research only; production untouched.

## Verdict first

- Keep the rule **raw f2.1 p_win x multiplier**, Lower only, top 10. No recalibration and no family or multiplier-band restriction: none beat it out of sample.
- Never a Higher leg. No recalibration makes the Higher side playable.
- The evidence for the multiplier effect is **thin**: 62 days of 2026-27, read many times in this project. Second half: 2-pick Standard +7.5% [-22,+38], Flex-4 +18.8% [-38,+77].
- 2024-26 cannot confirm it. There the rule is just the p_win rank (all multipliers are 1.0).
- The ROI bar after Nov 9 (>45%) is **not** supported for either structure.

## 0. Data and honesty

- 269,598 Underdog non-alternate main-line legs; 268,576 usable. Grade = `coalesce(combo_status, status)`. Ungraded and dropped: 76 (2024-25), 55 (2025-26), 889 (2026-27: period 361, combo 230, steals/blocks 126, core 74, other 55, threes 43). The 889 are a possible bias in period markets.
- 2026-27 pool: `side_status=1`, `special=0`, not prediction market.
- A sportsbook price at the same line exists for 49% of core legs, 41% combo, 31% threes, 16% steals/blocks, **0% period** (1Q/1H). Strict (board-time) price is near zero from week 4 (about 11-22 on).
- Intervals: day-clustered bootstrap 95%. h1 = 10-20 to 11-23, h2 = 11-24 to 12-25. 2026-27 is in-sample in the sense that this project has read it repeatedly.

## 1. Calibration of f2.1 p_win, 2026-27

Hit minus p_win by line class (all posted legs):

| class, side | n | p_win | hit | diff [95%] | log loss p_win | log loss 0.5345/m |
|---|---|---|---|---|---|---|
| 1.0x Lower | 6003 | .516 | .518 | +.002 [-.014,+.019] | .6917 | .6930 |
| lower_payout, Lower | 5648 | .575 | .603 | **+.027 [+.013,+.043]** | .6710 | .6699 |
| higher_payout, Lower | 3100 | .471 | .466 | -.004 [-.022,+.013] | .6899 | .6916 |
| 1.0x Higher | 6408 | .486 | .484 | -.002 [-.017,+.014] | .6919 | .6977 |
| lower_payout, Higher | 5263 | .524 | .555 | +.031 [+.014,+.047] | .6892 | .7042 |
| higher_payout, Higher | 9000 | .354 | .340 | **-.015 [-.027,-.005]** | .6087 | .6175 |

Multiplier lines, Lower, by family (hit - p_win): lower_payout core +.003, combo +.037, steals/blocks +.024, threes +.019, period +.033 [+.014,+.051]; higher_payout core +.001, combo +.020, steals/blocks -.009, threes +.007, period -.018.

By multiplier bucket (hit - p_win):

| multiplier | Lower side | Higher side |
|---|---|---|
| <0.70 | +.062 [-.04,+.13] | +.036 |
| 0.70-0.85 | +.034 [+.015,+.054] | +.037 |
| 0.85-0.95 | +.022 [+.003,+.041] | +.029 |
| 1.0 | +.002 | -.002 |
| 1.0-1.2 | -.009 | -.019 [-.033,-.006] |
| 1.2-1.5 | +.035 [-.007,+.075] | -.016 |
| >2.5 | - | -.012, flat return -45% |

- On Lower multiplier lines p_win is a little **under**-confident below .60 and over-confident above .70 (.735 predicted, .679 hit).
- Paired log loss, p_win minus benchmark, x1000, Lower multiplier legs: vs Underdog two-sided implied +0.6 [-2.3,+3.8]; vs 0.5345/m +0.1 [-3.2,+4.0]; vs sportsbook latest +0.2 [-2.4,+3.4]; vs sportsbook strict -2.2 [-4.3,+0.7] (n=604). **p_win is not measurably better than Underdog's own price as a probability.**
- Higher side: p_win beats 0.5345/m (-11.1) but that benchmark includes the margin; against the two-sided implied it is +0.5 [-2.6,+3.8].
- Selected top-10 Lower legs: 2024-25 +.007, 2025-26 +.017, 2026-27 -.008 [-.054,+.037] (p .578, hit .570). To 11-21 +.023; from 11-22 -.042 [-.109,+.019]. In top-30 the from-11-22 gap is -.035 [-.070,-.002].
- Selected core legs are poor (top-30: -.080 [-.20,+.05], n=88), but dropping core changes nothing (section 4).

## 2. Walk-forward recalibration (weekly, fit on earlier weeks only)

11 methods: 2-parameter logistic (class x family, or class; shrink 20/100/500), isotonic (k 100/300), 3-term logistic with Underdog's implied probability, Underdog-only; plus a walk-forward choice among them. Week 1 = raw.

- Log loss on Lower multiplier legs (n=7725): raw .6761, Underdog implied .6773, best (3-term, class) .6744, difference -1.7x1000 [-3.1,-0.3]. Others -0.8 to +0.4, not significant. The raw bias (+.017) is removed.
- Higher (n=13147): raw .6342, best .6306, -3.6 [-5.0,-2.3].
- **Better log loss did not give better slips.** As paid, Lower value rank:

| rank | 2-pick top5 | top10 | top15 | Flex-4 top5 | top10 | top15 |
|---|---|---|---|---|---|---|
| raw p_win x m | +39.0 [+8,+69] | **+28.3 [+6,+50]** | +17.9 [+2,+34] | +84 [-12,+193] | **+76 [+25,+130]** | +59 [+19,+99] |
| 3-term class (best log loss) | +20.3 | +11.5 | +12.9 | +38 | +46 | +38 |
| walk-forward method choice | - | +12.5 | - | - | +53 | - |

- Paired top-10 differences vs raw: 2-pick -3.4 to -33.9, Flex-4 -20 to -88; several intervals exclude zero. Only isotonic top-5 is higher (2-pick +2 to +6, Flex-4 +37 to +45), not significant.
- First weeks separately (top 10): raw wk1-2 +43 (2-pick), +135 (Flex-4); wk3+ +24.6 and +61.
- Weekly raw 2-pick top10: +20, +62, +15, +42, +47, +15, +7, -8, +25, +71. Flex-4: +64, +183, +107, +53, +86, +92, +1, -67, +49, +123.
- **Higher side.** Raw p_win claims 18.8 "+EV" Higher legs a day (p .452, hit .380, flat return -13.7% [-23,-5]); Higher-only 2-pick top10 -39% [-56,-22]. Every method stays at -12% to -22% flat and -12% to -49% Higher-only. Best both-sides pool +16.4 [-12,+50] against +28.3 Lower-only. **No Higher multiplier leg is playable.**

## 3. What the multiplier encodes

- Fit `log m = a + b*logit(book p) + c*line distance`: b = -0.43 to -0.54; R2 .97 steals/blocks, .93 threes, .81 core, .54-.57 combo; residual sd .03-.07. Line distance adds nothing. At a book probability of 50% the multiplier is .975-.99, where a fair one would be 1.069.
- Where priced, Underdog's deviation from the book does not predict outcomes (coefficient +0.12 [-1.8,+2.0]). Weekly book p(Lower) minus Underdog implied p(Lower) stays within +/-.01. Against the **book**, there is no generosity to Lower.
- Per leg at 3.5x, all posted legs: Lower -4.0% [-6,-2], Higher -15.8% [-18,-14]. By family Lower: core -6.6, combo -2.5, steals/blocks -3.3, threes -6.3, period -4.6. No minutes group or line-distance group is positive with confidence. Weekly Lower return was positive in 2 of 10 weeks.
- Against Underdog's **own** two-sided implied probability there is a small, stable tilt: Lower hits **+2.5 pts [+1.5,+3.5]** (8 of 10 weeks); multiplier lines +3.0 [+1.8,+4.1]. Steals/blocks +3.7, combo +2.5, period +2.5, threes +1.9, core +1.1 (last two cross zero). Higher is the mirror. This is consistent with Underdog shading toward the side the public likes (Higher); that explanation is my inference, not tested.
- The tilt alone does not pay (-4% a leg). The rest must come from f2.1 disagreeing with Underdog. Model-expected ROI of the rule's own 2026-27 slips: p_win says 2-pick +21% (h2 +18), Flex-4 +40% (h2 +32); Underdog's implied says -16% and -26%. Realised: +28 (h2 +9), +76 (h2 +19).
- 93% of top-10 picks have **no** book price at their line (period 310 of 620, steals/blocks 131, combo 96, threes 48, core 35). Their hit rate: h1 .576 vs p_win .572 vs implied .464; h2 .521 vs .588 vs .490.
- The mix moved: steals/blocks were 127 of 340 picks in h1 and 4 of 280 in h2; period became 196 of 280.
- **Mechanism judgement: weak.** A real but small Lower tilt, plus a model-only disagreement in markets with no outside price to check it.

## 4. Robust version

Walk-forward inclusion of multiplier cells (family, class, multiplier bucket; keep only cells whose past legs calibrate or return well), 25 variants.

| variant (top 10) | 2-pick | diff vs full | Flex-4 | diff |
|---|---|---|---|---|
| full rule | +28.3 [+6,+50] | - | +76 [+25,+130] | - |
| best: past return >= 0 by bucket | +35.1 [+13,+58] | +6.9 [-2,+16] | +86 | +10 [-8,+29] |
| past calibration by bucket, -.02 | +34.5 | +6.3 [-9,+22] | +87 | +11 |
| past calibration by family, 0 | +4.3 | -23.9 [-46,-4] | +5 | -71 |

- Shuffle null (p_win x m reshuffled within day x side x multiplier bucket, 200 permutations): full rule +29.1 vs null mean -4.9, p95 +10.0, p=0.000. Best of 25 +33.7, family-wise p=0.000. **Best gain over the full rule +4.6 vs null gain mean +12.1, p=0.81: restriction adds nothing.** The null holds the multiplier band fixed; it shows the ranking inside bands carries information, not that the edge will persist.
- Static splits (28, chosen by looking, descriptive only), 2-pick: 1.0x only +4.5 (-23.8 [-47,-2] vs full); multiplier lines only +28.1; only core -13.4; only combo 0.0; only threes -10.5; only steals/blocks +16.5; only period +23.1; drop period +12.9; drop core +28.9; min10<24 -4.8 vs min10>=24 +28.9; book-priced only +9.0 vs unpriced only +28.8.

Full versus best restricted rule, by half: full 2-pick h1 +44, h2 +9, 2.95 slips/day; best restricted h1 +53, h2 +14, 2.94. Full Flex-4 h1 +119, h2 +19, 1.21; restricted h1 +128, h2 +29. I did not elect it (gain inside the noise of a 25-way search).

## 5. Derived multipliers on 2024-26

Fitted on 2026-27 per family and side, applied to 2024-26 and 2026-27 book-priced legs (core, combo, threes, steals/blocks; **period markets cannot be derived**). Today's payout table. Value top-10, Lower:

| variant | 2-pick 24-25 | 25-26 | 26-27 | Flex-4 24-25 | 25-26 | 26-27 |
|---|---|---|---|---|---|---|
| actual multipliers (24-26 all 1.0) | +13.4 | +7.3 | +10.6 | +19.7 | +9.3 | +4.7 |
| derived, no noise | -1.3 | -4.2 | -6.1 | -14.8 | -19.4 | -18.3 |
| derived, independent noise | +8.8 | +9.3 | -1.9 | +10.3 | +16.7 | -4.0 |
| derived, noise drawn by outcome | +45.9 | +41.0 | +3.5 | +88.9 | +84.3 | +4.7 |

- With no noise, the value rank has no edge: the multiplier then only repeats the book price.
- The independent-noise gain is mechanical: ranking by p x m picks the legs that drew high noise, and they are paid at that noise. It says nothing about Underdog's real deviations.
- The outcome-conditional row is **invalid**: drawing the residual by win/loss leaks the result (2024-26 +41 to +89 against +3.5 on the real season). Do not quote it.
- **What the route proves:** nothing positive about the multiplier edge on 2024-26. It can show how much an edge would be worth under an assumed noise, not whether it existed. It does not test the period legs that carry most of the 2026-27 result.

## 6. Exact rule to wire

1. Source: `nba_research.x2_daily_final2`, `app='underdog'`, `side='U'`, `ltype in ('regular','lower','higher')` (never `*_alt`), `play_ok` true, latest pre-tip board.
   - On the latest slate `play_ok` equals pre-tip, `side_status=1`, `special=0`, not prediction market. Most `lower` Lower legs were prediction-market there (657 of 756), so the flag matters.
2. Score `v = p_win * coalesce(mult,1)`. `p_win` is the strict f2.1 value. No recalibration, no minimum, no family or band filter.
3. Take the top 10, one leg per player per day. A slip needs distinct players, teams and games; game cap 34% when 3 or more games (the next-ranked legs, to rank 20, are used only when the cap blocks). Pairing seeded random.
4. $2. 2-pick Standard and Flex-4. Never Higher. No Power above 2.
5. Daily refit: **none added**. f2.1 keeps its own monthly walk-forward fit; the multiplier is read live.
6. Monitor weekly, from the same tables: hit minus p_win on selected legs (from 11-22: -.04), and 1Q/1H share of picks.

Honest expected ROI (judgement, not a computed interval): **2-pick 0% to +15%; Flex-4 0% to +30%**, with losing months likely. The as-paid 2026-27 figures (+28, +76) are a high reading of a 62-day window.

## Risk rows (raw value rule, top 10, $2)

40 seeds, so 2026-27 differs by about a point from the 100-seed tables. "As paid" = payout table of the date. DD = max drawdown; run = longest/2nd run of losing days; lose = % losing days; drought = longest run of days with no winning slip; bank = bankroll putting the larger of realised and 95th-percentile reshuffled drawdown at 25%.

| structure, period | days | slips/day | ROI [95%] | DD $ | run | lose | drought | bank $ |
|---|---|---|---|---|---|---|---|---|
| 2-pick 24-25 | 213 | 2.52 | -6.1 [-15,+2] | 89 | 6/5 | 46% | 5 | 744 |
| 2-pick 25-26 | 211 | 2.58 | +1.8 [-8,+12] | 90 | 7/5 | 47% | 6 | 528 |
| 2-pick 26-27 | 62 | 2.95 | +29.3 [+6,+51] | 27 | 5/4 | 45% | 4 | 197 |
| 2-pick to Nov 8 | 19 | 3.00 | +35.4 [-9,+85] | 16 | 3/2 | 47% | 3 | 144 |
| 2-pick from Nov 9 | 43 | 2.93 | +26.6 [+3,+51] | 27 | 5/3 | 44% | 4 | 165 |
| 2-pick h2 | 28 | 2.96 | +7.5 [-22,+38] | 27 | 5/3 | 54% | 4 | 199 |
| 2-pick all | 486 | 2.60 | +2.4 [-4,+9] | 138 | 7/7 | 46% | 6 | 746 |
| Flex-4 24-25 | 213 | 0.99 | +6.1 [-11,+23] | 37 | 9/7 | 61% | 7 | 344 |
| Flex-4 25-26 | 211 | 1.03 | +8.5 [-10,+28] | 60 | 9/7 | 62% | 7 | 322 |
| Flex-4 26-27 | 62 | 1.21 | +77.5 [+27,+132] | 19 | 6/3 | 52% | 4 | 121 |
| Flex-4 to Nov 8 | 19 | 1.21 | +128.8 [+18,+269] | 10 | 3/2 | 53% | 3 | 74 |
| Flex-4 from Nov 9 | 43 | 1.21 | +54.7 [+5,+108] | 19 | 6/3 | 53% | 4 | 109 |
| Flex-4 h2 | 28 | 1.14 | +18.8 [-38,+77] | 19 | 6/3 | 65% | 4 | 124 |
| Flex-4 all | 486 | 1.03 | +17.8 [+5,+32] | 62 | 10/9 | 60% | 8 | 354 |

At today's payout table: 2-pick 24-25 +8.4 [-2,+18], 25-26 +10.6 [-1,+21], all +12.4 [+6,+20] (DD $66, bank $439). Flex-4 +15.4, +17.5, all +25.5 [+11,+41] (DD $58, bank $335).

Other structures, as paid:

| structure | 24-25 | 25-26 | 26-27 | all | slips/day all | DD $ all | run all | lose all | drought all |
|---|---|---|---|---|---|---|---|---|---|
| Flex-3 | -9.9 | -3.4 | +24.5 | -1.9 [-9,+5] | 1.44 | 109 | 8/7 | 50% | 12 |
| Flex-5 | -1.0 | +9.0 | +72.2 | +14.8 [-4,+35] | 0.63 | 62 | 13/10 | 69% | 13 |
| Flex-6 | -1.6 | +70.5 | +113.8 | +49.6 [+4,+99] | 0.37 | 60 | 16/13 | 78% | 16 |

Standard 3 to 6 is not allowed. Flex-5/6 have very wide intervals and long losing runs; not elected.

Controls, 2026-27: p_win rank without multiplier, 2-pick -4.2 [-15,+8], Flex-4 -17.6 [-36,+4]. Rank-adjacent pairing: 2-pick +25.1, Flex-4 +72.4. No separate random-leg control was run this round; the shuffle null (section 4) is the random control.

## Variants counted

11 recalibrations + 1 walk-forward choice; 25 walk-forward restrictions; 28 static splits; top N 5/8/10/12/15/20; 5 structures; 2 pairings; 3 derived noise modes x 2 ranks; 200-permutation null.

## Spot checks against raw rows (`x2_legs`, `x2_settle_legs`, `x2_final2_scores`)

- 11-01: Garland 1Q PRA U9.5 x1.17 (combo_actual 5, W) + Randle 1Q PRA U8.5 x1.14 (6, W): 3.5 x 1.17 x 1.14 = 4.66. Matches.
- 11-01: F. Wagner 1Q PRA U8.5 x1.12 (7, W) + Barrett steals U0.5 x1.42 (W): 5.56. Matches.
- 11-05: B. Williams threes U0.5 x1.13 (W) + Booker 1Q points U6.5 x1.09 (L): 0. Matches.

Grades were checked against the settlement table, not re-derived from box scores.

## Limits

- One season of multiplier data (62 days). No way to test it earlier.
- 889 ungraded 2026-27 legs, many in period markets.
- Most selected legs have no sportsbook price to audit p_win.
- After 11-22 there is no board-time book price, so the f2.1 anchor differs from the fitted history.
