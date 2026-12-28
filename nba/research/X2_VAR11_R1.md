# X2 VAR11 R1 - fewer losing days, smaller drawdown, more ROI (2026-12-27)
Local replay only; no writes, pushes or workflow runs. Scripts here: lib.py, base.py, q1a.py, q1c.py, q3.py, q3b.py, q45.py, q5b.py, q6.py (raw outputs q1c.txt, q3.txt, q45.txt, q6.txt).
Run: `. /home/claude/r9/close9/env.sh; python3 base.py` first.
Base reproduced: ROI 32.6, losing days 41.9%, DD 19.2 (26-27, 60 days, flat $1). Intervals: 95%, day bootstrap.

## Verdicts
| # | item | verdict |
|---|---|---|
| 1 | build slips to minimise shared risk | NO GAIN - legs are not measurably correlated |
| 2 | pairing by leg strength | NO GAIN - sign changes by season/set |
| 3 | structure mix | NO GAIN as a change; PAPER: more weight on Fliff 2-picks |
| 4 | slate-size rule (Underdog) | NO GAIN - three seasons do not agree |
| 5 | max 2 slips a set (Fliff, PrizePicks) | PAPER (rule below) |
| 6 | stake ladders | no ROI effect; risk choice = OWNER DECISION |

## 1. Which legs and slips lose together
Leg pairs (win/loss residual correlation)
| relation | UV 3 seasons | PP anchor 26-27 | Fliff 26-27 |
|---|---|---|---|
| same team | -0.013 [-0.032,+0.007] | +0.013 [-0.051,+0.072] | +0.028 [-0.045,+0.096] |
| opposite team, same game | +0.003 [-0.014,+0.021] | +0.020 [-0.047,+0.087] | -0.017 [-0.095,+0.053] |
| other game | +0.002 [-0.006,+0.010] | +0.013 [-0.009,+0.037] | -0.009 [-0.026,+0.008] |
Stat family and Over/Under splits: all intervals include 0. "Same news" was measured only as same team.

Slip pairs, excess chance that both lose (points)
| season | share a player | share a game, no player | no shared game |
|---|---|---|---|
| 24-25 | +8.6 [+2.4,+14.7] | +1.3 [-7.4,+10.0] | -1.4 [-7.1,+4.3] |
| 25-26 | +7.5 [+1.7,+13.2] | +0.9 [-7.1,+9.7] | -1.9 [-7.3,+3.3] |
| 26-27 | +5.3 [-1.0,+11.9] | +0.0 [-5.5,+6.1] | +1.2 [-4.5,+8.6] |
Only reused players tie slips together (Flex-4 reuses the 2-pick legs; PP 4-Flex reuses the 3-Power legs). The 34% game cap already keeps a game to one slip per set.

## 1+2. Same legs, regrouped, vs random regrouping (26-27, all six sets; random: ROI 32.1, losing 41.3, DD 19.7)
| variant | ROI diff | losing-day diff | DD |
|---|---|---|---|
| spread games | +0.2 [-0.6,+1.1] | -0.3 [-1.1,+0.5] | 18.9 |
| stack same game in one slip | +0.0 [-0.8,+0.9] | +0.3 [-0.5,+1.0] | 19.7 |
| mix stat families | +0.1 [-1.6,+1.6] | +0.2 [-0.8,+1.2] | 20.5 |
| same stat family together | +1.2 [-2.0,+4.5] | -1.1 [-3.0,+0.7] | 18.4 |
| correlation model, pack / split | -0.5 / +0.6 | +0.3 / -0.5 | 19.1 / 18.0 |
| best with best | -1.7 [-6.4,+3.3] | +1.8 [-0.8,+4.3] | 22.3 |
| best with worst | +0.3 [-2.6,+3.6] | -0.1 [-1.6,+1.4] | 20.1 |
| top half x bottom half | +1.6 [-1.8,+5.1] | -0.5 [-2.8,+1.8] | 18.1 |

