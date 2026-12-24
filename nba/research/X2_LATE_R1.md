# X2 LATE R1: what is later information worth?

Research only, run 2026-12-24. Script `nba/research_x2_late.py`. Full output in `nba_research.x2_late_out` (run = `all`, `own`, `sample`).
Seasons: 2024-25 (development), 2025-26 (validation), 2026-27 (to 12-24).

## Conclusion

1. Injury news up to the standard cut (15:20 ET) matters a lot. On legs with a teammate status change after the previous evening, the gap to the line roughly halves. The chain already has this.
2. Injury news after the standard cut, up to tip-30, closes 13% / 2% / 1.5% of the remaining gap (2024-25 / 2025-26 / 2026-27, points+rebounds+assists+PRA pooled).
3. Knowing the actual starters at tip-30 (a perfect lineup feed, upper bound) closes 25% / 29% / 19% in total (cumulative with item 2). About 70-80% of the gap remains.
4. No selection rule held. No pre-registered rule with 100+ bets has a ROI interval above zero in 2025-26 or 2026-27. This agrees with the earlier news-timing result, now with the new projection and per-game cuts.
5. Rotation and probability-of-start features add about 0.01 minutes of MAE. Not worth adding.

## Method

- Cuts: previous evening 21:00, 11:00, 13:30, 15:30, standard (min of 15:20 and first tip-85m), 17:30, tip-60, tip-30, "perfect" (actual DNPs marked Out). Clock cuts are capped at tip-30. Report publish time comes from the PDF file name in America/New_York.
- Availability walk and models imported from `nba/x2_daily_avail.py`.
- `v2x` = baseline v2.1 DAY row x (availability projection at cut / at standard cut, clipped 0.5-1.8). `own` = the availability layer's own projection.
- `t30_lineup` = tip-30 plus the actual starting flag (walk-forward booster). Compare it with its control for the pure lineup effect.
- Intervals are 95%, bootstrap clustered by day.

## A. Accuracy by cut (65,528 played player-games, three seasons pooled)

| cut | min MAE own | min MAE v2x | PTS MAE | REB | AST | PRA | PTS CRPS | PRA CRPS |
|---|---|---|---|---|---|---|---|---|
| prev evening | 4.722 | 4.703 | 4.454 | 1.833 | 1.293 | 5.838 | 3.140 | 4.127 |
| 11:00 | 4.718 | 4.698 | 4.453 | 1.832 | 1.293 | 5.835 | 3.138 | 4.124 |
| 13:30 | 4.653 | 4.635 | 4.432 | 1.825 | 1.290 | 5.795 | 3.123 | 4.096 |
| 15:30 | 4.611 | 4.605 | 4.420 | 1.822 | 1.287 | 5.774 | 3.114 | 4.080 |
| standard | 4.629 | 4.607 | 4.421 | 1.822 | 1.287 | 5.775 | 3.114 | 4.081 |
| 17:30 | 4.584 | 4.599 | 4.417 | 1.821 | 1.287 | 5.769 | 3.113 | 4.077 |
| tip-60 | 4.560 | 4.593 | 4.415 | 1.820 | 1.287 | 5.765 | 3.111 | 4.074 |
| tip-30 | 4.538 | 4.576 | 4.409 | 1.817 | 1.286 | 5.753 | 3.106 | 4.065 |
| tip-30 + starters | 4.434 | 4.495 | 4.394 | 1.812 | 1.283 | 5.722 | 3.096 | 4.043 |
| "perfect" | 4.537 | 4.662 | 4.450 | 1.828 | 1.294 | 5.823 | 3.137 | 4.116 |

Stat columns are v2x. Minutes tip-30 minus standard: own [-0.105, -0.079], v2x [-0.041, -0.020].

"Perfect availability" is NOT a ceiling here: it treats every DNP (coach decisions too) as a late Out, and v2x gets worse with it. So "share of total error removed against perfect" is not a reliable number. On minutes with `own`, tip-60 gets 74% and tip-30 99% of the standard-to-perfect step (0.092), but the starting flag goes well beyond that step.

