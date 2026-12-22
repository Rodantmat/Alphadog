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


## 2026-12-22 (Bogota) - entry 4: composition round 4 (rank-key inside qualification, EXACT live-builder simulation, soft dgame / tertile stake, day-level diversification, as-deployed table)
Engine: nba/research_composition4.py (MODE t1|t2|t3|t4|t6); results nba_research.x_composition4_res (runs c4t1* rank grid, c4t2 live sim, c4t3 soft/tertile, c4t4 components, c4t6 order test) and nba_research.x_composition4_daily (daily series: live|, liveV|, c|, cV|, o|, oV|). Two roll flavours, both strictly out-of-sample (buckets re-qualified each month on data BEFORE the month, tested 2026-01..12-16, ~149 days): ROLL = expanding window, seasons combined (round-3 definition); ROLLBOTH = LIVE-FAITHFUL (from 2026-07 a bucket must have v>=T in BOTH 25/26 and 2026-27-to-date with N2>=15; before July combined; this is what nba/final_slips_build.py does, "positive in both seasons"). Live logic replicated: rank AND sort by score_roi, ties (hre, pid), greedy, 1 leg/team/slip, player cap 2/day, <=1 shared player across ALL slips of the app (UD2 first, then UD4 in the leftovers), PP/SL shadow. Void model (legs_graded has no void flag, so ASSUMED): each leg voids independently with p=3.5%; slip is re-priced as the smaller slip (UD Flex4->Flex3 table, 2 legs left -> Power 3.5x, <=1 leg left -> stake refunded); "void-adjusted" numbers are the exact expectation over all void patterns; MC (40 draws) agrees within 1 pt ROI. PP = regular lines; SL/FL = PROXY (UD regular legs, PP table), Betr no data. CIs = 90% day bootstrap.

### 1. Re-rank buckets by sr / ev INSIDE qualification (rank key / fill sort). Mean over 25 cells (T .52-.56 x RK 3-7); "pos" = cells ROI>0; "both" = cells positive in 2026-H1 AND H2
| structure | pool | hre/hre (old) | hre/sr (round-3) | sr/sr (live now) | ev/sr | ev/ev | rf/sr | sr/ev |
|---|---|---|---|---|---|---|---|---|
| UD2x3 ROI | roll | -3.3 (pos 9) | +10.5 | +13.5 | +13.7 | +10.7 | +13.2 | +15.7 |
| UD2x3 ROI | rollboth | -6.0 | -1.8 | +0.1 | +0.4 | +2.1 | +1.1 | +3.6 |
| UD4x3 ROI | roll | +1.0 | +14.3 | +17.7 | **+18.1** | +12.5 | +16.6 | +16.6 |
| UD4x3 ROI | rollboth | -2.0 | +4.7 | +5.4 | **+6.8** | +4.2 | +5.5 | +4.1 |
| UD4x6 ROI | roll | +0.1 | +9.1 | +9.9 | **+14.0** | +10.4 | +12.2 | +9.3 |
| UD4x6 ROI | rollboth | -2.6 | +4.5 | +1.1 | **+4.4** | +2.6 | +2.6 | -0.9 |
Avg max DD (u), roll: UD2 hre/hre 50 -> sr/sr 44 / ev/sr 39; UD4x3 45 -> 34 / 32; UD4x6 76 -> 57 / 44. Cells positive in both halves (roll): UD2 3 -> 12 (sr/sr), 10 (ev/sr), 19 (sr/ev); UD4x3 7 -> 17 / 17; UD4x6 5 -> 13 / 15. Cells ROI>0: UD4x3 sr/sr 24/25, ev/sr 25/25.
Verdict: (a) the round-3 finding is confirmed on the exact live qualification: payout-aware ranking/sorting is worth +10..+17 pts ROI vs hre in roll, and the live key (sr/sr) already captures most of it. (b) Moving only the bucket RANK to ev=hre*MM while keeping sr as fill sort is the best or second best of all 8 combos in 5 of 6 structure/pool cases (exception: UD2 in rollboth, where sr/ev leads; +0.2..+4.1 pts over sr/sr in roll, +0.3..+3.3 in rollboth, DD -2..-13u, no structure worse); per-cell paired CIs vs old hre/hre exclude 0 in 14-16 of 25 cells (UD2 15, UD4x3 14, UD4x6 16), but the ev/sr vs sr/sr difference itself was not tested for significance -> SHADOW (rank=ev, sort=sr), not adopt. rf and sr/ev are not better.
(c) BIG CAVEAT: the live-faithful qualification (ROLLBOTH, "positive in both seasons") is 5-13 pts WORSE out-of-sample than the plain expanding window for every combination (UD4x3 sr/sr +5.4 vs +17.7, UD2 +0.1 vs +13.5, UD4x6 +1.1 vs +9.9). The gain in ROLL comes mostly from 2026-H2 (+36..+45% in cells) which ROLLBOTH loses by (1) needing >=15 days of 2026-27 per bucket (empty early July) and (2) discarding buckets that are good over the whole history but slightly negative in the new season. The both-seasons gate is an in-sample owner rule; walk-forward it does not help.

