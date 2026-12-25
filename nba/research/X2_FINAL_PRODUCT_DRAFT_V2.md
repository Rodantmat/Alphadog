# X2 FINAL PRODUCT - LIVING DRAFT, V2

This file continues `nba/research/X2_FINAL_PRODUCT_DRAFT.md` (file 1); the two are one document, and where they differ this later V2 wins.

Written 2026-12-24, about 17:10 PT (2026-12-25 01:10 UTC). Research only. Nothing here places a bet or changes a live system.

**Marks.** VI = VERIFIED INDEPENDENTLY. REP = REPRODUCED (stored result table matches the study). SS = SINGLE-STUDY. UV = UNVERIFIED. ROI is percent of stake, `[a, b]` is the 95% interval. Seasons: 24-25, 25-26, 26-27.

## 10. Updated one-page verdict (replaces the verdict at the top of file 1)

**Does anything meet your ROI bar (above 30% to Nov 8, above 45% from Nov 9; 25-30% a target, not a floor)? NO, on all five apps.** All five have now had an independent attack (UDV, FS, PPBV).

|App|Plain answer|Mark|
|---|---|---|
|PrizePicks|No. Under your half-point rule the top 10 LESS legs made -0.6% [-3.1, 2.1] over three seasons. No structure is reliably positive|VI|
|Underdog|No. Best lead: 2-pick Standard, top 10, +6.0 [0.6, 11.6] pooled (second study +6.4 [0.9, 12.0]). Out-of-sample intervals include zero and it fails multiple testing. Not proven|VI arithmetic; edge not proven|
|Sleeper|No. No edge shown (2-pick Max +10.0 [-5, 26], one season)|REP|
|Fliff|No. 2-pick Max prints +34 [11, 57], but one season, partly in-sample, one model form; December includes zero. Study judgment about +8 (-15 to +35)|REP; not proven|
|Betr|No. Top-5 legs +5.4 [0.1, 10.7] on one ranking input and one payout table only; fails multiple testing; no structure reliably positive|VI arithmetic; edge not proven|

- Cells that print above the bar (for example PrizePicks 5-pick Flex +64 [-18, 161] in 26-27, Fliff top-5 pairs +60 [30, 93]) are single-season, few-slip or post-hoc. They are not proof.
- **Nothing is certified for money.** Forward picks stored before tip: still 0.
- 25-30 slips a day is possible only by going past the top 10 legs, at about +1% with an interval that includes zero.
- What could still change this: playability audit (X2_PLAY_R1), final scoring v2 (X2_FINAL2), in-app reads, forward results from 2026-12-25.

## 11. What the system can honestly do today

Stakes: PrizePicks $5, Underdog $2, Fliff $10, Sleeper $5, Betr $2. Drawdown = typical / bad case (95th percentile) where the study gives both.

|App|Leg edge|Structure|Slips a day|ROI [95%]|Drawdown; losing days|Bankroll needed|Time to confirm forward|
|---|---|---|---|---|---|---|---|
|PrizePicks|None under live rule: -0.6 [-3.1, 2.1]|None. Reference only: 4-pick Flex, top 20, half-point|3.9|-4.7 [-11.0, 1.5]|$523 / $753; 61%|None to quote (measured ROI negative)|About 600 slate days to detect +3%|
|Underdog|Small, not proven: +3.7 [1.1, 6.4]; study judgment about +2|2-pick Standard, top 10, each leg once|4.6|+6.0 [0.6, 11.6]|$102 / $141; 53%|$496 if the measured edge is real; $737 if zero; $709 at the low end|About 600 slate days|
|Fliff|None by baseline rank; only price-aware ranking|2-pick Max, top 10, price-aware|4.7|26-27 only: +33.8 [11, 57]; Dec +20.3 [-13, 56]; judgment about +8 (-15 to +35)|$129 (second study $113 / $140); 40%|No study computed it. About $560 by the same 4x rule, only if the measured edge is real (my arithmetic)|60 game days and 500 legs (about 2 months); shows only above zero|
|Sleeper|None: -2.6 [-8.5, 3.0]|None proven. 2-pick Max shown for reference|4.6|+10.0 [-5, 26]|$88 (second study $97 / $142); 48%|None to quote|500 legs at 5 a day, about 100 slate days; cannot prove the 2-pick lead|
|Betr|Unproven: top 5 +5.4 [0.1, 10.7] standard table; about +2.4 on the reduced table|None. Reference: 3-pick Perfect, top 10, reduced table|2.6|-6.5 [-17, 5]|$116; 64%|None to quote|About 700 slate days at 5 legs a day|

