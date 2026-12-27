# X2 BETRTAB8 R1: which Betr payout table applies, and Betr re-priced

2026-12-26. Research only, paper only, NBA. Script `nba/research_x2_betrtab8.py` (reads only; this run was a local replay on DATA_DIR extracts pulled with the same SQL, seeds fixed). No tables created.

## 0. Verdict
- **The table depends on composition only for all-same-direction lineups, and for those it is not fixed.** Betr's House Rules (help.betr.app article 9461972, last modified 2026-10-17, read 2026-12-26), section "All Same Direction", say such lineups may be adjusted and that "multipliers are reviewed and adjusted on a lineup-by-lineup basis". Earlier X2 files did not record this clause.
- Mixed lineups (at least one More and one Less), REGULAR tier: standard table in every stored quote.
- **No Betr set is electable.** No cell of 220 has a 95% lower bound above zero in both seasons. All-LESS fails even on the standard table in most cells, so an in-app quote cannot rescue it: standard is the best case.
- One MORE leg removes the table risk. It does not create a proven edge: the best chosen-rule cell (4-Perfect, +18.1% in 2025-26, +22.8% in 2026-27) has a shuffle-null p of 0.18 (0.33 allowing for the search over ten structures).

## 1. Payout evidence
| date | source | what it showed |
|---|---|---|
| 2026-10-19 and 10-27 UTC | `nba_market.betr_quote`, SUCCESS, all legs REGULAR, 508 Perfect+Flex rows | every row fits B below. All-LESS 41+41 rows on the lower table (sizes 2-10 Oct 19; 2-3 also Oct 27); mixed 107+107 and all-MORE 106+106 rows on the standard table. No exception |
| 2026-12-22 (Pacific evening) | app lineup screen, X2_APP_QUOTES_READ_2026-12-23 | all-LESS 3 and 5 points legs: standard (6x, 20x) |
| 2026-12-24 | app lineup screen, X2_BETR_APP_READ_2026-12-24 | all-LESS 2-6, incl. PRA, threes, 1Q points: standard. Same-team 2-pick blocked. Before submission only |
| 2026-10-17 page | House Rules, "All Same Direction" | discretionary, lineup by lineup; names third-party pricing errors and broad coverage problems as the reason |
| 2026-09-28 page | help article 16805326 | publishes the standard Flex table only |
| 2026-11-29 | `ui_saved_slips` 724, 4-Flex all Less | multiplier 6 recorded (standard). Provenance unknown; weak |
| - | settled entries with a paid amount | none stored |

The stored board has no payout multiplier field. No ticket or entry-history figure has been captured.

### Payout function supported
`payout = TABLE[structure][n][hits]`, n = live legs, ties and voids drop a size, 2+ teams.

| n | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|
| Perfect, standard | 3 | 6 | 10 | 20 | 35 |
| Perfect, lower all-LESS | 2.75 | 5.5 | 9 | 18 | 31.5 |
| Flex, standard (all / -1 / -2) | 2 / 0.5 | 3 / 1 | 6 / 1.5 | 10 / 2 / 0.4 | 20 / 1.5 / 1 |
| Flex, lower all-LESS | 1.75 / 0.5 | 2.75 / 1 | 5.5 / 1.25 | 9 / 1.75 / 0.25 | 18 / 1.25 / 1 |

- **A** = standard for every slip. **B** = lower table when every live leg is Less, else standard. Under B a voided More leg can leave an all-Less slip, priced on the lower table (conservative).
- Silent on: what a given all-LESS lineup will pay today (A on Dec 22/24, B in October, and the rule allows other values, including lower than B); whether the screen figure equals the ticket figure; adjustment of all-MORE lineups (none observed, rule allows it); whether Edge Combos cut a correlated pair (the rules name them; not exercised here, legs are from different games); non-REGULAR tiers (More only, priced per entry, excluded).
- No market-specific or size-specific condition is visible in the October quotes. A date dependence cannot be separated from the lineup-by-lineup review.

