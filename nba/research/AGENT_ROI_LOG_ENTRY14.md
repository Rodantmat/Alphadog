# AGENT ROI LOG - ENTRY 14 (ROI finder, round 14, AlphaDog NBA)

Data: legs_graded UNION legs_graded_live, last graded day 2026-12-21. 154 regular days, HO9 = 12-13..21 (9 days), OOS5 = 12-17..21 (5 days).
Scripts: nba/research_roi_r14f.py (features), research_roi_r14.py (ROI chain), research_roi_r14c.py (primary structure chain). Lines in nba_research.x_roi_r14_lines (runs r14uM_UD, r14uS_UD, r14c_UDBR, r14pS_PP, r14vU_UD, r14vS_UD, r14cv_UDBR). No builders, production tables or other workflows touched.

## 0. Bottom line
1. Task 1 (mechanism): line-bucket empirical-Bayes "own recent results vs UD line" (ebX/ebA) is the same signal as tr10 (corr .98). Leg-level slope t about 0.8-1.0, no incremental information over tr10. The mechanism is real-looking but weak; nothing at leg level is significant.
2. Task 2 (fresh data): OOS5 is 4-14 slips per candidate (UD4: 1-8). It cannot decide anything. Direction: tr10/trE/trav positive but tiny; ebX N3 negative (-5.4u on 14); veto forms positive (see 4).
3. Task 3: the gate hurts the primary because the primary's best slips contain legs with NO history (NaN fails the gate). Known-cold legs are the real losers. A veto form (drop only known-cold legs, pass NaN) fixes the primary interaction: at T.53 base, vebX +28.5 vs ungated T.55 +18.2, vebA +29.3, vtr10 +22.3. Relaxing caps (P4L3G8) is neutral (ungated +19.2). The veto family is POST HOC (designed after seeing D2), so all veto numbers are in-sample for the design.
4. Best single candidate: UD2 veto vebA (shadow, not adopt). Details in section 6.
5. PP: reject all. Sleeper/Fliff/Betr: not re-run, cite r13 (insufficient). 

## 1. Task 1 - EB mechanism (MECH, UD pool T.535 RK7, 7868 legs)
Bucket = (prop, side, floor(line)); base rate two-level shrunk (K0=40, K00=50), strictly as-of. ebX = sum(won - base) over last W appearance days / (n+K); ebA = shrunk win rate.
| feature | slope b | t |
|---|---|---|
| tr10 | +.039 | +1.1 |
| trE | | +0.9 |
| trav | | +0.9 |
| trb10 | | +1.1 |
| ebX_k8_w10 | +.050 | +0.8 |
| ebA_k8_w10 | | +1.0 |
corr(tr10, ebX) = +.98; joint OLS not significant. At T.545 RK3 all slopes are <= 0 with |t|<1.3. Base rates of line buckets are about .5 (efficient lines), so shrinking toward them changes nothing.
Leg-level pass vs fail, HO9: tr10 won .667 vs .479 (n87/140), trE .702 vs .462, ebX .657 vs .459 (n105/159), ebA .642 vs .503. IS split is only +.007 / -.007. The hold-out gap is large, the in-sample gap is not: hold-out is 9 days and was visible in r12.

## 2. Task 2 - Fresh-data (OOS5 12-17..21; HO9 12-13..21) UD2, nested N3, slips/days/units
| candidate | HO9 | OOS5 | twin ungated |
|---|---|---|---|
| tr10 .6 | 45sl +28.0u (+62%) | 10sl +3.5u (+35%) | HO9 42sl -0.3u, OOS5 30sl -1.8u |
| trE .6 | 28sl +17.4u | 4sl +1.5u | |
| trav .6 | 43sl +28.6u | 10sl +3.5u | |
| ebX N3 | 47sl +15.8u (+34%) | 14sl -5.4u (-39%) | |
| ebA FIX RK7 | | 10sl -4.9u | |
| veto vtr10 N3 | 20sl +4.8u (+24%) | 13sl +1.9u (+15%) | same twin |
| veto vebX N3 | 31sl +1.9u (+6%) | 9sl +0.9u (+10%) | |
| veto vebA N3 | 16sl +5.5u (+34%) | 11sl +4.8u (+44%) | |
| veto vebA FIX RK5 | 41sl -0.1u | 14sl +5.2u (+37%) | HO9 68sl -1.4u, OOS5 34sl -0.3u |
Honest status: HO9 (12-13..16) was visible in r12/r13, so only OOS5 is untouched, and trE/trav/veto were chosen after seeing HO9. OOS5 n is 9-14 slips; paired CIs are wide. This is a direction check only.

