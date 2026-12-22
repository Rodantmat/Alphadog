## 2026-12-22 - entry 9: composition round 9 (nested PP selection, hold-out, payout tables, new props, portfolios)
Engine: nba/research_composition9.py (r8 infrastructure + legs_graded_live union for PP to 12-21; modes nest | newp | port | r9all). Output lines are stored in nba_research.x_comp9_lines (run = f_nest / f_newp / f_port; smoke QUICK run = tag smoke). Runs via nba-research-run.yml (TAG=f).
PRE-REGISTRATION (written before the full runs): PP regular lines only (placeable; goblin/demon excluded), void 3.5%/leg exact expectation (live voided rows dropped, no_game_row), playoffs 04-13..09-30 skipped, 1u/slip, qualification = monthly walk-forward pool() of r4-r8 (n>=60, v>=T, 2026-27 veto). Grid per structure T .52..58 (7) x RK 3..6 (4) x ns 2..5 (4) = 112 cells; 4 structures (5F, 5P, 3P, 4F) = 448 cells; 5 selection events (test months Mar, Apr 1-12, Oct, Nov, Dec 1-21; a month is tested only after >=40 prior bet days). Nested rule: choose on days strictly before the month (from 2026-01-01; >=100 prior slips): best = argmax prior ROI, plateau = argmax pooled ROI of the 3x3 T/RK neighbourhood (same ns); abstain when the chosen cell's prior ROI <= 0. Placebo = 3000 random eligible cell per month. 90% CIs = day bootstrap. Window 2026-01-01..12-21 (153 bet days, 101 of them in the nested test months). History extension: 27,431 live PP rows 12-17..12-21 unioned (regular only).

### 1. Nested selection resolves the conflict (table official PP help-centre, see section 2)
Honest nested ROI (test months only; H1 = Mar-Apr 25/26, H2 = Oct-Dec 26/27; HO = 12-10..12-21 inside Dec; DD in units at 1u/slip). In-sample references on the SAME test days:
| set | slips/day | nested best (ns=3) | nested ns free / plateau ns=3 | nested range ns 2..5 (best rule) | all-cell mean (no selection) | best hindsight cell | frozen r8 cell on test days | frozen r8 cell full window (H1/H2/HO) |
|---|---|---|---|---|---|---|---|---|
| PP5F | 2.6-3.7 | -4.5 [-24,+15] (H1 -7.1 / H2 -2.4) | -5.1 / -7.4 | -17.9 .. +7.5 | +4.9 (73% of cells >0) | +20.8 (T.53 RK6 x2) | +18.9 [-4,+44] (T.55 RK5 x3) | +26.5 [+4,+51] (+22.0/+34.7/+49.5 HO n28) |
| PP5P | 2.4-3.8 | +23.1 [-23,+71] (H1 -16.0 / H2 +53.7) | -9.0 / -20.6 | -19.6 .. +23.1 | +0.5 (54%) | +43.4 | +27.5 [-19,+73] | +48.2 [+4,+97] (+45.2/+53.7/+42.8 HO n28) |
| PP3P | 2.0-3.9 | +8.3 [-13,+29] (H1 +0.3 / H2 +14.1) | +6.0 / +6.3 | +1.3 .. +21.2 | +15.3 (89% >0) | +42.8 | +7.1 [-15,+29] (T.56 RK5 x3) | +15.6 [-4,+37] (+17.7/+12.1/-5.9 HO n32) |
| PP4F | 1.9-3.8 | +4.9 [-16,+26] (68 days only: abstains) | -1.5 / -4.5 | -2.6 .. +4.9 | +2.9 (68%) | +16.4 | +8.5 [-17,+34] (T.57 RK3 x3) | +4.9 [-14,+26] (+1.0/+15.4/+53.2 HO n20) |
Any-structure nested (choose structure too): ns free best -9.0 [-45,+34] (picks PP5P almost every month), ns=3 best +23.1, plateau -5.2 / -20.6.
Placebos (random cell per month, 3000 draws): PP5F ns3 placebo mean +6.1 sd 11.1, nested -4.5, P(placebo >= nested) = .83 (ns free .76); PP5P ns3 mean +2.0 sd 23.0, nested +23.1, P = .19 (ns free .60); PP3P ns3 mean +18.2, nested +8.3, P = .84; PP4F ns3 mean +5.3, nested +4.9, P = .53. Selection adds nothing: nested ROI is below or equal to the average cell for PP5F, PP3P and PP4F, and the only favourable rank (PP5P ns3, P .19) vanishes when ns is also selected (-9.0). Selection premium (best hindsight cell minus all-cell mean on the same days) is +16 (5F), +43 (5P), +27 (3P), +14 (4F): that is the size of the in-sample optimism in the 1120-cell r8 grid.
Multiplicity: 112 cells per structure, 448 over 4 structures, r8 grid 1120 cells, 5 selection events here. Months chosen (ns=3, best rule): PP5F T.55 RK5 in Mar/Oct/Dec, T.57 RK5 in Apr, T.56 RK5 in Nov; PP5P T.55 RK5 in 4 of 5 months (T.56 RK5 in Apr); PP3P T.56 RK4 in Mar/Apr/Oct/Nov and T.55 RK6 in Dec; PP4F T.55 RK6 / T.58 RK4 (abstains in Mar-Apr for some ns): honest selection lands on or next to the round-8 cells, which therefore do not suffer from a wrong cell choice but from the in-sample premium of the cell level itself.
Frozen round-8 cells, hold-out 12-10..12-21 (history to 12-21, qualification = monthly snapshot so December uses data <= 11-30):
| cell | HO ROI [90% CI] | slips / days | winning days | pre-HO (Jan..12-09) | old-prop-only book HO |
|---|---|---|---|---|---|
| PP5F T.55 RK5 x3 | +49.5 [-17,+123] | 28 / 10 | 5 | +24.9 (400 slips) | -40.7 (n24) |
| PP5F T.55 RK5 x4 | +46.2 [-16,+110] | 37 / 10 | 6 | +23.2 | |
| PP5P T.55 RK5 x3 | +42.8 [-88,+177] | 28 / 10 | 2 | +48.6 | -92.8 (n24) |
| PP5P T.55 RK5 x4 | +58.5 [-43,+179] | 37 / 10 | 3 | +42.1 | |
| PP3P T.56 RK5 x3 | -5.9 [-57,+42] | 32 / 11 | 5 | +17.2 | -19.3 (T.55; n30) |
| PP3P T.56 RK5 x2 | +7.7 [-45,+84] | 22 / 11 | 4 | +5.8 | |
| PP4F T.57 RK3 x3 | +53.2 [-23,+134] | 20 / 10 | 6 | +0.7 | -33.9 (T.55; n30) |
The hold-out is 10-11 days and every CI spans 0; but its sign comes from NEW props: the same cell restricted to old props loses (-41 PP5F, -93 PP5P), so the December gain is new-prop legs qualified from the December snapshot (section 3). RESOLUTION OF THE CONFLICT: r8's PP5F plateau +21% (old props) is in-sample: honest nested = -5 [-24,+15] (range -18..+8 over ns), no-selection family mean +5, which agrees with ranking r7 (+6-8%) and structure r9/r10 (PP5F +1..+4). The r8 plateau is not reproduced by nested selection. PP is therefore a break-even-to-slightly-positive book (+0..+8) with ~70% losing days, not a +20% book.

