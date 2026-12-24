# X2 APPS3 R1 - Underdog, Sleeper, Fliff, Fliff sportsbook: price-aware EV (research only)

## PRE-REGISTRATION (committed 2026-12-24, before any Dec result was computed by this study)
Script `nba/research_x2_apps3.py`, dev run 51634510564 (data up to 2026-11-30 only). Results `nba_research.x2_apps3_out`.
Final test: 2026-12-01 onward, run once, rules below, no change afterwards.

Caveat stated in advance: Dec 2026 is not untouched by the project (X2_FINAL_R1, ALT_R1, PERIOD_R1 and the stored final-HP params used it); this study has not selected on it.

Split: all four apps use 2026-27 only for selection (dev 10-27..11-30, final 12-01+). Underdog 2024-26 is not comparable (share of legs at modifier >= 2: 0.0-0.1% v 12.7%; at exactly 1.0: 43-50% v 14%), so it is not used as the Underdog selection sample.

Price-aware probability (p_r1): ridge logistic per app, refit weekly on earlier dates only, on final HP, baseline, market (where present), own-price implied probability (+ hinges) and side. EV = p x payout - 1 (Underdog payout = modifier / 0.5358).
Rankers: ev = p_r1; evpos = p_r1 and EV>0; evbase = raw baseline x payout; evhp = final HP x payout; mkt_price = market+price recalibration x payout; hp = highest final HP.

| id | app | ranker | side | family | price tercile | top a day |
|---|---|---|---|---|---|---|
| U1 (primary) | underdog | ev | U | all | all | 10 |
| U2 | underdog | ev | O+U | all | all | 10 |
| U3 | underdog | ev | O+U | rebounds | all | 5 |
| U4 | underdog | evbase | O+U | defense | mid | 5 |
| U5 | underdog | hp | U | rebounds | mid | 5 |
| U6 | underdog | hp | O+U | period | mid | 5 |
| S1 (primary) | sleeper | ev | O+U | all | all | 10 |
| S2 | sleeper | evbase | U | defense | all | 10 |
| S3 | sleeper | mkt_price | U | period | low | 5 |
| S4 | sleeper | evhp | O+U | all | all | 10 |
| S5 | sleeper | ev | U | fantasy | mid | 5 |
| S6 | sleeper | evpos | U | all | all | 10 |
| F1 (primary) | fliff | ev | O+U | all | all | 10 |
| F2 | fliff | ev | U | rebounds | mid | 10 |
| F3 | fliff | evpos | U | defense | all | 10 |
| F4 | fliff | evbase | U | defense | all | 30 |
| F5 | fliff | hp | O | threes | high | 5 |
| B1 (primary) | fliff_sb | ev | O+U | all | all | 10 |
| B2 | fliff_sb | ev | U | period | low | 5 |
| B3 | fliff_sb | hp | U | all | low | 10 |
| B4 | fliff_sb | hp | U | defense | low | 5 |
| B5 | fliff_sb | evbase | O | assists | high | 5 |
| B6 | fliff_sb | mkt_price | O | threes | high | 5 |

Non-primary rules were picked from about 14,800 dev cells (nested, overlapping), so their dev numbers are inflated.
