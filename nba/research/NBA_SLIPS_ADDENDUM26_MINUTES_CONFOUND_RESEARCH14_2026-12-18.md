# Addendum 26 - minutes confound test and research round 14 (Phase 3 stays OPEN)
Bogota 2026-12-18 ~20:48.

## minq run (UD, run 50426025717): sg_rest_d_lo first rank (top 40/60/100) x minutes final ranks (sg_min_trend, sg_min_lvl, sg_min_vol_lo and negations), Under rebounds, P2/P3
- 30 stacks. Best weighted +12.8 (top100 -> sg_min_lvl P3: post +62.5, pre +30, last -19.8, older +16.7). Everything else <= +8.8, many negative, several blocks flip sign.
- Compared with the lead's own hit_rate_est final rank (+24..+36 weighted, positive in all 4 blocks): a minutes final rank DILUTES it and breaks the all-blocks consistency. The lead is not a minutes proxy that minutes can sharpen; minutes do not add. Keep hit_rate_est as the final rank.

## Research round 14 (web, Dec 2026)
- KOOGA 12-10 (11,122 graded props, 18 slates): own-team B2B overs 49.1% (priced in, n=1,163, 29 team-games); rested team's players vs B2B opponent overs 43.8% (n=1,088, 21 team-games), rebounds 35.9% (n=131). Small team-game counts, props correlated within game.
- StatPro 11-24 (319 games, 21 big men): rebounds over 60% when player hit median minutes vs 27% when not; B2B second night 40.4% vs 46.3% (n=47); minutes drive rebounds.
- Multiple testing: Bailey & Lopez de Prado deflated Sharpe uses N trials; with correlated trials N_eff = rho + (1-rho)*M (appendix A.3). Our ~1,400 stacks are highly correlated, so N_eff << 1,400. Persist every variant (trial ledger) - ours is the addendum chain + run logs. PBO complements DSR.
- Injuries/usage (WagerLens): minutes first; 'games without him' samples are tiny (2-4 games); count only games where the player played and teammate did not.

## Raw check (SQL, UD Under rebounds since 2026-07-01)
B2B legs hit: post 55.0% (556 legs, 21 days) vs 55.6% non-B2B; pre 46.2% (398 legs, 9 days) vs 52.7%. B2B alone is not an edge; the lead exists only after the top-N hit_rate_est filter.

## Next (Phase 3 still open)
Month-by-month walk-forward; DSR with N_eff; distinct leg/day counts behind top40; Q1 role signals, travel/time-zone, usage redistribution, shot quality, referee-crew refinements; re-price secondary leads on Sleeper/Fliff/Betr. No composition.
