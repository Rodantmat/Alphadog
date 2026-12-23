# X2 MISSION LOG, PART 5 (continuation of X2_MISSION_LOG.md, _P2, _P3, _P4; read all as one document)

Directives (re-read at every check): nba/research/X2_OWNER_DIRECTIVES.md

## Results 04:15-05:50 Bogota, 2026-12-23
### Phase 2 layers, last two apps (nba_research.x2_layers; verified by SQL)
| App | layered ROI (test) | base ROI (test) | layers with positive uplift |
|---|---|---|---|
| Sleeper | -16.3% | -14.5% | 33.5% |
| Fliff | -8.0% | -9.1% | 39.7% |
No usable uplift from layers/signals on any of the five apps.

### Phase 3 slips (tag p3; x2_slips_strategies / _daily / _sets / _legs / _pools / _structures; driver fixed: LAYERS=base bug, fixed pools, random-leg control 200 seeds)
| App | strategies with 100+ slips | beat random p95 and all 20 shuffles | of those, bootstrap lower bound > 0 | positive strategies real vs shuffles |
|---|---|---|---|---|
| PrizePicks | 3,469 | 42 | 0 | at or below |
| Underdog | 2,460 | 104 | 3 | 625 vs 395 |
| Sleeper | 1,443 | 47 | 2 | 384 vs 142 |
| Fliff | 529 | 16 | 5 | at or below |
| Betr | 3,314 | 21 | 0 | at or below |
No strategy survives the family correction (p_by = 1.0; reality check and SPA not significant). Note: driver figures include a simulated random leg pull and substitution, which inflated several rows (see stress test).

### Leads (X2_LEADS_R1.md; nba_research.x2_leads_results)
- PrizePicks goblin/demon at captured quotes 2026-27: demon Over -33.8% (n 11,915), goblin Over -5.0% (n 7,772). Model error correlates .76 with modelled edge: the p1mod excess is a pricing artifact (inferred). Not supported.
- Sleeper general rules chosen 10-20..11-20, tested 11-21..12-21: -10% to -19%. Phase 1 excess was duplicated bands. Not supported.
- Betr legs with p_mkt above break-even: 48 legs in 2025-26, 14 in 2026-27 at the loosest threshold. Undetermined (about 0.2 legs/day).
- Line gap >= 1.0 (app softer than books): PP -2.0 / +0.7 / -3.7 / +1.3 %; UD -2.5 / +3.6 / -10.8 / -12.2; Betr +0.1 / -8.9 / -5.6; Sleeper -9.7 / -9.9; Fliff -11.8 / -7.1 (periods 24-25, 25-26, 26A, 26B). Gap direction carries information (7-9 points above placebo in 2025-26) but only reaches break-even; only 38-48% of gap lines survive to close. Not profitable. Paper-track only: PP points gap >= 1.0; Betr gap >= 1.0 with book price leaning the same way.

### Stress test (X2_STRESS_R1.md; x2_stress_cells, x2_stress_out)
- Underdog Unders by edge: beats same-day Unders by +3.8 points (t 7.2) but clears break-even by only +0.8 [-0.5, 2.0] (regular lines +1.4 [0.1, 2.6]). Pooled Under slips -6.4% [-15, 4]. Preferred sizes: share of cells positive Std2 0%, Std3 6%, Flex3 0%, Flex4 7% (era payout table + 1.7% haircut). Frozen flex6 rule out of sample: +48% (27 slips) then -31% (49 slips). Without simulated pull the flex6 hint is -35.6% / -13.0% in 2026-27. NOT SUPPORTED.
- Sleeper edge: +82% came from the simulated pull; -7% without. NOT SUPPORTED.
- Sleeper hr20 on steals/blocks/stocks, top 6, 2-3 pick Max: holdout +7% (56 slips, placebo p .04) and +11% (82 slips, post-hoc), drawdown 4-7u. UNDETERMINED: needs about 640 more slips for +10%.
- Availability: Underdog 91% of flex6 slips had a leg gone or moved by close; enter near the window snapshot.

### Phase 4 portfolio
No nba_research.x2_portfolios table at 05:11 and 05:47: with no eligible strategy the selection is empty. Run log to be read at the next check.

## Standing conclusions at 05:50
1. Rankings and trailings (264 quantities, every prop x side x line type x depth): luck level on all five apps; walk-forward -5% to -9% per leg.
2. Layers and signals: no out-of-sample uplift on any app.
3. Slips, all structures 2-6 Power/Flex, fixed and selected pools: nothing survives correction; hints on Underdog and Sleeper failed the stress test.
4. Line gaps, real-quote goblins/demons, Betr above-break-even legs: break-even at best, or too rare.
5. Nothing meets the owner's bar (A > 30%, B > 45%); nothing is a proven positive strategy.
Leads kept for paper tracking, rules frozen: Sleeper steals/blocks/stocks top-6 by hr20 2-pick Max; Underdog regular-line Unders by edge (leg-level +1.4 points); PrizePicks points line-gap >= 1.0; Betr gap with book lean.

## Running
Walk-forward probability model (agent; X2_MODEL_R1.md pending; tables x2_model_p 235 MB, x2_model_results).

## Next
Model report -> if any model rank shows out-of-sample edge, run it through Phase 1/3 with EXTRA_RANKS; present the owner the per-app evidence and options.
