# Band register addendum 2 (2026-12-18, Bogota 04:55)

## Signals as filters / ranks (PP, UD)
- PP lead (tr20 top40 -> hit_rate_est top1, Under assists): filtering by n_out, rest, crew, mintr buckets never beat the unfiltered lead (-12% to +7.5%).
- Signal ranks (sg_rest_lo, sg_nout_lo, sg_mintr_lo, sg_b2b) as first stage then hit_rate_est top1: weighted +9% to +14% (n~468), placebo -5.5% to -9.6%. Depth 5 collapses. Signals add only 0-4 points over the core; SE ~ +/-4.
- UD Under turnovers: bucket leads (rest=2, mintr high, crew high) beat placebo but are thin; watch-list only.

## ppcore (PP, Under, no first stage, per-day topM by one rank; run 50268535808)
- assists hit_rate_est top1 +8.6% weighted (n470, cur_post +15.2%/31, last +5.4%, older +9.5%); top2 +3.5%; top3 -0.1%.
- assists score_roi top1 +5.6% (cur_post +21.0%/31, last -5.6%).
- rebounds top1 +1.6%/+2.1%; points, pra, threes_made negative or ~0 at all depths (pra -6.5..-11.9, threes_made -4.5..-12.8).
- Conclusion: the PP edge is specific to Under assists, per-day best leg only. Current-season sample is 31 legs. Not certified.

## FL/SL signal layering (APPS=fliff,sleeper SIG=1 WF=1)
- Fliff: no bands passed h2>=5.
- Sleeper real: 218 bands h2>=5 & w5>=0 (116 with a signal rank); placebo: 271 (170 signal). Real does not beat placebo; all are 2026-27-only (s24/s25 absent). Rejected.

## Verified PP payouts (nba_market.pp_quote, all-standard legs)
Power 2=3.0 (2.9/2.8 same-game cut), 3=6.0 (5.75 cut), 4=10.0; Flex2 2.0/0.5, Flex3 3/1, Flex4 6/1.5, Flex5 10/2/0.4, Flex6 25/2/0.4 (repo doc).
## PP 2-leg combos (Under assists top1/day + other prop top1/day), verified payouts
Power2 ROI: blocks U +1.2%, rebounds U +0.9%, pts_reb U -0.5%, assists O -0.9%; Flex2 -7% to -12% for all. The +5..+7% seen with product-of-mults payout was a payout-assumption artifact. No certified PP combo.
## UD combos (3.5 x prod(mult/1.871), approximate)
Top pairs all contain Under turnovers/stocks; zero or <=15 current-season legs, old season mixed (-100%..+59%). Not certifiable; payout modifiers per pick still unverified. legs_graded.mult: PP regular 1.79 flat, UD regular 1.79 flat, Sleeper median 1.81, Fliff median 1.83.
