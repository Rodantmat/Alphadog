# X2 UNPR R1: baseline ranking on legs with no sharp price (research only, NBA)

## PRE-REGISTRATION (committed after the dev/validation run on 2024-26, BEFORE this study loaded any 2026-27 leg)
Script `nba/research_x2_unpr.py`, table `nba_research.x2_unpr_out`. Regular lines, one leg per player a day, availability-adjusted baseline,
official settlement, flat ROI at PP/Betr .5503, Underdog .5358/mult, Sleeper/Fliff 1/mult. `unps` = no sportsbook price at or before the board;
`unp` = stored p_mkt null (identical in 2024-26). `nomkt_day` = no book lists the prop type that day.
2026-27 is NOT blind: earlier studies (depth, verify, newmkt) read related cuts. Holm correction over these 10, one-sided ROI > 0.

| # | app | side | pool | N a day |
|---|---|---|---|---|
| S1 | PrizePicks | LESS | unps | 10 |
| S2 | Underdog | LESS | unps | 10 |
| S3 | Betr | LESS | unps | 10 |
| S4 | Sleeper | LESS | unps | 10 |
| S5 | Fliff | LESS | unps | 10 |
| S6 | PrizePicks | LESS | unps | 5 |
| S7 | Underdog | LESS | unps | 5 |
| S8 | Betr | LESS | unps | 5 |
| S9 | PrizePicks | LESS | nomkt_day | 10 |
| S10 | Betr | MORE | unps | 5 |

Secondary (not in Holm): same-prop, same-day priced vs unpriced; the `all` pool at the same N as the comparator.
