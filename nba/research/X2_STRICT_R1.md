# X2_STRICT R1: how much x2_legs prices looked ahead, and what changes without it

NBA only. Code: `nba/research_x2_strict.py`. Tables: `nba_research.x2_strict_*`. No existing table, pipeline or workflow changed.
"Stored" = `x2_legs.p_mkt`. "Strict" = only price rows stamped at or before the leg's own board snapshot, same de-vig and source rule (builder functions imported).
ROI, hit and intervals are in percent. Intervals are day-clustered 95%.

## 1. Conclusions

- 2024-25 and 2025-26: no lookahead against the recorded stamps. Strict = stored on every leg.
- 2026-27: 51.9% of priced legs (328,834 of 633,361) used a row stamped after the board, by 10 minutes at most. 36.0% (228,064) lose the price under strict.
- From 11-22, PrizePicks, Underdog, Sleeper and Fliff sportsbook lose **every** price: the only live Odds API pull runs after their boards.
- The later price buys almost no accuracy where it can be measured (to 11-21): log loss +0.0001 under strict. From 11-22 it cannot be measured.
- Baseline-ranked results stand. Results ranked on the per-leg price cannot be reproduced for December under strict.
- Model-score results barely move, but mostly because they borrow the same player/line price from apps captured later (Betr, Fliff). See section 6.

## 2. What each season's price is

| season | price | minutes before the day's first tip (median; p10..p90, PrizePicks) | stamp reliability |
|---|---|---|---|
| 2024-25 | one "window" historical snapshot per event, shared by books and app | 89 (-121..144); some days after first tip | vendor snapshot stamp only; `fetched_at` is the backfill date |
| 2025-26 | same | 109 (79..139) | same |
| 2026-27 to 11-21 | Odds API rows **backfilled** (stamped ~5.5 min before boards, fetched ~16 days later); ParlayAPI rows live, after boards | 158 (24..191), whole season | Odds API stamps are historical, not what live held |
| 2026-27 from 11-22 | Odds API live, one pull per day, after PP/UD/Sleeper/Fliff sb boards | | live stamps |

None of them is an opening or a closing price. For 2024-26, "strict = stored" holds because board and price carry the same stamp. It does not prove the two were observed together.

## 3. Lookahead per season and app

| season | app | priced legs | used a later row | late % | keep price under strict % |
|---|---|---|---|---|---|
| 2024-25 | PrizePicks / Underdog / Pick6 | 196,645 / 246,109 / 3,137 | 0 | 0 | 100 |
| 2025-26 | PrizePicks / Underdog / Betr / Pick6 | 490,550 / 213,535 / 294,526 / 192,357 | 0 | 0 | 100 |
| 2026-27 | PrizePicks | 170,883 | 111,834 | 65.4 | 50.5 |
| 2026-27 | Underdog | 101,837 | 71,703 | 70.4 | 51.4 |
| 2026-27 | Sleeper | 106,219 | 79,770 | 75.1 | 49.9 |
| 2026-27 | Fliff sportsbook | 84,912 | 65,476 | 77.1 | 52.1 |
| 2026-27 | Betr | 93,196 | 51 | 0.05 | 99.9 |
| 2026-27 | Fliff Pick'Em | 76,314 | 0 | 0 | 100 |

(Pre-11-06 2025-26 rows are split across season labels in `x2_strict_dates`; the counts above follow that table.)

| 2026-27 period | PP late / keep | UD | Sleeper | Fliff sb |
|---|---|---|---|---|
| to 11-21 | 36% / 93.5% | 50% / 87.0% | 55% / 90.4% | 57% / 97.8% |
| 11-22..12-23 | 100% / 0% | 100% / 0% | 100% / 0% | 100% / 0% |

| minutes after the board (latest row used) | p10 | p50 | p90 | max |
|---|---|---|---|---|
| PrizePicks / Underdog | 1.1 / 1.2 | 2.1 / 2.1 | 4.5 / 4.4 | 8.4 |
| Sleeper / Fliff sb | 3.1 / 3.1 | 4.6 / 4.7 | 8.1 / 8.2 | 9.3 / 9.6 |
| Betr (51 legs) | | 3.9 | | 4.7 |

Where a late leg keeps a price, the mean absolute change is 0.0035 to 0.0049 (p95 0.011 to 0.020, max 0.11).