### 2. EXACT live builder, day by day (T.54: UD2 Power x3 RK5 then UD4 Flex x3 RK3, sr rank+sort, overlap-aware; PP5 Flex x3 T.55 RK5; SL5 proxy). Det = no voids; "void-adj" = 3.5%/leg downgrade, exact expectation
| app / set | pool | slips/day | ROI det [90% CI] | ROI void-adj | 25/26 (H1) | 26/27 (H2) | lose% days | longest losing run | max DD u | drought d | units |
|---|---|---|---|---|---|---|---|---|---|---|---|
| UD2 > UD4 as deployed (shared) | roll | 5.9 | +4.2 [-6,+15] | +3.5 [-6,+14] | -6.7 | +24.7 | 52 | 7 | 79 | 118 | +37 |
| UD2 > UD4 as deployed | rollboth | 5.4 | -5.6 [-16,+6] | -5.4 [-15,+4] | -6.7 | -0.9 | 58 | 10 | 79 | 112 | -40 |
| UD2 > UD4 as deployed | std (in-sample) | 4.0 | +16.6 | | +13.0 | +30.8 | 53 | 7 | 36 | 107 | +142 |
|  - component UD2 inside shared | roll | 3.0 | +11.9 | | -2.0 | +36.6 | 48 | 7 | 51 | 70 | +53 |
|  - component UD4x3 inside shared | roll | 2.9 | **-3.9** [-18,+11] | | -11.4 | +11.1 | 64 | 11 | 60 | 109 | -17 |
| UD2x3 alone | roll / rollboth | 3.0 | +11.9 [-4,+28] / -0.2 [-16,+16] | +11.1 / -0.2 | -2.0 | +36.6 / +4.7 | 48 / 54 | 7 / 10 | 51 | 70 | +53 / -1 |
| UD4x3 alone | roll / rollboth | 2.9 / 2.7 | **+20.2 [+3,+38]** / +7.6 [-11,+25] | +17.8 / +5.9 | +6.9 | +44.9 / +10.5 | 59 / 67 | 7 / 11 | 38 | 75 | +88 / +26 |
| UD4x3 first, then UD2 (reordered) | roll / rollboth | 5.9 / 5.6 | +5.5 [-4,+16] / +0.2 [-10,+11] | +4.6 / -0.3 | +2.4 | +11.0 / -7.3 | 49 / 50 | 4 / 10 | 34 / 39 | 68 | +48 / +2 |
|  - component UD2 left over after UD4 | roll | 3.0 | **-9.0** [-20,+3] | | -2.1 | -21.1 | 48 | 6 | 71 | 112 | -40 |
| PP5 Flex x3 T.55 RK5 (SHADOW) | roll / rollboth / std | 2.9 / 2.7 / 2.7 | +3.8 [-17,+26] / +8.9 [-14,+33] / +5.7 | +3.2 / +8.0 | -5.5 | +23.0 / +72.1 | 77 / 71 / 73 | 14 / 14 / 18 | 62 / 51 / 50 | 129 / 113 / 186 | +16 / +30 / +30 |
| SL5 = FL5 proxy Flex x3 T.55 RK5 (SHADOW, identical legs) | roll / rollboth | 2.7 / 2.8 | -1.6 [-21,+18] / -6.2 [-27,+17] | -2.5 / -6.8 | -7.6 | +18.6 / +30.9 | 77 / 79 | 19 / 19 | 67 | 112 / 81 | -6 / -18 |
| Betr | - | none | | | | | | | | | no data |
Neighbour grid of the deployed pair (T in .52-.56, UD2 RK 4-6, UD4 RK 3-5 = 45 cells): ROLL ROI ranges -4.8..+24.2 (T.52: +5..+24, T.535-.54: +3.4..+10.1, T.55: -4.8..+6.5, T.56: +9..+18); ROLLBOTH -12.1..+1.0 (never above +1). The deployed cell T.54 UD2 RK5 / UD4 RK3 sits at the weak end (+4.2 roll). Old hre-rank/sort at the same cell: roll +7.0 (r26 +1.8, DD 48), rollboth +1.4 -> at this cell sr is NOT better than hre for the pair (cells differ; the avg gains in section 1 hold across 25 cells but not at this one).
Findings: (1) Stacking UD2 before UD4 under the share<=1 / cap-2 rule starves UD4: UD2 takes the 6 best players, UD4x3 inside falls from +20.2 to -3.9 (roll). Units: UD4x3 alone +88u vs UD2>UD4 pair +37u; UD2 adds negative marginal value (-51u). Reordering UD4 first: UD4x3 keeps +20.2 (+88u) but UD2 left-overs are -9.0 (-40u); the pair is +48u. So the best UD set is UD4x3 ALONE (or UD2 alone for low frustration: 48% losing days, run 7, but H1 -2.0%). (2) The deployed pair is a weak bet: +3.5% void-adjusted, CI [-6,+14], 52% losing days, DD 74, drought 128 days of ~149 (almost no new equity high for 4 months). (3) Void downgrade (3.5%/leg) costs only -0.6 to -2.4 pts ROI per structure (UD4 -2.4, UD2 -0.8, PP -0.6); not a driver.

### 3. Soft dgame penalty (UD4x6) and tertile stake, ROLL / ROLLBOTH (sr key; UD4x6 cells T .535/.55 x RK 3-5 + .54/4 = 11 cells; adj = sr - lg*games_exposure, lg in sr points (sr sd ~25); tertile = expanding thresholds of slip mean sr/ev from earlier days, stakes low/mid/high tertile)
| rule | roll dROI (base +4.9) | roll DD (base 63.5) | roll dU/day [cells >0 / CI>0 / CI<0] | rollboth dROI (base +0.8) | rollboth DD (61.3) | rollboth dU/day [>0/CI>0/CI<0] | verdict |
|---|---|---|---|---|---|---|---|
| soft lg=1 | +0.4 | 70.7 | +0.02 [5/0/0] | +3.6 | 58.6 | +0.20 [9/4/0] | noise (sign differs by DD) |
| soft lg=2 | +0.1 | 70.5 | +0.00 [4/0/0] | +2.8 | 61.0 | +0.15 [7/2/0] | noise |
| soft lg=3 | -4.9 | 104.7 | -0.29 [3/0/4] | -1.9 | 78.8 | -0.11 [3/2/3] | worse |
| soft lg=5 / 8 / 12 | -1.3 / -1.8 / -3.6 | 80 / 75 / 78 | -0.08 / -0.10 / -0.21 | +1.2 / +1.8 / -1.0 | 68 / 63 / 71 | +0.06 / +0.10 / -0.05 | no |
| soft lg=3 + dteam-style lt=2 | +1.5 | 73.5 | +0.09 [7/0/0] | +3.4 | 62.0 | +0.19 [8/2/0] | no DD relief (DD +10u in roll) |
| hard dgame 3 / 5 | 0.0 / -2.8 | 61.7 / 72.5 | -0.05 / -0.17 | +2.6 / -2.2 | 56.4 / 70.1 | +0.13 [4/3/0] / -0.11 | inconsistent |
| tertile (.5/1/1.5) by ev, UD4x6 | +4.3 | 62.4 | +0.19 [10/1/0] | +1.8 | 58.0 | +0.08 [8/0/0] | weak, positive in both pools |
| tertile (.5/1/1.5) by sr, UD4x6 | +1.9 | 67.5 | +0.08 [6/2/0] | +0.9 | 62.8 | +0.05 | weak |
| tertile (.5/1/1.5) by ev, UD2x3 | +4.8 | 37.2 (43.2) | +0.12 [5/3/0] | +0.3 | 42.4 (47.6) | +0.03 | roll only |
| tertile (.5/1/1.5) by ev, UD4x3 | -1.0 | 43.9 (38.5) | -0.04 | -5.5 | 42.6 | -0.15 [0/0/2] | REJECT |
| REVERSED tertile (1.5/1/.5) by sr, UD4x3 | +2.5 | 34.2 (38.5) | +0.10 [5/0/0] | +4.6 | 42.7 (38.5) | +0.14 [6/1/0] | sign opposite to UD4x6 -> noise |
Verdict: soft dgame penalty REJECT (no sign-stable DD relief; lg=3 is the worst in both pools, runs +5 days). Tertile stake REJECT as a deployed rule: the high-score-tertile-gets-more rule helps UD4x6 (both pools, +2..+4 ROI, 10/10 cells dU>0 in roll, CI>0 in only 1) but hurts UD4x3 in rollboth and the REVERSE rule helps UD4x3 in both pools; sign depends on structure, so it is selection noise. Do not stake by score tertile.

