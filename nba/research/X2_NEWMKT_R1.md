# X2 NEWMKT R1: is there an edge where no sharp price stands behind the app line? (research only)

## PRE-REGISTRATION (committed after development 2026-10-20..11-30, before the final run on 2026-12-01..)
All rules: one leg per player per day, voids stay in the ranking (excluded from ROI), eligible legs = PrizePicks/Betr/Fliff regular,
Underdog main lines with a captured modifier, Sleeper/Fliff main lines. Break-even: PrizePicks 3-pick Power, Betr 3-pick Perfect,
Underdog standard-3 / modifier, Sleeper/Fliff 1/multiplier. base = availability-adjusted baseline probability; hp = final HP; ev = base/be - 1.
"Unpriced" u1 = no sharp price at the exact line; u3 = market the app did not offer before 2026-07-01. Pooled = five apps (fliff_sb left out: same lines as Sleeper).

| # | rule | side | pool | rank, N a day | dev ROI | is December unseen? |
|---|---|---|---|---|---|---|
| 1 | pp_newmkt_under | U | PrizePicks u3 | base, 10 | +8.9 | NO: X2_UNDER saw five of these markets inside its December total |
| 2 | betr_unpriced_under | U | Betr u1 | hp, 5 | +10.2 | NO: the Betr study's final test covered December with a near-identical rule |
| 3 | pooled_shooting_under | U | pooled, shooting-volume, u1 | base, 10 | +9.3 | PARTLY (PrizePicks part seen) |
| 4 | pooled_unpriced_under | U | pooled u1 | ev, 10 | +12.5 | YES as a pooled rule |
| 5 | pooled_newmkt_over | O | pooled u3 | ev, 10 | +9.0 | YES |
| 6 | pooled_period_under | U | pooled period props | ev, 20 | +6.3 | PARTLY (period study split single-app cells by December) |
| 7 | pooled_defense_unpriced_under | U | pooled stl/blk/stocks/dreb/oreb, u1 | ev, 10 | +10.5 | YES as a pooled rule (some single-app cells seen) |
| 8 | pp_newmkt_over | O | PrizePicks u3 | base, 5 | +13.4 | YES |

Pre-declared contrasts (not rules): rule 1 and rule 4 applied to PRICED legs (c1_priced, c4_priced).

Selection warning: these eight were picked from about 4,600 development cells; development ROI is biased upward.
Note: another job was repairing p_mkt for 2026-10-20..11-21; "unpriced" flags in development may shift slightly.

## FINAL TEST (2026-12-01..12-22 graded, 20 slate days, run once: workflow run 51636353565)

| rule | legs | hit | break-even | flat ROI | 95% day-clustered | without best 3 days | random legs, same cell | verdict |
|---|---|---|---|---|---|---|---|---|
| 1 pp_newmkt_under | 184 | 61.4 | 55.0 | +11.6 | -2.2 .. 25.7 | +3.0 | -7.0 (p .002) | positive, not proven; not unseen |
| 2 betr_unpriced_under | 94 | 54.3 | 55.0 | -1.4 | -20.5 .. 17.2 | -10.3 | -10.6 (p .17) | FAILS |
| 3 pooled_shooting_under | 189 | 57.7 | 55.0 | +4.8 | -9.6 .. 18.3 | -3.5 | -7.8 (p .03) | weak, not established |
| 4 pooled_unpriced_under | 185 | 60.5 | 54.3 | +11.9 | -0.3 .. 23.7 | +5.3 | -8.0 (p .001) | borderline |
| 5 pooled_newmkt_over | 191 | 58.6 | 54.2 | +8.3 | -4.4 .. 21.1 | -0.1 | -8.8 (p .002) | positive, not proven |
| 6 pooled_period_under | 382 | 54.5 | 55.0 | -0.7 | -7.0 .. 5.8 | -5.0 | -5.7 (p .12) | DEAD |
| 7 pooled_defense_unpriced_under | 183 | 64.5 | 54.0 | +19.8 | 4.2 .. 35.3 | +10.5 | -2.7 (p .0005) | only interval above zero |
| 8 pp_newmkt_over | 92 | 63.0 | 55.0 | +14.6 | -3.2 .. 33.4 | +1.5 | -7.4 (p .013) | positive, thin |
| c1_priced (control) | 196 | 55.6 | 55.0 | +1.1 | -8.7 .. 10.3 | -3.7 | -7.9 | |
| c4_priced (control) | 196 | 57.1 | 53.8 | +6.4 | -3.9 .. 15.5 | +1.9 | -9.0 (p .008) | |

