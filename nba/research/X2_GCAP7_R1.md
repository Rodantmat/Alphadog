# X2 GCAP7 R1 - one game across apps: exposure caps on the election options

Date 2026-12-26. NBA. Script `nba/research_x2_gcap7.py` (base: research_x2_slate7.py), aggregates in `nba_research.x2_gcap7_out`. Options and stakes as in X2_SLATE7_R1. 2026-27 has been read many times before this study, this run tried 219 builds, and the rule below was chosen after seeing results. Treat every ROI as optimistic.

## Short answer

1. A cross-app "one game holds at most G% of the day's stake" cap ON TOP of the per-app 34% cap does not work. On 7+ game slates the as-wired sets already average 32% on the top game. On 2-3 game slates 2-leg slips cannot get below 2/games (67% on 3 games). G = 50/40/34/25 costs 0 to 8 ROI points. Within the 1-point ROI budget no G gives a material cut in worst day or drawdown beyond what the same rules give without it (exception: E14 G50 lowers the 3-season drawdown).
2. What does cut the worst day: a player in one slip per day across all apps (so each leg once). On E18, E23 and MAXPOS worst day goes -91/-102/-109 to -47/-56/-59 and drawdown 177/203/176 to 110/123/118 with no ROI loss. The price is volume: slips/day 14.7/18.6/20.5 to 8.8/11.0/12.7. Most of this gain is simply betting less (the same-stake control below shows it). On E6, E10, E14 it changes little.
3. Not entering on 1-2 game slates removes the one-game extreme (-40..-110 to -12..-67 across options). Worst day barely moves. Cost 0.1-1.5 ROI points, and in 2026-27 those 6 days of 60 were profitable ($71-197 as wired), so it is insurance that has a price.
4. The only other lever on dollar drawdown is a smaller stake.
5. Under concentration cannot be removed by any guard tested. Guards and Over legs are negative results.
6. No setting reaches the bar (>30% to 11-08, >45% from 11-09).

## Recommended wiring (builder order of operations)

