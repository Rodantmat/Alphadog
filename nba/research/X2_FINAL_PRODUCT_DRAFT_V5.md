# X2 FINAL PRODUCT - V5 (round 9, the exhaustion round)

Continuation of X2_FINAL_PRODUCT_DRAFT.md + _V2 + _V3 + _V4. The five files are one document.
Research only, NBA. No bet placed. Nothing in production, builder, screen or live pipelines changed.

## 37. Why round 9

Owner, 2026-12-26 21:45 Bogota: "I don't think you exhausted all possible angles, signals, methods, ideas and possibilities! You MUST EXHAUST IT". 21:56: "only stop when the exhausted complete research on all front are completely finished. Only then you will present the final version and whatever questions you have for me".

Closing rule set at the start: an exhaustion ledger lists every angle; the study is finished only when every row reads ADOPT / NO GAIN / NOT TESTABLE (missing data named) and a fresh online pass adds no untested idea that stored data can test.

## 38. What ran (2026-12-27 02:50 to about 13:00 UTC)

| wave | stream | doc | family |
|---|---|---|---|
| 0 | LEDGER9 | X2_LEDGER9_R1.md | every angle already tested + master checklist + stored data never used |
| 0 | ONLINE9 | X2_ONLINE9_R1.md | 82 ideas from a wider online pass (39 closed, 8 new testable) |
| 1 | XAPP9 | X2_XAPP9_R1.md | cross-app line/price disagreement, stale lines, line shopping, middles |
| 1 | MOVE9 | X2_MOVE9_R1.md | line movement, line age, steam, news lag, usage redistribution (intraday PrizePicks/Underdog history used for the first time) |
| 1 | PLAYER9 | X2_PLAYER9_R1.md | per-player/team reliability, projection bias, archetypes, context, calendar |
| 1 | META9 | X2_META9_R1.md | learning directly on leg outcome/value: stacking, boosting, recalibration, ranking, abstention |
| 1 | MKT9 | X2_MKT9_R1.md | leg types never scored (dunks, 2-player combos, double-doubles), structural bias grid, mixed structures |
| 2 | MATCH9 | X2_MATCH9_R1.md | play-type/shot-zone/tracking matchups, injury reason text, trades, season phase |
| 2 | SHARP9 | X2_SHARP9_R1.md | sportsbook ladders, raw multi-book de-vig (Pinnacle, Novig, ProphetX), PrizePicks quotes, closing-line value |
| 2 | CLOSE9 | X2_CLOSE9_R1.md | leftovers of V4 section 30, random-portfolio and shuffle controls on the slate, game caps, staking, void rules |
| 2 | IDEA9A | X2_IDEA9A_R1.md | uncertainty-penalised ranking, market-width filter, online-learned blends, early price on slow props, line jumps |
| 2 | IDEA9B | X2_IDEA9B_R1.md | implied minutes, cross-stat tilt, team-total consistency, combo vs parts, 65-game threshold, scoring regime |
| 3 | LEADS9 | X2_LEADS9_R1.md | pre-registered strict test of the 8 leads round 9 produced |
| 3 | ONLINE9B | X2_ONLINE9B_R1.md | closing online pass (28 ideas, 15 closed, 5 new testable, 6 blocked by data) |
| 4 | IDEA9C | X2_IDEA9C_R1.md | arena scorekeeper, max chance of one winning slip, preseason, overtime, primary defender, league over-rate carry, Underdog Flex settlement rule |
| 5 | FEAT9 | X2_FEAT9_R1.md | implied minutes and preseason rate inside the probability model |

Variants counted by the streams: PLAYER9 281,290; IDEA9B 137,709 (2-pick screen); IDEA9A 31,086; MOVE9 about 15,000; META9 about 900 model/score cells; MATCH9 about 6,000; SHARP9 about 3,100; XAPP9 about 4,500 per app-side; MKT9 about 1,300; CLOSE9 about 1,500; IDEA9C about 7,200; FEAT9 319.

## 39. Result

**Nothing is adopted. The six-option slate of V4 section 36 stands unchanged.** No angle of round 9 produced a rule that passes development -> validation -> 2026-27 (or first half -> second half) with an interval above zero and a shuffle null below .05 after counting what was searched.

