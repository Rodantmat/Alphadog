# X2 untested idea families, round 1 (2026-12-23). Research only

Script `nba/research_x2_untested.py`, workflow `nba-research-run.yml`. All 298 cells: `nba_research.x2_untested_cells` (jsonb stats per window); printed lines: `nba_research.x2_untested_out`.

**Result: no family is a candidate.** 298 cells, 285 with 100+ forward legs, 19 of those positive, none with a bootstrap interval above zero. Best forward cell with 300+ legs: +7.5% (Underdog early-season, lost 9% on the earlier window so it was not chosen). Owner's bar: 2026-27 > 30% to Nov 8 and > 45% from Nov 9.

## 0. How the rules were fixed, and what changed
- The rules below were fixed in the script committed before the first run (commit 46feb2e). This document was written after the results, not before.
- After run 1, three changes were made and the run repeated. These are not blind: (a) referee crews use league-relative values (`crew_*_vs_lg`), because raw crew fouls and free throws shifted by season and left the low-crew cells with no 2026-27 legs; (b) a history app with no earlier season for a prop (period, fantasy and some stat props) now uses the current-season split; (c) named pair correlations are reported from smaller samples (mining still needs n >= 500). Forward ROI run 1 to run 2: family 4 -12.6 to -7.3, 5 -10.8 to -7.9, 6 -4.7 to -4.5, 7 -14.7 to -13.5, 9 -2.9 to -3.7.

## 1. Common rules
- Legs: `x2_legs`, regular season, playable, priced; regular lines only (period props also use priced alternates). PrizePicks half-point lines only; its goblins/demons are left out (modelled multipliers). Underdog regular lines at the default 1.0 are included. Betr regular lines only, price assumed (table). `fliff_sb` and Pick6 left out.
- Flat leg ROI: won x multiplier x (PrizePicks 1.845, Underdog 1.871, Betr 1.843, Sleeper and Fliff 1) - 1. Void and push excluded.
- Windows: PrizePicks, Underdog, Betr choose on 2024-25 + 2025-26 (Betr has 2025-26 only) and measure on 2026-27 (A to Nov 8, B Nov 9 to Dec 21). Sleeper, Fliff, and history apps' new props, choose on Oct 20 to Nov 20 and measure Nov 21 to Dec 21. For these, the A and B columns include the choosing window (marked s).
- Quantile thresholds come from the choosing window only. Per app and sub-family the cell with the best earlier ROI (150+ legs, 15+ days) is "chosen"; only chosen cells are pooled.
- CI: 95% day-block bootstrap. p: 200 shuffles of outcomes within day x prop x side x line type x multiplier bucket. Pooled p is too small (apps share outcomes but are shuffled separately). p below 0.05 with negative ROI means better than random, not profitable.
- "Supported": forward ROI > 0, CI low > 0, p <= 0.05, A and B both positive. "Not supported": CI high below +5%. Otherwise "undetermined".

