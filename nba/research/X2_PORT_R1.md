# X2 PORT R1: slip portfolios, number of slips against ROI (NBA)

Script `nba/research_x2_port.py`. Dev run 51647295528, out-of-sample run 51654135754 (commit ba5c65ba). Full detail is in `nba_research.x2_port_out` (step='oos').

## Answers

a. **Best at 25-30 slips a day (PrizePicks / Underdog / Betr only): opt30** = Underdog 2-pick Standard, top 20 legs, each leg up to 3 times (about 25 slips) + Betr 5-pick Perfect, top 20 (about 4). Validation +0.6% [-8.3, +9.8] at 28 a day; 2026-27 +3.2% [-7.5, +13.8] at 30 a day. **Not reliably positive.** With Sleeper and Fliff added (five_apps) 2026-27 shows +16.6% [+6.8, +27.0] at 30 a day, but that exists for 2026-27 only, rests mostly on Fliff, and is partly in-sample (below).

b. **No PrizePicks / Underdog / Betr portfolio has an interval above zero in validation or in 2026-27 at any slip count.** In 2025-26 full some do, up to about 10 a day (that period includes the development months used to choose them). Only Fliff has it in 2026-27: from about 1 to 10 two-pick slips a day (also 19), not at 15 or 27.

c. **Exposure caps mostly change the number of slips and the dollar drawdown, not ROI.** One exception: allowing 2 legs from the same game in a slip lowers ROI (same-game payout cuts are assumed here).

d. **Best structures:** Underdog 2-pick Standard and 4-pick Flex (positive in all five periods, not significant out of sample); Fliff Max 2/3 (2026-27 only); Sleeper Max (unproven). **Losing:** every 2- and 3-pick Flex on PrizePicks and Betr, PrizePicks 2-pick Power, and every Betr structure in validation and 2026-27 (except Flex 6 in one half-point cut). PrizePicks 4-6 picks swing between periods.

e. **What survives all three seasons:** only Underdog-heavy sets stay at or above zero, and they are small. Underdog Std 2 top 20: +1.7 / +6.6 / +5.1 (2024-25 / 2025-26 / 2026-27). Flex 4: +2.7 / +14.9 / +12.3. opt30: +2.6 / +6.7 / +3.2. No interval in 2024-25 or 2026-27 is above zero. Development results of +13% to +34% mostly did not repeat.

**Plain reading: more slips reduce dependence on a few slips but do not create edge. Past the top 15-20 legs a day the added legs are worse, and ROI falls.**

## Method

**Leg pools** (per app and game day; one leg per player; rank <= N; N = 3,5,8,10,15,20,30,40,60, all above break-even). Source `x2_legs`; playable not false; no promos.

| pool | rows | ranked by | break-even |
|---|---|---|---|
| PrizePicks A (default) | side U, not is_alt, line_type not goblin/demon, half-point `line` | x2_base2 P(Under, no tie) | .542 |
| PrizePicks B | as A, whole lines allowed | same | .542 |
| PrizePicks C | B's top N, whole lines then dropped, no refill | same | .542 |
| Underdog | side U, line_type='regular' | same | .5345 |
| Betr | side U, not is_alt | same | .5425 |
| *_h (UD, Betr) | half-point lines only | same | as above |
| *(tie) | whole allowed, ranked by (1-P(tie))q + P(tie)c | P(tie) from base2 at L-.5 and L+.5 | c = BE x M2/M3 |
| Sleeper, Fliff | both sides, pick'em, 2026-10-20..12-22 | p_r1 x mult - 1 (weekly refit on earlier dates) | 1/mult |

**Settlement:** official statuses from `x2_settle_legs` (void, tie, DNP removed). All pool legs matched a status row and none changed result. Vector payouts matched `slip_payout` / `settle_slip` on samples at run start. Power and Flex shrink by the app's rule; Fliff 2-pick with one void pays a winning survivor.

**Grouping:** every figure is the **average over 60 random groupings** (30 in the grids), which is also the random-assignment control. Intervals are day-clustered bootstrap 95%. Stakes: PP $5, UD $2, Fliff $10, Sleeper $5, Betr $2.

**Periods:** 24-25; dev = 2025-26 to 01-31; VAL = 2025-26 Feb-June; 25-26 = the full season (includes dev); 26-27 = 10-20 to 12-22. Betr starts 2025-11-23. Sleeper and Fliff are 2026-27 only.

**Pre-registration:** 30 portfolios chosen on development only, written into the FROZEN block of the script and pushed (ba5c65ba) before the single out-of-sample run. They are in the script, not this doc, because of the three-push limit.

Codes: u = max uses of a leg (also max slips per player per app); G = legs per game per slip; T = legs per team per slip; S = max slips touching one game.

## Pre-registered portfolios

