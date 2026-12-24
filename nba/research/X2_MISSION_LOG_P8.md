# X2 MISSION LOG - PART 8 (continues X2_MISSION_LOG_P7.md; one document)

State at 21:20 Bogota, 2026-12-23 (02:20 UTC 12-24). Checks 18 and 19.

## Check 18 (20:04 Bogota)
- No new direction from the owner. Re-read directives: 25-30% ROI is a target, not a floor; qualification = positive in 2025-26 and 2026-27; shadow tracking approved.
- One Sonnet agent built the Underdog candidate pack and a daily shadow tracker:
  `nba/research_x2_ud_shadow.py`, `X2_UD_CANDIDATE.md`, `X2_UD_SHADOW_LOG.md`,
  tables `nba_research.x2_ud_shadow_slips / _legs / _log / _out`.
- Frozen rule `ud_mixU_std2_k10_v1`: Underdog pre-tip window board, Under side, regular 1.0 lines, all props, no promo / default / hidden rows; seven Under band slots re-picked on the 1st of each month from 278 rank keys (band needs 40+ legs, 20 days, positive profit; best profit / sqrt(n)); top 10 legs a day; 2-pick Standard; one leg per game, team and player per slip.

## Rule by period (1u per slip, no simulated pulls) - re-read from x2_ud_shadow_out at check 19
| Period | Slips | Profit today-table | ROI today | ROI era table | Losing days | Streak | Max DD | Drought |
|---|---|---|---|---|---|---|---|---|
| 2024-25 | 572 | +34.0u | +5.9% | -8.0% | 74/141 | 5 | 25.5u | 37d |
| 2025-26 | 815 | +70.0u | +8.6% | +0.1% | 99/189 | 6 | 49.0u | 105d |
| 26A (to Nov 8) | 85 | +10.0u | +11.8% | same | 11/19 | 4 | 15.5u | 11d |
| 26B (from Nov 9) | 181 | +16.5u | +9.1% | same | 20/40 | 5 | 11.0u | 17d |
| 2026-27 | 266 | +26.5u | +10.0% [-6.5, +26.8] | same | 31/59 | 5 | 15.5u | 17d |
Without best 3 days +2.2%, without best 5 -2.3%. Note: this is the script's stored output; the band selection was not recomputed independently.

## Variants (ROI 2025-26 / 2026-27, today's table)
2-pick K6 +2.4 / +14.6; K16 +5.9 / +11.4; full pool +2.3 / +6.9; 3-pick Standard rebound Unders +21.9 / +24.3 (37-39 slips, 71% losing days, negative in 2024-25); 3-pick Flex -0.2 / -3.6; 4-pick Flex -2.5 / -17.7. Late placing: +10.0 at window, +1.8 dropping moved slips, +7.4 taking better line or substitute.

## Check 19 (21:06 Bogota)
- Shadow backfill checked by SQL: legs hit per day in the tracker equal x2_legs outcomes for Dec 17-21 (3, 6, 2, 4, 6); slip profit arithmetic at 3.5x agrees for every day; entry snapshots are all before first tip. Dec 22-23 are not in x2_legs (built before those dates), so those two days rest on the tracker's own grading source.
- Shadow log: 12-17 -4.0u; 12-18 +2.0; 12-19 -0.5; 12-20 -4.0 (one slip void); 12-21 -1.5; 12-22 -0.5. Total -8.5u on 27 slips, 4-day losing streak. 12-23: 5 slips stored at 21:22 UTC, pending (games in progress at this check; tracker not run because nothing new could be graded).
- EXPOSURE DEFECT found in the rule: slips cap player within a slip but not across the day's slips. 12-23 has 10 legs on 6 players (one player in 3 of 5 slips, two others in 2 each); 12-22 had one player in 2 of 4 slips. This breaks the owner's exposure rule (one leg must not kill another). Next: test a day-level player cap (1 and 2 legs per player per day, also per-team/game caps) on all periods as a new rule version v2; v1 stays frozen for the shadow record.
- DB 82 GB (unchanged), x2 tables 1,858 MB. No NBA pipeline run was in progress. Nothing in builder, screen or pipelines touched.
- Directives file: owner messages 01:26 to 10:37 appended to Part 3.

## Open (owner decisions, unanswered)
1. Underdog 2-pick rule: keep on shadow tracking / play small / drop.
2. Whether to change the 30-45% target.
3. Live pricing defects D1-D8 and capture_parlay_props.py: other chat, x2 patch, or hold.

## Next
- Agent: day-level exposure caps on the Underdog rule (v2).
- After games end: run tracker (env "") to grade 12-23; push X2_UD_SHADOW_LOG.md.
