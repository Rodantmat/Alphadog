# X2 BANDS8 R1: rank x prop x side x line class x app (f2.1 numbers)

Script `nba/research_x2_bands8.py` (run 51993768325, 2026-12-26). Paper only. 2,595,004 legs to 2026-12-23. 2026-27 has been read many times in this project: it is not untouched data.

## Bottom line
- No elected structure reaches the bar (>30% to Nov 8 and >45% from Nov 9). Among the other pre-registered structures, PP power 4 (+102 / +94) and UD flex 6 (+31 / +103) clear it on point estimates only: intervals reach -40% and -53%, 84-85% of days lose, and PP power 4 is -7% in H2.
- Surviving cells exist and beat random picking, but as flat legs their level out of sample is about break-even.
- Lists selected on the 2026-27 first half (Sleeper, Fliff) do not hold as leg pools in the second half.
- The elected 10-a-day portfolio is positive in all three seasons, but 26-27 to Nov 8 is negative and it has no cross-app game cap. It fails the exposure requirement and is not ready to wire.

## What was tested
- 620 cells (app, line class, prop or ALL, side). 8 rankers: baseline v2.2 (pbase), f2.1 p_win, f2.1 value (p_win - break-even), market (pmkt), p_adj, and value forms of baseline/market/p_adj (bval/mval/aval). 10 depths (1,2,3,5,8,10,15,20,30,all). 28,301 distinct cells x rankers x depths.
- One leg per player per cell-day. ROI is flat per leg at the leg's break-even.
- Dev = 2024-25 to 2026-01-31. Val = rest of 2025-26. A lists: dev n>=30 and val n>=20, both ROI>0. B lists (no history): both parts of the 2026-27 first half (to 11-06, 11-07..11-21) >0. H2 = from 11-22.
- Lists stored in `nba_research.x2_bands8_prereg` before scoring later data: A, B, w111, w321, w421, BAND at 19:06:36-19:06:45 UTC; ELECT, ELECT_WIDE at 19:07:55-56. Order is enforced by code (the loader holds all legs in memory). T2/T3/B2/B3/DER/BD lists are fixed filters in the committed script, not stored as rows.
- Tiers: T1/B1 = A/B. T2/B2 = ROI>=5% on both halves with n>=100/50 (B2: 40/30). T3 = T2 contiguous from depth 1. DER = positive in PP and UD main, applied to Sleeper/Fliff/Betr. BD1/BD2 = value-band lists. w = season-weighted.
- Tables: `x2_bands8_out` (matrix 2,042 rows, bands 363), `x2_bands8_res` (survivors, unions, slips, controls).

## Surviving cells with history (A list), top depth and ROI %
`*` = also passes T2. `@` = top depth of the ranker shown (best by worst half x sqrt n). k = rankers that keep the cell. CI is day-clustered 95%. UD `all`/`allmain` classes are unions of the rows below and are left out.

**prizepicks**

|class prop side|ranker@top|k|24-25|25-26|26-27 n|26-27 ROI [CI]|to 11-08 / from 11-09|
|-|-|-|-|-|-|-|-|
|demon ALL M *|bval@5|4|+3|+7|288|+5 [-7,+17]|+2/+6|
|demon threes_made M *|bval@1|3|+4|+13|55|+45 [+14,+76]|+71/+34|
|demon assists M |aval@1|2|+8|+1|58|-5 [-36,+28]|-36/+9|
|demon rebounds M |pbase@1|2|-2|+13|58|+8 [-18,+32]|-24/+22|
|main ALL L |pbase@20|2|-1|+3|1189|+2 [-2,+7]|+3/+2|
|main pra L |pwin@8|2|-1|+3|478|-4 [-11,+3]|-10/-1|
|main pts_reb L |pmkt@5|2|-4|+6|154|+10 [-10,+29]|+19/-3|
|main pts_ast L |pwin@3|1|+2|-0|177|-7 [-20,+7]|-9/-5|
|main threes_made L *|padj@3|2|-2|+7|173|-13 [-26,+1]|-4/-17|
|main stocks L *|padj@3|2|+5|+1|171|+11 [-4,+25]|+9/+11|
|main pra M |pmkt@1|1|+7|-6|30|-15 [-47,+19]|-19/-9|
|main pts_ast M |pwin@1|1|+1|+11|59|+11 [-14,+32]|+34/-0|

**underdog**

