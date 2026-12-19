# Addendum 28 - CORRECTION: the "rest-days lead" is mostly the plain hit_rate_est Under rebounds stack (Phase 3 stays OPEN)
Bogota 2026-12-18 ~22:00. Runs: sig7 UD 50430825728, sig7 PP 50430828760, basel UD 50433946332.

## What was wrong
Addenda 24-27 presented UD Under rebounds sg_rest_d_lo / sg_opp_b2b / sg_rest_gap (top N -> hit_rate_est) as a SIGNAL lead (+24..+36 weighted, positive in all 4 blocks). UD posts only ~5-7 Under rebounds legs per day in the current season, so the first-rank cut (top 15..100) never binds there: the final hit_rate_est rank picks the legs alone. Every signal tried (rest days, opp b2b, rest gap, timezone, usage vacated min/reb/fga/ast) gave IDENTICAL current-season blocks (+35.4 since Nov 8, +73.3 Jul-Nov 6).

## Baseline (no first-rank cut), UD Under rebounds, hit_rate_est top-3 (P3)
Pw +27.8: post +35.4 (24d), pre +73.3 (15d), last +8.3, older +55.3. Same with roi final rank. score_roi / score_certified final ranks: P3 Pw +25.9 (same post/pre). P2 +18..+19 (post +25..+37.5, pre +63..+87).
Compare sg_rest_d_lo top40 P3: Pw +35.7 (older +87.5, last +12.3). So the signal ONLY adds where the cut binds (older seasons, ~65 legs/day): +8 weighted, older +32 pts, last +4 pts; zero in the current season. The incremental signal effect is small, untested in current data, and mixed externally.

## Other baselines (same run)
Under points P3 Pw -19.9; Under pra P3 -23.3 (post -56.7); Under assists P3 +11.5 (post -45.8). Only Under rebounds works - consistent with the earlier 8 pre-registered udreb stacks.

## sig7 (usage vacated + timezone) results
- PP (224 stacks): only the old Under assists baseline (identical across signals); Under PRA tz_home (+18.8 weighted, no5 0.0%, DD 41u, 82% losing days) and tz_east (+13.5, no5 +1.7%, DD 34u) fail the robustness bar. Nothing.
- UD (224 stacks): 44 positive in both current blocks, all of them the Under rebounds baseline (and Under points M2 with identical blocks, secondary).

## Corrected status
Candidate = UD Under rebounds, rank by hit_rate_est (or roi / score_roi), top-2/3 per day, Power 2/3 (+ Flex). It is a RANK stack, not a signal stack. Evidence: positive in all 4 season blocks, current season thin (24d/15d), last season weak (+4..+8), months mostly positive, fading over time (thirds +80/+47/+20), single-leg ROI ~0 (edge lives in slip all-hit rate x UD modifiers). Trials behind it are far fewer than 1,400 (rank stacks on one prop+side), but the signal-selection part must be re-done: match the signal against baseline on the SAME days where the cut binds, and try tighter cuts (top 3..10) so the signal binds in the current season.
Derived Sleeper/Fliff/Betr re-prices from addendum 24 are also the baseline stack, not a signal; re-price directly with basel (DERIVE=*_real).
NOT certified. Phase 3 stays open; no composition.
