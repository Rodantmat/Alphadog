# X2 audit: Underdog `regular` lines with `mult_src='default'` (2026-12-23, research only)

## Conclusion
**Yes, safe to treat as modifier 1.0** for this subset: `app='underdog' AND mult_src='default' AND line_type='regular' AND NOT is_alt`, seasons 2024-25 (130,699 rows) and 2025-26 (102,225 rows). Leave out the 18 rows of 2024-25 with `is_alt` (0.014%). Conditions are in section 5.

The premise "a main line pays 1.0 by definition" is NOT correct. Underdog prices many main lines away from 1.0 (app read 2026-12-23: 0.91 / 1.04 / 1.05 on main points lines). These rows are 1.0 for a different reason: the feed files every priced selection under `_alternate`, so its base market holds only 1.00x selections.

## 1. How the label is assigned (`nba/research_x2_legs_build.py`)
- Feed multiplier present: `default` only if not live capture, not alternate market, not promo, multiplier = 1.0 and price = -137; otherwise `captured`.
- Multiplier NULL (2024-25): price -137 gives 1.0 `default` (no alternate check here); another price gives `price_derived` = decimal / (1 + 100/137).
- `line_type` comes from the VALUE: `regular` if |mult - 1| < 0.005, else `higher_payout` / `lower_payout`. It does not mean "main market". `is_alt` keeps the market.

## 2. Raw window snapshots, 14 sampled dates per season
2024-25: 10-24, 11-09, 11-24, 12-10, 12-28, 01-12, 01-27, 02-12, 03-04, 03-19, 04-03, 04-22, 05-07, 05-24. 2025-26: 10-23, 11-07, 11-22, 12-08, 12-23, 01-08, 01-23, 02-08, 03-01, 03-16, 03-31, 04-18, 05-03, 05-20.

| Season | Market | multiplier | price | rows |
|---|---|---|---|---|
| 2024-25 | base | NULL | -137 | 9,464 (all base rows) |
| 2024-25 | alternate | NULL | -137 | 3 |
| 2024-25 | alternate | NULL | other | 9,925 |
| 2025-26 | base | 1.0 | -137 | 7,165 (all base rows) |
| 2025-26 | alternate | below 1 | other | 4,071 |
| 2025-26 | alternate | above 1 | other | 4,044 |
| 2025-26 | alternate | 1.0 | -137 | 62 |

No base row in the sample has any other multiplier or price.

## 3. One regular line per player and stat
- Sampled snapshots, base market: 2024-25, 4,732 of 4,732 player-stat keys have one line, both sides. 2025-26, 3,584 of 3,584 have one line (3,581 both sides, 3 one side).
- Whole season in `x2_legs`: no player-stat-date has two `default` lines (65,356 keys in 2024-25, 51,341 in 2025-26).
- A `default` key that also has an alternate: 397 (0.6%) in 2024-25, 36 (0.07%) in 2025-26. A main with a ladder is the exception.
- 2025-26 sample, keys that exist ONLY in the alternate market: 4,081, each with a single line; 4,014 (98%) have Over and Under modifiers on opposite sides of 1.0. These are lopsided main lines, filed as alternates by the feed. The mislabelling runs that way (mains labelled alternate), not alternates labelled main.

## 4. Supporting evidence
- The Odds API bookmaker page, Underdog: "Selections with non-default multipliers (not x1) are included in _alternate markets." (https://the-odds-api.com/sports-odds-data/bookmaker-apis.html, read 2026-12-23)
- `NBA_SLIP_BUILDING_STRATEGY.md` 30s (MLB, 2026-10-03, app against feed at the same moment): 162 of 162 priced main sides matched the feed's multiplier, all under `_alternate`; 22 of 22 snapped mains showed 1.00 in both.
- Sharp books agree the lines are balanced: |p_mkt - 0.5| > 0.08 on 0.04% of `default` rows with a book price, both seasons; about 99% are inside 0.46-0.54.
- Hit rate in the 0.46-0.54 band: 2024-25 Over 48.70%, Under 51.30%; 2025-26 Over 48.39%, Under 51.61%. (The pooled 50.0% is automatic with two-sided rows and proves nothing.)

## 5. Limits
1. **Share that could be a mislabelled alternate:** 2025-26, none by construction of the rule (0 of 102,225). 2024-25, 18 of 130,717 (0.014%), the `is_alt` rows.
2. **Snapping.** Underdog shows 1.00 on balanced lines; on some options the underlying value is slightly lower (MLB live board, strategy doc 30g: 79% of snapped options truly 0.99-1.01, none above 1.005, mean 0.983). Not measurable for past NBA seasons. In today's NBA app read, 1.0 legs with different button prices paid the exact table. Sensitivity: a 0.5% to 1.7% haircut per leg.
3. **Table era.** In 2024-26 the same -137 meant a smaller table (2-pick 3x, `research_leg_values.UD_OLD`; 3.5x from 2026-27). Grading those rows with today's table answers "what would today's product pay", not what was paid then.
4. **2026-27 is different.** Live captures carry the real modifier, so base-market rows are mostly not 1.0 (exactly 1.00: 30.2% in October, 16.1% November, 10.2% December). Do not apply this rule to 2026-27; use the captured value.
5. **Do not exclude these rows.** Without them 2024-25 has no 1.00x picks apart from the 18 above, and 2025-26 only the 738 captured alternates: the pool would be almost all priced picks, a biased sample. `line_type='regular'` in those seasons means balanced lines, not all main lines.
6. In the engine, `include_default=True` admits them (only Underdog and Pick6 ever carry `default`); it also admits the 18 `is_alt` rows, which is immaterial.
