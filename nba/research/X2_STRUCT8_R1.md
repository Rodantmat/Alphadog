# X2 STRUCT8 R1 - every structure, leg reuse, rank depth, and the road to 25-30 slips a day

Back data only, paper, NBA. Code: nba/research_x2_struct8.py (base: research_x2_slate7.py). Stakes PrizePicks $5, Underdog $2, Fliff $10, Sleeper $5, Betr $2.

## Answer first
1. **25-30 slips a day does not buy fewer losing days with the current pools.** Player in up to 2 slips, chosen out of selection: 13.1/day gives ROI 26, losing days 43%, DD $260, worst day -$107, bankroll $2,310. 25.6/day gives ROI 12, losing days 44%, DD $525, worst day -$139, bankroll $4,637, and less profit ($1,044 vs $1,206).
2. The owner bar (over 30% to Nov 8 AND over 45% from Nov 9) is met by single structures, not by any out-of-selection ladder rung of 10+ slips.
3. Reuse (same top legs in 2 slips) is cheaper than going deeper: about -0.5 ROI points on average, x1.4 slips, but x1.9 worst day.
4. In the combined ladders Fliff carries the ROI. Sleeper and Betr are negative inside every sel rung.
5. Attack-report judgement of honest ROI for these rungs is 3-9%, far under the replay.

## What was run and how much to trust it
- 1,062 cells (pool x structure x reuse x grouping x payout era), 43 mixes, 38 depth bands, 124 ladder portfolios. 200 seeds (reuse 100), ladder 50.
- Settlement: vectorised vs official settle_slip 15,900 cases, 0 mismatches. 3 slips checked by hand against x2_legs / x2_settle_legs: UV10 3F 12-01 (2 of 3, 1.09 x 0.89 x 1.07 = 1.03), F10 2M 12-15 (lost 0), PA10 4F 12-12 (3 of 4, 1.5). All match.
- Shuffle null, 303 cells (300 draws): best F15 6M +273% family p=0.07; best 2-3 pick F5 3M +104% p=0.01. The null does not cover the ladders.
- 2026-27 (about 60 days) has been read many times. UV, F, FF, S, PA exist ONLY in 2026-27. Only U1, PH, B have earlier seasons.
- **Not run on the GitHub runner:** the run failed on a 900 s statement timeout in the random-control extract (CTL_Q). No push was left to fix it, so the same SQL extracts were pulled by hand (CTL split per app) and the script run locally with DATA_DIR. Table nba_research.x2_struct8_out was NOT created. To rerun on the runner, split CTL_Q per app.

## Single-use structures
Columns: struct | slips/d | ROI [95%] | to Nov 8 / from Nov 9 | rank-grouped ROI | max DD $ | two longest losing-day runs | losing days % | drought days | worst day $ | bankroll $. S Standard, F Flex, P Power, M Max, Pf Perfect. 4F@1.5 = Underdog live-builder table.

**UV10** (only pool with a strong Underdog result)
```
2S     |3.0|27 [7,49]|30/25|18|28|4/3|44|3|-9|273
3F     |1.9|22 [1,44]|22/23|16|20|5/4|48|5|-6|200
4F     |1.5|70 [24,119]|93/58|49|23|7/4|54|6|-4|190
4F@1.5 |1.5|73 [27,123]|97/61|52|23|6/4|53|6|-4|182
5F     |1.1|68 [11,130]|16/91|106|20|6/6|64|13|-4|247
6F     |1.0|71 [-33,221]|9/96|179|17|8/5|76|18|-2|298
```
**UV15**
```
2S     |4.9|22 [6,39]|37/15|17|47|5/3|44|2|-13|405
3F     |2.1|18 [-2,37]|31/12|20|26|5/3|50|4|-6|266
4F     |1.7|56 [19,95]|95/38|47|24|6/4|57|6|-5|220
4F@1.5 |1.7|59 [22,98]|99/40|50|23|6/4|56|6|-5|207
5F     |1.4|29 [-9,68]|45/21|78|29|6/5|67|13|-4|396
6F     |1.2|79 [-1,182]|76/80|124|27|11/5|75|19|-4|398
```
**UV20**
```
2S     |6.9|12 [-1,25]|25/6|12|68|5/4|48|2|-17|673
3F     |2.7|6 [-10,22]|31/-3|8|40|6/4|53|4|-9|484
4F     |1.8|36 [8,66]|58/26|42|27|7/5|61|6|-6|331
4F@1.5 |1.8|39 [11,69]|62/28|45|26|7/5|60|6|-6|304
5F     |1.4|16 [-12,45]|38/6|72|34|8/5|68|13|-4|587
6F     |1.2|55 [2,115]|80/41|114|31|11/6|77|19|-4|579
```
**U1** (last column: ROI 24-25 / 25-26 / pooled)
```
2S     |3.0|11 [-2,24]|6/13|-2|26|4/3|46|4|-8|316|-0/11/6
3F     |1.9|8 [-10,25]|1/11|4|20|5/3|46|4|-5|262|-5/-0/-1
4F     |1.5|8 [-19,39]|20/2|-18|23|7/5|61|6|-4|343|-3/14/6
4F@1.5 |1.5|10 [-18,41]|22/4|-16|22|7/5|61|6|-4|323|-0/16/8
5F     |1.2|18 [-24,64]|19/18|7|20|6/5|62|11|-4|281|-9/21/8
6F     |1.0|9 [-40,65]|-49/37|-16|17|9/4|64|23|-2|226|-27/28/1
```
U1 2S pooled is +6 at 3.5x but **-3.5 at the 3x actually paid before 2026-02-20**. UV is all after that date.