## 2. Method
- Legs: Betr regular, `x2_legs` + `x2_settle_legs`, 232 days, 2025-11-23 to 2026-12-22; 2026-27 requires side_status 1, special 0. No Betr 2024-25.
- LESS ranks: baseline (`x2_port2_legs` rank) and f2.1 value (p_win; Betr pays flat, so value order = p_win order), top 10, one per player.
- Slips: the election builder (`research_x2_slate7.build_app`): one slip per player, different games and teams, game cap 34%, ranks 11-20 only when the cap blocks; 50 random pairings; $2.
- Mixed: same number of slips as all-LESS, k-1 baseline/f2.1 LESS plus 1 MORE. Six MORE rules (baseline top, f2.1 top, market top, random of baseline top 5, random of f2.1 top 5, baseline top 10 re-ordered by f2.1 = "agree"). Rule chosen on mean ROI of the ten structures in 2025-26, read on 2026-27. 2026-27 has been read many times by earlier studies.
- Variants: 2 LESS ranks x 10 structures x (2 tables + 6 MORE rules) = 160, plus 20 volume variants, 40 random controls, 60 derived cells.
- ROI intervals: day bootstrap, 3,000 resamples. DD = mean over pairings; bank = max(historical, 95th bootstrap DD) / 0.25.

## 3. Results
P = Perfect (power), F = Flex. "to 11-08" is only 10 days of 2026-27.

**T1. All-LESS, top 10 by baseline rank, STANDARD table (A)**

|str|slips/day 25-26 / 26-27|ROI 25-26 [95%]|ROI 26-27 [95%]|to 11-08|from 11-09|max DD $ 25-26 / 26-27|losing-day runs (1st/2nd) 25-26 ; 26-27|losing days % 25-26 / 26-27|drought days 25-26 / 26-27|bank $ pooled|
|---|---|---|---|---|---|---|---|---|---|---|
|P2|2.68 / 2.81|-2.9 [-11,6]|-5.3 [-19,8]|-22.7|-0.2|66 / 37|5/4 ; 4/3|45 / 46|5/17 / 4/4|576|
|P3|1.78 / 1.85|10.7 [-6,29]|-7.2 [-29,17]|-54.4|6.9|55 / 38|10/7 ; 7/5|65 / 68|14/32 / 8/9|512|
|P4|1.35 / 1.48|13.9 [-13,45]|-3.8 [-39,41]|-40.7|4.8|70 / 39|20/12 ; 11/7|83 / 84|24/42 / 15/16|576|
|P5|1.12 / 1.19|-13.7 [-48,27]|-48.0 [-75,-16]|-82.1|-37.1|80 / 54|29/21 ; 21/7|93 / 96|48/63 / 33/34|712|
|P6|1.00 / 1.00|-18.8 [-73,55]|-68.5 [-100,-9]|-100.0|-62.9|65 / 36|27/14 ; 20/0|97 / 98|80/98 / 53/54|480|
|F2|2.68 / 2.81|-9.7 [-15,-4]|-11.2 [-20,-3]|-21.7|-8.1|87 / 37|6/5 ; 6/4|53 / 54|5/17 / 4/4|568|
|F3|1.78 / 1.85|-3.4 [-13,6]|-11.2 [-25,3]|-36.2|-3.8|41 / 26|6/4 ; 5/3|47 / 50|14/32 / 8/9|372|
|F4|1.35 / 1.48|12.3 [-6,32]|2.8 [-23,32]|-25.5|9.5|35 / 20|7/6 ; 5/4|57 / 61|15/35 / 6/6|276|
|F5|1.12 / 1.19|-1.4 [-25,24]|-14.3 [-41,14]|-34.5|-7.8|36 / 24|10/6 ; 6/4|67 / 67|30/50 / 10/10|325|
|F6|1.00 / 1.00|-2.6 [-39,42]|-27.9 [-58,13]|-43.7|-25.2|31 / 16|6/4 ; 4/3|60 / 59|32/51 / 21/21|253|

**T2. All-LESS, top 10 by baseline rank, REDUCED table (B)**

