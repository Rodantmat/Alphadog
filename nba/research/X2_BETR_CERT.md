# X2 Betr payout certificate (2026-12-24, research only)

**Verdict: BETR IS NOT MAPPED.** The regular table is consistent in every stored reading. The all-LESS table is in doubt.
No probe was run. Nothing existing was changed. `nba/research_x2_betr.py` reproduces the break-even and top-5 numbers. Times are Pacific.

## 1. Quote timeline (every stored Betr reading)

Server quotes: `nba_market.betr_quote`, 1,800 rows (one row per entry rule: Perfect, Dynamic, Mystery, Race), from Betr's pricing query `ValidateEntryWithRules`.

| When | Source | Rows | Sizes quoted | All-LESS sizes | Any MORE | All-LESS | Status |
|---|---|---|---|---|---|---|---|
| 10-18 20:42 | run 39195748178 | 812 | 2-10, tiers, same game | 2-4 (same game 3) | standard | reduced | SUCCESS |
| 10-18 20:54 | run 39196649436 | 188 | 2-10, k-of-n LESS | 2-4 | standard | reduced | SUCCESS |
| 10-19 14:45 | run 39329595479 | 204 | 2-10, k-of-n | 2-4 | standard | reduced | SUCCESS |
| 10-19 14:50 | run 39330274523 | 224 | 2-10, k-of-n | 2-6 | standard | reduced | SUCCESS |
| 10-19 16:05 | run 39339030831 | 240 | 2-10, k-of-n | 2-10 | standard | reduced | SUCCESS |
| 10-26 17:12 | direct 40424706918 | 64 | 2-6 | 2-6 | standard | reduced | ERROR (games live), same prices |
| 10-26 17:16 | direct 40425203392 | 68 | 2-3, same-game | 2-3 | standard | reduced | mostly SUCCESS |
| 12-22 about 22:40-23:05 | app screen, `X2_APP_QUOTES_READ_2026-12-23.md` | - | 2-6 | **3 and 5** (points, regular) | standard | **standard** | screen read, nothing submitted |

No server quote is stored after 10-26 (`probe_betr_quote_engine.py` has left no rows).

Other records, **not** counted as quotes:
- `nba_score.ui_saved_slips` (Betr, 15 rows with `real_multiplier`): in all of them it equals the estimate, so it looks copied from the model.
  One row, slip 724 (11-29, `placed_reconcile`, 4 LESS Flex), says 6, where the lower table would be 5.5. Its provenance is unknown and it is not found in the two main docs. Weak.
- `betr_live_slips.model_multiplier` is the engine's own table, not Betr's.

### Tables

| n | Perfect standard | Perfect all-LESS | Dynamic standard (all/-1/-2) | Dynamic all-LESS |
|---|---|---|---|---|
| 2 | 3 | 2.75 | 2 / 0.5 | 1.75 / 0.5 |
| 3 | 6 | 5.5 | 3 / 1 | 2.75 / 1 |
| 4 | 10 | 9 | 6 / 1.5 | 5.5 / 1.25 |
| 5 | 20 | 18 | 10 / 2 / 0.4 | 9 / 1.75 / 0.25 |
| 6 | 35 | 31.5 | 20 / 1.5 / 1 | 18 / 1.25 / 1 |

The lower table is the lowest ever quoted and it never varied between quotes. Sizes 7-10 are in `pp_slip_rules['betr_payout_v1']`.

## 2. All-LESS verdict

| Question | Answer | Evidence | Confidence |
|---|---|---|---|
| Was there a reduced table? | Yes, Perfect and Dynamic, every size 2-10 | all server quotes 10-18, 10-19, 10-26. SUCCESS quotes: 2-10 (10-19), 2-3 (10-26) | High for those dates |
| Only when every pick is LESS? | Yes. One MORE restores the standard table | mixed quotes at 2-6 (k-of-n, 10-18/19; "1 MORE + LESS", 10-26) | High for those dates |
| Depends on prop? | Not seen. All-LESS legs: points, 2PT attempts, 1Q points, assists, 2PT made, 3PT attempts, FG attempts, rebounds | 11 points players, 1-4 players per other stat | Moderate. **PRA, 1H PRA, combos, threes made were never in an all-LESS quote** |
| Depends on player? | No variation seen | few players | Low to moderate |
| Depends on line type? | LESS exists only on REGULAR lines; alternate tiers are MORE only | board shape | High |
| Still in force? | **Undetermined** | latest server quote (10-26) reduced; latest observation (12-22, app screen, 3 and 5 picks) standard | - |

