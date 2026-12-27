# X2 FINAL PRODUCT - LIVING DRAFT, V4 (round 8)

> Continued in `X2_FINAL_PRODUCT_DRAFT_V5.md` (round 9, sections 37-44: exhaustion round closed 2026-12-27, nothing adopted, slate of section 36 unchanged). The five files are one document.

Continues `X2_FINAL_PRODUCT_DRAFT.md` (file 1), `_V2.md` and `_V3.md`; the four are one document. **Sections 27 on supersede section 19 (verdict) and section 20 (election slate) of V3 where they differ.** Written 2026-12-26 about 19:00 Bogota (00:00 UTC 12-27). Research only, paper only, NBA. Nothing here places a bet or changes a production system.

**Marks.** C = checked (coordinator's read of the store, or this writer's read-only SQL, appendix E). S = stream's number, not re-derived. J = judgement, not a computed test. Unless a table says otherwise, a section's numbers are S from the doc it names (all docs are `nba/research/X2_*`). ROI is percent of stake, `[a, b]` = 95% interval. To Nov 8 / from Nov 9 are the two bar windows; H1 / H2 = halves of 2026-27. Stakes: PrizePicks $5, Underdog $2, Fliff $10, Sleeper $5, Betr $2. 2026-27 has been read many times: none of it is untouched test data.

## 27. Verdict after round 8 (replaces section 19)

**What you asked.**

> 12-26 10:01 Bogota: "Realign with my directives and be sure you exhaust the possibilities"

> 12-26 15:53 Bogota: "Are you ready or still running researches, improvements or anything else? Is it exhausted? Anything else left to find gains?"

(First quote: X2_OWNER_DIRECTIVES Part 5. Second: as relayed to this writer.) Bar: >30% to Nov 8, >45% from Nov 9, on 2026-27.

**Plain answer (J).**

|Question|Answer|
|---|---|
|Ready?|Yes for an election on back data. Still open at the time of writing: the runner reproduction of the slate (section 28), and this chat's daily chain keeps running (section 34)|
|Exhausted?|The back-data research is exhausted for practical purposes: the round-8 streams re-ran your original order on the new rankers and found no new layer, signal, structure, gate or volume route that holds. A few small re-runs are still possible (section 30) and are not expected to change the election|
|Targets reached?|**No. Nothing reaches >30% / >45% with evidence**, on any app or combination. Some single cells and windows print above; they were picked from many tries on data already read|
|Honest expectation of a combined option|about +4% to +7% (X2_SLATE8, J), ranges from about -2% to +15%|
|Anything left to find gains?|Only with data that is not stored: in-app payout facts, lineups with times, more Fliff / Sleeper history, contest results, minute-level prices|

**What survives, per app** (S, X2_SLATE8 unless named). Playability proof exists for 2026-27 only, on every app.

|App|Set|2026-27 backtest ROI|Three seasons, today's payout / as paid|Honest expectation % (J)|Seasons of evidence|Unproven in app|
|---|---|---|---|---|---|---|
|Underdog|UV 2-pick: Lower top 10 by f2.1 win chance x multiplier|+25.4 [5,49]; H2 +13.4|+11.5 / +1.5|+5 (0..+8)|3, but real multipliers in 2026-27 only|2-pick = 3.5 x m1 x m2; 1Q/1H legs|
|Underdog|UV Flex-4 rank-ordered, same legs|+64.5 [-5,148]|+36.2 / +25.4|+10 (+5..+16)|same|Flex-4 tiers; multiplier leg that misses|
|Fliff|F2: published rank top 10, 2-pick|+31.0 [8,55]; H1 +18.7|one season|+8 (frozen test +17 [-13,50])|1|line survival, stake limit|
|Fliff|F1: top 5 (inside F2)|+61.8 [30,94]|one season|about 0 derived; frozen +29 [-13,78]|1|same|
|Fliff|F3: favourite Unders under 1.5|+25.4 [3,46]|one season|+3..+8|1|a leg under 1.5 in a 2-pick never seen|
|PrizePicks|P5a / P5b: Sleeper+Fliff price anchor, 3-Power / 4-Flex|+29.7 [-4,68] / +43.8 [3,90]|one season|+4 (none out of sample)|1|`adjusted_odds` payout|
|PrizePicks|regular half-point, P1 / P2|+18.5 / +21.2|pooled -2.0 / +5.6; fails 2024-25|0|3|not elected|
|Sleeper|S1: Lower top 10, 2-pick|+8.8 [-9,28]|one season|0 (-20..+20)|1|multiplier at placement; adds volume only|
|Betr|none (section 32)|B1 reduced +0.2 / standard +12.1|pooled -0.1 / +11.6|none|2|all-Less table|

## 28. The rebuilt election slate (X2_SLATE8_R1; one loader, one payout basis, one cap rule)

**runner reproduction: pending at time of writing.** The numbers in this section come from a local run on data extracts; table `x2_slate8_out` had not been written and the script's database-loading path was untested. Value to compare when it runs: Preferred 2026-27 = +30.2%.

**Names.** Core, Core+, Preferred, All positive, Volume 13 / 18 / 25 / 30. They replace V3's options A-G. (Study codes CORE, CORE+, PREF, ALLPOS, V13-V30.)

### 28.1 Single sets: ROI % by period (today's tables; "paid" = Underdog payout by date)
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

