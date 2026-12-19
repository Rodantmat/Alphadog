# ADDENDUM 31 - multiple testing on the baseline rank stack + online research round 15

Phase 3 remains OPEN (owner 2026-12-18 17:59 Bogota). No composition.

## Candidate under test
UD Under rebounds, final rank hit_rate_est (or roi/score_roi), top 3/day, Power 3 + Flex. Weighted Pw +27.8; placebo z ~3.6 (placebo mean -9.9, sd 12.5, max +24.0 on walkq run 50428480111).

## Multiple-testing arithmetic (one-sided, z=3.6, p=1.6e-4)
| Trials N | Bonferroni p | E[max z] under null |
|---|---|---|
| 100 | 0.016 | 3.03 |
| 216 | 0.034 | 3.28 |
| 432 | 0.069 | 3.48 |
| 700 | 0.111 | 3.62 |
Correlated trials (Bailey/Lopez de Prado N_eff = rho + (1-rho)M, M=432): rho .3 -> N_eff 303, p .048; rho .5 -> 216, p .034.
Verdict: BORDERLINE. Passes only if the effective trial count is below ~300. Not certified.

## Round 15 research
- White Reality Check / Hansen SPA test whole-search maximum with a stationary bootstrap of the full T x K daily P&L matrix; handles correlated trials. DSR with a raw trial count wrongly rejects real edges when trials are correlated (marketmaker.cc DSR study, 2026-07).
- KOOGA 2026-12-10: guards with rebound lines 4-5.5 went under 60.8% (n=143), no-vig 52.7%; held in both halves; not a minutes effect. Plausible mechanism for Under rebounds lean (small sample).
## Next
1. Script: daily P&L matrix for all rank stacks (allb + rest), stationary bootstrap RC/SPA, p-value for best stack.
2. Rank trailings/layering vs baseline.
3. Amend ADDENDUM19 (withdrawn WATCH), mark 23/24 superseded by 28.