- "Bankroll" = the size at which a bad-case 170-day drawdown stays under 25% of it (X2_PORT2_R1). Underdog's chance of a losing season is 13% if the measured edge is real and 50% if the edge is zero.
- Drawdowns are for the structure shown over the study's own span (three seasons for PrizePicks, Underdog and Betr; one for Fliff and Sleeper), so they are not like for like.
- Marks: Underdog VI (two loaders) with the edge not proven; PrizePicks and Betr VI (PPBV); Fliff and Sleeper REP, one season.

## 12. Slips a day versus ROI

### 12.1 Frontier: inside the top 10 versus diluted (X2_PORT2_R1, three seasons pooled, REP)

Mix: PrizePicks 5-pick Flex + Underdog 2-pick Standard + Betr 3-pick Perfect. Cell: slips a day; ROI [95%]; max drawdown; losing days; stake a day.

|Target|Top 10 only|To rank 20|To rank 30|
|---|---|---|---|
|5|4.7; +7.0 [-0.3, 15.0]; $139; 55%; $10|5.0; +1.2 [-4.2, 6.5]; $238; 58%; $12|5.0; +1.3 [-3.7, 6.4]; $281; 60%; $14|
|8|7.8; +5.3 [-1.2, 12.3]; $200; 54%; $17|7.9; +0.9 [-3.6, 5.4]; $252; 56%; $18|8.0; +1.4 [-3.1, 5.9]; $304; 58%; $21|
|10|9.3; +6.2 [-0.7, 13.6]; $242; 53%; $20|9.8; +0.7 [-4.0, 5.3]; $304; 55%; $23|9.9; +1.3 [-3.0, 5.5]; $310; 56%; $25|
|12|11.7; +5.4 [-1.0, 12.2]; $288; 54%; $25|11.1; +0.6 [-4.0, 5.1]; $314; 55%; $25|11.8; +1.3 [-2.7, 5.3]; $311; 56%; $28|
|15|13.4*; +5.3 [-0.7, 11.8]; $319; 54%; $29|14.9; +0.9 [-3.9, 5.5]; $399; 57%; $35|14.7; +0.8 [-3.3, 4.9]; $398; 56%; $35|
|20|13.7*; +5.5 [-0.5, 11.8]; $329; 54%; $29|19.5; +0.9 [-4.0, 5.5]; $478; 57%; $46|19.9; +0.8 [-3.4, 5.0]; $515; 57%; $50|
|25|13.7* (ceiling)|24.5; +1.0 [-3.8, 5.4]; $545; 57%; $57|24.4; +1.2 [-2.9, 5.2]; $518; 56%; $59|
|30|13.7* (ceiling)|26.7*; +0.8 [-3.8, 5.1]; $558; 56%; $62|29.3; +0.6 [-3.5, 4.8]; $654; 56%; $71|

*Target not reached. No row has an interval above zero.

**What 25-30 a day costs:** ROI drops from about +5.5 to about +1 or lower, dollar drawdown rises from $329 to $518-654, and daily stake about doubles. Expected profit a day falls: about $1.60 at 13.7 slips, $0.55 at 24.5, $0.43 at 29.3 (my arithmetic, stake x ROI; all three are consistent with zero).

### 12.2 Single-app and add-on frontiers

|Set|Slips a day|ROI [95%]|Drawdown|Note|
|---|---|---|---|---|
|Underdog 2-pick, top 10, legs once / twice / three times|4.6 / 8.9 / 13.9|+6.0 [0.6, 11.6] / +5.9 [0.6, 11.5] / +6.0 [0.6, 11.6]|$102 / $171 / up to $248|Same legs bet again: volume and risk, no new evidence|
|Underdog only, to rank 20 / rank 30|up to about 29|about +2.6 [-1.0, 6.2] / +2.3 [-0.8, 5.4]|not quoted|Diluted|
|Top 10 plus Fliff and Sleeper, 26-27 only|4.9 / 9.3 / 18.3 / 22.9|+19.5 [5, 35] / +20.8 [7, 35] / +21.3 [7, 36] / +19.7 [5, 34]|$104 / $126 / $189 / $242|UNPROVEN add-on; rests on Fliff, one season, partly in-sample|