`UVF4n` (random pairing) is the alternative to the rank-ordered Flex-4; the slate uses rank order. "std table" = Betr all-Less priced on the standard table.

### 28.2 Single sets: risk rows (2026-27; pooled where history exists)
Lose run = longest / second losing-day run. Drought = days without a winning slip, excluding / including one-game days.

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

### 28.3 Portfolio composition
|port|exact composition|
|-|-|
|Core|UV 2-pick (Underdog Lower top 10 by f2.1 value) + F2 (Fliff published top 10, 2-pick Max)|
|Core+|Core + F3 (Fliff favourite Unders 2-pick) + UV Flex-4 rank (max 2 slips/day)|
|Preferred|Core+ + P5a (PP anchor 3-Power) + P5b (PP anchor 4-Flex, may reuse a P5a leg once)|
|All positive|Preferred + S1 (Sleeper 2-pick)|
|Volume 13|UV Flex-4; UV2, F2 (top 10), F3 with each leg up to 2 slips; P5a; P5b|
|Volume 18|Volume 13 with Fliff top 15|
|Volume 25|Volume 13 with Fliff top 20, + S1 with leg up to 2|
|Volume 30|Volume 25 with S1 top 20|

Left out of All positive: U1 (reference, overlaps UV), F1 (inside F2), P1-P3 (negative 2024-25), P4 (whole lines, not live), B1 (table unread). UV2 replaces V3's U1 / U2.

### 28.4 Portfolios: risk rows (main build: 34% game cap per set, a player once per app per set family)
|port|period|days|slips/d|$/d|ROI [95%]|maxDD $|lose run 1/2|lose days %|drought ex/in|worst day $|bankroll $|
|-|-|-|-|-|-|-|-|-|-|-|-|
|Core|26-27|60|5.1|28|+29.7 [10,51]|114|4/3|43|2/14|-46|1027|
|Core|pooled 3 seasons|434|3.2|9|+18.1 [8,28]|115|7/6|46|6/31|-46|653|
|Core|pooled paid|434|3.2|9|+11.6 [2,22]|151|7/6|46|6/31|-46|768|
|Core+|26-27|60|7.3|40|+28.5 [13,46]|112|4/3|40|2/14|-55|910|
|Core+|pooled 3 seasons|434|4.5|12|+21.2 [12,30]|126|9/7|52|5/31|-55|646|
|Core+|pooled paid|434|4.5|12|+14.6 [6,23]|157|8/7|51|5/31|-55|749|
|All positive|26-27|60|12.7|67|+23.6 [11,37]|121|3/3|39|1/14|-71|958|
|All positive|pooled 3 seasons|434|5.2|16|+20.1 [12,29]|131|9/7|52|5/31|-71|678|
|All positive|pooled paid|434|5.2|16|+15.0 [7,24]|158|8/7|51|5/31|-71|771|
|Preferred|26-27|60|10.2|54|+30.2 [15,46]|100|3/3|37|1/14|-59|790|
|Preferred|pooled 3 seasons|434|4.9|14|+23.2 [14,33]|118|9/7|51|5/31|-59|600|
|Preferred|pooled paid|434|4.9|14|+17.4 [8,27]|153|8/7|51|5/31|-59|699|
|Volume 13|26-27|60|12.3|70|+29.0 [13,46]|141|3/3|38|1/14|-85|1146|
|Volume 13|pooled 3 seasons|434|5.8|18|+22.2 [12,33]|145|9/7|51|5/31|-85|813|
|Volume 13|pooled paid|434|5.8|18|+16.9 [7,27]|169|9/7|51|5/31|-85|925|
|Volume 18|26-27|60|14.7|94|+24.5 [12,39]|192|4/3|39|1/14|-94|1610|
|Volume 18|pooled 3 seasons|434|6.1|21|+20.5 [12,30]|192|9/7|51|5/31|-94|1047|
|Volume 18|pooled paid|434|6.1|21|+16.1 [7,25]|200|9/7|51|5/31|-94|1147|
|Volume 25|26-27|60|21.0|140|+19.0 [7,31]|317|4/3|40|1/14|-125|2700|
|Volume 25|pooled 3 seasons|434|7.0|27|+17.6 [9,27]|317|9/7|51|5/31|-125|1525|
|Volume 25|pooled paid|434|7.0|27|+14.1 [5,23]|317|9/7|51|5/31|-125|1637|
|Volume 30|26-27|60|25.5|162|+13.7 [4,24]|353|4/3|42|1/14|-131|3045|
|Volume 30|pooled 3 seasons|434|7.6|31|+13.8 [6,22]|353|9/7|51|5/31|-131|1622|
|Volume 30|pooled paid|434|7.6|31|+10.7 [3,19]|354|9/7|51|5/31|-131|1756|

2024-25 and 2025-26 of a portfolio contain only its Underdog sets. Core, Core+, Preferred are above +30% to Nov 8 (19 days, wide intervals); none reaches +45% from Nov 9.

