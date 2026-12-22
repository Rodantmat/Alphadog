# AGENT_STRUCTURE_LOG - ROUND 7 (continuation of AGENT_STRUCTURE_LOG.md; treat the pair as one document)


## Round 7 (2026-12-22) - postseason, PP re-run, Sleeper/Fliff derived sets, Betr, multi-app portfolio
Engine: nba/research_structure_r7.py (r6 machinery generalised: faithful replay, strict monthly WFA n>=60 both seasons pooled, veto b2, rank key hre, real void evaluator, own-board existence constraint, measured Betr tables). Lines: nba_research.x_structure_r7_lines (runs r7po r7poq r7pp r7sx r7bt r7pf r7pfa r7pfb r7pfc); daily series: x_structure_r7_series. Window Jan 1-Dec 16 2026 (H1 = Jan-Jun = 25/26, H2 = Jul-Dec = 26/27), real voids, stake 1u/slip unless noted. Everything below uses real data only; items picked in-sample are flagged.

### 1. Postseason (answer: UD must skip playoff days AND keep playoff legs out of bucket stats; PP has no evidence either way, use the same rule)
- Calendar: 2026-27 regular season ends 2027-04-11, play-in Apr 13-16, playoffs from Apr 17 (nba.com key dates). So the rule is irrelevant for live betting until mid-April 2027; before that it only decides how history is used. History in legs_graded: 2026 playoffs 04-14..06-13 (47 days; UD 17,243 graded legs, PP 66,011), 2025 playoffs 04-15..06-22 (outside the WFA window 2025-07+).
- Board shape: UD legs/day 272 in May (26 days) vs 1,496 in March; PP 1,104 vs 4,643. Mean multiplier is the same (UD 1.730 vs 1.738, PP 2.357 vs 2.313). Calibration of hit_rate_est is fine in the playoffs (gap won-hre: UD -0.0003..+0.0014, PP -0.0024..+0.0050 by month). The damage is not miscalibration, it is thin slates: rank<=5 legs/day UD 183 vs 240-318, PP 100 vs 118-201.
- Rank<=5 legs by hre (hit / hre): UD playoffs 2026 .5066/.5084 (n 8,592) vs 25/26 regular .5250/.5272 vs 26/27 regular .5460/.5517; UD playoffs 2025 .5302/.5334. PP: .5134/.5026 vs .5099/.5071 vs .5206/.5066.
- Qualified pools (T.55 RK5, stats exclude playoff legs): UD regular days 26.4 legs/day, hit .5298 (v .5281, prior bucket v .572, void 3.1%, Under 63%); playoff days 12.4 legs/day, hit .5062 (v .5062, prior .568, void 2.6%, Under 71%, n=569). T.57: UD 11.0/day hit .5304 vs playoffs 3.4/day hit .4717 (n=159). PP T.55: hit .5458 (24.0/day, void 3.3%) vs playoffs .5250 (19.0/day, void 1.2%, Under 96%); T.57 .5489 vs .5136. Playoff void rate is lower (2.1-2.6% vs 3.1-3.7%).
- Builder-rule comparison (ROI, H1/H2, bet days; real voids):
| App set | R0 naive (stats incl PO, bet all) | R1 skip PO days + PO legs out of stats | R1b skip PO days only | R2 bet PO days, PO legs out of stats | R3 R1 + PO days with PO-only qualification | ROI on the PO days themselves (R2) |
|---|---|---|---|---|---|---|
| UD-B 2Px2+4Fx1 T.55 sr reg+lo | +5.6 | **+18.7** (11.2/32.7, 149 d) | +13.9 | +9.1 | +11.8 | -28.3 (46 d), 2.5 slips/day |
| UD-C 4Fx3 T.55 RK3 sr | +3.2 | **+13.0** | +5.8 | +9.5 | +6.7 | -16.1 (24 d) |
| UD-A v3.5 4Fx3 T.545 RK4 ev | +2.9 | **+8.7** | +3.6 | +4.6 | +5.6 | -19.9 (27 d) |
| PP5Fx3 T.55 RK5 hre | +12.8 | +4.0 | +8.0 | +9.3 | +4.1 | +69.4 (13 d) |
| PP5Fx3 T.55 RK5 stored-sr | +10.9 | +8.0 | +7.3 | +11.8 | +10.6 | +54.1 (13 d) |
| PP6Fx3 T.55 RK5 hre | +10.6 | +10.1 | +13.7 | +7.0 | +7.0 | -55.3 (11 d) |
| PP3Px3 T.57 RK5 hre | +16.1 | +10.7 | +13.8 | +13.1 | +9.5 | +26.1 (27 d) |
| PP4Fx3 T.55 RK5 hre | -1.4 | +4.2 | -3.0 | +7.6 | +2.4 | +27.5 (26 d) |
| PP5Px3 T.55 RK5 hre | +12.6 | -1.3 | +7.2 | +5.0 | -5.2 | +76.5 (13 d) |
- Paired (stats-excl minus stats-incl, same days, 7-day blocks): UD-B +4.9 [-0.1,+11.2] P>0 .94 (regular days), UD-C +7.2 [+0.8,+14.1] .97, UD-A +5.1 [-2.7,+13.6] .85; PP5Fx3 hre -4.0 [-10.7,+2.3] .15, PP6F -3.6 [-19.3,+10.3], PP3P -3.0, PP4F +7.3 [+0.4,+15.4] .96, PP5P -8.5 [-23.3,+5.0]. UD: playoff legs contaminate regular-season buckets and UD playoff-day ROI is negative in 3 of 3 sets (-16..-28, 24-46 days, each SE ~15-20): total effect of R1 vs naive +5.8..+13.1 ROI points (r6's "about 9 points" reproduced). PP: playoff-day results swing -55..+77 on 11-27 bet days (noise); stats-exclusion effect is mixed in sign. PO-only qualification (prior playoffs only, n>=60) is better than R2 for UD-B (+11.8 vs +9.1) but still -13.5 on the PO days and below R1 -> not worth the complexity.
- BUILDER RULE: (1) bucket stats (legs_graded -> qualify) exclude legs whose game_date is in the playoffs (04-14..06-30 2026; in 2027 use the NBA play-in/playoff dates, regular season ends 2027-04-11) for UD and PP; (2) UD: do not build slips on playoff/play-in days (skip; the three UD sets lost -16..-28 ROI on the 24-46 playoff betting days); (3) PP: same rule for uniformity (no evidence of harm or benefit; shadow only anyway); (4) re-open the question after the 2027 playoffs when 2 more playoff samples exist (2025, 2026, 2027).
- Idea not tested: absolute hre threshold instead of rank bucket on thin slates (the rank-5 leg of a 3-game slate is weaker than the rank-5 leg of a 12-game slate).

### 2. PrizePicks (regular only; goblin/demon never loaded) - PP5Fx3 is a robust SHADOW, not a live-stake candidate
- Grid: 648 cfgs = {2P,3P,4P,5P,6P,3F,4F,5F,6F} x n{1,3,6} x T{.53,.55,.57} x RK{3,5} x key{hre, stored score_roi 'sr'} x {stats-excl-PO, stats-incl-PO}. Primary = stats-excl-PO, regular-season eval days (r6 protocol), WFA monthly, voids real. NOTE: the live builder's PP "sr" = hre x mm with mm=1, i.e. identical to the research column "hre"; the research 'sr' column is the stored hand-blend score_roi and is weaker for PP5F.
- Structure means over all cfgs (regular days; all days incl PO in brackets): 2P -6.5 (-4.8), 3F -6.4 (-3.8), 3P +4.5 (+8.6), 4F +2.7 (+7.0), 4P -1.6 (+4.9), 5F +5.9 (+10.4), 5P +4.9 (+13.2), 6F +13.3 (+16.2), 6P +16.2 (+19.8). Both-halves>0 share of cfgs: 2P 3%, 3F 0%, 3P 31%, 4F 14%, 4P 6%, 5F 47%, 5P 19%, 6F 47%, 6P 42%. 2P and 3F are structurally negative (break-even leg hit .5774); the positive means are 5-6 pick jackpot structures (lose 71-93% of days, DD@1u 52-115u).
- Smoothness criterion (cell = structure x n x key; neighbours = the 6 T x RK cells): pass = all 6 neighbours ROI>0 AND >=5/6 both halves>0. 1 of 54 cells passes: 5Fx3 key hre (neighbour ROIs T.53 RK3 +5.8, RK5 +1.0; T.55 RK3 +13.4, RK5 +4.0; T.57 RK3 +27.7, RK5 +18.3; mean +11.7, min +1.0; both halves positive 5/6). Near-misses: 6Fx3 hre (+20.7, 6/6 positive, both 4/6, DD 77u), 5Fx1 hre (+17.8, 6/6, both 3/6), 3Px3 hre (+9.6, 6/6, both 2/6), 4Fx3 hre (+5.9, 6/6, both 2/6). The highest raw means (6Px1/6Px3/6Fx1 sr, +24..+38) fail smoothness (min -7..-33) and lose 79-96% of days.
- PP5Fx3 hre cells: the live builder cell T.55 RK5 = +4.0 (H1 +2.5, H2 +8.0; lose 76%, run 20, DD 80.6u at 1u, dry 128, 2.7 slips/day, 141 days); ENS of the 6 neighbours +8.4 (H1 +7.1, H2 +11.5, lose 65%, run 10, DD 42.4u, boot90 ROI [-10.0,+28.3], DD95@1u 51.9u -> stake .39u, with an 8-pt haircut boot90 [-18.0,+20.3] DD95 70.9u -> stake .28u). T.57 cells +18..+28 but only 104-118 days and 1.2-1.5 slips/day (T chosen in-sample). PP5Fx3 with the stored sr key: ENS -0.5 -> key matters (hre only).
- NESTED walk-forward (choose config on prior months only, Mar-Dec): ALL universe mean cfg +3.7, nested roi k1/5/10 -17.6/-14.2/-9.2, tstat -1.4/-8.3/-3.6; hre-key universe nested -34..-12 (random pick +6.7); sr-key universe roi k5/k10 +7.4/+7.7 (random +0.7); 5-6 pick universe -18..-1; 2-4 pick -6.6..+4.9; the 6 smooth-pass neighbours chosen monthly -9.6..-2.3 (the cell is a neighbourhood effect, not a selectable config); rank-corr(criterion, next month) -0.11..+0.06. Verdict: no honest PP edge; the best honest statement is a thin positive neighbourhood (5Fx3 hre) of about +4..+8 +/-18.
- Goblin/demon (legs_graded 2025-07+): regular v=hit x factor/1.7857 .4998 (290,005 legs), goblin .4907 (hit .6474, factor 1.353; 367,430), demon .4995 (hit .2679, factor 3.329; 452,914) -> no leg-level edge either; they stay out: the pool loads line_type='regular' only, the builder must keep rule 4 (regular AND standard line in newest pp_board_row) and never offer a goblin/demon as a swap substitute.
- Decision: keep PP5Fx3 T.55 RK5 hre as SHADOW (already built as PP5; builder sr==hre for PP). Promote to a live 0.2u only after 60 graded live days with ROI > 0 AND the paired shadow vs these ENS numbers is not worse than -10 pts. Optional second shadow: 5Fx3 T.57 RK5 hre (in-sample T, 1.5 slips/day). No 2-4 pick PP cell is worth shadowing except 3Px3 hre (near-miss, +9.6, both halves 2/6).

### 3. Sleeper / Fliff derived from UD history (own-board existence; evaluation 2026-10-20..12-16 only = 26/27, 32-45 betting days, so 25/26 is not testable and ROI SE is +/-40 or more)
- Method: UD regular-line legs qualified by WFA on UD history (both seasons pooled, hre rank, stats excl PO), filtered to legs whose (date, player, prop, side, line) exists on the app's own board (board_roi: 59 days, sleeper 195,496 legs, fliff 111,731 legs), 1152 cfgs = Flex 3-6 x n{1,3} x T{.53,.55,.57} x RK{3,5} x key{hre,sr} x pool{regular only, regular+lower_payout} x 3 payout proxies: PPflex (PP table 3/1, 6/1.5, 10/2/.4, 25/2/.4), UDflex (UD Flex table 3.25/1.09, 7.2/1.5, 10/2.5, 25/2.6/.25 with mm=1 = the "Standard-style" proxy), UDflex-ownmult (same table with the app's own per-leg multiplier / 1.7857). 828 cfgs have >=10 bet days.
- Mean ROI over the T x RK x key x pool cells (k* = payout scale at which ROI = 0; top prize needed in brackets):
| Structure | Sleeper PPflex | Sleeper UDflex | Sleeper UD-ownmult | Fliff PPflex | Fliff UDflex | Fliff UD-ownmult |
|---|---|---|---|---|---|---|
| 3Fx3 | +2.4 (k* .989) | +12.0 (.904) | +1.3 (.991) | +9.0 (.944) | +19.4 (.864) | +8.5 (.926) |
| 4Fx3 | +5.3 (.962) | +16.9 (.868) | +0.1 (1.033) | +4.9 (.971) | +16.1 (.877) | +8.1 (.957) |
| 5Fx3 | **+19.3 (.854; needs 8.5x vs 10x)** | +16.6 (.869) | +7.2 (.949) | **+19.8 (.855)** | +17.8 (.866) | +20.7 (.850) |
| 6Fx3 | +7.0 (1.123; needs 28.1x vs 25x) | +12.2 (1.037) | +2.0 (1.141) | +7.3 (1.128) | +13.5 (1.037) | +17.9 (.996) |
| 5Fx1 | +32.1 (.791) | +28.5 (.810) | +13.1 (.930) | +36.0 (.774) | +33.8 (.786) | +30.4 (.813) |
(4Fx1 +19..+38 under PP/UD tables, +8..+21 own-mult; 3Fx1 -2..+19; 6Fx1 -1..+16; the share of cfgs >0 is 50-88% for 5Fx3 and 38-62% for 6Fx3.) Median cell by app/proxy: Sleeper PPflex +6.6 (p10 -12.1, p90 +48.6), UDflex +14.8, ownmult +2.0; Fliff PPflex +9.4, UDflex +17.0, ownmult +10.2.
- Builder cell (5Fx3 T.55 RK5 sr regular-only; builder SL5/FL5): Sleeper PPflex +17.9 (lose 67%, run 8, DD 12.9u@1u, 1.6 slips/day, 33 days, boot90 [-38.6,+82.6], k* .848), UDflex +13.4, ownmult +13.5; Fliff PPflex +17.2 (32 days, k* .853), UDflex +13.4, ownmult +29.3. In-sample best cells (+84..+110%) are 27-53-day jackpot cells; ignore. Sensitivity of the builder cells to a uniform payout scale .8/.9/1.0/1.1/1.2: Sleeper PPflex 5Fx3 -5.7/+6.1/+17.9/+29.7/+41.5; 4Fx3 -22.1/-12.4/-2.7/+7.1/+16.8; 3Fx3 -26.5/-17.3/-8.1/+1.1/+10.2; 6Fx3 +47.9/+66.4/+84.8/+103.3/+121.8 (3 jackpot hits).
- How much to trust: 5-pick Flex is the only structure that stays positive under all three proxies (mean +7..+21; payouts could be about 5-15% worse than the table and the average cell still breaks even). If the real payouts are more than ~13-15% below the PP-table scale, the average 5F cell is negative (k* .85). 3F/4F depend on the UD-style table (3.25/7.2 tops), 6F depends on a handful of 25x hits. Nothing here counts as a pass of the 25/26 rule (not testable): keep SL5/FL5 SHADOW; confirm the real table (screenshot of a 5-pick Flex with all tiers) before any stake. Re-test on 60+ own-board graded days (about 2027-01-20) with the confirmed table.