## 3. Task 3 - Why the gate hurts the primary (UDBR+UDHR, 2Px2 + 4Fx1, T.55 RK5/RK3, caps P3L2G6)
- Gate passes only 17-37% of pool legs; days with <4 gated legs in the 2P pool: tr10 54, ungated 2.
- D2 (key): 539 kept ungated slips by tr10>=.6 status: all legs pass n58 ROI +12.9; has-NaN leg n309 ROI +37.0; some known-fail leg n172 ROI -13.7. Gate removes the best group because NaN fails.
- Caps: ungated raw 887 slips -> kept 539 (+18.2%); the L2 (player-prop-side) cap drops 340 slips whose ROI is +19.4% (as good as kept). P4L3G8 keeps 739 (+19.2%, dd 20.7u, paired +1.0 [-4.7,+6.9]); nocap 887 (+18.7%, dd 28u). So caps are not the harm; they are mildly protective for DD and roughly neutral for ROI.
- Gated pool + relaxed caps: tr10 .6 T.55 P4L3G8 +10.0% dd 51u (worse). Gate does not recover.
- Veto (NaN passes, known-cold removed), primary 2Px2+4Fx1, caps P3L2G6 | P4L3G8:
| variant | slips/day | ROI | 25/26 | 26/27 | HO9 | OOS5 | lose% | run | dd | drought | paired vs primary |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ungated T.55 P3L2G6 (primary) | 3.50 | +18.2 | +19.3 | +16.1 | +20.6/26 | +15.7/13 | 56 | 6 | 18.5u | 21 | - |
| ungated T.55 P4L3G8 | 4.80 | +19.2 | +19.9 | +18.0 | +21.5/37 | +8.1/19 | 57 | 7 | 20.7u | 24 | +1.0 |
| vtr10 T.55 P3L2G6 | 3.18 | +21.8 | +13.7 | +40.7 | +85.6/22 | +53.3/12 | 49 | 6 | 27.8u | 39 | +3.6 [-11.5,+18.0] |
| vtrE T.55 P3L2G6 | 3.07 | +20.8 | +15.9 | +32.9 | +85.9/20 | +77.2/9 | 46 | 7 | 14.0u | 22 | +2.6 |
| vebX T.55 P3L2G6 | 3.10 | +14.2 | +7.9 | +27.8 | | | 49 | 6 | 27.3u | 52 | -4.0 |
| vebA T.55 P3L2G6 | 2.72 | +20.4 | +10.8 | +47.1 | +38.9/17 | +100/8 | 49 | 6 | 25.0u | 40 | +2.2 |
| ungated T.53 P3L2G6 | 3.90 | +12.0 | +3.1 | +28.0 | -2.1/35 | -6.1/19 | 52 | 5 | 58.6u | 92 | -6.2 |
| vtr10 T.53 P3L2G6 | 3.47 | +22.3 | +16.6 | +33.3 | +45.8/31 | +47.0/17 | 54 | 8 | 26.9u | 30 | +4.1 [-11.1,+18.9] |
| vtrE T.53 P4L3G8 | 4.63 | +22.5 | +9.0 | +47.8 | +65.7/43 | +64.8/25 | 52 | 6 | 41.6u | 79 | +4.3 |
| vebX T.53 P3L2G6 | 3.47 | +28.5 | +26.3 | +32.6 | +15.4/32 | +31.7/18 | 48 | 6 | 26.7u | 38 | +10.3 [-4.8,+25.3] du/day +.354 [-.171,+.871] |
| vebX T.53 P4L3G8 | 4.81 | +23.1 | +20.4 | +27.9 | +11.0/43 | +20.5/24 | 51 | 6 | 30.0u | 30 | +4.9 |
| vebA T.53 P3L2G6 | 3.01 | +29.3 | +27.5 | +33.0 | +39.9/27 | +80.2/15 | 47 | 7 | 22.0u | 29 | +11.1 [-9.6,+31.5] |
| vebA T.53 P4L3G8 | 4.28 | +25.4 | +17.8 | +41.6 | +53.5/38 | +86.3/22 | 56 | 7 | 34.4u | 42 | +7.2 |
Every paired CI against the primary includes 0. Gains come mainly from lowering the T cut to .53 with a veto filter holding DD (ungated T.53 alone is dd 58.6u). About 40 post-hoc primary variants were examined; placebo (shuffled features) on the veto primary variants was NOT run, so treat as hypothesis only. (Ungated primary placebo in the gated run: trE T.53 big exceeded 100% of placebo; tr10 T.55 base and ebX T.55 base were at placebo level.)

