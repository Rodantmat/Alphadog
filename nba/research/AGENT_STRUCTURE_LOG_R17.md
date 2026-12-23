# AGENT STRUCTURE LOG R17 (AlphaDog NBA, Sonnet only)

Script: nba/research_structure_r17.py (stages POS, TIER, GMUL, FRONTIER, FWD, all in one process). Workflow nba-research-run.yml only (run r17b, 295 s; r17a crashed on a None guard before any result and was discarded). No builder or other workflow touched. Tables: nba_research.x_structure_r17_lines/_cells/_series (run r17b). Data: legs_graded UNION legs_graded_live to 2026-12-21 (last graded day; legs_graded_live holds 0 rows on or after the 2026-12-22 freeze).
Eval days = R15 month walk-forward days: 101 regular days (42 in 25/26, 59 in 26/27, 11 hold-out). Everything is on these days, so ROI differs slightly from R16 all-day tables (e.g. P4 k.5 +28.5 here vs +25.3 on all days). Deflated = raw - 8. "Core unit" = min(SD parity, worst-season SD parity, 5%-tail parity vs live primary at 0.3u, and p95 daily stake <= 1.5u). Profit/day = core unit x pnl per eval day (all 101 days, bet or not). Paired dProfit/day lines in the raw log versus the primary are at 1u stakes (not scale matched), so only the dROI part of those is comparable; scale-matched profit/day is the column below.

## 1. Nested position-based admission vs count caps (task 1)
List = all 16 UD sources, exposure caps (30,24,60), W0 stakes, 44.8 slips/day, 154 regular days. Position buckets 1-3, 4-6, 7-9, 10-12, 13-15, 16-20, 21-30, 31+. Month m admits a bucket only if its as-of stake-weighted ROI (months < m, shrunk by 40 stake units) exceeds thr 0/4/8 pts; ANY or PREFIX. Rank STATIC (source priority) or ASOF (sources re-ranked monthly by as-of source ROI).

| rule | spd | ROI (defl) | 25/26 | 26/27 | HO | lose % | run | drought | core unit | stake mean/p95/max | profit/day |
|---|---|---|---|---|---|---|---|---|---|---|---|
| count cap N6 static | 6.0 | +22.5 (+14.5) | +26.8 | +19.0 | +41.4 | 52 | 5 | 15d | 0.150 | 0.84/0.90/0.90 | +0.189 |
| count cap N8 static | 8.0 | +21.5 (+13.5) | +23.4 | +19.9 | +44.5 | 51 | 5 | 27d | 0.129 | 0.89/1.03/1.03 | +0.192 |
| count cap N10 static | 10.0 | +20.2 (+12.2) | +20.3 | +20.0 | +48.9 | 55 | 5 | 30d | 0.120 | 0.94/1.20/1.20 | +0.190 |
| count cap N12 static | 12.0 | +19.3 (+11.3) | +20.2 | +18.4 | +42.0 | 54 | 6 | 30d | 0.113 | 0.96/1.24/1.35 | +0.185 |
| count cap N15 static | 14.9 | +19.3 (+11.3) | +21.5 | +17.1 | +39.7 | 54 | 6 | 30d | 0.095 | 0.89/1.17/1.29 | +0.171 |
| count cap N30 static | 29.0 | +15.5 (+7.5) | +16.7 | +14.3 | +30.3 | 53 | 6 | 30d | 0.088 | 0.99/1.34/1.49 | +0.154 |
| count cap N10 as-of rank | 10.0 | +19.2 (+11.2) | +22.9 | +15.6 | +30.1 | 57 | 6 | 30d | 0.124 | 0.90/1.12/1.18 | +0.172 |
| count cap N15 as-of rank | 14.9 | +19.7 (+11.7) | +21.1 | +18.4 | +40.5 | 57 | 6 | 32d | 0.102 | 0.90/1.17/1.32 | +0.177 |
| ADMIT static thr0 (ANY=PREFIX) | 21.1 | +16.9 (+8.9) | +18.9 | +14.8 | +39.7 | 56 | 6 | 30d | 0.091 | 0.93/1.23/1.37 | +0.158 |
| ADMIT static thr4 ANY | 14.0 | +18.9 (+10.9) | +20.7 | +17.1 | +39.7 | 55 | 6 | 30d | 0.098 | 0.86/1.13/1.27 | +0.162 |
| ADMIT static thr4 PREFIX | 13.1 | +18.4 (+10.4) | +19.9 | +17.1 | +39.7 | 55 | 6 | 30d | 0.107 | 0.91/1.23/1.39 | +0.167 |
| ADMIT static thr8 ANY | 12.3 | +19.8 (+11.8) | +20.7 | +18.8 | +44.6 | 56 | 6 | 32d | 0.098 | 0.82/1.13/1.27 | +0.162 |
| ADMIT static thr8 PREFIX | 9.6 | +20.2 (+12.2) | +19.9 | +20.5 | +47.6 | 56 | 6 | 30d | 0.107 | 0.83/1.23/1.39 | +0.167 |
| ADMIT as-of thr0 ANY | 27.4 | +15.7 (+7.7) | +15.6 | +15.9 | +36.0 | 54 | 6 | 30d | 0.095 | 0.96/1.30/1.46 | +0.151 |
| ADMIT as-of thr4 ANY | 16.5 | +19.6 (+11.6) | +21.5 | +18.1 | +36.0 | 54 | 6 | 37d | 0.130 | 0.92/1.36/1.61 | +0.181 |
| ADMIT as-of thr8 ANY | 11.9 | +21.1 (+13.1) | +21.5 | +20.6 | +45.7 | 55 | 7 | 58d | 0.130 | 0.80/1.17/1.30 | +0.169 |
| ADMIT as-of thr4/thr0 PREFIX | 14.4/25.6 | +36.8 / +13.2 | na / +1.8 | +36.8 / +16.5 | - | - | - | - | - | - | degenerate (admits nothing in most months) |