### 28.5 Portfolios: ROI % by period and by build variant
|port|24-25|25-26|26-27|to Nov 8|from Nov 9|H1|H2|24-25 / 25-26 paid|app-cap build 26-27 (slips/d, DD)|once+skip 26-27 (slips/d, DD)|honest expectation % (judgement)|
|-|-|-|-|-|-|-|-|-|-|-|-|
|Core|+8.8|+9.6|+29.7|+31.4|+29.3|+23.4|+33.7|-5.8 / +1.0|+29.7 (5.1, 114)|+27.8 (4.9, 99)|+7 (0..+15)|
|Core+|+14.1|+16.9|+28.5|+39.0|+25.7|+30.2|+27.2|+0.4 / +6.8|+31.5 (6.9, 107)|+24.9 (7.2, 104)|+7 (+1..+13)|
|All positive|+14.1|+16.9|+23.6|+24.9|+23.2|+23.2|+24.0|+0.4 / +6.8|+24.6 (11.1, 107)|+17.2 (12.9, 129)|+5 (-1..+10)|
|Preferred|+14.1|+16.9|+30.2|+31.4|+29.9|+28.8|+31.4|+0.4 / +6.8|+31.9 (8.6, 99)|+21.5 (10.4, 105)|+6 (0..+11)|
|Volume 13|+13.4|+14.9|+29.0|+28.0|+29.3|+26.8|+30.6|-0.5 / +5.5|+26.8 (9.7, 184)|+21.6 (10.5, 105)|+6 (0..+12)|
|Volume 18|+13.4|+14.9|+24.5|+11.8|+27.5|+13.2|+31.2|-0.5 / +5.5|+25.3 (12.0, 249)|+23.4 (11.6, 117)|+6 (0..+11)|
|Volume 25|+13.4|+14.9|+19.0|+2.5|+23.2|+0.1|+31.0|-0.5 / +5.5|+19.9 (18.1, 333)|+17.0 (15.3, 153)|+4 (-1..+10)|
|Volume 30|+13.4|+14.9|+13.7|+0.8|+17.1|-1.8|+23.8|-0.5 / +5.5|+13.8 (22.8, 421)|+13.7 (17.0, 179)|+4 (-2..+9)|

### 28.6 Per app inside each portfolio (2026-27)
|port|app|days|slips/d|$/d|ROI [95%]|profit $|maxDD $|run|worst day $|
|-|-|-|-|-|-|-|-|-|-|
|Core|fliff|47|2.8|28|+31.0 [8,55]|406|117|4|-40|
|Core|underdog|60|2.9|6|+25.1 [4,48]|89|30|5|-10|
|Core+|fliff|52|3.6|36|+26.7 [8,46]|506|118|4|-55|
|Core+|underdog|60|4.1|8|+35.3 [4,72]|175|35|4|-13|
|Preferred|fliff|52|3.6|36|+26.7 [8,46]|506|118|4|-55|
|Preferred|underdog|60|4.1|8|+35.3 [4,72]|175|35|4|-13|
|Preferred|prizepicks|54|3.2|16|+35.2 [1,73]|306|91|6|-25|
|All positive|sleeper|53|2.9|14|+1.2 [-17,20]|9|92|5|-20|
|Volume 13|fliff|52|5.3|53|+26.7 [4,51]|735|161|4|-83|
|Volume 13|underdog|60|4.8|10|+31.8 [4,64]|184|45|5|-14|
|Volume 13|prizepicks|54|3.3|16|+34.5 [2,70]|303|90|5|-25|
|Volume 18|fliff|52|8.1|81|+22.6 [7,38]|954|196|5|-100|
|Volume 18|underdog|60|4.7|9|+30.5 [4,62]|174|52|5|-15|
|Volume 18|prizepicks|54|3.2|16|+29.9 [-3,65]|262|98|5|-25|
|Volume 25|fliff|52|11.2|112|+21.5 [6,37]|1257|308|5|-127|
|Volume 25|underdog|60|4.7|9|+29.8 [2,62]|167|56|5|-14|
|Volume 25|sleeper|52|4.2|21|+4.0 [-16,25]|44|109|4|-36|
|Volume 25|prizepicks|54|3.3|16|+14.4 [-13,45]|128|135|6|-25|
|Volume 30|fliff|52|11.2|112|+21.5 [6,37]|1257|308|5|-127|
|Volume 30|underdog|60|4.7|9|+29.8 [2,62]|167|56|5|-14|
|Volume 30|sleeper|52|9.4|47|-6.3 [-18,6]|-153|251|6|-63|
|Volume 30|prizepicks|54|3.3|16|+7.2 [-21,39]|64|153|6|-25|

All-positive rows other than Sleeper equal Preferred's except PrizePicks (16/d, +30.0 [-1,65]).

### 28.7 Exposure, and the builder choice (needs your approval)
|port|max slips on one leg / player / game|worst day from one player $|from one game $|days an app has >34% on one game %|once+skip: leg/player/game, one-game loss $|
|-|-|-|-|-|-|
|Core|2/2/10|-12|-48|0|1/1/2, -12|
|Core+|2/2/10|-12|-48|36|1/1/4, -24|
|All positive|2/2/15|-15|-66|40|1/1/7, -32|
|Preferred|2/2/10|-15|-48|50|1/1/6, -29|
|Volume 13|2/2/18|-20|-96|51|1/1/6, -30|
|Volume 18|2/2/22|-20|-110|48|1/1/7, -40|
|Volume 25|2/2/28|-20|-169|38|1/1/9, -52|
|Volume 30|2/2/28|-20|-174|36|1/1/10, -55|