| name | components |
|---|---|
| opt5 | UD Std2 top5 u1G2 + BE Perfect5 top20 u1G2 |
| opt10 | UD Std2 top5 u3 T2 S8 + BE Perfect5 top20 u3 S8 |
| opt15 | UD Flex4 top20 u3 T2 S8 + BE Perfect5 top20 u3 |
| opt20 | UD Std2 top20 u2 S8 + BE Perfect5 top20 u3 S8 |
| opt25 | UD Std2 top20 u3 T2 S8 + BE Perfect5 top20 u3 |
| opt30 | UD Std2 top20 u3 G2 T2 + BE Perfect5 top20 u3 S8 |
| opt40 | PP Flex6 top30 + UD Std2 top20 u3 G2 T2 + BE Perfect3 top20 u2 G2 |
| ladderA5..40 | PP Flex4 + UD Flex4 + BE Perfect3, pools widened (u1) |
| ladderB5..40 | 2-pick on PP, UD, Betr, pools widened (u1) |
| best_prizepicks | PP Flex5 top30 u2 T2 S3 |
| best_underdog | UD Std2 top5 S8 |
| best_betr | BE Perfect5 top20 u2 T2 S3 |
| best_combined | the three "best_" together |
| five_apps | opt20 + SL Max2 top10 + FL Max2 top10 |
| SL/FL max2, max3 top10 | chosen a priori (no development data) |

### ROI % [95% interval] and slips a day (PrizePicks = A, half-point)

