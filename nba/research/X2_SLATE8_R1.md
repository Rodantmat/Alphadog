# X2 SLATE8 R1: rebuilt election slate and volume ladder (one loader, one payout basis, one cap rule)

Script `nba/research_x2_slate8.py` (imports slate7 unchanged). Aggregates go to `nba_research.x2_slate8_out` when the script runs on the research runner; that run has not happened yet (numbers here are from the local run on extracts, and the script's database-loading path is untested). Official settlement, period-combo legs read as coalesce(combo_status, status). Run 2026-12-26.

## 0. Short answer

- Elect **PREF** (owner-preference, 2-3 pick Power/Standard/Max and Flex-4 only): 26-27 backtest +30.2% [15,46], 10.2 slips and $54 a day, max DD $100, worst day -$59, bankroll $790. Honest expectation about +6% (0..+11).
- PREF needs one daily column that does not exist yet (the PrizePicks anchor). Until then **CORE+** is wireable: +28.5% [13,46], 7.3 slips, $40 a day, DD $112, honest about +7%.
- No portfolio reaches +45% from Nov 9 on the backtest. CORE, CORE+, PREF are above +30% to Nov 8 (19 days, wide intervals). No honest expectation is near either target.
- 25-30 slips a day is not recommended: V25/V30 fall to +19.0 / +13.7, DD $317-353, bankroll $2,700-3,045, and losing days do not fall (40-42% vs 37%).
- Only UV2, UV Flex-4 and the reference U1 (by the literal rule also P4 and B1s) can be judged on two seasons. Fliff, Sleeper and the PrizePicks anchor have 2026-27 only.
- 2026-27 has been read many times and the UV designs were chosen on data: every backtest figure here is optimistic.

Ungraded legs: 10 of 610 top-10 legs in the UV and P5 pools (12-11, no game log that day), 0 in the other sets; 213 distinct ungraded legs across all extracts. They are dropped before slips are built. Void treatment instead, 26-27: UV2 25.4 to 26.8, UVF4n 75.0 to 79.9, P5a 29.7 to 27.0, P5b 43.8 to 40.4, F2 31.0 to 27.7 (slips shift through backfill), UVF4r unchanged; V rungs move 0.1 or less.

Stakes: PP $5, Underdog $2, Fliff $10, Sleeper $5, Betr $2. Lose run = longest/2nd losing-day run. Drought = days without a winning slip, excluding/including one-game days.

## 1. Single sets: ROI % by period (today's tables; 'paid' = Underdog payout by date)
|set|24-25|25-26|26-27|to Nov 8|from Nov 9|26-27 H1|H2|pooled|paid 24-25/25-26/pooled|two-season rule|honest expectation %|
|-|-|-|-|-|-|-|-|-|-|-|-|
|UV 2-pick (UD $2)|+8.8|+9.6|+25.4|+29.2|+23.6|+37.9|+13.4|+11.5|-5.8/+1.0/+1.5|pass|+5 (0..+8)|
|UV Flex-4 rank|+27.8|+34.9|+64.5|+103.8|+46.1|+61.8|+67.5|+36.2|+16.3/+21.2/+25.4|pass|+10 (+5..+16)|
|UV Flex-4 random (alt.)|+15.5|+16.0|+75.0|+114.6|+56.4|+105.2|+43.0|+24.3|+6.4/+7.3/+16.6|pass|+10, same legs|
|U1 2-pick (reference)|-2.0|+9.6|+11.8|+4.0|+15.5|+2.3|+21.1|+5.0|-14.9/+0.8/-4.3|pass today; fails as paid|+2 today, -5 paid|
|Fliff top5 2-pick ($10)|-|-|+61.8|+103.9|+56.3|+43.3|+71.7|+61.8|-|one season|~0 derived; frozen +29 [-13,78]|
|Fliff top10 2-pick|-|-|+31.0|+33.0|+30.6|+18.7|+37.8|+31.0|-|one season|+8 (frozen +17 [-13,50])|
|Fliff top5 3-pick (ref)|-|-|+76.7|+184.6|+63.6|+30.7|+101.6|+76.7|-|one season|as F1|
|Fliff top10 3-pick (ref)|-|-|+46.0|+70.4|+42.2|+51.1|+42.9|+46.0|-|one season|as F2|
|Fliff fav Unders 2-pick|-|-|+25.4|+28.8|+24.3|+32.0|+20.8|+25.4|-|one season|+3..+8|
|Sleeper 2-pick ($5)|-|-|+8.8|+18.0|+6.2|+14.5|+4.6|+8.8|-|one season|0 (-20..+20)|
|PP 4-Flex half ($5)|-15.3|+4.3|+18.5|-15.6|+35.5|+4.4|+33.9|-2.0|-|fails 24-25|0|
|PP 5-Flex half|-3.7|+9.5|+21.2|-1.3|+32.8|+2.6|+40.6|+5.6|-|fails 24-25|0|
|PP 4-Flex whole|-11.4|+5.7|+25.5|-2.1|+38.8|+21.8|+29.5|+1.5|-|fails 24-25|0|
|PP 5-Flex whole|+6.6|+17.5|+0.6|-9.4|+4.2|-9.0|+7.9|+10.4|-|pass; not live lines|0|
|PP anchor 3-Power|-|-|+29.7|+11.3|+39.3|+9.9|+51.6|+29.7|-|one season|+4 (none out of sample)|
|PP anchor 4-Flex|-|-|+43.8|+31.2|+50.0|+22.2|+68.1|+43.8|-|one season|+4 (none out of sample)|
|Betr 4-Flex ($2)|-|-0.2|+0.2|-26.4|+6.4|+4.3|-2.8|-0.1|-|fails|none|
|Betr 4-Flex std table|-|+11.4|+12.1|-17.0|+18.8|+16.8|+8.6|+11.6|-|pass; table unread|none|

To Nov 8 is 6-19 days per set; its intervals are very wide.

## 2. Single sets: risk rows (2026-27; pooled where history exists; UD pooled also as paid)
|set|period|days|slips/d|$/d|ROI [95%]|maxDD $|lose run 1/2|lose days %|drought ex/in|worst day $|bankroll $|
|-|-|-|-|-|-|-|-|-|-|-|-|
|UV2|26-27|60|2.9|6|+25.4 [5,49]|30|5/3|45|4/14|-10|254|
|UV2|pooled|434|2.9|6|+11.5 [5,19]|70|7/6|46|6/31|-10|365|
|UV2|pooled paid|434|2.9|6|+1.5 [-5,8]|139|7/6|46|6/31|-10|555|
|UVF4r|26-27|47|1.5|3|+64.5 [-5,148]|13|4/4|62|5/14|-4|131|
|UVF4r|pooled|340|1.5|3|+36.2 [16,57]|60|15/9|61|16/49|-4|238|
|UVF4r|pooled paid|340|1.5|3|+25.4 [8,44]|68|15/9|61|22/49|-4|272|
|UVF4n|26-27|47|1.5|3|+75.0 [26,132]|21|6/4|54|7/14|-4|172|
|UVF4n|pooled|340|1.5|3|+24.3 [10,39]|56|11/8|60|23/54|-4|270|
|U1|26-27|60|3.0|6|+11.8 [-1,26]|26|4/4|46|3/14|-8|320|
|U1|pooled|434|2.8|6|+5.0 [-1,11]|97|8/6|48|7/31|-10|436|
|U1|pooled paid|434|2.8|6|-4.3 [-10,2]|221|8/6|48|7/31|-10|886|
|F1|26-27|47|1.8|18|+61.8 [30,94]|77|4/3|41|4/4|-20|733|
|F2|26-27|47|2.8|28|+31.0 [8,55]|117|4/3|42|3/4|-40|1312|
|F1x3|26-27|37|1.0|10|+76.7 [18,140]|103|9/6|77|12/12|-10|1567|
|F2x3|26-27|42|1.8|18|+46.0 [6,88]|152|7/5|68|8/8|-30|2749|
|F3|26-27|40|1.7|17|+25.4 [3,46]|31|3/3|35|5/5|-30|231|
|S1|26-27|53|2.9|15|+8.8 [-9,28]|78|5/4|50|4/4|-20|1229|
|P1|26-27|45|1.5|8|+18.5 [-13,53]|48|5/4|61|6/14|-10|660|
|P1|pooled|330|1.4|7|-2.0 [-12,9]|242|11/9|64|22/54|-10|969|
|P2|26-27|37|1.3|6|+21.2 [-13,59]|41|5/4|61|8/19|-10|644|
|P2|pooled|260|1.1|6|+5.6 [-10,23]|158|12/10|69|40/70|-10|694|
|P3|26-27|46|1.5|7|+25.5 [-8,64]|38|6/4|57|6/14|-10|490|
|P3|pooled|328|1.4|7|+1.5 [-9,13]|197|9/8|59|23/54|-10|788|
|P4|26-27|35|1.2|6|+0.6 [-37,46]|51|5/4|67|12/19|-10|846|
|P4|pooled|248|1.1|5|+10.4 [-7,29]|105|10/9|66|40/66|-10|630|
|P5a|26-27|54|1.8|9|+29.7 [-4,68]|91|7/5|65|8/8|-15|1080|
|P5b|26-27|44|1.6|8|+43.8 [3,90]|47|6/4|59|6/6|-10|450|
|B1r|26-27|40|1.5|3|+0.2 [-24,28]|21|5/4|58|10/23|-4|344|
|B1r|pooled|155|1.4|3|-0.1 [-14,15]|49|8/6|58|26/59|-4|326|
|B1s|26-27|40|1.5|3|+12.1 [-15,43]|18|5/4|58|10/23|-4|264|
|B1s|pooled|155|1.4|3|+11.6 [-4,28]|38|7/6|57|26/59|-4|252|


## 3. Portfolio composition

|port|exact composition|
|-|-|
|CORE|UV 2-pick (Underdog Lower top 10 by f2.1 value) + F2 (Fliff published top 10, 2-pick Max)|
|CORE+|CORE + F3 (Fliff favourite Unders 2-pick) + UV Flex-4 rank (max 2 slips/day)|
|PREF|CORE+ + P5a (PP anchor 3-Power) + P5b (PP anchor 4-Flex, may reuse a P5a leg once)|
|ALLPOS|PREF + S1 (Sleeper 2-pick)|
|V13|UV Flex-4; UV2, F2 (top 10), F3 with each leg up to 2 slips; P5a; P5b|
|V18|V13 with Fliff top 15|
|V25|V13 with Fliff top 20, + S1 with leg up to 2|
|V30|V25 with S1 top 20|

Left out of ALLPOS: U1 (reference, overlaps UV), F1 (inside F2), P1-P3 (negative 2024-25), P4 (whole lines not live), B1 (table unread). UV2 replaces U1/U2.

## 4. Portfolios: risk rows (main build: per-set 34% game cap, player once per app per set family)
|port|period|days|slips/d|$/d|ROI [95%]|maxDD $|lose run 1/2|lose days %|drought ex/in|worst day $|bankroll $|
|-|-|-|-|-|-|-|-|-|-|-|-|
|CORE|26-27|60|5.1|28|+29.7 [10,51]|114|4/3|43|2/14|-46|1027|
|CORE|pooled 3 seasons|434|3.2|9|+18.1 [8,28]|115|7/6|46|6/31|-46|653|
|CORE|pooled paid|434|3.2|9|+11.6 [2,22]|151|7/6|46|6/31|-46|768|
|CORE+|26-27|60|7.3|40|+28.5 [13,46]|112|4/3|40|2/14|-55|910|
|CORE+|pooled 3 seasons|434|4.5|12|+21.2 [12,30]|126|9/7|52|5/31|-55|646|
|CORE+|pooled paid|434|4.5|12|+14.6 [6,23]|157|8/7|51|5/31|-55|749|
|ALLPOS|26-27|60|12.7|67|+23.6 [11,37]|121|3/3|39|1/14|-71|958|
|ALLPOS|pooled 3 seasons|434|5.2|16|+20.1 [12,29]|131|9/7|52|5/31|-71|678|
|ALLPOS|pooled paid|434|5.2|16|+15.0 [7,24]|158|8/7|51|5/31|-71|771|
|PREF|26-27|60|10.2|54|+30.2 [15,46]|100|3/3|37|1/14|-59|790|
|PREF|pooled 3 seasons|434|4.9|14|+23.2 [14,33]|118|9/7|51|5/31|-59|600|
|PREF|pooled paid|434|4.9|14|+17.4 [8,27]|153|8/7|51|5/31|-59|699|
|V13|26-27|60|12.3|70|+29.0 [13,46]|141|3/3|38|1/14|-85|1146|
|V13|pooled 3 seasons|434|5.8|18|+22.2 [12,33]|145|9/7|51|5/31|-85|813|
|V13|pooled paid|434|5.8|18|+16.9 [7,27]|169|9/7|51|5/31|-85|925|
|V18|26-27|60|14.7|94|+24.5 [12,39]|192|4/3|39|1/14|-94|1610|
|V18|pooled 3 seasons|434|6.1|21|+20.5 [12,30]|192|9/7|51|5/31|-94|1047|
|V18|pooled paid|434|6.1|21|+16.1 [7,25]|200|9/7|51|5/31|-94|1147|
|V25|26-27|60|21.0|140|+19.0 [7,31]|317|4/3|40|1/14|-125|2700|
|V25|pooled 3 seasons|434|7.0|27|+17.6 [9,27]|317|9/7|51|5/31|-125|1525|
|V25|pooled paid|434|7.0|27|+14.1 [5,23]|317|9/7|51|5/31|-125|1637|
|V30|26-27|60|25.5|162|+13.7 [4,24]|353|4/3|42|1/14|-131|3045|
|V30|pooled 3 seasons|434|7.6|31|+13.8 [6,22]|353|9/7|51|5/31|-131|1622|
|V30|pooled paid|434|7.6|31|+10.7 [3,19]|354|9/7|51|5/31|-131|1756|

2024-25 and 2025-26 of a portfolio contain only its Underdog sets.

## 5. Portfolios: ROI % by period and by build variant
|port|24-25|25-26|26-27|to Nov 8|from Nov 9|H1|H2|24-25 / 25-26 paid|app-cap build 26-27 (slips/d, DD)|once+skip 26-27 (slips/d, DD)|honest expectation % (judgement)|
|-|-|-|-|-|-|-|-|-|-|-|-|
|CORE|+8.8|+9.6|+29.7|+31.4|+29.3|+23.4|+33.7|-5.8 / +1.0|+29.7 (5.1, 114)|+27.8 (4.9, 99)|+7 (0..+15)|
|CORE+|+14.1|+16.9|+28.5|+39.0|+25.7|+30.2|+27.2|+0.4 / +6.8|+31.5 (6.9, 107)|+24.9 (7.2, 104)|+7 (+1..+13)|
|ALLPOS|+14.1|+16.9|+23.6|+24.9|+23.2|+23.2|+24.0|+0.4 / +6.8|+24.6 (11.1, 107)|+17.2 (12.9, 129)|+5 (-1..+10)|
|PREF|+14.1|+16.9|+30.2|+31.4|+29.9|+28.8|+31.4|+0.4 / +6.8|+31.9 (8.6, 99)|+21.5 (10.4, 105)|+6 (0..+11)|
|V13|+13.4|+14.9|+29.0|+28.0|+29.3|+26.8|+30.6|-0.5 / +5.5|+26.8 (9.7, 184)|+21.6 (10.5, 105)|+6 (0..+12)|
|V18|+13.4|+14.9|+24.5|+11.8|+27.5|+13.2|+31.2|-0.5 / +5.5|+25.3 (12.0, 249)|+23.4 (11.6, 117)|+6 (0..+11)|
|V25|+13.4|+14.9|+19.0|+2.5|+23.2|+0.1|+31.0|-0.5 / +5.5|+19.9 (18.1, 333)|+17.0 (15.3, 153)|+4 (-1..+10)|
|V30|+13.4|+14.9|+13.7|+0.8|+17.1|-1.8|+23.8|-0.5 / +5.5|+13.8 (22.8, 421)|+13.7 (17.0, 179)|+4 (-2..+9)|

## 6. Per app inside each portfolio (2026-27): days, slips/d, $/d, ROI [95%], profit, maxDD, longest run
|port|app|days|slips/d|$/d|ROI [95%]|profit $|maxDD $|run|worst day $|
|-|-|-|-|-|-|-|-|-|-|
|CORE|fliff|47|2.8|28|+31.0 [8,55]|406|117|4|-40|
|CORE|underdog|60|2.9|6|+25.1 [4,48]|89|30|5|-10|
|CORE+|fliff|52|3.6|36|+26.7 [8,46]|506|118|4|-55|
|CORE+|underdog|60|4.1|8|+35.3 [4,72]|175|35|4|-13|
|PREF|fliff|52|3.6|36|+26.7 [8,46]|506|118|4|-55|
|PREF|underdog|60|4.1|8|+35.3 [4,72]|175|35|4|-13|
|PREF|prizepicks|54|3.2|16|+35.2 [1,73]|306|91|6|-25|
|ALLPOS|sleeper|53|2.9|14|+1.2 [-17,20]|9|92|5|-20|
|V13|fliff|52|5.3|53|+26.7 [4,51]|735|161|4|-83|
|V13|underdog|60|4.8|10|+31.8 [4,64]|184|45|5|-14|
|V13|prizepicks|54|3.3|16|+34.5 [2,70]|303|90|5|-25|
|V18|fliff|52|8.1|81|+22.6 [7,38]|954|196|5|-100|
|V18|underdog|60|4.7|9|+30.5 [4,62]|174|52|5|-15|
|V18|prizepicks|54|3.2|16|+29.9 [-3,65]|262|98|5|-25|
|V25|fliff|52|11.2|112|+21.5 [6,37]|1257|308|5|-127|
|V25|underdog|60|4.7|9|+29.8 [2,62]|167|56|5|-14|
|V25|sleeper|52|4.2|21|+4.0 [-16,25]|44|109|4|-36|
|V25|prizepicks|54|3.3|16|+14.4 [-13,45]|128|135|6|-25|
|V30|fliff|52|11.2|112|+21.5 [6,37]|1257|308|5|-127|
|V30|underdog|60|4.7|9|+29.8 [2,62]|167|56|5|-14|
|V30|sleeper|52|9.4|47|-6.3 [-18,6]|-153|251|6|-63|
|V30|prizepicks|54|3.3|16|+7.2 [-21,39]|64|153|6|-25|

ALLPOS rows other than Sleeper equal PREF's except PrizePicks (16/d, +30.0 [-1,65]).

## 7. Slips per set per day (2026-27; main build / app-cap build / set built alone)
|port|set: main / app-cap / alone|
|-|-|
|CORE|UV2 2.9/2.9/3.0; F2 2.8/2.8/2.8|
|CORE+|UV2 2.9/3.4/3.0; F2 2.8/3.1/2.8; F3 1.4/0.9/1.6; UVF4r 1.2/0.4/1.2|
|ALLPOS|UV2 2.9/3.4/3.0; F2 2.8/3.1/2.8; F3 1.4/0.9/1.6; UVF4r 1.2/0.4/1.2; P5a 1.7/1.6/1.6; P5b 1.2/0.1/1.2; S1 2.9/2.8/2.9|
|PREF|UV2 2.9/3.4/3.0; F2 2.8/3.1/2.8; F3 1.4/0.9/1.6; UVF4r 1.2/0.4/1.2; P5a 1.7/1.7/1.6; P5b 1.2/0.1/1.2|
|V13|UVF4r 1.2/1.2/1.2; UV2 3.6/1.5/4.9; F2 4.3/5.3/4.4; F3 1.7/1.6/2.1; P5a 1.7/1.7/1.6; P5b 1.2/0.0/1.2|
|V18|UVF4r 1.2/1.2/1.2; UV2 3.6/1.5/4.9; F15 7.6/8.4/7.6; F3 1.5/1.6/2.1; P5a 1.7/1.7/1.6; P5b 1.2/0.0/1.2|
|V25|UVF4r 1.2/1.2/1.2; UV2 3.5/1.4/4.9; F20 11.2/11.8/11.1; F3 1.4/1.5/2.1; P5a 1.7/1.7/1.6; P5b 1.2/0.0/1.2; S1 4.1/4.0/4.9|
|V30|UVF4r 1.2/1.2/1.2; UV2 3.5/1.4/4.9; F20 11.2/11.8/11.1; F3 1.4/1.5/2.1; P5a 1.7/1.7/1.6; P5b 1.2/0.0/1.2; S1 9.3/9.4/12.1|

## 8. Exposure (2026-27)
|port|max slips on one leg / player / game|worst day from one player $|from one game $|days an app has >34% on one game %|once+skip: leg/player/game, one-game loss $|
|-|-|-|-|-|-|
|CORE|2/2/10|-12|-48|0|1/1/2, -12|
|CORE+|2/2/10|-12|-48|36|1/1/4, -24|
|ALLPOS|2/2/15|-15|-66|40|1/1/7, -32|
|PREF|2/2/10|-15|-48|50|1/1/6, -29|
|V13|2/2/18|-20|-96|51|1/1/6, -30|
|V18|2/2/22|-20|-110|48|1/1/7, -40|
|V25|2/2/28|-20|-169|38|1/1/9, -52|
|V30|2/2/28|-20|-174|36|1/1/10, -55|

## 9. What each volume rung costs and buys (2026-27, main build)

|step|slips/d|ROI|max DD|bankroll|lose days|$ ROI x stake per day: backtest / honest|
|-|-|-|-|-|-|-|
|CORE|5.1|+29.7|$114|$1,027|43%|8 / 2|
|CORE+|7.3|+28.5|$112|$910|40%|11 / 3|
|PREF|10.2|+30.2|$100|$790|37%|16 / 3|
|V13|12.3|+29.0|$141|$1,146|38%|20 / 4|
|V18|14.7|+24.5|$192|$1,610|39%|23 / 5|
|V25|21.0|+19.0|$317|$2,700|40%|27 / 6|
|V30|25.5|+13.7|$353|$3,045|42%|22 / 6|

- V13 is the only rung that is nearly free: 2 more slips, about the same ROI, DD +$41, bankroll +$356. It buys no fewer losing days.
- From V18 the added volume is deeper Fliff and Sleeper legs: ROI, DD and bankroll all get worse, to Nov 8 is +11.8 / +2.5 / +0.8, and the longest losing run stays 3-4.
- No rung reduces losing days below PREF. Diversity across apps did that, not volume.

## 10. All structures (descriptive grid, 78 pool x structure cells; nothing was elected from it; no shuffle null run)

ROI % 26-27 (UD/PP/Betr: 24-25/25-26/26-27). Power or Max 2/3/4/5/6 ; Flex 2/3/4/5/6.

|pool|Power / Max / Perfect|Flex|
|-|-|-|
|UV10 (UD standard 2; flex 3-6), pooled / paid|2: +12 / +2|3: +4/-3, 4: +24/+16, 5: +10/+9, 6: +38/+37|
|ANH10 (PP anchor)|+6/+27/+49/+105/+111|-5/+9/+40/+71/+90|
|PPH10 (PP half), pooled|-10/-1/-3/+5/+42|-14/-9/-1/+7/+34|
|PPW10 (PP whole), pooled|-6/-1/+2/+12/+31|-11/-8/+1/+10/+29|
|FL_pub5|+60/+77/+41/-100 (5)|-|
|FL_pub10|+28/+44/+82/+63/+57|-|
|FF30 (fav Unders)|+25/+20/+94/+39/+4|-|
|SL_strict10|+7/+4/+10/+7/-11|3-6: -3/+14/+13/+18|
|BE10std (Betr), pooled|-3/+4/+14/-21/-43|-10/-6/+12/-4/-13|
|BE10 (Betr table used), pooled|-10/-4/+3/-29/-48|-17/-11/0/-17/-23|

High-pick cells rest on very few wins; they are not candidates. Underdog has no Power above 2.

## 11. What changed since the first slate (X2_SLATE7), ROI 26-27 / pooled

|item|slate7|slate8|why|
|-|-|-|-|
|U1|9.2 / 4.6 (paid -4.7)|11.8 / 5.0 (paid -4.3)|combo legs graded|
|U2|22.6|UV2 25.4 / 11.5 (paid +1.5)|replaced by UV|
|UV Flex-4|-|64.5 / 36.2 (paid 25.4)|new set|
|F1, F2, F3, S1|61.8, 31.0, 25.4, 8.8|same|reproduced|
|P1-P4, P5a, P5b|18.5, 21.2, 25.5, 0.6, 29.7, 43.8|same|reproduced|
|B1r / B1s|-2.0 / 9.5|+0.2 / 12.1|12-11 ungraded legs dropped|
|small portfolio|E6 24.0, 5.1/d|CORE 29.7, 5.1/d|UV for U sets|
|medium|E10 25.5, 8.3/d|PREF 30.2, 10.2/d|different sets|
|~15/d|E18 24.0, 14.7/d|V18 24.5, 14.7/d|different sets|
|~20/d|E23 19.3, 18.6/d; MAXPOS 20.2, 20.5/d|V25 19.0, 21.0/d|different sets|
|cap|one game cap per app, sets in order|game cap per set|the old rule starved later sets (P5b built on 6% of days)|

The per-set cap is my change to the wiring as tested. Its price: an app can have more than 34% of its slips on one game on 36-51% of days (section 8). The app-cap column in section 5 is the old rule; it drops P5b almost entirely.

## 12. Wiring sheet per set

Common: main lines; side open (side_status=1); special 0 (PP anchor and regular: 0 or 3); not prediction-market for Flex; pre_tip; defect not true; one player per app per set family; different games inside a slip; per set at most 34% of slips on one game when 3+ games. Random cross-game pairing unless stated.

|set|source and filter|rank|slips|
|-|-|-|-|
|UV2|x2_daily_final2 underdog, side U, ltype in regular/lower/higher (not *_alt)|p_win x mult, best leg per player, top 10|2-pick Standard $2|
|UVF4r|same pool|same|Flex-4, rank-adjacent, max 2/day, $2|
|F2|Fliff main lines both sides|tracker rule R40 (strict price, weekly recal), top 10|2-pick Max $10|
|F3|Fliff Lower, 1 < mult < 1.5|p_under/(1-p_push) - 1/mult > 0 (x2_bv2_price layer D), top 30, skip F2 players|2-pick $10|
|S1|Sleeper Lower regular|strict-price rank, top 10|2-pick $5|
|P5a/b|PP regular both sides, half-point|mean of Sleeper and Fliff de-vigged probability (**new daily column needed**)|3-Power / 4-Flex $5|
|P1/P2 (not elected)|PP regular Lower half-point, DEFECT7 discount rule|p_adj|4-/5-Flex|
|B1 (not elected)|Betr regular Lower|p_adj top 10|4-Flex $2|

Do not rank Fliff by x2_daily_final.score: on 2026-12-25 its top 10 shares only 7 legs with R40. All 10 R40 legs do exist in the daily table with the same multiplier. The study used the published ranking (A_pub); A_pub and its strict version share 75% of top-5 and 78% of top-10 legs, with similar ROI (F2 31.0 vs 30.3, F1 61.8 vs 60.0). The tracker's rule against the study ranking itself could not be checked: x2_fs_picks ends 12-22.

## 13. Read in the app before money

- Underdog: Flex-4 tiers (7.2 / 1.4 assumed; if the top is 6x, do not elect Flex-4); tier paid when a multiplier leg misses; per-leg multiplier in the builder equals the board; 1H/1Q combo legs allowed in Flex and 2-pick and how they settle; 2-pick pays 3.5 x m1 x m2.
- Fliff: legs under 1.5 accepted in a Pick'em 2-pick (F3 depends on it); stake limits; whether lines survive after the single daily capture.
- PrizePicks: payout for adjusted_odds legs (factor 1.00 assumed here) in 2/3-pick and Flex.
- Sleeper: multiplier at placement. Betr: the all-Less table.

## 14. Checks and limits

- Reproduced slate7 single sets exactly (F1, F2, F3, S1, P1-P4, P5a, P5b) and UDFLEX8's rank Flex-4 as paid (+16/+21). My period-log grades agree with combo_status on all overlapping rows.
- 5 slips hand-checked against x2_legs and x2_settle_legs (13 legs, all results and multipliers match): UV2 12-01 (+4.84), UV Flex-4 11-17 (3 of 4, one combo_status leg, +1.82), F2 12-15 (-10), F3 11-25 (-10), P5a 12-10 (+25).
- Variants: 20 single sets, 8 portfolios x 3 builds, 78 grid cells; rung compositions were revised once to hit the slip counts, after their ROI had been seen. Single sets use 100 pairing seeds, grid 30.
- Honest expectations are judgement from the attack reports (frozen, derived, multiplicity-corrected readings), stake-weighted for portfolios; they are not computed estimates.
- TRAIL8 was not re-read in detail for this build.