Strength pairing, ROI diff vs random
| set | best-best | best-worst | half x half |
|---|---|---|---|
| UV2 24-25 | +3.7 [+0.2,+7.4] | -3.4 [-6.7,-0.1] | +0.1 |
| UV2 25-26 | -1.1 | -0.5 | -0.0 |
| UV2 26-27 | +1.0 | +2.9 [-3.7,+10.4] | -0.0 |
| F2 26-27 | -4.9 | +0.1 | +0.6 |
| P5a 26-27 | -9.9 [-20.0,+1.3] | +1.9 | +3.7 [+0.5,+6.9] |
76 comparisons; the few intervals that miss 0 do not repeat. Random regrouping itself spans ROI 22 to 43 and DD 12 to 30: that spread is luck.
Fliff same-game pairs were excluded (not priced).

## 3. Structure mix at fixed daily risk (DD in daily stakes)
Families alone, 26-27
| family | ROI | losing days | DD |
|---|---|---|---|
| UD 2-pick | 26.7 | 45.0 | 5.2 |
| UD 3-Flex | 31.1 | 48.0 | 5.1 |
| UD Flex-4 | 71.4 | 60.5 | 4.7 |
| Fliff 2 | 27.6 | 42.7 | 3.2 |
| PP 2-Power | 9.4 | 42.9 | 6.2 |
| PP 3-Power | 27.7 | 63.8 | 9.1 |
| PP 4-Flex | 28.7 | 58.9 | 6.1 |
Current mix at fixed risk: ROI 32.3, losing 41.7, DD 1.82 (UD2 25%, F4 13%, Fliff 31%, PP3 16%, PP4 14%).
| change | ROI diff | losing-day diff |
|---|---|---|
| Fliff 2 weight doubled | -0.5 [-5.8,+4.1] | -3.9 [-8.5,-0.2] (H1 -5.0, H2 -2.8) |
| drop UD Flex-4 | -4.2 [-15.2,+4.1] | -1.7 [-3.6,+0.2] |
| UD Flex-4 -> 3-Flex | -4.7 [-14.2,+2.7] | -2.1 [-3.6,-0.5] |
| UD 2-pick -> 3-Flex | +1.0 [-1.8,+4.2] | +0.3 |
| PP 3-Power -> 2-Power | -3.0 [-5.7,-0.6] | -0.5 |
| 2-picks only | -9.7 [-21.1,+0.1] | -2.7 |
| 2-pick share halved | +2.1 [-2.9,+7.8] | +4.2 [+2.0,+6.5] |
Grid of 462 mixes chosen on H1: in H2 losing 40.8-43.6 vs current 42.9, ROI 18.7-27.3 vs 28.6. No gain.
Underdog past seasons: 3-Flex alone ROI 2.0 / 2.1 vs 2-pick 9.9 / 7.0; 2-pick to 3-Flex ROI -5.3 [-8.3,-2.5] / -2.6 [-6.3,+1.0].
UD Flex-4 paid 2.4% less (in-app quote): mix ROI 31.9.

## 4. Slate size, Underdog sets (UV2+UVF4r, ROI of days with k+ games minus all)
| k | 24-25 | 25-26 | 26-27 |
|---|---|---|---|
| 3+ | +0.4 | -0.1 | +2.0 |
| 4+ | +0.2 [-4.2,+4.4] | +0.8 [-3.2,+4.8] | +4.0 [-2.2,+12.8] |
| 6+ | +2.6 | +4.2 | -5.2 |
| 8+ | +7.4 | +9.9 | -6.8 |
| 9+ | +11.7 | +8.8 | +0.6 |
21 rules tried (7 thresholds x 3 groups). UV2 at 9+ is positive in all three (+6.0, +10.0, +3.3) but every interval spans 0 and it skips most days. Few-game days are not bad for Underdog in past seasons (UV2 1-3 games: +13.2 / +11.1). No rule.