### 4. Betr
- Betr's own pricing (ValidateEntryWithRules, nba_config.pp_slip_rules betr_payout_v1, measured 2026-10-18/19, read-only): Perfect 2..10 picks 3/6/10/20/35/50/100/200/300; Dynamic 2: 2/0.5, 3: 3/1, 4: 6/1.5, 5: 10/2/0.4, 6: 20/1.5/1, 7: 35/2/1.25; all-LESS entries are discounted (Perfect 2.75/5.5/9/18/31.5, Dynamic 5: 9/1.75/.25, 6: 18/1.25/1; one MORE leg restores the full table). Public cross-check (RotoWire Betr-vs-ParlayPlay page, undated): Perfect 3/5/10/20/30/50/100 for 2-8 picks and no Dynamic numbers - differs from the measured 3-pick 6x and 6-pick 35x, so treat the public page as stale; the measured table is the real one.
- There is no Betr board history (board_roi/legs_graded cover fliff, prizepicks, sleeper, underdog), so the only proxy is PP regular legs (assumes the Betr line equals the PP standard line; unverified) priced with the measured table (all-LESS discount applied slip by slip). 272 cfgs (2-7 picks x n{1,3} x T x RK x key): mean ROI by structure: 2F -20, 2P -14, 3F -11, 3P -5/+1, 4F -6/-4, 4P -8, 5F +0.9/-6.1 (n 1/3), 5P +7.7/-5.8, 6F +9.2/+4.0, 6P +12.4/+0.5, 7F +14.7/+4.4; both-halves>0 only 0-42% of cfgs. Same PP cells under the PP table: 5Fx3 T.55 +4.0 vs Betr -8.7 (hre) / -6.8 (sr); 6Fx3 T.55 +10.1 vs -0.4: Betr's table (6F top 20x vs 25x, all-LESS discount) costs about 10-13 points. Under share of the qualified PP pool is 92-100%, so most slips are all-LESS and pay the discounted table.
- Break-even requirements (iid legs, per-leg hit p*): regular table 3P .5503, 4F .5503, 5F .5425, 6F .5456, 5P .5493, 7F .5526; all-LESS table 3P .5665, 4F .5740, 5F .5663, 6F .5571, 5P .5610, 4P .5774. Qualified PP pool realised hit: .5458 (T.55), .5489 (T.57) -> above the regular 5F/6F p* by only .3-.5 pts and below the all-LESS p*. Betr is positive only if (a) every slip contains >=1 MORE leg and (b) hit stays >=.55-.56 on those legs; untested (needs an Over/Under mix constraint). Verdict: nothing derivable; no Betr slips. Next: test forced 1-MORE slips once Betr board history exists (the Betr harvester is blocked by Turnstile, see BETR_BUILD_STATE.md).