Post-run check (regular season, 61,559 rows, no interval): adding the availability minutes change to v2 minutes works better than the ratio. v2 standard 4.592; 17:30 4.576; tip-60 4.566; tip-30 4.548; previous evening 4.699.

### Minutes MAE by split (own): prev / standard / tip-30 / tip-30+starters

| split | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|
| all | 4.765/4.684/4.585/4.509 | 4.734/4.630/4.544/4.419 | 4.562/4.470/4.388/4.266 |
| teammate change prev to std | 5.168/4.831/4.750/4.646 | 5.084/4.755/4.675/4.504 | 5.066/4.772/4.673/4.489 |
| no change prev to std | 4.636/4.637/4.532/4.465 | 4.578/4.574/4.485/4.381 | 4.329/4.330/4.256/4.162 |
| teammate change std to tip-30 | 4.980/4.879/4.684/4.588 | 4.961/4.829/4.660/4.507 | 4.856/4.726/4.551/4.406 |
| no change std to tip-30 | 4.565/4.501/4.492/4.435 | 4.528/4.449/4.438/4.338 | 4.304/4.246/4.246/4.142 |
| starters | 4.301/4.282/4.243/4.217 | 4.304/4.280/4.234/4.153 | 4.126/4.111/4.093/4.008 |
| bench | 5.159/5.025/4.874/4.756 | 5.091/4.919/4.800/4.639 | 4.939/4.781/4.643/4.489 |
| tip 19:30 or earlier | 4.911/4.822/4.757/4.677 | 4.668/4.547/4.481/4.353 | 4.540/4.453/4.389/4.290 |
| tip 20:00 or later | 4.690/4.613/4.495/4.421 | 4.796/4.706/4.601/4.479 | 4.581/4.485/4.387/4.245 |

### Gap to the posted line (half-point main lines, line MAE minus ours, v2x; negative = the line is better)

| set | season | n | prev | standard | tip-30 | tip-30+starters |
|---|---|---|---|---|---|---|
| all | 2024-25 | 36,790 | -0.135 | -0.104 [-0.130,-0.084] | -0.091 [-0.117,-0.070] | -0.078 |
| all | 2025-26 | 42,551 | -0.120 | -0.089 [-0.111,-0.067] | -0.087 [-0.111,-0.062] | -0.063 |
| all | 2026-27 | 14,907 | -0.099 | -0.068 [-0.101,-0.037] | -0.067 [-0.098,-0.037] | -0.055 |
| teammate change prev to std | 2024-25 | 8,245 | -0.248 | -0.112 | -0.099 | -0.083 |
| same | 2025-26 | 12,601 | -0.169 | -0.073 | -0.069 | -0.051 |
| same | 2026-27 | 4,445 | -0.182 | -0.088 | -0.080 | -0.067 |
| teammate change std to tip-30 | 2024-25 | 15,910 | -0.172 | -0.129 | -0.098 | -0.090 |
| same | 2025-26 | 18,792 | -0.108 | -0.072 | -0.062 | -0.043 |
| same | 2026-27 | 6,507 | -0.125 | -0.086 | -0.082 | -0.049 |

By prop, standard / tip-30 / +starters: points -0.089/-0.075/-0.068, -0.079/-0.078/-0.061, -0.069/-0.067/-0.051; PRA -0.178/-0.159/-0.133, -0.146/-0.144/-0.105, -0.122/-0.122/-0.106. Rebounds and assists are within 0.03 of the line (rebounds ahead in 2026-27).

The line used is the latest capture (about 17:40 ET in 2024-25 and 2025-26, 16:20 in 2026-27), so it is usually newer than our standard cut. The gap for the `own` engine was not computed (see "Not verified").

## B. How late are the boards (2026-27 regular lines, latest capture per leg)

| app | legs | days | median capture ET | median min to tip | usable 15:30 | usable 17:30 | usable 19:00 | usable 20:00 | teammate scratch after capture |
|---|---|---|---|---|---|---|---|---|---|
| Betr | 23,474 | 54 | 16:29 | 206 | 15% | 91% | 70% | 28% | 16% |
| Fliff | 32,612 | 55 | 16:29 | 206 | 15% | 89% | 70% | 28% | 16% |
| PrizePicks | 32,433 | 61 | 16:20 | 218 | 15% | 91% | 69% | 29% | 16% |
| Sleeper | 35,794 | 61 | 16:18 | 221 | 14% | 91% | 68% | 28% | 17% |
| Underdog | 6,266 | 61 | 16:20 | 219 | 12% | 93% | 71% | 30% | 18% |