The PrizePicks board stamp is the archive write time, so the true PrizePicks gap is larger (12-23: scrape 21:17:31, odds 21:25:56).

## 4. Certification

| check | result |
|---|---|
| Forced recompute on 10 dates with no later rows (2024-11-15, 2025-01-15, 02-20, 03-12, 04-10, 11-20, 12-10, 2026-01-15, 03-11, 04-15) | 0 differences in 37,968 legs |
| Rebuild of stored `p_mkt` through imported builder functions, all dates | 0 differences above tolerance (max 9e-7), 0 unmatched |
| Against production `x2_daily_final.p_mkt_strict`, 2026-12-23, six apps | 0 value or null mismatches; 14,348 legs lose price, as in the daily doc |

## 5. Stored versus strict

### 5a. Market probability accuracy (unique player/prop/line, graded)

| season | legs | log loss stored | strict |
|---|---|---|---|
| 2024-25 | 197,736 | .65925 | .65925 |
| 2025-26 | 493,945 | .62605 | .62605 |
| 2026-27 to 11-21, legs priced both ways | 62,398 | .67081 | .67092 (+0.00011; about -0.000001..+0.00022) |
| same, late legs only | 15,716 | | +0.00044 |
| 2026-27 from 11-22 | 56,952 | .67326 (all) | only 7,580 keep a price; .65709 on those, none of them late |

Per app to 11-21, strict minus stored is +0.00011 to +0.00017; each interval includes zero.
Legs that lose the price had log loss .52135 (to 11-21) and .67574 (from 11-22): losing them changes the population, so whole-table log losses are not comparable.
Calibration, 2026-27 (nine bins): expected calibration error 1.75 points stored on all legs; on common legs 2.23 stored, 2.29 strict.

### 5b. Blended final score, LESS regular lines, top 20 per day, 2026-27

| app | stored n / ROI [95%] | strict n / ROI [95%] | strict minus stored [95%] |
|---|---|---|---|
| PrizePicks | 1122 / 6.2 [0.8, 11.7] | 1118 / 7.4 [2.2, 12.7] | 0.1..2.4 |
| Underdog | 1072 / -0.6 [-5.6, 4.4] | 1074 / -0.4 [-5.4, 4.5] | -1.0..1.4 |
| Sleeper | 1184 / -0.2 [-6.8, 6.3] | 1185 / 0.9 [-5.4, 6.9] | -1.1..3.0 |
| Betr | 1000 / 1.8 [-2.9, 6.6] | 1000 / 1.9 [-2.8, 6.9] | -0.4..0.7 |
| Fliff Pick'Em | 1061 / 2.0 [-4.1, 8.1] | 1062 / -0.4 [-6.5, 5.5] | -6.0..1.0 |

2026-12 stored to strict: PP 5.8 to 6.1, UD 0.1 to 0.4, Sleeper 4.0 to 4.6, Betr 1.1 to 1.6, Fliff -2.1 to -2.4.
`hp` rows equal `score` rows where compared (PrizePicks, Underdog).
Leg-level `hp`, 10-01..12-31 (1,343,916 legs): mean absolute change 0.0009; 2.3% move more than 0.01; max 0.27; 130 legs lose `hp`.

### 5c. Market-only ranking (leg's own price), LESS regular, top 20

| app, 2026-27 | stored n / ROI [95%] | strict n / ROI [95%] | December under strict |
|---|---|---|---|
| PrizePicks | 1183 / 2.5 [-3.0, 8.2] | 619 / 2.2 [-5.8, 10.6] | no picks |
| Underdog | 909 / 4.7 [-1.8, 11.3] | 589 / 6.8 [-1.7, 14.8] | no picks |
| Sleeper | 1175 / -5.4 [-8.6, -2.3] | 616 / -5.6 [-10.2, -0.8] | no picks |
| Betr | 1038 / -2.1 [-7.1, 2.8] | 1030 / -2.6 [-7.5, 2.2] | 394 picks |
| Fliff Pick'Em | 1057 / -1.8 [-5.5, 1.8] | same | unchanged |

Forward-tracker rules R1..R3 (score = market price), 2026-27: R1 238 legs 10.1 [-3.5, 23.0] to 145 legs 16.1 [-0.6, 31.8]; R2 171 / 5.0 to 116 / 4.8; R3 213 / 9.8 to 138 / 9.8. December: 54 / 21 / 40 legs stored, **zero** strict. 2024-26 identical.

