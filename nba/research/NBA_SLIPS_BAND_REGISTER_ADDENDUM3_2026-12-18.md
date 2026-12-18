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

## 4. Open
- Find UD 2026-27 per-pick modifiers (market.underdog_ladder_current, nba_market.ud_payout_quotes).
- Explain team join gaps; fix tie-break to one deterministic rule shared by both tools.
- UD Flex 3/4 (F0/F1 tables), deeper pairs, drawdown/losing-run stats, walk-forward.
- Sleeper / Fliff / Betr payout tables (T50.3.7-9) then pooled pair tests per app.