Usable = captured by that time and the game not yet tipped. 97-98% of legs are still open at 13:30 and 15:30, 93-94% at 17:30. 94-95% were captured more than 60 minutes before tip and 97-98% more than 30. Earlier seasons: median capture 17:40, usable at 17:30 about 84-86%. A single late build time loses legs; a tip-30 cut needs a re-score per tip wave.

## C. Selection

### C1. Top 10/20 per app-day, later cut against standard cut on the same legs

Leg-weighted pool over apps, MORE and LESS, top 10 and top 20. "cells" counts app x side x top-N groups whose hit-rate difference interval is above / below zero.

| engine | later cut | season | hit std to later | ROI std to later | share of picks changed | cells up/down |
|---|---|---|---|---|---|---|
| v2x | tip-30 | 2024-25 | .535 to .541 | -1.3% to -0.3% | 17% | 1/0 of 8 |
| v2x | tip-30 | 2025-26 | .541 to .546 | -0.3% to +0.6% | 19% | 1/0 of 12 |
| v2x | tip-30 | 2026-27 | .539 to .544 | -5.2% to -4.2% | 15% | 3/0 of 20 |
| v2x | tip-30+starters | 2024-25 | .535 to .544 | -1.3% to +0.4% | 25% | 3/0 of 8 |
| v2x | tip-30+starters | 2025-26 | .541 to .557 | -0.3% to +2.6% | 31% | 8/0 of 12 |
| v2x | tip-30+starters | 2026-27 | .539 to .544 | -5.2% to -4.0% | 29% | 0/1 of 20 |
| own | tip-30 | 2024-25 | .521 to .528 | -3.9% to -2.8% | 18% | 2/0 of 8 |
| own | tip-30 | 2025-26 | .526 to .527 | -3.1% to -2.8% | 18% | 0/0 of 12 |
| own | tip-30 | 2026-27 | .538 to .546 | -4.8% to -3.3% | 14% | 1/0 of 20 |
| own | tip-30+starters | 2024-25 | .521 to .535 | -3.9% to -1.4% | 26% | 4/0 of 8 |
| own | tip-30+starters | 2025-26 | .526 to .538 | -3.1% to -0.8% | 28% | 5/0 of 12 |
| own | tip-30+starters | 2026-27 | .538 to .550 | -4.8% to -2.6% | 26% | 2/0 of 20 |

Half against whole lines (v2x, tip-30, hit std to later): half .531 to .538, .538 to .541, .540 to .545; whole .520 to .524, .519 to .520, .514 to .514.

The 17:30 cut changes 6-10% of picks and moves hit rate by about 0.1 point. These are upper bounds: they assume the line can still be entered at the captured value after the news.

### Top 10, v2x, tip-30: hit std to later [95% interval of the difference]

| app | season | MORE | LESS |
|---|---|---|---|
| PrizePicks | 2024-25 | .528 to .527 [-.014,.013] | .567 to .563 [-.016,.007] |
| PrizePicks | 2025-26 | .559 to .565 [-.007,.020] | .565 to .565 [-.013,.012] |
| PrizePicks | 2026-27 | .510 to .510 [-.027,.028] | .531 to .541 [-.010,.031] |
| Underdog | 2024-25 | .509 to .519 [-.003,.023] | .550 to .558 [-.006,.020] |
| Underdog | 2025-26 | .514 to .522 [-.006,.023] | .561 to .558 [-.015,.010] |
| Underdog | 2026-27 | .504 to .517 [-.008,.033] | .520 to .536 [-.003,.034] |
| Betr | 2025-26 | .529 to .539 [-.004,.026] | .557 to .562 [-.009,.017] |
| Betr | 2026-27 | .495 to .509 [-.008,.035] | .554 to .539 [-.034,.006] |
| Sleeper | 2026-27 | .547 to .569 [.003,.044] | .580 to .580 [-.021,.021] |
| Fliff | 2026-27 | .540 to .569 [.003,.055] | .586 to .591 [-.018,.026] |

