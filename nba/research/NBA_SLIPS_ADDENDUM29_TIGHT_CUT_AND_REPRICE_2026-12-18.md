# Addendum 29 - tight-cut signal test and derived re-prices of the baseline (Phase 3 stays OPEN)
Bogota 2026-12-18 ~22:20. Runs: tight UD 50434805568; basel re-prices sleeper_real 50434808253, fliff_real 50434810734, betr 50434813946.

## Tight-cut test (signals bind in the current season: first-rank top 3,4,5,6,8,10 -> hit_rate_est final, P2/P3)
72 stacks (sg_rest_d_lo, sg_opp_b2b, sg_rest_gap, sg_tz_east_lo, sg_vac_ast_lo, sg_vac_min_lo). Baseline P3 (no signal): Pw +27.8, post +35.4, pre +73.3, last +8.3, older +55.3.
- P3: 0 of 36 beat baseline weighted (best sg_tz_east_lo top8 +26.6, with last +5.6 / older +20.4).
- P2: 1 of 36 beat +19 (sg_tz_east_lo top10 +19.4, last +0.9).
- Where the cut binds, blocks turn noisy and negative (e.g. sg_rest_d_lo top3: pre -100, older -18.7; top10: pre -13.3, last -11.7).
Verdict: NO signal tested (rest days, opponent rest, rest gap, time zone, usage vacated) improves on the plain hit_rate_est stack for UD Under rebounds. The signals are noise on this stack. Addendum 28 stands: the candidate is the baseline RANK stack.

## Derived re-prices of the baseline (UD legs repriced to each app's flat/real leg price), Under rebounds hit_rate_est top-3 (P3)
| App | ROI all days (360d) | units | maxDD | no best 5 days | halves (1st/2nd) | placebo mean / max |
| Sleeper (sleeper_real) | +26.4% | +95.0 | 22.4u | +19.5% | +46.9 / +5.9 | -14.4 / +18.0 |
| Fliff (fliff_real) | +17.0% | +61.4 | 27.4u | +10.7% | +36.0 / -1.9 | -20.7 / +9.3 |
| Betr (modelled Perfect table, low confidence) | +23.3% | +84.0 | 24.0u | +16.6% | +43.3 / +3.3 | -16.4 / +15.2 |
All: 79% losing days, longest losing run 17d. Fliff's second half is negative; all three show the same fade. Current-block ROI (P3, score_roi/roi final ranks): Sleeper post +28 / pre +64, Fliff +19 / +52, Betr +25 / +60. Derived prices apply only to regular legs derived from UD regular history; real boards for these apps exist only since ~Oct 20.

## Status: baseline rank candidate on all 4 derived apps + UD; NOT certified; fading; thin current sample. Phase 3 open; no composition.