## 13. Decisions (all options side by side)

### 13(a) PrizePicks line rule, with the attack's numbers (PPBV, VI)

A = half-point only, list refilled (your current rule). C = half-point only, no refill. W = whole lines allowed. T = whole allowed, tie-aware. Flat ROI per leg, top 10 LESS, availability-adjusted ranking.

|Option|24-25|25-26|26-27|All three [95%]|Legs|
|---|---|---|---|---|---|
|A half refilled|-3.2|+1.2|+2.9|-0.6 [-3.1, 2.1]|4,645|
|C half, no refill|-4.1|+3.6|+8.5|+1.1 [-2.3, 4.4]|2,871|
|W whole allowed|+0.8|+3.0|+8.6|+2.7 [-0.1, 5.3]|4,454|
|T tie-aware|-1.1|+1.3|+4.8|+0.6 [-2.0, 3.4]|4,586|

|Other ranking input, all three seasons|Half-point|Whole allowed|
|---|---|---|
|Plain baseline|-0.1 [-2.7, 2.4]|+2.0 [-0.7, 4.6]|
|Baseline v2.2|+1.7 [-0.7, 4.2]|+3.4 [0.7, 6.0] (one input of three, fails the 50-trial correction, p .24)|

|Slips, top 10, all seasons|Half-point|Whole allowed|
|---|---|---|
|3-pick Power|-1.8 [-11, 7]|+4.8 [-5, 15]|
|4-pick Flex|-2.3 [-12, 8]|+5.6 [-6, 17]|

- Under the live rule there is no edge. Whole lines score higher in every pooled row, but no result there is solid.
- In 26-27, re-ranked on props that existed in all seasons only, the top 10 is negative on every input (-2.3 / -3.4 / -4.3).
- PrizePicks "More only" (no LESS button) covered 16 / 27 / 24% of new-market lines in Oct / Nov / Dec against 4 / 3 / 2% of old ones (VI). So part of a new-market LESS list may not be bettable; X2_PLAY_R1 is open.

### 13(b) Which apps to play, at what count

|Option|Slips a day|ROI [95%]|Max drawdown; losing days|Proven?|
|---|---|---|---|---|
|No money until forward tracking passes|0|0|none|-|
|Underdog only|4.6|+6.0 [0.6, 11.6]|$102; 53%|No|
|Underdog only, legs twice|8.9|+5.9 [0.6, 11.5]|$171; 48%|No|
|PrizePicks + Underdog + Betr, player once|4.5|+5.6 [-0.5, 12.0]|$132; 55%|No|
|Same three, legs up to 3 times|13.7|+5.5 [-0.5, 11.9]|$329; 54%|No|
|All five|6.6 (12.6 in 26-27)|+13.7 [5.8, 21.9]; val (Feb-Jun 26) +4.3 [-9, 19]|$179; 52%|No: the excess over three apps is Fliff, 26-27 only|
|Diluted to rank 30|27.3|+0.3 [-2.9, 3.7]|$476; 53%|No|

### 13(c) Structures per app, and what to avoid (top 10, pooled; Fliff and Sleeper 26-27 only)

|App|2|3|4|5|6|Least bad / lead|Avoid|
|---|---|---|---|---|---|---|---|
|PrizePicks Power (half-point)|-7.3 [-14, -1]|+3.6|+8.0|+55.7|-67.7|None proven|2-pick Power and Flex; 5 and 6 Power (long streaks)|
|PrizePicks Flex (half-point)|-13.0|-5.6|+6.6 [-9, 23]|+35.2 [-3, 74], about 1 slip a day, 117 of 434 days|-39.9|4-pick Flex for tracking only|2-pick Flex|
|Underdog (2 = Standard, 3+ = Flex)|+6.0 [0.6, 11.6]|+0.8|+8.1 [-3, 21]|+4.4|-2.7|2-pick Standard|3+ Flex until the payout tier is re-read; no Power above 2 (your rule)|
|Betr Perfect (reduced table)|-11.5|-6.5|-10.0|-27.7|-51.0|None|All, until the table at placement is confirmed|
|Betr Flex (reduced table)|-17.5|-11.9|-6.6|-16.8|-26.4|None|2-pick Flex|
|Fliff Max|+33.8 [11, 57]|+52.3 [8, 102]|+55.9 [-8, 131]|+26.9|+19.1|2-pick, paper|Big sizes (noise)|
|Sleeper Max|+10.0 [-5, 26]|+17.6|+28.1|-13.7|-17.4|None|All, until proven|