Sleeper and Fliff stay negative on ROI for MORE despite the higher hit rate (-8.2%, -6.5%).

### C2. Pre-registered rules (in the script header, committed before any 2026-27 number of this study)

S = standard cut, L = tip-30. dmin = availability minutes at L minus at S. The app line must predate the report with the news and be unchanged if captured again. Late scratch = teammate averaging 20+ minutes who is Out/Doubtful at L and not at S.
R1 MORE, late scratch, dmin >= +2. R2 same, >= +4. R3 LESS, dmin <= -2. R4 LESS, <= -4. R5 LESS, a 20+ minute teammate returns, dmin <= -1. R6 MORE, late scratch, P(over) up .05+ and >= .55. R7 LESS, P(under) up .05+ and >= .55. R8 = R1 and projected starter at L but not at S.
Disclosure: X2_NEWS_R1 and X2_AVAIL_R1 had already reported 2026-27 numbers for related rules.

All apps, all lines, v2x. Hit / ROI [95% interval] (n).

| rule | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|
| R1 | .631 / +16% [0,+31] (925) | .524 / -4% [-13,+6] (2317) | .548 / 0% [-26,+23] (606) |
| R2 | .773 / +42% [+9,+67] (154) | .446 / -18% [-38,+4] (390) | .770 / +40% [-21,+83] (61) |
| R3 | .510 / -6% [-26,+14] (439) | .469 / -14% [-26,-1] (1177) | .669 / +22% [-35,+73] (118) |
| R4 | .360 / -34% (25) | 1.000 / +83% (22) | none |
| R5 | .607 / +12% [-9,+34] (428) | .595 / +9% [-2,+20] (1400) | none |
| R6 | .595 / +10% [-5,+21] (1205) | .543 / 0% [-7,+7] (3175) | .575 / +4% [-9,+18] (1226) |
| R7 | .579 / +7% [-4,+16] (1642) | .535 / -2% [-9,+6] (2990) | .591 / +7% [-18,+29] (633) |
| R8 | .670 / +23% [0,+45] (306) | .554 / +2% [-13,+16] (937) | .564 / +2% [-41,+42] (234) |

R4 (n=22, 2 days) and the R6 whole-line subset in 2026-27 (n=32) have intervals above zero; with over 100 cells these mean nothing. Per-app and `own` engine rows are in `x2_late_out`. They give the same verdict. R5 and R7 sit mildly above their base rates in all seasons with rows; they are candidates to track forward, not to bet.

## D. Starting lineups and rotations (stored data)

Starter accuracy (55,392 played rows): availability projection .894, previous game's starting five .914, new model .924 at standard cut and .927 at tip-30. Period-log coverage of box rows 77% (last date 2026-12-10, regular season periods only).

Minutes MAE, three seasons:

| cut | availability | control booster | + rotation and P(start) | + actual starting flag |
|---|---|---|---|---|
| standard | 4.626 | 4.617 | 4.607 [-.015,-.005] | 4.444 [-.187,-.157] |
| tip-30 | 4.530 | 4.528 | 4.509 [-.024,-.014] | 4.379 [-.163,-.134] |

Intervals are against the control. Where the starter differs from the projection (5,845 rows), the flag takes MAE from 6.02 to 4.80.

## E. Data sources (limited survey)

Only the three rows marked "page read" were opened. The others come from search result titles and links only, or prior knowledge; treat their terms, limits, blocking and history as unverified. No bulk data pulled.

