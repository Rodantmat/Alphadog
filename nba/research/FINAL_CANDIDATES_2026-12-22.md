# NBA final candidates, one common yardstick (2026-12-22, run fc1)

## Read first
- Same days for every set: 154 regular-season days 2026-01-01..2026-12-21, playoffs excluded. "25/26" means Jan 1 to Apr 13, 2026 only (95 days; Oct-Dec 2025 is burn-in). "26/27" is 59 days.
- 24/25: n/a for every row. The engines load from 2025-07-01, so 24/25 was not evaluated.
- ROI columns are raw percent. Deflated = full-window raw ROI minus 8 points. "Nov 8+" is computed from 2026-11-07.
- Units and drawdown: 1u per core slip, 0.5u per fill slip.
- Losing run = consecutive losing bet days. Drought = in-season days below the previous high.
- Hold-out is 12 days. It is too short to select on.
- All of this is historical simulation, much of it chosen after seeing these days (in-sample selection). Expect live results below these.
- Rank rule (within app): positive in both seasons first, then single-season positive, then the rest; inside each group the average rank of deflated ROI, losing days %, losing run, drought and units/max DD. Weights are equal and are my choice.

## Positive in both seasons (raw ROI)
- Underdog: Live primary, P4 k.5 book, P5 core-heavy, Count cap 6, Count cap 10, Count cap 15, Count cap 30, Primary + veto, GA gated, Veto + drop-Q 2P, Veto + drop-Q 4F, UD2 trailing gate *, UD2 veto vebX *, UD2 veto vebA, Same-game 4F stack, Same-game 2P stack
- PrizePicks: Core P6L5G12, Core P3L2G6, Keep-list EV 4F, Keep-list EV 5F, Keep-list veto 4F, Keep-list 5F, Same-game 6F stack
- Sleeper: 3P stack, Sleeper table, 3P stack, table x0.9, 6F stack, Sleeper table
- Fliff: 3P stack, 6F stack
- Betr: PP core legs P6L5G12, PP core legs P3L2G6

## Stricter: both seasons above +8 (still positive after deflating each season)
- Underdog: Live primary, P4 k.5 book, P5 core-heavy, Count cap 6, Count cap 10, Count cap 15, Count cap 30, Primary + veto, GA gated, Veto + drop-Q 2P, Veto + drop-Q 4F, UD2 trailing gate *, UD2 veto vebX *, UD2 veto vebA, Same-game 4F stack
- PrizePicks: Core P6L5G12, Core P3L2G6, Keep-list EV 4F, Keep-list EV 5F, Keep-list veto 4F, Keep-list 5F
- Sleeper: 3P stack, Sleeper table
- Fliff: 3P stack, 6F stack
- Betr: none

## Underdog

