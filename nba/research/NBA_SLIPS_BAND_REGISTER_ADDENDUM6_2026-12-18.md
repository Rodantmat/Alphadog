# Addendum 6 (2026-12-18 ~11:30 Bogota) - Phase 2 PP layering grid (run 50333754071) + UD depth sweep (run 50336014449)

## PP regular, flat 1.79 single-leg, season weights 1.0/.25/.25/.1; placebo (matched random Under assists) weighted about -9%
372 positive-weighted rows; 83 positive in >=3 blocks with n>=150. Clusters: Under assists 43, Under blocks 15, Under rebounds 13, Under points 11, Under turnovers 1.
Top Under assists bands (top1 per day):
- tr40 -> top40/160 -> hit_rate_est: weighted +12.0%, n391 (cur_post +21/31, cur_pre +5/17, last +5/210, older +20/133) - positive in ALL 4 blocks
- streak -> top10 -> hit_rate_est: +11.3%, n460 (+21/31, -6/17, +8/210, +9/202)
- streak -> top10 -> score_roi: +9.3%, n460 (+21, +16, +1, +11)
- trAll|tr10 -> top40/160 -> hit_rate_est: +8.1%, n453 (+9, +5, +5, +14)
Neighbours are consistently positive across trailings and depths = a band, not a single lucky cell. This is the strongest register entry so far. Caveats: single-leg flat price; PP has no single-leg entry (Power 2 = 3.0x needs 57.7%/leg; Flex payouts differ), so next is structure replay with real payouts and a distinct-team second leg.

## UD depth sweep (Under points|rebounds, 5 trailings x depths x 2 ranks x top1-3)
Rebounds: 126 rows n>=150, median weighted -1.6%, max +10.0% -> the earlier +10% cell is not a smooth band (noise-like). Points rows were cut by the log cap; re-pull with a narrower grep. Downgrade UD Under rebounds to watch; Under points pending.

## Next
PP Under assists structure replay (2-4 picks Power/Flex, real payouts, season weights, placebo, drawdown/losing run); Under blocks/rebounds/points PP bands; Betr derived with betr_quote; Sleeper/Fliff derived.
