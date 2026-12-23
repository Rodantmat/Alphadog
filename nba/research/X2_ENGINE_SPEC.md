# X2 Phase 1 backtest engine (research only)

Files: `nba/research_x2_engine.py` (engine, no DB), `nba/research_x2_phase1.py` (driver), this spec. Pricing: `nba/research_x2_pricing.py`.
Tests: `python research_x2_engine.py`. Benchmark: `python research_x2_engine.py bench [legs] [days]`.

## 1. Launch (workflow `nba-research-run.yml`, script = `research_x2_phase1.py`)
| App | env |
|---|---|
| PrizePicks | `APP=prizepicks WRITE=1` |
| Underdog | `APP=underdog WRITE=1` |
| Sleeper | `APP=sleeper WRITE=1` |
| Fliff (pickem) | `APP=fliff WRITE=1` |
| Betr | `APP=betr WRITE=1` |

Sensitivity runs (separate TAG so the base run is kept): `APP=prizepicks INCLUDE_MODELLED=1 TAG=p1mod WRITE=1`,
`APP=underdog INCLUDE_DEFAULT=1 TAG=p1def WRITE=1`, `... SIGNALS=1 TAG=p1sig WRITE=1`, `... ONE_PER_PLAYER=1 TAG=p1one WRITE=1`.

| env | default | meaning |
|---|---|---|
| APP | required | prizepicks, underdog, sleeper, fliff, betr |
| WRITE | 0 | 1 stores results (rows of this APP + TAG are replaced) |
| TAG | p1 | run label |
| FROM, TO | all | game_date bounds |
| TABLE, COLMAP | nba_research.x2_legs | leg table; `logical:actual,logical:actual` renames |
| MAXN | 100 | deepest rank |
| MIN_N, MIN_DAYS, MIN_PERIOD_N | 40, 20, 10 | a band counts as tested; per-period minimum for bar / both-seasons flags |
| NEAR | -0.03 | near break-even floor for stored rows |
| K | 20 | placebo shuffles |
| BOOT | 1000 | bootstrap draws |
| INCLUDE_MODELLED, INCLUDE_DEFAULT, INCLUDE_PROMO | 0 | switch gated legs back in |
| PP_HALF_ONLY | 1 | PrizePicks half-point lines only |
| MIN_MINS | 0 | legs with mins_to_tip at or below this are dropped |
| EXCLUDE_LATE | 0 | drop late_capture legs |
| BASE_DEC | per app | decimal value of a 1.0x leg for flat leg ROI |
| HALF_LIFE, SEASON_FACTOR | 180, 0.5 | weight = 0.5^(age_days / h) * s^seasons_back |
| B_SPLIT | median B day | B1 / B2 boundary |
| RANKS | all | comma list of rank names or prefixes (`p_mkt,trh_leg`) |
| EXTRA_RANKS | none | numeric columns of the leg table to rank on (model scores), both directions |
| SIGNALS | 0 | 1 = curated as-of signals as extra ranks; all = every numeric player signal |
| LEVELS | psl,sl,l,all | prop x side x line_type; side x line_type; line_type; everything |
| BAND_STORE | compact | compact, grid, all (section 4) |
| MAX_ROWS | 120000 | row cap of x2_bands (the packed table stays complete) |
| ONE_PER_PLAYER | 0 | rank only each player's best line per group-day |
| WF_TRAIN_DAYS | 40 | first training block; later folds are calendar months |
| SLIPS | 0 | 1 adds a small slip-grid smoke test printed to the log |

## 2. Input
`nba_research.x2_legs`, one row per game_date, app, player, prop, line, side. Required: game_date, app, name_key, prop, line, side, line_type,
mult, mult_src. Used when present: season, playable, mult_model, team, opp, game_id, is_home, mins_to_tip, late_capture, won, void, p_mkt,
n_books, p_pin, p_dk, p_fd, p_mgm, p_bov, p_nov, p_px, hr5, hr10, hr20, hr_season, mean10, sd10, mean20, sd20, min5, min10, rest_days, gp,
spread, total, b2b, opp_b2b. Signals join: `x2_signals_player` on (game_date, player_id), `x2_signals_game` on (game_date, game_id).

Gates applied by `prepare_legs`:
- only the owner's five apps are accepted. `fliff_sb` (unidentified second Fliff feed, kept separate) and `pick6` are refused;
- `playable` false dropped; `line_type = promo` dropped;
- mult_src default, missing, modelled, price_derived dropped. `INCLUDE_MODELLED=1` brings back modelled (uses mult_model) and
  price_derived (Underdog 2024-25 modifiers derived from price);