| Profile | Strategy | Slips/day | ROI 25/26 | ROI 26/27 | ROI Nov 8+ | ROI deflated | Losing run | Losing days % | Max drought (days) | Max DD u (stake u/day) | Units | Payout confirmed | Hold-out 12-10..21 (slips) | Both seasons + | Rank |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| UD2 trailing gate * | UD2 gate trailing10>=.6, N3 (data from Mar 1) | 6.91 | +54.9 (from Mar 1, 42d) | +34.0 | +32.1 | +37.9 | 3 | 28.1 | 18 | 22.5 (7.3) | +320.1 | yes | +60.1 (57) | yes | 1 |
| UD2 veto vebX * | UD2 veto vebX N3 (data from Mar 1) | 5.62 | +46.5 (from Mar 1, 42d) | +17.7 | +2.1 | +27.7 | 3 | 33.7 | 37 | 20.0 (6.2) | +203.0 | yes | +9.8 (39) | yes | 2 |
| P4 k.5 book | P4 k.5 W0, caps P6L5G12 | 3.21 | +21.9 | +26.9 | +38.8 | +15.5 | 5 | 48.7 | 21 | 17.0 (3.2) | +115.0 | yes | +71.4 (29) | yes | 3 |
| P5 core-heavy | P5 W2 k.3, caps P6L5G12 | 4.16 | +27.6 | +18.2 | +25.4 | +16.1 | 6 | 48.7 | 18 | 19.5 (3.5) | +131.5 | yes | +45.5 (44) | yes | 4 |
| UD2 veto vebA | UD2 FT14-1 fixed cell | 5.82 | +36.7 | +14.5 | +2.3 | +23.1 | 6 | 40.4 | 41 | 38.0 (6.1) | +278.9 | yes | +10.2 (50) | yes | 5 |
| Primary + veto | primary with veto vebX T.53 (family chosen post hoc) | 3.29 | +25.3 | +31.9 | +41.2 | +19.7 | 6 | 47.4 | 36 | 20.7 (3.3) | +140.1 | yes | +20.5 (37) | yes | 6 |
| GA gated | GA Wa k.5, trailing10>=.6 gate (share rule not applied) | 3.21 | +23.3 | +44.9 | +46.5 | +19.5 | 4 | 46.8 | 37 | 20.5 (2.6) | +101.1 | yes | +87.1 (26) | yes | 7 |
| Same-game 4F stack | S4 4-Flex x12 | 7.89 | +13.6 | +21.0 | +39.0 | +6.7 | 4 | 48.5 | 30 | 27.2 (9.1) | +178.0 | no (same-game cut unconfirmed) | +73.4 (11) | yes | 8 |
| Veto + drop-Q 2P | market veto mvw3b2 + drop Questionable, 2P (9-cell average) | 2.77 | +22.5 | +13.1 | +0.4 | +11.4 | 4 | 44.9 | 40 | 18.5 (2.9) | +82.8 | yes | -21.8 (27) | yes | 9 |
| Count cap 10 | volume book capped 10/day | 9.93 | +21.1 | +9.9 | +11.8 | +9.5 | 7 | 51.9 | 28 | 27.6 (6.1) | +163.6 | yes | +27.4 (108) | yes | 10 |
| Live primary | UDBR+UDHR: 2P x2 + 4F, T.55, caps P3L2G6 | 3.36 | +16.3 | +16.1 | +19.7 | +8.2 | 6 | 55.2 | 27 | 18.7 (3.4) | +84.0 | yes | +45.7 (30) | yes | 11 |
| Count cap 6 | volume book capped 6/day | 5.99 | +21.5 | +12.8 | +16.2 | +10.6 | 8 | 53.2 | 27 | 30.7 (5.1) | +145.7 | yes | +35.6 (66) | yes | 12 |
| Count cap 15 | volume book capped 15/day | 14.77 | +18.2 | +9.1 | +10.1 | +7.3 | 7 | 52.6 | 33 | 27.7 (6.6) | +156.1 | yes | +24.9 (158) | yes | 13 |
| Count cap 30 | volume book capped 30/day | 21.40 | +16.2 | +8.1 | +8.7 | +5.6 | 7 | 53.2 | 33 | 26.9 (7.3) | +153.0 | yes | +18.3 (238) | yes | 14 |
| Veto + drop-Q 4F | same, 4F (9-cell average) | 2.29 | +24.2 | +17.9 | -10.8 | +14.9 | 13 | 56.2 | 39 | 12.8 (2.4) | +80.8 | yes | -23.3 (12) | yes | 15 |
| Same-game 2P stack | S1 opposing-team 2P x8 | 7.40 | +7.8 | +10.4 | +14.8 | +0.7 | 8 | 51.4 | 64 | 51.6 (7.8) | +98.9 | no (same-game cut unconfirmed) | -23.5 (62) | yes | 16 |
| Reference: UD2 ungated * | control, not a finalist | 7.57 | +26.5 (from Mar 1, 42d) | -1.2 | -17.3 | +6.0 | 5 | 43.0 | 46 | 51.0 (7.7) | +107.4 | yes | -4.3 (48) | NO | n/a (reference, not ranked) |
| Reference: native 2P x8 | control, not a finalist | 7.58 | -3.9 | +7.5 | +16.0 | -7.9 | 11 | 53.1 | 126 | 83.8 (7.9) | +1.0 | no | -18.0 (76) | NO | n/a (reference, not ranked) |

