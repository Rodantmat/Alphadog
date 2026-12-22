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


## 2026-12-22 (Bogota) - entry 2: composition round 2 (walk-forward 2U+2O, soft exposure, mixed portfolios, side/prop mix)
Script: nba/research_composition2.py (MODE=wf|soft|side|port; reuses pool-method qualification; reproduces round-1 numbers exactly in the std pool: UD4 x6 +19.4%, 2U2O +29.6%, PP5 T.54 RK5 +11.5%). Pools: std = qualified in BOTH seasons (in-sample, owner rule); wf1 = qualify on 25/26 only (N1>=60, avg>=T), test 26/27 (48 days, 2026-07..12-16); roll = expanding window, buckets re-qualified each month on data before that month, tested 2026-01..12 (148 days, truly out-of-sample). 90% day-bootstrap CIs. PP uses line_type=regular only (goblin/demon excluded; first run without that filter gave nonsense +320% - discarded). Side labels in legs_graded are capitalised (Over/Under); lower-cased in the script. Caveat: hit_rate_est itself is not re-checked for leakage.

### 1. Walk-forward 2U+2O (UD 4-pick Flex x6, T in .52-.56, RK 3-7)
| pool | T/RK | qual buckets (over) | UD4 base spd / ROI [90% CI] | 2U2O spd / ROI [CI] | dU/day 2U2O-base [CI] |
|---|---|---|---|---|---|
| std (in-sample) | .535/4 | 8 (3) | 5.3 / +19.4 [+5,+33] | 1.7 / +29.6 [+7,+53] | -0.56 [-1.25,+0.09] |
| std | .54/5 | 7 (2) | 4.2 / +19.0 | 1.0 / +40.0 [+3,+77] | -0.55 [-1.19,+0.04] |
| std | .52/4 | 12 (4) | 5.9 / +3.4 | 2.2 / -4.2 | -0.29 |
| wf1 (25/26 -> 26/27) | .535/3 | 16 (4) | 5.7 / +19.3 [-5,+47] | 4.2 / +3.2 [-24,+33] | -0.98 [-2.58,+0.66] |
| wf1 | .535/4 | 16 (4) | 5.7 / +9.6 [-13,+33] | 4.5 / -4.2 [-31,+23] | -0.74 [-2.41,+0.97] |
| wf1 | .535/7 | 16 (4) | 5.8 / +12.7 [-10,+35] | 4.4 / -3.2 [-30,+25] | -0.88 |
| wf1 | .54/4 | 15 (3) | 5.6 / +3.4 [-20,+28] | 1.7 / -0.8 [-33,+37] | -0.20 |
| wf1 | .55/4 | 11 (2) | 4.6 / -4.1 | 1.0 / -34.3 | -0.02 |
| roll (monthly) | .535/3 | 18 (6) | 5.8 / +9.2 [-5,+24] | 5.4 / -7.7 [-19,+5] | -0.95 [-1.74,-0.05] |
| roll | .535/4 | 19 (6) | 5.8 / +1.9 [-11,+15]; DD 59 | 5.5 / -12.4 [-24,-1]; DD 128 | -0.78 [-1.63,+0.03] |
| roll | .54/4 | 18 (6) | 5.8 / +0.4; DD 54 | 5.2 / -13.5 [-25,-2]; DD 135 | -0.72 |
| roll | .55/5 | 14 (4) | 5.6 / +9.0 [-6,+24] | 4.8 / -9.1; DD 94 | -0.90 [-1.68,-0.15] |
| roll | .56/5 | 10 (3) | 5.0 / +12.4 [-6,+30]; DD 48 | 4.2 / +5.0; DD 61 | -0.46 |
Verdict: 2U2O does NOT survive out-of-sample. The +29.6% / DD 12 exists only in the std pool, where it is a selection effect (only 8 qualified buckets, 3 Over; at T=.52 the same rule is -4%). In wf1 and roll dU/day vs base is negative in 38 of the 42 wf1/roll (T,RK) cells retrievable from the logs (log truncation lost ~30 cells; the other 4 are ~0 or too few), 20 of 20 std cells, no CI ever above 0, and roll DD is ~2x base. Also: the plain UD4 base itself is weak out-of-sample (roll T.535-.54 RK4: +0.4..+1.9%; wf1 +3..+19% with CIs spanning 0), i.e. most of the +19% is in-sample qualification. REJECT 2U2O (do not even shadow).

