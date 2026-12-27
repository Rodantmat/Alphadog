# X2 LEDGER9 R1 - exhaustion ledger and gap list (round 9)

2026-12-26 (Bogota). Documents and light catalogue queries only; no backtest was run for this file. NBA only.
Numbers are copied from the cited docs (`nba/research/`, prefix `X2_` unless said), not re-derived. 2026-27 has been read many times.
Apps: PP PrizePicks, UD Underdog, SL Sleeper, FL Fliff, BT Betr. "3s" = 2024-25, 2025-26, 2026-27. "1s" = 2026-27 only.
Coverage of reading: FINAL_PRODUCT_DRAFT V3/V4 ledgers, ONLINE7, the head/verdict of every `X2_*_R1.md`, PRIOR_WORK_INDEX (pre-12-23 work, including the older NBA_* docs it indexes). Long docs were not read line by line; "never tested" means no trace found by that reading and by keyword search of docs and scripts.

## 1. Ledger: angles tested with numbers

| angle | family | apps | data | variants | best result (ROI %) | verdict | doc |
|---|---|---|---|---|---|---|---|
| Sportsbook price anchor f2.0/f2.1 | ranking | all | 3s | 1 model | beats random; no app proven profitable | base ranker | FINAL2, F2CHK, BASELINE_V2 |
| f2.1 value (p x multiplier), all structures | ranking | all | 3s / 1s | 5,285 + 5,866 control | UD Lower 2-pick pooled +11.9 [5,19] (as paid +1.9) | UD Lower only | F2VAL8, UDF2R7 |
| Baseline rebuild candidates, per-app calibration | ranking | all | 3s | 7 candidates; 11 recalibrations | none better | NO GAIN | BV23, APPS3, BASE2, UDCAL8 |
| Direct outcome ML, LambdaRank, blends | ML meta-model | PP UD BT SL FL | 3s | 10 registered rules; GBM, logistic, LightGBM engine | AUC .509-.523; none beats base | NO GAIN | MODEL, MLPRED, LEGRANK, DISTILL |
| Residual on top of price (incl. player, player-prop past residual) | ML / reliability | all | 3s | many feature groups, LR/GBM/blend | no group adds to price | NO GAIN | RESID |
| Outcome distributions; thin, period, derived projections | ranking | all | 3s / 1s | 236 test cells and more | 0 of 11 survive Holm | NO GAIN | DIST, THIN, THINLINE, PERIOD |
| Player profiles, K=8 archetypes, volatility, splits, teammate | archetype / role | 5 | 3s | 380 features, 10 rules | no uplift interval above zero | NO GAIN | PROFILE |
| Trailing hit rates (player x prop x side), residual trails | per-player reliability | all | 3s | 24,847 alone; 164,397 layered | "90-100%" legs hit about .50 next time | NO GAIN | TRAIL8 |
| Rank x prop x side x line class x app | prop bias / bands | all | 3s / 1s | 28,301 | PP+UD+BT cells survive as about break-even; combined cap 10 +30 [8,53] (to Nov 8 -15) | not wired | BANDS8 |
| Layer cells and exclusion gates | layering | all | 3s | 250,544 cells; 15 registered; 7 gates | 0 pass | NO GAIN | LAYER2, GATES |
| 160 signals: rest, b2b, travel, altitude, time zone, home/away, DvP, pace, total, spread, blowout, referee crew, age, rookie/veteran, slate, weekday, month, tanking, last 2 weeks, teammates out, vacated usage | signals | all | 3s / 1s | 4,196 forms, 454 rules | no pool's best beats shuffled p95 | NO GAIN | SIG8 |
| 298 cells: teammate out/return, blowout, schedule, crews, period, fantasy/combos, role change, early season, softest line, correlated pairs | signals | all | 3s / 1s | 298 | none with interval above zero | NO GAIN | UNTESTED, SIGFIX |
| Return from absence, big-underdog starters, low-count Unders, minimum gap, derived lines, playoffs, last 3 weeks, role, line-move model, best line across apps | online ideas | all | 3s | 14+ registered | none; playoff Lower is a watch item | NO GAIN | R5TEST, R6TEST |
| Minutes upside / availability / minutes oracle | minutes volatility | PP UD BT | 3s | 10 rules | AUC .59, 0 of 10; oracle is future information | NO GAIN | MINRISK, AVAIL |
| Low-count defense by hit rate; low-count and high-line cells | prop bias | all | 3s | grid | blocks 1.5 U BT 25-26 +9.2 [-4,22] | NO GAIN | DEFENSE, ONLINE7 T3 |
| Regular Unders (PP top 20, Betr Under band) | under bias | PP BT | 3s | 46 dev variants | BT +9.5 flat, interval includes 0 | NO GAIN | UNDER, BETR_UNDER |
| Ranking legs with no sharp price; new markets | leg types | all | 1s | 10 + 11 | defence unpriced +19.8 (Dec only) not confirmed | NO GAIN | UNPR, NEWMKT |
| News timing, teammate news between snapshots | injury lag | PP UD BT | 3s | 368 cells | 0 positive in both seasons | NO GAIN | NEWS |
| Later news to tip-30, per-window builds, bench-move | injury / lineup lag | all | 3s | 3,097 slip cells | no arm beats afternoon build | NO GAIN (lineup times missing) | LATE, LATEWIN7 |
| Entry time morning/window/close; stale line; line-move rules | open-to-current | PP UD SL BT | 3s / 1s | 804 cells | 2 of 136 positive in both (+0.1) | NO GAIN | TIMING, addenda 36-39 |
| Books moved, app did not (steam) | stale lines | PP UD BT | 2024-26 | PROB n rules | hit 54-55, ROI about -1 | NO GAIN | SHARPMOVE |
| Placement-time price, waiting for close | CLV | all | 3s | about 2,100 | no replicated gain | NO GAIN | PLACE7, STRICT |
| Cross-app line gap, softest line | cross-app | 5 | 3s / 1s | DIV 0.5/1/1.5; family 9 | real information, below vig; -3.7 [-8.5,1.5] | NO GAIN | TIMING, UNTESTED, LEADS |
| Route legs/slips to best app | line shopping | all | 25-26, 26-27 | 4 rules | -29..+31, wide | NO GAIN | ONLINE7 T4 |
| Sleeper+Fliff multiplier anchor | cross-app price | PP (others fail) | 1s | 5 apps x variants | PP top10 +7.7 [1,14]; 3-Power +29.7 [-4,68] | LEAD, one season | ONLINE7 T1, SLATE8 |
| Exchange / Pinnacle anchor | sharp anchor | all | 20 / 7 days | 2 | exchange ahead, no interval above 0 | UNDERPOWERED | ONLINE7 T2 |
| Kalshi price anchor | sharp anchor | all | from 2026-01-16 | 3,227 flat, 420 slip | top10 -10..0 | NO GAIN (Polymarket not measured) | PMKT7 |
| Goblin, demon, alternates, multiplier, adjusted, favourite legs | alt lines | all | 3s partly | 4,378 rules; ALT grid | UD alt-Under +35.8 [6,66] (null p .83-1.0); Fliff fav +22.3 [5,40] | two small leads; PP goblin/demon negative at real quote | MULT7, ALT, PPMULT, UDALT7, FLIFFFAV7, LEADS |
| Fliff published rank | app specific | FL | 1s | about 600 | top5 2-pick +61.8 [30,94]; frozen +29 [-13,78] | elect small (lead) | FLIFFD7, FS |
| Underdog value pool 2-pick / Flex | app specific | UD | 3s | 180x2 + 90; 1,124-rule null | 2-pick +11.5 today / +1.5 paid; Flex-4 +36 / +25 | UD lead | UDFLEX8, UDV, UDCAL8, UD_CANDIDATE |
| Blended ranker | ensemble | UD | 3s | about 300 | +0..+3 at most | NO GAIN | UDBLEND7 |
| Betr table choice, all-Less, mixed | app rules | BT | 25-26, 26-27 | 220 | none above 0 both seasons | CLOSED | BETRTAB8, BETR_CERT |
| Adjusted-odds and prediction legs payout | app rules | PP UD | quotes | 2 passes | factor 1.00 assumed; prediction legs no edge | PARTIAL (app read) | PAYQ, PAYOUT_VALIDATION |
| Settlement, void, tie, reboot rules; playability; data defects; leakage | settlement | all | 3s | audits | Lower unaffected; Higher +1 pt | CLOSED | SETTLE, PLAY, DEFECT7, LEAKAGE_AUDIT, R5TEST |
| Correlation: same game/team/player, stacks, EV builder | correlation | all | 3s | about 1,200 + 190; 298-cell pairs | phi<=.04 between players; no ROI added | NO GAIN | CORR7, SLIPSIM, UNTESTED |
| Structures 2-6 Power/Flex, reuse, depth, volume | structure | all | 3s / 1s | 1,062 + 43 + 38 + 124 | edge ends about rank 5-20 | CLOSED | STRUCT8, SLIPSIM, DEPTH |
| Portfolios, slip count, exposure / game / player caps, cross-app | portfolio | all | 3s | PORT2; 219 cap builds; 18 registered | caps cost 0-8 pts; no portfolio creates edge | CLOSED | PORT, PORT2, GCAP7, G50, RISK7, SLATE7/8 |
| Bad-day prediction, skip/cap/stop/hedge; board profiles | day gates | PP UD BT | 3s | many policies; 375 profiles + 133k strategies (old) | bad days match independence | NO GAIN | BADDAYS, BOARDPROF |
| Season weighting schemes, old trailing/layer/gate sweeps | season / ranking | PP UD | 3s | about 40k season-bar; 6 weighting | in-sample winners fail | NO GAIN (weak method) | PRIOR_WORK_INDEX, SEASON_BAR_* |
| GAP ideas: WOWY lineup-scenario mixture, per-book weights, devig method, tilt | lineup / pricing | UD PP SL FL | 25-26, 26-27 | A17, B01, others | no paired gain | NO GAIN | AGENT_GAP_EXEC_LOG(_R2) |