- **Betr**: mult is NULL by design, so regular lines are priced as 1.0 (payout table); alternates have no price and stay out (their tier
  is not mapped to the pricing module's EDGE tiers);
- outcome: hit 1, miss 0, void -1 (stake back, excluded from hit rate); legs with no result and not void are removed;
- `mult` differs by app: PrizePicks and Underdog give a payout modifier relative to the table (regular 1.0), Sleeper and Fliff a per-leg
  decimal price, Betr nothing. Flat leg ROI = `won * mult * base_dec - 1`, base_dec = per-leg equivalent from the pricing module
  (PrizePicks 6-pick Flex 1.845, Underdog 2-pick Standard sqrt(3.5) = 1.871, Betr 5-pick Flex 1.843, Sleeper and Fliff 1). Flat leg ROI is
  a leg yardstick only; slip ROI comes from slip_payout.

**Coverage consequence of the gates:** Underdog `default` rows are almost all of its regular lines (232,942 of 252,097 on 2026-12-23), and
2024-25 apart from about 1,000 captured rows is `default` or `price_derived`. PP goblin/demon rows are mostly `modelled`. The base run
therefore has little prior-season evidence there; compare with the p1def / p1mod runs (2024-25 Underdog needs both switches) and label such
findings as sensitivity only.

## 3. Method
- **Ranks** (`rank_registry`, about 260-330 names, higher = better): market probability and edge; multiplier both ways; each book's
  probability, edge and gap to consensus; disagreement; sharp; hr5/10/20/season (and cold, edge, blends with market, shrunk); line versus
  mean10/20 z and percent; coefficient of variation; median z (with signals); minutes trend and level; rest; total; spread; consensus of
  rankers; board trailings `trh_{key}_{w}` for keys leg, exact line, line type, player, player-side, home/away, vs opponent, opponent allows,
  team, market, windows 5/10/20/all board days, plus their edge, shrunk, cold forms and streaks `trk_{key}`. Trailings use earlier days only
  and are built on the full board history before the multiplier gates.
- **Bands**: per level group and rank, legs are ordered inside each day; every top N and every band i..j up to MAXN is measured.
  Tie break is an outcome-independent hash.
- **Periods**: 2425, 2526, 26A (to 2026-11-08), 26B (from 11-09), 26B1, 26B2, 2627. `bar_pass` = 26A > 30% and 26B > 45%;
  `pos_both` = 2526 > 0 and 2627 > 0.
- **Gates**: (a) K strict shuffles of outcomes inside day x prop x line_type x side x multiplier bucket (5% log bins): per band
  `placebo_p`, per group-rank and per run the count passing by luck and the best luck z; (b) walk-forward: choose on earlier folds, measure the
  next month (`wf_best_*` = best band of the group-rank, `wf_pos_*` = all bands positive in training; in wf_pos a leg is counted once per band);
  (c) 7-day block bootstrap CI; (d) ROI without the best 3 days; (e) `neigh_pos` = share of adjacent bands with positive ROI;
  (f) day-clustered t, one-sided p, Benjamini-Yekutieli over the run's whole family, expected maximum null t (`null_max_t`);
  (g) the multiplier gates above.
- Limits: placebo p cannot go below 1/(K+1); bands are nested and ranks overlap, so the family size overstates independent trials (the BY
  value is conservative); walk-forward chooses by z = profit / sqrt(n).

## 4. Output tables (created by the driver)
- `nba_research.x2_bands`: tag, app, level, prop, side, line_type, rank_key, kind (top/band), i, j, n, days, voids, hit, avg_mult, roi, roi_w,
  n_eff, roi_/n_ per period, bar_pass, pos_both, roi_ex3, boot_lo, boot_hi, neigh_pos, t, p_raw, p_by, null_max_t, placebo_p.
  A band qualifies for storage if tested and (roi >= NEAR, or weighted roi >= NEAR, or 2627 roi >= NEAR, or bar_pass, or pos_both).
  `compact` keeps qualifying tops at depths 1-10,11,13,15,16,20,21,25,26,30,31,40,41,50,51,75,76,100, every maximal band (not inside a wider
  qualifying one), and the best by z and by ROI; `grid` adds all qualifying tops and bands on those edges; `all` stores everything.
- `nba_research.x2_bands_packed`: tag, app, level, prop, side, line_type, rank_key, blob = per period and rank position (n, wins, voids, pnl,
  sum mult), zlib float32. Lossless: `band_from_pack(blob, i, j, period)` and `qualifying_bands(blob, ...)` rebuild any band.
- `nba_research.x2_bands_placebo`: one row per level, group and rank with real vs shuffled pass counts (pos, bar, both), max z, walk-forward;
  plus the row rank_key `__ALL__` with run totals.

## 5. Engine functions
| Function | Purpose |
|---|---|
| Opts(**kw) | run options (defaults in Opts.DEFAULTS) |
| standardise, period_of, prepare_legs(raw, app, opts, colmap) | column mapping, periods, gates, outcome, flat value; returns (frame, info) |
| add_board_trailing(df) | as-of trailings from the board history |
| rank_registry(df, extra) | every rank quantity |
| tie_hash, group_ids, rank_positions, band_index, day_group_pos | ranking primitives |
| Shuffler, shuffle_strata, leg_pnl, day_weights | placebo and weighting |
| t_stat, p_one_sided, by_adjust, expected_max_null_t, block_bootstrap_ci, roi_ex_best, risk_metrics, fold_of_days, walk_forward_matrix | gates on days x variants matrices (bands, slips or portfolios) |
| LegBandEngine(df, dates, opts).run(ranks, levels) | step 1-3; returns bands, summary, blobs, family size |
| pack_positions, unpack_positions, band_from_pack, qualifying_bands | packed store |
| band_mask(df, rank, i, j, level, prop, side, line_type, mask, score) | legs of a band (filters applied before ranking) |
| standard_conditions(df, ranks, extra_cols) | home/away, rest, b2b, spread, total, form, market, minutes, signal percentiles, second-rank tops |
| layer_search(df, base_mask, conditions, max_k=3) | every AND of 1-3 conditions: n, hit, roi, uplift, placebo p; attrs hold the luck distribution of the best uplift |
| Legs, app_rules, Exposure, compose_day, pool_by_day, build_slips | slip construction |
| grade_slips(L, structure, slips) | every slip through research_x2_pricing.slip_payout (conservative), identical calls cached |
| daily, strategy_metrics, day_periods, run_slip_grid | per-strategy slips, slips/day, units, ROI by period, losing days, losing streak, drawdown, drought, ex-best-3, weighted ROI, bootstrap, BY, placebo, neighbours, walk-forward |
| portfolio(members, dates, max_slips_day), greedy_portfolio(PNL, STK) | cross-strategy exposure, daily cap, risk metrics, correlation |
| synthetic, run_tests, bench | test data, tests, benchmark |

Compositions: chunk (top-k chunks), wheel / wheel2 (1 or 2 core legs), combo (round robin of the best n+2 under caps), greedy_ev, mix_prop,
mix_side, mix_game, spread (strong legs dealt across slips).

Exposure defaults (`app_rules`): distinct players in a slip; each leg in one slip; two teams where the app requires it; PP max 2 slips per
player; UD drop a slip sharing 2+ players; Sleeper and Fliff sharing 4+; Fliff one leg per game; **Underdog at most one player per team per
slip** (`max_per_team=1`; a leg with unknown team is not used). `max_avg_spread=8` (the earlier spread skip
rule) is off unless passed. Structures: PP power and flex 2-6; UD standard 2, 3 and flex 3-6; Sleeper max 2-6 and flex 3-6; Fliff max 2-6;
Betr perfect and dynamic 2-6. UD 3-pick standard is approved only for top rebound Unders, so treat other UD standard-3 results as research.

## 6. Pricing module against the app reads of 2026-12-23 (X2_APP_QUOTES_READ)
Agrees (asserted in the unit tests): Underdog Standard 3.5/6.5/12/20/35; Underdog Flex 3: 3.25/1.09, 4: 7.2/1.4, 5: 10/2.5, 6: 25/2.6/0.25;
Betr Perfect 3/6/10/20/35; Betr Flex 2: 2/0.5, 3: 3/1, 4: 6/1.5, 5: 10/2/0.4, 6: 20/1.5/1; Fliff Max floor2(product).
Differs (the pricing module was not changed):
- Underdog same team: two same-team picks become a "Prediction" (2.87-3.55x for 2 picks, no Flex), and a same-team pair inside a 3-4 pick
  cuts Flex by x0.90. The module has no team rule. The engine avoids the case by default; with `max_per_team=None` such slips are mispriced.
- Underdog same game, opposing teams: the app cut Max by x0.963 and left Flex unchanged (one 3-pick). The module (conservative) applies
  x0.86 to every same-game slip, so these slips are understated.
- Underdog Flex partial tiers: the module multiplies the HIT legs' modifiers only; the app read ("2 correct up to 1.14x") fits that but did
  not settle it.
- Betr all-under: the module pays a lower table (Perfect 5.5 at 3 picks, 18 at 5); the app read showed the normal 6x and 20x. Conservative
  results for all-under Betr slips are understated.
- Fliff Flex / SuperFlex exist in the module but are not run (Max only).

## 7. Not yet covered
- No driver for steps 4-6 at scale: layer_search, run_slip_grid and portfolio are functions; a later script has to pick base bands and pools.
- Pools picked on the full history and then backtested on it are in-sample; choose pools walk-forward (x2_bands_packed holds totals by period,
  not by day, so rebuild from the leg table with a date cut).
- Line drift, pulled legs, substitutions and shrink rules; goblin/demon mixing restrictions on the screen; Underdog prediction legs; Betr EDGE
  tiers; Fliff Flex; late-news vetoes.
- Model scores (hit_rate_est and others) are not in x2_legs; pass them with EXTRA_RANKS once joined.
- Season weights are fixed by HALF_LIFE and SEASON_FACTOR, not fitted; weights are by day age, not games.
- Stake sizing, SPA / reality check, deflated Sharpe, probability of backtest overfitting.
