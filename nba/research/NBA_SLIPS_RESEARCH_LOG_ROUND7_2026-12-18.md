# Research log round 7 (2026-12-18)

## Online findings (WebSearch via Parallel)
- UD multipliers are prices: 1.00x sides hit ~50%; boosted (>1.05) Higher hit 27%, Lower 42.6%; discounted (<0.95) Higher 59.2%, Lower 63.4% (Medium/Underdog API post, 2026-11-14, small sample, mostly NHL). Confirms low-line Overs carry m<1; flat 1.79 pricing overstates their ROI.
- UD help center: payout = base x product of per-pick modifiers; correlated same-team picks are shaded (Stokastic, PreciseAPI). Same-team pairs must be priced with shading; our distinct-team rule avoids this.
- Break-evens: 2-pick 3x needs 57.7%/leg; 3-pick 6x 55.0%; 4-pick 10x 56.2%; 5-pick 20x 54.9% (PropsEdge, Unabated). Sharp consensus: 2-picks are hardest; 3-5 picks preferred; edge must exceed devigged probability, not just hit history.
- Correlation: assists-over + teammate points-over positive; usage spikes after injuries; blowout risk hurts full-minute overs (Stokastic).

## Re-check: PP Under assists regular, best leg per day by hit_rate_est, core, flat 1.79 single-leg (PP has no single-leg entries; indicative only)
| Block | Days | Hit % | ROI % |
|---|---|---|---|
| cur_post | 31 | 64.5 | +15.2 |
| cur_pre | 17 | 52.9 | -5.5 |
| last | 210 | 59.0 | +5.4 |
| older | 212 | 61.3 | +9.5 |
Positive in 3 of 4 blocks, consistent across seasons. Still a LEAD, not certified: needs placebo, real-payout structure (PP Power 2 = 3.0x needs 57.7%/leg both legs), second leg search.

## Open
- Placebo and independent SQL recompute for the above; second leg partner on a different team; Flex payouts.