## 4. UD2 results, clean run (r14vS_UD, MODES=STUDY only; N0 = +14.9 reproduces r12/r13 exactly)
Nested, IS<=12-12 (ROI, deflated, 25/26 (Mar-Apr), 26/27, HO9, slips/day, lose%, run, DD):
| series | ROI | defl | 25/26 | 26/27 | HO9 (n) | spd | lose | run | dd | drought |
|---|---|---|---|---|---|---|---|---|---|---|
| N0 ungated | +14.9 | +0.1 | +26.5 | -1.3 | -0.8 (42) | 7.9 | 42% | 5 | 51.0u | 34 |
| N3 tr10 .6 (r14uS) | +44.7 | +28.3 | +54.9 | +29.1 | +62.1 (45) | 7.4 | 30% | 3 | 22.5u | 16 |
| N3 trav .6 | +36.9 | +18.3 | +48.1 | +22.0 | +66.5 | 6.5 | 32% | 3 | 30u | 24 |
| N3 ebX .03 (no veto) | +36.5 | +16.5 | +56.0 | +11.0 | +33.6 | | 35% | 5 | 51.5u | 30 |
| veto N3 vtr10 .6 | +27.9 | +9.3 | +37.2 | +8.0 | +24.1 (20) | 6.1 | 38% | 4 | 19.0u | 21 |
| veto N3 vtrav .6 | +26.0 | +3.4 | +40.4 | -1.0 | +5.6 (37) | 6.8 | 38% | 5 | 40u | 24 |
| veto N3 vtrE .6 | +0.7 | -21.2 | +26.5 | -28.3 | +8.3 | 8.3 | 40% | 7 | 127.5u | 43 |
| veto N3 vebX k8 w10 .03 | +37.4 | +19.2 | +46.5 | +19.7 | +6.2 (31) | 6.5 | 34% | 3 | 20.0u | 16 |
| veto N3 vebA k8 w10 .6 | +39.6 | +16.9 | +50.2 | +18.8 | +34.1 (16) | 5.7 | 39% | 6 | 26.5u | 21 |
| veto N1 (nested over thresholds) vebX / vebA | +15.4 / +16.9 | -4.4 / -3.9 | | -15.1 / -14.5 | | | 43/44% | 9 | 62/77u | |
FIX cell (no cell selection, T.535, caps o10) with veto gate, ALL / 25-26 / 26/27 / lose / run / dd / drought:
| gate | cell | ROI | defl | 25/26 | 26/27 | HO9 (n) | OOS5 (n) | spd | lose | run | dd |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ungated | RK5 | +12.5 | +0.1 | +17.8 | -1.4 | -2.1 (68) | -0.3u (34) | 9.0 | 41% | 5 | 57.8u |
| ungated | RK7 | +7.8 | -6.5 | +17.9 | -13.2 | +4.4u (74) | -0.2u (35) | 9.6 | 42% | 10 | 133.5u |
| vebA k8w10 .6 | RK5 | +32.6 | +17.1 | +36.7 | +17.8 | -0.1u (41) | +5.2u (14) | 6.2 | 41% | 6 | 38.0u |
| vebA k8w10 .6 | RK7 | +23.3 | +5.4 | +34.5 | -12.2 | +19.6u (52) | +3.4u (20) | 7.7 | 44% | 8 | 67.5u |
| vebX k8w10 .03 | RK5 | +25.2 | +12.3 | +26.7 | +20.3 | -1.6u (46) | +3.3u (18) | 8.0 | 40% | 6 | 37.0u |
| vtr10 .6 | RK5 | +19.2 | +6.0 | +22.9 | +6.9 | +2.8u (52) | +3.6u (21) | 8.3 | 40% | 7 | 38.0u |
| vtrE .6 | RK5 | +18.8 | +5.3 | +23.7 | +1.8 | +4.0u (48) | +4.6u (19) | 7.8 | 38% | 7 | 44.5u |
| vtrav .6 | RK5 | +21.6 | +6.7 | +28.8 | -2.8 | -2.7u (50) | +3.6u (21) | 8.2 | 39% | 9 | 52.0u |
Paired vs ungated twin: vebA RK5 IS +20.1 [+4.5,+34.4] P(<=0) .02, OOS5 +37.9 [+24.6,+73.4] (5 days); vebA RK7 HO9 +31.7 [+9.4,+57.0]. vebX RK5 IS +12.8 [-2.0,+27.1]. vtr10/vtrE/vtrav RK5 IS CIs include 0.
Placebo (10 sweeps, du/day gain over N0, veto forms): N3 vtr10 real +.225 vs placebo max -.080 (100%); N3 vtrav 100%; N3 vebX real +.644 vs max -.049 (100%); N3 vebA +.566 vs max +.273 (100%); N3 vtrE 20% (fails). Caveat: placebo volume confound (shuffled gates lose volume, placebo means are strongly negative), so the 100% rank is generous.
UD4: all candidates are 1-8 slips in OOS5 and N3 veto/no-veto du/day gain is at placebo level (50-60%) except trav (90%). Not recommended; round-1 UD4 trav +49.1 / ebX +41.6 remain post-hoc small-n (97-98 slips, dd 10-12u) and fail OOS5.