**F5**
```
2M     |1.8|62 [29,95]|104/56|62|75|4/3|41|4|-20|697
3M     |1.0|81 [20,144]|193/67|122|97|9/6|76|12|-10|1578
4M     |1.0|51 [-61,200]|286/6|27|165|16/5|91|28|-10|3520
5M     |1.0|-100 [-100,-100]|-/-100|-100|50|5/0|100|35|-10|1360
```
**F10**
```
2M     |2.8|29 [7,53]|31/29|34|115|4/3|44|3|-40|1419
3M     |1.8|39 [-1,80]|52/37|63|155|7/5|69|9|-30|2925
4M     |1.5|48 [-3,109]|47/49|23|191|11/6|84|14|-20|4109
5M     |1.2|4 [-65,98]|80/-6|-31|263|22/3|96|37|-20|5160
6M     |1.0|29 [-100,220]|-/48|-100|150|16/0|98|45|-10|2680
```
**F15**
```
2M     |4.3|27 [9,46]|-14/33|29|135|4/3|42|2|-61|1545
3M     |2.1|34 [0,70]|-26/44|47|158|7/5|65|8|-34|2898
4M     |1.6|35 [-4,78]|-40/47|31|222|11/7|83|14|-27|5089
5M     |1.4|95 [-10,243]|-49/122|-20|211|15/7|90|22|-20|5026
6M     |1.1|2 [-66,102]|-95/26|-100|260|28/0|97|46|-20|4880
```
**FF**
```
2M     |1.7|20 [3,37]|1/26|25|36|3/2|36|4|-21|391
3M     |1.3|28 [-4,62]|-12/40|20|46|3/2|45|7|-20|595
4M     |1.1|48 [-9,106]|-27/81|94|45|4/2|59|11|-13|720
5M     |1.0|27 [-56,130]|-52/66|38|52|5/4|77|20|-10|1179
6M     |1.0|36 [-85,238]|-100/117|4|57|6/1|83|40|-10|960
```
**S10**
```
2M     |2.9|8 [-10,26]|17/5|-2|81|5/3|50|4|-20|1227
3F     |1.9|-2 [-20,17]|20/-8|-7|68|6/4|57|6|-15|1134
3M     |1.9|6 [-22,35]|39/-4|-17|104|7/5|66|8|-15|1943
4F     |1.6|13 [-18,50]|38/6|-11|61|6/5|60|6|-10|866
4M     |1.6|6 [-35,58]|14/4|-28|111|14/7|84|20|-10|2173
5F     |1.2|11 [-32,64]|85/-12|-10|59|8/4|69|13|-10|916
5M     |1.2|1 [-67,89]|108/-32|-31|120|18/7|92|28|-10|2156
6F     |1.0|14 [-54,102]|-4/20|-42|49|8/4|76|20|-5|928
6M     |1.0|-17 [-95,88]|-77/0|-100|92|18/4|97|43|-5|1640
```
**PA10**
```
2F     |3.0|-4 [-13,6]|-2/-5|-2|76|5/4|51|3|-12|1210
2P     |3.0|8 [-8,25]|11/6|11|79|4/3|43|3|-20|1100
3F     |1.8|11 [-8,31]|2/16|22|46|4/3|42|8|-12|540
3P     |1.8|33 [-3,73]|12/43|61|92|7/5|65|8|-15|1020
4F     |1.6|45 [4,91]|36/50|54|46|6/4|58|6|-10|450
4P     |1.6|61 [-5,136]|41/71|80|103|12/7|78|14|-10|1060
5F     |1.3|81 [14,155]|26/112|94|41|6/4|59|9|-9|416
5P     |1.3|125 [7,267]|18/186|177|109|17/7|86|24|-10|1180
6F     |1.0|91 [-27,232]|47/118|93|60|9/5|74|14|-5|804
6P     |1.0|118 [-49,321]|50/161|121|121|26/6|93|40|-5|1880
```
**PH10** (last column: ROI 24-25 / 25-26 / pooled)
```
2F     |2.8|-6 [-15,4]|-17/-0|-12|78|5/3|51|3|-15|1180|-20/-11/-14
2P     |2.8|4 [-10,21]|-12/13|-7|79|4/3|43|3|-22|1180|-19/-5/-10
3F     |1.9|-2 [-17,15]|-17/6|-10|60|4/3|45|7|-14|940|-19/-3/-9
3P     |1.9|12 [-14,41]|-5/21|-8|92|7/5|66|7|-15|1380|-17/8/-2
4F     |1.5|16 [-14,50]|-18/33|15|48|5/4|59|6|-10|620|-15/4/-2
4P     |1.5|19 [-26,70]|-29/42|25|102|11/7|82|15|-10|1561|-21/-0/-6
5F     |1.3|21 [-14,58]|4/29|21|41|5/4|61|9|-10|638|-4/8/5
5P     |1.3|8 [-41,67]|5/9|28|126|18/8|92|30|-10|1960|-1/2/2
6F     |1.0|64 [-33,184]|42/75|74|45|6/5|73|14|-5|628|23/12/25
6P     |1.0|70 [-62,234]|59/76|50|95|19/4|95|44|-5|1260|45/-7/28
```
**Betr top 10, reduced all-Less table** (last column 24-25 / 25-26 / pooled): every structure negative in 2026-27.
```
2F -17, 2Pf -10, 3F -15, 3Pf -12, 4F -3, 4Pf -7, 5F -26, 5Pf -50, 6F -36, 6Pf -75
```
**Betr top 10, standard table**
```
2F     |2.8|-10 [-19,-2]|-20/-7|-10|36|6/4|53|8|-6|544|-/-10/-10
2Pf    |2.8|-3 [-17,10]|-20/2|-5|35|5/3|45|8|-8|592|-/-3/-3
3F     |1.9|-10 [-24,3]|-34/-3|-7|25|5/3|50|12|-4|420|-/-4/-5
3Pf    |1.9|-4 [-26,18]|-46/9|15|39|7/5|67|12|-6|680|-/9/6
4F     |1.5|9 [-18,38]|-26/17|20|19|5/4|58|11|-4|296|-/12/11
4Pf    |1.5|3 [-35,47]|-43/13|19|39|11/7|83|18|-4|704|-/14/11
5F     |1.2|-13 [-41,16]|-32/-7|-6|24|6/4|67|14|-4|365|-/-3/-6
6F     |1.0|-29 [-57,10]|-42/-26|1|16|4/3|58|25|-2|246|-/-11/-16
```
(5Pf -44, 6Pf -73.)

