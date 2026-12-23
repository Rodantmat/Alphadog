# Underdog clean-price re-grade (INTERIM 2, 01:32, 2026-12-23)

**No wired set clears the bar on corrected prices.** Bar: A (opening to Nov 8) > 30% and B (from Nov 9) > 45%.

Method: the original engines (`research_final_yardstick.py`), unchanged, read the repriced copy of the legs. Stored score. Slips and picks are re-chosen on corrected prices. 1u per slip. 25/26 = Jan 1 to Apr 13 (no defect there, so old = corrected).

## Corrected vs old (stored score)
Trailing-gate 2P and PRIM_VEBX_T53 are still running.

| set | ROI A old > new | ROI B old > new | ROI 25/26 | slips A / B / 25-26 (new) | losing days 26/27 old > new | losing days 25/26 | max DD 26/27 old > new | DD 25/26 |
|---|---|---|---|---|---|---|---|---|
| Live primary | 15.0 > 15.0 | 16.6 > **-12.2** | 16.3 | 58 / 123 / 340 | 31/59 > 35/59 | 54/95 | 15.9 > 25.0 | 18.7 |
| P4 4-set book | 4.1 > 4.1 | 38.7 > **4.9** | 21.9 | 53 / 100 / 337 | 28/59 > 33/59 | 47/95 | 12.4 > 12.4 | 17.0 |
| CAP6 | 12.7 > 12.7 | 12.9 > **-4.3** | 21.5 | 114 / 236 / 570 | 34/59 > 37/59 | 48/95 | 16.2 > 19.1 | 30.7 |
| CAP10 | 12.8 > 12.8 | 8.5 > **-5.5** | 21.1 | 190 / 388 / 950 | 35/59 > 36/59 | 45/95 | 16.6 > 22.7 | 27.6 |
| GATE_GA | 26.3 > 26.3 | 50.9 > **6.8** | 23.3 | 32 / 85 / 384 | 21/46 > 24/45 | 45/95 | 4.0 > 9.3 | 20.5 |
| Trailing-gate 2P (old only) | 37.3 | 32.1 | 54.9 | 114 / 189 / 395 | 19/54 | 8/42 | 22.5 | 20.0 |
| PRIM_VEBX_T53 (old only) | 27.8 | 33.8 | 25.3 | 59 / 124 / 323 | 24/59 | 49/95 | 18.5 | 20.7 |

## Price correction: nba_research.x_ud_clean_legs
Legs stored at exactly the standard multiplier in 26/27 were repriced from a pre-tip snapshot (window, then morning, routine, close). Lower/higher legs with no snapshot were dropped.

| period | lower_payout repriced from window/morning/routine | lower_payout repriced from close only | lower_payout dropped |
|---|---|---|---|
| to Nov 8 | 1,311 | 30 | 371 of 22,052 |
| Nov 9 to Dec 16 | 3,001 | 7,192 | 597 of 46,922 |
| Dec 17 on | 0 | 0 | 0 |

Close-only prices (about 18:40 ET) come after the decision window, so those legs were not bettable at bet time. The table above still includes them at their real price. A later pass removes them and a pass on nba_research.x_bettime_legs follows.

## Still to come
Trailing-gate 2P and PRIM_VEBX_T53 corrected, pre-tip-input rows, decision-window-price-only rows, Part 3 passers.

## Does the live builder read the bad rows?
- `nba/final_slips_build.py` now has `ud_bad_mult()`: lower_payout at 1.78 or more, and higher_payout at 1.79 or less, are excluded from bucket qualification and from board selection. So neither reads the defective rows in the current file.
- `hier_model` (hier:p calibration) and `trail_index` (trailing gate) still read those rows. Neither uses the multiplier, so the price error does not distort them, but the lines are in their history.
- Current boards (Dec 17 to 22) have 0 defective lower_payout rows in board_roi and legs_graded_live.
