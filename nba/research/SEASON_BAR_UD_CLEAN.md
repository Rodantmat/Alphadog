# Underdog clean-price re-grade (INTERIM 1, 01:12, 2026-12-23)

**Corrected results for the wired sets are NOT available yet.** The engines are still running. The table below is the OLD (contaminated) pricing, for reference only.

## Old pricing (not corrected), from nba_research.x_final_series
ROI %, 1u per slip. A = opening to Nov 8, B = from Nov 9. 25/26 = Jan 1 to Apr 13. DD = units, over 26/27 and over 25/26.

| set | ROI A | ROI B | ROI 25/26 | slips A / B / 25-26 | losing days 26/27 | losing days 25/26 | DD 26/27 | DD 25/26 |
|---|---|---|---|---|---|---|---|---|
| Live primary | 15.0 | 16.6 | 16.3 | 58 / 119 / 340 | 31/59 | 54/95 | 15.9 | 18.7 |
| P4 4-set book | 4.1 | 38.7 | 21.9 | 53 / 104 / 337 | 28/59 | 47/95 | 12.4 | 17.0 |
| CAP6 | 12.7 | 12.9 | 21.5 | 114 / 238 / 570 | 34/59 | 48/95 | 16.2 | 30.7 |
| CAP10 | 12.8 | 8.5 | 21.1 | 190 / 389 / 950 | 35/59 | 45/95 | 16.6 | 27.6 |
| Trailing-gate 2P (from Mar 1 in 25/26) | 37.3 | 32.1 | 54.9 | 114 / 189 / 395 | 19/54 | 8/42 | 22.5 | 20.0 |
| GATE_GA | 26.3 | 50.9 | 23.3 | 32 / 79 / 384 | 21/46 | 45/95 | 4.0 | 20.5 |
| PRIM_VEBX_T53 | 27.8 | 33.8 | 25.3 | 59 / 124 / 323 | 24/59 | 49/95 | 18.5 | 20.7 |

None of these cleared the bar (A > 30 and B > 45) even before correction.

## Price correction (done): nba_research.x_ud_clean_legs
Legs stored at exactly the standard multiplier in 26/27 were repriced from a pre-tip snapshot (window, then morning, routine, close). Lower/higher legs with no snapshot were dropped.

| period | lower_payout repriced from window/morning/routine | lower_payout repriced from close only | lower_payout dropped |
|---|---|---|---|
| to Nov 8 | 1,311 | 30 | 371 of 22,052 |
| Nov 9 to Dec 16 | 3,001 | 7,192 | 597 of 46,922 |
| Dec 17 on | 0 | 0 | 0 |

Close-only prices (about 18:40 ET) come after the decision window, so those legs were not bettable at bet time. The next pass uses nba_research.x_bettime_legs, the same table as the compositions agent.

## Does the live builder read the bad rows?
- `nba/final_slips_build.py` now has `ud_bad_mult()`: lower_payout at 1.78 or more, and higher_payout at 1.79 or less, are excluded from bucket qualification and from board selection. So neither reads the defective rows in the current file.
- `hier_model` (the hier:p calibration) and `trail_index` (the trailing gate) still read those rows. Neither uses the multiplier (only outcome, estimate and line), so the price error does not distort them, but the lines are in their history.
- Current boards (Dec 17 to 22) have 0 defective lower_payout rows in board_roi and legs_graded_live.