## 2. Rules per family
1. Teammate out, Over (points, assists, rebounds, PRA): vacated minutes of newly OUT teammates >= 20 (top 2 or 4 by usage among available), >= q75 (top 3), vacated usage >= q75 (top 3), known at board time >= 20, news after the board >= 20. Return, Under (core props): games back 1-3, first game back, 1-3 with 24+ minutes. Core = points, rebounds, assists, PRA, PR, PA, RA, threes.
2. Spread: starters (start share >= .8) Under when the team is favoured by 10+, and separately underdog by 10+; Over when spread <= 3 and total >= q66; bench (share <= .2, 12+ min) Over when spread >= 10.
3. Schedule: 30+ minute players Under on back-to-back, 3-in-4, 4-in-6, eastward travel, road at altitude; Over after 4-30 days rest.
4. Crews, top or bottom quintile: points-type Over (high-FT crew) / Under (low) for players with FTA >= q75; personal fouls, turnovers, FTA, FTM Over (high-foul crew) / Under (low). 2024-26 crews are box-score crews; 2026-27 are pre-game assignments.
5. Period props: all Over, all Under; Over when (period share x full-game mean10 - line) is top quartile, Under when bottom quartile.
6. Fantasy and combos (PRA, PR, PA, RA, stocks): Under/Over all, by line tercile, Under when (line - mean10)/sd is top quartile, Over when bottom.
7. Role: up flag / minutes gap (l3 - l10) >= q90 / new starter, Over; down flag / gap <= q10 / starter benched last game, Under.
8. First 15 team games: Unders (all; only when league scoring ratio < 1; line above last season's average x ratio), Over when line below it. Sleeper and Fliff take the cell chosen on PrizePicks + Underdog history (under_all).
9. Play app A's line when 2+ other apps are 0.5+ / 1.0+ worse for the same side (lowest line for Over, highest for Under).
10. 2-pick same-game pairs, different players, both p_mkt >= .50, historical correlation >= .10 (PrizePicks 2024-26, classes prop x position x usage role, also by high/low total); each player once a day, max 2 per game. PrizePicks Power, Betr Perfect.

## 3. Ranking by forward ROI (chosen cells pooled, legs counted once)
| rank | family | legs | legs/day | hit | ROI [95% CI] | p | A | B | verdict | legs needed for +5 / +10% |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 9 softest line across apps | 2441 | 42 | 52.9 | -3.7 [-8.5, 1.5] | .18 | -5.0 | -3.4 | not supported | 4964 / 1241 |
| 2 | 6 fantasy and combos | 14085 | 239 | 52.4 | -4.5 [-7.9, -1.1] | .51 | -2.0 | -5.4 | not supported | 13075 / 3268 |
| 3 | 1 teammate out / return | 4572 | 102 | 52.1 | -4.9 [-12.9, 3.7] | .005 | +14.0 | -6.1 | not supported | 24693 / 6173 |
| 4 | 8 early-season carry-over | 53263 | 1614 | 52.2 | -5.5 [-7.7, -3.4] | 1.0 | -4.5 | -7.3 | not supported | 20325 / 5081 |
| 5 | 4 referee crews | 3563 | 64 | 50.4 | -7.3 [-14.6, 0.2] | .33 | -1.7 | -9.0 | not supported | 15004 / 3751 |
| 6 | 5 period props | 2137 | 76 | 55.3 | -7.9 [-12.1, -3.7] | .71 | - | -7.9 | not supported | 2975 / 743 |
| 7 | 3 rest and schedule | 21008 | 396 | 49.8 | -9.0 [-12.5, -5.6] | 1.0 | -4.7 | -9.9 | not supported | 19760 / 4940 |
| 8 | 2 blowout / spread | 17803 | 379 | 48.8 | -10.8 [-14.8, -6.6] | 1.0 | -6.3 | -12.3 | not supported | 26251 / 6562 |
| 9 | 7 role change | 8279 | 143 | 47.2 | -13.5 [-19.2, -7.8] | 1.0 | -16.6 | -12.4 | not supported | 22099 / 5524 |
| 10 | 10 correlated pairs (slip ROI) | 278 PP / 210 Betr pairs | 4.7 / 4.2 | joint 24.1 / 21.9 | PP -32.5 [-45.7, -18.6]; Betr -34.3 [-51.5, -17.0] | .61 / .77 | -30.0 / -36.8 | -33.6 / -33.7 | not supported | - |

Single apps and single cells inside a family mostly have wide intervals: undetermined at that size.

## 4. Chosen cells per app
Columns: earlier window n ROI | forward legs, /day, hit, ROI [CI], p | A | B. PP = PrizePicks, UD = Underdog, SL = Sleeper.

### Family 1
| app cell | earlier | forward | A | B |
|---|---|---|---|---|
| PP over, late news | 1171 -8.3 | 283, 12.9, 50.9, -6.1 [-20.4, 6.9] .11 | 25.0 | -14.8 |
| UD over, late news | 1160 -8.4 | 73, 4.1, 52.1, -2.6 [-32.7, 26.2] .18 | 20.3 | -16.9 |
| Betr over, late news | 499 -4.0 | 317, 15.1, 49.2, -9.3 [-22.3, 3.9] .09 | 28.4 | -17.4 |
| SL over, new>=q75 top3 | 388 -9.8 | 370, 24.7, 48.9, -12.8 [-22.3, -1.9] .26 | -7.3s | -13.3s |
| Fliff over, usage>=q75 top3 | 794 -9.1 | 1267, 46.9, 52.1, -5.0 [-10.7, 0.8] .04 | -9.0s | -6.1s |
| PP return 1-3, 24+ min | 4345 -4.2 | 513, 12.2, 52.8, -2.5 [-19.6, 14.8] .33 | -6.5 | -1.9 |
| UD return 1-3, 24+ min | 3657 -2.2 | 62, 2.3, 51.6, -3.4 [-33.2, 27.7] .65 | -6.5 | -2.7 |
| Betr return 1-3, 24+ min | 2124 0.0 | 414, 10.4, 54.3, 0.2 [-20.5, 21.3] .20 | 15.6 | -2.0 |
| SL return 1-3 | 336 -1.7 | 644, 25.8, 53.9, -3.9 [-18.9, 9.5] .05 | -7.7s | -2.3s |
| Fliff return 1-3 | 338 1.2 | 629, 25.2, 52.5, -3.9 [-17.8, 9.2] .24 | -5.5s | -1.6s |

"Late news" means OUT listed after the board capture; the line may not still be there, so it is optimistic.

Does the line already reflect it? Yes. Top-3 usage Overs, line minus mean10: with a new OUT teammate / normal: PP +0.58 / -0.28, UD +0.73 / -0.25, SL +0.36 / -0.14, Betr +0.65 / -0.18, Fliff +0.40 / -0.14. Actual minus line with OUT: +0.07, -0.09, +0.11, -0.21, +0.04. Returning players' lines sit about 1 below mean10 and their Over rate is 45-48%.

### Family 2
| app cell | earlier | forward | A | B |
|---|---|---|---|---|
| PP favourite starters U | 11252 -5.6 | 1713, 43.9, 52.1, -3.9 [-10.8, 3.4] .23 | -0.4 | -5.9 |
| UD favourite starters U | 9541 -3.7 | 400, 11.8, 54.3, 1.5 [-13.0, 15.7] .13 | 4.7 | -4.4 |
| Betr favourite starters U | 5495 -2.9 | 1346, 40.8, 53.2, -2.0 [-8.8, 4.8] .05 | 5.7 | -4.7 |
| SL favourite starters U | 1513 -3.2 | 1062, 70.8, 48.9, -13.3 [-20.3, -6.2] .65 | -4.1s | -9.2s |
| Fliff favourite starters U | 1181 4.6 | 1011, 67.4, 48.9, -11.3 [-18.8, -3.4] .84 | 6.5s | -6.4s |
| PP underdog starters U | 8383 -3.8 | 1576, 40.4, 49.2, -9.3 [-18.2, -0.1] .97 | -4.3 | -12.0 |
| UD underdog starters U | 6800 -2.3 | 330, 10.0, 50.6, -5.3 [-15.6, 6.2] .44 | -4.6 | -6.5 |
| Betr underdog starters U | 3619 -1.1 | 1175, 36.7, 50.0, -7.8 [-18.0, 1.7] .79 | -1.9 | -10.0 |
| SL underdog starters U | 1338 -10.9 | 980, 65.3, 48.5, -14.2 [-25.2, -2.4] .84 | -9.9s | -13.6s |
| Fliff underdog starters U | 1077 -9.1 | 966, 64.4, 48.9, -11.3 [-22.5, 0.7] .76 | -7.8s | -11.1s |
| PP tight high-total O | 8733 -10.0 | 1980, 82.5, 46.4, -14.5 [-19.5, -10.1] .95 | -9.7 | -18.8 |
| UD tight high-total O | 7905 -8.0 | 573, 22.9, 46.8, -12.5 [-23.6, -4.4] .52 | -7.5 | -28.1 |
| Betr tight high-total O | 3325 -8.5 | 1222, 71.9, 44.3, -18.4 [-27.7, -10.0] 1.0 | -11.0 | -21.1 |
| SL tight high-total O | 2374 -15.0 | 1260, 126, 45.6, -19.0 [-26.2, -12.5] 1.0 | -14.7s | -18.1s |
| PP bench O, big spread | 4671 -6.9 | 695, 17.8, 46.0, -15.1 [-29.8, 0.1] .90 | -32.6 | -9.0 |
| UD bench O, big spread | 4084 -7.8 | 191, 5.3, 46.6, -12.8 [-29.4, 1.6] .42 | -21.8 | -8.0 |
| Betr bench O, big spread | 1398 -10.4 | 428, 13.4, 46.3, -14.7 [-29.3, 0.2] .58 | -33.1 | -9.0 |
| SL bench O, big spread | 404 -24.3 | 454, 30.3, 51.8, -7.6 [-25.5, 11.7] .25 | -27.5s | -11.5s |
| Fliff bench O, big spread | 375 -26.3 | 441, 29.4, 51.5, -6.4 [-24.7, 14.2] .18 | -31.0s | -11.1s |

Fliff had no chosen tight high-total cell. **Line: not supported** (every sub-rule negative pooled; high-total Overs are the worst).

### Family 3 (Unders except rest4)
| app cell | earlier | forward | A | B |
|---|---|---|---|---|
| PP 3in4 | 13411 -7.4 | 2263, 55, 53.9, -0.5 [-5.7, 5.1] .04 | -0.8 | -0.4 |
| UD 3in4 | 12467 -4.5 | 664, 18, 54.1, 1.1 [-8.0, 13.2] .32 | 1.9 | -0.6 |
| Betr 3in4 | 6059 -7.2 | 1891, 50, 55.5, 2.3 [-3.7, 8.3] .005 | 6.0 | 0.9 |
| SL 3in4 | 2136 -5.3 | 1279, 75, 54.1, -3.9 [-9.0, 1.4] .01 | -5.9s | -4.1s |
| Fliff 3in4 | 1960 -2.3 | 1246, 73, 53.5, -2.7 [-7.7, 2.3] .07 | -2.4s | -2.5s |
| PP 4in6 | 15294 -5.8 | 2440, 68, 52.8, -2.6 [-7.0, 2.8] .45 | -3.5 | -2.0 |
| UD 4in6 | 14239 -3.9 | 716, 22, 54.3, 1.6 [-5.8, 15.4] .30 | 1.4 | 2.2 |
| Betr 4in6 | 6868 -4.4 | 2140, 63, 53.4, -1.6 [-6.9, 4.2] .13 | -0.8 | -1.9 |
| SL 4in6 | 2354 -5.8 | 1314, 101, 51.1, -8.9 [-14.5, -1.6] .36 | -8.1s | -6.1s |
| Fliff 4in6 | 2340 -4.0 | 1308, 101, 50.7, -7.5 [-13.5, -0.1] .56 | -6.4s | -4.5s |
| PP b2b | 8389 -4.1 | 1437, 41, 51.8, -4.3 [-11.6, 3.3] .43 | -4.0 | -4.5 |
| UD b2b | 7906 -2.4 | 472, 16, 51.9, -2.9 [-11.9, 7.3] .38 | -3.1 | -2.4 |
| Betr b2b | 3668 -1.3 | 1183, 37, 53.8, -0.9 [-9.3, 6.7] .17 | 2.8 | -2.3 |
| SL b2b | 1281 -10.7 | 860, 61, 52.7, -6.2 [-15.1, 2.4] .23 | -10.3s | -8.0s |
| Fliff b2b | 1077 -6.5 | 866, 62, 52.4, -4.4 [-14.8, 5.7] .37 | -4.1s | -6.3s |
| PP east travel | 9074 -8.7 | 1765, 38, 49.6, -8.4 [-16.3, -0.2] .95 | -7.2 | -8.9 |
| UD east travel | 8385 -6.4 | 370, 11, 48.9, -8.5 [-23.1, 4.5] .87 | 4.6 | -40.6 |
| Betr east travel | 4086 -8.4 | 1488, 35, 49.3, -9.1 [-17.5, -0.7] .99 | -12.3 | -8.3 |
| SL east travel | 1321 -10.8 | 1349, 61, 51.1, -9.5 [-17.6, -1.7] .36 | -10.1s | -10.1s |
| Fliff east travel | 1148 -10.3 | 1380, 63, 51.4, -6.7 [-15.2, 1.2] .37 | -11.3s | -7.5s |
| PP altitude | 1861 -14.7 | 341, 14, 51.0, -5.9 [-21.2, 9.2] .53 | 1.3 | -11.0 |
| UD altitude | 1695 -13.0 | 100, 6, 50.0, -6.5 [-24.8, 15.0] .76 | -12.7 | 12.2 |
| Betr altitude | 848 -19.6 | 261, 13, 53.3, -1.8 [-20.4, 16.2] .54 | 16.5 | -8.3 |
| SL altitude | 346 -7.6 | 197, 22, 48.2, -13.8 [-35.2, 7.8] .78 | -4.5s | -13.7s |
| PP rest4 O | 6372 -12.0 | 950, 24, 42.6, -21.3 [-30.8, -13.2] 1.0 | -19.6 | -21.5 |
| UD rest4 O | 5232 -11.5 | 121, 5, 36.4, -32.0 [-47.9, -17.2] .99 | -22.0 | -34.4 |
| Betr rest4 O | 3004 -15.5 | 944, 24, 43.1, -20.5 [-32.7, -9.5] 1.0 | -16.2 | -20.9 |
| SL rest4 O | 327 -23.1 | 1077, 49, 44.8, -20.2 [-30.5, -11.7] 1.0 | -14.4s | -21.4s |
| Fliff rest4 O | 327 -21.4 | 1078, 49, 44.4, -19.1 [-28.5, -10.2] 1.0 | -13.2s | -20.2s |

Pooled forward: 3in4 -0.6 [-5.1, 4.2] (lift +5.1 over all same-prop Unders, p .005), 4in6 -3.8, b2b -3.7, east -8.4, altitude -6.5, rest4 -20.6. The 3-in-4 lift did not show on 2024-26. **Line: not supported.**

### Family 4
| app cell | earlier | forward | A | B |
|---|---|---|---|---|
| PP hi-FT crew O | 4549 -5.3 | 1159, 25, 51.6, -4.8 [-17.5, 6.8] .02 | 0.8 | -8.1 |
| UD lo-FT crew U | 3928 -3.8 | 243, 9, 51.0, -4.5 [-19.0, 12.8] .60 | -6.5 | -1.0 |
| Betr lo-FT crew U | 1832 -4.9 | 723, 20, 52.0, -4.2 [-17.3, 8.6] .53 | 2.8 | -6.2 |
| SL hi-FT crew O | 544 -2.5 | 368, 18, 45.4, -19.2 [-35.1, -4.4] .95 | -0.9s | -13.7s |
| Fliff hi-FT crew O | 456 -5.8 | 380, 18, 45.0, -18.2 [-34.6, -3.0] .98 | -8.9s | -12.4s |
| PP lo-foul crew U | 1035 1.3 | 561, 17, 51.5, -5.0 [-11.1, 2.4] .56 | -5.0 | -3.3 |
| Betr lo-foul crew U | 238 -3.2 | 129, 7, 55.8, 2.9 [-12.9, 19.8] .19 | -10.5 | 1.8 |
| UD lo-foul crew U | 236 14.9 | no forward legs | - | - |

2026-27 is the only season with pre-game assignments and is the forward column. **Line: not supported.**

### Family 5 (no choosing window except these three; Fliff pick'em has no period props)
| app cell | earlier (to Nov 20) | forward | A | B |
|---|---|---|---|---|
| UD under, line high vs share | 417 1.3 | 685, 25, 56.4, -9.5 [-15.2, -3.5] .92 | 4.9s | -6.9s |
| SL under, line high vs share | 631 -0.6 | 806, 29, 56.5, -10.8 [-15.1, -6.1] .77 | 1.7s | -8.7s |
| Betr under, line high vs share | 725 -2.1 | 646, 23, 52.8, -2.7 [-9.8, 4.0] .29 | -2.4s | -2.4s |

First-quarter share of the full game is 0.23-0.32, first half 0.47-0.52. Softness, all legs (period / full game same stats and days): UD Over -14.4 / -13.7, Under -4.9 / 0.0; SL Over -14.3 / -12.6, Under -8.3 / -9.8; Betr Over -14.6 / -13.6, Under -4.3 / -4.9. Period props are not priced softer. **Line: not supported.**

### Family 6
| app cell | earlier | forward | A | B |
|---|---|---|---|---|
| PP combos U, line far above mean | 20630 -5.5 | 4614, 78, 52.2, -3.8 [-7.8, 0.3] .59 | -2.4 | -4.7 |
| UD combos U, high line | 20505 -3.8 | 1306, 24, 53.6, 0.3 [-7.7, 8.4] .04 | 0.4 | 0.0 |
| Betr combos U, high line | 9237 -3.5 | 3328, 64, 52.3, -3.6 [-8.0, 0.8] .23 | -3.4 | -3.7 |
| SL combos U, far above mean | 2619 -4.5 | 1673, 60, 52.4, -9.6 [-14.7, -4.4] .84 | -4.8s | -7.7s |
| Fliff combos U, far above mean | 2115 -1.5 | 1723, 62, 52.8, -6.9 [-12.1, -1.6] .89 | -1.1s | -5.4s |
| PP fantasy U, middle line | 395 -3.3 | 355, 13, 55.2, 1.9 [-9.8, 13.7] .08 | 5.6s | -4.2s |
| UD fantasy U, far above mean | 232 -0.8 | 153, 6, 48.4, -9.5 [-25.2, 5.0] .79 | 2.7s | -9.4s |
| Betr fantasy U, all | 314 -7.3 | 549, 20, 53.2, -2.0 [-9.7, 6.2] 1.0 | -5.2s | -3.7s |
| SL fantasy U, far above mean | 428 -6.1 | 384, 14, 49.7, -11.6 [-18.0, -4.7] .67 | -3.0s | -11.3s |

The app already prices the combo's lower variance as well as anything else: Unders lose less than Overs but still lose. **Line: not supported.**

### Family 7
| app cell | earlier | forward | A | B |
|---|---|---|---|---|
| PP up flag O | 11181 -10.0 | 2432, 42, 47.4, -12.5 [-19.3, -5.5] .79 | -15.8 | -10.4 |
| UD up flag O | 9188 -9.3 | 580, 11, 42.1, -21.3 [-31.6, -10.3] 1.0 | -23.7 | -18.1 |
| Betr up flag O | 3877 -11.1 | 1913, 38, 44.9, -17.3 [-24.6, -9.6] .94 | -20.8 | -15.6 |
| SL new starter O | 595 -9.3 | 445, 19, 43.6, -21.6 [-37.7, -6.2] 1.0 | -10.6s | -16.8s |
| Fliff new starter O | 419 -5.9 | 443, 20, 44.7, -17.6 [-33.4, -2.3] .89 | -6.3s | -13.5s |
| PP benched U | 1624 -4.8 | 450, 11, 49.6, -8.6 [-26.5, 7.1] .74 | -3.7 | -11.9 |
| UD benched U | 1180 -2.2 | 93, 3, 60.2, 12.7 [-18.4, 33.3] .03 | 7.3 | 22.8 |
| Betr benched U | 616 -4.9 | 184, 5, 46.7, -13.9 [-34.9, 9.7] .86 | -1.7 | -16.2 |
| SL gap<=q10 U | 2151 -6.6 | 1044, 40, 51.7, -8.5 [-18.9, 0.5] .51 | -11.2s | -3.0s |
| Fliff down flag U | 1317 -4.4 | 695, 28, 51.4, -6.7 [-19.7, 5.5] .48 | -9.0s | -2.6s |

Lag (0 = line follows the 10-game mean, 1 = the last 3): median 0.27-0.36 on role-up, 0.18-0.28 on role-down, 0.10-0.13 on stable players. The line moves toward the new role, and playing that role loses, so the move is not too small. **Line: not supported.**

### Family 8
| app (under_all) | earlier | forward | A | B |
|---|---|---|---|---|
| PP | 21900 -7.5 (2025-26: -6.8) | 13435, 407, 52.5, -3.2 [-5.8, -0.7] | -2.1 | -5.2 |
| UD | 19223 -5.6 (2025-26: -5.9) | 4439, 135, 52.6, -1.6 [-5.5, 2.5] | -2.1 | 0.0 |
| Betr (under_all, transferred not applied: own history 23 legs) | 23 -3.8 | 7735, -3.5 | - | - |
| SL | 19558 -7.8 | 19660, 596, 52.0, -7.9 [-10.2, -5.7] | -6.9 | -9.8 |
| Fliff | 15627 -5.5 | 15729, 583, 52.0, -5.6 [-7.8, -3.6] | -4.2 | -7.4 |

Unders do not win just because the league scores less than last year (2026-27: -1.6 to -7.9). The rule did not work in 2025-26's opening weeks either (-6 to -7; the ratio was never below 1 then). On 2024-25 with ratio < 1: PP -9.7. **Line: not supported.**

### Family 9
| app cell | earlier | forward | A | B |
|---|---|---|---|---|
| PP under, 1.0 | 531 1.1 | 819, 14, 51.8, -4.5 [-12.4, 4.1] .58 | -6.3 | -4.2 |
| UD under, 1.0 | 367 6.0 | 228, 4, 51.3, -4.0 [-18.8, 9.9] .72 | 1.6 | -6.5 |
| Betr under, 1.0 | 625 -0.3 | 815, 16, 53.4, -1.6 [-9.1, 6.3] .21 | -3.1 | -0.4 |
| SL under, 1.0 | 279 -0.6 | 299, 11, 54.2, -6.3 [-19.6, 7.1] .20 | -0.2s | -4.8s |
| Fliff over, 0.5 | 331 -6.5 | 280, 10, 54.6, -4.6 [-16.3, 6.7] .07 | -3.4s | -6.6s |

Snapshot times differ between apps, so some "soft" lines may only be older. **Line: not supported** (softness is worth a few points against the baseline, not enough to cover the price).

### Family 10
31 of 2151 class pairs have |correlation| >= .10 on 2024-26 (14 same team, 17 opposing); the largest are about .15. Named pairs: point guard assists + teammate points +.08 (best class .16); opposing primary scorers in high totals +.04 (best class .10); both centres rebounds Under in low totals +.06 on only 54 cases.

| 2026-27 | pairs | /day | joint hit | product of singles | same legs re-paired | ROI [CI] | losing days, streak, max DD, drought |
|---|---|---|---|---|---|---|---|
| PP opposing (placeable) | 278 | 4.7 | 24.1 | 22.4 | 23.0 (p .27) | -32.5 at 2.8x [-45.7, -18.6]; -27.7 at 3x | 46/59, 12, 96u, 55 |
| Betr opposing (placeable) | 210 | 4.2 | 21.9 | 21.5 | 21.0 (p .34) | -34.3 at 3x [-51.5, -17.0] | 36/50, 8, 72u, 50 |
| PP same team (blocked) | 551 | 9.3 | 26.5 | 26.8 | 26.9 | break-even joint is 33-36% | - |
| Betr same team (blocked) | 380 | 7.5 | 25.3 | 24.2 | 25.0 | | - |

PrizePicks and Betr need two teams, so same-team pairs cannot be entered. PrizePicks same-game quotes mostly pay the full table (X2_PRICING_CERT); 2.8x is the conservative bound. The Betr module has no same-game cut; a real Betr reprice would only lower it. The selected legs themselves hit only 44-51%. **Line: not supported.**

## 5. Slips (chosen cells with positive forward leg ROI only; one leg per game; 1u)
| cell, app | structure | slips, /day | forward ROI | losing days | streak | max DD | drought | earlier 2024-25 / 2025-26 | A / B |
|---|---|---|---|---|---|---|---|---|---|
| favourite starters U, UD | 2 | 135, 7.9 | 6.3 | 10/17 | 2 | 25 | 10 | -21.8 / -12.1 | 7.4 / 4.3 |
| | flex3 | 49, 6.1 | -6.0 | 4/8 | 3 | 10 | 8 | -24.1 / -18.3 | -2.3 / -22.2 |
| | flex4 | 29, 7.2 | -8.0 | 3/4 | 2 | 11 | 2 | -22.1 / -13.2 | 2.4 / -72.8 |
| 3in4 U, UD | 2 | 306, 12.2 | 4.4 | 12/25 | 4 | 32 | 16 | -22.9 / -17.9 | 2.7 / 9.0 |
| | flex3 | 179, 9.4 | 5.0 | 10/19 | 5 | 14 | 10 | -20.0 / -21.1 | 5.0 / 5.1 |
| | flex4 | 106, 7.6 | 5.4 | 7/14 | 3 | 23 | 12 | -22.1 / -21.7 | -1.8 / 43.2 |
| 4in6 U, UD | 2 | 336, 12.9 | 4.9 | 12/26 | 2 | 21 | 6 | -22.3 / -16.2 | 3.4 / 8.6 |
| | flex3 | 203, 10.2 | -5.4 | 9/20 | 3 | 21 | 20 | -21.4 / -14.7 | -6.7 / -1.3 |
| | flex4 | 133, 9.5 | 8.8 | 8/14 | 3 | 15 | 3 | -17.4 / -17.3 | 10.3 / 2.9 |
| combos U high line, UD | 2 | 634, 15.5 | -0.3 | 22/41 | 4 | 40 | 39 | -21.7 / -16.9 | -0.7 / 0.5 |
| | flex3 | 398, 11.1 | -10.0 | 21/36 | 8 | 56 | 35 | -20.5 / -17.8 | -6.6 / -18.3 |
| | flex4 | 273, 9.1 | -6.8 | 21/30 | 8 | 41 | 29 | -23.9 / -15.7 | -4.8 / -12.2 |
| 3in4 U, Betr | 2 | 890, 34.2 | -7.5 | 14/26 | 3 | 88 | 23 | - / -21.6 | -7.0 / -7.7 |
| | 3 | 518, 23.5 | 9.1 | 9/22 | 3 | 47 | 15 | - / -28.5 | 31.2 / 0.5 |
| | dyn3 | 518, 23.5 | -6.9 | 12/22 | 3 | 51 | 15 | - / -25.8 | 5.2 / -11.6 |
| | dyn4 | 309, 19.3 | -6.0 | 10/16 | 3 | 36 | 13 | - / -18.8 | -0.5 / -8.4 |
| return U, Betr | 2 | 161, 6.7 | -5.6 | 15/24 | 5 | 28 | 21 | - / -14.7 | 23.5 / -9.0 |
| | 3 | 73, 6.1 | 47.9 | 8/12 | 4 | 16 | 4 | - / -7.6 | -100 / 63.6 |
| | dyn3 | 73, 6.1 | -1.4 | 7/12 | 2 | 13 | 9 | - / -11.8 | -42.9 / 3.0 |
| | dyn4 | 40, 5.0 | 15.0 | 5/8 | 4 | 15 | 5 | - / 5.2 | -100 / 27.8 |
| fantasy U mid line, PP | 2 | 178, 6.8 | -9.3 | 15/26 | 4 | 33 | 26 | - | 12.5 / -20.0 |
| | 3 | 107, 4.7 | 5.1 | 11/23 | 5 | 28 | 19 | - | 45.9 / -7.0 |
| | flex3 | 107, 4.7 | -5.1 | 14/23 | 6 | 19 | 22 | - | 9.5 / -15.7 |
| | flex4 | 71, 3.5 | 2.8 | 12/20 | 2 | 10 | 19 | - | 29.0 / -13.6 |
| lo-foul crew U, Betr | 2 / 3 / dyn3 / dyn4 | 46 / 23 / 23 / 3 | -19.6 / 17.4 / -10.9 / 100 | too few days | | | | | |

The positive slip rows are small samples over a few weeks, from cells whose leg ROI interval spans zero, and lost heavily on the earlier window where one exists (Underdog history also paid the older, lower tables). None is a finding. Betr return 3-pick +47.9% is 73 slips and -100% in window A.

## 6. Limits
- Cross-app pooled rows are not independent; per-app rows are the better read.
- 2026-27 playoffs none; 2024-26 playoffs excluded.
- Betr per-leg price is a convention. Underdog flat ROI uses today's table for all dates; slips use the table in force.
- Family 1 usage rank and "available" use the last pre-tip injury report, which can be later than the board capture.
