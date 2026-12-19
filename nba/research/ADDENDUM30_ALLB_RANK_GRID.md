# ADDENDUM 30 - allb grid: baseline rank stacks over ALL props x sides (UD run 50436170867, PP run 50436173649)

Phase 3 (signals/ranks) stays OPEN per owner 2026-12-18 17:59 Bogota. No composition started.

Method: {Under,Over} x 12 props, first rank 9999 (no cut), final rank hit_rate_est / roi / score_roi, M 2,3,4. Log tail parse recovered 156 of 216 stacks per app (the Under rebounds rows were cut by tail truncation; that baseline is already known from run 50433946332).

## UD
Positive in both current blocks (Pw>0, post>0, pre>0): 10 stacks.
- Over steals: all fail robustness.
  - M3 score_roi: Pw +20.0, all days +23.2%, no best 5 days +5.4%, 81% losing days, placebo max +48.7 -> not distinguishable from placebo.
  - M4 score_roi: Pw +30.6, all days +31.9% over 91 days, no best 5 days -30.2%, 89% losing days, placebo max +45.2 -> fails.
  - M3 hit_rate_est/roi: Pw +13.8, no5 -3.4%, fails.
- Under stocks / Under steals M2: thin samples, last/older negative -> fails.
- Under reb_ast M3: Pw ~0 -> nothing.
## PP
3 stacks positive in both current blocks (Under steals M4 Pw +9.5, no5 -18.1%, DD 58u; Under blocks M2 Pw +2.8): all fail. Over steals negative everywhere.

## Verdict
No other prop+side matches the Under rebounds baseline. The standing (uncertified) candidate remains UD Under rebounds hit_rate_est top-2/3. Next in Phase 3: multiple-testing (BH/DSR) on the rank-stack trial set, round 15 research, rank trailings/layering.
