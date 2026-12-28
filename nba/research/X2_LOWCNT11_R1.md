# X2 LOWCNT11 R1: a separate low-count value pool priced by the count-model blend

Research only, local replay. Nothing live touched, no tables written. Scripts (not pushed): coordinator scratch /home/claude/r11/lowcnt/ (build.py, lib.py, run1-4.py, hand.py, STATE.md with rules fixed before outcomes).
Follows X2_DISC11_R1. Slip builder and settlement: live replay (S8/S7).

## Verdict: NO GAIN for all five apps. Nothing to adopt, nothing to paper-track under the pre-set rule.

## Pool
Steals, blocks, stocks, threes, offensive rebounds, Q1 points/rebounds/assists; both sides; non-alternate; 26-27 open legs only, no prediction-market legs; PrizePicks half-point lines. Value = blend probability x app price; positive value only; top 10 a day, one per player.
Blend = p_win + count models (NB half-life 25, zero-inflated NB), logistic refit monthly on earlier months only, league quantities and bucket edges from earlier months only.

## Blend walk-forward (log loss minus p_win, x1e-4, low-count lines)
24-25 -4.2 [-12.7,4.5]; 25-26 -12.1 [-18.2,-6.1]; 26-27 -12.4 [-18.1,-7.0]; recalibration-only control +1.4 [-1.3,4.0] (val+test). The blend is a better probability. It is not enough to make a pool that pays.

## Primary cells (app's preferred structure; own ROI %; DD at $1 a slip)
| app, structure | by period | pooled [95%] | without top 5 slips | losing days | max DD | slips/day | six + pool minus six [95%] | verdict |
|---|---|---|---|---|---|---|---|---|
| Underdog 2 Standard | H1 -12.9, H2 +23.0 | +6.5 [-16,31] | -12.9 | 55% | 22 | 2.7 | -5.9 [-10.4,-1.5] | NO GAIN |
| PrizePicks 3 Power | 24-25 -16.0, 25-26 -3.4, 26-27 +23.8 | +1.5 [-13,16] | -6.3 | 76% | 42 | 1.3 | -0.8 [-4.6,3.5] | NO GAIN |
| Sleeper 2 Max | H1 -6.3, H2 +15.5 | +5.7 [-13,26] | -14.6 | 57% | 25 | 2.6 | -5.6 [-10.3,-0.6] | NO GAIN |
| Fliff 2 Max | H1 -18.2, H2 +0.7 | -6.7 [-27,15] | -34.2 | 68% | 29 | 2.4 | -6.8 [-11.2,-2.2] | NO GAIN |
| Betr 2 | 25-26 -7.6, 26-27 -14.6 | -9.9 [-19,-1] | -12.5 | 59% | 52 | 2.0 | -8.3 [-12.0,-4.4] | NO GAIN |

Live six replayed 10-20 to 12-22 at $1: ROI +33.9, losing days 42.5%, max DD 18.5, 10.3 slips/day. Adding all five pools: -16.5 [-24.8,-8.3], DD 37.6. Replacing PP3P+PP4F by any one pool: -1.6 to -11.4 ROI (PrizePicks pool -1.6 [-13,9]).
Pool vs live six: same leg 6-36%, same player-day 26-52%, daily profit correlation -0.09 to +0.31.
Underdog 24-26 has 1.0 placeholder multipliers: diagnostic only (+6.7 on the 2-pick), not in any figure above.

## Leg value (top-10 pool, flat leg ROI %)
Underdog H1 -6.5, H2 +7.9. PrizePicks -0.7 / +3.2 / +7.5 [0.4,14.6] (hit 54.6 / 56.8 / 59.2 vs 55.0 needed). Betr +5.9 / +0.8. Sleeper -0.3 / +3.4. Fliff -3.1 / -6.7.
All eligible low-count legs, no selection: losing or flat on both sides of every app (Under -10.3 to +0.3, Over -19.7 to -8.9).

## Blend vs plain p_win in the same pool (ROI points, primary cells)
Underdog +7.7 [-6,21]; PrizePicks -5.3 [-45,31]; Sleeper +14.8 [-5,36]; Fliff +9.2 [-13,31]; Betr +16.7 [3,30] (both lose). The plain control picks fewer legs on PrizePicks and Betr.

## Secondary cells (140 pool/structure rows incl. plain controls; 9 addition tests)
- Chosen on the first period, read on the last: Underdog 2-pick N20 m<=1.2 +17.0 then -1.3; PrizePicks 2 Power -8.8/-7.7 then +2.0; Betr 3 +8.4 then -6.7; Sleeper 3 Flex -4.4 then +13.5; Fliff 2 m<=2.2 -5.5 then +14.7.
- Positive in every period: Underdog only. 4 Flex +16.7 [-24,65] (p .15, -55.0 without top 5 slips); 2-pick N20 +3.7 [-10,17] (p .01, -5.3 without top 5); 2-pick N20 value>.05 +3.2, and +5.5 with m<=1.2 (intervals span 0; not null-tested).
- 4-6 pick Sleeper/Fliff figures are long-shot noise (up to +378 pooled with H1 -82).

## Shuffle null (outcomes permuted within app, period, side, price band; 500)
Underdog p .010, PrizePicks .018, Betr .004, Sleeper .004, Fliff .47. The ranking beats random legs at the same price on four apps, but random there loses 10 to 23%, so beating it is not profit.

## Checked by hand against box rows
Exum 02-21-25 steals U0.5 (1, L); O'Neale 11-28-26 threes O1.5 (0, L); Booker 11-05-26 Q1 points U6.5 (12, L). All match.

## Not proven / limits
No positive pool on any app. Blend form was picked in DISC11 after seeing 25-26 and 26-27. Q1 period data ends 12-10 (later Q1 legs use stale history). PrizePicks 24-25 playability unverified. Betr priced as fixed table. Live six figures are a replay, not placed results.

## Best untested idea met
Give the blend its own weights per stat (threes and stocks fill most of the pools), fitted walk-forward, and use it as a probability input only, not as a separate pool.
