# AGENT COMPOSITION LOG (front: composition / correlation / exposure) - append only

## 2026-12-22 (Bogota) - entry 1: correlation + composition/exposure sweep
Script: nba/research_composition.py (pool-method qualification identical to research_pool_slips.py; game key = date + sorted(matchup teams) from player_game_log, because player_game_log.game_id is unreliable). Data: nba_research.legs_graded 2025-26 + 2026-27 to 2026-12-16 (~209 days UD). ALL RESULTS IN-SAMPLE on both seasons (owner qualification rule); rule contrasts use day-bootstrap CIs (1500 resamples).

### A. Pairwise correlation of leg outcomes (UD regular legs, hit_rate_est>=.52, residual won-hit_rate_est, same-day pairs, different players)
| relation | sides | 25/26 n | rho 25/26 | 26/27 n | rho 26/27 |
|---|---|---|---|---|---|
| different game | same | 869k | +0.006 | 79k | +0.002 |
| different game | opposite | 362k | -0.000 | 4.8k | +0.042 |
| same game, opposing teams | same | 59k | +0.026 | 4.6k | +0.018 |
| same game, opposing teams | opposite | 24k | -0.030 | 212 | +0.064 |
| same team | same | 57k | +0.006 | 4.0k | +0.014 |
| same team | opposite | 21k | -0.013 | 167 | +0.046 |
Verdict: leg outcomes are essentially independent (|rho|<=0.03 wherever n is large). No exploitable positive correlation; the only structure is mildly negative for opposite-side same-game/same-team pairs and mildly positive for same-side same-game. Effect is far below what moves slip ROI. Pace/blowout links not separately testable from legs_graded (no game total/spread in table) - next idea.

### B. Realised vs independent slip hit (UD 4-pick Flex, T.535 RK4, baseline builder)
Pall/Pindep (Pindep = product of hit_rate_est): all 1.21 (hit_rate_est under-states, esp. 26/27: season2 1.95 vs season1 1.06). By feature: same-game legs in slip n=472 ratio 1.13 ROI +11.1; no same-game n=636 ratio 1.26 ROI +25.5 (descriptive, overlapping slips, not a hard rule - forcing it via gamecap=1 gave +18.5, see C). props=2 +17.0, props=3 +24.8, props=4 +12.5 (non-monotone = noise). mixed-side slips +21.3 vs all-under +17.8.

