# ADDENDUM62 - Phase 5/6 portfolio simulation, first results (2026-12-20 Bogota)
Script: nba/research_portfolio.py (read-only). Real legs (legs_graded); 1u/slip; caps: player<=3 slips, team<=6 slips, any two slips share <=1 player.
Buckets (side,prop) chosen on TRAIN (older+last seasons) by top-3/day hit rate >= THR; test includes cur_post (Nov 7+, 22-29 days = small).
UD (EQUIV=1), SORT=score_roi, THR=0.58, Flex4 only: N=6 -> 5.6 slips/day, ROI +47.7%, DD 53u, post +0.7%/22d; N=10 -> 8.9/day +43.8%, DD 47u, post -6.0%; N=30 -> 16.5/day +27.9%, DD 128u, post -6.0%.
UD THR=0.55 mixed 4+4+3+3+2: N=20 18.1/day +22.8%, post -36.5%; N=30 23.9/day +20.9%, post -35.8%.
Buckets 0.58: Over.assists, Under.threes_made, Under.turnovers.
PP (regular): negative at all settings (-4% to -17%); train list empty/near empty.
Sleeper/Fliff/Betr DERIVED (UD legs repriced, FLX table, unconfirmed payouts): Flex4 N=6 +31.7%, post -10.7%; N=30 +14.6%. Flex3 and P2 weaker. Sleeper/Fliff/Betr Flex4 identical (same table) = one result.
Without DERIVE, sleeper/fliff have no train history (current season only) -> empty buckets (test gap, not a result).
ROI falls monotonically as slips/day rises; all variants negative since Nov 7. NOTHING certified. Bucket selection used older+last, so those blocks are in-sample; only post/pre are out-of-sample (small).
Next: finer prop-line bands, signals explaining current-season fade, cross-app portfolio with exposure caps, correlation of daily strategy returns.
Shadow tracker: 12-19 snapshot inserted 4 slips (board 21:33Z); grade waits for 12-19 game logs.
