# X2 LATEWIN7 R1 - Play later, per game, with later information

Run 2026-12-26. Script `nba/research_x2_latewin7.py` (env `STAGE=all`), Actions run 51903216645, output table `nba_research.x2_latewin7_out` (stage `all`).

## Verdict

**Nothing to elect. Do not move to per-window builds.** Rebuilding per tip window at T-34 lines, with the news known at T-60 or T-30, does not beat the afternoon build in any app. Of 3,097 slip cells computed (arms and rules, all apps and structures), none is above +30% in both 2025-26 and 2026-27 (PrizePicks and Betr have no usable 2026-27 late board, so their late arms could not be tested on that season).

One lead survives at leg level: LESS on a usual starter who is moved to the bench (rule Re1). It is small, negative where 2026-27 data exists, and priced at a line posted before the lineup is announced. It is not wireable.

## 1. What later information we hold

| Item | 2024-25 | 2025-26 | 2026-27 (to Dec 23) |
|---|---|---|---|
| Injury report snapshots (`nba_daily.injury_report_snapshots`) | 214 days, 10,242 snapshots | 212 days, 20,753 | 65 days, 7,468 |
| Availability minutes per cut (`x2_late_minutes`, std/t60/t30) | 213 days | 211 | 61 |
| Timestamped confirmed lineups | none | none | none |
| Actual starter flags | yes | yes | yes |
| Late app board `close` | 34 min before each tip: PP, UD | 34 min: PP, UD, Betr | one capture a day, about 50 min before tip, mostly first wave: UD, Sleeper, Fliff. PP none usable. Betr none |
| Late sportsbook prices `close` | yes | yes | none (window only, about 16:20 ET) |
| Afternoon board `window` | about 150 min before tip | about 175-180 min | about 210-220 min |

Status changes are derived from the snapshots (official reports hourly until 2025-12-21, every 15 minutes since). Hourly board captures exist for only about 5 recent days.

How often the app line did not move from the afternoon board to the late one: PP 79% / 74% (2024-25 / 2025-26), UD 82% / 79% / 60% (the three seasons), Betr 74%. Stale line while the books moved 3+ points: 1.0-2.5% of legs.

## 2. Method

- Wave = games within 10 minutes of the wave's first tip. Placement = that tip minus 20 minutes. Reporting windows: early (before 19:30 ET), mid (19:30-21:00), late (21:00 on).
- News cuts: `std` (15:20 ET), `t60` (stands for the T-45 set, conservative), `t30` (stands for T-20).
- Selection: baseline v2 distribution, mean rescaled by the minutes change between cuts; `blend` adds the sportsbook no-vig price. Top N per app-day-side (N = 10, 20), split over waves by share of games. One leg per player.
- Slips packed inside one wave, two teams minimum, official settlement, DNP void. PrizePicks slips use half-point lines only. Stakes PP $5, UD $2, Fliff $10, Sleeper $5, Betr $2.
- 2026-27 legs: playable only. 2024-26: no playability evidence; UD multipliers are placeholders (1.0).
- Day-clustered bootstrap, 2,000 resamples.
- Variants: per app, 2 rankers x 7 arms x 3 sides x 2 N = 84 selection arms; 17 rule-cut variants plus a combined news book at 2 cuts. No threshold was changed after the run. 2026-27 has been read many times in this project.

Arms: **A0** afternoon lines + afternoon news (control). **A1** late lines + afternoon news. **A2** late lines + T-60 news. **A3** late lines + T-30 news. **A4** afternoon lines + T-60 news. **C** A1 minus every leg whose player or 20+ minute teammate changed status, refilled. **L** A3 plus lineup filter (no LESS on spot starters, no MORE on benched).

## 3. Top-10 LESS, flat ROI % per leg (afternoon vs late)

