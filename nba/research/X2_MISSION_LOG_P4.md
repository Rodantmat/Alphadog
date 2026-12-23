# X2 MISSION LOG, PART 4 (continuation of X2_MISSION_LOG.md, _P2, _P3; read all as one document)

Directives (re-read at every check): nba/research/X2_OWNER_DIRECTIVES.md

## Foundation finished
| Item | Output | Status |
|---|---|---|
| Clean leg table | nba_research.x2_legs, 3,855,006 rows, 967 MB; build nba/research_x2_legs_build.py; cert nba/research/X2_LEGS_CERT.md | integrity checks pass (0 after-tip, 0 duplicates, form as-of 100% on 20,000 legs, 48/48 hand checks, outcomes equal legs_graded_live on matched legs). Gaps: Betr no per-leg multiplier; PP goblin/demon 73-95% modelled (model low vs quotes); Sleeper/Fliff 2026-27 only; p_mkt thin on deep ladders; 2,933 ungraded preseason rows; median10/20 not built |
| Signals | x2_signals_player (108,291 x 286), x2_signals_game (3,079 x 187) | done (X2_SIGNALS_CERT.md) |
| Pricing | nba/research_x2_pricing.py v2, X2_PRICING_CERT.md, X2_UD_REGULAR_AUDIT.md | app-confirmed: Underdog, Betr, Fliff Max; PP standard from quotes to 12-21. Underdog default: one leg per game; same-game sensitivity 0.855. Underdog default regular rows 2024-26 valid at 1.0 (233k) |
| Engine | nba/research_x2_engine.py, research_x2_phase1.py, research_x2_engine_ext.py, research_x2_phase2_layers.py, research_x2_phase3_slips.py, research_x2_phase4_portfolio.py; X2_ENGINE_SPEC.md, X2_ENGINE_SPEC_P2.md | unit tests pass |
| Live payout validation | X2_PAYOUT_VALIDATION.md | live defects D1-D8 reported to owner (UD 4F one-miss 1.5 vs 1.4; final UD slips on screen ignore modifiers; no same-game cuts; Fliff/Sleeper "5F" graded on tables the apps do not pay; Power graded with Flex table). Not changed by x2; owner decision pending |

## PHASE 1 RESULT (all apps, tag p1; nba_research.x2_bands, x2_bands_placebo, x2_bands_packed)
264 rank/trailing quantities x prop x side x line type, every top depth and band, K=20 strict shuffles, walk-forward. Sums over levels.
| App | tests | positive bands real / shuffled | owner-bar bands real / shuffled | positive 25-26 and 26-27 real / shuffled | max z real / shuffled q95 | walk-forward ROI of training-positive bands |
|---|---|---|---|---|---|---|
| PrizePicks | 82.3M | 2,697,354 / 2,713,110 | 136 / 274.1 | 445,832 / 472,800 | 6.18 / 7.45 | -6.8% |
| Underdog (default regular admitted) | 135.1M | 3,311,268 / 3,695,290 | 1,586 / 1,697.0 | 689,914 / 761,791 | 9.71 / 11.38 | -6.1% |
| Betr (regular lines, table price) | 65.3M | 2,089,200 / 2,010,510 | 18 / 36.0 | 368,372 / 319,535 | 3.90 / 3.35 | -4.8% |
| Sleeper (2026-27 only) | 82.6M | 848,158 / 814,408 | 42 / 13.7 | n/a | 4.91 / 4.08 | -9.2% |
| Fliff (2026-27 only) | 53.1M | 1,644,996 / 1,687,280 | 10 / 6.4 | n/a | 3.44 / 3.68 | -6.6% |
| PrizePicks incl. modelled goblin/demon (tag p1mod) | 153.4M | 2,813,034 / 2,786,920 | 414 / 321.1 | 456,370 / 448,124 | 10.44 / 5.34 | -8.2% |
Reading: no single rank or trailing beats luck on any app; choosing bands on earlier data and playing them forward loses 5-9% per leg. Sleeper (bar bands 3x luck, one season) and Betr (+15% two-season-positive bands) are leads only. p1mod max z exceeds the shuffle benchmark, but those legs are priced with a model that is biased against real quotes, and the walk-forward return is -8.2%: treated as a pricing artifact until tested on captured quotes.

## PHASE 2 RESULT so far (layers and signals; nba_research.x2_layers; walk-forward test windows)
| App | rows | test legs | layered ROI (test) | base band ROI (test) | share of layers with positive uplift in test | rows positive with placebo p<=0.05 and n>=100 | best SPA p |
|---|---|---|---|---|---|---|---|
| PrizePicks | 1,108 | 54,035 | -7.4% | -7.1% | 36.5% | 1 | 0.58 |
| Underdog | 1,089 | 75,127 | -4.8% | -3.7% | 34.7% | 0 | 0.39 |
| Betr | 843 | 13,895 | -8.9% | -8.8% | 30.5% | 0 | 0.51 |
Reading: stacking a signal or second rank on a base band does not improve it out of sample on these three apps; about one layer in three helps, which is below a coin flip.

## Failures and fixes
- Phase 1 Underdog first run: integer overflow in x2_bands_placebo (columns widened to bigint; rerun ok).
- Phase 3 slips: all five full runs end "0 strategies" (walk-forward base selection picks nothing). Sent back to the engine agent: fallback fixed pools, random-leg control, all structures 2-6 reported, then relaunch.

## Running at 04:15
Slip driver fix and five slip runs (agent); walk-forward probability model (agent; X2_MODEL_R1.md); database 82 GB.

## Rejected so far (with reason)
- Every single-quantity rank/trailing band as a standalone strategy on PP, UD, Fliff: at or below luck, negative walk-forward.
- Layer/signal stacking on PP, UD, Betr bands: no out-of-sample uplift.
- Earlier chats' Underdog sets (mispriced default lower lines), PP finals, Sleeper/Fliff/Betr derived stacks: see X2_LEAKAGE_AUDIT.md.