Note: `NBA_COMPASS` / `betr_payout_v1` say "9 stats tested". The `less_stat_*` quotes were 1 LESS + 2 MORE. They show a single LESS is not penalised; they do not test all-LESS per stat.

Three explanations for 12-22 are all open: Betr removed the discount after 10-26; the screen shows the standard table and reprices at placement; or the reading was off. The data cannot separate them.

### Per-leg pricing and same-game rules

| Item | Finding | Evidence |
|---|---|---|
| Regular legs | No per-leg multiplier. Flat table. "Dynamic" is Betr's name for flex | all regular quotes; app screen showed no leg multipliers |
| Non-regular tiers (BOOSTED, MINI, SUPER, BOOSTED_4, EDGE_1-4) | Priced per entry by Betr; EDGE lowers, boosted raises (e.g. 2 picks with one BOOSTED: perfect_boosted 6 vs 3; EDGE_1: 2.9 at 2, 4.25 at 3). MORE only | 10-18 only |
| Same game, opposite teams | No adjustment (2 picks 3x, 3 picks 6x). A 2.8x quote was on a live game | 10-18, 10-26 |
| Same team pair + another team (3) | 6x, no adjustment | 10-18 |
| Same team only | Refused: at least 2 teams | 10-26 |
| 4+ legs from a few games | Full table on MORE quotes (up to 10 picks) | 10-18 |
| Same player twice, void/DNP, Mystery Multiplier | Not mapped | - |

## 3. Probe: not run

| Script | Why not |
|---|---|
| `probe_betr_quote.py` / `probe_betr_quote_less.py` | boots a logged-in browser with the owner's session, has a CAPTCHA-click step (`uc_gui_click_captcha`), may renew and persist tokens, writes to `nba_market.betr_quote` |
| `probe_betr_quote_direct.py` | no browser and quote-only, but needs the owner's login token, renews and persists it to the credential store when near expiry, writes to `nba_market.betr_quote` |

Neither sends CreateEntry (by reading the quote scripts; `probe_betr_slip.py` and the harvester were only searched, not read in full).

**A safe probe needs:**
1. The owner's explicit OK to use the stored Betr session for a quote-only call (P3 already uses it for the daily board).
2. A new script: load the session, **do not renew** (stop if expired), send only `ValidateEntryWithRules`, never tap or solve anything, write only to `nba_research.x2_betr_quote`, print no token or header.
3. Pre-game events only (today 12-24 has no games; use the 12-25 board), with no NBA pipeline running.
4. Entries: all-LESS, all-MORE, 1 MORE + rest LESS at 2-6 (Perfect and Dynamic come back together); repeat all-LESS with PRA, 1H PRA, combos, threes made; 2 same-game variants.
5. The same all-LESS legs read on the app's entry screen within minutes, without submitting. This is what resolves the 12-22 conflict.

## 4. Re-pricing the Betr leads

### Break-even per leg (%, independent legs)

| n | Perfect A (standard) | Perfect B (all-LESS) | Flex A | Flex B |
|---|---|---|---|---|
| 2 | 57.74 | 60.30 | 61.80 | 66.67 |
| 3 | 55.03 | 56.65 | 57.74 | 59.21 |
| 4 | 56.23 | 57.74 | 55.03 | 57.40 |
| 5 | 54.93 | 56.10 | 54.25 | 56.63 |
| 6 | 55.29 | 56.27 | 54.56 | 55.71 |

### All-prop Under top 5 a day: slip ROI % (A / B)

Hit rate 57.74% in 2025-26 (885 legs) and 60.77% in 2026-27 (260 legs).

