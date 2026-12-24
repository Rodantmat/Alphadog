# X2 R5TEST R1: grading reality and the testable ideas of X2_ONLINE_R5_EDGES (research only, 2026-12-24)

## PRE-REGISTRATION (committed before the first run)
Script `nba/research_x2_r5test.py`, results `nba_research.x2_r5test_out`. Data state: x2_legs AFTER the p_mkt repair of 10-20..11-21 (repair rows stamped 17:49 UTC 12-24; X2_LEGS_REPAIR.md did not exist).
Windows: dev <= 2026-01-31, validation 02-01..06-30, final 2026-07-01.. (separate run, once). Exact variants are the `VARIANTS` dict in the script:
2A/2B return from absence, 3A/3B underdog starters, 4A steals 1.5 U, 4B threes 2.5+ U, 5A/5B minimum gap, 6A/6B derived lines
(idea 6 has no lines before 2026-27: inner dev 10-20..11-30, final 12-01..).
The final season has been looked at by many studies; these cuts were not run before, so it is "partly unseen" at best.
December (idea 6 final) was already looked at by the new-market study.

## GRADING REALITY

Replication matches published numbers: PP frozen top-20 Under ROI 24-25 +1.6, 25-26 +2.0, 26-27 +4.3; Betr top-5 26-27 +9.5 (249 graded, hit 60.2); pooled defensive unpriced Dec 183 graded, hit 64.5, ROI +19.8.

Stored grades apply one rule to every app: early exits are graded normally (X2_LEGS_CERT.md section A; research_x2_legs_build.py 634-665).
The app rules in X2_ONLINE_R5_EDGES (unaudited web sources) protect More/Over only, so **no frozen Under number needs correcting**. Not verified on any settled slip.
Exit = played in Q1/Q2, nothing in Q3/Q4. Worst case below = such Unders voided instead (no app is documented to do this).

| rule (all seasons) | graded | ROI as graded [95%] | if 1H-exit legs void | if <50% min legs void | exit share of wins |
|---|---|---|---|---|---|
| PP top-20 U | 8113 | +2.2 [+0.2,+4.0] | +0.8 [-1.1,+2.7] | +0.6 [-1.4,+2.6] | 3.2% |
| PP top-10 U | 4111 | +3.4 [+0.6,+6.4] | +2.2 [-0.7,+5.1] | +2.1 [-0.7,+5.1] | 3.0% |
| Betr top-5 U | 1058 | +5.6 [+0.2,+10.9] | +5.1 [-0.4,+10.8] | +5.0 [-0.6,+10.5] | 1.1% |
| Pooled defence U | 2879 | +1.9 [-1.5,+5.4] | +0.7 [-2.8,+4.1] | +0.3 [-3.1,+3.6] | 3.1% |

Under legs where the player left in the 1st half hit 87-97% (by app and season). They are 1-2% of legs.
2026-27 only, as graded vs exit-void: PP top-20 +4.3 / +3.5; PP top-10 +7.8 / +7.5; Betr +9.5 / +9.5; pooled defence +13.6 / +12.8.
Overs: the back data grades a 1H-exit More as a loss although the documented rules void it (PP, Underdog, Sleeper, Betr). PP top-20 Over mirror -2.9 as graded, -1.3 voided.
DNP: voids were kept in ranking (picked, then void). DNP share of picks 3.4-3.9%, mostly Questionable.

