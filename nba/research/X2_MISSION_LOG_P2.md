# X2 MISSION LOG, PART 2 (continuation of X2_MISSION_LOG.md; read both as one document)

## Status at 2026-12-23 01:25 Bogota
| Front | Status | Output |
|---|---|---|
| 0a x2_legs build + cert | running | X2_LEGS_CERT.md (pending) |
| 0b leakage audit | running | X2_LEAKAGE_AUDIT.md (pending) |
| 0c online research R1, R2, R3 | done | X2_ONLINE_R1.md, X2_ONLINE_R2.md, X2_ONLINE_R3.md |
| 0d pricing module | done (partly certified) | nba/research_x2_pricing.py, X2_PRICING_CERT.md |
| 0e prior-work index | done | X2_PRIOR_WORK_INDEX.md |
| 0f as-of signals | running | x2_signals_player / x2_signals_game, X2_SIGNALS_CERT.md (pending) |
| 0g payout probe via Actions (read-only quotes) | running | X2_PAYOUT_PROBE.md (pending) |

## Results so far (agent reports; items marked V were re-verified by the main session)
- V: nba/final_slips_build.py lines 71 and 862 pay Underdog 4-pick Flex one-miss at 1.5x; nba/build_ud_slip_engine.py (certified on 54 quotes, 2026-10-21) uses 1.4x. Builder belongs to the other chat: not changed by x2, reported to the owner. A third-party claim of a cut to 1.2x on 2026-11-25 is unverified (probe 0g).
- V: database size 79 GB (pg_database_size), unchanged between 00:55 and 01:20. No x2 tables existed at 01:20.
- Pricing (0d): exact on quotes for PrizePicks all-standard different-game slips, Underdog regular different-game slips, Betr regular / all-LESS / boosted. Modelled or unconfirmed: PP goblin/demon slips (conservative), UD same-game and voids, Sleeper Flex (5-pick worst), Fliff Flex/SuperFlex (do not backtest until read in app), Betr EDGE legs, void rules on every app. Per-leg break-even (regular lines): UD 2S 53.45%, 3S 53.58%, 4F 53.70%, 6F 53.82%; PP 6F 54.21%, 5F 54.25%, 6P 54.66%, 5P 54.93%, 3P 55.03%, 4F 55.03%; Betr 5 Dynamic 54.25%; Sleeper about 54.1-56.3% by structure; Fliff Max 55.56% at 1.80.
- Prior work (0e): 47 strategy families indexed, none certified on pre-tip inputs with correct prices. November rebuild: strategies chosen on prior seasons lost from Nov 8; six season weightings correlated negatively with later ROI. Other chat's SEASON_BAR_P5_LEAKAGE.md: code trace found no post-game results in the probability chain; rebuilt values still differ from pre-tip ones and lines include close-only rows. Best score-independent single-leg bands are Underdog Unders on steals, reb+ast, stocks: +6% to +18% per leg, n 115-470, unconfirmed (first seeds to re-test on x2_legs).
- Research R1: no audited pick'em ROI exists; credible tracked prop records about +3% per leg; inferred 5-15% per slip; PP/UD California peer-to-peer formats may pay differently from help tables.
- Research R2: L5/L10 hit rate is priced (Overs after 8 of 10: 52.5% vs 57.0% break-even, 40,033 lines 2026-27); 2026-27 league scoring lower (PTS 112.7 vs 115.6); Overs under 50% in every stat to 12-07; multiple-testing thresholds (expected max null t 4.87 at 1M trials); about 1,065 legs to confirm .5503 vs .58; wider daily leg pool cuts tail drawdown 20-45%.
- Research R3: no measured +EV soft spot on any app in public sources; Underdog `american_price` must not be used to value legs; flat default goblin/demon multipliers in feeds create false edges (audit ours); sharp-book weights for NBA props conflict between sources, so fit our own; line conversion by negative binomial per stat, dispersion to be fitted on our data.

## Rejected / not to do
- Fliff Flex/SuperFlex backtests until the tiers are read in the app.
- Valuing Underdog legs from american_price.
- Selecting legs by raw hit-rate streaks alone (priced per R2; will still be measured on x2_legs as the directive orders every trailing tested, but not trusted without placebo).

## Next
- Check 1 at 01:28 Bogota. When x2_legs is certified: Phase 1 fronts (ranks, trailings, market gap with fitted book weights and devig, the 20 independent bands, R1-R3 idea lists), all with strict placebo, walk-forward and the pricing module.