| Structure | 2025-26 | 2026-27 | Clears in both seasons under B? |
|---|---|---|---|
| Perfect 2 | 0.0 / -8.3 | +10.8 / +1.6 | no |
| Perfect 3 | +15.5 / +5.9 | +34.7 / +23.4 | yes |
| Perfect 4 | +11.1 / 0.0 | +36.4 / +22.7 | no (flat in 2025-26) |
| Perfect 5 | +28.4 / +15.5 | +65.8 / +49.2 | yes |
| Perfect 6 (needs top 7: 56.9 / 58.5) | +18.8 / +6.9 | +40.6 / +26.5 | yes |
| Flex 2 | -8.9 / -17.3 | -2.3 / -11.5 | no |
| Flex 3 | 0.0 / -4.8 | +10.8 / +5.2 | no |
| Flex 4 | +15.5 / +1.8 | +34.7 / +19.0 | yes, thin in 2025-26 |
| Flex 5 | +24.9 / +7.5 | +50.2 / +30.0 | yes |
| Flex 6 (top 7) | +20.2 / +9.6 | +36.2 / +23.9 | yes |

The 6-pick rows cannot use top 5: they use the stored top-7 Under rates (56.9%, 58.52%).

### 1H PRA Unders (watch list; 2026-27 only; top 10 = 58.0%, top 20 = 56.3%)

| Structure | top 10 A / B | top 20 A / B |
|---|---|---|
| Perfect 3 | +17.1 / +7.3 | +7.1 / -1.9 |
| Perfect 4 | +13.2 / +1.8 | +0.5 / -9.6 |
| Perfect 5 | +31.3 / +18.1 | +13.1 / +1.8 |
| Flex 4 | +17.1 / +3.2 | +7.1 / -5.7 |
| Flex 5 | +26.9 / +9.3 | +14.1 / -2.2 |

No all-LESS quote on a 1H PRA leg exists.

### One MORE leg to force the standard table

(n-1) Under legs plus 1 Over. The only stored Over rates are the all-prop Over ranks: top 1 = 55.9% / 55.8%, top 5 = 52.8% / 56.5%.

| Structure | 2025-26: mix vs all-Under under B | 2026-27: mix vs all-Under under B | Cost vs all-Under under A (25-26 / 26-27) |
|---|---|---|---|
| Perfect 3 | +11.9 vs +5.9 | +23.6 vs +23.4 | -3.6 / -11.1 pts |
| Perfect 4 | +7.7 vs 0.0 | +25.2 vs +22.7 | -3.4 / -11.2 |
| Perfect 5 | +24.3 vs +15.5 | +52.1 vs +49.2 | -4.1 / -13.7 |
| Flex 4 | +12.8 vs +1.8 | +26.3 vs +19.0 | -2.7 / -8.4 |
| Flex 5 | +22.1 vs +7.5 | +41.2 vs +30.0 | -2.8 / -9.0 |

(Over = top 1 pick of the day.) For these five structures the MORE leg must hit at least about 46-53% (2025-26) or 42-52% (2026-27) for the mix to beat all-Under under B; if Betr no longer discounts, the mix is pure cost.

### Read with care
- Legs are treated as independent. Same-day correlation and actual slip-level results are not tested.
- The band was found by searching many cells (`X2_FINAL_R1`: Betr main 2 of 198 cells above break-even and placebo, 1 also above the price placebo).
- 2025-26 multipliers for Betr are not stored per leg; the whole ROI rests on the flat table.
- Top 5 is per day, so one slip uses nearly the whole band; 2-team rule and whether Betr offers LESS on each leg at bet time apply.

## 5. What MAPPED would require (proposal only)

| Need | Detail |
|---|---|
| Daily quotes, at the betting window | Perfect and Dynamic 2-6; all-LESS, all-MORE, 1 MORE + LESS; every prop actually bet (incl. PRA, 1H PRA, rebounds, combos, threes); 1 same-game and 1 same-team variant; 1 entry per non-regular tier if ever used |
| Stored per leg | player, team, event, prop, period, line, side, tier, rule ids, status, to-win, quote time, board snapshot time; only SUCCESS counts |
| Screen check | same all-LESS entry read in the app, same day, at least on the first days |
| Gate | e.g. 5 slates, 0 mismatches between server quote, screen and module; any change reopens it |
| Settled proof | one real settled entry (paid amount), and one with a DNP/void, before void rules are trusted |
| Module | keep `research_x2_pricing` `conservative` (lower table) as the default until the gate passes |

## Not verified
Whether the discount is in force now; price at placement; all-LESS on PRA / 1H PRA / combos / threes made; void/DNP; Mystery Multiplier; same player twice; provenance of slip 724; correlation.
