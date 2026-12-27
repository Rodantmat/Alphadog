# X2 MKT9 R1: markets, leg types, structural pricing

Run 2026-12-27 UTC. Data through 2026-12-23 (dunk grades through 12-12). 1,573,000 playable graded legs (PP, UD 2024-27; Betr 2025-27; Sleeper, Fliff 2026-27).
Code: `nba/research_x2_mkt9.py` (workflow run 52049245956). Tables: `nba_research.x2_mkt9_out` (all sections), `x2_mkt9_dunks`, `x2_mkt9_dd`, `x2_mkt9_ddp`.
The script's dd/dunk section failed (player id type mismatch with nba_stats); dunks and double/triple doubles were graded and priced in SQL into the two tables instead.

**Verdict: nothing adopted. No leg type, side, bucket or mix adds to the current sets.**

Break-even return per leg: PP/Betr 1.817, UD mult x 1.871, Sleeper mult. ROI below is per leg unless it says slips. Intervals are 95% day-clustered.

## Inventory: what had never been scored

| leg type | app | state | result |
|---|---|---|---|
| two-player combos (points, rebounds, assists, 3PM) | PP 2026-27 | never projected | scored here (3,158 of 3,162 projected). Only Over is offered (Under side_status 2) |
| dunks | PP | never graded | graded here (2,822 rows). Regular Under never open; regular Over open on 19 graded legs; goblin/demon have no quoted multiplier |
| double / triple double | UD, Sleeper, Betr, PP demon | not ranked | graded and priced with baseline v2 here |
| quarters_with_3+/5+ | PP demon | no quoted multiplier | NOT TESTABLE (price) |
| first basket / first to score | Betr, fliff_sb | no play-by-play | NOT TESTABLE |
| rivals, head-to-head, team or game props | all | not stored in any app board | NOT TESTABLE |
| Fliff 4th quarter | Fliff | one day only | NOT TESTABLE |
| *_promo markets | Sleeper | promo | excluded |

## Exhaustion ledger