## 5. Max 2 slips a set a day, Fliff and PrizePicks (26-27)
| scope | all | first two | diff | shuffle (2 random slips kept) |
|---|---|---|---|---|
| six sets | 32.6 | 35.4 | +2.9 [-0.1,+6.0] | +0.6 [+0.1,+1.0], 0 of 500 reach +2.9 |
| Fliff+PP only | 30.7 | 35.6 | +4.8 [+0.3,+9.7] | +0.7, 0 of 500 |
- Same set-day, slips 1-2 minus 3rd+: +34.8 [+5.4,+65.0].
- Likely reason: the game cap makes later slips use reserve legs (rank 11+): 18% of legs in F2 3rd+ slips, 59% in PP 3-Power 3rd slips, 0-4% in first slips.
- Against: H2 only +0.6 (H1 +5.2); Underdog past seasons show no such effect; it was the best of ~290 variations, which the shuffle does not correct for.
Forward sample needed (80% power, one-sided 5%): 270 slate days if the effect is +2.9; about 1,080 if it is half that. Two-sided 340 / 1,360.

PAPER RULE (no change to live slips)
1. Keep publishing all slips; record each slip's build number within its set-day and each leg's rank.
2. Count from 2026-12-28, F2, F3, PP 3-Power, PP 4-Flex.
3. Measure: (ROI of slips 1-2) - (ROI of all), and slips 1-2 vs 3rd+ on the same set-day.
4. Look at 100 slate days: drop the rule if the difference is <= 0.
5. Adopt only at 270 days if difference >= +2 pts, same-day gap > 0 with one-sided p < 0.05, and positive in both halves.

## 6. Stake (20,000 resampled seasons; final $ 5/50/95; DD med/95th)
60 slate days
| policy | backtest final | DD | neg% | +6% world final | DD | neg% |
|---|---|---|---|---|---|---|
| flat $1 | 83/198/323 | 22/43 | 0.1 | -66/39/154 | 42/95 | 28 |
| +$1 per $25, no cap (LIVE) | 55/3,361/196,902 | 1,432/48,939 | 1.1 | -71/9/820 | 93/742 | 43 |
| +$1 per $25, cap $3 | 105/455/859 | 56/86 | 0.5 | -70/23/321 | 69/116 | 36 |
| +$1 per $25, cap $5 | 96/663/1,331 | 84/127 | 0.7 | -70/15/447 | 83/142 | 40 |
| +$1 per $25, cap $10 | 72/1,094/2,403 | 148/230 | 0.9 | -71/10/672 | 91/231 | 42 |
| +$1 per $25, cap $20 | 61/1,739/4,315 | 260/429 | 1.0 | -71/9/918 | 92/384 | 43 |
| +$1 per $50, cap $5 | 87/599/1,231 | 79/152 | 0.4 | -67/26/380 | 66/147 | 33 |
| +$1 per $100, no cap | 78/328/1,154 | 51/152 | 0.2 | -66/38/197 | 47/105 | 28 |
| step 25 x unit | 112/765/2,032 | 110/249 | 0.6 | -70/17/464 | 78/183 | 39 |
| step 100 x unit | 78/286/657 | 38/81 | 0.2 | -66/38/201 | 47/102 | 28 |
| 1% of $200 per slip | 188/958/3,545 | 149/444 | 0.4 | -107/53/558 | 111/215 | 36 |
170 slate days, +6% world: flat -108/112/347 (neg 20%); $25 no cap -122/14/23,632 (42%); cap $3 -117/129/728 (26%); cap $5 -119/121/1,059 (30%); 1% of $200 -167/196/3,618 (30%, bank halved 28%); 3% of $200 -201/-70/86,433 (55%, halved 76%).
- Uncapped and large-fraction backtest paths reach stakes no app accepts; read them as "not real".
- Bank fractions use a $1 minimum stake. +6% world = wins turned to losses at random (keep 0.80).
- Ladder rule checked against the live ladder_unit: 0 difference.
- A ladder never raises ROI; in the +6% world every faster ladder lowers the median and raises the chance of ending negative.

## Limits
26-27 is one 60-day season for Fliff and PrizePicks. Payouts are assumed fixed multipliers (BLIND10 pool-format caveat). No shuffle null was needed for adoption because nothing is adopted.