## PRE-REGISTERED VARIANTS (flat ROI at the app break-even, day-clustered 95%, graded legs in brackets)
| variant | dev | validation | final | final legs/day | final p vs random / same-price |
|---|---|---|---|---|---|
| 2A return g1-2 | -3.7 [-10.7,+3.2] (604) | +1.7 [-10.7,+13.0] (218) | -9.2 [-31.3,+10.9] (102) | 1.8 | .31 / .50 |
| 2B first game back | -10.3 [-24.8,+4.0] (160) | -5.4 [-30.4,+18.8] (48) | -11.7 [-52.6,+22.2] (23) | 0.4 | - |
| 3A dog>=10 starters U | +1.2 [-4.0,+6.4] (1329) | +11.9 [+4.4,+19.4] (505) | -3.4 [-13.3,+6.5] (288) | 5.2 | .07 / .13 |
| 3B dog>=8 starters U | +0.1 [-4.0,+4.1] (2359) | +3.5 [-2.8,+9.6] (906) | +1.2 [-5.4,+8.0] (597) | 10.8 | .017 / .001 |
| 4A steals 1.5 U | -4.8 [-13.2,+3.4] (401) | -15.1 [-29.4,-1.6] (197) | -2.3 [-6.0,+1.5] (1454) | 25.0 | degenerate |
| 4B threes 2.5+ U | -1.8 [-6.5,+2.9] (1234) | +1.0 [-6.0,+8.2] (500) | -8.2 [-11.9,-4.4] (1367) | 23.6 | degenerate |
| 5 base PP top-20 | +1.4 [-1.1,+3.9] (4988) | +2.9 [-0.6,+6.6] (2000) | +5.0 [0.0,+9.4] (1096) | 20 | .001 / .001 |
| 5A gap>=1 unit | -0.2 [-2.6,+2.2] (4734) | +2.1 [-2.1,+6.3] (1808) | +3.5 [-1.4,+8.3] (1078) | 19.8 | .001 / .001 |
| 5B gap>=0.25 sd | -0.3 [-2.8,+2.2] (4790) | +4.3 [+0.5,+8.1] (1890) | +4.8 [0.0,+9.4] (1094) | 20 | .001 / .001 |
| 6A derived high U | inner dev -2.7 [-10.3,+5.2] (373) | none | +10.3 [+1.8,+18.5] (187) | 10 | .002 / .002 |
| 6B derived low O | inner dev -13.7 [-22.8,-4.6] (380) | none | -1.2 [-11.5,+9.4] (191) | 10 | .08 / .017 |

5A minus base (paired): -1.6 [-2.8,-0.3], -0.8 [-3.1,+1.6], -1.5 [-3.9,+0.7]. 5B minus base: -1.7 [-2.8,-0.6], +1.4 [-0.5,+3.3], -0.1 [-1.8,+1.4].
4A/4B controls are degenerate (no ranking choice, so the shuffle equals the rule).
The final-window base covers 60 days against 62 in the frozen replication (+5.0 vs +4.3); cause not traced.

Break-even per structure (slip rows in results table, section `slip`), final window: PP base 57.8% clears every PP Power/Flex bar on the point estimate and P3, P5, P6, F4-F6 on the 95% lower bound.
3A on PrizePicks 50.0% and Betr 47.1% clears nothing. 6A: PP 32 legs (app detail), Betr 62.3% (53), Sleeper 74.7% (71) vs 67.3; no lower bound clears.

## VERDICTS
1. Grading: no Under correction under documented rules. Over back data is wrong (too harsh) for 1H exits.
2. Return from absence: dead. The line is already cut (line/pre-absence mean 0.89 in game 1, actual 0.86-0.91).
3. Big underdog starters: dead. Validation +11.9 did not repeat (-3.4). The blind grid flips sign too (starter dog>=10 U: val -1 to -5, final -13 to -14). 3B is better than random but not profitable with any confidence.
4. Low-count Unders: dead. No window has a positive lower bound.
5. Minimum gap: no improvement. Significantly worse on dev, flat on final.
6. Derived lines: period lines look like a near-fixed ratio of the main line (slope of ratio on player share about 0.0-0.35); shot-attempt lines follow the player (0.6-1.0). 6A failed dev and passed December only: not a survivor. Worth one forward test on January data, nothing more.

Survivor: none of the new ideas. The frozen PrizePicks Under baseline is unchanged.

## MEASURED vs ASSUMED
Measured: all ROI, hit, void, exit shares from stored grades and period box scores.
Assumed: app early-exit rules (web sources, unaudited); flat ROI at app break-even is not slip ROI (no correlation or void-reduction modelling); spreads possibly stamped after the leg snapshot (2.3-3.0% of 2026-27 legs, 0% earlier by the check) were set missing.
Not verified: any settled slip; app rule texts at source; period data gaps 12-11 and 12-23.
