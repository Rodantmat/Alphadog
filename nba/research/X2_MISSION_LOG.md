# X2 MISSION LOG - NBA slips and strategies (second chat, started 2026-12-23 00:55 Bogota)

Single running document of the x2 work. Another chat can continue from this file. All x2 objects use the prefix `x2_` (tables in nba_research, scripts nba/research_x2_*.py / audit_x2_*.py, logs nba/research/X2_*.md). Nothing from the earlier work is overwritten. Builder, screen and pipelines are not touched without the owner's go-ahead.

Directives: nba/research/NBA_SLIPS_ORIGINAL_DIRECTIVE_2026-12-17.md plus all additions, plus the owner's working rules of 2026-12-23 01:03 Bogota (continuous and autonomous; never wait for scheduled or live runs; online research in repeated passes; always a next check scheduled, told in Bogota time; own documentation; many agents and parallel runs; agents on Sonnet or lower, Fable verifies before trusting).

Season bar in force (owner 12-22 23:36): 2026-27 raw ROI > 30% opening..Nov 8 (A) and > 45% from Nov 9 (B); 2025-26 positive is a plus. Earlier: qualify = positive in 2025-26 and 2026-27; target > 50%, 25-30% is a target not a floor.

## 1. Verified by SQL on 2026-12-23 (x2 chat)
- Flat single-leg ROI (legs_graded): PP regular -10.7..-10.9%, goblin -13.6..-16.0%, demon -25.9..-27.6%; UD regular -10.8..-11.0%, lower -16.2..-20.4%, higher -16.8..-21.5%; Sleeper -18.9%; Fliff -8.6%.
- nba_score.board_roi: every game_date up to 2026-12-16 (3 seasons) was built on 2026-12-16/17, after the games (97-100% of rows). From 12-17 rows are built pre-tip (legs_graded_live).
- Pre-tip record 12-17..12-21 (5 days), flat ROI of top 10 legs/day: by hit_rate_est PP -5.7%, UD -8.4%, Sleeper -11.4%, Fliff +3.6%; by est x mult PP -13.5%, UD +0.1%, Sleeper -22.9%, Fliff -9.0%. Small sample.
- corr(hit_rate_est, won) rebuilt vs live is similar on PP alt (0.42 vs 0.45), Sleeper (0.38 vs 0.41), UD alt (0.36 vs 0.31); Fliff 0.23 vs 0.12. Fliff rebuilt board has ~10% of legs with est >= .60, live ~1%: leg universe or estimate differs (under audit).
- UD lower_payout legs at default 1.7857: 19% of 2026-27 rows. UD 2024-25: 99.8% at 1.786 (raw snapshots carry no UD multiplier that season).
- nba_market.board_snapshots 'window' rows exist for: prizepicks 24-25/25-26/26-27; underdog all three (multiplier from 25-26); sleeper 26-27 (multiplier); fliff 26-27; betr 26-27 and betr_us_dfs 25-26 (Betr HAS a real board); pick6 25-26; plus sportsbooks with prices.
- Database size 79 GB (handoff said ~30 GB+). x2 tables must stay small.

## 2. Plan (Bogota time; estimates)
| Phase | Steps | Start | End |
|---|---|---|---|
| 0 Foundation | 0a clean pre-tip leg table x2_legs (window snapshot, real mult, outcomes, market consensus, as-of form) + certification; 0b leakage audit of rebuilt scores; 0c online research R1; 0d one pricing module for all apps/structures, tested on quoted slips; 0e index of prior work (what was tried, bands kept, rejected); 0f as-of signal table | Wed 00:55 | Wed 05:00 |
| 1 Ranks and trailings | every rank and every trailing, individually, per app x prop x side x line type; tops and all positive / near-break-even bands; placebo and walk-forward | Wed 05:00 | Wed 10:00 |
| 2 Layers and signals | stack ranks/trailings; every as-of signal (referee, rest, injuries, minutes, pace/total, spread, market gap, line movement...) | Wed 10:00 | Wed 15:00 |
| 3 Composition and structure | compositions from surviving bands; every 2-6 Power/Flex per app with real payout rules; owner slip rules | Wed 15:00 | Wed 20:00 |
| 4 Gates and election study | season weighting, A/B bar, drawdown, droughts, losing days, exposure (game/player/leg/direction), correlation, cross-app balance, 6-30 slips/day | Wed 20:00 | Thu 00:00 |
| 5 Candidates | tables per app for the owner's election | Thu 00:00 | Thu 02:00 |
Online research runs in repeated rounds beside every phase.

## 3. Running / done
| Time (Bogota) | Front | Status | Output |
|---|---|---|---|
| 00:57 | 0a x2_legs build + cert | running | nba/research/X2_LEGS_CERT.md |
| 00:57 | 0b leakage audit | running | nba/research/X2_LEAKAGE_AUDIT.md |
| 00:57 | 0c online research R1 | running | nba/research/X2_ONLINE_R1.md |
| 01:05 | 0d pricing module | running | nba/research_x2_pricing.py, X2_PRICING_CERT.md |
| 01:05 | 0e prior-work index | running | nba/research/X2_PRIOR_WORK_INDEX.md |
| 01:05 | 0f as-of signals | running | nba_research.x2_signals, X2_SIGNALS_CERT.md |

## 4. Results (good and bad)
(none yet beyond section 1)

## 5. Rejected and why
- Earlier "passing" tables in SEASON_BAR_P1/P2/P3 and FINAL_CANDIDATES_2026-12-22: unconfirmed. They rank on scores rebuilt after the games and (Underdog) on mispriced rows; the pre-tip re-test in SEASON_BAR_P3 second generation found no supported set. Status decided by the 0b audit.

## 6. Next
- Check 1 at 01:28 Bogota: read agent outputs, verify by SQL, restart stalled fronts, launch Phase 1 fronts as soon as x2_legs is certified.