### 5. Multi-app daily portfolio (regular-season days, exposure cap across apps counts slips containing the same player / same player-prop-side leg / same game; priority UDB, UDC, PP5F, PP6F, SL5, FL5)
- Sets (at 1u/slip): UDB 2Px2+4Fx1 T.55 sr reg+lo: +18.7 (11.2/32.7), 3.0/d, lose 52%, run 5, DD 23.0u; UDC 4Fx3: +13.0, 2.9/d, DD 32.7u; PP5F T.55 hre +4.0, 2.7/d, DD 80.6u; PP6F +10.1, 2.6/d, DD 116.6u; SL5/FL5 +17.9/+17.2 on 33 days (proxy).
| Portfolio | cap (player/leg/game) | slips/day | ROI | H1 / H2 | lose days | run | DD@1u | drought |
|---|---|---|---|---|---|---|---|---|
| UDB | none | 3.0 | +18.7 | +11.2 / +32.7 | 52% | 5 | 23.0u | 30d |
| UDB | 3/2/6 | 2.1 | +19.1 | +7.5 / +40.4 | 50% | 5 | 19.5u | 31d |
| UDB + UDC | none | 5.7 | +15.9 | +7.0 / +33.8 | 57% | 6 | 44.2u | 45d |
| UDB + UDC | 3/2/6 | 3.0 | +15.8 | +0.8 / +45.1 | 49% | 5 | 28.4u | 89d |
| UDB + PP5F (T.55) | none | 5.5 | +11.9 | +6.9 / +22.7 | 56% | 6 | 50.5u | 106d |
| UDB + PP5F (T.55) | 3/2/6 | 4.4 | +13.3 | +8.0 / +25.0 | 52% | 6 | 42.4u | 122d |
| UDB + PP5F (T.57, in-sample T) | none | 4.1 | +18.6 | +15.3 / +25.6 | 54% | 5 | 21.7u | 21d |
| UDB + PP5F (T.57) | 3/2/6 | 3.2 | +17.3 | +11.5 / +29.8 | 50% | 4 | 15.5u | 26d |
| UDB+UDC+PP5F+PP6F+SL5+FL5 | none | 11.3 | +12.1 | +5.7 / +24.7 | 57% | 7 | 150.4u | 122d |
| same | 4/3/8 | 7.0 | +13.4 | +8.3 / +24.1 | 54% | 7 | 86.5u | 122d |
| same | 3/2/6 | 5.3 | +12.4 | +3.7 / +30.1 | 51% | 6 | 61.2u | 106d |
| same | 2/2/5 | 5.0 | +7.7 | -2.2 / +27.8 | 52% | 6 | 72.1u | 124d |
- Frontier (cumulative, cap 3/2/6): UDB 2.1/d +19.1; +UDC 3.0/d +15.8; +PP5F 5.0/d +13.8; +PP6F 5.2/d +11.3; +SL5 +FL5 5.3/d +12.4. No cap: 3.0 +18.7, 5.7 +15.9, 8.3 +12.2, 10.6 +11.8, 11.3 +12.1. 6-30 slips/day at >25-30% ROI is NOT supported: ROI falls from +19 to +12 as slips/day rises 3 -> 11 and DD@1u rises 23u -> 150u. Honest ceiling: ~3 slips/day at ~+19 (in-sample-picked, ~+11..+14 after the 8-pt haircut), ~5 slips/day at ~+12..+14. Most of the "extra" PP/SL/FL slips are the same players/games as the UD slips (cap 3/2/6 rejects 700-1,000 of 1,910 slips).
- Monte Carlo (7-day block bootstrap of regular-season days, 3,000 paths H100, 1,500 H250; max DD median/p95 in u; drought = days below high-water mark; hc8 = 8-pt ROI haircut = the honest case):
| Portfolio | stake/slip | hc | H100 DD med/p95 | drought med/p95 | P(final<0) H100 | median final H100 | H250 DD p95 | H250 P(<0) |
|---|---|---|---|---|---|---|---|---|
| UDB | .2u | 0 / 8 | 4.6/8.5 ; 5.6/10.7 | 32/78d ; 42/94d | 6% ; 19% | +10.8 ; +6.4 | 11.2 ; 15.0 | 1% ; 9% |
| UDB | .3u | 0 / 8 | 7.0/12.6 ; 8.4/16.3 | 32/77d ; 41/94d | 6% ; 19% | +16.6 ; +9.7 | 16.4 ; 22.5 | 1% ; 7% |
| UDB | .5u | 0 / 8 | 11.5/21.2 ; 14.1/26.7 | 32/80d ; 41/94d | 6% ; 19% | +26.7 ; +16.0 | 26.7 ; 38.8 | 0% ; 8% |
| UDB cap 3/2/6 | .3u | 0 / 8 | 4.8/9.0 ; 6.0/11.1 | 29/75d ; 41/92d | 5% ; 17% | +12.2 ; +6.7 | 10.9 ; 15.3 | 0% ; 6% |
| UDB+PP5F T.55 cap 3/2/6 | .3u | 0 / 8 | 9.5/18.1 ; 13.2/25.4 | 41/93d ; 54/99d | 13% ; 35% | +16.9 ; +6.4 | 24.4 ; 39.0 | 3% ; 26% |
| UDB+PP5F T.57 cap 3/2/6 | .3u | 0 / 8 | 5.4/9.0 ; 6.9/12.1 | 26/66d ; 39/90d | 2% ; 15% | +16.5 ; +9.0 | 10.7 ; 16.3 | 0% ; 4% |
| all six, cap 3/2/6 | .2u | 0 / 8 | 7.0/13.8 ; 10.0/19.5 | 42/90d ; 57/100d | 14% ; 37% | +12.6 ; +3.8 | 18.6 ; 31.3 | 4% ; 28% |
| all six, cap 3/2/6 | .5u | 0 / 8 | 17.5/34.9 ; 25.0/50.3 | 42/94d ; 56/100d | 14% ; 36% | +30.6 ; +10.0 | 46.8 ; 78.0 | 4% ; 29% |
| all six, no cap | .5u | 0 / 8 | 44.9/88.4 ; 60.2/118.2 | 44/96d ; 58/100d | 18% ; 39% | +65.4 ; +21.5 | 120.9 ; 189.0 | 5% ; 31% |
- Read: stake .3u is the right ceiling for UDB (p95 DD 16u honest; .5u p95 DD 27u needs a 40u+ bankroll); adding PP5F T.55 more than doubles DD (p95 11u -> 25u at .3u) and lifts the honest P(final<0) from 17% to 35% -> PP5F belongs in shadow; the T.57 variant looks like a free lunch (DD 12u, P(<0) 15%) but T.57 was chosen in-sample after 3 T values, so treat as shadow-B. Droughts of 3+ months below the high-water mark occur in every honest case (p95 90-100d at H100).

