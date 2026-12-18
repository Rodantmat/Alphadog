# Addendum 22 - Derived Sleeper/Fliff/Betr + this-season-only props (2026-12-18, 17:15 Bogota)

Realigned to owner directive 2026-12-18 16:43 Bogota: Fliff, Betr, Sleeper and this-season-only props are DERIVED from UD/PP and USED when positive. "WATCH only" labels in addendum 19 are WITHDRAWN.

## Correction
Earlier statement (15:54 Bogota) that Sleeper/Fliff derived replays were negative by arithmetic (~-35..-55%) was WRONG: it used off-line legs (mult 1.32-1.41). Matched regular lines since 2026-10-20: Sleeper ~1.78, Fliff ~1.83, UD ~1.786. Fliff Under avg 1.787, Sleeper Under 1.788.

## Derived Under rebounds (UD history repriced; DERIVE env in research_stack_check.py: CP=1.788 per leg; Sleeper size bonus 1.0797/1.102/1.1742/1.2755; Betr Perfect 3/6/10/20)
| App | Stack | Power2 w | Power3 w | P3 Nov8+ | P3 Jul-Nov6 | P3 last | P3 older |
|---|---|---|---|---|---|---|---|
| Sleeper | opp_b2b top160 | +9.1 | +21.8 | +28.6 | + | +2.9 | +50.3 |
| Fliff | opp_b2b top160 | +9.1 | +12.8 | +19.1 | +52.4 | -4.7 | +39.2 |
| Betr | opp_b2b top160 | +2.4 | +18.4 | +25.0 | +60.0 | 0.0 | +46.2 |
Status: candidates (used). Gates still open: placebo, DB5, drawdown on derived pricing. Flex columns in those runs are UD-priced, ignore.

## Real Sleeper/Fliff laygrid scans (SC, real mult) - no row positive in both current blocks (Over rows +0..+3% weighted, n=48, cur_pre negative). Not dropped; derived route used.

## This-season-only props, real graded legs (SC single-leg, top2/top3 per day, positive in both current blocks, n>=60)
- PP Over oreb: top2 w +21.3 (post +22.8 / pre +10.3, n=98); top3 w +14.0.
  Gates (PP, 49 days): Power2 +36.6 w, Power3 +54.2 w; without best 5 days P2 +9.1 / P3 +11.6; placebo x100 mean -17.2/-13.9, max +30.3/+45.8; maxDD 8u (P2) / 13u (P3); longest losing run 5d / 13d. Only on PP (no oreb line on other apps).
- UD Over fantasy_score (40 days): hit_rate_est P2 +46.1 w, P3 +103.5 w; without best 5 days P2 +0.0, P3 +30.0; placebo max +55/+86.5; maxDD 4u/10u. score_roi rank weak.
- UD oreb: no UD board for oreb (run returned zeros).
Status: candidates to validate; small samples (35-49 days), no prior season.

## Open
Sleeper/Fliff fantasy_score and Q1 lines: derive via PP/UD-ranked selection mapped onto each app's own lines; gates on derived pricing; more online research rounds; update master plan time estimates.
