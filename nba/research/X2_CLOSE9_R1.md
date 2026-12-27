# X2 CLOSE9 R1: leftovers of the final slate (research only, paper; 2026-12-27)

Script: nba/research_x2_close9.py (imports research_x2_slate7 / slate8 / struct8). Main stages ran locally on the slate8 extracts (scratch /home/claude/r9/close9: base, control, main .log/.tsv, capdiff, depth); STRUCT8 on the runner. ROI is flat stake, today's payout table unless "paid". Intervals: day-clustered 95%. Money = owner base stakes. 2026-27 has been read many times; nothing here is a fresh holdout.

## 1. Answer on the six-option table
No number in the six-option slate table changes. SLATE8 reproduces exactly (G=100; all option figures), with 1,383 period-combo grades now stored against 1,323 at SLATE8. No tested rule is adopted into the six options. Optional levers are listed in section 3.

## 2. Ledger rows
|angle|data used|variants tried|best result, 95% interval per season|shuffle null|verdict|
|---|---|---|---|---|---|
|Period-combo legs graded: value sets re-run|UV legs 2024-27, graded vs ungraded|7 cells x 2|2-pick top10 26-27 26.8 [6,50] (ungraded 27.5); 24-25 8.8 [-1,19]; 25-26 10.3 [-0,21]; pooled 11.9 [5,19] (12.1). Flex-4 rank 26-27 64.5 [-5,148] (49.3 [-12,122]); random 77.5 [28,134] (75.3)|not re-run for this comparison|NO GAIN: only Flex-4 rank moves. F2VAL8/UDF2R7 cells recomputed with the slate8 builder, their own scripts not re-run. SIG8 NOT RE-RUN|
|Random-portfolio control|same pools and slip counts|1,000 draws same side; 250 Fliff both sides; 6 options, per set|every option above all draws (section 4)|p .000|SELECTION CONFIRMED (F3 and S1 weak)|
|Shuffle null, options|status permuted within app x day x side x multiplier band|1,000 perms, 6 options, 5 periods|26-27 and pooled p .001 all; H1 V25 p .060, V30 p .090|this row|PASSES except V25/V30 first half|
|Shuffle null, SLATE8 structure grid|74 cells with 20+ days|1,000 perms|26-27 best studentized ANH10 5-flex 71.5 (p family .009); 2-3 picks FL_pub5 2-pick 59.7 (.002); pooled UV10 4-flex 24.0 (.000), UV10 2-pick 12.0 (.000)|family-wise|Tests skill over the pool, not profit above 0|
|STRUCT8 on the runner + ladder null|x2_legs, x2_settle_legs; combo legs graded|1,062 cells, 43 mixes, 38 bands, 124 ladders; 500 perms on 42 ladders|reproduced (section 10); best sel ladder by t: p1 L20 (26-27), p1 L25 (pooled)|sel family p .002 (26-27), .000 (pooled)|REPRODUCED; ladder ranking passes; no change|
|Game cap / player cap|same|15 variants x 6 options|section 5|not run (paired bootstrap instead)|NO ROI GAIN; volume lever|
|Staking|flat, weights, inverse variance, Kelly shares, fractional Kelly, $ caps, stops, slip caps|about 40 x 6 options, walk-forward except honest weights|section 6|none|NO GAIN for CORE to V13; candidate for V25/V30|
|Void / tie / injury status as selection|injury report <=14:00 PT, x2_settle_legs|8 filters x 8 sets and 6 options|UV2 "drop any listed": 24-25 12.8, 25-26 13.3, 26-27 19.8, pooled 14.0 (base 8.8 / 10.3 / 26.8 / 11.9)|none|NO GAIN|
|Tie / whole-line preference|same|2 filters|only Betr pools have whole lines (tie 10%); drop whole hurts Betr 26-27 3.0 to -19.0|none|NOT TESTABLE elsewhere: no whole lines in the other ranked pools|
|Dependence between sets and apps|100 pairings, 2026-27|7 sets, 127 subsets|section 7|none|PREF already has the lowest drawdown per expected dollar|