### 4. Day-level diversification (daily PnL, 1u per slip, ~148 days)
Pearson correlation of daily PnL, roll | rollboth: UD2 vs PP5x3 +0.12 | +0.09, vs PP5x6 +0.08 | +0.12, vs PP4x4 +0.09 | +0.13; UD4x3 vs PP5x3 +0.22 | +0.29, PP5x6 +0.21 | +0.34, PP4x4 +0.24 | +0.35; UD4x6 vs PP5x6 +0.19 | +0.35; PP5x3/5x6/4x4 among themselves +0.77..+0.85. UD2 vs UD4x3 (separate runs) +0.51 | +0.43, UD2 vs UD4x6 +0.45 | +0.38, but the pair share players, in the deployed pair UD4|UD2 vs UD2 is +0.01 (shared rule forces different players, which is exactly why UD4 inside is worse). P(UD loses | PP loses): UD2 given PP5x3 55%, UD4x3 vs PP 60-65%, PP5x3 vs PP5x6 95/82% -> PP configs are one bet; UD2 vs PP is the only low-correlation pair.
Portfolio search (UD option in {UD2, UD4x3, UD4x6, deployed, UD4>UD2} x weight {1,2} x PP5x3/PP5x6/PP4x4 weights {0,1,2}); selection on 2026-H1 (ROI>=3, min drought, then min DD), evaluation on 2026-H2 (true holdout of the portfolio choice):
| pool | chosen on H1 | H1 ROI / drought / DD | H2 ROI / drought / DD / lose% | note |
|---|---|---|---|---|
| roll | PP5x6 alone | +11.4 / 59d / 80u | +9.9 / 18d / 27u / 64% | 1 PP config, high lose% |
| roll | UD4x6 (w1) + PP5x6 (w1) | +7.4 / 59d / 126u | +16.9 / 17d / 38u / 49% | UD+PP drawdowns overlap in H1 (DD 126 > either alone 54/80) |
| roll | UD4x3>UD2 (w2) + PP5x6 | +5.3 / 59d / 132u | +10.7 / 33d / 59u / 43% | |
| rollboth | PP5x6 alone | +11.4 / 59d / 80u | +54.7 / 12d / 6u | only 32 H2 days |
| rollboth | UD4x6 + PP5x6 | +7.4 / 59d / 126u | +29.7 / 15d / 12u / 58% | |
Full-period best low-drought mixes (in-sample, ROI>=8): UD4x6 + PP5x6 equal weight: ROI +10.5, drought 59d, DD 126u, lose 53%, run 7 (roll); UD alone: drought 70-118d. Verdict: UD and PP daily PnL are weakly correlated (+0.1..+0.35) but the portfolio does NOT cut losing runs or max DD in units (DD adds up: 126u for UD4x6+PP5x6 vs 54/80 alone; the H1 2026 slump hit both), it cuts the drought only from 111-137d (UD4x6 / UD2>UD4 / PP5x3 alone) to ~59d because PP5x6 (drought 65d) carries the equity. Best "low drought" shape by H1-selection that also held in H2 = PP5x6 (+ optionally UD4x6): this rests on PP, whose own CI is [-7,+30] and whose rollboth H2 (+54%) is 32 days. SHADOW only.

### 5. AS-DEPLOYED expected performance per app (void-adjusted, 90% day-bootstrap CIs, 90-day horizon block bootstrap with 5-day blocks; ROLL first, ROLLBOTH = live-faithful second)
| app | set (as deployed) | pool | slips/day | ROI [90% CI] | units/day [CI] | losing days % [CI] | longest run (hist) / p90 in 90d | max DD hist / 90d p50, p90 (u) | P(profit over 90 d) / median / p5 (u) |
|---|---|---|---|---|---|---|---|---|---|
| UD | UD2x3 > UD4x3 (v3.1) | roll | 5.9 | +3.5 [-6,+14] | +0.21 [-0.36,+0.80] | 52 [45,58] | 7 / 8 | 74 / 39, 71 | 58% / +8 / -60 |
| UD | UD2x3 > UD4x3 (v3.1) | rollboth | 5.4 | -5.4 [-15,+4] | -0.29 [-0.83,+0.23] | 57 [50,64] | 10 / 11 | 74 / 55, 95 | 23% / -29 / -94 |
| UD | RECOMMENDED alt: UD4x3 alone | roll | 3.0 | +17.8 [+2,+34] | +0.53 [+0.06,+1.01] | 59 [52,66] | 7 / 10 | 37 / 19, 31 | 92% / +42 / -7 |
| UD | UD4x3 alone | rollboth | 2.7 | +5.9 [-10,+23] | +0.16 [-0.27,+0.61] | 67 [61,74] | 11 / 14 | 37 / 24, 41 | 71% / +16 / -29 |
| UD | alt: UD2x3 alone (lowest frustration) | roll | 3.0 | +11.1 [-3,+26] | +0.33 [-0.09,+0.78] | 48 [42,55] | 7 / 10 | 48 / 26, 46 | 72% / +20 / -32 |
| UD | UD2x3 alone | rollboth | 3.0 | -0.2 [-14,+15] | -0.01 [-0.42,+0.46] | 54 [47,61] | 10 / 12 | 48 / 37, 64 | 48% / -2 / -59 |
| PP (SHADOW) | PP5 Flex x3 T.55 RK5 regular | roll | 2.9 | +3.2 [-15,+24] | +0.09 [-0.46,+0.71] | 77 [71,82] | 14 / 19 | 59 / 37, 62 | 55% / +5 / -56 |
| PP (SHADOW) | PP5 Flex x3 | rollboth | 2.7 | +8.0 [-14,+30] | +0.22 [-0.37,+0.82] | 71 [63,78] | 14 / 18 | 49 / 33, 59 | 53% / +3 / -52 |
| Sleeper (SHADOW, proxy payouts) | SL5 Flex x3 | roll / rollboth | 2.7 / 2.8 | -2.5 [-20,+17] / -6.8 [-25,+16] | -0.07 / -0.19 | 77 / 79 | 19 / 19 | 66 / 66 | 40% / 24% |
| Fliff (SHADOW, proxy) | FL5 = SL5 legs | same | | same | | | | | |
| Betr | none | - | - | no data | | | | | |
Caveats: pool-qualification still uses stored hit_rate_est / score_roi / roi_floor (leak audit open from round 3 / structure agent); ~149 days, ROI SE ~ +-12 pts per structure; void model assumed (3.5% per leg, push/DNP not in legs_graded); roll cells were not selected post hoc except where stated; daily PnL in section 5 is the exact void expectation (smoother than a single realised path, losing-day share +0-1 pt in MC).