### 2. Soft exposure penalty vs hard caps (adj score = hre - lt*team_exposure - lg*game_exposure over earlier slips that day; T.535 RK4)
| config | pool | spd | ROI | DD | lose% | run | dU/day vs base |
|---|---|---|---|---|---|---|---|
| UD4 base | std | 5.3 | +19.4 | 31.1 | 58 | 6 | - |
| UD4 lt=.01 | std | 5.3 | +23.6 | 33.9 | 54 | 7 | +0.22 [-0.14,+0.57] |
| UD4 lt=lg=.04 | std | 5.3 | +27.1 | 32.9 | 54 | 7 | +0.41 [-0.06,+0.87] |
| UD4 dgame4 (hard) | std | 4.5 | +18.9 | 28.7 | 60 | 7 | -0.18 |
| UD4 dteam3 (hard) | std | 4.7 | +17.6 | 29.0 | 61 | 9 | -0.20 |
| UD4 base / lt=.01 / lt=lg=.04 / dgame4 | wf1 | 5.7/5.7/5.7/5.0 | +9.6/+1.9/+5.4/+22.9 | 28.5/29.8/25.3/17.4 | 50/63/54/48 | 5/8/5/5 | -/-0.44/-0.24/+0.60 [-0.10,+1.28] |
| UD2 base / dgame4 / lt=.02 | std | 3.0 | +18.9 / +20.2 / +13.9 | 27.5 / 28.5 / 17.5 | 36/34/33 | 5/5/4 | -/+0.04/-0.15 |
| UD2 base / lt=.01 (wf1) | wf1 | 3.0 | +21.9 / +2.5 | 38.0 / 31.0 | 48/46 | 7/8 | -0.58 |
| PP5 base / dgame4 / lt=lg=.02 | std | 5.8/4.6/5.8 | +6.1/+1.5/+3.0 | 74.4/47.0/47.4 | 65/67/68 | 13/7/10 | -/-0.29/-0.18 |
| PP5 base / lt=.01 / dgame4 | wf1 | 6.0 | -15.3 / +2.1 / -4.0 | 47.2 / 29.8 / 24.4 | 77/64/70 | 6/5/5 | -/+1.04 [-0.23,+2.34]/+0.72 |
Verdict: the soft penalty is not a drawdown tool for UD. In-sample it raises ROI +2..+8pt with DD flat or worse (31 -> 33..45); in wf1 the same settings lose 4..15pt ROI; every dU/day CI spans 0 and the sign flips between pools. Hard dgame=4 on UD4 is the only variant that keeps ROI and trims DD in both pools (std 31.1 -> 28.7, wf1 28.5 -> 17.4, ROI -0.5 / +13pt) - SHADOW as a mild DD cap, not significant. PP5 (regular lines): base is +6.1% std and -15.3% in wf1 so any PP5 exposure rule only lowers DD of a losing structure; reject PP as a candidate until it holds OOS (the round-1 "PP5 +11.5%" is T.54 RK5 in-sample and -13% in wf1).