- No cell without a printed interval lies wholly above zero; they either include zero or lie below it (for example PrizePicks 6-pick Power, -100 to -3).
- Betr standard table: several pooled cells are higher (for example 3-pick Perfect +3.9, 4-pick Flex +7.1) with no interval above zero in X2_PORT2_R1. PPBV found one standard-table cell above zero (6-pick Flex at 5 a day, +19.3 [1.7, 38.1]; +7.0 [-9, 24] reduced): one cell among many, not an edge.

### 13(d) Exposure caps

2-3 pick mix, three apps, pooled (X2_PORT2_R1, REP). This family's own dollar figures.

|Player cap across apps / leg uses|Cap on slips per game|Slips a day|ROI|Max drawdown|Losing days|
|---|---|---|---|---|---|
|1 / 1|none|4.6|+4.7|$219|58%|
|2 / 2|none|9.3|+4.2|$361|56%|
|3 / 3|none|13.9|+4.6|$482|56%|
|3 / 3|8|11.6|+4.8|$454|56%|
|3 / 3|5|8.7|+4.3|$427|58%|

All five rows include zero. The player cap sets the count; looser caps add dollars of drawdown, not ROI.

|Other exposure rule|Effect|Source|
|---|---|---|
|Underdog player cap|no ROI cost; drawdown 49 to 37 units|X2_UD_CAPS (SS)|
|Underdog team cap|costs 5-8 points|X2_UD_CAPS (SS)|
|Your current rules: PrizePicks player in at most 2 slips; Underdog drop a slip sharing 2+ players; Sleeper/Fliff 4+|keep, tighten to 1, or loosen to 3: see rows above for the count and drawdown effect|-|

### 13(e) Forward paper tracking per app

The registry holds 57 rule rows; 37 are marked computable (was 32), 20 are not (R10, R13-R29, R46, R47). R52 is computable but will likely show "input missing" while sportsbook rows are stamped after the app boards. 200 pick rows exist, all for 12-22 and 12-23, stored after the fact and labelled pre-freeze: **none is forward evidence.**

|App|Rules to follow|Pass bar|Length and what it can show|
|---|---|---|---|
|PrizePicks|R32 (live rule, top 10), R48 (whole allowed), R30/R31, R39|No registered bar|30 slate days: plumbing only. About 350: 54.5% vs 52.4%. About 600: +3%|
|Underdog|R49 (pick list), R54 (2-pick), R55/R56 shadows|No bar beyond day-clustered per-leg ROI|About 600 slate days (more than 3 seasons at 170 days)|
|Fliff|R40-R43|60 game days and 500 legs, lower bound above zero, beats random at p < .01|About 2 months; a pass does not show 30-45%|
|Sleeper|R44/R45 (hypothesis only; does not test the 2-pick lead)|same FS bar|about 100 slate days|
|Betr|R50 (ranks 1-5 are the lead), R36, R51|No registered bar|About 700 slate days at 5 legs|

Options: (1) track all, no money [costs nothing but time]; (2) track Underdog and Fliff only; (3) stake before a pass [the risk is unmeasured: every pooled edge above may be zero].

### 13(f) Pipeline switch to baseline v2.2 and new final scoring

|Option|Measured|Open|
|---|---|---|
|Keep old pipeline|log loss .741 on PrizePicks 26-27|known defects stay|
|Switch baseline only|.741 > .702 (market .692)|back-data rebuild; refit rounding size; not a betting probability|
|Baseline plus final scoring v2 (X2_FINAL2, form S)|Log loss, lower is better. Development: S .59417, market .59489, v2.2 .60610. Validation: S .53552, market .53695, v2.2 .54536 (SS)|**26-27 not read; PH.** Gain over market is small (.0007 / .0014); no profit shown|
|Shadow beside the old|no risk|daily scorer still on `x2_base2`|
|Patch step 4b only|log loss -.0008 all, -.0027 adjusted|small gain|