### 2. PrizePicks payout tables (verified 2026-12-22)
Sources: official PP help centre prizepicks.com/help-center/payouts and help-center-articles-predict/payouts (3 official pages incl. potential-outcomes dated Oct 19 2026; payouts page "Last updated December 10, 2026"), PP resources page prizepicks-payouts (same date), intercom.help/prizepicks 9047668 (payouts explained), CBS Sports PrizePicks review (page dated 2026-12-22), Bleacher Nation (2026-03-09), Stokastic, OddsShopper (no tables).
| item | engine | official PP help centre (Dec 10 2026) | intercom / CBS (12-22) / Bleacher Nation (Mar 2026) |
|---|---|---|---|
| Power 2 / 4 / 5 / 6 | 3 / 10 / 20 / 37.5 | same | same |
| Power 3 | 6x | 6x | 5x |
| Flex 3 (3/3, 2/3) | 3 / 1 | 3 / 1 | 2.25 / 1.25 |
| Flex 4 (4/4, 3/4) | 6 / 1.5 | 6 / 1.5 | 5 / 1.5 |
| Flex 5 (5, 4, 3) | 10 / 2 / 0.4 | same | same |
| Flex 6 (6, 5, 4) | 25 / 2 / 0.4 | same | same |
| Flex 2 (2/2, 1/2) | not modelled | 2 / 0.5 | CBS: not available |
MISMATCH: the engine equals the official help centre, but two other sources (CBS dated today, intercom, Bleacher Nation) show an older/lower table for 3-pick Power (5x), Flex 3 (2.25/1.25) and Flex 4 (5/1.5). Power 5 (20x), Flex 5 (10/2/0.4), Power 2/4/6, Flex 6 are CONFIRMED by every source, so PP5F and PP5P numbers do not change. Void/tier rules (official): only active players count; a DNP/reboot reverts the slip one level (Power 6->5->4->3->2, Flex 6->5->4->3->2-pick Power; 2-pick Power/Flex refunded; remaining players all on one team = refund); a tie keeps the pick but drops the payout one level (2-pick: one hit + one tie pays 1.5x). The engine's void downgrade matches this (k<=1 refund, Flex k>=3 else Power table). Goblin/demon: official pages give NO multipliers ("altered standard payout rates", demons up to 2000x, goblins lower; group-scoring points 1.05/0.95 only): goblin/demon stay excluded. Recomputation with the older table (price PA): PP3P T.56 RK5 x3 +15.6 -> -2.0 (H1 -0.3, H2 -5.0, HO -20.0); PP3P T.57 RK3 x3 +5.7 -> -10.3; PP4F T.57 RK3 x3 +4.9 -> -3.8; nested PP3P best -> -2.8, plateau -15.0; nested PP4F best -> -8.8. So PP3P and PP4F positivity depends entirely on which 3-pick/4-pick table the app really pays: gating item, confirm in-app (the official help page and the CBS page disagree on the same day).