| App | Arm | legs/day | all [95%] | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|---|---|---|
| PrizePicks | A0 | 10.0 | +2.3 [0,5] | +2.6 | +1.9 | - |
| PrizePicks | A3 | 10.0 | +2.1 [-1,5] | +0.3 | +3.9 | - |
| PrizePicks | L | 10.0 | +3.3 [1,6] | +1.6 | +5.2 | - |
| Underdog | A0 | 9.4 | +3.5 [1,6] | +2.4 | +4.6 | +4.0 [-7,15] |
| Underdog | A3 | 9.4 | +2.9 [0,5] | +3.4 | +3.3 | -3.5 [-13,6] |
| Underdog | L | 9.3 | +3.3 [1,6] | +3.7 | +3.6 | -3.3 [-14,7] |
| Betr | A0 / A3 / L | 9.9 | +3.5 / +2.1 / +2.1 | - | same | - |
| Sleeper | A0 / A3 / L | 5.5 | -3.2 / -9.6 / -9.6 | - | - | same |
| Fliff | A0 / A3 / L | 5.8 | -4.4 / -5.9 / -3.1 | - | - | same |

Paired difference from the control, both sides, all data: PrizePicks A3 -0.9 [-3.3,+1.6], L +0.1 [-2.4,+2.6], C -2.5 [-5.3,+0.3]; Underdog A3 -0.7 [-3.1,+1.8], L -0.8, C -2.4 [-5.1,+0.6]. MORE is negative in almost every late arm.

Random-leg control, same games, LESS, late board: PP -6.7, UD -4.1, Betr -6.3, Sleeper -7.9, Fliff -4.6. The ranking adds 7-10 points over random on PrizePicks, Underdog and Betr (much less on Sleeper and Fliff); later news and later placement add nothing on top.

PrizePicks half lines only (what can be placed), LESS: A0 +0.7, A1 +0.2, A3 +1.3, L +2.4.

By tip window (LESS, A0 / A3 / L, all data): PP early -2.3 / -2.5 / -1.8, mid +6.6 / +5.1 / +6.8, late -0.2 / +2.1 / +3.2. UD early -1.0 / -2.4 / -1.7, mid +6.7 / +4.8 / +5.5, late +3.1 / +6.1 / +5.3. No window gives a consistent gain from waiting.

## 4. Slips and risk, top-10 LESS

Columns: slips/day, ROI % all [95%], ROI by season 24-25 / 25-26 / 26-27, profit $, max drawdown $, longest run of losing days, longest drought (days with slips but no paying slip), % of played days losing.

### 2-pick Power

| App | Arm | /day | ROI [95%] | by season | $ | DD $ | LS | drought | losing |
|---|---|---|---|---|---|---|---|---|---|
| PP | A0 | 1.3 | -12.2 [-23,-1] | -10.6 / -13.5 / - | -333 | 351 | 10 | 11 | 60 |
| PP | A3 | 1.2 | -13.9 [-25,-3] | -10.6 / -16.5 / - | -352 | 356 | 13 | 13 | 61 |
| PP | L | 1.2 | -10.1 [-22,2] | -7.5 / -12.2 / - | -266 | 270 | 14 | 14 | 60 |
| UD | A0 | 2.5 | +7.7 [-1,17] | 0.0 / +15.4 / +8.7 | +188 | 125 | 15 | 9 | 51 |
| UD | A3 | 2.5 | +3.9 [-5,13] | -1.6 / +10.8 / -6.6 | +94 | 87 | 8 | 7 | 50 |
| UD | L | 2.6 | +3.2 [-6,12] | -1.5 / +9.6 / -8.5 | +78 | 85 | 7 | 6 | 50 |
| Betr | A0 | 2.6 | -7.5 [-18,4] | - / -7.5 / - | -69 | 93 | 6 | 4 | 56 |
| Betr | L | 2.7 | -1.1 [-13,11] | - / -1.1 / - | -10 | 108 | 7 | 5 | 57 |
| Sleeper | A0 | 1.5 | -15.7 [-39,10] | - / - / -15.7 | -72 | 137 | 9 | 6 | 63 |
| Sleeper | A3 | 1.6 | -22.3 [-47,6] | - / - / -22.3 | -105 | 126 | 5 | 5 | 55 |
| Fliff | A0 | 1.1 | -26.5 [-60,8] | - / - / -26.5 | -156 | 216 | 13 | 10 | 66 |
| Fliff | A3 | 1.0 | +7.6 [-28,45] | - / - / +7.6 | +40 | 99 | 5 | 5 | 48 |