**Other pools, 2026-27 ROI % only** (PW = PrizePicks incl. whole lines, not live-playable)
```
U1x20  2S 11 3F 11 4F 18 4F@1.5 20 5F 24 6F 26
F20    2M 21 3M 26 4M 44 5M 113 6M 60
S20    2M 2 3F -1 3M 7 4F 8 4M -1 5F -0 5M -12 6F 20 6M 8
S10pub 2M 6 3F 8 3M 20 4F 16 4M 15 5F 40 5M 49 6F 87 6M 126
PA20   2F -11 2P -4 3F 2 3P 20 4F 9 4P 7 5F 22 5P 24 6F 30 6P 37
PH20   2F -8 2P 1 3F -1 3P 11 4F 16 4P 13 5F 28 5P 18 6F 41 6P 43
PW10   2F -2 2P 11 3F 3 3P 19 4F 26 4P 42 5F 2 5P -5 6F 68 6P 57
B20    2F -19 2Pf -14 3F -13 3Pf -10 4F -3 4Pf -6 5F 1 5Pf 0 6F 8 6Pf 5
```
**Random-leg controls**
```
cUV  2S -3 3F -12 4F -7 4F@1.5 -4 5F -15 6F -21
cU1  2S -5 3F -12 4F -12 4F@1.5 -10 5F -16 6F -17
cFF  2M 2 3M 4 4M 1 5M -1 6M 5
cF   2M 1 3M -1 4M -3 5M -1 6M -1
cS   2M -8 3F -11 3M -12 4F -4 4M -12 5F -0 5M -11 6F -6 6M -24
cPA  2F -24 2P -24 3F -23 3P -23 4F -24 4P -35 5F -22 5P -33 6F -30 6P -40
cPH  2F -17 2P -14 3F -14 3P -10 4F -9 4P -20 5F -4 5P -14 6F -8 6P -17
cB   2F -22 2Pf -18 3F -17 3Pf -14 4F -16 4Pf -23 5F -16 5Pf -19 6F -16 6Pf -25
```