### C. Composition/exposure rule sweep (paired day-bootstrap vs BASE; dU/day = daily units delta, 90% CI)
UD 4-pick Flex x6 (BASE spd 5.3, ROI +19.4 [6,33], 25/26 +11.7, 26/27 +50.5, lose-days 58%, run 6, DD 31.1u)
| rule | spd | ROI | 25/26 | 26/27 | lose% | run | DD | dU/day CI | verdict |
|---|---|---|---|---|---|---|---|---|---|
| teamcap=2 | 5.6 | +19.5 | +13.1 | +45.1 | 55 | 5 | 25.5 | +0.06 [-0.30,+0.42] | neutral |
| gamecap=1 | 5.0 | +18.5 | +14.5 | +35.9 | 57 | 7 | 41.2 | -0.19 [-0.61,+0.20] | reject (DD worse) |
| side=mixed (>=1 each) | 4.5 | +13.7 | +2.2 | +61.7 | 59 | 7 | 36.6 | -0.42 [-0.91,+0.08] | reject |
| maxside=2 (exactly 2U+2O) | 1.7 | +29.6 [8,52] | +21.5 | +62.2 | 64 | 6 | 12.3 | -0.56 [-1.21,+0.09] | SHADOW |
| pdist=3 | 5.2 | +19.3 | +10.6 | +55.7 | 57 | 6 | 26.8 | -0.02 | neutral |
| dteam=1 | 2.0 | +14.7 | +10.7 | +30.9 | 67 | 10 | 28.2 | -0.73 [-1.28,-0.18] | reject |
| dteam=2 | 3.8 | +14.4 | +10.4 | +30.5 | 61 | 6 | 23.2 | -0.48 [-0.94,-0.03] | reject (loses units) |
| dgame=3 | 3.8 | +14.5 | +8.6 | +38.7 | 65 | 11 | 28.7 | -0.48 | reject |
| player cap=1 / share=0 | 3.1 | +14.1 | +9.2 | +35.3 | 65 | 9 | 29.3 | -0.59 [-1.08,-0.13] | reject |
| player cap=3 | 5.2 | +23.2 | +12.9 | +67.7 | 57 | 10 | 40.8 | +0.18 [-0.23,+0.62] | noise, DD up |
| share=2 / 3 | 5.3 | +19.1 / +15.7 | +13.0 / +8.1 | +43.8 / +45.4 | 61 | 9 | 37.6 / 38.6 | ~0 / -0.18 | reject |
UD 2-pick Std x3 (BASE spd 3.0, +17.8 [4,31], 25/26 +11.1, 26/27 +41.3, lose 37%, run 5, DD 22.0)
| rule | spd | ROI | 25/26 | 26/27 | lose% | run | DD | verdict |
| dteam=1 | 2.8 | +14.9 | +13.7 | +19.2 | 34 | 5 | 13.8 | shadow (DD -37%, dU/day -0.11 [-0.47,+0.24]) |
| dteam=2 | 3.0 | +14.0 | +7.3 | +37.4 | 38 | 5 | 25.3 | reject |
| dgame=4 | 3.0 | +19.1 | +12.8 | +41.3 | 36 | 5 | 20.5 | neutral (+0.04, noise) |
| gamecap=1 | 3.0 | +15.7 | +9.8 | +36.5 | 38 | 7 | 25.5 | reject |
| player cap=1/3/4, share=0 | 3.0 | +9.1..+9.5 | +1.4..+4.3 | +28..+36 | 34-49 | 4-5 | 25.5-41.8 | reject (cap=2 / share=1 is best) |
| side=mixed | 2.6 | +12.7 | +4.7 | +40.1 | 48 | 9 | 44.2 | reject |
PP 5-pick Flex x6 regular (BASE spd 5.5, +11.5 [-2,25], 25/26 +8.9, 26/27 +21.2, lose 63%, run 6, DD 52.8)
| rule | spd | ROI | 25/26 | 26/27 | lose% | run | DD | verdict |
| dteam=2 | 3.4 | +11.4 | +8.0 | +23.2 | 67 | 9 | 29.4 | SHADOW (same ROI/slip, DD -44%, units -40%) |
| dteam=1 | 1.7 | +11.8 | +9.3 | +21.1 | 61 | 12 | 19.4 | DD-only option |
| dteam=4 | 5.2 | +14.6 | +13.5 | +18.4 | 64 | 8 | 43.6 | mild/noise |
| teamcap=2/3 | 5.8-5.9 | +9.6/+11.6 | +5.1/+6.9 | +24.6/+27.5 | 62 | 10 | 96.8-97.2 | reject (DD x1.8) |
| share=2/3 | 5.5-5.7 | +4.6/+4.4 | +1.2/+2.4 | +16.9/+11.7 | 67 | 10-12 | 78-85 | reject |
| side=mixed | 1.2 | -10.5 | -17.6 | +14.3 | 76 | 17 | 32.8 | reject |
| player cap=3 | 4.8 | +18.8 | +12.8 | +41.2 | 62 | 10 | 45.4 | noise (dU +0.28 [-0.20,+0.78]) |
All differences with CI spanning 0 are noise: daily SD ~6.7u (UD4) => +/-9pp ROI standard error over 209 days.

### D. Volume (slips/day) ladder, base rules
UD4: NS=1 +8.2 (25/26 -6.3), NS=2 +11.5, NS=3 +14.9, NS=4 +18.4, NS=6 +19.4 (DD 31.1), NS=8 +18.4, NS=10 +19.0 (saturates at 5.6 spd) -> marginal slips 3..6 are as positive as first ones; keep NS=6.
PP5: NS=1 -4.2 (25/26 -13.3), NS=2 +13.8 (DD 18.8, lose 54%, run 7), NS=3 +10.5, NS=4 +12.5 (DD 28.6), NS=6 +11.5 (DD 52.8), NS>=8 +11.7 (DD 58.4). Drawdown grows faster than units beyond NS=4.

### Verdicts
- Correlation is not a usable edge. Keep builder rules as they are: 1 leg per team per slip, player cap 2/day, <=1 shared player between slips of an app. Loosening any (teamcap>1, share>=2) raises DD (PP DD x1.5-1.8, ROI -7pp) with no ROI gain; tightening (cap=1, share=0, dteam<=2 for UD) lowers units.
- New shadow candidates: (1) UD 4-pick Flex "2 under + 2 over" (maxside=2): +29.6% (CI +8..+52), both seasons positive, DD 12.3u, but only 1.7 slips/day and Overs come from few qualified buckets (Over.rebounds.higher_payout etc.); (2) PP5 per-team daily exposure cap 2 slips/team (DD 52.8 -> 29.4); (3) UD2 per-team cap 1 (DD 22 -> 13.8).
### Next
1. maxside=2 walk-forward (qualify on 25/26 only, test 26/27) and robustness to T/RK; count of qualified Over buckets; 2U+2O with higher volume (relax share).  2. Pace/total/spread correlation using odds tables (game total) for same-game pairs.  3. dteam as soft penalty (score discount) rather than hard cap.  4. Real-price Sleeper/Fliff/Betr composition once payouts confirmed (legs_graded only from 2026-10 for them).  5. Losing-run control: cross-slip exposure cap by game on live board.