|str|slips/day 25-26 / 26-27|ROI 25-26 [95%]|ROI 26-27 [95%]|to 11-08|from 11-09|max DD $ 25-26 / 26-27|losing-day runs (1st/2nd) 25-26 ; 26-27|losing days % 25-26 / 26-27|drought days 25-26 / 26-27|bank $ pooled|
|---|---|---|---|---|---|---|---|---|---|---|
|P2|2.68 / 2.81|-9.9 [-17,-2]|-12.1 [-25,0]|-28.3|-7.3|101 / 48|9/6 ; 7/5|60 / 61|5/17 / 4/4|750|
|P3|1.78 / 1.85|1.6 [-14,18]|-14.8 [-35,8]|-58.2|-1.9|63 / 43|10/8 ; 8/5|66 / 69|14/32 / 8/9|604|
|P4|1.35 / 1.48|3.0 [-21,31]|-13.1 [-45,27]|-46.5|-5.3|74 / 42|20/12 ; 11/7|83 / 84|24/42 / 15/16|620|
|P5|1.12 / 1.19|-22.3 [-53,14]|-53.2 [-77,-25]|-83.9|-43.3|85 / 55|29/21 ; 21/7|93 / 96|48/63 / 33/34|728|
|P6|1.00 / 1.00|-27.0 [-76,39]|-71.7 [-100,-18]|-100.0|-66.6|65 / 36|27/14 ; 20/0|97 / 98|80/98 / 53/54|480|
|F2|2.68 / 2.81|-16.7 [-21,-12]|-17.9 [-26,-11]|-27.3|-15.2|143 / 55|10/8 ; 8/5|65 / 65|5/17 / 4/4|783|
|F3|1.78 / 1.85|-8.7 [-17,0]|-15.7 [-29,-3]|-38.4|-8.9|55 / 31|7/5 ; 5/4|50 / 54|14/32 / 8/9|438|
|F4|1.35 / 1.48|0.5 [-16,19]|-7.9 [-31,19]|-34.1|-1.8|44 / 24|7/6 ; 6/4|57 / 62|15/35 / 6/6|362|
|F5|1.12 / 1.19|-14.8 [-36,8]|-27.0 [-50,-2]|-45.9|-21.0|48 / 29|10/7 ; 6/4|69 / 70|30/50 / 10/10|404|
|F6|1.00 / 1.00|-12.9 [-45,27]|-35.6 [-62,1]|-50.7|-33.0|35 / 18|6/4 ; 4/3|60 / 59|32/51 / 21/21|274|

**T3. All-LESS, top 10 by f2.1 value, STANDARD table (A)**

|str|slips/day 25-26 / 26-27|ROI 25-26 [95%]|ROI 26-27 [95%]|to 11-08|from 11-09|max DD $ 25-26 / 26-27|losing-day runs (1st/2nd) 25-26 ; 26-27|losing days % 25-26 / 26-27|drought days 25-26 / 26-27|bank $ pooled|
|---|---|---|---|---|---|---|---|---|---|---|
|P2|2.93 / 2.80|-8.9 [-18,0]|-3.2 [-18,12]|-9.5|-1.3|135 / 31|6/5 ; 4/4|47 / 44|6/17 / 4/4|768|
|P3|1.89 / 1.81|3.5 [-16,24]|17.8 [-14,51]|17.1|18.1|79 / 29|12/8 ; 6/5|68 / 64|16/32 / 8/8|536|
|P4|1.42 / 1.43|-20.0 [-42,7]|29.9 [-21,87]|-10.0|42.0|113 / 27|22/16 ; 8/6|87 / 79|36/56 / 12/13|704|
|P5|1.12 / 1.16|1.4 [-38,47]|43.3 [-61,185]|26.8|49.9|78 / 31|30/20 ; 13/6|93 / 89|46/56 / 24/25|568|
|P6|1.00 / 1.00|8.0 [-64,108]|-8.9 [-88,105]|-14.0|-7.1|96 / 30|42/11 ; 16/2|96 / 95|92/98 / 46/47|512|
|F2|2.93 / 2.80|-13.9 [-20,-8]|-9.4 [-19,-0]|-14.4|-7.8|146 / 31|8/7 ; 4/4|55 / 51|6/17 / 4/4|716|
|F3|1.89 / 1.81|-9.3 [-20,1]|0.8 [-16,18]|-3.4|2.1|69 / 15|7/6 ; 4/3|52 / 47|16/32 / 8/8|420|
|F4|1.42 / 1.43|-11.0 [-27,7]|20.2 [-12,54]|-4.3|27.7|65 / 13|9/7 ; 4/4|63 / 54|28/48 / 6/6|392|
|F5|1.12 / 1.16|6.3 [-18,34]|37.4 [-25,112]|35.9|38.1|39 / 11|10/7 ; 4/3|67 / 61|28/48 / 8/8|261|
|F6|1.00 / 1.00|5.8 [-38,64]|0.5 [-57,72]|1.5|0.1|51 / 14|10/6 ; 4/2|65 / 62|33/51 / 14/15|281|