The caller's "baseline v2.3" stays a placeholder: passed its own test (log loss -.0004 to -.0009), not adopted.

### 13(g) Price capture before the boards (production change, yours to make)

|Option|Odds API credits (shared)|Effect|
|---|---|---|
|Move `capture_odds_props.py` before the first board scrape (study's recommendation)|0 extra|every board has a price at or before it; lets R52 score|
|Add a second pull before boards|about 150 a day, about 4,500 a month (estimate from the script, not a bill)|both timings kept; needs its own label|
|Keep order, "latest at scoring time"|0|line may have moved by then|
|Keep order, strict rule and rebuild|0|on the 12-23 pattern 14,348 of 20,696 priced legs lose their price|
|Leave as is|0|research and production prices differ on four apps|

### 13(h) Old-data retirement (nothing deleted; database now 85 GB)

|Option|Frees|Condition|
|---|---|---|
|Delete nothing|0|-|
|Step A, 6 duplicate indexes|9.1 GB|rebuildable|
|Step B, tables B1-B6|about 2.8 GB|checklist and trash schema first|
|A + B|about 11.9 GB|same|
|Step C, after the switch|about 33.7 GB|live readers not moved yet|
|Step D|about 2.8 GB|see plan|

Sizes as in file 1 section 6(f); not re-measured except the database total.

### 13(i) In-app confirmations needed before any money

|App|To confirm|State|
|---|---|---|
|PrizePicks|LESS offered on the selected legs; payout on new-market Unders; did-not-play threshold; overtime|open (PLAY_R1; stored quotes match the standard table 2-5 picks every time, 6-pick 34 of 35)|
|Underdog|4-pick Flex 1.4x or 1.2x; 1.0x on each leg at entry; whether "Prediction" legs are flagged and allowed|in-app read 12-23 showed 1.4x; rest open|
|Betr|all-LESS table at placement and on settlement|open (October quotes reduced, 12-24 screen standard)|
|Fliff|acceptance, limits, multiplier at submit, coin type, void chain|UV|
|Sleeper|Flex tiers, multiplier at submit|UV|

The in-app read is blocked (no tab group on the desktop). No real placed or settled entry has been checked on any app.

## Appendix A (continued). Corrections and superseded numbers since file 1

|#|Old (file 1)|New|Source|
|---|---|---|---|
|22|Forward picks in `x2_fwd_picks`: 0|200 rows, all stored after the fact for 12-22 / 12-23; forward picks still 0|SQL today|
|23|57 rules, 32 computable|57 rules, 37 computable (R52-R56 code added)|X2_FORWARD_REGISTRY; SQL|
|24|PrizePicks half-point refilled top 10: -3.2 / +1.2 / +1.5|-3.2 / +1.2 / +2.9; all -0.6 [-3.1, 2.1]|X2_PPBV_R1|
|25|PrizePicks whole top 10 26-27: +8.8; pooled +2.7 [-0.2, 5.4]|+8.6 (547 legs); +2.7 [-0.1, 5.3]|X2_PPBV_R1|
|26|PrizePicks and Betr not independently attacked|Attacked: PrizePicks no edge under live rule; Betr unproven|X2_PPBV_R1|
|27|Betr top 5 pooled +5.6 [0.6, 10.5]|adj +5.4 [0.1, 10.7]; final-HP +5.6 [-0.1, 11.1]; other inputs include zero|X2_PPBV_R1|
|28|Every Betr structure negative in Feb-Jun and 26-27|Not true as a general statement; sign flips with input, pool and payout table|X2_PPBV_R1|
|29|PrizePicks 5-pick Flex top 30 26-27, half-point: +1.9|Depends on ranking input: -2.3 / +20.1 / +20.2; v2.2 pooled +8.1 [0.2, 16.2] is one of 12 cells with a negative 24-25: a lead only|X2_PPBV_R1|
|30|Best three-app set at 25-30 slips: +3.2 (26-27)|Pooled three seasons +0.6 to +1.2 at 24-29 slips|X2_PORT2_R1|
|31|Underdog 2-pick top 10 pooled +6.4; 26-27 +12.1|Second loader: +6.0 [0.6, 11.6]; 26-27 +8.7 [-6, 25]|X2_PORT2_R1|
|32|Fliff 2-pick +35.2; Sleeper +11.6|+33.8 [11, 57]; +10.0 [-5, 26]|X2_PORT2_R1|
|33|Database 84.5 GB|85 GB|SQL today|
|34|"New markets: LESS closed far more often" (hand-off wording)|True for PrizePicks only. Betr new props: More-only 3% in Nov-Dec vs 25-29% on old props (19% vs 31% in Oct)|SQL on `x2_ppbv_out`|

## 14. Reliability ledger (every defect recorded in the study)

|#|Defect|Status|
|---|---|---|
|1|Bovada prices mislinked (1,084 legs)|excluded in builder; capture script OPEN|
|2|Legs not deterministic (68,812 rows, 40 dates)|FIXED, with before-images|
|3|Builder broken 17:21-17:33 UTC 12-24|FIXED|
|4|v2.0 position taken from later box scores; team from last game; duplicate team-change rows|FIXED in v2.2|
|5|Same-day box rows in universe (src=3, `asof_universe`)|FIXED in v2.2; OPEN in `x2_base2` (filter needed)|
|6|`min_std` is a mean|FIXED by added columns (old kept)|
|7|Injury snapshot 1 h late in daylight time|FIXED by added `_tzfix` columns in x2 signals; OPEN in the source table|
|8|Traded, not-yet-debuted player on old team|FIXED by added columns|
|9|Rest gates off by one|FIXED in layer-2|
|10|`rest_days` means calendar days since last game|OPEN (name only)|
|11|Market probability uses 11 books, 7 columns stored|OPEN|
|12|Signal backfill hook never run on real data; table bloated 111 to 255 MB|OPEN|
|13|Injury `_w_tzfix` cut falls after some 26-27 boards (up to about 6 minutes)|OPEN (LEGRANK)|
|14|Phantom roster-only players in 26-27 minutes-risk features|OPEN|
|15|26-27 prices stamped after the board (51.9% of priced legs)|OPEN (13g)|
|16|26-27 sportsbook rows to 11-21 are backfilled|OPEN (cannot recreate live)|
|17|24-26 legs captured before the availability cut-off; 1 in 4 to 1 in 5 later had a lower line|limit; OPEN|
|18|24-26 PrizePicks goblin/demon multipliers modelled; Underdog 24-26 multipliers assumed 1.0; Betr no per-leg prices|OPEN (not stored)|
|19|Baseline far over-confident at the top (PrizePicks 26-27 predicted 72-83% Under, hit 59-62%)|OPEN|
|20|Old pipeline step 4b drops the injury adjustment|OPEN, patch written|
|21|Old payout defects D1-D9 (file 1 section 6h)|OPEN|
|22|Goblin/demon ROI board shows bets negative at the real quote; stored values do not reproduce|OPEN, awaiting you|
|23|Fliff 2-pick with one void refunded in the pricing function instead of paying the survivor|corrected in the FS study; shared function OPEN (UV)|
|24|Study script bugs `z.lt` (FS), `U.lt` (STRICT)|OPEN|
|25|Refit rounding differences across runners (v2.2)|OPEN, size not measured|
|26|Daily scoring still on `x2_base2`; monthly minutes refit differs slightly (hp max .0257)|OPEN|
|27|R26-R29 freeze time was a hand-set constant|recorded in audit note; no pick affected|
|28|R52 cannot score while books are captured after boards; R10, R13-R29, R46-R47 not computable|OPEN|
|29|Period-log inputs stop 12-10; no dunk data after 12-12|OPEN|
|30|Parlay props capture maps by market key only|OPEN|
|31|File 1 stated 0 rows in `x2_fwd_picks`|FIXED here (A22)|
|32|Process: git/gh outside the bridge; second Chrome tab group; disk filled by clones; agents idle 02:20-10:49; push storm starved the pages deploy|disk and pushes FIXED; the rest recorded|
|33|Production "NBA Final Chain" verifier failure 12-24 22:13 UTC|OPEN, not verified, not an x2 object|

## Appendix B (continued). Unresolved contradictions

|#|Contradiction|State|
|---|---|---|
|4|Betr all-LESS price at placement, reduced vs standard|unresolved|
|5|Underdog 4-pick Flex 1.4x (app read) vs 1.2x (third party)|unresolved|
|6, 9|Studies rank by different inputs (adjusted, plain, v2.2, final HP); v2.2 looks better on PrizePicks half-point and worse on Betr 26-27|unresolved; no input shown better|
|7, 11|Fliff baseline rank negative, price-aware positive, independent model about -2|unresolved|
|8|Half-point vs whole lines: pooled adj -0.6 vs +2.7; v2.2 +1.7 vs +3.4|direction holds, size depends on input|
|10|Underdog top 10 26-27: +6.0 / +5.1 / +4.3 across studies|unresolved|
|12|Forward length: 108-160 vs 350 vs 600 slate days|different target effects (my reading)|
|13|Whether 12-25 picks get stored before tip|unknown until 12-25 17:00 UTC|
|15|Fliff baseline top 10 LESS 26-27: +3.5 [-2.7, 9.3] (LEGRANK) vs -3.4 [-9.7, 2.9] (UNPR); Sleeper -4.4 vs -2.6|new, unreconciled|
|16|Underdog 2-pick 26-27: +12.1 (UDV) vs +8.7 (PORT2)|both include zero|
|17|PrizePicks 26-27 5-pick Flex from -2.3 to +64 depending on pool, input and grouping|few slips; do not use any of them|

## 15. Open streams and placeholders

|Stream|State on 2026-12-24 evening PT|
|---|---|
|X2_FINAL2, final scoring v2 on v2.2|PH. Design chosen; 26-27 result not in the doc. `x2_final2_*` tables exist, not read here|
|X2_PLAY_R1, was LESS really offered|PH. `x2_play_*` tables exist, no doc, not read|
|Baseline v2.3|PH, not adopted|
|In-app read|PH, blocked|
|Forward results from 2026-12-25|PH, none yet|

## Appendix C (continued). Spot checks for V2 (read-only SQL, about 01:08 UTC 12-25)

|#|Check (table)|Result|
|---|---|---|
|49|`x2_legrank_out`: G1, G2, G3, G7, G8, G9, G10 26-27 ROI (-1.6, -7.0, +3.5, +9.0, +2.5, -1.5, +6.2)|match|
|50|`x2_legrank_out`: plain ranking PrizePicks top 10 +8.8 [0.7, 16.6]; top 3 above both trained top-3 lists|match|
|51|`x2_ppbv_out`: PrizePicks half top 10 by season and all (-3.2 / 1.2 / 2.9; -0.6)|match|
|52|`x2_ppbv_out`: PrizePicks W, plain and v2.2 rows; C and T values taken from the table (study prints them only in part)|match|
|53|`x2_ppbv_out`: Betr top 5 for four ranking inputs, W and H|match|
|54|`x2_ppbv_out`: risk at 5 a day, PrizePicks Power/Flex 3-5 and Betr Flex 4/6 (ROI, drawdown, losing days)|match|
|55|`x2_ppbv_out`: PrizePicks More-only share new / old props by month|match|
|56|`x2_ppbv_out`: "new markets closed more often" for Betr|**not reproduced** (opposite in Nov-Dec)|
|57|`x2_port2_out`: portfolios P01, P02, P07, P08, P11, P12 (ROI, slips, drawdown, losing days)|match|
|58|`x2_port2_out`: frontier, all 24 cells of 12.1|match (20-slip top-10 upper bound stored 11.8, doc 11.9)|
|59|`x2_port2_out`: Underdog 2-pick by season and pooled, drawdown $102 / $141|match|
|60|`x2_port2_out`: PrizePicks Power 2/3 and Flex 4/5, Betr Perfect 3 and Flex 4, Underdog Flex 3, Fliff and Sleeper 2-pick|match; other structure cells not re-checked|
|61|`x2_port2_out`: bankroll P02, P07, P08, P11, P12|match|
|62|`x2_port2_out`: exposure caps (slips, drawdown)|match; cap-1 ROI stored 4.69, study prints 4.6|
|63|`x2_fwd_rules`: 57 rows, 37 computable|match|
|64|`x2_fwd_picks`: 200 rows, all pre-freeze, 0 forward|checked (contradicts file 1, see A22)|

Not re-checked: Underdog-only rank 20 / 30 rows, the Fliff/Sleeper frontier row, PORT2 Kelly figures, X2_FINAL2 log-loss table, SIGFIX cell sizes, file 1's tables.