## 5. Task 4 - Risk (ALL days in-season, nested starts March)
| candidate | slips/day | lose% days | longest losing run | max DD | longest drought |
|---|---|---|---|---|---|
| UD2 N0 ungated | 7.7 | 43 | 5 | 51u | 42 |
| UD2 N3 tr10 | 7.3 | 28 | 3 | 22.5u | 16 |
| UD2 N3 trav | 6.5 | 32 | 3 | 30u | 24 |
| UD2 veto N3 vebX | 6.2 | 34 | 3 | 20u | 25 |
| UD2 veto N3 vebA | 5.6 | 38 | 6 | 26.5u | 26 |
| UD2 veto FIX vebA RK5 | 6.1 | 40 | 6 | 38u | 30 |
| UD primary ungated | 3.5 | 56 | 6 | 18.5u | 21 |
| UD primary vebX T.53 | 3.47 | 48 | 6 | 26.7u | 38 |
| UD primary vebA T.53 | 3.01 | 47 | 7 | 22.0u | 29 |
| UD primary tr10 gated T.55 | 2.8 | 48 | 4 | 38u | 56 |
| PP all gated | negative | | | | |
Primary structures lose 47-57% of days because each day carries 3-4 slips with big payouts; UD2 Power n10 loses 28-43% of days with smaller DD in units.

## 6. Task 5 - Per-app and recommendation
| app | structure | slips/day | ROI | 25/26 | 26/27 | lose% | run | max DD | verdict |
|---|---|---|---|---|---|---|---|---|---|
| UD | UD2 Power n10 T.535 RK5, veto vebA_k8_w10>=.6 (FIX cell) | 6.2 | +32.6 (defl +17.1) | +36.7 | +17.8 | 41 | 6 | 38u | SHADOW (recommended frozen test) |
| UD | UD2 veto vebX_k8_w10>=.03 N3 | 6.5 | +37.4 (defl +19.2) | +46.5 | +19.7 | 34 | 3 | 20u | shadow (alternate) |
| UD | UD2 tr10>=.6 N3 | 7.4 | +44.7 (defl +28.3) | +54.9 | +29.1 | 30 | 3 | 22.5u | shadow (existing r13 forward test, keep running) |
| UD | primary UDBR+UDHR, veto vebX T.53 P3L2G6 | 3.5 | +28.5 (paired +10.3 [-4.8,+25.3]) | +26.3 | +32.6 | 48 | 6 | 26.7u | shadow only, not placebo-tested |
| UD | UD4 any gate | 3-4 | +20-50 | | | 52-57 | 4-10 | 10-30u | reject (1-8 OOS slips, placebo level) |
| UD | ungated primary (current) | 3.5 | +18.2 | +19.3 | +16.1 | 56 | 6 | 18.5u | keep as production baseline |
| PP | PP2P/3P/4F/5F, any gate | | N0 +10.5/-0.2/+14.7/+17.7; gated lower | | | | | | reject |
| Sleeper | | | insufficient (r13) | | | | | | reject / insufficient |
| Fliff | | | insufficient (r13) | | | | | | reject / insufficient |
| Betr | | | no rows | | | | | | n/a |