### Overall verdicts (roll numbers first)
| idea | roll (honest) | rollboth (live-faithful) | verdict |
|---|---|---|---|
| bucket rank by ev (keep sr sort) vs live sr/sr | UD2 +13.7 vs +13.5, UD4x3 +18.1 vs +17.7, UD4x6 +14.0 vs +9.9; DD -2..-13u | +0.4/+6.8/+4.4 vs +0.1/+5.4/+1.1 | SHADOW rank=ev |
| live qualification "positive in both seasons" | | 5-13 pts below plain expanding window in every structure | owner rule hurts out-of-sample; shadow the expanding-window qualification |
| deployed UD2>UD4 pair (v3.1) | +4.2 (void +3.5), DD 79, 52% lose, drought 118d | -5.6 | NOT adopt as built: UD4 inside the pair is -3.9% |
| UD4x3 alone | +20.2 [+3,+38], +88u, DD 38, 59% lose | +7.6 | ADOPT as primary UD set (drop UD2 or run UD2 in a separate pool) |
| UD4x3 first, UD2 after | +5.5, DD 34, run 4, 49% lose | +0.2 | reject (UD2 leftovers -9%) |
| UD2x3 alone | +11.9, 48% lose, run 7 | -0.2 | SHADOW (frustration play, H1 -2%) |
| soft dgame penalty UD4x6 | dROI -4.9..+0.4, DD +7..+41u | | REJECT |
| tertile stake | UD4x6 +4.3 / UD2 +4.8 / UD4x3 -1.0 | UD4x3 -5.5 | REJECT (sign flips by structure) |
| UD+PP portfolio for low drought | drought 111-129d -> 59d, DD adds (126u) | | SHADOW PP5x6 +/- UD4x6 only |
| PP5x3 as deployed | +3.8, 77% lose, run 14 | +8.9 | keep shadow |
| SL5/FL5 proxy | -1.6 | -6.2 | keep OFF |
### Next
1. Make the UD4 set independent of UD2: rebuild with a UD4x3-only builder (v3.2) and re-simulate; if UD2 is wanted, give it a separate non-overlapping pool slice (e.g. rank 4-8) and test. 2. Replace the "both seasons" gate by expanding-window (or shrinkage) qualification in the live builder as a SHADOW set and track both. 3. Test rank=ev/sort=sr on the full roll for PP5x6 / PP4x4 and on a UD4x3 neighbour grid with paired CI vs sr/sr. 4. Confirm the void rule in UD/PP terms (what actually happens on DNP: refund vs downgrade) from the first graded final_slips rows and replace the assumed 3.5%. 5. Replay-freeze leakage test (still open) before any roll number is called final.


## 2026-12-22 (Bogota) - entry 5: composition round 5 (qualification gate settled on the EXACT v3.5 keys, UD4 volume/slices/companions, UD4-PP correlation + stake-sized portfolios, slips/day vs ROI frontier, Monte Carlo DD/drought)
Engine: nba/research_composition5.py (MODE g1 gates | s2 volume/slices/companions | p3 portfolio/frontier/MC; prints only, no table writes). Runs (workflow nba-research-run.yml, script arg = bare file name): g1 51165505936, p3 default cell 51165515479, s2 pool 51165524810, s2 roll 51165533105, p3 other cells 51166652729 / 51166660208 / 51166670662 / 51166679857. Same walk-forward as round 4 (buckets re-qualified each month on data BEFORE the month, test 2026-01..12-16, 149 days, H1 = 2026-01..06, H2 = 2026-07..). NEW vs round 4: rank key AND fill sort = ev = hre*MM (exactly what builder v3.5 does: its "sr" is hre*MM because the live board score_roi is the unfitted blend); pool modes: roll = pooled n>=60, v>=T over ALL earlier data, no veto (this is identical to the round-4 expanding window; poolnv is numerically identical, dU = 0.000 in every cell); pool = v3.5 = pooled + veto (2026-27 n>=15 and v2<T); rollboth = round-4 "both seasons" gate; std = in-sample. Void model unchanged (3.5%/leg, exact expectation); CIs 90% day bootstrap; MC = 5-day block bootstrap of void-adjusted daily PnL, 4000 paths, 90 and 180 day horizons, 1u per slip. SL/FL = SX5 proxy (UD regular legs, PP Flex table, payouts unconfirmed). Betr: no data.

