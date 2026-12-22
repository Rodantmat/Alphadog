# SLIPS SCREEN HOOKUP MAP - nba_score.final_slips -> Slips screen (2026-12-22)

Status: READ-ONLY research. Nothing was written to any production table, workflow or worker. Sources read: `nba/main_ui/slips.js` (v1.4.x, sha 1534d8f), `board.js`, `pricing.js`, `client/slips.js.txt`, `nba/final_slips_build.py`, `final_slips_recheck.py`, `pp_payout_map.py` (SLIPQ), plus SELECT-only samples of the last 3-4 slates.

## 0. Findings that change the plan (read first)

1. **The screen never reads final_slips.** It reads five engine tables by (game_date, app) and nothing else (section 1). Legs are identified by `player_id` + `prop` + `side` + `line`; app deep-link ids are NOT stored on the slip, they are derived at view time from `nba_market.app_link_ids` by normalised player name + market key + side + line. So final_slips legs need NO app leg id and NO deep link column.
2. **final_slips legs are too thin for the screen.** Keys today: `pid, prop, side, line, mult, hre, sr, team` and (PP/UD pools only) `lt`. Missing and REQUIRED: `player` (full name; with a player_id but no matched board row the card shows `player_name = x.player` = undefined), `tier`, `factor`, `event_id`. 43 of 87 legs on 12-21 have no `lt` (the older test cands P2, U4, UV1-6, BT4, FL4, SL4 never set it).
3. **PrizePicks needs three side rows, not only a slip row**: a `live_strategy_state` row in state `active` (else label `SKIP - strategy <state>` and the card is hidden), a `live_slip_quotes` row (status 200) from the SLIPQ job, and the job only quotes `live_slips` rows with `status LIKE 'placed%'`. A PP slip with no quote shows `SKIP - waiting for PrizePicks' quote` and is HIDDEN (TEST_ONLY filter); the 10-minute "overdue" fallback only looks at `live_slips.placed_at`, so a row that is not in live_slips never becomes overdue. Owner rule 2026-10-22: nothing on the screen unless PP's own quote confirms it.
4. **Underdog final slips break the Flex rule today.** On 12-21 `ud_line_flags.prediction_market = true` on the window/close snapshots for Luke Kornet rebounds 6.5 (in U4 = Flex, UD2_1, UD2_3), Julian Champagnie pts_reb 19.5 (UD4_1 = Flex), plus Ryan Rollins pts_reb 20.5, Kris Dunn reb 2.5, Ousmane Dieng reb 3.5 (UD4 Flex), Sharpe reb 8.5 (U4). UD "Prediction" legs are Power/Standard only (owner 2026-11-14); `final_slips_build.py` has NO prediction/hide filter (board_roi has no such column). Hidden (`ud_hide`, not offered in the app) legs must also be excluded. Per-market check needed: `ud_line_flags` has several rows per player+line (one per base_market and snapshot); use `base_market` = the prop's UD market and the LATEST snapshot (a naive join over all markets overstates `hide`).
5. **Date trap.** The builder defaults DATE to `max(game_date)` of board_roi. Today (12-22 12:49 PT) board_roi still ends at 12-21 (built 12-21 21:45Z), so cands "for 12-21" were inserted on 12-22 (built_at 12-22 17:51-20:40Z, FORCE past the 6h age gate). All rows for 12-18..12-21 are same-day-after backfills, not live snapshots. Hookup must require `game_date = today PT` and `board_built_at` on the same PT date and after the injury snapshot.
6. Sleeper/Fliff/Betr legs: `mult` is null (derived from the UD pool); the screen needs the app's own per-leg multiplier (`factor`) to price Flex/Max. Betr has no board_roi rows at all (board_roi apps: fliff, prizepicks, sleeper, underdog).

## 1. What the screen reads (code paths)

`apiHighHit` -> snapshot in `nba_score.ui_slips_snapshot` (key slate_date + slate_mode, valid while fingerprint matches, max 6 h) -> `buildHighHit` -> `engineSlips`:

| App | Query (all `WHERE game_date = slate`) | Columns read |
|---|---|---|
| PrizePicks | `nba_score.live_slips s ... status NOT IN ('dup') ORDER BY strategy,k` | strategy, k, legs_json, size, structure, status, stake_weight, hits, payout, to_jsonb(s)->>'streak_note', ->>'unit_usd' (fingerprint also: placed_at, graded_at) |
| Underdog | `nba_score.ud_live_slips ORDER BY portfolio,composition,size,k` | portfolio, composition, size, structure, k, legs_json, stake, status, hits, payout |
| Sleeper | `nba_score.sleeper_live_slips` (looked up with to_regclass) | strategy, size, structure, k, legs_json, stake, status, hits, payout |
| Fliff | `nba_score.fliff_live_slips` | same as Sleeper |
| Betr | `nba_score.betr_live_slips` | same as Sleeper |

Side reads that gate or decorate a slip: `live_strategy_state` (strategy, state, live_cap - PP only), `live_slip_quotes` (PP quote, DISTINCT ON strategy,k), `classification_config` keys `stake_unit` (unit_usd=10, min_stake_usd=1, ud_play=true, play_from_day1=true, per_app units all $1), `sleeper_live` / `fliff_live` / `betr_live` (all enabled=true, play=true today), `nba_main_ui`; `nba_market.app_link_ids` (deep links), `nba_market.pp_board_row` (PP live goblin/demon check), `nba_market.ud_line_flags` (via board_scored `ud_pred`/`ud_hide`), `board_scored` + `board_true_hp` (leg probability/score/percentile; legs not found get `final_hp_derived` or no probability), `slip_next_legs` (sub candidates), `slip_leg_bank`, `nba_friend.pairs`, `nba_calendar.slate_games` (place-by), `final_hp_derived`.

Fingerprint (`slipsFingerprint`) hashes the five tables, quotes, board_scored, app_link_ids, injuries, configs, strategy state. **final_slips is NOT in it**: any new source must be added or the stored snapshot (up to 6 h) hides new rows.

## 2. Filters on the screen

- Play flags: Sleeper/Fliff/Betr show as PLAY only if config `<app>_live.enabled && .play` (else "paper", hidden). UD needs `stake_unit.ud_play = true`.
- Stake: `play_usd = unit x weight`; weight <= 0 -> `SKIP - not staked` (hidden); below `min_stake_usd` -> hidden. Unit: per-app `stake_unit.per_app.units[app].unit` (all 1) else `unit_usd` (10); PP prefers `live_slips.unit_usd` per row.
- Status text: PP hides labels containing shadow / week1_skip / week2_skip / capped / below_min / backup / quote_skip; UD hides status starting `shadow` / `stand_down` and portfolio `P4`; Sleeper/Fliff/Betr hide on stake 0 (shadow rows are stake 0, status `shadow`). Hidden = recorded, not shown, only a count note.
- PP quote gate (finding 3). PP live check on EVERY load (pp_board_row newest run): leg `pp_now` standard/goblin/demon/moved/missing; client unchecks and subs non-standard legs; demon is kept (owner 11-14), goblin kept only per 11-25 rule; pool legs must be `pp_kind = standard`, `line_type = regular`, not goblin/demon.
- UD: client `ppChanged` marks a `ud_prediction` leg inside an `entry_mode = flex` slip as `PREDICTION - NO FLEX` and swaps it; but the swap pool is empty for final slips, so the slip would shrink or drop.
- No single-leg slips (client drops slips < 2 legs); structure by `(flex|dynamic) -> flex else power`; `nbaModes`: PP power+flex 2-6; UD power only for n=2, power/flex n>=3; Sleeper same as UD; Betr power(Perfect)/flex(Dynamic); Fliff none (Max priced by `model_multiplier`).
- Place-by: min tip over the legs' games (player -> team via game log / nba_ref.players -> slate_games). Needs `player_id` (or a name resolvable in `player_name_map`).
- Order: place-by, then PLAY before SKIP, PP before others.

## 3. Production row samples (12-21, all columns)

