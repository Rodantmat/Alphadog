# X2 LEGS REPAIR: making nba_research.x2_legs reproducible (2026-12-24)

## 1. What was not reproducible
| Cause | Detail |
|---|---|
| Two sportsbook sources, no tie rule | 10-20..11-21 (32 days) `board_snapshots` holds Odds API rows (32-char event_id; stamped 2-11 min BEFORE the app boards) and ParlayAPI rows (16-char; stamped minutes AFTER). Both survived capture selection; `sort_values("market_key")` (unstable) picked between them by frame order. |
| No canonical input order | No ORDER BY anywhere; ties in other dedupes / dicts followed database row order. |
| Stored history had a hand repair the builder did not know | No Bovada rebounds/assists from EITHER source on 10-20..11-04; the daily job imitated it by patching the builder, the builder alone did not. |
| Mutable upstream rows | `player_game_log` rows were rewritten on 12-24 (team / game of 11 player-days). |
| Stale direction label | 10 PrizePicks Under legs were labelled demon with a factor below 1 (or goblin above 1). |

## 2. Rule adopted (builder `one_quote_per_side`, used by history and the daily job)
Per (date, player, market, line, book):
1. Odds API before ParlayAPI. ParlayAPI only fills what the Odds API lacks.
2. If one source has both sides, both come from it (no devig across sources).
3. Per side: main before alternate market, latest capture, event_id, player spelling, price. Stable sort.

Also: every read is put in a canonical order (`canon`); team/opponent of a team-day is the majority of its log rows.
Bovada: only the defective ParlayAPI rows are excluded (points/rebounds/assists up to 11-04, the audit's predicate; later only if the
payload text mismatches). Odds API Bovada is kept: on 10-23 and 10-28, 820 rebound/assist quotes differ from DK/FD/MGM/BetRivers by 0.013 on average, none by more than 0.15.

## 3. Rows changed (UPDATE only; no insert, no delete)
68,812 rows on 40 dates. Before-images: `nba_research.x2_legs_repair_before`; rebuilt values: `..._repair_new`; per-date compare: `..._repair_scan`.

| Group | Rows | p_mkt changed | newly priced | lost price | mean abs change | p95 | max |
|---|---|---|---|---|---|---|---|
| rebounds/assists 10-20..11-04 (clean Bovada restored) | 37,528 | 36,498 | 11,693 | 0 | .0043 | .013 | .110 |
| other rows 10-20..11-21 | 29,687 | 29,440 | 0 | 149 | .0031 | .011 | .094 |

(mean / p95 / max are over legs priced before and after.) 62 legs moved more than .05, none more than .15.
The 149 lost prices are points legs priced only by ParlayAPI Bovada.

| Other changes | Rows |
|---|---|
| team / opp / is_home and what follows from them (game_id, spread, total, b2b, opp_b2b, tip) | 1,867 rows, 11 player-days |
| line_type demon/goblin | 10 (11-18, 11-20, 11-22) |
| n_books / p_bov / p_dk / p_fd / p_mgm (column counts) | 37,609 / 49,684 / 9,566 / 5,951 / 797 |

Team repairs (log agrees with box-score minute totals: each team sums to 240/265 only with the player on the new side; sportsbook
events agree where they can tell the two apart): Middleton 2025-02-21 WAS; J.Collins 2025-10-22 LAC; C.White 2026-02-24 CHA;
Sexton 10-23 LAL; Claxton 11-08 CHI; Ingram 11-23 LAC; D.Murray 12-10 PHX; T.Harris 12-13 SAS; M.Porter Jr 12-13 NOP;
T.Murphy 12-13 BKN; A.Gordon 12-21 LAC (the game log was right, x2_legs was stale; production tables not touched).

## 4. Proof
- 10 dates (10-20, 10-23, 10-28, 11-04, 11-08, 11-12, 11-18, 11-20, 11-21, 12-21; 280,659 rows), built twice from differently shuffled
  inputs (game logs included): identical in every column, and identical to the stored rows (`label` det_* in `..._repair_scan`).
- 2026-27, 10-20..12-23: every date rebuilt. Apart from the rows above, no difference; no key only stored or only rebuilt.
- 2024-25: all 214 dates rebuilt, only 02-21 differed. 2025-26: 10-21..11-01, 12-05, 01-20, 04-10, 02-24 rebuilt, only 10-22 and 02-24 differed.
- Certification (`x2_legs_cert_daily`) re-run for the 37 repaired 2026-27 dates: 37/37 passed, 913,592 rows, 0 duplicate keys,
  0 captured after tip, 0 pending, 0 outcome differences from legs_graded_live. Before the repair these dates also passed:
  that certification never tested prices.
- Bovada: the traced mislinked legs (Drummond, M.Robinson 10-23; Sabonis 10-25; Antetokounmpo 10-30) are unpriced.

## 5. Daily drift check
After grading, the daily job rebuilds the newest graded date, compares every non-key column and writes stage `repro` (ok / mismatch,
count by column and app) to `x2_legs_runs`; a mismatch also adds a NOT REPRODUCIBLE flag to the cert row and a workflow warning.
First run: 12-23, 52,135 rows, 0 differences. It changes nothing. Pre-tip captured days can legitimately mismatch (section 6).
Mode `determinism` adds the shuffled two-build test for any date.

## 6. Still not reproducible, or not verified
- Upstream game logs, `pp_leg_price`, `pp_mined_leg`, name map and game lines are mutable and not versioned. A rebuild reads today's
  rows; the check above detects drift but cannot restore an old input.
- Pre-tip rows use names and teams as known before the game; rows the rebuild would later add to a captured app are not inserted.
- Player resolution uses the season's logs so far; a later namesake could turn a resolved name ambiguous.
- `nba/capture_parlay_props.py` still maps by market_key only (not changed here): the Bovada defect can return. The builder checks the text after 11-04.
- Not rebuilt-compared: most 2025-26 dates after 11-01 (team/opp checked by SQL against the logs for all of them) and the ungraded
  preseason dates 10-03..10-16 of 2026.
- Downstream results built on p_mkt for 10-20..11-21 before 2026-12-24 ~18:00 UTC used the old values (notably rankings of
  2026-27 early-season rebounds/assists). They were not re-run.
- Between about 17:21 and 17:33 UTC on 12-24 the builder on main was corrupted by a failed patch; fixed in commit 8f77873.
  The daily job did not run in that window.
