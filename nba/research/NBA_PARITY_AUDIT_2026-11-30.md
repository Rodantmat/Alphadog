# NBA PARITY AUDIT - is the daily pipeline the same one that built the backdata?

Started 2026-11-30 (owner request 19:46 PT). Method: read-only SQL on the production tables, no table changed.
This file is the permanent record. Pass 1 = stored-table comparisons. Pass 2 (row replay with live code) is listed at the end.

## 0. Question
Every metric (classification/baseline, final HP, final score, confidence, ROI per leg, hit rate) for every leg and every board
must come from the one pipeline that runs each day. Re-prove it; do not rely on the 2026-10 certification.

## 1. Where each metric lives (code and tables)
| metric | daily producer | table | history producer |
|---|---|---|---|
| classification / baseline | nba/baseline/build_baseline_ladder.py (P2B) | nba_score.baseline_history (period FULL/H1/H2/Q1/Q4) | same recipe label "history patches" (2024-25, 2025-26); "production patches" (2026-27) |
| honest baseline (parallel, not wired) | research_honest_history_build.py | nba_score.baseline_history_h | one-block tier fix |
| final HP, score, confidence | nba/build_final_hp.py (P2B, P3 market refresh, P2A next-morning rebuild) | nba_score.final_hp | rebuild_final_hp_board.py / nba-final-hp-fast.yml |
| board number shown per app | nba/score_board_legs.py (P3 13:15 PT) | nba_score.board_scored | nba-score-history.yml |
| score / edge arithmetic | build_final_hp.score_and_edge (one function, imported by score_board_legs) | - | - |

Daily life of one day D: P2B builds baseline + final_hp -> P3 refreshes final_hp with the market and writes board_scored (day-of) ->
P2A the NEXT morning prunes the baseline to the board and rebuilds final_hp for D from the complete board.
So the stored final_hp for D is the next-morning number; board_scored holds the number seen at pick time.

## 2. Results, pass 1
### 2.1 Integrity (all rows, three seasons) - PASS
final_hp: 3,677,410 / 4,085,334 / 770,928 rows (2024-25 / 2025-26 / 2026-27): 0 NULL final_hp, score, confidence, baseline_hp.
board_scored: same, 0 NULL on every app, every season.

### 2.2 Score and edge arithmetic - PASS
Recomputed score_and_edge from stored final_hp and confidence on every final_hp row of all three seasons:
edge 0 differences; score max difference 0.02 (rounding of stored inputs). Same on all 2026-27 board_scored rows.

### 2.3 Calibration chain label in final_hp - MIXED
cal_chain: board / asof / NULL. NULL = 557,654 (2024-25), 566,148 (2025-26), 3,990 (2026-27) rows. 2024-25 board chain starts 2024-11-09
(first days are as-of). 2026-27 holds both asof (132,250) and board (634,688).
Reading: the stored backdata is a mix of two calibration chains, plus unlabelled rows.

### 2.4 board_scored vs final_hp, same leg (PrizePicks, mean absolute difference)
| period | legs compared | baseline_hp | final_hp | confidence (board - final) | score |
|---|---|---|---|---|---|
| 2024-25 Oct | 10,749 | 0.0000 | 0.0006 | -0.004 | 1.0 |
| 2024-25 Nov-Mar | 31-60k a month | 0.0000 | 0.043-0.060 | -0.007 to -0.008 | 3.3-4.2 |
| 2024-25 Apr-Jun | 4-61k | 0.0000 | 0.072-0.086 | -0.019 to -0.031 | 6.7-7.3 |
| 2025-26 Oct-Mar | 45-139k | 0.0000-0.0016 | 0.063-0.084 | -0.010 to -0.012 | 5.1-6.3 |
| 2025-26 Apr-Jun | 4-77k | 0.0000-0.0011 | 0.071-0.089 | -0.020 to -0.033 | 6.8-7.8 |
| 2026-27 Oct 21 | 10,555 | 0.0000 | 0.0698 | -0.019 | 6.9 |
| 2026-27 Oct 28 - Nov 29 (10 sample days) | 2.9-11.9k a day | 0.000-0.015 | 0.0001-0.0011 | -0.035 to -0.050 | 6.8-9.4 |
History: board_scored holds the older as-of chain, final_hp was re-priced with the board chain: the two stores disagree by 6-8 points of hit probability.
Live era (from 10-23): the hit probability agrees (0.001); confidence and score do not (board lower by about 0.045 confidence, 8 score points), and the
baseline differs on 21% of November legs (final_hp is rebuilt the next morning from the pruned baseline).

### 2.5 Classification baseline: production table vs honest rebuild (matched day / player / game / prop)
| season | rebuilt rows | in production table | anchor differs | role tier differs | variance band differs | projected minutes differs |
|---|---|---|---|---|---|---|
| 2024-25 | 353,775 | 215,688 | 53,476 | 0 | 15,025 | 11,742 |
| 2025-26 | 365,535 | 205,299 | 53,387 | 0 | 12,549 | 69,929 |
| 2026-27 | 88,530 | 54,698 | 10,039 | 3,362 | 2,094 | 24,241 |
(2026-27 anchor differences by prop: fantasy score 50%, pra 42%, pts+ast 42%, pts+reb 38%, points 33%, others 1-13%.) Production table covers only
players on boards; the rebuild covers every player.

## 3. Verdict, pass 1
- Same arithmetic everywhere: score and edge identical in every table and season.
- NOT the same numbers: (a) board_scored vs final_hp (history 6-8 pts of probability; live era confidence/score), (b) final_hp mixes calibration chains and has unlabelled rows,
  (c) the daily baseline differs from a day-by-day rebuild on 10-50% of rungs depending on prop.

## 4. Not yet proven (pass 2, needs the live code replayed)
1. Replay build_final_hp.py and score_board_legs.py as of day D for a sample of days per season and compare to the stored rows.
2. Same for baseline_ladder (anchor, role, band, proj minutes) with the day's own inputs.
3. Leg ROI and hit rate: find the writer of the per-leg ROI shown on the board and compare to the grader's outcome table over all days.
4. Decide the single source of truth (final_hp next-morning rebuild vs board_scored day-of) and make the other a view or a rebuild.
