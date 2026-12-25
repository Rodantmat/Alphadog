# X2 PLAY R1: were the counted legs actually selectable?

Script: nba/research_x2_play.py. Objects: nba_research.x2_play_legs (exceptions), x2_play_codes, view x2_play_v, x2_play_out (all result rows).
Audited through 2026-12-23. Later dates read as UNKNOWN (not_audited) in the view.

## Bottom line
- Underdog: top-10 LESS stays positive without prediction-market legs (2026-27 refill +5.6%, 95% -2.6 to +13.8, 8.0 legs/day).
- Betr: top-10 LESS is essentially unchanged on open legs (+2.3%, -5.3 to +10.0); top-5 +6.6% (-4.9 to +17.7). New markets +7.4%, old -10.4%.
- PrizePicks: closed LESS legs are not the problem (1 of 600 selected). But 434 of the 462 selected legs with a known state carry adjusted_odds=true (payout not quoted), and 137 lack allowed_wager_types. Only 28 of 600 are clean: field present, open, not adjusted.
- 2024-26: nothing is provable. The Odds API backfill has no side status.

## Evidence per app
| App | 2026-27 evidence | 2024-26 evidence |
|---|---|---|
| PrizePicks | board file: allowed_wager_types, odds_type, adjusted_odds, flash sale, promo, live/status | backfill: name, line, price; goblin/demon only as alternate markets; no status |
| Underdog | board file: option status, payout modifier, prediction_market, provider_type, live | same backfill, no status |
| Betr | board file: allowedOptions MORE/LESS, marketStatus, tier type | backfill, no status (2025-26) |
| Sleeper | board file: per-side status and multiplier, line/game status, alt, promo | none |
| Fliff | archived table, source keeps only status 0 main lines (raw file not re-checked) | none |

Capture matching: Underdog and Sleeper exact. PrizePicks latest board before archive time (max 252 s). Betr latest board before archive time (median 9 min, max 42 min), so Betr is strong but not the identical capture by proof.

## Playability counts (leg-sides): PLAYABLE / NOT OFFERED / SPECIAL / UNKNOWN
| App | Season | Over | Under |
|---|---|---|---|
| PP | 2024-25 | 0/0/187,887/88,464 | 0/0/0/88,422 |
| PP | 2025-26 | 0/0/587,228/108,418 | 0/0/0/108,370 |
| PP | 2026-27 | 12,912/0/364,691/13,125 | 1,620/123/86,842/13,136 |
| UD | 2024-25 | 0/0/65,364/65,356 | 0/0/65,340/65,343 |
| UD | 2025-26 | 0/0/62,062/51,341 | 0/0/61,597/50,884 |
| UD | 2026-27 | 23,843/91,367/65,677/0 | 17,161/71,516/50,260/0 |
| Betr | 2025-26 | 0/0/310,207/68,943 | 0/0/0/60,704 |
| Betr | 2026-27 | 49,922/83/161,368/10,292 | 34,913/274/0/688 |
| Sleeper | 2026-27 | 62,461/0/100,045/0 | 59,883/0/52/0 |
| Fliff | 2026-27 | 43,210/0/0/0 | 43,210/0/0/0 |

UD 2026-27 NOT OFFERED is almost all hidden rungs that x2_legs already marks playable=false (162,585).
SPECIAL includes PP adjusted_odds standards (93,924 leg-sides).

2026-27 LESS legs by old/new market (PLAYABLE / NOT / SPECIAL / UNKNOWN). Full prop-group split is in x2_play_out section counts_prop.
| App | New markets | Old markets |
|---|---|---|
| PP | 551/36/12,359/9,244 | 1,069/35/74,481/1,118 |
| UD | 7,434/0/75/0 | 9,727/71,516/50,185/0 |
| Betr | 15,924/27/0/267 | 18,989/247/0/421 |
(PP also has 52/2/2,774 NOT/SPECIAL/UNKNOWN outside the regular pool.)

Share of regular lines that are More-only as stored (2026-27): PP new 23.8%, old 10.5%; Betr new 33.4%, old 27.8%; UD new 2.8%, old 14.8%; Sleeper 4.2%. In the 2024-26 backfill PP shows 0.0%, which shows the backfill carries no side restriction.

## Selections, flat ROI % (95% day-clustered) [legs/day]
"Strict" = PLAYABLE only. a = drop without refill, b = refill.