### Verdict table (stake 1u/slip history, regular-season days, WFA, real voids; honest = after the 8-pt haircut or nested where noted)
| App | Structure | slips/day | ROI | 25/26 | 26/27 | losing days | run | max DD (1u) | verdict |
|---|---|---|---|---|---|---|---|---|---|
| UD | 2Px2+4Fx1 T.55 sr reg+lo (UDB) | 3.0 | +18.7 (honest ~+11..+14) | +11.2 | +32.7 | 52% | 5 | 23.0u | ADOPT live .3u, skip playoff days |
| UD | 4Fx3 T.55 RK3 sr reg+lo (UDC) | 2.9 | +13.0 | +2.9 | +35.2 | 58% | 7 | 32.7u | secondary/shadow (cap 3/2/6 with UDB) |
| UD | v3.5 4Fx3 T.545 RK4 ev (live A) | 3.0 | +8.7 | +0.4 | +24.4 | 62% | 13 | 33.5u | weakest, replace |
| PP | 5Fx3 T.55 RK5 hre (builder PP5) | 2.7 | +4.0 (ENS +8.4 [-10,+28]) | +2.5 | +8.0 | 76% | 20 | 80.6u | SHADOW, passes smoothness (only 1 of 54 cells), nested negative |
| PP | 5Fx3 T.57 RK5 hre | 1.5 | +18.3 (in-sample T) | +24.0 | +0.9 | 64% | 15 | 23.5u | shadow-B |
| PP | 6Fx3 T.55 RK5 hre | 2.6 | +10.1 | +6.1 | +23.5 | 83% | 25 | 116.6u | shadow only (jackpot) |
| PP | 3Px3 T.57 RK5 hre | 2.7 | +10.7 | +13.8 | +2.8 | 61% | 10 | 51.0u | near-miss, shadow optional |
| PP | any 2-4 pick, 2P/3F | 3 | -6..+5 | mixed | | 50-78% | | 56-91u | REJECT |
| Sleeper | 5Fx3 T.55 RK5 sr (UD-derived, PP-Flex proxy) | 1.6 | +17.9 (33 d; k* .85) | n/a | +17.9 | 67% | 8 | 12.9u | SHADOW, payouts unconfirmed |
| Fliff | 5Fx3 T.55 RK5 sr (same) | 1.7 | +17.2 (32 d; k* .85) | n/a | +17.2 | 66% | 7 | 12.3u | SHADOW, payouts unconfirmed |
| Betr | any (PP legs, measured Betr table) | 1-3 | -9..+5 (5F/6F) | mixed | mixed | 57-93% | | 30-120u | NONE (all-LESS discount; needs hit >=.5425 regular / .566 all-LESS) |
| Portfolio | UDB + PP5F T.57, cap 3/2/6 | 3.2 | +17.3 | +11.5 | +29.8 | 50% | 4 | 15.5u | shadow-B; .3u MC p95 DD 12u honest |
| Portfolio | UDB + UDC + PP5F + PP6F + SL5 + FL5, cap 3/2/6 | 5.3 | +12.4 | +3.7 | +30.1 | 51% | 6 | 61.2u | do not stake (DD x3) |

