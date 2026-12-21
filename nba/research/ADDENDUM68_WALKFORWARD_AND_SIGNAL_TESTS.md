# ADDENDUM 68 - Walk-forward results and signal tests (2026-12-21, NOT certified)

Continuation of ADDENDUM67. All figures are research, read-only, real legs only.

## Walk-forward (WF=1: bucket eligibility trained on older + last season only)
In-sample overstates by about half. These are the honest numbers.

| App / structure | Config | ROI 3 seasons | Since Nov 7 | Last season | Max DD | Slips/day |
|---|---|---|---|---|---|---|
| UD 4-pick Flex only | N=12 thr .58 caps 4/8 | +19.0% | -18.2% | -5.0% | 198u | 11.5 |
| UD 4-pick Flex only | N=20 thr .56 caps 4/8 | +17.9% | -12.2% | -4.5% | 251u | 18.1 |
| UD 4-pick Flex only | N=6 thr .58 caps 3/6 | +21.9% | -12.4% | -2.8% | 123u | 6 |
| UD 4-pick Flex only | N=6 thr .60/.62 caps 4/8 | +18.9% | -10.7% | -7.9% | 107u | 6 |
| UD mix 4+4+3+3+2 | thr .62 | +12.0% | n/a | -10.6% | 156u | |
| UD 2-pick | | +8.0 to +8.7% | -28 to -33% | | | |
| UD 3-pick | | +1.2% | | -11.5% | | |
| PP regular 4-only | thr .54/.56 N=6 caps 3/6 | -7.0% | | -13.8% | 138u | |
| PP regular 2-pick | | -0.8% | | | | |
| PP regular 4+3 | | -9.3% | | | | |

PP goblin sims are untrusted (payout unmapped). Fliff and Sleeper regular: negative or no eligible buckets.

## Signal tests (UD regular legs; oos = after 2026-10-09)
- Home/away: no effect.
- Rest days: unstable, sign reversed out of sample.
- Line vs last-10 average: weak, points only (~0.7 pt excess).
- Count of OUT teammates: no consistent effect.
- Minutes-weighted star-out (research_injury_star.py, run 50745402372; OUT teammates' last-10 avg minutes summed, last injury snapshot before game; injury names are "Last, First" and must be converted; the earlier count-of-Out test and the first star run joined no names and are void): buckets 0 / <30 / 30-60 / 60-90 / 90+ minutes out. Last season Under <30 min out .534 vs est .513 (n 4,749), Over <30 .468 vs .485; no monotonic pattern (30-60 and 90+ flip sign); out of sample all cells within about 3 pts of the model with n 300-1,200. 20 cells, largest |z| 2.8: consistent with noise. No usable star-out signal.

## Status
Best honest candidate: UD 4-pick Flex only, marginal (positive overall, negative since Nov 7). No certified composition.