## Which cells pass the season bars (single use)
- Over 30 to Nov 8 AND over 45 from Nov 9 (13): UV10 4F, 4F@1.5; UV15 6F; F5 2M, 3M; F10 4M; PA10 4F, 4P, 6F, 6P; PH10 6F, 6P; PW10 6F.
- Positive in BOTH 2025-26 and 2026-27 (the 12-22 qualification; point estimates): U1 2S, 4F, 5F, 6F; U1x20 2S, 4F, 6F; PH10 3P, 4F, 5P, 5F, 6F; PH20 3P, 5P, 5F, 6P, 6F; PW10 3P, 4P, 4F, 5F, 6P, 6F; B20 5Pf; Betr standard 4F/4Pf and some 20-leg 5-6 picks. No UV, F, FF, S or PA cell can pass (no 2025-26).

## Leg reuse (each leg in up to 1 / 2 / 3 / 4 slips; slips share at most 1 leg)
Cell = slips/d ROI DD$ losing% longest-run drought worst$
```
UV10 2S | 3.0 27 28 44 4 3 -9 | 5.2 26 42 43 5 3 -18 | 7.5 23 59 44 4 2 -26 | 9.8 24 71 45 5 2 -34
UV10 3F | 1.9 22 20 48 5 5 -6 | 2.2 22 22 48 5 5 -7 | 2.4 21 26 48 5 5 -9 | 2.7 20 31 48 5 5 -13
UV10 4F | 1.5 70 23 54 7 6 -4 | 1.5 65 25 54 7 6 -5 | 1.6 67 26 54 6 6 -5 | 1.5 68 25 54 7 6 -5
U1 2S   | 3.0 11 26 46 4 4 -8 | 5.1 14 31 44 4 3 -14 | 7.2 15 45 44 4 3 -21 | 9.3 16 54 44 4 2 -26
F5 2M   | 1.8 62 75 41 4 4 -20 | 2.1 66 84 40 4 4 -40 | 2.3 71 101 40 4 4 -60 | 2.3 71 100 41 4 4 -60
F10 2M  | 2.8 29 115 44 4 3 -40 | 4.5 30 188 42 4 2 -80 | 6.2 31 277 43 4 2 -118 | 8.0 30 360 43 4 2 -150
FF 2M   | 1.7 20 36 36 3 4 -21 | 2.4 18 39 36 3 4 -23 | 2.9 19 37 34 3 4 -27 | 3.5 20 37 33 3 4 -32
S10 2M  | 2.9 8 81 50 5 4 -20 | 5.0 5 122 51 5 3 -42 | 7.0 3 177 53 5 3 -58 | 9.1 4 220 53 6 3 -77
PA10 2P | 3.0 8 79 43 4 3 -20 | 5.4 8 99 45 5 2 -32 | 7.9 9 124 45 5 2 -43 | 10.4 9 160 50 6 2 -55
PA10 3P | 1.8 33 92 65 7 8 -15 | 2.0 42 92 64 7 7 -25 | 2.2 50 97 65 7 7 -27 | 2.4 55 103 65 7 7 -32
PA10 4F | 1.6 45 46 58 6 6 -10 | 1.6 42 50 60 6 6 -10 | 1.6 45 47 59 6 6 -10 | 1.6 46 45 59 6 6 -10
PH10 3P | 1.9 12 92 66 7 7 -15 | 2.1 7 110 64 6 7 -30 | 2.3 -2 130 65 6 7 -46 | 2.5 -4 157 64 7 7 -64
```
Average of 38 main cells (2-4 picks) against single use:
```
reuse | volume | ROI pts | losing-day % pts | longest run | drought days | DD per $ staked/day | worst day
2     | x1.40  | -0.5    | +0.2             | +0.03       | -0.4         | x0.98               | x1.9
3     | x1.78  | -1.5    | +0.3             | 0.0         | -0.6         | x1.00               | x2.7
4     | x2.16  | -1.6    | +0.4             | +0.1        | -0.7         | x1.00               | x3.5
```
Reuse scales 2-picks almost fully and 3+ picks hardly at all (the 1-shared-leg and different-game rules block them). It adds no evidence and does not reduce losing days. Stop at 2; beyond that it only multiplies dollars and the worst day.