| name | 24-25 | dev | VAL | 25-26 | 26-27 |
|---|---|---|---|---|---|
|opt5|+4.7 [-7.5,+18.1] 2|+27.9 [+4.4,+52.5] 5|-2.8 [-18.1,+12.5] 4|+11.4 [-3.3,+25.6] 4|-0.7 [-18.9,+18.5] 5|
|opt10|+2.9 [-9.8,+17.6] 5|+32.3 [+8.7,+58.9] 11|+1.3 [-17.8,+22.5] 8|+17.0 [+1.3,+33.6] 10|-5.7 [-23.3,+13.1] 11|
|opt15|+4.0 [-8.2,+16.6] 7|+26.6 [+1.9,+52.7] 15|-1.8 [-21.7,+22.2] 9|+13.9 [-3.2,+31.9] 12|+6.2 [-13.0,+26.7] 14|
|opt20|+2.1 [-4.4,+8.5] 13|+15.8 [+2.1,+29.8] 22|-0.1 [-11.0,+13.1] 15|+8.4 [-0.9,+18.4] 18|+2.4 [-8.2,+14.2] 21|
|opt25|+3.0 [-3.6,+10.1] 15|+15.2 [+0.7,+30.9] 25|+0.5 [-10.8,+13.9] 17|+8.5 [-0.9,+18.4] 21|+4.8 [-7.2,+17.2] 24|
|opt30|+2.6 [-3.1,+8.5] 25|+13.2 [+1.6,+26.3] 31|+0.6 [-8.3,+9.8] 28|+6.7 [-0.4,+14.6] 30|+3.2 [-7.5,+13.8] 30|
|opt40|+1.6 [-4.7,+8.6] 27|+13.8 [+1.9,+26.3] 39|-1.3 [-8.7,+6.2] 35|+6.0 [-1.1,+13.2] 36|+1.8 [-7.0,+10.3] 38|
|ladderA5|-25.3 [-38.2,-10.2] 1|+24.8 [-8.2,+61.6] 2|-5.7 [-33.2,+24.5] 1|+13.0 [-9.5,+37.6] 2|-12.0 [-34.0,+13.4] 2|
|ladderA10|-8.1 [-18.3,+2.9] 3|+17.4 [-2.6,+38.3] 7|-2.3 [-16.5,+13.0] 4|+9.3 [-3.5,+23.4] 5|-2.9 [-17.5,+12.3] 6|
|ladderA15|-8.6 [-17.2,+0.3] 5|+12.7 [-3.0,+28.9] 10|-1.8 [-13.1,+10.3] 7|+6.4 [-3.9,+17.4] 8|-4.8 [-16.6,+7.2] 10|
|ladderA20|-6.1 [-12.7,+1.7] 9|+9.3 [-2.9,+21.8] 16|-6.7 [-16.3,+2.8] 11|+2.3 [-5.6,+10.9] 13|-4.2 [-12.8,+4.5] 15|
|ladderA25|-6.2 [-11.8,-0.6] 13|+2.9 [-6.5,+13.3] 25|-9.4 [-16.9,-1.7] 16|-2.5 [-9.2,+4.0] 20|-2.5 [-11.1,+6.1] 23|
|ladderA30|-6.2 [-11.7,-0.4] 13|+2.9 [-7.2,+12.9] 25|-9.4 [-16.9,-1.0] 16|-2.5 [-9.0,+4.3] 20|-2.5 [-11.3,+6.2] 23|
|ladderA40|-8.8 [-13.0,-4.4] 20|-1.8 [-9.2,+5.1] 37|-8.0 [-14.2,-1.3] 25|-4.5 [-9.3,+0.4] 30|-4.4 [-11.8,+3.1] 33|
|ladderB5|-13.7 [-23.3,-3.1] 3|+12.7 [-3.8,+29.6] 5|+2.6 [-13.4,+19.4] 4|+7.8 [-4.1,+19.3] 5|-10.3 [-22.1,+1.4] 5|
|ladderB10|-14.4 [-22.0,-6.8] 6|+7.0 [-5.8,+19.6] 10|-2.2 [-13.6,+9.5] 8|+2.5 [-6.4,+11.3] 9|-8.2 [-16.8,+0.5] 11|
|ladderB15|-12.9 [-19.6,-6.5] 8|+5.0 [-6.3,+17.0] 13|-5.2 [-15.2,+4.3] 11|+0.0 [-7.3,+8.0] 12|-9.3 [-16.5,-1.5] 14|
|ladderB20|-11.2 [-16.4,-5.5] 12|+0.8 [-7.3,+9.4] 20|-6.2 [-13.5,+1.1] 16|-2.7 [-8.3,+2.8] 18|-8.5 [-16.1,-1.1] 20|
|ladderB25|-10.0 [-14.8,-5.1] 17|-0.8 [-8.0,+6.9] 29|-6.7 [-12.8,-0.2] 23|-3.7 [-8.7,+1.3] 26|-8.8 [-15.3,-2.2] 28|
|ladderB30|-10.0 [-14.6,-5.0] 17|-0.8 [-8.3,+7.2] 29|-6.7 [-12.8,-0.8] 23|-3.7 [-8.6,+1.4] 26|-8.8 [-15.2,-1.9] 28|
|ladderB40|-8.8 [-12.6,-5.0] 25|-3.8 [-9.9,+2.1] 44|-11.5 [-16.2,-6.5] 36|-7.6 [-11.5,-3.8] 39|-8.8 [-13.5,-4.1] 43|
|best_prizepicks|-6.6 [-17.1,+4.4] 2|+20.5 [+0.9,+41.4] 3|-1.5 [-18.3,+17.8] 2|+11.5 [-1.5,+26.2] 2|+1.9 [-13.9,+18.4] 3|
|best_underdog|+3.5 [-10.1,+17.4] 2|+34.1 [+13.4,+56.3] 2|+11.6 [-7.2,+31.5] 1|+23.3 [+8.7,+38.1] 2|-4.6 [-25.4,+18.7] 2|
|best_betr|-|+22.7 [-10.9,+61.6] 3|-18.9 [-49.4,+21.4] 2|+1.2 [-22.0,+29.6] 2|-2.6 [-37.5,+36.0] 2|
|best_combined|-4.6 [-13.3,+5.2] 4|+23.0 [+4.9,+42.9] 7|-2.7 [-18.1,+14.1] 5|+11.7 [-0.1,+24.7] 6|+0.0 [-14.8,+15.6] 7|
|five_apps|+2.1 [-4.1,+8.6] 13|+15.8 [+1.9,+30.6] 22|-0.1 [-11.6,+12.9] 15|+8.4 [-0.9,+18.4] 18|+16.6 [+6.8,+27.0] 30|
|SL_max2_top10|-|-|-|-|+11.6 [-4.5,+29.3] 5|
|SL_max3_top10|-|-|-|-|+26.7 [-4.6,+62.1] 2|
|FL_max2_top10|-|-|-|-|+35.2 [+13.2,+58.9] 5|
|FL_max3_top10|-|-|-|-|+50.4 [+8.5,+97.0] 2|

2024-25 has no Betr, so opt* there is Underdog only (plus PP in opt40).

## Risk detail

Streak = longest run of losing days. Drought = days, as defined in the script. dd = max drawdown $ / in stakes.

