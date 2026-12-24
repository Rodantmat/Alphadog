# X2 LEGRANK R1: ranking models trained directly on the outcome of posted legs (research only, NBA)

## PRE-REGISTRATION (committed after the dev run 51686754933, BEFORE this study loaded any 2026-27 leg)
Script `nba/research_x2_legrank.py` (commit fc139d55). STAGE=dev loads nothing after 2026-06-30. Development = scored months 2024-12 .. 2026-01, validation = 2026-02 .. 06.
**Contamination.** 2026-27 has been read by many earlier studies for other rankers (base, base_v2, market, final HP), and I have read their results and the season totals of
W / L by app and side. It is blind only for the outcome-trained models here.

**What dev + validation say.** No outcome-trained model beats the plain baseline ranking on PrizePicks or Betr, LESS or MORE. On Underdog LESS a few are slightly ahead.
No registered rule has a paired interval above zero over development + validation together; a few cells do in one window only
(PrizePicks LESS `p_gbmo` top 3 in 2024-25, Underdog LESS `p_gbmo` top 15-20 in validation), out of several hundred cells. Expected in 2026-27: no rule beats base after correction.

**Selection rule (written down before choosing):** a (app, side, model, N) enters only if, in BOTH development and validation, its ROI is above zero and above the baseline
ranking's on the same pool. Baseline v2 day ranking (`v2`) also passes on Underdog and PrizePicks LESS, but it is not an outcome-trained model and X2_DEPTH_R1 has already read its
2026-27 result (it did not hold); it is reported as a reference, not registered. Ten rules qualify after dropping near-duplicates (same model, adjacent N); no MORE rule and no PrizePicks or Betr rule deeper than 3 legs qualifies.
Test: one-sided day-bootstrap p for ROI > 0 and for ROI > base at the same N, each Holm-corrected over the ten.

```json PREREG
[{"id":"G1","app":"underdog","side":"u","model":"p_lr","N":20},
{"id":"G2","app":"underdog","side":"u","model":"p_lr","N":5},
{"id":"G3","app":"underdog","side":"u","model":"pm_gbmo","N":20},
{"id":"G4","app":"underdog","side":"u","model":"pm_gbmo","N":30},
{"id":"G5","app":"underdog","side":"u","model":"own:a_gbmo","N":15},
{"id":"G6","app":"underdog","side":"u","model":"own:a_lr","N":20},
{"id":"G7","app":"prizepicks","side":"u","model":"p_gbmo","N":3},
{"id":"G8","app":"prizepicks","side":"u","model":"p_lr","N":3},
{"id":"G9","app":"betr","side":"u","model":"p_lr","N":3},
{"id":"G10","app":"underdog","side":"u","model":"own:a_rank","N":3}]
```

| id | ROI dev / validation % | minus base dev / validation, points |
|---|---|---|
| G1 | +1.9 / +4.5 | +0.3 / +3.1 |
| G2 | +5.6 / +6.3 | +0.3 / +5.5 |
| G3 | +2.6 / +3.1 | +1.0 / +1.7 |
| G4 | +2.3 / +2.3 | +0.0 / +2.1 |
| G5 | +3.2 / +4.3 | +0.9 / +2.1 |
| G6 | +3.0 / +1.8 | +1.4 / +0.4 |
| G7 | +7.2 / +3.6 | +5.2 / +1.4 |
| G8 | +4.3 / +6.9 | +2.3 / +4.6 |
| G9 | +7.6 / +4.2 | +6.5 / +3.3 |
| G10 | +6.7 / +4.3 | +2.2 / +0.7 |

Models: `p_` pooled over apps, `a_` one model per app, `lr` ridge logistic, `gbmo` boosting on top of the recalibrated baseline, `rank` LambdaRank, `pm_` = `gbmo` plus the strict sportsbook price.
2026-27 models are refit at the start of each month on all earlier dates, the same as in development.

## Results of 2026-27
Not read at the time of this commit.
