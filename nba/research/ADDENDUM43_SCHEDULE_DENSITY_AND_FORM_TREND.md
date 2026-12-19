# Addendum 43 - Schedule density and form-trend buckets (2026-12-19, Phase 3, nothing certified)

Run 50470934291 (research_form_sched.py). All regular UD/PP legs with >=20 prior games (no leakage), bucketed by: density (b2b, 3-in-4, rest 2, rest 3+), minutes trend (last5 vs last20: down >2 / flat / up >2) and shot-volume trend (fga last5 vs last20: down >1.5 / flat / up >1.5); per app x prop x side, n >= 300 (78 buckets), day-clustered t.

Result: not a single bucket has a positive edge vs breakeven (edge >= 0: none). The unselected-leg baseline is negative everywhere (UD about -12% ROI), so buckets only show relative differences.
UD Under rebounds (lead prop) for reference: b2b -2.8, 3in4 -3.8, rest2 -3.2, rest3+ -4.2; min_up -2.7, min_flat -3.4, min_dn -4.5; fga_flat -2.3, fga_up -4.4, fga_dn -6.7 (t -4.06). Differences of 1-4 points between neighbouring buckets, all inside the baseline noise; fga_dn is the one clearly worse bucket (a possible negative filter, untested as a filter on ranked picks).

Verdict: schedule density and form trend add no standalone positive signal. Remaining Phase 3 items: rung-market shape (nba_market.rung_market: game_date, snapshot_label, player, market, line, p_over_book, p_over_sd, books, built_at, nm; 1.2M rows), negative filters on ranked picks (fga_dn, spread/total) as an interaction test, travel distance.