| name | period | slips/d | legs/players/games per d | staked $ | profit $ | ROI | losing days % | streak | dd | drought |
|---|---|---|---|---|---|---|---|---|---|---|
|opt10|VAL|8.2|16/14/5.2|1825|24|+1.3|61|7|192/96|59|
|opt10|26-27|11.0|16/14/5.5|1250|-71|-5.7|60|7|187/93|44|
|opt20|VAL|15.4|30/22/5.5|3415|-2|-0.1|59|7|284/142|68|
|opt20|26-27|21.0|30/25/6.6|2444|59|+2.4|55|5|151/76|32|
|opt30|24-25|25.4|20/20/5.1|10812|282|+2.6|53|7|337/169|142|
|opt30|VAL|28.4|28/21/4.7|6312|38|+0.6|58|7|324/162|85|
|opt30|25-26|29.6|29/22/5.4|12188|816|+6.7|55|7|329/164|87|
|opt30|26-27|29.6|31/25/6.6|3483|110|+3.2|54|5|157/78|27|
|opt40|VAL|34.8|43/25/4.9|8133|-102|-1.3|58|7|496/235|99|
|opt40|26-27|37.5|49/32/7.0|4722|83|+1.8|56|5|209/96|34|
|best_prizepicks|VAL|1.9|18/18/7.5|1026|-16|-1.5|69|9|163/33|43|
|best_prizepicks|26-27|2.9|19/19/8.1|870|17|+1.9|67|7|105/21|25|
|best_underdog|VAL|1.4|4/4/2.7|321|37|+11.6|51|7|29/15|35|
|best_underdog|26-27|1.8|4/4/2.8|213|-10|-4.6|58|6|38/19|40|
|best_betr|VAL|1.6|14/14/6.8|364|-69|-18.9|83|16|142/71|48|
|best_betr|26-27|2.4|15/15/7.4|251|-6|-2.6|77|9|77/38|24|
|best_combined|VAL|5.0|23/17/5.6|1710|-47|-2.7|62|7|230/74|66|
|best_combined|26-27|7.0|26/20/6.6|1334|0|+0.0|60|7|142/43|35|
|five_apps|26-27|30.4|46/31/6.9|5913|983|+16.6|39|4|133/38|8|
|SL_max2|26-27|4.7|9/9/5.0|1260|146|+11.6|48|5|98/20|22|
|FL_max2|26-27|4.7|9/9/4.8|2208|777|+35.2|39|3|110/11|7|
|ladderA30|VAL|16.4|86/43/7.0|5284|-495|-9.4|63|8|607/209|75|
|ladderB30|VAL|23.4|57/26/5.6|7731|-517|-6.7|58|7|661/222|89|

## By app inside the portfolios (ROI, profit $, drawdown $)

| portfolio / app | dev | VAL | 25-26 | 26-27 |
|---|---|---|---|---|
|opt30 UD Std2 top20|+10.5 p538 dd123|+2.2 p123 dd196|+6.2 p662 dd197|+6.0 p174 dd87|
|opt20 UD Std2 top20|+12.1 p383 dd83|+3.2 p83 dd93|+8.1 p466 dd101|+6.6 p123 dd64|
|opt10 UD Std2 top5|+32.9 p368 dd40|+10.8 p110 dd78|+22.4 p477 dd78|-1.1 p-7 dd90|
|BE Perfect5 top20 (opt10-30)|+31.4 p239 dd138|-10.5 p-85 dd240|+9.8 p154 dd274|-11.2 p-64 dd159|
|opt40 PP Flex6 top30|+42.8 p440 dd158|-9.4 p-65 dd210|+21.8 p375 dd245|-2.6 p-16 dd189|
|opt40 BE Perfect3 top20|+4.7 p69 dd120|-8.3 p-161 dd266|-2.7 p-92 dd299|-6.3 p-75 dd123|
|five_apps SL Max2 top10|-|-|-|+11.6 p146 dd98|
|five_apps FL Max2 top10|-|-|-|+35.2 p777 dd110|

## Frontier: target slips a day (targets are development averages; actual differs)

Cell = slips/d, ROI [interval], max drawdown $.

| target | family | VAL | 25-26 | 26-27 |
|---|---|---|---|---|
|5|opt|4 -2.8 [-18,+13] 139|4 +11.4 [-3,+26] 153|5 -0.7 [-19,+19] 98|
|5|ladderA|1 -5.7 [-33,+25] 92|2 +13.0 [-10,+38] 96|2 -12.0 [-34,+13] 76|
|5|ladderB|4 +2.6 [-13,+19] 97|5 +7.8 [-4,+19] 103|5 -10.3 [-22,+1] 131|
|10|opt|8 +1.3 [-18,+23] 192|10 +17.0 [+1,+34] 196|11 -5.7 [-23,+13] 187|
|10|ladderA|4 -2.3 [-17,+13] 147|5 +9.3 [-4,+23] 157|6 -2.9 [-18,+12] 102|
|10|ladderB|8 -2.2 [-14,+10] 219|9 +2.5 [-6,+11] 221|11 -8.2 [-17,+1] 192|
|15|opt|9 -1.8 [-22,+22] 342|12 +13.9 [-3,+32] 352|14 +6.2 [-13,+27] 152|
|15|ladderA|7 -1.8 [-13,+10] 194|8 +6.4 [-4,+17] 211|10 -4.8 [-17,+7] 160|
|15|ladderB|11 -5.2 [-15,+4] 370|12 +0.0 [-7,+8] 371|14 -9.3 [-17,-2] 251|
|20|opt|15 -0.1 [-11,+13] 284|18 +8.4 [-1,+18] 292|21 +2.4 [-8,+14] 151|
|20|ladderA|11 -6.7 [-16,+3] 354|13 +2.3 [-6,+11] 370|15 -4.2 [-13,+5] 205|
|20|ladderB|16 -6.2 [-14,+1] 455|18 -2.7 [-8,+3] 533|20 -8.5 [-16,-1] 352|
|25|opt|17 +0.5 [-11,+14] 316|21 +8.5 [-1,+18] 329|24 +4.8 [-7,+17] 150|
|25|ladderA|16 -9.4 [-17,-2] 607|20 -2.5 [-9,+4] 698|23 -2.5 [-11,+6] 218|
|25|ladderB|23 -6.7 [-13,-0] 661|26 -3.7 [-9,+1] 842|28 -8.8 [-15,-2] 493|
|30|opt|28 +0.6 [-8,+10] 324|30 +6.7 [-0,+15] 329|30 +3.2 [-8,+14] 157|
|30|ladderA|16 -9.4 [-17,-1] 607|20 -2.5 [-9,+4] 698|23 -2.5 [-11,+6] 218|
|30|ladderB|23 -6.7 [-13,-1] 661|26 -3.7 [-9,+1] 842|28 -8.8 [-15,-2] 493|
|40|opt|35 -1.3 [-9,+6] 496|36 +6.0 [-1,+13] 505|38 +1.8 [-7,+10] 209|
|40|ladderA|25 -8.0 [-14,-1] 809|30 -4.5 [-9,+0] 1120|33 -4.4 [-12,+3] 387|
|40|ladderB|36 -11.5 [-16,-7] 1482|39 -7.6 [-12,-4] 1965|43 -8.8 [-14,-4] 703|