### 5d. PrizePicks LESS top 20 and price splits, 2026-27 (price pooled across apps)

| rule | stored ROI [95%] | strict ROI [95%] |
|---|---|---|
| baseline only, "orig" (2024-25 1.6, 2025-26 2.0, 2026-27 4.3) | 4.3 [-0.3, 8.9] | same, all seasons |
| priced picks within it | 297: -1.8 [-12.1, 9.4] | 283: -1.4 [-11.6, 9.5] |
| unpriced picks within it | 938: 6.4 [0.8, 12.1] | 952: 6.1 [0.5, 11.7] |
| market ranking | -1.4 [-6.2, 3.7] | -0.8 [-6.0, 4.7] |
| agree50 | 4.0 [-0.6, 8.4] | 4.3 [-0.3, 8.8] |
| agree50 + n10 | 8.2 [0.5, 15.5] | 8.2 [0.8, 15.5] |
| blend + n10 | 9.4 [1.2, 17.6] | 9.1 [1.1, 17.0] |

Other apps' priced/unpriced splits move by under 1 point, except Underdog priced picks on lines with break-even .73/.68: -10.0 (140) to -6.7 (103).

### 5e. Price-aware EV top 10 (apps3)

| rule | dev (10-20..11-21) stored to strict | final (from 11-22) stored to strict | final strict [95%] |
|---|---|---|---|
| U1 Underdog | 7.8 to 4.4 | 2.0 to 2.5 | [-8.3, 13.3] |
| S1 Sleeper | 6.6 to 2.9 | 2.4 to 5.0 | [-4.7, 14.7] |
| F1 Fliff Pick'Em | 17.6 to 15.0 | 7.3 to 8.3 | [-11.1, 27.6] |
| B1 Fliff sportsbook | 2.2 to 1.2 | 7.8 to 8.6 | [-5.1, 22.2] |
| F3 Fliff defence | 15.1 to 7.6 [-8.9, 24.2] | 11.6 to 9.3 | [-9.8, 28.4] |
| S5 Sleeper fantasy | 8.6 to 7.4 | 26.7 to 24.9 | [9.3, 40.6] |
| S2, U4 (baseline EV) | unchanged | unchanged | |

Model log loss (final window) moves by less than 0.0001 for `hp` on all four apps.

### 5f. Unpriced-market rules, Betr, gates, leg bands (2026-27)

| item | stored | strict |
|---|---|---|
| pooled unpriced LESS, dev / final | 12.6 / 11.9 | 13.2 / 10.9 (both intervals stay above 0) |
| pooled defence unpriced LESS, dev / final | 10.5 / 19.8 | 10.4 / 20.1 |
| Betr unpriced LESS, dev / final | 10.2 / -1.4 | 11.5 / 5.2 |
| PP new-market LESS and MORE rules | | unchanged |
| c1_priced, dev / final | -4.5 (400) / 1.1 (200) | -3.3 (320) / **no legs** |
| c4_priced, dev / final | -0.4 / 6.4 | -0.2 / 5.6 |
| Betr top 5: orig / market-only / C4 | 9.5 / 7.1 / 12.7 | 9.8 / 5.7 / 13.1 |
| gate "none", PP LESS top 20 | 5.0 [0.1, 9.7] | identical |
| gate "core", PP LESS top 20 | 4.2 [-0.5, 8.7] | 5.0 [0.3, 9.6] |
| gate "strict", PP LESS top 10 | 9.3 [0.1, 17.6] | 8.0 [-0.5, 16.7] |
| leg bands BT5 / BT7 / BT10 | 9.8 / 8.7 / 5.1 | 10.0 / 8.2 / 6.2 |
| leg band PP_ALL20_int | 6.2 [0.8, 11.7] | 7.4 [2.2, 12.7] |
| leg band UD15 | 1.6 | 1.4 |

Line-versus-baseline MAE does not use any price and `line` is the app's own line, so it is unaffected (by construction; not re-run).

## 6. The borrowing that "strict per leg" does not remove

Model features average the price over all apps at the same player/prop/line. From 11-22, legs that lost their own price still get one from another app captured later:

| app (11-22 on) | legs that lost price | get a later-captured price from another app |
|---|---|---|
| PrizePicks | 78,676 | 57,534 (73%) |
| Underdog | 33,598 | 31,021 (92%) |
| Sleeper | 47,577 | 44,647 (94%) |
| Fliff sportsbook | 39,680 | 39,128 (99%) |

