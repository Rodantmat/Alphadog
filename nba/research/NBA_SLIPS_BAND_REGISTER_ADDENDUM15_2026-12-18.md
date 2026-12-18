# Addendum 15 (2026-12-18 ~13:22 Bogota) - UD (underdog, regular + EQUIV=1: 2024-25 lower_payout legs with mult>=1.75 treated as regular), distinct teams, UD Standard Power 3.5/6.5/12 x real leg mult, run 50356631689 (SIG=2 STACKSET=ppopp STRUCT=1).
FIRST structures positive in ALL FOUR season blocks (cur_post / cur_pre / last / older) - Under rebounds:
| Stack | Power | weighted | cur_post (all-hit/days) | cur_pre | last | older | placebo Power mean (sd, max) |
|---|---|---|---|---|---|---|---|
| opp_b2b top160 hre | 3 | +28.3% | +35.4 (21%/24d) | +73.3 (27%/15d) | +8.3 (17%/162d) | +58.3 (24%/156d) | -11.2 (11.8, +15.1) |
| opp_b2b top40 hre | 3 | +22.9% | +35.4 | +73.3 | +8.3 | +29.2 | -7.7 (11.6, +13.2) |
| rest_gap top160 hre | 2 | +19.8% | +25.0 (36%/28d) | +86.7 (53%/15d) | +7.4 (31%/163d) | +26.9 (36%/160d) | -3.7 (7.6, +12.1) |
| opp_b2b top40 hre | 2 | +18.6% | +25.0 | +86.7 | +7.4 | +20.3 (34%/160d) | -4.3 (10.8, +15.9) |
| opp_b2b top160 hre | 2 | +19.4% | +25.0 | +86.7 | +7.4 | +24.7 | -8.9 (7.4, +1.0) |
Also Under assists Power 3 (opp_b2b/rest_gap top40) +11.0..+11.9% positive in cur_pre/last/older (+8.3/+21.1/+29.2..33.3) but negative in cur_post (-45.8, only 12 days): NOT all-block.
Caveats: (1) sg_opp_b2b and sg_rest_gap select nearly the same legs (same numbers) - treat as ONE signal. (2) last season (2025-26) is the weakest block (+7-8%); older +20..+58% may be inflated by 24-25 lower_payout EQUIV mapping (needs verification of 24-25 per-leg m and the EQUIV rule). (3) placebo max +12..+16 (sd ~8-12) at 15-30 current-season days: the current-season blocks are noisy, but last and older are 150+ days each. (4) Power only (UD Flex tables not wired yet). (5) hit_rate_est and signals are as-of. (6) Slips/day ~1 (one leg set per day, 2-3 legs; days with fewer distinct-team legs skipped).
Status: FIRST certified-candidate SCREEN PASS (Phase 4 entry): UD Under rebounds, first stage sg_opp_b2b (opp-on-b2b), top-40/160 by daily hre, then top-2/3 distinct teams, UD Standard Power 2 and 3. Next: SD| drawdown/droughts (run dispatched ~13:22), line_type split, verification of the EQUIV 24-25 mapping against raw ud_window_legs m, UD Flex, cross-check on 5-fold time folds, placebo x200.
