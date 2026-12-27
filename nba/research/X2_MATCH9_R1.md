# X2 MATCH9 R1 - stored data never used as a signal: matchups, injury reason text, team change and season phase

NBA only. Script `nba/research_x2_match9.py`. Results: `nba_research.x2_match9_out` (full run 52051778636), `nba_research.x2_match9_set` (elected-set rerun 52059648172, env `SETONLY=1 NNULL=200`). 2026-27 has been read many times.

## Verdict
No ADOPT. None of the three families beats chance as a ranker, selector, filter or tie-break. Leads below are for forward logging only.

## Method
- Legs: 1,210,783 main playable legs on five apps (PP half-point, not discounted), all with p_win. Injury rows mapped 99.3 per cent. 176 features.
- Test A: hit rate minus p_win, feature high vs low, app x side x stat. 6,550 cells. Shuffle null 45+ reps.
- Test B: top-10 per day, filter / prefer / boost / demote / select variants on p_win, p_win x multiplier and p_mkt, plus elected pools. 28,816 cells in 44 pools (null 60 reps) and 2,223 on four elected pools split in halves (200 reps).
- Test C: elected sets (top-4 features per family by leg-level result, plus ridge), all structures of the app; 309 rows in the full run, repeated with halves for every family in the rerun.
- Splits: families 2 and 3 on PP, UD, Betr: dev (to 2026-01-31) / validation / 2026-27. Family 1, Sleeper, Fliff and elected sets: 2026-27 first half / second half.

## Ledger
ROI = top-10 legs, one leg at break-even price, 95 per cent day-clustered interval. "pts" = change against the unchanged pool.

| angle | data | variants | best result | shuffle null | verdict |
|---|---|---|---|---|---|
| Play-type mix x opponent defence | playtype_asof, team playtype asof | part of 3,048 A / about 440 per pool | SET anchor pool, pt_Cut boost: H1 +11.3 [2,21], H2 +9.2 [-1,19]; +1.6 / +1.2 pts | p .39 | NO GAIN |
| Shot-zone mix x opponent (box proxies), shot quality, zone luck | shot zone / quality asof | same family | SL pool 3PA-share x opp 3PA: +2.0 pts min of halves | p 1.00 | NO GAIN; true opponent zone defence NOT TESTABLE (no as-of table) |
| Potential assists, rebound chances, conversion luck, tracking changes | player_tracking_detail_asof | same family | UD Overs value pool, implied rebounds vs line top third: H1 +14.7 [-12,45], H2 +27.9 [-15,60], n 42/34; +44 pts over a base of -22 | p .016 (1 of 166 pool-family tests, about 8 expected under .05 by chance) | NO GAIN (tiny n) |
| On/off, impact DPM, vacated impact, lineup, usage shift when a teammate is out | onoff / impact / lineup / logs | same family | SL all pool, usage shift per minute top third: H1 +10.4 [-1,22], H2 +3.4 [-8,15] | p .016; UD same feature p .03 on n 88/61 | NO GAIN (watch) |
| Matchup family, residual test A | all above | 3,048 | best min z 2.61 | null median 2.26, p95 2.72 | NO GAIN |
| Own status x injury reason class, "restriction/conditioning" wording | injury_report_snapshots, 3 seasons | part of 2,374 A / about 230 per pool | UD Under value pool, prefer listed Available: 2024-26 dev +6.0 [2,9], val +2.6 [-3,8], 2026-27 +9.6 [2,18]; change +0.9 / +0.9 / -0.5 pts | this pool's family p .21 | NO GAIN |
| Return from absence, by reason and games missed (incl. load management) | same | same family | PP Over hit minus price after a management absence +5.6 / +4.6 / -0.6 pts; ROI -0.2 [-9,9] / -4 [-12,3] / -12 [-24,-1] | test A null | NO GAIN (flips in 2026-27) |
| Teammate / opponent out, questionable, returning, by reason and star level | same | same family | Star teammate returns, Betr pts Under +8.9 / +10.5 / +4.9 pts; ROI +8 [-9,24] / +13 [-3,28] / +3 [-8,13]. Star teammate long out, Over combo +3.3 / +2.8 / +2.9 pts, ROI still -7 to -9 | best min z 2.12 vs null median 2.36, p95 2.98 | NO GAIN |
| Opponent / teammate soft-tissue out on Sleeper S1 pool (tie-break) | same | 92 on the pool | H1 +13.4 [1,25], H2 +6.3 [-5,17]; +7.0 / +5.7 pts, 70 legs changed | p .010 (200 reps; 16 set-family tests) | NO GAIN: one season, "prefer" version reverses in H2, no 3-season support on PP/UD. Forward-log |
| Traded players, new / lost teammates, offseason movers | game logs (player_team_switches stops 2026-04-12) | part of 860 A / about 135 per pool | PP all pool, prefer teammate acquired 6-15 games ago: +1.7 / +1.0 / 0.0 pts, ROI about 0 to +2 (intervals span 0) | part of family null | NO GAIN |
| Trade-deadline window, game-number bins, clinched / eliminated / tank / seeding fight, star load | game logs | same family | Unders vs a clinched opponent +2 to +3 pts in dev and val (UD ast Under ROI +16 [4,29], +5 [-12,22]); 2026-27 has no clinches yet | best min z 2.05 vs null p95 2.94 | NO GAIN now; clinch cell re-test from March |
| Walk-forward ridge per family and all | 176 features | 7-8 per pool | 3 seasons, UD Under all: hit minus price +0.3 / +1.4 / -0.2 pts | p .56 (UD Under pool) | NO GAIN |

