# NBA slips - band register addendum 3 (2026-12-18, Bogota ~09:20)

Status: NO certified candidate. Leads only. Owner season weights 1.0 / 0.25 / 0.25 / 0.1 (cur_post / cur_pre / last / older).

## 1. PP Under assists (SIG=2, new ranks)
- Core (no first stage) best leg/day by hit_rate_est: +8.6% weighted, n470.
- First stage sg_opp_ast_lo top5 -> hit_rate_est top1: n360, +12.5% weighted (s24 +7/149, s25 +23/163, s26 +4/48). About +4 pts over core, SE about 4. Single leg/day; PP has no single-leg entries; no positive second leg found.
- sg_lead_out / sg_out_ast: tied/sparse, identical to their negations. Treated as not informative until non-zero fraction is measured.

## 2. UD pooled Over (all props), stack check now supports prop ALL (commit d22c76c8)
Weighted ROI; matched placebo about -13.3%; base all Over regular -13.6%.
| first stage | top1 score_roi | top2 score_roi |
|---|---|---|
| none (top9999) | +6.0% (all four blocks positive: cur_post +6.0/32, cur_pre +15.5/17, last +2.4/211, older +13.2/213) | +5.2% (last -1.0) |
| gapz10 top80 | +8.9% | +5.1% |
| gapz10 top160 / top320 | +3.1 / +6.4 | +4.6 / +5.2 |
| gapz10 top3..top20 | -5% .. 0% | -6% .. -2% |
The gapz10 first stage adds nothing; the edge is the score_roi rank. sg_lead_out first stage is a tie-break artifact; sg_opp_ast first stage is weak.

## 3. UD 2-pick Standard (top1 score_roi + best leg from a different team), direct SQL, 3.5x base
| block | days | both hit | ROI 3.5x | ROI 3.2x | random distinct-team pair placebo (3.5x) |
|---|---|---|---|---|---|
| cur_post | 32 | 31.3% | +9.4% | 0.0% | -13.6% |
| cur_pre | 17 | 29.4% | +2.9% | -5.9% | -25.9% |
| last | 164 | 30.5% | +6.7% | -2.4% | -17.4% |
| older | 163 | 44.2% | +54.6% (real modifier avg 0.79 -> +19.2%) | +41.3% | -18.6% |
Break-even both-hit 28.6%. Payout is base(n) x product of per-pick modifiers (NBA_MULTIPLIERS.md T50.3.6). nba_score.ud_window_legs(_post) has no modifiers for 2026-27 picks; with an assumed 0.95 average modifier ROI is -1.3 / -7.1 / -1.0 / +13.0. Not certifiable until 2026-27 modifiers are found.
Caveats: team join covers 164 of 211 last-season days (not yet explained); ties in score_roi break differently between the stack check and SQL (cur_post top1 -10.7% in SQL vs +6.0% stack check).

## 3b. UD later checks (Bogota 09:20-09:52)
- Modifiers: nba_score.ud_window_legs(_post) end Apr/Jun 2026; nba_market.ud_payout_quotes = 269 probe quotes on 2 days. No per-leg 2026-27 modifier archived. Docs: 80-87% of NBA mains snapped to 1.00; others about 0.9-0.97 -> avg about 0.985.
- Derived payouts of the same pair (hit 31.3 / 29.4 / 30.5 / 44.2): UD 3.4x +6.4 / 0.0 / +3.7 / +50.3; Fliff 1.83^2 +4.8 / -1.5 / +2.1 / +48.0; Sleeper 1.81^2 +2.5 / -3.7 / -0.1 / +44.8; PP Power2 or Betr Perfect2 (3.0x) -6.1 / -11.8 / -8.5 / +32.6. Real-board Sleeper/Fliff only 54 days: noise.
- Partner search (anchor pooled Over top1; best-of(prop,side) partner on a different team, 3.4x): last/older positive for ~16 of 24 partner types; Over reb_ast, Over pra, Under rebounds, Over points best; pooled ANY-SIDE top2 is bad (cur_post -23.2, last -0.5), so Over restriction is data-mined.
- Risk (pair at 3.4x, 1u/day): cur 49d +2.0u dd10.0 run5 losing days 34; last 164d +6.0u dd24.0 run14 losing 114; older 163d +81.8u dd11.2 run10 losing 91.
- Std/Flex 3-4 on distinct-team Overs: Std3 +40.6/+32.4/-3.4/+121.7; Flex3 -1.6/+15.1/-10.0/+36.5; Std4 +87.5/+41.2/-19.0/+134.0; Flex4 +43.1/+50.6/-5.0/+89.7 (cur_post / cur_pre / last / older). Sign flips: not certifiable.
- Leakage check older: top1/day actual hit 63.4 vs predicted hit_rate_est 69.2 (over-predicted, no leakage signature); last 57.3 vs 54.8; cur_post 50.0 vs 58.1.

## 3c. CORRECTION (Bogota 10:25): the pooled-Over current-season lead came from 2026-27-only props
Pooled "ALL" props includes points_q1/h1, rebounds_q1/h1, fantasy_score etc., which exist only in 2026-27 (none in 24-25 or 25-26). Restricting to the 12 core props (points, rebounds, assists, threes_made, pra, pts_reb, pts_ast, reb_ast, stocks, steals, blocks, turnovers), UD Over top1 + best distinct-team Over, 3.4x: cur_post 31d both-hit 19.4% ROI -34.2%; cur_pre 17d +120% (94% anchor hit, tiny); last 164d +3.7%; older 163d +50.2%. So the current-season positives were driven by low-line period props (rebounds_q1 1.5, points_h1 10.5, fantasy_score), which also carry unknown modifiers (low-line Overs are priced as heavy favourites, modifier below 1). The UD pooled-Over pair is DOWNGRADED: not a lead for the core-prop universe in the current season.

## 4. Open
- Find UD 2026-27 per-pick modifiers (market.underdog_ladder_current, nba_market.ud_payout_quotes).
- Explain team join gaps; fix tie-break to one deterministic rule shared by both tools.
- UD Flex 3/4 (F0/F1 tables), deeper pairs, drawdown/losing-run stats, walk-forward.
- Sleeper / Fliff / Betr payout tables (T50.3.7-9) then pooled pair tests per app.