### 3. Mixed-structure daily portfolios with cross-config overlap enforced (<=1 shared player, player cap 2 across all configs of the app/day; 1u per slip; UD and PP are different apps so no overlap between them)
| portfolio (T.535 RK4) | pool | slips/day | ROI | 25/26 | 26/27 | lose% days | longest losing run | max DD (u) |
|---|---|---|---|---|---|---|---|---|
| UD4x6 alone | std | 5.3 | +19.4 | +11.7 | +50.5 | 58 | 6 | 31.1 |
| UD2x3 alone | std | 3.0 | +18.9 | +10.4 | +49.0 | 36 | 5 | 27.5 |
| UD4x6 + UD2x3 SEPARATE (overlap NOT enforced; round-1/addendum style) | std | 8.2 | +19.2 | +11.2 | +49.9 | 55 | 6 | 56.6 |
| UD4x6 > UD2x3 SHARED (overlap enforced) | std | 7.5 | +17.8 | +13.2 | +37.1 | 55 | 7 | 44.6 |
| UD2x3 > UD4x6 SHARED | std | 7.3 | +16.3 | +11.3 | +37.6 | 53 | 7 | 37.5 |
| UD2x3 > UD3x3 > UD4x6 SHARED | std | 8.1 | +15.7 | +10.8 | +35.2 | 50 | 7 | 31.1 |
| UD2x3 > UD2U2Ox3 > UD4x6 SHARED | std | 7.4 | +20.0 | +16.1 | +36.8 | 48 | 7 | 44.2 |
| UD4x6 + UD2x3 SEPARATE | wf1 | 8.5 | +13.9 [-10,+37] | n/a | +13.9 | 56 | 10 | 63.3 |
| UD4x6 > UD2x3 SHARED | wf1 | 8.5 | +6.7 [-13,+27] | n/a | +6.7 | 54 | 10 | 53.3 |
| UD2x3 alone | wf1 | 3.0 | +21.9 [-9,+54] | n/a | +21.9 | 48 | 7 | 38.0 |
| PP5x6 alone | std / wf1 | 5.8 / 6.0 | +6.1 / -15.3 | +5.7 | +7.8 | 65 / 77 | 13 / 6 | 74.4 / 47.2 |
| PP5x3>PP4x2 SHARED | std / wf1 | 4.8 | +5.1 / -17.5 | -0.9 | +26.1 | 64 / 77 | 8 / 7 | 53.9 / 42.4 |
| UD4>UD2 SHARED + PP5x6 (combined, units pooled) | std / wf1 | 13.0 / 14.0 | +12.8 / -1.9 | +10.0 | +23.6 | 52 / 52 | 5 / 7 | 66.3 / 63.9 |
| UD4>UD2 SHARED + PP5x3 | std / wf1 | 10.3 / 11.2 | +13.6 / +1.6 | +8.7 | +33.0 | 53 / 54 | 7 / 7 | 49.5 / 50.5 |
Verdict: (a) enforcing true overlap cuts UD4+UD2 from +19.2% to +16..18% (std) and +13.9% to +6.7..7.5% (wf1) - the earlier "+18.8% 2x3+4x6" addendum figure is overstated by ~2pt in-sample and ~6pt OOS because the two configs reused the same players. (b) Stacking configs does not reduce losing days/run (55%/7) and DD is not lower than UD2x3 alone (27.5-38); UD2x3 alone is the best risk profile (36% losing days, run 5, DD 27.5, +18.9 std, +21.9 wf1 but CI [-9,+54]). (c) Adding PP5 adds volume and dilutes DD per slip but PP5 is negative OOS. SHADOW: UD2x3 alone (or UD2x3 first, then UD4 in the leftover); no portfolio beats UD2x3 alone on ROI or risk by more than noise.

### 4. Side / prop-mix beyond 2U+2O (T.535 RK4; wf1 = qualify 25/26, test 26/27)
| structure | std spd/ROI/DD | wf1 spd/ROI/DD | wf1 dU/day [CI] | verdict |
|---|---|---|---|---|
| UD4 base | 5.3/+19.4/31.1 | 5.7/+9.6/28.5 | - | |
| UD4 4U0O | 4.1/+18.1/33.2 | 5.5/+7.2/33.1 | -0.16 | = base, no gain |
| UD4 3U1O | 4.3/+15.7/32.4 | 5.4/+9.7/29.5 | -0.03 [-1.28,+1.16] | = base |
| UD4 2U2O | 1.7/+29.6/12.3 | 4.5/-4.2/34.9 | -0.74 | reject |
| UD4 1U3O / 0U4O | 1.0/+20.2/15.2 ; 1.0/+6.3/17.1 | 3.0/-6.4 ; 1.6/+29.3 (n=70) | -0.74 ; -0.10 | reject (tiny n, noise) |
| UD4 pdist3 (>=3 distinct props) | 5.2/+19.3/26.8 | 5.6/+8.7/30.4 | -0.06 | neutral (T.54 RK5 wf1: +10.1 vs +3.9, +0.38 [-0.11,+0.91]) |
| UD2 1U1O / 2U / 2O | +8.8 / +17.5 / +10.0 | +15.8 / +16.7 / +14.7 | -0.20 / -0.16 / -0.24 | no gain, base best |
| UD3 base (+0.7 std, +3.4 wf1) | 4.0 | | | UD3 Flex is ~0 ROI: not a candidate; pdist3 +5.5 / +8.4 (+0.20 [0.0,+0.37] std) weak |
| PP5 any side mix (regular lines) | 5U0O +8.3 (almost all unders anyway); 4U1O -14.7 | 5U0O -7.2; base -15.3 | | reject |
Verdict: no side-mix or prop-diversity pattern is robust. Side balance is not a signal; leg outcomes are ~independent (round 1), so forcing a mix just shrinks the pool. Only mild positive: UD3/UD4 pdist3 (+0.2..+0.4 u/day, CIs touch 0) - low priority shadow.