## PrizePicks

| Profile | Strategy | Slips/day | ROI 25/26 | ROI 26/27 | ROI Nov 8+ | ROI deflated | Losing run | Losing days % | Max drought (days) | Max DD u (stake u/day) | Units | Payout confirmed | Hold-out 12-10..21 (slips) | Both seasons + | Rank |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Keep-list EV 4F | keep-list legs, EV key, 4-Flex | 2.16 | +15.9 | +22.1 | +10.9 | +9.3 | 6 | 56.8 | 101 | 29.7 (2.4) | +57.8 | yes | -18.8 (16) | yes | 1 |
| Keep-list veto 4F | keep-list + market veto, 4-Flex | 2.18 | +13.2 | +28.3 | +25.1 | +8.7 | 11 | 59.4 | 111 | 27.3 (2.4) | +56.1 | yes | -27.3 (17) | yes | 2 |
| Core P6L5G12 | 4F/5F, T.57/.59, caps P6L5G12 | 3.69 | +16.0 | +13.7 | +30.3 | +7.3 | 8 | 62.7 | 67 | 30.0 (2.3) | +49.0 | yes | -8.6 (60) | yes | 3 |
| Core P3L2G6 | 4F/5F, T.57/.59, caps P3L2G6 | 2.27 | +13.2 | +11.3 | +29.1 | +4.6 | 8 | 59.9 | 67 | 20.1 (1.5) | +26.6 | yes | -7.1 (28) | yes | 4 |
| Keep-list EV 5F | keep-list legs, EV key, 5-Flex | 1.60 | +19.0 | +42.7 | +23.2 | +15.5 | 21 | 63.2 | 144 | 36.8 (1.8) | +57.8 | yes | -9.1 (10) | yes | 5 |
| Keep-list 5F | keep-list legs, 5-Flex | 1.61 | +10.5 | +47.2 | +28.7 | +9.5 | 11 | 68.1 | 146 | 33.4 (1.8) | +43.3 | yes | -15.1 (9) | yes | 6 |
| Same-game 6F stack | 6F o2_UU stack x8 | 6.25 | +1.0 | +17.2 | +29.0 | -1.9 | 13 | 78.0 | 111 | 143.8 (7.8) | +58.4 | no (correlation cut unconfirmed) | +95.6 (50) | yes | 7 |
| Same-game 2x2 5F | 2x2 stack, 5-Flex x8 | 7.27 | -1.8 | -2.2 | +9.7 | -9.9 | 7 | 65.5 | 156 | 95.2 (7.9) | -21.8 | no (correlation cut unconfirmed) | -35.3 (60) | NO | 8 |

## Sleeper

