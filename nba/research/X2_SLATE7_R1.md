# X2 SLATE7 R1 - the election slate

Research only, paper only, NBA. Script `nba/research_x2_slate7.py`, rows in `nba_research.x2_slate7_out` (sections single, port, part, recon, expo, spot, meta). Official settlement (`research_x2_settle.settle_slip`). Data end 2026-12-22. 2026-27 has been read many times: nothing here is untouched test data. Intervals 95%, day-clustered. Sleeper and Fliff, U2 and P5 exist in 2026-27 only, so their pooled = 26-27. 26a = to Nov 8, 26b = from Nov 9. Drought "excl/incl" = without / with one-game slate days.

## 0. Short answer
- Elect: **F2 (or F1), F3 (live check first), U1, U2**. S1 and the PrizePicks sets add volume, not proven edge. B1 is not electable on the reduced table.
- Only U1 among them has three seasons: about +5% at today's payout, -5% as actually paid. No set has an honest expectation that reaches the >30% / >45% bar.
- Fliff carries most of the measured money. Its frozen-test figures are about half the headline, with intervals that include zero.

Run 51938262371 on GitHub reproduced the local figures from the database. Hand checks, differences and variant count are at the end.

## A. The two disagreements
**A1. Underdog 2-pick top-10 LESS, 2026-27. Use +9% [-3, 22]** (as wired, with exposure caps; +11.1 [-3, 27] without the game cap, the like-for-like of risk7).

| definition, 26-27 ROI % | no game cap | capped |
|---|---|---|
| risk7 rule: prediction legs out, side status ignored (study +12.0, to 12-23) | +12.3 | +7.5 |
| **wired: 1.0x, side open, special 0, no prediction legs, rank p_adj** | **+11.1** | **+9.2** |
| all main lines incl. multipliers, rank f2.1 p_win x m, paid 3.5 x m1 x m2 | +23.2 | +27.0 |
| same pool, rank by f2.1's baseline input p_base | +5.9 | +9.3 |
| 1.0x only, rank p_base | +2.9 | -2.2 |

- Playable in a Standard 2-pick: fantasy (non-prediction) main-line legs with the side open. A 1.0x leg pays 1.0, so the pair pays 3.5x. A multiplier leg pays its own m: 3.5 x m1 x m2 (26/26 stored 2-pick quotes).
- udblend7's +9 and -0.6..-2.1 use different rankers from the wired p_adj (and pay m1 x m2). The ranker and pool move this figure from about -2 to +27; that spread is the real uncertainty.
- +27.0 (f2.1 rank over all main lines) is a variant first run here on test data. Not elected. It overlaps U2.

**A2. Payout change.** Underdog's own post (x.com/Underdog/status/2024891791212720461, 2026-02-20 16:59 UTC): 2-picks 3x to 3.5x. The date is confirmed. Legs before 02-20 are paid 3x in "as paid" rows. **The earlier +6.0 / +6.5 used 3.5x for all seasons** (today's table). U1 pooled: +4.6 today, -4.7 as paid. Use today's for the forward view, and know that it was not earned.

