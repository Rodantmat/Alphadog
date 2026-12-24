# X2 BAD DAYS R1 - day-level risk and alternative strategies

Script: nba/research_x2_baddays.py (STEP=build, dev, final). Tables: nba_research.x2_baddays_legs, x2_baddays_out
(stage dev and final; the full per-structure and per-policy rows are there). Research only.

## PRE-REGISTRATION (committed before any 2026-27 policy result was computed by this study; commit 53ff40d)

Development = 2024-25 and 2025-26 through 2026-01-31. Validation = rest of 2025-26. 2026-27 is run once.
2026-27 base results of most selections were already seen by earlier studies; the policies below were not.
The defensive-stat selection (DEF10) was developed partly on 2026-27 October-December, so its 2026-27 numbers are not out of sample.

What development and validation showed before that commit: bad days match an independent-day null; the day-quality
score has no skill; no policy improved results consistently. Expectation for 2026-27: NONE of the policies beats the plain one.

Policies, each against the unconditioned baseline of the same selection:
skip20 (no bets when the day score is at or below its development 20th percentile); scale (stake x0.5/x1/x1.5 by score
tercile); tau02 (every pool leg with model p at least break-even + 2 points, not a fixed top N); switch (weak day flex 5,
Betr flex 3; strong day power 2); capg2 (2 legs per game); capt1 (1 leg per team); hedge (last leg of each Under slip
replaced by an Over from another game); stop1 / stop2 (skip the next board day after 1 / 2 losing days); noHiTot (no bets
when 60% or more of the slate's games have high market totals).

Pass rule: the paired 95% interval excludes zero in the policy's favour on 2026-27 AND the development point estimate was
not negative. 10 policies x 5 selections, so a few chance passes are expected.

Design stated in advance (2026-27 figures for it are descriptive): no skip, scale or stop rules; steady exposure; spread
over apps rather than the "best app of the day"; one leg per player per day and one leg per game per slip.

## RESULTS

### Bottom line
- Bad days were NOT predictable before tip. No day-level rule is recommended.
- In 2024-26 losing days, streaks and drawdowns look like independent days at the measured leg edge.
- Bad days are not a slate-wide event. Apps lose together mainly when they hold the same players.
- What reduces risk: more distinct players and games, spread over apps, and more slips on different legs.

### Check against published figures (flat ROI per leg at break-even)
PP20 +1.6 / +2.0 / +5.0% (2024-25 / 25-26 / 26-27; X2_UNDER had +1.6 / +2.0 / +4.3, the last differs by 0.7).
PP10 +2.2 / +3.6 / +8.6 (published +2.2 / +3.6 / +8.3). BETR5 2026-27 +9.5 (published +9.5). UD15 legs: 5,737 of 5,757
match the stored SLIPSIM UD15D legs.

### 1. Anatomy
2024-26, flat, one day = all legs of the selection:

| selection | days | ROI % | losing days % | longest losing streak | share of all loss in worst 10% days (null) |
|---|---|---|---|---|---|
| PrizePicks PP20 | 384 | +1.8 | 47 | 7 (null 7.1) | 46% (47) |
| PrizePicks PP10 | 384 | +3.0 | 43 | 8 (6.3) | 43% (47) |
| Underdog UD15 | 386 | +2.5 | 52 | 7 (8.0) | 48% (47) |
| Betr BETR5 | 177 | +4.5 | 44 | 5 (5.5) | 48% (46) |
| pooled defense DEF10 | 297 | -1.5 | 49 | 12 (7.3) | 42% (44) |

- Overdispersion, lag-1 autocorrelation (all under 0.03), runs test and max drawdown are inside the null's 90% range.
  The one exception among 35 tests is DEF10's 12-day streak (p .02).
- Losing after a losing day vs after a winning day: PP20 45 vs 48%, PP10 39 vs 46, BETR5 40 vs 46, UD15 53 vs 51,
  DEF10 51 vs 48. "Stop after a loss" has no support.
- 2026-27 (54-61 days): fewer losing days (PP20 33, PP10 28, BETR5 37, UD15 49, DEF10 37%), but the worst 10% of days
  held more of the loss than the null for PP20 (64 vs 52%, p .008), PP10 (65 vs 54, p .03), UD15 (53 vs 45, p .04),
  and UD15 had a 9-day streak (p .03). About 4 of 35 tests under .05; not seen in 2024-26. Watch it forward.
- Across apps, correlation of daily ROI 2024-26: PP20-UD15 .20 (.02 once shared players are removed), PP20-BETR5 .01,
  UD15-BETR5 .06, DEF10 vs others -.02 to .17 (about 0 without shared bets). PP20-PP10 .68 (same bets).
  2026-27: PP20-UD15 .29 (.18 without shared players), PP20-BETR5 .23 (.05): small, not clearly above zero on 60 days.

What failed on bad days, measured AFTER the fact (PP20 2024-26, leg hit rate; average 56%):

| after-the-fact condition | hit % | share of legs % | could it be seen before tip? |
|---|---|---|---|
| player minutes 8+ over his last-10 mean | 33 | 14 | hardly |
| minutes 3-8 over | 44 | 27 | hardly |
| game total 20+ over the market total | 51 | 15 | no (r total vs surprise -.02) |
| overtime | 46 | 5 | no (r with total or spread about 0) |
| margin 5 or less | 53 | 23 | weakly (r spread vs margin .15-.21) |
| pace 108+ | 52 | 9 | not tested as a forecast |

### 2. Pre-tip predictors
46 day features tested on development (date permutation, false-discovery correction): slate size, market totals and share
of high totals, spreads, close games, blowout probability, line moves, back-to-backs, injury load (out rotation players,
questionables, vacated minutes), pace, number of picks and qualifying legs, average and weakest model edge, same-game and
same-team share, minutes volatility (last-10 std), starter share, weekday, season day, playoffs, yesterday's result,
trailing 7 days, drawdown state.
- None survives (smallest p .015, all q at least .27). The largest (same-team share r +.09, same-game share +.10, fewer
  games per leg) fell to about 0 in validation.
- Fitted day score (ridge): leave-one-month-out r = -.04; squared error worse than predicting nothing at every penalty.
- Bottom fifth of predicted days does not lose: PP20 development flat ROI +0.6% vs +1.0% middle vs +3.4% top; UD15 +4.4 /
  +1.0 / +2.4. In 2026-27 the score's r was +.11 to +.20 for PP/Betr/UD (opposite sign to development, about 60 days, the bottom
  bucket only 4-12 days). Not evidence of skill.