| angle | data used | variants | best result, 95% interval per season | shuffle null | verdict |
|---|---|---|---|---|---|
| Structural bias, no model: app x side x prop/family x class x line, price, minutes, spread, total, home, b2b, rest, games, injury status, pairs | all playable legs | 182 groupings; 547 cells selected (91 on history, 456 on 2026-27 first half) | history-selected cells, test 2026-27: -3.9% (29 of 91 positive). First-half-selected, second half: -6.1% (91 of 456 positive). 3 of 110 test-positive cells have lower bound > 0, fewer than chance | 5 nulls: history-selected test ROI -15.1 to -5.1% (real -3.9%). First-half null max t is inflated on variable-price apps (price buckets are wide), so it is not used | NO GAIN |
| Same, with sportsbook de-vig EV and baseline v2 EV buckets | same | inside the 182 groupings | UD combo Unders, baseline EV >= .15 and book EV -.04..0: 2024-26 dev +4.7, val +4.3; 2026-27 +23.0 [0.5, 45.4], n=86, 17 days, no legs after 11-21 | as above | NO GAIN |
| Best 2026-27-only cell: PP adjusted-odds Under, min10>=33, line 0.5-1 sd above last-10 mean | 453 legs | 1 of 456 | first half +6.9 (n=255), second half +23.9 [6.1, 41.7] (n=198, 24 days). See risk row | 3 of 547 cells clear zero; about 14 expected by chance at this count | NO GAIN (watch only) |
| Union pools of the best 10/40/150 selected cells, per app | test periods | 24 pools | PP -2.2 [-6.3, 1.8]; UD -1.7 [-11.2, 7.7]; Betr -3.7 [-6.8, -0.6]; Fliff -4.9 [-9.4, -0.3]; Sleeper -10.7 [-12.6, -8.9] | not needed (none > 0) | NO GAIN |
| Blind side by family (low-count Unders, period props, combos, fantasy, shot volume) | all | 48 app x side x family rows | every row negative in every season. Unders -4 to -12, Overs -9 to -29 | n/a | NO GAIN |
| App's own main line prices its other lines (Sleeper, UD) | two-sided mains, NB/normal fit | 55 cells | UD Over EV>0: 2026-27 first half -11.1 [-20.6, -1.5], second +9.3 [-17.7, 36.4]; model hit .23-.27 vs real .19-.21. Sleeper Over -38 to -52. UD Under top3 2024-26 dev +48 [-17, 113] n=35, then -6 and -26 | n/a | NO GAIN |
| Two-sided overround below 1 | 59,639 Sleeper, 266,373 UD lines | 1 | Sleeper none (min 1.12); UD 64 lines (min 0.92), 0.02% | n/a | NO GAIN (too rare) |
| Two-player combos, projection = sum of the two baseline means | PP 2026-27 | 47 cells | blind Over -8.6 [-12.4, -4.7]; p>=.60 +3.2 [-25.4, 31.8] (n=44); top1/day -28.5 [-51, -6] | n/a (no positive cell above noise) | NO GAIN |
| Dunks, baseline price | PP 2026-27 | 16 cells x halves | regular Over blind -9.8 +/- 7.6; p>=.6 +9.0 +/- 28. Under p>=.6 +9.7 +/- 15 (H1 +0.6, H2 +21.1) but Under is not offered | n/a | NOT TESTABLE as playable (open legs: 19) |
| Double / triple double, baseline price | UD, Sleeper, Betr 2026-27 | 78 rows | blind: Sleeper Over -33.9, Under -9.7; UD Over -45.4; UD TD -71; Betr Over -30.5. Sleeper DD Over top3 by EV +16.2 +/- 36 (H1 +22.7, H2 +8.5) | n/a | NO GAIN |
| Sleeper DD top3 as 2-pick Max slips | above | 1 | -41 +/- 80; 27 slips, 2 wins, lose run 15, max DD $75 | n/a | NO GAIN |
| Questionable/probable players (void changes the slip) | all apps, baseline status | 92 cells + 39 slip rows | no app x side x status x season interval above 0 (Fliff probable Under +6.8 [-5, 19]). PP Q Under 2-pick Power: 2024-25 -24.8, 2025-26 -17.1, 2026-27 -5.3. 4-6 leg Fliff/Betr rows with positive means have intervals reaching -100 | n/a | NO GAIN (void/tie selection rules belong to CLOSE9) |
| Mixed structures: all safe Under, one high-multiplier + safe, one Over + Unders, all Under, all high (UD, Sleeper, Fliff; 2-4 legs) | 2026-27, f2.1 EV and baseline EV ranks | 110 | no interval above 0. all-Under >= mixed in the UD and Fliff rows. See risk rows | none run (rankers are existing ones) | NO GAIN |
| One leg per game vs same-game pairs; uncorrelated Flex vs correlated Power | X2_CORR7_R1, X2_UNTESTED_R1 fam. 10 | not rerun | correlation between players about 0; stacking adds nothing | cited | NO GAIN |
| Period props from period share; fantasy from components; combos pra etc. | X2_PERIOD_R1, X2_UNTESTED_R1 fam. 5-6, X2_NEWMKT_R1 | not rerun | no survivors | cited | NO GAIN |
| Betr all-Less table; Fliff legs below 1.5; Sleeper multipliers | X2_BETRTAB8_R1, X2_FLIFFFAV7_R1, X2_FLIFFD7_R1, X2_MULT7_R1 | not rerun | see docs | cited | closed there |

## Risk rows for positive point estimates (none adopted; all 2026-27)

| pool | slips/day | ROI [95%] | to Nov 8 / from Nov 9 | max DD | losing-day run | drought | days |
|---|---|---|---|---|---|---|---|
| UD all-Under Flex-4, f2.1 EV | 2.8 | +32.3 [-6.5, 75.2] | +54.0 / +25.9 | $36 | 7.5 | 2 | 49 |
| UD all-Under 2-pick, f2.1 EV | 4.8 | +15.3 [-6.1, 37.4] | +23.5 / +14.2 | $35 | 4 | 2 | 60 |
| Fliff all-Under Max-2, baseline EV | 4.9 | +16.3 [-3.6, 36.4] | +7.4 / +17.6 | $127 | 4 | 2 | 55 |
| Sleeper 1 high + 1 safe Max-2, f2.1 EV | 3.5 | +11.1 [-14.7, 38.2] | +27.4 / +5.6 | $92 | 6 | 4.5 | 53 |
| PP adjusted Under cell, 2-pick Power | 2.0 | +22.2 | to 11-21 -6.0 / after +50 | $38 | 4 | n/a | 41 |

The first four are the existing UV / Fliff Under families under another ranking, not additions. None clears the +45% target from Nov 9. The PP cell assumes adjusted odds pay as standard.

## Limits

- UD history slips use the settle module's table only (no separate as-paid run); the only history slips here are negative.
- No correlation with current sets was computed, because no candidate was adopted.
- Mix test did not cover PP or Betr (no priced multiplier leg to anchor with).
- Spot checks by hand: one dunk, one double-double, one combo grade matched the box score.