### PrizePicks 2026-27
| Rule | As stored | a strict | b strict | b playable+unknown |
|---|---|---|---|---|
| R48 top10 | 8.6 (0.8, 16.5) [9.7] hit 59.8 | 16.3 (-19, 53) [0.5] | -4.1 (-11.5, 3.4) [8.4] | 4.4 (-2.4, 10.9) [9.7] |
| R13 top20 | 5.0 (0.1, 9.7) [19.4] | -11.1 (-35, 15) [0.9] | -6.4 (-12.2, -0.6) [13.7] | 2.0 (-2.7, 6.8) |
| R32 half top10 | 2.9 (-3.9, 9.6) [9.7] | 9.0 (-64, 82) [0.1] | -2.6 (-14.4, 9.6) [3.4] | 4.3 (-1.7, 10.5) |
| R30 drop-whole | 5.3 (-0.2, 10.8) [11.9] | -9.1 (-74, 41) [0.1] | -3.0 (-16.4, 10.7) [2.5] | 5.0 (-3.5, 14.4) |

PLAYABLE+UNKNOWN still excludes adjusted_odds legs.
Selectable including adjusted_odds, dropping unknown (derived from the result rows, no interval): R48 about +8.9, R13 +5.3, R32 +2.1, R30 +5.4.
Worst case (every unknown winner was not selectable), as stored: R48 -1.7, R13 -5.7, R32 -0.8, R30 +1.7.

R48 by month (as stored / b strict / b playable+unknown): Oct 11.7 / -1.6 / 3.1; Nov 8.3 / -8.3 / 3.3; Dec 7.2 / 0.7 / 6.6.
R48 new vs old: as stored 11.1 / 5.3; b strict -14.8 / -0.5; b playable+unknown 4.6 / 3.2.

### Underdog 2026-27 (R49)
| Arm | ROI | legs/day |
|---|---|---|
| As stored | 6.0 (-1.9, 14.1), hit 56.8 | 8.1 |
| a strict (no prediction) | 7.7 (-1.9, 17.1) | 6.2 |
| b strict | 5.6 (-2.6, 13.8) | 8.0 |
| b strict, prediction allowed | 5.8 (-2.0, 13.9) | 8.1 |
No UNKNOWN legs, so best and worst case are equal.
Month (as stored / b strict): Oct 5.5 / 5.0; Nov 8.6 / 8.7; Dec 2.5 / 1.5. New vs old (b strict): 6.1 / 5.2.
Prediction legs alone 0.2 (-14.3, 14.8); the others 7.9 (-1.7, 17.3).

### Betr 2026-27
| Rule | As stored | a strict | b strict |
|---|---|---|---|
| R50 U top10 | 1.9 (-5.8, 9.6) | 1.4 (-6.5, 9.1) | 2.3 (-5.3, 10.0) |
| U top5 | 7.4 (-3.9, 18.3) | 6.8 (-4.6, 17.6) | 6.6 (-4.9, 17.7) |
| R51 O top5 | 7.2 (-3.3, 17.6) | 8.6 (-1.6, 18.3) | 8.1 (-2.4, 18.1) |
Unknown legs: 7, 2, 8. Worst case 1.0, 6.8, 6.3.
R50 by month (as stored / b strict): Oct -16.7 / -12.9; Nov 3.0 / 3.0; Dec 5.2 / 5.2.
R50 new vs old (b strict): 7.4 (-0.9, 15.4) / -10.4 (-24.9, 4.8).

### Fliff and Sleeper price-aware (stored x2_fs_picks), as stored = strict
| Pick | latest | strict variant |
|---|---|---|
| Fliff top10 | 13.1 (2.2, 24.5) | 13.0 (1.3, 25.2) |
| Fliff top5 | 22.9 (8.9, 36.9) | 25.1 (10.8, 39.8) |
| Sleeper top10 | 4.7 (-3.8, 13.0) | 3.7 (-4.6, 11.7); 3.5 as stored |
| Sleeper top5 | 2.7 (-7.1, 12.4) | 9.8 (-1.0, 20.1) |
| Sleeper fantasy U mid | 12.1 (2.3, 22.3) | 10.4 (1.3, 20.1) |