|Build|What it does|Preferred 26-27: ROI, slips/d, max DD|Price|
|---|---|---|---|
|Game cap per set (main build, the slate)|each set holds at most 34% of its slips on one game on 3+ game days, so every listed set builds|+30.2, 10.2, $100|an app can exceed 34% on one game on 36-51% of days; worst one-game loss $48|
|Game cap per app (old rule, as wired)|one cap for the whole app, sets built in order|+31.9, 8.6, $99|later sets starve: P5b built on 6% of days; F3 and UV Flex-4 lose about half their slips|
|Stricter: player once across apps + skip 1-2 game slates|one exposure per player per day; no entries on small slates|+21.5, 10.4, $105|lower ROI in this run; worst one-game loss $29 instead of $48|

The per-set cap is a change the slate stream made to the tested wiring. X2_G50_R1 (pre-registered) says do not replace the per-app cap with a cross-app cap; it did not test the per-set cap.

### 28.8 What changed since the first slate (X2_SLATE7, V3 section 20), ROI 26-27 / pooled

|Item|First slate|Rebuilt slate|Why|
|---|---|---|---|
|U1|9.2 / 4.6 (paid -4.7)|11.8 / 5.0 (paid -4.3)|period-combo legs graded|
|U2 (multiplier Lower)|22.6|replaced by UV 2-pick 25.4 / 11.5 (paid 1.5)|one value rule over all main lines|
|UV Flex-4|none|64.5 / 36.2 (paid 25.4)|new set|
|F1, F2, F3, S1|61.8, 31.0, 25.4, 8.8|same|reproduced|
|P1-P4, P5a, P5b|18.5, 21.2, 25.5, 0.6, 29.7, 43.8|same|reproduced|
|B1r / B1s|-2.0 / 9.5|0.2 / 12.1|12-11 ungraded legs dropped|
|Small portfolio|E6 24.0, 5.1/d|Core 29.7, 5.1/d|UV replaces the Underdog sets|
|Medium|E10 25.5, 8.3/d|Preferred 30.2, 10.2/d|different sets|
|About 15 a day|E18 24.0, 14.7/d|Volume 18 24.5, 14.7/d|different sets|
|About 20 a day|E23 19.3, 18.6/d; MAXPOS 20.2, 20.5/d|Volume 25 19.0, 21.0/d|different sets|
|Game cap|per app, sets in order|per set|28.7|

Ungraded legs: 10 of 610 top-10 legs in the UV and P5 pools (12-11, no game log), 0 in other sets; dropped before slips are built. Settled as void instead, 26-27: UV2 25.4 to 26.8, UVF4n 75.0 to 79.9, P5a 29.7 to 27.0, P5b 43.8 to 40.4, F2 31.0 to 27.7.

## 29. Volume: what 25-30 slips a day costs

|Ladder (2026-27)|slips/d|ROI % [95%]|max DD $|bankroll $|lose days %|honest % (J)|Source|
|---|---|---|---|---|---|---|---|
|Core|5.1|+29.7 [10,51]|114|1,027|43|+7|X2_SLATE8|
|Core+|7.3|+28.5 [13,46]|112|910|40|+7|X2_SLATE8|
|Preferred|10.2|+30.2 [15,46]|100|790|37|+6|X2_SLATE8|
|Volume 13|12.3|+29.0 [13,46]|141|1,146|38|+6|X2_SLATE8|
|Volume 18|14.7|+24.5 [12,39]|192|1,610|39|+6|X2_SLATE8|
|Volume 25|21.0|+19.0 [7,31]|317|2,700|40|+4|X2_SLATE8|
|Volume 30|25.5|+13.7 [4,24]|353|3,045|42|+4|X2_SLATE8|
|Without UV, player in up to 2 slips|13.1|+26 [7,45]|260|2,310|43|+3..+9 (rungs)|X2_STRUCT8|
|same, deeper|25.6|+12 [0,23]|525|4,637|44|same|X2_STRUCT8|
|Underdog value 2-pick alone, top 10|2.9|+11.9 [5.4,19.0] pooled|67|-|46|-|X2_F2VAL8|
|top 15|4.7|+8.9 [3.7,14.4] pooled|85|-|46|-|X2_F2VAL8|
|top 20, legs twice|19.4|+6.2 [2.4,10.3] pooled|216|-|49|-|X2_F2VAL8|
|top 30, legs twice|29.2|+3.9 [1.1,6.9] pooled|258|-|47|-|X2_F2VAL8|

The two ladders are different builds; compare rows within one source.

|Finding|Numbers|Source|
|---|---|---|
|Volume does not buy fewer losing days|Preferred 37%, Volume 25 / 30 40% / 42%; other ladder 43% to 44%|SLATE8, STRUCT8|
|Where extra volume comes from|deeper Fliff and Sleeper legs; Sleeper inside Volume 30 is -6.3 [-18,6] at 9.4 slips a day|SLATE8|
|Nearly free step|Volume 13: 2 more slips than Preferred, about the same ROI, DD +$41|SLATE8|
|Early season inside the big rungs|to Nov 8: Volume 18 +11.8, 25 +2.5, 30 +0.8|SLATE8|
|Leg reuse 2 / 3 / 4 slips|volume x1.4 / x1.8 / x2.2; ROI -0.5 / -1.5 / -1.6 points; worst day x1.9 / x2.7 / x3.5; losing days barely move|STRUCT8|
|Depth where the edge ends|Underdog value and PrizePicks anchor about rank 10; Sleeper, Fliff favourites, Betr about rank 5; Fliff published holds to 20|STRUCT8|
|Underdog second half at depth (value 2-pick, 26-27)|top 10 +1.6, top 15 -7.3, top 20 -9.5, top 30 -4.9|F2VAL8|

