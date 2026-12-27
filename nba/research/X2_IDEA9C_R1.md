# X2 IDEA9C R1 - last seven untested ideas (N1-N7)

Paper research only. 2026-27 has been read many times before, so read every "holds in 2026-27" with that in mind.
Script: `nba/research_x2_idea9c.py` (residual screens). Aggregates: `nba_research.x2_idea9c_out`.
Residual = hit minus p_win; effect = top minus bottom tercile (or flag 1 minus 0), in points, with z in brackets.
dev = 2024-25 + 2025-26 to 01-31; val = rest of 2025-26; test = 2026-27. N3 uses Oct-Nov of 2024, 2025, 2026.

## N7. Underdog Flex one-loss settlement: published UV Flex-4 does NOT change

- The backtest settles Flex as base x product of the multipliers of the HIT legs, so it already depends on which leg lost.
- Stored quotes (`nba_market.ud_payout_quotes`, 344 rows): in 147 of 148 Flex quotes with a one-miss tier, that tier equals base x product of the largest n-1 multipliers (the maximum).
- Underdog help pages (articles 13161362 and 8974208) say the one-loss amount can depend on the losing pick when a modifier is above 1, and the live display shows the highest possible payout.
- Exact rule R: no leg above 1 -> quoted tier; otherwise hit-leg product. UVF4r 2026-27: as coded +64.5 [-5,148]; rule R +64.9 [-4,149]; always-quoted-maximum (upper bound) +70.8 [0,155].
- Only 1 of 71 UVF4r slips in 2026-27 is unboosted. Core+ 28.5 -> 28.5, Preferred 30.2 -> 30.3.
- Not checked on a settled boosted entry: that part rests on the help page.

Rule R, 2026-27 / pooled paid: flex3 rank +23.3 [-5,55] / -0.2; flex4 +64.9 [-4,149] / 25.4; flex5 +112.2 [-1,249] / 30.8; flex6 +198.6 [-44,589] / 83.7.

## Ledger

| angle | data used | variants | best result (per season) | shuffle null | verdict |
|---|---|---|---|---|---|
| N7 flex settlement | quotes, help pages, settle code, SLATE8 replay | 3 rules x UVF4r/UVF4n/flex3-6/Core+/Pref | +64.5 -> +64.9 (2026-27) | n/a | NO CHANGE |
| N1 arena scorekeeper | team logs, 4,136 games | 2,079 screen cells + 3 signals x 6 sets x 3 modes | assists change-vs-recent-arenas, Over: +4.0 (3.4) / +0.8 (0.4) / +1.8 (1.0) | strong cells 0; holds 44 vs median 34, p .18 | NO GAIN |
| N2 max P(at least one slip wins) | SLATE8 replay, Core/Core+/Pref | 45 + 20 shuffled runs | 2026-27 zero-win days -2 to -6 points, costing up to 23 ROI points | greedy results inside shuffled range | NO GAIN |
| N3 preseason vs carry-over | preseason logs 2023-24..2026-27 (about 2,000 rows each) | 776 cells + 24 overlays | preseason per-minute rate up vs down, Over, all stats: +4.3 (2.6) / +3.6 (2.8) / +3.6 (4.2) | strong 18 vs median 0 (p95 2); holds 44 vs 4; p<.02 | signal REAL (use as Oct-Nov model input, retest inside p_win); NO GAIN as a slip filter yet |
| N4 previous game overtime | 191 of 4,147 games | 2,167 cells + 3 signals x 6 sets x 3 modes | OT + back-to-back, Over: -7.1 (-2.2) / -0.7 (-0.1) / -6.8 (-1.7) | holds 8 vs median 6, p .37; strong 2, p .12 | NO GAIN |
| N5 history vs likely defender | per-game matchup files, 795,417 rows, 2023-10-24..2026-12-23 | 894 cells | primary defender 10+ career minutes, Over: +2.2 (2.3) / +1.5 (0.8) / -0.4 (-0.3) | strong 0; holds 21 vs 14, p .18 | NO GAIN |
| N6 previous nights' Over rate | all legs, 486 days | 945 cells + 216 regime filters | trailing 3 nights, Over: -1.2 (-2.1) / -0.2 (-0.3) / no test | holds 6 vs median 13.5, p .93; filters improving every period 35 vs shuffled median 40, p .68 | NO GAIN |

## N1 detail
Factor = home-arena total for a team's home games over the same team's road games, as-of, shrunk; raw, per-opportunity, home-credit and visitor-credit versions, tonight / change vs player's last 10 arenas / own recent arenas, home and away splits.
Spread is small (assists per FG made SD 1.3%, blocks 4.6%, steals 2.2%). Dev passes 164 vs shuffled median 98 (p95 134): a little real movement, about 1 point (tonight raw, Over, all: +1.0 (2.6) / +0.8 (1.2) / +0.5 (0.8)), not enough to hold.
Best overlay: Fliff F2 reorder by tonight's raw factor, 2026-27 28.0 -> 39.9 (difference [0.3,27.4], shuffled p .02). It is 1 of 77 overlay variants and nothing like it shows elsewhere. Not adopted.

## N2 detail
Current selection, zero-win day share / drought / losing-day run / max DD $ / ROI:

| option | dev | val | 2026-27 |
|---|---|---|---|
| Core | 38.2%, 5.4, 6.4, 110, -3.3 | 47.1%, 6.1, 6.6, 51, +2.0 | 19.7%, 2.5, 4.0, 112, +29.4 |
| Core+ | 30.6%, 4.6, 7.5, 109, +3.7 | 39.1%, 4.8, 8.0, 82, +4.3 | 10.7%, 1.8, 4.0, 113, +28.2 |
| Preferred | = Core+ (no anchor data) | = Core+ | 6.5%, 1.0, 3.2, 100, +30.4 |