## B. Single sets (all caps: leg in 1 slip, player 1 per app and 2 across, game <= 34% of the app's slips, no same team, no same game in a slip)
|set|period|days|slips/d|stake/d $|ROI % [95%]|profit $|max DD $|lose run 1/2|lose days %|drought excl/incl|worst day $|bankroll $|honest expectation %|
|-|-|-|-|-|-|-|-|-|-|-|-|-|-|
|U1|24-25|184|2.8|6|-2.0 [-11,7]|-20|85|6/5|49|6/21|-10|592|about +2 (study judgement)|
||25-26|190|2.7|5|+9.6 [-1,20]|99|57|6/5|48|6/17|-8|424||
||pooled|434|2.8|6|+4.6 [-2,11]|111|97|8/6|48|7/31|-10|444||
||26-27|60|3.0|6|+9.2 [-3,22]|33|27|4/4|47|4/14|-8|348||
||26a|19|3.0|6|+4.0 [-26,34]|5|18|4/2|57|2/14|-8|492||
||26b|41|2.9|6|+11.7 [-1,25]|28|18|4/3|42|4/4|-6|316||
||24-25 as paid|184|2.8|6|-14.9 [-23,-8]|-154|171|6/5|49|6/21|-10|912||
||25-26 as paid|190|2.7|5|+0.8 [-9,10]|9|78|6/5|48|6/17|-8|568||
||pooled as paid|434|2.8|6|-4.7 [-10,1]|-112|221|8/6|48|7/31|-10|885||
|U2|26-27|50|2.3|5|+22.6 [-7,53]|51|21|4/3|50|6/6|-6|189|+5..+15 (judgement)|
||26a|16|2.3|5|+22.6 [-34,81]|17|12|4/3|56|3/3|-6|139||
||26b|34|2.3|5|+22.6 [-13,57]|35|21|3/2|47|6/6|-6|207||
|F1|26-27|47|1.8|18|+61.8 [30,94]|528|77|4/3|41|4/4|-20|733|frozen +29 [-13,78]|
||26a|6|1.7|17|+103.9 [-12,202]|104|32|3/0|43|3/3|-18|320||
||26b|41|1.8|18|+56.3 [22,90]|425|77|4/3|40|4/4|-20|798||
|F2|26-27|47|2.8|28|+31.0 [8,55]|406|117|4/3|42|3/4|-40|1312|frozen +17 [-13,50]; ~+8|
||26a|6|3.0|30|+33.0 [-39,114]|59|63|2/0|42|2/2|-35|2563||
||26b|41|2.8|28|+30.6 [5,56]|346|117|4/3|42|3/4|-40|1350||
|F3|26-27|40|1.7|17|+25.4 [3,46]|173|31|3/3|35|5/5|-30|231|+3..+8|
||26a|8|2.1|21|+28.8 [-0,65]|49|10|2/1|38|3/3|-10|81||
||26b|32|1.6|16|+24.3 [-1,48]|124|31|3/3|34|5/5|-30|249||
|S1|26-27|53|2.9|15|+8.8 [-9,28]|68|78|5/4|50|4/4|-20|1229|about 0 (-20..+20)|
||26a|12|2.8|14|+18.0 [-28,61]|31|30|2/1|49|2/2|-18|1838||
||26b|41|2.9|15|+6.2 [-13,27]|37|71|4/3|50|3/3|-19|1379||
|P1|24-25|141|1.4|7|-15.3 [-31,3]|-150|191|10/8|68|14/36|-10|1260|none (3 seasons about 0)|
||25-26|144|1.3|7|+4.3 [-10,19]|42|96|9/7|60|16/36|-10|780||
||pooled|330|1.4|7|-2.0 [-12,9]|-45|242|11/9|64|22/54|-10|969||
||26-27|45|1.5|8|+18.5 [-13,53]|64|48|5/4|61|6/14|-10|660||
||26a|15|1.5|8|-15.6 [-50,25]|-18|41|5/3|71|5/14|-10|1390||
||26b|30|1.5|8|+35.5 [-6,83]|82|30|4/3|55|6/6|-10|460||
|P2|24-25|115|1.1|6|-3.7 [-28,24]|-23|112|10/9|73|30/54|-10|874|none (3 seasons about 0 to +7)|
||25-26|108|1.1|5|+9.5 [-14,36]|56|78|9/7|66|28/47|-10|648||
||pooled|260|1.1|6|+5.6 [-10,23]|83|158|12/10|69|40/70|-10|694||
||26-27|37|1.3|6|+21.2 [-13,59]|50|41|5/4|61|8/19|-10|644||
||26a|12|1.3|7|-1.3 [-51,69]|-1|33|4/3|69|7/19|-10|1074||
||26b|25|1.2|6|+32.8 [-10,79]|51|25|4/3|57|6/6|-10|524||
|P3|24-25|140|1.3|7|-11.4 [-26,4]|-108|164|7/6|61|14/36|-10|1070|none; not live (whole lines)|
||25-26|142|1.4|7|+5.7 [-9,22]|55|91|8/7|57|16/36|-10|710||
||pooled|328|1.4|7|+1.5 [-9,13]|34|197|9/8|59|23/54|-10|788||
||26-27|46|1.5|7|+25.5 [-8,64]|87|38|6/4|57|6/14|-10|490||
||26a|15|1.5|7|-2.1 [-51,62]|-2|32|5/3|71|4/14|-10|1150||
||26b|31|1.5|7|+38.8 [-1,86]|89|30|4/3|50|6/6|-10|380||
|P4|24-25|107|1.1|5|+6.6 [-18,34]|38|88|9/7|68|28/51|-10|678|none; not live (whole lines)|
||25-26|106|1.1|5|+17.5 [-11,48]|101|75|9/7|64|27/47|-10|566||
||pooled|248|1.1|5|+10.4 [-7,29]|141|105|10/9|66|40/66|-10|630||
||26-27|35|1.2|6|+0.6 [-37,46]|1|51|5/4|67|12/19|-10|846||
||26a|9|1.2|6|-9.4 [-77,98]|-5|29|4/2|74|11/19|-10|900||
||26b|26|1.2|6|+4.2 [-36,57]|6|39|5/4|64|8/8|-9|1068||
|P5a|26-27|54|1.8|9|+29.7 [-4,68]|147|91|7/5|65|8/8|-15|1080|none out of sample|
||26a|17|2.0|10|+11.3 [-28,69]|19|58|5/2|65|5/5|-15|2660||
||26b|37|1.8|9|+39.3 [-8,89]|128|63|6/4|65|6/6|-11|880||
|P5b|26-27|44|1.6|8|+43.8 [3,90]|153|47|6/4|59|6/6|-10|450|none out of sample|
||26a|14|1.6|8|+31.2 [-22,114]|36|28|4/2|63|3/3|-10|780||
||26b|30|1.6|8|+50.0 [-1,107]|117|33|5/4|57|6/6|-10|510||
|B1r|25-26|115|1.4|3|-0.2 [-17,18]|-1|43|7/6|58|16/35|-4|350|none (negative)|
||pooled|155|1.4|3|-0.7 [-14,14]|-3|49|8/6|58|26/59|-4|330||
||26-27|40|1.5|3|-2.0 [-25,23]|-2|21|5/4|58|10/23|-4|352||
||26a|8|1.4|3|-26.4 [-55,8]|-6|10|2/1|63|10/23|-4|400||
||26b|32|1.5|3|+3.6 [-23,34]|3|18|5/3|57|6/6|-4|404||
|B1s|25-26|115|1.4|3|+11.4 [-7,31]|35|35|7/6|57|16/35|-4|272|none; table unproven|
||pooled|155|1.4|3|+10.8 [-4,27]|47|38|7/6|57|26/59|-4|256||
||26-27|40|1.5|3|+9.5 [-16,38]|11|18|5/4|58|10/23|-4|276||
||26a|8|1.4|3|-17.0 [-49,22]|-4|9|2/1|63|10/23|-4|376||
||26b|32|1.5|3|+15.5 [-14,49]|15|16|5/3|56|6/6|-4|284||