### 3-pick (Power; Underdog is 3-pick Flex)

| App | Arm | /day | ROI [95%] | by season | $ | DD $ | LS | drought | losing |
|---|---|---|---|---|---|---|---|---|---|
| PP | A0 | 0.6 | +14.6 [-15,45] | +6.3 / +20.4 / - | +185 | 125 | 13 | 18 | 73 |
| PP | A3 | 0.6 | +15.4 [-11,45] | +40.2 / -3.5 / - | +194 | 161 | 26 | 26 | 75 |
| PP | L | 0.6 | +17.5 [-10,46] | +38.5 / +2.4 / - | +222 | 149 | 20 | 20 | 75 |
| UD flex | A0 | 1.6 | -1.2 [-9,7] | -7.0 / +4.2 / +4.9 | -18 | 101 | 15 | 14 | 62 |
| UD flex | A3 | 1.6 | -9.8 [-17,-2] | -12.6 / -5.1 / -23.0 | -148 | 164 | 13 | 8 | 65 |
| UD flex | L | 1.6 | -7.6 [-16,0] | -9.1 / -3.6 / -27.6 | -115 | 135 | 13 | 9 | 63 |
| Betr | A0 | 1.6 | +23.2 [-2,47] | - / +23.2 / - | +135 | 25 | 6 | 7 | 58 |
| Betr | A3 | 1.7 | +17.3 [-6,43] | - / +17.3 / - | +106 | 68 | 11 | 8 | 63 |
| Sleeper | A0 | 0.9 | -32.5 [-71,13] | - / - / -32.5 | -89 | 90 | 7 | 7 | 79 |
| Sleeper | A3 | 0.9 | -39.3 [-80,5] | - / - / -39.3 | -110 | 110 | 7 | 7 | 81 |

Fliff 3-pick is not reported: same-game picks are unmapped and only 0.2 cross-game slips a day remain.

### Combined, all apps in $ (betr from 2025-26, Sleeper and Fliff 2026-27 only)

| Structure | Arm | /day | ROI [95%] | 25-26 / 26-27 | $ | DD $ | LS | drought | losing |
|---|---|---|---|---|---|---|---|---|---|
| 2-pick power | A0 | 4.9 | -6.2 [-14,1] | -2.8 / -17.7 | -441 | 577 | 17 | 6 | 57 |
| 2-pick power | A3 | 4.8 | -5.4 [-13,2] | -4.7 / -6.5 | -375 | 519 | 8 | 4 | 55 |
| 2-pick power | L | 4.9 | -3.6 [-11,5] | -2.3 / -5.7 | -252 | 511 | 8 | 4 | 56 |
| 3-pick power | A0 | 2.8 | +5.8 [-7,18] | +15.6 / -23.3 | +212 | 167 | 15 | 11 | 65 |
| 3-pick power | A3 | 2.9 | -1.3 [-14,12] | +2.2 / -47.0 | -48 | 268 | 13 | 8 | 69 |
| 3-pick power | L | 2.8 | +2.7 [-10,16] | +4.5 / -34.4 | +101 | 197 | 14 | 9 | 68 |
| 3-pick flex | A0 | 2.8 | -4.4 [-12,3] | -0.9 / -6.4 | -160 | 191 | 15 | 11 | 63 |
| 3-pick flex | A3 | 2.8 | -9.1 [-17,-1] | -8.6 / -23.3 | -334 | 338 | 14 | 8 | 65 |
| 4-pick flex | A0 | 1.2 | -2.2 [-19,15] | -4.5 / +19.3 | -35 | 119 | 12 | 10 | 68 |
| 4-pick flex | L | 1.2 | +6.8 [-11,27] | +2.0 / +0.6 | +105 | 77 | 8 | 6 | 65 |