- Not tested: how much the injury report changed during the day (only window-time injury load), and board profiles (other study).

### 3. Policies on 2026-27 (once), against the plain policy
Flat, paired change in ROI, percentage points. * = 95% interval excludes zero.

| policy | PP20 | PP10 | BETR5 | UD15 | DEF10 |
|---|---|---|---|---|---|
| skip20 | +1.4 | +1.0 | +1.0 | +0.3 | +0.9 |
| scale | +1.3 | +1.0 | +3.1 | +1.1 | -3.0 |
| tau02 | -0.8 | -4.8 | -3.3 | +0.5 | -8.9 |
| capg2 | +0.4 | -1.6 | +4.0 | +2.3 | +0.3 |
| capt1 | +4.9* | +0.2 | +3.2 | +0.4 | +2.4 |
| stop1 | -0.9 | +1.2 | -4.1 | -0.9 | +3.1 |
| stop2 | -0.4 | -1.6 | +2.0 | -1.1 | -2.1* |
| noHiTot | +1.4 | +0.4 | +0.8 | +1.2 | +3.7* |

Real slips at owner stakes (PP/UD flex 4, Betr flex 3, DEF power 2), paired change in total profit $ / ROI points:

| policy | PP20 | PP10 | BETR5 | UD15 | DEF10 |
|---|---|---|---|---|---|
| skip20 | +18 / +8.1* | -25 / -0.7 | +6 / +12 | +25* / +8.6* | -115* / -2.9 |
| scale | 0 / +2.4 | -8 / +7.2 | +6 / +8.1 | +7 / +1.7 | -162* / -11.4* |
| tau02 | +153 / -20 | +188 / -50* | +11 / -1 | -6 / -19 | -87 / -25* |
| switch | -61 / -17* | -104 / -44* | +29* / +18 | +55 / +14 | same |
| capg2 | -88 / -4.7 | -10 / -14 | +5 / +4 | +13 / +4 | +62 / +10 |
| capt1 | -105 / -7.5 | -5 / -13 | +5 / +4 | +38 / +12 | -104 / -6.5 |
| hedge | -130 / -13 | -165* / -42* | -3 / -3 | - | - |
| stop1 | -133* / -6.9 | -85 / -7 | -12 / -17 | +20 / +6 | -33 / +9 |
| stop2 | -3 / +3.3 | -55 / -7 | 0 / +1 | +3 / 0 | -91* / -4.9 |
| noHiTot | +10 / +4.7 | -30 / -3 | -4 / -5 | +14* / +4.2* | +34 / +6.7* |

Passing the pre-registered rule: PP20 capt1 (flat), DEF10 noHiTot (flat and slip ROI; DEF10 is not out of sample here),
BETR5 switch (slip profit only, $29 over 54 days). Three passes in about 100 comparisons is what chance gives.
None is recommended as a proven rule. The skip20 gains on PP20/UD15 slips had negative development estimates, so they fail.

Plain policy 2026-27 (the baseline):

