# ADDENDUM 66 - 2026-12-20 (Bogota ~16:00) - book-consensus signal, PCAP robustness, line persistence

STATUS: research only. NOTHING CERTIFIED. No production change. Shadow tracker extended (additive, forward-only).

## 1. PCAP robustness (research_portfolio.py, Flex 4, N=6, 1u/slip)
UD (thr .58, EQUIV): cap1 +31.0% / cap2 +50.1% / cap3 +47.7% / cap5 +48.9%; since Nov 7: -19.7 / -34.3 / +0.7 / -24.6 (carried by 2024-25).
PP (thr .54, SKIPOLD): cap1 -6.9% / cap2 +11.5% / cap3 +11.2% / cap5 -1.8% (not robust).
UD thr .56 cap2/tcap3 +40.3% (since Nov 7 -46.3%); UD SKIPOLD thr .58 +3.4% (127d).

## 2. Line-level persistence (UD regular + 24-25 lower_payout>=1.75)
Lines selected on 24-25 AND 25-26 (>.52 both): 17 lines, current-season hit .551 (n=1534) vs .465 for lines <.50 both. Season-to-season line hit-rate corr .22-.37. All Unders.
Portfolio, lines>=.53 frozen on older seasons: N=6 +39.4% (DD 35u), since Nov 7 -13.2%, Jul-Nov6 +34.4% (OOS ~ +6% combined).
Walk-forward (weighted, prior days only) LSEL .53: UD +15.3% (N=6), PP -5.6%.  => frozen line selection is optimistic.

## 3. BOOK CONSENSUS  [SECTION 3 NUMBERS RETRACTED - see 3b] (nba_market.market_consensus, snapshot 'window' = P3 1:15 PM PT decision pull)
Calibration: p_side vs hit within 1-2 pts (24-25 close, 25-26 close).
UD lines sit on the consensus in 25-26 (only 683/82k legs with p>=.55): UD consensus strategy -55% (1.7 slips/day) = NOT usable.
Fliff/Sleeper/PP-demon/PP-goblin (current season, window): p>=.55 hit .585/.587/.598/.579 (n 4344/5004/2559/3458); p>=.58 .616/.610/.628/.602.
Portfolio (CONS=1, ranked by book p, PCAP2 TCAP3, 41 days Oct20-Dec16, generic Flex table 4/4=6x 3/4=1.5x):
 Fliff F4 N=6 +65.2% DD 8u run 2d | N=10 +51.5% | N=20 +38.4%; 5x top payout: N=6 +45.9%, N=10 +35.1%, N=20 +24.3%.
 Sleeper F4 N=6 +58.7% DD 11u | N=10 +57.0% | N=20 +42.8%. cutoff .52/.55/.58 ~ same.
 PP goblin F4 N=10 +31.3% (OVERSTATED: goblin multipliers lower).
CAVEATS: 41 days only; Fliff/Sleeper payout tables unconfirmed (Sleeper Classic page: 4 picks 5x / 3-of-4 1.5x, possibly stale copy); daily consensus coverage varies 267-4256 rows; exact-line match only; PP demon payouts unmodeled.

## 4. Shadow tracker
nba/research_shadow_track.py: added snapshot_cons -> comps CONS_FLIFF_1..3, CONS_SLEEPER_1..3 (F4, p>=.55). Graded with derived payouts (6x table and alt_top5). First forward snapshot 2026-12-20.

## 3b. CORRECTION (16:20 Bogota): the Fliff/Sleeper/PP-demon/goblin consensus ROIs in section 3 are INVALID.
The sim paid every leg at a flat table. Real boards carry a per-leg multiplier that falls as book p rises (repriced).
Per-leg EV = hit x mult (current season, consensus p>=.53, exact line): Fliff .931, Sleeper .898, PP demon .854, PP goblin .810, UD lower_payout .841, UD regular .984 (n=78), PP regular 1.034 (n=599, flat 1.79 not repriced), UD higher_payout 1.449 (n=13).
Best slices by prop/side (n>=150) all <1.0 (best fliff reb_ast Under .987, n=425).
=> the apps price the book edge in; only PP REGULAR (flat multiplier) keeps EV>1, ~13 legs/day at p>=.53. Re-sim pending (PP regular CTHR .52/.53).
Slip payout rule (product of leg multipliers vs flat table) per app is NOT confirmed; if products apply, Fliff/Sleeper are clearly negative.