Stakes: UD $2, Fliff $10, Sleeper $5, PP $5, Betr $2. Bankroll = max(historical max DD, 95th bootstrap DD over 170 days) / 0.25. Honest expectation is separate from the measured headline: it comes from the attack reports or is a judgement; it was not computed here.

**Random-leg controls (26-27, this run):** multiplier Unders -18.8 [-38, 2]; Fliff favourites without the edge filter -0.0 [-12, 12]; anchored PP half 3-Power -23.6, 4-Flex -31.4. From X2_RISK7: UD 2-pick -4.7, Fliff -13.9, Sleeper -26.8, PP 4F -25.3, PP 5F -21.4, Betr 4F -45.6.

**Cap sensitivity (ROI %):**

|set|cap: leg once, game 34%|no game cap|leg in 2 slips|
|-|-|-|-|
|U1|26-27 3.0/d +9.2; pooled +4.6|26-27 4.6/d +11.1; pooled +6.0|26-27 5.0/d +13.2; pooled +5.9|
|U2|26-27 2.3/d +22.6; pooled +22.6|26-27 3.3/d +23.3; pooled +23.3|26-27 3.4/d +35.1; pooled +35.1|
|F1|26-27 1.8/d +61.8; pooled +61.8|26-27 2.0/d +56.7; pooled +56.7|26-27 2.1/d +66.9; pooled +66.9|
|F2|26-27 2.8/d +31.0; pooled +31.0|26-27 4.7/d +34.4; pooled +34.4|26-27 4.3/d +31.3; pooled +31.3|
|F3|26-27 1.7/d +25.4; pooled +25.4|26-27 2.4/d +25.4; pooled +25.4|26-27 2.2/d +14.8; pooled +14.8|
|S1|26-27 2.9/d +8.8; pooled +8.8|26-27 4.6/d +10.1; pooled +10.1|26-27 4.9/d +4.4; pooled +4.4|
|P1|26-27 1.5/d +18.5; pooled -2.0|26-27 1.8/d +16.1; pooled -0.3|26-27 1.5/d +18.4; pooled -1.3|
|P2|26-27 1.3/d +21.2; pooled +5.6|26-27 1.2/d +22.8; pooled +7.7|26-27 1.3/d +21.1; pooled +5.6|
|P3|26-27 1.5/d +25.5; pooled +1.5|26-27 1.6/d +29.5; pooled +7.0|26-27 1.5/d +23.7; pooled +0.8|
|P4|26-27 1.2/d +0.6; pooled +10.4|26-27 1.1/d +15.8; pooled +9.9|26-27 1.2/d -0.1; pooled +10.2|
|P5a|26-27 1.8/d +29.7; pooled +29.7|26-27 2.8/d +33.0; pooled +33.0|26-27 1.9/d +41.6; pooled +41.6|
|P5b|26-27 1.6/d +43.8; pooled +43.8|26-27 1.8/d +34.6; pooled +34.6|26-27 1.6/d +42.0; pooled +42.0|
|B1r|26-27 1.5/d -2.0; pooled -0.7|26-27 1.6/d -4.3; pooled -5.0|26-27 1.5/d -2.1; pooled -0.7|
|B1s|26-27 1.5/d +9.5; pooled +10.8|26-27 1.6/d +6.6; pooled +6.0|26-27 1.5/d +9.3; pooled +10.8|