## PrizePicks: A half-point (the standing rule) / B whole lines allowed / C half-point without refill

ROI [interval], legs used/slips a day. Pool top 20, u1.

| v | structure | 24-25 | dev | VAL | 25-26 | 26-27 |
|---|---|---|---|---|---|---|
|A|Power3|-10.1 [-19,-1] 16.8/4.3|+11.1 [-4,+28] 16.9/5.2|-1.9 [-14,+11] 16.2/3.8|+5.3 [-5,+16] 16.6/4.4|-10.3 [-23,+3] 16.7/5.0|
|B|Power3|-10.5 [-19,-1] 16.9/4.3|+9.5 [-5,+25] 16.8/5.2|+8.3 [-5,+22] 16.3/3.7|+9.0 [-1,+20] 16.6/4.4|+2.9 [-14,+22] 16.7/5.0|
|C|Power3|-13.8 [-25,-2] 9.3/2.3|+21.7 [+2,+43] 11.3/3.4|+5.1 [-9,+19] 11.1/2.5|+14.2 [+1,+27] 11.2/3.0|+5.9 [-16,+31] 9.3/2.8|
|A|Flex4|-11.8 [-20,-2] 15.0/2.6|+13.3 [-3,+30] 14.9/3.2|-1.0 [-14,+13] 13.7/1.9|+7.6 [-3,+19] 14.4/2.5|-6.6 [-20,+9] 14.7/3.0|
|B|Flex4|-11.0 [-20,-2] 14.9/2.7|+6.2 [-8,+21] 14.5/3.2|+11.0 [-4,+27] 13.9/2.0|+8.1 [-2,+19] 14.3/2.6|+6.3 [-13,+27] 15.6/2.9|
|C|Flex4|-16.3 [-28,-4] 7.7/1.3|+21.8 [+1,+45] 9.1/2.0|+6.1 [-9,+24] 9.7/1.3|+15.2 [+2,+31] 9.3/1.6|+9.9 [-13,+37] 7.9/1.5|
|A|Flex5|-12.1 [-24,+1] 12.3/1.5|+26.7 [+3,+54] 12.4/2.0|+0.6 [-20,+22] 11.4/1.1|+16.8 [-0,+36] 12.0/1.5|-2.6 [-22,+18] 12.5/1.8|
|B|Flex5|-12.9 [-25,-1] 12.4/1.5|+20.6 [-0,+45] 12.2/2.0|+18.0 [-5,+42] 11.4/1.1|+19.6 [+3,+37] 11.9/1.5|+16.6 [-13,+51] 13.0/1.8|
|C|Flex5|-20.7 [-36,-3] 6.7/0.7|+36.2 [+2,+74] 7.7/1.1|+18.0 [-5,+40] 8.0/0.7|+28.8 [+7,+53] 7.8/0.9|+25.7 [-17,+74] 7.1/0.9|
|A|best_prizepicks|-6.6 [-17,+4] 18.3/2.5|+20.5 [+1,+41] 17.2/3.0|-1.5 [-18,+18] 17.6/1.9|+11.5 [-2,+26] 17.4/2.4|+1.9 [-14,+18] 18.9/2.9|
|B|best_prizepicks|-9.1 [-19,+1] 17.9/2.4|+11.9 [-3,+28] 17.2/3.0|+15.0 [-2,+33] 17.8/1.9|+13.2 [+2,+25] 17.5/2.4|+6.5 [-13,+26] 19.2/2.9|
|C|best_prizepicks|-7.6 [-23,+9] 14.0/2.0|+28.4 [+7,+52] 14.7/2.7|+4.0 [-13,+21] 15.5/1.7|+18.4 [+5,+34] 15.0/2.2|+17.3 [-6,+40] 15.4/2.6|
|tie|best_prizepicks|-6.5 [-17,+5] 18.1/2.4|+20.6 [+2,+40] 17.1/3.0|+5.3 [-13,+24] 17.8/1.9|+14.4 [+1,+28] 17.4/2.4|+8.2 [-11,+29] 19.0/2.9|