### Overall verdicts
| idea | verdict |
|---|---|
| UD4 2U+2O walk-forward | REJECT (OOS -4..-14% vs base ~+2..+10; DD 2x) |
| soft team/game penalty | REJECT as DD tool; UD4 hard dgame=4 SHADOW (DD 31->29 std, 28->17 wf1, not significant) |
| overlap-enforced UD4+UD2 portfolio | not better than UD2x3 alone; true ROI +16..18 std / +7 wf1 |
| UD2x3 alone | best risk profile: +18.9 std, +21.9 wf1 [CI -9,+54], 36% losing days, run 5, DD 27.5 -> SHADOW (keep) |
| PP5 in any composition | REJECT for now (wf1 -13..-15%); round-1 +11.5% was in-sample |
| side mix / prop diversity | REJECT / neutral |
### Next
1. Out-of-sample check of UD2x3 on a rolling basis (roll pool) and by prop bucket - it is the only structure with positive wf1; 2. why base UD4 collapses in roll pool (+0..+2%) - bucket qualification drift: try shrinkage / minimum N higher / requiring both-seasons only after 26/27 has 60 days; 3. cap on exposure via hard dgame=4 on UD2/UD4 with wf1+roll; 4. hit_rate_est leakage audit (is it computed only from data before the game date?); 5. re-qualify PP on regular lines with side-split (Under only) in roll pool.


## 2026-12-22 (Bogota) - entry 3: composition round 3 (payout-aware fill sort in the roll pool, exposure caps, composition rules, live caps per app)
Engine: nba/research_composition3.py (= composition2 + fill sort key sk in {hre, ev=hre*MM, sr=score_roi, rf=roi_floor}, power-2 handling, drought metric, multi-config shared portfolios). Results are written to nba_research.x_composition_res (columns run, pm, t, rk, nm, rule, spd, roi, roi_lo/hi, r26, r27, lose, runlen, dd, drought, worst, units, du, du_lo, du_hi); runs: sortUDroll, sortUDws, sortPP, sortSX, capUD2/43/46, compUD2/43/46, liveUD, livePP, liveSX. Qualification is unchanged from round 2 (bucket = side/prop/line_type, rank-in-bucket by hre <= RK, avg v >= T); ONLY the order in which the qualified pool is consumed to fill slips changes. Protocol identical: roll = expanding window, buckets re-qualified each month on data BEFORE that month, tested 2026-01..2026-12-16 (~148 days, truly out-of-sample for the qualification; r26 = 2026-01..06, r27 = 2026-07..12). Sort grid: T .52/.535/.54/.55/.56 x RK 3/4/5/6/7 = 25 cells per structure (UD2 Power x3, UD4 Flex x3, UD4 Flex x6). 90% day-bootstrap CIs. Same caveats as round 2: score_roi / roi_floor / hit_rate_est are stored legs_graded values (not re-checked for look-ahead); PP = regular lines only; Sleeper/Fliff = PROXY (UD regular legs priced with the PP table, payouts unconfirmed), Betr has no legs_graded data.