## Mixing structures on the same legs
Mix = slips/d ROI losing% run drought DD$ DD/stake-day (parts in brackets: ROI losing% run drought DD/stake-day)
```
UV10 2S+3F   4.7 25 46 5 2 40 4.3 (27 44 4 3 4.6 ; 22 48 5 5 5.2)
UV10 2S+4F   4.2 39 47 5 3 44 5.3 (27 44 4 3 4.6 ; 70 54 7 6 7.7)
U1 2S+3F     4.7 10 46 5 2 38 4.1 (11 46 4 4 4.4 ; 8 46 5 4 5.1)
F5 2M+3M     2.6 68 44 4 4 117 4.5 (62 41 4 4 4.1 ; 81 76 9 12 9.7)
F10 2M+3M    4.4 33 50 4 3 181 4.1 (29 44 4 3 4.1 ; 39 69 7 9 8.5)
FF 2M+3M     2.7 23 45 3 4 60 2.3 (20 36 3 4 2.1 ; 28 45 3 7 3.7)
PA10 2P+3F   4.6 9 45 4 3 101 4.4 (8 43 4 3 5.3 ; 11 42 4 8 5.0)
PA10 2P+4F   4.1 18 50 5 2 94 4.6 (8 43 4 3 5.3 ; 45 58 6 6 5.8)
PH10 3P+4F   3.1 14 61 6 4 110 7.0 (12 66 7 7 9.8 ; 16 59 5 6 6.2)
```
Mixing Power and Flex on the same legs does NOT cut losing days below the steadier part (usually the 2-pick). It shortens drought and often trims drawdown per dollar. It is a smoother blend, not a hedge.

## Depth (rank bands; all valid combinations)
Cell = hit% / 2-pick ROI / 3-pick ROI
```
pool          1-5        6-10       11-15      16-20      21-30
UV            56/16/16   57/30/38   54/6/0     53/-6/-16  54/-1/-7
F             59/56/78   55/13/19   55/17/25   55/12/36   53/-9/-28
FF            79/24/42   73/-1/-0   too few legs
S             60/17/17   55/-8/-16  57/-6/-23  59/6/-2    58/-8/-17
PA            60/13/27   59/9/5     49/-31/-26 54/-14/-18 53/-14/-16
U1 26-27      54/-3/3    59/18/18   57/12/6    52/0/0     55/1/-1
U1 pooled     55/5/5     56/6/-2    54/3/-4    53/-4/-10  54/2/-5
PH pooled     54/-12/-8  57/-3/-4   54/-15/-22 56/-5/-9   55/-11/-9
B pooled      58/-4/-5   55/-16/-15 53/-20/-17 57/-11/-9  55/-12/-10
```
Edge ends around rank 10 (UV, PA), rank 5 (S, FF, B); F holds to 20. Reusing the top legs costs far less than going to 11-30.

## The ladder
Shared rules: a player in at most p slips and a leg in at most p slips ACROSS apps; game at most 34% of each APP's slips on 3+ game slates (the owner's cross-app 34% of stake is the "strict" row; X2_GCAP7 found it does not pay). **sel** = components chosen on development / first half only (F, FF, S, PA on data to Nov 24). UV has no development window so it is NOT in sel. **full** = chosen on everything: an in-sample ceiling.