**T4. All-LESS, top 10 by f2.1 value, REDUCED table (B)**

|str|slips/day 25-26 / 26-27|ROI 25-26 [95%]|ROI 26-27 [95%]|to 11-08|from 11-09|max DD $ 25-26 / 26-27|losing-day runs (1st/2nd) 25-26 ; 26-27|losing days % 25-26 / 26-27|drought days 25-26 / 26-27|bank $ pooled|
|---|---|---|---|---|---|---|---|---|---|---|
|P2|2.93 / 2.80|-15.5 [-24,-7]|-10.0 [-24,4]|-16.4|-8.0|179 / 40|11/9 ; 6/4|64 / 59|6/17 / 4/4|952|
|P3|1.89 / 1.81|-5.0 [-23,14]|8.1 [-21,38]|7.4|8.3|93 / 31|12/9 ; 6/5|69 / 65|16/32 / 8/8|624|
|P4|1.42 / 1.43|-27.6 [-48,-3]|17.5 [-29,69]|-18.7|28.5|124 / 28|22/16 ; 8/6|87 / 79|36/56 / 12/13|754|
|P5|1.12 / 1.16|-8.7 [-44,33]|29.1 [-65,156]|14.1|35.1|83 / 31|30/20 ; 13/6|93 / 89|46/56 / 24/25|588|
|P6|1.00 / 1.00|-2.7 [-68,87]|-18.1 [-90,85]|-22.6|-16.4|96 / 30|42/11 ; 16/2|96 / 95|92/98 / 46/47|512|
|F2|2.93 / 2.80|-20.4 [-26,-15]|-16.1 [-24,-8]|-21.2|-14.5|199 / 49|14/9 ; 6/5|68 / 63|6/17 / 4/4|965|
|F3|1.89 / 1.81|-14.1 [-24,-4]|-5.0 [-21,11]|-8.7|-3.8|86 / 17|8/6 ; 4/4|55 / 52|16/32 / 8/8|492|
|F4|1.42 / 1.43|-20.2 [-35,-4]|8.1 [-21,39]|-15.1|15.1|83 / 15|9/7 ; 4/4|63 / 55|28/48 / 6/6|478|
|F5|1.12 / 1.16|-7.8 [-30,17]|20.1 [-36,88]|17.8|21.1|51 / 14|10/8 ; 5/3|69 / 62|28/48 / 8/8|328|
|F6|1.00 / 1.00|-5.6 [-45,47]|-10.9 [-63,54]|-9.7|-11.4|57 / 16|10/6 ; 4/2|65 / 62|33/51 / 14/15|304|

**T5. Baseline LESS + 1 MORE, rule chosen on 2025-26 ('agree'); same pay under A and B**