### 1. Hypothesis CONFIRMED: hre-sorted fill is what collapses out-of-sample; payout-aware fill survives roll
Average over the 25 roll cells per structure (dROI = gain vs hre sort in the same cell; "pos" = cells with ROI>0; "both" = cells positive in BOTH 2026-H1 and 2026-H2; dU/day>0 and CI>0 counts are vs hre sort)
| structure | sort | avg ROI | dROI vs hre | cells ROI>0 | both halves >0 | avg DD u | losing days % | dU/day>0 cells | dU/day CI>0 cells |
|---|---|---|---|---|---|---|---|---|---|
| UD2 Power x3 | hre (current) | -1.8 | - | 10/25 | 6 | 50 | 50 | - | - |
| UD2 Power x3 | ev | +9.4 | +11.3 | 23/25 | 10 | 44 | 46 | 25/25 | 5 |
| UD2 Power x3 | rf | +8.7 | +10.5 | 24/25 | 10 | 48 | 46 | 24/25 | 7 |
| UD2 Power x3 | **sr** | **+10.8** | **+12.6** | 23/25 | **14** | **35** | **42** | 23/25 | 7 |
| UD4 Flex x3 | hre | +2.5 | - | 18/25 | 7 | 42 | 64 | - | - |
| UD4 Flex x3 | ev | +11.3 | +8.8 | 25/25 | 14 | 43 | 61 | 22/25 | 5 |
| UD4 Flex x3 | rf | +13.9 | +11.4 | 25/25 | 17 | 38 | 60 | 25/25 | 6 |
| UD4 Flex x3 | **sr** | **+14.3** | **+11.7** | 25/25 | 13 | **34** | 57 | 24/25 | 7 |
| UD4 Flex x6 | hre | +0.2 | - | 14/25 | 7 | 71 | 61 | - | - |
| UD4 Flex x6 | ev | +6.0 | +5.8 | 20/25 | 13 | 69 | 58 | 23/25 | 6 |
| UD4 Flex x6 | rf | +7.6 | +7.4 | 22/25 | 18 | 62 | 58 | 23/25 | 11 |
| UD4 Flex x6 | **sr** | **+9.3** | **+9.1** | 22/25 | 13 | **52** | 57 | 24/25 | 10 |
Same hypothesis in the other pools (avg over 15-16 cells, T .52-.56 / RK 3-7 subsets): wf1 (qualify 25/26, test 26/27) dROI vs hre: UD2 sr +9.9 (ev/rf -0.6), UD4x3 sr +17.4 (ev +6.5, rf +6.4), UD4x6 sr +6.7 (ev +4.2, rf +4.8). std (in-sample, both seasons): sort barely matters (dROI -0.2..+4.0) - this is exactly why the effect was invisible in rounds 1-2: in std the bucket qualification already used the same outcomes, so hre order looks fine; out-of-sample it ignores MM and loses. Plausible mechanism (not separately verified): hre-order favours lower_payout lines (avg MM .95, 65% of UD legs) over higher_payout (avg MM 1.28), so Flex/Power payout multiples shrink; sr/rf/ev add that back.
Verdict: score_roi (sr) is the best fill sort for UD (lowest DD and losing days in all 3 structures, best "both halves positive" for UD2; rf close on UD4); ev third. Per-cell significance is modest (CIs on dU/day exclude 0 in 5-11 of 25 cells) but the sign is positive in 22-25 of 25 cells for every structure and sort, so the direction is robust even though a single cell is noise (+-16pt ROI SE on 148 days).
PP (MM=1 so ev == hre; only sr/rf can differ; roll, 16 cells): PP5x3 hre/ev +4.5 -> rf +6.8 / sr +7.6 (both halves >0: 11/16 for sr vs 7/16); PP5x6 +3.1 -> rf +4.5 / sr +5.7 (DD 94 -> 74); PP4x4 +0.3 -> sr +4.9 (DD 93 -> 62, both halves 10/16 vs 2/16). Directionally same (sr helps, du>0 in 11-12/16) but no cell CI>0 for PP5.
Sleeper/Fliff PROXY roll: SX5Fx3 hre -6.4 -> sr +2.5 (both halves 4/16), SX4Fx4 -4.9 -> -2.3, SX3Px3 -9.7 -> -8.3 (H2 negative in nearly all cells). Not tradeable even with sr until real payouts exist.