### 2024-26 (all UNKNOWN; playable-only is empty; worst case is total loss)
"Break share" = share of legs that, if they were closed and all winners, takes ROI to zero.
| Rule | 2024-25 ROI / break share | 2025-26 ROI / break share |
|---|---|---|
| R48 PP | 0.8 (-3.2, 4.8) / 1% | 3.0 (-1.2, 7.1) / 4% |
| R13 PP | 0.5 / 0.5% | 2.0 / 2% |
| R32 PP | -3.2 / none | 1.2 / 1.5% |
| R30 PP | -1.8 / none | 2.1 / 3% |
| R49 UD | 2.0 (-1.7, 5.9) / 2% | 4.9 (0.8, 9.0) / 6% |
| R50 Betr | none | 3.4 (-0.8, 7.5) / 4% |
| Betr U top5 | none | 4.9 (-1.2, 10.8) / 6% |
| Betr O top5 | none | 3.9 (-2.3, 9.9) / 5% |

## Specific checks
(i) PP top-10 LESS, new markets, 2026-27 (353 legs): positive evidence LESS was open 221 (62.6%), of which only 14 (4.0%) are unadjusted and 207 adjusted_odds; unknown 131 (37.1%); closed 1 (0.3%).
(ii) No selected leg was a goblin, demon or Underdog alternate. One-sided (closed) selected legs: 1 in R48, 1 in R49, 1 in R50. Stored defect: 123 PP LESS legs on 2026-10-20 are More-only in the raw board.
(iii) Betr R50 new-market legs (386): open 381 (98.7%), not found 4, closed 1. Top5 new: 194 of 196 open.
(iv) UD selected (600): prediction_market 138 (23.0%). Stored multiplier below 1.0x: 0. Raw lower modifier was 1.0x for 459, above 1.0x for 1; it was not tabulated for prediction legs.
The flag matches the payload: 78,775 main-line records with prediction_market carry odds.prediction and provider_type prediction_market; 34,068 others carry odds.fantasy and provider_type probability. Against ud_line_flags: 85,772 agree as prediction, 38 raw-only, 41 flag-only. About 70% of UD main lines are prediction ones. The payload does not show the in-app label.
(v) Legs started at capture: 0. Within 10 minutes of tip: 898. No tip time: 146.

## Daily job (not edited)
x2_legs_daily.py reuses the builder, which keeps only `playable` (false only for UD hidden rungs). x2_daily_final loads `playable AND line_type<>'promo'` and writes no evidence columns; the forward tracker reads those rows. It can therefore pick a prediction, adjusted or unverified-side leg.
The archiver drops closed sides only when the app states them: PP without allowed_wager_types and Betr with neither flag default to both sides open.
Add to the board archive, x2_legs and x2_daily_final:
- side_status smallint: 1 open (stated by the app), 2 unknown (field absent), 3 closed
- special smallint: 0 none, 1 goblin, 2 demon, 3 adjusted_odds, 4 flash/promo, 5 boost/discount/Betr tier
- prediction_market boolean
- evidence_ts timestamptz: fetched_at of the board that supplied the above

## Filter for the forward tracker and final scoring
- All apps: side_status=1, pre-game, main non-alternate line.
- PP: standard, not flash/promo; report adjusted_odds apart until one real quote settles its payout.
- UD: multiplier 1.0 and not prediction_market, unless the owner confirms Prediction picks are placeable in the slip (report apart).
- Betr: type REGULAR, marketStatus OPENED, side listed in allowedOptions.
- Sleeper: side, line and game status open; not alt or promo.
- Fliff: status 0 main line.
- Label every 2024-26 figure "side availability unverified".

## Measured vs assumed, not verified
Measured: counts, arms and checks above from raw board files (git history read inside the research workflow) and stored results.
Assumed: break-even 6^(-1/3) PP/Betr and 6.5^(-1/3)/mult UD; adjusted_odds does not change selectability; UNKNOWN legs would pay the standard rate.
Not verified: the payout of adjusted_odds lines; any 2024-26 availability or goblin/demon labelling beyond the alternate market; in-app Prediction labelling; Fliff raw files; slip-level combination limits; why many PP projections lack allowed_wager_types.
Not read: X2_LEGS_REPAIR, X2_PRICING_CERT, X2_PPMULT_R1, X2_ALT_R1, X2_UNPR_R1, X2_DEPTH_R1.

## Storage and reruns
x2_play_legs 32.7 MB (218,148 exceptions of 3,474,604 leg-sides, one index), x2_play_codes 16 kB (20 rows), x2_play_out 0.43 MB.
Read through nba_research.x2_play_v; the exceptions table alone is not the full classification.
The view depends on x2_legs: the builder's DELETE and COPY are unaffected, DROP or column type changes would be blocked.
Default rows show a coarse reason (open, alt_line_type, hist_*); full reasons are in x2_play_out section counts_reason.
Rerun: nba-research-run.yml script=research_x2_play.py env=MODE=all.