|str|slips/day 25-26 / 26-27|ROI 25-26 [95%]|ROI 26-27 [95%]|to 11-08|from 11-09|max DD $ 25-26 / 26-27|losing-day runs (1st/2nd) 25-26 ; 26-27|losing days % 25-26 / 26-27|drought days 25-26 / 26-27|bank $ pooled|
|---|---|---|---|---|---|---|---|---|---|---|
|P2|3.27 / 3.44|-6.6 [-15,2]|-1.7 [-18,14]|-9.7|0.6|91 / 38|5/4 ; 5/4|48 / 51|6/17 / 4/4|664|
|P3|1.97 / 2.05|2.6 [-16,22]|14.3 [-18,46]|-14.4|22.9|61 / 29|10/7 ; 6/4|66 / 63|14/32 / 6/6|492|
|P4|1.48 / 1.58|18.1 [-13,53]|22.8 [-25,77]|-24.4|36.2|66 / 32|15/11 ; 8/6|81 / 75|31/51 / 10/10|496|
|P5|1.17 / 1.33|-0.4 [-40,46]|-35.9 [-68,0]|-23.3|-39.6|88 / 64|31/20 ; 21/6|92 / 93|39/51 / 28/28|760|
|P6|1.00 / 1.00|29.3 [-75,164]|-48.4 [-100,37]|-100.0|-33.3|69 / 47|33/30 ; 21/9|95 / 97|50/51 / 33/33|632|
|F2|3.27 / 3.44|-11.4 [-16,-6]|-9.5 [-19,0]|-13.9|-8.2|120 / 43|6/5 ; 6/4|54 / 57|6/17 / 4/4|680|
|F3|1.97 / 2.05|-6.4 [-16,3]|-4.2 [-22,12]|-16.9|-0.4|49 / 24|6/5 ; 4/3|52 / 50|14/32 / 6/6|366|
|F4|1.48 / 1.58|13.2 [-6,35]|14.2 [-17,47]|-25.9|25.5|32 / 17|6/5 ; 4/3|57 / 56|16/36 / 6/6|242|
|F5|1.17 / 1.33|6.7 [-18,35]|-13.4 [-38,12]|-16.0|-12.6|32 / 31|9/6 ; 6/4|67 / 64|28/48 / 8/8|332|
|F6|1.00 / 1.00|27.0 [-31,103]|-16.7 [-57,33]|-53.6|-5.9|33 / 22|6/4 ; 5/3|57 / 63|31/51 / 10/11|264|

**T6. Baseline LESS + 1 MORE, f2.1 top MORE (NOT the chosen rule; post hoc)**

|str|slips/day 25-26 / 26-27|ROI 25-26 [95%]|ROI 26-27 [95%]|to 11-08|from 11-09|max DD $ 25-26 / 26-27|losing-day runs (1st/2nd) 25-26 ; 26-27|losing days % 25-26 / 26-27|drought days 25-26 / 26-27|bank $ pooled|
|---|---|---|---|---|---|---|---|---|---|---|
|P2|3.32 / 3.47|-2.5 [-12,8]|5.8 [-10,22]|-16.1|12.1|74 / 23|6/5 ; 4/3|48 / 47|6/17 / 3/3|560|
|P3|1.96 / 2.10|11.1 [-9,31]|28.9 [-7,63]|-7.7|40.1|56 / 21|9/8 ; 4/4|64 / 59|13/33 / 6/6|368|
|P4|1.49 / 1.58|12.0 [-19,45]|69.9 [14,131]|45.1|77.0|74 / 20|16/14 ; 5/4|79 / 67|27/47 / 8/9|456|
|P5|1.19 / 1.36|10.9 [-28,55]|-38.3 [-74,2]|-23.6|-42.6|79 / 67|26/18 ; 21/7|91 / 94|36/49 / 28/28|752|
|P6|1.00 / 1.00|-4.2 [-81,104]|-48.4 [-100,37]|-100.0|-33.3|79 / 47|39/16 ; 21/9|95 / 97|56/56 / 33/33|652|
|F2|3.32 / 3.47|-9.7 [-15,-4]|-5.8 [-16,4]|-18.5|-2.2|108 / 31|8/6 ; 5/4|53 / 52|6/17 / 3/3|628|
|F3|1.96 / 2.10|-1.5 [-11,9]|1.9 [-16,19]|-17.7|7.9|40 / 16|5/4 ; 4/3|46 / 47|13/33 / 6/6|278|
|F4|1.49 / 1.58|10.8 [-9,31]|32.9 [-2,69]|8.3|39.8|38 / 12|6/4 ; 4/3|55 / 53|16/36 / 6/6|232|
|F5|1.19 / 1.36|11.6 [-13,38]|-8.0 [-35,21]|-9.8|-7.5|31 / 28|10/8 ; 6/4|66 / 61|27/47 / 8/8|316|
|F6|1.00 / 1.00|12.5 [-30,70]|-11.3 [-50,38]|-52.1|0.6|29 / 18|4/4 ; 5/3|53 / 55|30/50 / 10/11|246|

**T7. f2.1 LESS + 1 MORE, rule chosen on 2025-26 ('base5rnd')**