- The 34% game cap is material: with cross-game pairs it cuts F2 from 4.7 to 2.8 slips a day and U1 from 4.6 to 3.0.
- P1-P4: top-10 PrizePicks regular legs, discounted lines excluded, side_status 1, special 0 or 3 (adjusted_odds, payout factor assumed 1.00). Almost all 2026-27 legs are adjusted_odds.
- **P5 rests on adjusted_odds legs** (every anchored leg is a half-point line, so the whole-lines-allowed rows are identical). One season, two structures on the same legs, 4-Flex interval barely above 0. It is a lead, not an edge.

## C. Combined portfolios (election options)
| | sets | leg reuse |
|---|---|---|
| E6 | F2, U1 | 1 |
| E10 | F2, F3, U1, U2 | 1 |
| E14 | F2, F3, U1, U2, S1, P5a, P2 | 1 |
| E18 | F2, F3, U1, U2 | 2 |
| E23 | F2, F3, U1, U2, S1 | 2 |
| MAXPOS (largest mix found with every component positive) | F2, F3, U1, U2, S1, P5a | 2 |

Actual slips a day in 2026-27 are 5.1 / 8.3 / 12.5 / 14.7 / 18.6 / 20.5 under the game cap (8 to 37 without it). Membership was chosen after seeing section B. Put only one PrizePicks ranking per structure: a second PP set gets the next ranks (P5b beside P5a fell to -36..-62). 24-25 and 25-26 rows hold U1 only (plus P2 in E14). The honest column is my stake-weighted average of the component judgements, not a test.