### 3. New-prop bucket family (oreb, stocks-like, fantasy_score, fta, ftm, fg3a, dunks, personal_fouls, two_pointers_*, dreb, fga, fgm)
Listing: all new props first appear 2026-10-20 (double_double/triple_double/quarters_3p_points 2-3 days only). Days listed in 26/27: dreb 49, dunks 49, fga 49, fgm 48, fta 47, ftm 47, two_pointers_attempted 47, oreb 54, two_pointers_made 44, fantasy_score 42, fg3a 42, personal_fouls 41 (of 54 bet days); 0 days in 25/26, so the qualification rule (positive in 25/26 AND 26/27) cannot be met by any of them: evidence tier D, single regime, 6 weeks.
Raw leg win vs line (all new props: win .493-.502, hre .492-.500): no raw edge, like the old props (win .500). Qualification by the monthly rule: T.55 RK5 buckets qualified for new props: Oct 0, Nov 2 (fantasy_score under, fg3a over), Dec 10 (dunks over, fg3a under, fta under, ftm over/under, oreb over/under, personal_fouls under, two_pointers_attempted/made under); T.54 RK4: 0, 0, 10. So new props enter the pool only from the Dec 1 snapshot, qualified on <= 6 weeks (n>=60 legs per bucket), 20 buckets tested at once.
Qualified leg win rate (all legs rank <= RK on qualified days, day bootstrap): T.55 RK5 old 3323 legs / 147 days win .545 [.530,.559] (H1 .550, H2 .532) vs 5F break-even .543; new 633 legs / 47 days .545 [.518,.571] (H2 only); T.54 RK4 old 4101 legs .540 [.527,.553], new 328 legs / 19 days .604 [.570,.633] (oreb 98, ftm 72, fta 36, dunks 31, two_pointers 56; one month, 10 fresh buckets). 
Standalone slip ROI (ns=3, 1u, void-aware):
| set | all props | old props only | new props only | all minus old paired [90% CI] |
|---|---|---|---|---|
| PP5F T.55 RK5 | +26.5 [+4,+51] (H1 22.0 / H2 34.7, HO +49.5) | +19.1 [-3,+43] (22.0 / 12.6, HO -40.7) | +10.6 [-37,+63] (67 slips / 38 days) | +7.2 [-3.5,+18.4] |
| PP5P T.55 RK5 | +48.2 [+5,+98] (HO +42.8) | +35.3 [-8,+85] (HO -92.8) | +16.0 [-67,+121] | +12.3 [-9.8,+35] |
| PP3P T.55 RK5 | +22.5 [+2,+45] | +11.1 [-10,+34] (HO -19.3) | +8.5 [-28,+52] (131 slips) | +11.7 [+1.7,+22.4] |
| PP4F T.55 RK5 | +9.4 [-6,+25] | +1.0 [-14,+17] | +18.2 [-13,+48] | +8.3 [+0.6,+16.7] |
| PP5F T.54 RK4 | +14.4 | +2.3 (H2 +2.9) | too few days | +12.0 [+4.1,+21.1] |
| PP3P T.55 RK4 new only | | | +111.8 [+17,+201] on 44 slips / 18 days | not a sample |
Reading: new-prop slips add +7..+12 points of ROI over old-only (paired CIs touch or cross 0), but only 18-46 days and one regime; the new-only books have 33-131 slips with CIs of +-50..60 points. DECISION: do NOT include new props in the core slip book; run them as a separate SHADOW book (stake 0.05u, hard cap 1 new-prop leg per slip is NOT tested here) until >= 60 listed days and a positive hold-out in a second snapshot (earliest ~2027-01-25); old-props-only is the qualified book. Note this removes most of the PP5F/PP5P hold-out gain (HO old-only -41/-93).