On 4-6 picks B and C are above A in VAL and 26-27, but all three lose in 2024-25 and no out-of-sample interval is above zero. Tie-aware ranking (B) is not consistently better than plain ranking.

## Whole / half / tie-aware cuts, other apps

| portfolio | 24-25 | VAL | 25-26 | 26-27 |
|---|---|---|---|---|
|opt30 main|+2.6|+0.6|+6.7|+3.2|
|opt30 half-point UD+BE|+2.6|+0.1|+5.9|+3.9|
|opt30 tie-aware|+2.6|-0.1|+5.6|+3.7|
|opt40 main (PP A)|+1.6|-1.3|+6.0|+1.8|
|opt40 PP B|+1.2|+1.6|+5.7|+3.4|
|opt40 PP C|+1.7|-0.3|+5.3|+5.0|
|best_combined main|-4.6|-2.7|+11.7|+0.0|
|best_combined PP B|-6.5|+7.2|+12.8|+3.0|
|best_combined PP C|-5.0|+0.4|+16.0|+9.5|

Sleeper and Fliff pick'em have half-point lines almost throughout, so no separate cut. Treat pooled defensive-stat LESS as unproven.

## All structures (top 20; SL/FL top 10; u1, 1 leg per game and team)

ROI %. `*` interval above zero, `!` below zero.

| app | structure | 24-25 | dev | VAL | 25-26 | 26-27 |
|---|---|---|---|---|---|---|
|PP A|Power 2|-14.8!|-3.6|-7.3!|-5.3|-12.3!|
||Power 3|-10.1!|+11.1|-1.9|+5.3|-10.3|
||Power 4|-20.0!|+17.0|-12.3|+5.3|-18.1|
||Power 5|-22.9!|+40.3*|-13.1|+20.0|-20.8|
||Power 6|-17.7|+30.9|-30.5|+7.3|-29.3|
||Flex 2|-17.6!|-10.7!|-12.7!|-11.7!|-16.0!|
||Flex 3|-15.6!|-1.8|-9.0!|-5.0|-12.9!|
||Flex 4|-11.8!|+13.3|-1.0|+7.6|-6.6|
||Flex 5|-12.1|+26.7*|+0.6|+16.8|-2.6|
||Flex 6|-9.8|+25.4|-9.7|+11.9|-17.1|
|PP B|Power 2|-10.8!|-4.9|-2.3|-3.7|-4.8|
||Power 3|-10.5!|+9.5|+8.3|+9.0|+2.9|
||Power 4|-18.7!|+6.6|+11.9|+8.8|+5.5|
||Power 5|-24.2!|+23.0|+10.4|+18.2|+20.5|
||Power 6|-45.4!|+58.6|+11.9|+40.3|+38.2|
||Flex 2|-14.7!|-10.7!|-9.0!|-9.9!|-10.5!|
||Flex 3|-14.6!|-2.9|-2.7|-2.8|-6.1|
||Flex 4|-11.0!|+6.2|+11.0|+8.1|+6.3|
||Flex 5|-12.9!|+20.6|+18.0|+19.6*|+16.6|
||Flex 6|-27.2!|+42.0|+21.7|+34.1*|+29.8|
|PP C|Power 2|-15.3!|+1.4|-3.2|-0.9|-4.7|
||Power 3|-13.8!|+21.7*|+5.1|+14.2*|+5.9|
||Power 4|-28.9!|+29.3|-1.3|+16.4|+3.2|
||Power 5|-38.5!|+53.3|-1.1|+31.1|+38.1|
||Power 6|-43.3|+129.0|-71.8!|+52.8|+19.9|
||Flex 2|-17.7!|-7.6!|-9.6!|-8.6!|-11.0!|
||Flex 3|-16.8!|+2.9|-4.1|-0.2|-3.8|
||Flex 4|-16.3!|+21.8*|+6.1|+15.2*|+9.9|
||Flex 5|-20.7!|+36.2*|+18.0|+28.8*|+25.7|
||Flex 6|-24.5|+94.1*|-28.7!|+47.5|+20.6|
|UD|Standard 2|+1.7|+10.5*|+2.2|+6.6*|+5.1|
||Flex 3|-4.3|+6.5|-3.5|+2.1|+2.4|
||Flex 4|+2.7|+23.1*|+3.0|+14.9*|+12.3|
||Flex 5|-2.5|+22.5|-3.2|+12.6|+10.2|
||Flex 6|+15.6|+57.0|-4.3|+34.3|+7.9|
|Betr|Perfect 2|-|-7.6|-13.4!|-10.9!|-13.9!|
||Perfect 3|-|+5.3|-9.8|-3.0|-8.0|
||Perfect 4|-|+4.5|-11.8|-4.0|-7.6|
||Perfect 5|-|+22.7|-15.1|+3.4|-18.4|
||Perfect 6|-|+16.4|-7.6|+4.0|-17.4|
||Flex 2|-|-15.4!|-19.1!|-17.5!|-19.0!|
||Flex 3|-|-6.3|-14.4!|-10.8!|-12.9!|
||Flex 4|-|+1.9|-10.4|-4.5|-7.1|
||Flex 5|-|+10.1|-13.0|-1.7|-7.1|
||Flex 6|-|+10.5|-1.3|+4.4|-6.6|

