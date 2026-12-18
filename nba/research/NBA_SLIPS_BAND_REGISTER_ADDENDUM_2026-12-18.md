# NBA slips - band register addendum (2026-12-18, written ~03:38 Bogota)

Scope: results since the band register of 2026-12-17. All numbers use real graded legs from nba_research.legs_graded (fast table), owner season weights (cur_post 1.0, cur_pre 0.25, last 0.25, older 0.1). Nothing here is certified; every item is a lead until it passes walk-forward, placebo, w5 (5-best-days removed), current-season and drawdown gates.

## PrizePicks (regular lines, flat 1.79)
| Lead | n | weighted ROI | blocks | placebo | status |
|---|---|---|---|---|---|
| Under assists, tr20 top40 -> hit_rate_est top1 (same legs as edge_hre_be/roi/roi_floor top1) | 432 | +10.0% | cur_post +15.2%/31, cur_pre +5.0%/17, last +5.4%/210, older +16.0%/174 | -8.3% | best PP candidate, fragile to depth (top20/top10 +5.9%, top2 +3.4%); thin current season; NOT certified |
| Referee-crew rankers (ref_pf, ref_fta, and low versions) used as 2nd-stage ranker on the same pool | 432-861 | -2.4% to -18.2% | all negative | n/a | REJECTED as ranker. Keep only as a possible layer feature |
- PP goblin/demon bands (form ranks 268 robust, trailing 158 robust) stay UNCERTIFIED: PrizePicks says goblin/demon multipliers vary per projection and the board only holds ~9.6k goblin Over legs with mult >= 1.6 (priced near fair, hit .544 vs implied .592). 17k goblin Under legs with mult 1.6-3+ look synthetic: board audit pending.
- PP consensus ranks: 158 bands, 0 robust.

## Underdog (relabel EQUIV=1 certified: 24-25 lower_payout with mult >= 1.75 behaves as regular)
| Lead | n | weighted ROI | blocks | status |
|---|---|---|---|---|
| Under turnovers, rest top5 -> score_roi/score_certified top1 | 311 | +11.3% | last +13.6%/198, older +1.1%/113, NO current-season legs | watch-list only (placebo -3.2% to -5.8%) |
| Over points, roi (or hit_rate_est/score_roi) topN -> gapz10 topM | 471 | best +4.7% (top20->top1) | cur_post -16.7%/30 | REJECTED: current season negative, depth fragile |
| Under threes_made cons_gap top10 -> shr10 top2 | 831 | +10.1% | cur_post -13.3%/35 | watch-list only |
- Layering walk-forward (3 seasons, EQUIV): real run has >= 2,612 bands with 2nd-half ROI >= 5%, >= 761 with w5 >= 0; placebo twin 1,491 and 263. Real clearly beats placebo but most bands are rank aliases of the same legs.

## Sleeper / Fliff (55-day history; cross-app transfer only)
- Derived-as-fliff: 6,383 TB lines; regular Under steals edge_hp_be top10 n394 hit 55.8% mult 2.05 +14.5% w5 +8.6% (also seen derived-as-sleeper). Transfer candidate from UD/PP.
- Layering walk-forward real vs placebo: Fliff 6,484 vs 6,534 bands (h2>=3: 35% vs 18%); Sleeper 3,050 vs 3,002 (25% vs 12.7%). Placebo also throws many winners on a short history: weak leads only.

## Referee data
nba_stats.game_officials covers all 3 seasons (4,082 games). First read: crew PF/FTA terciles matter for PP Over/Under personal_fouls (high-PF crews worse for Over), Sleeper/Fliff Under stocks, UD Under turnovers (+3.7% high-PF). Use as a Phase 3 signal, not a standalone rank.

## Open
- Betr: no real legs; derived-data layering still to run.
- Phase 0 multiplier audit per app and goblin Under board audit.
- Spread/blowout (no current spread feed), starter status, on/off, shot quality.

## Phase 0 multiplier audit (run 50258503953, ~03:43 Bogota)
- PP goblin/demon: negative ROI in every multiplier band that has real size. Goblin Over 1.6-2.0 n=9.3k hit 54.4% vs implied 59.2% (-7.7%); goblin Over >= 2.0 has only ~300 legs. Demon Over mult >= 3: -27% to -30%.
- PP goblin Under (17.4k legs, mult 1.6-6.3) exists ONLY in 2026-27 (none in 24-25/25-26); ROI -9.1% (Oct), -13.6% (Nov), -11.5% (Dec). Regime/artifact, no edge. Out of consideration.
- PP regular: flat 1.79 every season (26-27 min 1.73, max 1.88); Under ROI -7.4% to -8.9%.
- UD regular: flat 1.79 all seasons. UD 24-25 lower_payout ~1.79 (relabel certified); 25-26 and 26-27 lower_payout median ~1.5.
- Sleeper Over mult up to 8.3 (p90 5.6) and UD higher_payout Over 26-27 median 2.61: payout tiers, not edge; Over sides lose 14-28%.

## Betr derived-data ranks/trailings (run 50259389405, ~03:55 Bogota)
- UD->Betr and PP->Betr regular lines, derived at Betr mult ~1.77. 966 regular bands printed at the >= +3% filter; 75 pass n>=100, roi>=+3%, w5>=0 and no negative season, but nearly all are single-season (25-26 only) Under threes_made / ALL top1 trailing bands (e.g. Under threes_made trAll top1 n210 +11.8% w5 +10.0%). Single season = weak lead only; need cross-season confirmation and placebo before use.