- Pick the build with the highest P(at least one win) out of 200 (same slip count): zero-day change in points dev / val / 2026-27: Core +1.3 / +10.0 / +1.9; Core+ -1.3 / -1.7 / -2.3 [-6.8,2.5]; Preferred -1.3 / -1.7 / -1.5 [-4.5,1.5].
- Most distinct games: Core+ -5.9 [-9.7,-1.9] / -6.1 [-12.6,-0.3] / +1.0. Does not carry to 2026-27.
- Greedy on a 2x deeper pool, 2026-27: Core+ zero -5.7 with ROI 28.2 -> 8.2; Preferred -4.8 with ROI 30.4 -> 7.6 and DD 182.
- Method: Gaussian copula, 4,000 draws, same-game correlation 0 / .02 / .15, same-player 0 / .35 / .6; objectives P(one), P x EV, fewest shared legs, max EV; same caps and slip quotas as the current builder. Greedy at 1x depth could not fill the quota, so the best-of-200 test is the clean equal-slips one.

## N3 detail
Feature `drate` = preseason per-minute rate of the leg's stat over the player's previous-season last-25 per-minute rate, minus 1. Top tercile >= +14%, bottom <= -8% (cut on dev).
- Over, rebound combos (all apps): +6.4 (3.4) / +3.1 (2.0) / +4.6 (3.5). Underdog rebound combos: +6.9 (4.5) / +4.0 (2.0) / +5.1 (2.7).
- Same result against p_mkt (18 strong cells). Unders mirror Overs.
- What was asked, preseason MINUTES minus carry-over minutes, is flat: +2.1 (1.0) / -0.8 (-0.6) / +0.4 (0.3). Preseason usage: +3.5 (2.1) / +2.6 (2.4) / +0.8 (0.8).

Overlays on elected sets (signal fixed from dev; modes veto, require-favourable, reorder, reorder x3):

| set | mode | 2026-27 ROI base -> new | difference 95% | stake ratio | Oct-Nov 2024 / 2025 / 2026 |
|---|---|---|---|---|---|
| UV Flex-4 | veto | 64.5 -> 28.0 | [-100,17] | .97 | -12 -> -15 / 63 -> -3 / 80 -> 28 |
| UV 2-pick | veto | 28.5 -> 29.9 | [-10,14] | .98 | -13 -> -7 / 1 -> 8 / 33 -> 35 |
| Sleeper S1 | veto | 4.9 -> -0.6 | [-14,0] | 1.01 | 2026 only |

The other positives are in the risk table. The set results disagree, so no change to the current sets.

## Positive rows (none adopted)

| item | slips/day | ROI 2026-27 [95%] | H1 [95%] | H2 [95%] | max DD $ | losing-day run | drought | vs current |
|---|---|---|---|---|---|---|---|---|
| N3 F3 require favourable | 1.33 (from 1.70) | 46.2 [19,71] | 80.9 [50,98] | 37.8 [4,68] | 22 | 3 | 2 | +20.8 [0.7,39.8], p .04; stake 53% |
| N3 F2 veto | 2.68 (2.79) | 37.2 [12,61] | 13.8 [-19,47] | 50.1 [16,84] | 90 | 3 | 1 | +9.2 [-5.7,24.5], p .02 |
| N3 P5a reorder | 1.87 (1.83) | 38.4 [3,82] | 12.2 [-24,57] | 67.4 [3,132] | 48 | 5 | 1 | +7.6 [-9.4,27.6] |
| N1 F2 reorder x3 | 2.79 (2.79) | 39.9 [15,68] | 30.4 [-9,74] | 44.9 [13,79] | 86 | 3 | 1 | +11.9 [0.3,27.4], p .02 |

Fliff and PrizePicks-anchor sets have one season only. p values are per test, not corrected for the number of variants.
Worth a paper watch: Fliff favourites (F3) restricted to preseason-favourable legs in Oct-Nov; re-check in Oct-Nov 2027.

## Limits
- The pipeline's overlay step timed out (900 s statement limit on the Underdog quote extract), so overlays ran as local SLATE8 replays. The pipeline screens completed.
- Overlay signals use one pooled dev effect per signal, not per-stat effects.
- Standalone top-10 ROI per app under p_win / p_win x multiplier / p_mkt was NOT run for N1, N3, N4, N5. The per app/stat/side residual screens are the standalone evidence.
- N5: no announced-defender data exists. "Primary" = the player on the opponent's previous-game roster who has guarded him the most minutes in stored history (median 7.8 minutes).
- N6 regime filters that look large (for example 260% on P5a) keep 3-12% of stake; noise. "Play Unders only" adds nothing for the UV sets, which are already Under-only.
- No overlays for N5 (no screen signal).

## Appendix: N7 rule R (override of `research_x2_slate7.settle`)
```
if app=="underdog" and structure=="flex" and 0<misses<len(UD_FLEX[r]):
    if max(leg.m for leg in live) <= 1:   # unboosted: same whichever leg lost
        pay = UD_FLEX[r][misses] * product(largest r-misses multipliers)
    else: pay unchanged (base x product of hit multipliers)
```
N2 ran locally: replay of `research_x2_slate8` (load "drop"), current builder 200 seeds per day against the objectives above.