**25-30 slips a day is not recommended** (SLATE8, STRUCT8; J).

## 30. Round-8 exhaustion ledger

|Stream|Question|Variants tried|Against chance|Result|Verdict|Doc (X2_)|
|---|---|---|---|---|---|---|
|bands8|every rank x prop x line class x side x app|620 cells, 8 rankers, 10 depths = 28,301; lists pre-registered|random rankings pass dev+val about 38 times per ranking vs 97-141 real|PrizePicks 12, Underdog 49, Betr 18 cells survive; no cell meets both targets; combined cap 10: +30 [8,53] (to Nov 8 -15, from Nov 9 +41)|not ready to wire|BANDS8_R1|
|trail8|trailings alone, layered, learned|24,847 alone; 164,397 layered; logistic + boosting|alone 38 positive vs shuffle 26.6 (p95 37.3); layered 2,661 vs 1,985 (p95 2,458)|confirmed rules average -0.7 ROI points vs ranker on 26-27; no depth gain|nothing electable|TRAIL8_R1|
|f2val8|final-score value rule on every app and structure|5,285 value cells; 5,866 control; 6 portfolios|family-wise shuffle p .44-.81 for the named Underdog cells|holds on Underdog Lower only; loses to published rank on Fliff (-39 points [-63,-15])|Underdog only|F2VAL8_R1|
|sig8|signals, combinations, models, gates|160 features; 4,196 signal-forms; 454 combined rules|no pool's best beats shuffled p95; smallest corrected walk-forward p .16|no proven gain; Underdog re-rank: 0 [-12,11] on 26-27|no signal layer|SIG8_R1|
|struct8|every structure 2-6, reuse, depth, ladder|1,062 cells; 43 mixes; 38 depth bands; 124 ladders|shuffle: best cell family p .07, best 2-3 pick p .01; ladders not covered|section 29|no forced volume|STRUCT8_R1|
|gcap7|cap on one game across apps|219 builds|same-stake controls|extra cross-app cap costs 0-8 ROI points; player-once and skip 1-2 games lower the worst day, mostly by betting less|no % cap; strict rules optional|GCAP7_R1|
|g50|pre-registered: one cross-app cap instead of per-app|18 registered settings (114 other builds)|rule fixed before the run|E10: first half +8.3, second -6.8, season -0.3 [-11,10] ROI points; none passes|do not adopt|G50_R1|
|udf2r7|Underdog ranked by f2.1, three seasons|109 cells|random legs -5.7 pooled|value rule +9.3 / +10.0 / +27.0 (as paid -5.4 / +1.3 / +27.0); edge over baseline is 2026-27 multiplier lines|shadow only|UDF2R7_R1|
|udflex8|attack on Underdog Flex|180 cells x 2 tables + about 90|beats random legs p < .002; profit above zero after grid correction p .38 pooled|section 31|Flex-4 small, after in-app reads|UDFLEX8_R1|
|udcal8|calibration, mechanism, derived history|11 recalibrations + walk-forward; 25 restrictions; 28 splits|200-shuffle null; best restriction +4.6 vs null mean +12.1 (p .81)|keep raw rule; mechanism weak|no change to the rule|UDCAL8_R1|
|betrtab8|which Betr table applies; Betr re-priced|220 cells|shuffle p .16-.18 (.33 across structures) for the best mixed slip|no cell above zero in both seasons|Betr closed|BETRTAB8_R1|

Sources: at the time of writing X2_UDCAL8_R1 and X2_BETRTAB8_R1 were not yet in `nba/research` (read from their local copies; push pending). X2_SLATE8_R1 is pushed and identical to the copy used.

**Your "90-100% when on board" claim, tested out of sample** (X2_TRAIL8: leg hit 9+ of its last 10 board appearances; next appearance vs a random leg):

|App|Lower: next hit / random|Higher: next hit / random|
|---|---|---|
|PrizePicks|.486 / .515|.486 / .492|
|Underdog|.485 / .518|.509 / .478|
|Betr|.499 / .517|.494 / .479|
|Sleeper|.552 / .518|.470 / .475|
|Fliff|.480 / .517|.466 / .484|

Leg ROI is negative in every group. The past rate was 91-100%; the price already sits near 50%.

**Leads kept on paper only** (picked after many tries): Sleeper Lower with two trailing filters +34 [5,63] on 26-27 (from 164k variants; other confirmed Sleeper rules average -9.4); Underdog Lower baseline with three filters pooled +19 [2,37], as paid 9.5, drought 100 days; Betr 3 Less + 1 More (section 32).

**Still untestable from stored data, and why**

|Item|Why|
|---|---|
|In-app payout facts (tiers, adjusted legs, acceptance, stake limits, line survival)|not stored; only the app screen shows them|
|Announced lineups with their times|not held; no free history found (V3 section 23)|
|More Fliff / Sleeper history|boards exist for 2026-27 only; derived boards test a fitted price, not the app's price|
|Underdog multiplier effect before 2026-27|real multipliers not stored; derived history cannot support it (UDCAL8)|
|Contest formats (Champions, Rivals, Streaks, group payouts)|no field results or payouts stored|
|Minute-level and overnight timing|no snapshots held|