Reading:
- Admission by as-of position quality reproduces the count caps but does not beat them. The best nested static rule (thr 8 PREFIX, 9.6/day, +12.2 defl) equals count cap N10 (paired dROI +0.0 [-1.7,+1.7]). thr 0 (admit anything as-of positive) is worse than N10 (paired dROI -3.3 [-6.4,-0.2]).
- With thr 0 the static rule admits positions 1-15 or 1-20 in nearly every month; with thr 8 it admits 1-3, 4-6, 7-9 and 13-15 and drops 10-12 in most months (pattern 0124), which matches the R16 full-sample marginal table (10-12 about 0, 16+ about 0 or negative). It reaches the same place as a count cap but not better: bucket ROIs are noisy, so an as-of rule needs the same data a fixed cap already encodes.
- As-of source re-ranking is worse than the static priority (ASOF N6 +9.1 defl vs static N6 +14.5; ASOF N10 -1.0 paired dROI [-4.7,+2.3] vs static N10). The static source priority (core first, volume last) carries real information; monthly source ROI is too noisy to improve it.
- Max profit/day is at N6-N10 (+0.19u/day) for every rule; no admission rule moves it.

## 2. Gate as stake multiplier on core slips, nested (task 2)
Books P4 k.5 W0 P6L5G12 (339 slips on eval days) and CORE4 (BD,HD,B57,H57, 286 slips). Gate flag per slip from as-of tr10 (>=.6, >=6 prior days). Multipliers by flag (allpass / hasfail / nanonly) from a frozen 14-config grid, normalised outcome-free to equal total stake; all slips kept.

Flag ROI (1u, whole sample): P4 k.5 allpass +17.2 (n 61; 25/26 -18.0, 26/27 +41.7), hasfail +16.6 (n 362; +24.5 / -2.4), nanonly +51.7 (n 139; +36.6 / +91.8). CORE4: allpass +19.5, hasfail +20.7, nanonly +27.3. The flag is not monotone and flips sign by season; the no-history slips (nanonly) are the best group, which is a new-player/new-prop effect and not a tr10 effect.

