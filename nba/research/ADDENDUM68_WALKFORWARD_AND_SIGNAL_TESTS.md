# ADDENDUM 68 - Walk-forward results and signal tests (2026-12-21, NOT certified)

Continuation of ADDENDUM67. All figures are research, read-only, real legs only.

## Walk-forward (WF=1: bucket eligibility trained on older + last season only)
In-sample overstates by about half. These are the honest numbers.

| App / structure | Config | ROI 3 seasons | Since Nov 7 | Last season | Max DD | Slips/day |
|---|---|---|---|---|---|---|
| UD 4-pick Flex only | N=12 thr .58 caps 4/8 | +19.0% | -18.2% | -5.0% | 198u | 11.5 |
| UD 4-pick Flex only | N=20 thr .56 caps 4/8 | +17.9% | -12.2% | -4.5% | 251u | 18.1 |
| UD 4-pick Flex only | N=6 thr .58 caps 3/6 | +21.9% | -12.4% | -2.8% | 123u | 6 |
| UD 4-pick Flex only | N=6 thr .60/.62 caps 4/8 | +18.9% | -10.7% | -7.9% | 107u | 6 |
| UD mix 4+4+3+3+2 | thr .62 | +12.0% | n/a | -10.6% | 156u | |
| UD 2-pick | | +8.0 to +8.7% | -28 to -33% | | | |
| UD 3-pick | | +1.2% | | -11.5% | | |
| PP regular 4-only | thr .54/.56 N=6 caps 3/6 | -7.0% | | -13.8% | 138u | |
| PP regular 2-pick | | -0.8% | | | | |
| PP regular 4+3 | | -9.3% | | | | |

PP goblin sims are untrusted (payout unmapped). Fliff and Sleeper regular: negative or no eligible buckets.