**Possible on stored data but not done** (small; named so "exhausted" is not overstated): re-running F2VAL8 / SIG8 / UDF2R7 with the period-combo legs graded (the slate itself uses graded legs); Underdog legs still ungraded for missing period data or box scores (section 34); a shuffle null for the ladders and for SLATE8's 78-cell structure grid; random-leg controls for the new slate portfolios (none reported in X2_SLATE8); the runner run of STRUCT8 (its table `x2_struct8_out` was not created). Round 8 reports record no new broad online sweep (the last was ONLINE7, V3 section 23); BETRTAB8 read Betr's help pages.

## 31. Underdog in detail

**The value rule.** Underdog, Lower only, main lines (regular, lower_payout, higher_payout; never alternates), side open, not special, not prediction-market. Score = strict f2.1 win chance x board multiplier. Best leg per player, top 10 a day, different teams and games, game cap 34%, $2. No recalibration, no family or multiplier filter. Never Higher. No Power above 2. Prediction-market legs cannot be in a Flex.

**Risk rows by study** (all $2, top 10; the studies differ in seeds, data end and pairing).

|Row|Study, pairing|24-25 / 25-26 / 26-27|Three seasons|DD $|Losing runs|Lose days|Drought|Bankroll $|
|---|---|---|---|---|---|---|---|---|
|2-pick, as paid|UDFLEX8, random|-6 / +1 / +26 [5,48]|+2 [-5,8]|138|7, 7|46%|6|755|
|2-pick, as paid|UDCAL8, random 40 seeds|-6.1 / +1.8 / +29.3 [6,51]|+2.4 [-4,9]|138|7/7|46%|6|746|
|2-pick, as paid|SLATE8|-5.8 / +1.0 / +25.4|+1.5 [-5,8]|139|7/6|46%|6 (31 incl. one-game)|555|
|2-pick, today|SLATE8|+8.8 / +9.6 / +25.4|+11.5 [5,19]|70|7/6|46%|6/31|365|
|Flex-4, as paid|UDFLEX8, random|+5 / +8 / +73 [26,129]|+16 [3,29]|62|10, 9|60%|8|356|
|Flex-4, as paid|UDFLEX8, rank|+16 / +21 / +67|+26 [8,44]|70|15 (longest)|-|7|-|
|Flex-4, as paid|UDCAL8, random|+6.1 / +8.5 / +77.5 [27,132]|+17.8 [5,32]|62|10/9|60%|8|354|
|Flex-4, as paid|SLATE8, rank (slate)|+16.3 / +21.2 / +64.5 [-5,148]|+25.4 [8,44]|68|15/9|61%|22/49|272|
|Flex-4, today|SLATE8, rank (slate)|+27.8 / +34.9 / +64.5|+36.2 [16,57]|60|15/9|61%|16/49|238|

About 2.6-2.95 two-pick slips and 1.0-1.5 Flex-4 slips a day. On 26-27 alone the rank-ordered Flex-4 interval includes zero.

**Payout bases** (UDFLEX8; "as paid" column)

|Period|2-pick|Flex-3|Flex-4|
|---|---|---|---|
|before 2026-02-20|3x|3 / 1|6 / 1.5|
|2026-02-20 to 10-19|3.5x|3.25 / 1.09|6 / 1.5|
|from 2026-10-20|3.5x|3.25 / 1.09|7.2 / 1.4|

The 2-pick change date is documented; the other change dates are approximate or unproven (UDFLEX8 section 2). A 6x Flex-4 top tier would miss the 45% bar after Nov 9 (do not elect Flex-4 then). Break-even leg hit at 1.0x: 2-pick 3.5x 53.5%, Flex-4 7.2/1.4 53.7%.

**Calibration and mechanism, 2026-27** (UDCAL8)

|Finding|Number|
|---|---|
|1.0x Lower: hit minus win chance|+.002|
|lower_payout Lower|+.027 [.013,.043] (the model is under-confident)|
|higher_payout Higher|-.015|
|Best recalibration|better log loss, worse slips: 2-pick +11.5 vs raw +28.3; Flex-4 +46 vs +76|
|Higher legs|-12% to -22% flat: never|
|Lower hit vs Underdog's own two-sided price|+2.5 points (8 of 10 weeks), yet -4.0% a leg|
|Against the sportsbook price|no generosity to Lower; 93% of picks have no book price at their line|
|Derived 2024-26, no noise|2-pick -1.3 / -4.2 (26-27 -6.1): cannot support the edge|
|Second half of 26-27|2-pick +7.5 [-22,38]; Flex-4 +18.8 [-38,77]|
|Flex-4 concentration|best 5 days = 55% of pooled profit; 1.0x legs only +31 to Nov 8, -11 after (UDFLEX8)|

|What is real|What is not established|
|---|---|
|The ranking beats random legs of the same day and multiplier band (shuffle p below .01)|That profit stays above zero after correcting for the search (p .38 pooled, .19 on 26-27, UDFLEX8)|
|Three seasons positive at today's payout|That you would have earned it: as paid, two of the seasons are about zero for the 2-pick|
|A small Lower tilt|A mechanism strong enough to trust the multiplier effect (62 days, one season)|
|Flex-4 beats the 2-pick through leverage|A correlation advantage (small, not distinguishable from zero)|

Honest expectation (J): 2-pick 0% to +15%, Flex-4 0% to +30% (UDCAL8); the slate quotes +5 and +10 (SLATE8). UDFLEX8's earlier line was "plan on about +16" for Flex-4.