### 2. Hard exposure caps on the surviving sort (sr), roll pool, 6 cells (T .535/.55 x RK 3/4/5); values = avg over cells; base = sr, no cap
| struct | rule | spd | ROI (base) | DD (base) | lose% | run (base) | drought d (base) | dU/day | cells dU>0 / CI>0 / CI<0 | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| UD2x3 | dgame 3 | 3.0 | 13.7 (12.2) | 31 (33) | 41 | 7 (7) | 52 (62) | +0.05 | 6/1/0 | tiny help, noise |
| UD2x3 | dgame 4/5/6, dteam 3/4, gamecap 2 | 3.0 | = base | = | = | = | = | 0.00 | caps never bind (2-leg slips) | inert |
| UD2x3 | dteam 2 (also dgame4+dteam2) | 3.0 | 8.0 (12.2) | 39 (33) | 44 | 7 | 80 (62) | -0.12 | 0/0/3 | REJECT (loses units, T.55 RK5 CI [-0.21,-0.05]) |
| UD4x3 | dgame 3/4/5/6, dteam 3/4 | 2.9 | 18.1-18.8 (18.6) | 24-25 (24) | 56-57 | 6 | 50-57 (56) | -0.02..0 | 0-3/0/0 | inert/neutral |
| UD4x3 | dteam 2, dgame4+dteam2 | 2.9 | 13.2 (18.6) | 31 (24) | 59 | 7.2 (6) | 69 (56) | -0.17 | 0/0/1 | REJECT |
| UD4x6 | dgame 3 | 4.7 | 17.2 (12.7) | 31 (41) | 56.8 (56) | 7.5 (6.3) | 38 (63) | +0.08 [CI spans 0] | 5/0/0 | SHADOW (DD -24%, drought -40%) |
| UD4x6 | dgame 4 / 5 / 6 | 5.2 / 5.4 / 5.5 | 12.8 / 13.4 / 12.6 | 38 / 40 / 44 | 55 / 54 / 55 | 5.5 | 61 / 72 / 78 | -0.06 / 0.00 / -0.03 | 2-3/0/0 | neutral |
| UD4x6 | dteam 2 / 3 / 4, teamcap 2 | 4.8-5.7 | 11.7-12.4 | 43-47 | 55-57 | 6-6.7 | 64-72 | -0.13..-0.03 | 2-3/0/0-1 | REJECT (DD worse) |
At the single T.55 RK4 cell (liveUD): UD4x6 dgame 6 / 5 / 4 / 3 -> ROI +20.0 / +21.0 / +19.0 / +23.6 vs +16.2 base, DD 28 / 23 / 26 / 24 vs 29, dU/day +0.18 [+0.01,+0.37] / +0.22 [-0.01,+0.45] / +0.06 / +0.15 (dgame 6 CI > 0 but 1 cell of 6 - post-hoc).
Verdict: for UD the sr sort already diversifies enough that hard caps rarely bind; only UD4x6 benefits (dgame<=5 or 3). Team-exposure cap 2 per day hurts everywhere. Do NOT use dteam<=2 for UD.

### 3. Composition rules on sr (roll, 6 cells, avg; base ROI / DD in the dROI cols)
| struct | rule | spd | ROI (base) | H1 / H2 | DD (base) | lose% | dU/day | dU>0 / CI>0 / CI<0 | verdict |
|---|---|---|---|---|---|---|---|---|---|
| UD4x6 | pdist 4 (all props distinct) | 5.6 | 15.9 (12.7) | 15.4 / 16.2 | 33 (41) | 52 | +0.13 | 4/0/0 | SHADOW (best of the lot, no cell CI>0) |
| UD4x6 | pdist 3 / pdist 3 + dgame4 | 5.7 / 5.2 | 13.3 / 13.4 | 10.2 / 19.6 ; 10.2 / 20.8 | 42 / 33 (41) | 56 | +0.02 / -0.04 | 4/0/0 | neutral |
| UD4x3 | pdist 4 / 3 / 2 | 2.9 | 21.7 / 18.5 / 19.4 (18.6) | 15.6 / 9.2 / 13.5 | 23 / 29 / 24 (24) | 55-56 | +0.05 / -0.02 / +0.02 | 4/0/0 ; 1/0/0 ; 3/1/0 | neutral |
| UD2x3 | pdist 2 | 3.0 | 8.1 (12.2) | 2.8 / 17.7 | 33 | 42.6 | -0.12 | 0/0/0 | REJECT |
| UD4 x3/x6 | max 2 under + 2 over (2U2O) | 2.7 / 5.1 | 0.0 / -2.8 (18.6 / 12.7) | -3.9 / -4.1 | 47 / 66 | 63 / 62 | -0.56 / -0.86 | 0/0/3 ; 0/0/4 | REJECT (confirms round 2, now on sr) |
| UD4 x3/x6 | max 1 under (>=3 overs) | 2.8 / 5.1 | -6.8 / -7.3 | | 73 / 111 | 66 / 65 | -0.73 / -1.05 | 0/0/4 | REJECT |
| UD4 x3/x6 | max 2 under / max 3 under | | +1.6 / -1.2 ; +13.8 / +12.3 | | 47 / 67 ; 20 / 32 | 62 ; 59 / 56 | -0.52 / -0.78 ; -0.17 / -0.08 | | REJECT / neutral |
| UD4 x3/x6 | no overs (maxo 0) / maxo 1 / maxo 2-3 | | 15.9 / 14.7 / 17.7-18.0 ; 11.8 / 12.3 / 11.8 | | 22-28 ; 40-42 | | -0.12..-0.02 ; -0.09..-0.04 | 0/0/0-2 | neutral (side limits only shrink the pool) |
| UD2x3 | maxo 0 / maxo 1 / maxu 1 | 3.0 | 6.6 / 10.0 / 9.7 (12.2) | | 35-37 (33) | 42-45 | -0.17 / -0.07 / -0.08 | 0-2/0/0-1 | REJECT |
Verdict: any rule that forces a side mix is negative out-of-sample (re-confirmed on the better sort). Prop diversity pdist4 on UD4 Flex is the only mildly positive composition rule (ROI +3.2pt on x6 and +3.1pt on x3, DD -8u on x6 / -1u on x3, losing days -4pt on x6) but with dU/day CIs spanning 0 in all 6 cells: shadow only, not adopt.