### 1. Which qualification rule (EXACT v3.5 keys, ev/ev). Mean over 20 cells (T .52/.535/.545/.55/.56 x RK 3-6; PP5 12 cells T>=.54). "bothH" = cells positive in H1 AND H2. dU/day = paired vs roll; cells>0 = cells where the rule beats roll
| structure | roll (pooled, no veto) | pool = v3.5 (veto) | rollboth (both-seasons gate) | std (in-sample, ref) |
|---|---|---|---|---|
| UD4x3 ROI / bothH / DD | +12.7 / 12 / 47 | +10.6 / 10 / 49 (dU -0.06, beats roll 7/20) | +6.2 / 9 / 39 (dU -0.23, 2/20) | +18.8 / 12 / 34 (15 cells) |
| UD2x3 Power | +11.5 / 14 / 38 | +9.1 / 13 / 38 (dU -0.07, 4/20) | +2.1 / 7 / 34 (dU -0.29, 0/20) | +17.4 |
| UD4x6 | +10.4 / 11 / 80 | +8.9 / 11 / 82 (dU -0.09, 7/20) | +3.7 / 9 / 70 (dU -0.41, 3/20) | +18.3 |
| PP5x3 | +13.7 / 7 / 42 | +12.9 / 6 / 45 (dU -0.03, 4/12) | +11.1 / 2 / 34 (dU -0.16, 2/12) | +5.4 |
Exact v3.5 cell UD4x3 T.545 RK4 (ev/ev): roll +10.2 [-8,+30] (H1 +8.7, H2 +13.1, DD 39.6, 66% lose days, run 8, drought 103d, +44u); pool(v3.5) +9.6 [-9,+29] (H1 +8.7, H2 +11.4, DD 41.2, run 8, drought 102d, +41u); rollboth +8.8 (spd 2.6, DD 29, +27u); std +16.9 (spd 1.8). UD2x3 T.54 RK5 area (T.545 RK4 shown): roll +7.6, pool +5.2 (du -0.07 [-0.14,-0.02], the only CI that excludes 0), rollboth -1.3 (H2 -15.3).
VERDICT (task 1): (a) the strict "both seasons" gate (rollboth) is clearly worse out of sample in every structure (-4..-10 pts ROI, beats roll in 0-3 of 20 cells, H2 empty or negative because it needs 15 days of 2026-27 per bucket): do NOT use it. (b) pooled n>=60 v>=T WITHOUT veto is nominally best (4/4 structures) but the v3.5 veto costs only 0.8-2.4 pts ROI and |dU/day| <= 0.09 (daily SD ~6u): statistically a tie. The veto keeps the owner rule "must not be negative in 2026-27" at no measurable honest cost -> KEEP v3.5 pooled + veto as built (qualification rule settled); expose the no-veto variant as shadow only if the owner wants to test it. (c) BIGGER issue found by the exact simulation: the v3.5 keys (ev/ev) are much weaker than the +20% quoted from round 4 (that was sr/sr at T.54 RK3). The honest expectation of the deployed UD4x3 (T.545, RK4) is +9.6% ([-9,+29], H1 +8.7 / H2 +11.4), not +20%. Cell dependence at T.545: RK3 +19.8 (+83u, DD 30), RK4 +9.6 (+41u, DD 41), RK5 +5.2 (+23u, DD 60); T.535 RK4 +6.6, T.555 RK4 +6.3; mean over the five cells +9.5, over 20 cells +10.6 (pool). RK3 vs RK4 not tested paired (single-line trend) -> candidate, not adopted. If the stored score_roi could be used live as the fill sort (round 4: ev/sr +18.1 vs ev/ev +12.5 roll mean for UD4x3) the gain would be +5 pts, but the live board_roi.score_roi is the unfitted blend, so this needs the fitted sr to be computed on the board first.

### 2. UD4: more slips from the pool without dilution (pool = v3.5 qualification; base UD4x3 T.545 RK4: +9.6, +41u, DD 41). ROI [pool] by cell T.535RK4 / T.545RK3 / T.545RK4 / T.545RK5 / T.555RK4 and the 5-cell mean; paired dU/day vs UD4x3 at T.545 RK4 (90% CI)
| variant (share<=1 unless stated) | spd | ROI by cell | mean ROI | units mean (base 40) | DD at T.545RK4 | dU/day vs base [CI] | verdict |
|---|---|---|---|---|---|---|---|
| UD4x3 alone (base) | 2.9 | +6.6 / +19.8 / +9.6 / +5.2 / +6.3 | +9.5 | 40 | 41 | - | primary |
| UD4x4 | 3.8 | +10.5 / +17.5 / +5.5 / +5.7 / +7.3 | +9.3 | 51 | 60 | n/a (ladder +5.5 at RK4: x4 adds -0.1u) | 4 slips = no dilution on average, DD +45% |
| UD4x5 | 4.7 | +9.3 / +13.4 / +3.3 / +2.0 / +5.0 | +6.6 | 39 | 83 | | dilutes |
| UD4x6 | 5.5 | +7.4 / +11.1 / +4.7 / +2.3 / +5.1 | +6.1 | 49 | 95 | -0.02 [-0.43,+0.43] | dilutes, DD x2.3 |
| UD4x8 | 7.0 | +9.5 / +8.1 / +7.2 / +7.5 / +4.9 | +7.4 | 74 | 82 | +0.23 [-0.35,+0.86] | more units, ROI +7, DD 80+, drought 110d |
| UD4x3 player-disjoint (share 0) | 2.9 | +9.0 / +20.3 / +5.2 / +5.0 / +17.8 | +11.5 | 46 | 30 | -0.13 [-0.54,+0.27] | DD -27% at equal ROI; noise on units |
| UD4x4 / x6 player-disjoint | 3.7 / 5.0 | x4 +8.9 / +20.5 / +6.1 / +4.7 / +11.6; x6 +5.3 / +11.5 / +3.1 / +0.2 / +5.7 | +10.4 / +5.2 | | 38 / 62 | | no gain over share<=1 |
| UD4x4 share<=2 (breaks owner rule) | 3.9 | +16.1 / +15.3 / +12.0 / +11.3 / +6.6 | +12.3 | 71 | 40 | +0.19 [-0.21,+0.60] | best consistent volume gain but needs share<=2 -> owner-rule change, info only |
| UD4x6 share<=2 | 5.7 | +12.2 / +12.0 / +6.9 / +4.7 / +7.4 | +8.6 | 58 | 54 | +0.11 | same |
| rank bands: UD4x3[rank1-2] + UD4x3[rank3-4] (disjoint ranks, share<=1) | 5.0 | -1.8 / (n/a) / +14.5 / (n/a) / +7.2 | +6.6 (3 cells) | | 34 | +0.44 [-0.10,+1.01] | one good cell, sign flips across cells: reject |
| same, share 0 | 4.5 | +5.1 / - / +10.7 / - / +5.7 | +7.2 | | 50 | +0.20 | reject |
| even/odd player slices x2+2 / x3+3 (disjoint) | 3.5 / 4.8 | x2 -1.4 / +20.8 / +0.2 / +0.8 / +7.1; x3 -1.0 / +10.2 / +3.9 / +5.3 / -0.8 | +5.5 / +3.5 | | 51 / 54 | -0.27 / -0.09 | reject (halving the pool kills the edge) |
| UD3 Flex x3 companion after UD4x3 (leftover) | 5.8 | +3.7 / +6.8 / +2.9 / +0.4 / +0.6 | +2.9 | 25 | 62 | -0.11 [-0.37,+0.17] | reject; companion alone inside = -2.3 / -2.9 / -7.8 / -6.9% |
| UD3 companion on deeper ranks only (rank 5-6) | 5.5 | negative in all | -4.8 (T.545RK4) | -39u | 110 | -0.54 [-0.81,-0.26] | REJECT (significant loss) |
| UD3x2 / UD3x4 leftover | 4.9 / 6.7 | | +5.8 / +1.3 | | 48 / 71 | 0.00 / -0.19 | no gain |
| UD5 (5F) Flex x3 / x2 companion, leftover or disjoint | 5.5 / 4.7 | | +3.7 / +0.2 (disjoint x2 +6.5) | | 105 / 94 | -0.08 / -0.27 | reject (DD 90-105) |
| UD3x3 FIRST then UD4 (order) | 5.7 | +1.1 / +12.0 / +2.8 / - / +3.2 | +4.8 | | 66 | -0.12 | confirms UD3 takes UD4's players |
| UD2 Power x3 independent pool (separate build) | 3.0 | +7.7 (not cell dependent) | +7.7 | 34 | 37 | -0.05 [-0.60,+0.43] | SHADOW; adds units in a separate pool |
Same conclusions in roll (no-veto) pool: UD4x3 base +3.0 / +18.6 / +10.2 / +5.5 / +6.3; UD4x4 +9.3 / +16.7 / +4.4 / +4.2 / +7.3; UD4x4 share<=2 +20.7 / +13.4 / +11.1 / +11.0 / +6.6; companions again -3..-7 marginal.
Cell-averaged ladders over 3 UD cells (.545/4, .545/3, .555/4), units over 149 days: ns1 +9.8% (+15u), ns2 +15.0 (+42u), ns3 +12.0 (+50u), ns4 +10.2 (+54u), ns6 +6.9 (+53u), ns8 +6.8 (+66u), ns10 +3.6 (+41u). Marginal slips beyond #4 earn ~0..+2%; beyond #8 negative. VERDICT (task 2): UD4x3 stays primary; UD4x4 is the largest slip count with no ROI dilution (average +9.3 vs +9.5, +25% units, DD +45%) and could be run as an optional step; slips 5-8 buy units only at +6..7% and DD x2; no slice/rank-band/companion design beats UD4x3 alone with a CI excluding 0 (deeper-rank companions are significantly negative). The only consistent volume gain needs share<=2 (UD4x4 +12.3 mean over all 5 cells, 4/5 above base) - that is an owner-rule decision, shown for information only.

