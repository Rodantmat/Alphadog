# X2 R5TEST R1: grading reality and the testable ideas of X2_ONLINE_R5_EDGES (research only, 2026-12-24)

## PRE-REGISTRATION (committed before the first run)
Script `nba/research_x2_r5test.py`, results `nba_research.x2_r5test_out`. Data state: x2_legs AFTER the p_mkt repair of 10-20..11-21 (repair rows stamped 17:49 UTC 12-24).
Windows: dev <= 2026-01-31, validation 02-01..06-30, final 2026-07-01.. (separate run, once). Exact variants are the `VARIANTS` dict in the script:
2A/2B return from absence, 3A/3B underdog starters, 4A steals 1.5 U, 4B threes 2.5+ U, 5A/5B minimum gap, 6A/6B derived lines
(idea 6 has no lines before 2026-27: inner dev 10-20..11-30, final 12-01..).
The final season has been looked at by many studies; these cuts were not run before, so it is "partly unseen" at best.

## DEV / VALIDATION RESULTS (run 51639154399, committed before the final run; variants unchanged)

### Replication (matches published numbers)
PP frozen top-20 Under ROI 24-25 +1.6, 25-26 +2.0, 26-27 +4.3; Betr top-5 26-27 +9.5 (249 graded, hit 60.2); pooled defensive unpriced Dec 183 graded, hit 64.5, ROI +19.8.

### Grading reality
Stored grades apply one rule to every app: early exits are graded normally (X2_LEGS_CERT.md section A; research_x2_legs_build.py 634-665).
The app rules in X2_ONLINE_R5_EDGES (unaudited web sources) protect More/Over only, so Unders need no correction. Not verified on any settled slip.
Exit = played in Q1/Q2, nothing in Q3/Q4. Worst case below = such Unders voided instead (no app is documented to do this).

| rule (all seasons) | graded | ROI as graded [95%] | if 1H-exit legs void | if <50% min legs void | exit share of wins |
|---|---|---|---|---|---|
| PP top-20 U | 8113 | +2.2 [+0.2,+4.0] | +0.8 [-1.1,+2.7] | +0.6 [-1.4,+2.6] | 3.2% |
| PP top-10 U | 4111 | +3.4 [+0.6,+6.4] | +2.2 [-0.7,+5.1] | +2.1 [-0.7,+5.1] | 3.0% |
| Betr top-5 U | 1058 | +5.6 [+0.2,+10.9] | +5.1 [-0.4,+10.8] | +5.0 [-0.6,+10.5] | 1.1% |
| Pooled defence U | 2879 | +1.9 [-1.5,+5.4] | +0.7 [-2.8,+4.1] | +0.3 [-3.1,+3.6] | 3.1% |

Overs: the back data grades a 1H-exit More as a loss although the documented rules void it. PP top-20 Over mirror -2.9 as graded, -1.3 voided.
DNP: voids were kept in ranking (picked, then void). DNP share of picks 3.4-3.9%, mostly Questionable.

### Pre-registered variants (flat ROI at the app break-even, day-clustered 95%)
| variant | dev ROI (graded) | validation ROI (graded) |
|---|---|---|
| 2A return g1-2 | -3.7 [-10.7,+3.2] (604) | +1.7 [-10.7,+13.0] (218) |
| 2B first game back | -10.3 [-24.8,+4.0] (160) | -5.4 [-30.4,+18.8] (48) |
| 3A dog>=10 starters U | +1.2 [-4.0,+6.4] (1329) | +11.9 [+4.4,+19.4] (505) |
| 3B dog>=8 starters U | +0.1 [-4.0,+4.1] (2359) | +3.5 [-2.8,+9.6] (906) |
| 4A steals 1.5 U | -4.8 [-13.2,+3.4] (401) | -15.1 [-29.4,-1.6] (197) |
| 4B threes 2.5+ U | -1.8 [-6.5,+2.9] (1234) | +1.0 [-6.0,+8.2] (500) |
| 5 base PP top-20 | +1.4 [-1.1,+3.9] (4988) | +2.9 [-0.6,+6.6] (2000) |
| 5A gap>=1 unit | -0.2 [-2.6,+2.2] (4734); paired -1.6 [-2.8,-0.3] | +2.1 [-2.1,+6.3] (1808); paired -0.8 [-3.1,+1.6] |
| 5B gap>=0.25 sd | -0.3 [-2.8,+2.2] (4790); paired -1.7 [-2.8,-0.6] | +4.3 [+0.5,+8.1] (1890); paired +1.4 [-0.5,+3.3] |
| 6A derived high U (inner dev) | -2.7 [-10.3,+5.2] (373) | no window |
| 6B derived low O (inner dev) | -13.7 [-22.8,-4.6] (380) | no window |

4A/4B controls are degenerate (no ranking choice, so the shuffle equals the rule).
