# X2 FORWARD REGISTRY - frozen shadow rules (paper only, nothing is ever placed)

**Freeze timestamp: 2026-12-24 16:13 UTC (08:13 PT)** - the commit of this file. No forward selection existed before it.
Script `nba/research_x2_forward.py` (its `RULES` table is the executable form). Log `nba/research/X2_FORWARD_LOG.md`.
**Nothing in a rule may change after this. A changed rule is a new rule id.** All of these are leads picked after many cuts of the back data; none is certified.

## Common to every rule
- **Legs:** one game date assembled by `research_x2_legs_build.process` from the `window` board snapshot (latest capture before the day's first tip; else latest before the leg's own tip, `late_capture`). Same code as `nba_research.x2_legs`.
- **Eligible:** player id resolved; `playable` not false; `line_type` not `promo`. Underdog / Fliff sportsbook need a multiplier. Live captures carry `mult_src=captured`; placeholder (`default`) multipliers only exist in backfilled history.
- **Rank:** score descending; ties by md5(date|player_id|prop|line|side). **One leg per player per day per rule** (best-ranked kept). Top N.
- **No outcome is used to select.** A player who does not play, or a push, is a void (not replaced).
- **Score `mkt`:** the leg side's de-vigged market probability `p_mkt` (legs without one are not eligible). Same order as the study's recalibrated price (monthly intercept + slope, positive slope).
- **Score `base`:** the x2_base2 board-agnostic baseline probability of the side (negative binomial / gamma + monthly calibration map), rows with `asof_universe` only. The baseline is a parameter (`BASE_SRC`): `x2_baseline_v2` if it exists with the same layout, else `x2_base2`. Every pick stores `baseline_src`; results from different sources are reported separately and never pooled.
- **Selections are stored first** (`nba_research.x2_fwd_picks.created_at`), graded later from box scores with `grade_board_outcomes.BASE`. A (rule, date) once selected is never selected again.
- **Flat ROI per leg** pays 1/break-even on a hit, -1 on a miss, 0 on a void. It is a per-leg equivalent, not a slip result.

## Rules
Back-data figures are hit % (legs), as printed in the source document. BE = per-leg break-even assumed.

| id | frozen definition | BE % | 2024-25 | 2025-26 | 2026-27 (to 12-22) | source |
|---|---|---|---|---|---|---|
| R1 | Underdog `regular` (multiplier 1.0) Under, prop `pra`, score mkt, top 5 | 53.45 / mult | 56.3 (844) | 56.6 (1,011) | 59.3 (231) | X2_RESID_R1 |
| R2 | same, `rebounds`, top 5 | 53.45 / mult | 54.6 (775) | 55.1 (933) | 57.1 (170) | X2_RESID_R1 |
| R3 | same, `points`, top 5 | 53.45 / mult | 53.6 (841) | 55.6 (1,010) | 58.6 (210) | X2_RESID_R1 |
| R4 | PrizePicks standard (not alt, goblin or demon) Under, props pooled: blocks, steals, stocks, turnovers, oreb, dreb, personal_fouls, fta, ftm, two_pointers_attempted/attempts/made, threes_attempted, fga, fgm, fantasy_points; score base, top 5 | 54.2 | 55.1 | 57.0 | 58.6 (295) | X2_PERIOD_R1 watch list |
| R5 | PrizePicks standard Under, `blocks`, base, top 2 | 54.2 | 53.4 (326) | 57.5 (379) | 59.6 (114) | X2_PERIOD_R1 / X2_BASE2_R1 |
| R6 | PrizePicks standard Over, `rebounds`, base, top 3 | 54.2 | 52.3 | 55.0 | 58.8 (177) | X2_BASE2_R1 |
| R7 | Underdog non-alternate Under (any payout modifier), `points_h1`, base, top 5 | 53.45 / mult | - | - | 64.8 (193), BE 58.0, ROI +11.3 | X2_PERIOD_R1 |
| R8 | Betr non-alternate Under, `pra_h1`, base, top 10 | 54.25 (assumed; no multiplier in feed) | - | - | 58.0 (517), ROI +7.0 | X2_PERIOD_R1 |
| R9 | Fliff sportsbook Under, `rebounds_q1`, any rung, base, top 10 | 1 / stored decimal price | - | - | 65.3 (478), BE 61.5, ROI +6.7 | X2_PERIOD_R1 |
| R11a | PrizePicks standard Under, `rebounds`, base, top 7 | 54.2 | 54.9 | 56.0 | 56.2 (413) | X2_BASE2_R1 |
| R11b | same, top 10 | 54.2 | 53.3 | 55.1 | 56.3 (588) | X2_BASE2_R1 |
| R10 | Side leaned by the at-line availability projection (level-fixed median), where projected minutes - last-10 minutes >= 4 and abs(projection - line)/sd20 >= 0.5; PrizePicks-else-Underdog regular main line, one row per player-prop-day, best disagreement per player | PP 54.2, UD 53.45 | 51.1 (699) | 55.4 (918) | 67.2 (250) | X2_AVAIL_R1 - **registered, NOT SCORED** |