- **live_slips** (PP): game_date date, strategy text, k int, legs_json jsonb, size int, structure text (power|flex), status text (placed*, graded, graded_shadow, graded_quote_skip, graded_void, graded_backup), hits int, payout float, profit float, placed_at tz, graded_at tz, stake_weight float, streak_note text, unit_usd float, payout_model float. e.g. H_NP102_6p k1 size 6 power status graded stake_weight 1 unit_usd NULL streak_note "quote sub: ..." payout_model 0 hits 4 payout 0 profit -1.
- **ud_live_slips**: game_date, portfolio text (H, C, P4, P5, T), composition text (e.g. `H_NU101_3f`), size, structure (flex|standard), k, legs_json, stake numeric (1 / "1.0"), status (live|shadow), absence_flag bool, built_at, graded_at, remaining int, hits, payout numeric, profit numeric. Live H rows: portfolio H, composition = strategy name, status live.
- **sleeper_live_slips**: game_date, strategy (H_NS101_6f ...), size, structure (flex|power), k, legs_json, stake numeric (live 1, shadow 0), status (live|shadow), model_multiplier 6.7313, flex_tiers jsonb {"4":0.1516,"5":0.7542,"6":6.7313}, built_at, graded_at, hits, payout, profit.
- **fliff_live_slips**: same minus flex_tiers, plus board_ts (null on H rows); structure `max`; model_multiplier e.g. 4.15.
- **betr_live_slips**: same as Fliff, board_ts set (2026-12-21T21:32:17Z), structure `perfect`|`dynamic`, model_multiplier 5.5.
- **live_strategy_state**: strategy, state (active), live_cap (1), days, slips, net, roi, ci_lo, leg_hit, drawdown, streak, pool_avg, hurdles jsonb, updated_at.
- **ui_saved_slips / ui_slips_snapshot**: written by the screen itself (save button / snapshot cache); never by engines.

legs_json shapes (per leg):
- PP: `{player, player_id, prop, side (Over|Under), line, tier "R", factor 1, cell, event_id "live-prizepicks-<date>-NBA_game_<id>", line_move, pf20?, p?, hit, void}`
- UD: `{player (normalised e.g. "nateament" or full name), player_id, prop, side, line, tier "R", factor 1, cell, p_hat, nv, nv_src, final_hp?, event_id "live-underdog-<date>-<id>", hit bool}`
- Sleeper: `{player, player_id, prop, side, line, tier "R", factor 1.33 (Sleeper leg multiplier), p, event_id, hit}`
- Fliff: `{player, player_id, prop, side, line, tier "R", factor 1.645 (Fliff leg multiplier), p, kind "main", roi, score_roi, team, matchup "PHI@CHA", event_id "live-fliff-<date>-<id>_c_p_204_prematch", ud_line?, hit}`
- Betr: `{player, player_id, prop, side, line, tier "REGULAR", factor 1, p, pf 0.5, team, event_id, hit}`
The screen consumes: player_id, player, prop, side, line, tier, factor, cell, hit, event_id, matchup (Fliff), ud_line (Fliff), p (Betr own line), x.hit==null -> push.

## 4. final_slips shape

Columns: game_date, app, cand, structure text (S2, F4, F5, P3, P4), legs jsonb, stake double (units, e.g. UD4 0.7), payout_note, board_built_at, built_at, status (pending|graded|void_review), hits, voids, profit (net units per $1), graded_at, legs_orig jsonb, recheck jsonb. PK (game_date, app, cand). Leg: `{pid, prop, side (Over|Under), line, mult, hre, sr, team ("nba_<teamid>"), lt (regular|higher_payout|lower_payout|goblin|demon)}`. Live cands in the builder: UD4 (primary, live), UD2, PP5, SL5, FL5 (all SHADOW; Sleeper/Fliff payouts UNCONFIRMED), Betr none. Other cands present (P2, U4, UV1-6, BT4, FL4, SL4) are track-only experiments.

## 5. Field-by-field mapping (final_slips -> production row)

Common leg mapping (all apps): `pid -> player_id`; `prop -> prop`; `side -> side` (Over|Under unchanged, screen runs sideIn); `line -> line`; `team -> team` (Fliff/Betr only); **DERIVE** `player` = `nba_ref.players.full_name` by pid (REQUIRED); **DERIVE** `event_id` from the board (PP: `pp_board_row` game id / UD: `board_snapshots` event id; only used for unmatched legs and display, `null` is accepted); `tier = "R"` (Betr "REGULAR"); `factor` = leg multiplier on that app (below); `cell = <cand>`; `hre -> p` (0-1) for Betr/Sleeper/Fliff, `p_hat` for UD; `sr/hre/mult` ignored by the screen (keep in `legs_orig`-style extras if wanted); `hit/void` written by the grader.