| selection | flat ROI % [95%] | losing days % | streak | max DD $ | slips/day | slip ROI % [95%] |
|---|---|---|---|---|---|---|
| PP20 | +5.0 [0.1, 9.5] | 33 | 5 | 72 | 3.2 | +35 [11, 59] |
| PP10 | +8.6 [0.7, 16.3] | 28 | 3 | 48 | 1.3 | +64 [18, 117] |
| BETR5 | +9.5 [-1.9, 19.9] | 37 | 3 | 15 | 0.8 | +8 [-29, 45] |
| UD15 | +1.5 [-4.7, 8.0] | 49 | 9 | 40 | 2.2 | -5 [-27, 22] |
| DEF10 (not OOS) | +17.7 [8.1, 26.9] | 35 | 4 | 47 | 4.0 | +35 [12, 58] |

Slip ROI on 45-60 days is very noisy; PP20 flex4 was -2% on development and +5% on validation.

### 4. Portfolio variance
- The four selections give about 42 legs a day, 39 distinct bets, 29-31 players, 6-7 games. With same-player
  correlation .42 (taken from SLIPSIM, assumed) that is about 30-32 independent bets, not 42. Top game holds 30-44% of legs.
- Spread vs one app, flat: 2024-26 all four had max drawdown $236 on $56.9k staked (0.4%) vs PP20 alone $223 on $34.9k
  (0.6%); 2026-27 $107 on $10.5k vs $72 on $5.5k. Losing days 45 vs 47% (2024-26), 26 vs 33% (2026-27).
- "Best app of the day" at the same daily stake: flat -0.3 [-1.0, +0.4] points and drawdown $283 vs $209 (2024-26);
  2026-27 +0.5 [-1.1, +2.1] and $102 vs $78. Slips: -0.4 [-4, +3] development, +10 [1, 20] 2026-27 (conflicting). Spread.

Slip structures on real outcomes, ROI % development / validation / 2026-27 (disjoint rank-ordered slips):

| app / selection | power 2 | flex 4 | flex 5 | flex 6 |
|---|---|---|---|---|
| PrizePicks PP20 | -10 / -6 / -7 | -2 / +5 / +35 | +3 / +3 / +13 | +12 / +15 / +80 |
| PrizePicks PP10 | -8 / -3 / 0 | +1 / -10 / +64 | +12 / -10 / +39 | -22 / +24 / +191 |
| Underdog UD15 | +5 / +3 / 0 | +2 / +2 / -5 | +24 / +8 / +4 | +31 / +42 / -5 |
| Betr BETR5 (power 2 / flex 3) | -11 / -8 / +17 | flex3: 0 / -18 / +8 | - | - |

Simulation, PrizePicks payouts, independent legs, 3 slips a day, 165 days (ASSUMED independence):

| leg hit | structure | losing days % | chance the season loses % |
|---|---|---|---|
| 56% | power 3 | 56 | 30 |
| 56% | flex 4 | 53 | 24 |
| 56% | flex 5 | 73 | 11 |
| 56% | flex 6 | 85 | 17 |
| 58% | power 3 | 52 | 5 |
| 58% | flex 4 | 48 | 2 |
| 58% | flex 5 | 69 | 0.7 |
| 58% | flex 6 | 82 | 3 |

At 56%, PrizePicks power 2, flex 2 and flex 3 lose money. More slips on NEW legs cuts season-loss risk sharply (25 flex-4
slips: about 2%, but that needs 100 independent legs, which these selections do not have). Reusing 12 legs in 12 slips
instead of 3 changes little (daily sd .92 vs 1.02, season loss 22 vs 25%).

### Recommended design (risk spreading, not prediction)
1. No day gate, no stake scaling, no stop-loss or weekly budget. Bet the same way every board day.
2. Spread across PrizePicks, Underdog and Betr; one leg per player per day; one leg per game per slip.
3. PrizePicks: flex 4 or 5 (flex 5 for season safety, flex 4 for fewer losing days); not power 2; no switching by day;
   no Over hedge leg. Underdog power 2 had the fewest losing days (40-42%) with about zero to +5% ROI.
4. Team cap of 1 is optional: it helped PP20 flat in 2026-27 but cut slip profit; not proven either way.
5. Size the bankroll for normal bad runs: losing days of 40-50% and streaks of 5-10 days are expected. Development max
   drawdown of flex-4 slips was about 74 stakes (PP20) and 34 stakes (UD15).

### Measured, assumed, not verified
- Measured: everything from real outcomes above. Assumed: break-evens and payout tables from research_x2_pricing
  (conservative; Betr central); voids as that module handles them; same-player correlation .42; simulation independence.
- DEF10 is this study's reconstruction (unpriced steals, blocks, stocks, rebounds by side, Unders, top 10). On 2024-26,
  which X2_NEWMKT did not use, it lost (-1.5% flat; power-2 slips -17% on development). Check the definition before relying
  on the December figure.
- Not verified: fills and in-app availability, payouts at placement, injury-report churn, live confirmation of anything here.
- Fix made during the study: x2_signals_player.min_std is a season-to-date MEAN of minutes, not a std; minutes
  volatility was recomputed from game logs. Other studies using that column as volatility should check.
