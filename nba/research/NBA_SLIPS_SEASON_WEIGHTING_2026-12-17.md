# Season weighting plan (owner directive 2026-12-17 20:59 Bogota)

Directive: current season = high importance, last season = medium, previous season = lower. Find the best weighting by online research and testing; within the current season find separate weights for before and after Nov 07.

## Research so far (round 1; hypotheses, not facts)
- Dixon-Coles style exponential decay: weight = exp(-xi * age). Original xi 0.0065 per half-week (half-life about 373 days); one modern re-tune on Premier League data chose xi 0.012 (half-life about 202 days) by grid search with a chronological hold-out (artiebits.vercel.app, "improving poisson model using time weighting"). Lesson: tune xi on our own data, do not copy it.
- Bayesian dynamic models (arXiv 2508.05891) split each season into two periods and let each period borrow from the previous one with an estimated strength. Gains reported are small. Lesson: a block-wise (period) weight is a legitimate alternative to a smooth decay.
- NBA-specific effect sizes for early-season regression and prior-season carry-over still to be found (round 2: player projection systems, regression-to-the-mean weights, lineup and role changes at season start).

## Method (all real data, chronological only)
1. Weighted evaluation: every band statistic (ROI, hit rate, w5, drawdown) becomes a weighted statistic, weight = season weight x optional within-season decay. Money results themselves are never altered, only how much each leg counts when judging a band.
2. Candidate schemes: (a) block weights per season (cur_post_Nov07, cur_pre_Nov07, last, older) on a grid; (b) exponential decay with half-life grid (30..400 days); (c) blocks plus decay.
3. Scoring: walk-forward. For each cut date, choose bands using weights on legs before the cut, then measure unweighted ROI on the next 2-4 weeks. Pick the scheme with the best out-of-sample ROI and lowest drop from selection to test. Compare to placebo ranks to confirm it beats noise.
4. Nov 07 split: test the pre-Nov07 and post-Nov07 current-season blocks separately (the owner says there is a regime change around Nov 07; also check what changed on that date: board mix, app rules, injuries, pricing).
5. Apps with a single season (Sleeper, Fliff, Betr): weights apply across the current season only (pre/post Nov 07) plus derived priors from PP/UD older seasons.
6. Report the winning weights per app and per rank family, then wire them into every later phase (layering, signals, composition, gates).
