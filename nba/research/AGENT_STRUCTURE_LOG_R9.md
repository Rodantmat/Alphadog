# AGENT STRUCTURE LOG R9 (slip structure-finder, round 9, 2026-12-22)
Engine: nba/research_structure_r9.py (imports r8 -> r7 -> r6 machinery: strict monthly WFA n>=60, real voids, exact-void evaluator, chain/indep pools, outcome-shuffle placebos). Tables: nba_research.x_structure_r9_lines / x_structure_r9_cells / x_structure_r9_series. Runs: r9mp r9ppf r9ind r9stk r9stk2 r9stk30 r9slr r9ele (stages MP PPF IND STK SLR ELE). Window Jan 1 - Dec 16 2026, 149 regular days (H1 = 25/26, H2 = 26/27), playoffs skipped, 1u/slip unless stated. Pointers: R8 = AGENT_STRUCTURE_LOG_R8.md, R7 = AGENT_STRUCTURE_LOG_R7.md. No production tables touched; final_slips_build.py not edited.

## Headline
1. No additional INDEPENDENT positive slip source was found. The honest ceiling stays ~3.5 UD slips/day (UDBR+UDHR under P3L2G6). With in-sample-selected shadows it reaches 4-5/day at the same ROI (+16..+20) but the extra slips are noise-level evidence.
2. Per-prop-family strategies do not beat the pooled qualified pool. UD: 4 of 205 family x line-type x side x structure groups pass the strict both-seasons plateau rule and two of them are the pooled UDB cells themselves; nested walk-forward selection over the family grid is -7..+8 (rank-corr +0.05..+0.14). PP: 0 of 203 groups pass; nested -12..-37.
3. Staking: the 0.3/0.5 pool-depth rule gives +1..+5u over 149 days (P>0 .6-.87, CI includes 0). A mean-hre confidence scaler (x0.6..1.5, 30-bet-day rolling percentile) is the only consistently positive scaler across all four sets (+3.9..+7.4u, P>0 .86-1.00) but is shadow-grade. Skip-thin-days is NOT supported (see section 3: the apparent +40..+60% ROI was a regime artifact).
4. Sleeper/Fliff/Betr: no verifiable payout table found publicly. Sources quoted below; confidence LOW (Sleeper), LOW-MEDIUM (Fliff structure, none for table), LOW (Betr). No public Betr history source.
5. Owner target 6-30 slips/day at ROI >25-30% is still not supported by data in any app.

## Task 1: independent slip sources and the prop-family map

### 1a. Marginal UD 2P/3F/4F bands chained after UDB (stage IND, 123 candidates, all-legs universe and placeable-rank flag window)
Base UDB (all legs, chain) +18.0 (H1 +13.9/H2 +25.6), 3.0 spd; placeable-rank flag window +18.7 (54 days, 2.7 spd).
Passing both halves positive and >=60 slips: 8 of 123. Plateau check (T .50-.54):
| marginal set (after UDB, chain) | ROI | H1 | H2 | spd | slips | flag-window placeable | read |
| 2P x1 RK5 T.50 / .52 / .53 / .54 | +17.5 / +20.7 / +20.6 / -16.5 | -12.0 / +2.3 / +0.6 / -23.2 | +69 / +53 / +56 / -5 | 1.0 | 149 | +24..+28 | H1 ~0, cliff at T.54: reject |
| 2P x2 RK5 T.50..54 | +23.1 / +16.6 / +11.4 / -13.0 | -2.0 / -5.6 / -15.8 / -20.8 | +67 / +56 / +59 / +0.6 | 2.0 | 298 | | H1 negative: reject |
| 2P x3 RK5/6/7 T.50-.53 | +5..+22 | -3..-10 | +29..+66 | 3.0 | 445 | | H1 negative: reject |
| 4F x2 RK3 T.52 / T.54 | +5.5 / +22.5 | +4.7 / +20.1 | +7.0 / +27.1 | 2.0 | 287 | +8.8 / +13.7 | both seasons positive but noisy plateau: SHADOW |
| 4F x2 RK5 T.52 / T.54 | +28.3 / -4.6 | +2.4 / -9.7 | +75 / +4.9 | 2.0 | 294 | | reject |
| 3F x2 RK4 T.52 / T.54 | -6.9 / -10.9 | | | 2.0 | 296 | | reject |
Placebo (outcome shuffle, 10 seeds, selection among 6 top candidates only, so optimistic): BASE real +18.0 vs placebo mean -3.3 p95 +6.3 max +8.1; 4F x2 RK3 T.54 real +22.5 vs placebo mean -1.1 p95 +13.3 max +18.0 (percentile 100%, but the best of 123 candidates picked in-sample: deflate). 2P x1 T.52/.53 percentile 100% too but H1 ~0 so the edge is a 26/27 effect only.
Verdict: the only marginal source that is positive in both seasons is 4F x2 (T.54 RK3) and its neighbours (T.52 +5.5) are far weaker: SHADOW, not an independent source (SE of 286 4-pick slips is ~+-25 pts).

