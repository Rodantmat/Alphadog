# X2 LAYER2 R1: layers and signals on baseline-ranked bands (research only)

## PRE-REGISTRATION (committed BEFORE any final-test outcome was read by this study)
Search run 51635275203 (STAGE=search, K=20 shuffles). Test outcomes were blanked at load. 250,544 cells (178 single layers incl. 0 data-picked, 190 fixed pairs, 14 re-weights; apps x side x family x ranking key x N 3/5/10/20/40).
The final test runs once: STAGE=test, on 2026-10-20..12-22 (PrizePicks, Underdog, Betr) and 2026-12-01..12-22 (Sleeper, Fliff).
Note: these dates are not pristine for the project (earlier X2 work looked at them); they are untouched by this search.
Selection used development and validation only: cells above break-even in both, preferring FDR survivors, breadth and sample. Rank key: pb = baseline probability, hp = final HP, sc = HP / break-even - 1.

| # | app | side | family | key | N/day | layer | dev ROI | val ROI | FDR survivor |
|---|---|---|---|---|---|---|---|---|---|
| 0 | prizepicks | U | threes | sc | 20 | gap 0-.25 | +5.4% | +6.1% | no |
| 1 | prizepicks | U | threes | sc | 40 | pb>=.55 | +3.2% | +3.5% | no (pattern yes) |
| 2 | prizepicks | O | ALL | hp | 20 | gap>.25sd & total_side_fav | +0.5% | +1.7% | no (pattern yes) |
| 3 | prizepicks | B | ALL | hp | 5 | gap>0 | +7.8% | +8.4% | no |
| 4 | betr | O | points | pb | 20 | agree_base_mkt | +4.5% | +4.3% | no |
| 5 | betr | U | combo | hp | 5 | spread>=10 | +12.5% | +7.5% | no |
| 6 | betr | B | ALL | pb | 3 | spread>=10 | +13.1% | +13.6% | no |
| 7 | betr | U | threes | hp | 40 | pb>=.55 | +4.9% | +6.6% | no |
| 8 | betr | B | defense | pb | 5 | pb>=.55 | +8.4% | +4.6% | no (pattern yes) |
| 9 | underdog | B | threes | hp | 3 | disagree_base_mkt | +15.9% | +13.0% | yes |
| 10 | underdog | B | threes | pb | 3 | mkt<.50 | +8.5% | +5.6% | yes |
| 11 | underdog | B | combo | hp | 20 | mkt>=.58 | +3.8% | +8.3% | no |
| 12 | sleeper | O | ALL | sc | 5 | not_b2b & vol_low | +5.9% | +9.5% | no (pattern yes) |
| 13 | sleeper | U | ALL | pb | 3 | mean10_side<0 | +18.0% | +15.8% | no |
| 14 | fliff | U | threes | hp | 10 | hr5>=.8 | +9.6% | +0.9% | yes |

Sleeper/Fliff development = 10/20..11/09, validation = 11/10..11/30 (small samples).