| Profile | Strategy | Slips/day | ROI 25/26 | ROI 26/27 | ROI Nov 8+ | ROI deflated | Losing run | Losing days % | Max drought (days) | Max DD u (stake u/day) | Units | Payout confirmed | Hold-out 12-10..21 (slips) | Both seasons + | Rank |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3P stack, Sleeper table | L2 3-pick x5, published table x own mult | 4.77 | +12.4 (derived) | +18.6 | +21.2 | +6.6 | 6 | 46.9 | 37 | 43.0 (5.0) | +107.3 | no | +19.4 (50) | yes | 1 |
| 6F stack, Sleeper table | L1 6-flex x8, published table | 6.86 | +3.1 (derived) | +27.9 | +10.5 | +3.4 | 6 | 72.9 | 61 | 91.0 (7.9) | +120.0 | no | +105.6 (64) | yes | 2 |
| 3P stack, table x0.9 | same with 10% haircut | 4.77 | +1.1 (derived) | +6.7 | +9.1 | -4.9 | 6 | 46.9 | 158 | 65.6 (5.0) | +23.0 | no | +7.4 (50) | yes | 3 |
| Derived PP keep 4F | PP keep-list legs, 4-flex (PP proxy) | 0.81 | n/a (own board starts 2026-10) | +20.6 | +17.2 | +12.6 | 4 | 48.7 | 16 | 4.1 (1.2) | +9.3 | no | -22.5 (10) | n/a (one season) | 4 |
| Derived PP keep 2 | PP keep-list legs on Sleeper board, 2-pick (PP proxy payout) | 2.19 | n/a (own board starts 2026-10) | +10.9 | +9.8 | +2.9 | 3 | 44.0 | 18 | 9.0 (2.5) | +13.5 | no | -22.4 (28) | n/a (one season) | 5 |
| Derived PP keep 5F | PP keep-list legs, 5-flex (PP proxy) | 0.51 | n/a (own board starts 2026-10) | +19.9 | +25.0 | +11.9 | 6 | 57.1 | 19 | 3.7 (0.8) | +4.6 | no | -21.2 (8) | n/a (one season) | 6 |
| Derived UD 5F | UD-derived legs, 5-flex (PP proxy) | 0.30 | n/a (own board starts 2026-10) | +15.9 | -74.7 | +7.9 | 9 | 85.7 | 36 | 4.1 (0.8) | +2.8 | no | -99.8 (1) | n/a (one season) | 7 |
| Native book | Sleeper own legs, T.57, published table | 1.79 | n/a (own board starts 2026-10) | -15.6 | -12.7 | -23.6 | 5 | 52.4 | 47 | 13.4 (1.5) | -9.8 | no | +4.6 (20) | n/a (one season) | 8 |
| Native book x0.9 | same with 10% haircut | 1.79 | n/a (own board starts 2026-10) | -23.8 | -21.2 | -31.8 | 5 | 52.4 | 51 | 17.3 (1.5) | -15.0 | no | -5.8 (20) | n/a (one season) | 9 |
| 6F stack, table x0.9 | same with 10% haircut | 6.86 | -7.2 (derived) | +15.1 | -0.6 | -7.8 | 8 | 73.7 | 107 | 127.6 (7.9) | +2.3 | no | +85.0 (64) | NO | 10 |
| Upper bound: 6F stack | PP Flex table as proxy, richer than Sleeper table | 6.86 | +36.6 (derived) | +67.5 | +43.5 | +38.9 | 6 | 71.4 | 38 | 52.9 (7.9) | +495.9 | no | +165.5 (64) | yes | n/a (proxy payout, not ranked) |
| Upper bound: 3P stack | PP-style proxy, richer than Sleeper table | 4.77 | +19.5 (derived) | +26.1 | +28.9 | +13.9 | 6 | 46.3 | 37 | 37.4 (5.0) | +160.8 | no | +26.9 (50) | yes | n/a (proxy payout, not ranked) |

## Fliff

