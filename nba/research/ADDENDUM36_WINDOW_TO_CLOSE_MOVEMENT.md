# ADDENDUM 36 - window->close consensus movement predicts outcomes (run 50451058701, research_clv.py)

Phase 3 remains OPEN. No composition. VALIDATION-ONLY signal (the close is unknown at P3).

Method: UD/PP regular legs with exact-line main-market consensus at both 'window' (P3-time) and 'close' (tip) snapshots, through 2026-06-13. mv = p_close - p_window, side-adjusted; buckets; hit rate vs breakeven; day-clustered t.

UD, all props (n ~ 91k legs, 218 days): hit rate by movement bucket
| bucket | n | hit | leg ROI |
|---|---|---|---|
| close down >2pts | 11,979 | 46.2% | -17.5% |
| down 0.5-2 | 19,273 | 48.8% | -12.9% |
| flat | 28,793 | 50.0% | -10.7% |
| up 0.5-2 | 19,275 | 51.2% | -8.6% |
| up >2 | 11,997 | 53.8% | -3.9% |
UD rebounds: down>2 44.0% (n 976), up>2 56.5% (n 979, ROI +0.9%): a 12.5-point spread from late market information alone. PP threes/turnovers show the same direction, smaller.

Reading: the market learns between our window snapshot and tip, and the direction of that late move is strongly predictive. The window-time app line is therefore partly stale. A live edge exists only if (a) slips/legs are chosen or swapped AFTER the move (later snapshot, e.g. re-check at lock) or (b) the move can be predicted at P3 (injury/lineup news not yet priced). Even the best bucket only reaches breakeven on UD (56% bar), so this is a filter/avoid signal: avoid legs whose late move is against (down>2) rather than a stand-alone edge.
Pipeline implication (NOT implemented, needs owner decision): a late re-check using the freshest consensus and dropping legs whose consensus moved against the side by >2 points. Options with numbers to be presented to the owner before any change.
Next: quantify per prop/side, and how much of the baseline (UD Under rebounds) loss/gain sits in the move buckets; test an avoid-down>2 filter on the baseline stack.