## Signal tests (UD regular legs; oos = after 2026-10-09)
- Home/away: no effect.
- Rest days: unstable, sign reversed out of sample.
- Line vs last-10 average: weak, points only (~0.7 pt excess).
- Count of OUT teammates: no consistent effect.
- Minutes-weighted star-out (research_injury_star.py, run 50745402372; OUT teammates' last-10 avg minutes summed, last injury snapshot before game; injury names are "Last, First" and must be converted; the earlier count-of-Out test and the first star run joined no names and are void): buckets 0 / <30 / 30-60 / 60-90 / 90+ minutes out. Last season Under <30 min out .534 vs est .513 (n 4,749), Over <30 .468 vs .485; no monotonic pattern (30-60 and 90+ flip sign); out of sample all cells within about 3 pts of the model with n 300-1,200. 20 cells, largest |z| 2.8: consistent with noise. No usable star-out signal.

- Referee crew tendency (research_ref_crew.py, run 50750185544): past officials backfilled from official.nba.com get-game-officials into new research table nba_research.ref_history (2,630 regular-season games 2024-10-22..2026-04-17, 2,313 crews with history after >=25 prior games per ref); crew score = mean of each ref's prior-games tendency (game total points and total FTA vs season mean), tertiles. UD regular legs last season + out of sample: points-family Under hi/mid/lo crew .517/.515/.507 vs est .513/.514/.514; FTA-tendency tertiles all within 1.3 pts, |z| <= 1.7; the one |z|=2.9 cell (oos Over non-points, mid, n=289) is an isolated chance cell. No usable crew signal.

## Status
Extra line types (WF, caps 4/8): UD higher_payout: no eligible buckets, -24% to -30%. UD lower_payout: 3 seasons about -2%, old season +52 to +64% but last season -33 to -39% and since Nov 7 -24 to -37%, max DD 428-928u, losing run up to 36d: dropped.
PP goblin/demon (CORRECTED 02:35 Bogota): real per-leg quotes exist in nba_market.pp_leg_multiplier (other actor's payout-map table; 12,224 demon + 7,181 goblin rungs, 2026-09-20..11-20, 43 days; m2..m6 = per-leg multiplier by slip size; slip payout = product of per-leg m, standard leg m = base^(1/n): checked, Drummond demon 4.9075 x 1.732 = 8.5 = real 2-pick quote). Public pages publish no goblin/demon multipliers (PP US peer-to-peer Arena since Aug 2025). Flex tiers for goblin/demon still unmapped (Power only). Matched 9,515 legs_graded legs (4,669 demon, 4,846 goblin). Per-leg EV factor (won x m_n; >1 = +EV in all-must-hit slips): demon .71-.80 overall, by rating bucket .62-.98; goblin .82-.91 overall, by bucket .85-1.01 (goblin rating .3-.4 n=127 ev4 1.00; .8+ n=304 ev4 1.01). Model rating is calibrated (hit .319 vs est .320 demon; .636 vs .631 goblin) so the vig is what hurts. No positive PP goblin/demon slice on 42 days; sample small.
Betr: nba_market.betr_quote (n_picks, perfect_regular, boosted, dynamic_multipliers) and nba_score.betr_live_slips exist: not yet read.
Betr: no graded legs in legs_graded; board data exists (betr 2026-10-20+, betr_us_dfs 2025-11-23..2026-06-13) but no multipliers: untested, unmapped.
Best honest candidate: UD 4-pick Flex only, marginal (positive overall, negative since Nov 7). No certified composition.


## Update 2026-12-21 (Betr, UD 4-pick Flex WF)

- Betr main lines (player_points/rebounds/assists/threes/PRA, 2025-11-23..2026-04-12) graded vs PP-graded legs: Over hit .484 vs est .487 (n 18,081); Under .516 vs .512 (n 17,935); no leg with rating >= .58. Efficient, no edge. PERFECT payouts below PP Power.
- Betr alternate (Over-only) markets graded vs player_game_log (~150k legs): hit falls monotonically with line (points 75% -> 12%, PRA 75% -> 8%). All rows carry a constant -137 price, so no real per-line multiplier: cannot be priced. Not a candidate until Betr per-line multipliers are mapped.

## Update 2026-12-21 08:15 Bogota (UD structures, tiers, robustness; NOTHING certified)

Payout mapping (from 269 real ud_payout_quotes): 6-pick Flex 25.0 / 2.6 / 0.25 (fit sd .003); 5-pick Flex ~10 / ~2.5 (approximate). Simulator UFX updated. PP published Flex 5/6 tiers added to FLX.

UD regular, WF, caps 4/8, all 3 seasons:
- 4-pick Flex thr .58: N=6 +18.9% (DD 107u); N=8 +20.6% (DD 113u); N=12 +19.0% (DD 198u). Since Nov 7 -10.7% to -18.2%.
- Mixed 4+4+3 / 4+4+4+3: +14.7% to +16.3%, worse than 4-pick only.
- 5-pick Flex: N=6 +6.6%, N=8 +9.4%, DD 268-302u. Dropped.
- 6-pick Flex (25/2.6/0.25): N=4..12 +29.8% to +38.9%, ~70% losing days, runs 14-20d; exposure caps 4/8 best (2/4 +28.4%, 6/12 +20.6%). Payout stress (2-loss tier 0.0-0.3): +19.6% to +27.8%.
- PP regular Flex 5/6 (published tiers): -7.8% to -10.6%. Dropped. Sleeper/Fliff derived/native: no real positive (tiers unmapped).

SKIPOLD=1 (drop 2024-25; train older+last) - robustness:
- 6-pick Flex thr .58 N=8: ELIG only Under.turnovers, ROI -16.4% (-115u, DD 235u, run 17d, since Nov 7 -67.5%). FAILS: the +33.6% rested on the 2024-25 season (~+90%). Dropped.
- 4-pick Flex thr .58 (Under.turnovers only): N=6 +12.7% (DD 35u, run 5d); N=8 +13.7% (DD 56u, run 5d, 58% losing days); N=12 +17.5% (+205u, DD 83u, run 11d). Since Nov 7 -5.0%/-5.5%/-11.8%; pre-Nov7 +31.6% to +37.7%; last season +16.6% to +27.4%.
- 4-pick Flex thr .54 (8 buckets eligible): N=10 +14.9% (DD 72u, run 9d, 52% losing); N=14 +13.7% (DD 100u, run 11d, since Nov 7 -17.6%). Beyond ~10-12/day drawdown grows with no ROI gain.
- 4+4+3 thr .54 N=14: +6.2% (DD 96u, run 13d). 3-pick Flex thr .58 N=10: -4.9%. Both dropped.
- Note: MIX=4:4:4 returned identical output to plain 4 (':' mix syntax not a 3-slip-type mix).

Standing: UD 4-pick Flex is the only positive candidate on recent seasons (~+13-17%, below the 25-30% target, negative since Nov 7, small samples: 29 post-Nov-7 days). PP regular, Betr, Sleeper, Fliff: nothing positive/usable. Open: shadow grade of 12-20 slips (cron 15:00Z), post-Nov-7 weakness, 5-pick tier exactness, Sleeper/Fliff/PP goblin-demon Flex tiers, Betr per-line multipliers.
- UD regular 4-pick Flex WF (caps 4/8, thr .56/.58/.60 identical): N=6 +18.9% DD 107u; N=8 +20.6% DD 113u run 7d; N=12 +19.0% DD 198u. Since Nov 7 -10.7% to -18.2%; last season -2.6% to -7.9%; old season +60-64%. Marginal; nothing certified.