### 4. Portfolios, two-book idea, stake policy
Each component = nested plateau selection (abstain if prior ROI <= 0, ns=3) built independently in the book (all props or OLD props); in-sample = frozen r8 cells on the same test days; DD/drought/streak = 5-day block bootstrap on bet days, 100-day horizon, 3000 draws; "drought" saturates at 100 days (p95 never makes a new high within the horizon); stake in u per slip.
| portfolio | slips/day | NESTED ROI [90% CI] | in-sample ROI (frozen cells) | 25/26 (H1) | 26/27 (H2) | HO 12-10..21 (nested) | losing days | longest run | 1u max DD |
|---|---|---|---|---|---|---|---|---|---|
| A all 5F | 2.4 | -7.4 [-28,+14] | +18.9 | +17.5 | -31.2 | -22.5 (n21) | 78% | 15 | 49.3 |
| B old 5F | 2.0 | +9.5 [-20,+40] (129 slips) | +6.1 | +17.5 | -25.3 | -36.6 (n6) | 72% | 14 | 21.1 |
| C all 5F+5P | 5.0 | -14.2 [-42,+15] | +23.2 | +23.2 | -48.0 | -56.4 (n42) | 89% | 28 | 147.4 |
| D all 5F+3P+4F | 6.4 | -0.5 [-17,+18] | +11.9 | +5.7 | -7.4 | -14.1 (n54) | 59% | 7 | 69.7 |
| E two-book 5F all+old | 3.9 | -1.1 [-23,+23] | +12.9 | +17.5 | -30.1 | -25.6 (n27) | 77% | 14 | 70.4 |
| F old 5F+5P+3P | 5.8 | -0.7 [-26,+27] | -0.7 | +14.7 | -24.3 | -85.3 (n41) | 66% | 10 | 96.0 |
| G all 5F+5P+3P | 7.4 | -6.0 [-28,+16] | +17.6 | +14.7 | -23.1 | -35.4 (n75) | 70% | 7 | 136.3 |
| H two-book 5F+5P+3P all+old | 12.9 | -3.7 [-26,+20] | +8.8 | +14.7 | -23.5 | -53.0 (n116) | 68% | 7 | 232.3 |
| I all 3P+4F | 4.2 | +3.1 [-15,+24] | +7.6 | +0.4 | +6.5 | -8.8 (n33) | 60% | 7 | 43.1 |
| J old 5F+3P | 4.3 | -4.5 [-23,+16] | -3.0 | +8.2 | -20.4 | -83.8 (n35) | 61% | 10 | 59.4 |
Owner election table, stake 0.1 / 0.2 / 0.3u (nested series; p95 DD over 100 days in u | p95 losing-day streak | P(100d<0) | median 100d profit):
| portfolio | 0.1u DD | 0.2u DD | 0.3u DD | streak p95 | P(100d<0) | median 100d @0.1u | in-sample DD @0.1/0.2/0.3 | recommended stake | verdict |
|---|---|---|---|---|---|---|---|---|---|
| A all 5F | 7.8 | 15.9 | 24.2 | 25d | 69% | -1.9u | 5.0/9.8/14.9 | 0.1u shadow | SHADOW (nested -7) |
| B old 5F | 5.0 | 10.3 | 15.2 | 20d | 28% | +2.2u | 5.8/11.6/17.6 | 0.1u shadow | SHADOW (129 slips; strongest nested but CI -20..+40) |
| C all 5F+5P | 24.2 | 47.9 | 72.6 | 45d | 72% | -7.0u | 15.2/29.6/44.1 | 0 | REJECT |
| D all 5F+3P+4F | 14.5 | 28.4 | 43.2 | 11d | 53% | -0.7u | 12.1/24.6/36.0 | 0.1u | SHADOW (break-even; table-dependent) |
| E two-book 5F | 11.7 | 23.6 | 35.0 | 23d | 54% | -0.7u | 9.9/20.0/29.8 | 0 | REJECT (overlap, no gain: -1.1 vs A -7.4 / B +9.5) |
| F old 5F+5P+3P | 19.5 | 38.8 | 59.8 | 14d | 49% | +0.2u | 25.9/50.7/76.9 | 0 | REJECT |
| G all 5F+5P+3P | 24.3 | 48.5 | 71.4 | 14d | 64% | -4.4u | 19.2/36.6/55.2 | 0 | REJECT |
| H two-book 5F+5P+3P | 42.4 | 82.6 | 128.9 | 13d | 58% | -4.7u | 38.8/77.2/121.5 | 0 | REJECT |
| I all 3P+4F | 9.4 | 19.3 | 27.8 | 11d | 42% | +1.0u | 8.7/18.2/27.3 | 0.1u (0.2u fits DD 20u) | SHADOW; flips with the payout table (older table nested -2.8 / -8.8) |
| J old 5F+3P | 12.3 | 24.3 | 36.0 | 13d | 64% | -2.0u | 14.1/28.0/42.6 | 0 | REJECT |
Two-book idea (all props vs old-only): in the nested test the old-only 5F book beats the all-props 5F book (+9.5 vs -7.4) under the plateau rule (nested months are different cells, so this is selection noise rather than a new-prop effect); with the frozen cells the all-props book is better (+18.9 vs +6.1) because of the Dec hold-out. The two sign conventions disagree, i.e. there is no stable edge from new props either way; running both books doubles exposure on the same old-prop legs (E DD 11.7 vs 7.8/5.0 at 0.1u) without raising the nested ROI. Stake policy: PP total stake <= 0.1u/slip while the payout table (3P/4F) is unconfirmed and nested ROI is within +-8; DD budget check: 0.1u keeps p95 100-day DD below 15u for A, B, D, I; any two-component PP5 set breaches 20u at 0.2u.