|class prop side|ranker@top|k|24-25|25-26|26-27 n|26-27 ROI [CI]|to 11-08 / from 11-09|
|-|-|-|-|-|-|-|-|
|alt rebounds L *|value@10|5|+5|+1|333|-1 [-13,+13]|-2/+0|
|alt threes_made L *|bval@8|3|+1|+2|344|-16 [-27,-5]|-21/-14|
|alt ALL L |mval@5|3|+5|-2|92|+4 [-17,+23]|+6/-10|
|alt reb_ast L *|value@2|7|+6|+9|77|+1 [-18,+20]|-7/+6|
|alt ALL M *|bval@2|3|+3|+6|120|-9 [-38,+22]|-20/-4|
|alt pts_ast L *|mval@2|1|+4|+1|23|+7 [-43,+57]|+7/-|
|alt threes_made M |aval@1|1|-0|+3|57|+64 [-12,+158]|+28/+81|
|alt rebounds M |pbase@1|2|-2|+8|57|+4 [-20,+31]|-8/+9|
|alt pts_reb L *|value@1|2|+9|+11|27|-15 [-52,+26]|+2/-30|
|main ALL L *|pwin@30|4|+1|+3|1617|-0 [-4,+4]|-3/+1|
|main pra L |pwin@15|2|+1|+2|681|-3 [-10,+4]|-6/-1|
|main pts_reb L |pmkt@5|2|+1|+4|74|+6 [-18,+29]|+0/+45|
|main threes_made L *|pwin@5|4|+3|+3|90|-3 [-24,+16]|+8/-8|
|main pts_ast L |pmkt@2|2|-1|+9|35|-4 [-38,+27]|+12/-100|
|main stocks L *|pwin@3|3|+4|+1|36|-2 [-34,+30]|-21/+21|
|main turnovers L *|pbase@2|2|+11|+9|0|no lines|-|
|main points L *|pbase@1|3|+7|+6|52|-3 [-27,+22]|-18/+4|
|main rebounds L |pwin@1|4|+9|+7|47|+23 [-3,+49]|+54/+6|
|main reb_ast L *|pwin@1|4|+4|+5|48|+21 [-7,+46]|+5/+28|
|main blocks L *|pmkt@5|4|+6|+9|2|-7 [-100,+87]|-7/-|
|main steals M |pbase@1|1|+5|-3|60|+15 [-8,+38]|-2/+23|

**betr**

|class prop side|ranker@top|k|24-25|25-26|26-27 n|26-27 ROI [CI]|to 11-08 / from 11-09|
|-|-|-|-|-|-|-|-|
|main ALL L |pwin@20|4|-|+2|1008|+4 [-0,+9]|+0/+6|
|main pts_ast L *|pmkt@5|3|-|+5|257|+7 [-3,+17]|+25/+1|
|main pra L |pmkt@5|2|-|+0|259|-3 [-14,+8]|+11/-7|
|main threes_made L *|pbase@5|4|-|+5|231|-16 [-26,-4]|-0/-20|
|main blocks L *|padj@5|4|-|+4|103|-8 [-29,+14]|-12/-7|
|main stocks L |pbase@5|3|-|+4|109|-10 [-25,+6]|+4/-15|
|main ALL M *|pbase@3|3|-|+6|138|+11 [-3,+25]|-1/+14|
|main steals L |padj@5|1|-|+1|112|-9 [-21,+4]|-1/-13|
|main rebounds L *|pbase@3|3|-|+3|151|-3 [-16,+11]|+2/-4|
|main rebounds M |padj@2|1|-|+2|95|-6 [-25,+12]|-9/-6|
|main points L |pmkt@1|1|-|+3|53|-1 [-25,+24]|+6/-2|
|main reb_ast L |pwin@1|3|-|+8|52|+1 [-23,+26]|+6/-0|
|main pts_ast M |pbase@1|1|-|+8|47|-15 [-41,+11]|+21/-27|
|main pra M |pbase@1|2|-|+2|50|-2 [-27,+22]|+21/-9|
|main steals M |pwin@1|2|-|+10|53|-18 [-41,+5]|-24/-16|
|main turnovers M |pwin@1|3|-|+7|26|-37 [-69,-3]|-17/-52|
|main pts_reb M |pbase@1|1|-|+0|49|-11 [-36,+15]|+6/-17|
|main assists L |pwin@1|1|-|+3|47|+24 [-0,+48]|+65/+11|

Cells by app (PP / UD incl. unions / Betr): 12 / 49 / 18; T2 4 / 30 / 5; positive 26-27 7 of 12 / 18 of 46 / 5 of 18; >30% to Nov 8 2 / 1 / 1; >45% from Nov 9 0 / 2 / 0; both 0 / 0 / 0.