|str|slips/day 25-26 / 26-27|ROI 25-26 [95%]|ROI 26-27 [95%]|to 11-08|from 11-09|max DD $ 25-26 / 26-27|losing-day runs (1st/2nd) 25-26 ; 26-27|losing days % 25-26 / 26-27|drought days 25-26 / 26-27|bank $ pooled|
|---|---|---|---|---|---|---|---|---|---|---|
|P2|3.37 / 3.35|-11.1 [-19,-3]|3.7 [-10,18]|-5.9|6.6|149 / 26|7/5 ; 4/3|51 / 45|5/17 / 2/2|808|
|P3|2.00 / 2.00|-2.8 [-19,16]|5.8 [-18,30]|-6.1|9.4|82 / 31|9/8 ; 6/5|68 / 63|14/31 / 8/8|590|
|P4|1.52 / 1.56|-8.8 [-31,17]|-7.9 [-45,34]|-66.7|9.0|97 / 43|17/13 ; 11/7|84 / 82|28/48 / 13/14|728|
|P5|1.20 / 1.29|4.9 [-32,49]|-11.2 [-60,43]|-12.2|-10.9|106 / 48|34/19 ; 14/8|92 / 90|44/56 / 17/17|732|
|P6|1.00 / 1.00|33.9 [-56,147]|-52.6 [-100,25]|-100.0|-35.3|90 / 38|43/30 ; 20/9|96 / 95|57/59 / 39/40|640|
|F2|3.37 / 3.35|-13.7 [-19,-9]|-5.5 [-14,3]|-13.2|-3.3|150 / 29|8/6 ; 5/4|57 / 52|5/17 / 2/2|748|
|F3|2.00 / 2.00|-11.5 [-21,-2]|-3.3 [-17,11]|-13.8|-0.1|76 / 18|6/5 ; 4/3|53 / 47|14/31 / 8/8|470|
|F4|1.52 / 1.56|-2.1 [-18,16]|4.3 [-20,31]|-29.8|14.1|55 / 18|8/7 ; 5/4|62 / 58|25/45 / 7/7|384|
|F5|1.20 / 1.29|5.8 [-17,34]|6.1 [-27,41]|-7.9|10.2|57 / 17|10/8 ; 5/4|68 / 63|28/48 / 9/9|337|
|F6|1.00 / 1.00|28.1 [-23,92]|-26.1 [-61,19]|-39.3|-21.3|50 / 21|10/7 ; 5/3|60 / 63|35/55 / 17/17|304|

## 4. Reading the tables
**All-LESS.** Baseline 4-Flex on A: +12.3 / +2.8; on B: +0.5 / -7.9. The only all-LESS cells positive in both seasons are on A (baseline 4-Flex; f2.1 3P, 5P, 5F, 6F with wide intervals). Under B f2.1 5P is -8.7 / +29.1.

**The earlier "+9.5% vs -2.0%" flip for 4-Flex 2026-27 is inside build noise.** The same builder on this run's extract reads +6.8 / -4.3 with one pairing seed and +2.8 / -7.9 with another, on about 60 slips. Random LESS legs in the same structure read +12.3 (A) and +0.1 (B) in 2026-27 (-23.5 and -31.9 in 2025-26), so the 2026-27 4-Flex figure is no evidence of ranking skill.

**Mixed.** Mean ROI over ten structures, baseline LESS, by MORE rule:

| rule | baseline top | f2.1 top | market top | rnd base top5 | rnd f2.1 top5 | agree |
|---|---|---|---|---|---|---|
| 2025-26 (choice) | 0.5 | 5.1 | -1.4 | 1.0 | 1.2 | **7.2** |
| 2026-27 (read) | -6.8 | 2.8 | -19.9 | -10.8 | -4.0 | -7.8 |

f2.1 LESS: chosen `base5rnd` 2.3 in 2025-26, -8.7 in 2026-27.

Null (MORE leg drawn at random from the board, 200 portfolios, 2026-27): chosen-rule cells vs random mean, one-sided p: baseline 2P .12, 3P .13, 4P .18, 5P .40, 6P .40, 2F .08, 3F .09, 4F .16, 5F .38, 6F .15; best cell allowing for ten structures p = .33, mean of ten p = .09. f2.1: only 2P and 2F reach p < .05 and both stay near zero or negative (+3.7, -5.5); best cell p = .70.