| Profile | Strategy | Slips/day | ROI 25/26 | ROI 26/27 | ROI Nov 8+ | ROI deflated | Losing run | Losing days % | Max drought (days) | Max DD u (stake u/day) | Units | Payout confirmed | Hold-out 12-10..21 (slips) | Both seasons + | Rank |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6F stack | L1 6-flex x8 (PP Flex proxy) | 6.86 | +30.4 (derived) | +108.4 | +87.5 | +48.4 | 11 | 72.2 | 36 | 82.5 (7.9) | +596.3 | no | +260.7 (64) | yes | 1 |
| 3P stack | L2 3-pick x5 (PP proxy payout) | 4.77 | +9.5 (derived) | +12.7 | +9.6 | +2.6 | 8 | 51.7 | 71 | 50.6 (5.0) | +78.1 | no | +43.8 (50) | yes | 2 |
| Native book | Fliff own legs, PP proxy x own mult | 3.45 | n/a (own board starts 2026-10) | +16.1 | +21.9 | +8.1 | 4 | 42.6 | 14 | 6.4 (2.2) | +16.5 | no | +27.8 (36) | n/a (one season) | 3 |
| Derived PP keep 4F | PP keep-list legs, 4-flex (proxy) | 0.80 | n/a (own board starts 2026-10) | +19.3 | +15.7 | +11.3 | 4 | 47.4 | 16 | 3.8 (1.2) | +8.6 | no | -22.5 (10) | n/a (one season) | 4 |
| Derived PP keep 2 | PP keep-list legs, 2-pick (proxy) | 2.19 | n/a (own board starts 2026-10) | +10.9 | +9.8 | +2.9 | 3 | 44.0 | 18 | 9.0 (2.5) | +13.5 | no | -22.4 (28) | n/a (one season) | 5 |
| Derived UD 5F | UD-derived legs, 5-flex (proxy) | 0.43 | n/a (own board starts 2026-10) | +20.8 | -52.5 | +12.8 | 5 | 77.8 | 43 | 5.0 (0.9) | +5.1 | no | -92.1 (2) | n/a (one season) | 6 |
| Native book x0.9 | same with 10% haircut | 3.45 | n/a (own board starts 2026-10) | +4.7 | +9.9 | -3.3 | 4 | 51.1 | 42 | 6.7 (2.2) | +4.8 | no | +15.7 (36) | n/a (one season) | 7 |

## Betr

| Profile | Strategy | Slips/day | ROI 25/26 | ROI 26/27 | ROI Nov 8+ | ROI deflated | Losing run | Losing days % | Max drought (days) | Max DD u (stake u/day) | Units | Payout confirmed | Hold-out 12-10..21 (slips) | Both seasons + | Rank |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| PP core legs P6L5G12 | PP core slips priced with Betr tables | 3.69 | +2.5 | +9.7 | +26.9 | -3.3 | 14 | 69.0 | 150 | 36.2 (2.3) | +15.1 | no | -10.8 (60) | yes | 1 |
| PP core legs P3L2G6 | PP core slips priced with Betr tables | 2.27 | +1.0 | +6.9 | +25.3 | -5.0 | 10 | 65.5 | 150 | 25.1 (1.5) | +6.3 | no | -10.2 (28) | yes | 2 |

## Notes and limits
- Sleeper and Fliff own boards in legs_graded exist only from 2026-10-20. Their "25/26" stack figures are derived: PrizePicks regular lines repriced at the app multiplier. They are not Sleeper or Fliff history.
- Sleeper logs disagreement (stacks +22/+47 vs native -16/-24) is mostly payout: the atlas engine priced Sleeper with the PrizePicks Flex table. With Sleeper's published table the 6F stack falls from +46.9 to +11.4 (+0.2 with 10% haircut) and the 3P stack from +21.9 to +14.6 (+3.1). The rest is different leg selection and the longer derived history.
- Fliff logs disagreement: same cause in kind. Native +4.7 is the 10% haircut case on own-board days (+16.1 without haircut); the stack figures use a richer proxy table on derived history. No confirmed Fliff table exists.
- Same-game stacks are not void-aware (graded legs only), and their same-game payout cuts are unconfirmed. All other sets are void-aware.
- Share rule (drop slips sharing 2+ players) applied to the structure sets; not applied to GA gated (series only). No single-leg slips; Underdog has no Power above 2 picks.
- Veto 2P/4F rows are averages of 9 neighbouring settings, which smooths losing runs and drawdown compared with one setting.
- Rows marked * start 2026-03-01, so their 25/26 is Mar-Apr only (42 days) and they are not fully comparable.
- The season weighting in the directive has no fitted weights, so ranking does not use any.
- Betr multiplier map is not fully mapped and there is no own graded Betr history.
- Script: nba/research_final_yardstick.py. Data: nba_research.x_final_series and x_final_lines, run fc1.