### Caveats
Window 149 betting days (Jan-Dec 16 2026, regular season), ROI SE +/-10-15 per set; UD-B/UD-C/T/line-type were chosen on the same days in r4-r6 (nested removes only config-choice optimism); PP T.57 and the Sleeper/Fliff table cells are in-sample; Sleeper/Fliff evaluation window is 26/27 only (32-45 days) and payouts are unconfirmed; Betr proxy assumes Betr line = PP standard line; exposure cap ROI changes are partly selection (which slips survive) not new information; MC is block-bootstrap of one history (no regime change; 26/27 UD multiplier regime caveat from the ranking log applies); void model real but DNP-vs-unavailable-log ambiguity in the playoffs; DEND 2026-12-16 (grading lag).

### Next
1) Patch the builder: playoff exclusion in qualify() + skip UD on playoff/play-in days (calendar rule: regular season ends 2027-04-11, play-in 04-13..16, playoffs from 04-17). 2) Shadow PP5Fx3 T.57 as shadow-B; paired test after 60 live days. 3) Get the real Sleeper and Fliff Flex tables (a 5-pick slip screenshot with tiers) and re-run SX with 60+ own-board days (~2027-01-20). 4) Test Betr forced-1-MORE slips when a Betr board history exists. 5) Test an absolute hre threshold in the playoffs and the 2025 playoffs as a second out-of-sample check once the 2024-25 regular season stats are loaded into the WFA window.