| 26-27 only | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|
|Sleeper Max|+10.9|+28.9|+33.1|+44.1|+130.5|
|Sleeper Flex (tiers unconfirmed)|-|+10.4|+27.3|+31.5|+91.0|
|Fliff Max (no Flex offered)|+35.2*|+48.3*|+67.5|+56.8|+75.7|

Underdog has no Standard above 2 picks here (app rule). No single-leg slips.

## Widening the pool: ROI % (slips a day)

| app, structure | period | N3 | N5 | N8 | N10 | N15 | N20 | N30 | N40 | N60 | all above BE |
|---|---|---|---|---|---|---|---|---|---|---|---|
|PP A Flex4|25-26|-|-3.7 (0)|+6.9 (1)|+6.5 (1)|+11.2 (2)|+7.6 (3)|+2.6 (4)|-0.9 (6)|-4.4 (10)|-3.5 (11)|
|PP A Flex4|26-27|-|-29.6 (0)|-15.2 (1)|-3.2 (1)|-3.1 (2)|-6.6 (3)|-2.4 (5)|+1.5 (7)|-1.1 (11)|+1.3 (17)|
|UD Flex4|25-26|-|+8.6 (0)|+30.1 (1)|+25.1 (1)|+11.8 (2)|+14.9 (3)|+6.7 (5)|+0.7 (6)|-0.4 (10)|-1.7 (10)|
|UD Flex4|26-27|-|+28.0 (0)|+9.3 (1)|+7.6 (1)|+14.9 (2)|+12.3 (3)|-3.0 (5)|-6.8 (7)|-9.4 (10)|+1.8 (8)|
|Betr Perfect3|25-26|-4.5 (0)|+7.5 (1)|+5.1 (1)|+1.1 (2)|-4.1 (3)|-3.0 (4)|-11.2 (7)|-10.2 (10)|-10.7 (14)|-10.0 (13)|
|Betr Perfect3|26-27|+19.1 (0)|-24.8 (1)|-24.6 (1)|-21.5 (2)|-16.2 (4)|-8.0 (5)|-10.9 (8)|-9.8 (11)|-7.7 (16)|-5.2 (19)|
|Sleeper Max2|26-27|-4.4 (1)|-0.9 (2)|+5.5 (4)|+10.9 (5)|+9.4 (7)|+7.2 (10)|-0.4 (15)|-2.9 (19)|-4.7 (27)|-0.9 (2)|
|Fliff Max2|26-27|+76.3 (1)|+58.3 (2)|+44.6 (4)|+35.2 (5)|+25.2 (7)|+19.4 (10)|+8.9 (15)|+9.7 (19)|+2.6 (27)|+25.4 (7)|

## Assignment methods (top 20, Flex4 / Perfect3 / Max2)

ROI % random average / rank-block / rank-snake / greedy max-min.

| app | VAL | 26-27 |
|---|---|---|
|PP A|-1.0 / +13.3 / -4.3 / -4.7|-6.6 / -6.6 / -16.3 / +5.3|
|PP B|+11.0 / +16.0 / +13.1 / +10.1|+6.3 / -9.7 / +3.7 / -0.6|
|PP C|+6.1 / +10.8 / +6.0 / +20.1|+9.9 / -13.3 / +48.9 / +28.8|
|UD|+3.0 / +0.1 / +17.0 / +14.6|+12.3 / -7.5 / +14.5 / -13.1|
|Betr|-9.8 / -14.6 / -11.9 / -13.8|-8.0 / -10.6 / -11.7 / -17.8|
|Sleeper|-|+7.2 / +5.4 / +5.5 / +15.1|
|Fliff|-|+19.4 / +22.5 / +17.5 / +15.9|