## Does a pick made on one period hold on the next
- Multi-season pools: of 196 family 2/3 variants chosen on dev + validation, 53 improved 2026-27 (43 of 101 injury, 10 of 95 team/phase; no change counts as not improved, and many phase flags cannot fire yet in 2026-27).
- Elected pools: the 20 best first-half variants averaged, in the second half, ANH -5.4, FL_pub -0.3, SL_strict -3.4, UA_f21 -2.1 pts against the unchanged pool (all variants: -7.2, +0.5, -1.6, -3.6).

## Slip rows that look positive (not adopted)
These were chosen on the same 2026-27 days they are read on and have no slip-level null. Their leg-level tests say chance. Base is this run's engine: UV2 +27.5, UV Flex-4 +49.3, Fliff top10 +28.0, S1 +4.9, PP anchor 3-Power +30.8 (draft V4: +25.4, +64.5, +31.0, +8.8, +29.7), so compare only within the run.

| set + variant | slips/day | ROI % [95] | base ROI | H1 / H2 (base) | max DD $ | longest / 2nd losing-day run | drought | leg-level check |
|---|---|---|---|---|---|---|---|---|
| UV Flex-4, all-family ridge veto worst 20 per cent | 1.53 | +109 [23,204] | +49 | 139/78 (37/62) | 16 | 7 / 6 | 7 | legs: H1 +5.0 pts, H2 -5.1 pts: slip gain is pairing noise |
| Fliff top10, catch-and-shoot change boost | 2.8 | +57 [23,91] | +28 | 64/51 (24/32) | 86 | 4 / 3 | 3 | pool p .38 |
| UV 2-pick, demote when teammate out on rest | 3.0 | +35 [14,59] | +28 | 55/17 (41/15) | 24 | 5 / 3 | 3 | pool p .12 |
| PP anchor 3-Power, opponent Cut matchup boost | 1.85 | +49 [14,91] | +31 | 28/74 (13/51) | 64 | 6 / 4 | 7 | pool p .39 |
| Sleeper S1, opponent soft-tissue-out tie-break | 2.9 | +15 [-4,35] | +5 | 21/9 (16/-6) | 58 | 4 / 3 | 3 | pool p .01 |

Slip variants better than base in both halves: UV2 9 of 18, UV Flex-4 4 of 18, Fliff top10 6 of 15, Fliff favourites 0 of 8, PP 3-Power 7 of 16, PP 4-Flex 4 of 16, S1 11 of 19. They move far more than the leg-level changes under them.

Betr leg-level leads (no slips run for Betr, no elected set): prefer opponent star questionable +6.9 [-0,14] / +3.3 [-2,9] / +10.1 [2,18]; prefer star on back-to-back +5.3 [-2,12] / +3.7 [-2,9] / +8.4 [1,16] (dev = 2025-26 to Jan / val / 2026-27). Family nulls p .59 and .38.

## Not done / not testable
- Opponent shot-zone defence: no as-of table.
- `player_team_switches` has no 2026-27 rows; team changes were derived from game logs.
- Matchup profiles exist for 2026-27 only; Sleeper and Fliff are one season.
- 2026-27 has no deadline, clinch, elimination or late season yet.
- Fliff favourites pool too small for the halves rerun.
- No hand spot-check of slips: nothing is adopted and the runs do not store slip legs. Settlement and slip engine are the shared ones (`research_x2_settle`, `research_x2_slate7`), unchanged.