Controls that the existing slate passed (CLOSE9): SLATE8 reproduces exactly; every one of the six options beats all 1,000 random portfolios drawn from the same pools with the same slip counts (Preferred +30.2 vs random mean -11.4); shuffle null p .001 for all six options on 2026-27 and pooled (first half alone: Volume 25 p .060, Volume 30 p .090); STRUCT8 reproduced on the runner. Underdog 4-pick Flex under the exact one-loss rule: +64.9 [-4,149] vs published +64.5 [-5,148] (IDEA9C N7).

## 40. Ledger of round 9 (verdicts)

| angle | verdict | note |
|---|---|---|
| Cross-app line gap vs median / books / single app | NO GAIN | best cells fail validation |
| Price gap at equal lines; app agreement; app posts alone | NO GAIN | |
| Line shopping of elected sets | SMALL (+0.1 to +2.1 pts, leg level) | needs the slip rebuilt on the other app |
| Middles across apps | NO GAIN | gap 2+: -2.3 [-6,2] |
| Own-app line/price movement, steam, reversal, line age, first post | NO GAIN | grid p .39 |
| Books moved while app still; other apps moved | NO GAIN | |
| News after morning report, news not priced, usage redistribution, late scratches, minutes restriction | NO GAIN | |
| Spread/total moved | NO GAIN 2024-26; NOT TESTABLE 2026-27 | game_lines_snapshots has no window capture |
| Confirmed starters | NOT TESTABLE | no timestamped lineups stored |
| Morning-to-build moves 2024-26 | NOT TESTABLE | no morning capture; backfill needs paid history |
| Per-player / team history of hits and projection error | NO GAIN | dev-chosen: +0.171 dev, -0.023 val, -0.026 test |
| Stat predictability, archetypes, context, calendar, slate size | NO GAIN | |
| National TV | NOT TESTABLE | field not stored |
| Stacking, boosting, value target, recalibration, bagging, vetoes, CLV target, top-k ranking, ensembles, abstention | NO GAIN | keep f2.1 and the Underdog value rule |
| Sleeper blend ranker (p_win+p_base)/2 x multiplier with floor | PAPER-TRACK | 2026-27 +29.4 [3,58]; walk-forward +23.9 [0.2,47.9]; paired +16.7 [-11,42]; family p .88; spike not plateau |
| Leg types never scored: 2-player combos, dunks, double/triple double | NO GAIN / NOT TESTABLE (dunks not playable) | |
| Structural bias grid by stat, line, multiplier, minutes tier | NO GAIN | history-selected cells -3.9% on 2026-27 |
| Mixed structures (high + safe, all-Under vs mixed) | NO GAIN | |
| Play type, shot zone, tracking, on/off matchups | NO GAIN | best z 2.61 vs null p95 2.72 |
| Injury reason text, return by reason, teammate out by reason | NO GAIN | |
| Trades, deadline, clinch/elimination/tank | NO GAIN now | retest from March (no 2026-27 clinches yet) |
| Fliff top-10 catch-and-shoot boost | PAPER-TRACK | walk-forward +43.0 [13,74]; paired +15.0 [-6,35]; family p 1.0 |
| PrizePicks anchor 3-Power Cut boost | PAPER-TRACK (difference about zero) | paired +2.4 [-28,33] |
| Fliff favourites narrow-market half | DROP | walk-forward equals current set |
| UV 2-pick demote rest-out teammate / reorder by games played | DROP | paired -1.3 / not run walk-forward |
| Betr leg leads (star on back-to-back; opponent star questionable) | PAPER-TRACK, slips about +2 to +4% | not an electable set |
| Underdog Unders by team previous-season Under record | DROP | walk-forward +7.4 [-13,29]; paired -20.1 [-40,-1] vs UV |
| Sportsbook ladder distribution as anchor; ladder shape | NO GAIN | no log-loss gain over p_mkt |
| Raw multi-book de-vig, sharp weighting, best book per stat | NO GAIN | second half negative on all apps |
| PrizePicks quote shading | NOT TESTABLE | does not exist (1 of 22,900 quotes) |
| Predicted closing-line value | NO GAIN | predictable (corr .15), no gain |
| Game cap alternatives | VOLUME LEVER (owner decision) | cap 50%: about +2 slips/day and more profit, ROI gain not proven (paired +2.5 to +5.9, intervals span 0) |
| Player once across apps | WORSE | Preferred -8.1 [-13.8,-2.4] pts |
| Staking (Kelly shares, caps, stops) | NO GAIN for Core to Volume 13; helps Volume 25/30 only | |
| Void / questionable status as selection; whole-line ties | NO GAIN / only Betr has whole lines | |
| Uncertainty-penalised ranking, market shrink, drop top ranks | NO GAIN | |
| Market-width filter | NO GAIN | |
| Online-learned blend weights | NO GAIN | never beats static blend |
| Early price on slow props | NO GAIN | morning price NOT TESTABLE |
| Line jumps of 2+ on the full board | NO GAIN | |
| Implied minutes | NO GAIN as filter and inside the model | increment does not survive walk-forward |
| Cross-stat tilt; team-total consistency; combo vs parts; same-app contradictions | NO GAIN | |
| 65-game award threshold | NO GAIN now | watch Feb-Apr 2027 |
| Scoring regime from 12-01 | NO CHANGE | 112.4 vs 112.1 points |
| Arena scorekeeper; previous game overtime; primary defender; league over-rate carry | NO GAIN | |
| Choose slips to maximise the chance one wins | NO GAIN | fewer zero-win days, costs up to 23 ROI points |
| Preseason per-minute rate | real weak signal; NO GAIN as filter or model input | paper watch Oct-Nov 2027 |
| Underdog Flex one-loss rule | CHECKED | published numbers stand |
| Popularity fading; public bet share | NOT TESTABLE | no data; no free source |
| Wikipedia pageview spikes; PrizePicks team picks; rookie college priors; coach-quote text | NOT TESTABLE | free forward capture possible, not stored |