Same-price shuffle gives nearly the same nulls (rule 4: -5.4, p .006; rule 7: -3.1, p .0005). Voids removed before ranking changes ROI by under 4 points.
Multiple testing: with 8 rules, rule 7 is at the edge (normal approximation from its interval: one-sided p about .006 vs .05/8 = .006).
The priced controls improved too (c1 dev -4.5 to +1.1; c4 -0.5 to +6.4). The unpriced-minus-priced gap in December (about 10 points for rule 1, 5 for rule 4) was not tested as a paired difference and each interval is +/-10 to 14.
Predicted probability of the top picks is far above what happens (rule 1 development: base 75, hit 60). Use the probabilities for ranking only.

### Slip break-evens (research_x2_pricing.breakeven), December hit per app subset, legs treated as independent
Clears all of 2-6 Power and 3-6 Flex: rules 1, 7, 8 (PrizePicks); rules 4, 5 (Betr and PrizePicks parts). Rule 3: PrizePicks all, Betr all but Power-2/Flex-3.
Rule 2 clears only Betr Flex-5. Rule 6 clears Underdog only (bars 53.5-55.4), not Betr or Sleeper.
No slip was simulated with real same-game correlation or Betr's same-team block. These are leg hit rates against bars, not realised slip ROI.

### Per week (week starting; hit / flat ROI). 12-21 is three days.
| rule | 11-30 | 12-07 | 12-14 | 12-21 |
|---|---|---|---|---|
| 1 | 57.4/+4.3 | 65.2/+18.5 | 57.8/+5.1 | 75.0/+36.3 |
| 2 | 57.1/+3.8 | 40.0/-27.3 | 61.3/+11.4 | 60.0/+9.0 |
| 3 | 61.0/+10.9 | 54.4/-1.2 | 55.4/+0.6 | 63.2/+14.8 |
| 4 | 57.1/+5.7 | 63.8/+17.1 | 58.1/+7.4 | 70.0/+30.7 |
| 5 | 50.0/-6.9 | 64.6/+18.4 | 53.7/-0.8 | 85.0/+56.9 |
| 6 | 56.6/+2.0 | 47.9/-12.9 | 56.6/+4.4 | 56.8/+4.1 |
| 7 | 61.8/+12.9 | 54.6/+2.4 | 70.8/+32.4 | 73.7/+36.9 |
| 8 | 59.3/+7.7 | 65.2/+18.5 | 59.4/+7.9 | 80.0/+45.4 |

No rule band shows decay to zero through 12-23 (rules 2 and 6 were simply not there in December).

### Concentration by prop (December, n>=8, hit/ROI)
- Rule 1: the two largest props LOSE (fga 41 legs 54/-3, fg2a 36 legs 47/-14, fta 14 legs 43/-22). Gains come from dreb, fg3a, fg2m, fgm, fantasy (15-21 legs each).
- Rule 7: dreb@PrizePicks 56 legs 71/+30 and oreb 16 legs 88/+59 carry much of it; blk 33 legs +5, stocks +11..+31, stl 15 legs -15.
- Rule 8: fg2a -29; fga, fg3a, oreb positive on 12-18 legs.
Prop-level cells are too small to select on.

## WHY: THE LINES ARE NOT BIASED HIGH (the proposed mechanism is rejected)
Under rate excluding pushes, all lines, 10-20..12-22:

| app | priced | unpriced new market | unpriced old |
|---|---|---|---|
| PrizePicks | 51.8 | 51.4 | 51.5 |
| Betr | 53.3 | 53.3 | 53.3 |
| Underdog | 52.1 | 53.5 | 60.6 (price-skewed modifiers, not an edge: ROI negative) |
| Sleeper | 51.7 | 52.1 | 50.5 |
| fliff_sb | 51.6 | 53.1 | 50.4 |
| Fliff | 51.7 | none | 51.0 |

- Mean actual minus line in new markets is +0.04..+0.16 units (the line is not too high on average).
- Weekly Under rate slope: priced -0.22 points/week (-0.59..0.11), new markets -0.22 (-0.54..0.11). No differential learning. Betr new -0.49 (-0.93..-0.01) is the only new-market slope excluding zero.
- App line minus baseline median in new markets fell from 0.6-0.8 units (week of 10-19) to 0.0-0.2 (December). Priced props fell too (PrizePicks pts 0.80 dev, 0.24 Dec), so this is likely the baseline settling early season as much as apps adjusting. It cannot be separated.
- High Under rates with a playable Under: PrizePicks dreb 54.5/53.6, fg2m 54.9/53.6 (dev/Dec). Betr pf 61/59, reb_q1 59/60, fgm are More-only for most or all cards, so not bettable Under. tov 46-48 on PrizePicks (lines LOW).
- What is real: ranking. The baseline picks better than random legs of the same app-day-prop-side. Unselected unpriced legs lose 5-20% flat in December on every app and side.