## 32. Betr closed

|Evidence|What it showed (X2_BETRTAB8)|
|---|---|
|508 stored quotes, 10-19 and 10-27|every all-Less lineup on the lower table; mixed and all-More on the standard table|
|App lineup screens 12-22 and 12-24|all-Less 2-6 showed the standard table (before submission)|
|Betr House Rules, "All Same Direction" (modified 2026-10-17)|such lineups may get adjusted payouts, decided lineup by lineup|
|Settled entry with a paid amount|none stored|

|Picks|2|3|4|5|6|
|---|---|---|---|---|---|
|Perfect, standard|3|6|10|20|35|
|Perfect, lower all-Less|2.75|5.5|9|18|31.5|
|Flex, standard|2 / 0.5|3 / 1|6 / 1.5|10 / 2 / 0.4|20 / 1.5 / 1|
|Flex, lower all-Less|1.75 / 0.5|2.75 / 1|5.5 / 1.25|9 / 1.75 / 0.25|18 / 1.25 / 1|

`payout = TABLE[structure][legs][hits]`; ties and voids drop a size; 2+ teams. All-Less uses one table or the other, and which one is not fixed; mixed lineups use standard.

**Why no set is electable**

|Reason|Number|
|---|---|
|No cell of 220 has a 95% lower bound above zero in both seasons|-|
|No observed payout is above standard, and on standard no all-Less set passes with confidence|no app reading can rescue it|
|Standard-table 4-Flex "positive" moves with the pairing seed|+6.8 / -4.3 vs +2.8 / -7.9; random Less legs read +12.3 (standard) in 26-27|
|Mixed 3 Less + 1 More (rule chosen on 2025-26)|4-Perfect +18.1 [-13,53] / +22.8 [-25,77]; 4-Flex +13.2 [-6,35] / +14.2 [-17,47]; shuffle p .16-.18 (.33 across ten structures); derived 2024-25 negative|

## 33. Corrections since V3

|#|Earlier statement|Now|Source|
|---|---|---|---|
|58|Underdog Flex-4 +16 / +18 for 2024-26|used today's table. As paid: +5 / +8 (random pairing), +16 / +21 (rank-ordered)|UDFLEX8|
|59|Underdog value 2-pick three seasons +9 / +10 / +26, pooled +11.9|today's payout. As paid -5.4 / +1.0 / +26.5, pooled **+1.9** (SLATE8's footing: +1.5)|F2VAL8, SLATE8|
|60|Underdog period-combo legs (1Q/1H points+rebounds+assists) treated as voids or dropped|they had never been graded (about 10% of 26-27 value picks); now graded. F2VAL8, SIG8, UDF2R7 figures predate this|UDFLEX8, chain8|
|61|U1 9.2 / pooled 4.6|11.8 / 5.0 (paid -4.3)|SLATE8|
|62|Betr 4-Flex "positive on the standard table" (+9.5 26-27, V3 section 19)|pairing-seed noise; no ranking skill. SLATE8 still prints B1s +12.1: not evidence|BETRTAB8|
|63|Options A-G (E6 ... MAXPOS)|replaced by Core, Core+, Preferred, All positive, Volume 13/18/25/30|SLATE8|
|64|Underdog U1 and U2 as two sets|one set: UV (value rule over all main lines)|SLATE8|
|65|udf2r7 "in progress" (V3 section 23)|done: shadow as a replacement for U1; its value rule is what became UV after F2VAL8, UDFLEX8, UDCAL8|UDF2R7|
|66|Defect patch "prepared, not applied" (V3 section 25)|applied to this chat's chain 12-26; production not touched|chain8|
|67|V3 section 20.4: one game is the main risk (no cross-app cap tested there)|tested twice: do not adopt a cross-app cap|GCAP7, G50|

**Same set, different figures (method differs; show both, slate uses the right column)**

|Set, 26-27|Other figures|Slate uses|
|---|---|---|
|UV 2-pick|F2VAL8 +26.5; UDFLEX8 +26; UDF2R7 +27.0; STRUCT8 27; UDCAL8 +29.3|SLATE8 +25.4|
|UV Flex-4|F2VAL8 +69; STRUCT8 70; UDFLEX8 +73 random, +67 rank; UDCAL8 +77.5|SLATE8 +64.5 rank|
|Underdog U1|V3 +9.2; STRUCT8 11 (pooled +6 / -3.5 paid)|SLATE8 +11.8 (reference only)|
|Period-combo legs still ungraded|UDFLEX8 263; chain8 261, then 201 after the 12-26 fix; UDCAL8 889 ungraded of all kinds (361 period, 230 combo)|counts use different scopes and times|

## 34. This chat's daily chain and forward tracker

