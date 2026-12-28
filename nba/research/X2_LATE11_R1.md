# X2 LATE11 R1 - late-season behaviour and leg quality (NBA, research only)

Script `nba/research_x2_late11.py` (run 52239310398). Tables `nba_research.x2_late11_out`, `_team`, `_role`. Hypotheses, groups and rules were fixed before the new outcomes. Seen beforehand: MATCH9 "Unders vs clinched opponent +2..+3 pts"; UD ROI from Apr 15 +7.2/+9.2.

## Verdict: NO GAIN. No group to drop or favour, no phase to stop. Nothing to adopt before March.

## Definitions
- Status from games before the date: ELIM (cannot reach the 10th-best win count in conference), TANK (50+ games, 8+ behind 10th), CLINCH (top six locked), FIGHT (50+ games, within 2.5 of 6th or 10th). Tiebreakers ignored.
- Phases: early (to Dec 27), mid, deadline (-14/+10 days), first week after All-Star, stretch, last two weeks, play-in, playoffs.
- Roles: newly traded (first 10 games), returning (5+ team games missed), starter (28+ min), mid (20-28), bench.

## Legs (662,883; 2024-25 and 2025-26; PrizePicks half-point standard, Underdog main, Betr 2025-26 only)
| family | largest abs z | shuffle p95 |
|---|---|---|
| own status | 2.22 | 3.50 |
| opponent status | 2.31 | 3.29 |
| role | 2.83 | 3.24 |
| phase | 2.66 | 7.00 (little power) |
| status x role | 2.40 | 3.41 |
- One cell met the both-seasons interval rule (PP Under, eliminated/tank team, mid-minutes: -5.4 / -2.8 pts hit minus p_win); it fails the shuffle.
- Playoffs: Unders beat p_win by Underdog +3.1 [0.8,5.4] / +2.9 [-0.1,5.4], PrizePicks +2.1 [-0.2,4.5] / +2.0 [0.0,4.0]. Not passing. Log loss by phase stays 0.690-0.695.

## Voids, Underdog legs, % (2024-25 / 2025-26)
early 2.7/3.2, mid 3.7/4.4, deadline 4.8/6.6, after All-Star 2.9/3.7, stretch 4.3/4.5, last two weeks 5.7/5.2, play-in 0.6/1.0, playoffs 1.2/2.2.
Eliminated team 5.7/8.9 (other teams 3.6/4.0). Returning player 17.1/14.1. PrizePicks and Betr show the same pattern.
- UV2: slips with a void 6.3% / 8.8% (refunded); ROI all vs void-free 9/9 and 10/11. Deadline 10% / 14%.
- UV Flex-4: 12.4% / 17.4%; 28 vs 33 and 35 vs 38. Deadline 19% / 29%. Void-free is a hindsight filter, not an achievable gain.

## Live Underdog sets (live builder, 100 pairings, both sets together)
| set | ROI 24-25 / 25-26 / both | losing days | max DD $ (flat $2) | slips/betting day |
|---|---|---|---|---|
| UV2 | 8.8 / 9.6 / 9.2 | 46% | 70 | 2.9 |
| UV Flex-4 | 27.8 / 34.9 / 31.4 | 61% | 60 | 1.5 |

ROI by phase, 24-25 / 25-26:
| phase | UV2 | Flex-4 |
|---|---|---|
| early | 7 / 22 | 15 / 68 |
| mid | 18 / -7 | 55 / 6 |
| deadline | 22 / -3 | 53 / -32 |
| after All-Star | 46 / -22 | 107 / -72 |
| stretch | 6 / 2 | 29 / 40 |
| last two weeks | -31 / 50 | -19 / 86 |
| play-in | 17 / -26 | no slips |
| playoffs | 11 / 7 | -50 / 80 (9 days) |
No phase is negative in both seasons and no phase differs from the rest (all difference intervals span 0).

Overlays (36 variants: 12 drop/favour x 2 sets, 6 phase stops x 2 sets). Change in ROI points, 24-25 / 25-26 / pooled [95%]:
| overlay | UV2 | Flex-4 |
|---|---|---|
| drop eliminated/tank team | +1.3 / -0.9 / +0.2 [-2.6,2.9] | +7.5 / -1.4 / +3.0 [-6,13] |
| drop vs eliminated/tank opp | +1.6 / -0.9 / +0.4 | +3.7 / -11.0 / -3.8 |
| drop clinched team | +2.1 / -2.0 / +0.1 | +0.5 / -4.3 / -1.9 |
| drop vs clinched opp | +1.4 / -0.5 / +0.4 | +3.0 / -4.3 / -0.7 |
| favour vs clinched opp | +2.3 / -1.7 / +0.3 | -5.8 / -3.6 / -4.6 |
| favour eliminated/tank | +1.3 / -1.6 / -0.2 | -5.8 / -4.0 / -4.8 |
| drop fight team | +1.3 / +2.3 / +1.8 [-2.2,5.5] p .20 | -2.6 / -6.5 / -4.6 |
| favour fight team | -5.0 / -0.9 / -2.9 | -21.3 / -0.3 / -10.5 |
| drop bench | -1.8 / -2.4 / -2.1 | -12.9 / -5.0 / -9.0 |
| favour starters | -4.5 / +3.7 / -0.4 | -30.8 / +0.4 / -15.1 |
| drop newly traded | +1.8 / -0.6 / +0.6 | -1.4 / -2.0 / -1.7 |
| drop returning | +0.1 / +0.4 / +0.3 p .26 | -0.1 / -3.3 / -1.7 |
Phase stops: best is UV2 stretch +1.1 [-1.9,4.2] p .28 (removes profitable slips). By the rule, "fight team", "returning" and that stop are PAPER; none is worth tracking.

## Limits
- No claim for PrizePicks or Fliff sets (no past-season data).
- Historical lines: late-scratch exposure live may differ. 2026-27 has no late season yet.
- Tanking is a standings proxy, not observed intent. Rest announcements before the pick time are not modelled.
- Three legs checked by hand against box scores (Jerome 1 ast U3.5 win; Brunson 47 PRA U36.5 loss; D. Mitchell 16 PRA U18.5 win).