## 3. Positive levers (none adopted; chosen among many variants)
|lever|26-27 ROI [95%]|H1 / H2|pooled|slips/day|$ 26-27|max DD|losing runs|drought ex/in|worst day|bank|
|---|---|---|---|---|---|---|---|---|---|---|
|CORE base|29.7 [10,51]|23.4 / 33.7|18.1|5.1|494|114|4/3|2/14|-46|1027|
|CORE per-set game cap 50%|35.5 [17,57]|28.2 / 40.5|20.1|7.1|823|118|3/3|1/14|-54|948|
|CORE+ base|28.5 [13,46]|30.2 / 27.2|21.2|7.3|681|112|4/3|2/14|-55|910|
|CORE+ cap 50%|32.7 [18,49]|31.4 / 33.7|22.0|9.3|1006|101|3/3|1/14|-55|744|
|PREF base|30.2 [15,46]|28.8 / 31.4|23.2|10.2|987|100|3/3|1/14|-59|790|
|PREF cap 50%|33.4 [19,48]|30.1 / 36.0|23.5|12.2|1315|97|3/2|1/14|-63|707|
|V25 base|19.0 [7,31]|0.1 / 31.0|17.6|21.0|1595|317|4/3|1/14|-125|2700|
|V25 cap max 1 per game|21.5 [8,35]|8.7 / 30.0|19.2|14.7|1106|188|4/3|1/14|-112|1651|
|V25 Kelly shares (shrink 200), same $/day|22.8 [11,36]|14.9 / 27.8|20.4|21.0|1908|228|4/3|1/14|-136|1891|
|V30 base|13.7 [4,24]|-1.8 / 23.8|13.8|25.5|1334|353|4/3|1/14|-131|3045|
|V30 cap max 1|20.0 [7,34]|5.6 / 29.5|18.3|15.2|1057|196|4/3|1/14|-109|1689|
|V30 Kelly shares shrink 200|22.6 [10,36]|14.4 / 27.9|20.5|25.5|2199|287|4/3|1/14|-158|2473|

(Staking runs use 30 pairing seeds; flat there is V25 18.9 $1581 DD 318, V30 13.5 $1318 DD 348.)
Cap differences, paired by day (26-27 ROI points; $): CORE +6.5 [-1.0,+14.4], +343 [157,551]; CORE+ +4.7 [-1.9,+11.2], +337; PREF +3.5 [-2.1,+9.3], +343 [144,554]; V25 max1 +2.4 [-5.6,+10.3], -479; V30 max1 +6.5 [-0.8,+13.8], -250. The cap levers are 2026-27 only for the Fliff / PrizePicks sets (no development seasons). Against the existing sets: a looser cap adds more of the same UV / Fliff / anchor legs; Kelly shares move money from the weak deep Fliff set to UV, favourites and anchor.

## 4. Random-portfolio control (ROI %; 1,000 draws, same side)
|option|observed 26-27|random mean (5-95%)|selection|observed pooled|random pooled|max DD observed / random|
|---|---|---|---|---|---|---|
|CORE|29.7|-9.0 (-25,9)|38.7|18.1|-7.0|114/278|
|CORE+|28.5|-7.1|35.5|21.2|-7.2|112/310|
|PREF|30.2|-11.4 (-22,0)|41.6|23.2|-9.5|100/493|
|V13|29.0|-10.4|39.5|22.2|-8.8|141/648|
|V25|19.0|-10.7|29.7|17.6|-9.6|317/1187|
|V30|13.7|-11.5|25.2|13.8|-10.3|353/1427|

Drawing Fliff from both sides: random -10 to -14, p .000. PREF by set (observed / random / p): UV2 25.1/-7.0/.001; F2 31.0/-9.5/.000; F3 17.1/-0.3/.058; UVF4r 60.7/-15.4/.000; P5a 36.2/-24.0/.003; P5b 33.7/-24.4/.002. V30: F20 22.2/-9.1/.000; S1 -6.3/-16.6/.070.

## 5. Caps (15 variants; every option row in main.log, lines "CAP ")
- Per-set 34% in SLATE8 equals max 1 per game for CORE, CORE+, PREF. Looser (max 2, max 3, 50%, none) raises $ and keeps or raises ROI there; in V25/V30 (and V13 at max 1 or 20-25%) tighter raises ROI and lowers DD and $.
- Cross-set per app, cross-app 34%: no consistent gain; cross-app cuts slips and hurts H1.
- Player once across apps: worse. PREF -8.1 [-13.8,-2.4] points, $ -265; pooled 16.1 vs 23.2. CORE 28.4 vs 29.7, CORE+ 25.8 vs 28.5.
- Skip 1-game slates: no effect (no slips there). Skip 1-2 game slates: ROI about the same, DD lower for V25 (317 to 247) and V30 (353 to 283), worst day -125 to -113.