### 4. Live exposure caps per app, honest roll numbers (sr sort; T/RK shown; ~145 days; units = 1u per slip; "drought" = longest stretch of days without a new equity high; "worst day" in u)
Honest = the roll grid average (all T/RK cells, nothing picked); "cell" = the specific cell used for the cap analysis (T.55 RK4/5 - picked AFTER seeing roll results, so treat as optimistic by ~+5-8pt).
| app | structure + cap | slips/day | ROI [90% CI] | H1 / H2 2026 | lose% days | longest losing run | max DD u | drought d | worst day u | grid-avg ROI (honest) | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| UD | UD4 Flex x3, sr, T.55 RK4, no cap | 2.9 | +24.7 [+6,+45] | +26.5 / +21.0 | 53 | 5 | 18 | 21 | -3 | +14.3 | ADOPT as primary UD structure |
| UD | UD4 Flex x3, sr, T.55 RK5 | 2.9 | +18.6 [-1,+38] | +19.0 / +17.7 | 56 | 6 | 18 | 25 | -3 | | same, neighbour cell |
| UD | UD2 Power x3, sr, T.55 RK5 / RK4 | 3.0 | +18.9 [+2,+37] / +14.8 [-2,+31] | +14.4 / +27.0 ; +4.7 / +32.9 | 41 / 43 | 7 / 7 | 27 / 27 | 29 / 67 | -3 | +10.8 | ADOPT (lowest frustration: 41-43% losing days) |
| UD | UD4 Flex x6, sr, T.55 RK4, dgame<=5 | 5.4 | +21.0 [+5,+37] | +25.4 / +10.6 | 51 | 5 | 23 | 29 | -6 | +9.3 (no cap) | SHADOW (cap helps in 1 cell set; base +16.2 [+1,+33], DD 29, 52%) |
| UD | UD2x3 > UD4x3 shared (<=1 shared player, player cap 2) | 5.7 | +15.1 [+2,+30] | +13.3 / +18.6 | 53 | 6 | 29 | 50 | -6 | | SHADOW (more units, +128u, but ROI/slip lower than UD4x3 alone) |
| UD | UD2x3 > UD4x6 shared | 8.0 | +15.3 [+3,+28] | +15.3 / +15.4 | 49 | 6 | 54 | 78 | -9 | | SHADOW (units +183 but DD 54; every dgame cap lowers units: -0.19..-0.56 u/day) |
| UD | any app-wide dteam <= 2 | | -4..-6pt ROI | | | | | | | | REJECT |
| PP (regular lines) | PP5 Flex x3, sr, T.54 RK4 / T.55 RK4, no cap | 3.0 / 2.9 | +21.5 [-1,+47] / +18.8 [-3,+42] | +19.3 / +26.2 ; +14.8 / +27.2 | 75 / 73 | 9 / 16 | 41 / 36 | 66 / 64 | -3 | +7.6 | SHADOW (positive both halves but 73-75% losing days, CI spans 0) |
| PP | PP5 Flex x6, sr, T.55 RK4 | 5.7 | +16.3 [-2,+35] | +12.7 / +23.8 | 63 | 7 | 60 | 95 | -6 | +5.7 | SHADOW; caps do not help (dgame 3-6 -> -0.07..-0.55 u/day) |
| PP | PP4 Flex x4, sr, T.55 RK4 no cap / dgame4+dteam3 | 3.9 / 3.7 | +10.7 [-7,+27] / +14.3 [-1,+29] | +3.1 / +25.0 ; +6.1 / +30.4 | 61 / 58 | 7 / 10 | 65 / 40 | 120 / 99 | -4 | +4.9 | SHADOW only the capped version (DD -38%, dU/day +0.12 [-0.10,+0.35]) |
| SL / FL (PROXY) | SX5 Flex x3, sr, T.55 RK4 | 2.7 | +3.8 [-15,+25] | +13.2 / -25.2 | 75 | 11 | 31 | 93 | -3 | +2.5 | REJECT (H2 negative) |
| SL / FL (PROXY) | SX4 Flex x4 / SX3 Power x3, sr, T.55 RK4 (dteam3 / dgame3 caps lift ROI to +6.1 / +7.7 but H2 stays -16..-18) | 3.7 / 3.0 | +1.8 / +3.8 | +9.7 / -18.8 ; +13.7 / -16.8 | 65 / 61 | 11 / 6 | 47 / 41 | 104 / 57 | -4 / -3 | -2.3 / -8.3 | REJECT until real payouts are confirmed |
| Betr | - | - | no legs_graded data | | | | | | | | no result |
Recommended live exposure rules per app (all honest, roll-validated):
- UD: fill order = score_roi (sr), NOT hit_rate_est. Keep existing: 1 leg per team per slip, player cap 2/day, <=1 shared player between slips. Add NO team-exposure cap (dteam<=2 costs units). Optional DD cap only on 4-pick x6: <=5 slips touching the same game/day (shadow). UD2x3 and UD4x3 need no daily game cap (it never binds). Side-mix and prop-mix rules: do not use (pdist4 on 4-pick is shadow only).
- PP: sr order, regular lines only; PP5x3 is the only roll-positive-in-both-halves shape but at 73-75% losing days it is a volume/EV play, not a low-frustration one; if used, cap total game exposure at <=4 slips/game for PP4x4 (shadow); do not add team caps to PP5x6.
- SL/FL: keep OFF until payout table is confirmed (proxy H2 is negative). Betr: nothing to test.

