# SLIPS AND STRATEGIES PHASE - MASTER PLAN (2026-12-17 21:00Z; directive: NBA_SLIPS_ORIGINAL_DIRECTIVE_2026-12-17.md)
Rules for every step: real boards/legs/slips only, day by day, season by season (24-25, 25-26, 26-27), small sample first then full 3 seasons; all apps, all prop lines, regular/goblin/demon/lower/higher payout; multipliers from the certified tables; each step certified two ways before the next; online research rounds (many sources) at each phase; check -> analyze -> next run, no idle.

## Pre-slips items kept alive
P3 12-17 scheduled run + board_roi 12-17 rows per app + price-refit line (21:46Z check); guarded cleanup of old prop-line tables/old backtests/old slip runs after reader grep; DB size; P1 Monday officials scrape; UD named-menu replay; documentation passes still unread (HR 8v-8z, SBS 29-31).

## Phase 0 - Foundation certification (parallel with 1)  ~1.5 h
0.1 Per-app, per-line_type real-leg inventory by season (board_roi vs board snapshots vs cal_truth): counts, voids, missing mult, UD 24-25 label issue, Betr (no board_roi: build from snapshots), goblin/demon/lower/higher completeness.
0.2 Multiplier table audit per app/structure/leg type vs certified tables; two-formula payout check.
0.3 Online research round 0 (how sharp systems rank/trail props, closing-line value, devig, edge metrics).
## Phase 1A - Rankings (every rank x app x line_type x side x prop, top depth bands)  first run now; ~3 h incl. enrichment lists
1A.1 Ranks: P2 baseline, final HP, final score, hit_rate_est, hit_rate_d, roi, roi_floor, score_roi + derived edge (hp-breakeven), hp*mult, sample_n (script research_rank_tops.py, 4 apps parallel, running).
1A.2 Per prop line: all bands (cumulative tops 1..50 and slices) positive or near break-even are logged into the band register (never discarded).
1A.3 Search for further internal ranking numbers (consensus edge, line move, model-vs-book gap, minutes, usage, etc.) from the data inventory + research; run through the same engine.
1A.4 First sample (one month) -> one season -> 3 seasons; walk-forward and placebo (random order) check.
## Phase 1B - Trailings  ~3 h
1B.1 Pure hit rate trailing (last N board appearances/days, windows 5/10/20/40/season), no internal number.
1B.2 Player-leg form (leg hits 90-100% when on board): per player+prop+side, per player+prop+line, per opponent, home/away, rest.
1B.3 All other trailings found by research (trailing ROI, trailing edge vs line, line-move trailing, minutes/usage trailing, streak, regression, market-beat trailing).
1B.4 Same top-depth band measurement; register of positive/near-breakeven bands.
## Phase 2 - Layering  ~4 h: stacks of 2-3 ranks/trailings (order and gates), by band register; tracked vs single baselines with placebo.
## Phase 3 - Signals  ~5 h, many passes: referee, form, condition, tiredness, injury report, rest/b2b, travel, spread/total/pace, minutes, usage, teammates out, line moves, consensus, weather-like (altitude), plus every factor from research; each tested as enrichment of the registered bands.
## Phase 4 - Slip composition  ~4 h: legs from best band per prop line and app, composition rules (player/game caps, mix of props, overlap), real slips replayed.
## Phase 5 - Slip structure  ~3 h: 2-6 Power/Flex on every app, preference 2-3 Power, 2-4 Flex, all considered.
## Phase 6 - Gates and hurdles  ~3 h: walk-forward, placebo, without best 5 days, drawdown, droughts, losing days, stress by month/season, slate size.
## Phase 7 - Final candidates: 6-40 slips/day per app, tables per app (Profile, Strategies, Slips/day, ROI 26/27, ROI Nov 8+, longest losing run, losing days, max DD, units) -> owner elects -> wire -> cleanup old versions.
Online research rounds (each phase, many sources): sharp-bettor ranking and trailing methods, CLV, DFS pick'em optimisation, correlation, injury/referee/tiredness effects, academic sports-prediction studies; results documented in the repo doc per round.
Total estimate: about 24-30 working hours of runs, parallel across apps; first rankings results expected within ~15 minutes, trailings script next.
