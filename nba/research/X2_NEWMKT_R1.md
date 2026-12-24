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