### 3. UD4 vs PP5 correlation and stake-sized portfolio (pool qualification; daily PnL at 1u per slip; 149 days)
| pair | corr all days (5 PP cells; UD cells vary) | P(PP loses given UD loses) / P(PP loses) |
|---|---|---|
| UD4x3 vs PP5x3 | +0.20 .. +0.31 (default cell +0.25) | 71-78% / 66-73% |
| UD4x6 vs PP5x6 | +0.26 | 69% / 64% |
| UD4x3 vs UD2x3 (separate pools, share players) | +0.37 .. +0.53 | |
| UD2x3 vs PP5x3 | +0.10 .. +0.13 | 76-78% / 72% (both lose 41-42% of days) |
| UD4x3 vs SX5x3 (proxy) | +0.25 .. +0.54 | 81% / 70% |
Correlation is low-moderate but losing days still coincide (both lose ~50% of days) because both lose ~65-72% of days alone: the diversification is in the PnL volatility (DD adds sub-linearly), not in the losing-day count. Inverse-volatility stake sizing (stakes 0.7..1.3) changes ROI by -0.2..-1 pt and DD by 0..+5u: REJECT, use equal stake per slip.
PP5 sensitivity is the dominant uncertainty: PP5x3 ROI over 5 cells (T/RK .55/5, .545/4, .555/6, .55/4, .54/5) = +31.4 / +11.0 / +11.4 / +29.2 / +17.4 (mean +20.1, H1 -0.6..+23.3, H2 +33..+55 in most cells); PP5x4 +30.0 / +12.7 / +8.8 / +30.4 / +21.8 (mean +20.7); PP5x6 +12.9 / +9.1 / +2.9 / +18.9 / +8.7 (mean +10.5); PP5x10 mean +9.6 (cell range +4.5..+17.4); the v3.5 PP5 cell (.55 RK5) is one of the two best cells, so numbers using only that cell overstate PP. Everything below uses the 5-cell mean ladders.