## 6. Staking (26-27; flat ROI unchanged by design for flat; judged on $, DD, runs)
- Honest-expectation weights (judgement, not walk-forward): ROI / $ / DD: CORE 27.8/462/125 (flat 27.5/457/117); CORE+ 28.5/683/125 (27.0/646/117); PREF 29.6/965/111 (28.7/938/100); V13 30.4/1279/172 (29.6/1244/135); V25 22.4/1872/355; V30 21.6/2106/393.
- Walk-forward Kelly shares and inverse variance: worse for CORE+, PREF, V13 (PREF 24.1-26.4, DD 133-150 vs 100); Kelly shares better for V25, V30 with shrink 50/200; inverse variance worse for V25/V30.
- Fractional Kelly in dollars scales profit and DD together; DD per $ not better except quarter honest Kelly on CORE (.19 vs .26).
- Daily $ cap and drawdown / losing-run stops: less profit, less DD in proportion. "Skip the day after a loss above 0.75x mean day" helps CORE only (35.5, DD 82), nothing on PREF to V30: treated as chance.
- Tight slip caps in honest order raise ROI and cut $ in CORE to V13; DD per $ is worse.

## 7. Dependence (2026-27)
- Daily profit correlation is near zero between apps (r -0.04 to +0.05). Only UV2/UVF4r (+0.50) and P5a/P5b (+0.47) move together.
- PREF days with 0 / 1 / 2 / 3 apps losing: 25 / 21 / 21 / 7 of 74. V30 with 0 to 4 apps: 19 / 15 / 21 / 15 / 4.
- Worst joint days: PREF 11-27 -45 (F3 -30), 11-05 -37, 12-12 -29, 12-08 -28. V30 11-05 -93, 12-08 -88, 11-13 -73, 11-16 -71: each led by F20.
- Max DD per $ of honest expected daily profit: PREF 27.0, V13 28.3, CORE+ 36.4, V25 41.4, V30 46.2, CORE 50.8. Of 127 set subsets the lowest is PREF's own six sets (28.2). Subsets picked on first-half drawdown failed in the second half.

## 8. Void / tie / injury
- Void rate of elected legs about 2-4%; Questionable 28-43%; not listed about 1-2%. Ties are almost only Betr whole lines (10%).
- Dropping Q/D lowers 26-27 ROI in every option (PREF 30.3 to 27.4, CORE 29.6 to 23.4). Preferring listed players raises voids and does not hold on development seasons for UV2.
- P5a/P5b drop Q+D: 34.2 / 48.6 vs 26.5 / 42.4 (26-27 only, wide intervals): watch, not adopt.

## 9. Not done
SIG8 signal forms not re-run on graded legs; F2VAL8 / UDF2R7 scripts themselves not re-run; no shuffle null for cap, stake, void variants; main-stage aggregates are in scratch files, not in a DB table (run the script on the runner to create x2_close9_out).

## 10. STRUCT8 on the runner (table nba_research.x2_close9_struct8, 2 MB)
- The 900 s timeout is gone with the control extract split by app and month.
- Sel p2 ladder, observed spd / ROI 26-27 [95%] / max DD (doc figures in brackets): L5 5.1 / 48.2 [18,81] / 196; L10 13.1 / 25.8 [7,45] / 260 (26, 260); L15 15.7 / 19.9 [2,38] / 303 (20, 303); L20 20.3 / 19.4 [3,35] / 299; L25 25.6 / 11.5 [0,23] / 525 (12, 525); L30 28.2 / 10.2 [-1,21] / 674. First / second half: L10 9.6 / 40.8; L15 3.0 / 36.2; L30 -5.3 / 25.4.
- UV10 cells, random pairing, 26-27: 2-Std 25.7 [5,49] (doc 27), 3-Flex 22.2 [1,44] (22), 4-Flex 71.2 [22,128] (70). All ladder data are 2026-27 only.
- Structure shuffle null: best cell F15 6-Max 273% family p .057 (doc .07); best 2-3 pick F5 3-Max 104% p .003 (.01).
- Ladder shuffle null, sel p2: L10 obs 25.4 vs shuffled 5.7, p .012; L25 11.0 vs 2.8, p .026; L30 9.6 vs 2.6, p .056. p1/p3 sel rungs p .01-.10 where listed. It tests the ranking inside each pool, not profit above zero.