| source | what | publish time | terms | limits / cloud block | history | back-test |
|---|---|---|---|---|---|---|
| Official injury report PDFs (ak-static.cms.nba.com), already ingested | 2 late scratches | day before by 17:00 local; game day 11:00-13:00 local; then frequent updates (official.nba.com, page read) | nba.com terms (below) | works in current chain | three seasons stored | honest: timestamped |
| nba.com terms of use (nba.com/termsofuse, page read) | - | - | NBA statistics limited to news or private non-commercial use with attribution; not for gambling or commercial products | - | - | applies to any NBA-hosted stats; owner should decide |
| NBA CDN live JSON (cdn.nba.com) | 1, 3 | to verify | same | one test request: HTTP 403 from this cloud IP | to verify | forward only at best |
| stats.nba.com (play-by-play, GameRotation, tracking) | 3, 4 | after the game | same | widely reported to time out from cloud IPs (titles only, to verify) | back-fillable (assumed) | usable as lagged features; postgame, so as-of by game date |
| github.com/shufinskiy/nba_data (page read) | 3 | after season/periodic | Apache-2.0 on the repo; underlying NBA terms still apply | static files | 1996/97 to 2024/25 as listed, last update 2025-02-26 | 2024-25 yes (lagged features); later seasons to verify |
| pbpstats | 3 | after the game | to verify | to verify | to verify | lagged features |
| RotoWire lineups page (rotowire.com/basketball/nba-lineups.php) | 1, 2 | projected, then confirmed near tip (to verify) | to verify; assume automated use restricted until read | to verify | no point-in-time archive known | forward only |
| FantasyPros dated lineup pages (fantasypros.com/nba/lineups/DATE) | 1 | to verify | to verify | to verify | dated URLs exist | not honest unless capture time is proven |
| RotoGrinders, FanDuel Research lineup pages | 1 | to verify | to verify | to verify | to verify | forward only |
| ESPN site API | 1, 2 | to verify | unofficial, undocumented; to verify | injuries already snapshotted by the project | no point-in-time history known | forward only |
| balldontlie | 1, 3 | to verify | needs an account/key: excluded | - | - | not used |
| SportsData.io, BigDataBall | 1, 3 | - | paid: excluded | - | - | not used |

Tracking-derived stats (touches, potential assists, distance): only the stats.nba.com route was identified as free.

Official confirmed starters are commonly understood to be released about 30 minutes before tip. This was not verified here.

Honest back-test today: stored injury report, box scores, starter flags, period logs, lagged play-by-play. Confirmed-lineup timing cannot be back-tested honestly; only a forward log with our own capture timestamps can do it.

## F. Recommendations (nothing was changed)

1. Make the final score after the board capture and re-score per tip wave (tip-60 / tip-30) from the injury report already ingested. Expected: minutes MAE about 0.04 to 0.09 lower, stat MAE 0.1-0.8% lower. No ROI gain was demonstrated.
2. When carrying availability news into v2, test adding the minutes change (not multiplying by the ratio): 0.044 MAE gain at tip-30 against 0.031 (different row sets, to confirm).
3. Start a timestamped forward log of confirmed lineups from one source whose terms allow it (owner decision). Upper bound: minutes MAE another 0.10-0.15 lower and 0.012-0.024 stat units off the gap. Judge it after 30-40 game days.
4. Do not add late-news bet rules. Track R5 and R7 in shadow only if wanted.
5. Skip rotation/coach-stability features.

## Measured vs assumed

Measured: all tables in A-D.
Assumed: the injury report was public at its header time; the line could still be entered at its captured value; app payout break-evens (PrizePicks .5503, Underdog .5345 x multiplier, Betr .5425, Sleeper/Fliff stored multiplier as decimal odds); v2 responds to news in proportion to the availability layer.

## Not verified

- `STAGE=own` swapped the engine only after sections A2/A3 were computed, so its A2/A3 repeat v2x. Only C (selection) uses the second engine. The gap to the line for `own` is not computed.
- "prev evening" uses box scores through the previous day, a slight leak for late games that night.
- The script was compile-checked before the first push; the second change was not checked locally (both full runs succeeded).
- The lineup result uses actual starters for players who played; a live feed would be a bit worse, and late lineup changes are not modelled.
- Selection differences were not tested jointly across the many cells.
- Data-source terms, rate limits and blocking, except where marked "page read" or tested.

## Files and tables

- `nba/research_x2_late.py` (about 41 KB, env STAGE=sample|all|own)
- `nba/research/X2_LATE_R1.md`
- `nba_research.x2_late_out`: 3,075 rows, 936 kB
- `nba_research.x2_late_minutes`: about 752,000 rows, 48 MB (minutes and status by player, game and cut)