### 1b. UD line-type breakouts (higher_payout / lower_payout / regular) x side x structure (in stage IND and MP)
- Qualified-leg value by line type (WFA pool T.55 RK5, voids excluded, v=hit*mm = EV per 1u leg; break-even 2P needs v~0.535 per leg): lower_payout legs are mostly Overs in non-core props (double_double Over .522 H2 only, points Over .459/mm .88 = .409, reject); higher_payout Unders: pts_reb .547 (25/26 only), pts_ast .511, assists .486, rebounds .480 (H2 .362): negative or 25/26-only; higher_payout Overs: rebounds .539 (H1 .561/H2 .510), threes .521, reb_ast Under .537. None positive in both seasons with n>=100 except rebounds Over higher_payout (.539, thin edge, mm 1.036).
- Slip-level higher_payout-only sets (2P/3F/4F, T .52-.56, Over/Under/both): no cell with both halves positive and >=60 slips except core4|high|both|2Px2 T.57 (+8.1, H2 NaN) and pts_reb|high|Under 2Px2 (+7.5, H2 NaN): 25/26-only. Reject.
- regular-only vs regular+lower (nohi) is identical in most cells (almost all qualified legs are regular): the line-type split does not create separate pools.

### 1c. PP regular-line per-prop-family (stage PPF, 1224 configs: 17 families x side x T{.53,.55,.57,.59} x {2Px2, 3Px3, 3Fx3, 4Fx3, 5Fx3, 6Fx3})
Cells with >=60 slips: 257, mean ROI -7.9, 65 positive, 22 both-halves-positive; 0 of 203 (family, side, structure) groups pass the every-T plateau rule. Nested walk-forward (select top-k by prior ROI/t-stat each month): ALL -11.9..-30.8; 3P -7..-17; 3F/4F -7..+1 (H2 -33..-49); 5F/6F -14..-37; rank-corr -0.2..+0.05. Family selection is not predictive on PP.
Pooled ALL-family T ladder (no family split, still the only PP monotone pattern): 4Fx3 T.53/.55/.57/.59 = +6.2/+4.2/+11.9/+29.5 (spd 3.0/2.9/2.2/1.3, slips 434/425/307/66); 5Fx3 +1.0/+4.0/+18.3/+56.3 (slips 420/385/178/32); 6Fx3 +9.3/+10.1/+35.6/-51 (n=9); 3Px3 +9.8/+12.4/+10.7/+4.3. Family cells that are both-halves-positive but not robust: points 6Fx3 T.53 +94 (63 slips, jackpot), turnovers 3Px3 T.57 +22.6 (25/26-only props), points Under 4Fx3 T.53 +13.7 (95 slips, 1.0 spd, H1 +15/H2 +12), pts_reb 4Fx3 T.53 +12 (83 slips). All are n<120 slips: shadow candidates for data collection only.

