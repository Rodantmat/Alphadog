# Addendum 45 - Form/rest negative filters on ranked Under rebounds picks (2026-12-19, Phase 3, nothing certified)

Run 50474354797 (research_filters.py). UD and PP Under rebounds, regular legs, top-N/day (N 2, 3) by hit_rate_est, with prior-game filters: no_fga_dn (fga last5 - last20 < -1.5), no_min_dn (minutes < -2), both, need_fga_flat_up, no_b2b. Blocks: post (>= 2026-11-07), pre (2026-07-01..11-06), last season, all.

Results (leg ROI, all history, n):
- UD top2: none -1.5% (511), no_fga_dn +1.0% (504), no_min_dn +0.4%, no_fga_min_dn +0.5%, need_fga_flat_up +0.1%, no_b2b -3.1%.
- UD top3: none -4.3% (748), no_fga_dn -1.0%, no_fga_min_dn -0.3%, need_fga_flat_up +0.9%, no_b2b -5.0%.
- PP top2: none about -2.4%; no_min_dn +0.2%, no_fga_min_dn -1.3%, no_b2b -3.9%. PP top3: none -2.2%, others -1.1..-3.0%.
- Best single cell: UD top2 no_fga_dn pre block +32.5% (t 2.19) but last season -1.6%, post +7.1% (t 0.60), all +1.0% (t 0.25).

Verdict: the filters move the all-history ROI from about -2/-4% toward breakeven (+1%) but never to a significant positive; effects are inside noise (t <= 0.3 on all-history), and each filter is an added trial (6 filters x 2 N x 2 apps = 24). No candidate. The UD Under rebounds lead stays a breakeven-to-slightly-positive current-blocks pattern with weak last season (Addendum 32/37).

Phase 3 status after Addenda 9-45: families tested = rankings, trailings, layering, referee, rest/schedule density, role/starter, minutes and shot-volume trend, line-vs-trailing gap, home/away, opponent, game-script (spread/total), consensus rank, window-to-close movement (validation only), rung-ladder edge and skew, negative filters, derived Sleeper/Fliff/Betr; multiple-testing via Reality Check/SPA. Untested: travel distance (needs arena coordinates), injury-report snapshots (no stored data; P3 snapshot logging = proposed pipeline change).