| book / rule | ROI (defl) | 25/26 | 26/27 | HO | lose % | run | drought | core unit | profit/day | paired vs ungated, equal stake |
|---|---|---|---|---|---|---|---|---|---|---|
| P4 ungated | +28.5 (+20.5) | +30.1 | +27.0 | +71.2 | 48 | 5 | 13d | 0.225 | +0.207 | - |
| P4 fixed 1.25/.75/1 (best lose%, hindsight) | +29.7 (+21.7) | +27.2 | +31.9 | +80.8 | 43 | 5 | 18d | 0.268 | +0.257 | dROI +1.2 [-3.3,+5.6], dProfit/day +0.026 [-0.067,+0.123] |
| P4 fixed 1/.75/1 | +30.2 (+22.2) | +29.1 | +31.2 | +79.2 | 43 | 5 | 18d | 0.257 | +0.250 | dROI +1.7 [-1.5,+4.7] |
| P4 fixed 1/.5/1 (best ROI, hindsight) | +32.5 (+24.5) | +27.6 | +37.1 | +89.2 | 44 | 5 | 18d | 0.215 | +0.226 | dROI +4.1 [-3.5,+11.2], P 0.81 |
| P4 fixed 1.5/.5/1 | +31.3 (+23.3) | +23.4 | +38.0 | +90.4 | 47 | 5 | 18d | 0.234 | +0.236 | dROI +2.8 [-7.5,+12.7] |
| P4 NESTED ROI rule | +25.8 (+17.8) | +16.0 | +33.7 | +89.2 | 50 | 5 | 36d | 0.200 | +0.162 | dROI -2.7 [-16.3,+10.7] |
| P4 NESTED LOWDD rule | +29.8 (+21.8) | +33.3 | +27.0 | +71.2 | 47 | 5 | 16d | 0.218 | +0.196 | dROI +1.3 [-9.9,+12.2] |
| CORE4 ungated | +27.6 (+19.6) | +24.2 | +30.9 | +61.0 | 48 | 5 | 16d | 0.225 | +0.176 | - |
| CORE4 fixed 1/.75/1 | +28.1 (+20.1) | +20.9 | +35.2 | +71.6 | 45 | 5 | 16d | 0.258 | +0.205 | dROI +0.5 [-3.2,+4.1] |
| CORE4 NESTED ROI (never leaves 1/1/1) | +27.6 | +24.2 | +30.9 | +61.0 | 48 | 5 | 16d | 0.225 | +0.176 | 0 |
| CORE4 NESTED LOWDD | +27.2 (+19.2) | +21.0 | +33.1 | +67.1 | 45 | 5 | 16d | 0.222 | +0.173 | dROI -0.4 [-4.2,+3.5] |

Reading: as a multiplier the gate adds at most +1 to +4 ROI points in hindsight (all paired CIs include 0), and the nested version loses to the ungated book (ROI rule -2.7) or ties it (LOWDD +1.3). The gentle penalty only (hasfail 0.75, others 1) lowers losing days 48% to 43% at the same ROI, but 8 of the 14 grid points and both nested rules are within noise of ungated. Verdict: reject as a stake lever; keep as a shadow flag only. Slip count is preserved by construction.

## 3. Stake tiers by as-of quality for 6-30 slips/day (task 3)
Tiers from as-of ROI q of the slip's (source, position bucket) cell: W0 flat source weights; A (q>=20 1, 10-20 .6, 0-10 .3, <0 .1); A0 (<0 -> 0); C (q>=15 1, 5-15 .5, else .2); B (clip(q/25,.05,1)). Core unit with p95 daily stake <= 1.5u, hard 1.5u/day cap enforced by rank-order admission. Profit per eval day, u/day:

| list | tier | N6 | N10 | N15 | N20 | N30 |
|---|---|---|---|---|---|---|
| static rank | W0 | +0.189 | +0.190 | +0.171 | +0.163 | +0.154 |
| static rank | A | +0.201 | +0.180 | +0.160 | +0.161 | +0.117 |
| static rank | A0 | +0.202 | +0.184 | +0.156 | +0.161 | +0.118 |
| static rank | C | +0.197 | +0.175 | +0.161 | +0.137 | +0.115 |
| static rank | B | +0.191 | +0.179 | +0.145 | +0.131 | +0.117 |
| as-of rank | W0 | +0.136 | +0.172 | +0.177 | +0.155 | +0.156 |
| as-of rank | A | +0.059 | +0.087 | +0.151 | +0.092 | +0.082 |
| as-of rank | B | +0.016 | +0.035 | +0.092 | +0.053 | +0.048 |