### 1d. Prop-family map (UD, WFA qualified, nohi = regular + lower_payout; ROI (H1/H2) n slips; T.55 / T.57)
| family | 2Px2 | 3Fx1 | 4Fx1 | read |
| ALL pooled | +21 (10/40) n298 / +16 (11/40) n223 | +7 (-1/20) n148 / +6 | +14 (14/16) n142 / +28 (18/129) n102 | the only strict plateau passes (UDB cells) |
| threes (Under) | +17 (15/22) n192 | +8 (4/20) n84 | n/a | both seasons positive at T.55; no T.57 cell (too few legs): SHADOW |
| defense (steals/blocks/stocks, Under) | +13 (4/38) n229 / -5 | +7 (4/17) n100 / -39 | -18 | H2-driven; T.57 negative: SHADOW weak |
| rebounds (Under) | +3 (-9/59) n231 / +11 (11/NA) n49 | -8 | n/a | H1 negative: reject |
| stocks | +5 (-4/63) n121 | -7 | | reject |
| core4 (points/reb/ast/threes, Under) | -2 (-8/11) / +12 (12/NA) n137 | -10 / +6 | -12 / +10 | T.55 negative; the T.57 positives are 25/26-only: reject (full-window ELE row -2.4) |
| assists | -5 / -8 | -16 / -12 | -12 / -13 | reject (qualified assists Under hit .508, H2 .479) |
| combos (pra/pts_reb/pts_ast/reb_ast) | -20 / -4 | -20 / -17 | -34 / +2 | reject |
| pts_ast, pts_reb, reb_ast, steals | -12..+2 | -37..-3 | -75 | reject |
| turnovers (25/26 only, not on current boards) | +5 n173 | +2 n80 | | untestable in 26/27: do not use |
| blocks | +19 (27/-100) n34 | | | n too small |
Leg-level map (WFA pool T.55 RK5, voids excluded, regular line): rebounds Under n549 hit .554 (H1 .541/H2 .621); steals Under n318 .541 (.534/.552); stocks Under n270 .548 (.539/.600); threes_made Under n309 .540 (.556/.505, fading); blocks Under n91 .571 (.597/.429); turnovers Under n403 .568 (25/26 only); assists Under n299 .508 (.522/.479) and Over n274 .493; reb_ast Over n494 .514; pts_ast Over n363 .512 (25/26 only); pts_reb Under n134 .463. Props with a 2P-quality leg (v>=.535) in both seasons: rebounds Under, steals Under, stocks Under; every other prop is below break-even or single-season. T.53/.57 leg maps are in x_structure_r9_lines (LEGMAP).
Multiple-comparison control: the nohi grid has 15 of 126 cells both-halves-positive (11.9%) vs 3.3-4.0% under the outcome-shuffle placebo (3 seeds): the pooled pool carries real signal, the family split adds none beyond what the per-bucket qualification already does.
Verdict: per-family T/RK maps are not worth building as extra rules; the bucket-level qualification already encodes it. Family-restricted slips (threes 2P) are a SHADOW source worth ~1.8 spd.