## 2. Master checklist

| checklist item | status | what is missing / doc |
|---|---|---|
| Cross-app line disagreement, line shopping | CLOSED | TIMING, UNTESTED 9, ONLINE7 T4 |
| Cross-app PRICE anchor | PARTIAL | one season; only Sleeper+Fliff anchor read; Fliff/SL own slates negative (ONLINE7 T1) |
| Outlier app vs sportsbook consensus | CLOSED | TIMING, SHARPMOVE |
| Stale lines | PARTIAL | tested on two or three snapshots; intraday PP/UD pulls never used (TIMING, SHARPMOVE) |
| Middles across apps | NEVER TESTED | no single legs allowed, so only as two opposing slips / leg pairs across apps |
| Open-to-current movement, steam direction | PARTIAL | morning/window/close only; no path between them (TIMING, PLACE7, SHARPMOVE) |
| First-post softness, line age | PARTIAL | "morning" only, 1s. True post time / hours since line first seen never used; overnight boards not held |
| Injury / lineup news lag | CLOSED (lineup times NOT TESTABLE) | NEWS, LATE, LATEWIN7 |
| Minutes restriction / injury REASON text | NEVER TESTED | reason and reason_class stored; signals table keeps them but no doc tests them |
| Per-player, player x prop reliability walk-forward | CLOSED | TRAIL8, RESID, PROFILE |
| Archetypes, role change, minutes volatility | CLOSED | PROFILE, UNTESTED 7, MINRISK, R6TEST |
| Rookies / returning / traded | PARTIAL | rookie (SIG8) and returning (R5TEST) closed; traded players / first games on new team / teammates of a traded player never tested as a family |
| B2B, rest, travel, altitude, schedule | CLOSED | UNTESTED 3, SIG8 |
| Blowout, spread, total | CLOSED | UNTESTED 2, SIG8 |
| Pace, DvP by position | CLOSED, weak coverage | SIG8 (DvP 29% of 26-27) |
| Primary defender / play-type matchup | NEVER TESTED | team and player playtype, shot zone, shot quality as-of (26-27) |
| Referee crews | CLOSED | UNTESTED 4, SIG8 |
| Home/away | CLOSED | SIG8, TRAIL8 |
| ML meta-model (GBM, ridge, stacking, calibration) | CLOSED | LEGRANK, MLPRED, MODEL, RESID, SIG8 ridge. Isotonic per app-prop-side only in older work |
| Ensemble of rankers | PARTIAL | blends of 2 tried (UDBLEND7, ONLINE7); consensus rank rejected (old); no stack of all final rankers (f2.1, p_adj, bv2.2, anchor, Kalshi, published Fliff) with walk-forward weights |
| CLV as training target | CLOSED | line-move model R6TEST; addendum 39 |
| Under/over bias per stat per app | CLOSED | BANDS8, ONLINE7 T3, PERIOD, NEWMKT |
| Leg types never scored | NEVER TESTED | dunks (all 1,464 rows ungraded, player_dunks exists to 12-12); two-player combo props (PP points/rebounds/assists/3PM combo, about 9,500 legs, graded, no baseline/market); first-to-score (sportsbook only, irrelevant) |
| Popularity / most-picked fading | NOT TESTABLE | no popularity column stored in any NBA table found |
| Promo / boost / discounted legs | excluded by owner rule | ALT, DEFECT7 |
| Alt lines and multiplier legs per app | CLOSED / PARTIAL | MULT7, ALT; PP real multipliers from quotes partial (PPMULT) |
| Correlation (all forms) | CLOSED | CORR7, SLIPSIM |
| Slip structure 2-6 | CLOSED | STRUCT8 |
| Portfolio and exposure | CLOSED | PORT2, GCAP7, G50 |
| Day gates, slate size, stop rules | CLOSED | BADDAYS, BOARDPROF, GATES, SIG8 |
| Staking | PARTIAL | Kelly only mentioned in PORT2; no fractional-Kelly / set-weight study on the SLATE8 sets (changes risk, not flat ROI) |
| Weekday / month / early season / post All-Star / tanking | CLOSED | UNTESTED 8, R6TEST, SIG8 |
| Trade deadline, playoff seeding / clinched teams, late-season load management | NEVER TESTED | derivable from team logs and player_team_switches |
| Playoffs | PARTIAL | two seasons positive Lower (R6TEST); no 2026-27 yet |
| Time of day of build | CLOSED (overnight NOT TESTABLE) | TIMING, PLACE7, LATEWIN7 |
| Settlement quirks (DNP void, reboot, tie) | CLOSED / PARTIAL | grading closed; deliberate use of DNP-void or whole-line ties as a selection rule never tried |
| Fliff multipliers below 1.5 | PARTIAL | FLIFFFAV7 back data; app acceptance unread |
| Sleeper multipliers | PARTIAL | S1 +8.8 [-9,28]; multiplier at placement unread |
| Betr all-same-direction table | CLOSED | BETRTAB8 |
| Underdog prediction legs | CLOSED | PAYQ, PLAY |
| Contest formats (Champions, Rivals, Streaks, group payouts), Cash Out | NOT TESTABLE | no field results or offered prices stored |