### Recommended ONE frozen forward test (FT14-1)
SPEC (freeze before 12-22 games, no changes):
- S1 app/structure: Underdog 2-pick Power (UD2), n10 per day, max 10 slips/day.
- S2 cell: T.535, RK5, caps o10, key p_hier, as-of side drop S:A:r0 (identical to r12 FIX cell).
- S3 gate: veto form: drop a leg only if vebA_k8_w10 is defined (n>=3) and < 0.6; legs with no history pass. ebA = (sum won + 8*p0_current_bucket)/(n+8) over last 10 appearance-days, bucket = (prop, side, floor(line)), p0 two-level shrunk (K0=40, K00=50), strictly as-of.
- S4 twin: record the ungated same-cell slips (T.535 RK5) every day for the paired comparison.
- S5 stake: 1u per slip, no staking changes. UD rules: no Power over 2 picks, no single-leg, <=1 shared player between slips.
- S6 evaluation: first read at 30 slip-days (about 30 days) or 150 slips, whichever is later; success = gated ROI > 0 and paired dROI vs twin > 0 with 90% CI lower bound > -10; kill if paired dROI < -10 after 30 days or DD > 50u.
- S7 reporting: daily slips/units, running DD, drought, lose% vs twin.
Why this one: best deflated ROI at fixed cell (no cell-selection luck: +17.1), both seasons positive (+36.7 / +17.8), paired IS CI excludes 0 [+4.5,+34.4], OOS5 +5.2u on 14 slips vs twin -0.3u, HO9 -0.1u (flat). Weaknesses (state plainly): post-hoc veto family, one of about 6 features x several thresholds; N1 nested-over-thresholds version of vebA is -3.9 deflated, so the threshold is not robust; HO9 flat; k4 vs k8 matters; OOS5 n is 14; no true out-of-sample proof exists yet. It is a shadow test only, not adoption.

## 7. Pipeline caveat (nondeterminism)
r14vU (MECH+STUDY in one process) produced ungated cells slightly different from r14uS (FIX RK5 +13.3 vs +12.5, N0 nested +4.2 vs +14.9). Data row counts and tr10 feature check were identical. Running STUDY alone (r14vS) reproduced r12/r13 exactly (N0 +14.9, FIX RK5 +12.5, RK7 +7.8). Likely cause: MECH mutating the cached pool state (S.PC) before STUDY. Rule: one mode per process; ignore r14vU nested-vs-twin numbers, use r14vS.

## 8. Verdicts
- EB mechanism: no incremental value over tr10 (same signal). Reject as a separate feature; keep ebA/ebX only as veto form candidates.
- Gate as a pre-filter (NaN fails): hurts the primary; do not use on UDBR/UDHR.
- Veto form: promising in-sample, post hoc; shadow.
- PP: reject. SL/FL: insufficient. Betr: n/a.
- Nothing here qualifies for adopt.

## 9. Next 5 ideas
1. Run placebo on veto primary variants (T.53 vebX/vebA) and the nested veto N1 with finer threshold grid to check robustness.
2. Leg-level logistic model with has-history flag as an explicit feature (history-missing legs may be a separate winning population).
3. Examine why no-history legs win (new props/new players, line misprice) and whether a low-n shrinkage prior should be used rather than veto.
4. Day-level cap on same-side exposure to reduce DD for UD2 gated.
5. Re-read FT14-1 and the r13 tr10 forward test at 30 days; deflate by number of candidates tested (about 40 in r14).
