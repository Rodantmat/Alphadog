# Addendum 10 (2026-12-18 ~12:00 Bogota) - Structure replay (STRUCT=1, PPSTRUCT) on PP Under assists signal stacks. Runs 50342081021 (SIG=1) and 50342089111 (SIG=2). PP regular, real Power 3/6/10/20 and PP Flex tables. CAVEAT: team distinctness is NOT enforced in the ST printer (same-team legs inflate correlation); results are an upper-bound screen.

Filter: Power (or Flex) ROI positive in BOTH last and older blocks.

| Stack | M | Power weighted | Power cur_post / cur_pre / last / older | Flex weighted | Note |
|---|---|---|---|---|---|
| sg_b2b top10->hre | 2 (Power 2) | +5.1% | +6.5 / +23.5 / +4.3 / +1.4 | n/a | ONLY row positive in all 4 blocks; all-hit 34-41% vs 33.3% break-even; margin thin |
| sg_b2b top10->hre | 3 | +9.0% | -3.2 / +76.5 / +13.6 / +2.0 | -5.9% | cur_post negative |
| sg_b2b top10->hre | 4 | +7.9% | +29.0 / +76.5 / -6.4 / -3.6 | +8.5% (Flex +16.1/+41.2/+4.2/+0.5) | Flex4 positive in all 4 blocks, tiny n (all-hit 9-18%) |
| sg_opp_ast_lo top5->hre | 4 | -19.0% | Power -67.7 / +17.6 / +4.3 / +8.8 | -8.5% (F +3.1, +7.7 last/older) | cur_post sample 3% all-hit: unreliable |
| sg_opp_ast_lo top10->hre | 3 | +12.5% | +35.5 / -29.4 / +3.1 / +2.0 | -7.8% | cur_pre negative |
| sg_rest_lo (best single-leg signal) | 2-5 | -10..+3% | mixed, negative in older | | the best single-leg signal does NOT carry into structures |

Verdict: single-leg edge (+14% sg_rest_lo, positive all blocks) does not survive 2-6 leg structures except thin sg_b2b Power2 (+5.1%) and Flex4 (+8.5%), both within placebo-noise range of the sample (~35 hit-days of 210). No certified candidate. Register as WATCH: sg_b2b top10 Power2 / Flex4 (needs placebo x20 on structures, distinct-team enforcement, UD/Sleeper/Fliff equivalents).

# Betr data gap
nba_market.betr_quote = 1,800 rows, quoted 2026-10-19..10-27 (2 distinct days), table of payout probes (n_picks, perfect/dynamic multipliers), NOT per-leg board history. No real Betr per-leg prices exist before Oct 2026. Betr rows in any prior-season replay are derived only and must be flagged low-confidence; owner may supply historical Betr access.
Next: placebo + distinct-team enforcement for sg_b2b structures; UD Under points re-pull; Sleeper/Fliff derived with real per-leg prices.