ROI (defl) behind the static rows: W0 +14.5/+12.2/+11.3/+9.5/+7.5; A +17.2/+13.4/+10.1/+7.6/+3.8; A0 +17.4/+14.1/+10.5/+8.0/+4.4. Mean daily stake 0.8-1.0u in all rows (max 1.50u, hard cap enforced).
Reading: profit/day does NOT grow beyond 10 slips/day under any as-of tier. It peaks at N6-N10 (+0.19..+0.20u) and falls to +0.15 (flat) or +0.12 (tiered) at N30. As-of quality tiers help only at N6 (+0.012u/day over flat, ROI +2.7 pts, n 606 slips, within noise) and hurt at N15+ because the (source, bucket) cells carry too little history, and tiering by as-of quality removes the diversification of the volume tier. The only way profit/day rises with more slips is more stake, which the 1.5u daily cap forbids: at the cap, the optimum is N6-N10 W0 or A at N6. Beyond 10/day, extra slips are a worse use of the fixed stake budget.

## 4. Low-frustration frontier by ROI band (task 4)
178 candidates (position admission, tiers, gate multipliers fixed and nested, 72-config R15 P4/P5 static grid, gated references), all on the 101 eval days. Filters: deflated ROI >= band, positive 25/26 and 26/27, >= 250 slips. ddn = max DD per 1u of mean daily stake.

| band (defl) | qualify (nested) | rule | config | spd | ROI (defl) | 25/26 | 26/27 | lose % | run | drought | ddn | profit/day |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| >=15 | 65 (4) | min lose% | P4 k.5 x gate 1.25/.75/1 | 3.4 | +29.7 (+21.7) | +27.2 | +31.9 | 43 | 5 | 18d | 5.4 | +0.257 |
| >=15 | | min run | gated GA Wa k.5 (hindsight) | 3.5 | +36.3 (+28.3) | +31.7 | +44.9 | 47 | 4 | 29d | 7.0 | +0.190 |
| >=15 | | min drought | CORE4 k.5 x gate 1.5/.75/1 | 2.8 | +27.7 (+19.7) | +17.5 | +37.2 | 45 | 5 | 13d | 7.2 | +0.190 |
| >=15 | | min ddn | P5 P6L5G12 W2 k.4 | 6.5 | +24.9 (+16.9) | +32.7 | +19.4 | 50 | 4 | 18d | 3.2 | +0.202 |
| >=20 | 24 (1) | min lose% / max profit | P4 k.5 x gate 1.25/.75/1 | 3.4 | +29.7 (+21.7) | +27.2 | +31.9 | 43 | 5 | 18d | 5.4 | +0.257 |
| >=20 | | min run | gated GA Wa k.5 | 3.5 | +36.3 (+28.3) | +31.7 | +44.9 | 47 | 4 | 29d | 7.0 | +0.190 |
| >=20 | | min drought / ddn | P4 k.5 W0 P6L5G12 ungated | 3.4 | +28.5 (+20.5) | +30.1 | +27.0 | 48 | 5 | 13d | 5.0 | +0.207 |
| >=25 | 1 (0 nested) | all metrics | gated GA Wa k.5 (hindsight) | 3.5 | +36.3 (+28.3) | +31.7 | +44.9 | 47 | 4 | 29d | 7.0 | +0.190 |

Reading: the frustration floor does not fall as the ROI band rises: across bands the minimum losing-day share is 43% (>=15 and >=20), 47% at >=25; the shortest losing-day run is 4 and the shortest drought 13d (P4 ungated, band >=20). Losing days of 43-48% are close to the structural floor for slips that win about 50% of the time; going below needs different leg types, not different weighting. The >=25 band is met only by the hindsight-selected gated set (nested gated R16: +22.7 defl, below 25). No candidate with deflated ROI >= 25 survives nesting. Multiplicity: 178 candidates, so differences of 2-3 pts of lose% or a few days of drought between entries are noise. A reasonable low-frustration pick that is not just hindsight: P4 k.5 W0 P6L5G12 (13d drought, run 5, 48%), with P5 W2 k.4 as the lowest-DD option (ddn 3.2, 6.5 slips/day).

## 5. True forward accrual (task 5)
Freeze 2026-12-22. legs_graded_live rows on or after the freeze: 0 (latest graded day 2026-12-21). Forward n = 0 slips, 0 graded days for every set. All sets are at 0 of 100 slips for the first checkpoint (median calendar days to 100 slips: primary 29, P4 28, P5 21, wide 17, GA Wa 32, GA Wb 72, PP 27). There is no unbiased forward evidence yet. The script is rerunnable (env DEND=<date> FREEZE=2026-12-22 STG17=FWD) and will score the forward window and compare with SPEC thresholds as soon as graded days after 12-21 exist.