## 2026-only cells (B list) still positive in H2 (n>=20), ROI % first half > H2
- Sleeper (9 of 24 testable): steals More aval@1 +8>+24; alt ALL More bval@1 +55>+19; double-double More bval@1 +38>+12; ALL Less value@2 +9>+8; reb_ast Less aval@5 +3>+7; rebounds More padj@1 +4>+6; fantasy Less value@3 +3>+4; steals Less pbase@5 +5>+4; blocks Less pbase@3 +16>+3.
- Fliff (2 of 16): steals Less aval@5 +8>+7; blocks Less padj@8 +8>+3.
- PP 2026-only classes and props (14 of 39): steals More +31>+21; FTA More +19>+19, Less +2>+12; FGA Less +10>+17; reb_ast Less +4>+8; stocks Less +12>+8; std rebounds More +10>+7; two-pointers made Less +7>+3; adj ALL Less pwin@15 +6>+3; adj blocks Less +29>+1.
- UD (4 of 22): mult threes More +25>+8; points 1Q Less padj@8 +9>+2.
- Betr (5 of 12): 3PA More +4>+6, Less +8>+5; FTA More +3>+5; points 1H More +19>+4; PRA 1H More +8>+0.

## Rank bands: pooled main, p_win, ROI % at ranks 1, 2, 3, 4-5, 6-8, 9-10, 11-15, 16-20, 21-30, 31+
- UD Less: dev +7 -1 +5 +5 +9 +2 0 -2 -0 -4; val +9 +1 +14 +3 -4 -1 +5 +9 +3 -3; 26-27 -0 -0 +13 0 +3 +3 +2 -4 -3 -3. Fades after about rank 15-20.
- PP Less: dev -3 -2 +8 -0 -2 -2 -4 -4 -4 -5; val +10 +12 +5 -2 -2 -5 +1 +9 -4 -5; 26-27 +24 -21 -2 +10 +3 -5 +10 +5 +2 -3. Noisy.
- UD More, PP More, Sleeper both sides, Fliff More: negative at most ranks. Fliff Less: about 0 to +5 to rank 8, then negative.

## Value bands (p_win - break-even, points), ROI % dev / val / 26-27 (n)
|cell|0 to 2|2 to 4|4 to 6|
|-|-|-|-|
|UD Less|+2.3/+2.1/-0.6 (4773/1025/552)|+7.1/+20.1/+12.4 (434/87/161)|+8/+24/-21 (76/12/38)|
|PP Less|+1.8/-2.2/+2.6 (1199/754/1047)|+6.5/+15.6/+7.9 (116/66/256)|-3/+4/-6 (15/7/75)|
|Betr Less|+10.2/0.0/+4.6 (310/1014/848)|-17/+0/+7 (33/118/235)|-9/-3/-5 (2/15/73)|
- Strongest repeatable band: UD and PP Less at 2 to 4 points. Above 4 samples are small and the sign flips.
- Negative value mostly loses. UD and PP More show no repeatable positive band. Sleeper and Fliff stay negative in most positive-value bands (26-27 only).

## Cell pools as flat legs, second half 2026-27 (ROI % [95%])
|pool|PP|UD|Betr|Sleeper|Fliff|
|-|-|-|-|-|-|
|T1|+1.0 [-5,+7]|-6.9 [-11,-3]|-6.7 [-12,-2]|-|-|
|T2|+8.3 [-5,+22]|-6.2 [-13,+1]|-5.2 [-17,+6]|-|-|
|B1|-3.0|-11.0|-3.8|-6.6|-5.0|
|B2|-2.3|-7.7|-5.4|-3.0|-2.9|
|DER|-|-|-6.1|-5.4|-2.5|
|BD2 (value)|+2.1 [-5,+9]|-0.3 [-11,+10]|-18.5|-|-|

## Season weighting (26-27 H1 : 25-26 : 24-25)
- 3:2:1 against equal weights adds 52 UD and 18 PP entries (of 1,482 and 794) and drops none. 4:2:1 adds 4 UD and 1 PP more. Betr, Sleeper, Fliff do not change.
- H2 pool ROI barely moves (PP -4.2 to -4.3, UD -9.7 to -9.8). All weighted lists lose in H2.