## 5. Frozen late rules (leg ROI %, T-30 news)

| Rule | Definition | PP all (24-25 / 25-26) | UD all (24-25 / 25-26 / 26-27) | Holds |
|---|---|---|---|---|
| Ra2 | MORE, 20+ min teammate ruled out, own minutes +2 | -9.3 (-7.2 / -11.0) | -5.7 (-2.1 / -9.9 / +18.6) | no |
| Ra4 | same, +4 | -15.3 (-13.2 / -17.0) | -10.9 (+0.8 / -25.9) | no |
| Ra1 | same, top minutes gainer | -7.0 (-11.4 / -4.8) | -6.7 | no |
| Rb0 | LESS, teammate back, own minutes down 0.5+ | -1.2 (-0.2 / -2.1) | +0.1 (+4.0 / -3.3 / -10.5) | no |
| Rb2 | same, down 2+ | -12.4 | -8.3 | no |
| RaRb | Ra2 + Rb0 | -3.0 | -1.2 | no |
| Rd3 | line unmoved, books moved 3+ points toward the side | +0.2 (-4.6 / +2.2) | +1.9 (-0.9 / +4.1) | no |
| Rd5 | same, 5+ points | +9.8 [-3,21] (-0.1 / +13.0) | +9.4 (+0.1 / +14.5) | no: flat in 2024-25, 1.2-1.5 legs/day, no 2026-27 test |
| Rdn | Rd3 with team news | -0.8 | -1.8 | no |
| Rd0 | control: line and books unmoved | -5.0 | -3.3 | control |
| Re1 | LESS, started 3+ of last 5, benched tonight | +7.0 [2,12] (+8.0 / +6.5) | +9.4 [4,15] (+9.7 / +11.3 / -22.2 on 39) | lead only |
| Re2 | MORE, spot starter (started 0-1 of last 5) | +2.5 | -0.1 | no |

Sleeper and Fliff (2026-27 only) have small samples on the news rules (5-130 legs) and no interval that excludes zero on the positive side.

### Re1 detail (the lead)

3.6 PP legs/day (2.9 on half lines, ROI +6.3 there), hit 59% against 55.0% break-even; UD 2.9 legs/day, hit 59%. Other apps: Betr +6.1, Sleeper -15.2, Fliff -12.3. The same legs at the afternoon board did as well or better (PP +8.1, UD +11.1), so the value is in knowing the lineup, not in the later price.

2-pick Power slips: PP +13.7 [-9,36], 0.5/day, DD $66, losing run 7; UD +21.6 [-1,44], 0.5/day, DD $14, losing run 7; Sleeper -1.8; Fliff +65.7 [-26,159] on 0.3/day. PP 3-pick Power +36.7 [-29,108], 0.2/day, losing run 10.

Why it is not elected: (1) intervals on slips include zero; (2) negative on UD, Sleeper, Fliff in 2026-27; (3) the actual box-score starter flag stands in for the announced lineup; (4) the price used is the T-34 line, and lineups arrive around T-30, after which the app can move or pull it - so this is an upper bound; (5) UD 2024-26 multipliers are placeholders.

## 6. Upper bound: the losers with 4+ extra minutes

Top-10 LESS, control legs. "Big losers" = lost and played 4+ minutes more than the afternoon projection: about 46% of losers.

| | PP | UD | Betr |
|---|---|---|---|
| Big losers | 783 of 1,711 | 889 of 1,937 | 325 of 715 |
| Projected minutes rose 2+ by T-60 (stands for T-45) | 5.6% (winners 2.5%) | 5.1% (2.7%) | 4.0% (2.4%) |
| Same by T-30 (stands for T-20) | 6.4% (3.0%) | 6.4% (3.2%) | 4.0% (2.9%) |
| A 20+ min teammate ruled out after 15:20, by T-30 | 22.6% (18.6%) | 23.9% (18.6%) | 22.2% (19.4%) |
| Player turned out to be a spot starter | 12.9% (6.1%) | 13.8% (6.3%) | 12.9% (6.2%) |