The last three are single groupings and swing widely. No method is consistently better. Use the random average as the expectation.

## Exposure, one change at a time (Flex4, top 20)

Cell = ROI %, slips a day, max drawdown $. Order VAL, 26-27.

| setting | UD VAL | UD 26-27 | PP A VAL | PP A 26-27 |
|---|---|---|---|---|
|u1 base|+3.0 2.1 60|+12.3 3.0 34|-1.0 1.9 126|-6.6 3.0 133|
|u2|+2.9 4.4 101|+10.9 6.5 68|-0.6 4.1 192|-6.5 6.3 221|
|u3|+2.9 6.7 151|+13.7 9.9 77|+0.3 6.3 261|-6.1 9.6 328|
|u4|+3.3 9.0 187|+13.7 13.3 111|-1.4 8.5 384|-6.2 12.9 420|
|2 legs per game|+1.0 3.4 83|+6.3 4.3 39|-11.1 3.3 265|-17.2 4.1 238|
|2 legs per team|+1.8 2.1 60|+12.8 3.0 36|-0.2 1.9 107|-5.4 3.0 120|
|2 per game and team|-5.2 3.9 101|+0.7 4.7 52|-12.7 3.8 308|-17.9 4.7 281|
|max 3 slips per game|+2.6 1.8 53|+15.8 2.7 33|+1.8 1.7 94|-9.7 2.5 122|

Cap on slips per player across apps (opt30): cap 1 gives 9 a day, 26-27 +4.3, 25-26 drawdown $141; cap 2: 19, +4.4, $220; cap 3: 27, +4.6, $297; no cap: 30, +2.9, $325. Never two props of one player in a slip.

## Leg hit rates, top 20 (%, legs a day in brackets)

| pool | 24-25 | VAL | 25-26 | 26-27 |
|---|---|---|---|---|
|PP A|53.6 (19.5)|55.4 (19.5)|55.9 (19.7)|54.3 (20)|
|PP B|54.6 (19.5)|57.0 (19.5)|56.6 (19.7)|56.2 (20)|
|PP C|53.8 (11.4)|57.1 (13.9)|57.5 (13.8)|56.8 (12.2)|
|UD|54.1 (19.5)|54.5 (18.9)|55.3 (19.4)|55.3 (19.5)|
|Betr|-|55.8 (19)|56.5 (19.4)|55.5 (19.9)|
|Sleeper|-|-|-|58.2 (20)|
|Fliff|-|-|-|56.2 (20)|

## Sleeper and Fliff: split of the only window (post hoc check, not pre-registered)

The leg rule was developed on 10-27..11-30 and frozen for December. Local re-grouping of the stored top-N legs (200 random groupings, same settlement function):

| pool | Oct-Nov (partly in-sample) | 12-01..12-22 (clean) |
|---|---|---|
|Fliff Max2 top10|+42.9 [+14,+72]|+22.1 [-11,+57]|
|Fliff Max2 top20|+19.6 [+2,+40]|+21.1 [-4,+45]|
|Fliff Max3 top10|+59.3 [+2,+122]|+28.9 [-25,+86]|
|Sleeper Max2 top10|+14.9 [-5,+35]|+4.0 [-24,+35]|
|Sleeper Max2 top20|+3.5 [-8,+15]|+12.1 [-7,+32]|

December is positive but 20 days are too few for an interval above zero.

## Measured, assumed, not verified

**Measured:** leg outcomes (official settlement statuses), captured Sleeper/Fliff multipliers, slip counts, exposure.

**Assumed:** payout tables from `research_x2_pricing`; Underdog 2024-26 leg multipliers are placeholders (1.0), so those seasons are flat-payout; same-game payout cuts; Betr uses the conservative all-LESS table (with the normal table opt30 is +1.9 VAL, +8.3 25-26, +4.8 26-27); Sleeper Flex tiers; tie constant c taken at 3 picks; every slip is accepted at the stored line and price.

**Not verified:** no settlement compared with a real app entry; app limits on number of entries, repeated legs or correlated slips; account limits; fill rates and line moves at these volumes.

**Caveats:** earlier studies had already seen 2025-26 and 2026-27 with these rankings, so "out of sample" holds for the portfolio choice only, not the leg rankings. The half-point and whole-line findings were known before the run. PP C and tie-aware were added after the development run, before the out-of-sample run. Hundreds of configurations were computed, so single positive cells are expected by chance.

## Files and tables

| item | size |
|---|---|
|nba/research_x2_port.py|1,096 lines, 57 KB|
|nba/research/X2_PORT_R1.md|this file|
|nba_research.x2_port_legs|25 MB, 209,065 rows|
|nba_research.x2_port_out|3.1 MB, about 4,800 rows|
|nba_research.x2_port_prereg|32 KB|
