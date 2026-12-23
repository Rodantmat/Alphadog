# SPEC RANK R12 SHADOW (frozen 2026-12-22, round 12)
Shadow only. No production change. Extends SPEC_RANK_R11_SHADOW.md; keep all R11 rows.

## Rows to log (new, per app, per slate day, written by a NEW research table only)
1. UD2 and UD4: fill = rav (rav_hand_shr rank-average), mask = mvw3b2 AND drop-Questionable/Doubtful (a08q). Plateau T .54/.55/.56 x RK 3/4/5, 3 slips/day, CAP 2, SHARE 1, Underdog rules (Power <=2 picks, no Prediction legs in Flex, no single-leg slips, <=1 shared player).
   Expected (in-sample): UD2 +24.5 (deflated +7.7), UD4 +26.6 (deflated +6.7); hold-out negative (-22/-23), so the review gate below applies.
2. PP4 and PP5: fill = base, key = K*(1-pv) (Kpv), mask = keepwf_def (veto-clean keep-list). Expected PP4 +19.6 (deflated +8.0), PP5 +22.8 (deflated +5.7); ~1.65-2.2 slips/day.
3. Controls logged alongside: UD rav, UD rav+mvw3b2, PP base keepwf_def, builder base.
4. Rejected, do not log: tr10>=.6 gate (any combination), tmq0, qover, Questionable minutes trim.

## Per-leg logging (needed to replay)
At the P3 slate build (<= 21:30Z of game day) snapshot: nba_daily.injury_report_snapshots rows (status, first-listing time, reason), market_consensus per leg, and the per-leg pv with its components (status, late flag, missed-prev, minutes tier, team reliability). pv constants before enough training data: Q .45, D .95, Prob .10, Avail .03, unlisted .011. Apply per-app live calibration factor (UD .80, PP .75, SL/FL .71; re-estimate weekly from live voids). Without the P3-time snapshot the replay is not point-in-time; this plumbing is required before any promotion.

## Review gate (same style as R11)
Review after 30 graded live days per row. Promote a row only if live ROI > 0 on UD2/UD4 (or PP4/PP5), live ROI >= builder base + 5 points, losing-day share not worse than the control by more than 5 points, max drawdown <= control, and observed void rate within 25% of the calibrated pv. Drop a row if the hold-out/live ROI is below -15 after 20 days. Sleeper/Fliff: no standalone rows; run the derived X2/X3F/X4F/X5F from UD/PP picks restricted to same-line legs (payout is the PP Flex proxy, unconfirmed) as exploratory logging only.

## Known limits
Hold-out is 12 days; mvw3b2 family is negative there. pv live calibration n ~50 listed player-days per app. Gains are in-sample on 25/26 + 26/27 with family-wide deflation as stated.