### 4. Achievable slips/day vs honest ROI (pool qualification, void-free ROI; 5-cell mean ladders for PP5 and SX5, 3-cell for UD4, UD2 fixed; combos picked by max ROI per slips/day bin, so the best-of-3000 selection bias is small because the inputs are cell-averaged; DD/drought listed only for cell runs, see section 5)
Component ladders (spd, units/149d, ROI): UD4 ns3 2.8 / +50 / +12.0; ns4 3.6 / +54 / +10.2; ns6 5.1 / +53 / +6.9; ns8 6.5 / +66 / +6.8. UD2 Power ns3 3.0 / +34 / +7.6; ns6 6.0 / +68 / +7.6; ns8 7.9 / +103 / +8.8. PP5 ns3 2.8 / +82 / +19.9; ns4 3.6 / +110 / +20.5; ns6 5.2 / +80 / +10.3; ns10 6.4 / +87 / +9.1 (PP pool saturates at ~6.3 slips/day). SX5 (Sleeper/Fliff PROXY) ns3 2.6 / -17 / -4.5; ns6 4.7 / -2 / -0.3; ns10 6.0 / -9 / -1.1 -> negative or zero in every cell mean: no honest Sleeper/Fliff edge on proxy payouts; excluded from the frontier.
| slips/day | best honest combo (UD4 ns / UD2 ns / PP5 ns) | ROI (5-cell mean) | units/149d | note |
|---|---|---|---|---|
| 2.8 | PP5x3 alone (UD alone: UD4x3 +12.0) | +19.9 | +82 | single app, 70% losing days, run 11 |
| 3.6 | PP5x4 alone | +20.5 | +110 | |
| 4.6 | UD4x1 + PP5x4 | +18.2 | +125 | |
| 5.5 | UD4x2 + PP5x4 | +18.6 | +153 | best "~5.5/day": UD4x3+UD2x2... all lower |
| 6.4 | UD4x3 + PP5x4 | +16.9 | +160 | UD only at this volume: UD4x3+UD2x3 +9.3 |
| 8.4 | UD4x3 + UD2x2 + PP5x4 | +15.1 | +188 | |
| 10.2 | UD4x4 + UD2x3 + PP5x4 | +13.1 | +198 | |
| 14.3 | UD4x3 + UD2x8 + PP5x4 | +12.4 | +263 | UD2x8 needs 16 distinct players/day |
| 20.8 | UD4x8 + UD2x8 + PP5x10 | +8.3 | +256 | DD > 160u at 1u/slip |
ROI >= 25%: not reached by any cell-averaged combination (best +20.5 at 3.6 spd). It appears only in single PP cells (default cell: PP5x4 +30.0, UD4x1+PP5x4 +25.4 at 4.6 spd) = selection, do not quote. H1-selected / H2-evaluated check (default cell): chosen on H1, H2 ROI = +44.7 / +34.7 / +24.3 / +22.1 / +19.4 / +14.0 / +11.6 / +13.2 / +13.5 for the bins 2-3 ... 20-40 slips/day: positive in all nine bins; H2 < H1 by 1-5 pts for 4-14 slips/day (H1 +25.9/+23.3/+20.1/+18.9/+15.8 -> H2 +24.3/+22.1/+19.4/+14.0/+11.6), H2 > H1 below 4 and above 14 slips/day, so the sign holds and the level shrinks mildly (this uses the lucky default PP cell; cell-averaged levels are in the table above).
What has to be true for 6-30 slips/day at positive honest ROI: (1) PP5 is real (its CI is [-6,+37] at T.545 RK4 x3 and H1 is ~0 in 3 of 5 cells; it carries every frontier point above 4 slips/day); (2) UD2 Power runs in its own pool and UD4/UD2 overlap is accepted (they share players, daily PnL corr +0.5); (3) a confirmed positive Sleeper/Fliff payout table or a new independent signal - the proxy gives -1..-5%; (4) Betr data (none today); (5) each extra slip must come from ranked legs that still clear T (UD4 beyond slip 4 and PP5 beyond slip 4 earn ~0..+5%, which is why ROI falls from +20 to +8 as volume goes 3.6 -> 21). Honest frontier: ~+20% at 3-5 slips/day, ~+17% at 6-7, ~+13-15% at 8-10, ~+12% at 14, ~+8% at 20+; 30/day is outside what the pools supply (PP saturates 6.3, UD4 7-8, UD2 8, SX ~6 and unprofitable).

### 5. Drawdown / drought Monte Carlo for the proposed sets (5-day block bootstrap, void-adjusted, 1u per slip, mean over the cell runs; 90-day then 180-day horizon). Hist = in-sample walk-forward
| set | slips/day | ROI (void-adj) | hist DD / drought d / losing-day % / run | MC90 P(profit) / DD p90 / losing run p90 / drought p90 d | MC180 P(profit) / DD p90 / p5 units / drought p90 |
|---|---|---|---|---|---|
| UD4x3 (v3.5 primary) | 2.8 | +9.5 (range +6..+20) | 38 / 94 / 64 / 9 | 68% / 45 / 11 / 83 | 74% / 62 / -37 / 155 |
| UD4x4 | 3.6 | +7.4 | 56 / 101 / 66 / 11 | 64% / 61 / 13 / 84 | 70% / 84 / -60 / 160 |
| UD4x6 | 5.2 | +5.0 | 84 / 109 / 62 / 16 | 59% / 80 / 12 / 87 | 62% / 114 / -91 / 169 |
| UD2x3 (shadow) | 3.0 | +7.1 | 37 / 46 / 54 / 11 | 68% / 50 / 9 / 85 | 74% / 68 / -48 / 166 |
| UD4x3 + UD2x3 | 5.8 | +8.1 | 60 / 86 / 60 / 8 | 69% / 81 / 10 / 84 | 79% / 109 / -67 / 157 |
| PP5x3 (shadow) | 2.8 | +17.8 | 41 / 81 / 70 / 11 | 77% / 51 / 17 / 77 | 84% / 69 / -26 / 137 |
| PP5x6 | 5.2 | +9.1 | 83 / 114 / 63 / 11 | 67% / 86 / 14 / 84 | 72% / 121 / -82 / 159 |
| UD4x3 + PP5x3 | 5.6 | +13.5 | 57 / 76 / 60 / 8 | 79% / 70 / 10 / 77 | 86% / 92 / -28 / 134 |
| UD4x2 + PP5x4 (best 5-6 spd) | 5.5 | +17.9 | 54 / 58 / 62 / 11 | 84% / 67 / 12 / 73 | 91% / 88 / -3 / 119 |
| UD4x3 + PP5x4 | 6.4 | +17.1 | 53 / 61 / 58 / 8 | 84% / 69 / 9 / 71 | 92% / 88 / +7 / 115 |
| UD4x3 + UD2x2 + PP5x4 | 8.4 | +15.1 | 60 / 75 / 54 / 7 | 86% / 80 / 9 / 70 | 92% / 104 / +5 / 117 |
| UD4x3 + UD2x3 + PP5x3 | 8.6 | +11.3 | 76 / 73 / 54 / 8 | 79% / 96 / 9 / 77 | 87% / 126 / -45 / 134 |
| UD4x3 + UD2x3 + PP5x3 + SX5x3 | 11.1 | +7.5 | 113 / 96 / 56 / 7 | 69% / 126 / 9 / 83 | 76% / 169 / -95 / 151 |
| UD4x6 + UD2x3 + PP5x6 + SX5x6 | 18.2 | +4.8 | 209 / 115 / 59 / 11 | 62% / 190 / 10 / 86 | 68% / 269 / -197 / 165 |
| UD4x10 + UD2x6 + PP5x10 + SX5x10 | 26.3 | +4.1 | 263 / 115 / 56 / 9 | 62% / 230 / 9 / 86 | 67% / 327 / -239 / 164 |
(UD4x2+PP5x4 and UD4x3+PP5x4 / +UD2x2 only exist in 3-4 of the 5 cell runs because they came from the in-run frontier winners; others n=5. Drought = days without a new equity high; the historic window is only 149 days, so droughts of 100+ days mean essentially no new high since the H1 slump.)
Reading: every set that includes PP5 and stays at <=8.4 slips/day has P(profit, 180d) 86-92%, but this rests on PP5 cell averages (+10..+20%); UD-only sets have 62-79%. Adding SX5 (proxy) always worsens ROI, DD and P(profit). Losing-run p90 stays 8-12 days whatever the mix; droughts do not fall below ~115 days at p90 over 180d.