## 41. Paper-track list (to add to the forward tracker after the election; none staked)

1. Sleeper Lower blend ranker, floor .45, top 10, 2-pick (candidate replacement of S1).
2. Fliff top-10 with catch-and-shoot boost.
3. PrizePicks anchor 3-Power with Cut boost.
4. Game cap 50% versions of Core / Core+ / Preferred.
5. Betr: star on back-to-back (Less); opponent star questionable.
6. Seasonal watches: preseason-rate on Fliff favourites (Oct-Nov 2027); 65-game threshold (Feb-Apr 2027); clinch/elimination phase (from March 2027).

## 42. What stored data cannot answer (and what would)

- Three in-app reads (need the owner's yes to open one Chrome tab group on Jessica's PC): Underdog 4-pick Flex tiers and boosted-entry one-loss rule; PrizePicks adjusted-odds payout; Fliff legs under 1.5 in a 2-pick and stake limits.
- Forward captures that cost nothing but touch production pipelines (owner go-ahead): window snapshot of game lines (spread/total) on build; timestamped confirmed starters; period-stat loader (table ends 2026-12-10).
- No free source exists for public bet share on props.

## 43. Housekeeping notes of round 9

- Agents broke the push-spacing rule a few times (IDEA9A, IDEA9B, MOVE9: pushes under 10 minutes apart, all [skip ci], none in the 21:00-23:30 UTC window). No production effect seen.
- Agents ended their own stuck database queries (pg_cancel_backend / pg_terminate_backend on their own research runs). The coordinator cancelled three of this chat's own research workflow runs (52050726775, 52066071853, 52084254270).
- Session restarts stopped the agents six times; all were resumed from saved state.
- Rows to ignore: "firstpost" rows in x2_move9_out / x2_move9_elected (bug); x2_sharp9_out runs other than 52063342016; x2_meta9_smoke.
- Correction to X2_MKT9_R1.md, mixed-structure row: all-Under >= mixed holds for Underdog, not for all Fliff rows (Fliff Max-2 high+safe +15.4 vs all-Under +0.3 with f2.1 EV, both intervals span zero).
- LEADS9 rebuilt the bases with its own loader (Core +27.5, Preferred +28.7); the slate table uses the SLATE8 build that CLOSE9 reproduced exactly (Core +29.7, Preferred +30.2). Coordinator check of x2_leads9_out: Core cap 50% +35.6 [16.9,56.4], family p .48.
- 12-25 repro flag: 7 PrizePicks demon rows, timing gap between two jobs, no pick affected (X2_LEGS_DAILY.md section 12).

## 44. Closing statement (2026-12-27 12:50 UTC)

Every row of the ledger is closed: ADOPT none; PAPER-TRACK five small items (section 41); the rest NO GAIN, DROP or NOT TESTABLE with the missing data named. The closing online pass (ONLINE9B) found five small untested ideas; all were tested in waves 4 and 5 with no gain. Under the closing rule of section 37 the back-data study is finished. Remaining items are decisions of the owner (election, game cap, in-app reads, wiring, forward captures) and forward tracking.