|set|period|days|slips/d|stake/d $|ROI % [95%]|profit $|max DD $|lose run 1/2|lose days %|drought excl/incl|worst day $|bankroll $|honest expectation %|
|-|-|-|-|-|-|-|-|-|-|-|-|-|-|
|E6|24-25|184|2.8|6|-2.1 [-11,7]|-22|81|6/5|49|6/21|-10|564|about +7|
||25-26|190|2.7|5|+9.7 [-1,20]|99|57|6/5|47|6/17|-8|444||
||pooled|434|3.1|9|+12.8 [4,23]|477|122|8/6|48|7/31|-44|699||
||26-27|60|5.1|28|+24.0 [5,43]|399|116|5/3|46|2/14|-44|1142||
||26a|19|3.9|15|+24.2 [-18,70]|71|55|4/2|52|2/14|-32|730||
||26b|41|5.7|33|+23.9 [3,45]|328|116|4/3|43|1/2|-44|1384||
||pooled as paid|434|3.1|9|+6.8 [-3,17]|253|226|8/6|48|7/31|-44|904||
||26-27 no game cap|60|8.3|46|+30.4 [12,49]|838|111|4/3|40|1/14|-56|868||
|E10|24-25|184|2.8|6|-2.1 [-11,7]|-22|81|6/5|49|6/21|-10|564|about +7|
||25-26|190|2.7|5|+9.7 [-1,20]|99|57|6/5|47|6/17|-8|444||
||pooled|434|3.5|10|+15.6 [6,26]|707|117|8/6|47|7/31|-49|635||
||26-27|60|8.3|41|+25.5 [9,43]|629|107|4/3|41|1/14|-49|896||
||26a|19|7.5|30|+22.9 [-4,57]|131|57|2/1|39|1/14|-40|576||
||26b|41|8.6|46|+26.3 [7,46]|498|105|3/3|42|1/1|-46|1054||
||pooled as paid|434|3.5|10|+10.7 [1,21]|483|222|8/6|47|7/31|-49|886||
||26-27 no game cap|60|12.3|64|+27.8 [14,42]|1067|85|3/2|33|1/14|-66|636||
|E14|24-25|184|3.5|9|-2.5 [-15,11]|-42|143|9/7|62|5/21|-16|1122|about +5|
||25-26|190|3.3|9|+7.8 [-5,21]|126|103|10/7|56|6/17|-17|844||
||pooled|434|4.7|16|+12.1 [4,20]|849|180|10/9|56|6/31|-56|867||
||26-27|60|12.5|62|+20.4 [9,33]|765|108|4/3|42|1/14|-56|874||
||26a|19|11.1|48|+20.7 [0,45]|188|70|3/2|44|1/14|-43|725||
||26b|41|13.2|69|+20.4 [6,35]|577|105|3/2|41|1/1|-54|996||
||pooled as paid|434|4.7|16|+8.9 [1,17]|625|291|11/9|58|6/31|-56|1165||
||26-27 no game cap|60|19.7|101|+22.7 [13,32]|1372|107|3/2|31|1/13|-81|758||
|E18|24-25|184|4.5|9|+0.2 [-9,9]|4|102|7/5|49|6/21|-18|716|about +7|
||25-26|190|4.3|9|+9.8 [-2,21]|159|71|7/5|49|5/17|-17|556||
||pooled|434|5.8|17|+15.7 [6,25]|1195|178|8/6|48|6/31|-91|1009||
||26-27|60|14.7|72|+24.0 [8,41]|1033|177|4/3|38|1/14|-91|1480||
||26a|19|13.7|54|+15.5 [-13,52]|158|148|2/2|40|1/14|-84|1720||
||26b|41|15.1|80|+26.6 [8,45]|875|165|3/2|38|1/1|-83|1582||
||pooled as paid|434|5.8|17|+11.0 [1,21]|836|314|8/6|49|6/31|-91|1254||
||26-27 no game cap|60|24.1|128|+27.3 [14,42]|2096|185|3/3|34|0/13|-118|1234||
|E23|24-25|184|4.5|9|+0.2 [-9,9]|4|102|7/5|49|6/21|-18|716|about +5|
||25-26|190|4.3|9|+9.8 [-2,21]|159|71|7/5|49|5/17|-17|556||
||pooled|434|6.4|20|+13.9 [5,23]|1221|204|8/6|48|6/31|-102|1156||
||26-27|60|18.6|92|+19.3 [5,34]|1059|203|4/3|38|1/14|-102|1762||
||26a|19|16.6|68|+14.2 [-8,42]|184|145|2/2|36|1/14|-80|1731||
||26b|41|19.6|102|+20.9 [4,39]|875|197|3/2|39|1/1|-101|1930||
||pooled as paid|434|6.4|20|+9.8 [0,19]|862|313|8/6|49|6/31|-102|1318||
||26-27 no game cap|60|31.8|166|+20.4 [10,32]|2041|207|3/3|36|0/13|-117|1426||
|MAXPOS|24-25|184|4.5|9|+0.2 [-9,9]|4|102|7/5|49|6/21|-18|716|about +5|
||25-26|190|4.3|9|+9.8 [-2,21]|159|71|7/5|49|5/17|-17|556||
||pooled|434|6.6|22|+14.8 [6,24]|1387|179|8/6|48|6/31|-109|1045||
||26-27|60|20.5|101|+20.2 [8,34]|1224|176|4/3|38|1/14|-109|1562||
||26a|19|18.7|79|+14.6 [-6,41]|219|153|3/2|39|1/14|-82|1930||
||26b|41|21.4|111|+22.0 [7,38]|1005|155|4/2|38|1/1|-103|1585||
||pooled as paid|434|6.6|22|+11.0 [2,20]|1027|313|8/6|49|6/31|-109|1251||
||26-27 no game cap|60|36.6|191|+18.7 [9,29]|2140|199|3/3|36|0/13|-131|1500||