Per day, apps in the order Fliff, Underdog, Sleeper, PrizePicks, Betr; sets in their listed order.
1. Skip the day if the slate has fewer than 3 games (optional, recommended; point 3).
2. Rank each set exactly as today. Set exclusions unchanged.
3. Before pairing, drop from the set every leg whose player is already in any slip today, any app, any set. Do not drop the slip.
4. Candidates = first n eligible legs (n = the set's current size). Reserve = eligible legs ranked up to 2n.
5. Pair as today (rank or random within the set), no shared player, team or game in a slip. Per app, a game is in at most max(1, floor(0.34 x app slips)) slips on 3+ game slates; recompute on the realised slip count.
6. When a rule blocks a partner or anchor, take the next reserve leg. Lose the slip only when no eligible leg exists.
7. No cross-app percent cap and no dollar cap per game. Set the stake size from the bankroll column.

| option | what changes | slips/d | $/d | 26-27 ROI % | max DD $ | worst day $ |
|-|-|-|-|-|-|-|
| E6 | 1, 3 (hardly binds) | 5.1 to 5.6 | 28 to 31 | 24.0 to 25.8 | 116 to 107 | -44 to -43 |
| E10 | 1, 3 | 8.3 to 9.0 | 41 to 46 | 25.5 to 28.5 | 107 to 97 | -49 to -46 |
| E14 | 1, 3 | 12.5 to 13.1 | 62 to 66 | 20.4 to 23.1 | 108 to 106 | -56 to -57 |
| E14 alt | 1, 3, plus G50 | 12.9 | 65 | 23.5 | 106 (3 seasons 133 vs 187) | -57 |
| E18 | 1, 3: becomes identical to E10 | 14.7 to 9.0 | 72 to 46 | 24.0 to 28.5 | 177 to 97 | -91 to -46 |
| E23 | 1, 3 | 18.6 to 11.2 | 92 to 57 | 19.3 to 23.3 | 203 to 105 | -102 to -53 |
| MAXPOS | 1, 3 | 20.5 to 13.1 | 101 to 66 | 20.2 to 23.1 | 176 to 106 | -109 to -57 |

ROI differences of a few points are inside the noise (95% intervals are about +/-15 points). The DD and worst-day cuts for E18/E23/MAXPOS are mechanical (fewer dollars); their profit falls too (E23 $1059 to $714).

## Concentration as wired, 2026-27, by slate size

Shares are % of the day's total stake on the most loaded item, mean / max. Losses are realised $ from the worst game, team, player of the day, mean / extreme. Days: 12 with 2-3 games, 12 with 4-6, 36 with 7+.

|option|slate|days|slips|stake $|game %|team %|player %|prop family %|Under %|lost to one game $|team $|player $|
|-|-|-|-|-|-|-|-|-|-|-|-|-|
|E6|2-3|12|4.2|24|100 / 100|86 / 100|59 / 100|79 / 100|99 / 100|-13 / -46|-10 / -42|-7 / -12|
|E6|4-6|12|3.8|21|49 / 50|49 / 50|45 / 50|79 / 100|96 / 100|-8 / -12|-7 / -12|-7 / -12|
|E6|7+|36|5.9|31|32 / 50|31 / 50|30 / 50|81 / 100|99 / 100|-9 / -12|-9 / -12|-8 / -12|
|E10|2-3|12|4.3|25|100 / 100|86 / 100|58 / 100|79 / 100|99 / 100|-12 / -46|-10 / -42|-7 / -12|
|E10|4-6|12|4.1|23|49 / 50|49 / 50|44 / 50|78 / 100|96 / 100|-9 / -12|-8 / -12|-8 / -12|
|E10|7+|36|11.0|53|32 / 41|29 / 39|21 / 33|72 / 100|99 / 100|-12 / -32|-11 / -24|-9 / -12|
|E14|2-3|12|6.6|36|99 / 100|76 / 100|40 / 100|66 / 100|94 / 100|-18 / -59|-14 / -52|-9 / -15|
|E14|4-6|12|7.4|39|54 / 63|47 / 63|33 / 53|63 / 100|92 / 100|-13 / -22|-11 / -20|-9 / -15|
|E14|7+|36|16.2|79|34 / 44|28 / 44|19 / 44|60 / 100|94 / 100|-17 / -37|-15 / -29|-11 / -15|
|E18|2-3|12|7.5|44|100 / 100|85 / 100|56 / 100|78 / 100|99 / 100|-21 / -90|-16 / -74|-10 / -20|
|E18|4-6|12|4.1|23|49 / 50|49 / 50|44 / 50|78 / 100|96 / 100|-9 / -14|-8 / -12|-8 / -12|
|E18|7+|36|20.6|97|32 / 40|29 / 35|18 / 33|69 / 100|99 / 100|-22 / -52|-19 / -48|-15 / -20|
|E23|2-3|12|10.7|60|99 / 100|74 / 100|45 / 100|68 / 100|98 / 100|-28 / -110|-19 / -77|-11 / -20|
|E23|4-6|12|6.3|34|48 / 50|46 / 50|36 / 50|61 / 94|97 / 100|-11 / -17|-10 / -17|-9 / -15|
|E23|7+|36|25.4|121|32 / 40|26 / 36|15 / 33|61 / 100|99 / 100|-24 / -58|-21 / -48|-15 / -20|
|MAXPOS|2-3|12|11.2|63|99 / 100|73 / 100|37 / 100|67 / 100|94 / 100|-29 / -110|-20 / -77|-11 / -20|
|MAXPOS|4-6|12|7.5|40|54 / 63|47 / 63|33 / 53|61 / 90|92 / 100|-13 / -22|-11 / -20|-9 / -15|
|MAXPOS|7+|36|28.0|134|33 / 44|26 / 44|14 / 44|59 / 100|95 / 100|-27 / -67|-23 / -50|-16 / -20|

Days with 1-2 games on their own (no game cap is applied on them in any setting):

|option|rules|days|slips|stake $|game %|player %|worst-game loss mean / extreme $|
|-|-|-|-|-|-|-|-|
|E6|as wired|6|6.7|39|100 / 100|28 / 33|-19 / -46|
|E6|player 1|6|6.7|39|100 / 100|25 / 33|-19 / -48|
|E10|as wired|6|6.7|39|100 / 100|28 / 33|-19 / -46|
|E10|player 1|6|6.7|39|100 / 100|24 / 33|-19 / -48|
|E14|as wired|6|9.5|53|100 / 100|26 / 33|-26 / -59|
|E14|player 1|6|9.2|51|100 / 100|19 / 33|-24 / -52|
|E18|as wired|6|13.2|78|100 / 100|25 / 33|-37 / -90|
|E18|player 1|6|6.7|39|100 / 100|24 / 33|-19 / -48|
|E23|as wired|6|18.7|106|100 / 100|19 / 33|-48 / -110|
|E23|player 1|6|9.2|51|100 / 100|19 / 33|-24 / -52|
|MAXPOS|as wired|6|18.7|106|100 / 100|19 / 33|-48 / -110|
|MAXPOS|player 1|6|9.2|51|100 / 100|19 / 33|-24 / -52|

Player and prop-family shares are across apps. The same prop family has no measurable same-day correlation (ICC 0.001; defense .02), and leg outcomes of different players are close to independent even in the same game (same team -0.008, other team +0.006; same player 0.53). So a family cap has no use, and the game risk is mostly a sizing risk, not a correlation risk.

## Risk table: as wired vs cap settings

"as wired (slate7)" reproduces the slate7 run exactly. G = game cap across apps (team = half of G), "player 1/2" = max slips per player across apps, leg once everywhere unless "leg twice". Cap floor on small slates: max(G, stake-weighted slip size / games). No G cap on 1-2 game days. Drought = longest stretch without a winning day excluding / including days off. Bankroll = for a 25% worst drawdown.

|option|setting|slips/d|$/d|26-27 ROI % [95%]|to 11-08 / from 11-09|profit $|max DD $|lose run 1/2|lose days %|drought excl/incl|worst day $|one game $ mean/worst|one player $|bankroll $|3-season ROI %|3-season max DD $|
|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|-|
|E6|as wired (slate7)|5.1|28|+24.0 [5,43]|24 / 24|399|116|5/3|46|2/14|-44|-40 / -46|-12|1142|+12.8|122|
|E6|no game cap, player 1|5.7|32|+26.8 [8,46]|10 / 30|510|115|5/4|46|2/14|-44|-41 / -48|-10|1112|+12.9|138|
|E6|no game cap, player 2|5.8|32|+26.5 [8,46]|9 / 30|506|116|5/4|47|2/14|-43|-40 / -46|-12|1099|+12.7|138|
|E6|G50, player 1|5.5|31|+26.7 [8,46]|11 / 30|501|119|5/4|46|2/14|-44|-41 / -48|-10|1140|+12.8|141|
|E6|G50, player 2|5.5|31|+26.1 [7,45]|11 / 29|492|122|5/4|47|2/14|-44|-40 / -46|-12|1159|+12.6|142|
|E6|G40, player 1|5.2|31|+27.5 [8,47]|10 / 32|507|117|5/4|46|2/14|-43|-41 / -48|-10|1104|+13.0|140|
|E6|G40, player 2|5.2|31|+27.5 [9,47]|12 / 31|507|116|5/4|46|2/14|-44|-40 / -46|-12|1097|+13.1|139|
|E6|G34, player 1|5.1|31|+27.8 [8,48]|10 / 32|509|117|5/4|46|2/14|-43|-41 / -48|-10|1094|+13.1|140|
|E6|G34, player 2|5.2|31|+27.9 [9,47]|12 / 32|511|115|5/4|46|2/14|-44|-40 / -46|-12|1083|+13.2|139|
|E6|G25, player 1|4.6|30|+29.1 [9,49]|11 / 33|516|115|5/4|46|2/14|-43|-41 / -48|-10|1068|+13.5|140|
|E6|G25, player 2|4.7|30|+28.9 [9,49]|13 / 32|513|114|5/4|46|2/14|-42|-40 / -46|-12|1066|+13.4|138|
|E6|**no game cap, player 1, skip 1-2 games**|5.6|31|+25.8 [6,45]|20 / 27|432|107|5/3|47|3/14|-43|-12 / -12|-10|1027|+12.1|131|
|E6|G50, player 1, skip 1-2 games|5.4|30|+25.7 [6,45]|21 / 27|423|110|5/3|47|3/14|-43|-12 / -12|-10|1054|+12.0|134|
|E10|as wired (slate7)|8.3|41|+25.5 [9,43]|23 / 26|629|107|4/3|41|1/14|-49|-40 / -46|-12|896|+15.6|117|
|E10|no game cap, player 1|8.8|45|+28.9 [13,46]|24 / 31|781|110|4/3|40|1/14|-47|-41 / -48|-10|965|+16.2|134|
|E10|no game cap, player 2|8.8|45|+29.1 [14,46]|26 / 30|791|114|4/3|40|1/14|-46|-40 / -44|-12|962|+16.4|135|
|E10|G50, player 1|8.3|43|+24.4 [10,40]|17 / 27|622|112|4/3|42|1/14|-48|-41 / -48|-10|1006|+13.5|136|
|E10|G50, player 2|8.4|43|+23.8 [10,39]|18 / 26|610|118|4/3|42|1/14|-48|-40 / -44|-12|1047|+13.2|140|
|E10|G40, player 1|8.0|41|+20.5 [6,36]|9 / 24|507|117|4/3|43|1/14|-50|-41 / -48|-10|1187|+11.3|141|
|E10|G40, player 2|8.2|41|+20.8 [7,37]|9 / 25|518|115|4/3|43|1/14|-51|-40 / -44|-12|1178|+11.5|140|
|E10|G34, player 1|7.5|40|+20.8 [5,38]|6 / 25|494|126|4/3|43|1/14|-62|-41 / -48|-10|1341|+11.3|145|
|E10|G34, player 2|7.5|40|+20.7 [5,37]|7 / 25|492|126|4/3|43|1/14|-58|-40 / -44|-12|1301|+11.2|144|
|E10|G25, player 1|6.6|37|+21.6 [5,39]|11 / 25|484|124|4/3|43|1/14|-53|-41 / -48|-10|1333|+11.4|144|
|E10|G25, player 2|6.7|38|+21.6 [5,40]|11 / 25|487|122|4/3|43|1/14|-58|-40 / -44|-12|1291|+11.4|141|
|E10|**no game cap, player 1, skip 1-2 games**|9.0|46|+28.5 [12,46]|30 / 28|704|97|3/3|41|3/14|-46|-24 / -32|-10|852|+16.0|124|
|E10|G50, player 1, skip 1-2 games|8.5|43|+23.5 [8,39]|23 / 24|545|100|4/3|42|3/14|-48|-24 / -32|-10|878|+13.0|127|
|E14|as wired (slate7)|12.5|62|+20.4 [9,33]|21 / 20|765|108|4/3|42|1/14|-56|-52 / -59|-15|874|+12.1|180|
|E14|no game cap, player 1|12.7|65|+23.4 [11,37]|20 / 24|909|118|4/3|41|1/13|-59|-47 / -52|-10|1031|+12.6|192|
|E14|no game cap, player 2|13.3|68|+23.6 [11,37]|19 / 25|960|116|4/3|42|1/14|-59|-53 / -59|-15|1007|+12.8|199|
|E14|G50, player 1|12.5|64|+23.8 [11,38]|21 / 25|914|118|4/3|42|1/14|-60|-47 / -52|-10|1022|+15.0|142|
|E14|G50, player 2|13.1|67|+23.0 [10,37]|19 / 24|921|123|4/3|41|1/14|-58|-53 / -59|-15|1095|+14.8|145|
|E14|G40, player 1|12.2|62|+20.8 [8,34]|15 / 23|768|125|4/3|43|1/14|-62|-47 / -52|-10|1098|+13.2|144|
|E14|G40, player 2|12.8|65|+19.5 [8,33]|13 / 22|754|126|4/3|43|1/14|-60|-53 / -59|-15|1125|+12.5|139|
|E14|G34, player 1|11.8|59|+20.8 [9,34]|16 / 23|737|124|4/3|41|1/14|-59|-47 / -52|-10|1126|+13.2|144|
|E14|G34, player 2|12.4|62|+19.2 [8,31]|15 / 21|718|130|4/3|40|1/14|-60|-53 / -59|-15|1178|+12.5|145|
|E14|G25, player 1|10.8|55|+20.7 [8,34]|15 / 23|683|122|4/3|42|1/14|-58|-47 / -52|-10|1075|+12.8|140|
|E14|G25, player 2|11.4|57|+15.7 [5,28]|9 / 18|539|140|4/3|43|1/14|-56|-53 / -59|-15|1443|+10.0|153|
|E14|**no game cap, player 1, skip 1-2 games**|13.1|66|+23.1 [10,37]|25 / 23|826|106|4/3|42|3/13|-57|-29 / -37|-10|909|+12.2|187|
|E14|G50, player 1, skip 1-2 games|12.9|65|+23.5 [10,38]|25 / 23|831|106|4/3|42|3/14|-57|-29 / -37|-10|907|+14.8|133|
|E18|as wired (slate7)|14.7|72|+24.0 [8,41]|16 / 27|1033|177|4/3|38|1/14|-91|-79 / -90|-20|1480|+15.7|178|
|E23|as wired (slate7)|18.6|92|+19.3 [5,34]|14 / 21|1059|203|4/3|38|1/14|-102|-96 / -110|-20|1762|+13.9|204|
|E23|no game cap, player 1|11.0|56|+23.6 [10,38]|19 / 25|797|123|4/3|41|1/14|-56|-47 / -52|-10|1061|+14.6|139|
|E23|no game cap, player 2|11.5|59|+22.0 [9,36]|20 / 22|775|128|4/3|41|1/14|-55|-53 / -59|-15|1047|+13.8|142|
|E23|G50, player 1|10.7|55|+23.6 [10,39]|20 / 25|783|128|4/3|40|1/14|-57|-47 / -52|-10|1110|+14.5|143|
|E23|G50, player 2|11.3|58|+22.3 [10,36]|22 / 22|775|129|4/3|40|1/14|-55|-53 / -59|-15|1038|+14.0|143|
|E23|G40, player 1|10.3|52|+19.4 [7,33]|13 / 21|604|130|4/3|42|1/14|-57|-47 / -52|-10|1202|+11.8|145|
|E23|G40, player 2|10.8|55|+16.9 [5,29]|16 / 17|553|141|4/3|42|1/14|-58|-53 / -59|-15|1294|+10.5|154|
|E23|G34, player 1|9.8|50|+16.8 [4,31]|8 / 19|502|144|4/3|43|1/14|-59|-47 / -52|-10|1469|+10.1|156|
|E23|G34, player 2|10.4|52|+14.8 [3,28]|8 / 17|463|137|4/3|42|1/14|-58|-53 / -59|-15|1448|+9.1|152|
|E23|G25, player 1|8.3|45|+19.1 [6,34]|9 / 22|518|136|5/4|42|1/14|-53|-47 / -52|-10|1353|+11.0|150|
|E23|G25, player 2|8.9|48|+15.4 [3,29]|6 / 18|442|135|4/3|44|1/14|-51|-53 / -59|-15|1419|+9.2|149|
|E23|**no game cap, player 1, skip 1-2 games**|11.2|57|+23.3 [9,38]|25 / 23|714|105|4/3|41|3/14|-53|-26 / -32|-10|869|+14.3|127|
|E23|G50, player 1, skip 1-2 games|10.9|56|+23.3 [9,39]|25 / 23|700|111|3/3|41|3/14|-54|-26 / -32|-10|950|+14.3|131|
|E23|no game cap, leg twice|20.7|105|+20.3 [7,35]|14 / 22|1282|210|4/3|40|1/14|-100|-92 / -102|-20|1938|+12.8|214|
|E23|G50, leg twice|20.5|104|+20.8 [8,35]|15 / 23|1303|210|4/3|40|1/14|-101|-92 / -102|-20|1925|+13.7|210|
|E23|G34, leg twice|18.6|94|+18.6 [6,33]|8 / 22|1054|211|4/3|40|1/14|-98|-92 / -102|-20|2001|+13.3|213|
|MAXPOS|as wired (slate7)|20.5|101|+20.2 [8,34]|15 / 22|1224|176|4/3|38|1/14|-109|-96 / -110|-20|1562|+14.8|179|
|MAXPOS|no game cap, player 1|12.7|65|+23.4 [11,37]|20 / 24|909|118|4/3|41|1/13|-59|-47 / -52|-10|1031|+15.2|137|
|MAXPOS|no game cap, player 2|13.3|68|+23.6 [11,37]|19 / 25|960|116|4/3|42|1/14|-59|-53 / -59|-15|1007|+15.6|138|
|MAXPOS|G50, player 1|12.4|64|+23.9 [11,38]|21 / 25|911|117|4/3|42|1/14|-60|-47 / -52|-10|1018|+15.4|136|
|MAXPOS|G50, player 2|13.1|67|+23.1 [10,37]|20 / 24|924|122|4/3|42|1/14|-58|-53 / -59|-15|1100|+15.2|141|
|MAXPOS|G40, player 1|12.1|61|+20.8 [8,34]|15 / 23|761|126|4/3|43|1/14|-62|-47 / -52|-10|1109|+13.3|144|
|MAXPOS|G40, player 2|12.7|64|+19.8 [8,33]|13 / 22|760|126|4/3|44|1/14|-60|-53 / -59|-15|1115|+12.9|136|
|MAXPOS|G34, player 1|11.5|58|+21.2 [9,34]|16 / 23|736|124|5/3|42|1/14|-59|-47 / -52|-10|1158|+13.3|144|
|MAXPOS|G34, player 2|12.1|61|+20.0 [8,32]|16 / 21|734|129|4/3|41|1/14|-60|-53 / -59|-15|1177|+12.9|145|
|MAXPOS|G25, player 1|10.3|53|+21.3 [9,34]|14 / 24|676|126|5/3|42|1/14|-58|-47 / -52|-10|1137|+13.0|141|
|MAXPOS|G25, player 2|10.8|55|+16.0 [4,29]|7 / 19|530|135|4/3|45|1/14|-55|-53 / -59|-14|1447|+10.0|149|
|MAXPOS|**no game cap, player 1, skip 1-2 games**|13.1|66|+23.1 [10,37]|25 / 23|826|106|4/3|42|3/13|-57|-29 / -37|-10|909|+15.0|129|
|MAXPOS|G50, player 1, skip 1-2 games|12.8|65|+23.6 [10,38]|25 / 23|828|106|4/3|43|3/14|-57|-29 / -37|-10|911|+15.3|129|
|MAXPOS|no game cap, leg twice|22.7|115|+21.4 [9,35]|16 / 23|1477|204|4/3|39|1/14|-106|-92 / -102|-20|1758|+13.8|210|
|MAXPOS|G50, leg twice|22.6|115|+21.5 [9,35]|16 / 23|1483|204|4/3|39|1/14|-105|-92 / -102|-20|1762|+14.6|207|
|MAXPOS|G34, leg twice|21.0|107|+22.1 [10,36]|11 / 25|1415|206|4/3|38|1/14|-100|-92 / -102|-20|1850|+16.1|207|
|E18|no game cap, leg twice|16.9|86|+24.3 [10,40]|16 / 27|1252|195|4/3|40|1/14|-96|-81 / -92|-20|1714|+14.0|200|
|E18|G50, leg twice|16.4|85|+25.1 [10,41]|16 / 28|1272|196|4/3|39|1/14|-96|-81 / -92|-20|1728|+15.1|197|
|E18|G34, leg twice|14.6|75|+24.5 [8,43]|1 / 31|1102|197|5/4|40|1/14|-95|-81 / -92|-20|1928|+16.1|199|

E18 with leg once is the E10 row. MAXPOS with leg once equals E14's picks (3-season figures differ because of the added sets).

## Underdog part alone, both payout bases

|option|setting|slips/d|26-27 ROI % [95%]|3-season ROI today payout|3-season ROI as paid|DD today / paid $|
|-|-|-|-|-|-|-|
|E6 (U1)|S7-as-wired|3.0|+10.1 [-3,23]|+4.7 [-2,11]|-4.6|93 / 222|
|E6 (U1)|P1 L1|3.2|+8.7 [-6,24]|+2.4 [-4,9]|-6.5|122 / 282|
|E6 (U1)|G50 P1 L1|3.2|+6.9 [-9,23]|+2.2 [-4,8]|-6.8|122 / 282|
|E6 (U1)|G34 P1 L1|3.0|+10.5 [-8,29]|+2.5 [-4,9]|-6.7|122 / 281|
|E10 (U1+U2)|S7-as-wired|5.2|+16.5 [1,33]|+6.7 [0,13]|-1.6|93 / 221|
|E10 (U1+U2)|P1 L1|5.3|+18.8 [4,35]|+5.1 [-1,12]|-3.0|122 / 282|
|E10 (U1+U2)|G50 P1 L1|5.2|+16.0 [-0,32]|+4.5 [-2,11]|-3.7|122 / 281|
|E10 (U1+U2)|G34 P1 L1|4.6|+10.9 [-4,25]|+3.2 [-3,10]|-5.2|122 / 281|
|E23 (U1+U2, leg twice as wired)|S7-as-wired|9.4|+19.1 [3,35]|+8.5 [2,16]|+0.4|116 / 306|
|E23 (U1+U2, leg twice as wired)|P1 L1|5.3|+18.8 [4,35]|+5.1 [-1,12]|-3.0|122 / 282|
|E23 (U1+U2, leg twice as wired)|G50 P1 L1|5.4|+15.1 [-0,31]|+4.4 [-2,11]|-3.8|122 / 281|
|E23 (U1+U2, leg twice as wired)|G34 P1 L1|5.0|+13.3 [-2,29]|+3.8 [-2,10]|-4.5|122 / 281|

On the Underdog part the caps cost ROI and lengthen drawdown. As-paid 3-season ROI is about zero or negative.

## Controls

"Random legs" = same structure and rules with random picks from the pool. The E23 random control is built with leg twice. "Scaled" = the as-wired portfolio shrunk to the same daily stake; a rule adds something only if it beats this.

|option|setting|26-27 ROI %|random legs, same rules|as-wired portfolio scaled to the same daily stake: ROI / max DD / worst day|this setting: max DD / worst day|
|-|-|-|-|-|-|
|E6|no cap P1 L1|+26.8|+17.2|+24.2 / 128 / -51|115 / -44|
|E6|G50 P2 L1|+26.1|+17.3|+24.6 / 127 / -51|122 / -44|
|E6|G34 P2 L1|+27.9|+18.6|+24.9 / 123 / -49|115 / -44|
|E6|no cap P1 L1 $10|+29.8|-|+24.2 / 113 / -45|118 / -42|
|E10|no cap P1 L1|+28.9|+14.7|+26.2 / 114 / -52|110 / -47|
|E10|G50 P2 L1|+23.8|+12.8|+24.8 / 112 / -50|118 / -48|
|E10|G34 P2 L1|+20.7|+11.7|+24.9 / 103 / -45|126 / -58|
|E10|no cap P1 L1 $10|+28.9|-|+26.2 / 81 / -39|116 / -42|
|E14|no cap P1 L1|+23.4|+4.5|+20.4 / 110 / -59|118 / -59|
|E14|G50 P2 L1|+23.0|+4.1|+20.6 / 114 / -62|123 / -58|
|E14|G34 P2 L1|+19.2|+3.9|+20.0 / 108 / -57|130 / -60|
|E14|no cap P1 L1 $10|+28.8|-|+20.8 / 66 / -44|118 / -48|
|E23|no cap P1 L1|+23.6|+9.4|+21.7 / 104 / -51|123 / -56|
|E23|G50 P2 L1|+22.3|+9.3|+21.5 / 109 / -55|129 / -55|
|E23|G34 P2 L1|+14.8|+8.5|+19.7 / 106 / -53|137 / -58|
|E23|no cap P1 L1 $10|+27.6|-|+21.7 / 74 / -41|117 / -48|
|MAXPOS|no cap P1 L1|+23.4|-|+21.5 / 101 / -56|118 / -59|
|MAXPOS|G50 P2 L1|+23.1|-|+21.7 / 105 / -59|122 / -58|
|MAXPOS|G34 P2 L1|+20.0|-|+20.5 / 103 / -57|129 / -60|
|MAXPOS|no cap P1 L1 $10|+28.8|-|+22.2 / 65 / -41|118 / -48|

Picks beat random by 6 to 19 points under every rule. Against the scaled control the player-1 rule has no real drawdown edge (E23 scaled 104 vs 123), and G34 is $22-31 worse than the control except on E6.

Flat dollar caps per game ($10/20/30/40, player 1): no drawdown gain over uncapped, extreme one-game loss unchanged (comes from uncapped 1-2 game days), $10 cuts to 4-5 slips/day. Rejected.

### One thing that did work, but is not a risk cut

Replacing the per-app 34% cap with the cross-app cap (instead of adding to it) gives more volume at better ROI per dollar. With G50, skip 1-2 game days: E6 7.9 slips, 27.9%, DD 98, worst -53, 3-season 15.9% / DD 107. E10 11.5 slips, 26.9%, DD 77, worst -54, 3-season 17.0% / 89. E14 20.2 slips, 22.4%, DD 98, worst -79, 3-season 17.0% / 101. Scaled controls at those stakes have DD 145-198. The worst single day is larger (more dollars out), so it fails the worst-day objective, and it was noticed after the fact. Worth a separate pre-registered test before wiring.

## Substitution

Substitutes come from median rank 6-7, p90 rank 11-14, max 20 (limit 2n; with no limit the deepest reached 33-61, with no gain). Substitute legs (rank beyond n) hit 50.9-55.4% against 57-59% for core legs. Under G caps, added legs hit 56.5-57.6% and the legs they replaced 57.4-62.7%. Every cap pays this hit-rate tax.

## Direction: the sets are about 95-99% Under by stake

Days with more than 70% of slips lost (days with 5+ slips), observed vs expected if slips were independent, 26-27: E6 26 vs 28, E10 18 vs 16, E14 29 vs 26, E18 18 vs 13, E23 20 vs 15, MAXPOS 27 vs 20 (%). 3-season: E6 34/37, E10 26/26, E14 39/37, E18 33/27, E23 33/27, MAXPOS 34/28. The excess is small and appears where a leg is used twice.

League Under hit rate by the slate's pre-game average total (484 days): top decile 54.2, top quintile 54.4, middle 55.1, bottom quintile 55.6 (%). Correlation with the pre-game line -0.08. The bad Under nights are nights where actual totals beat the line (worst 10% Under days: +3.6 points vs -0.07), with the same pre-game line (225.6 vs 226.0) and nearly the same pace (99.1 vs 99.7). That is not knowable before the games. On our bad days (E10, 26-27) line 225.7 vs 225.6 and pace 99.3 vs 98.8 against all days.

Guards tested, all negative:
- Half or skip stake when the slate average total is in the top decile or quintile: no DD or worst-day gain in 26-27; 2025-26 ROI falls (E10 9.7 to 5.9 skip decile, 3.3 skip quintile); E14 3-season 12.1 to 10.9 with higher DD.
- Skip bottom-quintile days: lower DD mainly from betting less, lower ROI.
- Mix in positive-value Underdog Overs: alone -18.1% [-56, 19] with 15 losing days in a row; U1+U2 17.4 to 11.9% with DD 28 to 35; E10 29.1 to 27.1%.

## Checks

- Settlement file byte-identical to the repo; baseline reproduces slate7 (E6 5.13 slips, ROI 24.0, DD 116; E23 18.63, 19.3, 203).
- Three 12-01 slips checked by hand against raw leg and settlement rows (U1 Antetokounmpo/Booker paid 3.5x; U1 Giddey/Eason lost; Fliff Giannis stocks/Brooks steals paid 4.25x): all match.
- Legs with no official grade (some first-half props) are voided, as in slate7.

## Limits

- 60 slate days in 2026-27 (6 with 1-2 games). Worst-day and drawdown figures rest on very few events; the extreme one-game loss is usually one night.
- The per-option rule was selected on the data shown. Pairing-order variants (round-robin across sets) looked better at some settings and worse at others and are treated as noise.
- Online search gave only generic advice (per-game cap, size correlated bets as one); nothing beyond what is tested here.
