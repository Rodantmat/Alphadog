# Addendum 17 - UD Flex payouts wired, Under rebounds replay (2026-12-18 ~13:45 Bogota)

Source: nba_market.ud_payout_quotes (88 real quotes, 2026-10-21+). All-hit Flex = base x prod(leg modifiers): 3-pick 3.25, 4-pick 7.2 (NOT 6), 5-pick 10, 6-pick 25. One-loss ~ b1 x prod(surviving mods): 3: ~1.09, 4: ~1.5, 5: ~2.5, 6: ~2.6 (estimates, noisier). 6-pick two-loss ~0.25-0.4. Flex needs 3+ picks (2-pick quote errors invalid_fantasy_entry).
research_stack_check.py now prices UD Power/Flex with per-leg modifiers (commits 33e2eb4e, c411305a, e118d949).

Run 50361131610 (APPS=underdog LT=regular EQUIV=1 SIG=2 DISTINCT=1 STRUCT=1, Under rebounds):
| Stack | M | Power weighted | Flex weighted | Flex cur_post/cur_pre/last/older |
|---|---|---|---|---|
| opp_b2b top160 | 3 | +28.3% | +5.6% | +8.6/+30.3/-3.4/+18.3 |
| opp_b2b top40 | 3 | +22.9% | +5.3% | +8.6/+30.3/-3.4/+17.0 |
| rest_gap top160 | 3 | +28.3% | +5.7% | +8.6/+30.3/-3.4/+19.0 |
| rest_gap top40 | 3 | +19.4% | +3.4% | +8.6/+30.3/-2.1/+3.1 |
Power 2 unchanged: +16 to +20%, positive in all 4 blocks (modifier ~1.0 on these legs).

Verdict: Flex 3 is thin and negative in the last season, so only the already-approved 3-pick Standard on rebounds Unders (owner 2026-11-20) or Power 2 qualify under the Underdog rule. Not certified; gates still to run (line-type split, placebo x200, folds, exposure).