Per-leg hit rate: baseline LESS top10 56.9 / 55.9%, MORE top10 54.4 / 58.2%; MORE top5 57.2 / 59.3%. Break-even per leg is about 54-58%.

**Bar (>30% to 11-08, >45% from 11-09).** No chosen-rule cell meets it. Post hoc f2.1-top-MORE 4-Perfect reads +69.9 [14,131] in 2026-27 (26b +77.0) but +12.0 [-19,45] in 2025-26 and was not the chosen rule: a lead, not an election.

## 5. Derived history (PrizePicks / Underdog lines priced as Betr legs, baseline top 10)
2024-25, the season with no Betr data, ROI %:

| | 2P | 3P | 4P | 5P | 6P | 2F | 3F | 4F | 5F | 6F |
|---|---|---|---|---|---|---|---|---|---|---|
| PP all-LESS, A | -11.9 | -11.2 | -16.0 | 19.4 | 5.2 | -15.5 | -16.2 | -12.2 | 7.3 | 0.8 |
| PP all-LESS, B | -18.0 | -18.4 | -23.9 | 7.7 | -5.2 | -21.5 | -20.5 | -21.0 | -6.5 | -9.2 |
| PP LESS + f2.1 MORE | -9.3 | -11.5 | -14.5 | 14.0 | -0.2 | -12.4 | -15.7 | -14.8 | 1.4 | 2.0 |
| UD all-LESS, A | -14.4 | -7.4 | -13.8 | -23.2 | -52.9 | -17.2 | -13.5 | -6.9 | -9.9 | -19.9 |
| UD all-LESS, B | -20.9 | -15.0 | -22.1 | -30.9 | -57.6 | -23.7 | -17.8 | -17.2 | -22.9 | -27.8 |
| UD LESS + f2.1 MORE | -17.2 | -21.0 | -24.9 | -45.5 | -77.1 | -18.9 | -20.0 | -17.3 | -28.3 | -39.7 |

The baseline-LESS plus f2.1-MORE construction is negative in 2024-25 almost everywhere. ("agree" needs a baseline MORE rank, which is not stored for PP/UD, so the f2.1 MORE rule was used.) Lines and grading are PP's and UD's, not Betr's.

## 6. What would decide it
No observed payout is above A, and on A no all-LESS set passes the two-season test with any confidence, so an app reading cannot make one electable. For use at entry time:
1. All-LESS 4-Flex, four REGULAR Less picks, 2+ teams: the lineup screen must read **6x / 1.5x**. 5.5x / 1.25x or lower means the adjustment is on. One reading does not carry to the next lineup.
2. 3 Less + 1 More, REGULAR, 2+ teams, 4-pick Perfect: expected **10x** (Flex 6x / 1.5x).
3. Still unobserved: the figure on a submitted ticket / entry history for either slip. Only the owner can produce it.

The production engine already swaps the last leg of an all-Under slip for the best Over (`nba/betr_live_slip_engine.py`); that matches the rule. Nothing in production was changed.

## 7. Hand checks
| slip (baseline 4-Flex) | legs (stat vs Less line, grade) | A / B |
|---|---|---|
| 2025-11-23 | Black 22 vs 20.5 L; Bailey 13 vs 14.5 W; Kalkbrenner void; Edwards 7 vs 9.5 W | 1.0 / 1.0 (3-Flex 2 of 3) |
| 2026-03-07 | Stewart 0 vs 2.5 W; Dieng 28 vs 18.5 L; Grimes 29 vs 18.5 L; Jerome 25 vs 19.5 L | 0 / 0 |
| 2026-12-21 | Portis 3 vs 4 W; Harper 17 vs 13.5 L; Vucevic 28 vs 22.5 L; Maxey 18 vs 25.5 W | 0 / 0 |

All 12 legs match `x2_legs` + `x2_settle_legs`.

## 8. Limits
- One partial season (2025-26 from Nov 23) plus 8 weeks of 2026-27; 5- and 6-pick cells rest on very few slips.
- 6-pick slips need six different games, so small slates make none.
- f2.1 scores used as stored; this study did not check how they were fitted on past seasons.
- Quotes cover two October days; app readings two December days, before submission.