Row = slips/d ROI [95%] | to N8/from N9 | after N24 | pooled | DD$ longest-two-runs losing% drought worst$ bankroll$ | stake$/d DD/stake | max slips game/player, worst one-game day $ | honest% | equal-risk ROI DD$
```
sel p1
 L5  | 6.7 24 [2,45]  | 14/27 | 38 | 24 | 158 6/4 51 2 -52 1955  | 44 3.6  | 6/1 -40  | 4.1 | 25 170
 L10 | 10.2 16 [-1,32]| -2/21 | 29 | 14 | 192 6/5 53 7 -60 2275  | 58 3.3  | 6/1 -40  | 3.3 | 10 219
 L15 | 16.8 14 [4,26] | -0/19 | 28 | 9  | 260 5/4 45 1 -84 2352  | 93 2.8  | 14/1 -67 | 4.8 | 5 263
 L20 | 20.5 13 [4,23] | -1/17 | 24 | 8  | 306 5/4 45 1 -89 2682  | 109 2.8 | 14/1 -67 | 4.9 | 5 300
 max | 22.3 11 [2,20] | -1/16 | 22 | 7  | 341 4/4 46 1 -102 3110 | 118 2.9 | 16/1 -72 | 4.9 | 6 352
sel p2
 L5  | 5.1 48 [18,81] | 25/51 | 78 | 48 | 196 4/3 44 3 -74 2162  | 51 3.8  | 4/2 -40  | 9.0 | 48 196
 L10 | 13.1 26 [7,45] | 10/29 | 41 | 26 | 260 5/4 43 1 -107 2310 | 88 2.9  | 12/2 -70 | 4.7 | 23 256
 L15 | 15.7 20 [2,38] | 6/23  | 36 | 20 | 303 5/3 46 1 -115 3131 | 101 3.0 | 12/2 -70 | 4.1 | 21 314
 L20 | 20.3 19 [3,35] | 1/24  | 35 | 16 | 299 6/4 47 7 -118 2820 | 122 2.5 | 14/2 -77 | 3.7 | 9 350
 L25 | 25.6 12 [0,23] | -11/17| 26 | 10 | 525 6/4 44 7 -139 4637 | 168 3.1 | 16/2 -90 | 4.7 | 3 560
 L30 | 28.2 10 [-1,21]| -9/15 | 25 | 9  | 674 6/4 49 7 -147 5783 | 194 3.5 | 20/2 -110| 5.4 | 1 607
sel p3
 L5  | 7.8 46 [19,76] | 25/50 | 70 | 46 | 216 5/4 46 2 -77 2026  | 61 3.5  | 8/3 -55  | 6.6 | 30 176
 L10 | 13.0 26 [5,49] | 23/26 | 39 | 26 | 265 5/4 47 1 -106 2820 | 87 3.0  | 12/3 -65 | 4.6 | 23 266
 L20 | 22.3 15 [1,30] | 0/19  | 28 | 15 | 323 5/4 49 1 -122 3433 | 143 2.3 | 15/3 -72 | 3.5 | 16 347
 L25 | 25.7 14 [0,28] | -1/18 | 27 | 12 | 333 6/4 49 7 -126 3432 | 150 2.2 | 17/3 -76 | 3.1 | 7 450
 L30 | 32.3 14 [2,26] | -3/18 | 26 | 12 | 361 5/3 45 7 -146 3473 | 199 1.8 | 22/3 -89 | 4.1 | 6 545
 L35 | 35.5 13 [1,25] | -4/16 | 28 | 11 | 601 5/4 46 7 -179 4821 | 233 2.6 | 22/3 -110| 4.9 | 4 669
full p1 (in-sample)
 L10 | 10.3 33 [11,54]| 4/40  | 66 | 33 | 260 6/4 54 1 -70 2768  | 45 5.8  | 9/1 -31  | 7.9 | 38 313
 L20 | 20.0 16 [3,28] | -10/25| 34 | 16 | 364 6/4 50 1 -97 3992  | 85 4.3  | 14/1 -49 | 6.3 | 10 291
 L30 | 30.0 3 [-7,15] | -15/11| 20 | 3  | 713 6/4 54 0 -161 9556 | 144 5.0 | 17/1 -73 | 6.4 | 2 575
full p2 (in-sample)
 L10 | 14.2 25 [7,44] | -10/31| 56 | 25 | 595 6/4 50 3 -133 5852 | 121 4.9 | 14/2 -90 | 8.6 | 34 428
 L20 | 21.2 23 [7,39] | -3/28 | 49 | 23 | 543 5/4 48 1 -143 5272 | 130 4.2 | 20/2 -98 | 8.4 | 22 546
 L25 | 31.2 17 [3,31] | -5/23 | 41 | 17 | 658 5/4 48 1 -166 6203 | 157 4.2 | 24/2 -104| 8.0 | 13 634
full p3 (in-sample)
 L10 | 15.4 30 [10,53]| -8/38 | 62 | 30 | 546 6/4 48 3 -153 5128 | 133 4.1 | 14/3 -90 | 8.6 | 43 450
 L20 | 20.5 27 [9,47] | -5/33 | 55 | 27 | 613 6/4 48 1 -183 5659 | 159 3.9 | 16/3 -101| 8.3 | 27 503
 L30 | 31.7 22 [7,38] | -1/28 | 44 | 22 | 652 5/4 47 1 -195 5902 | 188 3.5 | 23/3 -127| 7.6 | 14 532
variants
 sel p1 no 1-2 game slates L10 | 10.7 14 [-3,30] DD178 losing55 worst-60 one-game -30
 sel p2 no 1-2 game slates L10 | 13.3 24 [6,42]  DD248 losing44 worst-107 one-game -50
 sel p2 no 1-2 game slates L30 | 29.2 9 [-2,20]  DD573 losing50 worst-146 one-game -100
 sel p2 strict 34% L10         | 7.3 31 [7,57]   DD206 losing54 worst-93
 sel p2 strict 34% L20         | 13.1 25 [6,44]  DD261 losing53 worst-103
 sel p2 strict 34% L30         | 18.3 18 [2,33]  DD447 losing51 worst-141
 sel p1 random legs L10        | 13.9 -4 [-12,3] DD483 losing59
 sel p2 random legs L10        | 19.5 -4 [-13,5] DD720 losing58
 sel p2 random legs L30        | 29.0 -5 [-13,2] DD988 losing58
```
Notes on the ladder:
- A drought of 7 is an artefact: rungs with the multi-season Betr pool but no Underdog/PrizePicks pool count the empty opening week Oct 20-26.
- Seasons: pooled mixes a few old seasons of U1/PH/B with 2026-27. Underdog paid-basis pooled ROI differs by up to about 3 points (sel p1).
- "honest" is a judgement weighting from the attack reports (per slip: F 9, UV 7, PA 5, FF 5, U1 2, S 0, PH 0, B -5), not a measurement.
- **Stakes:** equal-risk (same daily $ split equally over active apps) vs owner stakes across 98 portfolios: lower DD per dollar in 47, higher ROI in 27, median ROI -3 points. No reason to change the owner's stakes.

