# X2_F2VAL8 R1: the f2.1 value rule on all five apps and all structures (NBA)

Script `nba/research_x2_f2val8.py`. Tables `nba_research.x2_f2val8_out` (all cells), `x2_f2val8_port` (portfolios). Built 2026-12-26. Data to 2026-12-22.
ROI %, [95%] = day-clustered bootstrap (2000). $ at the owner's stakes (PP 5, UD 2, Fliff 10, Sleeper 5, Betr 2).

## 0. Answer
- **The rule carries to no other app.** PrizePicks (all line classes), Sleeper, Fliff and Betr give no structure that holds as a value rule. Underdog Lower is the only pass.
- **Underdog's 2024-26 history is not a value history.** Stored UD multipliers for 2024-25 and 2025-26 are 1.0 placeholders, so there value = plain p_win ranking. The multiplier part is tested only on 2026-27 (60 days): value +26.5 against p_win alone -3.9, baseline -12.1. Its second half (11-24..12-22) is +1.6 [-23, 25].
- **Fliff: the value rule loses to the published ranking** on the same days (2-pick top 10: -7.8 v +29.4; paired -39 [-63, -15]).
- **Depth:** 25-30 slips a day on Underdog alone keeps only +3.9 pooled in 2-pick (at 29 a day; +5.5 at 20). All-app value sets at 10/20/30 slips a day are about break-even (+0.1 / +1.4 / 0.0 pooled).
- Books built only from what passed (chosen after reading, so in-sample): about 6 / 16 / 23 slips a day return +16.7 / +9.2 / +5.9 pooled. Only the smallest is near the bar in 2026-27 (+31).
- 2026-27 has been read many times in this project. It is not clean.