### Overall verdicts (roll honest numbers first)
| idea | roll (honest) result | verdict |
|---|---|---|
| fill sort hre -> sr (UD2x3 / UD4x3 / UD4x6) | avg ROI +10.8 / +14.3 / +9.3 vs -1.8 / +2.5 / +0.2; DD -30 / -19 / -27%; positive dU/day in 22-25 of 25 cells | ADOPT sr (rf second, ev third) |
| fill sort for PP5x3 / PP5x6 / PP4x4 | +7.6 / +5.7 / +4.9 vs +4.5 / +3.1 / +0.3, DD -18..-33% | SHADOW |
| fill sort for Sleeper/Fliff proxy | -2.3..+2.5 vs -4.9..-9.7, H2 negative | REJECT |
| hard dgame/dteam caps on UD sr | inert on UD2/UD4x3; UD4x6 dgame<=3-5: DD -24%, drought -40%, ROI +4pt (CI spans 0); dteam<=2 negative | SHADOW dgame cap on UD4x6 only |
| side-mix rules (2U2O, max under, no overs) | -14..-20pt ROI, DD up to 2.7x | REJECT |
| pdist 4 on UD4 Flex | ROI +3pt, DD -8u (x6), CIs span 0 | SHADOW (low priority) |
### Next
1. Re-run qualification itself with the payout-aware rank (rank-within-bucket by sr/ev instead of hre, and a T on v already covers MM) - the fill-sort gain suggests the bucket rank cut (RK) is also mis-ordered. 2. hit_rate_est / score_roi look-ahead audit (stored values) - blocks calling any roll number final. 3. UD4x3 sr with the structure agent's ev + tertile stake in the roll pool. 4. dgame cap for UD4x6 as a rank penalty on sr (soft) rather than hard. 5. Re-run the sort comparison for Sleeper/Fliff once real multipliers are mapped.