### Per app inside the main rungs (2026-27)
Each = slips/d ROI DD$ longest-run losing% drought worst$
```
sel p1 L10  | all 10.2 16 192 6 53 7 -60 | fliff 2.7 46 146 6 55 6 -45 | sleeper 5.9 -8 219 7 59 2 -40 | betr 2.0 -9 51 8 69 10 -6
sel p1 max  | all 22.3 11 341 4 46 1 -102 | fliff 5.1 32 205 5 45 2 -59 | pp 8.6 -2 266 5 55 2 -68 | sleeper 5.3 -2 164 6 56 2 -39 | ud 3.6 15 33 5 48 3 -11 | betr 1.7 -12 45 8 71 11 -6
sel p2 L10  | all 13.1 26 260 5 43 1 -107 | fliff 5.2 52 209 5 43 2 -79 | sleeper 8.4 -3 243 6 54 2 -57
sel p2 L25  | all 25.6 12 525 6 44 7 -139 | fliff 10.3 24 365 6 46 2 -107 | sleeper 12.6 -7 407 6 57 1 -76 | betr 3.8 -7 73 6 60 8 -12
sel p3 L10  | all 13.0 26 265 5 47 1 -106 | fliff 5.0 52 212 5 46 3 -70 | sleeper 8.6 -2 259 7 56 2 -54
sel p3 L30  | all 32.3 14 361 5 45 7 -146 | fliff 10.8 33 243 5 45 2 -116 | sleeper 17.3 -7 471 6 58 1 -94 | betr 5.7 -7 114 7 65 8 -20
full p1 L10 | all 10.3 33 260 6 54 1 -70 | fliff 3.3 37 229 6 57 5 -50 | pp 1.5 59 151 20 87 24 -11 | ud 6.5 11 50 5 49 1 -16
full p2 L10 | all 14.2 25 595 6 50 3 -133 | fliff 13.0 21 565 5 50 1 -129 | pp 2.9 47 193 10 75 12 -20 | ud 1.5 61 23 6 55 6 -4
```