### 5. Verdicts
| set | nested ROI | in-sample ROI | 25/26 | 26/27 | holdout | losing days | run | DD 1u | stake | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| PP5F T.55 RK5 x3 (all props) | -4.5 [-24,+15] | +26.5 (test days +18.9) | +22.0 | +34.7 | +49.5 (n28; old-only -40.7) | 73% | 11 | 21.9 | 0.1u | SHADOW (conflict resolved: r8 plateau not reproduced nested) |
| PP5F old-props book | +9.5 nested (129 slips) / ns3 best -4.5 | +19.1 | +22.0 | +12.6 | -40.7 | 73% | 11 | 21.9 | 0.1u | SHADOW (the qualified book) |
| PP5P T.55 RK5 x3 | +23.1 ns3 / -9.0 ns free | +48.2 | +45.2 | +53.7 | +42.8 (2 of 10 days win) | 82% | 11 | 40.6 | 0.05u | SHADOW/lottery |
| PP3P T.56 RK5 x3 | +8.3 | +15.6 | +17.7 | +12.1 | -5.9 (n32) | 59% | 7 | 24.7 | 0.1u | SHADOW, gated by the 3-pick Power table (older table -2.0) |
| PP4F T.57 RK3 x3 | +4.9 (best) / -1.5 free | +4.9 | +1.0 | +15.4 | +53.2 (n20, selection-visible) | 63% | 7 | 26.0 | 0.05u | REJECT-shadow (older table -3.8) |
| new-props family | n/a (0 days in 25/26) | +10.6 (5F) / +8.5 (3P) | n/a | +8..+18 | +76 (5F n17) | 74% | 7 | 21.1 | 0.05u | SHADOW only, exclude from core book |
| two-book (all+old) | -1.1 / -3.7 | +12.9 / +8.8 | | | -25.6 / -53.0 | 77% / 68% | 14 / 7 | 70 / 232 | 0 | REJECT |

### 6. Limits and next steps
(1) The nested design has only 101 test bet-days and 5 selection events (Mar, Apr, Oct, Nov, Dec): nested CIs are +-20-25 points; the correct reading is "nested is indistinguishable from the no-selection family mean (+0..+8)", not "PP is negative". (2) Selection prior uses only 2026 days (walk-forward qualified pools from 2025-07 data); 2025-26 Oct-Dec had no nested tests. (3) The hold-out is 10-11 days. (4) goblin/demon excluded (no official multipliers). (5) Sleeper/Fliff/UD untouched this round.
Next 5: (a) confirm the in-app 3-pick Power / Flex 3 / Flex 4 multipliers (build 3 slips in the app; official page vs CBS disagree) and rerun PP3P/PP4F; (b) re-run nested at end of January with >= 60 days of new props and a second hold-out; (c) nested test for old-props-only PP5F with an alternate plateau (T .54-.56 x RK 4-5 fixed, no re-selection) as a pre-registered cell, scored forward only; (d) paired nested vs structure-r10 PP5F T.57; (e) leg-level calibration: qualified-leg win .545 equals the 5F break-even .543, so the +26% fixed-cell ROI cannot come from average leg win rate alone (hypothesis: 5/5 clustering; not tested here, check with an outcome-shuffle placebo per cell).
