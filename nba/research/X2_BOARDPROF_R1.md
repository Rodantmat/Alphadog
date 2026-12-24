# X2 BOARDPROF R1: board profiles (research only, 2026-12-24)

Script `nba/research_x2_boardprof.py`; tables `nba_research.x2_boardprof_days / _def / _picks / _out`.

## Prior work (read before this study)
`research_board_profiles_l1/l2/l3/wf.py`, NBA_COMPASS 180-181, NBA_BOARD_LEARNINGS N-4 / E-4 / T-11 / T-13: 375 layered profiles, 133,056
strategies per profile; no profile strategy or skip filter survived out of sample (holdout built on 2024-25, scored on 2025-26). This study is
a small fresh test on the X2 legs and the X2 baseline selections, not a repeat of that search.

## STEP 1 - FROZEN DEFINITIONS (written before any outcome was joined)
Built from the pre-tip board only (no outcome column is selected): slate (games, totals, spreads, back-to-backs, players out, vacated minutes),
board mix, depth, concentration, baseline-vs-line and market tilt, PrizePicks/Underdog line gap. Season-bound features are replaced by the gap to
the previous 20 board days (`_rel`) or dropped. k-means / Gaussian mixture / Ward, k 3..12, fit on 2024-25 + 2025-26; pruning passes; then
depth-3 threshold rules, which ARE the definitions. A profile is kept only with >= 15 days in each of 2024-25 and 2025-26 and bootstrap
Jaccard >= 0.75.

| scope | method, k | block-bootstrap ARI (shuffled null) | cross-season ARI (null) | pruning passes | 10 clean passes | rules match clusters |
|---|---|---|---|---|---|---|
| day | Ward, 3 | .80 (.12) | .64 (.05) | 6 (38 -> 23 features) | yes | 95% |
| PrizePicks day | Ward, 3 | .77 (.42) | .46 (.21) | 8 (29 -> 11) | yes (Ward is deterministic across seeds, so this check is weak) | 92% |
| Underdog day | GMM, 3 | .60 (.32) | .63 (.09) | 6 (28 -> 15) | **no** (seed-dependent) | 92% |

k = 3 was the most stable at almost every pass. Betr has one history season, so it gets no profiles of its own.

| profile | rule (assign before tip) | days 24-25 / 25-26 / 26-27 | Jaccard | status |
|---|---|---|---|---|
| DA1 "injury-heavy day" | players out per team (window report) > 2.725 | 154 / 153 / 50 | .92 | kept |
| DA3 "healthy day" | players out per team <= 2.725 | 44 / 42 / 10 | .97 | kept |
| PR1 "PP healthy board" | vacated minutes per team <= 31.54 | 42 / 52 / 15 | .87 | kept |
| PR3 "PP injury board" | vacated minutes > 31.54 and demon share gap <= +.042 | 106 / 142 / 45 | .85 | kept |
| PR2 "PP demon-surge" | vacated > 31.54 and demon share gap > +.042 | 42 / 1 / 0 | .62 | REJECTED (one season) -> unclassified |
| UN2 "UD healthy day" | vacated minutes <= 33.95 | 59 / 55 / 16 | .81 | kept |
| UN3 "UD injury board" | vacated > 33.95, not UN1 | 119 / 124 / 44 | .81 | kept |
| UN1 "UD thin blowout board" | vacated > 33.95, spread > 8.19, players/game <= 13.37 | 20 / 18 / 0 | .37 | REJECTED (unstable) -> unclassified |

The three scopes all reduce to one stable axis: **how many players are out** (which also rises as a season goes on). No board-mix or
line-shape profile was stable enough to survive. `unclassified` also covers days without the trailing window (first days of the history).
Calendar / slate flags (opening, Christmas, post All-Star, late season, playoffs, small <= 4 games, big >= 10, blowout >= 40% of games,
top-fifth players out, back-to-back >= 30%) are predefined overlays, not fitted.

Not available: board change between snapshots (x2_legs keeps one snapshot), star-player flag.

## PRE-REGISTRATION (committed after development <= 2026-01-31 and validation 02-01..06-30, before 2026-27)
On development and validation no profile separated the frozen selections (all between-profile p > .09 on validation and on the
run-preserving test) and no profile lost in both windows, so these are leads, not findings. Chosen as the largest same-direction gains among
profiles / flags that exist in 2026-27 (playoff leads cannot be tested there).
R1 blowout-heavy day: UD Unders top 15 -> top 10. R2 many-out day: UD top 15 -> UD rebound Unders top 10.
R3 blowout-heavy: PP Unders top 20 -> top 10. R4 big slate: UD top 15 -> UD Overs top 5.
R5 DA3 healthy day: defence Unders top 10 -> top 5. R6 DA3: UD top 15 -> UD combo Unders top 10.
R7 many-out: SKIP defence Unders. R8 many-out: UD top 15 -> top 5.
