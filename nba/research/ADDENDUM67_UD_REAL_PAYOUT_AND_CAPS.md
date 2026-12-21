# ADDENDUM 67 - UD real payout mapping, REALM, exposure caps (2026-12-20, Bogota 19:00-22:50)
NOT CERTIFIED. All sims research_portfolio.py (nba-research-run.yml), legs_graded, N slips/day.

## Payout facts
- UD payout = base table x product of per-pick modifier m (from 269 real quotes). Stored legs_graded.mult is nominal; median m/mult = .56 exactly (MDIV 1.7857 correct). legs_graded.hit_rate_est == live board_roi (no leak).
- REALM=1 (real board_snapshots multipliers) matched 116,216 of 419,278 UD legs (28%); results ~unchanged (+34.6% vs +34.8%).
- PP regular Power real = published table (3/6/10/20/37.5). PP goblin/demon NOT mapped: goblin sims suspect (identical across thr, 100% losing days on 3-pick). Fliff = product of per-pick mults (Flex tiers unmapped). Sleeper Power ok, Flex unmapped.
- Sleeper REALM thr .58 TRAINALL: no eligible buckets (matched 81,152 of 135,978).

## UD results (thr, N, caps player/game; ROI 3 seasons / since Nov7 / last season)
- 4-only thr .58 N=6 caps3/6: +47.2 / -12.2 / +19.9; caps4/8: +50.6 / -7.6 / +23.9; caps6/12: +41.2 / -22.5 / +7.1; caps1/2: +25.9 / -24.5 / -0.5
- 4-only thr .60 N=6 caps3/6: +53.6 / -10.0 / +24.4
- 4-only N=12 .58: +43.9 / -13.4 / +19.2 (10.6/day DD87u); N=16 .56: +34.7 / -12.4 / +14.9 (14.9/day); N=20 .54 caps5/10: +33.8 / -21.2 / +10.3 (18.9/day DD124u); N=30 .54 caps6/12: +33.5 / -19.1 / +11.3 (27.2/day DD165u)
- Mix 4+4+3+3+2 consistently 8-12 pts lower ROI than 4-only.
- Caps: 4/8 best; looser (6/12) worse; tight (1/2) much worse. Post-Nov-7 negative in every variant.

## Other apps
- PP regular N=12 thr .54: -2.9..+2.1% (flat). Fliff/Sleeper: negative.

## Open
Goblin/demon payout map; Fliff/Sleeper Flex tiers; per-prop EV; signals; cross-app exposure mix; shadow grade 12-21 after 10:00.