## Task 2 and 3: staking by pool depth, skip thin days, confidence scaler (stage STK, walk-forward; sets UDB, UDH all-legs and UDBR, UDHR placeable-rank; 149 regular days)
Features per day (from the T.55 RK5 qualified pool): depth = number of qualified legs, mean hre, mean mm, mean bucket prior. Percentile = rank among PRIOR bet days only (>=20 prior days). Two memory modes: expanding (all prior days) and rolling 30 bet days.
- REGIME WARNING: depth is not stationary. Mean depth by month (UDHR): Jan 39, Feb 30, Mar 32, Apr 25, Oct 13, Nov 10, Dec 21. 26/27 pools are 1/3 as deep as in Jan-Mar 2026. With the expanding percentile a depth rule is mostly "skip/stake-down everything in 26/27", which the first run of stage STK mistook for skill (UDHR skip q40: kept ROI +64%, 99th percentile vs a same-month random selection). With a rolling-30 percentile the effect largely disappears.
- Correlation of day ROI per slip with the feature (Spearman, 7-day block bootstrap 90%): depth -0.14 [-0.18,+0.13] (UDB), +0.07 [-0.03,+0.29] (UDH): no relation; mean_hre +0.11 [0.00,+0.28] (UDB), +0.18 [+0.10,+0.34] (UDH), +0.06/+0.17 (UDBR/UDHR); mean_mm -0.09..+0.04 (zero); bucket prior -0.13..+0.00 (zero or negative).
Stake rule results (rolling-30 percentile; profit difference vs flat stake with the same average stake, in units over 149 days; stake base 0.3u; P>0 = block-bootstrap probability):
| rule | UDB | UDH | UDBR | UDHR | read |
| depth >= median ? 0.5 : 0.3 | +2.6 (.73) | +4.7 (.87) | +3.4 (.78) | +3.0 (.77) | small, positive in all 4, CI covers 0 |
| scaler x[.6,1.5] by depth | +0.1 (.50) | +7.3 (.99) | +1.8 (.67) | +6.6 (.99) | key-dependent |
| scaler by mean_hre | +6.2 (.95) | +7.4 (1.00) | +3.9 (.86) | +6.4 (1.00) | most consistent |
| scaler by mean_mm | -3.8 | -3.6 | -6.6 | -3.4 | negative (higher payout multiplier days are worse): do NOT scale by mm |
| composite(depth,hre,mm) | +0.6 (.63) | +4.1 (.99) | -0.6 (.38) | +3.7 (.99) | weak |
Expanding-percentile version (regime-contaminated) gave similar signs with larger noise: depth rule +1.0..+3.8u, hre scaler +4.3..+7.9u, inverse control (stake up on thin days) -11.9u for UDH (P .01), so the direction is right but small. Risk: DD at the same average stake changes little (hre scaler 5.7-6.2u vs 6.2-6.7u flat; MC100 p95 11.0u vs 11.8u UDBR, 8.0u vs 9.0u UDHR; P(100d final<0) 4% vs 8% UDBR).
Skip thin days (rolling-30 percentile, skip if depth below q = 10/20/30/40th percentile; kept-day ROI vs all-day ROI): UDB 11.9/11.0/6.3/12.5 vs 18.0; UDBR 14.9/10.4/10.6/16.0 vs 15.5 (kept worse or equal in all q); UDH 26.3/32.0/37.3/46.3 vs 21.3; UDHR 27.0/29.8/38.3/49.7 vs 21.9 (placebo percentile 55-100% only at q30-q40, i.e. when 45-60% of days are dropped). Sign flips with the fill key (B sets worse, H sets better) and the 26/27 pool skips most days: NOT SUPPORTED. Thin days are not worse days; they are the live regime.
Verdict: do not skip thin days. Optional shadow stake rule: stake = 0.3u x clip(0.6 + 0.9 x percentile_30d(mean hre of today's qualified pool), 0.6, 1.5) (mean stake 0.29u, never above 0.45u); expected gain ~+4..+7u per 150 days on 3 slips/day = +0.3..+0.5 ROI pts of bankroll-weighted profit; needs >=30 live graded days before switching on. The simpler depth >= rolling median rule gives about half of that.

## Task 4: Sleeper / Fliff payout tables (web research 2026-12-22)
Sources and what they say:
- Sleeper support, "SleeperPicks basics" (support.sleeper.com/en/articles/5556078): All-In 2P 3x, 3P 6x, 4P 10x, 5P 20x, 6P 35x, 7P 50x, 8P 100x. Classic (partial): 2P 0.5x(1/2) 2x(2/2); 3P 1x(2/3) 3x; 4P 1.5x(3/4) 5x; 5P 2x(4/5) 10x; 6P 2.5x(5/6) 20x. 2-8 picks, multiple teams. No per-pick multiplier text, no void rule on that page. NOTE the All-In column is identical to the Betr Perfect table in R7 (3/6/10/20/35/50/100): copy/stale risk. Confidence in these as CURRENT Sleeper numbers: LOW.
- Sleeper "Player Picks rules" (9047931): 2-8 picks; voided picks: 3+ pick contests re-graded with adjusted payouts, 2-pick contests cancelled and refunded; incorrect pick may reduce score to zero; payout = entry x VS Score. No tables.
- Sleeper flex help (9261402): Flex needs 3+ picks, two-miss payout needs 5+ picks, minimum Flex multiplier 1.25x. No table.
- bettorsinsider.com Sleeper review: each pick has a dynamic multiplier from its assessed probability; entry payout = product of pick multipliers; Max/All-In needs all correct; Flex allows 1-2 misses at reduced multipliers. This matches our measured own-board per-leg mean of 1.808 (p10 1.71, p90 1.93).
- oddsreference.com comparison (checked 2026-07-19 per page): lists Sleeper 2P 3x, 3P 5x, 4P 10x, 5P 20x (cap 5 picks); Flex 3P 2x/1.25x, 4P 5x/1.5x, 5P 10x/2x/0.4x. Conflicts with the support page (3P 6x vs 5x; 6-8 picks) and looks copied from PP/UD tables: LOW.
- Fliff official rules page (getfliff.com/fliff-pickem-contest-rules): every selection has a Selection Multiplier set by hit likelihood; Contest Multiplier = product; Contest Score = multiplier x entry; Max Payout needs all correct; Flex up to 1 miss; SuperFlex up to 2 misses; Flex/SuperFlex refunded if <3 selections remain after voids; 2-selection Max entry: one win + one void pays entry x the winner's multiplier, otherwise refund; 3+ selections recalculated, refund if <2 remain; same-game voids cascade; DNP = under 1 second (NBA); multipliers locked at submit and subject to change; 12 eligible states. NO payout table by number of correct picks and no minimum-guarantee amounts. Confidence: structure HIGH, Flex tiers NONE.
Recomputed break-even margins vs R8 table (own-board per-leg multiplier product, builder cell T.55 RK5 sr x3, 54 flag days, 26/27 only, n tiny):
| structure | R8 Sleeper break-even top | published top (support page) | margin | R9 priced ROI fixed table / own-mult scaled | slips |
| 2P | 2.78 | 3.0 | +8% | +6.9 / +5.5 (cells mean +0.8 / -1.6) | 140 |
| 3P | 5.35 | 6.0 | +12% | +4.1 / +1.5 (+6.3 / +2.4) | 125 |
| 4P | 9.62 | 10 | +4% | -11.7 / -14.6 (-13.2 / -18.3) | 104 |
| 5P | 11.0 | 20 | +82% | +50.9 / +40.1 (+35.4 / +23.9) | 76 |
| 6P | 13.0 | 35 | +169% | +112 / +82.5 (+19.0 / +2.3) | 54 |
| 3F (Classic) | 3.10 | 3.0 | -3% | -6.1 / -7.4 | 125 |
| 4F | 5.31 | 5.0 | -6% | -12.2 / -14.2 | 104 |
| 5F | 6.00 | 10 | +67% | +6.6 / +0.6 | 76 |
| 6F | 9.20 | 20 | +117% | +45.5 / +30.2 | 54 |
Product-of-own-multipliers check (Fliff own mean 1.860/leg, Sleeper 1.808): Max 2P 3.46/3.27, 3P 6.43/5.91, 4P 11.97/10.69, 5P 22.3/19.3, 6P 41.4/34.9 against R8 break-evens 2P 2.78-3.49, 3P 5.35-6.14, 4P 9.62-10.71: margins of +0..+25% on 2P-4P, large on 5P-6P (jackpot, 85-93% losing days, tens of slips). Mean cell ROI across T/RK/n is only +0.8 (2P) .. +6 (3P) and negative for 4P/3F/4F, so only 2P/3P Max entries have a small margin and the 5-6 pick positives are variance. 25/26 untestable (no own-board history before 2026-10-20). Verdict: Sleeper/Fliff stay SHADOW; owner must confirm the in-app multiplier product and Flex tiers for 3 live slips before any stake. Do not trust 5P/6P ROI.

## Task 5: Betr
- Published Perfect Play: SaturdayDownSouth (retrieved 2026-12-22) 2P 3x, 3P 6x, 4P 10x, 5P 20x, 6P 35x, 7P 50x, 8P 100x, 9P 200x, 10P 300x; RotoWire (older) 3/5/10/20/30/50/100 for 2-8 picks and says 9-10 picks exist. Dynamic/Flex Play: one miss allowed at a reduced multiplier, no numbers; lines.com: Perfect 2-8, Flex 2-10, injury/pick protection lets up to 2 picks miss. All-under/all-over discount: NOT documented on any public page found (R7 measured all-LESS discount from the app: 2.75/5.5/9 for 2-4P; unconfirmed). Confidence: LOW; owner must confirm in-app.
- Data: Apify crawloop "Betr Picks Player Props Scraper" (marked Deprecated): returns current lobby only (line, side, player, stat, start_time), NO multiplier/price (null), uses curl_cffi Chrome TLS impersonation + US residential proxy for the GraphQL endpoint (no Turnstile claim), pay per usage; no history. crawloop dfs-multi-source board is also live snapshots only; "historical snapshots" means running the actor daily and storing. lines.com has no history or payout table. SportsGameOdds lists a Betr SPORTSBOOK feed (not Picks). Conclusion: no public historical Betr Picks board exists; feasibility of own history = start daily snapshots now (line, side, multiplier from the app, graded result from player_game_log): ~120 days needed for a first test (Betr stays REJECT until then). Turnstile could be avoided only by the GraphQL route above (needs US residential proxy: cost/terms risk, not tested here).

## Task 6: OWNER ELECTION table (stage ELE; regular days, playoffs skipped, 149 days; stake columns use 100-day block-bootstrap Monte Carlo; hc = 8-pt haircut per slip)
| app | set (structure, T, RK) | spd | ROI | deflated (-8) | boot90 ROI | 25/26 | 26/27 | placeable flag window ROI (54d) | losing days | longest run (obs / MC p95) | max DD @1u | DD p95 @0.3u raw/hc | DD p95 @0.5u raw/hc | drought p95 (raw/hc) | P(100d<0) raw/hc | verdict |
| UD | UDBR 2Px2+4Fx1 T.55 RK5/3 sr, chain | 2.89 | +15.5 | +7.5 | [+1.5,+28.5] | +13.9 | +18.7 | +18.7 | 50% | 5 / 8 | 21.9u | 12.4/16.2u | 20.7/27.1u | 81/96d | 7%/24% | ADOPT (builder v3.6 as is) |
| UD | UDHR (same sets, rav_hand_shr fill) | 2.89 | +21.9 | +13.9 | [+7.2,+37.9] | +23.9 | +18.1 | +18.1 | 43% | 5 / 7 | 23.3u | 9.0/11.9u | 15.0/19.8u | 65/86d | 2%/11% | ADOPT with UDBR |
| UD | UDBR + UDHR, caps P3L2G6 | 3.53 | +18.3 | +10.3 | [+5.9,+31.5] | +19.3 | +16.2 | +16.2 | 55% | 6 / 9 | 18.5u | 11.6/15.4u | 19.4/25.7u | 71/92d | 3%/15% | ADOPT (PRIMARY, stake 0.3u, up to 0.5u) |
| UD | + UD-threes 2Px2 T.55 (family) P3L2G6 | 4.05 | +19.4 | +11.4 | [+6.9,+32.3] | +19.8 | +18.6 | +18.6 | 56% | 7 / 10 | 17.7u | 11.8/16.0u | 19.6/26.7u | 66/90d | 2%/12% | SHADOW (family cell, 192 slips, T.57 absent) |
| UD | + 4F x2 T.54 RK3 (after UDB) P3L2G6 | 4.72 | +20.1 | +12.1 | [+7.8,+33.0] | +20.2 | +20.0 | +20.0 | 52% | 6 / 8 | 19.3u | 12.5/17.7u | 20.9/29.6u | 63/89d | 2%/11% | SHADOW (neighbour cell +5.5; selected in-sample) |
| UD | UDBR + 4F x2 (no UDHR) | 4.60 | +16.6 | +8.6 | [+3.2,+30.0] | +16.4 | +17.2 | +17.2 | 51% | 6 / 8 | 26.6u | 14.5/20.1u | 24.1/33.6u | 75/95d | 4%/19% | SHADOW |
| UD | UD-threes 2Px2 alone | 1.81 | +17.2 | +9.2 | [+0.2,+34.7] | +15.3 | +21.8 | +21.8 | 55% | 6 / 9 | 12.5u | 8.1/10.5u | 13.5/17.5u | 79/96d | 7%/22% | SHADOW |
| UD | UD-defense 2Px2 alone | 1.89 | +13.3 | +5.3 | [-5.5,+33.3] | +4.5 | +37.7 | +37.7 | 53% | 4 / 7 | 20.5u | 9.6/12.3u | 16.0/20.5u | 90/99d | 14%/33% | SHADOW weak |
| UD | core4 Under 2Px2 | 1.97 | -2.4 | -10.4 | [-18.0,+14.4] | -5.8 | +5.4 | +5.4 | 58% | 7 / 10 | 45.5u | 15.9/19.9u | 26.5/33.1u | 100/100d | 59%/80% | REJECT |
| UD | marginal 2P T.50-.53 x1-3 | 1.0-3.0 | +12..+23 | | | -12..+2 | +50..+80 | | | | 24-64u | | | | | REJECT (H1 ~0) |
| PP | PP4Fx3 T.57 RK5 hre | 2.24 | +11.9 | +3.9 | [-6.5,+29.7] | +13.2 | +7.4 | +7.4 | 64% | 8 / 13 | 27.0u | 11.9/15.2u | 19.8/25.4u | 94/100d | 17%/37% | SHADOW (0.1-0.2u) |
| PP | PP5Fx3 T.57 | 1.51 | +18.3 | +10.3 | [-4.6,+42.8] | +24.0 | +0.9 | +0.9 | 80% | 15 / 16 | 23.5u | 9.5/11.3u | 15.8/18.9u | 88/97d | 12%/25% | SHADOW (H2 flat) |
| PP | PP3Px3 T.57 | 2.66 | +10.7 | +2.7 | [-9.7,+32.5] | +13.8 | +2.8 | +2.8 | 71% | 10 / 13 | 51.0u | 19.8/24.2u | 33.0/40.4u | 97/100d | 24%/42% | SHADOW weak |
| PP | PP6Fx3 T.57 (lottery) | 1.20 | +35.6 | +27.6 | [-19.2,+89.2] | +37.6 | +29.3 | +29.3 | 93% | 21 / 29 | 27.0u | 14.1/16.0u | 23.5/26.7u | 95/99d | 15%/22% | SHADOW lottery only, 0.05-0.1u (113 slips, jackpots) |
| PP | any per-family PP set | | | | | | | | | | | | | | | REJECT (0/203 groups, nested -12..-37) |
| Sleeper | 2P/3P Max entries, own multipliers | 1.0-3.0 | +1..+7 (54d) | | | n/a | +1..+7 | | 55-70% | | | | | | | SHADOW (needs real table; margin +4..+12%) |
| Sleeper | 5P/6P and Flex | | +0..+112 (n 54-76) | | | n/a | | | 88-93% | | | | | | | REJECT as evidence (variance) |
| Fliff | 4P-6P Max (R8 proxy +17.2) | 1.7 | n/a | | | n/a | +17.2 | | 66% | 7 | 12.3u | | | | | SHADOW (no payout table) |
| Betr | forced-mix / any | | | | | flips | flips | | | | | | | | | REJECT (no data, tables unconfirmed) |
Positives reasons: UDBR/UDHR are positive because the qualification keeps only buckets that beat 0.55 value in both seasons (placebo percentile 100%, p95 +6..+8 vs real +18); shadows are positive only in one season or on <200 slips or after in-sample selection (flag column). Negative: PP regular lines are priced efficiently (2P/3F break-even leg hit .5774), no family has a repeatable edge.

## Handoff
- Builder: keep v3.6 UDBR+UDHR under P3L2G6 at 0.3u (0.5u cap) as the primary. Add shadows only to logs: UD-threes 2Px2, 4F x2 T.54 RK3, PP4Fx3 T.57 at <=0.1-0.2u until 30 live graded days exist. Do NOT add a thin-day skip. Do NOT stake by mm.
- If a stake scaler is wanted: mean-hre rolling-30 percentile scaler above (needs only the day's qualified pool, no new data). Validate on live slips first.
- Data prerequisites unchanged: legs_graded ends 2026-12-16 (legs-refresh engineer). The staking and skip results should be re-run when 26/27 has >=120 bet days (depth regime will then be better represented). Re-run stage IND/ELE after that.
- Owner confirmations needed (cannot be got online): Sleeper and Fliff real multiplier/Flex tables by taking 3 slips on each app; Betr all-under discount.
- Betr history requires own daily snapshot logging; no public source.

## Final table
| app | structure | slips/day | ROI | 25/26 | 26/27 | losing days | run | max DD (1u) | verdict |
| UD | UDBR 2Px2+4Fx1 T.55 | 2.89 | +15.5 (defl +7.5) | +13.9 | +18.7 | 50% | 5 | 21.9u | ADOPT |
| UD | UDHR (rav_hand fill) | 2.89 | +21.9 (+13.9) | +23.9 | +18.1 | 43% | 5 | 23.3u | ADOPT |
| UD | UDBR+UDHR P3L2G6 | 3.53 | +18.3 (+10.3) | +19.3 | +16.2 | 55% | 6 | 18.5u | ADOPT primary |
| UD | + threes 2Px2 | 4.05 | +19.4 (+11.4) | +19.8 | +18.6 | 56% | 7 | 17.7u | SHADOW |
| UD | + 4F x2 T.54 RK3 | 4.72 | +20.1 (+12.1) | +20.2 | +20.0 | 52% | 6 | 19.3u | SHADOW |
| UD | per-family map / defense / core4 / line-type / marginal 2P | 1-3 | -2..+17 | mixed | mixed | | | | REJECT (no robust family edge) |
| UD | skip thin days | | | | | | | | REJECT |
| UD | hre-scaler stake / depth stake | 2.9 | +18..+27 vs +15..+22 flat | | | | | | SHADOW rule |
| PP | PP4Fx3 T.57 | 2.24 | +11.9 | +13.2 | +7.4 | 64% | 8 | 27.0u | SHADOW |
| PP | PP5Fx3 T.57 | 1.51 | +18.3 | +24.0 | +0.9 | 80% | 15 | 23.5u | SHADOW |
| PP | per-family regular PP | - | -7.9 mean | - | - | - | - | - | REJECT |
| Sleeper | 2P/3P Max (published table) | 1-3 | +1..+7 | n/a | +1..+7 | 55-70% | - | - | SHADOW, needs confirmed table |
| Fliff | Max structures | 1.7 | +17 (proxy) | n/a | +17 | 66% | 7 | 12.3u | SHADOW, no table |
| Betr | any | - | n/a | - | - | - | - | - | REJECT, no data |

## Next 5 ideas
1. Log own-board Sleeper/Fliff/Betr daily with the real in-app multipliers (the single largest evidence gap).
2. Rerun staking/skip with a regime-normalised depth (pool depth relative to slate size / games count) once 120 bet days of 26/27 exist.
3. Test 4F x2 and threes 2P as a pre-registered forward shadow (30 days, 0.1u) rather than more in-sample grids.
4. Check whether rebounds/steals/stocks Unders (the only props with 2P-quality legs in both seasons) deserve a dedicated T cell in the qualifier (n small; needs 26/27 growth).
5. Add the PP T ladder (4F/5F at T.57-.59) to the live shadow with its own 0.1u stake and compare monthly to this table.