## Controls
- Random ranking through the A rule (20 repeats): 38 entries per ranking on average (max 51). Real: pbase 122, pwin 141, padj 100, pmkt 97; value forms 56-86 against 24 by chance. Entries are nested depths, so not independent. Distinct A cells: 85.
- B rule by chance: 106 (max 122). Real: pbase 182, pwin 175, padj 169, but pmkt 72 and mval 43 are below chance.
- Out of sample: random A survivors 17% positive, mean -9.0%. Real T1: PP 72% positive, +4.0%; UD 42%, -1.3%; Betr 39%, -3.3%.

## Slips, pre-registered configuration per app
Pool ranked by leg value; each leg once, player once, different games and teams, game <=34% per app-day; all available slips a day. PP, UD, Sleeper: T2 pool, f2.1 value. Fliff: T2, cell ROI. Betr: T1, cell ROI. Elected: UD 2 standard, Sleeper 3 max, Fliff 2 max, PP 3 power, Betr 4 dynamic. For Sleeper/Fliff only H2 is out of sample.

|structure|slips/day|26-27 ROI % [95%]|to 11-08|from 11-09|H2|max DD $|losing run 1st/2nd|% lose days|drought days|bankroll $|
|-|-|-|-|-|-|-|-|-|-|-|
|UD standard 2|12.7|+5 [-6,+17]|+1|+7|-2|101|6/5|46|1|1080|
|UD flex 3|4.7|-12 [-30,+8]|-10|-13|-16|81|10/6|65|3|1380|
|UD flex 4|2.2|+12 [-29,+58]|+12|+12|-13|47|7/5|55|3|518|
|UD flex 5|1.4|+41 [-32,+124]|+15|+51|-0|35|8/6|74|5|302|
|UD flex 6|1.2|+78 [-53,+242]|+31|+103|+117|38|15/8|85|15|368|
|PP flex 2|7.5|-13 [-20,-7]|-14|-13|-14|309|9/7|74|7|4527|
|PP power 2|7.5|-8 [-21,+5]|+1|-10|-12|244|7/7|66|7|3911|
|PP flex 3|3.1|-3 [-23,+19]|-26|+0|-11|79|3/3|52|14|1323|
|PP power 3|3.1|-11 [-49,+36]|-54|-4|-29|192|14/6|76|14|3092|
|PP flex 4|1.3|+37 [-29,+122]|+47|+34|-3|48|5/4|67|7|593|
|PP power 4|1.3|+96 [-40,+281]|+102|+94|-7|73|11/7|84|11|884|
|PP flex 5|1.3|+46 [-58,+246]|+336|-35|-41|93|6/5|71|9|1110|
|PP power 5|1.3|+68 [-100,+441]|+675|-100|-100|220|33/1|97|33|2600|
|PP flex 6|1.1|-50 [-77,-22]|-79|-41|-48|78|9/4|79|5|1095|
|PP power 6|1.1|-100 [-100,-100]|-100|-100|-100|155|28/0|100|28|1980|
|Sleeper max 2|7.1|-9 [-26,+8]|-|-9|-9|130|3/3|62|2|2007|
|Sleeper flex 3|2.5|-5 [-29,+20]|-|-5|-5|62|4/3|52|2|729|
|Sleeper max 3|2.5|+16 [-30,+65]|-|+16|+16|42|4/3|60|3|491|
|Sleeper flex 4|1.8|+10 [-47,+78]|-|+10|+10|67|9/3|67|3|743|
|Sleeper max 4|1.8|+11 [-100,+138]|-|+11|+11|130|15/2|86|15|1334|
|Sleeper flex 5|1.3|-3 [-66,+93]|-|-3|-3|59|8/4|74|7|747|
|Sleeper max 5|1.3|-10 [-100,+171]|-|-10|-10|115|18/0|95|18|1380|
|Sleeper flex 6|1.2|+76 [-72,+324]|-|+76|+76|56|7/6|78|7|692|
|Sleeper max 6|1.2|+82 [-100,+421]|-|+82|+82|95|17/0|94|17|1140|
|Fliff max 2|10.2|-0 [-18,+21]|-|-0|-0|198|7/2|48|1|3254|
|Fliff max 3|4.0|+4 [-36,+51]|-|+4|+4|164|6/3|68|3|1857|
|Fliff max 4|1.9|+44 [-80,+233]|-|+44|+44|164|5/5|76|5|1989|
|Fliff max 5|1.6|-13 [-100,+180]|-|-13|-13|250|16/1|94|16|3000|
|Fliff max 6|1.1|+106 [-100,+552]|-|+106|+106|160|15/1|94|15|1960|
|Betr dynamic 2|23.4|-18 [-22,-14]|-14|-19|-18|461|19/9|85|1|5890|
|Betr perfect 2|23.4|-13 [-21,-5]|-6|-15|-12|353|8/7|76|1|4676|
|Betr dynamic 3|9.9|-13 [-23,-3]|+2|-17|-16|152|5/4|65|3|1970|
|Betr perfect 3|9.9|+3 [-18,+24]|+42|-6|-2|118|7/7|65|3|1198|
|Betr dynamic 4|3.4|-6 [-42,+24]|+17|-17|-7|78|9/5|70|7|922|
|Betr perfect 4|3.4|+0 [-47,+41]|+27|-11|-1|88|14/10|82|14|1008|
|Betr dynamic 5|1.6|-15 [-60,+32]|-10|-17|+4|42|8/5|66|8|537|
|Betr perfect 5|1.6|-30 [-100,+54]|+33|-50|-31|77|29/4|92|29|904|
|Betr dynamic 6|1.2|-52 [-77,-21]|-51|-52|-31|48|14/4|76|21|634|
|Betr perfect 6|1.2|-79 [-100,-34]|-100|-71|-57|72|30/3|97|30|920|