Top-10 LESS ROI after dropping the legs whose minutes rose 2+ (no refill):

| App | control | T-60 | T-30 | perfect hindsight (drop all big losers) |
|---|---|---|---|---|
| PP | +2.3 | +2.6 | +2.6 | +27.8 |
| UD | +3.5 | +3.7 | +3.9 | +30.1 |
| Betr | +3.5 | +3.4 | +3.3 | +28.7 |
| Sleeper | -3.2 | -3.4 | -3.8 | +20.7 |
| Fliff | -4.4 | -4.6 | -4.7 | +19.9 |

The hindsight column removes only losers, so it is a ceiling, not a forecast. A full rebuild with T-30 news (A3) drops 22-34% of big losers but also 23-30% of winners: churn, not information.

The realistic share is about 6% of these losers, worth -0.6 to +0.4 ROI points. Teammate absences announced late are only slightly more common among them. The extra minutes are mostly decided in the game.

## 7. Operational sequence

Nothing late holds, so no per-window build is proposed.

- Keep one afternoon build and place it as today.
- Do not swap or rebuild slips for ROI after late news. Arm C (remove every affected leg and refill) was slightly worse than leaving the slips: PP -2.5, UD -2.4 points (both intervals reach zero).
- Removing a ruled-out player before placing is hygiene (the app will not accept or will void the leg), not an ROI step.

If the owner later wants Re1 tested properly, it needs data we do not have: timestamped confirmed lineups plus app boards at about T-28, T-20 and T-15. That is forward collection, so it is not a basis for a decision now.

## 8. Free sources of lineup and injury timing

| Source | What it gives | Announcement time in history? |
|---|---|---|
| `https://stats.nba.com/js/data/leaders/00_daily_lineups_YYYYMMDD.json` | Expected/Confirmed status, starters, inactives; back to 2024-25 | No. Old files carry the last post-game update time. A current-day file showed a pre-tip time |
| Official injury PDFs `ak-static.cms.nba.com/referee/injury/Injury-Report_<date>_<slot>.pdf` | every published report | Yes (we already hold these) |
| sportsdataverse-data release `nba_stats_injury_report` | all report versions 2019-2027 with report time | Yes, same content as above |
| Basketball-Reference box scores | starters only | No (not verified) |
| Beat-writer feeds / aggregators | earlier than official reports on some sites | Terms not verified |
| RotoWire API | confirmed lineups | paid, not used |
| RotoGrinders, Basketball Monster | lineups | their terms forbid scraping |

NBA rule: starters are given to the scorers at least 30 minutes before tip. I found no free source that recovers the historical time of each lineup announcement. NBA.com terms restrict gambling and commercial use; using its lineup file is an owner decision.

## 9. Checks and limits

- Spot check: the legs of six PP 2-pick slips (2025-12-03/04, arms A0 and A3) were compared by hand with `nba_stats.player_game_log`; actual values, the DNP void and payouts matched.
- `t60`/`t30` cuts stand in for T-45/T-20.
- The T-34 line is assumed still posted at T-20.
- 2026-27 late boards: UD, Sleeper, Fliff only, mostly the first wave; no PrizePicks or Betr test and no late sportsbook price.
- No playability evidence for 2024-26.
- Not tested: minutes redistribution by on/off splits beyond what the availability layer already does; live (in-game) betting.

## 10. Side finding, not a late strategy

Underdog 2-pick Power on the `blend` ranker, top-10 LESS, afternoon board: +14.0 [+5.6 lower bound] across all data, +9.9 / +17.9 / +15.8 by season, losing run 7, drought 5, max drawdown $70. With T-60 news on the same afternoon lines: +16.5, +11.5 / +20.9 / +22.1. It is below the 30% bar, it is one of many cells, and the 2024-26 figures use placeholder multipliers.