Components inside the portfolios, 26-27 ROI %: F2 +27.7..+32.2; F3 +14.5 (reuse 1), +5.9 (reuse 2); U1 +10..+14; U2 +26..+30; S1 +1.6..+2.2; P5a +23..+29; P2 +56 (1 slip a day, noise).

## C2. Exposure after caps (26-27)
|portfolio|max slips on one leg / player / game|worst day from one player $ (mean, extreme)|from one game $ (mean, extreme)|daily-profit correlation between sets|
|-|-|-|-|-|
|E6|2 / 2 / 10|-12, -12|-40, -46|-0.07|
|E10|2 / 2 / 10|-12, -12|-40, -46|-0.11 to 0.40|
|E14|2 / 2 / 14|-15, -15|-52, -59|-0.11 to 0.40|
|E18|2 / 2 / 18|-20, -20|-80, -90|-0.22 to 0.10|
|E23|2 / 2 / 26|-20, -20|-96, -110|-0.22 to 0.32|
|MAXPOS|2 / 2 / 26|-20, -20|-96, -110|-0.22 to 0.32|

Highest correlations: F3 with U2 0.40, F3 with U1 0.31. The game cap holds inside each app (max share 33% on 3+ game days; without it 100%), but not across apps: one game can sit in 10 to 26 slips, so **one game is the main risk**.

## D. Wiring sheet (builder and slip screen belong to another chat; listed, not done; needs the owner's go-ahead)
Common to all: one entry a day after the board capture; player in 1 slip per app, 2 across (order Fliff, Underdog, Sleeper, PrizePicks, Betr); no same team or game in a slip; game <= max(1, floor(0.34 x app slips)) when 3+ games, refill from ranks 11-20 only when the cap blocks. The screen must show and verify: line, side open, multiplier, quoted payout; on any change, drop and refill.