## R12 (added later; freeze timestamp 2026-12-24 16:28 UTC, before any R12 forward selection existed)
Added at the orchestrator's request, from `nba/research/X2_ALT_R1.md` ("Forward-track only") and `nba/research_x2_alt.py`. R1-R11 are unchanged.

| id | frozen definition | BE | back data (flat ROI at multiplier) | source |
|---|---|---|---|---|
| R12 | Fliff **pick'em** Under, props `steals`, `blocks`, `stocks` (line type regular or alternate, `playable`, multiplier > 0 and not `default`): **every** leg whose raw x2_base2 P(Under) (with x2_base2's own monthly calibration map, without the alt-line recalibration) is above its own break-even. No top-N and no one-leg-per-player cap. | best of Fliff Max 2-6 with neutral 1.80 fillers (the study's `be_grid`, copied into the script); about 1 / multiplier | 10-20..11-20: +4.6% (637 legs, 25 days, hit 56.7 at 1.94); 11-21..12-22: +4.9% (719, 28 days, 55.8 at 1.97); about 26 legs a day; random control -3.3 / -6.4 | X2_ALT_R1 |

- Weakness, as the source states it: fails Holm and Benjamini-Hochberg, found with a model added after the first run, one season, day-clustered standard error about 4-5 points per half.
- One difference from the study: the tracker's common convention uses baseline rows with `asof_universe` only; the study did not filter on it. The check prints both.
- Legs of the same player (steals, blocks, stocks) are correlated, so read the day-clustered p-value, not only the plain one.
- 2026-12-22 is inside the study's stated second half, so it is not unseen evidence for R12.

## R13-R15 (added later; freeze timestamp 2026-12-24 17:33 UTC). Registered, **NOT SCORED YET**
Added at the orchestrator's request. No forward selection exists for them and past days are not selected retroactively. The definitions are the code at these blob shas: `research_x2_under.py` 5225bc9d, `research_x2_verify.py` 44110d44, `research_x2_betr_under.py` ebba77e0, `research_x2_final.py` 61744b37. All drop to one leg per player (name key) a day and keep voids in the ranking.

| id | frozen definition | BE % | back data (flat ROI) | source |
|---|---|---|---|---|
| R13 | PrizePicks regular Under, `rule(pool, "orig")`: legs with a final-HP row and finite break-even, ranked by baseline P(Under) = base2 plus at-line availability adjustment (`1 - p_adj`), ties by name key then line, **top 20** | 55.03 | +1.6 / +2.0 / +4.3 (2024-25 / 2025-26 / 2026-27) | X2_UNDER_R1 |
| R14 | `agree50+n10`: as R13 but first drop legs whose exact-line sportsbook price gives Under < 50% (legs with no exact price stay), **top 10**. In forward use the price must be stamped **at or before the board snapshot** (the back data has a 2.2-minute median lookahead on it) | 55.03 | +2.2 / +3.6 / +8.3 | X2_UNDER_R1 |
| R15 | Betr regular Under, **top 5** by final HP (`research_x2_final`, the month's walk-forward parameters), ties by HP, name key, line. Old and new markets logged separately | 55.03 | dev +5.8, validation +3.6, final test +9.5 (interval includes zero); on props that existed in 2025-26, 2026-27 is -3.0 | X2_BETR_UNDER_R1 |

Why not scored: all three need `x2_base2` and `x2_avail_minutes` rows for the day, and both end at 2026-12-22. No as-of daily scorer for them is wired into the tracker.

## R16-R25 (added later; freeze timestamp 2026-12-24 18:01 UTC). Registered, **NOT SCORED YET**
No forward selection exists for them; past days are not selected. The definition of each is the code at these blob shas: `research_x2_apps3.py` 720e42cd (R16-R22), `research_x2_newmkt.py` 30207418 (R23-R25), `research_x2_final.py` 61744b37.

**Common to R16-R22.** Playable legs, not promo, multiplier > 0. One leg per player a day inside the rule's cell, voids stay in the ranking, ties by name key, prop, line. Payout `pm` = multiplier (Sleeper, Fliff, Fliff sportsbook) or modifier / 0.5358 (Underdog); the leg's break-even is 1 / `pm`.
**Price-aware probability `p_r1`** (part of R16-R20 and R22): per-app ridge logistic (lambda 30, `recal(K, "r1")`) on final HP, baseline, market, the leg's own price with hinges, and side. **Fit window: that app's graded legs from 2026-10-20 up to, not including, the Monday of the scored day's week** (at least 2,000 legs); refit weekly, only on data before the scored day. EV = `p_r1` x `pm` - 1. Final HP uses the latest stored monthly parameters not later than the day's month.
**Price terciles** are frozen from development data (multiplier cut points low/mid/high): Underdog 0.895 / 1.06, Sleeper 1.74 / 2.14 (low is <= the first, mid <= the second).

| id | study id | app | rank | side | family, price | top | final-period ROI % [95%] (legs) |
|---|---|---|---|---|---|---|---|
| R16 | U1 | underdog | EV | Under | all | 10 | +2.0 [-8.7, 12.1] (202) |
| R17 | S1 | sleeper | EV | Over and Under | all | 10 | +2.4 [-9.7, 15.6] (201) |
| R18 | F1 | fliff pick'em | EV | Over and Under | all | 10 | +7.7 [-9.0, 25.4] (206) |
| R19 | B1 | fliff sportsbook (parlay pricing assumed = pick'em) | EV | Over and Under | all | 10 | +7.8 [-6.1, 20.3] (200) |
| R20 | S5 | sleeper | EV | Under | fantasy, mid | 5 | +26.7 [12.0, 40.7] (102) - **grading assumes Sleeper scores fantasy points with the NBA formula: UNVERIFIED** |
| R21 | U4 | underdog | raw baseline x `pm` - 1 (no recalibration) | Over and Under | defense (stl, blk, stocks), mid | 5 | +12.6 [-8.3, 33.2] (99) |
| R22 | F3 | fliff pick'em | EV, only EV > 0 | Under | defense | 10 | +11.6 [-5.8, 31.0] (111) |

**Common to R23-R25** (X2_NEWMKT_R1). Pooled = PrizePicks, Underdog, Betr, Sleeper, Fliff pick'em (not the Fliff sportsbook); eligible legs and break-even as `prepare()` in the script. Rank by EV = availability-adjusted baseline probability / leg break-even - 1 (R25: by the probability itself); one leg per player a day; ties by name key, app, prop, line. No recalibration. Unpriced = no sharp price at the exact line; new market = the app had no such prop before 2026-07-01.

| id | rule | side | top | December ROI % [95%] |
|---|---|---|---|---|
| R23 | `pooled_defense_unpriced_under`: unpriced stl, blk, stocks, dreb, oreb | Under | 10 | +19.8 [4.2, 35.3] |
| R24 | `pooled_unpriced_under`: all unpriced | Under | 10 | +11.9 [-0.3, 23.7] |
| R25 | `pp_newmkt_over`: PrizePicks regular, new markets | Over | 5 | +14.6 [-3.2, 33.4] |

Why not scored: all ten need `x2_base2` and `x2_avail_minutes` rows for the day (both end 2026-12-22), and the tracker has no as-of final-HP scorer or weekly refit.

## Market class and sharp price (logged for every pick of every scored rule, with its multiplier and break-even)
Underdog uses the Betr list (the same props); Sleeper, Fliff and the Fliff sportsbook had no history, so `old` there means the prop was on that list.

## Market class and sharp price, as first registered for PrizePicks and Betr
`market_class`: `old` = the app had that regular-line prop in `x2_legs` before 2026-07-01, else `new` (lists frozen in the script, `OLD_MARKETS`). `sharp_price` = a sportsbook two-way price existed at the exact line. Added as logging only; no rule changed. Picks stored before this get the class on the next run; their `sharp_price` stays empty.

## PrizePicks goblin and demon legs
No rule here selects them. If any future rule does, it is graded on **captured** quotes only, never modelled ones (X2_ALT_R1: modelled multipliers overstate real quotes on the legs they select). The script enforces this.

## Choices I had to make (the documents do not fix them)
- R11 "top 7-10": registered as two rules, top 7 and top 10.
- The one-leg-per-player cap is new for R4 (pooled props) and R9 (rungs); the source studies did not apply it.
- BASE2 and PERIOD ranked only legs that were later graded (a did-not-play leg silently left the pool). The frozen rules cannot know that, so they void it.
- R7-R9 period studies used a single season (Oct-Dec 2026) and the break-even for R8 is an assumed Betr payout.
- R10 cannot be scored: `research_x2_avail.py` walks completed games only and stores minutes and rate multipliers, not the projection or an as-of daily run. It needs a daily availability projection before any forward selection is possible.

## Evidence labels (stored per pick)
`forward` = stored before the day's first tip (the only truly pre-registered evidence). `pre_freeze_maybe_seen` = 2026-12-22 (no rows in x2_legs, but inside the stated windows of several studies). `pre_freeze_unseen_by_studies` = 2026-12-23 (played before the freeze; in no study's leg data). `stored_after_tip` = any later date selected after its first tip.

## R26-R39 (added 2026-12-24; freeze timestamp 2026-12-24 19:30 UTC; code commit 6b1d052f, script blob 991505f1)
R1-R25 are unchanged: the script change replaces only the `__main__` block and adds code above it; every R1-R25 definition hash is the same before and after. No forward pick existed for R26-R39 at freeze.

**Definition hash** = sha256 of the rule's definition in the script (`NEW_RULES`: id, code, kind, app, side, top N, source, exact text, parameters; `def_hash`). Stored with the freeze time in `nba_research.x2_fwd_rules` (R1-R25 are stored there too, hashed from `RULES` / `NOT_SCORED`). A new rule whose hash differs from the stored one is not selected. The hash covers the definition, not the code.

**Common.** A new rule writes a real pick only when stored **before the day's first tip**, for dates from 2026-12-25; a past date is never written as a pick (`missed_pre_tip`). A missing input gives status `input_missing`, note `not scored: input missing - ...`, and is retried. One leg per player a day. A did-not-play or a push is a void, never replaced.
`PP base` = PrizePicks Under, `ltype` regular, leg of `x2_daily_final` with `pre_tip` true, player id, `hp`, `p_adj`, `break_even`; ranked by `p_adj` (availability-adjusted baseline P(Under)) high to low, ties name key then line (the R13 `orig` rank).

| id | exact definition | one-line rationale | study | computable daily | def hash (first 16) |
|---|---|---|---|---|---|
| R26 X2G-R13S | PP base top 20 after PP strict gates: drop line harder than other apps or sportsbook by 0.5+, `p_mkt` < .50, `p_adj` < .52, adjusted-mean gap < 0, unfavourable opponent position defence, unfavourable opponent allowance; gates before top N; a missing input keeps the leg | strict vetoes on the R13 list | X2_GATES_R1 | **no** | 87b197667ac08f08 |
| R27 X2G-PPU10S | the same gates, top 10 | strict vetoes on the top 10 | X2_GATES_R1 | **no** | 15b4f28b16642f9f |
| R28 X2G-R15S | Betr Under top 5 by final HP (R15) after line-harder, `p_mkt`, `p_adj`, gap gates | strict vetoes on R15 | X2_GATES_R1 | **no** | de18ac63efd141b9 |
| R29 X2G-HYG | every unranked PP and Betr Under leg after line-harder, `p_mkt`, `p_adj`; every Underdog Under leg after line-harder, `p_adj` | do-not-use filter, expected near break-even | X2_GATES_R1 | **no** | f82ec04b94087910 |
| R30 | PP base top 20, **then** drop whole-number lines, no refill | half-point legs ran below whole lines inside the same selection | X2_VERIFY_R2 | yes | ffca383d90a5ed0d |
| R31 | the same at top 10 | same, shallower rank | X2_VERIFY_R2 | yes | 0402b3b1fb91a1a0 |
| R32 | PP base restricted to half-point lines **before** ranking (refill), top 10 | control; about zero in the studies | X2_VERIFY_R2 | yes | a209c03be577cb86 |
| R33 | the same at top 20 | control | X2_VERIFY_R2 | yes | da4325b87ae1086e |
| R34 | PP window-board Under legs (regular, playable, not alt) ranked by the uncalibrated minutes-mixture P(Under, no push): node ratios from layer D player-games in earlier months, layer D mean of the day, `x2_dist_params` run `final` family `mix` (latest month <= slate month); ties player id % 997; top 10 | another outcome distribution picks a different top 10 | X2_DIST_R1 | yes | 0b7d19fb2c6648df |
| R35 | 6A derived line high, Under: child props pooled over PP, Underdog, Betr, Sleeper, Fliff; line - parent line x player's share over the last 20 games >= 0.5; rank gap/sd; top 10. Baseline row for eligibility: `x2_base2` else `x2_daily_base`. The study's outcome-based app x prop filter is not applied | derived lines set high against the parent; failed dev, passed December only | X2_R5TEST_R1 | yes | c270f3aa86d69f19 |
| R36 | Betr regular Under, half-point lines only (before ranking, refill), rank `hp`, top 5 | R15 on half-point lines | X2_VERIFY_R2 | yes | 977907615f4aeb6e |
| R37 | Underdog regular Under, rank `hp` / break-even - 1, one per player, then one per team, top 15 | less same-game correlation | X2_BADDAYS_R1 | yes | deccb28d928831b5 |
| R38 | PP base, then one per team, with refill, top 20 | passed the bad-day study's pre-registered rule | X2_BADDAYS_R1 | yes | 2c16544c12d664a8 |
| R39 | PP base ranked by P(win) = `p_adj` x (1 - P(push)); push only on whole lines, from layer D (`x2_bv2_price`); whole lines allowed; top 20 | a push is not a win | this variant was requested; X2_VERIFY_R2 whole-line finding | yes | 0f1559809839e200 |

Why R26-R29 are not computable: `x2_signals_player` (opponent defence, allowance, sportsbook main line) ends 2026-12-22 and the availability-adjusted mean behind the gap gate is not stored in `x2_daily_final`. Gate code and features are at `research_x2_gates.py` ee6dee41 and `research_x2_layer2.py` d9076e72.

**Added for every rule's picks** (`x2_fwd_picks`, selections untouched): `app`, `whole_or_half` (`other` = a line that is neither, such as a fantasy line of 38.55), `priced`, `prop_group`, `official_status` (W/L/V/T/N), `official_flags`, `official_src`: `x2_settle_legs` when the leg is there, else `box_only` from the box score. A `box_only` row is replaced once the settlement table has the leg. `result` stays the box-score grade.

## R40-R51 (added 2026-12-24; freeze = first registration, 2026-12-24 23:48:50-51 UTC; code commit b295bfce, script blob 6ccab513)
Appended as one block before `__main__`; it wraps `register` / `run_new` / `dry` / `forward_new`. R1-R39 code, definition hashes, freeze times and stored picks are unchanged (hashes and a row fingerprint of `x2_fwd_picks` compared before and after). Frozen time = database clock when the rule row was first written. No forward pick existed at freeze.

**Common (live).** Stored before the day's first tip from 2026-12-25, rows of `x2_daily_final` with `pre_tip`; otherwise `missed_pre_tip`. A missing input gives `input_missing`, note `not scored: input missing - ...`, retried. One leg per player a day. Void legs are not replaced.

| id | code | app | top | study | computable daily | def hash (first 16) |
|---|---|---|---|---|---|---|
| R40 | FS-F2-STRICT | Fliff pick'em | 10 | X2_FS_R1 s.9 | yes | ca046a7b2981d2b1 |
| R41 | FS-F2-LATEST | Fliff pick'em | 10 | X2_FS_R1 s.9 | yes | a6d7efcbbf5d6be3 |
| R42 | FS-F5-STRICT | Fliff pick'em | 5 | X2_FS_R1 s.9 | yes | 1203e4c0923852ae |
| R43 | FS-F5-LATEST | Fliff pick'em | 5 | X2_FS_R1 s.9 | yes | d221cf442baa737e |
| R44 | FS-S5-STRICT | Sleeper | 5 | X2_FS_R1 s.9 | yes (hypothesis only) | 125827cb2fddd2ad |
| R45 | FS-S5-LATEST | Sleeper | 5 | X2_FS_R1 s.9 | yes (hypothesis only) | 4ced6bb55d4c002f |
| R46 | H1-PUP4-HI7 | PrizePicks | 7 | X2_MINRISK_R1 s.8 | **no** | adab86a69dc12a0d |
| R47 | H1-PUP4-REST | PrizePicks | 13 | X2_MINRISK_R1 s.8 | **no** | 6ddf76cfdb489bc2 |
| R48 | DEPTH-PP10-LESS | PrizePicks | 10 | X2_DEPTH_R1 | yes | 909e72e5dcbf2ea6 |
| R49 | DEPTH-UD10-LESS | Underdog | 10 | X2_DEPTH_R1 | yes | 258ca4d8136733da |
| R50 | DEPTH-BETR10-LESS | Betr | 10 | X2_DEPTH_R1 | yes | b30b3cf869c7fb3d |
| R51 | DEPTH-BETR5-MORE | Betr (Over) | 5 | X2_DEPTH_R1 | yes | 339545c3652f33fb |

The exact definition text of each is in `x2_fwd_rules.definition` and in the script.

**R40-R45 (FS).** Window board; playable non-promo legs with player id and multiplier > 0; final HP (monthly parameters) then `research_x2_apps3.recal` r1, lambda 30, one ridge logistic per app, refitted weekly on graded legs from 2026-10-20 up to the Monday of the scored week (at least 2000); EV = p x multiplier - 1; rank EV, ties name key, prop, line. Fliff: both sides, every prop. Sleeper: `fantasy_points` Under, 1.74 < multiplier <= 2.13. STRICT = sportsbook rows stamped at or before the leg's board capture (`hp`, `p_mkt_strict`); LATEST = latest price at scoring time (`hp_hist`, `p_mkt`); `price_variant` marks each stored pick.
- One-off setup `MODE=fsprep` (done 2026-12-24) built `x2_fwd_fs_train` and the week 2026-12-21 fits (`x2_fwd_fs_fits`; Fliff 77,768 training legs, Sleeper 200,430).
- Slips (`x2_fwd_slips`, `x2_fwd_slip_days`): 2-pick Max at $10 (Fliff) or $5 (Sleeper), legs from different games and teams. Primary = rank-snake (best unused with the worst-ranked unused of another game and team). Diagnostics: mean of 200 random groupings seeded by md5(rule|date), and all cross-game pairs.
- Matched random control (`x2_fwd_control`): up to 50 same-day legs per pick from the rule's pool, other players, multiplier within 0.05, seeded.
- Pass bar: at least 60 game days AND 500 graded legs, lower 95% day-bootstrap bound of flat ROI above 0, AND better than matched random at p < .01.

**R46-R47 (H1, post hoc).** From R13's selection (PrizePicks regular Under, availability-adjusted baseline, one per player, top 20): the 7 legs with the highest `p_up4` versus the rest; at least 14 of the 20 need one. Not computable: nothing writes `x2_minrisk_scores` daily (latest date 2026-12-23) and only a December model exists; the source also reports a phantom-roster-player defect to fix first. No pass bar.

**R48-R51 (depth).** `x2_daily_final` regular legs of the side, rank `p_adj` high to low, ties name key, prop, line; one per player; no price used. Break-even: 6^(-1/3) (PrizePicks, Betr), 6.5^(-1/3)/multiplier (Underdog). No pass bar. Not exact duplicates: R13 (top 20, not scored) holds the PrizePicks ten as its ranks 1-10; R31 is top 10 then whole lines dropped; R8 is Betr `pra_h1` only; R36/R37 rank by `hp`.

## R52-R56 (added 2026-12-24; frozen 2026-12-24 23:52:10 UTC). **Computable**: selection code added 2026-12-25 00:10 UTC (commit 7bbee669, script blob d7f78971)
Registered by SQL in `x2_fwd_rules`; the code takes each definition word for word (the five hashes match). They can score from **2026-12-25**, only when stored before the first tip; past days are never selected. `computable` is now true; `definition.needs` still holds the registration-time note.

| id | code | exact definition | study | def hash (first 16) |
|---|---|---|---|---|
| R52 | X2UNPR-P1 | PrizePicks Under; only prop types with no row at any of the 11 sportsbooks for any player that day at or before the board; top 10; window board capture; regular lines, playable, not alt, player id resolved; score = availability-adjusted baseline probability of the side (p_adj); ties name_key, prop, line; one leg per player a day; no outcome used to select; did-not-play or push = void, not replaced; sportsbook rows count only if stamped at or before the leg's board snapshot. Judge by the difference from the same-day control (R48 PrizePicks, R49 Underdog), not by ROI alone; the study gives no numeric pass bar. Log field X2UNPR-G (not a rule): app line minus sportsbook main consensus line at board time, flag if 1 or more for LESS Rationale: Best 2026-27 unpriced result, not Holm-significant, new markets only. | X2_UNPR_R1 | 7f1e24aafd330fb3 |
| R53 | X2UNPR-B5 | Betr Under; only legs with no de-vigged two-way sportsbook price at the exact line at or before the board; top 5; window board capture; regular lines, playable, not alt, player id resolved; score = availability-adjusted baseline probability of the side (p_adj); ties name_key, prop, line; one leg per player a day; no outcome used to select; did-not-play or push = void, not replaced; sportsbook rows count only if stamped at or before the leg's board snapshot. Judge by the difference from the same-day control (R48 PrizePicks, R49 Underdog), not by ROI alone; the study gives no numeric pass bar. Log field X2UNPR-G (not a rule): app line minus sportsbook main consensus line at board time, flag if 1 or more for LESS Rationale: All-season 5.6 [0.3,10.7], but the all-pool Betr top 5 is also 5.6. | X2_UNPR_R1 | cb6b714128c90ff5 |
| R54 | UDV-UD10-STD2 | Legs = R49's pick list (Underdog LESS, main lines showing 1.0x at entry; no alternates, ladders, boosted or discounted lines, no Prediction picks; record the multiplier; rank availability-adjusted baseline; one leg per player; top 10; one entry time a day after the injury report; a leg no longer at 1.0x at entry is dropped and the next rank taken). Slip layer: 2-pick Standard, $2, two teams, one leg per game, each leg once, random pairing with a logged seed (md5(rule/date)). Shadow, no stake: the same legs each used twice; 4-pick Flex at the tier shown that day. Judge on per-leg ROI with day-clustered intervals (the study: about 600 slate days to detect +3%); no other pass bar Rationale: Independent check: about +3 to +6% on 2-pick Standard, not proven. | X2_UDV_R1 | 8cf8ac24693f982a |
| R55 | UDV-UD10-PLAIN | Shadow, no stake. As R49's eligibility and the 1.0x entry rules, ranked by the plain baseline probability of the side (p_core, no availability step); one leg per player; top 10. Judge on per-leg ROI with day-clustered intervals (the study: about 600 slate days to detect +3%); no other pass bar Rationale: Shadow ranking to compare with R49: plain baseline. | X2_UDV_R1 | 5ac4c429bfb9d0ae |
| R56 | UDV-UD10-V22 | Shadow, no stake. As R49's eligibility and the 1.0x entry rules, ranked by the nba_research.x2_baseline_v2 day layer (v2.2) probability of the side; one leg per player; top 10. Judge on per-leg ROI with day-clustered intervals (the study: about 600 slate days to detect +3%); no other pass bar Rationale: Shadow ranking to compare with R49: baseline v2.2 day layer. | X2_UDV_R1 | be965c2859482a48 |

In R54 the logged pairing seed is md5(rule/date), written `md5(rule|date)` in the stored text.

**How the code reads the definitions**
- Rows: `x2_daily_final`, regular lines of the side, `pre_tip` live. Sportsbook rows: the 11 books' window capture, counted only if stamped at or before the leg's board snapshot.
- R52 / R53: if no sportsbook row at all is stamped at or before a leg's board, the leg is not used, because "unpriced" cannot be told from "books not captured yet"; with no such leg the day is `input_missing`. **Capture order matters:** on each day 2026-12-12..23 the first sportsbook row was stamped after the first PrizePicks board row, so R52 is likely to stay `input_missing` while that order holds. R53 depends on the Betr capture being later than the books (it was on 12-23).
- R54-R56: the multiplier must be present and exactly 1.0x. Legs flagged `nba_market.ud_line_flags.prediction_market` (window capture) are excluded (`pred_flag` per pick; `unavailable` if the date has no flag rows). Whether that flag is the app's "Prediction" leg is not established (X2_UDV_R1). R49 itself is unchanged and does not apply these two filters.
- R54: uses the stored R49 list, drops failing legs, takes the next ranks. Slips are in `x2_fwd_ud_slips`: `std2` (each leg once, $2), shadows `std2_twice` and `flex4` (one leg per game). Seed = md5("R54|date"), stored. Tier = a stored 1.0x different-game app quote of the slate (`ud_payout_quotes`, before first tip), else 3.5x and 7.2/1.4 (app read 2026-12-23); `tier_src` records which.
- R56: `x2_baseline_v2` v2.2 with the layer D maps of the month, as in the study (count and gamma props only).
- X2UNPR-G (log only): `book_main_line` = median over books of each book's main line at or before the pick's board; `book_gap` = app line minus it; `unpr_g` = gap >= 1 on LESS. Filled for picks of every rule from 2026-12-25 where such a line exists; with the capture order above it will often be empty.

**Already covered, no new id:** X2UNPR-C10 PrizePicks = R48; X2UNPR-C10 Underdog = R49. X2_UDV_R1's main pick list (Underdog LESS, 1.0x main lines, availability-adjusted, top 10) = R49: in `x2_daily_final` every `regular` Underdog Under is 1.0x and no other line type is (checked 2026-12-23). Difference not covered: there is no stored "Prediction" flag to exclude. X2UNPR-G is a log field, not a rule (see above).

**Audit, R26-R39 freeze time.** The stored `frozen_at` 19:30:00 UTC was a hand-set constant, later than the code commit 6b1d052f (already checked out at 19:22:32 UTC, run 51651910602) and than row registration (19:22:52 UTC). The first date they can select forward is 2026-12-25 (first tip 17:00 UTC), so no pick is affected. `frozen_at` and hashes are unchanged; `x2_fwd_rules.committed_at` (19:22:32, an upper bound of the commit time) and `audit_note` record it.

## R57-R75: playable-only twins (frozen 2026-12-25 18:41:52 UTC, first date 2026-12-26)

Each twin is its parent (same selector, pool, ranking, depth, price) plus one filter applied BEFORE ranking, from `x2_legs`: `side_status`=1, `special`=0, not `prediction_market`, not alternate (status 1 already means pre-game). "adj" twins also allow `special`=3 (PrizePicks adjusted_odds, which stored quotes show paid the standard table) and flag each pick in `pred_flag` (`adjusted_odds` / `standard`). A date with flags missing on more than 5% of the app's legs, or with no playable leg, is `input_missing`. No pass bar beyond the parent's. R1-R56 definitions, hashes, freeze times and stored picks are unchanged.

| id | twin of | id | twin of | id | twin of |
|---|---|---|---|---|---|
| R57 | R48 | R62 | R31 | R67 | R42 |
| R58 | R49 | R63 | R32 | R68 | R43 |
| R59 | R50 | R64 | R33 | R69 | R44 |
| R60 | R51 | R65 | R40 | R70 | R45 |
| R61 | R30 | R66 | R41 | | |

PrizePicks adj twins: R71 (R48), R72 (R30), R73 (R31), R74 (R32), R75 (R33).

Dry run on 2026-12-25 (not forward evidence): all 19 selected. Thin pools: R63 and R64 had only 6 eligible legs, R61 gave 2 picks and R62 1 (half-point, standard, unadjusted PrizePicks legs are rare).

## R76-R85: election-slate sets and portfolios (registered and frozen 2026-12-26 19:54:31 UTC, first date 2026-12-27; note added 2026-12-27 UTC)

Full definitions: `nba_research.x2_fwd_rules.definition` (the text there governs; the lines below are summaries). All are `port` rules: they store built slips, paper only. Common: window board, pre-tip `x2_daily_final` rows, `side_status` 1, one leg per player, no two legs of one team or game in a slip, reserve ranks only when a cap blocks, on 3+ game slates one game in at most max(1, floor(0.34 x the app's slips)).

| id | code | definition | frozen (UTC) |
|---|---|---|---|
| R76 | SL7-U1 | Underdog Lower regular 1.0x, rank p_adj, top 10, random 2-pick Standard $2 | 19:54:31.819 |
| R77 | SL7-U2 | Underdog Lower multiplier main lines (not 1.0), value p_win - 0.5345/mult > 0.03, U1 players out, top 10, rank-order 2-pick $2 | 19:54:31.828 |
| R78 | SL7-F1 | Fliff pick'em, the selection of R67, top 5, random cross-game 2-pick Max $10 | 19:54:31.835 |
| R79 | SL7-F3 | Fliff Lower regular, 1 < mult < 1.5, p_under/(1-p_push) - 1/mult > 0, F2 (R65) players out, top 30, rank-order 2-pick Max $10 | 19:54:31.843 |
| R80 | UDF2R7-UV | Underdog Lower main lines, rank p_win x mult, top 10, random 2-pick Standard $2 | 19:54:31.850 |
| R81 | SL7-S1 | Sleeper Lower regular, strict-price published ranking, top 10, random 2-pick Max $5 | 19:54:31.857 |
| R82 | SL7-P5 | PrizePicks half-point both sides, score = mean Sleeper/Fliff de-vigged probability, top 10, 3-pick Power (P5a) and 4-pick Flex (P5b), $5 | 19:54:31.864 |
| R83 | GCAP7-E6 | portfolio F2 + U1, a player in at most one slip a day across apps | 19:54:31.871 |
| R84 | GCAP7-E10 | portfolio F2 + F3 + U1 + U2, same caps | 19:54:31.878 |
| R85 | GCAP7-E14 | portfolio F2 + F3 + U1 + U2 + S1 + P5a + P2 (P2 = PrizePicks Lower half-point, rank p_adj, top 10, 5-pick Flex) | 19:54:31.886 |

- R76-R85 were registered after the first slate (12-25) and do not cover it.
- Dry runs: E10 built only F2 and U1 slips; E14 built no F3 / U2 / P2 slips (per-app cap with sets built in listed order). To review; the definitions are unchanged.
- Rules for the rebuilt options (X2_SLATE8_R1.md) come after the owner's election.
