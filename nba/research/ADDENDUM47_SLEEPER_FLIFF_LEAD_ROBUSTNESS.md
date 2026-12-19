# Addendum 47 - Robustness of the Sleeper / Fliff leads (2026-12-19, Phase 3, nothing certified)

Run 50481119019 (research_leg5.py). Real-board days only (48). Leg ROI, then ROI after removing the best 5 and best 10 days, and the worst leave-one-player-out ROI.

Sleeper Under steals (the lead):
| Variant | ROI | no best 5 days | no best 10 days | leave-one-player-out min | players |
|---|---|---|---|---|---|
| top2 roi | +15.7% | +2.3% | -12.4% | +13.0% | 60 |
| top2 score_roi | +8.1% | -3.7% | -14.5% | +4.0% | 62 |
| top3 roi | +8.5% | -5.0% | -17.3% | +6.3% | 86 |
| top3 score_roi | +9.0% | -1.5% | -10.3% | +6.1% | 81 |

Other Sleeper/Fliff leads: Fliff PRA Under top2 hit_rate_est +14.3% (no best 5 +6.7%, no best 10 -2.2%, 77 players) is the most resilient; Fliff PRA top3 +6.6% (-1.6% / -11.5%); Fliff rebounds Under top3 hit_rate_est +6.0% (-0.3% / -7.8%); Sleeper blocks, Fliff points Under negative or fragile.

Verdict: none of the Sleeper/Fliff leads survives removal of the best 10 days (all negative except none), i.e. the edge sits in a handful of days of a 48-day sample. Player concentration is not the issue (leave-one-player-out stays positive); the issue is day concentration plus short history. Standing: low-confidence leads, not certified; the 48-day real-board history is the limiting factor, which the owner's rule (derive from UD/PP history) addresses only through the UD/PP derived runs already done (Addenda 34/41).

Round 18 (web: reverse line movement / mispriced pick'em lines): generic, no new testable signal.