## 1. What was run
- Value = f2.1 strict p_win x leg multiplier (PrizePicks, Betr: no per-leg price, so value = p_win). Variants `gate` (value only where p_win > the structure's leg break-even), `edge` (p_win - c/m), Betr `gate_red`.
- Break-even per leg, from the payout rules (2 / 3 / 4 / 5 / 6 picks):

| app, mode | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|
|PrizePicks and Betr Power / Perfect|.5774|.5503|.5623|.5493|PP .5466, Betr .5529|
|PrizePicks and Betr Flex|.618|.5774|.5503|.5425|PP .5421, Betr .5456|
|Betr reduced all-Less, Power / Flex|.603 / .667|.567 / .592|.577 / .574|.561 / .566|.563 / .557|
|Underdog Standard (x 1.0 leg)|.5345|.5358|.5373|.5493|.5529|
|Underdog Flex|-|.5539|.537|.5475|.5382|
|Sleeper, Fliff Max: p x multiplier needed|1.0|1.0|1.0|1.0|1.0|
|Sleeper Flex: p x multiplier needed|-|1.018|.979|.985|.976|
- Leg classes: PrizePicks regular half (PPH), whole (PPW), adjusted_odds half / whole at factor 1.00 **ASSUMED** (PPAH, PPAW), half incl. unknown side status (PPU), standard+adjusted (PPM); Underdog (no prediction-market legs, any structure); Sleeper; Fliff pick'em; Betr; Sleeper / Fliff boards derived from PP+UD lines without (d0) and with (dn) price noise.
- Lower / Higher / both; top 5/8/10/15/20 a day; 2-6 picks; 200 seeded random groupings and rank-adjacent; one leg per player, player/game caps as slate7; defects excluded (line <= 0, discounted PP lines).
- Controls on the identical pool: p_adj (baseline), p_adj x m, p_win alone, market p x m, random, published ranking (Sleeper, Fliff).
- **Variant count: 5,285 value-rule cells, 5,866 control cells, 12,771 paired differences, 6 portfolios.**
- Playability evidence exists for 2026-27 only. PP confirmed-open half-point Lower lines are few: PPH 2026-27 has slips on only about 28 days.
- Strict prices: from 2026-11-22 no market price exists at board time (X2_STRICT_R1), so the market control covers only 10-20..11-21 for PP/UD/Sleeper. f2.1 p_win is the strict variant.
- Settlement engine matched `research_x2_settle.settle_slip` on random slips (asserted at the start of every run).

## 2. Reference reproduced
UD Lower, value, 2-pick Std, top 10: 24-25 +9.2, 25-26 +9.7, 26-27 +26.5, pooled +11.9 [5.4, 19.0] (UDF2R7: +9.3 / +10.0 / +27.0, +12.1 [5, 19]). These use today's 3.5x. **As paid** (3x before 2026-02-20): -5.4 / +1.0 / +26.5, pooled +1.9 [-4.1, 8.5].

## 3. All structures, value rule, top 10 a day
Cells: ROI by season. "Rank" = Lower with rank-adjacent pairing. "-" = no data.

### Underdog (24-25 / 25-26 / 26-27)
| st | slips/d | Lower | Higher | Both | Rank |
|---|---|---|---|---|---|
|std2|2.9|+9/+10/+26|-3/-3/-33|+8/+8/+3|+20/+10/+18|
|std3|1.8|+9/+14/+40|+3/-10/-41|+8/+20/-12|+21/+21/+33|
|std4|1.5|+23/+28/+100|+5/-7/-68|+18/+29/+7|+40/+56/+76|
|std5|1.2|-6/+9/+92|+8/-31/-80|-8/+18/-36|+10/+52/+182|
|std6|1.0|-10/+71/+71|-30/-27/-100|-4/+52/-22|+3/+119/+254|
|flex3|1.8|0/+4/+22|-5/-8/-28|0/+6/-11|0/+7/+17|
|flex4|1.5|+16/+18/+69|+3/-8/-45|+11/+18/+10|+28/+31/+47|
|flex5|1.2|+3/+7/+69|+2/-18/-61|-3/+13/-7|+5/+28/+106|
|flex6|1.0|0/+64/+76|-16/-18/-84|+5/+50/+8|+11/+111/+189|

### PrizePicks regular half-point (24-25 / 25-26 / 26-27)
| st | slips/d | Lower | Higher | Both | Rank |
|---|---|---|---|---|---|
|power2|2.9|-11/-8/-18|-8/-15/-22|-12/-7/-18|-7/-3/-18|
|power3|1.8|-13/0/+16|-2/-9/-30|-10/+3/-20|+1/+12/+27|
|power4|1.5|-22/-8/-35|-2/-16/-35|-13/-18/-2|-14/-12/-29|
|power5|1.1|-23/+8/+45|+22/-20/-14|+11/-2/+45|-14/+49/-100|
|power6|1.0|-11/+9/-25|+74/-16/-27|+19/-1/+85|-38/+15/-100|
|flex2|2.9|-16/-13/-20|-13/-18/-23|-16/-13/-20|-13/-10/-23|
|flex3|1.8|-15/-7/-8|-9/-14/-25|-15/-7/-22|-10/-3/-6|
|flex4|1.5|-10/0/-34|0/-10/-26|-9/-8/-7|-3/+7/-25|
|flex5|1.1|-8/+9/+8|+12/-12/-7|+5/+3/+29|-11/+29/-37|
|flex6|1.0|-3/+13/-24|+53/-8/-10|+17/+12/+60|-30/+26/-60|

### PrizePicks whole lines, reported apart (not for live slips)
| st | slips/d | Lower | Higher | Both | Rank |
|---|---|---|---|---|---|
|power2|2.9|-9/-6/-7|-10/-10/-11|0/-3/-7|-3/-4/-9|
|power3|1.9|-4/+3/-6|-4/-4/-24|-4/+8/-18|+8/+20/0|
|power4|1.5|-5/+7/-31|-10/-6/-22|-4/+21/-38|+15/+11/+5|
|power5|1.2|-20/+12/0|+2/-16/-48|-16/+50/-28|-17/+62/+106|
|power6|1.0|-25/+32/-24|+12/0/-54|-42/+16/-56|-70/+130/-5|
|flex2|2.9|-13/-10/-10|-12/-12/-12|-7/-8/-10|-10/-9/-11|
|flex3|1.9|-11/-4/-10|-10/-8/-21|-8/-1/-17|-6/+4/-4|
|flex4|1.5|-4/+2/-19|-9/-6/-19|-3/+12/-24|+6/+5/-11|
|flex5|1.2|-11/+14/+6|+2/-8/-28|-3/+34/-16|-5/+39/+48|
|flex6|1.0|-22/+28/+3|+16/0/-30|-19/+18/-24|-48/+77/+17|

### PrizePicks adjusted_odds, factor 1.00 ASSUMED (26-27 first half / second half)
| st | half: Lower | Higher | Both | whole: Lower | Higher | Both |
|---|---|---|---|---|---|---|
|power2|-4/-10|-7/-2|-8/-4|-9/+1|-12/-12|-14/-13|
|power3|+23/-23|+17/+10|+25/+2|+7/+12|+1/+1|-15/-17|
|power4|-5/-3|+4/+2|+5/-1|+18/+9|-27/-9|-23/-13|
|power5|+66/+74|+71/+53|+17/+4|+55/+26|+16/+51|-27/-36|
|power6|+168/-96|+196/+110|+84/-50|+298/+36|+22/-15|+34/-93|
|flex2|-11/-13|-13/-10|-13/-10|-13/-7|-14/-14|-15/-14|
|flex3|+1/-17|+4/-3|+6/-3|-9/-1|-5/-6|-17/-12|
|flex4|-3/-1|0/+7|+8/-2|+5/+9|-19/-8|-14/-7|
|flex5|+38/+50|+43/+30|+13/+23|+20/+14|+8/+24|-16/-13|
|flex6|+134/-49|+136/+96|+69/-8|+196/+11|+18/+12|+12/-54|

Cells positive in both halves are mostly 5-pick (about 1.2 a day), plus whole-line 3-pick Power (+7 / +12, 1.9 a day). All are one season and rest on a factor nobody has verified (a discount below 1.00 lowers them). Not electable. PPU and PPM classes: no 2/3-pick Power or 3/4-pick Flex cell on any side is positive in all three seasons.

### Betr (25-26 / 26-27). Lower uses the reduced all-Less table (from stored quotes, not an official page)
| st | slips/d | Lower | Higher | Both |
|---|---|---|---|---|
|power2|2.9|-16/-11|-11/-1|-7/-4|
|power3|1.9|-5/+2|-5/+2|+8/+11|
|power4|1.4|-28/+10|-21/+31|-19/+8|
|power5|1.1|-8/-45|+12/-12|+2/+4|
|power6|1.0|+5/-24|-12/+88|+8/-64|
|flex2|2.9|-21/-16|-15/-8|-13/-10|
|flex3|1.9|-15/-7|-11/-6|-8/-2|
|flex4|1.4|-20/+4|-13/+18|-9/+10|
|flex5|1.1|-9/-22|+7/-3|+5/+10|
|flex6|1.0|-1/-18|-6/+64|+9/-30|

Best Betr lead: both sides, 3-pick Perfect top 10: +7.5 / +11.4, pooled +8.5 [-6.8, 25.0]. That is at the standard table. If mixed or all-Less slips are paid the reduced table it is +0.2 / +3.7, pooled +1.1. Not elected.

### Sleeper Max / Flex and Fliff Max (26-27 first half / second half)
| app st | slips/d | Lower | Higher | Both |
|---|---|---|---|---|
|Sleeper max2|2.8|-18/+3|-35/+4|-31/+15|
|Sleeper max3|1.8|-25/+10|-55/-23|-37/+27|
|Sleeper max4|1.4|-26/0|-76/0|-61/+39|
|Sleeper max5|1.1|-1/+51|-100/-83|-83/+113|
|Sleeper flex3|1.8|-21/+5|-40/-9|-29/+7|
|Sleeper flex4|1.4|-24/-1|-53/0|-38/+41|
|Sleeper flex5|1.1|-24/+22|-71/-34|-64/+48|
|Fliff max2|2.8|-15/-1|-27/+12|-19/-8|
|Fliff max3|1.8|-19/-14|-53/+63|-26/-15|
|Fliff max4|1.5|-33/-25|-60/+94|-62/-22|
|Fliff max5|1.1|+14/-17|-75/+517|-47/-19|

The value rule on multiplier apps picks long prices: Sleeper / Fliff value legs hit about 40% at about 2.4x, against 64% at 1.55x for the baseline rank. Six-pick cells are lottery noise and are omitted here (in the table).

### Fliff value v published ranking, same days (2-pick Max, 26-27)
| top N | published ROI [95%] | value Lower ROI | value minus published [95%] |
|---|---|---|---|
|5|+61.5 [29, 96] (h +48 / +72)|-2.8|-60 [-102, -20]|
|10|+29.4 [7, 54] (+17 / +40)|-7.8|-39 [-63, -15]|
|20|+21.4 [5, 38] (-5 / +41)|-0.1|-23 [-40, -7]|

Published strict variant: +58.6 / +29.7 / +19.7. 3-pick published +79 / +40 / +28 with intervals near or below zero at N 10, 20. Sleeper published: -0.2 / +5.2 / +1.7, not significant.

### Derived history (Sleeper, Fliff; value Lower 2-pick top 10; 24-25 / 25-26 / 26-27)
Fit of log multiplier on fair price + prop + side on 2026-27 real legs: Sleeper R2 .96 (residual sd .018), Fliff R2 .95 (.022).
| board | Sleeper | Fliff |
|---|---|---|
| no noise (d0) | -6.2 / -7.3 / +6.7, pooled -4.8 [-10.4, 1.2] | -1.3 / -4.5 / +13.0, pooled -0.7 [-6.9, 5.9] |
| noise draws (dn) | -3.7 / -6.7 / -0.4, pooled -4.5 [-7.6, -1.3] | +4.4 / +2.2 / +9.1, pooled +4.1 [1.0, 7.4] |

The noise is independent of outcomes, so a value rank harvests it by construction. Read d0: no value edge in history.

## 3b. Top N a day (Lower unless stated; ROI by season or half)
| set | 5 | 8 | 10 | 15 | 20 |
|---|---|---|---|---|---|
|UD 2p Std|+5/+9/+24|+8/+10/+26|+9/+10/+26|+5/+8/+21|+4/+11/+11|
|UD 3p Std|+0/+16/+18|+11/+22/+44|+9/+14/+40|+8/+15/+36|+1/+13/+16|
|UD 4p Flex|-5/+16/+23|+9/+19/+60|+16/+18/+69|+12/+21/+60|+3/+17/+32|
|PP half power3|-7/+1/+29|-12/+1/+10|-13/+0/+16|-15/-2/+15|-12/+2/+14|
|PP whole power3|-9/+5/-3|-5/+2/-8|-4/+3/-6|-7/-4/-20|-12/-11/-18|
|Betr both power3 (25-26/26-27)|-6/-4|+10/-3|+8/+11|-3/+18|-6/+15|
|Sleeper max2 (halves)|-8/+13|-14/+15|-18/+3|-19/+2|-25/+1|
|Fliff value max2 (halves)|-8/+3|-10/+3|-15/-1|-6/+9|-8/+8|
|Fliff published max2 (halves)|+48/+72|+33/+48|+17/+40|+7/+42|-5/+41|
|Sleeper published max2 (halves)|+5/-7|+5/+8|+15/-5|+5/+12|-4/+7|

Every cell's full risk row, all N, sides and pairings are in `x2_f2val8_out`.

## 4. Controls (value minus control, pooled, percentage points)
| cell (top 10) | value ROI | baseline p_adj | market | random | p_win alone |
|---|---|---|---|---|---|
|UD L std2|+11.9|+9.7 [1.8, 17.8]|+6.1 [-0.5, 12.5]|+17.6 [10.6, 24.2]|+4.3 [1.4, 7.2]|
|UD L std3|+16.1|+16.1 [1.0, 31.2]|+2.1 [-10, 15]|+26.9 [15, 39]|+7.2 [2.2, 12.8]|
|UD L flex4|+24.2|+24.4 [7, 43]|+11.4 [-2, 25]|+37.0 [24, 51]|+12.5 [5, 21]|
|PPH L power3|-5.1|-1.0 [-13, 12]|+4.0 [-6, 14]|+14.7 [5, 25]|same ranking|
|BE B power3|+8.5|+4.4 [-15, 24]|+27.0 [10, 45]|+34.7 [20, 52]|same ranking|
|Sleeper L max2|-8.7|-1.6 [-23, 22]|+9.9 [-23, 46]|+6.2 [-13, 28]|-2.6 [-23, 20]|
|Fliff L max2|-7.8|-5.9 [-27, 17]|+3.0 [-23, 29]|-0.4 [-20, 21]|-12.5 [-35, 11]|

UD by season against baseline (std2): +10.6 [-1, 22] / -1.1 [-14, 11] / +38.5 [20, 59]. The whole edge over baseline is 2026-27.

## 5. Search null, selection, walk-forward
- Shuffle null (100 permutations of outcomes within day x side x multiplier band). The named UD cells (2-pick Std, 3-pick Std, 4-pick Flex, top 10) each have per-cell p about 0.00 in 26-27 and pooled, but their family-wise p (against the best of the whole search) is 0.44-0.81. The reference cell (std2 top 10) was named before this run.
- Best cell of each family against shuffled best (family-wise p): UD .02 dev, .09 val, .10 26-27 and pooled; 26-27 Sleeper .02, Betr .02, PPM .03, PP adjusted .04, PP half .06, Fliff .08. The 26-27 cells that pass are mostly high-payout lottery structures on one season; pooled, Betr is .18 and PPM .17. None of this elects a 2/3-pick cell.
- Choose on development, read later (preferred structures, Lower): UD gate std3 top 8 dev +22.8, val +2.1, 26-27 +45.8. PPH gate power3 top 10 dev +9.2, val -7.9, 26-27 none. BE dev +22.3, val -1.0, 26-27 -4.4. Sleeper (4-pick Flex) h1 +25.5 to h2 +9.6 (27 slips). Fliff (3-pick Max) h1 +7.6 to h2 +67.8 (19 slips).
- Weekly walk-forward over preferred cells (24-25 / 25-26 / 26-27): UD -0.5 / +21.9 / +5.2; PPH -11 / -14 / none; BE - / +1.5 / +13.1; Sleeper -34.6; Fliff -6.1.

## 6. Underdog depth (value, Lower; spd = slips a day)
| set | spd | 24-25 / 25-26 / 26-27 | pooled [95%] | 26-27 halves | DD $ | lose days % |
|---|---|---|---|---|---|---|
|2p top10, once, cap|2.9|9/10/26|11.9 [5.4, 19.0]|46 / 2|67|46|
|2p top10, twice, no cap|9.4|8/8/21|10.0 [4.3, 16.5]|37 / -1|132|46|
|2p top15, once, cap|4.7|5/8/21|8.9 [3.7, 14.4]|44 / -7|85|46|
|2p top15, twice, no cap|14.4|3/10/16|7.8 [3.4, 12.6]|35 / -9|161|47|
|2p top20, twice, no cap|19.4|2/9/11|6.2 [2.4, 10.3]|27 / -9|216|49|
|2p top30, once, cap|10.3|3/7/7|5.3 [1.9, 8.7]|14 / -3|141|49|
|2p top30, twice, no cap|29.2|1/6/6|3.9 [1.1, 6.9]|15 / -5|258|47|
|3p flex top10 once|1.8|0/4/22|4.8 [-2, 12]|42 / -5|50|49|
|3p flex top30 twice no cap|18.5|-6/0/2|-1.9 [-5, 1]|11 / -11|459|56|
|4p flex top10 once|1.5|16/18/69|24.2 [11, 39]|114 / 2|51|60|
|4p flex top15 once|1.6|12/21/60|22.5 [11, 34]|103 / -4|52|62|
|4p flex top30 once|1.8|6/11/21|10.4 [2, 19]|39 / -5|73|65|
|4p flex top30 twice no cap|13.2|-1/9/17|5.7 [0.2, 12]|30 / -3|254|54|

ROI falls steadily with depth. 25-30 slips a day does not hold it: 2-pick top 30 is +3.9..+5.5 pooled and negative in the latest half. "Both sides" is weaker everywhere (2p top30: +2.0..+3.6; 26-27 negative). Flex with more slips is capped by the game caps: 3/4-pick do not add volume until legs are reused.

## 7. Recommendation
| app | best under the value rule | seasons positive | pooled [95%] | unproven |
|---|---|---|---|---|
|Underdog|Lower 2-pick Standard, top 10, one use, caps (about 2.9 a day)|3 of 3 at today's 3.5x; as paid 2 of 3|+11.9 [5.4, 19.0]|multiplier effect seen on 60 days only; latest half +1.6|
|Underdog (higher variance, picked in-sample)|Lower 4-pick Flex, top 10-15 (1.5 a day); Lower 3-pick Standard top 10 (1.8 a day)|3 of 3|+22..24 [11, 39]; +16.1 [4.5, 28]|same, plus selection after reading|
|PrizePicks|nothing|no|best preferred near 0 or below|adjusted_odds factor|
|Sleeper|nothing|no (negative first half)|-8.7 (2p top10)|Max bonus, Flex shares|
|Fliff|nothing from the value rule. Keep the published ranking 2-pick top 5/10|published: both halves, one season|+61.5 / +29.4|47 days, chosen on this data (FLIFFD7), no history|
|Betr|nothing|no|+1.1 at reduced table|all-Less table|

### Full risk rows (random pairing)
Run = median longest losing-day run (days); drought = median longest run of multi-game days with no winning slip; DD95 = bootstrap; bank = max(DD, DD95) / 0.25.
| cell | period | days | spd | ROI [95%] | profit $ | DD $ | run | lose % | drought | DD95 $ | bank $ |
|---|---|---|---|---|---|---|---|---|---|---|---|
|UD std2 t10|24-25|184|2.9|9.2 [-1.0, 19.5]|99|56|6|46|5|99|396|
| |25-26|190|2.9|9.7 [-1.1, 20.4]|106|57|6|47|6|106|424|
| |26-27|60|3.0|26.5 [6.7, 48.4]|95|30|5|45|3|62|249|
| |to Nov 8|19|3.1|32.4 [-3.1, 69.6]|38|17|3|40|2|47|190|
| |from Nov 9|41|3.0|23.7 [-0.3, 48.1]|58|29|5|47|3|79|315|
|UD std3 t10|24-25|161|1.8|9.1 [-7.4, 26.5]|53|66|12|70|17|132|528|
| |25-26|169|1.8|14.5 [-3.8, 33.6]|89|61|12|69|16|119|476|
| |26-27|54|1.9|40.4 [5.9, 75.5]|83|36|8|65|11|95|382|
| |from Nov 9|37|1.9|46.8 [2.5, 93.6]|66|33|7|63|9|90|358|
|UD flex4 t10|24-25|144|1.5|15.6 [-2.3, 34.4]|65|38|9|60|15|77|308|
| |25-26|148|1.5|17.6 [-3.3, 39.7]|76|47|9|62|22|78|312|
| |26-27|47|1.5|68.9 [23.9, 117.6]|99|24|7|54|6|44|174|
| |from Nov 9|32|1.5|57.3 [3.7, 117.3]|56|24|7|56|6|60|240|
|Fliff published t10|26-27|47|2.8|29.4 [6.9, 54.0]|386|112|4|44|3|344|1376|
| |to Nov 8|6|3.0|31.6 [-41, 115]|57|67|3|46|2|1026|4106|
| |from Nov 9|41|2.8|29.1 [4.3, 52.7]|329|111|4|44|3|348|1394|
|PP power3 t10 (best preferred, fails)|24-25|163|1.8|-12.9 [-25.0, 0.6]|-193|294|11|72|21|500|2000|
| |25-26|168|1.8|+0.3 [-14.6, 16.8]|4|222|12|70|14|385|1541|
| |26-27|28|1.2|+15.7 [-51.6, 94.8]|26|44|7|77|21|180|720|
| |pooled|359|1.8|-5.1 [-16.0, 5.2]|-163|400|13|72|27|380|1602|
|Betr both power3 t10, standard table|25-26|139|1.9|+7.5 [-10.5, 26.3]|39|70|9|66|13|140|560|
| |26-27|48|1.8|+11.4 [-16.3, 38.9]|20|30|6|64|11|114|456|
| |pooled|187|1.9|+8.5 [-6.8, 25.0]|59|70|10|66|23|122|488|
|Sleeper max2 t10 value|h1|34|2.8|-18.1 [-42.4, 10.3]|-87|160|7|69|7|1139|4556|
| |h2|26|3.1|+2.6 [-25.0, 33.9]|11|93|4|56|4|702|2807|
| |26-27|60|2.9|-8.7 [-28.0, 12.0]|-76|178|7|64|7|791|3163|
|Fliff max2 t10 value|h1|28|2.8|-14.7 [-40.4, 13.8]|-116|258|6|67|5|2235|8941|
| |h2|26|2.9|-0.6 [-29.0, 30.7]|-4|178|5|63|5|1727|6908|
| |26-27|54|2.9|-7.8 [-27.0, 12.6]|-120|292|7|65|6|1660|6640|

Against the ROI bar (>30% to Nov 8, >45% from Nov 9): UD 2-pick met before Nov 8 (+32, wide) and missed after (+24). UD 4-pick Flex meets both in point estimate, at about 1.5 slips a day.

## 8. Portfolios (player cap 2 shared across every app and set)
**V = one value-rule set per app, as asked** (failing apps included): V10 = UD 2p t5, PPH power3 t10, BE both power3 t10, Sleeper and Fliff 2p t5. V20 = UD 2p t10 + flex4 t10, PPH power3 t20, BE power3 t15, Sleeper/Fliff 2p t10. V30 = UD 2p t15 + flex4 t15 + 3p t10, PPH and PPW power3 t20, BE power3 t20, Sleeper/Fliff 2p t15.
**E = only what passed** (chosen after reading the results, so optimistic): E10 = UD 2p t10, 3p t10, flex4 t10, Fliff published 2p t10. E20 = UD 2p t20 (legs twice), 3p t15, flex4 t15, Fliff published t10. E30 = same with UD 2p t30 twice and Fliff published t20.
24-25 has no Sleeper, Fliff or Betr data; 25-26 none for Sleeper or Fliff, so early seasons are smaller books.

| port | period | spd | ROI [95%] | profit $ | DD $ | run | lose % | drought | DD95 $ | bank $ |
|---|---|---|---|---|---|---|---|---|---|---|
|V10|24-25|3.4|-7.5 [-18, 4]|-161|263|9|63|5|499|1996|
| |25-26|4.8|2.1 [-8, 14]|58|232|10|62|5|424|1696|
| |26-27|7.2|5.5 [-14, 27]|113|244|7|61|2|877|3508|
| |pooled|4.5|0.1 [-8, 9]|10|393|11|62|6|513|2052|
|V20|24-25|6.2|-1.0 [-8, 6]|-37|262|9|61|3|534|2134|
| |25-26|7.7|0.9 [-6, 8]|37|339|10|58|4|546|2184|
| |26-27|11.8|4.7 [-10, 22]|153|273|6|57|1|1068|4270|
| |pooled|7.6|1.4 [-4, 8]|153|444|11|59|4|584|2338|
|V30|24-25|12.0|-2.9 [-8, 3]|-198|412|8|55|2|796|3184|
| |25-26|13.8|1.9 [-4, 8]|150|445|8|54|2|671|2684|
| |26-27|20.9|0.9 [-9, 11]|53|343|5|53|1|1383|5530|
| |pooled|14.0|0.0 [-4, 4]|6|625|10|54|2|787|3147|
|E10|24-25|5.6|6.6 [-4, 17]|137|120|8|58|3|225|900|
| |25-26|5.6|12.5 [0, 25]|265|122|9|57|5|193|772|
| |26-27|8.1|31.2 [14, 49]|637|124|4|43|1|262|1047|
| |pooled|6.0|16.7 [8.9, 24.7]|1039|148|10|56|5|222|887|
|E20|24-25|15.5|3.7 [-3, 10]|211|178|8|54|2|344|1376|
| |25-26|15.2|10.2 [3, 17]|589|218|8|50|2|248|991|
| |26-27|18.4|17.2 [5, 30]|563|170|5|44|1|380|1520|
| |pooled|15.8|9.2 [4.7, 14.0]|1363|234|9|51|3|302|1207|
|E30|24-25|23.0|2.5 [-3, 7]|213|188|8|54|2|392|1570|
| |25-26|22.8|5.4 [0, 11]|467|281|8|51|3|350|1398|
| |26-27|26.9|12.0 [3, 22]|635|152|4|45|1|392|1567|
| |pooled|23.5|5.9 [2.1, 9.4]|1315|287|9|51|3|345|1380|

26-27 halves: V10 +4 / +7, V20 +7 / +3, V30 +1 / +1, E10 +28 / +34, E20 +20 / +15, E30 +8 / +17. The E halves are carried by the Fliff published set: the UD sets are near zero or negative in the second half.

### Exposure (max slips on one player / one game; worst day $ lost on one game)
| port | 24-25 | 25-26 | 26-27 |
|---|---|---|---|
|V10|2 / 2; -7|2 / 3; -9|2 / 6; -34|
|V20|2 / 5; -14|2 / 5; -16|2 / 15; -80|
|V30|2 / 8; -28|2 / 10; -32|2 / 21; -109|
|E10|2 / 5; -10|2 / 5; -10|2 / 10; -50|
|E20|2 / 20; -34|2 / 20; -38|2 / 23; -72|
|E30|2 / 30; -52|2 / 30; -52|2 / 28; -82|

On thin slates every slip can sit on one game (max share 100%). A game limit is needed before running any 20+ set.

## 9. Exact definition worth electing
Underdog, Lower, regular / lower_payout / higher_payout main lines (not alternate, side open, not special, not prediction-market), line > 0. Each day rank by f2.1 strict p_win x the leg's multiplier; take the top 10, one leg per player; 2-pick Standard, different teams and games, caps as slate7; $2. No gate needed. Fliff, unchanged: published ranking, 2-pick Max, top 5-10.

## 10. Hand checks (raw x2_legs rows)
| slip | legs | result |
|---|---|---|
|UD 2026-12-01|Zubac Q1 rebounds U2.5 (1.12x), actual 4, L; Antetokounmpo 1H points U15.5 (0.89x), actual 14, W|-$2.00, matches|
|PP 2025-12-01|Thompson pts+ast U12.5, actual 16, L; Collins U15.5, actual 12, W|-$5.00, matches|
|Fliff 2026-10-26|Antetokounmpo steals U0.5 (2.65x), 0, W; Ware threes U0.5 (2.40x), 0, W|$10 x (6.36 - 1) = +$53.60, matches|

## 11. Not proven, not done
- No in-app placement test of any new cell. PP adjusted_odds factor, Betr all-Less table, Sleeper bonus / Flex shares and Fliff void chain remain unverified in-app.
- No UD value history with real multipliers before 2026-27; it cannot be rebuilt from stored data.
- Derived boards test a fitted price, not the price the app showed. They use the stored (not strict) price to model the app.
- The published ranking has no derived history.
- Pairing is random or rank-adjacent only; no optimiser over pairs.
- No new online research was done in this study; it applies an already-found rule to stored data.
- "Seeded random" figures are means over 200 groupings; a single live grouping varies around them.