## Artefact checks
- AUC, Under side, December (unpriced vs priced, base): PrizePicks .538/.503, Betr .534/.494, Underdog .652/.534 (price skew), Sleeper .588/.538, Fliff .637/.536. Restricted to new markets (u3) the gap is smaller: PrizePicks .541/.511, Betr .536/.494, Sleeper .552/.557 (none).
- Final HP adds almost nothing on unpriced new markets (PrizePicks .541/.541, Betr .536/.536). The earlier HP lift claim for unpriced lines is not reproduced for new markets.
- Half vs integer lines (development, PrizePicks unpriced Under): half 51.4 vs integer 50.9 hit. No half-point artefact of note. PrizePicks new markets are 26-52% integer lines (pushes void).
- Ranking unpriced legs by raw probability across apps picks Underdog price-skewed legs (development ROI -6.5..-9.8); rank by EV against the leg's break-even.
- Copies: share of unpriced legs with the identical line on another app: PrizePicks 35%, Betr 49%, Underdog 34%, Sleeper 79%, Fliff 97%, fliff_sb 99.95%. Sleeper and fliff_sb are one bet. Pooled rules take one leg per player per day.
- Sides: Betr board shows More-only fgm, ftm, personal_fouls, reb_q1 and alternates; Underdog stl is Over-only in December. PrizePicks side availability in the feed is uneven (fantasy 94 O / 29 U on one snapshot). Not verified in the apps beyond X2_BETR_APP_READ.

## Inventory, December (eligible legs a day, Over/Under; 22 days; u1 share 100% for all new markets)
- PrizePicks (new ~446 O / 339 U): fga 66/46, fantasy 65/40, fta 42/39, fgm 49/38, fg2a 52/37, fg3a 49/34, ftm 31/29, fg2m 33/26, oreb 24/21, dreb 21/15, pf 14/14. tov 20/20 is unpriced all day but not new. Every day. quarters_with_N+, combos, dunks, double_double: no eligible regular legs.
- Betr (new ~417 O / 284 U): pra_h1 61/61, pts_h1 57/57, fg3a 45/45, fg2a 42/42, fg2m 29/29, fta 22/22, fantasy 20/20, pts_q1 16/8; More-only: fgm 46/0, pf 37/0, ftm 22/0, reb_q1 20/0. fga stopped (7 of 33 development days, none in December).
- Underdog (new ~133 O / 125 U): reb_q1 47/46, pts_q1 41/34, fantasy 28/28, pts_h1 14/14, ast_q1 3/3. Sparse in development (pts_h1 21 of 40 days), daily in December.
- Sleeper (new ~201 O / 199 U): fantasy 76/74, pts_q1 63/63, reb_q1 41/41, ast_q1 21/21.
- fliff_sb (~125 O / U): pts_q1, reb_q1, ast_q1 (same lines as Sleeper). Fliff pick'em: NO new markets; unpriced only stocks 93%, stl 68%, blk 67%.
- Old props unpriced share December: PrizePicks pts/pra 41%, pr/pa 57%, stl/blk/stocks 92-98%; Betr pts 46%, stl/blk/stocks 78-92%; Underdog pts 20%, stocks 94%.
- Unpriced definitions: u2 (no sharp market for the prop that day) is the same set as u3 except PrizePicks/Betr tov, which is u2 only.
- Multipliers/source: PrizePicks regular = table constant (goblin/demon modelled, excluded). Betr none captured per leg (standard table). Underdog, Sleeper, Fliff captured. Grading 88-99%.

## Capacity and practicality
- Top 10 a day = 10 players, about 4-5 games and 6 teams, up to 4-5 legs in one game on average (strong correlation; Betr blocks same-team-only slips). About 115-125 distinct players in 20 days; top 10 players take 20-26% of legs.
- No entry or stake limits on these markets found in repo docs (search was not exhaustive). Unknown whether apps cap them.
- A daily job must capture per leg: app, player, prop, line, both sides' availability, line type, multiplier/modifier, snapshot time; sharp price presence at the exact line (to set u1); availability-adjusted baseline run after injury news; then verify the Under is actually selectable before entry.

## Measured vs assumed
Measured: leg hit rates, flat ROI against stated break-evens, controls, line-vs-result bias, weekly trend. Assumed: break-even tables are what the apps pay on these markets (Betr confirmed in X2_BETR_APP_READ for all-LESS; others not re-checked); feed sides are playable; legs independent for slip bars; flat per-leg ROI = slip value. Not verified: in-app availability on PrizePicks/Underdog/Sleeper, app limits, payout changes on correlated or new-market legs, anything outside one season.

## Bottom line
"Unpriced" alone is not an edge. The apps' new lines are no softer than priced ones. The baseline ranks well there, and the top of that ranking was profitable in December for several rules, strongest on unpriced defensive stats (+19.8, lower bound +4.2) with pooled unpriced Unders next (+11.9, lower bound -0.3). Period-prop Unders and Betr unpriced Unders failed. One season, 20 test days, dev-selected rules: treat as a paper-trade candidate, not as reliable ROI.

Code: nba/research_x2_newmkt.py. Tables: nba_research.x2_newmkt_out (stage dev, final).