| set | leg filter | rank (source) | pairing, stake | unproven in app | production change |
|---|---|---|---|---|---|
| U1 | underdog, Lower, ltype regular (1.0x), side_status 1, special 0, not prediction | p_adj desc (`x2_daily_final`, pre_tip); ties name, prop, line; top 10. Forward rule R54 | random, seed md5(rule, date); 2-pick Standard $2 | 1Q/1H Points Lower in a 2-pick | builder: filter side_status/special/prediction, seed, caps |
| U2 | underdog, Lower, main line, m != 1, open, not prediction, not a U1 top-10 player | p_win - 0.5345/m > 0.03, desc (`x2_daily_final2`); top 10 | rank order 1-2, 3-4; $2 | 1Q/1H quotes, same as U1; multipliers above 1.17 in a 2-pick on these types; stake limits | builder: new set; screen: recompute value with the live m, require payout = 3.5 m1 m2 |
| F1 / F2 | Fliff Pick'em main lines, both sides, open | published ranking (HP + recalibration). Study table `x2_fs_picks` A_pub; daily equivalent = forward rules R40/R42 (strict price; top 10 / top 5) from `x2_daily_final` | random cross-game 2-picks; $10 | line survival after the one daily capture; stake limit. Daily rule vs A_pub identity not checked here (strict picks: F1 +60.0, F2 +30.3) | builder: emit R40/R42 slips |
| F3 | Fliff Lower, 1 < m < 1.5, open | p_under/(1 - p_push) - 1/m > 0 (function `x2_bv2_price`, layer D), desc; top 30; skip F2 players | rank order; $10 | **legs under 1.5 in a Pick'em 2-pick never seen**. Check first; if refused, drop F3 | builder: new set |
| S1 | Sleeper Lower, regular, open | strict-price HP ranking (`x2_fs_picks` A_pub_strict; forward FS Sleeper rules); top 10 | random; 2-pick Max $5 | multiplier at placement | builder: new set |
| P1-P4 | PrizePicks regular Lower, discounted out (DEFECT7 rule), special 0/3, side open; P1/P2 half-point | p_adj (`x2_daily_final`) | 4-Flex / 5-Flex $5 | adjusted_odds payout factor | builder: discount filter, half-point refill |
| P5 | PrizePicks regular, both sides, half-point, not discounted | mean of Sleeper and Fliff de-vigged probability of the side at the same line | 3-Power / 4-Flex $5 (one of the two) | adjusted_odds factor | **new daily anchor column** (not in the daily tables as far as checked) |
| B1 | Betr regular Lower, open, special 0 | p_adj, top 10 | 4-Flex $2 | which all-Less table applies | none until the table is confirmed |

## Checks, differences, limits
- Reproduced: UDALT7 variant exactly (206 slips, +24.7 to 12-22; study 210, +27.7 to 12-23). RISK7 U1 +12.3 / +10.3 / -0.1 by season against +12.0 / +10.6 / +0.5; pooled +6.1 against +6.5.
- Five slips checked by hand against `x2_legs` + `x2_settle_legs`: U1 12-01 Booker fantasy U40.75 W, Alexander-Walker 1Q pts U5.5 W: +5.00. U2 11-25 Mitchell 1H pts U11.5 (1.06) L, Coward 1Q reb U2.5 (0.77) L: -2. F2 12-15 Mitchell PRA U34.5 L, Henderson PRA U21.5 W: -10. P1 11-25 three wins, Castle 2PA U10.5 L: 4-Flex 1.5x, +2.50. B1 12-12 Curry 1H pts W, Edey 2PM L, Antetokounmpo fantasy W, Bitadze 2PA tie: 3-leg flex, stake back.
- Differences from earlier studies: common end 12-22; different games in every slip; 34% game cap per app and player caps across apps; U1 requires an open side; ungraded markets (status N) left out of the multiplier pool; U2 excludes U1 players; random pairings averaged (100 per single set, 30 per portfolio); no leg on a discounted or line <= 0 row.
- Variants run: 15 single-set rows x 3 cap settings, 14 recon/control rows x 2, 6 portfolios x 2. Portfolio membership was revised twice after seeing results. One coding error (P5 side flipped) was found against X2_ONLINE7 and fixed before these figures.
- Not done: p_adj for multiplier lines (not stored) and the udblend7 blend ranker were not rebuilt; live quotes, limits and line survival cannot be tested from stored data.