### Verdicts (honest, pool = v3.5 qualification unless stated)
| set | app | slips/day | ROI | H1 / H2 | losing days | longest losing run | max DD (u, 1u/slip) | verdict |
|---|---|---|---|---|---|---|---|---|
| UD4x3 T.545 RK4 (v3.5 primary) | UD | 2.9 | +9.6 [-9,+29] (5-cell +9.5, 20-cell +10.6) | +8.7 / +11.4 | 66% | 8 | 41 | ADOPT as primary (expect ~+10, not +20) |
| UD4x4 | UD | 3.8 | +7.4 (5-cell +9.3 raw) | +3.2..+7 / +10 | 66% | 11 | 56-61 | optional; no ROI dilution but DD +45% |
| UD4x6 | UD | 5.5 | +4.7 [-10,+20] | +1.1 / +12.9 | 63% | 16 | 95 | REJECT as primary (dilutes, DD x2.3) |
| UD4 companions UD3 / UD5 / deeper ranks / slices / rank bands | UD | 3.5-6.7 | -4.8..+6.5 (mean ~+3) | mixed | 61-68% | 8-13 | 34-110 | REJECT (none beats UD4x3 alone; deeper ranks significantly negative) |
| UD2 Power x3 independent pool | UD | 3.0 | +7.7 | +1.9 / +17.8 | 54% | 11 | 37 | SHADOW (low losing-day share) |
| PP5 Flex x3 T.55 RK5 | PP | 2.8 | +31.4 default cell; +20.1 5-cell mean (range +11..+31) | -0.6..+24 / +34..+55 | 70% | 11 | 23-69 | SHADOW -> promote only after payout map / live tracking; carries the portfolio |
| UD4x3 + PP5x3 | UD+PP | 5.6 | +15.5 mean of 5 cells (+10.3..+24.4; default cell +20.3) | +11.1 / +25.5 | 60% | 8 | 57 (default 42) | best 5-6/day candidate if PP is adopted; MC180 P(profit) 86% |
| UD4x2 + PP5x4 | UD+PP | 5.5 | +17.9 void-adj (+20.2 raw) | +15.7 / +29.9 | 62% | 11 | 54 | best ROI at >=5/day, in-run frontier pick (selection, slightly optimistic) |
| UD4x3 + UD2x2 + PP5x4 | UD+PP | 8.4 | +15.1 void-adj | +11.5 / +28.1 | 54% | 7 | 60 | best 8/day |
| SX5 Sleeper/Fliff proxy | SL/FL | 2.6-6 | -5..-1 | negative | 66-70% | 8-12 | 34-95 | REJECT until real payouts confirmed |
| Betr | | none | | | | | | no data |
Not adopted: stake sizing by inverse volatility / score tertile (flat); soft or hard game exposure caps (round 4); extra UD4 slices.
### Next
1. Rank-depth RK3 vs RK4 for UD4x3 as a paired test over the T grid (RK3 +19.8 vs RK4 +9.6 in one line) and an RK3 shadow set in the builder. 2. Fitted score_roi on the live board so the fill sort can be sr (round 4: +5 pts for UD4x3) instead of hre*MM. 3. PP5 as a real set: qualify with ev key, confirm Flex payout map, track daily; PP cell dependence (+11 .. +31) must be narrowed first (neighbour-grid CI, paired). 4. share<=2 for UD4x4 only if the owner agrees to relax the shared-player rule (+12.3 mean vs +9.5). 5. Replay-freeze leakage test (still open) before any roll number is called final; plus void-rule confirmation from graded final_slips.

## 2026-12-22 - entry 7 (round 7, Prediction-leg problem) lives in nba/research/AGENT_COMPOSITION_LOG_ENTRY7.md (engine nba/research_composition7.py). Headline: Flex never accepts exchange (prediction_market) legs (0/159 quotes); placeable UD4x3 is ~0..+4% (v3.6 universe), UD2x6 ~+3..+4%, all UD structures beyond that negative; only PP5 carries ROI > +10%.

## 2026-12-22 - entry 6 (round 6) lives in nba/research/AGENT_COMPOSITION_LOG_ENTRY6.md (log file exceeded the single-call push size). Engine: nba/research_composition6.py. Headline: UD4x3 RK3 ~+12 (RK4 +7.9, RK5 tie); PP5 plateau smooth (+14.9) but not significantly better than UD4x3; Prediction/hidden exclusion cuts UD4x3 slips 39% and the window ROI; UD4x3+PP5x3 (5.7/day, +12.0, DD 67) go live small stakes; >=25% ROI at >=5 slips/day not supported.

## 2026-12-22 - entry 8 pointer
Composition round 8 (PP5 robustness incl. old/new-prop split, pair composition, Sleeper/Fliff payout-scale grid, portfolio frontier) is in nba/research/AGENT_COMPOSITION_LOG_ENTRY8.md; engine nba/research_composition8.py. Headline: PP5 Flex T.55 RK4-5 is the only plateau (+15..+28%, H1 +22 / H2 +19..+41 on old props); T.54 RK4's +46 in 26/27 is new props + Nov-Dec; no pair-type rule helps; UD stays +3..+7%; Sleeper/Fliff unconfirmed (flat proxy: Sleeper negative, Fliff 4F-6F +6..+30 at 1.0x on 54 days); frontier positive both seasons up to 6 sets, CI lower bound >0 up to 5 sets (4-12 slips/day).