UD standard 3+ is not listed (not allowed). Stakes: PP $5, UD $2, Sleeper $5, Fliff $10, Betr $2.

### In-sample history of the same pools (selection data, optimistic)
|structure|slips/day|24-25|25-26|all history (Sleeper: 26-27 first half)|max DD $|losing run|drought|% lose days|
|-|-|-|-|-|-|-|-|-|
|UD standard 2|9.3|+17 (paid +1)|+14 (paid +5)|+16 (paid +3)|76|7|7|40|
|UD flex 3|2.8|+6|+2|+4|38|9|9|50|
|UD flex 4|1.6|+34|+15|+25|43|11|5|59|
|UD flex 5|1.3|+20|+15|+17|58|13|12|66|
|UD flex 6|1.1|+14|+47|+31|72|13|13|78|
|PP flex 2|2.1|+5|-13|-4|361|10|12|65|
|PP power 2|2.1|+53|+3|+27|185|8|12|63|
|PP flex 3|1.2|+89|-8|+39|237|12|20|63|
|PP power 3|1.2|+122|+3|+60|284|33|33|86|
|PP flex 4|1.0|+32|-30|+1|338|25|25|77|
|PP power 4|1.0|+156|-22|+66|480|88|96|95|
|PP flex 5|1.0|+76|-53|+7|273|23|23|84|
|PP power 5|1.0|+219|-90|+55|461|89|89|96|
|PP flex 6|1.0|+427|-49|+160|102|11|11|81|
|PP power 6|1.0|+1058|-100|+408|205|41|41|96|
|Sleeper max 2|6.7|-|-|+24|46|4|1|34|
|Sleeper flex 3|2.4|-|-|+32|33|3|2|37|
|Sleeper max 3|2.4|-|-|+62|40|3|3|53|
|Sleeper flex 4|1.6|-|-|+55|26|5|3|50|
|Sleeper max 4|1.6|-|-|+77|35|5|5|71|
|Sleeper flex 5|1.2|-|-|+60|30|5|5|62|
|Sleeper max 5|1.2|-|-|+51|75|14|14|92|
|Sleeper flex 6|1.1|-|-|+133|36|8|8|64|
|Sleeper max 6|1.1|-|-|+119|65|12|12|91|

"paid" = UD 2-pick at 3x before 2026-02-20; the unmarked figure uses today's 3.5x.

### Random-leg control, 26-27 ROI % (3 repeats, main-line pool)
Elected pool vs random: UD 2 +5 vs -12; UD flex4 +12 vs -19; UD flex6 +78 vs -36; PP power2 -8 vs -22; PP power3 -11 vs -23; PP power4 +96 vs -44; Sleeper max3 +16 vs -33; Sleeper flex4 +10 vs -45; Fliff max2 -0 vs -13; Fliff max3 +4 vs -23; Betr dynamic4 -6 vs -25.

### Best results found afterwards (not evidence: picked from 3,310 configurations)
- UD 4 flex, top 1 a day (T1, f2.1 value): +380% (lower bound +31), to 11-08 863%, from 11-09 167%, max DD $22, losing run 9.
- UD 5 flex, top 1 (BD2): +277% (lower +29), 633% / 123%, max DD $19, losing run 6.
- PP 3 power, up to 5 (T1, cell ROI): 2.3/day, +60% (lower +7), 77% / 52%, max DD $70, losing run 7.
- Fliff 2 max, up to 3 (T2, cell ROI): 2.6/day, +52% (lower +12, H2 only), max DD $79, losing run 3.
Candidates to shadow from a fresh pre-registration, not to elect.