### Compositions (pool structure x reuse: slips/d, 2026-27 ROI inside that portfolio)
```
sel p1 L10: F5 3Mx1 1.0 77; F5 2Mx1 1.4 45; S10 4Fx1 1.5 9; S10 2Mx1 3.5 -9; FF 2Mx1 1.9 0; S10 3Mx1 1.7 -44; F10 4Mx1 1.3 68; S20 3Fx1 1.3 1; B10 3Pfx1 2.0 -9
sel p2 L10: F5 3Mx2 1.4 70; F5 2Mx2 2.7 55; S10 4Fx1 1.5 11; S10 2Mx2 7.2 -5; F10 4Mx2 2.4 32
sel p2 L20: sel p2 L10 + FF 2Mx2 3.4 15; S10 4Mx2 2.1 -54; S10 3Mx2 2.2 -19; B10 3Pfx2 3.9 -10
sel p2 L30: F5 3Mx2 1.4 70; S10 4Fx1 1.6 15; S10 2Mx2 7.2 -2; FF 2Mx2 3.1 19; F10 4Mx2 2.1 56; F15 2Mx2 9.9 8; S20 3Mx2 4.4 -22; B10 3Pfx2 3.8 -10; S20 4Mx2 1.0 -17
sel p3 L10: F5 3Mx2 1.4 70; F5 2Mx2 2.7 55; S10 4Fx1 1.6 14; S10 2Mx2 7.4 -4; F10 4Mx2 2.0 32
full p2 L10: PA10 5Px1 1.3 104; F5 3Mx2 1.4 65; UV10 4Fx1 1.5 61; F20 5Mx2 3.1 42; PA10 4Px2 1.8 14; F15 2Mx2 9.7 12
full p2 L20: full p2 L10 + UV15 2Sx1 5.2 13; UV20 5Fx2 3.6 2
```

## What player-once costs
- p1 tops out near 22 slips a day with sel pools (30 in-sample). 25-30 needs p2 or p3.
- At about 10-13 a day: p1 ROI 16 (10.2/d, worst -$60, worst one-game -$40); p2 26 (13.1/d, -$107, -$70); p3 26 (13.0/d, -$106, -$65).
- At about 20: p1 13, p2 19, p3 15. At about 25: p2 12, p3 14.
- Player-once beyond the first few slips draws ranks 11-20 legs, which is why deeper components turn negative.
- GCAP7 reported 9-13 slips a day under player-once with its pool set; this search uses more structures and deeper pools, hence 22.

## Election reading
- Do not force 25-30. Extra slips come from legs and pools with no edge.
- The rung with the best balance out of selection is sel p2 at about 13 a day, but 8 of those slips are Sleeper and negative (-3 to -5). The Fliff part (5.2/d, ROI 52, DD $209) is where the return is. It is all one app and about 60 days.
- Owner-preferred structures with the strongest single-use record: F5 2M, UV10 2S / 3F / 4F, FF 2M, PA10 3P / 4F. That set was NOT priced as one portfolio here and is picked on the data it is judged on.
- Nothing in the F, UV, FF, S, PA pools can meet the two-season qualification. Those that do (U1, PH, PW, B standard) are small or weak.

## Exact definitions (for wiring)
All pools: Unders/Lower (F uses the published side), one leg per player, line > 0, discounted PrizePicks lines removed (X2_DEFECT7 rule), top N per day.
- UV: every Underdog main line (regular, lower or higher payout; not alternate, not prediction market, side_status 1, special 0), ranked by f2.1 p_win x multiplier / 0.5345.
- U1: Underdog 1.0x Lower in x2_port2_legs rank order, not prediction market, side_status 1, special 0.
- F: x2_fs_picks variant A_pub, Fliff, rank order. S: variant A_pub_strict, Sleeper (S10pub = A_pub).
- FF: Fliff Under, 1.0 < multiplier < 1.5, regular, x2_bv2_price p_under - 1/multiplier > 0, ranked by that edge.
- PA: x2_online7_pp half-point lines, ranked by the mean of the Sleeper and Fliff anchor probabilities (adjusted_odds anchor, flagged).
- PH: PrizePicks x2_port2_legs rank order, half-point only. B: Betr x2_port2_legs rank order.
- Single use: shuffle the day's top N, build floor(N x u / picks) slips, different games and teams, game cap 34% on 3+ game slates.
- Ladder: components ordered by selection ROI; each takes the best still-free legs (reserve ranks N+1..2N when the game cap blocks).

## Not done / limits
- Runner run and DB output table (see above). Cross-app % caps beyond the strict rows. Skip-slate and strict rows for full mode are computed but not tabled.
- No null test for ladder portfolios. No goblin/demon pools, More sides or Pick6 (not in the held sets asked for).
- Per-app risk is given for the main rungs only, not all 124 portfolios.
