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

## R16-R25 (added later; freeze timestamp 2026-12-24 18:05 UTC). Registered, **NOT SCORED YET**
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