| Target column | PP live_slips | UD ud_live_slips | Sleeper | Fliff | Betr |
|---|---|---|---|---|---|
| game_date | game_date | game_date | game_date | game_date | game_date |
| strategy / portfolio | strategy = `FS_<cand>` (new name, no overlap with H_*) | portfolio `F`, composition `FS_<cand>` | strategy `FS_<cand>` | strategy `FS_<cand>` | strategy `FS_<cand>` |
| k | 1..n of cand suffix | 1..n | 1..n | 1..n | 1..n |
| size | len(legs) | len(legs) | len(legs) | len(legs) | len(legs) |
| structure | F5 -> `flex`, P3 -> `power` | S2 -> `standard`, F4 -> `flex` | F5 -> `flex`; P4 -> `power` | `max` (P4 = Max) | P4 -> `dynamic` (UNCONFIRMED) |
| legs_json | mapped legs, tier R, lt must be `regular` | mapped legs, prediction/hidden excluded | mapped legs + factor from `board_roi.mult` (sleeper) | mapped legs + factor from fliff board, matchup | legs at Betr's own line |
| stake / stake_weight | stake_weight = final_slips.stake (0.4 PP5) | stake = final_slips.stake (0.7 UD4) | stake (0 if SHADOW) | stake (0 if SHADOW) | stake |
| status | `placed` (live) / `placed_shadow` (not shown) / later `graded*` | `live` or `shadow` | `live` or `shadow` | `live`/`shadow` | `live`/`shadow` |
| model_multiplier | payout_model = `PAY` table (PP5 flex 5 = 10x top) | - | model_multiplier = top tier; flex_tiers = {"3":0.4,"4":2,"5":10} PP proxy (UNCONFIRMED, owner: never price before mapped) | model_multiplier | model_multiplier |
| unit_usd | NULL (screen falls back to per-app unit) | - | - | - | - |
| streak_note | payout_note | - | - | - | - |
| placed_at / built_at | placed_at = board_built_at/now | built_at | built_at | built_at (+board_ts) | built_at (+board_ts) |
| hits | hits | hits (+remaining = size - voids) | hits | hits | hits |
| payout | profit + 1 (multiple of stake) | profit + 1 | profit + 1 | profit + 1 | profit + 1 |
| profit | profit | profit | profit | profit | profit |
| graded_at | graded_at | graded_at | graded_at | graded_at | graded_at |
| voids | leg `void=true`, hit null | hit null | same | same | same |