Named as "possible but not done" in V4 section 30: F2VAL8/SIG8/UDF2R7 re-run with graded period-combo legs; shuffle null for ladders and the SLATE8 grid; random-leg control for slate portfolios; runner reproduction of SLATE8 and STRUCT8.

## 3. Stored data no X2 study used as a signal

Row counts are planner estimates. "Used for" lists non-signal use seen in scripts.

| table | holds | range seen | used for | could test |
|---|---|---|---|---|
| nba_market.pp_board_row (2.9M) | full PrizePicks board per pull: line, odds type, start time, several pulls a day | 2026-10-20..12-26, 551 run files, 64 days | multiplier mining only (PPMULT, VERIFY2) | line age, first-seen line, intraday steam, stale legs, line pulled and re-posted, ladder width per player |
| nba_market.pp_quote (225k) | real Power/Flex quotes incl. adjusted | 2026-09-21..12-26, 94 days, 592 runs | pricing (PPMULT, PAYQ, LEADS) | which legs PP itself shades (factor as a signal) |
| nba_market.ud_line_flags (577k) | UD line, alt flag, prediction flag, hide, fetch time | 2026-10-20..12-26, 249 fetch times, 3-7 a day | playability, flags | UD intraday movement, hidden/pulled lines, line age |
| nba_market.parlay_props_captures (45 MB) | raw multi-book pulls with last_update, age: draftkings, pinnacle (26 days), novig (29), prophetx (34), bet365, caesars, hardrock, sleeper, fliff, PP, UD, pick6 | 2026-10-09..11-21, 44 days | UD model check only | sharp/exchange anchor on 30+ days (ONLINE7 had 20 / 7), quote age |
| nba_market.board_snapshots label routine | previous-day / early captures | 2026-10-20..12-25, about 20 days (sampled) | none | early-board softness, small sample |
| nba_market.board_snapshots sportsbook alternate markets | full alternate ladders per book | 2024-10..12-26 | only to move a price to another line (FINAL2 anchor L) | ladder shape / skew as a signal; book dispersion of the ladder |
| nba_market.game_lines_snapshots | 11 books, spreads, totals, moneyline | 2024-26 morning+window; 26-27 morning | spread/total features | book disagreement on the game line; no 26-27 movement held |
| nba_stats.player_dunks | dunks made/attempted per game | 2024-10-22..2026-12-12 | DIST/baseline only | grade and rank dunk legs |
| nba_stats.player_tracking_detail_asof | potential assists, rebound chances, drives, touches | as-of 2026-09-26..12-21, 16 dates (values stale to 11-16 per SIGNALS_CERT) | excluded | chance-based reb/ast signal from 11-16 on only if refreshed |
| nba_stats.player_playtype_profile_asof, nba_team.playtype_profile_asof | points per possession by play type, offence and defence | 2026-09-26 / 10-12..12-21 | none | player play type x opponent defence matchup |
| nba_stats.player_shot_zone_profile_asof, player_shot_quality_asof(_delta) | shot mix by zone, defender distance | 2026-09-26..12-21 | none | shooting-luck regression, threes/points matchup |
| nba_stats.player_onoff_profile_asof, player_impact_rating_asof | on/off ratings, DARKO-type impact | 2026-10-12 / 09-26..12-21 | none | impact-weighted vacated teammates / opponent missing defenders (defender_ratings was used) |
| nba_team.lineup_profile (21k) | 2-5 man lineup stats by season (snapshot, not as-of) | current snapshot | none | only previous-season values are leak-free |
| nba_daily.injury_report_snapshots reason text | why listed (injury type, rest, return) | 3s | status only used | minutes restriction, rest management, body-part effects |
| nba_stats.player_period_log | per-quarter box | 2023-10..2026-12-10 | period projections/grading | first-half-load and foul-trouble profile (PROFILE had a quarter block: low priority) |
| nba_score.player_team_switches | trade / team change dates | - | none seen | traded-player and roster-shock family |
| nba_score.price_shop_ledger (18k), ud_leg_clv (1.28M), leg_clv | production line-shop and CLV ledgers | not checked | none seen | check only; likely duplicates board data |
| nba_score.owner_placements, live_slips, ui_saved_slips; nba_friend.slips; nba_jessi.slips | slips actually built/placed, payouts | - | none | reconcile assumed vs real payout (not a signal) |

Intraday tables are one season (2026-27), so anything from them needs a first-half / second-half walk-forward.

## 4. Suggested order (judgement, not tested)
1. Intraday PP/UD line history (age, first line, moves between pulls): largest unused data, covers three PARTIAL items.
2. Parlay raw captures: sharp/exchange anchor on more days.
3. Stack of existing final rankers with walk-forward weights.
4. Grade dunks; price two-player combo props.
5. Injury reason text; traded-player / deadline / clinched-team family.
6. Playtype / shot-zone / impact matchup (10 weeks of as-of copies; thin).