Context windows (NOT forward: HO days were visible when configs were chosen; the last 30 days also include fitted days). Status vs SPEC: all CONTINUE.

| set | window | n | ROI (defl) | lose % | run | DD at core unit (alarm @100) | status |
|---|---|---|---|---|---|---|---|
| T.55 primary | HO 12-10..12-21 | 32 | +39.8 (+31.8) | 64 | 4 | 2.10u | below 100 |
| T.55 primary | last 30 days | 86 | +18.7 (+10.7) | 53 | 4 | 2.70u | below 100 |
| P4 k.5 | HO | 33 | +71.2 (+63.2) | 45 | 2 | 1.16u | below 100 |
| P4 k.5 | last 30 days | 82 | +46.7 (+38.7) | 47 | 4 | 1.88u | below 100 |
| P5 W2 k.3 | HO | 55 | +45.4 (+37.4) | 64 | 4 | 1.60u | below 100 |
| P5 W2 k.3 | last 30 days | 158 | +23.1 (+15.1) | 53 | 4 | 2.32u (4.4u) | cp100: CONTINUE (PASS >= +27.3, FAIL < -12.2) |
| N_emp<=3.0 wide | HO | 61 | +50.7 (+42.7) | 64 | 4 | 1.62u | below 100 |
| N_emp<=3.0 wide | last 30 days | 186 | +19.9 (+11.9) | 53 | 4 | 2.85u (6.2u) | cp100: CONTINUE (PASS >= +40.9, FAIL < -28.3) |
| gated GA Wa k.5 | HO | 26 | +87.1 (+79.1) | 33 | 1 | 0.90u | below 100 |
| gated GA Wa k.5 | last 30 days | 52 | +52.4 (+44.4) | 43 | 2 | 1.20u | below 100 |
| gated GA Wb k.3 | HO | 13 | +39.6 (+31.6) | 50 | 1 | 1.41u | below 100 |
| gated GA Wb k.3 | last 30 days | 25 | +58.6 (+50.6) | 41 | 1 | 1.41u | below 100 |
| PP core | HO | 60 | -8.6 (-16.6) | 73 | 4 | 0.48u | below 100 |
| PP core | last 30 days | 105 | +39.4 (+31.4) | 65 | 4 | 0.49u (2.6u) | cp100: CONTINUE (PASS >= +42.4, FAIL < -37.4) |

Same-day paired vs primary (HO): P4 +31.5 [+0.0,+42.0], P5 +5.6, wide +10.9, GA Wa +47.4 [-46.3,+85.7], PP -48.4 [-127.2,+0.0]. Last 30 days: P4 +27.9 [+18.8,+36.5]. No DD or run alarm is close to firing. PP core HO is negative again (-8.6), consistent with R16 (keep stake 0).

## Limits
- All of tasks 1-4 are hindsight in-sample except the entries marked nested; nested = month walk-forward on 101 eval days (42 + 59, HO 11), which is a small sample for position-bucket and gate-multiplier decisions.
- Task 1 uses cap (30,24,60) and W0 on one base list; R16's TRUNC list used (16,12,32), so R17 count-cap ROIs differ by 0.5-1 pt.
- Paired dProfit/day lines in the raw log versus the primary use 1u stakes; the profit/day tables above are scale matched.
- The ASOF rank re-ranks whole sources, not individual slips; a slip-level as-of score (leg trailing, line, projection edge) is untested here.
- Forward n is 0; no claim of out-of-sample confirmation for any set.

## Next 5 ideas
1. Re-run STG17=FWD each day after grading (a daily check once legs_graded_live has post-12-21 rows); promote/drop per SPEC at 100/200/300 slips only.
2. Why do no-history (nanonly) slips earn +51.7 (P4) and +27.3 (CORE4)? Test new-player/new-prop-day effects (days since last appearance, first-line-of-season, role change) as an as-of admission factor with a placebo.
3. Cap-aware stake optimiser: choose N6-N10 and tier A at N6 under the 1.5u cap by walk-forward profit/day (the only metric that moved), with a stake budget that scales by slate size.
4. Hasfail-only gentle penalty (0.75) plus P4 k.5 as a pre-registered shadow variant: lowers lose% 48 to 43 at equal ROI; confirm with forward days only.
5. Slip-level as-of quality score (rank-fused: source, leg trailing, line margin) instead of source or bucket cells, tested nested against static priority.