(Counts here are playable non-promo legs.) So 5b, 5d, 5e and the model parts of 5f are "leg-strict", not "board-time-strict". Live scoring runs after all boards, so it can use these prices; a decision taken at the PrizePicks board time could not. A fully pooled-strict rerun was **not** done. 5c is strict, apart from the leg's own board stamp caveat.

## 7. What stands, shrinks, fails

| verdict | numbers |
|---|---|
| Stand (same stored and strict) | all 2024-26 results; baseline-only LESS top 20 (+1.6 / +2.0 / +4.3); n10; baseline-EV rules S2 and U4; PP new-market rules; line-vs-baseline MAE; market log loss to 11-21 |
| Stand, but rest on prices captured after the board through pooling | blended score rankings; agree50+n10; gates; leg bands; December price-aware EV (U1, S1, F1, B1) |
| Shrink | apps3 dev: U1 7.8 to 4.4, S1 6.6 to 2.9, F1 17.6 to 15.0, B1 2.2 to 1.2, F3 15.1 to 7.6; Fliff Pick'Em score top 20 2.0 to -0.4 |
| Cannot be reproduced at board time | any December ranking or filter on the leg's own PP/UD/Sleeper/Fliff sb price (market-only top 20, R1..R3, c1_priced); 10-20..11-21 Odds API prices, which were backfilled and not held live |

## 8. How late the live chain is, and the fix

Minutes between the app board and the nearest sportsbook stamp, 2026-27 (p10 / p50 / p90 after; max).

| app | to 11-21: before p50 | after | from 11-22: before | after |
|---|---|---|---|---|
| PrizePicks, Underdog | 5.5 | 0.7 / 1.5 / 2.7; 8 | only 4 of 30 days (0.1) | 0.5 / 0.9-1.0 / 3.7; 7 |
| Sleeper, Fliff sb | 3.5, 3.6 | 1.4 / 3.4 / 5.9; 9 | never | 1.4 / 3.4 / 6.6; 8 |
| Betr | 5.9 | none | 9.2 | none |
| Fliff Pick'Em | 5.3 | none | 8.9 | none |

Cause: `nba-p3-afternoon-light.yml` scrapes the PrizePicks and other boards, archives them, and only then runs the Odds API step. Fliff Pick'Em is captured after it.

Recommendation (not applied):
1. Run `capture_odds_props.py` **before** the first app board scrape. Every board then has a price at or before it, and history and live follow the same rule.
2. Cost: moving the existing pull costs no extra credits. A second pull would cost about 21 credits per game (21 markets, 1 region), about 150 a day at 7.07 games (212 event pulls in 30 days). If added, give it its own `snapshot_label`: the unique key has no timestamp, so the same label overwrites.
3. Until then, production `hp` (strict) and research on stored prices differ for PP, UD, Sleeper and Fliff sb. The alternative is to define the price as "latest at scoring time" (`hp_hist`), which the current order can deliver, but the app line may have moved by then. This is the owner's choice.
4. After any change, check for two weeks that the share of priced legs with a row after the board is 0.

## 9. Measured, assumed, not verified

Measured: timestamps in the source tables, all counts, log losses, ECE and study re-runs above.
Assumed: vendor `snapshot_ts` is the true price time; the board stamp is when the line was seen; 21 credits per game (from the capture script's markets and region, not from a billing statement).
Not verified:
- A fully pooled-strict variant (section 6).
- Slip-level simulations; only leg bands were re-run.
- Whether the refit model parameters would differ if trained on strict prices (parameters are the stored ones).
- Whether 2024-26 historical snapshots match what was on screen at that stamp.
- `PART=mkt` of the script is broken (`U.lt` hits a pandas method; should be `U["lt"]`). Section 5a was computed in SQL instead.
- Comparisons are many and overlapping; one interval excluding zero (PP score +0.1..2.4) is weak evidence.

## 10. Tables

| table | rows | size | content |
|---|---|---|---|
| `nba_research.x2_strict_price` | 328,834 | 56 MB | only late legs: stored and strict price, `lost` flag, minutes late, per-book values; every other leg: strict = stored |
| `nba_research.x2_strict_dates` | 1,627 | 224 kB | per date and app: legs, priced, late, lost, checks |
| `nba_research.x2_strict_out` | 1,956 | 2.3 MB | study re-runs, stored and strict |
