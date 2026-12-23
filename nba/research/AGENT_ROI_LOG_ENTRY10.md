# AGENT ROI LOG - ENTRY 10 (round 10, 2026-12-23) - board depth, derived Q1/H1/fantasy lines, weighting, PP goblin/demon, drift table, per-app sets at 6-30 slips/day

Engines (all read-only on production; tee to nba_research.x_roi_r10_lines, column run/mode):
- nba/research_roi_r10.py MODE R1 / R3 = EXACT reference stack for UD (imports the r6-r9 builder replica: hier k150 + as-of side drop, c5, REAL void evaluator, placeable-only). Reproduces r9 exactly: UD2 T.545 RK3 n10 +19.7 / 25/26 +22.1 / 26/27 +9.0 / HO -5.0 (35 slips). Runs r10r1 (depth), r10r3 (weighting).
- nba/research_roi_r10.py MODE T1 / T2 / T3 / T4 / CHK = standalone multi-app as-of engine (UD, PP, Sleeper, Fliff, goblin/demon). CAVEAT: on UD it does NOT reproduce the builder (CHK: UD2 T.545 RK3 n10 +3.3% vs +19.7%; the builder's qualification/cell logic differs), so its absolute ROI level is lower than the reference stack; use it for relative comparisons (weights, apps) and leg-level tables, never as the headline UD number. Runs r10t1, r10t2b, r10t3, r10t4, r10chk1-6 (r10chk* = reproduction attempts).
- nba/research_roi_r10c.py MODE T5 = per-app grid at 6-30 slips/day on the standalone engine (run r10t5).
IS = eval days to 2026-12-12 (145 bet days), HO = 12-13..12-21 (9 days, calibration snapshots as of Dec 1, nothing refitted). Sleeper/Fliff payouts = PP proxy (unconfirmed). Previous r10 agent was killed after r10r1/r10r3/r10t2b/r10t4; this entry continues it (T1, T3, T5 re-run).

## Task 1 - board depth regime (max honest slips/day vs depth)
Depth (T1, standalone engine, regular legs/day on the board, qualified Under pool/day at T.545 RK3, days with pool <6):
| app | Oct20-Nov15 | Nov16-Dec12 | Dec13-21 (HO) | last 14d |
|---|---|---|---|---|
| UD regular legs/day | 842 | 428 | 394 | 348 |
| UD qualified Under pool/day (T.545 RK3) | 10.1 | 7.0 (9/24 days <6) | 8.9 | 8.5 |
| PP regular legs/day / pool | 1471 / 18.1 | 1178 / 21.2 | 1346 / 25.9 | 1186 / 25.2 |
| Sleeper regular legs/day / pool | 3287 / 10.6 | 2666 / 9.1 | 3271 / 10.3 | 2856 / 9.8 |
| Fliff regular legs/day / pool | 1871 / 9.0 | 1556 / 7.4 | 2044 / 10.3 | 1812 / 9.8 |
UD weekly regular legs/day: 820, 1014, 818, 711, 611, 583, 260 (wk 11-30), 209 (12-07), 403, 354: depth fell 75% at Thanksgiving week and only half recovered; lower/higher payout legs/day (UDLT) moved 1.6-2.0k -> 0.7k -> 2.0k, i.e. UD posts mostly non-regular lines; regular share ~ 12-20% of the board. PP/SL/FL boards did not collapse (dip only in wk 11-30/12-07).
Max honest slips/day = the slip builder at the owner rule (distinct player+team, leg-use cap, <=1 shared player, <=2 legs per game), n=30 requested, mean over all game days, reference stack (R1):
| set (c5) | Oct20-Nov15 | Nov16-Dec12 | Dec13-21 | Jan-Mar26 |
|---|---|---|---|---|
| UD2 T.545 RK3 | 7.3 | 2.4 | 4.6 | 29.1 |
| UD2 T.545 RK5 | 15.6 | 5.4 | 8.3 | 30.0 |
| UD2 T.535 RK5 | 21.7 | 9.2 | 16.0 | 30.0 |
| UD4F T.545 RK3 / RK5 | 3.7 / 8.4 | 0.6 / 2.1 | 1.7 / 6.0 | 15.6 / 26.3 |
| UD5F T.545 RK5 | 2.7 | 0.9 | 1.8 | 9.7 |
| UD6F T.545 RK5 | 1.6 | 0.4 | 1.0 | 4.5 |
With the owner share rule (<=1 shared player between slips) 30 UD2 slips/day were available only in Jan-Mar 26 (pool 16-47 Under legs/day); in 26/27 the same set is capped at 2-8 slips/day at T.545 and 5-16 at T.535 (pool 3.8 -> 7 Under legs/day since Nov 16). Standalone engine, PP2P cap5 share<=1: PP 42-59 slips/day, so PP/SL/FL are not depth-limited at 6-30/day.
Pool-size-aware rules (R1, as-of, UD2 c5, paired vs fixed n10): n=min(n0, .8*cap*L/k) and .5*cap*L/k change nothing (identical, cap already binds); skip if L<k+2: dROI +0.0 [-1.5,+1.7], 26/27 +9.0 -> +7.5; skip if L<8: +20.9 vs +19.7 (dROI +1.2 [-1.4,+4.2], P(<=0) .24, du/day -0.064 [-0.235,+0.112], HO +7.3 vs -5.0 on 27 vs 35 slips), n=min(n0,L-1): +20.0 (dROI +0.3 [+0.1,+0.6], du/day +0.014 [0,0.028]); relaxing T to .52 until pool>=8: -3.2 [-7.1,0.0], 26/27 -1.0 (worse). UD2 ROI by Under pool size (slips): 0-3 +18.3 (30), 4-6 -1.8 (57), 7-9 -11.7 (80), 10-13 +58.9 (129), 14+ +18.2 (856): no monotone depth effect (noise). UD4F n6: same pattern, nothing adoptable (E skip L<8: 26/27 +3.3 -> -2.2). Verdict: depth regime limits VOLUME, not per-slip edge; no pool-size rule beats fixed n. REJECT all (G = n=min(n0,L-1) is a mechanical no-regret tweak worth +0.3, shadow-note).

## Task 2 - derived Q1/H1/fantasy lines for Sleeper/Fliff/Betr (standalone engine, T2)
Method: for each new-prop leg (Q1/H1/fantasy) take the same player's full-game donor leg (same app, else UD, else PP), its as-of hier-calibrated p, map to 6 bins (V2 adds line-ratio terciles) and fit realised hit rate by (prop, side, bin) daily on rows strictly before the day (training = UD+PP history 'udpp', or all apps 'all'), shrink k=30; value = won x mult at P2-equivalent.
Leg level (EV/leg, P2-equiv; threshold T on derived p): udpp V1 T.545: UD Under -14.5% (n 81), Sleeper Under -11.4% (n 407, hit .545 vs raw hre .551), Fliff Under -4.3% (n 338, hit .580), Fliff Over +8.5% (n 38, CI [-1.0,+25.8]); udpp V2 T.545 Sleeper Under -6.7% (n 654), Fliff Under -6.1% (n 477), Fliff Over +8.1% (n 30); 'all' V1 T.545 Sleeper Under -7.7% (n 1530), Fliff Under -4.9% (n 1555). Only cells with n<=40 are positive. Placebo (random same-count legs): Sleeper Under real -11.4 vs -11.4 (beats 48%), Fliff Under -4.3 vs -7.2 sd 4.5 (beats 76%), 'all' Sleeper -7.7 vs -11.3 sd 1.9 (beats 97%), Fliff -4.9 vs -7.2 sd 1.6 (beats 92%): derived selection beats random by 2-4 pts but stays negative.
Slips (26/27 only; no 25/26 Q1/H1 exist): UD2P derived pool -9.7% (82 slips) / -17.3%; SL PP2P -17.5% / -4.2%; FL PP2P -2.2% / -1.0%; PP no pool. Betr: no rows in legs_graded, not testable. Verdict: REJECT (no positive set, fails the 25/26 requirement structurally since the props did not exist; Q1/H1 stay in the as-of pool only via their own graded history, as in r9).

## Task 3 - weights W_POST/W_PRE/W_LAST/W_OLD (1/.25/.25/.1; segment = season x before/after Nov 7) vs unweighted
Reference stack (R3, UD, hier k150, 5 structures x T{.545,.55} x RK{3,5} x n{3,6,10}, 4 cells per structure/n, pooled): 
| struct | n3 dROI W-flat [CI90] | n6 | n10 | IS flat -> W (n10) | 26/27 flat -> W | HO flat -> W |
|---|---|---|---|---|---|---|
| UD2P | -0.4 [-3.0,+1.9] | +1.7 [-0.5,+4.1] | +1.6 [-0.8,+4.1] | 15.6 -> 17.4 | 5.0 -> 5.8 | +7.0 -> +4.5 |
| UD3F | -0.3 | +0.1 | +0.1 | 6.4 -> 6.6 | -7.0 -> -7.8 | -11.7 -> -34.4 |
| UD4F | -0.2 [-3.5,+4.0] | -2.1 [-4.8,+0.6] | -1.9 [-4.4,+0.8] | 25.4 -> 23.4 | 8.9 -> 8.6 | -25.5 -> -8.6 |
| UD5F | -3.1 | -1.8 | -3.1 [-9.7,+3.2] | 24.7 -> 21.9 | 10.9 -> 11.4 | -9.2 -> +2.0 |
| UD6F | -11.5 [-22.3,-1.7] | -15.5 [-26.8,-4.8] | -15.0 [-26.8,-3.7] | 35.0 -> 19.5 | 1.8 -> 1.8 | +62.7 -> +27.4 |
Calibration diagnostics (qualified Under legs, hit - p_hier): flat HO +0.2 pts (n 64), Nov16-Dec12 -1.9 (92), Oct20-Nov15 +2.3 (193); W HO +0.5 (68), Nov16-Dec12 -5.8 (62: W qualifies fewer, worse legs), same Oct window. Qualified Under legs/day: flat 12.3 (26/27 days 5.7, HO 7.1) vs W 12.9 (5.1, 7.6). Standalone engine on the other apps (3 structures pooled over 12 cells, W minus flat IS dROI): PP2P -3.2 [-7.3,+0.7], PP5F -22.2 [-38.7,-8.2] (PP W worse), SL2P +0.3, SL4F +1.8, SL5F +3.6, FL2P +0.2, FL5F +5.5, FL6F +24.7 [-2.3,+75.6] (26/27 only; n 330). Headline sets standalone, W beats 15/15 random-leg placebos but flat does too (placebo mean -11..-36%): no information. Verdict: weights give no consistent gain (UD2 +1.6 pts CI includes 0, UD4F-UD6F negative, PP negative); weights shift 8-10 slips of HO only. REJECT as a global rule; the as-of flat statistic stays. Owner W remains available as a shadow variant of UD2 (+1.6 [-0.8,+4.1], same seasons positive).

## Task 4 - PP goblin / demon sets (never regular, never swaps)
Leg table (line_type goblin/demon x side x family x as-of rank band; v = won x mult x sqrt(PPP[2]) per leg = Power-2 equivalent EV): 40 cells with n>=100 in both seasons, 0 positive in both seasons (chance would give ~10). Whole-population EV/leg: goblin Over -17.1% (25/26, n 238k) / -16.3% (26/27); demon Over -28.2% / -32.3%; goblin Under -15.2% (26/27 only, n 19k); demon Under -13.3% (26/27, n 16k). Best cells: demon Over tpm r4-10 -5.5% / -6.4%, demon Over tpm r1-3 -7.5 / -9.9, goblin Over pts r1-3 -12.0 / -11.2 (hit .83, mult 1.10).
Walk-forward Power-2 sets (formula INFERRED: PPP[k] x prod(leg mult/1.7857)): goblin Over theta0.05 RK5 n10: IS +21.7 [-10.8,+55.6] (25/26 -18.4 on 13 slips, 26/27 +23.6), HO +18.8 (27); goblin Under theta0.00 RK3 n10 26/27-only +16.9 [-17.8,+58.8], HO -61.8 (52); demon sets -14..-87% (94-97% losing days, run 28-31). Every positive set lives in 26/27 only (25/26 n 8-17 slips) and sits on a negative-EV leg table, so the IS gains are 26/27 volatility. Verdict: REJECT (fails the two-season rule; 0/40 leg cells; goblin/demon stay out of regular slips and swaps).

## Task 5a - calibration drift table by app (nba_research.x_roi_calib_daily, top-3 hre per day/prop/side, regular lines; weekly Under gap = hit - hre, pts; n)
| week | UD | PP | Sleeper | Fliff |
|---|---|---|---|---|
| 10-19 | -0.4 (149) | -0.4 (423) | -2.8 (218) | -4.1 (234) |
| 10-26 | +6.0 (217) | +3.2 (480) | +5.3 (279) | +4.5 (282) |
| 11-02 | +2.1 (192) | +1.8 (427) | +1.6 (276) | +6.1 (272) |
| 11-09 | +2.5 (258) | +0.5 (413) | +2.5 (338) | +4.8 (334) |
| 11-16 | -1.1 (246) | +2.9 (504) | -1.7 (340) | -2.3 (336) |
| 11-23 | +3.0 (212) | +2.0 (431) | -1.9 (291) | -0.3 (288) |
| 11-30 | -6.7 (87) | +5.3 (247) | -3.5 (168) | -3.2 (177) |
| 12-07 | -7.8 (57) | +2.1 (196) | -6.8 (142) | +0.5 (150) |
| 12-14 | -7.4 (128) | -2.6 (335) | -3.7 (265) | +0.2 (265) |
| 12-21 (1 day, partial) | +25.7 (19) | +14.4 (39) | +21.6 (33) | +19.1 (33) |
Roll-20 at 12-21 (Under, n20, gap pts, z): UD 229, -4.5, -1.04 OK; PP 673, +1.6, +0.62 OK; Sleeper 511, -4.2, -1.46 OK (WATCH threshold -1.5); Fliff 529, +1.0, +0.35 OK. Overs: UD +1.3, PP 0.0, SL +2.6, FL +1.5, all OK. Reading: UD Under erosion is now 3 consecutive weeks at -7 pts on thin n (57-128 legs/week; depth collapse), Sleeper -4 to -7 since 11-23; PP and Fliff hold. T1 board data: UD Under hre>=.55 regular legs/day fell 262 -> 38-100. Table refresh: MODE=D4 of research_roi_r9.py (D4FROM = 3 days back), nothing new needed.

## Task 5b - best honest ROI sets per app, 6-30 slips/day
UD (reference stack, exact builder replica; r9/r10 numbers). IS = <=12-12:
| app | structure | slips/day | ROI (deflated = boot90 lower) | 25/26 | 26/27 | HO (slips) | losing days | longest run | max DD | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| UD | 2P T.545 RK3 n10 c5 hier+asof | 8.0 | +19.7 (+8.0) | +22.1 | +9.0 | -5.0 (35) | 40% | 3 | 34.5u | shadow (r8, reconfirmed) |
| UD | 2P T.545 RK3 n10 + W weights | 8.0 | +17.4 pooled 4 cells (flat 15.6) | +20.0 | +5.8 | +4.5 | - | - | - | shadow variant |
| UD | 2P n30 same | 20.4 | +15.0 (-) | +15.8 | +6.7 | +2.6 (41) | 47% | 4 | 77.0u | shadow volume tier |
| UD | 2P T.535 RK5 n30 (max depth 21.7 spd Oct, 9.2 Nov-Dec) | 9-22 (26/27) | see r8 grid +14..+16 | - | - | - | - | - | - | volume tier, 26/27 depth-limited |
| UD | 4F T.545 RK3 n6 owner-share (o10) | 3.3 | +23.0 | +25.4 | +6.3 | +27.3 (7) | 57% | 6 | 13.4u | shadow add-on (small) |
| UD | 4F T.545 RK3 n6 c5 | 5.2 | +22.0 | +25.5 | +3.3 | -47.0 (15) | 61% | 7 | 78.2u | reject (26/27 +3.3) |
| UD | 2P n=min(n0,L-1) (G) | 8.0 | +20.0 | +22.2 | +10.2 | -5.0 | 40% | 3 | 34.5u | +0.3 tweak, shadow-note |
Sleeper / Fliff / PP (standalone engine, Under only, as-of; the engine reads LOWER than the builder on UD by ~16 pts, so these are conservative; closest cells, none qualifies):
| app | structure | slips/day | ROI IS (CI90) | 25/26 | 26/27 | HO (slips) | losing days | longest run | max DD | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| Fliff | PP2P T.545 RK3 n6 | 5.9 | +8.2 (-5.8,+18.8) | no data | +8.2 | -15.1 (54) | 38% | 3 | 16.7u | shadow-only, fails 25/26 rule (no 25/26 rows) |
| Fliff | PP2P T.545 RK3 n10 | 9.8 | +6.0 (-6.5,+17.2) | no data | +6.0 | -15.1 (90) | 49% | 6 | 22.1u | shadow-only |
| Fliff | PP2P T.545 RK5 n20 | 19.4 | +3.5 (-5.9,+10.9) | no data | +3.5 | -14.7 (179) | 51% | 4 | 38.6u | reject |
| Fliff | PP2P T.545 RK5 n30 | 21.6 | +3.4 (-6.4,+11.3) | no data | +3.4 | -20.9 (228) | 49% | 4 | 38.0u | reject |
| Fliff | PP2P T.535 RK5 n30 | 29.7 | -11.1 (-16.3,-6.6) | no data | -11.1 | -22.2 (270) | 62% | 6 | 151.9u | reject |
| Sleeper | PP2P T.545 RK5 n10 | 9.8 | -0.2 (-11.5,+11.0) | no data | -0.2 | -23.6 (90) | 51% | 5 | 25.7u | reject |
| Sleeper | PP2P T.535 RK5 n30 | 29.7 | -16.1 (-21.8,-11.5) | no data | -16.1 | -21.8 (270) | 69% | 6 | 215.2u | reject |
| PP | PP2P T.545 RK5 n10 | 9.9 | -3.6 (-13.6,+6.1) | +1.9 | -14.9 | -15.5 (90) | 62% | 7 | 140.6u | reject |
| PP | PP2P T.545 RK5 n30 | 29.8 | -7.2 (-14.2,-0.1) | -3.6 | -14.8 | -12.4 (270) | 63% | 9 | 455.4u | reject |
| PP | PP2P T.535 RK5 n30 | 30.0 | -12.2 (-17.2,-7.1) | -10.5 | -15.7 | -21.7 (270) | 65% | 16 | 589.5u | reject |
| PP | PP5F T.545 RK5 n10 | 1.0 | +5.9 (-24.3,+36.8) | +27.7 | -41.8 | +58.6 (8) | 75% | 17 | 27.6u | reject (26/27 -41.8) |
T5 swept 3 apps x 5 structures x 4 (T,RK) x 5 n (300 cells): 0 cells positive in both seasons for PP, Sleeper, Fliff (Sleeper and Fliff have no 25/26 legs_graded rows, so the two-season rule cannot be met by any set; they can only be 26/27-positive: Fliff PP2P RK3 n6-10 +6..+8%, PP none). PP Flex 4-6 are +9..+20% pooled IS but 25/26 +24..+55 vs 26/27 -24..-56 (T3), i.e. PP Under 4-6F decays. Betr: no data.
Conflict with ADDENDUM72 (PP 5-pick Flex x6 +11.5%, 25/26 +8.9, 26/27 +21.2; Sleeper/Fliff proxy +13.2%): that set uses ALL sides/line types in a bucket pool with IN-SAMPLE qualification (T.54 RK5, v >= T in both seasons), while r10 is Under-only with monthly as-of calibration; the standalone engine finds no walk-forward PP edge, so the +11.5% is likely partly selection. Not tested here (Overs and non-regular lines excluded in T5): next step is to run the pool method as-of.

## Honest verdicts
- Depth regime: UD regular depth fell 75% after Thanksgiving; it caps UD2 at 2-8 slips/day (T.545) vs 29 in Jan-Mar. Pool-size rules add nothing (best +0.3 pts, mechanical).
- Derived Q1/H1/fantasy lines for Sleeper/Fliff: no positive set; fails the 25/26 rule structurally. Reject.
- Weights: no gain (UD2 +1.6 [-0.8,+4.1]; 4F-6F negative). Reject as global; shadow variant only.
- Goblin/demon: 0/40 leg cells positive in both seasons. Reject.
- Drift: UD Under -7 pts for 3 weeks (thin n), Sleeper -4..-7, PP/Fliff hold; roll-20 flags all OK, Sleeper -1.46 (one tick from WATCH). No stake action (r9 verdict stands).
- Per-app: UD stays the only app with a two-season honest set (2P T.545 RK3 n10 +19.7 / 8 spd; n30 +15.0 / 20 spd). No PP/SL/FL set clears the rule.
CAVEATS: standalone engine does not reproduce the builder (UD2 n10 +3.3 vs +19.7), so PP/SL/FL levels are conservative and may understate; Sleeper/Fliff payouts are a PP proxy; HO is 9 days (12-21 partial); T5 grid selection is in-sample; no PP void model beyond iid 3.5%; Betr absent; goblin/demon multiplier formula inferred.
Next 5: (1) run the ADDENDUM72 pool method as-of (monthly qualification) for PP Flex5 / Sleeper / Fliff incl. Overs and non-regular lines to settle the +11.5% claim; (2) fix the standalone engine to reproduce the builder (cell qualification n>=60 monthly, side drop) then re-run T5 for PP/SL/FL; (3) UD lower/higher_payout legs with own multipliers as extra volume at depth <8; (4) owner weights as shadow on UD2 for 3 weeks; (5) daily D4 refresh and a roll-20 WATCH alert on Sleeper Under.
Scripts: nba/research_roi_r10.py (MODE R1|R3|T1|T2|T3|T4|CHK; env RUN DEND SAMPLE), nba/research_roi_r10c.py (T5). Runs: r10r1, r10r3, r10t1, r10t2b, r10t3, r10t4, r10t5.