## Portfolio of the five elected structures (round robin, player in at most 2 slips)
|size|period|slips/day|stake/day $|ROI % [95%]|profit $|max DD $|losing run 1st/2nd|% lose days|drought|worst day $|bankroll $|
|-|-|-|-|-|-|-|-|-|-|-|-|
|10|24-25|7.7|19|+45 [+16,+77] paid +34|1535|87|9/6|62|3|-24|679|
|10|25-26|8.0|19|+15 [+1,+30] paid +9|552|142|11/5|54|6|-26|831|
|10|26-27|8.3|32|+30 [+8,+53]|589|109|5/4|51|1|-31|890|
|10|to 11-08|8.1|20|-15 [-43,+15]|-55|100|4/3|68|1|-26|2758|
|10|from 11-09|8.5|38|+41 [+15,+68]|644|109|5/3|43|1|-31|818|
|20|24-25|10.1|23|+40 [+17,+66] paid +28|1740|67|6/6|59|3|-24|552|
|20|25-26|11.5|26|+14 [+3,+25] paid +7|679|120|11/8|54|6|-32|798|
|20|26-27|14.0|55|+15 [-1,+30]|496|141|5/3|49|1|-64|1085|
|20|to 11-08|12.9|30|-11 [-35,+13]|-61|94|3/3|63|1|-34|2817|
|20|from 11-09|14.5|67|+20 [+2,+39]|557|141|5/2|43|1|-64|999|
|30|24-25|10.1|23|+40 [+17,+66] paid +28|1738|68|6/6|59|3|-24|552|
|30|25-26|11.7|27|+13 [+3,+25] paid +6|665|117|11/8|54|6|-32|805|
|30|26-27|17.1|71|+8 [-5,+23]|350|228|8/3|54|1|-120|1783|
|30|to 11-08|14.3|32|-8 [-30,+14]|-46|80|3/3|63|1|-34|2322|
|30|from 11-09|18.4|89|+11 [-4,+29]|396|228|8/2|50|1|-120|1842|

- "Wide" set (up to 3 structures per app), 10/20/30 slips: 24-25 +53/+43/+41; 25-26 +9/+11/+10; 26-27 +9/+10/+8; to 11-08 -25/-12/-7; from 11-09 +19/+16/+11; 26-27 max DD $304/$287/$380.
- Elected, all available (about 22 slips/day; 31 in H2): 26-27 +1%, H2 -3%, max DD $361.
- Before 11-22, 26-27 days hold only PP, UD and Betr slips. History rows hold only PP, UD, Betr and are in-sample.
- EXPOSURE FAILURE: on average the most used game is in 54-64% of a day's elected slips (55-69% wide), up to 10 of 10 and 19 of 20 or 30. No cross-app game, prop or direction cap was applied.
- 10 slips is the best of the four sizes; choosing it is after the fact.

## Exact definition (if shadowed)
Pool per app = legs inside any T2 entry (app, class, prop, side, ranker, top depth): prereg list `A_dev_val` (`B_2026_first_half` for Sleeper/Fliff) filtered by the T2/B2 rule, ranked one leg per player per cell-day. Order by f2.1 p_win - break-even (Fliff: cell ROI). Compose greedily: each leg once, different games and teams, a game in <=34% of that app's slips. Sleeper/Fliff pools rest on 2026-27 alone.

## Spot check
Three stored PP slips of 2026-11-20 checked against raw legs: statuses, p_win and break-even match; legs are in different games. The 2-flex with one hit returned 0.5; both power slips returned 0. None won. The flex payout for two demon legs comes from the settlement module, not verified in the app.

## Limits and not done
- 2026-27 read many times. PP goblin/demon multipliers are partly modelled. PP adjusted_odds legs are priced at 1.00 and are most 2026-27 PP regular lines.
- Market price is missing from 11-22 on PP, UD and Sleeper, so market rankers cannot be tested in H2 there.
- No history of which legs were playable.
- Matrix holds cells with >=200 settled legs; intervals stored for 2024-26 pooled and 2026-27, not per season. Value forms only where break-even varies.
- Cross-app game cap not applied (needs a new run).
- One earlier run stopped on a database statement timeout while loading, before any computation; the loader was split into indexed queries.