Items that MUST be derived (not present anywhere in final_slips): player full name; leg `factor` for Sleeper (board_roi sleeper mult), Fliff (fliff board mult, matchup), UD (1, UD's modifier is priced by the screen from the board row); `tier`; event_id; Fliff `matchup`; **PP quote** (live_slip_quotes); **live_strategy_state row** (PP); **Underdog prediction/hidden flag** per leg; `lt` for legs of cands that lack it (treat missing as NOT regular -> reject for PP); app deep-link ids need nothing (derived at view time from app_link_ids; PP/Sleeper/Betr only; UD and Fliff have no links).

## 6. Rules that must hold (hard gates in the writer AND checked in the read view)

1. PP: every leg `lt = regular` AND PP odds_type `standard` in the newest `pp_board_row` run (app_link_ids.ids.odds_type or pp_board_row.odds); never goblin/demon as a regular line or as a swap substitute; reject missing `lt`. Slip must have a status-200 quote before it is shown.
2. UD: no leg with `prediction_market` (latest snapshot, matching base_market) inside a Flex slip; no `hide` legs anywhere; Standard/Power only at size 2 (no Power > 2; size 3+ must be Flex, per owner 11-02); Flex only regular lines.
3. No single-leg slips: build only full-size slips; on a leg drop the screen shrinks/drops per client rules; any row with < 2 legs is dropped.
4. Same rules per apps' deep checks: legs of started games excluded (writer must skip legs whose game tipped; screen also drops them), Out/Doubtful players excluded (final_slips_recheck handles; screen shows dnp_risk).
5. Never display SHADOW cands: status `shadow` + stake 0 (UD status `shadow`). Only UD4 is "live" per the builder header today.
6. Sleeper/Fliff/Betr payouts are UNCONFIRMED: keep them shadow until the multiplier mapping (build slips in each app, predict payouts, compare) is certified (owner rule).
7. One row per (game_date, app, strategy, k); first snapshot wins; board must be post-injury, same PT date as slate.

## 7. Wiring options and recommendation

**A. Insert rows into the five production tables** (new strategy names). Simple, zero worker change, but writes to production tables, mixes with the H_* sets already on the screen (exposure/duplicate legs: same players such as Kornet appear in both), needs live_strategy_state inserts for PP, and rollback = DELETEs on live tables. Not recommended.

**B (recommended): additive read path behind a switch.**
1. `CREATE VIEW nba_score.final_slips_screen` (new object): one row per final_slips slip carrying the target shape per app (app, strategy, k, size, structure, legs_json already mapped incl. player name/factor/tier, stake, status, hits, payout, model_multiplier, flex_tiers, built_at). The view holds the mapping and the gates (prediction/hide/regular/start/tip) so logic is in SQL, versioned in the repo.
2. `slips.js`: in `engineSlips` add `finalRows(sql, slate)` that selects the view only when `?src=final` (or tunable `nba_main_ui.final_slips.enabled`) and appends rows to `eng.pp/ud/sl/fl/bt` with `track = "FS <cand>"`; add the view's count/max(built_at)/md5(status|stake|hits) to `slipsFingerprint`, and use `slate_mode = "live_final"` so the snapshot cache key never collides with the existing rows. Existing code paths, tables and snapshots stay untouched; with the flag off the worker is byte-for-byte the same behaviour.
3. PP quote: extend the SLIPQ query (pp_payout_map.py line ~1172) to `UNION` the view's PP rows (read-only addition) so `live_slip_quotes` gets keys `FS_PP5:k`; the gate then works unchanged. Until that is in, PP final slips stay hidden by the gate (safe default).
4. Grading: final_slips grader already writes hits/voids/profit; the view maps them; nothing writes to live tables.
5. Writer fixes needed first (final_slips_build.py): add `player`, `tier`, `factor`, `event_id`, `lt` always, per-app own-board multipliers, UD prediction/hide filter, date guard (today PT, post-injury board), status `shadow` for non-live cands.

**Rollback**: set the flag off / revert the one commit of slips.js (auto-deploy) and `DROP VIEW nba_score.final_slips_screen`; the old screen, snapshots and tables were never modified. Snapshot rows for mode `live_final` can be deleted (they are ours). Roll-forward-safe: flag off restores the exact current screen.

## 8. Test plan (owner's real Chrome, per standing rule: validate by clicking, not sandbox)

0. Dry: SELECT the view for the last four slates; assert per app: size >= 2, no goblin/demon, no UD prediction in flex, every leg has player/tier/factor, stakes per cand, structure vs `nbaModes`. Diff leg counts vs final_slips.
1. Replay: open `.../slips?date=2026-12-21&src=final` (replay mode) in Chrome: cards render, names present, probabilities/percentiles resolved (unmatched legs counted in the note), multipliers equal the screen pricing for the same slip built by hand, place-by times correct.
2. Live: next slate after P3 + injury reports: confirm `UD4` cards PLAY at unit x 0.7, PP card appears only after the quote row exists (else `waiting for PrizePicks' quote`, hidden), shadow cands hidden with the "recorded not shown" count.
3. Click every control in Chrome: title deep link (PP/Sleeper/Betr), untick a leg, swap, save slips, refresh (snapshot served vs rebuilt), mobile layout. A leg turned goblin on PP -> subbed; a Prediction UD leg in Flex -> flagged, never shown as playable.
4. Exposure check against the H_* set on the same day (shared players across the two sets) before switching `src=final` to the default.
5. Rollback drill: flip the flag off, confirm the screen equals the pre-change payload byte-for-byte (compare `ui_slips_snapshot` fingerprint) .

## 9. Time estimate

- Writer fixes (enrich legs, own-board factors, prediction/hide/date guards): 3.5 h
- View + mapping SQL + dry assertions: 2 h
- slips.js read path + fingerprint + snapshot mode + labels: 3 h
- PP quote feed (SLIPQ union) + strategy-state handling decision: 1.5 h
- Grading/result mapping check: 1 h
- Chrome test pass (replay + live + rollback drill): 3 h
Total about 14 h (UD-only first cut, PP/quote deferred: about 8 h). Sleeper/Fliff/Betr stay shadow until payouts are certified.