|Item|State (X2_FORWARD_LOG, X2_DAILY_SCORING, prediction log)|
|---|---|
|Early-slate Fliff|second "fliff" job polls for the board until 60 s before tip, adds only Fliff rows, scores Fliff only, runs the Fliff rules; rows added after tip are flagged `late_insert`. **Not yet run live**|
|Grading triggers|15:13 UTC cron (on 12-26 it fired 4 h 12 min late) plus a new trigger when production's P2A results job completes (to verify 12-27)|
|Defect patch|lines of 0 or below unscoreable; discounted PrizePicks rows `special = 6` from 12-27; `defect` column on earlier rows|
|Period-combo grading|1,323 rows backfilled earlier on 12-26; grader fix applied 23:44 UTC 12-26 and tested: 30 legs filled, 60 settlement rows, 201 without period data (coordinator)|
|Tracker rules|R1-R85. R76-R85 (election-slate sets U1, U2, F1, F3, UV, S1, P5, E6, E10, E14) frozen 19:54:31 UTC 12-26; first date 12-27. They follow the first slate's sets and per-app cap, not the rebuilt names|
|Known build limit|in dry runs the per-app cap left E10 with only F2 and U1 slips, and E14 with no F3 / U2 / P2 slips|
|12-25 slate (first forward)|307 picks stored before tip; graded **172 hit, 125 miss, 10 void** (C)|
|12-26 slate|413 picks stored before tip, last one 2.5 min before; ungraded at the time of writing (C). Fliff pick'em rules missed (board stored 3.5 min before tip)|
|Still unproven live|late-board Fliff pass; P2A grade trigger; R76-R85 live write; acceptance, payouts and line survival for every set|

One or two graded slates prove nothing about any rule; the election rests on back data, as you directed.

## 35. For the production owner (reported, not touched)

|Item|Detail|Source|
|---|---|---|
|Period stats table ends 2026-12-10|`nba_stats.player_period_log`; its loader `nba/research_period_load.py` is manual; P2A scrapes quarter files daily but never loads them|chain8|
|Early slates are tight|P3 starts 30 min before first tip; the Fliff board lands about 4 min before tip (step could move to right after "Archive boards into Postgres")|FORWARD_LOG|
|Missing box scores|2,362 Underdog full-game legs on 14 dates are `no_boxscore`|chain8|
|From V3 section 25, still open|P3 sometimes finishes at or after first tip; 29 PrizePicks regular rows far from the other apps; "NBA Final Chain" verifier failures|V3|
|Operational|database shared memory filled under parallel queries from several research agents|TRAIL8|

## 36. What needs you

|#|Need|Detail|
|---|---|---|
|1|**Election**|Core, Core+, Preferred or Volume 13 (or single sets, or paper only). Core+ can be wired now|
|2|Game cap|approve the per-set cap (main build), or the stricter variant (player once across apps + skip 1-2 game slates): 28.7. Without either, the old per-app cap starves P5b, F3 and UV Flex-4|
|3|Yes for ONE new Chrome tab group on the PC you use for these reads (nothing submitted)|three reads below. The Betr read is no longer needed|
|4|Go-ahead to wire the elected sets into the builder and slip screen|another chat owns them; wiring per set is in X2_SLATE8 section 12|
|5|PrizePicks anchor column|a new daily column (mean of Sleeper and Fliff de-vigged probability); needed for Preferred, All positive and Volume 13+|
|6|Carried from V3 section 26, still open|where recovery copies go before any old data is removed; Sleeper multiplier at placement (before S1 / All positive)|

|In-app read|What to read|Settles|
|---|---|---|
|Underdog|4-pick Flex tiers at 1.0x (7.2 / 1.4 expected); whether multiplier legs go in a Flex and what a missed one pays; builder multiplier = board; 1Q/1H combo legs|UV Flex-4 (top tier 6x = do not elect), UV 2-pick|
|PrizePicks|payout for `adjusted_odds` legs in 2-pick, 3-pick and Flex (factor 1.00 assumed)|P5a, P5b. V3 recorded that the browser tool refused this site; if it still does, this read is yours|
|Fliff|two legs under 1.5 in one Pick'em 2-pick and the payout; stake limits|F3 (refused = drop F3), F1, F2|

Wiring warnings (SLATE8): rank Fliff by tracker rule R40, not `x2_daily_final.score` (only 7 of top 10 shared on 12-25); Underdog needs the `play_ok` filter (on the latest slate 657 of 756 `lower` Lower legs were prediction-market).

## Appendix E. Spot checks for V4 (read-only SQL by this writer, about 00:00 UTC 12-27)

|#|Check (table, row)|Stored|Document|Result|
|---|---|---|---|---|
|100|`x2_f2val8_out` cell, UD Lower value 2-pick top 10, random, capped|pooled 11.9 [5.4,19.0], DD 67; as paid 1.9 [-4.1,8.5]; 26-27 26.5, h2 1.6|+11.9, $67, +1.9, +26.5, +1.6|match|
|101|`x2_f2val8_out` cell, same, 4-pick Flex|15.6 / 17.6 / 68.9; pooled 24.2 [10.7,38.6], DD 51|+16 / +18 / +69, +24.2 [11,39], $51 (X2_F2VAL8)|match|
|102|`x2_g50_out` diff, E10 G50 P2 vs as wired|H1 +8.33, H2 -6.77, season -0.33 [-10.7,9.9] points|+8.3, -6.8, -0.3 [-11,10]|match|
|103|`x2_bands8_res` port "elected" and UD 2 Std slips, 26-27|cap 10: 8.33/day, 30.0 [8.4,53.1], DD 109; cap 30: 17.1, 8.0; UD: 12.7/day, 5.2, DD 101|8.3 +30 [8,53] $109; 17.1 +8; 12.7 +5 $101|match|
|104|`x2_fwd_picks`, 12-25 and 12-26|307 = 172 / 125 / 10; 413 ungraded, last stored 17:57:27, first tip 18:00|same|match|

No table existed for X2_SLATE8, so section 28 is copied from its report. Not re-checked: every other number in sections 27-36.
